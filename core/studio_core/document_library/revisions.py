"""Where a Document Library's documents are, and reading their revisions: records, heads,
hidden or not, kept files checked against their hashes, and the row a person sees, as a
part of `store.Library`."""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import disk
from .disk import _bounded, _now, _original_limit, _sha, file_type
from .index import _forget
from .terms import (CHANGED, FORMATS, IDENT, KEPT, KINDS, LIMITS, MISSING, NO_TEXT, ORIGINS,
                    SCHEMA, STATES, STUDIOS, LibraryError)


class Revisions:
    """Documents' folders and revisions, read and checked; and Remove from library's record."""

    # where things are
    def _documents(self) -> Path:
        return self.root / 'documents'

    def _state(self) -> Path:
        return self.root / '.state'

    def _folder(self, ident) -> Path:
        if not isinstance(ident, str) or not IDENT.match(ident):
            raise LibraryError('That is not a document in the library.')
        folder = self._documents() / ident
        if folder.is_symlink() or not folder.is_dir():
            raise LibraryError('That document is not in the library.')
        return folder

    # reading revisions
    def _revision(self, folder: Path, number: int) -> dict | None:
        place = folder / 'revisions' / str(number)
        if place.is_symlink() or not place.is_dir():
            return None
        record = disk._json(place / 'revision.json')
        if not isinstance(record, dict) or record.get('schema') != SCHEMA \
                or record.get('id') != folder.name or record.get('revision') != number \
                or record.get('kind') not in KINDS:
            return None
        return record

    def _numbers(self, folder: Path) -> list[int]:
        revisions = folder / 'revisions'
        if revisions.is_symlink() or not revisions.is_dir():
            return []
        found = []
        with os.scandir(revisions) as entries:
            for entry in entries:
                if entry.name.isdigit() and entry.name == str(int(entry.name)) \
                        and entry.is_dir(follow_symlinks=False):
                    found.append(int(entry.name))
                if len(found) > LIMITS['revisions']:
                    break
        return sorted(found)

    def _head(self, folder: Path) -> dict | None:
        """The newest complete revision. A revision that is not whole is passed over."""
        for number in reversed(self._numbers(folder)):
            record = self._revision(folder, number)
            if record is not None:
                return record
        return None

    def _record(self, ident, revision=None) -> tuple[Path, dict]:
        folder = self._folder(ident)
        if revision is None:
            record = self._head(folder)
        else:
            if type(revision) is not int or revision < 1:
                raise LibraryError('Choose a revision of the document by its number.')
            record = self._revision(folder, revision)
        if record is None:
            raise LibraryError('That revision is not in the library.')
        return folder / 'revisions' / str(record['revision']), record

    def _ids(self):
        documents = self._documents()
        if documents.is_symlink() or not documents.is_dir():
            return []
        found = []
        with os.scandir(documents) as entries:
            for entry in entries:
                if IDENT.match(entry.name) and entry.is_dir(follow_symlinks=False):
                    found.append(entry.name)
                if len(found) >= LIMITS['documents']:
                    break
        return sorted(found)

    @staticmethod
    def _hidden(folder: Path) -> bool:
        """Whether Remove from library hid this document. A damaged record hides nothing."""
        record = folder / 'document.json'
        if not record.is_file():
            return False
        found = disk._json(record)
        return isinstance(found, dict) and found.get('schema') == SCHEMA \
            and found.get('id') == folder.name and found.get('hidden') is True

    def _whole(self, place: Path, record: dict) -> bool:
        """Whether a revision's kept files are all there and match their hashes."""
        if self._state_of(place, record)[0] == 'missing':
            return False
        try:
            self._checked(place, record.get('markdown'))
            self._checked(place, record.get('original'), _original_limit(record))
        except (LibraryError, OSError):
            return False
        return True

    def _set_hidden(self, folder: Path, hidden: bool) -> None:
        """Write the document's own record whole. Hold the lock."""
        _forget(self.root)
        try:
            disk._atomic(folder / 'document.json', json.dumps(
                {'schema': SCHEMA, 'id': folder.name, 'hidden': hidden, 'changed_at': _now()},
                indent=2).encode() + b'\n')
        except OSError as failure:
            raise LibraryError(f'The library could not change it ({str(failure.strerror or failure).lower()}). '
                               'Nothing was changed; try again.') from None
        self._wrote(folder.name)

    @staticmethod
    def _checked(place: Path, part: dict | None, limit: int | None = None) -> bytes | None:
        """A representation's bytes, refused unless they match the hash it was kept with.
        Only a saved PDF is read up to LIMITS['pdf']; Markdown and originals stay within
        their own limits."""
        if not isinstance(part, dict) or not isinstance(part.get('file'), str):
            return None
        name = part['file']
        if '/' in name or name.startswith('.'):
            raise LibraryError(CHANGED)
        data = _bounded(place / name, limit or max(LIMITS['bytes'], LIMITS['text']))
        if _sha(data) != part.get('sha256'):
            raise LibraryError(CHANGED)
        return data

    # what a person sees of a document
    def _state_of(self, place: Path, record: dict) -> tuple[str, str | None]:
        conversion = record.get('conversion') or {}
        state = conversion.get('state') if conversion.get('state') in STATES else 'unreadable'
        problem = conversion.get('problem') if isinstance(conversion.get('problem'), str) else None
        for part in (record.get('markdown'), record.get('original')):
            if isinstance(part, dict) and isinstance(part.get('file'), str):
                path = place / part['file']
                if path.is_symlink() or not path.is_file():
                    return 'missing', MISSING
        if state == 'kept':
            return state, KEPT
        if state != 'readable':
            return state, problem or NO_TEXT
        return state, None

    def _row(self, place: Path, record: dict, first: str | None = None) -> dict:
        state, problem = self._state_of(place, record)
        original = record.get('original') if isinstance(record.get('original'), dict) else None
        pdf = record.get('pdf') if isinstance(record.get('pdf'), dict) else None
        formats = []
        if isinstance(record.get('markdown'), dict):
            formats.append('markdown')
        if pdf and pdf.get('state') == 'saved':
            formats.append('pdf')
        if isinstance(record.get('png'), dict) and record.get('kind') == 'infographic':
            formats.append('png')
        if original:
            formats.append('original')
        project = record.get('project') if isinstance(record.get('project'), dict) else None
        return {
            'id': record['id'], 'revision': record['revision'],
            'title': record.get('title') or 'Untitled',
            'kind': record['kind'], 'kind_label': KINDS[record['kind']],
            'origin': record.get('origin'), 'origin_label': ORIGINS.get(record.get('origin'), 'Upload'),
            'studio': record.get('studio'), 'studio_label': STUDIOS.get(record.get('studio'), 'Marketing Studio'),
            'author': record.get('author'), 'updated_at': record.get('created_at'),
            'created_at': first or record.get('created_at'),
            'formats': formats, 'format_labels': [FORMATS[name] for name in formats],
            'readable': state == 'readable', 'state': state, 'state_label': STATES[state],
            'problem': problem,
            'gaps': list((record.get('conversion') or {}).get('gaps') or [])[:20],
            'pdf': (pdf or {}).get('state'),
            'pdf_note': (pdf or {}).get('reason') if pdf and pdf.get('state') != 'saved' else None,
            'original_name': (original or {}).get('filename'),
            # What kind of file the original is and how large, so a file kept with no
            # readable text is still told from the others.
            'type': file_type((original or {}).get('filename')) if original else None,
            'bytes': (original or {}).get('bytes') if type((original or {}).get('bytes')) is int else None,
            'project': {'studio': project.get('studio'), 'title': project.get('title'),
                        'revision': project.get('revision')} if project else None,
            'scope': 'local',
        }

    def _same_png(self, place, head, wanted):
        part = head.get('png')
        if not isinstance(part, dict) or part.get('sha256') != wanted['sha256']:
            return False
        try:
            return self._checked(place, part, LIMITS['png']) is not None
        except (LibraryError, OSError):
            return False

    def _pdf_whole(self, place: Path, part: dict, hashed: bool = True) -> bool:
        """Whether a revision's saved PDF is there and is the one it was kept with: checked
        by its hash, or, without `hashed`, only by its size (cheap enough for a preview)."""
        if not isinstance(part, dict) or part.get('state') != 'saved':
            return False
        if not hashed:
            path = place / str(part.get('file') or '')
            return '/' not in str(part.get('file')) and not path.is_symlink() and path.is_file() \
                and path.stat().st_size == part.get('bytes')
        try:
            return self._checked(place, part, LIMITS['pdf']) is not None
        except (LibraryError, OSError):
            return False
