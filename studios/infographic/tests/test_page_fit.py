"""Fit a selected story without a planning, image or delivery request."""
from copy import deepcopy
import os
import unittest
from unittest.mock import Mock, patch

from helpers import Isolated
from test_composition import contract
from runner import brand, api, build_recovery, labels, page_fit, render, scene, stories, svg
from runner.contracts import Invalid, PRESETS, TooDense
from runner.engine import Engine
from runner.validation import validate_project
from runner.workspace import Store
from test_visual_pages import project

RENDERER = os.environ.get('INFOGRAPHIC_STUDIO_TEST_RENDERER')
FONT = os.environ.get('INFOGRAPHIC_FIXTURE_FONT', 'Arial')


def crowded(store, count=4, preset='digital'):
    value = project(store, 'parts', preset=preset)
    pinned = contract()
    pinned['design']['fontFamily'] = FONT
    value['brand'] = brand.snapshot(pinned)
    story = value['stories'][0]
    block = story['blocks'][0]
    story['blocks'] = [dict(deepcopy(block), id=f'b{i}', title=title) for i, title in enumerate(
        ['Collection', 'Analysis', 'Review', 'Response', 'Follow up'][:count])]
    value['stories'] = stories.verify(value, [story])
    value['revision'] += 1
    with store.locked():
        store.commit_locked(store.read(value['id']), value)
    return value


class FitTests(Isolated):
    def setUp(self):
        super().setUp()
        self.store = Store.setup(self.workspace, data=self.data)
        self.p = crowded(self.store)
        self.engine = Engine(self.store, executable=RENDERER, assistant=Mock())

    def test_multipage_keeps_same_story_and_places_whole_sections_in_order(self):
        p = self.p
        layout = page_fit.multiple(p)
        self.assertEqual(layout['page_count'], 2)
        self.assertEqual(layout['height'], 2 * PRESETS['digital']['height'])
        proposal = {**p, 'scene': layout}
        validate_project(proposal)
        copy = svg.accessible_text(proposal, draft=True)
        self.assertLess(copy.index('Page 1 of 2'), copy.index('Page 2 of 2'))
        self.assertLess(copy.index('Collection'), copy.index('Page 2 of 2'))
        self.assertIn('Response', copy.split('Page 2 of 2')[1])
        self.assertEqual(copy.count('Supplied sources:'), 2)
        self.assertTrue(any(e['label'].startswith('Page 2') for e in labels.elements(proposal)))
        self.assertEqual(svg.compose(self.store, proposal, draft=True).count('DRAFT — not approved'), 2)
        self.assertEqual(p, self.store.read(p['id']))
        layout['elements'][0]['bounds'][1] = PRESETS['digital']['height'] - 1
        with self.assertRaises(Invalid):
            validate_project(proposal)

    def test_local_preview_is_versioned_and_never_calls_the_planning_assistant(self):
        p = crowded(self.store, 2)
        query = {'action': 'fit-story', 'id': p['id'], 'expected_revision': p['revision']}
        self.assertEqual(api.action(self.engine, query), {'removed': []})
        self.assertEqual(self.store.read(p['id']), p)
        with self.assertRaises(Invalid):
            api.action(self.engine, {**query, 'expected_revision': 0})
        self.assertFalse(self.engine.assistant.mock_calls)

    def test_shortening_preserves_the_original_and_lists_cuts(self):
        p = self.p
        for block in p['stories'][0]['blocks']:
            for node in block['visual']['nodes']:
                node['caption'] = 'Short caption'
        first = p['stories'][0]['blocks'][0]['visual']['nodes'][0]
        first['caption'] = 'Exact wording'
        p['brief']['locked_words'] = ['Exact wording']
        before = deepcopy(p)
        fit = page_fit.shorter(p)
        self.assertTrue(fit['omitted_captions'])
        self.assertNotIn('Exact wording', [cut['caption'] for cut in fit['omitted_captions']])
        self.assertIn('Exact wording', svg.accessible_text({**p, 'scene':fit}))
        self.assertEqual(p, before)

    def test_long_proposals_reach_the_fit_choice_before_any_image_request(self):
        p = self.p
        for block in p['stories'][0]['blocks']:
            block['text'] = 'Keep this section editable. ' * 17
        p['stories'] = stories.verify(p, p['stories'])
        self.assertTrue(stories.needs_space(p['stories'][0]))
        p['revision'] += 1
        with self.store.locked():
            self.store.commit_locked(self.store.read(p['id']), p)
        with self.assertRaises(TooDense):
            scene.adopt_best(self.store, p['id'], expected_revision=p['revision'], art_mode='editorial')
        self.assertIsNone(self.store.read(p['id'])['scene'])
        self.assertFalse(self.engine.assistant.mock_calls)

    def test_oversized_section_offers_copy_edit_instead_of_same_retry(self):
        p = self.p
        with patch.object(page_fit, '_layout', side_effect=TooDense('No room')), self.assertRaises(
                page_fit.SectionTooLong) as caught:
            page_fit.multiple(p)
        build_recovery.keep(self.store, p['id'], 'composition', state='failed', error=caught.exception,
                            values={'art_mode': 'multipage'})
        recovery = build_recovery.read(self.store, p['id'])
        self.assertEqual(recovery['fix'], 'edit-section')
        self.assertIsNone(recovery['next_action'])

    def test_each_preset_can_split_at_section_boundaries(self):
        for preset in PRESETS:
            with self.subTest(preset=preset):
                p = crowded(self.store, 4, preset)
                layout = page_fit.multiple(p)
                self.assertGreaterEqual(layout['page_count'], 2)
                self.assertEqual(sum(e.get('local_id') == 'sources' for e in layout['elements']), layout['page_count'])

    def test_cannot_split_a_single_section_or_accept_a_forged_page_count(self):
        p = crowded(self.store, 1)
        with self.assertRaises(Invalid):
            page_fit.multiple(p)
        layout = page_fit.shorter(p)
        for count in (False, 2, 6, '2'):
            with self.assertRaises(Invalid):
                validate_project({**p, 'scene': {**layout, 'page_count': count}})

    @unittest.skipUnless(RENDERER, 'Requires a disposable Chromium renderer.')
    def test_real_local_shortening_preserves_selection_and_builds_one_page(self):
        p = self.p
        ident = p['id']
        with self.assertRaises(TooDense):
            self.engine.build(ident, expected_revision=p['revision'], request_id='first', art_mode='diagram')
        preview = api.action(self.engine, {'action':'fit-story', 'id':ident, 'expected_revision':p['revision']})
        draft = self.engine.build(ident, expected_revision=p['revision'], request_id='fit', art_mode='shorten')
        built = self.store.read(ident)
        self.assertEqual(built['stories'], p['stories'])
        self.assertEqual(built['selected_story'], p['selected_story'])
        self.assertEqual(built['scene']['omitted_captions'], preview['removed'])
        self.assertTrue(draft['draft'])
        self.assertEqual(len(render.pdf_pages(self.store._project(ident) / 'exports' / draft['id'] / 'page.pdf')), 1)
        self.assertEqual(build_recovery.read(self.store, ident)['state'], 'complete')
        self.assertFalse(self.engine.assistant.mock_calls)

    @unittest.skipUnless(RENDERER, 'Requires a disposable Chromium renderer.')
    def test_real_draft_review_and_approved_multipage_export(self):
        p = self.p
        ident = p['id']
        with self.assertRaises(TooDense):
            self.engine.build(ident, expected_revision=p['revision'], request_id='dense', art_mode='diagram')
        self.assertEqual(build_recovery.read(self.store, ident)['fix'], 'shorten')
        draft = self.engine.build(ident, expected_revision=p['revision'], request_id='split', art_mode='multipage')
        built = self.store.read(ident)
        self.assertEqual(built['stories'], p['stories'])
        self.assertEqual(built['selected_story'], p['selected_story'])
        self.assertTrue(draft['draft'])
        self.assertIsNone(built['approval'])
        self.engine.manual_review(ident, draft['id'], ['Synthetic review across both pages.'],
                                  expected_revision=built['revision'])
        checked = self.engine.check(ident, expected_revision=built['revision'])
        self.assertFalse([c for c in checked['checks'] if c['status'] != 'passed'])
        approved = self.engine.approve(ident, expected_revision=checked['revision'])
        final = self.engine.preview(ident, expected_revision=approved['revision'], draft=False)
        for item in (draft, final):
            target = self.store._project(ident) / 'exports' / item['id']
            self.assertEqual(render.png_size(target / 'page.png'), (1080, 2700))
            self.assertEqual(len(render.pdf_pages(target / 'page.pdf')), 2)
            self.assertEqual((target / 'page.svg').read_text().count('DRAFT — not approved'), 2 if item['draft'] else 0)
        self.assertFalse(self.engine.assistant.mock_calls)
