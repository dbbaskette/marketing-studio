"""Private, process-local activity notices; observing never starts or repeats work.

While an operation runs, what its assistant is doing is kept with it as plain lines
(studio_core.activity_log), and the page is shown them. When an operation in which an assistant
worked ends, `keep(ident, entry)` is given its Activity log entry, after the work and outside
every lock held here.
"""
from contextlib import contextmanager
import secrets
import threading
import time

from studio_core import activity_log

from .validation import require
from .assistant_failure import AssistantFailure

LABELS = {
    'suggest': 'Finding the story', 'build': 'Building the page',
    'art-direct': 'Writing the art direction', 'image-start': 'Generating artwork',
    'inspect-images': 'Inspecting the page', 'revise-story': 'Revising the story',
    'revise-art': 'Revising the artwork', 'repair': 'Repairing the page',
    'preview': 'Rendering the preview', 'export': 'Preparing your files',
    'google-deliver': 'Delivering the Google Doc',
    'image-recover': 'Recovering saved artwork locally',
    'visual-layout': 'Building the visual diagram layout',
    'approve': 'Approving and preparing your files',
    'review': 'Recording your review and running checks',
    'refresh-page': 'Updating the page',
    'desk-submit': 'Saving work from the conversation',
}


# How an operation ended, in the Activity log's words. A failure says more: see `ending`. An
# uncertain outcome (`unknown`) is not called out of time: it ended without a confirmed result.
ENDED = {'complete': 'finished', 'cancelled': 'stopped', 'stopped': 'stopped', 'unknown': 'failed', 'outdated': 'failed'}
UNCERTAIN = 'It ended without a confirmed result. Check the saved work before trying again.'
STOPPED = 'Stopped on request. Nothing is running for it now, and your saved work is kept.'


from .contracts import Stopped  # noqa: E402  (raised at a step or a save once Stop is asked)


def ending(item):
    """How an operation ended, as studio_core.activity_log names an ending."""
    if item['state'] == 'failed':
        return {'timeout': 'timeout', 'cancelled': 'stopped', 'quota': 'limit'}.get(
            item.get('reason'), 'failed')
    return ENDED.get(item['state'], 'failed')


class Activity:
    def __init__(self, *, clock=time.monotonic, keep=None, checkpoint=None):
        self.clock = clock
        self.lock = threading.RLock()
        self.items = {}
        self.keep = keep        # keep(ident, entry): an operation's Activity log entry
        self.checkpoint = checkpoint

    @contextmanager
    def track(self, ident, action):
        item, report = self.begin(ident, action)
        try:
            yield report
        except BaseException as failure:
            self.end(ident, item, failure)
            raise
        else:
            self.end(ident, item)

    def begin(self, ident, action, *, stop=None, stoppable=True):
        """Claim the one operation slot of an infographic. Returns (item, report): `report`
        names each step as it starts and, when `stop` is set, ends the work at that step."""
        with self.lock:
            previous = self.items.get(ident)
            require(not previous or previous['state'] != 'running',
                    'This infographic is still working. Check its progress before starting another operation.')
            # Keep bounded terminal notices, without evicting an active operation.
            for key in list(self.items):
                if len(self.items) < 100:
                    break
                if self.items[key]['state'] != 'running':
                    del self.items[key]
            require(len(self.items) < 100, 'The studio is busy. Let an active operation finish first.')
            item = {'id': secrets.token_hex(16), 'action': action, 'label': LABELS[action],
                    'state': 'running', 'started': self.clock(), 'ended': None,
                    'started_at': activity_log.now(), 'lines': activity_log.Lines()}
            if stop is not None:
                item['stop'] = stop
                item['stoppable'] = stoppable
            self.items[ident] = item
        self._checkpoint(ident, action, 'accepted')
        self._checkpoint(ident, action, 'working')

        def report(label):
            if stop is not None and stop.is_set():
                raise Stopped()
            with self.lock:
                if not item.get('stopping'):
                    item['label'] = label
            if label == 'Running the local checks':
                self._checkpoint(ident, action, 'checking')
        # What the assistant is doing, line by line: give it to the author (author.watching).
        report.said = item['lines'].append
        return item, report

    def end(self, ident, item, failure=None, *, interrupted=False, **shown):
        """End a claimed operation: with `failure`, as failed (or stopped, when it was asked
        to stop); `shown` adds what the page reads of its outcome (result, problem, recovery)."""
        assisted = False
        with self.lock:
            item.update({key: value for key, value in shown.items() if value is not None})
            if failure is not None:
                stopped = isinstance(failure, Stopped) or (item.get('stop') is not None and item['stop'].is_set())
                item.update(state='interrupted' if interrupted else 'stopped' if stopped else 'failed',
                            ended=self.clock())
                if interrupted:
                    # Ended by the server stopping, not by the person: never "Stopped on request".
                    item.pop('outcome', None)
                elif stopped:
                    item.pop('outcome', None)
                    item['problem'] = STOPPED
                elif isinstance(failure, AssistantFailure):
                    item.update(reason=failure.reason, problem=str(failure))
                if isinstance(failure, AssistantFailure):
                    assisted = True
            else:
                state = item.pop('outcome', 'complete')
                if state == 'cancelled' and item.get('stop') is not None and item['stop'].is_set():
                    state, item['problem'] = 'stopped', STOPPED
                item.update(state=state, ended=self.clock())
            item.pop('stopping', None)
        self._kept(ident, item, assisted)
        if item['state'] == 'complete' and item['action'] in ('suggest', 'build', 'visual-layout'):
            self._checkpoint(ident, item['action'], 'output-saved')
        self._checkpoint(ident, item['action'], 'completed' if item['state'] == 'complete' else 'stopped')

    def stop(self, ident, *, force=False):
        """Ask the running operation of one infographic to stop. True when one was asked."""
        with self.lock:
            item = self.items.get(ident)
            if item is None or item['state'] != 'running' or item.get('stop') is None:
                return False
            if not item.get('stoppable', True) and not force:
                return False
            item['stop'].set()
            item['stopping'] = True
            item['label'] = 'Stopping ' + LABELS[item['action']][0].lower() + LABELS[item['action']][1:]
            return True

    def _checkpoint(self, ident, action, event):
        if self.checkpoint is not None:
            try:
                self.checkpoint(ident, {'checkpoint': event, 'unit': action, 'at': activity_log.now()})
            except Exception:
                pass

    def _kept(self, ident, item, assisted):
        """Give an operation in which an assistant worked to the Activity log. Best effort:
        a log that cannot be written never changes how the operation ended."""
        if self.keep is None or not (assisted or item['lines'].usage or len(item['lines'])):
            return
        try:
            self.keep(ident, activity_log.entry(
                LABELS[item['action']], item['action'], item['started_at'], ending(item),
                item['lines'], detail=item.get('problem')
                or (UNCERTAIN if item['state'] == 'unknown' else None)))
        except Exception:
            pass

    def outcome(self, ident, result):
        """A returned uncertain provider outcome is not a completed delivery."""
        if isinstance(result, dict):
            state = result.get('state')
            if state in ('unknown', 'failed', 'cancelled', 'outdated', 'existing'):
                with self.lock:
                    self.items[ident]['outcome'] = 'unknown' if state == 'existing' else state

    def running(self, ident):
        """The operation running for one infographic, as (id, job) for its lines, or none."""
        with self.lock:
            item = self.items.get(ident)
            if item is None or item['state'] != 'running':
                return []
            return [(item['id'], {'label': LABELS[item['action']],
                                  'started_at': item['started_at'], 'lines': item['lines']})]

    def snapshot(self, ident):
        with self.lock:
            item = self.items.get(ident)
            if item is None:
                return None
            shown = {key: item[key] for key in ('id', 'action', 'label', 'state', 'reason', 'problem', 'result', 'recovery', 'stopping') if key in item} | {
                'stoppable': item.get('stop') is not None and item.get('stoppable', True) and item['state'] == 'running',
                'elapsed_seconds': max(0, int((self.clock() if item['ended'] is None else item['ended']) - item['started']))}
            if item['state'] == 'running' and len(item['lines']):
                # What its assistant is doing now, as every studio shows a running job.
                shown['worker'], = activity_log.live([(item['id'], {
                    'label': LABELS[item['action']], 'started_at': item['started_at'],
                    'lines': item['lines']})])
            return shown
