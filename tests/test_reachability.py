"""The look at whether an assistant's service can be reached keeps to one time limit.

Nothing here contacts the network: the connection and the certificate check are stand-ins.
"""
import base64
import ssl
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'core'))

from studio_core import reachability  # noqa: E402


class BlockedTests(unittest.TestCase):
    def look(self, seconds=0.3, connect=None, wrap=None):
        context = mock.Mock()
        if wrap:
            context.wrap_socket.side_effect = wrap
        started = time.monotonic()
        with mock.patch.object(reachability.urllib.request, 'getproxies', return_value={}), \
                mock.patch.object(reachability.socket, 'create_connection',
                                  side_effect=connect), \
                mock.patch.object(reachability.ssl, 'create_default_context',
                                  return_value=context):
            found = reachability.blocked('service.example.com', seconds)
        return found, time.monotonic() - started

    def test_a_slow_address_lookup_ends_with_the_time_limit_as_unreachable(self):
        slow = lambda *args, **named: time.sleep(2)  # noqa: E731
        with mock.patch.object(reachability.socket, 'getaddrinfo', side_effect=slow):
            started = time.monotonic()
            with mock.patch.object(reachability.urllib.request, 'getproxies', return_value={}):
                found = reachability.blocked('service.example.com', 0.3)
            took = time.monotonic() - started
        self.assertEqual(found, ('unreachable', 'it did not answer within 0.3 seconds'))
        self.assertLess(took, 1.5)

    def test_a_connection_that_times_out_is_unreachable(self):
        found, _ = self.look(seconds=1, connect=TimeoutError('timed out'))
        self.assertEqual(found, ('unreachable', 'it did not answer within 1 second'))
        with mock.patch.object(reachability.urllib.request, 'getproxies', return_value={}), \
                mock.patch.object(reachability.socket, 'create_connection',
                                  side_effect=TimeoutError('timed out')):
            self.assertEqual(reachability.reachable('chatgpt.com', 4),
                             'chatgpt.com cannot be reached from this network (it did not '
                             'answer within 4 seconds)')

    def test_a_refused_connection_and_an_intercepted_one_are_told_apart(self):
        found, _ = self.look(connect=OSError('Network is unreachable'))
        self.assertEqual(found, ('unreachable', 'Network is unreachable'))
        failure = ssl.SSLCertVerificationError('certificate verify failed')
        failure.verify_message = 'self-signed certificate in certificate chain'
        found, _ = self.look(wrap=failure)
        self.assertEqual(found, ('intercepted', 'self-signed certificate in certificate chain'))

    def test_a_proxy_s_name_and_password_are_sent_as_they_are_not_as_its_address_encodes_them(self):
        link = mock.Mock()
        proxy = 'http://user%40corp.example:p%40ss%3Aw%2Frd@proxy.example.invalid:3128'
        with mock.patch.object(reachability.urllib.request, 'getproxies', return_value={'https': proxy}), \
                mock.patch.object(reachability.urllib.request, 'proxy_bypass', return_value=False), \
                mock.patch.object(reachability.http.client, 'HTTPSConnection', return_value=link) as made:
            self.assertIsNone(reachability.blocked('service.example.com', 1))
        self.assertEqual(made.call_args.args, ('proxy.example.invalid', 3128))
        sent = link.set_tunnel.call_args.kwargs['headers']['Proxy-Authorization']
        self.assertEqual(base64.b64decode(sent.removeprefix('Basic ')), b'user@corp.example:p@ss:w/rd')
        link.connect.assert_called_once_with()

    def test_a_look_that_fails_in_another_way_never_raises(self):
        found, _ = self.look(connect=RuntimeError('synthetic'))
        self.assertIsNone(found)


if __name__ == '__main__':
    unittest.main()
