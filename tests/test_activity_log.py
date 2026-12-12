"""The shared activity lines and per-project Activity log (#294), with disposable folders."""
import json
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path

import marketing_studio  # noqa: F401  puts the shared core on the import path
from studio_core import activity_log, agent_events


@dataclass
class Ended:
    """Stands in for agents.Outcome: how a job ended."""
    finished: bool
    reason: str | None = None
    detail: str = ''


class LinesTests(unittest.TestCase):
    def test_lines_keep_times_and_drop_the_oldest_past_the_cap(self):
        lines = activity_log.Lines(limit=3, clock=iter(f'2030-01-01T00:00:0{n}Z'
                                                         for n in range(9)).__next__)
        for text in ('Started', 'Thinking', 'Searching the web',
                     'Reading saved source S1', 'Handing back research-result'):
            lines.append(text)
        self.assertEqual(lines.count, 5)
        self.assertEqual([line['text'] for line in lines.items()],
                         ['Searching the web', 'Reading saved source S1',
                          'Handing back research-result'])
        self.assertEqual(lines.latest(), {'at': '2030-01-01T00:00:04Z',
                                          'text': 'Handing back research-result'})

    def test_the_default_cap_is_two_hundred_lines(self):
        lines = activity_log.Lines()
        for number in range(250):
            lines.append(f'Reading saved source S{number}')
        self.assertEqual(len(lines), 200)
        self.assertEqual(lines.items()[0]['text'], 'Reading saved source S50')

    def test_raw_json_and_empty_lines_are_never_kept_and_long_lines_are_clipped(self):
        lines = activity_log.Lines()
        lines.append('{"type": "assistant", "message": {"content": "secret"}}')
        lines.append('[1, 2]')
        lines.append('   ')
        lines.append(None)
        lines.append('x' * 1000)
        kept = lines.items()
        self.assertEqual(len(kept), 1)
        self.assertEqual(len(kept[0]['text']), activity_log.LINE_LENGTH)
        self.assertTrue(kept[0]['text'].endswith('…'))

    def test_live_shows_each_running_job_with_its_latest_line(self):
        lines = activity_log.Lines()
        lines.append('Started')
        lines.append('Reading saved source S3')
        shown, = activity_log.live([('research:investigate-1-a', {
            'label': 'Investigating research area a', 'started_at': '2030-01-01T00:00:00Z',
            'lines': lines, 'folder': Path('/somewhere'), 'stop': threading.Event()})])
        self.assertEqual(shown['now']['text'], 'Reading saved source S3')
        # A poll carries the latest line and how many there are, never the lines themselves.
        self.assertEqual(set(shown), {'id', 'label', 'started_at', 'now', 'count'})
        self.assertEqual(shown['count'], 2)
        # A worker kept as plain strings, as an older caller or a test has it, still reads.
        old, = activity_log.live([('x', {'label': 'X', 'started_at': None, 'lines': ['Writing']})])
        self.assertEqual((old['now'], old['count']), ({'at': None, 'text': 'Writing'}, 1))

    def test_an_open_show_activity_reads_only_the_lines_it_has_not_had(self):
        lines = activity_log.Lines(limit=3)
        workers = [('job', {'label': 'Job', 'started_at': None, 'lines': lines})]
        for text in ('One', 'Two'):
            lines.append(text)
        first = activity_log.running_lines(workers, 'job', 0)
        self.assertEqual(([line['text'] for line in first['lines']], first['count'],
                          first['start']), (['One', 'Two'], 2, 0))
        for text in ('Three', 'Four', 'Five'):
            lines.append(text)
        later = activity_log.running_lines(workers, 'job', first['count'])
        self.assertEqual([line['text'] for line in later['lines']], ['Three', 'Four', 'Five'])
        self.assertEqual(activity_log.running_lines(workers, 'job', 5)['lines'], [])
        # Opened late, it is told the lines before the cap are not here.
        late = activity_log.running_lines(workers, 'job', 0)
        self.assertEqual((late['start'], len(late['lines'])), (2, 3))
        self.assertEqual(activity_log.running_lines(workers, 'gone', 0),
                         {'lines': [], 'count': 0, 'start': 0, 'running': False})

    def test_lines_can_be_appended_from_another_thread_while_read(self):
        lines = activity_log.Lines()
        writer = threading.Thread(target=lambda: [lines.append(f'Line {n}') for n in range(500)])
        writer.start()
        while writer.is_alive():
            activity_log.live([('a', {'label': 'A', 'started_at': None, 'lines': lines})])
        writer.join()
        self.assertEqual(lines.count, 500)


class LogTests(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.path = Path(holder.name) / 'project' / 'work' / activity_log.FILE

    def test_queries_and_provider_errors_are_not_activity(self):
        private = 'synthetic private phrase'
        lines = activity_log.Lines()
        for tool in ('save_source', 'search_source', 'web_search', 'search_icons', 'read_input'):
            lines.append(agent_events.describe(tool, {'url': 'https://a:b@example.invalid/?token=private#fragment',
                'query': private, 'words': private, 'name': private, 'source_id': private}))
        lines.append('Searching the web: ' + private)
        reader = agent_events.CodexEvents()
        for line in reader.feed({'type': 'error', 'message': private}):
            lines.append(line)
        activity_log.append(self.path, activity_log.entry('Check', 'research', None, 'failed',
                            lines, detail='https://example.invalid/?key=private'))
        for hidden in ('private', 'example.invalid', 'fragment', 'a:b'):
            self.assertNotIn(hidden, self.path.read_text())

    def test_usage_is_recorded_once_and_cache_is_part_of_input(self):
        lines = activity_log.Lines()
        claude = agent_events.ClaudeEvents()
        claude.feed({'type': 'result', 'subtype': 'success', 'total_cost_usd': 0,
                     'usage': {'input_tokens': 10, 'cache_creation_input_tokens': 4,
                               'cache_read_input_tokens': 20, 'output_tokens': 3}})
        lines.measure(claude)
        codex = agent_events.CodexEvents()
        codex.feed({'type': 'turn.completed', 'usage': {'input_tokens': 34,
                    'cached_input_tokens': 20, 'output_tokens': 3}})
        codex.feed({'type': 'turn.completed'})
        lines.measure(codex)
        activity_log.append(self.path, activity_log.entry('Check', 'research', None, 'failed', lines))
        first, second = activity_log.view(self.path)['jobs'][0]['usage']
        self.assertEqual(first, dict(input=34, cached=20, output=3, dollars=0, partial=False))
        self.assertEqual(second, dict(first, partial=True, dollars=None))
        self.assertEqual(activity_log.totals([{'dollars': 1, 'tokens': 37}, {'assistant': True}]),
                         (None, None))
        self.assertEqual(activity_log.totals([{'dollars': 0, 'tokens': 37}, {'runner': True}]), (0, 37))

    def test_saved_work_milestones_exclude_setup_and_freeze_at_completion(self):
        def at(n):
            return f'2030-01-01T00:00:{n:02d}Z'
        activity_log.checkpoint(self.path, 'accepted', at=at(0))
        for step, second in [('research', 1), ('scan', 3), ('document@101', 6),
                             ('document@201', 7), ('deck-outline@101', 9)]:
            activity_log.checkpoint(self.path, 'output-saved', step, at(second))
        activity_log.checkpoint(self.path, 'completed', at=at(12))
        jobs = [{'step': 'scan', 'started_at': at(2), 'ended_at': at(3), 'outcome': 'finished'},
                {'step': 'scan', 'started_at': at(1), 'ended_at': at(2), 'outcome': 'failed'}]
        timing = activity_log.timing(self.path, jobs)
        self.assertEqual([timing[k] for k in ('first_result_seconds', 'first_outline_seconds',
                          'first_draft_seconds', 'first_slide_seconds', 'completion_seconds',
                          'elapsed_seconds', 'retries')], [1, 3, 6, 9, 12, 12, 1])

    def test_endings_read_from_an_outcome(self):
        self.assertEqual(activity_log.ending(Ended(True)), 'finished')
        self.assertEqual(activity_log.ending(Ended(False, 'stopped')), 'stopped')
        self.assertEqual(activity_log.ending(Ended(False, 'timeout')), 'timeout')
        self.assertEqual(activity_log.ending(Ended(False, 'limit')), 'limit')
        self.assertEqual(activity_log.ending(Ended(False, 'failed')), 'failed')
        self.assertEqual(activity_log.ending(Ended(False, 'unavailable')), 'failed')
        with self.assertRaises(ValueError):
            activity_log.entry('A', 'a', None, 'gone', [])

    def test_a_project_with_no_log_says_so(self):
        found = activity_log.view(self.path)
        self.assertEqual(found['jobs'], [])
        self.assertEqual(found['empty'], 'No activity recorded yet.')
        self.path.parent.mkdir(parents=True)
        self.path.write_text('not json\n{"outcome": "unknown"}\n', encoding='utf-8')
        self.assertEqual(activity_log.view(self.path)['empty'], 'No activity recorded yet.')

    def test_first_saved_result_is_distinct_from_parallel_model_completion(self):
        at = lambda seconds: f'2030-01-01T00:00:{seconds:02d}Z'
        for event, seconds in [('accepted', 0), ('queued', 0), ('working', 2), ('output-saved', 5)]:
            activity_log.checkpoint(self.path, event, 'section-a', at(seconds))
        jobs = [{'started_at': at(2), 'ended_at': at(6)}]
        running = [('b', {'started_at': at(3)})]
        timing = activity_log.timing(self.path, jobs, running,
                                    datetime(2030, 1, 1, 0, 0, 10, tzinfo=timezone.utc))
        self.assertEqual(timing['first_result_seconds'], 5)
        self.assertEqual(timing['model_seconds'], 8)
        self.assertEqual(timing['assistant_seconds'], 11)
        self.assertEqual(timing['queue_seconds'], 2)
        self.assertIsNone(timing['waiting_seconds'])
        self.assertEqual(timing['saved_units'], 1)
        self.assertEqual(activity_log.read(self.path), [])

    def test_observing_kept_results_is_idempotent_even_in_the_same_second(self):
        attempt = {'outcome': 'kept', 'ended_at': '2030-01-01T00:00:05Z'}
        record = {'started_at': '2030-01-01T00:00:00Z', 'steps': {
            'intake': {'attempts': [attempt]}, 'section-a': {'attempts': [attempt]},
            'section-b': {'attempts': [attempt]}}}
        activity_log.observe(self.path, record)
        activity_log.observe(self.path, record)
        self.assertEqual(len(activity_log.checkpoints(self.path)), 3)
        self.assertEqual(activity_log.view(self.path)['timing']['saved_units'], 2)
        self.assertIsNone(activity_log.timing(self.path.with_name('missing')))

    def test_trimming_keeps_first_result_and_accepted_boundary(self):
        activity_log.checkpoint(self.path, 'accepted', at='2030-01-01T00:00:00Z')
        activity_log.checkpoint(self.path, 'output-saved', 'first', '2030-01-01T00:00:05Z')
        for number in range(500):
            activity_log.checkpoint(self.path, 'working', str(number), '2030-01-01T00:00:10Z')
            activity_log.append(self.path, activity_log.entry('Job', str(number), None,
                                                            'finished', ['Line'] * 10))
        timing = activity_log.timing(self.path)
        self.assertEqual(timing['first_result_seconds'], 5)
        self.assertEqual(len(activity_log.read(self.path)), activity_log.JOBS)

    def test_known_check_and_person_wait_boundaries_are_separate(self):
        for event, second in [('accepted', 0), ('checking', 2), ('ready', 5),
                              ('working', 8), ('stopped', 10)]:
            activity_log.checkpoint(self.path, event, at=f'2030-01-01T00:00:{second:02d}Z')
        timing = activity_log.timing(self.path, clock=datetime(2030, 1, 1, 0, 0, 15,
                                                             tzinfo=timezone.utc))
        self.assertEqual(timing['check_seconds'], 3)
        self.assertEqual(timing['waiting_seconds'], 3)

    def test_jobs_are_read_newest_first_with_their_outcome_and_lines(self):
        for number, ended in enumerate(('finished', 'failed', 'stopped', 'timeout', 'limit')):
            lines = activity_log.Lines()
            lines.append(f'Doing job {number}')
            activity_log.append(self.path, activity_log.entry(
                f'Job {number}', f'step-{number}', '2030-01-01T00:00:00Z', ended, lines,
                detail='It did not finish in 600 seconds, so it was stopped.'))
        jobs = activity_log.view(self.path)['jobs']
        self.assertEqual([job['label'] for job in jobs], [f'Job {n}' for n in range(4, -1, -1)])
        self.assertEqual([job['words'] for job in jobs],
                         ['Reached a limit', 'Out of time', 'Stopped', 'Failed', 'Finished'])
        # The view is headers: each job's lines are read when it is opened.
        self.assertNotIn('lines', jobs[0])
        self.assertEqual(jobs[0]['steps'], 1)
        opened = activity_log.entry_lines(self.path, jobs[0]['id'])
        self.assertEqual(opened['lines'][0]['text'], 'Doing job 4')
        self.assertRegex(opened['lines'][0]['at'], r'^\d{4}-\d\d-\d\dT')
        self.assertTrue(activity_log.entry_lines(self.path, 'nothing')['missing'])
        jobs = activity_log.read(self.path)
        self.assertNotIn('detail', jobs[-1])   # a job that finished says no why
        self.assertIn('600 seconds', jobs[0]['detail'])

    def test_the_log_keeps_the_newest_jobs_and_each_job_its_newest_lines(self):
        for number in range(activity_log.JOBS + activity_log.SLACK + 5):
            activity_log.append(self.path, activity_log.entry(
                f'Job {number}', 'step', None, 'finished', [f'Line {number}']))
        jobs = activity_log.read(self.path)
        self.assertLessEqual(len(self.path.read_text().splitlines()),
                             activity_log.JOBS + activity_log.SLACK)
        self.assertEqual(len(jobs), activity_log.JOBS)
        self.assertEqual(jobs[0]['label'], f'Job {activity_log.JOBS + activity_log.SLACK + 4}')
        long = activity_log.entry('Long', 'step', None, 'finished',
                                  [f'Line {n}' for n in range(450)])
        self.assertEqual(len(long['lines']), activity_log.LINES)
        self.assertEqual(long['lines'][0]['text'], 'Line 250')
        self.assertEqual(long['dropped'], 250)

    def test_the_log_holds_plain_lines_only(self):
        lines = activity_log.Lines()
        lines.append('Searching the web')
        lines.append(json.dumps({'type': 'user', 'message': {'content': 'The task text'}}))
        activity_log.append(self.path, activity_log.entry(
            'Investigating', 'research:investigate-1', None, 'failed', lines,
            detail='{"type": "result", "result": "raw"}'))
        written = json.loads(self.path.read_text())
        self.assertEqual(set(written), {'id', 'label', 'step', 'started_at', 'ended_at',
                                        'outcome', 'lines', 'dropped'})
        self.assertEqual([line['text'] for line in written['lines']],
                         ['Searching the web'])
        self.assertNotIn('The task text', self.path.read_text())


    def test_a_spending_warning_from_an_older_log_is_passed_over_and_never_written(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({'checkpoint': 'spending-warning', 'unit': 'Reported spending reached the warning.',
                                         'at': '2030-01-01T00:00:01Z'}) + '\n')
        before = self.path.read_text()
        self.assertEqual(activity_log.checkpoints(self.path), [])
        self.assertNotIn('spending_warnings', activity_log.view(self.path))
        with self.assertRaises(ValueError):
            activity_log.checkpoint(self.path, 'spending-warning', 'again')
        self.assertEqual(self.path.read_text(), before)


if __name__ == '__main__':
    unittest.main()
