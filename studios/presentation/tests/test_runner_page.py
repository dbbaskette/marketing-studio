"""The runner's server: every address the page may ask, each thing it refuses, and the engine
behind it.

Most classes ask the page without a socket, so they run where a port cannot be opened.
WireTests talks to a real server on a local port and is skipped where that is not allowed.
Nothing starts an agent, looks at the real computer or touches the network: the engine runs
over the stand-ins and scripted workers of runner_support. The team tests that drive the
page (a deck someone else drives, taking and handing over, publishing, deleting, bringing a
deck in and notifications while a page is open) are in TeamPageTests, deferred to here from
test_runner_team.py.
"""
import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
import urllib.error
from dataclasses import replace
import urllib.request
from email.message import Message
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

import helpers
from runner_support import FORM, StudioCase, TeamCase, asks

import computer
import home
import server
from runner import agents, decks, desk, engine as engines, page, settings
from runner.steps import deliver, finishing
from workspace import WorkspaceError

VERSION = (helpers.SKILL / 'VERSION').read_text().strip()
GETS = ('/api/research-note', '/api/updates', '/api/slide-text-draft', '/api/intake-draft', '/api/capabilities', '/api/setup', '/api/agents', '/api/models', '/api/decks',
        '/api/run', '/api/activity', '/api/slide', '/api/download', '/api/status', '/api/published',
        '/api/delete', '/api/file', '/api/computer', '/api/known-decks',
        '/api/desk-outline-price', '/api/desk-versions', '/api/desk-migration-preview',
        '/api/desk-ready-context')
DESK_POSTS = ('/api/desk-note', '/api/desk-deck-note', '/api/desk-stop', '/api/desk-deliver',
              '/api/desk-draw-here', '/api/desk-upgrade', '/api/desk-redesign-start',
              '/api/desk-outline', '/api/desk-reread', '/api/desk-look',
              '/api/desk-look-again', '/api/desk-words', '/api/desk-notes',
              '/api/desk-selection', '/api/desk-redraw-words', '/api/desk-discard',
              '/api/desk-restore', '/api/desk-research-again', '/api/desk-leave-out',
              '/api/desk-finish', '/api/desk-apply', '/api/desk-skip', '/api/desk-source',
              '/api/desk-open', '/api/desk-migrate', '/api/desk-ready',
              '/api/desk-library', '/api/desk-library-update', '/api/desk-library-keep')
# The shared Document Library's browsing routes: each reads, and selects nothing.
LIBRARY_POSTS = ('/api/library', '/api/library-document', '/api/library-filters',
                 '/api/library-matching')
POSTS = ('/api/research-note', '/api/slide-text-draft', '/api/intake-draft', '/api/research-sources', '/api/setup/check', '/api/setup', '/api/decks', '/api/run', '/api/decide',
         '/api/answer', '/api/share', '/api/fetch', '/api/drive', '/api/publish',
         '/api/delete', '/api/bring', '/api/companions', '/api/upgrade', '/api/restart',
         '/api/versions', '/api/computer', '/api/brand', '/api/brand/install',
         '/api/shared', '/api/deliver', '/api/build-feedback', '/api/progress-seen',
         '/api/research-site', '/api/desk-outline-price', '/api/deck-copy', *DESK_POSTS,
         '/api/saved-check', '/api/saved-finish',
         *LIBRARY_POSTS, '/api/document-intake')
BOTH = ('/api/research-note', '/api/slide-text-draft', '/api/intake-draft', '/api/setup', '/api/decks', '/api/run', '/api/delete', '/api/computer',
        '/api/desk-outline-price')
LISTED = [{'name': 'gpt-6-sol', 'label': 'GPT-6-Sol (gpt-6-sol)', 'family': None,
           'about': 'Previous generation workhorse model.', 'default_level': 'medium',
           'levels': ['low', 'medium', 'high', 'xhigh']}]
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
NOTES = b'# Notes\n\nCapacity holds with two.\n'


def never(*args, **kwargs):
    raise AssertionError('A test must never look at the real computer.')


def encoded(data: bytes) -> str:
    return base64.b64encode(data).decode('ascii')


class Asking:
    """Asking a RunnerPage as the server would, with no socket."""

    PORT = 8765

    def ready_page(self):
        for patcher in (mock.patch.object(computer, 'run', never),
                        mock.patch.object(computer, 'reach', never)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.page = page.RunnerPage(self.PORT, self.engine)
        self.origin = f'http://127.0.0.1:{self.PORT}'

    def headers(self, token=True, host=None, origin=None, kind=None) -> Message:
        made = Message()
        made['Host'] = host or f'127.0.0.1:{self.PORT}'
        if token:
            made[server.TOKEN_HEADER] = self.page.token if token is True else token
        for name, value in (('Origin', origin), ('Content-Type', kind)):
            if value:
                made[name] = value
        return made

    def raw(self, method: str, target: str, body: bytes | None = None, **options):
        """One request: (status, kind, bytes, headers) or the refusal as JSON."""
        try:
            reply = self.page.answer(target, self.headers(**options), method, body)
        except server.Refusal as refusal:
            return (int(refusal.status), server.JSON,
                    json.dumps({'error': str(refusal)}).encode(), {'Allow': refusal.allow})
        except WorkspaceError as refusal:
            return 409, server.JSON, json.dumps({'error': str(refusal)}).encode(), {}
        status, kind, data, *extra = reply
        return int(status), kind, data, (extra[0] if extra else {})

    def answer(self, method: str, target: str, body: bytes | None = None, **options):
        status, kind, data, extra = self.raw(method, target, body, **options)
        self.assertEqual(kind, server.JSON)
        self.assertNotIn(b'<', data)
        return status, json.loads(data) if data else None, extra.get('Allow')

    def get(self, endpoint: str, expect: int = 200, **params):
        target = f'/api/{endpoint}' + (f'?{urlencode(params)}' if params else '')
        status, reply, _ = self.answer('GET', target)
        self.assertEqual(status, expect, reply)
        return reply

    def post(self, endpoint: str, sent, expect: int = 200, **options):
        """POST as the page does, unless `options` say otherwise."""
        options.setdefault('origin', self.origin)
        options.setdefault('kind', 'application/json')
        body = sent if isinstance(sent, (bytes, type(None))) else json.dumps(sent).encode()
        status, reply, _ = self.answer('POST', f'/api/{endpoint}', body, **options)
        self.assertEqual(status, expect, reply)
        return reply

    def started(self, uploads=None, **changes) -> str:
        sent = {'form': {**FORM, 'flow': 'desk', **changes}}
        if uploads:
            sent['uploads'] = {name: encoded(data) for name, data in uploads.items()}
        return self.post('decks', sent)['path']

    def saved_started(self, uploads=None, **changes) -> str:
        """A saved fixture enters the page through its actual run reader."""
        return str(self.saved_start(uploads=uploads, **changes))

    def run_of(self, path: str) -> dict:
        return self.get('run', path=path)

    def decided(self, path: str, gate: str | None = None, decision: str = 'approve',
                expect: int = 200, **more) -> dict:
        gate = gate or self.run_of(path)['gate']['name']
        return self.post('decide', {'path': path, 'gate': gate, 'decision': decision, **more},
                         expect)

    def on_disk(self) -> dict:
        return {path.relative_to(self.base).as_posix(): path.read_bytes()
                for path in sorted(self.base.rglob('*'))
                if path.is_file() and '.git' not in path.parts}


class PageCase(Asking, StudioCase):
    """The runner's page over a workspace on this computer."""

    def setUp(self):
        super().setUp()
        self.ready_page()


class IntakeDraftTests(PageCase):
    def test_private_intake_roundtrip_and_stale_tab_start_no_work(self):
        workers = len(self.workers.jobs)
        self.assertEqual(self.get('intake-draft'), {'revision': 0, 'draft': None})
        saved = self.post('intake-draft', {'action': 'save', 'expected': 0,
            'patch': {'title': 'Synthetic private intake', 'step': 1,
                      'library': [{'id': 'document', 'revision': 3}]}})
        self.assertEqual(self.get('intake-draft'), saved)
        self.post('intake-draft', {'action': 'save', 'expected': 0,
            'patch': {'title': 'Stale tab'}}, expect=409)
        self.assertEqual(self.get('intake-draft'), saved)
        cleared = self.post('intake-draft', {'action': 'discard', 'expected': saved['revision']})
        self.assertIsNone(cleared['draft'])
        self.assertEqual(len(self.workers.jobs), workers)


class PrivateSlideTextDraftTests(PageCase):
    def test_private_corrections_are_revision_checked_and_never_advance_a_gate(self):
        root=self.started();before=self.engine._load(Path(root));jobs=len(self.workers.jobs)
        held=self.get('slide-text-draft',path=root)
        sent={'path':root,'action':'save','expected':held['revision'],
            'patch':{'basis':'outline-version','edits':[{'id':'slide-1','title':'Private correction'}],'note':'Saved feedback','selected':0}}
        saved=self.post('slide-text-draft',sent)
        self.assertNotIn('draft',saved)
        self.assertEqual(self.get('slide-text-draft',path=root)['draft']['note'],'Saved feedback')
        self.post('slide-text-draft',sent,expect=409)
        self.assertEqual(self.engine._load(Path(root)),before)
        self.assertEqual(len(self.workers.jobs),jobs)


class CapabilityTests(PageCase):
    def test_the_runner_says_it_is_here(self):
        self.assertEqual(self.get('capabilities'),
                         {'runner': True, 'version': VERSION, 'install': None})

    def test_every_address_is_listed_once_with_its_methods(self):
        self.assertEqual(set(self.page.reads), set(GETS))
        self.assertEqual(set(self.page.writes), set(POSTS))
        for target in GETS:
            self.assertEqual(self.page.allowed(target),
                             'GET, POST' if target in BOTH else 'GET', target)
        for target in POSTS:
            self.assertEqual(self.page.allowed(target),
                             'GET, POST' if target in BOTH else 'POST', target)


class RuleTests(PageCase):
    """The server's rules, on every address the runner adds."""

    def setUp(self):
        super().setUp()
        self.path = self.started()
        self.bodies = {target: {} for target in POSTS}
        self.bodies.update({
            '/api/research-note':{'path': self.path,'id':'section','action':'read'},
            '/api/setup/check': {'path': str(self.base / 'elsewhere')},
            '/api/setup': {'limits': {'parallel': 4}},
            '/api/decks': {'form': {**FORM, 'title': 'Health checks'}},
            '/api/run': {'path': self.path, 'action': 'stop'},
            '/api/decide': {'path': self.path, 'gate': 'gate:outline', 'decision': 'approve'},
            '/api/answer': {'path': self.path, 'id': 'x', 'answer': 'Yes.'},
            '/api/drive': {'path': self.path, 'action': 'take'},
            '/api/publish': {'path': self.path},
            '/api/deliver': {'path': self.path},
            '/api/delete': {'path': self.path, 'title': 'Rolling restarts'},
            '/api/bring': {'path': self.path},
            '/api/upgrade': {'version': '99.0.0'},
            '/api/versions': {'dismiss': 'presentation-studio 99.0.0'},
            '/api/brand': {'repository': str(self.base / 'brand.git')},
            '/api/brand/install': {'commit': 'abcdef012345'},
            '/api/shared': {'seen': True}})
        self.reads = {target: target for target in GETS}
        self.reads.update({
            '/api/models': '/api/models?agent=claude',
            '/api/run': '/api/run?' + urlencode({'path': self.path}),
            '/api/slide': '/api/slide?' + urlencode({'path': self.path, 'kind': 'build',
                                                     'number': 1}),
            '/api/download': '/api/download?' + urlencode({'path': self.path}),
            '/api/delete': '/api/delete?' + urlencode({'path': self.path}),
            '/api/file': '/api/file?' + urlencode({'path': self.path, 'name': 'intake.md'})})
        self.before = self.on_disk()

    def refused(self, method: str, target: str, expect: int, **options) -> dict:
        if method == 'POST':
            body = json.dumps(self.bodies[target]).encode()
            options.setdefault('origin', self.origin)
            options.setdefault('kind', 'application/json')
        else:
            body, target = None, self.reads[target]
        status, reply, _ = self.answer(method, target, body, **options)
        self.assertEqual(status, expect, (target, reply))
        self.assertEqual(self.on_disk(), self.before, target)
        return reply

    def test_every_call_needs_the_key(self):
        for method, targets in (('GET', GETS), ('POST', POSTS)):
            for target in targets:
                with self.subTest(target=target, method=method):
                    for token in (False, 'not-the-key'):
                        said = self.refused(method, target, 403, token=token)
                        self.assertIn('needs the key', said['error'])

    def test_it_answers_only_at_its_own_local_address(self):
        for method, targets in (('GET', GETS), ('POST', POSTS)):
            for target in targets:
                with self.subTest(target=target, method=method):
                    said = self.refused(method, target, 403, host='example.com')
                    self.assertIn('only at its own local address', said['error'])

    def test_a_change_is_taken_only_from_the_page_itself(self):
        for target in POSTS:
            with self.subTest(target):
                for origin in ('', 'http://example.com', 'http://127.0.0.1:9999'):
                    said = self.refused('POST', target, 403, origin=origin)
                    self.assertIn('only from the page itself', said['error'])

    def test_a_change_is_taken_only_as_one_json_object_in_the_body(self):
        for target in POSTS:
            with self.subTest(target):
                self.refused('POST', target, 415, kind='application/x-www-form-urlencoded')
                status, said, _ = self.answer('POST', target, b'["a", "list"]',
                                              origin=self.origin, kind='application/json')
                self.assertEqual((status, said['error']),
                                 (400, 'Send the change as one JSON object.'))
                status, _, _ = self.answer('POST', target, None, origin=self.origin,
                                           kind='application/json')
                self.assertEqual(status, 413)
                status, _, _ = self.answer('POST', f'{target}?path=x', b'{}',
                                           origin=self.origin, kind='application/json')
                self.assertEqual(status, 400)
        self.assertEqual(self.on_disk(), self.before)

    def test_each_address_answers_only_its_own_methods(self):
        for target in set(GETS) - set(BOTH):
            status, _, allow = self.answer('POST', target, b'{}', origin=self.origin,
                                           kind='application/json')
            self.assertEqual((status, allow), (405, 'GET'), target)
        for target in set(POSTS) - set(BOTH):
            status, _, allow = self.answer('GET', target)
            self.assertEqual((status, allow), (405, 'POST'), target)
        for method in ('PUT', 'PATCH', 'DELETE'):
            status, _, allow = self.answer(method, '/api/run')
            self.assertEqual((status, allow), (405, 'GET, POST'))
        self.assertEqual(self.answer('GET', '/api/nothing')[0], 404)
        self.assertEqual(self.on_disk(), self.before)

    def test_only_a_decks_form_may_be_large_and_only_with_the_key(self):
        with_key, without = self.headers(), self.headers(token=False)
        self.assertEqual(self.page.body_limit('/api/decks', with_key), page.DECKS_LIMIT)
        self.assertEqual(page.DECKS_LIMIT, 120_000_000)
        self.assertEqual(self.page.body_limit('/api/decks', without), server.BODY_LIMIT)
        self.assertEqual(self.page.body_limit('/api/decks?x=1', with_key), page.DECKS_LIMIT)
        self.assertEqual(self.page.body_limit('/api/research-sources', with_key), 12_000_000)
        self.assertEqual(self.page.body_limit('/api/research-sources', without), server.BODY_LIMIT)
        self.assertEqual(self.page.body_limit('/api/intake-draft', with_key), 32_000_000)
        self.assertEqual(self.page.body_limit('/api/intake-draft', without), server.BODY_LIMIT)
        self.assertEqual(self.page.body_limit('/api/decide', with_key), 512_000)
        self.assertEqual(self.page.body_limit('/api/decide', without), server.BODY_LIMIT)
        # A spreadsheet read for a deck from a document is as large as a source's file.
        self.assertEqual(self.page.body_limit('/api/document-intake', with_key), 12_000_000)
        self.assertEqual(self.page.body_limit('/api/document-intake', without), server.BODY_LIMIT)
        for target in set(POSTS) - {'/api/slide-text-draft', '/api/decide', '/api/intake-draft', '/api/decks', '/api/desk-source', '/api/research-sources', '/api/document-intake'}:
            self.assertEqual(self.page.body_limit(target, with_key), server.BODY_LIMIT, target)

    def test_a_source_added_on_the_desk_may_be_large_only_with_the_key(self):
        with_key, without = self.headers(), self.headers(token=False)
        self.assertEqual(self.page.body_limit('/api/desk-source', with_key), page.SOURCE_LIMIT)
        self.assertGreater(page.SOURCE_LIMIT, 8_000_000 * 4 // 3)
        self.assertEqual(self.page.body_limit('/api/desk-source', without), server.BODY_LIMIT)


class AgentTests(PageCase):
    def test_each_agent_says_whether_it_can_be_used_now(self):
        away = agents.Readiness('codex', True, None, False, '0.162', 'Codex is signed in but '
                                'cannot be used from this network. Try another network.')
        with mock.patch.object(self.engine.adapters['codex'], 'ready',
                               return_value=away) as looked:
            first = self.get('agents')
            self.assertEqual(self.get('agents'), first, 'a look is reused for a while')
            looked.assert_called_once_with()
        self.assertEqual(first['agents'][1], {
            'agent': 'codex', 'installed': True, 'signed_in': None, 'reachable': False,
            'version': '0.162', 'problem': away.problem})
        self.assertEqual(first['agents'][0]['agent'], 'claude')
        self.assertEqual(self.workers.jobs, [], 'looking starts no agent')

    def test_each_agents_models_are_listed_when_asked_and_kept(self):
        with mock.patch.object(self.engine.adapters['codex'], 'models', create=True,
                               return_value=agents.offered(LISTED)) as listed:
            first = self.get('models', agent='codex')
            self.assertEqual(self.get('models', agent='codex'), first, 'a list is kept')
            listed.assert_called_once_with()
        self.assertEqual((first['agent'], first['models'], first['problem']),
                         ('codex', LISTED, None))

    def test_models_are_asked_for_one_agent_this_runner_has(self):
        self.assertEqual(self.get('models', 400, agent='another')['error'],
                         'This runner has no agent called another.')
        self.assertEqual(self.get('models', 400)['error'], 'Give one agent.')


class StartTests(PageCase):
    def test_the_form_starts_a_desk_deck(self):
        made = self.post('decks', {'form': {**FORM, 'flow': 'desk'}})
        root = self.space.deck('rolling-restarts')
        self.assertEqual(made, {'path': str(root), 'id': 'rolling-restarts'})
        self.assertEqual(decks.read_run(root)['flow'], 'desk')
        self.assertNotIn('review_policy', decks.read_run(root))

    def test_an_upload_is_sent_in_base64_and_taken_in(self):
        path = self.started(uploads={'notes.md': NOTES}, route='document',
                            source={'kind': 'upload', 'name': 'notes.md'})
        from runner import documents
        entry = documents.listed(Path(path))[0]
        self.assertEqual(entry['name'], 'notes.md')
        self.assertEqual((Path(path) / entry['file']).read_bytes(), NOTES)
        self.assertNotIn(encoded(NOTES), (Path(path) / 'run.json').read_text())

    def test_a_form_that_makes_no_sense_starts_nothing(self):
        for sent, said in (
                ({'form': {**FORM, 'title': ''}}, 'Give the deck a title.'),
                ({'form': {**FORM, 'route': 'nowhere'}}, 'Choose how to start'),
                ({'form': {**FORM, 'brand': 'another'}}, 'That brand is not one'),
                ({'form': {**FORM, 'output': 'keynote'}}, 'Choose an output'),
                ({'form': 'scratch'}, 'Send the form as one JSON object.'),
                ({}, 'Send the form as one JSON object.'),
                ({'form': FORM, 'uploads': ['notes.md']}, 'Send the uploads by their names.'),
                ({'form': FORM, 'uploads': {'notes.md': 'not base64!'}},
                 '"notes.md" did not arrive whole'),
                ({'form': FORM, 'uploads': {'notes.md': ''}}, '"notes.md" arrived empty')):
            with self.subTest(sent=sent):
                self.assertIn(said, self.post('decks', sent, 400)['error'])
        said = self.post('decks', {'form': {**FORM, 'flow': 'desk', 'route': 'document',
                                            'source': {'kind': 'upload',
                                                       'name': 'notes.md'}}}, 409)
        self.assertIn('"notes.md" was not sent with the form', said['error'])
        self.assertEqual((self.engine.every(), self.workers.jobs), ([], []))

    def test_a_deck_is_not_started_on_an_agent_that_cannot_be_used(self):
        away = agents.Readiness('claude', False, problem='Claude Code is not installed. '
                                'Install it and sign in, then try again.')
        with mock.patch.object(self.engine.adapters['claude'], 'ready', return_value=away):
            said = self.post('decks', {'form': {**FORM, 'flow': 'desk'}}, 409)
        self.assertEqual(said['error'], away.problem)
        self.assertEqual(self.engine.every(), [])


class RunTests(PageCase):

    def test_a_slides_picture_is_only_what_the_engine_gives(self):
        path = self.started()
        status, kind, data, _ = self.raw('GET', '/api/slide?' + urlencode(
            {'path': path, 'kind': 'look', 'name': 'sample'}))
        self.assertEqual((status, kind), (200, 'image/png'), data[:200])
        self.assertTrue(data.startswith(b'\x89PNG'))
        for query in ({'kind': 'build', 'number': '2'},
                      {'kind': 'build', 'name': 'contact-sheet'}):
            status, kind, data, _ = self.raw('GET', '/api/slide?' + urlencode(
                {'path': path, **query}))
            self.assertEqual((status, kind, data[:4]), (200, 'image/png', b'\x89PNG'))
        for query, expect, said in (
                ({'kind': 'build', 'number': '99'}, 404, engines.NO_PICTURE),
                ({'kind': 'build', 'number': '-1'}, 400, 'Give number as a whole number.'),
                ({'kind': 'build', 'number': '1', 'name': 'x'}, 400, 'and not both'),
                ({'kind': 'build'}, 400, 'and not both'),
                ({'kind': 'secret', 'number': '1'}, 400, 'A picture is of the build'),
                ({'kind': 'look', 'name': '../../secret'}, 404, engines.NO_PICTURE),
                ({'kind': 'look', 'number': '1'}, 404, engines.NO_PICTURE)):
            with self.subTest(query=query):
                status, reply, _ = self.answer('GET', '/api/slide?' + urlencode(
                    {'path': path, **query}))
                self.assertEqual(status, expect, reply)
                self.assertIn(said, reply['error'])
        for elsewhere in (str(self.base), '/', str(Path(path) / 'work')):
            status, reply, _ = self.answer('GET', '/api/slide?' + urlencode(
                {'path': elsewhere, 'kind': 'build', 'number': '1'}))
            self.assertEqual((status, reply['error']), (404, page.NO_DECK))

    def test_powerpoint_by_choice_can_be_sent_to_google(self):
        path = self.started(output='pptx')
        self.deliver_desk(Path(path))
        self.assertTrue(self.run_of(path)['deliver']['to_google'])
        shown = self.post('deliver', {'path': path})
        self.assertEqual(shown['deliver']['revision'], 2)
        self.assertTrue(shown['deliver']['url'])
        self.assertEqual(self.engine._load(Path(path))['form']['output'], 'pptx')

    def test_a_deck_made_as_powerpoint_without_google_is_delivered_to_it_later(self):
        path = self.started()
        self.slides.run.drive = False
        self.deliver_desk(Path(path))
        first = self.run_of(path)['deliver']
        self.assertEqual((first['output'], first['notice'], first['to_google']),
                         ('pptx', deliver.NOT_CONNECTED, True))
        before, commits = self.on_disk(), len(self.log())
        said = self.post('deliver', {'path': path}, 409)['error']
        self.assertEqual(said, engines.STILL_NOT_CONNECTED)
        self.assertEqual((self.on_disk(), len(self.log())), (before, commits))
        self.slides.run.drive = True
        shown = self.post('deliver', {'path': path})
        again = shown['deliver']
        self.assertEqual((again['output'], again['revision'], again['to_google']),
                         ('google', 2, False))
        self.assertTrue(again['url'].startswith('https://'))
        self.assertNotIn('notice', again)
        self.assertEqual(shown['state'], 'finished')
        self.assertEqual([one.get('url') is not None for one in again['revisions']],
                         [False, True])
        self.assertEqual(self.log()[-1], 'Rolling restarts: deliver revision 2 to Google Slides: '
                         + again['url'])
        # Once it is there, there is nothing more to send.
        self.assertIn('already', self.post('deliver', {'path': path}, 409)['error'])

    def test_a_second_press_while_the_deck_is_on_its_way_to_google_is_refused(self):
        path = self.started()
        self.slides.run.drive = False
        self.deliver_desk(Path(path))
        self.slides.run.drive = True
        upload, said = deliver.upload, []

        def pressed_again(*given, **named):
            try:
                self.engine.deliver_again(path)
            except WorkspaceError as refusal:
                said.append(str(refusal))
            return upload(*given, **named)

        with mock.patch.object(deliver, 'upload', pressed_again):
            shown = self.engine.deliver_again(path)
        self.assertEqual(said, [engines.ON_ITS_WAY])
        self.assertEqual(shown['deliver']['revision'], 2)
        self.assertEqual(len([one for one in self.run_of(path)['deliver']['revisions']
                              if one.get('url')]), 1)

    def test_a_deck_not_delivered_is_not_sent_to_google(self):
        path = self.started()
        self.assertIn('not been delivered', self.post('deliver', {'path': path}, 409)['error'])

    def test_a_deck_not_delivered_has_nothing_to_download(self):
        # A desk deck that stopped before its deck was drawn: nothing is rendered yet.
        self.workers.then('outline', asks('Who presents it?'))
        path = self.started()
        self.assertIsNone(self.run_of(path)['deliver'])
        status, reply, _ = self.answer('GET', '/api/download?' + urlencode({'path': path}))
        self.assertEqual(status, 409, reply)

    def test_a_shared_file_is_read_by_name_and_nothing_else(self):
        path = self.started()
        shown = self.get('file', path=path, name='outline.md')
        self.assertEqual((shown['name'], shown['truncated']), ('outline.md', False))
        self.assertIn('Rolling restarts', shown['text'])
        self.assertIn('Platform teams', self.get('file', path=path, name='intake.md')['text'])
        self.assertIn('has not been written yet',
                      self.get('file', 404, path=path, name='research/report.md')['error'])
        for name in ('run.json', '../README.md', 'work/step.lock', '/etc/passwd',
                     'sources/incoming/upload', 'outline.json'):
            with self.subTest(name):
                self.assertIn('A file is one of', self.get('file', 400, path=path,
                                                           name=name)['error'])
        (Path(path) / 'look.md').unlink(missing_ok=True)   # a desk deck wrote its own
        (Path(path) / 'look.md').symlink_to(self.base / 'gitconfig')
        self.assertIn('leads outside the deck folder',
                      self.get('file', 403, path=path, name='look.md')['error'])

    def test_a_run_can_be_paused_resumed_stopped_and_undone(self):
        path = self.started()
        self.assertIn('Only a deck that is working can be paused',
                      self.post('run', {'path': path, 'action': 'pause'}, 409)['error'])
        self.assertEqual(self.post('run', {'path': path, 'action': 'stop'})['state'], 'stopped')
        self.assertEqual(self.post('run', {'path': path, 'action': 'resume'})['state'],
                         'waiting')
        self.assertEqual(self.post('run', {'path': path, 'action': 'retry'}, 409)['error'],
                         'Nothing here failed, so there is nothing to try again.')
        self.assertIn('A run can be asked to',
                      self.post('run', {'path': path, 'action': 'explode'}, 400)['error'])
        self.assertEqual(self.post('run', {'path': '/', 'action': 'stop'}, 404)['error'],
                         page.NO_DECK)

    def test_a_workers_question_is_answered_on_the_page(self):
        self.workers.then('outline', asks('Which audience matters more?'))
        path = self.started()
        asked = self.run_of(path)['question']
        self.assertEqual(asked['text'], 'Which audience matters more?')
        self.assertEqual(self.post('answer', {'path': path, 'id': asked['id'],
                                              'answer': '  '}, 400)['error'],
                         'Write an answer first.')
        shown = self.post('answer', {'path': path, 'id': asked['id'],
                                     'answer': 'The operators.'})
        self.assertIsNone(shown['question'])
        self.assertEqual(shown['gate']['name'], 'gate:build')
        self.assertIn('The operators.', self.workers.of('outline')[-1].task)
        self.assertEqual(self.post('answer', {'path': path, 'id': asked['id'],
                                              'answer': 'Again.'}, 409)['error'],
                         'That question is not waiting for an answer any more.')

    def test_reading_never_starts_or_wakes_a_run(self):
        path = self.started()
        jobs, log = len(self.workers.jobs), self.log()
        with mock.patch.object(self.engine, 'wake', never):
            for _ in range(3):
                self.run_of(path)
                self.get('decks')
                self.get('status')
                self.get('file', path=path, name='outline.md')
        self.assertEqual((len(self.workers.jobs), self.log()), (jobs, log))

    def test_every_request_tells_the_engine_a_page_is_open(self):
        self.assertFalse(self.engine.page_open())
        self.get('decks')
        self.assertTrue(self.engine.page_open())

    def test_the_status_screen_and_a_deletion(self):
        path = self.started()
        status = self.get('status')
        self.assertEqual([run['id'] for run in status['runs']], ['rolling-restarts'])
        leaving = self.get('delete', path=path)
        self.assertEqual((leaving['may'], leaving['title']), (True, 'Rolling restarts'))
        self.assertIn('not the title of this deck', self.post(
            'delete', {'path': path, 'title': 'Another'}, 409)['error'])
        gone = self.post('delete', {'path': path, 'title': 'Rolling restarts'})
        self.assertEqual((gone['deleted'], Path(path).exists()), (True, False))
        self.assertEqual(self.get('delete', 404, path=path)['error'], page.NO_DECK)

    def test_sharing_and_fetching_in_a_workspace_on_this_computer(self):
        self.assertEqual(self.post('fetch', {}), {'reached': None, 'received': 0,
                                                  'notice': None})
        self.assertEqual(self.post('drive', {'path': self.started(), 'action': 'take'},
                                   409)['error'], engines.NO_DRIVERS)


class DeskRouteTests(PageCase):
    """The desk's routes: each answers the deck's view, and refuses in a sentence."""

    def setUp(self):
        super().setUp()
        self.brand.run.offers_looks = True
        self.brand.run.guides = True

    def desk_deck(self, **changes) -> str:
        path = self.started(flow='desk', look='default', **changes)
        self.assertEqual(self.run_of(path)['gate']['name'], 'gate:build')
        return path

    def test_each_desk_route_answers_the_view(self):
        path = self.desk_deck()
        shown = self.run_of(path)['desk']
        self.assertIn('says', self.get('desk-outline-price', path=path))
        priced = self.post('desk-outline-price', {'path': path,
                                                  'slides': shown['outline']['slides']})
        self.assertEqual(priced['sections'], [])
        after = self.post('desk-note', {'path': path, 'number': 3, 'note': 'Shorter.',
                                        'expected': shown['expected']})
        card = next(card for part in after['desk']['sections'] for card in part['slides']
                    if card['number'] == 3)
        self.assertEqual(card['note']['status'], 'done')
        expected = after['desk']['expected']
        after = self.post('desk-deck-note', {'path': path, 'note': 'Fewer words.',
                                             'expected': expected})
        self.assertEqual(after['gate']['name'], 'gate:build')
        said = self.post('desk-stop', {'path': path}, 400)
        self.assertEqual(said['error'], desk.NOTHING_TO_STOP)
        outline = after['desk']['outline']
        after = self.post('desk-outline', {'path': path, 'slides': outline['slides'],
                                           'expected': outline['expected']})
        self.assertEqual(after['gate']['name'], 'gate:build')
        after = self.post('desk-look-again', {'path': path})
        self.assertEqual(after['gate']['name'], 'gate:look')
        looks = after['gate']['offered']['looks']
        after = self.post('desk-look', {'path': path, 'look': looks[1]['id']})
        self.assertEqual(after['gate']['name'], 'gate:build')
        said = self.post('desk-reread', {'path': path, 'kind': 'spec'}, 400)
        self.assertEqual(said['error'], decks.WRONG_READING)
        said = self.post('desk-draw-here', {'path': path}, 400)
        self.assertIn('drawn on this computer already', said['error'])
        after = self.post('desk-deliver', {'path': path, 'expected': after['desk']['expected']})
        self.assertEqual(after['desk']['delivered']['revision'], 1)

    def test_a_desk_route_without_the_key_is_refused(self):
        path = self.desk_deck()
        before = self.on_disk()
        for target in DESK_POSTS:
            with self.subTest(target):
                status, said, _ = self.answer('POST', target, json.dumps({'path': path}).encode(),
                                              token=False, origin=self.origin,
                                              kind='application/json')
                self.assertEqual(status, 403)
                self.assertIn('needs the key', said['error'])
        self.assertEqual(self.on_disk(), before)

    def test_sources_research_and_finishing_routes_answer_the_view(self):
        path = self.desk_deck(research=True)
        shown = self.run_of(path)['desk']
        added = self.post('desk-source', {'path': path, 'name': 'runbook.md',
                                          'content': encoded(b'Two batches at a time.')})
        self.assertEqual([one['title'] for one in added['desk']['sources']], ['runbook'])
        added = self.post('desk-source', {'path': path, 'text': 'Health checks gate it.',
                                          'title': 'Pasted notes'})
        self.assertEqual(len(added['desk']['sources']), 2)
        said = self.post('desk-source', {'path': path, 'name': 'a.md', 'content': 'not base64!'},
                         400)
        self.assertEqual(said['error'], 'The file did not arrive whole. Choose it again.')
        said = self.post('desk-source', {'path': path, 'name': 'runbook.md',
                                         'content': encoded(b'Again.')}, 400)
        self.assertIn('was already added', said['error'])
        first = shown['research_items'][0]['id']
        after = self.post('desk-leave-out', {'path': path, 'ids': [first]})
        self.assertEqual(after['gate']['name'], 'gate:build')
        after = self.post('desk-research-again', {'path': path,
                                                  'expected': after['desk']['expected']})
        self.assertEqual(after['gate']['name'], 'gate:build')
        after = self.post('desk-research-again', {'path': path,
                                                  'expected': after['desk']['expected'],
                                                  'impact': {'expected': after['desk']['seen'],
                                                             'sections': []}})
        self.assertEqual(after['gate']['name'], 'gate:build')
        said = self.post('desk-research-again', {'path': path,
                                                 'expected': after['desk']['expected'],
                                                 'impact': 'not-an-object'}, 400)
        self.assertEqual(said['error'], 'Give impact as an object.')
        after = self.post('desk-finish', {'path': path, 'tool': 'brand', 'again': True})
        self.assertIn('brand_check', after['desk'])
        after = self.post('desk-finish', {'path': path, 'tool': 'rehearse'})
        self.assertTrue(after['desk']['rehearse']['says'])
        said = self.post('desk-finish', {'path': path, 'tool': 'polish'}, 400)
        self.assertEqual(said['error'], finishing.NO_TOOL)
        said = self.post('desk-finish', {'path': path, 'tool': 'brand', 'again': 'yes'}, 400)
        self.assertIn('true or false', said['error'])
        after = self.post('desk-finish', {'path': path, 'tool': 'notes'})
        kept = after['desk']['finishing']['notes']
        done = self.post('desk-apply', {'path': path, 'set': kept['job'],
                                        'ids': [kept['items'][0]['id']],
                                        'seen': after['desk']['seen']})
        self.assertEqual(done['finished'], {'applied': 1, 'left': []})
        done = self.post('desk-skip', {'path': path, 'set': kept['job'],
                                       'ids': [kept['items'][1]['id']]})
        self.assertEqual(done['finished'], {'skipped': 1})
        said = self.post('desk-apply', {'path': path, 'set': kept['job'], 'ids': ['p1'],
                                        'seen': 'one'}, 400)
        self.assertEqual(said['error'], 'Give seen as a whole number.')
        said = self.post('desk-skip', {'path': path, 'set': '../x', 'ids': ['p1']}, 400)
        self.assertIn('Choose a set of suggestions on this deck.', said['error'])

    def test_a_desk_note_on_a_gated_deck_is_refused_with_its_sentence(self):
        # Fix round 3: the saved-deck gate refuses every desk route for a deck the earlier
        # flow saved, 409 with the sentence that names its two ways on, before the route
        # reads what it was sent (it was 400 with desk.NOT_ON_DESK).
        from runner import saved_gate
        path = self.saved_started()
        for number in (3, 'three'):
            said = self.post('desk-note', {'path': path, 'number': number, 'note': 'Shorter.',
                                           'expected': 'x'}, 409)
            self.assertEqual(said['error'], saved_gate.FLOW_ENDED)


class BuildFeedbackTests(PageCase):
    def test_feedback_survives_a_late_section_result_and_a_duplicate_click(self):
        seen = {}
        def section(tools, job):
            self.workers.section(tools, job)
            root = self.engine.every()[0]
            slide = self.engine.view(root)['build_progress']['slides'][0]
            seen['ref'] = slide['ref']
            body = {'path': str(root), 'ref': slide['ref'], 'note': 'Move the label beside its connector.'}
            self.post('progress-seen', {'path': str(root), 'ref': slide['ref']})
            self.post('build-feedback', body)
            self.post('build-feedback', body)
            # The older worker then fails without a valid hand-in. It must not halt the newer direction.
            home.write_json(tools.folder / 'accepted/artifacts.json', {})
        self.workers.then('section', section)
        path = self.started(output='pptx')
        shown = self.run_of(path)
        self.assertEqual(shown['gate']['name'], 'gate:build')
        # Drawn with its section, the note is put aside when the deck reaches the desk.
        self.assertEqual(shown['build_feedback'], [])
        self.assertEqual(len(decks.read_run(Path(path))['build_feedback_done']), 1)
        self.assertIn('first_section_ready_at', shown['build_timing'])
        self.assertIn('first_section_visible_at', shown['build_timing'])
        # A desk deck is built as a first draft: its time ready at the desk is said so.
        self.assertIn('first_draft_ready_at', shown['build_timing'])
        self.assertIn('Move the label', self.workers.of('section')[-1].task)
        record = decks.read_run(Path(path))
        self.assertTrue(any(attempt['outcome'] == 'superseded' for step in record['steps'].values()
                            for attempt in step.get('tries', [])))
        self.post('build-feedback', {'path': path, 'ref': seen['ref'], 'note': 'Another old request'}, 409)


class FirstDraftTests(PageCase):
    def test_only_the_form_s_own_choice_shows_the_first_draft_before_its_review(self):
        from runner_support import FORM
        # Nothing in the goal's words flips it: that was a silent decision.
        for text in ('A quick draft', 'Skip AI review on the first build'):
            checked = decks.check_form({**FORM, 'goal': text}, self.engine.brands())
            self.assertFalse(decks.user_first({'form': checked}))
            self.assertNotIn('initial_review', checked)
        checked = decks.check_form({**FORM, 'goal': 'Skip AI review on the first build',
                                    'initial_review': 'standard'}, self.engine.brands())
        self.assertFalse(decks.user_first({'form': checked}))
        checked = decks.check_form({**FORM, 'initial_review': 'user-first'}, self.engine.brands())
        self.assertTrue(decks.user_first({'form': checked}))
        self.assertEqual(checked['initial_review_source'], 'form')


class PhoneSettingsTests(PageCase):
    """GitHub issue #539, the owner's ruling: a phone on the private link (a request the
    network bridge carried, X-Marketing-Studio-Via: network) is refused set-up, and gives the
    brand skill's repository only as a web address. The tests set the header themselves."""

    def send(self, endpoint: str, sent: dict, remote: bool) -> tuple[int, dict]:
        status, _, data, _ = self.raw('POST', f'/api/{endpoint}', json.dumps(sent).encode(),
                                      origin=self.origin, kind='application/json',
                                      remote=remote)
        return status, json.loads(data)

    def headers(self, token=True, host=None, origin=None, kind=None, remote=False) -> Message:
        made = super().headers(token, host, origin, kind)
        if remote:
            made['X-Marketing-Studio-Via'] = 'network'
        return made

    def test_set_up_is_refused_to_a_phone_and_says_nothing_of_any_folder(self):
        from studio_core.shared_runner import caller
        before = self.get('setup')
        here = self.base / 'phone-asked'
        here.mkdir()
        for endpoint in ('setup/check', 'setup'):
            for sent in ({'path': str(here)}, {'path': str(self.base / 'not-yet')},
                         {'path': str(self.space.repo)}, {'repository': str(self.base)},
                         {'repository': 'https://example.invalid/team.git'}, {}):
                with self.subTest(endpoint=endpoint, sent=sent):
                    self.assertEqual(self.send(endpoint, sent, remote=True),
                                     (403, {'error': caller.SETUP_HERE}))
        self.assertFalse((self.base / 'not-yet').exists())
        self.assertEqual(list(here.iterdir()), [])
        self.assertEqual(self.get('setup'), before)
        # On this computer the same check answers about the folder, as before.
        status, found = self.send('setup/check', {'path': str(here)}, remote=False)
        self.assertEqual(status, 200, found)
        self.assertIn('checks', found)

    def test_a_phone_gives_the_brand_repository_only_as_a_web_address(self):
        from runner import brand_source
        from studio_core.shared_runner import caller
        bare = self.base / 'brand.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True,
                       capture_output=True)
        for given in (str(bare), str(self.base), '~/brand', './brand', '../brand',
                      'file://' + str(bare), 'host:brand.git', '/srv/brand.git', '',
                      'https://', 'http://example.invalid/brand.git',
                      '-u@example.invalid:brand.git', 'ext::sh -c touch% /tmp/x',
                      'git@example.invalid:owner/brand.git extra'):
            with self.subTest(given=given):
                self.assertEqual(self.send('brand', {'repository': given}, remote=True),
                                 (403, {'error': caller.BRAND_ADDRESS}))
        self.assertIsNone(settings.load().brand_repository)
        # A web address is checked as it always is (here by a stand-in: no network).
        looked = []

        def check(address, place):
            looked.append(address)
            return {'repository': address, 'commit': '0' * 40}
        with mock.patch.object(brand_source, 'check', check):
            for given in ('https://example.invalid/owner/brand.git',
                          'ssh://git@example.invalid/owner/brand.git',
                          'git@example.invalid:owner/brand.git'):
                with self.subTest(given=given):
                    status, made = self.send('brand', {'repository': given}, remote=True)
                    self.assertEqual((status, made['brand']['repository']), (200, given))
        self.assertEqual(len(looked), 3)
        # On this computer a folder is still read as a repository, as before.
        status, said = self.send('brand', {'repository': str(self.base / 'nowhere.git')},
                                 remote=False)
        self.assertEqual(status, 400, said)
        self.assertTrue(said['error'].startswith("The brand skill's repository could not be "
                                                 'read.'), said)

    def test_a_phone_may_not_name_this_computer_as_the_brand_repository_host(self):
        # The planner's ruling on #539: over ssh, git reads a folder here through this
        # computer's own host; and git's reason, which names hosts and ports, is kept from a
        # phone. Hosts on the local network stay allowed.
        import socket
        from runner import brand_source
        from studio_core.shared_runner import caller
        own = socket.gethostname()
        for given in ('git@localhost:/Users/someone/repo', 'ssh://u@127.0.0.1/path',
                      'https://127.0.0.1:8080/brand.git', 'https://LOCALHOST./brand.git',
                      'ssh://git@[::1]/brand.git', 'git@127.1:brand.git',
                      'https://2130706433/brand.git', 'https://0.0.0.0/brand.git',
                      'https://[::ffff:127.0.0.1]/brand.git', 'git@shop.localhost:brand.git',
                      f'git@{own}:brand.git', f"ssh://git@{own.split('.')[0]}.local/brand.git",
                      # A user or host that ssh would read as an option (review item 6).
                      'ssh://-oProxyCommand=x/r', 'ssh://-oProxyCommand=x@example.invalid/r',
                      'https://-example.invalid/brand.git', '-git@example.invalid:brand.git',
                      'git@-example.invalid:brand.git', 'ssh://git@exa=mple.invalid/r'):
            with self.subTest(given=given):
                self.assertEqual(self.send('brand', {'repository': given}, remote=True),
                                 (403, {'error': caller.BRAND_ADDRESS}))
        said = ("The brand skill's repository could not be read. ssh: connect to host "
                '10.0.0.5 port 22: Connection refused.')

        def check(address, place):
            if address.startswith('git@10.'):
                raise brand_source.Unreadable(said)
            return {'repository': address, 'commit': '0' * 40}
        lan = 'https://192.168.1.20/team/brand.git'
        with mock.patch.object(brand_source, 'check', check):
            status, made = self.send('brand', {'repository': lan}, remote=True)
            self.assertEqual((status, made['brand']['repository']), (200, lan))
            self.assertEqual(self.send('brand', {'repository': 'git@10.0.0.5:team/brand.git'},
                                       remote=True), (400, {'error': caller.BRAND_UNREAD}))
            self.assertEqual(self.send('brand', {'repository': 'git@10.0.0.5:team/brand.git'},
                                       remote=False), (400, {'error': said}))

    def get_as(self, endpoint: str, remote: bool) -> dict:
        status, _, data, _ = self.raw('GET', f'/api/{endpoint}', origin=self.origin,
                                      remote=remote)
        self.assertEqual(status, 200, data)
        return json.loads(data)

    def test_a_phone_is_shown_no_folder_of_this_computer_in_set_up_or_the_brand(self):
        # The planner's ruling on #539 (a): the workspace's folder is left out, and a brand
        # repository saved as a folder is said only as a folder on this computer.
        from runner import brand_source
        from studio_core.shared_runner import caller
        folder = str(self.base / 'brand.git')
        settings.save(replace(settings.load(), brand_repository=folder))
        here = self.get_as('setup', remote=False)
        self.assertEqual(here['workspace']['path'], str(self.space.repo))
        self.assertEqual(here['brand']['repository'], folder)
        phone = self.get_as('setup', remote=True)
        self.assertIsNone(phone['workspace']['path'])
        self.assertEqual(phone['brand']['repository'], caller.FOLDER_HERE)
        self.assertNotIn(str(self.base), json.dumps(phone))
        self.assertNotIn(str(self.base.resolve()), json.dumps(phone))
        # Everything else is as this computer has it; the phone's set-up also says it is
        # remote, so its Settings offer no set-up change it would be refused (#539).
        self.assertIs(phone['remote'], True)
        self.assertNotIn('remote', here)
        self.assertEqual({key: value for key, value in phone.items()
                          if key not in ('workspace', 'brand', 'shared', 'upkeep', 'remote')},
                         {key: value for key, value in here.items()
                          if key not in ('workspace', 'brand', 'shared', 'upkeep')})
        # The answers of the brand route and of the shared notice are shown the same way.
        with mock.patch.object(brand_source, 'check', lambda address, place: {
                'repository': address, 'commit': '0' * 40}):
            status, made = self.send('brand', {'repository': 'https://example.invalid/b.git'},
                                     remote=True)
            status_here, made_here = self.send(
                'brand', {'repository': 'https://example.invalid/b.git'}, remote=False)
        self.assertEqual((status, made['brand']['repository']), (200, 'https://example.invalid/b.git'))
        self.assertIsNone(made['workspace']['path'])
        self.assertIs(made['remote'], True)
        self.assertNotIn(str(self.base.resolve()), json.dumps(made))
        self.assertEqual(status_here, 200, made_here)
        self.assertNotIn('remote', made_here)
        status, seen = self.send('shared', {'seen': True}, remote=True)
        self.assertEqual(status, 200, seen)
        self.assertIs(seen['remote'], True)
        self.assertNotIn(str(self.base.resolve()), json.dumps(seen))
        status, seen = self.send('shared', {'seen': True}, remote=False)
        self.assertEqual(status, 200, seen)
        self.assertNotIn('remote', seen)

    def test_a_phone_is_refused_bring_in_before_any_folder_is_read(self):
        # The planner's ruling on #539 (b): the same sentence whatever the folder holds.
        from studio_core.shared_runner import caller
        path = Path(self.started())
        known = self.base / 'outside' / 'restarts'
        shutil.copytree(path, known, ignore=shutil.ignore_patterns('work', 'sources'))
        home.remember(known, 'Rolling restarts')
        before = sorted(one.name for one in self.space.root.iterdir())
        for given in (str(known), str(self.base / 'nothing-there'), str(self.space.root), '~/x'):
            with self.subTest(given=given):
                self.assertEqual(self.send('bring', {'path': given}, remote=True),
                                 (403, {'error': caller.BRING_HERE}))
        self.assertEqual(sorted(one.name for one in self.space.root.iterdir()), before)
        self.assertEqual(self.send('bring', {'path': str(self.base / 'nothing-there')},
                                   remote=False),
                         (403, {'error': 'That folder is not a deck this computer knows.'}))
        status, made = self.send('bring', {'path': str(known)}, remote=False)
        self.assertEqual((status, made['id']), (200, 'rolling-restarts-2'))

    def test_a_phone_does_not_start_a_brand_skill_install_or_upgrade(self):
        # GitHub issue #552, the owner's decision: it is done on the computer.
        from studio_core.shared_runner import caller
        keeper = self.engine.upkeep = Keeper()
        for sent in ({'commit': 'abcdef012345'}, {}):
            with self.subTest(sent=sent):
                self.assertEqual(self.send('brand/install', sent, remote=True),
                                 (403, {'error': caller.BRAND_INSTALL_HERE}))
        self.assertEqual(keeper.asked, [])
        status, _ = self.send('brand/install', {'commit': 'abcdef012345'}, remote=False)
        self.assertEqual((status, [one[0] for one in keeper.asked]), (200, ['install_brand']))

    def test_the_shared_decision_answers_only_a_remote_caller_and_only_its_routes(self):
        from studio_core.shared_runner import caller
        phone = Message()
        phone['X-Marketing-Studio-Via'] = 'network'
        with caller.answering(phone):
            self.assertEqual(caller.settings_refused('/api/setup', {}), caller.SETUP_HERE)
            self.assertEqual(caller.settings_refused('/api/setup/check', {}), caller.SETUP_HERE)
            self.assertEqual(caller.settings_refused('/api/brand', {'repository': '/x'}),
                             caller.BRAND_ADDRESS)
            self.assertIsNone(caller.settings_refused(
                '/api/brand', {'repository': 'https://example.invalid/brand.git'}))
            self.assertIsNone(caller.settings_refused('/api/decks', {'path': '/x'}))
            # A brand skill install or upgrade is not started from a phone (#552), whatever
            # it sends; the studio's own upkeep routes are not brand routes.
            for sent in ({'commit': 'a' * 40}, {}):
                self.assertEqual(caller.settings_refused('/api/brand/install', sent),
                                 caller.BRAND_INSTALL_HERE)
            for route in ('/api/upgrade', '/api/companions', '/api/restart', '/api/versions'):
                self.assertIsNone(caller.settings_refused(route, {}))
        for route in (*caller.SETUP_ROUTES, caller.BRAND_ROUTE, caller.BRAND_INSTALL_ROUTE):
            self.assertIsNone(caller.settings_refused(route, {'repository': '/x', 'path': '/x'}))


class PhoneRouteWalkTests(PageCase):
    """GitHub issue #539: every answer that carries the set-up, the brand or the upkeep
    report names no folder of this computer to a phone, the upkeep report included (its
    links carry each skill link's folder). The page's routes are walked from its own lists,
    GET and POST, with the header set, as Training Studio's test of the same name does."""

    DESCRIBED = ('workspace', 'brand', 'upkeep', 'skills')
    BODIES = {'/api/brand': {'repository': 'https://example.invalid/brand.git'},
              '/api/shared': {'seen': True}, '/api/versions': {'dismiss': 'brand'},
              '/api/upgrade': {'version': '1.0.0'}, '/api/brand/install': {'commit': 'a' * 40},
              '/api/companions': {}, '/api/restart': {}}

    def headers(self, token=True, host=None, origin=None, kind=None, remote=False) -> Message:
        made = super().headers(token, host, origin, kind)
        if remote:
            made['X-Marketing-Studio-Via'] = 'network'
        return made

    def folders(self, value, inside: bool = False) -> list:
        """Every string naming a folder here under one of DESCRIBED, anywhere in `value`."""
        if isinstance(value, dict):
            return [found for key, one in value.items()
                    for found in self.folders(one, inside or key in self.DESCRIBED)]
        if isinstance(value, list):
            return [found for one in value for found in self.folders(one, inside)]
        here = (str(self.base), str(self.base.resolve()), str(Path.home()))
        # A folder as the whole value, or named inside a sentence.
        return [value] if inside and isinstance(value, str) and any(
            folder in value for folder in here) else []

    def keeping(self):
        base = self.base

        class Keeping(Keeper):
            """The upkeep report as the shared upkeep gives it: each link with its folder."""

            def answer(self, *asked) -> dict:
                super().answer(*asked)
                return self.report()

            def report(self) -> dict:
                return {'links': [{'assistant': 'Claude Code', 'name': 'presentation-studio',
                                   'path': str(base / 'skills' / 'presentation-studio'),
                                   'state': 'ok'}],
                        'versions': {'brand': {'repository': str(base / 'brand.git')}}}
        return Keeping()

    def walk(self, remote: bool) -> dict:
        from runner import brand_source
        answered = {}
        with mock.patch.object(brand_source, 'check', lambda address, place: {
                'repository': address, 'commit': '0' * 40}):
            for target in sorted(set(self.page.reads)):
                status, reply, _ = self.answer('GET', target, remote=remote)
                if status == 200:
                    answered[('GET', target)] = reply
            for target in sorted(set(self.page.writes)):
                if target not in self.BODIES:
                    continue
                status, reply, _ = self.answer('POST', target,
                                               json.dumps(self.BODIES[target]).encode(),
                                               origin=self.origin, kind='application/json',
                                               remote=remote)
                # A phone does not start a brand skill install or upgrade (#552).
                refused = remote and target == '/api/brand/install'
                self.assertEqual(status, 403 if refused else 200, (target, reply))
                answered[('POST', target)] = reply
        return answered

    def test_no_answer_describing_set_up_the_brand_or_upkeep_names_a_folder_to_a_phone(self):
        self.engine.upkeep = self.keeping()
        settings.save(replace(settings.load(), brand_repository=str(self.base / 'brand.git')))
        phone = self.walk(remote=True)
        for asked in (('GET', '/api/setup'), ('GET', '/api/status'), ('POST', '/api/brand'),
                      ('POST', '/api/shared'), *(('POST', target) for target in self.BODIES)):
            self.assertIn(asked, phone)
        self.assertIn('upkeep', phone[('GET', '/api/status')])
        for asked, reply in phone.items():
            with self.subTest(asked=asked):
                self.assertEqual(self.folders(reply), [])
        # On this computer every answer is as it was: the upkeep report whole, folders and all.
        settings.save(replace(settings.load(), brand_repository=str(self.base / 'brand.git')))
        here = self.walk(remote=False)
        report = self.engine.upkeep.report()
        self.assertEqual(here[('GET', '/api/status')]['upkeep'], report)
        for target in ('/api/companions', '/api/upgrade', '/api/restart', '/api/versions',
                       '/api/brand/install'):
            with self.subTest(target=target):
                self.assertEqual(here[('POST', target)], {'upkeep': report})
        self.assertEqual(here[('GET', '/api/setup')]['upkeep'], report)
        # Document Library responses through the network bridge name no folder on this computer.
        from studio_core.document_library import store as library_store
        away = {'available': False, 'location': str(self.base / 'library'),
                'problem': library_store.gone(str(self.base / 'library'))}
        with mock.patch.object(page.library_context, 'answer', lambda *given: dict(away)):
            status, reply, _ = self.answer('POST', '/api/library', b'{}', origin=self.origin,
                                           kind='application/json', remote=True)
        self.assertEqual((status, reply['problem'], self.folders(reply)),
                         (200, page.caller.LIBRARY_AWAY, []))

    def broken_links(self) -> dict:
        """The upkeep report's links for four skill links really broken on disk, each said
        by the runner's upkeep, the shared check (`shared_runner.upkeep`): one pointing
        at a copy that is gone, one replaced by a folder of someone's own, one whose
        assistant's skill folder is gone, and one put back."""
        from types import SimpleNamespace
        from runner import upkeep as shared
        home_dir = self.base / 'home'
        copy = self.base / 'copy'
        copy.mkdir()
        (copy / 'SKILL.md').write_text('stand-in\n')
        folders = {'claude': home_dir / '.claude' / 'skills', 'codex': home_dir / '.agents' / 'skills',
                   'gemini': home_dir / '.gemini' / 'skills', 'cursor': home_dir / '.cursor' / 'skills'}
        for harness in ('claude', 'codex', 'cursor'):
            folders[harness].mkdir(parents=True)
        links = {harness: folder / 'presentation-studio' for harness, folder in folders.items()}
        gone = self.base / 'gone-copy'
        links['claude'].symlink_to(gone)            # its copy is not there any more
        links['codex'].mkdir()                      # a folder of someone's own
        installing = SimpleNamespace(
            NAME='presentation-studio',
            HARNESS={'claude': 'Claude Code', 'codex': 'Codex', 'gemini': 'Gemini CLI',
                     'cursor': 'Cursor'},
            replace_link=lambda link, target: link.symlink_to(target))
        state = {'links': {harness: {'path': str(link), 'target': str(
            gone if harness == 'claude' else copy)} for harness, link in links.items()}}
        found = [shared.Upkeep._link(SimpleNamespace(home=home_dir), installing, state, harness,
                                     True) for harness in links]
        self.assertEqual([link['state'] for link in found],
                         ['missing', 'left alone', 'left alone', 'repaired'])
        return {'links': found, 'repaired': [found[3]['says']], 'problem': None}

    def test_a_really_broken_skill_link_is_said_to_a_phone_without_its_folder(self):
        from studio_core.shared_runner import caller
        found = self.broken_links()
        self.assertTrue(all(str(self.base) in link['says'] for link in found['links']), found)
        keeper = self.engine.upkeep = self.keeping()
        keeper.report = lambda: found
        phone = self.walk(remote=True)
        for asked in (('GET', '/api/setup'), ('GET', '/api/status'),
                      *(('POST', target) for target in ('/api/companions', '/api/upgrade',
                                                        '/api/restart', '/api/versions'))):
            with self.subTest(asked=asked):
                self.assertEqual(self.folders(phone[asked]), [])
                self.assertEqual([link['says'] for link in phone[asked]['upkeep']['links']],
                                 [caller.FOLDER_SAID] * 4)
        # On this computer each sentence names its folder, as before.
        here = self.walk(remote=False)
        self.assertEqual(here[('GET', '/api/status')]['upkeep'], found)
        self.assertEqual(here[('POST', '/api/companions')], {'upkeep': found})


class BringTests(PageCase):
    def test_remembered_decks_list_omits_current_workspace(self):
        path = Path(self.started())
        self.assertEqual(self.get('known-decks'), {'decks': []})
        outside = self.base / 'conversation' / 'restarts'
        shutil.copytree(path, outside, ignore=shutil.ignore_patterns('work', 'sources'))
        home.remember(outside, 'Rolling restarts')
        self.assertEqual([d['path'] for d in self.get('known-decks')['decks']], [str(outside)])

    def test_only_a_deck_this_computer_knows_is_brought_in(self):
        path = Path(self.started())
        outside = self.base / 'outside' / 'restarts'
        shutil.copytree(path, outside, ignore=shutil.ignore_patterns('work', 'sources'))
        said = self.post('bring', {'path': str(outside)}, 403)
        self.assertEqual(said['error'], 'That folder is not a deck this computer knows.')
        home.remember(outside, 'Rolling restarts')
        made = self.post('bring', {'path': str(outside)})
        self.assertEqual(made['id'], 'rolling-restarts-2')
        self.assertEqual(self.run_of(made['path'])['gate']['name'], 'gate:build')
        self.assertTrue((outside / 'run.json').is_file(), 'the folder it came from is only read')


class Keeper:
    """A stand-in for what looks after the skills here: it records what it is asked."""

    def __init__(self):
        self.asked, self.refuse = [], None

    def report(self) -> dict:
        return {'stand_in': True}

    def again(self) -> None:
        self.asked.append('again')

    def close(self) -> None:
        pass

    def answer(self, *asked) -> dict:
        self.asked.append(asked)
        if self.refuse:
            raise WorkspaceError(self.refuse)
        return {'stand_in': True}

    def update(self, working: bool) -> dict:
        return self.answer('update', working)

    def upgrade(self, working: bool, version: str) -> dict:
        return self.answer('upgrade', working, version)

    def restart(self, working: bool) -> dict:
        return self.answer('restart', working)

    def dismiss(self, key: str) -> dict:
        return self.answer('dismiss', key)

    def install_brand(self, working: bool, commit: str) -> dict:
        return self.answer('install_brand', working, commit)

    def remember_brand(self, repository: str, commit: str) -> None:
        self.asked.append(('remember_brand', repository, commit))


class UpkeepTests(PageCase):
    def test_set_up_and_status_say_what_was_found_of_the_skills(self):
        self.assertEqual((self.get('setup')['upkeep'], self.get('status')['upkeep']),
                         (None, None))
        self.engine.upkeep = Keeper()
        self.assertEqual((self.get('setup')['upkeep'], self.get('status')['upkeep']),
                         ({'stand_in': True}, {'stand_in': True}))

    def test_what_looks_after_the_skills_is_asked_and_told_whether_a_deck_works(self):
        for endpoint, sent in (('companions', {}), ('upgrade', {'version': '99.0.0'}),
                               ('restart', {}), ('versions', {'dismiss': 'x 99.0.0'})):
            self.assertEqual(self.post(endpoint, sent, 409)['error'], page.NO_KEEPER)
        keeper = self.engine.upkeep = Keeper()
        self.assertEqual(self.post('upgrade', {}, 400)['error'], 'Give version as text.')
        self.assertEqual(self.post('versions', {'dismiss': 3}, 400)['error'],
                         'Give dismiss as text.')
        for endpoint, sent in (('companions', {}), ('upgrade', {'version': '99.0.0'}),
                               ('restart', {}), ('versions', {'dismiss': 'x 99.0.0'})):
            self.assertEqual(self.post(endpoint, sent), {'upkeep': {'stand_in': True}})
        keeper.refuse = 'A deck on this computer is working now.'
        self.assertEqual(self.post('companions', {}, 409)['error'], keeper.refuse)
        keeper.refuse, seen = None, []

        def looks(tools, job):
            seen.append(self.post('companions', {}))
            seen.append(self.post('restart', {}))
            self.workers.outline(tools, job)

        self.workers.then('outline', looks)
        self.started()
        self.assertEqual(keeper.asked, [
            ('update', False), ('upgrade', False, '99.0.0'), ('restart', False),
            ('dismiss', 'x 99.0.0'), ('update', False), ('update', True), ('restart', True)])

    def test_the_brand_skills_repository_is_kept_once_it_can_be_read(self):
        work, bare = self.base / 'brand-work', self.base / 'brand.git'
        for args in (('init', '-q', str(work)), ('init', '-q', '--bare', str(bare))):
            subprocess.run(['git', *args], cwd=self.base, check=True, capture_output=True)
        (work / 'SKILL.md').write_text('---\nname: acme-brand\n---\n')
        for args in (('add', '-A'), ('commit', '-q', '-m', 'Release'), ('tag', 'v1.2.0'),
                     ('tag', 'v2026.1.0'), ('push', '-q', '--tags', str(bare), 'HEAD:main')):
            subprocess.run(['git', '-c', 'user.name=A Test', '-c', 'user.email=t@example.com',
                            *args], cwd=work, check=True, capture_output=True)
        keeper = self.engine.upkeep = Keeper()
        said = self.post('brand', {'repository': str(self.base / 'nowhere.git')}, 400)
        self.assertTrue(said['error'].startswith("The brand skill's repository could not be "
                                                 'read. It was not found ('), said['error'])
        self.assertIsNone(settings.load().brand_repository, 'nothing was kept')
        # It is installed from main: a release sent by an older page is not kept or used.
        made = self.post('brand', {'repository': str(bare), 'release': '1.2.0'})
        self.assertEqual(made['brand']['repository'], str(bare))
        self.assertNotIn('release', made['brand'])
        self.assertEqual(settings.brand_source(), str(bare))
        main = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=work, check=True,
                              capture_output=True, text=True).stdout.strip()
        self.assertEqual(keeper.asked, [('remember_brand', str(bare), main)])
        self.assertEqual(self.post('setup', {'limits': {'parallel': 3}})['brand']['repository'],
                         str(bare), 'a change to anything else leaves it as it was')
        cleared = self.post('brand', {'repository': ''})
        self.assertIsNone(cleared['brand']['repository'])

    def test_the_brand_skill_is_installed_only_when_asked_and_not_under_a_working_deck(self):
        self.assertEqual(self.post('brand/install', {'commit': 'abcdef012345'}, 409)['error'],
                         page.NO_KEEPER)
        keeper = self.engine.upkeep = Keeper()
        self.assertEqual(self.post('brand/install', {}, 400)['error'],
                         'Give commit as text.')
        self.assertEqual(self.post('brand/install', {'commit': 'abcdef012345'}),
                         {'upkeep': {'stand_in': True}})
        keeper.refuse = 'The brand skill is being installed already.'
        self.assertEqual(self.post('brand/install', {'commit': 'abcdef012345'}, 409)['error'],
                         keeper.refuse)
        keeper.refuse, seen = None, []

        def looks(tools, job):
            seen.append(self.post('brand/install', {'commit': 'abcdef012345'}))
            self.workers.outline(tools, job)

        self.workers.then('outline', looks)
        self.started()
        self.assertEqual(keeper.asked, [('install_brand', False, 'abcdef012345'),
                                        ('install_brand', False, 'abcdef012345'),
                                        ('install_brand', True, 'abcdef012345')],
                         'a deck working in the background is said to be working')

    def test_checking_this_computer_again_looks_at_the_skills_and_what_a_deck_needs(self):
        keeper = self.engine.upkeep = Keeper()
        seen = {'checked_at': '2026-10-14T09:00:00Z', 'ready': True, 'assistants': ['Codex'],
                'wrong': [], 'items': []}
        with mock.patch.object(computer, 'check', lambda google=False: seen):
            self.assertEqual(self.get('computer'), {'computer': None})
            self.assertEqual(keeper.asked, [], 'reading the last look looks at nothing')
            looked = self.post('computer', {})['computer']
        self.assertEqual(keeper.asked, ['again'])
        names = [item['id'] for item in looked['items']]
        self.assertEqual(names, ['deck-slides', 'deck-brand', 'deck-previews',
                                 'deck-pictures', 'deck-research'])
        self.assertEqual(looked['ready'], not looked['wrong'])


class TeamPageTests(Asking, TeamCase):
    """A deck in a shared workspace, asked about on each person's own page."""

    def setUp(self):
        super().setUp()
        self.ready_page()
        self.blakes = page.RunnerPage(self.PORT, self.blake.engine)

    def as_blake(self, method: str, target: str, sent=None):
        """Ask Blake's page, as Blake."""
        with self.be(self.blake):
            mine, self.page = self.page, self.blakes
            try:
                headers = self.headers(origin=self.origin, kind='application/json')
                body = None if sent is None else json.dumps(sent).encode()
                try:
                    status, _, data = self.page.answer(target, headers, method, body)
                except server.Refusal as refusal:
                    return int(refusal.status), {'error': str(refusal)}
                except WorkspaceError as refusal:
                    return 409, {'error': str(refusal)}
                return int(status), json.loads(data)
            finally:
                self.page = mine

    def theirs_path(self, path: str) -> str:
        return str(self.theirs(self.blake, Path(path)))

    def shared_deck(self) -> str:
        with self.be(self.alex):
            path = self.started()
        self.as_blake('POST', '/api/fetch', {})
        return path

    def test_a_deck_someone_else_drives_is_read_and_refused_every_change(self):
        path = self.shared_deck()
        theirs = self.theirs_path(path)
        status, listed = self.as_blake('GET', '/api/decks')
        self.assertEqual([item['id'] for item in listed['elsewhere']], ['rolling-restarts'])
        status, run = self.as_blake('GET', '/api/run?' + urlencode({'path': theirs}))
        self.assertEqual((status, run['mine'], run['driver']['name']), (200, False, 'Alex'))
        for target, sent in (
                ('/api/desk-stop', {'path': theirs}),
                ('/api/run', {'path': theirs, 'action': 'stop'}),
                ('/api/answer', {'path': theirs, 'id': 'x', 'answer': 'Yes.'}),
                ('/api/publish', {'path': theirs})):
            with self.subTest(target):
                status, said = self.as_blake('POST', target, sent)
                self.assertEqual(status, 409, said)
                self.assertIn('Alex has been running this deck from another computer', said['error'])
        with self.be(self.alex):
            self.assertEqual(self.run_of(path)['gate']['name'], 'gate:build')

    def test_a_deck_is_taken_over_and_handed_over_on_the_page(self):
        path = self.shared_deck()
        theirs = self.theirs_path(path)
        status, shown = self.as_blake('POST', '/api/drive', {'path': theirs, 'action': 'take'})
        self.assertEqual((status, shown['mine'], shown['driver']['name']), (200, True, 'Blake'))
        status, said = self.as_blake('POST', '/api/drive', {'path': theirs, 'action': 'fly'})
        self.assertEqual((status, said['error']), (400, 'A deck can be asked to: take, '
                                                        'hand-over.'))
        status, shown = self.as_blake('POST', '/api/drive', {'path': theirs,
                                                             'action': 'hand-over'})
        self.assertEqual((status, shown['driver']), (200, None))

    def test_a_deck_is_published_and_its_revisions_listed_on_the_page(self):
        with self.be(self.alex):
            path = self.started()
            made = self.post('publish', {'path': path})
            self.assertEqual((made['revision'], made['ready'], made['shared']), (1, False, True))
            listed = self.get('published')['published']
        self.assertEqual([(entry['id'], entry['revision']) for entry in listed],
                         [('rolling-restarts', 1)])
        self.assertEqual(self.tags(), ['presentations/rolling-restarts/r1'])

    def test_a_deck_is_deleted_on_the_page_and_the_deletion_shared(self):
        with self.be(self.alex):
            path = self.started()
            gone = self.post('delete', {'path': path, 'title': 'Rolling restarts'})
        self.assertEqual((gone['deleted'], gone['shared']), (True, True))
        self.assertIn('Rolling restarts: Alex deletes this deck', self.shared()[0])

    def test_a_deck_is_brought_in_on_the_page_and_taken(self):
        path = Path(self.shared_deck())
        outside = self.base / 'outside' / 'restarts'
        shutil.copytree(path, outside, ignore=shutil.ignore_patterns('work', 'sources'))
        with self.be(self.blake):
            home.remember(outside, 'Rolling restarts')
        status, made = self.as_blake('POST', '/api/bring', {'path': str(outside)})
        self.assertEqual((status, made['id']), (200, 'rolling-restarts-2'))
        status, run = self.as_blake('GET', '/api/run?' + urlencode({'path': made['path']}))
        self.assertEqual((run['driver']['name'], run['gate']['name']), ('Blake', 'gate:build'))

    def test_nothing_is_told_through_the_computer_while_a_page_is_open(self):
        with self.be(self.alex):
            settings.save(replace(settings.load(), notify=True))
            self.started()
            self.get('decks')
            self.assertEqual(self.engine.tell(), [])
            with mock.patch.object(engines, 'PAGE_OPEN', 0):
                self.assertEqual(self.engine.tell(), ['Rolling restarts'])
        self.assertEqual(self.notifier.sent, ['Rolling restarts'])


class WireCase(StudioCase):
    """The runner's server on a port the system chose, serving a page of the test's own."""

    def setUp(self):
        super().setUp()
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.page_dir = Path(holder.name)
        for name in ('index.html', 'app.js', 'markdown.js', 'style.css'):
            (self.page_dir / name).write_text(f'/* {name} */\n', encoding='utf-8')
        for patcher in (mock.patch.object(computer, 'run', never),
                        mock.patch.object(computer, 'reach', never),
                        mock.patch.object(server, 'PAGE_DIR', self.page_dir)):
            patcher.start()
            self.addCleanup(patcher.stop)
        try:
            self.server = page.Studio(self.engine)
        except PermissionError as refused:
            self.skipTest(f'This environment does not allow listening on a local port: {refused}')
        self.addCleanup(self.server.stop)
        self.server.start()
        self.origin = f'http://127.0.0.1:{self.server.port}'

    def ask(self, target: str, sent=None, method: str | None = None, token: bool = True,
            **headers):
        headers = {name.replace('_', '-'): value for name, value in headers.items()}
        if token:
            headers[server.TOKEN_HEADER] = self.server.token
        body = None
        if sent is not None:
            body = sent if isinstance(sent, bytes) else json.dumps(sent).encode()
            headers = {'Origin': self.origin, 'Content-Type': 'application/json', **headers}
        request = urllib.request.Request(self.origin + target, data=body, headers=headers,
                                         method=method or ('POST' if body else 'GET'))
        try:
            with DIRECT.open(request, timeout=30) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as refused:
            with refused:
                return refused.code, refused.headers, refused.read()


class WireTests(WireCase):
    def test_the_page_and_the_runner_are_served_together(self):
        status, headers, body = self.ask('/', token=False)
        self.assertEqual((status, headers.get_content_type()), (200, 'text/html'))
        self.assertEqual(body, (self.page_dir / 'index.html').read_bytes())
        status, headers, body = self.ask('/api/capabilities')
        self.assertEqual((status, json.loads(body)), (200, {'runner': True,
                                                            'version': VERSION,
                                                            'install': None}))
        self.assertEqual(headers['Content-Security-Policy'],
                         "default-src 'self'; img-src 'self' blob:")
        self.assertEqual(self.ask('/api/capabilities', token=False)[0], 403)
        self.assertTrue(self.server.url.endswith(f'#token={self.server.token}'))

    def test_a_deck_is_started_decided_pictured_and_downloaded_over_the_wire(self):
        status, _, body = self.ask('/api/decks', {'form': {**FORM, 'flow': 'desk'}})
        self.assertEqual(status, 200, body)
        path = json.loads(body)['path']
        query = urlencode({'path': path})
        run = json.loads(self.ask(f'/api/run?{query}')[2])
        self.assertEqual(run['gate']['name'], 'gate:build')
        status, headers, picture = self.ask('/api/slide?' + urlencode(
            {'path': path, 'kind': 'build', 'number': 1}))
        self.assertEqual((status, headers.get_content_type()), (200, 'image/png'))
        self.assertTrue(picture.startswith(b'\x89PNG'))
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        status, _, body = self.ask('/api/desk-deliver', {
            'path': path, 'expected': run['desk']['expected'],
            'blockers_seen': run['desk']['blockers_seen']})
        self.assertEqual(status, 200, body)
        status, headers, deck = self.ask(f'/api/download?{query}')
        self.assertEqual((status, headers.get_content_type()), (200, page.PPTX))
        self.assertEqual(headers['Content-Disposition'],
                         'attachment; filename="rolling-restarts.pptx"')
        self.assertEqual(headers['Content-Security-Policy'],
                         "default-src 'self'; img-src 'self' blob:")
        self.assertTrue(deck.startswith(b'PK\x03\x04'))

    def test_something_that_cannot_be_done_is_answered_with_a_sentence_and_409(self):
        path = str(self.start())
        status, _, body = self.ask('/api/run', {'path': path, 'action': 'retry'})
        self.assertEqual((status, json.loads(body)), (409, {
            'error': 'Nothing here failed, so there is nothing to try again.'}))

    def test_a_decks_form_is_the_only_long_body_and_only_with_the_key(self):
        large = os.urandom(300_000)
        sent = {'form': {**FORM, 'flow': 'desk', 'route': 'document',
                         'source': {'kind': 'upload', 'name': 'notes.md'}},
                'uploads': {'notes.md': encoded(NOTES + large.hex().encode())}}
        self.assertGreater(len(json.dumps(sent)), server.BODY_LIMIT)
        for label, expect, options in (
                ('no key', 403, {'token': False}),
                ('another origin', 403, {'Origin': 'http://example.com'}),
                ('a form', 415, {'Content_Type': 'application/x-www-form-urlencoded'}),
                ('another host', 403, {'Host': 'example.com'})):
            with self.subTest(label):
                try:
                    status, _, body = self.ask('/api/decks', sent, **options)
                except urllib.error.URLError as reset:
                    self.assertIsInstance(reset.reason, (ConnectionResetError, BrokenPipeError))
                    continue
                self.assertEqual(status, expect, body)
        self.assertEqual(self.engine.every(), [])
        status, _, body = self.ask('/api/decks', sent)
        self.assertEqual(status, 200, body[:300])
        path = json.loads(body)['path']
        for target in ('/api/answer', '/api/decide', '/api/run', '/api/setup'):
            limit = 512_000 if target == '/api/decide' else 64_000
            try:
                status, _, body = self.ask(target, {'path': path, 'id': 'x' * (limit + 1000)})
            except urllib.error.URLError as reset:
                self.assertIsInstance(reset.reason, (ConnectionResetError, BrokenPipeError),
                                      target)
                continue
            self.assertEqual((status, json.loads(body)['error']), (413, 'A change is at most '
                             f'{limit:,} bytes, with its length stated.'), target)

    def test_stopping_the_server_ends_the_engine(self):
        self.server.stop()
        self.assertTrue(self.engine._closing)


class LiveWireTests(WireCase):
    """The whole of it as the runner serves it: threads of its own, and a real connection."""

    BACKGROUND = True

    def run_of(self, path: str) -> dict:
        return json.loads(self.ask('/api/run?' + urlencode({'path': path}))[2])

    def until(self, path: str, check, seconds: float = 60) -> dict:
        deadline, run = time.monotonic() + seconds, None
        while time.monotonic() < deadline:
            run = self.run_of(path)
            if check(run):
                return run
            time.sleep(0.05)
        self.fail(f'It did not happen in time: {run}')

    def test_a_deck_goes_from_the_form_to_finished_on_the_page(self):
        status, _, body = self.ask('/api/decks', {'form': {**FORM, 'flow': 'desk'}})
        self.assertEqual(status, 200, body)
        path = json.loads(body)['path']
        run = self.until(path, lambda run: run['state'] == 'waiting'
                         and (run['gate'] or {}).get('name') == 'gate:build'
                         and run['desk']['arrived'])
        status, _, body = self.ask('/api/desk-deliver', {
            'path': path, 'expected': run['desk']['expected'],
            'blockers_seen': run['desk']['blockers_seen']})
        self.assertEqual(status, 200, body)
        done = self.until(path, lambda run: run['state'] == 'finished')
        self.assertTrue(done['deliver']['url'].startswith('https://'))
        self.until(path, lambda run: self.git('status', '--porcelain') == '')


class GoogleSignInTests(unittest.TestCase):
    """Status says whether Google is signed in, from this computer's own gcloud settings."""

    def checked(self, account: str | None) -> dict:
        def run(command):
            if command[0] == 'gcloud':
                if account is None:
                    return {'found': False, 'ok': False, 'output': ''}
                if command == computer.COMMANDS['gcloud-account']:
                    return {'found': True, 'ok': True, 'output': account}
                return {'found': True, 'ok': True, 'output': 'Google Cloud SDK 500.0.0'}
            return {'found': True, 'ok': True, 'output': '1.0.0'}
        with mock.patch.object(computer, 'run', run), \
                mock.patch.object(computer, 'reach', lambda host: None):
            found = computer.check(google=True)
        return next(entry for entry in found['items'] if entry['id'] == 'gcloud')

    def test_the_account_is_asked_of_this_computer_only(self):
        self.assertEqual(computer.COMMANDS['gcloud-account'],
                         ('gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                          '--format=value(account)'))

    def test_a_signed_in_account_is_named(self):
        gcloud = self.checked('ana@example.com')
        self.assertEqual(gcloud['state'], 'ok')
        self.assertIn(computer.fact('Signed in', 'ok', 'ana@example.com'), gcloud['facts'])

    def test_no_account_says_how_to_sign_in(self):
        gcloud = self.checked('')
        self.assertEqual(gcloud['state'], 'problem')
        self.assertIn(computer.fact('Signed in', 'problem', 'not signed in'), gcloud['facts'])
        self.assertEqual(gcloud['fix'], 'Not signed in. In a terminal, run `gcloud auth login '
                         '--enable-gdrive-access`, then check this computer again.')

    def test_no_gcloud_asks_nothing_more(self):
        gcloud = self.checked(None)
        self.assertEqual(gcloud['state'], 'missing')
        self.assertEqual([entry['label'] for entry in gcloud['facts']], ['Installed'])


if __name__ == '__main__':
    unittest.main()


class ResearchPriceTests(PageCase):
    def test_the_research_gate_prices_a_change(self):
        path = Path(self.started(research=True))
        record = self.engine._load(path)
        # The research has run; nothing after it is made yet, as at the research's own stop.
        record['steps'] = {name: entry for name, entry in record['steps'].items()
                           if name in ('intake-source', 'research-plan')}
        record['research_contract'] = {'schema': 2}
        for name, seconds, dollars in [('research:author-1', 1800, 6), ('research:review-1', 1080, 3.8)]:
            record['steps'][name] = {'tries': [dict(started_at='2026-10-22T10:00:00Z', seconds=seconds, dollars=dollars)]}
        record['steps']['outline'] = {'done': True}
        folder = path / '.studio-research/.harness-research'; folder.mkdir(parents=True, exist_ok=True)
        (folder / 'synthesis.json').write_text('{}')
        shown = self.engine._show_research(path, record)
        self.assertIn('Its last try took 48 minutes and $9.80.', shown['research_price']['words'])
        self.assertTrue(shown['research_price']['words'].endswith('Then it makes again: the outline.'))
        record['steps']['look-preview'] = {'done': True}
        self.assertTrue(self.engine._show_research(path, record)['research_price']['words'].endswith('Then it makes again: the outline and the look samples.'))


@unittest.skipUnless(os.environ.get('STUDIO_TEST_RESEARCH_RUNTIME'), 'Use the pinned disposable helper.')
class SharedResearchPageTests(PageCase):
    def test_shared_selected_sources_reach_the_real_start_endpoint_and_retry_is_idempotent(self):
        from runner import research
        self.research=research.Research(Path(os.environ['STUDIO_TEST_RESEARCH_RUNTIME']))
        source=self.post('research-sources',{'action':'create'})
        source=self.post('research-sources',{'action':'capture','id':source['id'],'expected':source['revision'],
            'kind':'text','text':'Synthetic reference for a new presentation.'})
        sent={'form':{**FORM,'flow':'desk','research':True,'research_from':{'documents':True,'sites':[],'web':False}},
              'uploads':{},'research_inputs':{'id':source['id'],'expected':source['revision']}}
        with mock.patch.object(self.engine,'wake'):
            first=self.post('decks',sent)
            second=self.post('decks',sent)
        self.assertEqual(first,second)
        self.assertEqual(self.engine._load(Path(first['path']))['form']['research_from'],{'documents':True,'sites':[],'web':False})



class PollAfterSaveTests(PageCase):
    """A save through the page is seen by the very next poll, although the idle cooldown
    has not passed, and a plain read leaves the cooldown as it was. Counted, never timed."""

    def walked(self):
        for _ in range(50):
            found = self.get('updates')
            if found['complete']:
                return found
        self.fail('The poll never finished its walk')

    def test_a_save_through_the_page_shows_at_the_next_poll(self):
        first = self.walked()
        self.assertFalse(first['active'])
        resting = {**first, 'complete': False, 'cached': True}
        self.assertEqual(self.get('updates'), resting)   # inside the cooldown: no walk
        self.get('setup')                                # plain reads change nothing
        self.get('capabilities')
        self.answer('GET', '/api/research-note?path=nowhere&id=none')
        self.assertEqual(self.get('updates'), resting)
        self.post('setup', {'limits': {'parallel': 3}})
        after = self.get('updates')
        self.assertTrue(after['complete'], 'The save made the next poll walk')
        self.assertNotEqual(after['revision'], first['revision'])
        self.assertEqual(self.get('updates'), {**after, 'complete': False, 'cached': True})

    def test_a_refused_save_still_makes_the_next_poll_walk(self):
        first = self.walked()
        self.post('setup', {'look_for_updates': 'yes'}, 400)
        again = self.get('updates')
        self.assertTrue(again['complete'])
        self.assertEqual(again['revision'], first['revision'])
