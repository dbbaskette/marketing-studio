"""One bounded action dispatcher for native commands and authenticated HTTP."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import stat

from . import brand, computer, evidence, history, scene, settings, sources, stories
from .author import Author
from .contracts import Invalid, MAX_RECORD_BYTES
from .engine import Engine
from .image_jobs import Jobs
from .images.codex import Codex
from .images.gemini import Gemini
from .validation import require


def source_bytes(value):
    require(isinstance(value, str) and len(value) <= 22_000_000, 'Supply bounded base64 source bytes.')
    try:
        return base64.b64decode(value, validate=True)
    except ValueError as failure:
        raise Invalid('The source bytes are not valid base64.') from failure


def load_json(path, *, limit=MAX_RECORD_BYTES):
    path = Path(path)
    require(not any(p.is_symlink() for p in (path, *path.parents)), 'JSON input files cannot traverse links.')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'Choose a regular JSON file.')
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, 'The JSON input exceeds its size limit.')
    return json.loads(raw)


def engine(store):
    chosen = settings.snapshot()
    assistant = chosen['assistant']
    def codex_adapter(folder):
        return Codex(folder, model=assistant['model'], effort=assistant['effort'])
    if assistant['agent'] != 'codex':
        # Codex drawing for another assistant uses Codex's own defaults, not that assistant's model.
        def codex_adapter(folder):
            return Codex(folder)
        codex_adapter.configuration = {'agent': 'codex', 'model': None, 'effort': None}
    else:
        codex_adapter.configuration = dict(assistant)
    from studio_core.runtime import assistant_command
    codex_adapter.preflight = lambda: require(assistant_command('codex') is not None, 'Install or select an available Codex CLI before starting image work.')
    adapters = {'codex': codex_adapter}
    image_model = chosen.get('image_model') or chosen['native'].get('gemini_model')
    if image_model:
        from studio_core import graphics
        def gemini_adapter(folder):
            return Gemini(folder, model=image_model, key=graphics.key)
        gemini_adapter.configuration = {'model': image_model, 'api': 'interactions', 'image_size': '2K'}
        gemini_adapter.preflight = lambda: require(bool(graphics.key()), 'Save a Gemini API key in Marketing Studio, Shared settings, Document graphics, before starting image work.')
        adapters['gemini'] = gemini_adapter
    found = Engine(store, executable=chosen['renderer'], adapters=adapters, assistant=Author(assistant))
    found.configuration = chosen
    return found


# Unknown fields are refused rather than silently influencing a stage worker.
FIELDS = {
    'source': {'data', 'kind', 'name', 'selection', 'replace_id', 'acknowledge_warnings'},
    'source-import': {'capture_id', 'replace_id', 'acknowledge_warnings'},
    'team-preview': {'export_id', 'include_editable', 'source_ids', 'asset_ids'},
    'team-share': {'export_id', 'include_editable', 'source_ids', 'asset_ids','inventory_digest','expected_head','expected_claim','expected_connection','confirm_private'},
    'google-deliver': {'export_id', 'request_id', 'account', 'folder', 'reconcile'},
    'facts': {'data'}, 'stories': {'data'}, 'select': {'story_id'}, 'story-copy': {'story_id', 'copy'}, 'brand': {'data'},
    'fit-story': set(), 'layout': {'arrangement'}, 'visual-layout': {'poster'}, 'image-brief': {'data', 'edit'},
    'image-start': {'brief_id', 'provider', 'request_id', 'operation', 'parent'},
    'image-cancel': {'request_id'}, 'image-recover': {'request_id'}, 'art-direct': set(), 'build': {'request_id', 'art_mode'}, 'compose-image': {'asset_id'},
    'suggest': {'automatic', 'fresh', 'saved_only'}, 'edit-text': {'element_id', 'text'},
    'preview': set(), 'check': set(), 'review': {'export_id', 'observations', 'then_check', 'copy_checked'}, 'approve': {'then_export'},
    'export': {'draft'}, 'restore': {'revision', 'sha256'},
    'inspect-images': {'then_check'}, 'revise-art': {'change', 'preserve', 'request_id'},
    'compare': {'before', 'after'}, 'repair': {'request_id'}, 'revise-story': {'story_id', 'block_id', 'instruction'},
    'library': {'picks', 'acknowledge_warnings'}, 'library-update': {'document', 'revision', 'acknowledge_warnings'},
    'library-keep': {'export_id'},
    'keep-stale': {'part'}, 'refresh-page': set(),
}


def _then(sent, key):
    require(type(sent.get(key, False)) is bool, 'Choose the follow-on step explicitly.')
    return sent.get(key, False)


def shape(sent):
    """An action's verb, infographic ID and expected revision, once its fields are checked."""
    require(isinstance(sent, dict), 'Supply one Infographic Studio action.')
    verb, ident, revision = sent.get('action'), sent.get('id'), sent.get('expected_revision')
    require(isinstance(verb, str) and verb in FIELDS
            and set(sent) <= {'action', 'id', 'expected_revision'} | FIELDS[verb],
            'Choose a supported action and only its listed fields.')
    require(isinstance(ident, str) and type(revision) is int, 'Every action needs an infographic ID and expected revision.')
    return verb, ident, revision


def action(found, sent):
    verb, ident, revision = shape(sent)
    store = found.store
    # Validate the shared revision before costly or filesystem work.
    if verb == 'image-start':
        from .validation import identifier
        require(identifier(sent.get('request_id')), 'Choose an owned image request identity.')
        if (store._project(ident) / 'jobs' / sent['request_id'] / 'intent.json').exists():
            jobs = Jobs(store, found.adapters)
            jobs.intent(ident, expected_revision=revision, brief_id=sent.get('brief_id'), provider=sent.get('provider'),
                        request_id=sent['request_id'], operation=sent.get('operation', 'generate'), parent=sent.get('parent'))
            return {'state': 'existing', 'attempt_id': sent['request_id'], 'automatic_retry': False, 'recovery': jobs.recovery(ident)}
    if verb == 'google-deliver':
        from . import google_delivery
        return google_delivery.execute(store, ident, expected_revision=revision, **{k: sent[k] for k in FIELDS[verb] if k in sent})
    store.expect(store.read(ident), revision)
    if verb in ('team-preview','team-share'):
        from . import team
        method=team.preview if verb=='team-preview' else team.share
        return method(store,ident,expected_revision=revision,**{k:sent[k] for k in FIELDS[verb] if k in sent})
    if verb == 'source':
        raw = source_bytes(sent.get('data'))
        return sources.capture(store, ident, raw, kind=sent.get('kind', 'text'), name=sent.get('name', 'Pasted information'),
                               selection=sent.get('selection'), replace_id=sent.get('replace_id'), expected_revision=revision,
                               acknowledge_warnings=sent.get('acknowledge_warnings', False))
    if verb in ('library', 'library-update', 'library-keep'):
        # The shared Document Library: context is chosen, or a newer revision taken, only
        # when asked, and refused while work runs; nothing starts research or a provider.
        from . import library
        busy = {'research': getattr(found, 'research', None), 'activity': getattr(found, 'activity', None),
                'acknowledge_warnings': sent.get('acknowledge_warnings', False)}
        if verb == 'library':
            return library.choose(store, ident, sent.get('picks'), expected_revision=revision, **busy)
        if verb == 'library-update':
            return library.update(store, ident, sent.get('document'), sent.get('revision'),
                                  expected_revision=revision, **busy)
        return library.keep(store, ident, sent.get('export_id'))
    if verb == 'source-import':
        from . import intake
        return intake.adopt(store, ident, sent.get('capture_id'), replace_id=sent.get('replace_id'),
                            expected_revision=revision, acknowledge_warnings=sent.get('acknowledge_warnings', False))
    if verb == 'facts': return evidence.adopt(store, ident, sent.get('data'), expected_revision=revision)
    if verb == 'stories': return stories.adopt(store, ident, sent.get('data'), expected_revision=revision)
    if verb == 'story-copy':
        return stories.edit_copy(store, ident, sent.get('story_id'), sent.get('copy'), expected_revision=revision)
    if verb == 'select': return stories.select(store, ident, sent.get('story_id'), expected_revision=revision)
    if verb == 'brand': return brand.adopt(store, ident, sent.get('data'), expected_revision=revision)
    if verb == 'fit-story':
        from . import page_fit
        project = store.read(ident)
        store.expect(project, revision)
        require(project['scene'] is None, 'A page already exists. Review the current draft.')
        try:
            fit = page_fit.shorter(project)
        except Invalid as issue:
            return {'problem': str(issue)}
        return {'removed': fit['omitted_captions']}
    if verb == 'layout': return scene.adopt(store, ident, expected_revision=revision, arrangement=sent.get('arrangement', 'infographic'))
    if verb == 'visual-layout':
        if _then(sent, 'poster'):
            project = scene.tall_poster(store, ident, expected_revision=revision)
        else:
            project = scene.adopt(store, ident, expected_revision=revision, arrangement='infographic')
        return found.preview(ident, expected_revision=project['revision'])
    if verb == 'art-direct': return found.prepare_art(ident, expected_revision=revision)
    if verb == 'inspect-images':
        then = _then(sent, 'then_check')
        review = found.inspect_images(ident, expected_revision=revision)
        return found.check_after(ident, review, expected_revision=revision) if then else review
    if verb == 'repair': return found.repair(ident, expected_revision=revision, request_id=sent.get('request_id'))
    if verb == 'revise-story': return found.revise_story(ident, sent.get('story_id'), sent.get('block_id'), sent.get('instruction'), expected_revision=revision)
    if verb == 'revise-art': return found.revise_art(ident, sent.get('change'), sent.get('preserve'),
                            expected_revision=revision, request_id=sent.get('request_id'))
    if verb == 'compare': return history.compare(store, ident, sent.get('before'), sent.get('after'))
    if verb in ('keep-stale', 'refresh-page'):
        # Out-of-date work after a brief or source change: keep it as it is, or lay the page out again.
        from . import stale
        if verb == 'keep-stale': return stale.keep(store, ident, sent.get('part'), expected_revision=revision)
        return stale.refresh_page(found, ident, expected_revision=revision)
    if verb == 'build':
        return found.build(ident, expected_revision=revision, request_id=sent.get('request_id'),
                           art_mode=sent.get('art_mode'))
    if verb == 'image-brief': return found.image_direction(ident, sent.get('data'), edit=sent.get('edit'), expected_revision=revision)
    if verb == 'image-start':
        config = getattr(found, 'configuration', None)
        if config:
            require(sent.get('provider') == config['image_provider'], 'Change Document graphics in Shared settings before selecting another image provider.')
        require(sent.get('provider') in found.adapters, 'Configure the selected image adapter and model before starting image work.')
        preflight = getattr(found.adapters[sent['provider']], 'preflight', None)
        if preflight: preflight()
        jobs = Jobs(store, found.adapters)
        jobs.intent(ident, expected_revision=revision, brief_id=sent.get('brief_id'), provider=sent.get('provider'),
                    request_id=sent.get('request_id'), operation=sent.get('operation', 'generate'), parent=sent.get('parent'))
        return jobs.execute(ident, sent['request_id'])
    if verb == 'image-cancel': return Jobs(store, found.adapters).cancel(ident, sent.get('request_id'), expected_revision=revision)
    if verb == 'image-recover':
        recovered = Jobs(store, found.adapters).recover(ident, sent.get('request_id'), expected_revision=revision)
        if recovered['adopted']:
            project = store.read(ident)
            attempt = next(a for a in project['attempts'] if a['id'] == sent['request_id'])
            project = found.compose_asset(ident, attempt['asset_ids'][0], expected_revision=project['revision'])
            return found.preview(ident, expected_revision=project['revision'])
        return recovered
    if verb == 'compose-image': return found.compose_asset(ident, sent.get('asset_id'), expected_revision=revision)
    if verb == 'suggest':
        require(type(sent.get('automatic', False)) is bool, 'Automatic draft must be an explicit boolean choice.')
        return found.propose(ident, expected_revision=revision, automatic=sent.get('automatic', False), fresh=sent.get('fresh', False),
                             saved_only=sent.get('saved_only', False))
    if verb == 'edit-text': return found.edit_text(ident, sent.get('element_id'), sent.get('text'), expected_revision=revision)
    if verb == 'preview': return found.preview(ident, expected_revision=revision)
    if verb == 'check': return found.check(ident, expected_revision=revision)
    if verb == 'review':
        then = _then(sent, 'then_check')
        review = found.manual_review(ident, sent.get('export_id'), sent.get('observations'), expected_revision=revision, copy_checked=_then(sent, 'copy_checked'))
        return found.check_after(ident, review, expected_revision=revision) if then else review
    if verb == 'approve':
        if _then(sent, 'then_export'):
            return found.approve_and_export(ident, expected_revision=revision)
        return found.approve(ident, expected_revision=revision)
    if verb == 'export':
        require(type(sent.get('draft', False)) is bool, 'Draft delivery must be an explicit boolean choice.')
        return found.preview(ident, expected_revision=revision, draft=sent.get('draft', False))
    if verb == 'restore': return history.restore(store, ident, sent.get('revision'), expected_revision=revision, fingerprint=sent.get('sha256'))
    raise Invalid('Unsupported Infographic Studio action.')
