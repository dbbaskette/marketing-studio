"""public_fetch: which address of a host is asked, and what a page says it is.

Nothing here contacts the network: the address lookup and the request are stand-ins.
"""
import unittest
from unittest import mock

import marketing_studio  # noqa: F401  puts the core on the import path
from studio_core import public_fetch

PAGE = (200, {'Content-Type': 'text/html'}, b'<p>Read me.</p>')
V6, V6_OTHER, V4, V4_OTHER = '2001:4860:4860::8888', '2001:4860:4860::8844', '8.8.8.8', '8.8.4.4'


class AddressTests(unittest.TestCase):
    def fetch(self, addresses, transport):
        return public_fetch.fetch('https://public.example/page', resolver=lambda host: addresses,
                                  transport=transport)

    def test_a_host_unreachable_over_one_family_is_read_over_the_other(self):
        transport = mock.Mock(side_effect=[OSError('Network is unreachable'), PAGE])
        found = self.fetch([V6, V6_OTHER, V4, V4_OTHER], transport)
        self.assertEqual((found['mime'], found['raw']), ('text/html', b'<p>Read me.</p>'))
        self.assertEqual([call.args[1] for call in transport.call_args_list], [V6, V4])

    def test_the_first_address_that_answers_is_the_only_one_asked(self):
        for addresses in ([V4, V6], [V6, V4], [V4]):
            transport = mock.Mock(return_value=PAGE)
            self.fetch(addresses, transport)
            self.assertEqual([call.args[1] for call in transport.call_args_list], addresses[:1])

    def test_a_host_no_address_reaches_raises_the_last_failure_after_one_try_a_family(self):
        transport = mock.Mock(side_effect=[OSError('no route'), TimeoutError('timed out')])
        with self.assertRaisesRegex(TimeoutError, 'timed out'):
            self.fetch([V4, V4_OTHER, V6], transport)
        self.assertEqual([call.args[1] for call in transport.call_args_list], [V4, V6])

    def test_an_answer_is_not_asked_for_again_at_another_address(self):
        transport = mock.Mock(return_value=(404, {}, b''))
        with self.assertRaisesRegex(ValueError, 'unavailable'):
            self.fetch([V4, V6], transport)
        self.assertEqual(transport.call_count, 1)

    def test_a_private_address_among_them_is_still_refused_before_any_is_asked(self):
        transport = mock.Mock()
        with self.assertRaisesRegex(ValueError, 'private or reserved'):
            self.fetch([V6, '10.0.0.1'], transport)
        transport.assert_not_called()


class KindTests(unittest.TestCase):
    def test_a_content_type_is_read_with_the_spaces_around_it_left_out(self):
        for said, kind in (('text/html ; charset=utf-8', 'text/html'), (' Text/Plain', 'text/plain'),
                           ('application/pdf', 'application/pdf')):
            found = public_fetch.fetch('https://public.example/page', resolver=lambda host: [V4],
                                       transport=lambda *args: (200, {'Content-Type': said}, b'Words.'))
            self.assertEqual(found['mime'], kind)
        with self.assertRaisesRegex(ValueError, 'not a supported'):
            public_fetch.fetch('https://public.example/page', resolver=lambda host: [V4],
                               transport=lambda *args: (200, {'Content-Type': 'image/png '}, b'x'))


if __name__ == '__main__':
    unittest.main()
