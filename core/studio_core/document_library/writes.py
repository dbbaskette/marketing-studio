"""Keeping documents in the Document Library: uploads of any type, finished work and
verified Harness Research, each a whole new revision written under the lock, as a part of
`store.Library`."""
from __future__ import annotations

import json
import os
import secrets
import shutil
import time
from pathlib import Path

from . import disk
from .converting import _markdown, _pdf_part, _png_part, _read
from .disk import _ending, _kept_name, _now, _plain, _sha, _slug
from .index import _REMEMBERING, _TIDIED, _forget
from .terms import (BUNDLE_FILE, KEY, KINDS, LIMITS, MEDIA, NAME, NO_TEXT, OPERATION, ORIGINS,
                    READERS, RESEARCH_KEY, SCHEMA, STALE, STUDIOS, TITLE, UNKNOWN_MEDIA,
                    LibraryError, _NoReader)


class Writing:
    """Every write keeps one revision whole: made in a hidden folder and renamed into place."""

    # writing
    def _tidy(self) -> None:
        """Clear away hidden half-made revisions an interrupted write left long ago. Only
        one older than STALE seconds is cleared, so this process looks at most once every
        STALE seconds per library, not on every write."""
        now = time.monotonic()
        with _REMEMBERING:
            last = _TIDIED.get(str(self.root))
            if last is not None and now - last < STALE:
                return
            _TIDIED[str(self.root)] = now
        cutoff = time.time() - STALE
        for parent in [self._documents(), *(self._documents() / ident / 'revisions'
                                             for ident in self._ids())]:
            if not parent.is_dir() or parent.is_symlink():
                continue
            with os.scandir(parent) as entries:
                for entry in entries:
                    if entry.name.startswith('.pending-') and entry.is_dir(follow_symlinks=False) \
                            and entry.stat(follow_symlinks=False).st_mtime < cutoff:
                        shutil.rmtree(entry.path, ignore_errors=True)

    def _write(self, ident: str | None, record: dict, files: dict) -> dict:
        """Keep one revision whole: as a new document when `ident` is None. Hold the lock."""
        _forget(self.root)
        documents = self._documents()
        documents.mkdir(exist_ok=True, mode=0o700)
        if ident is None:
            ident = f"{_slug(record['title'])}-{secrets.token_hex(5)}"
            number, target = 1, documents / ident
            pending = documents / f'.pending-{secrets.token_hex(6)}'
            place = pending / 'revisions' / '1'
        else:
            folder = self._folder(ident)
            numbers = self._numbers(folder)
            if len(numbers) >= LIMITS['revisions']:
                raise LibraryError('This document has as many revisions as the library keeps.')
            number = (numbers[-1] if numbers else 0) + 1
            target = folder / 'revisions' / str(number)
            pending = folder / 'revisions' / f'.pending-{secrets.token_hex(6)}'
            place = pending
        record = {'schema': SCHEMA, 'id': ident, 'revision': number, **record,
                  'created_at': _now(), 'scope': 'local'}
        try:
            place.mkdir(parents=True, mode=0o700)
            for name, data in files.items():
                disk._atomic(place / name, data)
            disk._atomic(place / 'revision.json', json.dumps(record, indent=2, ensure_ascii=False).encode())
            os.rename(pending, target)
        except OSError as failure:
            shutil.rmtree(pending, ignore_errors=True)
            raise LibraryError(f'The library could not keep it ({str(failure.strerror or failure).lower()}). '
                               'Nothing was changed; try again.') from None
        self._wrote(ident)
        return record

    def add_upload(self, name, data, title=None, operation=None, studio='marketing',
                   author=None) -> dict:
        """Keep an uploaded file of any type: its bytes as they were sent, and readable
        Markdown when its type has a reader (READERS) and its text can be read. A file whose
        text cannot be read is kept, marked as needing text, and one of a type with no
        reader is kept as a file (`kept`); neither can be chosen as context. Returns its row.

        The same operation ID returns what it kept. The same file (name, bytes, title and
        studio) under another operation ID is the document already kept, and its row says
        `already`. Either way a hidden document is restored, and its row says `restored`.
        When that document's kept files changed or went missing, a new whole revision of it
        is kept instead, and its row says `repaired`."""
        plain = _plain(name, NAME)
        if plain is None or any(c in plain for c in '/\\:') or plain.startswith('.'):
            raise LibraryError('Add a file by its own name: one with no folder in it, that does not '
                               f'start with a dot and is at most {NAME} characters.')
        if type(data) is not bytes or not data:
            raise LibraryError(f'"{plain}" is empty.')
        if len(data) > LIMITS['bytes']:
            raise LibraryError(f'"{plain}" is larger than 8 MB, the most one document can be.')
        if studio not in STUDIOS:
            raise LibraryError('Name the studio the upload comes from.')
        shown = _plain(title, TITLE) if title else None
        shown = shown or _plain(Path(plain).stem, TITLE) or plain
        who = _plain(author, 100) if author else None
        if operation is not None and (not isinstance(operation, str) or not OPERATION.match(operation)):
            raise LibraryError('An upload needs its operation ID.')
        fingerprint = _sha(json.dumps([plain, _sha(data), shown, studio]).encode())
        ending, kind = _ending(plain), READERS.get(_ending(plain))
        try:
            if kind is None:
                raise _NoReader()
            found = _read(data, kind)
            text = _markdown(found, kind) if found['readable'] else ''
            gaps, method = list(found['warnings']), found['extractor']
            state = 'readable' if text.strip() else 'needs-text'
            problem = None if text.strip() else NO_TEXT
        except _NoReader:
            # No reader for this type: the file is kept whole and nothing in it is opened.
            text, gaps, method, state, problem = '', [], None, 'kept', None
        except ValueError as failure:
            text, gaps, method = '', [], None
            state = 'needs-text' if kind == 'pdf' else 'unreadable'
            problem = str(failure)[:300]
        encoded = text.encode('utf-8')
        if len(encoded) > LIMITS['text']:
            encoded, state, problem = b'', 'unreadable', 'Its text is longer than the library keeps for one document.'
        kept_as = _kept_name(ending)
        files = {kept_as: data}
        record = {'title': shown, 'kind': 'upload', 'origin': 'upload', 'studio': studio,
                  'key': None, 'project': None, 'author': who, 'operation': operation,
                  'fingerprint': fingerprint,
                  'original': {'file': kept_as, 'filename': plain, 'media': MEDIA.get(ending, UNKNOWN_MEDIA),
                               'bytes': len(data), 'sha256': _sha(data)},
                  'markdown': None, 'pdf': None,
                  'conversion': {'method': method, 'state': state, 'gaps': gaps[:20], 'problem': problem}}
        if encoded:
            files['content.md'] = encoded
            record['markdown'] = {'file': 'content.md', 'bytes': len(encoded),
                                  'sha256': _sha(encoded), 'characters': len(text)}
        with self.lock:
            rows = self._index()
            earlier, already = None, False
            if operation:
                for row in rows:
                    if row.get('operation') == operation:
                        _, first = self._record(row['id'], 1)
                        if first.get('fingerprint') != fingerprint:
                            raise LibraryError('This operation ID belongs to a different upload.')
                        earlier = row['id']
                        break
            if earlier is None:
                earlier = next((row['id'] for row in rows if row.get('kind') == 'upload'
                                and row.get('fingerprint') == fingerprint), None)
                already = earlier is not None
            repair = None
            if earlier is not None:
                folder = self._folder(earlier)
                place, head = self._record(earlier)
                if self._whole(place, head):
                    restored = self._hidden(folder)
                    if restored:
                        self._set_hidden(folder, False)
                    return {**self.describe(earlier), 'already': already, 'restored': restored,
                            'repaired': False}
                # Its kept files changed or went missing ("Upload it again"): this upload
                # keeps a whole new revision of the same document, so uploading repairs it.
                repair = earlier
            self._tidy()
            kept = self._write(repair, record, files)
            restored = repair is not None and self._hidden(self._folder(repair))
            if restored:
                self._set_hidden(self._folder(repair), False)
        return {**self.describe(kept['id']), 'already': False, 'restored': restored,
                'repaired': repair is not None}

    def retain(self, key, studio, kind, title, text, project=None, author=None, pdf=None,
               origin='created', png=None) -> dict:
        """Keep finished work as readable Markdown, found again by its key: the same key
        reuses the document, and a revision is added only when the text, the title, the PNG or the
        PDF changed, or when the head's kept PDF went missing or changed (it is kept again).

        `pdf` is None, {'state': 'needs-export', 'reason': str} while no PDF exists, or
        {'state': 'saved', 'data': bytes} with a PDF the studio already exported and checked
        is of exactly this work: up to LIMITS['pdf'] bytes, kept as `content.pdf` as it is,
        never made or converted here; the library checks only that it is a PDF.
        Returns {'document', 'revision', 'changed'}."""
        if not isinstance(key, str) or not KEY.match(key) or key.split(':', 1)[0] != studio:
            raise LibraryError('Name the finished work by its studio and project.')
        # Research is kept with its bundle, by retain_research, never as text alone.
        if kind not in KINDS or kind in ('upload', 'research') or origin not in ORIGINS:
            raise LibraryError('Say what kind of finished work this is.')
        shown = _plain(title, TITLE) or 'Untitled'
        if not isinstance(text, str) or not text.strip():
            raise LibraryError(f'"{shown}" has no text to keep.')
        encoded = text.encode('utf-8')
        if len(encoded) > LIMITS['text']:
            raise LibraryError(f'"{shown}" is longer than the library keeps for one document.')
        files = {'content.md': encoded}
        kept_pdf = _pdf_part(pdf, shown, files)
        kept_png = _png_part(png, studio, kind, files)
        held = None
        if isinstance(project, dict):
            held = {'studio': studio, 'id': _plain(project.get('id'), 160),
                    'title': _plain(project.get('title'), TITLE) or shown,
                    'revision': project.get('revision') if type(project.get('revision')) in (int, str) else None}
        record = {'title': shown, 'kind': kind, 'origin': origin, 'studio': studio, 'key': key,
                  'project': held, 'author': _plain(author, 100) if author else None,
                  'operation': None, 'original': None,
                  'markdown': {'file': 'content.md', 'bytes': len(encoded), 'sha256': _sha(encoded),
                               'characters': len(text)},
                  'pdf': kept_pdf,
                  'conversion': {'method': f'{studio}-markdown-v1', 'state': 'readable',
                                 'gaps': [], 'problem': None}}
        if kept_png:
            record['png'] = kept_png
        with self.lock:
            existing = next((row['id'] for row in self._index() if row.get('key') == key), None)
            if existing:
                place, head = self._record(existing)
                held_pdf, wanted = head.get('pdf') or {}, kept_pdf or {}
                same = (head.get('title') == shown
                        and (head.get('markdown') or {}).get('sha256') == record['markdown']['sha256']
                        and held_pdf.get('state') == wanted.get('state')
                        and held_pdf.get('sha256') == wanted.get('sha256'))
                # a kept PDF that went missing or changed is kept again
                whole = wanted.get('state') != 'saved' or self._pdf_whole(place, held_pdf)
                if same and kept_png:
                    same = self._same_png(place, head, kept_png)
                if same and whole and self._state_of(place, head)[0] == 'readable':
                    return {'document': existing, 'revision': head['revision'], 'changed': False}
            self._tidy()
            kept = self._write(existing, record, files)
        return {'document': kept['id'], 'revision': kept['revision'], 'changed': True}

    def retain_research(self, key, studio, title, text, bundle, project=None, author=None,
                        research=None) -> dict:
        """Keep verified Harness Research (see research.py, which checks it first): its report
        as readable Markdown, so every Add from library can take it as a source, and its whole
        bundle as the original, `original.zip`, so a studio that runs Harness Research can
        import it. Found again by its key, `<studio>:<project>:research`: the same key reuses
        the document, and a revision is added only when the title, the report or the bundle
        changed, or a kept file went missing or changed. `research` is a small record of what
        the bundle is ({'owner', 'digest', 'status', 'files'}), kept as it is given.
        Returns {'document', 'revision', 'changed'}."""
        if not isinstance(key, str) or not RESEARCH_KEY.match(key) or key.split(':', 1)[0] != studio:
            raise LibraryError('Name the research by its studio and project.')
        shown = _plain(title, TITLE) or 'Research'
        if not isinstance(text, str) or not text.strip():
            raise LibraryError(f'"{shown}" has no report to keep.')
        encoded = text.encode('utf-8')
        if len(encoded) > LIMITS['text']:
            raise LibraryError(f'"{shown}" is longer than the library keeps for one document.')
        if type(bundle) is not bytes or not bundle.startswith(b'PK'):
            raise LibraryError(f'"{shown}" has no research bundle to keep.')
        if len(bundle) > LIMITS['research']:
            raise LibraryError(f'The research bundle of "{shown}" is larger than 16 MB zipped, '
                               'the most the library keeps for one research bundle.')
        try:
            described = json.dumps(research if research is not None else {}, ensure_ascii=False)
        except (TypeError, ValueError):
            raise LibraryError('Describe the research with plain values.') from None
        if not isinstance(research, (dict, type(None))) or len(described) > 8_000:
            raise LibraryError('Describe the research in at most 8,000 characters.')
        held = None
        if isinstance(project, dict):
            held = {'studio': studio, 'id': _plain(project.get('id'), 160),
                    'title': _plain(project.get('title'), TITLE) or shown,
                    'revision': project.get('revision') if type(project.get('revision')) in (int, str) else None}
        part = {'file': BUNDLE_FILE, 'filename': f'{_slug(shown)}-research.zip', 'media': UNKNOWN_MEDIA,
                'bytes': len(bundle), 'sha256': _sha(bundle)}
        record = {'title': shown, 'kind': 'research', 'origin': 'created', 'studio': studio, 'key': key,
                  'project': held, 'author': _plain(author, 100) if author else None,
                  'operation': None, 'original': part, 'pdf': None,
                  'markdown': {'file': 'content.md', 'bytes': len(encoded), 'sha256': _sha(encoded),
                               'characters': len(text)},
                  'research': json.loads(described) if research is not None else None,
                  'conversion': {'method': 'harness-research-bundle-v1', 'state': 'readable',
                                 'gaps': [], 'problem': None}}
        files = {'content.md': encoded, BUNDLE_FILE: bundle}
        with self.lock:
            existing = next((row['id'] for row in self._index() if row.get('key') == key), None)
            if existing:
                place, head = self._record(existing)
                # The same research is the same title, report and manifest (whose file hashes
                # name every file): an archive made again by another zlib is not a change.
                manifest = (research or {}).get('manifest_sha256')
                same = (head.get('title') == shown
                        and (head.get('markdown') or {}).get('sha256') == record['markdown']['sha256']
                        and (((head.get('research') or {}).get('manifest_sha256') == manifest and manifest)
                             or (head.get('original') or {}).get('sha256') == part['sha256']))
                if same and self._whole(place, head):
                    return {'document': existing, 'revision': head['revision'], 'changed': False}
            self._tidy()
            kept = self._write(existing, record, files)
        return {'document': kept['id'], 'revision': kept['revision'], 'changed': True}
