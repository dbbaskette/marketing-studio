"""Exercise the actual writing queue with synthetic posts and captured pages."""

import isolation  # noqa: F401
import json
from unittest.mock import patch

import blog_runner
import desk
import desk_jobs
import tool_jobs
from studio_core import research_sources, work_summary
from test_desk_start import ChainCase, OUTLINE


class DraftFirstTests(ChainCase):
    def test_topic_one_pass_opens_editable_sections_before_check(self):
        made = self.begin(one_pass=True, draft_first=True, research_from={'web': True})
        self.assertEqual(made['start']['steps'], ['draft'])
        self.run_jobs(1)
        view = self.get('desk', id=made['id'])
        self.assertTrue(view['start']['ended_at'])
        self.assertEqual(view['working']['kind'], 'finish-facts')
        self.assertEqual([call['kind'] for call in self.calls], ['draft'])
        self.assertFalse(self.calls[0]['web'])
        self.assertEqual(view['sections'][0]['heading'], 'Why jobs stop')
        self.assertTrue(view['sections'][0]['text'])

    def test_one_pass_does_not_skip_explicit_research(self):
        made = self.begin(one_pass=True, research_from={'web': True})
        self.assertEqual(made['start']['steps'], ['research', 'outline', 'draft'])

    def test_incomplete_one_pass_is_retryable_without_starting_checks(self):
        made = self.begin(one_pass=True, draft_first=True, research_from={'web': True})
        self.check(lambda *a, **kw: {'content': 'Opening.\n\n## Empty\n'})
        view = self.get('desk', id=made['id'])
        self.assertIn('incomplete draft', view['start']['problem'])
        summary = work_summary.read(self.folder(made['id']))
        self.assertEqual(summary['action'], 'Review stopped draft')
        self.assertEqual(summary['state'], 'needs-you')
        self.assertFalse(view.get('working'))
        self.post('desk-retry', {'id': made['id']})
        self.run_jobs(1)
        self.assertTrue(self.get('desk', id=made['id'])['start']['ended_at'])
        self.assertEqual(work_summary.read(self.folder(made['id']))['action'], 'Review draft')

    def check(self, worker):
        tool_jobs.once(blog_runner.Engine(self.root, worker=worker))

    def test_draft_opens_before_web_check_and_rejects_invented_passages(self):
        made = self.begin(draft_first=True, research_from={'web': True})
        self.assertEqual(made['start']['steps'], ['outline', 'draft'])
        self.run_jobs(2)
        view = self.get('desk', id=made['id'])
        self.assertTrue(view['start']['ended_at'])
        self.assertEqual(view['working']['kind'], 'finish-facts')
        self.assertEqual([c['kind'] for c in self.calls], ['outline', 'draft'])
        self.assertFalse(any(c['web'] for c in self.calls))
        page = 'https://example.org/guide'
        calls = []

        def worker(engine, data, guidance, **options):
            calls.append(options['web'])
            if options['web']:
                self.assertEqual(set(data), {'title', 'headings'})
                return {'content': json.dumps({'urls': [page, page]})}
            name = data['sources'][0]['id']
            return {
                'content': json.dumps(
                    {
                        'claims': [
                            {
                                'part': 'opening',
                                'before': 'Jobs stop.',
                                'source': name,
                                'passage': 'Jobs stop.',
                                'verdict': 'supported',
                            },
                            {
                                'part': 'opening',
                                'before': 'Work should not.',
                                'source': name,
                                'passage': 'Invented.',
                                'verdict': 'contradicted',
                                'after': 'Change it.',
                            },
                        ]
                    }
                )
            }

        with patch('blog_library.fetch', return_value=(b'Jobs stop.', page, 'text/plain')) as fetch:
            self.check(worker)
        fetch.assert_called_once()
        self.assertEqual(calls, [True, False])
        done = self.get('desk', id=made['id'])
        self.assertEqual(done['revision'], view['revision'])
        facts = done['finishing']['facts']
        self.assertFalse(facts['stale'])
        missing, supported = facts['items']
        self.assertEqual(missing['verdict'], 'not-in-sources')
        self.assertNotIn('after', missing)
        self.assertEqual(supported['source'], page)
        self.assertEqual(supported['passage'], 'Jobs stop.')
        self.assertIsNone(done['research'])

    def test_selected_sources_are_read_without_search_and_missing_inputs_fail_closed(self):
        inputs = research_sources.Sources(self.root / '.research-sources')
        saved = inputs.create()
        saved = inputs.mutate(
            saved['id'], saved['revision'], 'capture', kind='text', text='Synthetic evidence.'
        )
        made = self.begin(
            draft_first=True, research_inputs={'id': saved['id'], 'expected': saved['revision']}
        )
        self.run_jobs(2)
        for call in self.calls:
            self.assertIn('Synthetic evidence.', call['payload']['sources'][0]['text'])
        self.check(lambda *args, **kwargs: {'content': '{"claims":[]}'})
        view = self.get('desk', id=made['id'])
        self.assertEqual(view['finishing']['facts']['checked_sources'], 1)
        directory = self.folder(made['id'])
        (directory / 'sources/research-inputs/manifest.json').unlink()
        with self.assertRaisesRegex(ValueError, 'selected research inputs'):
            self.post('desk-finish', {'id': made['id'], 'seen': view['revision'], 'tool': 'facts'})

    def test_recover_a_stopped_start_without_discarding_its_case(self):
        self.failing['research'] = ValueError('Report needs revision.')
        made = self.begin(research_from={'web': True})
        self.run_jobs(1)
        kept = desk_jobs.staging(self.root, made['id']) / 'kept'
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text('Pending evidence')
        retried = self.post('desk-retry', {'id': made['id'], 'draft_first': True})
        self.assertEqual(retried['working']['kind'], 'desk-outline')
        self.run_jobs(2)
        self.assertEqual(kept.read_text(), 'Pending evidence')
        self.assertTrue(desk.read_start(self.root, made['id'])['ended_at'])
        self.check(lambda *a, **k: {'content': '{"urls":[]}'})
        done = self.get('desk', id=made['id'])
        self.assertTrue(done['sections'][0]['text'])
        self.assertFalse(done['start']['problem'])
        self.assertIn('No readable sources', done['jobs'][-1]['error'])

    def test_existing_draft_is_never_rewritten_by_a_check(self):
        source = self.source('Evidence.', 'reference')
        made = self.start(first_pass='facts', sources=[source])
        self.assertEqual(made['working']['kind'], 'finish-facts')
        edited = self.post(
            'desk-save', {'id': made['id'], 'seen': 1, 'part': 'opening', 'text': 'An author edit.'}
        )
        with patch('blog_library.fetch') as fetch:
            self.check(lambda *a, **k: {'content': '{"claims":[]}'})
        fetch.assert_not_called()
        view = self.get('desk', id=made['id'])
        self.assertEqual(view['opening'], 'An author edit.')
        self.assertEqual(view['revision'], edited['revision'])
        self.assertTrue(view['finishing']['facts']['stale'])
        self.assertIsNone(view['start'])

    def test_outline_goes_straight_to_writing_and_stopping_the_check_keeps_the_draft(self):
        made = self.post(
            'desk-create',
            {
                'operation': 'b' * 32,
                'way': 'outline',
                'outline': OUTLINE,
                'draft_first': True,
                'research_from': {'web': True},
            },
        )
        self.assertEqual(made['working']['kind'], 'desk-draft')
        self.run_jobs(1)
        view = self.get('desk', id=made['id'])
        stopped = self.post('desk-stop', {'id': made['id'], 'job': view['working']['id']})
        self.assertFalse(stopped['start']['problem'])
        self.assertIsNone(stopped['working'])
        self.assertEqual(stopped['opening'], view['opening'])

    def test_web_first_pass_is_idempotent_and_blocks_stale_replacements(self):
        made = self.start(first_pass='web-facts')
        self.assertEqual(self.start(first_pass='web-facts')['working']['id'], made['working']['id'])
        page = 'https://example.org/guide'
        calls = []

        def worker(engine, data, guidance, **options):
            calls.append(options['web'])
            if options['web']:
                return {'content': json.dumps({'urls': [page]})}
            return {
                'content': json.dumps(
                    {
                        'claims': [
                            {
                                'before': 'An opening paragraph.',
                                'part': 'opening',
                                'verdict': 'contradicted',
                                'passage': 'A different introduction.',
                                'source': data['sources'][0]['id'],
                                'after': 'A different introduction.',
                            }
                        ]
                    }
                )
            }

        with patch(
            'blog_library.fetch',
            return_value=(b'<p>A different introduction.</p>', page, 'text/html'),
        ):
            self.check(worker)
        self.assertEqual(calls, [True, False])
        view = self.get('desk', id=made['id'])
        self.assertEqual(view['markdown'], made['markdown'])
        facts = view['finishing']['facts']
        self.assertEqual(facts['items'][0]['after'], 'A different introduction.')
        edited = self.post(
            'desk-save', {'id': made['id'], 'part': 'title', 'text': 'Another title', 'seen': 1}
        )
        with self.assertRaisesRegex(ValueError, 'draft changed'):
            self.post(
                'desk-apply',
                {
                    'id': made['id'],
                    'seen': edited['revision'],
                    'job': facts['job'],
                    'items': [{'id': facts['items'][0]['id']}],
                },
            )

    def test_off_site_results_are_blocked_before_lookup(self):
        from unittest.mock import Mock
        import desk_claims

        engine = Mock()
        engine.stop.is_set.return_value = False
        engine.worker.return_value = {'content': '{"urls":["https://outside.example.org/docs"]}'}
        job = {'engine': 'codex', 'payload': {'title': 'Example', 'sections': []}}
        with patch('blog_library.socket.getaddrinfo') as lookup:
            pages = desk_claims._pages(
                engine, job, {'sites': ['https://allowed.example.org'], 'web': False}
            )
        lookup.assert_not_called()
        self.assertEqual(pages, [])
        engine.stop.is_set.return_value = True
        self.assertEqual(desk_claims._pages(engine, job, {'web': True}), [])
        engine.worker.assert_called_once()

    def test_no_pages_and_malformed_verdict_are_never_reported_as_verified(self):
        made = self.start(first_pass='web-facts', sources=[self.source('Evidence.', 'reference')])

        def worker(engine, data, guidance, **options):
            if options['web']:
                return {'content': '{"urls":[]}'}
            return {
                'content': '{"claims":[{"before":"An opening paragraph.","part":"opening","verdict":[]}]}'
            }

        self.check(worker)
        view = self.get('desk', id=made['id'])
        self.assertTrue(view['jobs'][-1]['error'])
        self.assertNotIn('facts', view['finishing'])
        self.post('desk-finish', {'id': made['id'], 'seen': 1, 'tool': 'facts', 'search_web': True})
        self.check(lambda *args, **kwargs: {'content': '{"urls":[],"claims":[]}'})
        view = self.get('desk', id=made['id'])
        self.assertTrue(view['finishing']['facts']['no_pages'])
        self.assertEqual(view['markdown'], made['markdown'])
