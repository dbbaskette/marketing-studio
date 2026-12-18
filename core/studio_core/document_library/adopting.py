"""Existing work in the Document Library: what it holds under each key and each studio's
uploads, and Add existing work to library's write (adopt.py previews and confirms it), as a
part of `store.Library`."""
from __future__ import annotations

import json

from .converting import _pdf_part, _png_part
from .disk import _ending, _kept_name, _plain, _sha
from .terms import KEY, KINDS, LIMITS, MEDIA, NAME, NO_TEXT, ORIGINS, TITLE, UNKNOWN_MEDIA, LibraryError


class Adopting:
    """Finished and existing work found again by its key, and existing work added explicitly."""

    # existing work, added explicitly (adopt.py)
    def keyed(self, keys) -> dict:
        """{key: what the library holds under it now} for the keys it has: the document,
        its newest revision, its title and the hashes of its Markdown, its original, its PNG and its
        saved PDF (None when it has none, or when that file is gone or another size). Keys
        the library does not hold are left out. Nothing is written."""
        return self._keyed(keys, self._index())

    def _keyed(self, keys, rows) -> dict:
        wanted = {key for key in list(keys)[:LIMITS['documents']] if isinstance(key, str)}
        found = {}
        for row in rows:
            key = row.get('key')
            if key not in wanted or key in found:
                continue
            try:
                place, head = self._record(row['id'])
            except LibraryError:
                continue
            found[key] = {'id': head['id'], 'revision': head['revision'],
                          'title': head.get('title'),
                          'markdown': (head.get('markdown') or {}).get('sha256'),
                          'original': (head.get('original') or {}).get('sha256'),
                          'pdf': head['pdf'].get('sha256')
                          if self._pdf_whole(place, head.get('pdf'), hashed=False) else None,
                          'whole': self._state_of(place, head)[0] != 'missing',
                          'hidden': bool(row.get('hidden'))}
            png = head.get('png')
            if isinstance(png, dict) and self._same_png(place, head, png):
                found[key]['png'] = png['sha256']
        return found

    def uploaded(self, studio) -> dict:
        """{original's SHA-256: {'id', 'revision'}} for the files this studio kept as uploads
        (Keep in library), newest revision of each. Nothing is written."""
        return self._uploaded(studio, self._index())

    def _uploaded(self, studio, rows) -> dict:
        found = {}
        for row in rows:
            if row.get('studio') != studio or row.get('kind') != 'upload' or row.get('key'):
                continue
            try:
                _, head = self._record(row['id'])
            except LibraryError:
                continue
            digest = (head.get('original') or {}).get('sha256')
            if isinstance(digest, str):
                found.setdefault(digest, {'id': head['id'], 'revision': head['revision']})
        return found

    def held(self, keys, studios) -> tuple[dict, dict]:
        """(what keyed(keys) gives, {studio: what uploaded(studio) gives}) from one reading
        of the search index. Nothing is written."""
        rows = self._index()
        return self._keyed(keys, rows), {studio: self._uploaded(studio, rows) for studio in studios}

    def adopt(self, key, studio, kind, origin, title, text='', original=None, filename=None,
              project=None, author=None, native=None, gaps=(), pdf=None, png=None) -> dict:
        """Keep existing work a person chose to add, found again by its key as `retain`
        finds finished work: readable Markdown when it has text, its original bytes when it
        has a file, and `native`, what the studio calls it (its own ID, revision, roles,
        voice and style), recorded as it was given. The same key reuses its document and a
        revision is added only when the title, the text, the original or a saved PDF
        changed, so adding again adds nothing. Returns {'document', 'revision', 'changed'}.

        `pdf` is what `retain` takes, and only an adapter that checked the PDF against the
        exact revision it was made from passes it as 'saved' (a delivered deck's PDF by the
        deck file it rendered, an approved infographic's by its export's manifest); every
        other PDF is left out, never passed as the original. Blog Studio and Training Studio
        keep none. Existing work with no saved PDF never takes away one the library already
        keeps of the same text: that is the same work, so nothing is added."""
        if not isinstance(key, str) or not KEY.match(key) or key.split(':', 1)[0] != studio:
            raise LibraryError('Name the existing work by its studio and its own ID.')
        if kind not in KINDS or kind == 'research' or origin not in ORIGINS:
            raise LibraryError('Say what kind of work this is and where it came from.')
        shown = _plain(title, TITLE) or 'Untitled'
        text = text if isinstance(text, str) else ''
        encoded = text.encode('utf-8') if text.strip() else b''
        if len(encoded) > LIMITS['text']:
            raise LibraryError(f'"{shown}" is longer than the library keeps for one document.')
        files, part = {}, None
        if original is not None:
            plain = _plain(filename, NAME)
            if type(original) is not bytes or not original or plain is None \
                    or any(c in plain for c in '/\\:') or plain.startswith('.'):
                raise LibraryError(f'"{shown}" has no file the library can keep.')
            if len(original) > LIMITS['bytes']:
                raise LibraryError(f'"{shown}" is larger than 8 MB, the most one document can be.')
            ending = _ending(plain)
            files[_kept_name(ending)] = original
            part = {'file': _kept_name(ending), 'filename': plain, 'media': MEDIA.get(ending, UNKNOWN_MEDIA),
                    'bytes': len(original), 'sha256': _sha(original)}
        if not encoded and part is None:
            raise LibraryError(f'"{shown}" has no text or file to keep.')
        kept_pdf = _pdf_part(pdf, shown, files)
        kept_png = _png_part(png, studio, kind, files)
        try:
            described = json.dumps(native if native is not None else {}, ensure_ascii=False)
        except (TypeError, ValueError):
            raise LibraryError('Describe the existing work with plain values.') from None
        if not isinstance(native, (dict, type(None))) or len(described) > 8_000:
            raise LibraryError('Describe the existing work in at most 8,000 characters.')
        notes = [note for note in (_plain(gap, 300) for gap in list(gaps)[:20]) if note]
        held = None
        if isinstance(project, dict):
            held = {'studio': studio, 'id': _plain(project.get('id'), 160),
                    'title': _plain(project.get('title'), TITLE) or shown,
                    'revision': project.get('revision') if type(project.get('revision')) in (int, str) else None}
        record = {'title': shown, 'kind': kind, 'origin': origin, 'studio': studio, 'key': key,
                  'project': held, 'author': _plain(author, 100) if author else None,
                  'operation': None, 'original': part, 'markdown': None, 'pdf': kept_pdf,
                  'native': json.loads(described) if native is not None else None,
                  'adopted': True,
                  'conversion': {'method': f'{studio}-existing-v1',
                                 'state': 'readable' if encoded else 'needs-text',
                                 'gaps': notes, 'problem': None if encoded else NO_TEXT}}
        if encoded:
            files['content.md'] = encoded
            record['markdown'] = {'file': 'content.md', 'bytes': len(encoded),
                                  'sha256': _sha(encoded), 'characters': len(text)}
        if kept_png:
            record['png'] = kept_png
        with self.lock:
            existing = next((row['id'] for row in self._index() if row.get('key') == key), None)
            if existing:
                place, head = self._record(existing)
                same = (head.get('title') == shown
                        and (head.get('markdown') or {}).get('sha256') == (record['markdown'] or {}).get('sha256')
                        and (head.get('original') or {}).get('sha256') == (part or {}).get('sha256'))
                held_pdf = head.get('pdf') or {}
                if (kept_pdf or {}).get('state') == 'saved':
                    # a saved PDF is the same only when the head keeps exactly it, whole
                    same = same and held_pdf.get('sha256') == kept_pdf['sha256'] \
                        and self._pdf_whole(place, held_pdf)
                if same and kept_png:
                    same = self._same_png(place, head, kept_png)
                if same and self._state_of(place, head)[0] != 'missing':
                    return {'document': existing, 'revision': head['revision'], 'changed': False}
            self._tidy()
            kept = self._write(existing, record, files)
        return {'document': kept['id'], 'revision': kept['revision'], 'changed': True}
