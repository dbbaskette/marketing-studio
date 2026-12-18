"""The Document Library's words and limits: its refusal, the kinds, origins, studios,
formats and states a record may name, the types it reads, and the sentences it says.
Nothing here reads or writes; see store.py for the record contract."""
from __future__ import annotations

import re


class LibraryError(ValueError):
    """A refusal, in a sentence a person can act on."""


class _NoReader(Exception):
    """An upload of a type the library keeps and does not read."""


SCHEMA = 1
PRODUCT = 'Studios Document Library'
KINDS = {'upload': 'Uploaded document', 'blog': 'Blog', 'presentation': 'Presentation',
         'training': 'Training material', 'infographic': 'Infographic',
         'research': 'Research'}
ORIGINS = {'upload': 'Upload', 'created': 'Created here', 'link': 'Link',
           'google': 'Google document', 'imported': 'Imported'}
STUDIOS = {'marketing': 'Marketing Studio', 'blog': 'Blog Studio',
           'presentation': 'Presentation Studio', 'training': 'Training Studio',
           'infographic': 'Infographic Studio'}
FORMATS = {'markdown': 'Markdown', 'original': 'Original', 'pdf': 'PDF', 'png': 'PNG'}
STATES = {'readable': 'Readable', 'needs-text': 'Needs text', 'unreadable': 'Cannot be read',
          'kept': 'Kept as a file', 'missing': 'Files missing'}
# The types whose text is read, by ending: every other file is kept as the file it is.
READERS = {'.txt': 'text', '.md': 'text', '.markdown': 'text', '.html': 'html', '.htm': 'html',
           '.docx': 'docx', '.pdf': 'pdf', '.pptx': 'pptx', '.xlsx': 'xlsx'}
MEDIA = {'.txt': 'text/plain', '.md': 'text/markdown', '.markdown': 'text/markdown',
         '.html': 'text/html', '.htm': 'text/html', '.pdf': 'application/pdf',
         '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
         '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
         '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
UNKNOWN_MEDIA = 'application/octet-stream'     # a file of any other type: only ever a download
TYPES = {'.txt': 'Text', '.md': 'Markdown', '.markdown': 'Markdown', '.html': 'HTML', '.htm': 'HTML',
         '.docx': 'Word', '.pdf': 'PDF', '.pptx': 'PowerPoint', '.xlsx': 'Excel'}
ENDING = re.compile(r'^\.[a-z0-9]{1,16}$')    # an ending a kept file's own name may carry
INDEX = 2                   # the search index's own format: rows say a file's type and size
LIMITS = {'bytes': 8_000_000,       # one original, as the studios' supplied documents take
          'text': 8_000_000,        # bytes of one revision's Markdown
          'documents': 5_000,       # documents a catalog reads
          'revisions': 1_000,       # revisions one document keeps
          'page': 50,               # rows one catalog page gives
          'preview': 20_000,        # characters a preview shows
          'matching': 40,           # documents "all matching" may choose at once
          'png': 32_000_000,        # approved Infographic Studio export
          'pdf': 50_000_000,        # bytes of one finished deck's PDF
          'research': 16_000_000}   # bytes of one research bundle, zipped (Harness Research's
                                    # own import limit); every other original keeps 'bytes'
IDENT = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
KEY = re.compile(r'^(blog|presentation|training|infographic):[A-Za-z0-9][A-Za-z0-9._-]{0,159}$')
# Verified research a studio kept (research.py): `<studio>:<project>:research`. Finished work's
# KEY never holds a second colon, so a project's research is never its finished work.
RESEARCH_KEY = re.compile(r'^(blog|presentation|training|infographic):[A-Za-z0-9][A-Za-z0-9._-]{0,159}:research$')
BUNDLE_FILE = 'original.zip'    # a research revision's bundle, as one archive
OPERATION = re.compile(r'^[a-f0-9]{32}$')
RECORD_LIMIT = 256_000      # bytes of one revision.json
EXCERPT = 4_000             # characters of each document's text the search index keeps
NAME = 120                  # characters in an uploaded file's name
TITLE = 200                 # characters in a title
KEPT = ('It is kept as the file it is. The library cannot read text from this type of file, so it '
        'cannot be used as a source. To use its words, add a text, Word, PowerPoint, Excel or PDF '
        'version.')
NO_TEXT = ('It has no readable text yet. Upload a text or Word version of it, then choose '
           'that one. Nothing is read from pictures automatically.')
CHANGED = ('Its files in the library changed after they were kept, so it cannot be used. '
           'Upload it again.')
MISSING = 'Its files are missing from the library folder. Upload it again.'
HIDDEN = ('"{title}" was removed from the library, so it cannot be added. Restore it in '
          'Marketing Studio’s Library first.')
WAIT = 10.0         # seconds a write waits for the library's lock
STALE = 3600        # seconds before a hidden half-made revision is cleared away
