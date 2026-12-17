"""Infographic Studio's local page renderer: headless Chromium, no browser download or provider work.

It renders only a validated, self-contained SVG, at any page size in contracts.PRESETS
(portrait A4, US Letter, digital and tall poster; landscape widescreen 16:9 and social), to a PNG and a
paginated PDF. The caller supplies an installed headless executable and a new output folder.
A full render launches the renderer three times (measurements, PNG, PDF); `measure` checks
fonts, images and fit with one launch and draws nothing. exports.py turns a render into an
immutable, revision-bound delivery.
"""
from __future__ import annotations
from .contracts import Invalid

import base64
import html
import json
import math
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from .validation import image_size

SVG = 'http://www.w3.org/2000/svg'
MAX_SVG_BYTES = 46_000_000  # A bounded 32 MB raster expands when embedded as base64.
TAGS = {'svg', 'g', 'defs', 'clipPath', 'rect', 'circle', 'ellipse', 'line', 'polyline',
        'polygon', 'path', 'text', 'tspan', 'image', 'title', 'desc'}
ATTRS = {'id', 'viewBox', 'width', 'height', 'x', 'y', 'x1', 'x2', 'y1', 'y2', 'cx', 'cy',
         'r', 'rx', 'ry', 'd', 'points', 'fill', 'stroke', 'stroke-width', 'opacity',
         'fill-opacity', 'stroke-opacity', 'transform', 'font-family', 'font-size',
         'font-weight', 'text-anchor', 'dominant-baseline', 'dx', 'dy', 'href',
         'preserveAspectRatio', 'data-box', 'data-id', 'role', 'aria-label', 'clip-path'}


def safe_svg(text: str) -> str:
    return _sanitised(text)[0]


def _sanitised(text: str) -> tuple[str, set, bool, list]:
    """The one parse of a page's SVG: the sanitised text `safe_svg` returns, and what
    `document` needs from the same tree, in document order: the font families named, whether
    a text block names none, and each image's embedded reference. Re-serialising and parsing
    again would give the same three, so nothing is parsed twice."""
    if not isinstance(text, str) or len(text.encode('utf-8')) > MAX_SVG_BYTES:
        raise ValueError('The SVG exceeds the rendering limit.')
    if '<!' in text or '<?' in text:
        raise ValueError('The SVG must not contain declarations or external entities.')
    try:
        root = ET.fromstring(text)
    except ET.ParseError as failure:
        raise ValueError('The SVG cannot be read.') from failure
    if root.tag != '{' + SVG + '}svg':
        raise ValueError('Give one SVG document.')
    try:
        viewbox = [float(v) for v in root.get('viewBox', '').split()]
    except ValueError as failure:
        raise ValueError('The SVG needs a finite page viewBox.') from failure
    if len(viewbox) != 4 or not all(math.isfinite(v) for v in viewbox) \
            or viewbox[:2] != [0, 0] or min(viewbox[2:]) <= 0:
        raise ValueError('The SVG needs a finite positive page viewBox starting at zero.')
    clips = {element.get('id') for element in root.iter() if element.tag == '{' + SVG + '}clipPath'}
    families, unnamed, references = set(), False, []
    for element in root.iter():
        if not element.tag.startswith('{' + SVG + '}') or element.tag.split('}', 1)[1] not in TAGS:
            raise ValueError('The SVG contains an unsupported element.')
        if element.tag.endswith('}image') and not element.get('href'):
            raise ValueError('Every SVG image needs an embedded reference.')
        family = element.get('font-family')
        if family:
            families.add(family)
        elif element.tag.endswith('}text'):
            unnamed = True
        if element.tag.endswith('}image'):
            references.append(element.get('href'))
        for key, value in element.attrib.items():
            if key == 'clip-path':
                match = re.fullmatch(r'url\(#([A-Za-z][A-Za-z0-9_-]{0,100})\)', value)
                if not match or match[1] not in clips:
                    raise ValueError('An artwork clip must name an existing internal clipping path.')
                continue
            if key not in ATTRS or any(word in value.lower() for word in ('url(', 'javascript:', 'file:')):
                raise ValueError('The SVG contains an unsafe attribute or resource.')
            if key == 'href':
                if not element.tag.endswith('}image') or not re.fullmatch(
                        r'data:image/(?:png|jpeg);base64,[A-Za-z0-9+/=]+', value):
                    raise ValueError('Images must be embedded PNG or JPEG data.')
                try:
                    data = base64.b64decode(value.partition(',')[2], validate=True)
                except ValueError as failure:
                    raise ValueError('The embedded image cannot be decoded.') from failure
                if not (data.startswith(b'\x89PNG\r\n\x1a\n') if value.startswith('data:image/png;')
                        else data.startswith(b'\xff\xd8\xff')):
                    raise ValueError('The image bytes do not match their declared type.')
                image_size(data, 'image/png' if value.startswith('data:image/png;') else 'image/jpeg')
    ET.register_namespace('', SVG)
    return ET.tostring(root, encoding='unicode'), families, unnamed, references


def dimensions(preset: str) -> dict:
    """The PNG in pixels and the PDF page in points for a page size (contracts.PRESETS)."""
    from .contracts import PRESETS
    if preset not in PRESETS:
        raise ValueError('Choose A4, US Letter, digital portrait, tall poster, widescreen 16:9 or social landscape.')
    return {key: PRESETS[preset][key] for key in ('width_px', 'height_px', 'width_pt', 'height_pt')}


def document(svg: str, preset: str, fonts: list[str]) -> str:
    return _document(svg, preset, fonts)[0]


def _document(svg: str, preset: str, fonts: list[str]) -> tuple[str, str]:
    """The page to render and the sanitised SVG inside it, from one parse of `svg`."""
    d = dimensions(preset)
    svg, used, unnamed, references = _sanitised(svg)
    if not fonts or len(fonts) > 16 or any(not isinstance(f, str) or not re.fullmatch(
            r'[A-Za-z0-9][A-Za-z0-9 ._-]{0,100}', f) for f in fonts):
        raise ValueError('Name the actual local fonts the page requires.')
    if not used.issubset(fonts):
        raise ValueError('Every scene font must be listed for verification.')
    if unnamed:
        raise ValueError('Every text block must declare its actual local font.')
    # Only this trusted script runs; SVG scripts, styles, links and external images
    # have already been refused. local() verifies actual installed font faces.
    script = """
(async () => {
  const missing = [], invalidAssets = [], overflow = [], boxes = [];
  for (const [index, name] of FONTS.entries()) {
    try { await new FontFace('verified_' + index, 'local("' + name + '")').load(); }
    catch (_) { missing.push(name); }
  }
  await document.fonts.ready;
  const root = document.querySelector('svg');
  const images = [...document.querySelectorAll('#asset-checks img')];
  for (const [index, element] of [...root.querySelectorAll('image')].entries()) {
    const image = images[index];
    try {
      if (!image.complete) await new Promise(resolve => { image.onload = resolve; image.onerror = resolve; });
      if (!image.naturalWidth || !image.naturalHeight) throw Error();
      // DOM images participate in document load. decode() on an unattached Image
      // can remain pending after headless virtual time ends on Apple Silicon.
      const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
      canvas.getContext('2d').drawImage(image, 0, 0, 1, 1);
      canvas.getContext('2d').getImageData(0, 0, 1, 1);
    }
    catch (_) { invalidAssets.push(element.getAttribute('data-id') || element.id || 'unnamed'); }
  }
  for (const element of root.querySelectorAll('[data-box]')) {
    const allowed = element.getAttribute('data-box').split(/\\s+/).map(Number);
    const box = element.getBBox();
    if (allowed.length !== 4 || allowed.some(n => !Number.isFinite(n)) ||
        box.x < allowed[0] - .1 || box.y < allowed[1] - .1 ||
        box.x + box.width > allowed[0] + allowed[2] + .1 ||
        box.y + box.height > allowed[1] + allowed[3] + .1) {
      overflow.push(element.getAttribute('data-id') || element.id || 'unnamed');
    }
    boxes.push({id: element.getAttribute('data-id') || element.id,
      x: box.x, y: box.y, width: box.width, height: box.height});
  }
  const bounds = root.viewBox.baseVal;
  for (const element of root.children) {
    if (!element.getBBox || ['defs', 'title', 'desc'].includes(element.tagName)) continue;
    const box = element.getBBox();
    if (box.x < bounds.x - .1 || box.y < bounds.y - .1 ||
        box.x + box.width > bounds.x + bounds.width + .1 ||
        box.y + box.height > bounds.y + bounds.height + .1) overflow.push('page-bounds');
  }
  document.getElementById('metrics').textContent = JSON.stringify({missing_fonts: missing, invalid_assets: invalidAssets,
    overflow, boxes, complete: true});
})().catch(() => { document.getElementById('metrics').textContent = '{"complete":false}'; });
""".replace('FONTS', json.dumps(fonts))
    staged = ''.join('<img alt="" src="' + html.escape(reference, quote=True) + '">'
                     for reference in references)
    return f'''<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src 'self' data:">
<style>@page{{size:{d['width_pt']}pt {d['height_pt']}pt;margin:0}}
html,body{{margin:0;padding:0;overflow:hidden}}svg{{display:block;width:{d['width_px']}px;height:{d['height_px']}px}}
pre{{display:none}}@media print{{svg{{width:{d['width_pt']}pt;height:{d['height_pt']}pt}}}}</style>
</head><body><div id="asset-checks" hidden>{staged}</div>{svg}<pre id="metrics"></pre><script>{script}</script></body></html>''', svg


RENDER_ERRORS = {
    'renderer-unusable': ('The local renderer is missing or cannot run.', 'Check the renderer in Settings; choose an installed executable.'),
    'timeout': ('The local renderer timed out.', 'Retry preview. If it repeats, check the renderer and page size.'),
    'missing-fonts': ('Required page fonts are unavailable.', 'Install the chosen brand fonts or correct the page font requirements, then retry preview.'),
    'invalid-assets': ('An embedded image could not be decoded.', 'Replace the affected saved image, then retry preview.'),
    'layout-overflow': ('Required page content does not fit.', 'Review the page layout and text size before retrying preview.'),
    'invalid-output': ('The renderer returned incomplete or invalid output.', 'Check the renderer and retry preview; keep the saved composition.'),
    'unknown': ('The local preview could not finish.', 'Check the renderer and fonts in Settings, then retry preview. The diagnostic reference identifies this attempt.'),
}


class RenderError(Invalid):
    """A fixed, safe category, never a copy of subprocess diagnostics."""
    def __init__(self, category):
        self.category = category
        super().__init__(RENDER_ERRORS[category][0])


def _run(executable: Path, work: Path, arguments: list[str], timeout: int) -> str:
    args = [str(executable), '--headless', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--disable-component-update', '--disable-sync',
            '--disable-extensions', '--metrics-recording-only', '--hide-scrollbars',
            '--force-device-scale-factor=1', '--host-resolver-rules=MAP * ~NOTFOUND',
            '--user-data-dir=' + str(work / 'profile'), *arguments]
    env = {key: os.environ[key] for key in ('PATH', 'LANG', 'LC_ALL') if key in os.environ}
    env.update(HOME=str(work / 'home'), TMPDIR=str(work))
    (work / 'home').mkdir(exist_ok=True)
    try:
        process = subprocess.Popen(args, cwd=work, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
    except OSError as failure:
        raise RenderError('renderer-unusable') from failure
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as failure:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise RenderError('timeout') from failure
    if process.returncode != 0:
        raise RenderError('renderer-unusable')
    return output.decode('utf-8', errors='replace')


def png_size(path: Path) -> tuple[int, int]:
    try:
        with Path(path).open('rb') as stream:
            header = stream.read(24)
    except OSError as failure:
        raise RenderError('invalid-output') from failure
    if len(header) != 24 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise RenderError('invalid-output')
    return struct.unpack('>II', header[16:24])


def pdf_pages(path: Path) -> list[tuple[float, float]]:
    """Inspect the renderer's own ordinary PDF objects, not arbitrary input PDFs."""
    try:
        data = Path(path).read_bytes()
    except OSError as failure:
        raise RenderError('invalid-output') from failure
    if not data.startswith(b'%PDF-'):
        raise RenderError('invalid-output')
    pages = re.findall(rb'(?s)\b\d+\s+\d+\s+obj\b(.*?)\bendobj\b', data)
    sizes = []
    for page in pages:
        if re.search(rb'/Type\s*/Page\b', page):
            box = re.search(rb'/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]', page)
            if box is None:
                raise RenderError('invalid-output')
            sizes.append(tuple(float(value) for value in box.groups()))
    if not sizes:
        raise RenderError('invalid-output')
    return sizes


def _executable(executable) -> Path:
    try:
        executable = Path(executable).resolve(strict=True)
    except OSError as failure:
        raise RenderError('renderer-unusable') from failure
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise RenderError('renderer-unusable')
    return executable


def _measured(executable: Path, work: Path, uri: str, timeout: int) -> dict:
    """One renderer launch that reads the page's own measurements: fonts, images, fit."""
    output = _run(executable, work, ['--virtual-time-budget=2000', '--dump-dom', uri], timeout)
    match = re.search(r'<pre id="metrics">([^<]*)</pre>', output)
    if match is None or not match[1].strip():
        raise RenderError('invalid-output')
    try:
        metrics = json.loads(html.unescape(match[1]))
    except ValueError as failure:
        raise RenderError('invalid-output') from failure
    if not isinstance(metrics, dict) or not metrics.get('complete'):
        raise RenderError('invalid-output')
    if metrics.get('missing_fonts'):
        raise RenderError('missing-fonts')
    if metrics.get('invalid_assets'):
        raise RenderError('invalid-assets')
    if metrics.get('overflow'):
        raise RenderError('layout-overflow')
    return metrics


def measure(svg: str, *, preset: str, fonts: list[str], executable: Path, timeout: int = 30) -> dict:
    """Check fonts, embedded images and fit with one renderer launch, drawing no files: the
    check a build makes before it spends image-provider usage."""
    executable = _executable(executable)
    page = document(svg, preset, fonts)
    with tempfile.TemporaryDirectory(prefix='.infographic-measure-') as name:
        work = Path(name)
        source = work / 'scene.html'
        source.write_text(page, encoding='utf-8')
        return _measured(executable, work, source.as_uri(), timeout)


def render(svg: str, *, preset: str, fonts: list[str], executable: Path,
           destination: Path, timeout: int = 30, page_count: int = 1) -> dict:
    """Render into a new folder, publishing no partial result on failure. Three renderer
    launches: the measurements, the PNG and the PDF."""
    executable = _executable(executable)
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('The rendering attempt needs a new output folder.')
    parent = destination.parent.resolve(strict=True)
    d, (page, sanitised) = dimensions(preset), _document(svg, preset, fonts)
    if type(page_count) is not int or not 1 <= page_count <= 5:
        raise ValueError('Choose one to five pages.')
    d['height_px'] *= page_count
    if page_count > 1:
        # Measure and rasterize the full editable scene once. Print a separate
        # page-sized viewBox for each slice, so no text or chart is rasterized.
        from .contracts import PRESETS
        size = PRESETS[preset]
        root = ET.fromstring(sanitised)
        width, height = size['width'], size['height']
        if list(map(float, root.get('viewBox').split())) != [0, 0, width, height * page_count]:
            raise RenderError('invalid-output')
        page = page.replace('</head>', f"<style>svg{{height:{d['height_px']}px}}</style></head>")
    with tempfile.TemporaryDirectory(prefix='.infographic-render-', dir=parent) as name:
        work = Path(name)
        source = work / 'scene.html'
        source.write_text(page, encoding='utf-8')
        uri = source.as_uri()
        metrics = _measured(executable, work, uri, timeout)
        png, pdf = work / 'page.png', work / 'page.pdf'
        _run(executable, work, [f"--window-size={d['width_px']},{d['height_px']}",
                               '--screenshot=' + str(png), uri], timeout)
        if page_count > 1:
            panels = []
            for index in range(page_count):
                root.set('viewBox', f'0 {index * height} {width} {height}')
                panels.append(ET.tostring(root, encoding='unicode'))
            print_source = work / 'print.html'
            style = (f"@page{{size:{d['width_pt']}pt {d['height_pt']}pt;margin:0}}"
                     "html,body{margin:0;padding:0}svg{display:block;width:100%;height:99.9vh;"
                     "overflow:hidden;break-inside:avoid}svg+svg{break-before:page}")
            print_source.write_text('<!doctype html><meta charset="utf-8">'
                                    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
                                    '<style>' + style + '</style>' + ''.join(panels), encoding='utf-8')
            uri = print_source.as_uri()
        _run(executable, work, ['--no-pdf-header-footer', '--print-to-pdf=' + str(pdf), uri], timeout)
        if png_size(png) != (d['width_px'], d['height_px']):
            raise RenderError('invalid-output')
        pages = pdf_pages(pdf)
        if len(pages) != page_count or any(abs(actual - expected) > 1 for box in pages
                                for actual, expected in zip(box, (d['width_pt'], d['height_pt']))):
            raise RenderError('invalid-output')
        ready = work / 'ready'
        ready.mkdir()
        for path in (png, pdf):
            path.replace(ready / path.name)
        (ready / 'page.svg').write_text(sanitised, encoding='utf-8')
        (ready / 'measurements.json').write_text(json.dumps(metrics, indent=2) + '\n', encoding='utf-8')
        ready.rename(parent / destination.name)
    return {'preset': preset, **d, 'pdf_pages': page_count, 'measured_elements': len(metrics['boxes'])}
