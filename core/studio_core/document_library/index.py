"""The Document Library's search index (`.state/catalog.json`) and what this process
remembers of each library between readings, as a part of `store.Library`."""
from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from pathlib import Path

from . import disk
from .terms import EXCERPT, INDEX, SCHEMA


# What this process last parsed of each library's .state/catalog.json, or last wrote there:
# {library root: ((st_mtime_ns, st_size, st_ino) of the file, what it held)}. It saves only
# the read and parse of an unchanged file. Whatever it holds is still checked against the
# documents' heads read from disk, so a revision another process (a studio) kept is seen at
# once, and a catalog.json another process wrote has another stat and is read again. A write
# this process makes to a library drops its entry.
_CATALOGS: dict = {}
# What this process last read of each document's own folder, so the search index's signature
# costs an unchanged document three stats and no listing, open or parse: {library root:
# {document ID: ((what _mark says of revisions/, and of document.json), its newest revision
# number, whether it is hidden)}}. An entry is used only while both marks are as they were
# and no next revision has been kept, so a revision or a removal another process made, and a
# file changed or deleted by hand, are read again.
_HEADS: dict = {}
# Seconds a folder or file must have been left alone before what was read of it is kept in
# _HEADS: longer than the coarsest modified time a disk records (two seconds), so a change
# made just after a reading can never leave the same stat behind.
SETTLE = 3.0
# When this process last cleared away half-made revisions, by library root: at most once
# every STALE seconds, since nothing younger than that is cleared.
_TIDIED: dict = {}
_REMEMBERING = threading.Lock()


def _forget(root: Path) -> None:
    with _REMEMBERING:
        _CATALOGS.pop(str(root), None)


class Index:
    """The search index: built from the documents' records, kept on disk and in memory, and
    always checked against every document's folder before it is used."""

    def _signature(self, ids) -> list:
        """[document ID, newest revision number, hidden] for each document, as its folder
        says now: what a catalog.json must have been built from to be used. A document whose
        folder is as this process last read it (_HEADS) is not listed or opened again."""
        documents = str(self._documents())
        with _REMEMBERING:
            known = _HEADS.get(str(self.root)) or {}
        settled = time.time_ns() - int(SETTLE * 1_000_000_000)
        seen, heads = {}, []
        for ident in ids:
            revisions = os.path.join(documents, ident, 'revisions')
            # Marked before anything is read: a change made in between is read again next time.
            marks = (disk._mark(revisions), disk._mark(os.path.join(documents, ident, 'document.json')))
            held = known.get(ident)
            # A revision the library keeps is always the next number, so one kept since is
            # found whatever the folder's times say.
            if held is not None and held[0] == marks \
                    and disk._mark(os.path.join(revisions, str(held[1] + 1))) is None:
                newest, hidden = held[1], held[2]
            else:
                folder = self._documents() / ident
                numbers = self._numbers(folder)
                newest, hidden = numbers[-1] if numbers else 0, self._hidden(folder)
            if all(mark is None or max(mark[-2:]) < settled for mark in marks):
                seen[ident] = (marks, newest, hidden)
            heads.append([ident, newest, hidden])
        with _REMEMBERING:
            _HEADS[str(self.root)] = seen
        return heads

    def _entry(self, ident: str) -> dict | None:
        """One document's row of the search index, read from its records: None when it has
        no complete revision."""
        folder = self._documents() / ident
        record = self._head(folder)
        if record is None:
            return None
        place = folder / 'revisions' / str(record['revision'])
        first = self._revision(folder, 1)
        row = self._row(place, record, (first or {}).get('created_at'))
        excerpt = ''
        markdown = record.get('markdown')
        if isinstance(markdown, dict) and isinstance(markdown.get('file'), str) \
                and '/' not in markdown['file']:
            try:
                with open(place / markdown['file'], 'rb') as stream:
                    excerpt = stream.read(EXCERPT * 4).decode('utf-8', 'ignore')[:EXCERPT]
            except OSError:
                excerpt = ''
        row['key'] = record.get('key')
        row['operation'] = record.get('operation')
        row['fingerprint'] = record.get('fingerprint')
        row['adopted'] = bool(record.get('adopted'))
        row['hidden'] = self._hidden(folder)
        row['search'] = ' '.join((row['title'], row.get('author') or '',
                                  row.get('original_name') or '', excerpt)).casefold()
        return row

    def _index(self) -> list[dict]:
        ids = self._ids()
        heads = self._signature(ids)
        if self._batch and self._batch['signature'] == heads:
            return self._batch['entries']
        cache = self._state() / 'catalog.json'
        # Rows contain bounded display metadata and a case-folded search excerpt.
        # Scale the read budget with the actual catalog; revision files retain their own cap.
        found = self._parsed_catalog(cache, 1024 + len(heads) * 128_000)
        if isinstance(found, dict) and found.get('schema') == SCHEMA and found.get('index') == INDEX \
                and found.get('signature') == heads and isinstance(found.get('entries'), list):
            entries = found['entries']
        else:
            entries = [row for row in map(self._entry, ids) if row is not None]
            try:
                self._state().mkdir(exist_ok=True, mode=0o700)
                data = json.dumps({'schema': SCHEMA, 'index': INDEX, 'signature': heads,
                                   'entries': entries}, ensure_ascii=False).encode()
                written = disk._atomic(cache, data)
            except OSError:
                _forget(self.root)  # the index is only a convenience: it is rebuilt from the records
            else:
                # Kept as a read of the file just written would give it, under that file's
                # own stat: the next reading of an unchanged library opens nothing.
                with _REMEMBERING:
                    _CATALOGS[str(self.root)] = (
                        (written.st_mtime_ns, written.st_size, written.st_ino), json.loads(data))
        if self._batch is not None:
            self._batch = {'signature': heads, 'entries': entries}
        return entries

    @contextlib.contextmanager
    def batch(self):
        """Several writes through this Library, one after another (Add existing work to
        library), with the search index kept in memory between them: each write reads again
        only the document it wrote, and catalog.json is not built and written for each of
        them but once, by the next reading after the batch. The lock is taken by each write
        as always, never held across them, and the index kept is still checked against every
        document's folder before it is used: a change anyone else makes in between is found,
        and the index is then built from the records as it always was. For one thread; the
        index kept here is never written to disk."""
        if self._batch is not None:
            yield self      # already inside one
            return
        self._batch = {}
        try:
            yield self
        finally:
            self._batch = None

    def _wrote(self, ident: str) -> None:
        """Inside batch(), after this Library wrote one document: its row and its part of
        the signature are read again from its records. Every other document's stay as they
        were, so a change anyone else made to one of those still leaves a signature that
        does not match, and the whole index is built again. Hold the lock."""
        held = self._batch
        if not held:
            return
        folder = self._documents() / ident
        numbers = self._numbers(folder)
        head = [ident, numbers[-1] if numbers else 0, self._hidden(folder)]
        row = self._entry(ident)
        # New lists, in the order of the documents' IDs as a whole build gives them: a
        # reading already handed out is never changed.
        self._batch = {
            'signature': sorted([*(one for one in held['signature'] if one[0] != ident), head],
                                key=lambda one: one[0]),
            'entries': sorted([*(one for one in held['entries'] if one['id'] != ident),
                               *([row] if row is not None else [])], key=lambda one: one['id'])}

    def _parsed_catalog(self, cache: Path, budget: int):
        """catalog.json as parsed, from memory while the file's stat is as it was when this
        process last read it. Its signature is checked by the caller either way."""
        try:
            seen = os.stat(cache, follow_symlinks=False)
        except OSError:
            return None
        key = (seen.st_mtime_ns, seen.st_size, seen.st_ino)
        with _REMEMBERING:
            held = _CATALOGS.get(str(self.root))
        if held is not None and held[0] == key and seen.st_size <= budget:
            return held[1]
        # The stat is taken before the read: a file replaced in between is read again next time.
        found = disk._json(cache, budget)
        if isinstance(found, dict):
            with _REMEMBERING:
                _CATALOGS[str(self.root)] = (key, found)
        return found
