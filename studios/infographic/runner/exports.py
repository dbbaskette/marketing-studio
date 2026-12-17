"""Immutable revision-bound local delivery, with no assistant or image-provider call."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import tempfile

from . import render, svg
from .contracts import Invalid, basis, canonical, digest
from .validation import identifier, require, validate_project, sha, input_basis, text
from .workspace import _read

FORMATS = {'png': ('page.png', 'image/png'), 'pdf': ('page.pdf', 'application/pdf'),
           'svg': ('page.svg', 'image/svg+xml'), 'text': ('page.txt', 'text/plain; charset=utf-8')}


def validate_manifest(value, export_id, project=None):
    require(isinstance(value, dict) and value.get('schema') == 1 and value.get('id') == export_id
            and identifier(export_id) and type(value.get('revision')) is int and value['revision'] >= 0
            and type(value.get('draft')) is bool and isinstance(value.get('files'), list)
            and len(value['files']) == 4 and text(value.get('font_caveat'), limit=2000), 'The delivery manifest is incomplete or has changed identity.')
    input_basis(value.get('basis'))
    require(all(sha(value.get(k)) for k in ('scene_digest', 'checks_digest', 'approval_digest', 'measurement_sha256')),
            'The delivery has invalid content identities.')
    seen = set()
    for item in value['files']:
        require(isinstance(item, dict) and item.get('format') in FORMATS and item['format'] not in seen,
                'The delivery must contain each of its four formats exactly once.')
        kind = item['format']; seen.add(kind)
        require(item.get('file') == 'exports/' + export_id + '/' + FORMATS[kind][0]
                and item.get('mime') == FORMATS[kind][1] and sha(item.get('sha256'))
                and type(item.get('bytes')) is int and 0 < item['bytes'] <= (46_000_000 if kind == 'svg' else 32_000_000),
                'An exported file changed its identity, type or bounded size.')
    if project is not None:
        require(value['revision'] == project['revision'] and value['basis'] == basis(project)
                and value['scene_digest'] == digest(project['scene']) and value['checks_digest'] == digest(project['checks'])
                and value['approval_digest'] == digest(project['approval']), 'The saved delivery does not belong to this exact checked revision.')
    return value


def manifests(store, project, *, glance=False):
    """Validated delivery metadata only; no raster/source reads or provider work. `glance`
    (workspace.Store.read) is for showing only: a manifest validated earlier is not validated
    again while its file is unchanged."""
    ident = project['id']
    root = store._project(ident) / 'exports'
    require(not root.is_symlink(), 'The export directory cannot be a link.')
    if not root.exists():
        return []
    found = []
    for folder in root.iterdir():
        if folder.name.startswith('e_') and not folder.is_symlink() and folder.is_dir():
            try:
                manifest = store.checked_json(
                    f'projects/{ident}/exports/{folder.name}/manifest.json', 100_000,
                    lambda value: validate_manifest(value, folder.name), glance=glance)
            except (OSError, ValueError):
                continue
            found.append({**manifest, 'current': manifest['basis'] == basis(project)
                          and manifest['scene_digest'] == digest(project['scene'])})
    return sorted(found, key=lambda item: (item['revision'], not item['draft']), reverse=True)


def build(store, ident, *, expected_revision, executable, draft=False, renderer=render.render):
    from . import visual_review
    with store.locked():
        project = store.read(ident)
        store.expect(project, expected_revision)
        validate_project(project)
        if not draft:
            from .contracts import require_current
            require_current(project, 'Preparing the approved files')
        require(draft or project['approval'] is not None, 'Approve this exact checked page before creating final exports.')
        require(draft or visual_review.checked(store, project),
                'The visual review changed. Run checks and approve the latest review before final export.')
        if not draft:
            from .sources import read as read_source
            for source in project['sources']:read_source(store,project,source)
        scene_id = digest(project['scene'])
        key = 'e_' + digest({'project': project, 'draft': draft})[:24]
        marker = f'projects/{ident}/exports/{key}/manifest.json'
        folder = store._project(ident) / 'exports' / key
        require(not folder.parent.is_symlink() and not folder.is_symlink(), 'Export folders cannot be links.')
        if folder.exists():
            manifest = validate_manifest(json.loads(_read(store.root, marker, 100_000)), key, project)
            require(manifest['draft'] == draft, 'The saved delivery changed its approval label.')
            for item in manifest['files']:
                raw = _read(store.root, f'projects/{ident}/' + item['file'], 64_000_000)
                require(hashlib.sha256(raw).hexdigest() == item['sha256'], 'A prior delivery is damaged; restore its exact files before retrying.')
            return manifest
    require(project['scene'].get('art_mode') != 'editorial' or
            any(e['kind'] == 'artwork' for e in project['scene']['elements']),
            'Finish the editorial artwork or switch to an editable layout before previewing.')
    # Render outside the project lock; adopt only on the unchanged content revision.
    with tempfile.TemporaryDirectory(prefix='infographic-export-') as temp:
        output = Path(temp) / 'page'
        count = project['scene'].get('page_count', 1)
        renderer(svg.compose(store, project, draft=draft), preset=project['brief']['preset'],
                 fonts=[project['brand']['font']], executable=executable, destination=output,
                 **({'page_count': count} if count > 1 else {}))
        dimensions = render.dimensions(project['brief']['preset'])
        require(render.png_size(output / 'page.png') == (dimensions['width_px'], count * dimensions['height_px']),
                'The exported PNG does not match its selected dimensions.')
        pages = render.pdf_pages(output / 'page.pdf')
        require(len(pages) == count and all(abs(a - b) <= 1 for box in pages for a, b in zip(box,
                (dimensions['width_pt'], dimensions['height_pt']))), 'The export must contain every page at its selected physical size.')
        measurement_bytes = (output / 'measurements.json').read_bytes()
        require(len(measurement_bytes) <= 100_000, 'The renderer measurement report exceeds its limit.')
        measurement = json.loads(measurement_bytes)
        require(measurement.get('complete') is True and not any(measurement.get(k) for k in
                ('missing_fonts', 'invalid_assets', 'overflow')), 'Resolve actual renderer findings before delivery.')
        (output / 'page.txt').write_text(svg.accessible_text(project, draft=draft), encoding='utf-8')
        files = []
        payload = {}
        for kind, (name, mime) in FORMATS.items():
            path = output / name
            require(path.is_file() and not path.is_symlink() and path.stat().st_size <= (46_000_000 if kind == 'svg' else 32_000_000),
                    'The exported file is missing, unsafe or too large.')
            raw = path.read_bytes()
            relative = 'exports/' + key + '/' + name
            files.append({'format': kind, 'file': relative, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'mime': mime})
            payload[relative] = raw
        manifest = {'schema': 1, 'id': key, 'revision': project['revision'], 'basis': basis(project),
                    'scene_digest': scene_id, 'checks_digest': digest(project['checks']),
                    'approval_digest': digest(project['approval']), 'draft': draft,
                    'measurement_sha256': hashlib.sha256(measurement_bytes).hexdigest(),
                    'font_caveat': project['brand']['font_license'], 'files': files}
        with store.locked():
            current = store.read(ident)
            store.expect(current, expected_revision)
            require(basis(current) == basis(project) and current['approval'] == project['approval'],
                    'The page changed during export. The earlier approved delivery is kept.')
            require(draft or visual_review.checked(store, current),
                    'The visual review changed during export. Run checks and approve its latest decision.')
            if not draft:
                for source in current['sources']:read_source(store,current,source)
            if folder.exists():
                # A concurrent identical export may have finished while this one rendered.
                return validate_manifest(json.loads(_read(store.root, marker, 100_000)), key, project)
            pending = 'exports/.pending_' + secrets.token_hex(12)
            for relative, raw in payload.items():
                store.write_blob(ident, pending + '/' + Path(relative).name, raw)
            store.write_blob(ident, pending + '/measurements.json', measurement_bytes)
            store.write_blob(ident, pending + '/manifest.json', canonical(manifest))
            os.rename(store._project(ident) / pending, folder)
        return manifest


def measure(store, ident, *, expected_revision, executable, renderer=None):
    """Check the saved page's fonts, images and fit before image-provider usage is spent,
    drawing and keeping no files (one renderer launch). An injected renderer (a test double)
    draws into a temporary folder and its measurements are read instead."""
    project = store.read(ident)
    store.expect(project, expected_revision)
    composed = svg.compose(store, project, draft=True)
    fonts = [project['brand']['font']]
    if renderer is None or renderer is render.render:
        return render.measure(composed, preset=project['brief']['preset'], fonts=fonts, executable=executable)
    with tempfile.TemporaryDirectory(prefix='infographic-measure-') as temp:
        output = Path(temp) / 'page'
        renderer(composed, preset=project['brief']['preset'], fonts=fonts, executable=executable, destination=output)
        metrics = json.loads((output / 'measurements.json').read_bytes()[:100_000])
    require(metrics.get('complete') is True and not any(metrics.get(k) for k in
            ('missing_fonts', 'invalid_assets', 'overflow')), 'Resolve actual renderer findings before delivery.')
    return metrics


def read(store, ident, export_id, kind):
    require(identifier(export_id) and kind in FORMATS, 'Choose a listed local export and format.')
    store.read(ident)
    manifest = validate_manifest(json.loads(_read(store.root, f'projects/{ident}/exports/{export_id}/manifest.json', 100_000)), export_id)
    item = next((item for item in manifest['files'] if item['format'] == kind), None)
    require(item is not None and item['file'] == 'exports/' + export_id + '/' + FORMATS[kind][0],
            'The requested format is absent or its delivery identity is invalid.')
    raw = _read(store.root, f'projects/{ident}/' + item['file'], 46_000_000 if kind == 'svg' else 32_000_000)
    require(hashlib.sha256(raw).hexdigest() == item['sha256'], 'The exported bytes no longer match their immutable identity.')
    return FORMATS[kind][1], raw
