"""What a person or a studio asks of the Document Library: the catalog, Select all
matching, a description, Remove from library or Restore, previews, downloads, a project's
pin, heads, a research bundle to import, and each studio's browsing filters, as a part of
`store.Library`."""
from __future__ import annotations

import copy
import json

from . import disk
from .converting import _picture
from .disk import _ending, _original_limit, _slug
from .terms import (FORMATS, HIDDEN, KINDS, LIMITS, MEDIA, ORIGINS, SCHEMA, STATES, STUDIOS,
                    UNKNOWN_MEDIA, LibraryError)


class Browsing:
    """Reading the library for a person or a studio; only Remove from library or Restore and
    a studio's filters write, each under the lock."""

    @staticmethod
    def _public(row: dict) -> dict:
        # A row may be the one this process keeps of catalog.json: nothing inside it leaves.
        return {key: copy.deepcopy(value) for key, value in row.items()
                if key not in ('search', 'key', 'operation', 'fingerprint', 'adopted')}

    def _matches(self, query='', kind=None, studio=None, origin=None, author=None, state=None,
                 hidden=False, rows=None):
        if kind not in (None, '', *KINDS) or studio not in (None, '', *STUDIOS) \
                or origin not in (None, '', *ORIGINS) or state not in (None, '', *STATES):
            raise LibraryError('Choose the filters this page offers.')
        if not isinstance(query or '', str) or len(query or '') > 200 \
                or not isinstance(author or '', str) or len(author or '') > 100:
            raise LibraryError('Search with at most 200 characters.')
        words = (query or '').casefold().split()
        who = (author or '').casefold().strip()
        rows = [row for row in (self._index() if rows is None else rows)
                if (hidden or not row.get('hidden')) and (not kind or row['kind'] == kind) and (not studio or row['studio'] == studio)
                and (not origin or row['origin'] == origin) and (not state or row['state'] == state)
                and (not who or who in (row.get('author') or '').casefold())
                and all(word in row['search'] for word in words)]
        rows.sort(key=lambda row: (row.get('updated_at') or '', row['title'].casefold()), reverse=True)
        return rows

    def catalog(self, query='', kind=None, studio=None, origin=None, author=None, state=None,
                offset=0, limit=25, hidden=False, summary=False) -> dict:
        """One page of documents that match, newest first: {'items', 'total', 'offset',
        'limit'}. Each item is a document's newest revision; no local path is given. A
        hidden document is left out unless `hidden` (Marketing Studio's Show hidden). With
        `summary`, what summary() says is added from the same reading of the index."""
        if type(offset) is not int or offset < 0 or type(limit) is not int \
                or not 1 <= limit <= LIMITS['page']:
            raise LibraryError(f"Ask for at most {LIMITS['page']} documents at a time.")
        every = self._index()
        rows = self._matches(query, kind, studio, origin, author, state, hidden, rows=every)
        return {'items': [self._public(row) for row in rows[offset:offset + limit]],
                'total': len(rows), 'offset': offset, 'limit': limit,
                **(self._summary(every) if summary else {})}

    def matching(self, readable_only=True, **filters) -> list[dict]:
        """Every readable document the filters match, as {'id', 'revision'}: what "Select all
        matching" chooses. A hidden document is never chosen. Refused when more match than
        a project can take at once."""
        rows = [row for row in self._matches(**filters) if row['readable'] or not readable_only]
        if len(rows) > LIMITS['matching']:
            raise LibraryError(f"{len(rows)} documents match. Narrow the filters to at most "
                               f"{LIMITS['matching']} before selecting all of them.")
        return [{'id': row['id'], 'revision': row['revision']} for row in rows]

    def describe(self, ident, revision=None, loaded=None) -> dict:
        """A revision's row with its document's head and revisions. `loaded` is the
        (folder, record) of that revision when the caller has already read it."""
        place, record = loaded if loaded is not None else self._record(ident, revision)
        folder = place.parent.parent
        first = self._revision(folder, 1)
        row = self._row(place, record, (first or {}).get('created_at'))
        head = self._head(folder)
        row['head'] = head['revision'] if head else record['revision']
        row['revisions'] = self._numbers(folder)[-50:]
        row['hidden'] = self._hidden(folder)
        return row

    def hide(self, ident, hidden=True) -> dict:
        """Remove from library (`hidden`) or Restore: the document leaves, or comes back to,
        the catalog and Add from library. No revision or file is deleted or changed, and a
        project that pinned it keeps its own copy. Returns its row."""
        if type(hidden) is not bool:
            raise LibraryError('Say whether to remove the document or restore it.')
        with self.lock:
            folder = self._folder(ident)
            if self._head(folder) is None:
                raise LibraryError('That document has no complete revision in the library, so '
                                   'it cannot be removed or restored. Nothing was changed.')
            if self._hidden(folder) != hidden:
                self._set_hidden(folder, hidden)
        return self.describe(ident)

    def summary(self) -> dict:
        """{'hidden': how many documents are hidden, 'imported': whether any was added as
        existing work}. Nothing is written but the search index."""
        return self._summary(self._index())

    @staticmethod
    def _summary(rows) -> dict:
        return {'hidden': sum(1 for row in rows if row.get('hidden')),
                'imported': any(row.get('adopted') for row in rows)}

    def preview(self, ident, revision=None) -> dict:
        """A revision's readable Markdown, as plain text and bounded. Its hash is checked."""
        place, record = self._record(ident, revision)
        row = self.describe(ident, record['revision'], loaded=(place, record))
        text = ''
        if row['state'] == 'readable':
            data = self._checked(place, record.get('markdown'))
            text = (data or b'').decode('utf-8', 'replace')
        shown = text[:LIMITS['preview']]
        return {**row, 'text': shown, 'truncated': len(text) > len(shown),
                'characters': len(text)}

    def download(self, ident, revision, which) -> tuple[str, str, bytes]:
        """(file name, media type, bytes) of one representation, checked against its hash."""
        place, record = self._record(ident, revision)
        stem = _slug(record.get('title') or 'document')
        if which == 'markdown':
            data = self._checked(place, record.get('markdown'))
            name, media = f'{stem}.md', 'text/markdown'
        elif which == 'original':
            part = record.get('original') or {}
            data = self._checked(place, part, _original_limit(record))
            name = part.get('filename') or f'{stem}{_ending(part.get("file") or "")}'
            # Only a type the library reads goes out under its own media type; whatever
            # else a record says, any other file is a plain download.
            media = part.get('media') if part.get('media') in MEDIA.values() else UNKNOWN_MEDIA
        elif which == 'png' and record.get('kind') == record.get('studio') == 'infographic':
            if type(revision) is not int or revision < 1:
                raise LibraryError('Choose a saved revision for this image.')
            data = self._checked(place, record.get('png'), LIMITS['png'])
            if not _picture(data):
                raise LibraryError('This revision has no usable PNG.')
            name, media = f'{stem}-r{revision}.png', 'image/png'
        elif which == 'pdf':
            part = record.get('pdf') or {}
            data = self._checked(place, part, LIMITS['pdf']) if part.get('state') == 'saved' else None
            name, media = f'{stem}.pdf', 'application/pdf'
        else:
            raise LibraryError('Choose Markdown, the original or the PDF.')
        if data is None:
            raise LibraryError(f'This revision has no {FORMATS.get(which, which)} version.')
        return name, media, data

    def snapshot(self, ident, revision) -> dict:
        """What a project pins of one revision: its readable text, its original when it has
        one, and the hashes they were kept with. An unreadable or changed revision is
        refused with why, before the project changes."""
        if type(revision) is not int:
            raise LibraryError('Choose a revision of the document by its number.')
        place, record = self._record(ident, revision)
        state, problem = self._state_of(place, record)
        title = record.get('title') or 'Untitled'
        if self._hidden(place.parent.parent):
            raise LibraryError(HIDDEN.format(title=title))
        if state != 'readable':
            raise LibraryError(f'"{title}" cannot be added: {problem}')
        text = self._checked(place, record.get('markdown')).decode('utf-8')
        original = record.get('original') if isinstance(record.get('original'), dict) else None
        # A research item is taken as its report: its bundle is no studio's source file, and
        # comes out only through research_archive, for a studio importing it.
        if record['kind'] == 'research':
            original = None
        data = self._checked(place, original) if original else None
        name = (original or {}).get('filename') if data is not None else None
        return {'id': record['id'], 'revision': record['revision'], 'title': title,
                'kind': record['kind'], 'studio': record.get('studio'),
                'name': name or f'{_slug(title)}.md', 'original': data, 'text': text,
                'content_sha256': record['markdown']['sha256'],
                'original_sha256': (original or {}).get('sha256') if data is not None else None}

    def heads(self, ids) -> dict:
        """{id: its newest revision, or None when it is no longer in the library or was
        removed from it}."""
        found = {}
        for ident in list(ids)[:200]:
            try:
                folder = self._folder(ident)
                head = None if self._hidden(folder) else self._head(folder)
            except LibraryError:
                head = None
            found[ident] = head['revision'] if head else None
        return found

    def research_archive(self, ident, revision) -> dict:
        """A research revision's bundle as kept, for a studio importing it (research.py):
        {'id', 'revision', 'title', 'studio', 'archive': bytes, 'archive_sha256',
        'content_sha256', 'research'}. The archive and the report are checked against the
        hashes they were kept with; another kind, a removed document or one that is not
        whole is refused with why."""
        if type(revision) is not int:
            raise LibraryError('Choose a revision of the document by its number.')
        place, record = self._record(ident, revision)
        title = record.get('title') or 'Research'
        if record['kind'] != 'research' or not isinstance(record.get('original'), dict):
            raise LibraryError('That document is not research the library kept, so it has no '
                               'research bundle to import.')
        if self._hidden(place.parent.parent):
            raise LibraryError(HIDDEN.format(title=title))
        state, problem = self._state_of(place, record)
        if state != 'readable':
            raise LibraryError(f'"{title}" cannot be imported: {problem}')
        self._checked(place, record.get('markdown'))
        data = self._checked(place, record['original'], LIMITS['research'])
        return {'id': record['id'], 'revision': record['revision'], 'title': title,
                'studio': record.get('studio'), 'archive': data,
                'archive_sha256': record['original']['sha256'],
                'content_sha256': record['markdown']['sha256'],
                'research': copy.deepcopy(record.get('research'))}

    # browsing filters, per studio
    FILTERS = {'kind': KINDS, 'studio': STUDIOS, 'origin': ORIGINS, 'state': STATES}

    def filters(self, studio) -> dict:
        """What this studio last browsed with. Never a selection: only filters."""
        if studio not in STUDIOS:
            raise LibraryError('Name a studio.')
        found = disk._json(self._state() / 'filters.json')
        kept = ((found or {}).get('studios') or {}).get(studio) if isinstance(found, dict) else None
        if not isinstance(kept, dict):
            return {}
        return {key: value for key, value in kept.items()
                if key in self.FILTERS and value in self.FILTERS[key]}

    def remember(self, studio, filters) -> dict:
        if studio not in STUDIOS or not isinstance(filters, dict) \
                or set(filters) - set(self.FILTERS) \
                or any(value not in (None, '', *self.FILTERS[key]) for key, value in filters.items()):
            raise LibraryError('Choose the filters this page offers.')
        clean = {key: value for key, value in filters.items() if value}
        with self.lock:
            path = self._state() / 'filters.json'
            found = disk._json(path)
            studios = dict(found.get('studios') or {}) if isinstance(found, dict) \
                and isinstance(found.get('studios'), dict) else {}
            studios[studio] = clean
            self._state().mkdir(exist_ok=True, mode=0o700)
            disk._atomic(path, json.dumps({'schema': SCHEMA, 'studios': studios}, indent=2).encode())
        return clean
