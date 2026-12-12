"""The quick scan's actual input, independent of any model response."""
import unittest

import marketing_studio  # noqa: F401
from studio_core import scope_scan


class CoverageTests(unittest.TestCase):
    def test_sources_share_space_and_keep_their_ending_in_either_order(self):
        docs = [dict(title=str(i), text='x' * 15999 + str(i)) for i in range(8)]
        for offered in (docs, docs[::-1]):
            pieces, coverage = scope_scan.sample(offered)
            self.assertEqual([len(p['excerpt']) for p in pieces], [6000] * 8)
            self.assertTrue(all(p['excerpt'].endswith(p['source']) for p in pieces))
            self.assertEqual([p['status'] for p in coverage], ['Excerpt only'] * 8)

    def test_nearly_complete_excerpt_does_not_repeat_any_source_character(self):
        source = ''.join(chr(0x4e00 + i) for i in range(401))
        names, pieces = scope_scan.excerpts([dict(title='Plan', text=source)], limit=400)
        self.assertEqual(names, ['Plan'])
        self.assertEqual(set(pieces[0]), {'source', 'excerpt', 'partial'})
        snippet = pieces[0]['excerpt'].replace('\n…\n', '')
        self.assertEqual(len(snippet), 394)
        self.assertEqual(''.join(sorted(set(snippet))), snippet)

    def test_short_sources_priority_plan_duplicate_titles_and_limits(self):
        docs = [dict(title='a' * 300 + str(i), text='x' * 50000) for i in range(42)]
        docs[1]['text'] = 'short'
        docs[2]['text'] = ''
        pieces, coverage = scope_scan.sample(docs, plan_chars=30000)
        self.assertEqual(len(pieces[0]['excerpt']), 30000)
        self.assertEqual(len({p['source'] for p in pieces}), 40)
        self.assertEqual(len({p['id'] for p in pieces}), 40)
        self.assertEqual(sum(len(p['excerpt']) for p in pieces), 48000)
        self.assertEqual(coverage[1]['status'], 'Full text')
        self.assertEqual(coverage[2]['status'], 'Empty')
        self.assertEqual(coverage[41]['status'], 'Skipped (40-source limit)')
        self.assertEqual(scope_scan.sample(docs, 1)[1][-3]['status'], 'Skipped (scan limit)')
