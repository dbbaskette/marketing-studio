import contextlib
import io
import json
import os
from pathlib import Path
import socket
import stat
import tempfile
import threading
import unittest
from unittest import mock

from marketing_studio import cli, control
from marketing_studio.errors import WorkspaceError


def unix_sockets():
    with tempfile.TemporaryDirectory() as folder, socket.socket(socket.AF_UNIX) as probe:
        try:
            probe.bind(str(Path(folder) / 'probe.sock'))
            return True
        except OSError:
            return False


UNIX = unix_sockets()


class Terminal(io.StringIO):
    def isatty(self):
        return True


class FakeDesk:
    """Stands in for the home server: binds nothing and returns from serve at once."""
    made = []

    def __init__(self, port=0, page=None):
        self.port = 43210
        self.address = f'http://127.0.0.1:{self.port}/'
        self.url = self.address + '#token=' + 'k' * 43
        self.served = self.stopped = False
        FakeDesk.made.append(self)

    def serve(self):
        self.served = True

    def stop(self):
        self.stopped = True


class Disposable(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='marketing-cli-')
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name) / 'data'
        self.data.mkdir()
        patcher = mock.patch.dict(os.environ, {'MARKETING_STUDIO_DATA': str(self.data),
                                               'STUDIOS_CONFIG': str(self.data / 'config.json')})
        patcher.start()
        self.addCleanup(patcher.stop)


class CliTests(Disposable):
    def test_status_and_doctor_are_offline(self):
        with mock.patch.object(cli.server, 'show', side_effect=AssertionError('Opened browser')):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(cli.main(['status', '--json']), 0)
            self.assertFalse(json.loads(output.getvalue())['setup_complete'])
            with mock.patch.object(cli.computer, 'check', return_value={'ready': True, 'items': []}), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(['doctor']), 0)

    def test_status_shows_paths_versions_and_checkout_copies(self):
        root = Path(self.tmp.name)
        (root / 'repository/.git').mkdir(parents=True)
        checkout = root / 'repository/studios/training'
        (checkout / 'runner').mkdir(parents=True)
        (checkout / 'runner/studio.py').write_text('# fixture')
        (checkout / 'VERSION').write_text('7.6.5\n')
        cli.state.save({'schema': 1, 'done': False,
                        'paths': {'training': str(checkout), 'blog': str(root / 'missing'),
                                  'presentation': str(root / 'missing')}})
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(cli.main(['status']), 0)
        printed = output.getvalue()
        self.assertIn('Training Studio 7.6.5: ' + str(checkout.resolve()), printed)
        self.assertIn('checkout', printed.split('Training Studio', 1)[1].splitlines()[0])
        self.assertIn('Blog Studio: not installed', printed)
        self.assertIn('Git checkout', printed)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(cli.main(['status', '--json']), 0)
        found = json.loads(output.getvalue())
        self.assertEqual(found['version'], (cli.ROOT / 'VERSION').read_text().strip())
        training = [row for row in found['studios'] if row['id'] == 'training'][0]
        self.assertEqual((training['version'], training['checkout']), ('7.6.5', True))

    def test_help_uses_simple_commands(self):
        output = cli.parser().format_help()
        for name in ('open', 'setup', 'doctor', 'status', 'update'):
            self.assertIn(name, output)
        self.assertEqual(cli.parser().parse_args(['open', 'presentation']).studio, 'presentation')

    def test_repeated_open_reuses_private_control(self):
        actions = []
        ipc = control.Control(self.data, actions.append)
        self.addCleanup(ipc.close)
        output = io.StringIO()
        with contextlib.redirect_stdout(output), mock.patch.object(cli, 'singleton', side_effect=AssertionError('Started another server')):
            self.assertEqual(cli.main(['open', 'presentation']), 0)
            self.assertEqual(cli.main(['setup']), 0)
        self.assertEqual(actions, [{'command': 'open', 'studio': 'presentation'},
                                   {'command': 'setup', 'studio': None}])
        self.assertEqual(ipc.path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('token', output.getvalue())

    def test_running_home_links_reuse_control_and_keep_private_output_terminal_only(self):
        found = {'pid': 123, 'port': 43210, 'url': 'http://127.0.0.1:43210/#token=private-local',
                 'phone': 'http://192.168.1.9:43210/#token=private-phone', 'lan': '192.168.1.9', 'studios': []}
        actions = []
        def handle(action):
            actions.append(action)
            return found if action['command'] == 'state' else {'opened': True}
        ipc = control.Control(self.data, handle);self.addCleanup(ipc.close)
        with mock.patch.object(cli, 'singleton', side_effect=AssertionError('Started another home')), \
                mock.patch.object(cli.server, 'show', return_value=True) as show, \
                mock.patch.object(cli.network, 'discover_address', side_effect=AssertionError('Rediscovered LAN')):
            terminal = Terminal()
            with contextlib.redirect_stdout(terminal):
                self.assertEqual(cli.main(['open', '--no-open']), 0)
            self.assertIn(found['url'], terminal.getvalue());self.assertIn(found['phone'], terminal.getvalue())
            show.assert_not_called()
            for options in (['--no-open'], ['--no-open', '--json'], ['--lan', '--json']):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(cli.main(['open', *options]), 0)
                self.assertNotIn('private-', output.getvalue())
                self.assertEqual(json.loads(output.getvalue())['address'], found['url'].split('#')[0])
            terminal = Terminal()
            with contextlib.redirect_stdout(terminal):self.assertEqual(cli.main(['open', '--lan']), 0)
            show.assert_called_with(found['phone'])
            self.assertTrue(all(a['command'] == 'state' for a in actions))

    def test_running_home_without_phone_access_refuses_lan_without_starting(self):
        found = {'port': 43210, 'url': 'http://127.0.0.1:43210/#token=private', 'phone': None, 'lan': None}
        ipc = control.Control(self.data, lambda _: found);self.addCleanup(ipc.close)
        error = io.StringIO()
        with contextlib.redirect_stderr(error), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(cli, 'singleton', side_effect=AssertionError('Started another home')), \
                mock.patch.object(cli.server, 'show', side_effect=AssertionError('Opened a browser')):
            self.assertEqual(cli.main(['open', '--lan']), 2)
        self.assertIn('restart --all --lan', error.getvalue())
        self.assertNotIn('private', error.getvalue())

    def test_control_refuses_unknown_commands_and_unmanaged_paths(self):
        ipc = control.Control(self.data, lambda _: self.fail('Called action'))
        self.addCleanup(ipc.close)
        self.assertIn('error', control.request(self.data, {'command': 'erase'}))
        other = Path(self.tmp.name) / 'other'
        other.mkdir()
        (other / 'control.sock').write_text('keep this file')
        with self.assertRaises(OSError):
            control.Control(other, lambda _: None)
        self.assertEqual((other / 'control.sock').read_text(), 'keep this file')

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_control_accepts_the_running_commands_and_validates_them(self):
        seen = []

        def handle(action):
            seen.append(action)
            return {'answered': action['command']}
        ipc = control.Control(self.data, handle, shutdown=lambda: None)
        self.addCleanup(ipc.close)
        good = ({'command': 'state'}, {'command': 'start', 'studio': 'blog'},
                {'command': 'stop', 'studio': 'training', 'force': True},
                {'command': 'stop', 'studio': 'presentation', 'force': False},
                {'command': 'shutdown'}, {'command': 'open', 'studio': None})
        for action in good:
            self.assertEqual(control.request(self.data, action), {'answered': action['command']})
        bad = ({'command': 'erase'}, {'command': 'stop', 'studio': 'video'},
               {'command': 'stop', 'studio': 'blog', 'force': 'yes'},
               {'command': 'start', 'studio': 'blog', 'extra': 1}, ['state'], 'state')
        for action in bad:
            self.assertIn('error', control.request(self.data, action))
        self.assertEqual(seen, list(good))

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_shutdown_replies_before_stopping(self):
        replied = threading.Event()
        order = []

        def shutdown():
            order.append('reply received first' if replied.wait(5) else 'stopped before replying')
        ipc = control.Control(self.data, lambda action: {'stopping': True}, shutdown=shutdown)
        self.addCleanup(ipc.close)
        self.assertEqual(control.request(self.data, {'command': 'shutdown'}), {'stopping': True})
        replied.set()
        ipc.thread.join(timeout=0)
        for _ in range(100):
            if order:
                break
            threading.Event().wait(.05)
        self.assertEqual(order, ['reply received first'])

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_failed_shutdown_keeps_running(self):
        called = []
        ipc = control.Control(self.data, lambda action: {'error': 'Not now.'}, shutdown=lambda: called.append(1))
        self.addCleanup(ipc.close)
        self.assertEqual(control.request(self.data, {'command': 'shutdown'}), {'error': 'Not now.'})
        self.assertEqual(called, [])

    def slow_start(self):
        """A handler whose start waits until released, and that answers state at once."""
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def handle(action):
            if action['command'] == 'start':
                entered.set()
                release.wait(30)
                return {'started': True}
            return {'answered': action['command']}
        return handle, entered, release

    def in_background(self, action):
        replies = []
        sender = threading.Thread(target=lambda: replies.append(control.request(self.data, action)), daemon=True)
        sender.start()
        self.addCleanup(sender.join, 5)
        return sender, replies

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_status_answers_while_a_start_is_slow(self):
        handle, entered, release = self.slow_start()
        ipc = control.Control(self.data, handle, shutdown=lambda: None)
        self.addCleanup(ipc.close)
        sender, replies = self.in_background({'command': 'start', 'studio': 'training'})
        self.assertTrue(entered.wait(5))
        self.assertEqual(control.request(self.data, {'command': 'state'}), {'answered': 'state'})
        self.assertTrue(sender.is_alive(), 'The start was still in hand when state answered')
        self.assertEqual(replies, [])
        release.set()
        sender.join(5)
        self.assertEqual(replies, [{'started': True}])

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_a_full_pool_answers_busy_and_drops_nothing(self):
        handle, entered, release = self.slow_start()
        with mock.patch.object(control, 'WORKERS', 1):
            ipc = control.Control(self.data, handle, shutdown=lambda: None)
        self.addCleanup(ipc.close)
        sender, replies = self.in_background({'command': 'start', 'studio': 'training'})
        self.assertTrue(entered.wait(5))
        with mock.patch.object(control, 'BUSY_WAIT', .05):
            self.assertEqual(control.request(self.data, {'command': 'state'}), {'error': control.BUSY})
        release.set()
        sender.join(5)
        self.assertEqual(replies, [{'started': True}])
        # Its worker is free again; a command arriving as it is freed waits for it briefly.
        self.assertEqual(control.request(self.data, {'command': 'state'}), {'answered': 'state'})

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_when_every_worker_and_wait_is_taken_accepting_goes_on(self):
        handle, entered, release = self.slow_start()
        with mock.patch.object(control, 'WORKERS', 1), mock.patch.object(control, 'WAITING', 1):
            ipc = control.Control(self.data, handle, shutdown=lambda: None)
        self.addCleanup(ipc.close)
        with mock.patch.object(control, 'BUSY_WAIT', 30):
            starting, started = self.in_background({'command': 'start', 'studio': 'training'})
            self.assertTrue(entered.wait(5))
            waiting, waited = self.in_background({'command': 'state'})
            # The second command holds the only place to wait for a worker.
            for _ in range(200):
                if ipc.waiting._value == 0:
                    break
                threading.Event().wait(.02)
            self.assertEqual(ipc.waiting._value, 0)
            # A third is answered at once by the accepting thread, without being waited on.
            self.assertEqual(control.request(self.data, {'command': 'state'}), {'error': control.BUSY})
            self.assertTrue(waiting.is_alive(), 'The waiting command was still waiting')
            release.set()
            starting.join(5)
            waiting.join(5)
        self.assertEqual((started, waited), ([{'started': True}], [{'answered': 'state'}]))
        self.assertEqual(control.request(self.data, {'command': 'state'}), {'answered': 'state'})

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_a_long_state_reply_is_read_whole(self):
        # GitHub issue #567: a reply past 4 KB was cut, and then could not be read.
        long = {'studios': [{'id': 'training', 'jobs': ['synthetic job ' + 'x' * 200] * 100}]}
        self.assertGreater(len(json.dumps(long)), 4096)
        ipc = control.Control(self.data, lambda action: long, shutdown=lambda: None)
        self.addCleanup(ipc.close)
        self.assertEqual(control.request(self.data, {'command': 'state'}), long)
        with mock.patch.object(control, 'REPLY_LIMIT', 4096), \
                self.assertRaisesRegex(ValueError, 'more than this command can read'):
            control.request(self.data, {'command': 'state'})

    @unittest.skipUnless(UNIX, 'Local sockets are not permitted here.')
    def test_the_control_socket_is_private_from_the_moment_it_is_made(self):
        # GitHub issue #567: it was made with the usual mask, then narrowed. With the
        # narrowing left out, it must still be the person's own.
        before = os.umask(0o022)
        self.addCleanup(os.umask, before)
        with mock.patch.object(control.Path, 'chmod'):
            ipc = control.Control(self.data, lambda _: None)
        self.addCleanup(ipc.close)
        self.assertEqual(stat.S_IMODE(ipc.path.lstat().st_mode) & 0o077, 0)
        mask = os.umask(0o022)
        self.assertEqual(mask, 0o022, 'the mask every other file is made with was left changed')

    def test_a_refused_connection_is_tried_again_before_saying_none_runs(self):
        tries = []

        class Refusing:
            def __init__(self, *args):
                tries.append(self)

            def settimeout(self, value):
                pass

            def connect(self, path):
                raise ConnectionRefusedError

            def close(self):
                pass
        with mock.patch.object(control.socket, 'socket', Refusing), \
                mock.patch.object(control.time, 'sleep'):
            self.assertIsNone(control.connected(self.data / 'control.sock'))
        self.assertEqual(len(tries), 3)

    def test_long_data_root_has_private_short_socket_path(self):
        long = self.data / ('long' * 50)
        long.mkdir()
        ipc = control.Control(long, lambda _: None)
        self.addCleanup(ipc.close)
        self.assertLess(len(os.fsencode(ipc.path)), 100)
        self.assertEqual(control.request(long, {'command': 'open'}), {'opened': True})

    def test_installer_commands_forward_explicit_selection(self):
        with mock.patch.object(cli.subprocess, 'call', return_value=0) as call:
            self.assertEqual(cli.main(['install', '--studios', 'blog', '--yes', '--companions', 'skip']), 0)
        command = call.call_args.args[0]
        self.assertIn('--yes', command)
        self.assertEqual(command[command.index('--studios') + 1], 'blog')


class HomeServerTests(Disposable):
    """A failed first open is reported; the home server keeps serving."""

    def setUp(self):
        super().setUp()
        FakeDesk.made.clear()
        for target, name, value in ((cli.server, 'Desk', FakeDesk),
                                    (cli.server, 'show', mock.Mock(return_value=False)),
                                    (cli.signal, 'signal', mock.Mock()),
                                    (cli.control, 'Control', mock.Mock())):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_home(self, arguments, output):
        errors = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = cli.main(arguments)
        return code, output.getvalue() + errors.getvalue()

    def test_browser_that_cannot_open_keeps_serving_with_private_link(self):
        code, printed = self.run_home([], Terminal())
        desk = FakeDesk.made[-1]
        self.assertEqual(code, 0)
        self.assertTrue(desk.served)
        self.assertTrue(desk.stopped)
        problem = printed.index('A browser could not be opened')
        self.assertIn(desk.url, printed[problem:])

    def test_refused_first_studio_open_keeps_serving(self):
        launcher = mock.Mock()
        launcher.clean_orphans.return_value = []
        launcher.open.side_effect = WorkspaceError('Training Studio stopped before opening.')
        with mock.patch.object(cli, 'Launcher', return_value=launcher), \
                mock.patch.object(cli.Home, 'configured', return_value=True):
            code, printed = self.run_home(['open', 'training'], Terminal())
        desk = FakeDesk.made[-1]
        self.assertEqual(code, 0)
        self.assertTrue(desk.served)
        problem = printed.index('Training Studio stopped before opening.')
        self.assertIn(desk.url, printed[problem:])
        launcher.close.assert_called_once_with()

    def test_the_first_studio_is_told_the_home_port(self):
        launcher = mock.Mock()
        launcher.clean_orphans.return_value = []
        launcher.home_port = None
        seen = []

        def opened(*_):
            seen.append(launcher.home_port)
            raise WorkspaceError('Training Studio stopped before opening.')
        launcher.open.side_effect = opened
        with mock.patch.object(cli, 'Launcher', return_value=launcher), \
                mock.patch.object(cli.Home, 'configured', return_value=True):
            self.run_home(['open', 'training'], Terminal())
        self.assertEqual(seen, [FakeDesk.made[-1].port])

    def test_a_second_stop_signal_cannot_interrupt_closing(self):
        # GitHub issue #567: Ctrl-C twice left the sockets, bridges and studios half closed.
        launcher = mock.Mock()
        launcher.clean_orphans.return_value = []
        bound = {}

        def bind(number, handler):
            bound[number] = handler
        cli.signal.signal.side_effect = bind    # the stand-in setUp put in its place
        while_closing = []
        launcher.close.side_effect = lambda: while_closing.append(dict(bound))
        with mock.patch.object(cli, 'Launcher', return_value=launcher), \
                mock.patch.object(FakeDesk, 'serve', lambda desk: while_closing.append(dict(bound))):
            code, _ = self.run_home(['serve'], Terminal())
        self.assertEqual(code, 0)
        serving, closing = while_closing
        for number in (cli.signal.SIGINT, cli.signal.SIGTERM):
            # While it serves, a stop signal interrupts; once it is closing, one does nothing.
            self.assertIs(serving[number], cli.server.interrupt)
            self.assertIsNot(closing[number], cli.server.interrupt)
            self.assertIsNot(closing[number], cli.signal.SIG_IGN)
            self.assertIsNone(closing[number](number, None))
        # Closing that has gone on past its grace can be cut short, as before.
        late = cli.closing_since(cli.time.monotonic() - cli.CLOSING_GRACE - 1)
        with self.assertRaises(KeyboardInterrupt):
            late(cli.signal.SIGINT, None)
        self.assertTrue(FakeDesk.made[-1].stopped)

    def test_failed_open_for_a_pipe_reports_without_the_key(self):
        code, printed = self.run_home([], io.StringIO())
        desk = FakeDesk.made[-1]
        self.assertEqual(code, 0)
        self.assertTrue(desk.served)
        shown = json.loads(printed.splitlines()[0])
        self.assertFalse(shown['opened'])
        self.assertIn('A browser could not be opened', shown['problem'])
        self.assertNotIn('k' * 43, printed)

    def test_serve_never_opens_a_browser_or_asks_a_running_home(self):
        cli.server.show.side_effect = AssertionError('Opened a browser')
        with mock.patch.object(cli.control, 'request', side_effect=AssertionError('Asked a running home')):
            code, printed = self.run_home(['serve'], Terminal())
        self.assertEqual(code, 0)
        self.assertTrue(FakeDesk.made[-1].served)
        self.assertIn(FakeDesk.made[-1].url, printed)


if __name__ == '__main__':
    unittest.main()
