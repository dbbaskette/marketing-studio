"""A private local editorial desk. Standard library, loopback only, no hosted service."""

import argparse
import base64
from contextlib import contextmanager
from http.server import ThreadingHTTPServer  # noqa: F401  the shared server's base, named by callers
import json
import os
import signal
from pathlib import Path
import re
import unicodedata
import secrets
import shutil
import sys
import tempfile
import threading
import traceback
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit, parse_qs
import webbrowser

import studio
import editorial
from experience import page
import blog_library
import import_jobs
import shared_library
import source_curator
from google_drive import GoogleError
from studio_core.server import for_product as server_for_product
from studio_core.server import suite_port, with_appearance, with_suite_port
from hub_store import HubError, TransportError, AuthenticationError, encoded, sha

ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'management'
STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
    '/runner.js': ('runner.js', 'text/javascript; charset=utf-8'),
    '/drafting.js': ('drafting.js', 'text/javascript; charset=utf-8'),
    '/research.js': ('research.js', 'text/javascript; charset=utf-8'),
    '/activity.js': ('activity.js', 'text/javascript; charset=utf-8'),
    '/desk.js': ('desk.js', 'text/javascript; charset=utf-8'),
    '/markdown.js': ('markdown.js', 'text/javascript; charset=utf-8'),
    '/blog.css': ('blog.css', 'text/css; charset=utf-8'),
    '/style.css': ('style.css', 'text/css; charset=utf-8'),
    # The shared Document Library's sheet, from the core every studio shares.
    '/library.js': (
        str(Path(__file__).resolve().parent / 'studio_core' / 'deck_web' / 'library.js'),
        'text/javascript; charset=utf-8',
    ),
    # The shell kit every studio page shows: appearance, command palette, progress track.
    '/shell.js': (
        str(Path(__file__).resolve().parent / 'studio_core' / 'deck_web' / 'shell.js'),
        'text/javascript; charset=utf-8',
    ),
}
# The shared loopback server, made for Blog Studio: its name, the header its key comes in,
# and its page. Blog Studio's page, handler and server below build on it.
shared_server = server_for_product(
    'blog_studio_server', 'Blog Studio', 'X-Blog-Studio-Token', ASSETS, STATIC, None, ValueError
)
MAX_BODY = 15 * 1024 * 1024
HEADER_TIMEOUT = 3  # Seconds a new connection has to send its request line and headers.
BODY_TIMEOUT = 15  # Seconds for each read or write once a request is recognized.
API_WAIT = 30  # Seconds a request waits for another desk operation before reporting "busy".
UNCHANGED = {'status': 'unchanged', 'next_step': 'No changes to save.', 'receipts': []}


def checked_access(adapter):
    """Verify the same private repository before reporting read/write capability."""
    metadata = adapter.hub.registry.provider.lookup(adapter.hub.config['repository'])
    if not metadata:
        raise TransportError(
            'The selected Hub is unavailable to this account. Check GitHub access.'
        )
    if (
        metadata.get('private') is not True
        or metadata.get('id') != adapter.hub.config['provider_id']
        or metadata.get('repository') != adapter.hub.config['repository']
    ):
        raise HubError(
            'Hub identity or privacy changed. Editing and refresh are blocked; saved content is preserved.'
        )
    return metadata


def capabilities(root):
    """A fresh permission observation, never a reusable authorization to mutate."""
    from hub_workspace import active

    adapter = active(root)
    from team_workspace import space, status as team_status

    if space(root):
        return {
            'status': 'team-workspace',
            'message': 'Shared studios repository. One computer drives each blog.',
            'checked_at': studio.now(),
            'actions': {'edit': True, 'memory': True, 'refresh': True},
            'google': 'not-checked',
            'google_message': 'Google access is checked separately.',
            'analysis': source_curator.disclosure(root),
            'workspace': str(root),
            'hub': None,
            'team': team_status(root),
        }
    status, edit, refresh, memory = 'local-only', True, False, False
    message = 'No Team Hub selected. Local blogs and references are editable; join a Hub for shared memory.'
    if adapter:
        edit = refresh = memory = False
        try:
            metadata = checked_access(adapter)
            refresh = True
            if metadata.get('write') is True:
                status, edit, memory = 'writable', True, True
                message = 'Hub access verified. You can refresh and edit shared work.'
            elif metadata.get('write') is False:
                status = 'read-only'
                message = 'Read-only Hub access. You can browse and refresh; shared edits need GitHub write access.'
            else:
                status = 'unverified'
                message = 'Hub read access verified; contribution permission is unavailable. You can refresh and browse.'
        except AuthenticationError:
            status = 'access-expired'
            message = 'GitHub sign-in expired or is missing. Sign in again, then check access. Saved content remains available.'
        except TransportError:
            status = 'unavailable'
            message = 'Hub access cannot be verified right now. Check connectivity and repository access, then check again. Saved content remains available.'
        except HubError:
            status = 'identity-mismatch'
            message = 'Hub identity or privacy could not be verified. Inspect the Hub in chat before refreshing or editing.'
    return {
        'status': status,
        'message': message,
        'checked_at': studio.now(),
        'actions': {'edit': edit, 'memory': memory, 'refresh': refresh},
        'google': 'not-checked',
        'google_message': 'Google access is checked separately in chat.',
        'analysis': source_curator.disclosure(root),
        **identity(root, adapter),
    }


def identity(root, adapter):
    """Which workspace and Hub this desk reads and writes, so two desks cannot be confused."""
    try:
        shown = '~/' + root.relative_to(Path.home()).as_posix()
    except (ValueError, RuntimeError):
        shown = str(root)
    hub = None
    if adapter:
        hub = {
            'repository': adapter.hub.config.get('repository'),
            'url': adapter.hub.config.get('url'),
        }
    return {'workspace': shown, 'hub': hub}


def authorize_write(root):
    """One contributor level; reverify access for each actual mutation."""
    from hub_workspace import active

    adapter = active(root)
    if adapter and checked_access(adapter).get('write') is not True:
        raise ValueError(
            'Hub write access could not be verified. Check GitHub access before editing shared work.'
        )
    return adapter


def share(root, group, record):
    from hub_workspace import active

    adapter = active(root)
    if adapter:
        try:
            record['hub_sync'] = adapter.publish_mutation(group, record)
        except Exception as exc:
            # The local save already happened. Whatever stopped sharing, report it truthfully
            # as "saved locally" instead of failing the request and leaving the result unclear.
            if not isinstance(exc, (HubError, OSError)):
                note_unexpected(exc)
            record['hub_sync'] = {
                'status': 'local-saved-not-shared',
                'next_step': 'Local work is saved. Retry Hub sync.',
            }
    return record


SHARING_MESSAGES = {
    'shared': 'Shared with the Team Hub.',
    'synchronized': 'Shared with the Team Hub.',
    'pending-review': 'Saved; waiting for contribution review.',
    'conflicting': 'Saved; competing Hub revisions need resolution in chat.',
    'newer-hub-revision': 'Saved here; the Team Hub has a newer version. Continue this one in chat to bring them together.',
    'review-closed': 'Saved; its contribution review was closed. Retry sync to open a new review.',
    'local-only': 'Saved in this workspace; no Team Hub selected.',
}


def receipt(root, label, result, group=None):
    """A durable local receipt, without manuscript content or provider credentials."""
    from hub_workspace import active

    adapter = active(root)
    sync = result.get('hub_sync', {}) if group else result
    sharing = sync.get('status', 'local-saved-not-shared' if adapter else 'local-only')
    reference = sync.get('item', {}) if group else sync
    value = {
        'label': label,
        'local_saved': True,
        'sharing': sharing,
        'hub': adapter.hub.id if adapter else None,
        'group': group,
        'local_id': result.get('id') if group else None,
        'item': reference.get('item') if isinstance(reference, dict) else None,
        'revision': reference.get('revision') if isinstance(reference, dict) else None,
        'checked_at': studio.now(),
    }
    if adapter and group:
        try:
            value['checkpoint'] = local_checkpoint(root, adapter, group, result['id'])
        except (HubError, OSError, ValueError):
            value['checkpoint'] = None
    ident = sha(encoded([value['hub'], group, value['local_id'] or value['item']]))
    value['id'] = ident
    studio.write_json(studio.inside(root, '.desk-receipts', ident + '.json'), value)
    return public_receipt(value)


def local_checkpoint(root, adapter, group, ident):
    directory, record = studio.item(
        root, {'source': 'sources', 'article': 'articles'}[group], ident
    )
    artifacts = adapter.read_artifacts(
        directory, {'source': 'sources', 'article': 'articles'}[group]
    )
    inputs = studio.fingerprints(root, directory, record) if group == 'article' else {}
    return sha(
        encoded(
            {
                'record': record,
                'inputs': inputs,
                'files': {n: sha(v[0]) for n, v in artifacts.items()},
            }
        )
    )


def public_receipt(value):
    status = value['sharing']
    message = SHARING_MESSAGES.get(status, 'Saved locally; Hub sync needs attention.')
    # A held save needs the author's choice in chat; retrying the same push cannot succeed.
    retry = bool(
        value['hub']
        and status
        not in ('shared', 'synchronized', 'conflicting', 'local-only', 'newer-hub-revision')
    )
    return {k: value[k] for k in ('id', 'label', 'local_saved', 'sharing', 'checked_at')} | {
        'message': message,
        'retry': retry,
    }


def receipts(root):
    from hub_workspace import active

    adapter = active(root)
    folder = studio.inside(root, '.desk-receipts')
    if not folder.exists():
        return {'items': []}
    remote = adapter.hub.graph(include_local=False) if adapter else None
    local = adapter.hub.graph() if adapter else None
    items = []
    for path in sorted(folder.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True)[:50]:
        value = studio.read_json(studio.inside(folder, path.name))
        if value['hub'] != (adapter.hub.id if adapter else None):
            continue
        if remote and value.get('revision') in remote['revisions']:
            value['sharing'] = (
                'conflicting' if len(local['heads'].get(value['item'], [])) > 1 else 'shared'
            )
        items.append(public_receipt(value))
    return {
        'items': items,
        'observation': 'Saved operation receipts; refresh the Hub to check remote changes.',
    }


def retry_receipt(root, adapter, data):
    if set(data) != {'id'} or not re.fullmatch(r'[a-f0-9]{64}', data.get('id', '')):
        raise ValueError('Choose a saved operation to retry.')
    path = studio.inside(root, '.desk-receipts', data['id'] + '.json')
    value = studio.read_json(path)
    if not adapter or value['hub'] != adapter.hub.id:
        raise ValueError('Select the original Team Hub before retrying.')
    if value.get('group') and not value.get('revision'):
        group = {'source': 'sources', 'article': 'articles'}[value['group']]
        if (
            not value.get('checkpoint')
            or local_checkpoint(root, adapter, value['group'], value['local_id'])
            != value['checkpoint']
        ):
            raise ValueError(
                'This saved work changed. Inspect it in chat before sharing a new checkpoint.'
            )
        reference = adapter._publish(group, value['local_id'])
        value.update(item=reference['item'], revision=reference['revision'])
        studio.write_json(path, value)  # Retain identity before a potentially uncertain transport.
    result = adapter.hub.sync()
    adapter.record_confirmed_saves(result)
    value.update(sharing=result['status'], checked_at=studio.now())
    remote = adapter.hub.graph(include_local=False)
    if value.get('revision') in remote['revisions']:
        value['sharing'] = (
            'conflicting'
            if len(adapter.hub.graph()['heads'].get(value['item'], [])) > 1
            else 'shared'
        )
    studio.write_json(path, value)
    return {'receipts': [public_receipt(value)]}


UPLOAD_SUFFIXES = ('.md', '.txt', '.html', '.htm', '.docx', '.pdf')
MAX_UPLOAD_FILES = 20


def clean_filename(name):
    """The name a person gave a file, kept as they wrote it but safe to store: a name is
    cleaned, never refused for its characters. Downloaded names lose their %20 escapes."""
    if not isinstance(name, str):
        raise ValueError('Give the file a name.')
    if '/' in name or '\\' in name:
        # A browser sends only a file's own name, never a folder.
        raise ValueError('Use a file name without folders.')
    if re.search(r'%[0-9A-Fa-f]{2}', name):
        name = unquote(name)
    name = unicodedata.normalize('NFC', name)
    name = re.sub(r'[\\/]+', '-', name)
    name = ''.join(ch for ch in name if unicodedata.category(ch) not in ('Cc', 'Cf'))
    name = ' '.join(name.split())
    stem, dot, suffix = name.rpartition('.')
    if not dot:
        stem, suffix = name, ''
    stem = stem.strip().lstrip('.-').strip()
    suffix = ('.' + suffix.strip()) if dot else ''
    if not stem:
        raise ValueError('Give the file a name.')
    while len((stem + suffix).encode()) > 200:
        stem = stem[:-1].rstrip()
    return stem + suffix


def title_of(filename):
    """A file's title: its name without the suffix, and without a doubled one (.pdf.pdf)."""
    stem = Path(filename).stem
    if Path(stem).suffix.lower() in UPLOAD_SUFFIXES and Path(stem).stem:
        stem = Path(stem).stem
    return stem


def checked_upload(root, entry):
    """One upload's checked name, bytes and extracted text; nothing is saved here."""
    filename = clean_filename(entry.get('filename', ''))
    suffix = Path(filename).suffix.lower()
    if suffix not in UPLOAD_SUFFIXES:
        raise ValueError('Upload Markdown, text, HTML, DOCX, or PDF.')
    content = base64.b64decode(entry.get('content', ''), validate=True)
    if not content or len(content) > blog_library.MAX_BINARY:
        raise ValueError('Upload a nonempty file of at most 10 MiB.')
    text, status, note = blog_library.extract_detail(root, content, suffix)
    if text is not None and len(text.encode()) > blog_library.MAX_TEXT:
        raise ValueError('Extracted text exceeds the shared file limit.')
    title = entry.get('title') or title_of(filename)
    if not isinstance(title, str) or not 1 <= len(title) <= 500:
        raise ValueError('Use a title under 500 characters.')
    return {
        'filename': filename,
        'suffix': suffix,
        'content': content,
        'text': text,
        'status': status,
        'note': note,
        'title': title,
    }


def checked_google(root, entry):
    """A Google Doc link as one more file: read now, saved with the files beside it."""
    if set(entry) != {'google'}:
        raise ValueError('Give either a file or a Google Doc link, not both.')
    import google_intake

    found = google_intake.material(root, entry['google'])
    if len(found['text'].encode()) > blog_library.MAX_TEXT:
        raise ValueError('This Google Doc has more text than one file may hold.')
    tabs = found.get('tabs')
    note, shown = '', found['title']
    if tabs and tabs['only'] is not None:
        # One tab was read, as the address asked. The Doc link reads every tab.
        shown = found['title'] + ' · ' + tabs['read'][0]
        note = (
            f'Only the tab “{tabs["read"][0]}” was read, as its address asks; the Doc has '
            f'{tabs["count"]} tabs. Paste the Doc link instead to read every tab.'
        )
    elif tabs:
        note = (
            f'All {tabs["count"]} tabs were read: '
            + ', '.join('“' + name + '”' for name in tabs['read'][:8])
            + ('…' if len(tabs['read']) > 8 else '')
            + '. Link one tab to read only that tab.'
        )
    try:
        filename = clean_filename(shown + '.md')
    except ValueError:
        filename = 'Google Doc.md'
    return {
        'filename': filename,
        'shown': shown,
        'suffix': '.md',
        'content': found['markdown'].encode(),
        'text': found['text'],
        'status': 'ready',
        'note': note,
        'title': shown,
        'origin': found['link'],
        'link': found['link'],
    }


# Two-part endings under which a site's own name is the third label from the right.
SHARED_SUFFIXES = frozenset({'co', 'com', 'net', 'org', 'gov', 'ac', 'edu', 'ltd', 'plc'})


def _site_of(host):
    """The registrable part of a host, near enough without a public suffix list:
    www.example.com and docs.example.com are example.com; shop.example.co.uk is
    example.co.uk."""
    labels = (host or '').lower().rstrip('.').split('.')
    keep = 3 if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in SHARED_SUFFIXES else 2
    return '.'.join(labels[-keep:])


class LinkScope:
    """Where one added link may go: its own site, such as example.com to www.example.com,
    and nowhere else. The fetch checks the address is public on every hop."""

    def __init__(self, link):
        from urllib.parse import urlsplit

        self.site = _site_of(urlsplit(link).hostname)

    def refuse(self, url, redirected_from=None):
        from urllib.parse import urlsplit

        host = (urlsplit(url).hostname or '').lower()
        if _site_of(host) == self.site:
            return None
        return (
            'That link moves to another site, '
            + (host or 'an unknown address')
            + ', so it was not read. Add that page’s own link instead.'
        )


LINK_WORDS = {
    blog_library.CREDENTIALS: 'Use a public https link without a password or port.',
    blog_library.CREDENTIALS_IN_QUERY: 'Use a public https link without a password or port.',
    blog_library.PRIVATE: 'That link points to a private address, so it cannot be read.',
    blog_library.REDIRECTS: 'That link redirects too many times, so it was not read.',
}


def checked_link(root, entry):
    """A public web page as one more file: read now through the library's fetch (public
    addresses only on every hop, a deadline, redirects kept on its own site), saved like
    an upload beside the files. Reads the network: call it before taking the studio lock."""
    import html
    import re
    from urllib.parse import urlsplit

    link = entry.get('link') if set(entry) == {'link'} else None
    if not isinstance(link, str) or not re.fullmatch(r'https://\S{4,2000}', link.strip()):
        raise ValueError('Use a public https link without a password or port.')
    link = link.strip()
    parts = urlsplit(link)
    try:
        content, origin, kind = blog_library.fetch(link, LinkScope(link))
    except ValueError as error:
        raise ValueError(LINK_WORDS.get(str(error), str(error))) from None
    suffix = '.html' if 'html' in kind else '.txt' if kind.startswith('text/') else ''
    if not suffix:
        raise ValueError('This page has no readable text version. Save it as a file and upload it.')
    if len(content) > blog_library.MAX_BINARY:
        raise ValueError('This page is larger than one file may be.')
    text, status, note = blog_library.extract_detail(root, content, suffix)
    if text is not None and len(text.encode()) > blog_library.MAX_TEXT:
        raise ValueError('This page has more text than one file may hold.')
    found = (
        re.search(rb'<title[^>]*>(.*?)</title>', content, re.I | re.S)
        if suffix == '.html'
        else None
    )
    title = found.group(1).decode('utf-8', 'replace') if found else ''
    title = ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', title)).split())
    title = (title or (parts.netloc + parts.path).rstrip('/'))[:300]
    try:
        filename = clean_filename(title + suffix)
    except ValueError:
        filename = 'Web page' + suffix
    return {
        'filename': filename,
        'shown': title,
        'suffix': suffix,
        'content': content,
        'text': text,
        'status': status,
        'note': note,
        'title': title,
        'origin': origin,
        'link': origin,
    }


def save_upload(root, staging, checked, purpose, author=None, analyze=True, library=None):
    with (
        tempfile.TemporaryDirectory(dir=staging) as temp,
        source_curator.skipping(analyze is False),
    ):
        path = Path(temp) / checked['filename']
        path.write_bytes(checked['content'])
        return studio.source_command(
            root,
            SimpleNamespace(
                action='add',
                name=checked['title'],
                file=str(path),
                content=checked['text'],
                text_file=None,
                origin=checked.get('origin', checked['filename']),
                purpose=purpose if isinstance(purpose, list) else [purpose],
                author=author or None,
                note='Uploaded through the local editorial desk.',
                status=checked['status'],
                library=library,
            ),
        )


# What a files upload may say. `document_library` is Keep in library: a copy of each file
# in the shared Document Library on this computer, beside whatever else is chosen for it.
UPLOAD_FIELDS = frozenset(
    {'operation', 'files', 'purpose', 'keep', 'analyze', 'author', 'kind', 'document_library'}
)


def read_ahead(root, data):
    """Read the links and Google Docs of a files upload before the studio lock is taken,
    so a slow page or Doc never holds the workspace. {position: checked entry}.

    Nothing is fetched for a request `upload_files` will refuse anyway."""
    files = data.get('files')
    if not isinstance(files, list) or len(files) > MAX_UPLOAD_FILES:
        return {}
    if (
        set(data) - UPLOAD_FIELDS
        or data.get('purpose', 'material') not in studio.PURPOSES
        or not isinstance(data.get('keep', False), bool)
    ):
        return {}
    found = {}
    for at, entry in enumerate(files):
        if not isinstance(entry, dict) or 'linkedin' in entry:
            return {}  # An export expands into several entries: read it all under the lock.
        bare = {key: value for key, value in entry.items() if key != 'purpose'}
        if 'link' in entry:
            found[at] = checked_link(root, bare)
        elif 'google' in entry:
            found[at] = checked_google(root, bare)
    return found


def upload_files(root, data, staging, ledger, fingerprint, prepared=None):
    """Several files under one operation. Material is pinned by a run and stays out of
    the reference library and the Team Hub unless the person keeps it. A LinkedIn export
    expands into its About text and its articles, and an author named for the request is
    recorded on every source it saves."""
    import sample_intake

    if set(data) - UPLOAD_FIELDS:
        raise ValueError('Unknown upload field.')
    files = data.get('files')
    if not isinstance(files, list) or not files or len(files) > MAX_UPLOAD_FILES:
        raise ValueError('Upload at most %d files at once, and at least one.' % MAX_UPLOAD_FILES)
    if not isinstance(data.get('keep', False), bool):
        raise ValueError('Choose whether to keep these files in your references.')
    if not isinstance(data.get('document_library', False), bool):
        raise ValueError('Choose Keep in library or Only this blog for these files.')
    purpose = data.get('purpose', 'material')
    if purpose not in studio.PURPOSES:
        raise ValueError('Choose a source purpose.')
    if data.get('keep') and purpose == 'material':
        purpose = 'reference'
    author = studio.checked_author(data['author']) if data.get('author') else None
    kind = data.get('kind') or None
    blog_library.library_fields(root, kind=kind)  # Refused before anything is saved.
    entries = [dict(entry) if isinstance(entry, dict) else {} for entry in files]
    exports = sum('linkedin' in entry for entry in entries)
    if exports > 1:
        raise ValueError('Upload one LinkedIn export at a time.')
    if exports and purpose not in ('voice-sample', 'author-background'):
        # An export's rows are shared writing samples, never material or plain references.
        raise ValueError(
            'Upload a LinkedIn export as writing samples: voice samples or author background.'
        )
    # Each file says what it is for: facts the writing may quote, an example of the kind
    # of post (adds inspiration), or the product's approved messaging (adds messaging).
    checked = []
    for entry in entries:
        role = entry.pop('purpose', 'material')
        if role not in ('material', 'inspiration', 'messaging'):
            raise ValueError(
                'Facts, approved messaging or an example of the kind of post: choose one for each file.'
            )
        if 'linkedin' in entry:
            if role != 'material':
                raise ValueError('A LinkedIn export is writing samples, not an example of a post.')
            # Checked whole before the ledger is written: nothing is half-saved on a refusal.
            for found in sample_intake.checked_linkedin(root, entry, limit=MAX_UPLOAD_FILES - 1):
                found['purposes'] = [found.get('purpose', purpose)]
                checked.append(found)
        else:
            found = (prepared or {}).get(len(checked)) or (
                checked_google
                if 'google' in entry
                else checked_link
                if 'link' in entry
                else checked_upload
            )(root, entry)
            # Only a file sent from this computer is offered to Keep in library.
            found['from_file'] = 'google' not in entry and 'link' not in entry
            found['purposes'] = [purpose] + ([role] if role != 'material' else [])
            # Refused here, before the upload is begun, as `source add` refuses it.
            studio.lone_messaging(found['purposes'], 'Nothing was saved.')
            checked.append(found)
    if len({entry['filename'] for entry in checked}) != len(checked):
        raise ValueError('Upload each file once.')
    studio.write_json(ledger, {'fingerprint': fingerprint, 'state': 'started'})
    rows, receipts, saved = [], [], []
    try:
        for entry in checked:
            chosen = entry.get('purpose', purpose)
            whose = author or entry.get('author')
            # A kept file is a library item: it says where it came from and its kind of post.
            fields = (
                blog_library.library_fields(
                    root,
                    kind=kind,
                    origin_kind='google-doc'
                    if (entry.get('link') or '').startswith('https://docs.google.com/')
                    else 'link'
                    if entry.get('link')
                    else 'upload',
                )
                if chosen != 'material'
                else None
            )
            source = save_upload(
                root,
                staging,
                entry,
                entry['purposes'],
                whose,
                analyze=data.get('analyze', True),
                library=fields,
            )
            saved.append(source['id'])
            if chosen != 'material':
                source = share(root, 'source', source)
                receipts.append(receipt(root, 'Uploaded reference', source, 'source'))
            row = {
                'filename': entry.get('shown', entry['filename']),
                'source': source,
                'state': entry['status'],
                'chars': len(entry['text']) if entry['text'] else 0,
                'note': entry['note'],
                'purpose': chosen,
                'author': whose,
            }
            if entry.get('link'):
                row['link'] = entry['link']
            rows.append(row)
    except BaseException:
        # All or nothing: material saved so far goes, and the same request can be retried.
        if purpose == 'material':
            for ident in saved:
                shutil.rmtree(studio.material(root, ident), ignore_errors=True)
            ledger.unlink(missing_ok=True)
        raise
    if data.get('document_library'):
        # Keep in library, once every file is saved: a local copy for any studio on this
        # computer. It changes nothing about where the file itself is kept or shared, and a
        # library that cannot keep it is said on its row, never in the way of the upload.
        for entry, row in zip(checked, rows, strict=True):
            if entry.get('from_file'):
                row['document_library'] = shared_library.keep_upload(entry, row.get('author'))
    ready = sum(row['state'] == 'ready' for row in rows)
    result = {
        'files': rows,
        'receipts': receipts,
        'state': 'saved',
        'next_step': (
            'Every file has text.'
            if ready == len(rows)
            else '%d of %d files have text; the others need text before a run can read them.'
            % (ready, len(rows))
        ),
    }
    studio.write_json(ledger, {'fingerprint': fingerprint, 'state': 'saved', 'result': result})
    return result


ROLES = {
    'facts': ['material'],
    'example': ['material', 'inspiration'],
    'messaging': ['material', 'messaging'],
}
MARKS = {'example': 'inspiration', 'messaging': 'messaging'}


def source_role(root, data):
    """What a file is for: facts the writing may quote, the product's approved messaging, or
    an example of the kind of post.
    A file uploaded for one blog changes in place; a library item changes in a new
    revision, shared as a reference is. A file a started blog pinned keeps the role that
    blog read it with."""
    if set(data) - {'id', 'role'} or data.get('role') not in ROLES:
        raise ValueError('Choose facts, messaging or example for the file.')
    directory, record = studio.item(root, 'sources', str(data.get('id', '')))
    material = studio.is_material(root, directory, record)
    if not material and 'reference' not in record.get('purposes', []):
        raise ValueError(
            'Only a file or a library reference changes between facts, messaging and example.'
        )
    for _, article in studio.article_records(root):
        if record['id'] in article.get('material', []) or any(
            selected.get('source_id') == record['id'] for selected in article.get('sources', [])
        ):
            raise ValueError(
                'A started blog read this file as '
                + (
                    'an example'
                    if 'inspiration' in record['purposes']
                    else 'approved messaging'
                    if 'messaging' in record['purposes']
                    else 'facts'
                )
                + '; its role stays. Upload it again for a new role.'
            )
    if material:
        purposes = ROLES[data['role']]
    else:
        # A library item keeps its other purposes (a sample stays a sample); only the
        # example or messaging mark moves.
        purposes = [p for p in record['purposes'] if p not in MARKS.values()]
        if data['role'] in MARKS:
            purposes.append(MARKS[data['role']])
    changed = record['purposes'] != purposes
    if changed and not material:
        blog_library.save_revision(directory, record)
        record['revision'] += 1
    if changed:
        record['purposes'] = purposes
        studio.persist(directory, 'sources', record)
    result = {'id': record['id'], 'role': data['role'], 'purposes': record['purposes']}
    if changed and not material:
        shared = share(root, 'source', record)
        result['receipts'] = [receipt(root, 'Library item role', shared, 'source')]
    return result


def uploaded_here(root, ident):
    """Only this computer's upload receipts establish ownership of a new form upload."""
    for path in studio.inside(root, '.uploads').glob('*.json'):
        if path.is_symlink():
            continue
        saved = studio.read_json(path)
        result = saved.get('result') or {}
        sources = [result.get('source')] + [row.get('source') for row in result.get('files', [])]
        if any(isinstance(source, dict) and source.get('id') == ident for source in sources):
            return True
    return False


def source_shared(root, ident):
    from hub_workspace import active

    for path in studio.inside(root, '.desk-receipts').glob('*.json'):
        value = studio.read_json(path)
        if (
            value.get('group') == 'source'
            and value.get('local_id') == ident
            and (
                value.get('hub')
                or value.get('sharing') in ('shared', 'synchronized', 'pending-review')
            )
        ):
            return True
    adapter = active(root)
    if adapter:
        adapter.reload()
        if adapter.state.get('items', {}).get(adapter.key('sources', ident)):
            return True
    from team_workspace import space
    from studio_sync import support

    shared = space(root)
    if shared:
        # A committed shared reference can reach the team through Git history, even
        # when sending decisions is manual. It cannot be made private by moving it.
        directory, _ = studio.item(root, 'sources', ident)
        relative = (
            (directory / 'record.json').resolve().relative_to(shared.repo.resolve()).as_posix()
        )
        if support.passes(shared.repo, 'rev-parse', '--verify', 'HEAD'):
            return bool(
                support.git(shared.repo, 'log', '-1', '--format=%H', 'HEAD', '--', relative)
            )
    return False


def source_keep(root, data, blog=None):
    """Move an unpinned upload without changing its ID, bytes, original or example role.
    `blog` is a desk blog made in the same request that keeps it: its own pin is moved too."""
    if set(data) - {'id', 'keep'} or type(data.get('keep')) is not bool:
        raise ValueError('Choose whether to keep this file in the team library.')
    directory, record = studio.item(root, 'sources', str(data.get('id', '')))
    material = studio.is_material(root, directory, record)
    keep = data['keep']
    if not material and 'reference' not in record.get('purposes', []):
        raise ValueError('Only an uploaded file or a library reference changes where it is kept.')
    if keep == (not material):
        return {'id': record['id'], 'kept': keep}
    for _, article in studio.article_records(root):
        if blog and article.get('id') == blog:
            continue
        if record['id'] in article.get('material', []) or any(
            selected.get('source_id') == record['id'] for selected in article.get('sources', [])
        ):
            where = 'this blog' if material else 'the team library'
            raise ValueError(
                f'A started blog read this file from {where}; it stays there. '
                'Upload it again to change that.'
            )
    if not keep:
        if source_shared(root, record['id']):
            raise ValueError(
                'It is already shared with your team; remove it from the library screen.'
            )
        if record.get('revision') != 1 or not uploaded_here(root, record['id']):
            raise ValueError('Only a new file added on this computer can move out of the library.')
    target = (
        studio.inside(root, 'sources', record['id'])
        if keep
        else studio.material(root, record['id'])
    )
    if target.exists() or target.is_symlink():
        raise ValueError('There is already a saved file in that place; nothing was moved.')
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.rename(target)
    old = 'material' if keep else 'reference'
    new = 'reference' if keep else 'material'
    record['purposes'] = [new if purpose == old else purpose for purpose in record['purposes']]
    if keep:
        record.setdefault(
            'library',
            {
                'origin_kind': 'google-doc'
                if record.get('origin', '').startswith('https://docs.google.com/')
                else 'link'
                if record.get('origin', '').startswith('https://')
                else 'upload'
            },
        )
    try:
        studio.persist(target, 'sources', record)
    except BaseException:
        target.rename(directory)
        raise
    result = {'id': record['id'], 'kept': keep}
    if keep:
        # This is its first library revision; material had no shared library history.
        blog_library.save_revision(target, record)
        shared = share(root, 'source', record)
        result['receipts'] = [receipt(root, 'File kept in the team library', shared, 'source')]
    return result


def upload(root, data, prepared=None):
    if set(data) - {
        'operation',
        'filename',
        'content',
        'title',
        'purpose',
        'author',
        'analyze',
        'files',
        'keep',
        'kind',
        'document_library',
    }:
        raise ValueError('Unknown upload field.')
    if not isinstance(data.get('analyze', True), bool):
        raise ValueError('Choose whether to summarize and tag this upload.')
    if 'files' not in data and data.get('document_library'):
        raise ValueError('Keep in library applies to files sent together as files.')
    operation = data.get('operation', '')
    if not re.fullmatch(r'[a-f0-9]{32}', operation):
        raise ValueError('An upload operation ID is required.')
    staging = studio.inside(root, '.uploads')
    staging.mkdir(mode=0o700, exist_ok=True)
    staging.chmod(0o700)
    ledger = studio.inside(staging, operation + '.json')
    fingerprint = sha(encoded(data))
    if ledger.exists():
        saved = studio.read_json(ledger)
        if saved['fingerprint'] != fingerprint:
            raise ValueError('This operation ID belongs to a different upload.')
        if saved.get('result'):
            return saved['result']
        raise ValueError(
            'This upload has an uncertain result. Inspect retained work before retrying; do not create a duplicate.'
        )
    if 'files' in data:
        return upload_files(root, data, staging, ledger, fingerprint, prepared)
    checked = checked_upload(root, data)
    text, status = checked['text'], checked['status']
    purpose = data.get('purpose', 'reference')
    if purpose not in studio.PURPOSES:
        raise ValueError('Choose a source purpose.')
    if data.get('author'):
        studio.checked_author(data['author'])
    fields = (
        blog_library.library_fields(root, kind=data.get('kind') or None, origin_kind='upload')
        if purpose != 'material'
        else None
    )
    studio.write_json(ledger, {'fingerprint': fingerprint, 'state': 'started'})
    # An unchecked "Summarize and tag" keeps this file's text away from the analysis CLI.
    # An example of the kind of post, or approved messaging, is a kept reference with its
    # mark, as the desk start keeps one.
    source = save_upload(
        root,
        staging,
        checked,
        ['reference', purpose] if purpose in ('inspiration', 'messaging') else purpose,
        data.get('author'),
        data.get('analyze', True),
        library=fields,
    )
    result = {
        'source': share(root, 'source', source) if purpose != 'material' else source,
        'state': status,
        'chars': len(text) if text else 0,
        'note': checked['note'],
        'next_step': 'Source saved. Pending files need extraction before use.'
        if status != 'ready'
        else 'Source saved; attach it only to the blogs that need it.',
    }
    result['receipts'] = (
        [receipt(root, 'Uploaded reference', result['source'], 'source')]
        if purpose != 'material'
        else []
    )
    studio.write_json(ledger, {'fingerprint': fingerprint, 'state': 'saved', 'result': result})
    return result


def memories(root, limit=20, offset=0, query=''):
    from hub_workspace import active

    adapter = active(root)
    from team_workspace import space, memory_list

    if space(root):
        return page(
            [
                row
                for row in memory_list(root)
                if query.casefold() in (row['title'] + ' ' + row['summary']).casefold()
            ],
            limit,
            offset,
        )
    if not adapter:
        return {'items': [], 'total': 0, 'next_step': 'Join a Team Hub to curate shared memory.'}
    graph = adapter.hub.graph()
    rows = []
    for heads in graph['heads'].values():
        for revision in heads:
            record = graph['revisions'][revision]
            if (
                record['kind'] not in ('rule', 'context', 'note', 'decision')
                or record['status'] == 'tombstone'
            ):
                continue
            rows.append(
                {
                    k: record[k]
                    for k in ('item', 'revision', 'title', 'kind', 'scope', 'summary', 'status')
                }
                | {
                    'conflict': len(heads) > 1,
                    'lesson': record['data'].get('lesson'),
                    'focused_workflow': bool(
                        record['data'].get('collection') or record['data'].get('lesson')
                    ),
                    'lesson_status': blog_library.lesson_state(adapter, record)
                    if record['data'].get('lesson')
                    else None,
                }
            )
    rows = [
        r
        for r in rows
        if all(
            term
            in (
                r['title'] + ' ' + r['summary'] + ' ' + r['kind'] + ' ' + r['scope']['key']
            ).casefold()
            for term in query.casefold().split()
        )
    ]
    return page(rows, limit, offset)


class CurationConflict(ValueError):
    """An inspected source changed; the proposal must not be applied implicitly."""


def source_preview(root, ident):
    """Read an already captured project source without adding it to the team library."""
    folder, record = studio.item(root, 'sources', ident)
    path = studio.inside(folder, 'content.md')
    text = ''
    if record['status'] == 'ready' and path.is_file():
        with path.open() as stream:
            text = stream.read(8001)
    return {
        'excerpt': text[:8000],
        'truncated': len(text) > 8000,
        'limitation': 'Saved local capture; no links were fetched.'
        if text
        else 'This source needs readable text before it can be used.',
    }


def source_detail(root, ident, location='local'):
    if location not in ('local', 'hub'):
        raise ValueError('Choose a local or shared source.')
    from hub_workspace import active

    adapter = active(root)
    rows = blog_library.source_rows(root)
    selected = next((r for r in rows if r['id'] == ident and r['location'] == location), None)
    # A refreshed shared head can replace the local catalog row. Reload shows
    # that head for comparison; the changed selection invalidates the old form.
    if not selected and location == 'local' and adapter:
        binding = adapter.state['items'].get('sources/' + ident, {})
        selected = next(
            (r for r in rows if r['id'] == binding.get('item') and r['location'] == 'hub'), None
        )
    if not selected and location == 'hub' and adapter:
        # The catalog suppresses a shared row when a local checkout represents
        # it. Explicit shared-form inspection still reads that exact shared head.
        try:
            saved = adapter.hub.read(ident)
        except HubError as exc:
            raise CurationConflict(
                'This shared reference changed or has competing revisions. Compare them in chat before editing.'
            ) from exc
        shared = saved['record']
        if shared['kind'] == 'source' and shared['status'] != 'tombstone':
            selected = {
                'id': ident,
                'location': 'hub',
                'record': dict(
                    shared['data'].get('studio', {}),
                    name=shared['title'],
                    revision=shared['revision'],
                ),
                'body': Path(saved['paths']['BODY.md']).read_bytes(),
                'binding': {'item': ident, 'revision': shared['revision']},
            }
    if not selected:
        raise CurationConflict(
            'This reference changed or is no longer available. Reload the library before editing it.'
        )
    binding = selected.get('binding', {})
    local_versions = []
    if adapter and binding:
        for key, saved in sorted(adapter.state['items'].items()):
            if key.startswith('sources/') and saved['item'] == binding['item']:
                _, local = studio.item(root, 'sources', key.split('/', 1)[1])
                local_versions.append({'key': key, 'record': local, 'binding': saved})
    expected = sha(
        encoded(
            {
                'id': selected['id'],
                'location': selected['location'],
                'record': selected['record'],
                'binding': binding,
                'hub': adapter.hub.id if adapter else None,
                'local_versions': local_versions,
            }
        )
    )
    location = selected['location']
    record = selected['record']
    text = (
        selected.get('body', b'').decode()
        if location == 'hub'
        else selected['path'].read_text()
        if selected['path'].is_file()
        else ''
    )
    return {
        'record': record,
        'id': selected['id'],
        'expected': expected,
        'excerpt': text[:8000],
        'truncated': len(text) > 8000,
        'location': location,
        'limitation': 'Pending extraction; no source text was read.'
        if record['status'] != 'ready'
        else 'Selected saved source; historical facts need current verification.',
    }


def manuscript_preview(paths):
    for name in ('DRAFT.md', 'OUTLINE.md', 'BRIEF.md', 'ORIGINAL.md'):
        path = paths.get(name)
        if path and Path(path).is_file():
            with Path(path).open('rb') as stream:
                text = stream.read(16001)
            return {
                'kind': name.removesuffix('.md').lower(),
                'text': text[:16000].decode('utf-8', errors='replace'),
                'truncated': len(text) > 16000,
            }
    return {'kind': None, 'text': '', 'truncated': False}


def article_view(
    ident, record, location, preview, reviews, conflict=False, shared_newer=False, on_desk=False
):
    stage = editorial.row(record, ident, location, conflict=conflict)
    stop = record.get('stop_point', 'draft')
    question = record.get('pending_question')
    stale = [name for name, review in reviews.items() if review['status'] == 'stale']
    unavailable = [
        name for name, review in reviews.items() if review['status'] in ('unavailable', 'failed')
    ]
    reached = stop in ('brief', 'outline', 'draft') and preview['kind'] == stop
    state, blocker, label, request = (
        stage['stage'],
        '',
        'Continue in chat',
        'Show the saved work and help me choose the next step.',
    )
    if conflict:
        state, blocker, label = (
            'conflict',
            'Competing shared revisions need comparison before resuming or editing.',
            'Compare revisions in chat',
        )
        request = 'Compare competing Hub revisions before resuming or editing this blog.'
    elif shared_newer:
        state, blocker, label = (
            'shared-newer',
            'A newer shared revision exists. Compare it with local work before continuing.',
            'Compare shared changes in chat',
        )
        request = 'Compare the newer shared revision with my local work before making changes.'
    elif stage['decision_stale']:
        state, blocker, label = (
            'review',
            'The manuscript changed after the recorded ready or published decision. That decision is no longer current.',
            'Inspect changed draft in chat',
        )
        request = 'Show what needs a new review after the manuscript changed; do not renew readiness or publication automatically.'
    elif question:
        state, blocker, label = (
            'waiting',
            str(question)[:2000],
            'Answer the waiting question in chat',
        )
        request = 'Show the waiting question and help me answer it.'
    elif reached:
        state, label = 'stop-reached', 'Inspect saved ' + stop + ' in chat'
        request = (
            'Show the saved '
            + stop
            + ' and its available follow-ups; do not advance beyond my requested stop.'
        )
    elif stale:
        blocker, label = (
            'Saved reviews are stale: ' + ', '.join(stale) + '.',
            'Inspect stale reviews in chat',
        )
        request = 'Show the stale reviews and their affected inputs before rerunning any checks.'
    elif unavailable:
        blocker, label = (
            'Some checks need attention: ' + ', '.join(unavailable) + '.',
            'Inspect review coverage in chat',
        )
        request = 'Show unavailable or failed checks and the missing evidence or access.'
    elif not preview['text']:
        state, label = 'empty', 'Plan this blog in chat'
        request = 'Help me gather the missing material for the requested writing step.'
    elif stage['stage'] == 'ready':
        label = 'Inspect ready blog in chat'
        request = 'Show the saved draft and review coverage; publication remains a separate explicit choice.'
    elif preview['kind'] == 'draft':
        label = 'Review draft in chat'
        request = 'Show the current draft and review coverage, then help me choose the next review.'
    elif preview['kind'] == 'outline':
        label = 'Continue outline in chat'
        request = 'Show this outline and help me choose the next step.'
    command = (
        'Use Blog Studio. '
        + ('Inspect shared blog ' if location == 'hub' else 'Continue blog ')
        + ident
        + '. '
        + request
    )
    command += ' Keep the requested stopping point (' + stop + ') unless I explicitly change it.'
    return {
        'id': ident,
        'location': location,
        'state': state,
        'stage': stage['stage'],
        'stop_point': stop,
        'stop_reached': reached,
        # On the writing desk: no requested stop or chat step, and Open on the desk.
        'on_desk': on_desk,
        'blocker': blocker,
        'decision_stale': stage['decision_stale'],
        'conflict': conflict,
        'shared_newer': shared_newer,
        'google': editorial.doc_link(record),
        'google_observation': 'Saved link only; Google access and document freshness are checked in chat.'
        if editorial.doc_link(record)
        else 'No saved Google Doc link. Keep writing in chat; Google access can be checked there.',
        'reviews': [
            {
                'check': name,
                'status': review['status'],
                'checked_at': review.get('checked_at'),
                'detail': review.get('detail')
                or ('Inputs changed since this review.' if review['status'] == 'stale' else ''),
            }
            for name, review in reviews.items()
        ],
        'next_action': {'label': label, 'command': command},
        'preview': preview,
    }


def detail(root, ident, location='local', revision=None):
    if location not in ('local', 'hub'):
        raise ValueError('Choose a local or shared blog.')
    from hub_workspace import active

    adapter = active(root)
    if location == 'hub':
        if not adapter:
            raise ValueError('Select a Hub.')
        graph = adapter.hub.graph()
        heads = graph['heads'].get(ident, [])
        if not heads:
            raise ValueError('Choose an available shared blog.')
        selected = revision or heads[-1]
        if selected not in heads:
            raise ValueError(
                'This shared blog changed. Reload before inspecting its current revision.'
            )
        saved = adapter.hub.read(ident, selected)
        shared = saved['record']
        if shared['kind'] != 'article' or shared['status'] == 'tombstone':
            raise ValueError('Choose a shared blog.')
        record = dict(shared['data'].get('studio', {}), title=shared['title'])
        paths = {
            name.removeprefix('artifacts/'): path
            for name, path in saved['paths'].items()
            if name.startswith('artifacts/')
        }
        preview = manuscript_preview(paths)
        reviews = {
            name: {
                'status': 'needs-local-check' if value['status'] == 'current' else value['status'],
                'checked_at': value.get('checked_at'),
                'detail': 'Shared review snapshot; resume in chat to verify current local inputs.',
            }
            for name, value in record.get('reviews', {}).items()
        }
        return {
            'record': record,
            'title': record['title'],
            'location': 'hub',
            'revision': selected,
            'assets': {},
            'history': [],
            'sources': shared.get('dependencies', [])[:20],
            'view': article_view(
                ident,
                record,
                location,
                preview,
                reviews,
                conflict=len(heads) > 1,
                on_desk=record.get('flow') == 'desk',
            ),
        }
    directory, record = studio.item(root, 'articles', ident)
    paths = {
        name: studio.inside(directory, name)
        for name in ('DRAFT.md', 'OUTLINE.md', 'BRIEF.md', 'ORIGINAL.md')
    }
    preview = manuscript_preview(paths)
    current = dict(
        record,
        artifact_hashes={
            **record.get('artifact_hashes', {}),
            'draft': studio.artifact_fingerprint(directory, 'DRAFT.md'),
        },
    )
    binding = adapter.state['items'].get('articles/' + ident, {}) if adapter else {}
    heads = adapter.hub.graph()['heads'].get(binding.get('item'), []) if binding else []
    history = studio.inside(directory, 'history')
    return {
        'record': record,
        'title': record['title'],
        'expected': sha(studio.record_bytes(directory, 'articles')),
        'assets': editorial.derived_status(root, directory, record),
        'location': 'local',
        'sources': record.get('sources', [])[:20],
        'history': [
            p.name for p in sorted(history.iterdir(), key=lambda p: p.name, reverse=True)[:10]
        ]
        if history.is_dir()
        else [],
        'view': article_view(
            ident,
            current,
            location,
            preview,
            studio.freshness(root, directory, record),
            conflict=len(heads) > 1,
            shared_newer=bool(binding and binding.get('revision') not in heads),
            on_desk=(directory / 'desk' / 'draft.json').is_file(),
        ),
    }


def finding_detail(root, ident, key, location='local'):
    if location not in ('local', 'hub'):
        raise ValueError('Choose a local or shared finding.')
    result = editorial.inbox(
        root,
        article_id=ident if location == 'local' else None,
        shared_id=ident if location == 'hub' else None,
        query=key,
    )
    finding = next(
        (entry for entry in result['items'] if entry['id'] == ident and entry['key'] == key), None
    )
    if not finding:
        raise ValueError('This finding changed or is no longer available. Reload the inbox.')
    article = detail(root, ident, location)
    evidence = []
    if location == 'local' and finding['kind'] == 'claim evidence':
        directory, _ = studio.item(root, 'articles', ident)
        saved = studio.read_json(studio.inside(directory, 'derived/evidence.json'))
        claim = next(
            (
                entry
                for entry in saved.get('content', {}).get('claims', [])
                if entry['claim'] == finding['finding']['message']
                and entry['start'] == finding.get('claim_start')
            ),
            None,
        )
        if claim:
            evidence = claim.get('citations', [])[:10]
    command = (
        'Use Blog Studio. '
        + ('Inspect shared blog ' if location == 'hub' else 'Continue blog ')
        + ident
        + '. Show the '
        + finding['kind']
        + ' finding '
        + key
        + ' and its evidence before making changes. Keep the requested stopping point ('
        + article['view']['stop_point']
        + ').'
    )
    return {'article': article, 'finding': finding, 'evidence': evidence, 'command': command}


def memory_detail(root, ident, revision=None):
    from hub_workspace import active

    adapter = active(root)
    from team_workspace import space, memory_detail as team_memory_detail

    if space(root):
        return team_memory_detail(root, ident, revision)
    if not adapter:
        raise ValueError('Select a Hub.')
    saved = adapter.hub.read(ident, revision)
    record = saved['record']
    if record['kind'] not in ('note', 'context', 'rule', 'decision'):
        raise ValueError('Choose a memory.')
    heads = adapter.hub.graph()['heads'].get(ident, [])
    focused = bool(record['data'].get('collection') or record['data'].get('lesson'))
    reason = ''
    command = 'Use Blog Studio. Inspect team memory ' + ident + '.'
    if record['data'].get('collection'):
        reason = 'Collection settings are read-only here. Manage this collection in chat.'
        command = 'Use Blog Studio. Show collection ' + ident + ' and help me manage its settings.'
    elif record['data'].get('lesson'):
        reason = 'Candidate lessons are read-only here. Review or promote this lesson in chat.'
        command = (
            'Use Blog Studio. Review candidate lesson ' + ident + ' before changing team guidance.'
        )
    elif record['kind'] == 'decision':
        reason = (
            'Decisions are read-only here. Inspect the decision and discuss a follow-up in chat.'
        )
    elif heads != [record['revision']]:
        reason = 'This memory has changed or has competing revisions. Compare them in chat before editing.'
    body = Path(saved['paths']['BODY.md']).read_text()
    return {
        'record': {k: record[k] for k in ('item', 'revision', 'kind', 'title', 'scope')},
        'focused_workflow': focused,
        'editable': not bool(reason),
        'read_only_reason': reason,
        'continuation': command,
        'body': body[:16000],
        'truncated': len(body) > 16000,
    }


def import_operation(root, data):
    operation = data.get('operation', '')
    if not isinstance(operation, str) or not re.fullmatch(r'[a-f0-9]{32}', operation):
        raise ValueError('An import operation ID is required.')
    ledger = studio.inside(root, '.desk-imports', operation + '.json')
    fingerprint = sha(encoded(data))
    saved = studio.read_json(ledger) if ledger.exists() else None
    if saved and saved['fingerprint'] != fingerprint:
        raise ValueError('This operation belongs to a different import request.')
    return ledger, fingerprint, saved


IMPORT_SUFFIXES = ('.md', '.txt', '.html', '.htm', '.docx', '.pdf')


def library_preview_state(root, ident):
    if not isinstance(ident, str) or not re.fullmatch(r'[a-f0-9]{32}', ident):
        raise ValueError('Choose a saved import preview.')
    path = studio.inside(root, '.library', ident + '.json')
    if not path.is_file():
        raise ValueError('This saved preview is no longer available. Preview the source again.')
    manifest = studio.read_json(path)
    # A new collection stays a draft inside its preview until the first import saves it.
    draft = manifest.get('pending_collection')
    config = draft or blog_library.collections(root).get(manifest['collection'])
    if not config:
        raise ValueError(
            'This preview belongs to a collection that is no longer available. Preview it again.'
        )
    results = manifest['results']
    counts = {
        key: sum(v['status'] == key for v in results.values())
        for key in ('imported', 'updated', 'unchanged', 'failed')
    }
    counts['pending_extraction'] = sum(v.get('extraction') == 'pending' for v in results.values())
    return {
        'preview': ident,
        'collection': config['name'],
        'type': config['type'],
        'scope': config.get('scope'),
        'saved_collection': not draft,
        'coverage_note': {
            'archive': 'Links from this page only. Other archive pages have not been followed.',
            'feed': 'Posts listed in this feed only. Older posts may be missing.',
            'sitemap': 'URLs in this sitemap only. Nested sitemap indexes are not expanded.',
            'urls': 'The post links you supplied.',
            'folder': 'The supported files in the selected folder.',
            'export': 'The posts in the selected JSON export.',
        }[config['type']],
        'expected': sha(encoded([manifest, config])),
        'candidates': len(manifest['candidates']),
        'completed': len(results),
        'remaining': len(manifest['candidates']) - len(results),
        'counts': counts,
        'expected_bytes': sum(v.get('expected_bytes', 0) for v in manifest['candidates']),
        'network_bytes': 'unknown until fetched'
        if config['type'] not in ('folder', 'export')
        else None,
        'excluded': manifest['excluded'][:20],
        'discovery_limited': manifest['discovery_limited'],
        'posts': [
            {
                'key': sha(entry['identity'].encode())[:32],
                'title': entry.get('title')
                or entry.get('label')
                or entry.get('url')
                or Path(entry.get('file', '')).name
                or 'Untitled post',
                'url': entry.get('url'),
                'author': entry.get('author'),
                'status': results.get(entry['identity'], {}).get('status', 'pending'),
            }
            for entry in manifest['candidates']
        ],
        'selected': manifest.get('desk_selected', []),
        'failures': [v['reason'] for v in results.values() if v['status'] == 'failed'][:20],
    }


def stage_selection(root, operation, kind, data):
    """Copy the files chosen in the browser into this operation's private staging folder."""
    files = (
        data.get('files')
        if kind == 'folder'
        else [{'path': 'export.json', 'content': data.get('export')}]
    )
    if not isinstance(files, list) or not 1 <= len(files) <= blog_library.MAX_POSTS:
        raise ValueError('Select 1–500 supported files.')
    allowed = ('.json',) if kind == 'export' else IMPORT_SUFFIXES
    decoded, paths, size = [], set(), 0
    for file in files:
        if not isinstance(file, dict) or set(file) != {'path', 'content'}:
            raise ValueError('Choose files with a relative path and content.')
        name = file['path']
        if (
            not isinstance(name, str)
            or len(name) > 500
            or '\\' in name
            or '\x00' in name
            or name.startswith('/')
            or any(p.startswith('.') or not p for p in name.split('/'))
            or len(name.split('/')) > 12
            or name in paths
        ):
            raise ValueError(
                'Selected files need unique relative paths without hidden or parent folders.'
            )
        if Path(name).suffix.lower() not in allowed:
            raise ValueError(
                'Choose Markdown, text, HTML, DOCX or PDF files; exports must be JSON.'
            )
        content = base64.b64decode(file['content'], validate=True)
        size += len(content)
        if not content or size > blog_library.MAX_BINARY:
            raise ValueError(
                'Select nonempty files totaling at most 10 MiB. Use a smaller folder or import a larger local folder in chat.'
            )
        paths.add(name)
        decoded.append((name, content))
    base = studio.inside(root, '.library', 'desk-inputs', operation)
    if base.is_dir() and not base.is_symlink():
        shutil.rmtree(base)  # A repeated request restages the same selection.
    for name, content in decoded:
        studio.atomic(studio.inside(base, *name.split('/')), content)
    return base if kind == 'folder' else base / 'export.json'


def desk_staged(root, path):
    """True for a copy this desk staged itself; only such a copy may be replaced by a new selection."""
    if not path:
        return False
    staging = studio.inside(root, '.library', 'desk-inputs').resolve()
    resolved = Path(path).resolve()
    return resolved != staging and resolved.is_relative_to(staging)


def discard_staged(root, path, keep):
    """Remove a superseded staged copy. Never touches anything outside the desk's staging folder."""
    if not desk_staged(root, path):
        return
    staging = studio.inside(root, '.library', 'desk-inputs').resolve()
    top = staging / Path(path).resolve().relative_to(staging).parts[0]
    if top != keep.resolve() and top.is_dir() and not top.is_symlink():
        shutil.rmtree(top)


def name_owner(root, name):
    """(key, free) for a collection name.

    A name is free when no collection uses it, or when the collection that uses it was set
    up in this workspace and has no saved posts; that empty collection's key is then reused
    instead of adding a duplicate. A teammate's shared collection keeps its name even while
    it looks empty here: this workspace may simply not have refreshed their posts yet.
    """
    wanted = str(name).strip().casefold()
    matches = [
        c
        for c in blog_library.collections(root).values()
        if str(c['name']).strip().casefold() == wanted
    ]
    if not matches:
        return None, True
    mine = blog_library.local_config(root)['collections']
    empty_here = all(
        c['key'] in mine and not blog_library.imported_count(root, c['key']) for c in matches
    )
    return matches[0]['key'], empty_here


def refresh_selection(root, operation, collection, data):
    """Give a folder/export collection chosen in the desk a new selection under the same collection."""
    config = blog_library.collections(root)[collection]
    kind = config['type']
    if kind not in ('folder', 'export') or ('files' in data) != (kind == 'folder'):
        raise ValueError(
            'Choose a folder for a folder collection, or a JSON file for an export collection.'
        )
    previous = config.get('local_path')
    if previous and not desk_staged(root, previous):
        raise ValueError(
            'This collection reads a folder on this computer directly. Refresh it without choosing files.'
        )
    staged = stage_selection(root, operation, kind, data)
    blog_library.locate(root, collection, str(staged))
    return previous


def collection_rows(root):
    rows = []
    for config in blog_library.collections(root).values():
        local = config.get('local_path')
        row = {k: v for k, v in config.items() if k != 'local_path'}
        # A desk-staged or not-yet-located folder/export can be refreshed with a new selection.
        row['refresh_files'] = config['type'] in ('folder', 'export') and (
            not local or desk_staged(root, local)
        )
        rows.append(row)
    return {'items': rows}


def library_preview(root, data):
    """Explicit source selection; stage only browser-selected files, then reuse CLI discovery.

    A new collection is validated and discovered first. It is saved and shared only when
    its first posts are imported, so a failed or abandoned preview leaves no collection.
    """
    if set(data) - {
        'operation',
        'collection',
        'name',
        'type',
        'files',
        'export',
        'url',
        'scope',
        'discovery_scope',
    }:
        raise ValueError('Unknown import preview field.')
    ledger, fingerprint, saved = import_operation(root, data)
    if saved and saved.get('preview'):
        return library_preview_state(root, saved['preview'])
    operation = data['operation']
    staging = studio.inside(root, '.library', 'desk-inputs', operation)
    collection, draft, superseded = data.get('collection'), None, None
    try:
        if collection:
            if set(data) - {'operation', 'collection', 'files', 'export'}:
                raise ValueError('Choose an existing collection or a new source.')
            if collection not in blog_library.collections(root):
                raise ValueError('Choose a configured collection.')
            if 'files' in data or 'export' in data:
                superseded = refresh_selection(root, operation, collection, data)
        else:
            kind = data.get('type')
            if kind not in ('folder', 'export', 'archive', 'feed', 'sitemap', 'urls'):
                raise ValueError('Choose a folder, website, feed, sitemap, links, or JSON export.')
            owner, free = name_owner(root, data.get('name'))
            if not free:
                raise ValueError(
                    'A collection already has that name. Choose Refresh an existing collection or use a different name.'
                )
            collection = owner or 'desk-' + operation
            config = {'key': collection, 'name': data.get('name'), 'type': kind}
            if kind in ('folder', 'export'):
                config['path'] = str(stage_selection(root, operation, kind, data))
            else:
                config.update(
                    url=data.get('url'),
                    scope=data.get('scope'),
                    discovery_scope=data.get('discovery_scope'),
                )
                if kind == 'urls':
                    config['urls'] = [
                        u.strip() for u in str(data.get('url') or '').splitlines() if u.strip()
                    ]
            draft = blog_library.normalize(root, config)
        studio.write_json(ledger, {'fingerprint': fingerprint, 'collection': collection})
        result = blog_library.preview(root, collection, reader=blog_library.fetch, config=draft)
    except Exception:
        # No collection was saved. Drop this operation's staged copy unless a saved collection now reads it.
        if not data.get('collection') and staging.is_dir() and not staging.is_symlink():
            shutil.rmtree(staging, ignore_errors=True)
        raise
    studio.write_json(
        ledger, {'fingerprint': fingerprint, 'collection': collection, 'preview': result['preview']}
    )
    studio.write_json(
        studio.inside(root, '.desk-imports', 'current.json'), {'preview': result['preview']}
    )
    if superseded:
        discard_staged(root, superseded, keep=staging)
    return library_preview_state(root, result['preview'])


def library_import(root, data):
    required = {'operation', 'preview', 'expected', 'confirm', 'retry', 'selected'}
    if (
        set(data) - {'analyze'} != required
        or data['confirm'] is not True
        or not isinstance(data['retry'], bool)
        or not isinstance(data.get('analyze', True), bool)
    ):
        raise ValueError('Review the preview, then explicitly choose Import or Retry failed posts.')
    ledger, fingerprint, saved = import_operation(root, data)
    if saved and saved.get('result'):
        return saved['result']
    current = library_preview_state(root, data['preview'])
    if current['expected'] != data['expected']:
        raise ValueError(
            'This preview changed. Reload the saved preview before continuing; retained posts are safe.'
        )
    chosen = data['selected']
    known = {post['key']: post['status'] for post in current['posts']}
    if (
        not isinstance(chosen, list)
        or not chosen
        or len(chosen) > blog_library.MAX_POSTS
        or any(not isinstance(key, str) or key not in known for key in chosen)
        or len(set(chosen)) != len(chosen)
    ):
        raise ValueError('Check the posts you want to import from this preview.')
    eligible = 'failed' if data['retry'] else 'pending'
    if not any(known[key] == eligible for key in chosen):
        raise ValueError(
            'Select failed posts to retry.'
            if data['retry']
            else 'Select posts that have not been imported yet.'
        )
    path = studio.inside(root, '.library', data['preview'] + '.json')
    manifest = studio.read_json(path)
    manifest['desk_selected'] = chosen
    studio.write_json(ledger, {'fingerprint': fingerprint, 'state': 'started'})
    studio.write_json(path, manifest)
    identities = [
        entry['identity']
        for entry in manifest['candidates']
        if sha(entry['identity'].encode())[:32] in chosen
    ]
    # analyze=False is the author's unchecked "Summarize and tag" for this batch.
    result = blog_library.import_batch(
        root,
        data['preview'],
        limit=25,
        retry=data['retry'],
        reader=blog_library.fetch,
        selected=identities,
        analyze=data.get('analyze', True),
    )
    state = library_preview_state(root, data['preview'])
    sync = result.get('hub_sync', {'status': 'local-only'})
    state['sharing'] = sync.get('status', 'local-saved-not-shared')
    state['sharing_message'] = SHARING_MESSAGES.get(
        state['sharing'], 'Saved locally; Hub sync needs attention. Retry Hub sync in chat.'
    )
    studio.write_json(ledger, {'fingerprint': fingerprint, 'state': 'saved', 'result': state})
    return state


def voice_links_route(root, route, data):
    """Published posts from a list of links, through the library import, as voice samples
    or style samples."""
    import voice_links

    if route == 'voice-links-preview':
        if set(data) - {'text', 'author', 'site', 'purpose'}:
            raise ValueError('Unknown voice import field.')
        return voice_links.preview(root, data)
    if not isinstance(data.get('expected'), str):
        raise ValueError('Check the links before importing them.')
    result = voice_links.run(root, data, reader=blog_library.fetch)
    sync = result.get('hub_sync', {'status': 'local-only'})
    result['sharing'] = sync.get('status', 'local-saved-not-shared')
    result['sharing_message'] = SHARING_MESSAGES.get(
        result['sharing'], 'Saved locally; Hub sync needs attention. Retry Hub sync in chat.'
    )
    return result


def curation_changes(record, values):
    """The posted curation fields whose value differs from the inspected reference."""
    library = record.get('library') or {}
    current = {
        'curation': library.get('curation', 'active'),
        'topics': library.get('topics', []),
        'products': library.get('products', []),
        'note': record.get('note') or '',
        'author': record.get('author') or '',
    }
    if isinstance(values.get('author'), str):
        values = {**values, 'author': values['author'].strip()}
    return {
        key: value for key, value in values.items() if key not in current or value != current[key]
    }


def curate_source(root, adapter, route, data):
    """One reference's curation or analysis, checked against the version the form showed
    and, for a Team Hub reference, the current shared head."""
    if not isinstance(data.get('expected'), str) or not re.fullmatch(
        r'[a-f0-9]{64}', data['expected']
    ):
        raise CurationConflict('Reload this reference before saving curation.')
    if adapter:
        adapter = authorize_write(root)  # Resolve current selection under the workspace lock.
        if not adapter or not adapter.hub.refresh().get('fresh'):
            raise HubError(
                'Current Hub state could not be verified. Your proposed curation is retained; check access before retrying.'
            )
    current = source_detail(root, data['id'], data.get('location', 'local'))
    if current['expected'] != data['expected']:
        raise CurationConflict(
            'This reference changed. Reload and compare before explicitly resubmitting your proposed curation.'
        )
    values = {k: v for k, v in data.items() if k not in ('id', 'confirmed', 'location', 'expected')}
    if route == 'curate':
        values = curation_changes(current['record'], values)
        if not values:
            return dict(UNCHANGED, id=current['id'])  # Before any checkout, revision or share.
    if values.get('curation') == 'retired' and data.get('confirmed') is not True:
        raise ValueError('Confirm retirement; earlier snapshots remain in Git history.')
    ident = current['id']
    if current['location'] == 'hub':
        if not adapter:
            raise ValueError('Select a Hub.')
        # Existing unshared local edits must be reconciled in chat, not
        # overwritten by a form displaying the shared version.
        for key, saved in adapter.state['items'].items():
            if key.startswith('sources/') and saved['item'] == ident:
                payload = adapter._payload('sources', key.split('/', 1)[1], read_only=True)[0]
                if sha(encoded(payload)) != saved['fingerprint']:
                    raise CurationConflict(
                        'This reference has unshared local edits. Compare them in chat before changing the shared reference.'
                    )
        ident = adapter._checkout(ident)
    if route == 'analyze':
        return source_curator.retry(root, [ident])
    result = share(root, 'source', blog_library.curate(root, ident, values))
    return {**result, 'receipts': [receipt(root, 'Reference curation', result, 'source')]}


def clarify_author(root, adapter, route, data):
    """Create voices for every author's suggestions, decided by the person. Same person names
    every post of one author group by a suggested fuller name, one reference at a time through
    the curation path, after checking the group is as the sheet showed it. Different person
    keeps the two apart and stops suggesting them."""
    import library_add

    if route == 'library-author-different':
        if set(data) != {'author', 'others'}:
            raise ValueError('Name the author and the names they are not.')
        library_add.mark_different(root, data['author'], data['others'])
        return library_add.authors(root)
    if set(data) != {'author', 'into', 'expected'}:
        raise ValueError('Name the author, who they are, and the version shown.')
    group, into = library_add.same_person(root, data['author'], data['into'], data['expected'])
    changed, receipts = 0, []
    for row in group['rows']:
        try:
            current = source_detail(root, row['id'], row['location'])
            result = curate_source(
                root,
                adapter,
                'curate',
                {
                    'id': row['id'],
                    'location': row['location'],
                    'expected': current['expected'],
                    'author': into,
                },
            )
        except (ValueError, HubError, OSError) as error:
            # Say how far it got, whatever stopped it; the renamed posts keep their new name.
            words = '%d of %d posts now name %s. %s' % (changed, len(group['rows']), into, error)
            raise (type(error) if isinstance(error, (ValueError, HubError)) else ValueError)(
                words
            ) from None
        changed += 1
        receipts += result.get('receipts', [])
    return {**library_add.authors(root), 'changed': changed, 'receipts': receipts}


def _dispatch(root, route, data):
    if route == 'refresh':
        if data:
            raise ValueError('Refresh takes no fields.')
        from hub_workspace import active

        adapter = active(root)
        if not adapter:
            raise ValueError('Select a Team Hub to refresh shared work.')
        result = (
            adapter.hub.refresh()
        )  # Existing read, identity, privacy and immutable-history checks.
        if not result.get('fresh'):
            raise TransportError(
                'Hub refresh could not verify current shared work. Check connectivity and GitHub access; saved content is preserved.'
            )
        return result
    if route == 'blog-delete':
        # It stops the blog's job and waits for it to end, so it takes the lock itself.
        import blog_delete

        return blog_delete.delete(root, data)
    # A page or Google Doc added to a files upload is read before the lock is taken.
    prepared = read_ahead(root, data) if route == 'upload' else None
    with studio.locked(root):
        if route == 'run-settings':
            from blog_runner import settings

            return settings(root, data)
        if route == 'blog-restore':
            import blog_delete

            return blog_delete.restore(root, data)
        adapter = authorize_write(root)
        if route == 'google-open':
            import blog_runner
            import google_handoff

            if data.get('confirmed') is not True:
                raise ValueError('Confirm making a private Google Doc first.')
            try:
                blog_runner.guard(root, data['id'], data.get('expected'), page=True)
            except ValueError as error:
                raise google_handoff.Conflict(str(error)) from None
            return google_handoff.open_as_doc(root, data['id'])
        if route == 'desk-google-open':
            # A private Google Doc of a blog on the writing desk, against the desk shown.
            import desk_jobs
            import google_handoff

            if set(data) - {'id', 'expected', 'confirmed'} or not isinstance(data.get('id'), str):
                raise ValueError('This request has fields the page does not take.')
            if data.get('confirmed') is not True:
                raise ValueError('Confirm making a private Google Doc first.')
            if data.get('expected') != desk_jobs.expected(root, data['id']):
                raise google_handoff.Conflict(
                    'This blog changed. Reload it before making its Google Doc.'
                )
            return google_handoff.open_as_doc(root, data['id'], desk=True)
        if route == 'google-copy':
            import google_copy

            return google_copy.copy(root, data)
        if route in ('google-preview', 'google-start'):
            import google_intake

            return (google_intake.preview if route == 'google-preview' else google_intake.start)(
                root, data
            )
        if route == 'tool-action':
            from advanced_tools import dispatch as tool_dispatch

            result = tool_dispatch(root, data)
            if data.get('action') == 'source-purpose':
                # Shared the way an uploaded reference is, once it actually changed.
                result['receipts'] = []
                if result['changed']:
                    _, record = studio.item(root, 'sources', result['source'])
                    shared = share(root, 'source', record)
                    result['receipts'] = [receipt(root, 'Sample source', shared, 'source')]
            elif result.get('profile') and data.get('action') in (
                'profile-save',
                'profile-retire',
                'job-apply',
            ):
                _, record = studio.item(root, 'profiles', result['profile'])
                shared = share(root, 'profile', record)
                result['receipts'] = [receipt(root, 'Voice profile', shared, 'profile')]
            elif result.get('id') and data.get('action') in (
                'restore',
                'interview-start',
                'interview-answer',
                'voice-apply',
                'job-apply',
                'variant-save',
                'google-accept',
            ):
                _, record = studio.item(root, 'articles', result['id'])
                shared = share(root, 'article', record)
                result['receipts'] = [receipt(root, 'Blog Studio tool', shared, 'article')]
            return result
        if route.startswith('editor-'):
            import manuscript_editor

            return manuscript_editor.dispatch(root, route[7:], data)
        if route.startswith('desk-'):
            import desk

            return desk.dispatch(root, route[5:], data)
        if route in ('geo-report-desk', 'geo-report-google-send'):
            return report_route(root, route, data)
        if route.startswith('run-'):
            from blog_runner import dispatch as run_dispatch

            return run_dispatch(root, route[4:], data)
        if route == 'library-preview':
            return library_preview(root, data)
        if route == 'library-import':
            return library_import(root, data)
        if route in ('voice-links-preview', 'voice-links-import'):
            return voice_links_route(root, route, data)
        if route.startswith('library-add') or route in ('library-selection', 'library-voices'):
            import library_add

            return library_add.route(root, route, data)
        if route == 'retry-sync':
            return retry_receipt(root, adapter, data)
        if route == 'upload':
            return upload(root, data, prepared)
        if route == shared_library.TAKE:
            # Chosen revisions become files for one blog, as uploaded files are.
            return shared_library.take(root, data)
        if route == 'source-role':
            return source_role(root, data)
        if route == 'schedule':
            if not data.get('expected'):
                raise ValueError('Reload this blog before changing its editorial decision.')
            ident = data.get('id')
            values = {k: v for k, v in data.items() if k != 'id'}
            directory, _ = studio.item(root, 'articles', ident)
            before = studio.record_bytes(directory, 'articles')
            record = editorial.schedule(root, ident, values, desk=True)
            import desk

            # Mark as published keeps a desk blog's draft in the team library, as Finish does
            # for a step-by-step run; marking it again updates that item.
            kept = (
                keep_published(root, directory, record)
                if values.get('stage') == 'published' and desk.on_desk(directory)
                else None
            )
            shared = kept.pop('document_library', None) if kept else None
            if (
                values.get('stage') == 'ready'
                and values.get('confirm_stage') is True
                and (record.get('editorial') or {}).get('stage') == 'ready'
                and desk.on_desk(directory)
            ):
                # Marked ready: the saved draft is kept in the Document Library, with no
                # publication address. Marked ready again after a change adds a revision.
                shared = shared_library.keep_ready(root, directory, record)
            library = {
                **({'library': kept} if kept else {}),
                **({'document_library': shared} if shared else {}),
            }
            receipts = [kept.pop('receipt')] if kept and 'receipt' in kept else []
            if studio.record_bytes(directory, 'articles') == before:
                if not receipts:
                    return dict(UNCHANGED, id=ident, **library)
                return {'id': ident, 'status': 'saved', 'receipts': receipts, **library}
            result = share(root, 'article', record)
            receipts.insert(0, receipt(root, 'Editorial decision', result, 'article'))
            return {**result, 'receipts': receipts, **library}
        if route == 'resume':
            if set(data) != {'item'} or not adapter:
                raise ValueError('Choose a shared blog.')
            graph = adapter.hub.graph()
            heads = graph['heads'].get(data['item'], [])
            if len(heads) != 1 or graph['revisions'][heads[0]]['kind'] != 'article':
                raise ValueError('Resolve competing revisions before resuming.')
            ident = adapter._checkout(data['item'])
            studio.write_json(studio.inside(root, '.active-article.json'), {'id': ident})
            return {'id': ident, 'status': 'resumed'}
        if route in ('curate', 'analyze'):
            allowed = (
                {'id', 'location', 'expected'}
                if route == 'analyze'
                else {
                    'id',
                    'location',
                    'expected',
                    'confirmed',
                    'curation',
                    'topics',
                    'products',
                    'note',
                    'author',
                }
            )
            if set(data) - allowed:
                raise ValueError('Unknown curation field.')
            return curate_source(root, adapter, route, data)
        if route in ('library-author-same', 'library-author-different'):
            return clarify_author(root, adapter, route, data)
        if route == 'memory':
            if not adapter:
                raise ValueError('Select a Team Hub to save shared memory.')
            if set(data) - {
                'kind',
                'title',
                'body',
                'item',
                'revision',
                'scope',
                'scope_key',
                'operation',
            }:
                raise ValueError('Unknown memory field.')
            values = {
                'kind': data.get('kind'),
                'title': data.get('title'),
                'body': data.get('body'),
                'scope': data.get('scope', 'team'),
                'scope_key': data.get('scope_key', ''),
            }
            if data.get('item'):
                graph = adapter.hub.graph()
                heads = graph['heads'].get(data['item'])
                if heads != [data.get('revision')]:
                    raise ValueError('This memory changed. Reload before editing.')
                previous = graph['revisions'][heads[0]]
                if previous['kind'] not in ('note', 'context', 'rule'):
                    raise ValueError(
                        'This memory kind is read-only here. Inspect it in chat; it cannot be converted into a note.'
                    )
                if previous['data'].get('collection') or previous['data'].get('lesson'):
                    raise ValueError(
                        'Use the focused collection or lesson workflow to change this record.'
                    )
                saved = adapter.hub.read(data['item'], data['revision'])
                current = {
                    'kind': previous['kind'],
                    'title': previous['title'],
                    'body': Path(saved['paths']['BODY.md']).read_text(),
                    'scope': previous['scope']['level'],
                    'scope_key': previous['scope']['key'],
                }
                values = {**current, **{key: data[key] for key in current if key in data}}
                if values == current:
                    return dict(UNCHANGED, item=data['item'], revision=data['revision'])
            if values['kind'] not in ('note', 'context', 'rule'):
                raise ValueError('Choose note, context, or rule.')
            # A body the form did not send is the saved one, which may be longer than the form shows.
            if (
                not isinstance(values['body'], str)
                or not values['body']
                or ('body' in data and len(values['body']) > 16000)
            ):
                raise ValueError('Provide a memory under 16000 characters.')
            if not isinstance(values['title'], str) or not 1 <= len(values['title']) <= 200:
                raise ValueError('Provide a short memory title.')
            if values['scope'] not in ('team', 'project', 'author', 'article'):
                raise ValueError('Choose a memory scope.')
            result = adapter.hub.save(
                values['kind'],
                values['title'],
                values['body'],
                item=data.get('item'),
                parents=[data['revision']] if data.get('item') else None,
                operation=data.get('operation'),
                scope={'level': values['scope'], 'key': values['scope_key']},
                sync=True,
            )
            return {**result, 'receipts': [receipt(root, 'Shared memory', result)]}
    raise ValueError('Unknown management action.')


# Desk requests that change only what this computer keeps: the driver check, nothing shared.
DESK_LOCAL = ('desk-save', 'desk-skip', 'desk-unskip')


# The older voice tools, which the voice switch in Blog Studio settings hides: learning
# voices, auditions, Change the voice, voice samples, LinkedIn exports, Create voices for
# every author and its author suggestions. Voice guides (profile-save, profile-retire and
# voice-guide jobs) and examples of a kind of post are not among them.
VOICE_ROUTES = ('library-voices', 'library-add-samples', 'library-author-same')
VOICE_ROUTES += ('library-author-different',)
VOICE_JOBS = ('voice-learn', 'voice-audition')


def old_voice_tool(route, data):
    """Whether this request uses one of the older voice tools."""
    if not isinstance(data, dict):
        return False
    action = data.get('action')
    if route in VOICE_ROUTES:
        return True
    if route in ('voice-links-preview', 'voice-links-import'):
        return data.get('purpose', 'voice-sample') != 'style-sample'
    if route == 'library-selection':
        return action == 'voice-learn'
    if route == 'tool-action':
        return (
            action == 'voice-apply'
            or (action == 'job-create' and data.get('kind') in VOICE_JOBS)
            or (action == 'source-purpose' and data.get('purpose') == 'voice-sample')
            or (action == 'interview-start' and bool(data.get('profile')))
            # A voice guide by hand has no voice samples; learned ones keep theirs unsent.
            or (action == 'profile-save' and bool(data.get('samples')))
        )
    if route == 'upload':
        files = data.get('files') if isinstance(data.get('files'), list) else []
        # Voice samples, an author's background (their About text) and LinkedIn exports.
        return data.get('purpose') in ('voice-sample', 'author-background') or any(
            isinstance(entry, dict) and 'linkedin' in entry for entry in files
        )
    return False


def keep_published(root, directory, record):
    """Keep a published desk blog's draft in the library as a reference and an example of
    its kind of post: {'id', 'revision'}, with the library receipt when the item is new or
    revised, or {'reason'} when it could not be kept, or None for a blog with no draft. The
    publish never waits on it: whatever stops the library save is reported, never raised."""
    import blog_library
    import styles

    try:
        draft = directory / 'DRAFT.md'
        text = draft.read_text() if draft.is_file() else ''
        if not text.strip():
            return None
        kind = (record.get('style') or {}).get('style_id')
        if kind and styles.name_of(root, kind) is None:
            kind = None  # Its kind of post is gone; the blog is kept without one.
        _, prior = blog_library.written_here(root, record['id'])
        source = blog_library.keep_written(
            root, record, text, kind, note='Published from the writing desk.'
        )
    except Exception as exc:
        if not isinstance(exc, (ValueError, OSError)):
            note_unexpected(exc)
        return {
            'reason': str(exc)[:200]
            if isinstance(exc, ValueError)
            else 'it could not be saved here. The blog is marked as published; mark it again '
            'to retry.'
        }
    kept = {
        'id': source['id'],
        'revision': source['revision'],
        # The shared Document Library, local to this computer; never raised.
        'document_library': shared_library.keep_blog(root, record, text, source),
    }
    if prior is None or prior.get('revision') != source['revision']:
        kept['receipt'] = receipt(root, 'Published blog', share(root, 'source', source), 'source')
    return kept


def _assistant(root):
    """The name of the assistant new work uses (Settings → Writing preferences)."""
    import blog_runner
    import content_address

    return content_address.name(blog_runner.settings(root)['defaults']['engine'])


def read_link(url, assistant):
    """A published post read by its link, with no lock held. A page with no article text
    says which assistant the page may ask where the page gets its text."""
    import published_post

    try:
        return published_post.read(url)
    except published_post.NoText as error:
        error.answer['assistant'] = assistant
        raise


def report_start(root, route, data):
    """A GEO report for a published post: started from a read the person checked, or Run
    again, which reads the page again (before the studio lock is taken) and makes a new
    report that says what changed since. One press, one read and one job."""
    import geo_report
    import published_post

    if route == 'geo-report-start':
        if not isinstance(data, dict) or set(data) != {'operation', 'published'}:
            raise ValueError('Read the page first, then start its report.')
        with studio.locked(root):
            authorize_write(root)
            if geo_report._path(root, data['operation']).is_file():
                return geo_report.view(root, data['operation'])  # The same press again.
            found = published_post.staged(root, data['published'])
            return geo_report.start(root, data['operation'], found)
    if not isinstance(data, dict) or set(data) != {'id', 'operation'}:
        raise ValueError('Choose a GEO report to run again.')
    copy = None
    with studio.locked(root):
        authorize_write(root)  # Before anything is read from the network.
        earlier = geo_report.read(root, data['id'])
        made = geo_report._path(root, data['operation'])
        if made.is_file():
            return geo_report.view(root, data['operation'])  # The same press again.
        if not earlier.get('url'):
            item = earlier.get('collection_item') or {}
            copy = published_post.library_copy(root, item.get('id'), item.get('location'))
        assistant = _assistant(root)
    if copy is not None:
        found = published_post.from_copy(copy)  # Parsed with no lock held.
    else:
        found = read_link(geo_report.link_again(earlier['url']), assistant)
    with studio.locked(root):
        authorize_write(root)
        return geo_report.start(root, data['operation'], found, previous=data['id'])


def report_route(root, route, data):
    """A GEO report's afterwards, under the studio lock: Edit this post on the desk, and
    sending its checked Google Doc plan once."""
    import geo_report

    fields = {
        'geo-report-desk': {'id', 'operation'},
        'geo-report-google-send': {'id', 'plan', 'confirmed'},
    }[route]
    if not isinstance(data, dict) or set(data) - fields or 'id' not in data:
        raise ValueError('This request has fields the page does not take.')
    if route == 'geo-report-desk':
        article = geo_report.desk_copy(root, data['id'], data.get('operation'))
        return {**geo_report.view(root, data['id']), 'desk': article}
    return geo_report.google_send(root, data['id'], data)


def report_google(root, data):
    """A new Google Doc of a reported post, checked (nothing sent): the desk copy is made
    (or opened) as Edit this post on the desk makes it, its Doc made once under the lock, the
    new Doc read with no lock held to place each finding, then the plan bound under the lock."""
    import geo_report
    from team_workspace import space, before, saved

    if not isinstance(data, dict) or set(data) - {'id', 'operation', 'mode'} or 'id' not in data:
        raise ValueError('This request has fields the page does not take.')
    mode = data.get('mode', 'auto')
    if mode not in geo_report.MODES:
        raise ValueError('Choose suggestions, comments or suggestions with comments fallback.')
    made = dispatch(root, 'geo-report-desk', {'id': data['id'], 'operation': data.get('operation')})
    article = made['desk']
    if space(root):
        before(root, article)
    with studio.locked(root):
        authorize_write(root)
        prepared = geo_report.google_prepare(root, data['id'], article)
    shared = saved(root, article) if space(root) else None  # The Doc's link, recorded.
    placed, left = geo_report.google_place(root, prepared, mode)
    with studio.locked(root):
        authorize_write(root)
        planned = geo_report.google_finish(root, data['id'], prepared, placed, left, mode)
    return {**planned, 'desk': article, **({'team_sync': shared} if shared else {})}


INTAKE_FIELDS = frozenset(
    'libraryStart step kind style researchOn researchOrder factsWeb have brief title audience point angles angle angleOp outline outlineFrom outlineWay source article manuscript url link collection preview first_pass humanizeOn humanizeLevel geoReview voiceOn voiceGuide files role keep from searchSites searchWeb length tone operation upload uploaded docKeep sourceDraft sourceEntry fileData outlineFileData intakeOpen'.split()
)


def intake_draft(root, data):
    from studio_core import intake_drafts

    patch = data.get('patch')
    if patch is not None and (not isinstance(patch, dict) or set(patch) - INTAKE_FIELDS):
        raise ValueError('Save only the unfinished blog form and its selected sources.')
    private = Path(os.environ.get('BLOG_STUDIO_DATA', '~/.local/share/blog-studio')).expanduser()
    return intake_drafts.dispatch(
        private, {'kind': 'blog-intake', 'workspace': str(Path(root).resolve())}, data
    )


def dispatch(root, route, data):
    import saved_gate

    # A blog saved by the earlier step-by-step flow is changed only as saved_gate allows,
    # before anything is read, fetched or written.
    saved_gate.page(root, route, data)
    if route == 'desk-create':
        from studio_core import intake_drafts
        from studio_core.process_lock import ProcessRLock

        private = Path(
            os.environ.get('BLOG_STUDIO_DATA', '~/.local/share/blog-studio')
        ).expanduser()
        file = intake_drafts.path(
            private, {'kind': 'blog-intake', 'workspace': str(Path(root).resolve())}
        )
        file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if file.parent.is_symlink():
            raise ValueError('The intake folder must be private to this studio.')
        with ProcessRLock(lambda: file.with_suffix('.lock')):
            held = intake_drafts.read(file)
            expected = data.get('intake_revision')
            if (held['draft'] is not None or expected is not None) and (
                type(expected) is not int
                or expected != held['revision']
                or held['draft']
                and held['draft'].get('operation') != data.get('operation')
            ):
                raise intake_drafts.Conflict(
                    'This intake changed in another tab. Reopen the saved form before starting. No work has started.'
                )
            return dispatch_managed(
                root, route, {key: value for key, value in data.items() if key != 'intake_revision'}
            )
    return dispatch_managed(root, route, data)


# A request that reached this page through Marketing Studio's phone link. The link forwards
# only the headers it names (marketing_studio/network.py), so the page's own LOCAL header never
# arrives through it; and a link that says a request came over the network is believed. Without
# LOCAL, a request is taken to be from afar: a folder on this computer is then refused.
LOCAL_HEADER = 'X-Blog-Studio-Local'
VIA_HEADER = 'X-Marketing-Studio-Via'


def remote_caller(headers):
    """Marketing Studio's phone link says `X-Marketing-Studio-Via: network`: that alone makes
    a request remote. Without the page's own header (which the link never forwards) a request
    is taken to be remote too."""
    return headers.get(VIA_HEADER) == 'network' or headers.get(LOCAL_HEADER) != '1'


ON_THE_COMPUTER = (
    'Set up, install or upgrade the brand skill on the computer that runs Blog Studio: '
    'from a phone, none of these is started.'
)


def phone_refused(route, headers):
    """Why a phone on Marketing Studio's private link may not make this change, or None.
    Naming the brand skill's folder or repository, and installing or upgrading it, are done
    on the computer itself, as in the other studios (GitHub issue #552)."""
    if route in ('brand-configure', 'brand-install') and headers.get(VIA_HEADER) == 'network':
        return ON_THE_COMPUTER
    return None


# A folder (on this computer, or a Google Drive folder link) or one spreadsheet, given to the
# source picker: read by studio_core.source_intake, then saved as an ordinary files upload.
FILES_INTAKE_FIELDS = frozenset(
    {'operation', 'folder', 'file', 'role', 'room', 'taken', 'document_library', 'local'}
)
FILES_INTAKE_ACCEPTS = frozenset({'.md', '.txt', '.html', '.htm', '.docx', '.pdf'})


def files_intake(root, data):
    """Read a folder or a spreadsheet into files for one blog, then save them as an upload
    does: {'files', 'state', ..., 'said', 'next', 'skipped'}. A folder path on this computer is
    read only when `local` is True (the page server sets it). Nothing is analyzed."""
    from studio_core import source_intake

    if not isinstance(data, dict) or set(data) - FILES_INTAKE_FIELDS:
        raise ValueError('This request has fields the page does not take.')
    if ('folder' in data) == ('file' in data):
        raise ValueError('Give one folder, or one spreadsheet.')
    if type(data.get('local')) is not bool:
        raise ValueError('Say whether the person is at this computer.')
    role = data.get('role', 'material')
    if role not in ('material', 'messaging', 'inspiration'):
        raise ValueError('Choose facts, approved messaging or an example for these files.')
    room = data.get('room', MAX_UPLOAD_FILES)
    if type(room) is not int or not 0 <= room <= MAX_UPLOAD_FILES:
        raise ValueError('Use up to %d files for one blog.' % MAX_UPLOAD_FILES)
    taken = data.get('taken', [])
    if (
        not isinstance(taken, list)
        or len(taken) > MAX_UPLOAD_FILES
        or not all(isinstance(name, str) and len(name) <= 500 for name in taken)
    ):
        raise ValueError('Name the files this blog has already.')
    if not isinstance(data.get('document_library', False), bool):
        raise ValueError('Choose Keep in library or Only this blog for these files.')
    if 'folder' in data:
        given = data['folder']
        if not isinstance(given, str) or not given.strip() or len(given) > 2000:
            raise ValueError('Give a folder on this computer or a Google Drive folder link.')
        given = given.strip()
    else:
        entry = data['file']
        if not isinstance(entry, dict) or set(entry) != {'name', 'content'}:
            raise ValueError('Choose a spreadsheet with something in it.')
        if not str(entry['name']).lower().endswith('.xlsx'):
            raise ValueError('Choose an Excel workbook (.xlsx).')
        given = {'name': entry['name'], 'data': base64.b64decode(entry['content'], validate=True)}
    with studio.locked(root):
        authorize_write(root)  # Before anything is read from a folder or the network.
    from studio_core.research_sources import Sources
    import google_drive

    # A Google Drive folder is read with the Google account chosen for this workspace, as
    # every other Google read here is; the scratch store is removed with its folder.
    with tempfile.TemporaryDirectory(prefix='blog-files-intake-') as scratch:
        found = source_intake.take(
            given,
            local=data['local'],
            accepts=FILES_INTAKE_ACCEPTS,
            room=room,
            spare=room * blog_library.MAX_BINARY,
            taken=taken,
            store=Sources(
                Path(scratch) / 'sources', account=lambda: google_drive.account_for(root)
            ),
        )
    files, skipped = [], list(found['skipped'])
    for name, content in found['uploads'].items():
        if len(content) > blog_library.MAX_BINARY:
            skipped.append({'name': name, 'code': 'too-large', 'reason': 'Larger than 10 MiB.'})
            continue
        files.append(
            {'filename': name, 'content': base64.b64encode(content).decode(), 'purpose': role}
        )
    said = {'said': found['said'], 'next': found['next'], 'skipped': skipped}
    if not files:
        return {'files': [], 'state': 'saved', 'receipts': [], **said}
    operation = data.get('operation')
    saved = dispatch_managed(
        root,
        'upload',
        {
            'operation': operation,
            'files': files,
            'purpose': 'material',
            'keep': False,
            'analyze': False,
            'document_library': data.get('document_library', False),
        },
    )
    return {**saved, **said}


def dispatch_managed(root, route, data):
    if route == 'files-intake':
        return files_intake(root, data)
    if route == 'import-stop':
        # Stop a background import (import_jobs) where stopping is safe.
        if set(data) != {'job'}:
            raise ValueError('Choose an import that is running.')
        return import_jobs.stop(root, data['job'])
    if route == 'intake-draft':
        # Authenticated local form storage; never check remote team write access.
        return intake_draft(root, data)
    if route in shared_library.BROWSE:
        # The shared Document Library: browsing reads and selects nothing for a blog.
        return shared_library.browse(route, data)
    if route == 'research-sources':
        from studio_core.research_sources import Sources
        import google_drive

        return Sources(
            studio.inside(root, '.research-sources'), account=lambda: google_drive.account_for(root)
        ).dispatch(data)
    from team_workspace import space, before, saved, status, refresh, action, join
    from team_workspace import keep_desk_leftovers

    if route == 'desk-migrate':
        # This transaction checks ownership/basis itself. No fetch, unrelated keep,
        # settlement or automatic share may occur around a migration decision.
        import desk_chat

        if not isinstance(data, dict) or set(data) != {'id', 'expected'}:
            raise ValueError('Choose a saved blog and its current migration preview.')
        return desk_chat.migrate(root, data['id'], data['expected'])

    # Refused before anything is read, fetched or shared. The default voice in run-settings
    # is checked with the rest of that form (blog_runner.settings).
    if old_voice_tool(route, data):
        studio.require_voices(root)
    if route in (
        'editor-google-plan',
        'editor-google-send',
        'desk-google-plan',
        'desk-google-send',
        'desk-google-check',
        'desk-google-compare',
        'geo-report-google-send',
    ):
        return _dispatch(root, route, data)
    if (
        route in ('google-preview', 'google-copy')
        or route == 'tool-action'
        and data.get('action') == 'google-compare'
    ):
        # These operations stage a preview or explicitly copy a Doc in Google.
        # Neither publishes unrelated pending Hub work or starts a writing job.
        return _dispatch(root, route, data)
    if route == 'published-preview':
        # A published post read by its link (the network read happens before the studio lock
        # is taken, so a slow page never holds the workspace), or a post from a team
        # collection, staged on this computer for the person to check. Nothing starts.
        import published_post

        if not isinstance(data, dict) or set(data) not in ({'url'}, {'item', 'location'}):
            raise ValueError('Give the post’s link, or choose a post from a team collection.')
        with studio.locked(root):
            authorize_write(root)  # Before anything is read from the network.
            copy = (
                published_post.library_copy(root, data['item'], data['location'])
                if 'item' in data
                else None
            )
            assistant = _assistant(root)
        # The page is read, or the saved copy parsed, with no lock held.
        found = (
            read_link(data['url'], assistant) if copy is None else published_post.from_copy(copy)
        )
        with studio.locked(root):
            authorize_write(root)
            return published_post.stage(root, found)
    if route in ('published-find-text', 'published-find-text-stop'):
        # Ask the assistant where a page built by scripts gets its text: one job on a press,
        # queued under the lock; the network and the assistant run on the worker without it.
        import content_address

        with studio.locked(root):
            authorize_write(root)
            if route == 'published-find-text':
                return content_address.start(root, data)
            return content_address.stop(root, data)
    if route in ('geo-report-start', 'geo-report-again'):
        return report_start(root, route, data)
    if route == 'geo-report-google-plan':
        return report_google(root, data)
    if route == 'research-site':
        # A site added on a start form for one blog only: checked here, saved nowhere. The
        # shared list is changed in Shared settings.
        from studio_core import research_sites

        if set(data) != {'site'}:
            raise ValueError('Give one site to check.')
        found = research_sites.site(data['site'])
        return {'site': found, 'shown': research_sites.shown(found)}
    if route in ('brand-configure', 'brand-install'):
        import brand_skill

        return (
            brand_skill.configure(data) if route == 'brand-configure' else brand_skill.install(data)
        )
    if route == 'team-join':
        if set(data) - {'repository', 'branch', 'share', 'shared_before'}:
            raise ValueError('Unknown team setting.')
        from blog_runner import engine

        if engine(root).current:
            raise ValueError('Stop the current writing step before joining a team repository.')
        repository = data.get('repository', '')
        branch, share = data.get('branch', 'main'), data.get('share', 'decision')
        target = join(repository, branch, share, data.get('shared_before'))
        return {**status(target), 'switch_workspace': str(target)}
    if route in ('team-sync', 'team-share-mode'):
        if route == 'team-share-mode':
            if data.get('share') not in ('decision', 'asked'):
                raise ValueError('Choose a listed sharing mode.')
            import studios_config

            before = data.get('shared_before')
            if before is None:
                before = {'share': studios_config.read()[0].get('share')}
            if not isinstance(before, dict) or 'share' not in before:
                raise ValueError('Reload the displayed sharing setting before saving.')
            studios_config.update({'share': data['share']}, expected={'share': before['share']})
            return status(root)
        keep_desk_leftovers(root)
        return refresh(root, push=True)
    if route == 'desk-share':
        # Leaving the desk: share its edits, kept on this computer while typing, with the team.
        if set(data) != {'id'} or not isinstance(data['id'], str):
            raise ValueError('Choose a blog on the desk.')
        studio.item(root, 'articles', data['id'])
        from team_workspace import share_desk

        return {'id': data['id'], **share_desk(root, data['id'])}
    if route.startswith('team-'):
        if data.get('confirmed') is not True or not isinstance(data.get('expected'), str):
            raise ValueError('Confirm the current blog before changing its driver or publishing.')
        keep_desk_leftovers(root)
        return action(root, data.get('id'), route[5:], data['expected'])
    if space(root):
        if route in ('refresh', 'retry-sync'):
            # What a desk result left after its share failed is kept first, so a refresh is
            # never refused for it.
            keep_desk_leftovers(root)
            return refresh(root, push=True)
        if route == 'memory':
            from team_workspace import save_memory

            before(root)
            result = save_memory(root, data)
            result['team_sync'] = saved(root)
            return result
        if route.startswith('desk-') and route not in ('desk-create', 'desk-save'):
            # A desk result whose share failed after it settled is committed first. A desk
            # save commits everything under the blog after it anyway (kept_locally).
            from team_workspace import keep_desk

            keep_desk(root, data.get('id'))
        if route in DESK_LOCAL:
            # Typing, or setting a suggestion aside, is not a decision: no fetch, only the
            # driver check.
            from team_workspace import guard

            guard(root, data.get('id'))
        else:
            before(
                root,
                data.get('id')
                if route.startswith(('run-', 'editor-', 'desk-'))
                and route != 'desk-create'
                or route in ('schedule', 'tool-action', 'blog-delete', 'google-open')
                else None,
            )
    result = _dispatch(root, route, data)
    if space(root) and route == 'desk-save':
        from team_workspace import kept_locally

        result['team_sync'] = kept_locally(root, result['id'], data.get('session'))
    elif space(root) and (
        route not in ('run-settings', 'desk-angles', 'desk-skip', 'desk-unskip')
        # A Reject that decided the last fix queued the post's GEO review: its record changed.
        or route in ('desk-skip', 'desk-unskip')
        and result.get('geo_queued')
    ):
        if route == 'tool-action':
            # A tool result may be a job or a profile, whose IDs are not blogs: the blog
            # a tool worked on is the one the request named.
            ident = data.get('id')
        elif route == 'desk-repurpose':
            ident = result['made']['id']  # The new blog; the source changed nothing shared.
        elif route == 'geo-report-desk':
            ident = result.get('desk')  # The report's desk copy, made or opened.
        elif route.startswith(('run-', 'editor-', 'desk-')) or route in (
            'schedule',
            'google-start',
            'google-open',
        ):
            ident = result.get('id')
        else:
            ident = None
        result['team_sync'] = saved(root, ident)
    return result


class Busy(Exception):
    """Another desk request still holds the workspace."""


PROTOCOL_ERRORS = {
    405: 'Blog Studio’s page answers GET and POST requests only.',
    408: 'The request took too long to arrive.',
    414: 'The request address is too long.',
    431: 'The request headers are too large.',
    501: 'Blog Studio’s page answers GET and POST requests only.',
}


def note_unexpected(exc):
    """One stderr line with the exception type and code location; never its message or any content."""
    frames = traceback.extract_tb(exc.__traceback__)
    where = (
        (Path(frames[-1].filename).name + ':' + str(frames[-1].lineno))
        if frames
        else 'unknown location'
    )
    print(
        'Blog Studio desk: unexpected ' + type(exc).__name__ + ' at ' + where,
        file=sys.stderr,
        flush=True,
    )


def failure(exc, writing=False):
    """(HTTP status, JSON body) for any exception. Authored messages pass through; internals never do."""
    from google_handoff import Conflict as HandoffConflict
    from studio_core.intake_drafts import Conflict as IntakeConflict

    if isinstance(exc, (HandoffConflict, IntakeConflict)):
        return 409, {'error': str(exc)[:500]}
    if isinstance(exc, CurationConflict):
        # A refused save is a conflict; a read of a reference that went away is an ordinary 400, as before.
        return (409 if writing else 400), {'error': str(exc)[:500], 'code': 'source-conflict'}
    if isinstance(exc, (Busy, studio.WorkspaceBusy)):
        # A background import (import_jobs) may hold the workspace lock for its Google or
        # network call: a page request that waited its turn is answered as busy, as before.
        return 503, {
            'error': 'Another change on this page is still running. This request changed nothing; try again when it finishes.',
            'code': 'busy',
        }
    if isinstance(exc, json.JSONDecodeError):
        return 400, {
            'error': 'A saved Blog Studio file is damaged and could not be read. Ask Blog Studio in chat to inspect this workspace.'
        }
    if isinstance(exc, UnicodeError):
        return 400, {'error': 'This text is not UTF-8. Save the file as UTF-8 text, then retry.'}
    if isinstance(exc, (KeyError, TypeError)):
        return 400, {
            'error': 'This request was missing expected information. Reload the page and try again, or continue in chat.'
        }
    if isinstance(exc, ValueError) and isinstance(getattr(exc, 'answer', None), dict):
        # A refusal that offers the page a next step, such as a published page with no text.
        return 400, {**exc.answer, 'error': str(exc)[:500]}
    if isinstance(exc, (ValueError, HubError, GoogleError)):
        return 400, {'error': str(exc)[:500]}
    if isinstance(exc, OSError):
        after = 'Inspect retained work before retrying.' if writing else 'Saved work is preserved.'
        return 503, {'error': 'Workspace access failed. ' + after}
    return 500, {
        'error': 'The page hit an unexpected problem. Reload the page; saved work is kept, and you can continue in chat.',
        'code': 'unexpected',
    }


def whole(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError('Use whole numbers for limit and offset.') from None


def _doing(root, shown, subject, owner=None):
    """A view with what the assistant is doing now for it (blog_activity): each running
    job's label, start, latest line and how many lines it said; `owner` keeps only the jobs
    of one piece of work. Read from memory, never from the workspace."""
    import blog_runner

    if isinstance(shown, dict):
        shown = {**shown, 'activity': blog_runner.engine(root).activity.live(subject, owner)}
    return shown


def activity_view(root, query):
    """GET /api/activity: a blog's (`id`), a GEO report's (`report`) or, with neither, the
    workspace's Activity log, newest first. With `entry`, one finished job's lines; with
    `job`, one running job's lines from the `since`th on. Its running lines are read from
    memory and its log from this computer's `.blog-runs/activity`, so no lock is waited for."""
    import blog_activity
    import blog_runner

    arg = lambda key: query.get(key, [None])[0]
    if arg('id') is not None:
        subject = blog_activity.blog(arg('id'))
    elif arg('report') is not None:
        subject = blog_activity.report(arg('report'))
    else:
        subject = blog_activity.WORKSPACE
    running = blog_runner.engine(root).activity
    if arg('job') is not None:
        since = arg('since') or '0'
        if not (since.isascii() and since.isdigit()) or len(since) > 9:
            raise ValueError('Give since as a whole number.')
        return running.lines(subject, arg('job'), int(since))
    if arg('entry') is not None:
        return blog_activity.entry(root, subject, arg('entry'))
    return blog_activity.view(running, subject)


def view(root, name, query):
    """Read-only desk views by name. Returns None for an unknown view."""
    arg = lambda key, default=None: query.get(key, [default])[0]
    if name == 'tool-job':
        # An import's job is read without the workspace lock, which the import may hold.
        found = import_jobs.view(root, arg('job'))
        if found is not None:
            return found
    if name == 'intake-draft':
        return intake_draft(root, {'action': 'read'})
    if name == 'desk-migration-preview':
        import desk_chat

        return desk_chat.migration_preview(root, arg('id'))
    if name == 'brand':
        import brand_skill

        return brand_skill.status()
    if name == 'team':
        from team_workspace import status

        return status(root)
    if name == 'computer':
        import computer
        import brand_skill

        result = computer.report(network=True)
        brand = brand_skill.status(refresh=True)
        result['brand'] = brand
        result['checks'].append(
            {
                'key': 'brand',
                'label': 'Brand skill (optional)',
                'optional': True,
                'status': 'ready' if brand['brands'] and not brand['problem'] else 'optional',
                'detail': brand['problem']
                or (
                    'Using ' + brand['name'] + '.'
                    if brand['name']
                    else 'No brand skill was found. Blogs can still be written without one.'
                ),
                'next_step': 'Choose an installed skill or its repository in Settings.'
                if not brand['brands'] or brand['problem']
                else '',
            }
        )
        return result
    if name in (
        'voices',
        'voice',
        'voice-guides',
        'styles',
        'style',
        'interview',
        'tool-job',
        'variants',
        'variant',
    ):
        import article_tools

        with studio.locked(root):
            if name in ('styles', 'style'):
                import styles

                return (
                    styles.catalog(root) if name == 'styles' else styles.detail(root, arg('style'))
                )
            if name == 'variant':
                return article_tools.variant(root, arg('id'), arg('name'))
            if name == 'variants':
                return article_tools.variants(root, arg('id'))
            if name == 'voices':
                return article_tools.voices(root)
            if name == 'voice-guides':
                return article_tools.guides(root)
            if name == 'voice':
                return article_tools.profile(root, arg('profile'))
            if name == 'interview':
                return article_tools.interview(root, arg('id'))
            return article_tools.job_view(root, arg('job'))
    if name in ('tools', 'tool-history', 'prepublish'):
        import advanced_tools

        with studio.locked(root):
            if name == 'tool-history':
                return advanced_tools.history_preview(root, arg('id'), arg('revision'))
            if name == 'prepublish':
                import prepublish

                return prepublish.report(root, arg('id'), whole(arg('title_limit', 80)))
            return advanced_tools.overview(root, arg('id'), whole(arg('offset', 0)))
    if name in ('desk', 'desk-versions', 'desk-angles', 'desk-proofread', 'desk-images'):
        import desk
        import desk_jobs

        with studio.locked(root):
            if name == 'desk-images':
                return desk_jobs.images_view(root, arg('id'))  # Read once by the page.
            if name == 'desk-angles':
                return _doing(
                    root,
                    desk_jobs.angles_view(root, arg('operation')),
                    'workspace',
                    arg('operation'),
                )
            if name == 'desk-proofread':
                import desk_finish

                return desk_finish.proofread(root, arg('id'))  # In process; writes nothing.
            if name == 'desk-versions':
                ident = arg('id')
                desk.read(root, ident)
                return {
                    'id': ident,
                    'part': arg('part'),
                    'versions': desk.versions(root, ident, arg('part')),
                }
            # Reading settles no job: the worker settles results, and so does the next desk
            # request for one an older process left. The one write a read may make is the
            # one-time cleaning of a record kept before images moved out of its text, or
            # whose images were lost (desk._images_out), by the computer that drives it.
            ident = arg('id')
            return _doing(root, desk_jobs.view(root, ident), 'blog-' + str(ident))
    if name == 'published-find-text':
        import content_address

        with studio.locked(root):
            return _doing(root, content_address.view(root, arg('id')), 'workspace', arg('id'))
    if name == 'activity':
        return activity_view(root, query)
    if name in ('geo-reports', 'geo-report', 'geo-report-download'):
        import geo_report

        with studio.locked(root):
            if name == 'geo-reports':
                return geo_report.listing(root)
            if name == 'geo-report':
                ident = arg('id')
                return _doing(root, geo_report.view(root, ident), 'geo-report-' + str(ident))
            if arg('format') not in ('md', 'html'):
                raise ValueError('Choose Markdown or HTML.')
            made = geo_report.markdown if arg('format') == 'md' else geo_report.page
            return made(root, arg('id'))
    if name == 'manuscript':
        import manuscript_editor

        with studio.locked(root):
            return manuscript_editor.read(root, arg('id'))
    if name in ('runs', 'run', 'run-options', 'run-file', 'run-settings'):
        import blog_runner

        with studio.locked(root):
            if name == 'runs':
                return blog_runner.catalog(root)
            if name == 'run-options':
                return blog_runner.options(root)
            if name == 'run-settings':
                return blog_runner.settings(root)
            if name == 'run-file':
                return blog_runner.document(root, arg('id'), arg('stage'))
            import desk
            import desk_migration

            try:
                directory, _ = studio.item(root, 'articles', arg('id'))
                if (
                    desk.on_desk(directory)
                    and not studio.inside(directory, blog_runner.STATE).is_file()
                ):
                    # A blog on the writing desk has no run: its address opens the desk.
                    return {'id': arg('id'), 'on_desk': True}
                if not blog_runner.continues(desk_migration.saved_run(directory)):
                    # The earlier step-by-step flow continues only the manuscript editor's own
                    # runs: any other saved run is a saved record (desk work and a blog opened
                    # on the desk keep their screens).
                    shown = desk_migration.saved_record(root, arg('id'))
                    if shown is not None:
                        return shown
                return blog_runner.engine(root).describe(arg('id'))
            except (ValueError, OSError, KeyError, TypeError, AttributeError) as refusal:
                # A saved blog whose records cannot be read or understood is shown as a
                # read-only record; any other refusal is said as before.
                shown = desk_migration.saved_record(root, arg('id'), refusal)
                if shown is None:
                    raise
                return shown
    if name == 'saved-file':
        import desk_migration

        with studio.locked(root):
            return desk_migration.saved_file(root, arg('id'), arg('name'))
    limit, offset = whole(arg('limit', 20)), whole(arg('offset', 0))
    if name == 'board':
        return editorial.board(root, arg('query', ''), arg('stage'), arg('owner'), limit, offset)
    if name == 'inbox':
        return editorial.inbox(root, arg('id'), limit, offset, query=arg('query', ''))
    if name == 'planning':
        from planning import report

        return report(root, arg('topic', ''))
    if name in ('library-matching', 'library-authors'):
        import library_add

        if name == 'library-authors':
            # Create voices for every author and its author suggestions: an older voice tool.
            studio.require_voices(root)
            return library_add.authors(root)
        return library_add.matching(
            root,
            arg('query', ''),
            arg('collection'),
            arg('author'),
            arg('status'),
            arg('role'),
            arg('kind'),
        )
    if name == 'library':
        import styles

        kinds = [
            {'id': style['id'], 'name': style['name']}
            for style in styles.catalog(root)['styles']
            if style['status'] != 'retired'
        ]
        return dict(
            blog_library.catalog(
                root,
                arg('query', ''),
                arg('collection'),
                arg('author'),
                arg('topic'),
                arg('product'),
                arg('since'),
                arg('until'),
                limit,
                offset,
                arg('retired') == 'true' or arg('status') == 'retired',
                status=arg('status'),
                role=arg('role'),
                kind=arg('kind'),
            ),
            kinds=kinds,
        )
    if name == 'memory':
        return memories(root, limit, offset, arg('query', ''))
    if name == 'receipts':
        return receipts(root)
    if name == 'capabilities':
        return capabilities(root)
    if name == 'collections':
        return collection_rows(root)
    if name == 'library-preview':
        current = studio.inside(root, '.desk-imports', 'current.json')
        ident = arg('preview') or (
            studio.read_json(current)['preview'] if current.exists() else None
        )
        return library_preview_state(root, ident) if ident else {'available': False}
    if name == 'source-preview':
        return source_preview(root, arg('id'))
    if name == 'source':
        return source_detail(root, arg('id'), arg('location', 'local'))
    if name == 'article':
        return detail(root, arg('id'), arg('location', 'local'), arg('revision'))
    if name == 'finding':
        return finding_detail(root, arg('id'), arg('key'), arg('location', 'local'))
    if name == 'memory-detail':
        return memory_detail(root, arg('id'), arg('revision'))
    return None


# GET /api/* views answered without the page's one-at-a-time lock (`serialized` in server),
# so a slow one never holds up a poll or a save, and a slow change never holds these up
# (GitHub issue #566). Each is here for one of two reasons; a view that fits neither stays
# out, and waits its turn as before.
UNSERIALIZED_VIEWS = frozenset(
    {
        # 1. Nothing is written under the workspace, or only under a lock of its own.
        # An import's job: import_jobs reads and prunes job files under its own lock (_HELD).
        # Any other tool job falls through to article_tools.job_view under studio.locked.
        'tool-job',
        # Running jobs from memory (blog_activity.Running, under its own lock) and the
        # Activity log read from this computer. Writes nothing.
        'activity',
        # This computer's checks (computer.report): commands and connections, no workspace.
        # The brand skill list is kept in memory under brand_skill._CACHE_LOCK.
        'computer',
        # Reads of the workspace, the shared settings and GitHub. Their one possible write is
        # moving legacy settings (studios_config.migrate), under its own lock, as every
        # studio.locked call on any thread already runs it.
        'brand',
        'team',
        'capabilities',
        # The unfinished start form, read from this computer's private folder: "read" makes
        # no folder, lock or file (studio_core.intake_drafts.dispatch).
        'intake-draft',
        # 2. The whole view runs inside studio.locked(root), the workspace lock that already
        # keeps the writing worker and background imports (other threads of this process)
        # and other commands apart from it. Whatever it reads or writes is under that lock.
        'voices',
        'voice',
        'voice-guides',
        'styles',
        'style',
        'interview',
        'variants',
        'variant',
        'tools',
        'tool-history',
        'prepublish',
        'desk',
        'desk-versions',
        'desk-angles',
        'desk-proofread',
        'desk-images',
        'published-find-text',
        'geo-reports',
        'geo-report',
        'geo-report-download',
        'manuscript',
        'runs',
        'run',
        'run-options',
        'run-file',
        'run-settings',
        'saved-file',
    }
)
# POST /api/* changes made without that lock: every write is under a lock of its own.
UNSERIALIZED_CHANGES = frozenset(
    {
        # Stops a background import: the job file is read and written under import_jobs._HELD.
        'import-stop',
        # A published post read by its link: the read holds no lock (it may take a minute),
        # and both the checks before it and the staging after it are inside studio.locked.
        'published-preview',
    }
)


def server(root, port=0, bind=True, shared_setup=False, keep_workspace=True):
    """The local desk server and its session URL.

    Connections are handled on daemon threads, so a silent or slow connection never holds
    up another one. Changes to the workspace stay serialized: one process-level lock covers
    every API handler but the views and changes named in UNSERIALIZED_VIEWS and
    UNSERIALIZED_CHANGES, which write nothing or write under a lock of their own.
    bind=False builds the same server without opening a port (for checks that drive the
    handler directly).
    """
    token = secrets.token_urlsafe(32)
    api_lock = threading.Lock()

    @contextmanager
    def serialized():
        if not api_lock.acquire(timeout=API_WAIT):
            raise Busy()
        try:
            yield
        finally:
            api_lock.release()

    controller = None
    if shared_setup:
        from studio_core import workspace_setup, onboarding
        from studio_sync import gitstate

        def prepare(values):
            nonlocal root
            target = (
                (gitstate.current().root if gitstate.current() else root)
                if keep_workspace
                else workspace_setup.configure(gitstate, values, 'blog').root
            )
            studio.initialize(target)
            if target != root:
                import blog_runner
                from hub_store import acquire_lock, release_lock

                lease = acquire_lock(target / '.blog-runner.lock', wait=0)
                if lease is None:
                    raise ValueError('A page is already running for that workspace. Use that page.')
                blog_runner.engine(root).close()
                if getattr(httpd, 'team_runner_lock', None) is not None:
                    release_lock(httpd.team_runner_lock)
                httpd.team_runner_lock = lease
                root = target
                httpd.active_root = root
            # The installed launcher must remember this workspace for the next launch.
            data = Path(
                os.environ.get('BLOG_STUDIO_DATA', '~/.local/share/blog-studio')
            ).expanduser()
            data.mkdir(parents=True, exist_ok=True)
            preferences = data / 'page.json'
            if preferences.is_symlink():
                raise ValueError('Page preferences must be a regular file.')
            pending = data / ('.page-' + secrets.token_hex(6))
            try:
                pending.write_text(json.dumps({'workspace': str(root)}))
                os.chmod(pending, 0o600)
                os.replace(pending, preferences)
            finally:
                pending.unlink(missing_ok=True)

    HEADERS = {
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'no-referrer',
        'Cross-Origin-Resource-Policy': 'same-origin',
        'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
    }

    def made(status, value, media='application/json'):
        """One reply as the shared server sends it, under Blog Studio's own headers."""
        body = encoded(value) if media == 'application/json' else value
        return status, media, body, dict(HEADERS)

    def check(method, target, headers, api=False):
        expected = '127.0.0.1:' + str(httpd.server_port)
        if headers.get('Host') != expected:
            raise ValueError('Invalid local host.')
        origin = headers.get('Origin')
        if origin and origin != 'http://' + expected:
            raise ValueError('Cross-origin access is unavailable.')
        site = (headers.get('Sec-Fetch-Site') or '').lower()
        if (
            site
            and site not in ('same-origin', 'none')
            and not opening_page(method, target, headers)
        ):
            raise ValueError('Cross-site access is unavailable.')
        if api and not secrets.compare_digest(headers.get(shared_server.TOKEN_HEADER, ''), token):
            raise ValueError('Reopen this page’s link to reconnect.')

    def opening_page(method, target, headers):
        """A person following the desk link from another page: a top-level visit to the page shell.

        The shell holds no workspace data and cannot be framed, so this one cross-site
        request stays allowed; scripts, styles and every API call from another site do not.
        """
        return (
            method == 'GET'
            and urlsplit(target).path == '/'
            and headers.get('Sec-Fetch-Mode') == 'navigate'
            and headers.get('Sec-Fetch-Dest') == 'document'
        )

    def limit_of(target):
        return 32_000_000 if target == '/api/intake-draft' else MAX_BODY

    def admit(method, target, headers):
        """Every rule a request must pass before its body is read; returns a POST's stated size."""
        check(method, target, headers, method == 'POST' or target.startswith('/api/'))
        if method != 'POST':
            return 0
        if headers.get('Transfer-Encoding') or headers.get('Content-Type') != 'application/json':
            raise ValueError('Use a bounded JSON request.')
        try:
            size = int(headers.get('Content-Length', '0'))
        except ValueError:
            raise ValueError('Use a bounded JSON request.') from None
        if not 0 < size <= limit_of(target):
            raise ValueError('Request exceeds the management limit.')
        if not target.startswith('/api/') and not (controller and controller.accepts(target)):
            raise ValueError('Unknown management action.')
        return size

    class DeskPage(shared_server.Page):
        """Blog Studio's own rules and routes, answered through the shared loopback server.

        The shared server owns the socket, the threads and the reply; this page keeps Blog
        Studio's stricter request checks, its larger bodies, its one-at-a-time workspace
        access and its error sentences, so nothing a caller sees has changed.
        """

        def body_limit(self, target, headers):
            return limit_of(target)

        def allowed(self, target):
            return 'GET, POST'

        def answer(self, target, headers, method='GET', body=None):
            """Every failure ends in one JSON reply; the connection is never simply dropped."""
            try:
                if method == 'POST':
                    return self.change_desk(target, headers, body)
                return self.read_desk(target, headers)
            except Exception as exc:
                status, value = failure(exc, method == 'POST')
                if status == 500:
                    note_unexpected(exc)
                return made(status, value)

        def read_desk(self, target, headers):
            admit('GET', target, headers)
            parsed = urlsplit(target)
            if controller and controller.accepts(target):
                reply = controller.answer(target, headers)
                if len(reply) > 3:
                    # Its script or style, with the caching headers it came with.
                    return (*reply[:3], {**HEADERS, **reply[3]})
                status, media, body = reply
                return made(status, body, media)
            if parsed.path in STATIC:
                name, media = STATIC[parsed.path]
                body = (ASSETS / name).read_bytes()
                if media.startswith('text/html'):
                    # Only when Marketing Studio started this desk does its page link back.
                    body = with_appearance(with_suite_port(body, suite_port()))
                    return made(200, body, media)
                # A script or style: "not changed" to a browser that holds it, gzip otherwise.
                status, kind, body, extra = shared_server.static_reply(media, body, headers)
                return status, kind, body, {**HEADERS, **extra}
            result = None
            if parsed.path.startswith('/api/'):
                name = parsed.path[5:]
                if name in UNSERIALIZED_VIEWS:
                    result = view(root, name, parse_qs(parsed.query))
                else:
                    with serialized():
                        result = view(root, name, parse_qs(parsed.query))
            if result is None:
                return made(404, {'error': 'Unknown view.'})
            return made(200, result)

        def change_desk(self, target, headers, content):
            nonlocal root
            size = admit('POST', target, headers)
            if content is None:
                raise ValueError('Use a bounded JSON request.')
            if len(content) != size:
                raise ValueError('Incomplete request.')
            if controller and controller.accepts(target):
                with serialized():
                    status, media, body = controller.answer(
                        target, headers, 'POST', content if size <= 64000 else None
                    )
                return made(status, body, media)
            try:
                data = json.loads(content)
            except ValueError:
                raise ValueError('Supply a JSON object.') from None
            if not isinstance(data, dict):
                raise ValueError('Supply a JSON object.')
            refused = phone_refused(target[5:], headers)
            if refused:
                raise ValueError(refused)
            if target[5:] == 'files-intake':
                # Whether the person is at this computer is the server's to say, never the
                # page's: a folder path here is read only for a request from this computer.
                data = {key: value for key, value in data.items() if key != 'local'}
                data['local'] = not remote_caller(headers)
            if target[5:] in import_jobs.ROUTES:
                # A slow import or Google call answers at once with a job that runs the same
                # route on its own thread; the page follows it with GET tool-job. Starting
                # one saves only its job file, under import_jobs' own lock.
                return made(200, import_jobs.start(root, target[5:], data))
            if target[5:] in UNSERIALIZED_CHANGES:
                return made(200, dispatch(root, target[5:], data))
            with serialized():
                result = dispatch(root, target[5:], data)
                if result.get('switch_workspace') and Path(result['switch_workspace']) != root:
                    import blog_runner

                    target_root = Path(result['switch_workspace'])
                    from hub_store import acquire_lock, release_lock

                    lease = acquire_lock(target_root / '.blog-runner.lock', wait=0)
                    if lease is None:
                        raise ValueError(
                            'A page is already running for that team workspace. Use that page.'
                        )
                    blog_runner.engine(root).close()
                    if getattr(httpd, 'team_runner_lock', None) is not None:
                        release_lock(httpd.team_runner_lock)
                    httpd.team_runner_lock = lease
                    root = target_root
                    httpd.active_root = root
                    blog_runner.ENGINES.pop(str(root), None)
                    blog_runner.engine(root).start()
            return made(200, result)

    class Handler(shared_server.Handler):
        timeout = HEADER_TIMEOUT  # Applied to each new connection until its headers are read.
        server_version = 'BlogStudio'
        sys_version = ''

        def version_string(self):
            return 'Blog Studio desk'  # No Python or http.server version.

        def recognized(self):
            """Whether the request passed every rule that comes before its body. One that did
            is given longer for each read and write; one that did not is answered unread."""
            try:
                admit(self.command, self.path, self.headers)
            except Exception:
                return False
            self.connection.settimeout(BODY_TIMEOUT)
            return True

        def do_GET(self):
            self.recognized()
            self.respond()

        def do_POST(self):
            if not self.recognized():
                self.close_connection = True
                return self.respond(None)  # The page refuses it again, with the reason.
            try:
                shared_server.Handler.do_POST(self)
            except OSError:
                try:
                    self.respond(b'')  # Answered as an incomplete request.
                except OSError:
                    pass  # The browser went away.

        def send_error(self, code, message=None, explain=None):
            """Malformed or unsupported requests get the same JSON reply and headers as the rest."""
            self.close_connection = True
            try:
                status, media, body, extra = made(
                    code, {'error': PROTOCOL_ERRORS.get(code, 'This request could not be handled.')}
                )
                self.reply(status, media, body, extra=extra)
            except OSError:
                pass

        def unsupported(self):
            status, media, body, extra = made(405, {'error': PROTOCOL_ERRORS[405]})
            self.reply(status, media, body, allow='GET, POST', extra=extra)

        do_HEAD = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_TRACE = do_CONNECT = unsupported

    class LocalServer(shared_server.Server):
        def handle_error(self, request, client_address):
            note_unexpected(sys.exc_info()[1])  # Never a traceback with content.

    httpd = LocalServer(('127.0.0.1', port), Handler, bind_and_activate=bind)
    if not bind:
        httpd.server_port = port
    desk_page = DeskPage(httpd.server_port)
    httpd.desk = SimpleNamespace(answer=desk_page.answer, page=desk_page)
    if shared_setup:

        def configured():
            import blog_runner

            active = blog_runner.engine(root)
            if not active.thread or not active.thread.is_alive():
                active.start()

        controller = onboarding.Controller(
            httpd.server_port,
            token,
            shared_server.PRODUCT,
            shared_server.TOKEN_HEADER,
            prepare,
            after=configured,
        )
    return httpd, 'http://127.0.0.1:' + str(httpd.server_port) + '/#' + token


def launch_note(root, harness):
    """What this launch did about reference analysis, for the launch output and the author."""
    analysis = source_curator.disclosure(root)
    if harness:
        note = (
            'Saved '
            + analysis['label']
            + ' as this workspace’s analysis CLI because --harness was passed. '
            + analysis['message']
        )
    elif analysis['harness']:
        note = (
            'No --harness was passed, so the analysis CLI saved earlier for this workspace was left as it is. '
            + analysis['message']
        )
    else:
        note = (
            'No --harness was passed and none is saved, so opening the desk did not turn on reference analysis. '
            'Pass --harness codex or --harness claude only when the author wants summaries and tags from that CLI.'
        )
    return {'harness': analysis['harness'], 'saved_by_this_launch': bool(harness), 'note': note}


def main(
    root,
    port=0,
    open_browser=False,
    harness=None,
    data_root=None,
    leased=False,
    human=False,
    keep_workspace=True,
):
    from start_studio import running

    version = Path(__file__).resolve().parents[1]
    data = data_root or (
        version.parent.parent
        if version.parent.name == 'versions'
        else Path(os.environ.get('BLOG_STUDIO_DATA', str(Path.home() / '.local/share/blog-studio')))
    )
    old = {}
    if threading.current_thread() is threading.main_thread():

        def interrupt(signum, frame):
            raise KeyboardInterrupt

        for name in ('SIGTERM', 'SIGHUP'):
            if hasattr(signal, name):
                number = getattr(signal, name)
                old[number] = signal.signal(number, interrupt)
    try:
        if leased:
            return serve(
                root, port, open_browser, harness, human=human, keep_workspace=keep_workspace
            )
        with running(Path(data), root):
            return serve(
                root, port, open_browser, harness, human=human, keep_workspace=keep_workspace
            )
    finally:
        for number, handler in old.items():
            signal.signal(number, handler)


def serve(root, port=0, open_browser=False, harness=None, human=False, keep_workspace=True):
    studio.initialize(root)
    # Only an explicit --harness changes the saved analysis choice; opening the desk alone never does.
    if harness:
        source_curator.configure(root, harness)
    analysis = launch_note(root, harness)
    import blog_runner
    from hub_store import acquire_lock, release_lock

    # A second desk may read, but must never launch a second scheduler for this workspace.
    runner_lock = acquire_lock(studio.inside(root, '.blog-runner.lock'), wait=0)
    if runner_lock is None:
        raise ValueError('A Blog Studio page is already running for this workspace. Use that page.')
    runner = blog_runner.engine(root)
    try:
        httpd, url = server(root, port, shared_setup=True, keep_workspace=keep_workspace)
    except BaseException:
        release_lock(runner_lock)
        raise
    try:
        from studio_core import onboarding

        if onboarding.preferences.ready(onboarding.config('Blog Studio').read()[0]):
            runner.start()
        shown_url = url if sys.stdout.isatty() else url.split('#')[0]
        if human:
            print('Workspace: ' + str(root) + '\nOpen Blog Studio: ' + shown_url, flush=True)
            if not sys.stdout.isatty():
                print(
                    'The private session link is sent to your browser. To copy it, start Blog Studio in your own terminal.',
                    flush=True,
                )
        else:
            print(
                json.dumps(
                    {
                        'url': shown_url,
                        'access': 'local session only',
                        'stop': 'Press Ctrl+C to close the desk.',
                        'analysis': analysis,
                    }
                ),
                flush=True,
            )
        if open_browser:
            webbrowser.open(url)
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        runner.close()
        active_root = getattr(httpd, 'active_root', None)
        if active_root:
            blog_runner.engine(active_root).close()
        if getattr(httpd, 'team_runner_lock', None) is not None:
            release_lock(httpd.team_runner_lock)
        httpd.server_close()
        release_lock(runner_lock)
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--open', action='store_true')
    parser.add_argument(
        '--harness',
        choices=('codex', 'claude'),
        help='Save this CLI for reference analysis (explicit opt-in).',
    )
    args = parser.parse_args()
    root = Path(args.root).expanduser()
    if not root.is_absolute():
        parser.error('Use an absolute workspace path.')
    raise SystemExit(main(root.resolve(), args.port, args.open, args.harness))
