"""Infographic Studio's page script does only the work each moment needs (#564).

ui/speed_check.js cuts the real functions from runner/web/app.js and runs them over a
disposable stand-in page: typing in Edit words neither writes this tab's storage nor makes the
Element list again on every keystroke; Save words draws the infographic once; the one-second
tick moves only the elapsed clock; and only work the server follows in Activity is asked after
while its request is open. The verbs it asks after are held here against the server's own
lists. No browser, server, provider or studio state.
"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from runner import action_jobs, activity  # noqa: E402


@unittest.skipUnless(shutil.which('node'), 'Node.js is required to run the page script.')
class PageSpeedTests(unittest.TestCase):
    def test_the_page_does_only_the_work_each_moment_needs(self):
        done = subprocess.run(['node', str(HERE / 'ui' / 'speed_check.js')],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr or done.stdout)
        followed = set(json.loads(done.stdout.strip().splitlines()[-1]))
        # Every background action is followed; so is each action the server tracks in Activity
        # while its request is open. Saving from the conversation is not a page action.
        self.assertLessEqual(set(action_jobs.BACKGROUND), followed)
        self.assertEqual(followed, set(activity.LABELS) - {'desk-submit'})
        for quick in ('edit-text', 'select', 'keep-stale', 'layout', 'check', 'restore', 'image-cancel'):
            self.assertNotIn(quick, followed)


if __name__ == '__main__':
    unittest.main()
