"""One checked native desk workflow, shared by conversation commands and the page."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import secrets

from . import build_recovery, brand, checks, evidence, exports, history, image_brief, labels, planning_responses, progress, scene, sources, stories, visual_review
from .contracts import Invalid, Stopped, basis, canonical, digest
from .assistant_failure import AssistantFailure
from .validation import REQUIRED_CHECKS, records, require, text
from .workspace import _read, file_lock

NO_RENDERER = ('No page renderer is set up on this computer, so the page cannot be drawn. '
               'Open Settings, Page renderer, choose one, then build the page again.')


class Engine:
    def __init__(self, store, *, executable=None, renderer=None, adapters=None, assistant=None):
        self.store = store
        self.executable = executable or os.environ.get('INFOGRAPHIC_STUDIO_RENDERER')
        self.renderer = renderer
        self.adapters = adapters or {}
        self.assistant = assistant
        self.progress = lambda label: None

    def inspect(self, ident):
        # Shown only, so read once and at a glance (workspace.Store.read): the revision, the
        # review, the image requests and the sources are each looked at once and handed on.
        project = self.store.read(ident, glance=True)
        from .image_jobs import Jobs
        from .google_delivery import listing
        from . import library
        review = visual_review.latest(self.store, project)
        review_checked = visual_review.checked(self.store, project, review)
        deliveries = self.deliveries(ident, project, review_checked=review_checked, glance=True)
        # Every revision the page names is a page revision (history.Pages): the history read
        # below seeds it, so naming deliveries and approvals reads little more.
        pages = history.Pages(self.store, ident)
        listed = history.entries(self.store, ident, pages=pages)
        for delivery in deliveries:
            delivery['page_revision'] = pages.of(delivery['revision'])
        sent = listing(self.store, ident, project, (review, review_checked))
        for one in sent:
            one['page_revision'] = pages.of(one['revision'])
        # The kept Document Library entry records the saved revision; the page names its page
        # revision, worked out here for entries kept before `page_revision` was recorded.
        kept = library.status(self.store, ident)
        if kept and type(kept.get('revision')) is int and 'page_revision' not in kept:
            kept['page_revision'] = pages.of(kept['revision'])
        recovery = build_recovery.read(self.store, ident, project=project)
        jobs = Jobs(self.store, self.adapters)
        pending = jobs.recovery(ident, project)
        from . import editorial, technical
        selected = next((s for s in project['stories'] if s['id'] == project['selected_story']), None)
        return {'local_design': technical.mode(project, selected), 'editorial_available': editorial.eligible(project, selected), 'workflow_recovery': recovery, 'project': project, 'history': listed, 'page_revision': pages.of(project['revision']),
                'approval_words': progress.approved_words(project['approval'], pages.of) if project['approval'] else None,
                'planning_response': planning_responses.status(self.store, project),
                'source_findings': evidence.findings(project['facts']),
                'recovery': pending,
                'image_history': jobs.history(ident, project, pending),
                'visual_review': review, 'review_checked': review_checked,
                'google_deliveries': sent, 'deliveries': deliveries,
                'library': {'sources': library.marked(self.store, project),
                            'kept': kept,
                            'own': library.own(self.store, ident)},
                'elements': labels.elements(project), 'readiness': progress.readiness(project, recovery, deliveries),
                'roadmap': progress.roadmap(project, deliveries, review=review, review_checked=review_checked,
                                            page=pages.of)}

    def deliveries(self, ident, project=None, *, review_checked=None, glance=False):
        """Saved deliveries, each saying whether it is the approved current one. `project` and
        `review_checked` when the caller has just read them. `glance` is for showing the desk
        only: sources that were verified in full are then looked at by stat (sources.unchanged)
        and manifests are not validated again. Every decision leaves it off and reads every byte."""
        project = self.store.read(ident) if project is None else project
        found = exports.manifests(self.store, project, glance=glance)
        if not found:
            return []
        if review_checked is None:
            review_checked = visual_review.checked(self.store, project)
        verified = sources.unchanged if glance else sources.read
        try:
            for source in project['sources']:verified(self.store,project,source)
            sources_intact=True
        except (ValueError,OSError):sources_intact=False
        for manifest in found:
            manifest['approved_current'] = (not manifest['draft'] and project['approval'] is not None
                and manifest['revision'] == project['revision']
                and manifest['approval_digest'] == digest(project['approval'])
                and manifest['checks_digest'] == digest(project['checks'])
                and review_checked and sources_intact)
        return found

    def propose(self, ident, *, expected_revision, automatic=False, fresh=False, saved_only=False):
        with file_lock(self.store._project(ident) / 'jobs/author.lock'):
            return self._propose(ident, expected_revision=expected_revision, automatic=automatic, fresh=fresh, saved_only=saved_only)

    def _propose(self, ident, *, expected_revision, automatic=False, fresh=False, saved_only=False):
        """The page may request a confined author; a conversation supplies its own data."""
        project = self.store.read(ident)
        self.store.expect(project, expected_revision)
        require(bool(project['sources']), 'Add supplied information before asking for story suggestions.')
        require(type(fresh) is bool, 'A fresh planning request must be an explicit choice.')
        answer = planning_responses.load(self.store, project)
        require(type(saved_only) is bool and not (saved_only and fresh), 'Choose either the saved plan or a new one.')
        require(not saved_only or answer is not None, 'The saved plan changed. Reopen the infographic to see the current step.')
        if answer is None or fresh:
            require(self.assistant is not None, 'No planning assistant is configured. Use the conversation commands to author facts and stories.')
            captured = [{'id': source['id'], 'text': sources.read(self.store, project, source)}
                        for source in project['sources']]
            require(sum(len(item['text']) for item in captured) <= 120_000,
                    'The selected material exceeds one planning job. Select a smaller explicit source scope.')
            self.progress('Reading sources and finding the story')
            answer = self.assistant.propose(project['brief'], captured)
            require(isinstance(answer, dict) and set(answer) == {'facts', 'stories'},
                    'The assistant did not return a facts-and-stories proposal. Existing work is kept.')
            planning_responses.save(self.store, project, answer)
        else:
            self.progress('Checking the saved planning response')
        self.progress('Checking the proposed facts and story')
        require(isinstance(answer, dict) and set(answer) == {'facts', 'stories'},
                'The assistant did not return a facts-and-stories proposal. Existing work is kept.')
        with self.store.locked():
            current = self.store.read(ident)
            self.store.expect(current, expected_revision)
            try:
                rejected = {}
                facts = evidence.validated_proposal(self.store, current, answer, rejected=rejected)
                candidate = deepcopy(current)
                candidate['facts'] = facts
                proposals = stories.usable_proposals(candidate, answer['stories'], rejected=rejected)
                changes = {'facts': facts, 'stories': proposals}
                if automatic:
                    require(not proposals[0].get('omissions'), 'The recommended story omits required content. Choose a direction explicitly.')
                    changes['selected_story'] = proposals[0]['id']
            except Invalid as failure:
                planning_responses.rejected(self.store, ident, failure)
                raise AssistantFailure('proposal-review') from failure
            # A newly suggested set of facts and stories makes both whole parts again (stale.py (b)).
            result = self.store.change_locked(current, changes, remade=('facts', 'stories'))
            planning_responses.accepted(self.store, ident)
            return result

    def prepare_art(self, ident, *, expected_revision):
        with file_lock(self.store._project(ident) / 'jobs/author.lock'):
            return self._prepare_art(ident, expected_revision=expected_revision)

    def _prepare_art(self, ident, *, expected_revision):
        project = self.store.read(ident)
        self.store.expect(project, expected_revision)
        require(self.assistant is not None and project['scene'] is not None,
                'Compose the page and configure an assistant before asking for art direction.')
        require(bool(project['scene'].get('art_regions')),
                'This story needs no artwork; do not start decorative image generation.')
        self.progress('Writing the art direction')
        direction = self.assistant.art_direction(project)
        return self.image_direction(ident, direction, expected_revision=expected_revision)

    def can_draw(self):
        """Whether a page renderer this computer can run is set up."""
        return bool(self.renderer is not None or self.executable and Path(self.executable).is_file()
                    and os.access(self.executable, os.X_OK))

    def build(self, ident, *, expected_revision, request_id, art_mode=None):
        with file_lock(self.store._project(ident) / 'jobs/build.lock'):
            from .validation import identifier
            require(identifier(request_id), 'Give this build an owned request identity.')
            current = self.store.read(ident)
            self.store.expect(current, expected_revision)
            if art_mode is None:
                from . import editorial
                selected = next((s for s in current['stories'] if s['id'] == current['selected_story']), None)
                # Existing pages keep their choice. Unattended local-only builds never opt into a new image job.
                art_mode = 'editorial' if (not current['scene'] and editorial.eligible(current, selected)
                    and any(b['illustration'] for b in selected['blocks'])) else 'story'
                if selected and not current['scene'] and not any(b['illustration'] for b in selected['blocks']):
                    from . import technical
                    art_mode = technical.mode(current, selected)
            require(art_mode in ('editorial', 'story', 'illustrated', 'diagram', 'technical', 'data', 'shorten', 'multipage'), 'Choose an available artwork option.')
            require(current['scene'] is None or art_mode == 'story',
                    'An existing layout already defines its artwork. Open the saved page to continue.')
            # Said before anything is started, in words: a missing renderer is a setting to
            # fix, not a failed step to retry.
            require(self.can_draw(), NO_RENDERER)
            checkpoint = {'step': 'composition', 'completed': [], 'asset': None, 'revision': expected_revision}
            build_recovery.keep(self.store, ident, checkpoint['step'])
            try:
                result = self._build(ident, expected_revision=expected_revision, request_id=request_id, checkpoint=checkpoint, art_mode=art_mode)
                build_recovery.keep(self.store, ident, checkpoint['step'], checkpoint['completed'], state='complete', revision=checkpoint['revision'])
                return result
            except Exception as failure:
                values = {'asset_id': checkpoint['asset']} if checkpoint['step'] == 'place-artwork' else {}
                if checkpoint['step'] == 'composition':
                    values['request_id'] = request_id
                    if art_mode != 'story': values['art_mode'] = art_mode
                build_recovery.keep(self.store, ident, checkpoint['step'], checkpoint['completed'], state='failed', error=failure, values=values, revision=checkpoint['revision'])
                raise

    def _build(self, ident, *, expected_revision, request_id, checkpoint=None, art_mode='story'):
        """Explicit page build: plan, author art direction, generate if needed, compose, preview."""
        checkpoint = checkpoint if checkpoint is not None else {'step': 'composition', 'completed': [], 'asset': None, 'revision': expected_revision}
        from .image_jobs import Jobs
        from .validation import identifier
        require(identifier(request_id), 'Give this build an owned request identity.')
        project = self.store.read(ident)
        self.store.expect(project, expected_revision)
        require(project['selected_story'] is not None, 'Choose the story before building its page.')
        require(self.can_draw(), NO_RENDERER)
        if project['scene'] is None:
            project = scene.adopt_best(self.store, ident, expected_revision=project['revision'], art_mode=art_mode)
        checkpoint['completed'] = ['Page composition']
        checkpoint['revision'] = project['revision']
        # One full render per build: the page is drawn once, after any artwork is placed. Only
        # when an image request is about to be made are fonts and fit measured first (one
        # renderer launch), so provider usage is never spent on a page that cannot be drawn.
        if project['scene'].get('art_regions') and not any(e['kind'] == 'artwork' for e in project['scene']['elements']):
            checkpoint['step'] = 'artwork'
            active = Jobs(self.store, self.adapters).recovery(ident)
            require(not active, 'An earlier image request is pending or uncertain. Recover it explicitly; this build did not resubmit it.')
            completed = next((a for a in reversed(project['attempts']) if a['state'] == 'complete' and a['asset_ids']
                              and all(a['basis'][key] == basis(project)[key] for key in a['basis'] if key != 'assets')), None)
            if completed:
                asset_id = completed['asset_ids'][0]
            else:
                selected = getattr(self, 'configuration', {}).get('image_provider')
                require(selected in self.adapters, 'Configure the selected image adapter and model before building artwork.')
                preflight = getattr(self.adapters[selected], 'preflight', None)
                if preflight: preflight()
                checkpoint['step'] = 'font-check'
                self.measure(ident, expected_revision=project['revision'])
                checkpoint['completed'].append('Font and layout preflight')
                checkpoint['step'] = 'artwork'
                if not project['image_briefs'] or project['image_briefs'][-1]['basis'] != basis(project):
                    project = self.prepare_art(ident, expected_revision=project['revision'])
                jobs = Jobs(self.store, self.adapters)
                jobs.intent(ident, expected_revision=project['revision'], brief_id=project['image_briefs'][-1]['id'],
                            provider=selected, request_id=request_id)
                self.progress('Illustrating and typesetting the full page' if project['scene'].get('art_mode') == 'editorial'
                              else 'Generating the explanatory artwork')
                answer = jobs.execute(ident, request_id)
                if answer['state'] != 'complete' or not answer['adopted']:
                    # The page is still drawn as it stands, so the person sees it without
                    # asking for a preview; the image outcome is what this build says.
                    return self._drawn_anyway(ident, answer)
                project = self.store.read(ident)
                asset_id = next(a for a in project['attempts'] if a['id'] == request_id)['asset_ids'][0]
            checkpoint['step'] = 'place-artwork'
            checkpoint['revision'] = project['revision']
            checkpoint['asset'] = asset_id
            checkpoint['completed'].append('Saved artwork')
            project = self.compose_asset(ident, asset_id, expected_revision=project['revision'])
            checkpoint['step'] = 'preview'
            checkpoint['revision'] = project['revision']
            checkpoint['completed'].append('Placed artwork')
            return self.preview(ident, expected_revision=project['revision'])
        checkpoint['step'] = 'preview'
        return self.preview(ident, expected_revision=project['revision'])

    def _drawn_anyway(self, ident, answer):
        try:
            current = self.store.read(ident)
            if current['scene'] is not None and current['scene'].get('art_mode') != 'editorial':
                return {**answer, 'preview': self.preview(ident, expected_revision=current['revision'])}
        except Stopped:
            raise
        except Exception:
            pass    # the image outcome stands; a failed preview keeps its own receipt
        return answer

    def measure(self, ident, *, expected_revision):
        """Fonts, images and fit of the saved page, measured without drawing files."""
        self.progress('Checking fonts and layout')
        if self.executable is None and self.renderer is None:
            from .render import RenderError
            raise RenderError('renderer-unusable')
        return exports.measure(self.store, ident, expected_revision=expected_revision,
                               executable=self.executable, renderer=self.renderer)

    def image_direction(self, ident, direction, *, expected_revision, edit=None):
        with self.store.locked():
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            brief = image_brief.make(project, direction, edit=edit)
            return self.store.change_locked(project, {'image_briefs': [brief]})

    def inspect_images(self, ident, *, expected_revision):
        from .visual_review import inspect
        self.progress('Inspecting the actual page with your assistant')
        return inspect(self, ident, expected_revision=expected_revision)

    def revise_story(self, ident, story_id, block_id, instruction, *, expected_revision):
        require(text(instruction, limit=4000) and self.assistant is not None, 'Describe the revision and configure an assistant first.')
        with file_lock(self.store._project(ident) / 'jobs/author.lock'):
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            story = next((s for s in project['stories'] if s['id'] == story_id), None)
            require(story is not None, 'Choose an existing story.')
            if block_id is not None:
                require(block_id in {b['id'] for b in story['blocks']}, 'Choose an existing named story block.')
            self.progress('Revising the selected story')
            revised = self.assistant.revise_story(project, story, block_id, instruction)
            require(isinstance(revised, dict) and revised.get('id') == story_id, 'The revision must retain the story identity.')
            records(revised.get('blocks'), 'Revised story blocks')
            if block_id is not None:
                require({k: v for k, v in revised.items() if k != 'blocks'} == {k: v for k, v in story.items() if k != 'blocks'}
                        and [b for b in revised.get('blocks', []) if b['id'] != block_id] == [b for b in story['blocks'] if b['id'] != block_id]
                        and [b['id'] for b in revised.get('blocks', [])] == [b['id'] for b in story['blocks']],
                        'The assistant changed content outside the requested block. No revision was adopted.')
            proposals = [revised if s['id'] == story_id else s for s in project['stories']]
            with self.store.locked():
                current = self.store.read(ident)
                self.store.expect(current, expected_revision)
                verified = stories.verify(current, proposals)
                return self.store.change_locked(current, {'stories': verified, 'selected_story': None})

    def repair(self, ident, *, expected_revision, request_id):
        project = self.store.read(ident)
        self.store.expect(project, expected_revision)
        review = visual_review.latest(self.store, project)
        defects = [f for f in (review or {}).get('findings', []) if f['blocking']]
        if defects and any(e['kind'] == 'artwork' for e in project['scene']['elements']):
            return self.revise_art(ident, '\n'.join(f['region_id'] + ': ' + f['correction'] for f in defects),
                'Preserve all other subjects, relationships, empty label regions, brand and composition.',
                expected_revision=expected_revision, request_id=request_id, automatic=True)
        require(project['scene'] is not None, 'Build a scene before requesting repair.')
        visual_review.consume_repair(self.store, ident, expected_revision=expected_revision, kind='layout')
        arrangement = 'infographic' if project['scene'].get('visual_version') else (
            'columns' if project['scene'].get('arrangement') != 'columns' else 'stack')
        if project['scene'].get('art_mode') in ('technical', 'data', 'shorten', 'multipage'):
            changed = scene.adopt_best(self.store, ident, expected_revision=expected_revision)
        else:
            changed = scene.adopt(self.store, ident, expected_revision=expected_revision, arrangement=arrangement)
        return self.preview(ident, expected_revision=changed['revision'])

    def _placed_direction(self, project, asset):
        # Placement invalidates the working brief. Its immediate predecessor must
        # prove the same page, input set and completed request for this asset.
        previous = self.store.history(project['id'], revision=project['revision'] - 1, limit=1)
        if not previous or project.get('stale'):
            return None
        prior = previous[0]
        if prior['revision'] + 1 != project['revision'] or not prior['scene']:
            return None
        current = basis(project)
        if any(current[k] != v for k, v in basis(prior).items() if k != 'scene'):
            return None
        def layout(scene):
            page = deepcopy(scene)
            page['elements'] = [e for e in page['elements'] if e['kind'] != 'artwork']
            # Composition places drawing marks behind the illustration and text
            # in front. Normalize that stable partition on both sides, retaining
            # every label, bound, reference and within-layer drawing order.
            if page.get('visual_version'):
                page['elements'].sort(key=lambda e: e['kind'] not in ('shape', 'connector'))
            for region in page['art_regions']:
                region['asset_id'] = None
            return page

        if layout(prior['scene']) != layout(project['scene']):
            return None
        for attempt in reversed(prior['attempts']):
            if attempt['state'] != 'complete' or asset not in attempt['asset_ids']:
                continue
            for brief in prior['image_briefs']:
                if (brief['id'] == attempt['image_brief_id'] and brief['basis'] == attempt['basis']
                        and all(current[k] == v for k, v in brief['basis'].items() if k not in ('assets', 'scene'))
                        and brief['basis']['scene'] == digest(prior['scene'])):
                    return {k: brief[k] for k in ('style', 'objects', 'reading_order', 'acceptance')}
        return None

    def revise_art(self, ident, change, preserve, *, expected_revision, request_id, automatic=False):
        from .image_jobs import Jobs
        from .visual_review import consume_repair
        project = self.store.read(ident)
        self.store.expect(project, expected_revision)
        asset = next((e['asset_id'] for e in (project['scene'] or {}).get('elements', []) if e['kind'] == 'artwork'), None)
        require(asset is not None and text(change, limit=4000) and text(preserve, limit=4000),
                'Choose composed artwork and describe the exact change and what to preserve.')
        provider = getattr(self, 'configuration', {}).get('image_provider')
        require(provider in self.adapters, 'Configure the selected image provider before requesting edits.')
        preflight = getattr(self.adapters[provider], 'preflight', None)
        if preflight: preflight()
        if automatic:
            consume_repair(self.store, ident, expected_revision=expected_revision, kind='image')
        direction = self._placed_direction(project, asset)
        if direction is None:
            require(self.assistant is not None, 'Configure the art-direction assistant before requesting an image revision.')
            self.progress('Writing the artwork revision instructions')
            direction = self.assistant.art_direction(project)
        else:
            self.progress('Using the saved art direction for this edit')
        direction['reference_assets'] = [asset]
        project = self.image_direction(ident, direction, expected_revision=expected_revision,
                    edit={'asset_id': asset, 'change': change, 'preserve': preserve})
        jobs = Jobs(self.store, self.adapters)
        jobs.intent(ident, expected_revision=project['revision'], brief_id=project['image_briefs'][-1]['id'],
                    provider=provider, request_id=request_id, operation='edit', parent=asset)
        self.progress('Revising the artwork with your image provider')
        answer = jobs.execute(ident, request_id)
        if answer['state'] != 'complete' or not answer['adopted']:
            return answer
        current = self.store.read(ident)
        attempt = next(a for a in current['attempts'] if a['id'] == request_id)
        current = self.compose_asset(ident, attempt['asset_ids'][0], expected_revision=current['revision'])
        return self.preview(ident, expected_revision=current['revision'])

    def compose_asset(self, ident, asset_id, *, expected_revision):
        recovery = build_recovery.read(self.store, ident)
        with self.store.locked():
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            require(project['scene'] is not None and project['scene'].get('art_regions'), 'This scene has no planned artwork regions.')
            asset = next((a for a in project['assets'] if a['id'] == asset_id), None)
            require(asset is not None, 'Choose an owned returned image.')
            self.store.read_asset(ident, asset_id)
            planned = deepcopy(project['scene'])
            layer = {'id': 'artwork_layer', 'kind': 'artwork', 'bounds': [0, 0, planned['width'], planned['height']],
                     'asset_id': asset_id, 'fact_ids': [], 'fit': 'contain',
                     'alt': '; '.join(region['role'] for region in planned['art_regions'])}
            completed = [a for a in project['attempts'] if a['state'] == 'complete' and asset_id in a['asset_ids']]
            brief = next((b for b in project['image_briefs'] if b.get('placement_region_id')
                          and any(a['image_brief_id'] == b['id'] for a in completed)), None)
            if planned.get('visual_version') == 2 and len(planned['art_regions']) == 1:
                # A local refresh may have cleared the old image brief. A single
                # illustration still belongs in its own frame on the new page.
                layer['bounds'] = planned['art_regions'][0]['bounds'][:]
            elif brief:
                layer['bounds'] = next(r['bounds'][:] for r in planned['art_regions'] if r['id'] == brief['placement_region_id'])
            content = [e for e in planned['elements'] if e['id'] != 'artwork_layer']
            if planned.get('visual_version'):
                planned['elements'] = [e for e in content if e['kind'] in ('shape', 'connector')] + [layer] + [
                    e for e in content if e['kind'] not in ('shape', 'connector')]
            else:
                planned['elements'] = [layer] + content
            for region in planned['art_regions']:
                region['asset_id'] = asset_id
            # New artwork, made after the artwork was marked out of date, placed on the page makes
            # the artwork current (stale.py (b)); the same earlier image placed again does not.
            mark = (project.get('stale') or {}).get('artwork')
            fresh = mark is not None and any(asset_id in a['asset_ids'] and a['revision'] > mark['revision']
                                             for a in project['attempts'] if a['state'] == 'complete')
            changed = self.store.change_locked(project, {'scene': planned}, remade=('artwork',) if fresh else ())
        if recovery and recovery.get('state') == 'failed' and recovery['step'] == 'place-artwork' and recovery.get('next_values', {}).get('asset_id') == asset_id:
            build_recovery.keep(self.store, ident, 'place-artwork', [*recovery['completed'], 'Placed artwork'], state='complete')
        return changed

    def edit_text(self, ident, element_id, value, *, expected_revision):
        require(text(value, limit=10_000), 'Supply the replacement text for one named element.')
        with self.store.locked():
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            require(project['scene'] is not None, 'Build a page before editing an element.')
            planned = deepcopy(project['scene'])
            element = next((e for e in planned['elements'] if e['id'] == element_id and e['kind'] == 'text'), None)
            require(element is not None, 'Choose one existing text element.')
            lines = scene.wrapped(value, element['bounds'][2], element['font_size'])
            require(len(lines) * element['font_size'] * 1.4 <= element['bounds'][3] + .01,
                    'The replacement does not fit its readable region. Revise the layout or shorten the text.')
            element.update(text=value, lines=lines)
            visible = '\n'.join(e['text'] for e in planned['elements'] if e['kind'] == 'text')
            require(all(exact in visible for exact in project['brief']['locked_words']),
                    'Change locked wording in the brief explicitly before editing it here.')
            return self.store.change_locked(project, {'scene': planned})

    def preview(self, ident, *, expected_revision, draft=True):
        self.progress('Rendering and checking the page' if draft else 'Preparing the approved files')
        kwargs = {'renderer': self.renderer} if self.renderer else {}
        self.store.expect(self.store.read(ident), expected_revision)
        try:
            if self.executable is None and self.renderer is None:
                from .render import RenderError
                raise RenderError('renderer-unusable')
            manifest = exports.build(self.store, ident, expected_revision=expected_revision,
                                     executable=self.executable, draft=draft, **kwargs)
        except Exception as failure:
            build_recovery.keep(self.store, ident, 'preview' if draft else 'export', ['Saved page and artwork'],
                state='failed', error=failure, values={} if draft else {'draft': False}, revision=expected_revision)
            raise
        prior = build_recovery.read(self.store, ident)
        if prior and prior.get('state') == 'failed' and prior['step'] in ('preview', 'font-check', 'export'):
            build_recovery.keep(self.store, ident, prior['step'], prior['completed'], state='complete')
        if not draft:
            # Approved files are kept in the Document Library from the saved bytes alone;
            # whatever the library does, the approval and the files stand.
            from . import library
            self.progress('Keeping the approved files in the Document Library')
            library.keep(self.store, ident, manifest['id'])
        return manifest

    def manual_review(self, ident, export_id, observations, *, expected_revision, copy_checked=False):
        require(isinstance(observations, list) and bool(observations)
                and all(text(v, limit=2000) for v in observations), 'Record what you inspected on the actual page.')
        with self.store.locked():
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            found = next((d for d in self.deliveries(ident) if d['id'] == export_id), None)
            require(found is not None and found['basis'] == basis(project)
                    and found['scene_digest'] == digest(project['scene']), 'Inspect the current rendered page before recording visual review.')
            exports.read(self.store, ident, export_id, 'png')
            editorial_page = project['scene'].get('art_mode') == 'editorial'
            require(not editorial_page or copy_checked is True,
                    'Compare the printed words and source line with the original copy before recording review.')
            review = {'schema': 1, 'by': 'user', 'copy_checked': editorial_page, 'status': 'passed', 'basis': basis(project),
                      'scene_digest': digest(project['scene']), 'export_id': export_id,
                      'inspected_png_sha256': next(f['sha256'] for f in found['files'] if f['format'] == 'png'),
                      'observations': observations, 'findings': []}
            from .visual_review import latest
            review['sequence'] = (latest(self.store, project) or {}).get('sequence', 0) + 1
            self.store.write_blob(ident, 'jobs/visual_' + secrets.token_hex(12) + '/review.json', canonical(review))
            return review

    def check(self, ident, *, expected_revision):
        with self.store.locked():
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            found = next((d for d in self.deliveries(ident) if d['basis'] == basis(project)
                          and d['scene_digest'] == digest(project['scene'])), None)
            measurement = None
            if found is not None:
                raw = _read(self.store.root,
                    f'projects/{ident}/exports/{found["id"]}/measurements.json', 100_000)
                require(hashlib.sha256(raw).hexdigest() == found['measurement_sha256'],
                        'The saved renderer measurements no longer match their captured identity.')
                measurement = json.loads(raw)
            from .visual_review import latest
            visual = latest(self.store, project)
            result = deepcopy(project)
            result.update(revision=project['revision'] + 1, approval=None,
                          checks=checks.evaluate(self.store, project, measurement=measurement, visual=visual))
            next(c for c in result['checks'] if c['kind'] == 'visual')['review_digest'] = digest(visual)
            return self.store.commit_locked(project, result)

    def check_after(self, ident, review, *, expected_revision):
        """Run the local checks against a just-recorded review in the same request.

        The review is already saved. If checking is refused (for example a newer change),
        the review stays recorded and nothing is approved; checks can be run again.
        """
        self.progress('Running the local checks')
        checked = self.check(ident, expected_revision=expected_revision)
        return {'review': review, 'checks': checked['checks'], 'revision': checked['revision']}

    def approve_and_export(self, ident, *, expected_revision):
        """Approve exactly this checked revision, then prepare its final files locally.

        Approval is the person's explicit decision and is saved first. Preparing files
        uses only the local renderer, never an assistant, image provider or Google. If
        preparation fails, the approval is kept, no approved file is advertised, and the
        result says so; preparing again is a local retry. Prepared files are kept in the
        Document Library; `library` says how that went.
        """
        self.progress('Approving this exact revision')
        approved = self.approve(ident, expected_revision=expected_revision)
        # The page revision the person approved: the approval's own saved revision is bookkeeping.
        named = {'approved': True, 'revision': approved['revision'],
                 'page_revision': history.Pages(self.store, ident).of(approved['revision'])}
        try:
            manifest = self.preview(ident, expected_revision=approved['revision'], draft=False)
        except Invalid as failure:
            return {**named, 'export': None, 'problem': str(failure)}
        except Stopped:
            raise
        except Exception:
            return {**named, 'export': None,
                    'problem': 'The approved files could not be prepared. Your approval is kept; prepare the files again.'}
        from . import library
        return {**named, 'export': manifest, 'problem': None,
                'library': library.status(self.store, ident)}

    def approve(self, ident, *, expected_revision):
        with self.store.locked():
            project = self.store.read(ident)
            self.store.expect(project, expected_revision)
            from .contracts import require_current
            require_current(project, 'Approval')
            require(visual_review.checked(self.store, project),
                    'The visual review changed or is incomplete. Run checks against the latest review before approval.')
            require(REQUIRED_CHECKS <= {c['kind'] for c in project['checks']}
                    and all(c['status'] == 'passed' and c['basis'] == basis(project)
                            and c['scene_digest'] == digest(project['scene']) for c in project['checks']
                            if c['blocking'] or c['kind'] in REQUIRED_CHECKS),
                    'Resolve current blocking/incomplete findings and inspect the actual page before approval.')
            for source in project['sources']: sources.read(self.store,project,source)
            approved = deepcopy(project)
            approved['revision'] += 1
            approved['approval'] = {'revision': approved['revision'], 'owner': self.store.owner,
                                    'basis': basis(approved), 'scene_digest': digest(approved['scene']), 'by': 'user'}
            return self.store.commit_locked(project, approved)
