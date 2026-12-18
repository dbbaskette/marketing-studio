"""What the Document Library keeps of what it is given: an upload's text read by its type's
reader and made readable Markdown, and finished work's PDF as `retain` and `adopt` take it.
Nothing here writes or holds the lock."""
from __future__ import annotations

from studio_core import source_documents

from .disk import _sha
from .terms import LIMITS, MEDIA, LibraryError


def _read(data: bytes, kind: str) -> dict:
    """What a type's reader reads of an upload. A PowerPoint file and a spreadsheet are
    read as the source editor reads them (`research_sources.read`)."""
    if kind in ('pptx', 'xlsx'):
        from studio_core import research_sources
        return research_sources.read(data, kind, source_documents.extract)
    return source_documents.extract(data, kind)


def _markdown(found: dict, kind: str) -> str:
    """Readable Markdown from what an extractor read: page headings for a PDF, slide
    headings for a PowerPoint file, a spreadsheet's sheets under their names as they were
    read, paragraphs for the rest. Nothing is added that the document did not say."""
    text = found['text']
    if kind in ('text', 'xlsx'):
        return text
    parts = []
    if kind == 'pptx':
        # A slide's shapes are one passage each: gather them under the slide they are on.
        slides = {}
        for place in found['locations']:
            passage = text[place['start']:place['end']].strip()
            if passage:
                slides.setdefault(place['label'].split(' / ')[0], []).append(passage)
        return '\n\n'.join(f'## {slide}\n\n' + '\n\n'.join(said) for slide, said in slides.items()).strip() + '\n'
    for place in found['locations']:
        passage = text[place['start']:place['end']].strip()
        if not passage:
            continue
        parts.append(f"## {place['label']}\n\n{passage}" if kind == 'pdf' else passage)
    return '\n\n'.join(parts).strip() + '\n'


def _picture(data: bytes | None) -> bool:
    """Limit the browser image surface even for exports from an existing workspace."""
    if not isinstance(data, bytes) or not 57 <= len(data) <= LIMITS['png']:
        return False
    if not data.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR') or not data.endswith(b'IEND\xaeB\x60\x82'):
        return False
    width, height = int.from_bytes(data[16:20], 'big'), int.from_bytes(data[20:24], 'big')
    return 0 < width <= 16384 and 0 < height <= 65536 and width * height <= 64_000_000


def _png_part(png, studio, kind, files):
    if png is None:
        return None
    if studio != 'infographic' or kind != 'infographic' or not _picture(png):
        raise LibraryError('Choose an approved Infographic Studio PNG.')
    files['content.png'] = png
    return {'file': 'content.png', 'media': 'image/png', 'bytes': len(png), 'sha256': _sha(png)}


def _pdf_part(pdf, shown: str, files: dict) -> dict | None:
    """The record of finished work's PDF as `retain` and `adopt` take it, its bytes added to
    `files` as `content.pdf` when it is saved. `pdf` is None, {'state': 'needs-export',
    'reason': str} while no PDF exists, or {'state': 'saved', 'data': bytes}: a PDF the
    studio already exported and checked is of exactly this work, up to LIMITS['pdf'] bytes,
    kept as it is, never made or converted here; the library checks only that it is a PDF."""
    if isinstance(pdf, dict) and pdf.get('state') == 'saved':
        data = pdf.get('data')
        if type(data) is not bytes or not data.startswith(b'%PDF-'):
            raise LibraryError('A PDF is kept only once it has been exported.')
        if len(data) > LIMITS['pdf']:
            raise LibraryError(f'The PDF of "{shown}" is larger than the library keeps.')
        files['content.pdf'] = data
        return {'state': 'saved', 'file': 'content.pdf', 'media': MEDIA['.pdf'],
                'bytes': len(data), 'sha256': _sha(data)}
    if pdf is None or (isinstance(pdf, dict) and pdf.get('state') == 'needs-export'
                       and isinstance(pdf.get('reason'), str)):
        return {'state': 'needs-export', 'reason': pdf['reason'][:300]} if pdf else None
    raise LibraryError('A PDF is kept only once it has been exported.')
