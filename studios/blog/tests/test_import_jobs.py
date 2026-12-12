"""Slow imports and Google calls as background jobs (import_jobs.py, #516).

Each request is sent to the real page handler, which answers at once with a job; the job is
followed with GET tool-job until it ends, and its answer is compared with what the route
answers when it is called directly. Google is faked, as in the other Google tests; links are
read by a stand-in reader. No assistant, provider or network is used.
"""

import isolation  # noqa: F401  (first: keeps every test off this computer's own settings)
import json
import threading
import time
from unittest.mock import patch

import blog_library as library
import import_jobs
import management
import studio
import tool_jobs
from test_blog_runner import RunnerCase
import test_team_library as team
from test_team_library import SITE, encoded_file
from test_voice_links import Pages, page

PORT = 54321


class JobCase(RunnerCase):
    Docs = team.AddTests.Docs  # The Google Docs stand-in the library add tests use.

    def setUp(self):
        super().setUp()
        self.server, url = management.server(self.root, port=PORT, bind=False)
        self.addCleanup(self.server.server_close)
        self.token = url.split('#')[1]

    def call(self, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {'Host': '127.0.0.1:%d' % PORT, 'X-Blog-Studio-Token': self.token}
        if body is not None:
            headers.update({'Content-Type': 'application/json', 'Content-Length': str(len(body))})
        status, _, reply, _ = self.server.desk.answer(
            path, headers, 'POST' if body is not None else 'GET', body
        )
        return status, json.loads(reply)

    def follow(self, job, seconds=20):
        ends = time.monotonic() + seconds
        while job['status'] == 'working':
            self.assertLess(time.monotonic(), ends, 'the job never ended')
            time.sleep(0.02)
            status, job = self.call('/api/tool-job?job=' + job['id'])
            self.assertEqual(status, 200)
        return job

    def started(self, route, data):
        status, answer = self.call('/api/' + route, data)
        self.assertEqual(status, 200, answer)
        self.assertTrue(answer['background'])
        self.assertEqual(answer['job']['status'], 'working')
        self.assertEqual(answer['job']['route'], route)
        return answer['job']

    def patched(self, reader=None):
        """The same stand-ins AddTests.add uses, held while a job runs on its own thread."""
        import google_intake

        stack = [
            patch.object(library, 'fetch', reader or Pages({})),
            patch.object(google_intake.drive, 'Client', self.Docs),
            patch.object(library.time, 'sleep', lambda seconds: None),
        ]
        for one in stack:
            one.start()
            self.addCleanup(one.stop)


class LibraryAddJobTests(JobCase):
    def request(self, links):
        return {
            'files': [encoded_file('facts.md', b'The gateway retries twice.')],
            'links': '\n'.join(links) + '\n',
            'role': 'facts',
            'author': 'Avery Quinn',
            'kind': '',
        }

    def test_preview_and_add_return_a_job_and_the_same_answer(self):
        links = [SITE + name + '/' for name in ('one', 'two', 'three', 'four', 'five')]
        reader = Pages({link: page(link[-4:-1], 'Jordan Lee') for link in links})
        self.patched(reader)
        request = self.request(links)
        direct = management.dispatch(self.root, 'library-add-preview', request)  # Saves nothing.
        shown = self.follow(self.started('library-add-preview', request))
        self.assertEqual(shown['status'], 'ready')
        self.assertEqual(shown['result'], direct)
        # More links than one batch: one request, and the job fetches every batch itself.
        with patch.object(library, 'MAX_BATCH', 2):
            data = {**request, 'operation': 'a' * 32, 'expected': direct['expected']}
            added = self.follow(self.started('library-add', data))
        self.assertEqual(added['status'], 'ready', added)
        result = added['result']
        self.assertEqual((result['state'], result['remaining']), ('saved', 0))
        self.assertEqual(result['counts']['imported'], 6)
        self.assertEqual(len(reader.calls), 5, 'each link is fetched once')
        # Called directly again with the same operation, the route answers as the job did.
        again = management.dispatch(self.root, 'library-add', data)
        self.assertEqual(
            [(row['status'], row.get('id')) for row in again['items']],
            [(row['status'], row.get('id')) for row in result['items']],
        )

    def test_a_refusal_keeps_its_status_and_words(self):
        self.patched()
        request = {**self.request([SITE + 'one/']), 'operation': 'b' * 32, 'expected': 'stale'}
        try:
            management.dispatch(self.root, 'library-add', request)
        except ValueError as error:
            words = str(error)
        failed = self.follow(self.started('library-add', request))
        self.assertEqual(failed['status'], 'failed')
        self.assertEqual((failed['error'], failed['error_status']), (words, 400))
        self.assertEqual(failed['error_reply'], {'error': words})

    def test_the_job_is_read_while_another_command_holds_the_workspace(self):
        job = import_jobs.start(
            self.root, 'library-add-preview', {}, runner=lambda root, route, data: {'ok': 1}
        )['job']
        with studio.locked(self.root):
            status, found = self.call('/api/tool-job?job=' + job['id'])
        self.assertEqual(status, 200)
        self.assertIn(found['status'], ('working', 'ready'))
        self.assertNotIn('data', found)
        # An import is not a tool task to resume on a blog's page.
        self.assertEqual(tool_jobs.listing(self.root, None), [])


class GoogleJobTests(JobCase):
    """Each Google route the phone link gave ten minutes now answers at once with a job."""

    ROUTES = (
        'google-preview',
        'google-start',
        'desk-google-plan',
        'desk-google-compare',
        'desk-google-send',
        'editor-google-send',
        'desk-google-take',
    )

    def test_every_google_route_runs_as_a_job_with_the_routes_own_answer(self):
        seen = []

        def route(root, name, data):
            seen.append((name, data, threading.current_thread() is threading.main_thread()))
            if name == 'desk-google-take':
                raise management.CurationConflict('The desk changed. Check again.')
            return {'route': name, 'echo': data}

        with patch.object(management, 'dispatch', route):
            for name in self.ROUTES:
                job = self.follow(self.started(name, {'id': 'blog-1', 'n': len(seen)}))
                if name == 'desk-google-take':
                    self.assertEqual(job['status'], 'failed')
                    self.assertEqual(
                        (job['error'], job['error_status'], job['error_reply']['code']),
                        ('The desk changed. Check again.', 409, 'source-conflict'),
                    )
                    continue
                self.assertEqual(job['status'], 'ready', job)
                self.assertEqual(job['result'], {'route': name, 'echo': seen[-1][1]})
        self.assertEqual([name for name, _, _ in seen], list(self.ROUTES))
        self.assertFalse(any(main for _, _, main in seen), 'none ran on the request')

    def test_google_preview_through_the_real_route(self):
        import google_intake

        value = {'status': 'preview', 'preview': 'p' * 32, 'title': 'A Doc', 'content': 'Text.'}
        with patch.object(google_intake, 'preview', lambda root, data: dict(value, asked=data)):
            direct = management.dispatch(self.root, 'google-preview', {'url': 'u'})
            job = self.follow(self.started('google-preview', {'url': 'u'}))
        self.assertEqual(job['result'], direct)


class StopTests(JobCase):
    def test_a_read_that_saves_nothing_stops_at_once_and_its_answer_is_dropped(self):
        release = threading.Event()

        def slow(root, route, data):
            release.wait(10)
            return {'late': True}

        job = import_jobs.start(self.root, 'desk-google-compare', {'id': 'x'}, runner=slow)['job']
        self.assertTrue(job['stoppable'])
        status, stopped = self.call('/api/import-stop', {'job': job['id']})
        self.assertEqual((status, stopped['status']), (200, 'cancelled'))
        self.assertEqual(stopped['error'], import_jobs.STOPPED)
        release.set()
        for _ in range(200):
            if not import_jobs.running(job['id']):
                break
            time.sleep(0.01)
        found = import_jobs.view(self.root, job['id'])
        self.assertEqual((found['status'], found['result']), ('cancelled', None))

    def test_a_send_cannot_be_stopped_part_way(self):
        release = threading.Event()
        job = import_jobs.start(
            self.root, 'desk-google-send', {}, runner=lambda *a: release.wait(10) and {'sent': 1}
        )['job']
        self.assertFalse(job['stoppable'])
        status, answer = self.call('/api/import-stop', {'job': job['id']})
        self.assertEqual(status, 400)
        self.assertIn('cannot be stopped part way', answer['error'])
        release.set()
        self.assertEqual(self.follow(job)['result'], {'sent': 1})

    def test_adding_links_stops_after_the_batch_under_way_and_keeps_what_it_added(self):
        calls, gate = [], threading.Event()

        def add(root, route, data):
            calls.append(dict(data))
            if len(calls) == 2:
                gate.wait(10)  # The second batch is being fetched when Stop comes.
            left = max(0, 3 - len(calls))
            return {'items': [{}, {}, {}], 'remaining': left, 'state': 'importing'}

        job = import_jobs.start(
            self.root, 'library-add', {'operation': 'c' * 32, 'retry': True}, runner=add
        )['job']
        for _ in range(500):
            if len(calls) == 2:
                break
            time.sleep(0.01)
        stopping = import_jobs.stop(self.root, job['id'])
        self.assertEqual((stopping['status'], stopping['stopping']), ('working', True))
        gate.set()
        done = self.follow(job)
        self.assertEqual(done['status'], 'ready')
        self.assertTrue(done['result']['stopped'])
        self.assertEqual(done['result']['remaining'], 1)
        self.assertEqual(len(calls), 2, 'no batch is fetched after Stop')
        self.assertTrue(calls[0]['retry'])
        self.assertNotIn('retry', calls[1], 'only the first call retries failed links')

    def test_an_interrupted_job_is_said_to_be_so_and_a_running_one_is_left(self):
        release = threading.Event()
        running = import_jobs.start(
            self.root, 'google-preview', {}, runner=lambda *a: release.wait(10) and {'x': 1}
        )['job']
        orphan = {**running, 'id': 'd' * 32, 'route': 'google-preview', 'status': 'working'}
        tool_jobs.write(self.root, {**orphan, 'metadata': {'article': None}})
        tool_jobs.recover(self.root)
        interrupted = import_jobs.view(self.root, 'd' * 32)
        self.assertEqual(interrupted['status'], 'failed')
        self.assertEqual(interrupted['error'], import_jobs.INTERRUPTED)
        self.assertNotIn('inputs are kept', interrupted['error'], 'nothing of an import is kept')
        self.assertEqual(import_jobs.view(self.root, running['id'])['status'], 'working')
        release.set()
        self.assertEqual(self.follow(running)['status'], 'ready')

    def test_a_stopped_preview_drops_what_it_staged_and_the_next_import_says_why_it_waits(self):
        import google_drive as drive

        release, staged = threading.Event(), {}

        def preview(root, route, data):
            token = 'a' * 32
            folder = drive.staging_root(root, create=True) / ('desk-' + token)
            folder.mkdir()
            (folder / 'preview.json').write_text('{}')
            staged['folder'] = folder
            release.wait(10)
            return {'status': 'preview', 'preview': token}

        job = import_jobs.start(self.root, 'google-preview', {}, runner=preview)['job']
        for _ in range(500):
            if staged:
                break
            time.sleep(0.01)
        self.assertEqual(import_jobs.stop(self.root, job['id'])['status'], 'cancelled')
        after = import_jobs.start(self.root, 'library-add-preview', {}, runner=lambda *a: {'ok': 1})
        for _ in range(500):
            said = import_jobs.view(self.root, after['job']['id'])['progress']
            if said.startswith('Waiting'):
                break
            time.sleep(0.01)
        self.assertEqual(said, 'Waiting for a stopped read to end by itself (it changes nothing)…')
        release.set()
        self.assertEqual(self.follow(after['job'])['result'], {'ok': 1})
        self.assertFalse(staged['folder'].exists(), 'the stopped preview is not left staged')
        self.assertEqual(import_jobs.view(self.root, job['id'])['status'], 'cancelled')


class LockTests(JobCase):
    def test_a_page_save_while_an_import_holds_the_workspace_gets_the_busy_reply(self):
        import desk

        made = management.dispatch(
            self.root,
            'desk-create',
            {
                'operation': 'b' * 32,
                'title': 'Synthetic',
                'manuscript': '# T\n\n## One\n\nWords.\n',
            },
        )
        held, release = threading.Event(), threading.Event()

        def send(root, route, data):  # A Google send holds the lock for its whole call.
            with studio.locked(root):
                held.set()
                release.wait(10)
            return {'status': 'verified-pending'}

        job = import_jobs.start(self.root, 'desk-google-send', {'id': made['id']}, runner=send)
        self.assertTrue(held.wait(5))
        shown = desk.read(self.root, made['id'])
        with patch.dict('os.environ', {'BLOG_STUDIO_LOCK_WAIT': '0.2'}):
            status, reply = self.call(
                '/api/desk-save',
                {
                    'id': made['id'],
                    'seen': shown['revision'],
                    'part': shown['sections'][0]['id'],
                    'text': 'Typed meanwhile.',
                    'session': 'a' * 16,
                },
            )
        release.set()
        self.assertEqual((status, reply.get('code')), (503, 'busy'), reply)
        self.assertNotIn('.studio.lock', reply['error'])
        self.assertEqual(self.follow(job['job'])['status'], 'ready')


class UnserializedTests(JobCase):
    """Which page requests wait for one another (GitHub issue #566): reads that write nothing,
    or only under the workspace lock, never wait behind a slow request; changes still do."""

    def desk_blog(self):
        import desk

        made = management.dispatch(
            self.root,
            'desk-create',
            {
                'operation': 'c' * 32,
                'title': 'Synthetic',
                'manuscript': '# T\n\n## One\n\nWords.\n',
            },
        )
        return made['id'], desk.read(self.root, made['id'])

    def save(self, ident, shown, text):
        return self.call(
            '/api/desk-save',
            {
                'id': ident,
                'seen': shown['revision'],
                'part': shown['sections'][0]['id'],
                'text': text,
                'session': 'a' * 16,
            },
        )

    def test_a_slow_check_of_this_computer_holds_up_no_poll_and_no_save(self):
        import computer

        ident, shown = self.desk_blog()
        job = self.follow(
            import_jobs.start(self.root, 'google-preview', {}, runner=lambda *a: {'x': 1})['job']
        )
        entered, release, slow = threading.Event(), threading.Event(), {}

        def report(**_):  # Stands in for the commands and connections of the real check.
            entered.set()
            release.wait(30)
            return {'checks': []}

        with (
            patch.object(computer, 'report', report),
            patch.object(management, 'API_WAIT', 0.3),
        ):
            thread = threading.Thread(
                target=lambda: slow.update(reply=self.call('/api/computer')), daemon=True
            )
            thread.start()
            self.addCleanup(release.set)
            self.assertTrue(entered.wait(10))
            status, polled = self.call('/api/tool-job?job=' + job['id'])
            self.assertEqual((status, polled.get('status')), (200, 'ready'), polled)
            for path in ('/api/runs', '/api/desk?id=' + ident, '/api/activity', '/api/board'):
                with self.subTest(path=path):
                    self.assertEqual(self.call(path)[0], 200)
            status, saved = self.save(ident, shown, 'Typed during the check.')
            self.assertEqual(status, 200, saved)
            self.assertFalse(slow, 'the check is still running')
            release.set()
            thread.join(15)
        self.assertEqual(slow['reply'][0], 200)
        self.assertEqual(slow['reply'][1]['checks'][-1]['key'], 'brand')

    def test_two_changes_never_run_together_and_polls_answer_during_one(self):
        import desk

        ident, shown = self.desk_blog()
        job = self.follow(
            import_jobs.start(self.root, 'google-preview', {}, runner=lambda *a: {'x': 1})['job']
        )
        entered, release = threading.Event(), threading.Event()
        running, most, first = [], [], {}
        real = management.dispatch

        def slow(root, route, data):
            running.append(route)
            most.append(len(running))
            try:
                if data.get('text') == 'First.':
                    entered.set()
                    release.wait(30)
                return real(root, route, data)
            finally:
                running.remove(route)

        with (
            patch.object(management, 'dispatch', slow),
            patch.object(management, 'API_WAIT', 0.3),
        ):
            thread = threading.Thread(
                target=lambda: first.update(reply=self.save(ident, shown, 'First.')), daemon=True
            )
            thread.start()
            self.addCleanup(release.set)
            self.assertTrue(entered.wait(10))
            status, reply = self.save(ident, shown, 'Second.')
            self.assertEqual((status, reply.get('code')), (503, 'busy'), reply)
            status, reply = self.call('/api/run-settings', {})
            self.assertEqual((status, reply.get('code')), (503, 'busy'), reply)
            # A view that is not known to write nothing still waits its turn.
            self.assertEqual(self.call('/api/board')[0], 503)
            for path in ('/api/tool-job?job=' + job['id'], '/api/runs', '/api/activity'):
                with self.subTest(path=path):
                    self.assertEqual(self.call(path)[0], 200)
            release.set()
            thread.join(15)
        self.assertEqual(first['reply'][0], 200, first)
        self.assertEqual(max(most), 1)  # No change began while another was under way.
        self.assertEqual(desk.read(self.root, ident)['sections'][0]['text'].strip(), 'First.')


class ListTests(JobCase):
    def test_the_blog_list_reads_each_desk_blog_s_record_once(self):
        made = [
            management.dispatch(
                self.root,
                'desk-create',
                {
                    'operation': letter * 32,
                    'title': 'Synthetic ' + letter,
                    'manuscript': '# T\n\n## One\n\nWords.\n',
                },
            )['id']
            for letter in 'de'
        ]
        real, read = studio.read_json, []

        def counted(path, *rest, **named):
            if path.name == 'session.json':
                read.append(path.parent.name)
            return real(path, *rest, **named)

        with patch.object(studio, 'read_json', counted):
            status, listed = self.call('/api/runs')
        self.assertEqual(status, 200, listed)
        self.assertEqual(sorted(row['id'] for row in listed['items']), sorted(made))
        self.assertEqual(sorted(read), sorted(made), 'one read of session.json for each blog')


class KeepTests(JobCase):
    def test_a_poll_prunes_at_first_and_then_once_a_minute(self):
        release = threading.Event()
        working = import_jobs.start(
            self.root, 'google-preview', {}, runner=lambda *a: release.wait(10) and {'x': 1}
        )['job']
        self.addCleanup(release.set)
        import_jobs._PRUNED.pop(str(self.root), None)  # As in a process that has not polled.
        clock, real, pruned = [1000.0], import_jobs.prune, []

        def counted(root, everything=False):
            pruned.append(root)
            return real(root, everything)

        with (
            patch.object(import_jobs, 'prune', counted),
            patch.object(import_jobs.time, 'time', lambda: clock[0]),
        ):
            self.assertEqual(import_jobs.view(self.root, working['id'])['status'], 'working')
            self.assertEqual(pruned, [self.root], 'the first poll prunes')
            for _ in range(50):  # A page polling every second or so.
                clock[0] += 1
                import_jobs.view(self.root, working['id'])
            self.assertEqual(len(pruned), 1)
            clock[0] += import_jobs.PRUNE_EVERY
            import_jobs.view(self.root, working['id'])
            self.assertEqual(len(pruned), 2, 'and again a minute later')
            other = self.base / 'other-workspace'
            studio.initialize(other)
            import_jobs.view(other, 'f' * 32)
            self.assertEqual(pruned[-1], other, 'each workspace is pruned on its own first poll')
        release.set()
        self.follow(working)

    def test_finished_jobs_are_deleted_a_while_after_they_end_and_working_ones_never(self):
        release = threading.Event()
        done = self.follow(
            import_jobs.start(self.root, 'google-preview', {}, runner=lambda *a: {'text': 'Doc'})[
                'job'
            ]
        )
        working = import_jobs.start(
            self.root, 'google-preview', {}, runner=lambda *a: release.wait(10) and {'x': 1}
        )['job']
        folder = self.root / '.blog-runs' / 'tools'
        self.assertTrue((folder / (done['id'] + '.json')).exists(), 'kept for the page to read')
        later = time.time() + import_jobs.KEEP + 1
        with patch.object(import_jobs.time, 'time', lambda: later):
            self.assertIsNotNone(import_jobs.view(self.root, working['id']))
        self.assertFalse((folder / (done['id'] + '.json')).exists(), 'its answer is not kept')
        self.assertTrue((folder / (working['id'] + '.json')).exists())
        release.set()
        self.follow(working)
        later = time.time() + import_jobs.KEEP + 1
        with patch.object(import_jobs.time, 'time', lambda: later):
            tool_jobs.recover(self.root)  # Recovery lets old finished imports go too.
        self.assertEqual([p for p in folder.glob('*.json')], [])

    def test_a_job_is_followed_in_its_own_workspace_after_the_page_switches(self):
        release = threading.Event()
        job = import_jobs.start(
            self.root, 'google-preview', {}, runner=lambda *a: release.wait(10) and {'x': 1}
        )['job']
        other = self.base / 'other-workspace'
        studio.initialize(other)
        self.assertEqual(import_jobs.view(other, job['id'])['status'], 'working')
        release.set()
        for _ in range(500):
            if import_jobs.view(other, job['id'])['status'] != 'working':
                break
            time.sleep(0.01)
        self.assertEqual(import_jobs.view(other, job['id'])['result'], {'x': 1})
