import isolation  # noqa: F401  (first: keeps every test off this computer's own settings)
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from unittest.mock import patch

from test_editorial_tools import Fixture
import blog_runner
import synthesis_research
from studio_core import research_contract
from synthesis_fixture import TEXT, dossier, review

RUNTIME = os.environ.get('STUDIO_TEST_RESEARCH_RUNTIME')


def saved_selected_research(root, data):
    """The manuscript editor's check of a saved manuscript's facts against the selected
    material, on a blog whose run it made before: a supplied-only synthesis (its research
    plan, then reviewed research) comes before its review. Only the editor's own runs go on,
    so the runner's own research code is tested on what it makes."""
    from test_blog_runner import editor_check, manuscript

    ident = manuscript(root, 'Synthetic manuscript. ' + data['goal'] + '.', data['title'])
    editor_check(root, ident, 'proofread')
    shown = editor_check(
        root, ident, 'factual-support', research='supplied-only', sources=data['sources']
    )
    assert shown['stages'][0]['stage'] == 'research-plan', shown['stages']
    return shown


@unittest.skipUnless(RUNTIME, 'Set STUDIO_TEST_RESEARCH_RUNTIME for helper integration.')
class SynthesisIntegrationTests(Fixture):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {'HARNESS_RESEARCH_RUNTIME': RUNTIME})
        env.start()
        self.addCleanup(env.stop)

    def test_browser_research_handoff_and_downstream_bundle_use(self):
        source = self.source(TEXT)
        shown = saved_selected_research(
            self.root,
            {
                'title': 'Synthetic explanation',
                'audience': 'New learners',
                'goal': 'Explain bounded examples',
                'sources': [source['id']],
                'research': 'supplied-only',
            },
        )
        ident = shown['id']
        directory, record, run = blog_runner.load(self.root, ident)
        self.assertEqual(run['research_contract']['schema'], 2)
        self.assertEqual(run['schema'], 3)
        shown = blog_runner.submit(
            self.root,
            ident,
            'research-plan',
            {'content': '# Research plan\nExplain the synthetic concept.', 'notes': ''},
            shown['expected'],
            page=True,
        )
        # The editor's check goes on from its research plan by itself.
        self.assertEqual(shown['next'], 'research')
        _, payload, _ = blog_runner.job(self.root, ident)
        calls = []

        def worker(engine, data, guidance, **options):
            calls.append((data['worker'], options))
            if 'review_template' in data:
                value = review(data['review_template'])
            else:
                capture = data['sources'][0]
                value = dossier(data['worker'], capture['file'], capture['origin'], 'selected')
            return {'content': json.dumps(value), 'notes': 'Synthetic only'}

        result = synthesis_research.generate(
            directory, run, payload, worker, seconds=60, stop=threading.Event()
        )
        shown = blog_runner.submit(
            self.root, ident, 'research', result, shown['expected'], page=True
        )
        self.assertEqual(shown['next'], 'review')
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0][0], calls[1][0])
        self.assertFalse(any(c[1]['web'] for c in calls))
        _, data, _ = blog_runner.job(self.root, ident)
        self.assertIn('blog', data['research_bundle']['brief'].lower())
        self.assertIn('What to explain first', data['research_bundle']['brief'])
        from hub_workspace import Workspace

        included = Workspace.read_artifacts(None, directory, 'articles')
        self.assertIn('research/output.json', included)
        self.assertIn('research/brief.md', included)
        self.assertTrue(any(name.startswith('research/sources/revisions/') for name in included))
        import deep_research
        from types import SimpleNamespace

        fresh = self.article()
        imported = deep_research.command(
            self.root,
            SimpleNamespace(action='import', id=fresh, case=directory / research_contract.CASE),
        )
        self.assertEqual(imported['status'], 'complete')
        self.assertEqual(deep_research.status(self.root, fresh)['status'], 'complete')
        (directory / 'research/evidence.md').write_text('Changed')
        with self.assertRaisesRegex(ValueError, 'changed'):
            blog_runner.job(self.root, ident)

    def test_rejected_research_never_becomes_an_approved_blog_stage(self):
        from studio_core.research_contract import check_json

        self.assertTrue(check_json('{"schema":1}', {})[0])
        self.assertTrue(check_json('not JSON', {})[0])

    def test_actual_browser_worker_path_commits_only_after_the_session_guard(self):
        source = self.source(TEXT)
        shown = saved_selected_research(
            self.root,
            {
                'title': 'Synthetic explanation',
                'goal': 'Explain the bounded example',
                'audience': 'New learners',
                'sources': [source['id']],
                'research': 'supplied-only',
            },
        )
        ident = shown['id']
        blog_runner.submit(
            self.root,
            ident,
            'research-plan',
            {'content': '# Plan\nExplain this synthetic example.', 'notes': ''},
            shown['expected'],
            page=True,
        )

        def worker(engine, data, guidance, **options):
            if 'review_template' in data:
                value = review(data['review_template'])
            else:
                captured = data['sources'][0]
                value = dossier(data['worker'], captured['file'], captured['origin'], 'selected')
            return {'content': json.dumps(value), 'notes': ''}

        engine = blog_runner.Engine(self.root, worker)
        engine.control(ident, 'resume')
        engine._once(ident)
        self.assertEqual(engine.describe(ident)['next'], 'review', engine.local(ident))
        directory, _, _ = blog_runner.load(self.root, ident)
        research_contract.read_bundle(directory / 'research')

    def test_a_refused_page_research_is_kept_and_try_again_continues_from_it(self):
        source = self.source(TEXT)
        shown = saved_selected_research(
            self.root,
            {
                'title': 'Synthetic explanation',
                'goal': 'Explain the bounded example',
                'audience': 'New learners',
                'sources': [source['id']],
                'research': 'supplied-only',
            },
        )
        ident = shown['id']
        blog_runner.submit(
            self.root,
            ident,
            'research-plan',
            {'content': '# Plan\nExplain this synthetic example.', 'notes': ''},
            shown['expected'],
            page=True,
        )
        authors, accept = [], [False]

        def worker(engine, data, guidance, **options):
            if 'review_template' in data:
                value = review(data['review_template'], accepted=accept[0])
            else:
                authors.append(data)
                captured = data['sources'][0]
                value = dossier(data['worker'], captured['file'], captured['origin'], 'selected')
            return {'content': json.dumps(value), 'notes': ''}

        engine = blog_runner.Engine(self.root, worker)
        self.addCleanup(engine.close)
        engine.control(ident, 'resume')
        engine._once(ident)
        found = engine.describe(ident)
        directory, _, _ = blog_runner.load(self.root, ident)
        self.assertEqual(found['status'], 'failed')
        self.assertIn('after 3 rounds of writing and checking', found['error'])
        self.assertIn('kept on this computer', found['error'])
        self.assertEqual(len(authors), 3)
        kept = directory / '.studio-research-draft'
        self.assertTrue((kept / '.harness-research/synthesis.json').is_file())
        groups = found['research']['refusal']['groups']
        self.assertEqual({group['verdict'] for group in groups}, {'narrow'})
        self.assertEqual(
            found['research']['refusal']['count'], sum(group['count'] for group in groups)
        )
        self.assertFalse((directory / 'research').exists(), 'nothing unreviewed is published')
        accept[0] = True
        blog_runner.dispatch(self.root, 'retry', {'id': ident, 'expected': found['expected']})
        engine._once(ident)
        found = engine.describe(ident)
        self.assertEqual(found['next'], 'review', found['error'])
        # The first author of the retry corrected the kept dossier against the kept review.
        self.assertIsNotNone(authors[3]['previous_dossier'])
        self.assertEqual(authors[3]['previous_review']['facts'][0]['verdict'], 'narrow')
        self.assertFalse(kept.exists())
        research_contract.read_bundle(directory / 'research')

    def test_unfinished_research_continues_with_the_installed_helper_after_an_update(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        shared = Path(holder.name).resolve() / 'Harness Research'
        version = json.loads((Path(RUNTIME) / 'package.json').read_text())['version']
        old = shared / 'versions' / (version + '-' + 'a' * 8)
        newer = shared / 'versions' / ('9.9.9-' + 'b' * 8)
        for folder in (old, newer):
            shutil.copytree(RUNTIME, folder, ignore=shutil.ignore_patterns('tests', 'docs', '.git'))
        package = json.loads((newer / 'package.json').read_text())
        (newer / 'package.json').write_text(json.dumps({**package, 'version': '9.9.9'}))
        (shared / 'current').symlink_to('versions/' + old.name)
        os.environ['HARNESS_RESEARCH_RUNTIME'] = str(shared / 'current')
        source = self.source(TEXT)
        shown = saved_selected_research(
            self.root,
            {
                'title': 'Synthetic explanation',
                'goal': 'Explain the bounded example',
                'audience': 'New learners',
                'sources': [source['id']],
                'research': 'supplied-only',
            },
        )
        ident = shown['id']
        blog_runner.submit(
            self.root,
            ident,
            'research-plan',
            {'content': '# Plan\nExplain this synthetic example.', 'notes': ''},
            shown['expected'],
            page=True,
        )
        # The helper is updated before research runs, and the version it started on is
        # removed, as its installer does: research goes on with the installed one.
        (shared / 'current').unlink()
        (shared / 'current').symlink_to('versions/' + newer.name)
        shutil.rmtree(old)
        directory, _, run = blog_runner.load(self.root, ident)
        _, payload, _ = blog_runner.job(self.root, ident)

        def worker(engine, data, guidance, **options):
            if 'review_template' in data:
                value = review(data['review_template'])
            else:
                captured = data['sources'][0]
                value = dossier(data['worker'], captured['file'], captured['origin'], 'selected')
            return {'content': json.dumps(value), 'notes': ''}

        result = synthesis_research.generate(
            directory, run, payload, worker, seconds=60, stop=threading.Event()
        )
        from studio_core import research_view

        self.assertIn(research_view.CHECKED, result['notes'])
        self.assertIn('Explicit synthetic scope and usable brief.', result['notes'])
        research_contract.read_bundle(directory / 'research')
        self.assertEqual(run['research_contract']['version'], '9.9.9')
        again = synthesis_research.generate(
            directory, run, payload, worker, seconds=60, stop=threading.Event()
        )
        self.assertIn(research_view.CHECKED, again['notes'])

    def test_malformed_sections_are_repaired_using_real_helper_validation(self):
        for repair in (True, False):
            with self.subTest(repair=repair):
                directory = self.base / ('repaired' if repair else 'refused')
                directory.mkdir()
                run = {
                    'engine': 'codex',
                    'brief': {},
                    'research_contract': research_contract.snapshot(),
                }
                payload = {
                    'title': 'Synthetic',
                    'documents': {},
                    'research_policy': 'supplied-only',
                    'sources': [
                        {
                            'id': 'one',
                            'origin': 'https://example.invalid/docs',
                            'name': 'Synthetic',
                            'purposes': ['reference'],
                            'status': 'ready',
                            'text': TEXT,
                        }
                    ],
                }
                authors = []
                reviewers = []

                def worker(
                    engine,
                    data,
                    guidance,
                    *,
                    authors=authors,
                    reviewers=reviewers,
                    repair=repair,
                    **options,
                ):
                    if 'review_template' in data:
                        reviewers.append(data['worker'])
                        return {'content': json.dumps(review(data['review_template']))}
                    authors.append(data)
                    capture = data['sources'][0]
                    value = dossier(data['worker'], capture['file'], capture['origin'], 'selected')
                    if len(authors) == 1 or not repair:
                        value['sections'] = {'wrong': 'an object instead of an array'}
                    return {'content': json.dumps(value)}

                if repair:
                    synthesis_research.generate(
                        directory, run, payload, worker, seconds=60, stop=threading.Event()
                    )
                    research_contract.read_bundle(directory / 'research')
                    self.assertEqual(len(reviewers), 1)
                    self.assertNotEqual(authors[0]['worker'], reviewers[0])
                else:
                    with self.assertRaisesRegex(ValueError, 'one correction attempt'):
                        synthesis_research.generate(
                            directory, run, payload, worker, seconds=60, stop=threading.Event()
                        )
                    self.assertEqual(reviewers, [])
                    self.assertFalse((directory / 'research').exists())
                self.assertEqual(len(authors), 2)
                self.assertIn('sections must be an array', authors[1]['validation_error'])
                self.assertIn('previous_output', authors[1])


class PlanningTaskTests(Fixture):
    def test_the_author_is_given_the_plan_s_questions(self):
        from synthesis_fixture import research_stop

        directory = self.base / 'synthetic-research'
        directory.mkdir()
        research_stop(directory / 'research')
        seen = []

        def run(workflow, folder, task, invoke, sources):
            seen.append(task)

        with (
            patch.object(research_contract, 'runtime_for', return_value=directory),
            patch.object(research_contract.Workflow, 'run', run),
            patch.object(research_contract, 'publish'),
        ):
            synthesis_research.generate(
                directory,
                {'brief': {}, 'research_contract': {}},
                {
                    'title': 'Synthetic',
                    'sources': [],
                    'documents': {'research-plan': '- **instance-min**: Minimum?'},
                    'research_policy': 'supplied-only',
                },
                lambda *a, **k: self.fail('No provider job'),
                seconds=60,
                stop=threading.Event(),
            )
        self.assertEqual(
            seen[0]['planning_questions'], [{'id': 'instance-min', 'question': 'Minimum?'}]
        )


@unittest.skipUnless(RUNTIME, 'Set STUDIO_TEST_RESEARCH_RUNTIME for helper integration.')
class DeskResearchTests(Fixture):
    """A desk blog's research through the collection adapter and the real helper: its check
    in review units (#378) and a bundle from a supplied document (#550)."""

    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {'HARNESS_RESEARCH_RUNTIME': RUNTIME})
        env.start()
        self.addCleanup(env.stop)

    def worker(self, calls):
        def answer(engine, data, guidance, **options):
            mode = (data.get('_execution') or {}).get('mode')
            calls.append(
                (mode, data['worker'], sorted(s['file'] for s in data.get('sources') or ()))
            )
            if 'review_template' in data:
                value = review(data['review_template'])
            elif mode == 'evidence':
                capture = data['sources'][0]
                value = dossier(
                    data['worker'], capture['file'], capture['origin'], capture['permission']
                )
                value['sources'][0]['original_file'] = capture['original_file']
                value = {key: value[key] for key in ('schema', 'sources', 'facts')}
            else:
                fact = data['evidence']['facts'][0]['id']
                value = dossier(data['worker'])
                asked = [
                    q['id'] for q in (data.get('task') or {}).get('planning_questions') or ()
                ] or ['instance-min']
                value['findings'] = [
                    {
                        **value['findings'][0],
                        'id': ident,
                        'summary': {'text': TEXT, 'kind': 'summary', 'refs': [fact]},
                        'support': [fact],
                        'conditions': [],
                    }
                    for ident in asked
                ]
                value['sections'][0]['blocks'][0]['refs'] = [fact]
                value['brief'][0]['blocks'][0]['refs'] = [asked[0]]
                value = {key: value[key] for key in ('schema', 'findings', 'sections', 'brief')}
            return {'content': json.dumps(value), 'notes': 'Synthetic only'}

        return answer

    def test_desk_queue_keeps_inputs_execution_and_plan_across_retry(self):
        import desk
        import management
        import tool_jobs
        from studio_core import research_sources, research_units

        inputs = research_sources.Sources(self.root / '.research-sources')
        saved = inputs.create()
        saved = inputs.mutate(saved['id'], saved['revision'], 'capture', kind='text', text=TEXT)
        made = management.dispatch(
            self.root,
            'desk-create',
            {
                'operation': 'a' * 32,
                'way': 'topic',
                'title': 'Synthetic explanation',
                'point': 'Explain bounded examples',
                'audience': 'New learners',
                'research_inputs': {'id': saved['id'], 'expected': saved['revision']},
            },
        )
        ident = made['id']
        self.addCleanup(lambda: blog_runner.ENGINES.pop(str(self.root), None))
        start = desk.read_start(self.root, ident)
        calls, plans = [], []
        answer = self.worker(calls)

        def worker(engine, data, guidance, **options):
            if 'worker' not in data:
                plans.append(data)
                return {'content': '- **instance-min**: Minimum?', 'notes': ''}
            return answer(engine, data, guidance, **options)

        def interrupted(target, *args, **kwargs):
            (target / research_contract.CASE).mkdir()
            raise ValueError('Synthetic interruption.')

        engine = blog_runner.Engine(self.root, worker=worker)
        with patch.object(synthesis_research, 'generate', side_effect=interrupted):
            tool_jobs.once(engine)
        retried = management.dispatch(self.root, 'desk-retry', {'id': ident})
        for view in (made, retried):
            job = tool_jobs.read(self.root, view['working']['id'])
            for key in ('research_inputs', 'research_execution'):
                self.assertEqual(job['metadata']['desk'][key], start[key])
        tool_jobs.once(engine)
        view = management.view(self.root, 'desk', {'id': [ident]})
        self.assertEqual(len(plans), 1)
        self.assertEqual(view['start']['step'], 'outline', view['start']['problem'])
        self.assertTrue(view['research'])
        self.assertTrue(any(mode == 'evidence' and files for mode, _, files in calls))
        if research_units.capability(RUNTIME):
            self.assertTrue(any(mode == 'review-unit' for mode, _, _ in calls))

    def test_desk_pauses_after_one_review_and_can_draft_without_publishing_the_report(self):
        import desk_jobs
        import management
        import tool_jobs
        from studio_core import research_sources

        inputs = research_sources.Sources(self.root / '.research-sources')
        saved = inputs.create()
        saved = inputs.mutate(saved['id'], saved['revision'], 'capture', kind='text', text=TEXT)
        made = management.dispatch(
            self.root,
            'desk-create',
            {
                'operation': 'b' * 32,
                'way': 'topic',
                'title': 'Synthetic explanation',
                'point': 'Explain bounded examples',
                'audience': 'New learners',
                'research_inputs': {'id': saved['id'], 'expected': saved['revision']},
            },
        )
        ident = made['id']
        self.addCleanup(lambda: blog_runner.ENGINES.pop(str(self.root), None))
        calls = []
        answer = self.worker(calls)

        def worker(engine, data, guidance, **options):
            if 'worker' not in data:
                return {'content': '- **instance-min**: Minimum?', 'notes': ''}
            result = answer(engine, data, guidance, **options)
            value = json.loads(result['content'])
            if data['_execution']['mode'] == 'compose':
                del value['schema']
            if 'review_template' in data and value.get('prose'):
                value['prose'][0].update(verdict='narrow', note='Synthetic wording needs revision.')
            return {'content': json.dumps(value), 'notes': ''}

        tool_jobs.once(blog_runner.Engine(self.root, worker=worker))
        view = management.view(self.root, 'desk', {'id': [ident]})
        progress = view['start']['research_progress']
        self.assertEqual(progress['phase'], 'revision-requested', view['start']['problem'])
        self.assertEqual([mode for mode, _, _ in calls].count('compose'), 1)
        self.assertFalse(view['research'])
        self.assertFalse(view['working'])
        self.assertIn('Synthetic wording needs revision.', progress['correction']['notes'])
        writing = management.dispatch(self.root, 'desk-retry', {'id': ident, 'draft_first': True})
        self.assertEqual(writing['working']['kind'], 'desk-outline')
        self.assertFalse(writing['research'])
        self.assertTrue((desk_jobs.staging(self.root, ident) / research_contract.CASE).is_dir())

    def test_desk_research_checks_in_units_and_its_bundle_names_no_folder_of_this_computer(self):
        from studio_core import research_session, research_units

        directory = self.base / 'synthetic-desk-research'
        directory.mkdir()
        run = {
            'engine': 'claude',
            'brief': {'audience': 'New learners', 'goal': 'Explain bounded examples'},
            'research_contract': research_contract.capability(Path(RUNTIME)),
            'research_execution': research_session.execution(RUNTIME, 3),
        }
        payload = {
            'title': 'Synthetic explanation',
            'sources': [
                {
                    'id': 'notes',
                    'origin': 'Supplied synthetic notes',
                    'text': TEXT,
                    'name': 'Synthetic notes',
                    'purposes': ['reference'],
                    'status': 'ready',
                }
            ],
            'documents': {'research-plan': '- **instance-min**: Minimum?'},
            'research_from': {'documents': True, 'sites': [], 'web': False},
        }
        calls = []
        synthesis_research.generate(
            directory, run, payload, self.worker(calls), seconds=60, stop=threading.Event()
        )
        facts, manifest = research_contract.read_bundle(directory / 'research')
        self.assertTrue(facts['review']['accepted'])
        reviews = [call for call in calls if call[0] == 'review-unit']
        units = bool(research_units.capability(RUNTIME))
        self.assertEqual(run['research_execution'].get('review'), research_units.entry(RUNTIME))
        self.assertEqual(len(reviews), 2 if units else 0)
        if units:
            self.assertEqual(
                len({worker for _, worker, _ in reviews}), 2, 'a fresh reviewer for each unit'
            )
            self.assertEqual(len(facts['review']['reviewers']), 2)
        # No folder of this computer in the bundle, only on a Harness Research that records a supplied document as supplied:<name> (1.6.0 and newer); an older one records the folder it was taken from.
        if research_contract.labels_supplied(RUNTIME):
            self.assertTrue(all(s['origin'].startswith('supplied:') for s in facts['sources']))
            places = {
                str(directory),
                str(directory.resolve()),
                tempfile.gettempdir(),
                str(Path(tempfile.gettempdir()).resolve()),
                str(Path.home()),
            }
            for name in [entry['file'] for entry in manifest['artifacts']] + ['output.json']:
                said = (directory / 'research' / name).read_bytes().decode('utf-8', 'replace')
                for place in places:
                    self.assertNotIn(place, said, name)

    def test_desk_research_stopped_while_gathering_goes_on_from_its_kept_case(self):
        """A desk start's research stopped while gathering, carried through staging as
        desk_jobs.research_run carries it (copy_case), goes on from the evidence it accepted
        and reaches checked research: only the unfinished area is gathered again (#557)."""
        from studio_core import research_session

        def run_for():
            return {
                'engine': 'claude',
                'brief': {'audience': 'New learners', 'goal': 'Explain bounded examples'},
                'research_contract': research_contract.capability(Path(RUNTIME)),
                'research_execution': research_session.execution(RUNTIME, 3),
            }

        payload = {
            'title': 'Synthetic explanation',
            'sources': [
                {
                    'id': 'notes',
                    'origin': 'Supplied synthetic notes',
                    'text': TEXT,
                    'name': 'Synthetic notes',
                    'purposes': ['reference'],
                    'status': 'ready',
                }
            ],
            'documents': {
                'research-plan': '- **instance-min**: Minimum?\n- **instance-max**: Maximum?'
            },
            'research_from': {'documents': True, 'sites': [], 'web': False},
        }
        stop, calls, seen = threading.Event(), [], []
        answer = self.worker(calls)
        kept_one, order = threading.Event(), []

        def watch(event):
            if event.get('streams'):
                seen.append(event)
                if any(row.get('status') == 'kept' for row in event['streams']):
                    kept_one.set()

        def stopping(engine, data, guidance, **options):
            if (data.get('_execution') or {}).get('mode') == 'evidence':
                order.append(data['worker'])
                if len(order) == 2:
                    # The person presses Stop once one area is kept, while the other is
                    # gathered: its answer arrives after the Stop and is not adopted.
                    kept_one.wait(20)
                    stop.set()
            return answer(engine, data, guidance, **options)

        first = self.base / 'stopped-desk-research'
        first.mkdir()
        with self.assertRaises(Exception) as raised:
            synthesis_research.generate(
                first, run_for(), payload, stopping, seconds=60, stop=stop, progress=watch
            )
        ended = seen[-1]['ended_in']
        self.assertEqual((ended['part'], ended['how']), ('research', 'stopped'))
        self.assertNotIn('regathers', ended, 'the collection is kept, not started again')
        self.assertEqual(ended['said'], 'Research stopped. Kept: 1 of 2 research areas.')
        self.assertEqual(
            str(raised.exception),
            ended['said'],
            'what Blog Studio keeps as the error is the sentence',
        )
        gathered = sum(call[0] == 'evidence' for call in calls)
        self.assertEqual(gathered, 2)
        # Staging keeps the stopped case; the next try copies it into a new folder and goes on.
        kept = self.base / 'staging'
        kept.mkdir()
        research_contract.copy_case(first / research_contract.CASE, kept / research_contract.CASE)
        again = self.base / 'again'
        again.mkdir()
        research_contract.copy_case(kept / research_contract.CASE, again / research_contract.CASE)
        synthesis_research.generate(
            again, run_for(), payload, answer, seconds=60, stop=threading.Event()
        )
        facts, _ = research_contract.read_bundle(again / 'research')
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual(
            sum(call[0] == 'evidence' for call in calls) - gathered,
            1,
            'only the area that was not kept is gathered again',
        )
        state = json.loads(
            (research_session.case_for(again) / '.harness-research/collection.json').read_text()
        )
        self.assertEqual(state['generation'], 1, 'the same collection goes on')


class ParallelMeterTests(unittest.TestCase):
    def test_investigator_usage_reaches_stage_meter_without_duplicate_main_usage(self):
        import blog_worker

        with blog_worker.metered() as total:
            forward = blog_worker.forwarded_meter()

            def child():
                with blog_worker.metered() as observations:
                    blog_worker.reported(tokens=12, dollars=0.25)
                forward(observations)

            thread = threading.Thread(target=child)
            thread.start()
            thread.join(2)
            with blog_worker.metered() as main:
                blog_worker.reported(tokens=None, dollars=None)
            forward(main)
        self.assertEqual(
            total, [{'tokens': 12, 'dollars': 0.25}, {'tokens': None, 'dollars': None}]
        )
