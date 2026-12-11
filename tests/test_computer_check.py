"""The look at this computer opens no connection for an assistant that is not installed
(GitHub issue #565).

Every command and connection here is a stand-in: nothing is run and no service is reached.
What is asked is counted, never timed.
"""
import itertools
import ssl
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from studio_core import computer_check, reachability  # noqa: E402

NAME = 'computer_check_example'
SAID = {'claude': '2.1.0 (Claude Code)', 'codex': 'codex-cli 0.48.0',
        'codex-sign-in': 'Logged in using ChatGPT', 'node': 'v22.3.0',
        'gcloud': 'Google Cloud SDK 501.0.0', 'gcloud-account': 'ana@example.com',
        'pandoc': 'pandoc 3.5'}
MISSING = {'found': False, 'ok': False, 'output': ''}


class GatedProbeTests(unittest.TestCase):
    def setUp(self):
        self.computer = computer_check.for_product(
            NAME, 'Example Studio', {'harness-slides': 'Without it no deck is built.'},
            'Install pandoc to read Word documents.')
        self.addCleanup(sys.modules.pop, NAME, None)
        self.names = {command: key for key, command in self.computer.COMMANDS.items()}

    def looked(self, answers: dict, unreachable=()) -> dict:
        """Look at a computer whose tools answer `answers` (a missing key is a missing tool),
        recording every command run and every service tried."""
        self.ran, self.reached = [], []

        def run(command):
            self.ran.append(self.names[command])
            return answers.get(self.names[command], MISSING)

        def reach(host):
            self.reached.append(host)
            return 'it did not answer in time' if host in unreachable else None

        with mock.patch.object(self.computer, 'run', run), \
                mock.patch.object(self.computer, 'reach', reach):
            found = self.computer.check(Path('/nowhere/home'), google=True)
        return {entry['id']: entry for entry in found['items']} | {'': {
            key: found[key] for key in ('ready', 'assistants', 'wrong')}}

    def answers(self, *missing, failing=()):
        return {key: {'found': True, 'ok': key not in failing, 'output': said}
                for key, said in SAID.items() if key.split('-')[0] not in missing}

    def test_every_tool_installed_is_asked_everything_as_before(self):
        self.looked(self.answers())
        self.assertEqual(sorted(self.ran), sorted(self.computer.COMMANDS))
        self.assertEqual(sorted(self.reached), sorted(self.computer.SERVICE.values()))

    def test_the_service_of_an_assistant_that_is_not_there_is_not_tried(self):
        # Before: all 3 connections, whatever was installed.
        every = ['api.anthropic.com', 'api.openai.com', 'chatgpt.com']
        for missing, services in ((('codex',), every[:1]), (('claude',), every[1:]),
                                  (('gcloud',), every), (('claude', 'codex'), [])):
            with self.subTest(missing=missing):
                self.looked(self.answers(*missing))
                self.assertEqual(sorted(self.reached), services)
                # Each command is still run, once: one that is not there fails at once.
                self.assertEqual(sorted(self.ran), sorted(self.computer.COMMANDS))

    def test_an_assistant_that_is_there_but_does_not_answer_has_its_service_tried(self):
        found = self.looked(self.answers(failing=('codex',)), unreachable=('chatgpt.com',))
        self.assertEqual(sorted(self.reached), ['api.anthropic.com', 'api.openai.com', 'chatgpt.com'])
        self.assertEqual(found['codex']['facts'][2], self.computer.fact(
            'Reachable from this network', 'problem', 'chatgpt.com: it did not answer in time'))

    def test_what_is_said_of_each_tool_is_what_was_said_when_everything_was_asked(self):
        # Each line depends on its own tool alone, so with a tool missing every other line
        # is the line of the computer that has everything, and its own is the missing one.
        whole = self.looked(self.answers(), unreachable=('chatgpt.com',))
        gone = {
            'claude': self.computer.item('claude', 'Claude Code', 'missing', [
                self.computer.fact('Installed', 'problem', 'not found')],
                'Install Claude Code, then run `claude` in a terminal and follow its sign-in.'),
            'codex': self.computer.item('codex', 'Codex', 'missing', [
                self.computer.fact('Installed', 'problem', 'not found')],
                'Install Codex, then run `codex login` in a terminal.'),
            'gcloud': self.computer.item('gcloud', 'Google Cloud CLI', 'missing', [
                self.computer.fact('Installed', 'problem', 'not found')],
                'Install the Google Cloud CLI, then run `gcloud auth login '
                '--enable-gdrive-access`. It is used only for Google Docs and Google Slides.'),
        }
        for count in range(len(gone) + 1):
            for missing in itertools.combinations(gone, count):
                with self.subTest(missing=missing):
                    found = self.looked(self.answers(*missing), unreachable=('chatgpt.com',))
                    summary = found.pop('')
                    for ident, entry in found.items():
                        self.assertEqual(entry, gone[ident] if ident in missing else whole[ident])
                    self.assertEqual(summary['assistants'],
                                     [] if 'claude' in missing else ['Claude Code'])
                    self.assertEqual('Google Cloud CLI' in summary['wrong'], 'gcloud' in missing)


class ReachTests(unittest.TestCase):
    """`reach` is the shared look at a service (studio_core.reachability), in the computer
    check's own words. Every connection and proxy here is a stand-in."""

    def setUp(self):
        self.computer = computer_check.for_product(
            NAME, 'Example Studio', {}, 'Install pandoc to read Word documents.')
        self.addCleanup(sys.modules.pop, NAME, None)

    def reach(self, connect=None, wrap=None, proxies=None):
        context = mock.Mock()
        if wrap:
            context.wrap_socket.side_effect = wrap
        with mock.patch.object(reachability.urllib.request, 'getproxies',
                               return_value=proxies or {}), \
                mock.patch.object(reachability.urllib.request, 'proxy_bypass', return_value=False), \
                mock.patch.object(reachability.socket, 'create_connection',
                                  side_effect=connect) as opened, \
                mock.patch.object(reachability.ssl, 'create_default_context',
                                  return_value=context):
            return self.computer.reach('service.example.com'), opened

    def test_a_service_that_opens_is_reachable(self):
        said, opened = self.reach()
        self.assertIsNone(said)
        self.assertEqual(opened.call_args.args, (('service.example.com', 443),))
        self.assertEqual(opened.call_args.kwargs, {'timeout': self.computer.TIMEOUT})

    def test_each_way_it_fails_is_said_as_before(self):
        failure = ssl.SSLCertVerificationError('certificate verify failed')
        failure.verify_message = 'self-signed certificate in certificate chain'
        self.assertEqual(self.reach(wrap=failure)[0],
                         'something on this network answers in its place, so the connection '
                         'cannot be trusted')
        self.assertEqual(self.reach(connect=TimeoutError('timed out'))[0],
                         'it did not answer in time')
        self.assertEqual(self.reach(connect=ConnectionRefusedError(61, 'refused'))[0],
                         'the connection failed (ConnectionRefusedError)')
        self.assertEqual(self.reach(connect=OSError('Network is unreachable'))[0],
                         'the connection failed (OSError)')

    def test_a_look_with_no_answer_in_time_is_said_so_within_the_limit(self):
        with mock.patch.object(self.computer, 'TIMEOUT', 0.2):
            said, _ = self.reach(connect=lambda *args, **named: time.sleep(2))
        self.assertEqual(said, 'it did not answer in time')

    def test_it_goes_through_this_computer_s_proxy(self):
        link = mock.Mock()
        link.connect.side_effect = OSError('Tunnel connection failed: 403 Forbidden')
        with mock.patch.object(reachability.http.client, 'HTTPSConnection',
                               return_value=link) as made:
            said, opened = self.reach(proxies={'https': 'http://proxy.example.invalid:3128'})
        self.assertEqual(said, 'the connection failed (OSError)')
        self.assertEqual(made.call_args.args, ('proxy.example.invalid', 3128))
        link.set_tunnel.assert_called_once_with('service.example.com', 443, headers={})
        opened.assert_not_called()


if __name__ == '__main__':
    unittest.main()
