"""Approved teaching sections through the pinned collection protocol, all synthetic."""
import copy
import json
import os
from pathlib import Path
import unittest

from runner_support import StudioCase, URL, BLUEPRINT, DOCUMENT
from runner import agents, outline_first as outline, research, training_plan
from studio_core import research_contract, research_session, research_units
from synthesis_fixture import TEXT, dossier, review

RUNTIME = os.environ.get('STUDIO_TEST_RESEARCH_RUNTIME')


@unittest.skipUnless(RUNTIME, 'Set STUDIO_TEST_RESEARCH_RUNTIME for pinned helper checks.')
class OutlineIntegrationTests(StudioCase):
    def setUp(self):
        super().setUp()
        self.engine.plan_first = self.engine.outline_first = self.engine.parallel_research = True
        self.research = research.Research(Path(RUNTIME))
        self.web.page(URL, TEXT, 'text/plain')
        self.phases, self.tasks, self.scans = [], [], []
        self.workers.then('scan', self.scanner)
        self.workers.then('research-result', *([self.researcher] * 12))
        self.workers.then('blueprint', self.blueprint)
        self.workers.then('document', self.document)
        self.supplied = False

    def read_all(self, tools, name):
        number=1;pieces=[]
        while True:
            okay,said=tools.read_input(name,part=number)
            self.assertTrue(okay,said)
            if not said.startswith('['):return said
            head,body=said.split('\n\n',1)
            pieces.append(body)
            if 'this is the last part' in head:return ''.join(pieces)
            number+=1

    def scanner(self, tools, job):
        self.scans.append(job)
        if tools.job['artifacts']['scan'].get('discovery_limit'):
            self.assertTrue(tools.save_source(URL)[0])
        value = outline.seed('Synthetic restart')
        value['sections'].append({'id':'section-limits','title':'Limits',
            'objectives':['Recognize limitations.'],'questions':['What limits apply?']})
        accepted = tools.submit_artifact('scan', json.dumps(value))
        self.assertTrue(accepted[0], accepted)
        return agents.Outcome(True, cost=0.02, seconds=1)

    def researcher(self, tools, job):
        try:
            return self._researcher(tools,job)
        except Exception:
            import traceback
            traceback.print_exc()
            raise

    def _researcher(self, tools, job):
        payload = json.loads(self.read_all(tools,'research-task'))
        if 'questions' in payload:
            self.phases.append('investigate');self.tasks.append(payload)
            if not self.supplied:
                self.assertTrue(tools.save_source(URL)[0])
            source = next(s for s in tools._index() if s.get('offered')) if self.supplied else tools._index()[0]
            value = dossier(payload['worker'], source['file'], source['url'], 'selected' if self.supplied else 'public')
            if self.supplied:
                value['sources'][0]['original_file'] = source['original']
                self.assertEqual(job.profile,'write','supplied-only research has no web tools')
            value = {key:value[key] for key in ('schema','sources','facts')};value['gaps']=[]
            if 'lesson_plan' in payload:
                value['lesson'] = dict(explanation='More than one instance keeps capacity.',
                    example=('Two instances serve. One stops.\n\n'
                             '| Item | Before | After |\n| --- | --- | --- |\n'
                             '| Serving instances | Two | One |'),
                    exercise='Stop one of three. How many remain?',
                    answer='Two remain because only one stopped.')
        elif 'section' in payload or 'completed_sections' in payload:
            from synthesis_fixture import section_value
            self.phases.append('section' if 'section' in payload else 'brief')
            value = section_value(payload)
        elif 'evidence' in payload and 'review_template' not in payload:
            self.phases.append('synthesize')
            evidence = payload['evidence'];fact = evidence['facts'][0]['id']
            value = dossier(payload['worker'])
            questions = payload['task']['planning_questions']
            value['findings'] = [{**copy.deepcopy(value['findings'][0]),'id':q['id'],
                'summary': {'text':'More than one instance keeps capacity.','kind':'summary','refs':[fact]},
                'support':[fact],'conditions':[]} for q in questions]
            value['sections'] = [{'id':q['id'],'title':q['question'].split('\n')[0].removeprefix('Teaching section: '),
                'blocks':[{'text':'More than one instance keeps capacity.','kind':'summary','refs':[fact]}]} for q in questions]
            value['brief'][0]['blocks'][0]['refs']=[questions[0]['id']]
            value={key:value[key] for key in ('schema','findings','sections','brief')}
        else:
            self.phases.append('review')
            for source in tools._index():self.assertTrue(tools.read_source(source['id'],original=bool(source.get('original')))[0])
            value=review(payload['review_template'])
            if getattr(self, 'flag_lesson', False):
                value['prose'][0]['verdict'] = 'narrow'
            if getattr(self, 'during_review', None):
                self.during_review()
        accepted=tools.submit_artifact('research-result',json.dumps(value))
        self.assertTrue(accepted[0], accepted)

    def material(self, tools, name, text):
        approved = json.loads(self.read_all(tools,'approved-teaching-outline'))
        first = approved['sections'][0]['id']
        self.assertTrue(approved['sections'])
        self.assertTrue(all('questions' not in section for section in approved['sections']))
        rewritten=text
        for name_id in ('availability','instance-min','health-checks','zero-downtime'):
            rewritten=rewritten.replace('[R:'+name_id+']','[R:'+first+']')
        accepted = tools.submit_artifact(name,rewritten)
        self.assertTrue(accepted[0],accepted)

    def blueprint(self, tools, job):
        self.material(tools,'blueprint',BLUEPRINT)

    def document(self, tools, job):
        self.material(tools,'document',DOCUMENT)

    def begin_outline(self, **changes):
        return self.start(**{'materials': ['document'], **changes})

    def guided(self, **changes):
        import checks
        self.engine.content_first = True
        root = self.begin_outline(guide_first=True, **changes)
        plan = self.view(root)['training_plan']
        self.assertTrue(plan['guide_first'])
        value = plan['outline']
        value['sections'] = value['sections'][:1]
        parsed = checks.parse_blueprint(BLUEPRINT)
        value['sections'][0].update(title=parsed['modules']['M1']['title'],
            objectives=[goal['text'] for goal in parsed['objectives'].values()])
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=value)
        self.assertFalse(after['problem'], after['problem'])
        return root

    def test_row_252_topic_to_reviewed_lessons(self):
        from runner import drafts
        self.engine.section_synthesis = self.engine.content_first = True
        root = self.begin_outline(guide_first=True, research_depth='auto', topic='Postgres basics', levels=['101'])
        plan = self.view(root)['training_plan']
        self.assertEqual(plan['course']['depth'], 'essential')
        self.assertEqual(plan['scan']['captured'], 1)
        self.assertEqual(self.phases, [])
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertFalse(after['problem'], after['problem'])
        self.assertEqual(sorted(self.phases), ['investigate'] * 3 + ['review'])
        self.assertFalse(self.workers.of('blueprint') or self.workers.of('document'))
        self.assertTrue(all(t['task']['source_suggestions'] for t in self.tasks))
        cards = drafts.view(self.engine, root)['cards']
        self.assertEqual(len(cards), 1)
        guide = next(root.rglob('document.md')).read_text()
        self.assertIn('Two instances serve', guide)
        self.assertIn('| Serving instances | Two | One |', guide)

    def test_retry_after_a_lost_lesson_keeps_the_other_two(self):
        from unittest.mock import patch
        from studio_core import research_lessons

        def interrupted(case, *_):
            path = next((case / '.harness-research').glob('lesson-investigator-*.json'))
            path.rename(path.with_suffix('.unavailable'))
            raise ValueError('Interrupted before review.')

        self.engine.section_synthesis = self.engine.content_first = True
        root = self.begin_outline(guide_first=True, research_depth='essential')
        plan = self.view(root)['training_plan']
        with patch.object(research_lessons, 'assemble', interrupted):
            after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertTrue(after['problem'])
        self.assertEqual(self.phases, ['investigate'] * 3)
        self.phases.clear()
        self.engine.act(root, 'retry')
        self.assertFalse(self.view(root)['problem'])
        self.assertEqual(self.phases, ['investigate', 'review'])
        self.assertTrue((root / 'document.md').is_file())

    def test_row_253_edits_are_revision_bound_and_never_rewrite_evidence(self):
        from runner import course
        import workspace
        self.engine.section_synthesis = self.engine.content_first = True
        root = self.begin_outline(guide_first=True, research_depth='standard')
        plan = self.view(root)['training_plan']
        def edit():
            stream, preview = next(iter(self.view(root)['lesson_previews'].items()))
            words = dict(preview['words'], example='Custom example.')
            with self.assertRaises(workspace.WorkspaceError):
                course.save(self.engine, root, stream, preview['expected'], dict(words, answer='<!-- covers: O1 -->'))
            course.save(self.engine, root, stream, preview['expected'], words)
            with self.assertRaises(workspace.WorkspaceError):
                course.save(self.engine, root, stream, preview['expected'], preview['words'])
        self.during_review = edit
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertFalse(after['problem'], after['problem'])
        self.assertIn('Custom example.', (root / 'document.md').read_text())
        self.assertNotIn('Custom example.', json.dumps(workspace.research_record(root)))
        with self.assertRaises(workspace.WorkspaceError):
            course.save(self.engine, root, 'stale', 'stale', {})

    def test_row_254_one_flag_pauses_without_correction_loop(self):
        self.engine.section_synthesis = self.engine.content_first = self.flag_lesson = True
        root = self.begin_outline(guide_first=True, research_depth='essential', flags_review=True)
        plan = self.view(root)['training_plan']
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertTrue(after['problem'].get('creator_review'), after['problem'])
        self.assertEqual(self.phases.count('review'), 1)
        self.assertEqual(self.phases.count('investigate'), 3)
        self.assertFalse((root / 'document.md').exists())

    def test_row_255_independent_practice_writers_overlap_only_after_request(self):
        from runner import drafts, material_flow
        from runner_support import SCENARIO
        from test_practice_intent import PLAN
        import threading
        both = threading.Barrier(2, timeout=6)
        def write(tools, job):
            both.wait()
            self.material(tools, 'scenario', SCENARIO)
        self.workers.then('scenario', write, write)
        self.engine.section_synthesis = self.engine.content_first = True
        root = self.begin_outline(guide_first=True, research_depth='auto', materials=['document','scenario'], scenario_plan=PLAN)
        plan = self.view(root)['training_plan']
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertFalse(after['problem'], after['problem'])
        guide = next(c for c in drafts.view(self.engine, root)['cards'] if c['name'] == 'document')
        self.engine.mark_ready(root, guide['name'], guide['seen'])
        gate = self.view(root)['production']
        self.assertFalse(self.workers.of('scenario'))
        after = material_flow.request(self.engine, root, 'scenario', gate['expected'])
        self.assertFalse(after['problem'], after['problem'])
        self.assertEqual(len(self.workers.of('scenario')), 2)
        self.assertEqual(len(list((root/'scenarios').glob('custom-*.md'))), 2)

    def test_sources_only_course_never_fetches(self):
        from runner_support import FORM
        from runner import pipeline
        from studio_core import research_sources
        self.engine.section_synthesis = self.engine.content_first = self.supplied = True
        store = research_sources.Sources(self.space.root/'.research-sources')
        draft = store.create()
        draft = store.mutate(draft['id'],draft['revision'],'capture',kind='text',name='Synthetic notes',text=TEXT)
        root = Path(self.engine.start(pipeline.check_form({**FORM, 'flow':'desk', 'materials':['document'],
                    'guide_first':True, 'research_depth':'auto'}),
                    research_inputs={'id':draft['id'],'expected':draft['revision']})['path'])
        plan = self.view(root)['training_plan']
        self.assertEqual(plan['scan']['captured'], 0)
        self.assertEqual(plan['limits']['pages'], 0)
        self.assertEqual(self.scans[0].profile, 'write')
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertFalse(after['problem'], after['problem'])
        self.assertTrue(all(not t['task']['source_suggestions'] for t in self.tasks))
        self.assertEqual(self.phases.count('investigate'), 3)

    def test_guide_is_the_only_deliverable_and_one_approval_finishes(self):
        from runner import drafts
        import workspace
        root = self.guided()
        cards = drafts.view(self.engine, root)['cards']
        self.assertEqual([card['name'] for card in cards], ['document'])
        self.assertIn('download', cards[0]['actions'])
        with self.engine.files:
            guide = drafts.card(self.engine, root, 'document')
        self.assertIn('batches', guide['outcomes']['O1']['success'])
        self.assertTrue(guide['outcomes']['O1']['task'])
        self.assertEqual(guide['teaching_modules'][0]['minutes'], 25)
        self.assertTrue(guide['teaching_modules'][0]['has_example'])
        self.assertIn('matching numbered', self.workers.of('document')[0].guidance)
        self.assertIn('O1', guide['point_goals']['K1.1'])
        for kind in ('document', 'blueprint'):
            self.assertIn('Act as an educator', self.workers.of(kind)[0].guidance)
        before = len(self.workers.jobs)
        with self.assertRaises(workspace.WorkspaceError):
            self.engine.mark_ready(root, 'document', 'wrong')
        self.engine.mark_ready(root, 'document', cards[0]['seen'])
        self.assertTrue(drafts.view(self.engine, root)['index_written'])
        self.engine.wake(root)
        self.assertEqual(len(self.workers.jobs), before)

    def test_guide_then_text_then_design_need_separate_receipts(self):
        from runner import drafts, material_flow, settings
        from runner_support import Slides, Brand, CHOSEN
        from dataclasses import replace
        import workspace
        self.slides, self.brand = Slides(), Brand()
        settings.save(replace(settings.load(), previews='drive'))
        root = self.guided(deck_target='pptx', brand=CHOSEN)
        self.assertEqual(self.view(root)['production']['id'], 'guide')
        guide = drafts.view(self.engine, root)['cards'][0]
        before = len(self.workers.jobs)
        self.engine.mark_ready(root, 'document', guide['seen'])
        gate = self.view(root)['production']
        self.assertEqual(gate['id'], 'slides')
        self.assertEqual(len(self.workers.jobs), before)
        with self.assertRaises(workspace.WorkspaceError):
            material_flow.request(self.engine, root, 'slides', 'stale')
        shown = material_flow.request(self.engine, root, 'slides', gate['expected'])
        self.assertFalse(shown['problem'], shown['problem'])
        self.assertTrue(shown['outline']['waiting'])
        before = len(self.workers.jobs)
        with self.assertRaises(workspace.WorkspaceError):
            material_flow.request(self.engine, root, 'slides', gate['expected'])
        after = self.engine.outline(root, None, 'approve', seen=shown['outline']['sha256'])
        self.assertEqual(after['production']['id'], 'design')
        self.engine.wake(root)
        self.assertEqual(len(self.workers.jobs), before)

        self.assertFalse(after['outline']['waiting'])
        from unittest import mock
        with mock.patch.object(self.engine, 'carry_on') as wake:
            material_flow.request(self.engine, root, 'design', after['production']['expected'])
            wake.assert_called_once()
            with self.assertRaises(workspace.WorkspaceError):
                material_flow.request(self.engine, root, 'design', after['production']['expected'])

        # An explicit return to text after a design failure invalidates the
        # design request even if the creator approves exactly the same words.
        with self.engine.files:
            record = self.engine._load(root)
            record['problem'] = {'state': 'failed', 'step': 'deck-sections'}
            self.engine._store(root, record)
        again = self.engine.act(root, 'slide-text')
        self.assertTrue(again['outline']['waiting'])
        self.assertEqual(again['outline']['sha256'], shown['outline']['sha256'])
        after = self.engine.outline(root, None, 'approve', seen=again['outline']['sha256'])
        self.assertEqual(after['production']['id'], 'design')
        self.assertEqual(len(self.workers.jobs), before)

    def test_next_level_is_opt_in_and_requires_the_previous_guide(self):
        from runner import drafts, material_flow
        def blueprint(tools, job):
            level = tools.job['artifacts']['blueprint']['level']
            self.material(tools, 'blueprint', BLUEPRINT.replace('Time: 25 min', f'Time: 25 min\nLevel: {level}'))
        self.workers.queued['blueprint'] = [blueprint, blueprint]
        self.workers.queued['document'] = [self.document, self.document]
        root = self.guided(levels=['101', '201'])
        self.assertEqual(self.view(root)['production']['target'], 'document@101')
        guide = drafts.view(self.engine, root)['cards'][0]
        self.engine.mark_ready(root, guide['name'], guide['seen'])
        gate = self.view(root)['production']
        self.assertEqual(gate['id'], 'level@201')
        self.assertEqual(gate['target'], 'document@201')
        self.assertEqual(len(self.workers.of('document')), 1)
        after = material_flow.request(self.engine, root, gate['id'], gate['expected'])
        self.assertIsNone(after['problem'], after['problem'])
        self.assertEqual(len(self.workers.of('document')), 2)

    def test_addons_each_wait_for_an_explicit_request(self):
        from runner import drafts, material_flow
        from runner_support import BRIEF, SCENARIO
        import re

        def write(kind, text):
            def author(tools, job):
                self.material(tools, kind, re.sub(r'<!-- findings: .*? -->',
                    '<!-- findings: section-foundations -->', text))
            return author

        self.workers.queued['brief'] = [write('brief', BRIEF)]
        self.workers.queued['scenario'] = [write('scenario', SCENARIO)]
        root = self.guided(materials=['document', 'brief', 'scenario'], yoodli=True)
        guide = drafts.view(self.engine, root)['cards'][0]
        self.engine.mark_ready(root, guide['name'], guide['seen'])
        for kind in ('brief', 'scenario', 'yoodli'):
            if kind == 'yoodli':
                # Yoodli depends on a ready reference brief for its handoff.
                brief = next(c for c in drafts.view(self.engine, root)['cards'] if c['name'] == 'brief')
                self.engine.mark_ready(root, 'brief', brief['seen'])
            gate = self.view(root)['production']
            self.assertIsNotNone(gate, (kind, self.engine._survey(root, self.engine._load(root)).next))
            self.assertEqual(gate['id'], kind)
            self.assertEqual(len(self.workers.of(kind)), 0)
            after = material_flow.request(self.engine, root, kind, gate['expected'])
            self.assertIsNone(after['problem'], after['problem'])
            self.assertEqual(len(self.workers.of(kind)), 1)
        self.assertIsNone(self.view(root)['production'])

    def test_deck_can_be_requested_after_a_completed_guide(self):
        from runner import drafts
        from runner_support import Slides, Brand, CHOSEN
        from dataclasses import replace
        from runner import settings
        settings.save(replace(settings.load(), previews='drive'))
        self.slides, self.brand = Slides(), Brand()
        root = self.guided()
        guide = drafts.view(self.engine, root)['cards'][0]
        self.engine.mark_ready(root, guide['name'], guide['seen'])
        form = self.engine.settings_form(root)
        before = len(self.workers.jobs)
        sent = dict(form['values'], expected=form['revision'], deck_target='pptx', brand=CHOSEN)
        self.engine.change_settings(root, sent, preview=True)
        self.engine.change_settings(root, sent)
        self.engine.act(root, 'retry')
        self.assertEqual(len(self.workers.jobs), before)
        self.assertEqual(self.view(root)['production']['id'], 'slides')

    def test_removed_section_never_enters_research_and_materials_receive_scope(self):
        root = self.begin_outline(research_questions=['Which failure modes remain?'])
        before = self.view(root)
        self.assertEqual(len(self.scans),1)
        self.assertEqual(self.phases,[])
        self.assertEqual(before['spent']['dollars'],0.02)
        plan=before['training_plan'];value=copy.deepcopy(plan['outline'])
        value['sections']=[value['sections'][0],value['sections'][2]]
        value['sections'][0]['title']='Approved foundations'
        after=training_plan.decide(self.engine,root,plan['expected'],'approve',outline=value)
        self.assertFalse(after['problem'],after['problem'])
        self.assertEqual(after['state'],'done')
        # A new training on Harness Research 1.6.0 checks each approved section's unit, then
        # the final unit (#378); on an older one, one review.
        self.assertCountEqual(self.phases,['investigate','investigate','synthesize']
                              + ['review'] * (3 if research_units.capability(RUNTIME) else 1))
        questions=[q for task in self.tasks for q in task['questions']]
        self.assertEqual({q['id'] for q in questions},{'section-foundations','section-limits'})
        self.assertFalse(any(q['id']=='section-application' for q in questions))
        self.assertTrue(any('Which failure modes remain?' in q['question'] for q in questions))
        facts,_=research_contract.read_bundle(root/'research')
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual([s['title'] for s in facts['sections']],['Approved foundations','Limits'])
        self.assertEqual(len(self.workers.of('blueprint')),1)
        self.assertEqual(len(self.workers.of('document')),1)
        self.assertEqual(len(self.scans),1)

    def test_introductory_database_request_produces_a_guide_with_bounded_research(self):
        root = self.begin_outline(topic='Minimal basics of PostgreSQL HA/DR, Helm and operators, and self-support responsibilities')
        plan = self.view(root)['training_plan']
        after = training_plan.decide(self.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        self.assertIsNone(after['problem'], after['problem'])
        self.assertEqual(after['state'], 'done')
        self.assertEqual(len(self.workers.of('document')), 1)
        self.assertTrue(self.tasks)
        for task in self.tasks:
            self.assertEqual(task['task']['research_policy'], outline.research_quality.FOCUSED)
            self.assertIn('tutorial', task['return'])
            self.assertIn('at most 8 essential facts', task['return'])
        self.engine.wake(root)
        self.assertEqual(len(self.scans),1)

    def test_readable_materials_and_practice_arrive_before_slide_approval(self):
        import workspace
        from dataclasses import replace
        from runner import drafts, material_flow, settings
        from runner_support import BRIEF, SCENARIO, Slides, Brand, CHOSEN
        self.slides, self.brand = Slides(), Brand()
        settings.save(replace(settings.load(), previews='drive'))
        self.engine.content_first = True
        calls = []

        def plan(tools, job):
            level = tools.job['artifacts']['blueprint']['level']
            calls.append('blueprint@' + level)
            if level == '201':
                self.assertIn('Level 101', self.read_all(tools, 'earlier levels'))
            self.material(tools, 'blueprint', BLUEPRINT.replace('Time: 25 min', f'Time: 25 min\nLevel: {level}'))

        def write(name, text):
            def work(tools, job):
                import re
                calls.append(name)
                value = re.sub(r'<!-- findings: .*? -->', '<!-- findings: section-foundations -->', text)
                self.material(tools, name, value)
            return work

        self.workers.queued['blueprint'] = [plan, plan]
        self.workers.queued['document'] = [write('document', DOCUMENT)] * 2
        self.workers.queued['brief'] = [write('brief', BRIEF)] * 2
        self.workers.queued['scenario'] = [write('scenario', SCENARIO)] * 2
        root = self.start(levels=['101', '201'], materials=['document', 'brief', 'scenario'],
                          deck_target='pptx', brand=CHOSEN, slide_text_review=True)
        self.assertTrue(material_flow.enabled(self.engine._load(root)))
        plan_view = self.view(root)['training_plan']
        after = training_plan.decide(self.engine, root, plan_view['expected'], 'approve', outline=plan_view['outline'])
        self.assertIsNone(after['problem'], after['problem'])
        self.assertIsNotNone(after['outline'], after.get('deck_left') or after.get('sentence'))
        self.assertTrue(after['outline']['waiting'])
        self.assertEqual(calls, ['blueprint@101', 'document', 'brief', 'blueprint@201', 'document', 'brief', 'scenario', 'scenario'])
        cards = {card['name']: card for card in drafts.view(self.engine, root)['cards']}
        for level in ('101', '201'):
            for kind in ('document', 'brief', 'scenario:main'):
                self.assertEqual(cards[f'{kind}@{level}']['state'], 'draft')
                self.assertIn('download', cards[f'{kind}@{level}']['actions'])
                self.assertNotEqual(workspace.person_statuses(root, workspace.load(root))[f'{kind}@{level}'], 'approved')

    def test_invalid_material_policy_is_refused_and_an_absent_pin_keeps_legacy_order(self):
        from runner import engine as engines
        from workspace import WorkspaceError
        root = self.begin_outline(levels=['101', '201'])
        saved = self.engine._load(root)
        saved.pop('material_flow')
        self.engine._store(root, saved)
        legacy = self.engine._survey(root, engines.read_record(root))
        ids = [step.id for step in legacy.steps]
        self.assertLess(ids.index('blueprint@201'), ids.index('document@101'))
        saved['material_flow'] = {'schema': 2, 'order': 'readable-first'}
        self.engine._store(root, saved)
        with self.assertRaisesRegex(WorkspaceError, 'material scheduling policy'):
            engines.read_record(root)

    def test_guide_reference_does_not_demand_an_inventory_of_prices_or_names(self):
        from runner import pipeline
        root = self.guided()
        found = self.engine._survey(root, self.engine._load(root))
        step = next(step for step in found.steps if step.stage == 'blueprint')
        work = pipeline.blueprint_work(root, found, step, None, None, [], sources=([], [{'id': 'S1'}]))
        self.assertNotIn(pipeline.SPECIFICS, work.task)
        self.assertIn('only when it serves the approved task', work.task)

    def test_supplied_only_stays_selected_after_approval(self):
        self.supplied=True
        from runner_support import FORM
        from runner import pipeline
        from studio_core import research_sources
        store=research_sources.Sources(self.space.root/'.research-sources')
        draft=store.create()
        draft=store.mutate(draft['id'],draft['revision'],'capture',kind='text',name='Synthetic notes',text=TEXT)
        root=Path(self.engine.start(pipeline.check_form({**FORM,'flow':'desk','materials':['document']}),
            research_inputs={'id':draft['id'],'expected':draft['revision']})['path'])
        plan=self.view(root)['training_plan']
        after=training_plan.decide(self.engine,root,plan['expected'],'approve',outline=plan['outline'])
        self.assertFalse(after['problem'],after['problem'])
        self.assertEqual(after['state'],'done')
        self.assertEqual(len(self.tasks),3)
        self.assertTrue(all(task['task']['source_mode']=='selected' for task in self.tasks))
        self.assertEqual(self.engine._load(root)['outline_first']['scan']['searches'],0)

    def test_explicit_adoption_preserves_pending_case_and_spend_and_starts_nothing(self):
        from unittest import mock
        self.engine.outline_first=False
        with mock.patch.object(self.engine,'wake'):
            root=self.begin_outline()
        self.engine.act(root,'stop')
        record=self.engine._load(root)
        record['model_profiles']={'schema':1,'policy':2,'agent':record['agent'],'mode':'by_task','profiles':{
            'quick':{'model':'big-model','effort':'low','source':'explicit'},
            'main':{'model':'big-model','effort':'high','source':'explicit'},
            'complex':{'model':'big-model','effort':'max','source':'explicit'}}}
        self.engine._store(root,record)
        private=root/research_contract.CASE;private.mkdir(exist_ok=True)
        (private/'synthetic-progress.json').write_text('{"kept":"unfinished"}')
        before=len(self.workers.jobs)
        preview=outline.adoption(self.engine,root)
        self.assertTrue(preview['can_adopt'],preview)
        with self.assertRaises(Exception):outline.adoption(self.engine,root,'old-preview')
        result=outline.adoption(self.engine,root,preview['expected'])
        self.assertEqual(result['state'],'stopped')
        self.assertEqual(len(self.workers.jobs),before)
        self.assertFalse(private.exists())
        self.assertEqual(len(list((root/'work/outline-flow-history').glob('*/synthetic-progress.json'))),1)
        self.engine.act(root,'resume')
        self.assertEqual(len(self.scans),1)
        self.assertEqual((self.scans[0].model,self.scans[0].effort),('big-model','low'))
        self.assertTrue(self.view(root)['training_plan']['outline_first'])
