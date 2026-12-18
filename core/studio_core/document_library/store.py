"""The Document Library's records: readable folders, immutable revisions, one lock.

Where it is
-----------
`library.root` in the studios config names the folder. Until a first explicit use (an
upload, or finished work kept), it is `library/` under the shared local work folder
(normally `~/Studios/library`) and nothing is written. The first explicit use saves the
resolved folder into the studios config, under its adjacent lock and with every unrelated
value kept, so a later change to the work folder never moves the library. Opening or
browsing never creates it, and never sets up any studio's workspace.

Layout
------
    <library>/library.json                      # marks the folder as a library
    <library>/.library.lock                     # every write holds it, in every process
    <library>/documents/<id>/document.json      # the document's own record: hidden or not
    <library>/documents/<id>/revisions/<n>/     # one immutable revision
        revision.json                           # written last: what the revision is
        content.md                              # readable Markdown, when there is any
        original<ending>                        # an upload's bytes, as they were sent
                                                # (`original` alone for an ending that is not
                                                # plain letters and digits, or none)
        content.png                             # approved Infographic Studio picture, if kept
        content.pdf                             # finished work's PDF, once it is saved
                                                # (research: content.md is its report and
                                                # original.zip its whole bundle; research.py)
    <library>/.state/catalog.json               # a search index, rebuilt from records
    <library>/.state/filters.json               # each studio's browsing filters

A revision is made in a hidden folder beside the others and renamed into place whole, so
an interrupted write leaves no half-made revision: the newest complete revision is the
document's head. A document's ID never changes. Finished work is found again by its key
(`<studio>:<project>`), so a repeated Finish or Deliver reuses its document and adds a
revision only when what it keeps changed. An upload's operation ID makes a retry return
what the first attempt kept, and the same file uploaded again (its name, bytes, title and
studio) is the document already kept. Every file is checked against its recorded hash before
it is previewed, downloaded or pinned; a link, a missing file or a changed file is refused.

Remove from library hides a document: `document.json` says so, written atomically under the
lock. A hidden document is left out of the catalog, Select all matching, Update available
and new pins; nothing of it is deleted, a project that pinned it keeps its own copy, and
Restore shows it again. Uploading the same file again restores it too.

An upload of any type is kept: its bytes always, and readable Markdown when its type has
a reader here (READERS) and its text could be read. A file with no reader (a picture, an
archive, an older Office file, anything else) is kept whole with the state `kept`: it is
listed, previewed by name, type and size, downloaded and removed like any other, and never
offered as a source, since it has no text. Nothing in a kept file is opened, run, rendered
or followed, and an original leaves the library only as a download: a known type under its
own media type, any other as `application/octet-stream`.

Verified Harness Research is one more kind, `research`, with one more key form
(`<studio>:<project>:research`) and one more record field (`research`); records written
before read exactly as they did, and nothing is migrated.

The record format is schema 1 throughout. What any type added is one more conversion
state (`kept`), `application/octet-stream` as an original's media type and `original` as
a kept file's name; a record written before reads as it always did, and a reader from
before takes a state it does not know for `unreadable`.

A document's text is never trusted: it is shown as text, never as markup, and is never
sent anywhere by the library. Nothing here uses the network, starts an assistant, runs
OCR or a model, installs a reader, or shares anything with a team.

Where each part is
------------------
This module keeps the library's location and the `Library` class, made of one part per
concern; every name importable from here before stays importable here.
    terms.py        LibraryError and the words, kinds and limits a record uses
    disk.py         whole writes, bounded reads, file marks, plain names and types
    converting.py   an upload's text read as Markdown, and finished work's PDF record
    index.py        the search index, and what this process remembers between readings
    revisions.py    documents' folders and revisions, read and checked; a document's row
    browse.py       the catalog, previews, downloads, pins, removal and browsing filters
    writes.py       uploads, finished work and research, each kept as a whole revision
    adopting.py     work found again by its key, and existing work added explicitly
"""
from __future__ import annotations

import json
import os
import time  # noqa: F401  (tests patch time through here)
from pathlib import Path

from studio_core import source_documents, studios_config  # noqa: F401  (tests patch through these)
from studio_core.process_lock import ProcessRLock

# Every name this module gave before is still given here.
from . import disk
from .adopting import Adopting
from .browse import Browsing
from .converting import _markdown, _pdf_part, _read  # noqa: F401
from .disk import (_atomic, _bounded, _ending, _json, _kept_name, _mark, _now,  # noqa: F401
                    _original_limit, _plain, _sha, _slug, file_type)
from .index import _CATALOGS, _HEADS, _REMEMBERING, _TIDIED, SETTLE, Index, _forget  # noqa: F401
from .revisions import Revisions
from .terms import (BUNDLE_FILE, CHANGED, ENDING, EXCERPT, FORMATS, HIDDEN, IDENT, INDEX,  # noqa: F401
                    KEPT, KEY, KINDS, LIMITS, MEDIA, MISSING, NAME, NO_TEXT, OPERATION, ORIGINS,
                    PRODUCT, READERS, RECORD_LIMIT, RESEARCH_KEY, SCHEMA, STALE, STATES, STUDIOS,
                    TITLE, TYPES, UNKNOWN_MEDIA, WAIT, LibraryError, _NoReader)
from .writes import Writing


# --- where the library is ------------------------------------------------------------------

def _saved(values) -> str | None:
    held = values.get('library') if isinstance(values, dict) else None
    root = held.get('root') if isinstance(held, dict) else None
    if isinstance(root, str) and root and Path(root).expanduser().is_absolute():
        return root
    return None


def location() -> dict:
    """Where the library is, or would be made: {'root', 'saved', 'shown', 'problem'}.
    Nothing is written."""
    values, problem = studios_config.read()
    named = os.environ.get('STUDIOS_LIBRARY')
    if named and Path(named).expanduser().is_absolute():
        # Named for this process, as STUDIOS_CONFIG names the config: never saved.
        where = Path(named).expanduser()
        return {'root': where, 'saved': True, 'named': True, 'missing': False,
                'shown': studios_config.shown(where), 'problem': problem}
    saved = _saved(values)
    if saved:
        where = Path(saved).expanduser()
    else:
        base = (values.get('local') or {}).get('root') if isinstance(values.get('local'), dict) else None
        if not (isinstance(base, str) and base and Path(base).expanduser().is_absolute()):
            base = '~/Studios'
        where = Path(base).expanduser() / 'library'
    # A saved folder that is gone (a drive not connected, a folder moved) is said, never
    # quietly made again in its place.
    return {'root': where, 'saved': bool(saved), 'named': False,
            'missing': bool(saved) and not where.exists(),
            'shown': studios_config.shown(where), 'problem': problem}


def _marked(root: Path) -> bool:
    marker = root / 'library.json'
    if root.is_symlink() or not root.is_dir() or marker.is_symlink() or not marker.is_file():
        return False
    try:
        found = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    return isinstance(found, dict) and found.get('product') == PRODUCT and found.get('schema') == SCHEMA


def opened(create: bool = False) -> 'Library | None':
    """The library. Without `create`, None when its folder has not been made: browsing
    never makes it. With `create` (an explicit use), its location is saved in the studios
    config the first time and its folder is made."""
    found = location()
    root = found['root']
    if not create:
        return Library(root) if _marked(root) else None
    if found['missing']:
        raise LibraryError(gone(found['shown']))
    if not found['saved']:
        if found['problem']:
            raise LibraryError(found['problem'].split(', so ')[0] + ', so the library location '
                               'could not be saved. Nothing was kept.')
        wanted = str(root)

        def changes(current):
            if _saved(current):
                return {}       # another studio saved it first: that one is used
            return {'library': {'root': wanted}}
        try:
            values = studios_config.update(changes)
        except ValueError as failure:
            raise LibraryError(str(failure)) from None
        root = Path(_saved(values) or wanted).expanduser()
    _make(root)
    return Library(root)


def _make(root: Path) -> None:
    if root.is_symlink():
        raise LibraryError(f'{studios_config.shown(root)} is a link. Choose a library '
                           'folder that is a plain folder.')
    if root.exists() and not root.is_dir():
        raise LibraryError(f'{studios_config.shown(root)} is a file, so the library could not '
                           'be made there.')
    if _marked(root):
        return
    if root.is_dir() and any(name for name in os.listdir(root)
                             if name not in ('.library.lock', '.DS_Store')):
        raise LibraryError(f'{studios_config.shown(root)} already holds other files, so the '
                           'library was not made there. Empty it, or choose another folder.')
    try:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        disk._atomic(root / 'library.json', json.dumps(
            {'schema': SCHEMA, 'product': PRODUCT}, indent=2).encode() + b'\n')
    except OSError as failure:
        raise LibraryError(f'{studios_config.shown(root)} could not be made '
                           f'({str(failure.strerror or failure).lower()}).') from None


def gone(shown: str) -> str:
    return (f'The Document Library is saved at {shown}, which is not there now. Connect the '
            'drive it is on, or put the folder back; nothing was kept, and a new library was '
            'not made in its place.')


# --- the library ---------------------------------------------------------------------------

class Library(Revisions, Index, Browsing, Writing, Adopting):
    def __init__(self, root):
        self.root = Path(root)
        self.lock = ProcessRLock(lambda: self.root / '.library.lock', timeout=WAIT,
                                 refusal=LibraryError)
        self._batch = None      # inside batch(): the search index kept between its writes
