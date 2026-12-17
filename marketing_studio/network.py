"""Opt-in LAN bridges to fixed, authenticated loopback studio servers.

Each studio gets its own origin so existing assets, uploads, and session storage
work unchanged. This is not an arbitrary forward proxy. Native session keys and
all native authorization checks remain in force; no provider credentials live here.
"""
import http.client
import ipaddress
import json
import secrets
import socket
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .errors import WorkspaceError
from .launcher import local_link

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(value) for value in
                         ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))
TOKEN_HEADERS = {identifier: 'X-' + name + '-Studio-Token' for identifier, name in
                 (('marketing', 'Marketing'), ('blog', 'Blog'),
                  ('presentation', 'Presentation'), ('training', 'Training'), ('infographic', 'Infographic'))}
UPSTREAM_TIMEOUT = 100
# Infographic Studio's long actions (finding the story, building the page, artwork) answer at
# once and run in the background, so its actions take the ordinary bridge time limit.
# Google previews may perform account/token lookup and several fixed API reads.
INFOGRAPHIC_REMOTE_TIMEOUT = 240
# Blog Studio's Google calls and library adds answer at once with a background job the page
# follows (its import_jobs.ROUTES), so they take the ordinary bridge time limit.
# The bridge says, in a header of its own, that a request reached Marketing Studio or a studio
# over the network. A network caller cannot send it: only the headers named in forward() pass.
VIA_HEADER = 'X-Marketing-Studio-Via'
# The most bytes a POST may carry through the bridge, as each studio's own server allows it
# (its `body_limit`, or Blog Studio's MAX_BODY). tests/test_network.py keeps them in step.
SHARED_LIMIT = 64_000
BLOG_LIMIT = 15 * 1024 * 1024
BODY_LIMITS = {
    'marketing': {'/api/library-upload': 12_000_000, '/api/brand-source': 56_000_000},
    'presentation': {'/api/slide-text-draft': 512_000, '/api/decide': 512_000, '/api/intake-draft': 32_000_000,
                     '/api/research-sources': 12_000_000, '/api/decks': 120_000_000,
                     '/api/desk-source': 12_000_000, '/api/document-intake': 12_000_000},
    'training': {'/api/lesson-edit': 512_000, '/api/slide-text-draft': 512_000, '/api/outline': 512_000,
                 '/api/training-plan': 512_000, '/api/intake-draft': 32_000_000,
                 '/api/research-sources': 12_000_000, '/api/documents': 12_000_000,
                 '/api/asset': 12_000_000, '/api/drafts/source': 12_000_000,
                 '/api/drafts/save': 1_000_000},
    'infographic': {'/api/intake-draft': 32_000_000, '/api/research-sources': 24_000_000, '/api/source-preview': 24_000_000,
                    '/api/action': 24_000_000, '/api/csv-preview': 24_000_000,
                    '/api/csv-selection': 24_000_000},
}


def body_limit(identifier, path):
    """The bridge's limit for a POST to `path` on one studio, never more than its own."""
    if identifier == 'blog':
        # Blog Studio's server takes MAX_BODY everywhere; its shared setup takes the usual limit.
        return SHARED_LIMIT if path.startswith('/onboarding/') else BLOG_LIMIT
    return BODY_LIMITS.get(identifier, {}).get(path, SHARED_LIMIT)


def too_large(limit):
    """A bridge 413 as a sentence a person can act on. Pages send files base64-encoded, a
    third larger than the file, so the size said is the file's: three quarters of the limit."""
    file = limit * 3 // 4
    size = f'{file // 1_000_000} MB' if file >= 1_000_000 else f'{file // 1000} KB'
    return (f'This is too large to send over the private network link, which takes a file of at most '
            f'about {size} here. Send something smaller, or do this on the computer.')


STATIC = frozenset(('/', '/index.html', '/app.js', '/style.css', '/home.css',
                    '/blog.css', '/runner.js', '/desk.js', '/drafting.js', '/markdown.js', '/research.js',
                    '/deck.css', '/infographic.css', '/favicon.ico',
                    '/onboarding/', '/onboarding/app.js', '/onboarding/style.css',
                    '/onboarding/home.css', '/deck-panels.js', '/deck-panels.css',
                    '/lists.js', '/library.js', '/shell.js', '/deck-desk.js', '/lessons.js', '/drafts.js', '/activity.js', '/brands.js',
                    '/desk-base.js'))
# GET addresses a studio's page opens in a frame, which cannot send the key: the studio
# server checks the one-page ticket in its address instead. Every other check still holds.
FRAMED = {'training': frozenset(('/api/deck-draft',))}


def upstream_timeout(identifier, method, path):
    if method == 'POST' and path == '/api/research-sources':
        return INFOGRAPHIC_REMOTE_TIMEOUT
    # Presentation Studio reads a Google Drive folder or a spreadsheet for a new deck in this
    # one request, as research sources are read.
    if identifier == 'presentation' and method == 'POST' and path == '/api/document-intake':
        return INFOGRAPHIC_REMOTE_TIMEOUT
    if identifier == 'infographic' and method == 'POST' and path == '/api/remote-preview':
        return INFOGRAPHIC_REMOTE_TIMEOUT
    return UPSTREAM_TIMEOUT


def private_address(value):
    try:
        address = ipaddress.IPv4Address(value)
        if any(address in network for network in PRIVATE_NETWORKS):
            return str(address)
    except ipaddress.AddressValueError:
        pass
    raise WorkspaceError('Choose this computer’s private IPv4 address (10.x, 172.16–31.x, or 192.168.x).')


def discover_address():
    """Ask the routing table for the outgoing interface; no packet is sent."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect(('192.0.2.1', 9))
            return private_address(route.getsockname()[0])
    except (OSError, WorkspaceError) as failure:
        raise WorkspaceError('A local network address could not be found. Use --lan with this computer’s private IPv4 address.') from failure


# What a request past the bridge's 24 at once is answered, in the words of BridgeHandler's
# own errors, before it is closed: never closed without an answer.
BUSY_BODY = json.dumps({'error': 'This studio is busy. Try again in a moment.'}).encode()
BUSY = (b'HTTP/1.0 503 Service Unavailable\r\nContent-Type: application/json\r\n'
        b'Retry-After: 1\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n'
        b'X-Frame-Options: DENY\r\nReferrer-Policy: no-referrer\r\n'
        b"Content-Security-Policy: default-src 'none'; frame-ancestors 'none'\r\n"
        b'Content-Length: ' + str(len(BUSY_BODY)).encode() + b'\r\nConnection: close\r\n\r\n' + BUSY_BODY)
BUSY_WAIT = 0.5     # seconds the one accepting thread waits to read what a refused request sent


class BridgeServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, address, target, token, token_header, identifier='marketing'):
        self.identifier = identifier
        self.target = target
        self.token = token
        self.token_header = token_header
        self.slots = threading.BoundedSemaphore(24)
        self.holding = set()    # the requests that hold a slot now
        super().__init__(address, BridgeHandler)
        self.authority = f'{address[0]}:{self.server_port}'

    def server_bind(self):
        # Avoid reverse DNS, and bind only the explicitly selected interface.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def let_go(self, request):
        """Free this request's slot, once, as studio_core.server.Server does. Its thread frees
        it when it has answered, and an accept that was interrupted frees it too: an
        interrupt can land after that thread has already finished, and a second release
        would raise in its place."""
        try:
            self.holding.remove(request)
        except KeyError:
            return
        self.slots.release()

    def busy(self, request):
        """Answer a request no slot is free for: 503, then close."""
        try:
            request.settimeout(BUSY_WAIT)
            try:
                request.recv(65536)     # what the request sent, so closing does not reset it
            except OSError:
                pass
            request.sendall(BUSY)
        except OSError:
            pass
        finally:
            self.shutdown_request(request)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.busy(request)
            return
        self.holding.add(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.let_go(request)
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.let_go(request)

    def handle_error(self, request, client_address):
        pass  # Never log headers, session keys, request bodies, or content.


class BridgeHandler(BaseHTTPRequestHandler):
    timeout = 30
    server_version = 'Marketing Studio'
    sys_version = ''

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        body = json.dumps({'error': message or 'This network request could not be handled.'}).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def forward(self):
        own = self.server
        if self.headers.get_all('Host', []) != [own.authority]:
            return self.send_error(403, 'Open the private network link from Marketing Studio.')
        if self.command not in ('GET', 'POST'):
            return self.send_error(405, 'Use GET or POST.')
        try:
            url = urlsplit(self.path)
        except ValueError:
            return self.send_error(400, 'That address cannot be read.')
        if url.scheme or url.netloc or url.fragment or not self.path.startswith('/') or self.path.startswith('//'):
            return self.send_error(400, 'Use an address on this studio.')
        origins = self.headers.get_all('Origin', [])
        if origins and origins != ['http://' + own.authority]:
            return self.send_error(403, 'A request is accepted only from this studio.')
        if self.command == 'POST' and not origins:
            return self.send_error(403, 'A change is accepted only from this studio.')
        # Reject cross-site resource fetches even on browsers that omit Origin.
        site = self.headers.get('Sec-Fetch-Site', '')
        if site and site not in ('same-origin', 'none') and not (
                self.command == 'GET' and url.path == '/' and
                self.headers.get('Sec-Fetch-Mode') == 'navigate' and
                self.headers.get('Sec-Fetch-Dest') == 'document'):
            return self.send_error(403, 'Cross-site access is unavailable.')
        framed = self.command == 'GET' and url.path in FRAMED.get(own.identifier, ())
        if self.command == 'POST' or (url.path not in STATIC and not framed):
            tokens = self.headers.get_all(own.token_header, [])
            if len(tokens) != 1 or not secrets.compare_digest(tokens[0].encode(), own.token.encode()):
                return self.send_error(403, 'Reopen the private session link to connect.')
        lengths = self.headers.get_all('Content-Length', [])
        if self.headers.get_all('Transfer-Encoding') or len(lengths) > 1:
            return self.send_error(400, 'Use one bounded request body.')
        try:
            size = int(lengths[0]) if lengths else 0
        except ValueError:
            return self.send_error(400, 'Use one bounded request body.')
        if self.command == 'POST' and not lengths:
            return self.send_error(411, 'Send this again from the studio page: its size was not stated.')
        limit = body_limit(own.identifier, url.path)
        if size < 0 or size > limit:
            return self.send_error(413, too_large(limit))
        if self.command == 'GET' and size:
            return self.send_error(400, 'A GET request has no body.')
        body = self.rfile.read(size) if size else None
        if size and len(body) != size:
            return self.send_error(400, 'The request body was incomplete.')
        # A strict allowlist prevents hop-by-hop, forwarding, or duplicate headers
        # from altering the loopback target or its native authorization boundary.
        headers = {}
        # If-None-Match and Accept-Encoding let a page's scripts and styles be answered "not
        # changed" or compressed, which is most of what a phone downloads.
        for name in ('Content-Type', own.token_header, 'Sec-Fetch-Site',
                     'Sec-Fetch-Mode', 'Sec-Fetch-Dest', 'If-None-Match', 'Accept-Encoding'):
            values = self.headers.get_all(name, [])
            if len(values) > 1:
                return self.send_error(400, 'Send each request header once.')
            if values:
                headers[name] = values[0]
        if origins:
            headers['Origin'] = 'http://' + own.target
        # Every studio is told the request came over the network, so a studio can refuse what
        # only a person at the computer may do (reading a folder path there). A caller cannot
        # forge or strip it: the headers above are the only ones passed on.
        headers[VIA_HEADER] = 'network'
        connection = http.client.HTTPConnection(
            own.target, timeout=upstream_timeout(own.identifier, self.command, url.path))
        begun = False
        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            self.send_response(response.status)
            begun = True
            revalidated = False
            for name, value in response.getheaders():
                if name.lower() in ('content-type', 'content-length', 'content-disposition',
                                     'content-security-policy', 'x-content-type-options',
                                     'x-frame-options', 'referrer-policy', 'cross-origin-resource-policy', 'allow',
                                     'etag', 'content-encoding', 'vary'):
                    self.send_header(name, value)
                # Only a script or style the studio itself marked as safe to ask about again.
                revalidated = revalidated or (name.lower() == 'cache-control' and value.strip() == 'no-cache')
            self.send_header('Cache-Control', 'no-cache' if revalidated else 'no-store')
            self.end_headers()
            while chunk := response.read(64 * 1024):
                self.wfile.write(chunk)
        except TimeoutError:
            if not begun:
                self.send_error(504, 'This request took longer than the connection could wait. '
                                'Work may still be running. Check the saved work before retrying. '
                                'No request was resubmitted.')
        except (OSError, http.client.HTTPException):
            if not begun:
                self.send_error(502, 'The studio is unavailable. Open it again from Marketing Studio.')
        finally:
            connection.close()

    do_GET = do_POST = do_HEAD = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_TRACE = do_CONNECT = forward


STOPPED = 'Local network access has stopped.'


class Network:
    """Own all network listeners for one explicit Marketing Studio session."""
    def __init__(self, host):
        self.host = private_address(host)
        self.lock = threading.RLock()       # guards `bridges` and `closed`; never held across a stop
        self.sharing = threading.Lock()     # one change of a studio's listener at a time
        self.bridges = {}
        self.closed = False

    def share(self, identifier, link, port=0):
        if identifier not in TOKEN_HEADERS or not local_link(link):
            raise WorkspaceError('Only a studio launched by Marketing Studio can be shared.')
        with self.sharing:
            with self.lock:
                if self.closed:
                    raise WorkspaceError(STOPPED)
                old = self.bridges.get(identifier)
                if old and old[0] == link:
                    return old[3]
                if old:
                    del self.bridges[identifier]
            if old:
                # Outside self.lock: stopping waits for the old listener's thread, and the
                # home page's snapshot must not wait with it.
                self._stop(old)
            url = urlsplit(link)
            token = url.fragment.removeprefix('token=')
            bridge = BridgeServer((self.host, port), url.netloc, token, TOKEN_HEADERS[identifier], identifier)
            remote = f'http://{bridge.authority}/#{url.fragment}'
            thread = threading.Thread(target=bridge.serve_forever, args=(0.05,), daemon=True)
            with self.lock:
                if self.closed:     # closed while the old listener was stopping
                    bridge.server_close()
                    raise WorkspaceError(STOPPED)
                thread.start()
                self.bridges[identifier] = (link, bridge, thread, remote)
            return remote

    def snapshot(self, private=True):
        with self.lock:
            home = self.bridges.get('marketing')
            if not home or self.closed:
                return None
            address = home[3].split('#')[0]
            return {'address': address, **({'url': home[3]} if private else {})}

    @staticmethod
    def _stop(bridge):
        _, server, thread, _ = bridge
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

    def close(self):
        with self.lock:
            self.closed = True
            bridges = list(self.bridges.values())
            self.bridges.clear()
        for bridge in bridges:
            self._stop(bridge)
