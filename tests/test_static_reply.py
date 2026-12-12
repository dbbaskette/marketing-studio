"""A page's scripts and styles are answered "not changed" or compressed, never stored blind."""
import gzip
import io
import os
import socket
import socketserver
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from studio_core import server  # noqa: E402

BODY = b'const answer = 42;\n' * 400
KIND = 'text/javascript; charset=utf-8'


class StaticReplyTests(unittest.TestCase):
    def test_a_browser_that_reads_gzip_is_sent_the_same_bytes_compressed(self):
        status, kind, body, extra = server.static_reply(KIND, BODY, {'Accept-Encoding': 'gzip, deflate'})
        self.assertEqual((int(status), kind), (200, KIND))
        self.assertEqual(gzip.decompress(body), BODY)
        self.assertLess(len(body), len(BODY) // 4)
        self.assertEqual(extra['Content-Encoding'], 'gzip')
        self.assertEqual(extra['Cache-Control'], 'no-cache')
        self.assertEqual(extra['Vary'], 'Accept-Encoding')

    def test_a_browser_that_does_not_is_sent_them_plain(self):
        status, _, body, extra = server.static_reply(KIND, BODY, {})
        self.assertEqual((int(status), body), (200, BODY))
        self.assertNotIn('Content-Encoding', extra)

    def test_a_current_copy_is_answered_not_changed_with_no_body(self):
        for headers in ({}, {'Accept-Encoding': 'gzip'}):
            tag = server.static_reply(KIND, BODY, headers)[3]['ETag']
            status, kind, body, extra = server.static_reply(KIND, BODY, {**headers, 'If-None-Match': tag})
            self.assertEqual((int(status), kind, body), (304, None, b''))
            self.assertEqual(extra['ETag'], tag)

    def test_changed_bytes_are_sent_again(self):
        tag = server.static_reply(KIND, BODY, {})[3]['ETag']
        status, _, body, extra = server.static_reply(KIND, BODY + b'// changed\n', {'If-None-Match': tag})
        self.assertEqual(int(status), 200)
        self.assertNotEqual(extra['ETag'], tag)

    def test_the_plain_and_compressed_copies_have_different_marks(self):
        plain = server.static_reply(KIND, BODY, {})[3]['ETag']
        packed = server.static_reply(KIND, BODY, {'Accept-Encoding': 'gzip'})[3]['ETag']
        self.assertNotEqual(plain, packed)


class StaticFileTests(unittest.TestCase):
    """Counted, never timed: stat() calls, reads and hashes of a script asked for again."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'page.js'
        self.path.write_bytes(BODY)
        server._FILES.clear()
        self.addCleanup(server._FILES.clear)

    def counted(self):
        stats, opens, hashes = [], [], []
        real_stat, real_hash = server.os.stat, server.hashlib.sha256

        def stat(path, *args, **kwargs):
            stats.append(path)
            return real_stat(path, *args, **kwargs)

        def opened(path, *args, **kwargs):
            opens.append(path)
            return open(path, *args, **kwargs)

        def hashed(*args, **kwargs):
            hashes.append(args)
            return real_hash(*args, **kwargs)
        patches = (mock.patch.object(server.os, 'stat', stat),
                   mock.patch.object(server, 'open', opened, create=True),
                   mock.patch.object(server.hashlib, 'sha256', hashed))
        return patches, stats, opens, hashes

    def test_a_current_copy_costs_one_stat_and_no_read_or_hash(self):
        for headers in ({}, {'Accept-Encoding': 'gzip'}):
            with self.subTest(headers=headers):
                status, kind, body, extra = server.static_file(KIND, self.path, headers)
                self.assertEqual(int(status), 200)
                patches, stats, opens, hashes = self.counted()
                with patches[0], patches[1], patches[2]:
                    status, kind, body, again = server.static_file(
                        KIND, self.path, {**headers, 'If-None-Match': extra['ETag']})
                self.assertEqual((int(status), kind, body), (304, None, b''))
                self.assertEqual(again['ETag'], extra['ETag'])
                self.assertEqual((len(stats), opens, hashes), (1, [], []))

    def test_the_same_reply_as_static_reply(self):
        for headers in ({}, {'Accept-Encoding': 'gzip, deflate'}):
            self.assertEqual(server.static_file(KIND, self.path, headers),
                             server.static_reply(KIND, BODY, headers))

    def test_a_changed_file_is_served_fresh_at_once(self):
        tag = server.static_file(KIND, self.path, {})[3]['ETag']
        changed = BODY + b'// changed\n'
        self.path.write_bytes(changed)
        status, _, body, extra = server.static_file(KIND, self.path, {'If-None-Match': tag})
        self.assertEqual((int(status), body), (200, changed))
        self.assertNotEqual(extra['ETag'], tag)
        # The same size, written again: its times differ, so it is read again too.
        same_size = changed.replace(b'42', b'43')
        self.path.write_bytes(same_size)
        later = self.path.stat().st_mtime_ns + 1_000_000
        os.utime(self.path, ns=(later, later))
        status, _, body, _ = server.static_file(KIND, self.path, {'If-None-Match': extra['ETag']})
        self.assertEqual((int(status), body), (200, same_size))

    def test_a_same_size_rewrite_with_its_old_mtime_is_served_fresh(self):
        before = self.path.stat()
        tag = server.static_file(KIND, self.path, {})[3]['ETag']
        rewritten = BODY.replace(b'42', b'24')
        self.path.write_bytes(rewritten)
        os.utime(self.path, ns=(before.st_atime_ns, before.st_mtime_ns))   # the same mtime tick
        after = self.path.stat()
        self.assertEqual((after.st_size, after.st_mtime_ns, after.st_ino),
                         (before.st_size, before.st_mtime_ns, before.st_ino))
        status, _, body, _ = server.static_file(KIND, self.path, {'If-None-Match': tag})
        self.assertEqual((int(status), body), (200, rewritten))

    def test_at_most_static_files_are_held(self):
        for number in range(server.STATIC_FILES + 10):
            path = self.path.with_name(f'kit-{number}.js')
            path.write_bytes(b'let n = %d;\n' % number)
            server.static_file(KIND, path, {})
        self.assertEqual(len(server._FILES), server.STATIC_FILES)
        self.assertNotIn(str(self.path.with_name('kit-0.js')), server._FILES)
        self.assertIn(str(self.path.with_name(f'kit-{server.STATIC_FILES + 9}.js')), server._FILES)

    def test_a_missing_file_is_refused_as_before(self):
        self.path.unlink()
        with self.assertRaises(OSError):
            server.static_file(KIND, self.path, {})


class NoContentReplyTests(unittest.TestCase):
    """GitHub issue #565: a reply whose status says it has no content states no length."""

    def said(self, status, kind, body, extra=None):
        handler = server.Handler.__new__(server.Handler)    # no socket: what it would write
        handler.wfile, handler.command = io.BytesIO(), 'GET'
        handler.request_version, handler.requestline = 'HTTP/1.1', 'GET / HTTP/1.1'
        handler.reply(status, kind, body, extra=extra)
        head, _, sent = handler.wfile.getvalue().partition(b'\r\n\r\n')
        lines = head.decode('latin-1').split('\r\n')
        return lines[0], {line.partition(': ')[0].lower(): line.partition(': ')[2]
                          for line in lines[1:]}, sent

    def test_not_changed_and_no_content_state_no_length(self):
        tag = server.static_reply(KIND, BODY, {})[3]['ETag']
        status, kind, body, extra = server.static_reply(KIND, BODY, {'If-None-Match': tag})
        line, headers, sent = self.said(status, kind, body, extra)
        self.assertIn(' 304 ', line)
        self.assertNotIn('content-length', headers)
        self.assertEqual((headers['etag'], headers['cache-control'], sent), (tag, 'no-cache', b''))
        line, headers, sent = self.said(server.HTTPStatus.NO_CONTENT, None, b'')
        self.assertIn(' 204 ', line)
        self.assertNotIn('content-length', headers)
        self.assertEqual((headers['cache-control'], sent), ('no-store', b''))

    def test_every_other_reply_states_its_length_as_before(self):
        line, headers, sent = self.said(*server.static_reply(KIND, BODY, {}))
        self.assertIn(' 200 ', line)
        self.assertEqual((headers['content-length'], sent), (str(len(BODY)), BODY))
        for status in (200, 404, 503):
            line, headers, sent = self.said(*server.as_json(status, {}))
            self.assertEqual((headers['content-length'], sent), ('2', b'{}'), status)
        line, headers, sent = self.said(200, 'text/plain', b'')
        self.assertEqual((headers['content-length'], sent), ('0', b''))


class ServerBoundTests(unittest.TestCase):
    """The page's server answers at most SLOTS requests at once. One past that waits up to
    SLOT_WAIT for a slot and is otherwise answered 503 with Retry-After, never dropped."""

    def serve(self, slots):
        self.release = threading.Event()
        self.entered = threading.Semaphore(0)
        self.waiting = threading.Event()
        self.queued = threading.Semaphore(0)    # one for each request that began to wait
        self.refuse = None      # an Event: a waiting request gets no slot, once it is set
        test = self

        class Held(BaseHTTPRequestHandler):
            def do_GET(self):
                test.entered.release()
                test.release.wait(20)
                self.send_response(200)
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'ok')

            def log_message(self, *args):
                pass

        class Watched(threading.BoundedSemaphore):
            def acquire(self, blocking=True, timeout=None):
                if super().acquire(blocking=False):
                    return True
                test.waiting.set()
                if blocking:
                    test.queued.release()
                    if test.refuse is not None:     # as if no slot came free in time
                        test.refuse.wait(20)
                        return False
                return super().acquire(blocking, timeout)

        with mock.patch.object(server, 'SLOTS', slots):
            made = server.Server(('127.0.0.1', 0), Held)
        made.slots = Watched(slots)
        self.addCleanup(made.server_close)
        serving = threading.Thread(target=made.serve_forever, args=(0.05,), daemon=True)
        serving.start()
        self.addCleanup(serving.join, 10)
        self.addCleanup(made.shutdown)
        self.addCleanup(self.release.set)
        self.port = made.server_address[1]
        return made

    def ask(self):
        line = socket.create_connection(('127.0.0.1', self.port), timeout=20)
        line.sendall(b'GET / HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n')
        return line

    def all_slots_free(self, made, slots):
        # The client can see EOF just before the request thread releases its slot.
        # Observe the real semaphore here, outside Watched's simulated refusal.
        for _ in range(slots):          # each slot let go exactly once: all free, no more
            self.assertTrue(threading.BoundedSemaphore.acquire(made.slots, timeout=20))
        self.assertFalse(threading.BoundedSemaphore.acquire(made.slots, blocking=False))
        for _ in range(slots):
            made.slots.release()

    def interrupted(self, after_its_thread):
        """Take one request on this thread, as the serving loop does, with a stop signal
        landing while it is being handed to its thread."""
        class Answered(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'ok')

            def log_message(self, *args):
                pass

        made = server.Server(('127.0.0.1', 0), Answered)
        self.addCleanup(made.server_close)
        self.port = made.server_address[1]
        hand_over = socketserver.ThreadingMixIn.process_request

        def stopped(self, request, client_address):
            if after_its_thread:
                before = set(threading.enumerate())
                hand_over(self, request, client_address)
                for thread in set(threading.enumerate()) - before:
                    thread.join(20)
            raise KeyboardInterrupt     # what the stop signal's handler raises, on this thread

        line = self.ask()
        self.addCleanup(line.close)
        with mock.patch.object(socketserver.ThreadingMixIn, 'process_request', stopped):
            with self.assertRaises(KeyboardInterrupt):
                made._handle_request_noblock()
        self.assertEqual(made.holding, set())
        self.all_slots_free(made, server.SLOTS)
        return line

    def test_a_stop_signal_after_the_request_was_answered_still_stops_the_server(self):
        # Its thread has already let the slot go. Letting it go again raised in place of
        # the interrupt, which the serving loop took for a failed request and carried on.
        line = self.interrupted(after_its_thread=True)
        self.assertIn(b'ok', line.makefile('rb').read())

    def test_a_stop_signal_before_the_request_has_a_thread_frees_its_slot(self):
        self.interrupted(after_its_thread=False)

    def test_a_request_past_the_bound_waits_for_a_slot_and_is_answered(self):
        made = self.serve(1)
        first = self.ask()
        self.assertTrue(self.entered.acquire(timeout=20))
        second = self.ask()
        self.assertTrue(self.waiting.wait(20), 'the second request did not wait for a slot')
        self.release.set()
        for line in (first, second):
            with line:
                self.assertIn(b'ok', line.makefile('rb').read())
        self.assertTrue(self.entered.acquire(timeout=20))
        self.all_slots_free(made, 1)

    def test_no_slot_in_time_is_answered_503_with_retry_after(self):
        made = self.serve(1)
        first = self.ask()
        self.assertTrue(self.entered.acquire(timeout=20))
        with mock.patch.object(server, 'SLOT_WAIT', 0.1):
            refused = self.ask()
            with refused:
                said = refused.makefile('rb').read()
        head, _, body = said.partition(b'\r\n\r\n')
        self.assertTrue(head.startswith(b'HTTP/1.0 503 Service Unavailable'), said)
        self.assertIn(b'\r\nRetry-After: 1', head)
        self.assertIn(b'Content-Length: %d' % len(body), head)
        self.assertEqual(body, b'The page is busy. Try again in a moment.\n')
        self.release.set()
        with first:
            self.assertIn(b'ok', first.makefile('rb').read())
        self.all_slots_free(made, 1)
        later = self.ask()
        with later:
            self.assertTrue(self.entered.acquire(timeout=20))
            self.assertIn(b'200', later.makefile('rb').read())

    # GitHub issue #565: the one thread that accepts never waits for a slot or a reader.

    def refused(self, said):
        head, _, body = said.partition(b'\r\n\r\n')
        self.assertTrue(head.startswith(b'HTTP/1.0 503 Service Unavailable'), said)
        self.assertIn(b'\r\nRetry-After: 1', head)
        self.assertEqual(body, b'The page is busy. Try again in a moment.\n')

    def test_the_next_request_is_accepted_while_one_waits_for_a_slot(self):
        made = self.serve(1)
        first = self.ask()
        self.assertTrue(self.entered.acquire(timeout=20))
        with mock.patch.object(server, 'SLOT_WAIT', 60):
            second = self.ask()
            self.assertTrue(self.queued.acquire(timeout=20))
            third = self.ask()
            # Before, the accepting thread itself waited with the second request.
            self.assertTrue(self.queued.acquire(timeout=10),
                            'the third request was not accepted while the second waited')
            self.assertEqual(len(made.waiting), 2)
            self.release.set()
            for line in (first, second, third):
                with line:
                    self.assertIn(b'ok', line.makefile('rb').read())
        self.all_slots_free(made, 1)
        self.assertEqual((made.holding, made.waiting), (set(), set()))

    def test_a_request_is_accepted_while_another_is_being_refused(self):
        made = self.serve(1)
        self.refuse = threading.Event()
        self.addCleanup(self.refuse.set)
        first = self.ask()
        self.assertTrue(self.entered.acquire(timeout=20))
        second = self.ask()
        self.assertTrue(self.queued.acquire(timeout=20))
        third = self.ask()
        self.assertTrue(self.queued.acquire(timeout=10),
                        'the third request was not accepted while the second was refused')
        self.refuse.set()
        for line in (second, third):
            with line:
                self.refused(line.makefile('rb').read())
        self.release.set()
        with first:
            self.assertIn(b'ok', first.makefile('rb').read())
        self.all_slots_free(made, 1)
        self.assertEqual((made.holding, made.waiting), (set(), set()))
        self.refuse = None
        later = self.ask()
        with later:
            self.assertTrue(self.entered.acquire(timeout=20))
            self.assertIn(b'200', later.makefile('rb').read())

    def test_past_the_waiting_bound_a_request_is_answered_503_at_once(self):
        made = self.serve(1)
        self.refuse = threading.Event()
        self.addCleanup(self.refuse.set)
        first = self.ask()
        self.assertTrue(self.entered.acquire(timeout=20))
        with mock.patch.object(server, 'WAITING', 1):
            second = self.ask()
            self.assertTrue(self.queued.acquire(timeout=20))
            # Handed over as the accepting thread hands one over, its request already sent.
            line, inside = socket.socketpair()
            line.settimeout(20)
            line.sendall(b'GET / HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n')
            made.process_request(inside, ('127.0.0.1', 0))
            # Answered on return, with the second still waiting and no thread started for it.
            self.assertEqual(inside.fileno(), -1)
            with line:
                self.refused(line.makefile('rb').read())
            self.assertEqual(len(made.waiting), 1)
            self.assertFalse(self.queued.acquire(blocking=False))
        self.refuse.set()
        with second:
            self.refused(second.makefile('rb').read())
        self.release.set()
        with first:
            self.assertIn(b'ok', first.makefile('rb').read())
        self.all_slots_free(made, 1)
        self.assertEqual((made.holding, made.waiting), (set(), set()))

    def test_a_stop_signal_as_a_waiting_request_gets_its_thread_is_not_replaced(self):
        # Its thread has already finished and left `waiting`; leaving it again raises nothing.
        made = self.serve(1)
        self.refuse = threading.Event()
        self.refuse.set()
        first = self.ask()
        self.assertTrue(self.entered.acquire(timeout=20))
        line, inside = socket.socketpair()
        self.addCleanup(line.close)
        line.sendall(b'GET / HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n')
        start = threading.Thread.start

        def stopped(thread):
            start(thread)
            thread.join(20)
            raise KeyboardInterrupt     # what the stop signal's handler raises, on this thread

        with mock.patch.object(threading.Thread, 'start', stopped):
            with self.assertRaises(KeyboardInterrupt):
                made.process_request(inside, ('127.0.0.1', 0))
        self.refused(line.makefile('rb').read())
        self.assertEqual(made.waiting, set())
        self.release.set()
        with first:
            self.assertIn(b'ok', first.makefile('rb').read())
        self.all_slots_free(made, 1)


if __name__ == '__main__':
    unittest.main()
