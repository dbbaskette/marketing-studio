"""What research progress calls kept is never done again (issue #379, fix round), through the
real Harness Research runtime with a scripted worker.

Every snapshot of a two-round run (a correction after the first check) is walked, with stops
at each stage and research continued after each stop: an area, a section draft, the final
brief or a part of the check shown as kept is not done again until a later snapshot has said
it will be (a correction round: phase needs-revision). How a run ended is one sentence, said
once every peer has ended, and it is what the studio's error says too."""
import json
import os
import threading
import unittest
from unittest import mock

import marketing_studio  # noqa: F401
from studio_core import research_run, research_transport as transport
from studio_core import research_units as units
import test_research_session as session_cases
import test_research_units as unit_cases

RUNTIME = os.environ.get('STUDIO_TEST_RESEARCH_RUNTIME')


@unittest.skipUnless(RUNTIME and units.capability(RUNTIME), 'Harness Research 1.6.0 or newer required.')
class KeptWalkTests(unittest.TestCase):
    """The run of test_research_units: four sections, a check in five units."""
    run_units = unit_cases.UnitCheckTests.run_units
    case = unit_cases.UnitCheckTests.case

    def setUp(self):
        unit_cases.UnitCheckTests.setUp(self)
        self.pause = 0.02
        self.events, self.stop_at, self.stopped = [], None, False
        self.walk_lock = threading.Lock()
        corrected = unit_cases.area_of('question-1')
        def change(unit, answer, payload):
            # The first check narrows one fact of question-1: a correction round follows.
            if payload['_execution']['round'] == 1 and payload['assignment']['unit']['areas'] == [corrected]:
                answer['facts'][0].update(verdict='narrow', note='Synthetic located fact correction.')
        self.change = change
        self.states = Recorder(self)

    def invoke(self, phase, guidance, payload, offered, fetch):
        execution = payload['_execution']
        mode = execution.get('mode')
        done = (('final',) if mode == 'compose-final' else ('section', execution['section']) if mode == 'compose-section'
                else ('unit', execution['unit']) if execution.get('unit') else ('area', execution['stream'])
                if phase == 'investigate' else (phase,))
        with self.walk_lock:
            self.events.append(('do', done))
            if self.stop_at and not self.stopped and self.stop_at(phase, execution, done):
                self.stopped = True
                self.cancel.set()   # the run stops once this job hands back
        return unit_cases.UnitCheckTests.invoke(self, phase, guidance, payload, offered, fetch)

    def kept(self, state):
        return ({('area', row['id']) for row in state.get('streams') or () if row['status'] == 'kept'}
                | {('section', row['id']) for row in state.get('combining') or () if row['status'] == 'kept'}
                | ({('final',)} if (state.get('final_brief') or {}).get('status') == 'kept' else set())
                | {('unit', row['id']) for row in state.get('review_units') or () if row['status'] == 'kept'})

    def assert_kept_holds(self):
        """P1 at every snapshot: what it calls kept is not done again before a later snapshot
        decided a correction round; and what it counts is what it lists."""
        events = self.events
        for at, (kind, state) in enumerate(events):
            if kind != 'state':
                continue
            for stage, rows in (('gather', state['streams']), ('check', state.get('review_units') or [])):
                if stage in state['counts']:
                    self.assertEqual(state['counts'][stage]['kept'], sum(row['status'] == 'kept' for row in rows))
            kept = self.kept(state)
            for later in events[at + 1:]:
                # What a later decision redoes (a correction round, a stop) may be done again
                # after that decision's own snapshot, which must already say so.
                if later[0] == 'state' and later[1]['phase'] in DECIDED and later[1] is not state:
                    break
                if later[0] == 'do':
                    self.assertNotIn(later[1], kept, f'snapshot {at} ({state["phase"]}, round {state["round"]}) '
                                     f'called {later[1]} kept, and it was done again')

    def stop_then_go_on(self, stop_at, limit=3):
        self.stop_at = stop_at
        with self.assertRaises(InterruptedError) as raised:
            self.run_units(limit=limit)
        self.assertTrue(self.stopped)
        last = self.states[-1]
        self.assertEqual(last['phase'], 'stopped')
        ended = last['ended_in']
        self.assertEqual(ended['how'], 'stopped')
        self.assertEqual(raised.exception.research_ended['said'], ended['said'])
        self.assertEqual(transport.describe(last), ended['said'], 'describe says the same sentence')
        # A person's Stop pauses the collection: what it accepted is kept, and nothing says
        # the evidence is gathered again (#557).
        self.assertNotIn('regathers', ended)
        if ended['part'] in ('research', 'final-brief'):
            self.assertEqual(self.collection()['status'], 'paused')
        if ended['part'] == 'research':
            self.assertEqual(ended['said'], 'Research stopped. ' + (transport.kept_summary(last) or
                             'Nothing had finished yet; your sources are kept.'))
        # What to do next is said from the same ending, never a fixed line (#379).
        self.assertEqual(ended['next'], transport.next_words(ended['part'], ended['how'], False))
        self.assertEqual(ended['next'], 'Next: continue when you are ready; what is kept is not done again.')
        self.assertFalse([row for row in last['streams'] + (last.get('combining') or []) if row['status'] == 'failed'],
                         'a job the stop ended says it was stopped')
        self.cancel.clear()
        self.stop_at = None
        # Research goes on as every studio goes on after a stop (restart_stopped is what
        # Training Studio, Presentation Studio, Infographic Studio and Blog Studio pass).
        self.resumed_at = len(self.events)
        facts, _ = self.run_units(restart_stopped=True, limit=limit)
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual(self.collection()['generation'], 1, 'the same collection went on')
        self.assert_kept_holds()
        return ended

    def collection(self):
        return json.loads((self.case() / '.harness-research/collection.json').read_text())

    def done(self, before=False):
        """The jobs done before the stop, or after research went on."""
        events = self.events[:self.resumed_at] if before else self.events[self.resumed_at:]
        return [event[1] for event in events if event[0] == 'do']

    def kept_at_stop(self):
        return self.kept(self.states_before_going_on()[-1])

    def states_before_going_on(self):
        return [event[1] for event in self.events[:self.resumed_at] if event[0] == 'state']

    def test_a_correction_round_never_shows_what_it_does_again_as_kept(self):
        facts, _ = self.run_units()
        self.assertTrue(facts['review']['accepted'])
        self.assert_kept_holds()
        revision = next(state for kind, state in self.events if kind == 'state' and state['phase'] == 'needs-revision')
        self.assertEqual(revision['final_brief'], {**revision['final_brief'], 'status': 'waiting', 'again': True})
        self.assertEqual({(row['status'], row.get('again')) for row in revision['review_units']}, {('waiting', True)},
                         'which parts hold is not known until the corrected dossier is planned')
        self.assertEqual(revision['counts']['check']['kept'], 0)
        self.assertEqual(revision['counts']['combine']['kept'], 3, 'three section drafts are kept, one is written again')
        again = [row for row in revision['combining'] if row.get('again')]
        self.assertEqual([row['id'] for row in again], [unit_cases.area_of('question-1')])
        # Once planned, the parts Harness Research keeps are kept and say so.
        last = self.states[-1]
        self.assertEqual({row['status'] for row in last['review_units']}, {'kept'})

    def test_a_stop_while_gathering_again_keeps_only_what_is_kept(self):
        ended = self.stop_then_go_on(lambda phase, execution, done: done[0] == 'area' and execution['round'] == 2)
        self.assertEqual(ended['part'], 'research')
        self.assertNotIn('parts of the check', ended['said'])
        self.assertNotIn('final brief', ended['said'])

    def test_a_stop_while_writing_a_section_again_keeps_only_what_is_kept(self):
        self.stop_then_go_on(lambda phase, execution, done: done[0] == 'section' and execution['round'] == 2)

    def test_a_stop_while_writing_the_final_brief_again_keeps_only_what_is_kept(self):
        # A stop outside the check keeps the collection: the section drafts are kept, and only
        # the final brief is written again (#557).
        ended = self.stop_then_go_on(lambda phase, execution, done: done == ('final',) and execution['round'] == 2)
        self.assertEqual(ended['part'], 'final-brief')
        self.assertIn('section drafts are kept; only the final brief is written again', ended['said'])
        after = self.done()
        # Until the final brief is written again: the corrected check of round 1 may ask for
        # a correction once more when research goes on, which is a later decision.
        self.assertFalse([done for done in after[:after.index(('final',))] if done[0] in ('area', 'section')],
                         'nothing gathered or drafted is done again')

    # A person's Stop in the first round (#557): it keeps the evidence accepted and the
    # drafts kept, and going on does only the unfinished work.

    def test_a_stop_while_gathering_keeps_the_accepted_areas(self):
        self.change = None
        areas = lambda done: [item for item in done if item[0] == 'area']
        ended = self.stop_then_go_on(lambda phase, execution, done: done[0] == 'area'
                                     and len(areas(self.done_so_far())) == 3, limit=1)
        before = areas(self.done(before=True))
        self.assertEqual(len(before), 3)
        kept = {item for item in self.kept_at_stop() if item[0] == 'area'}
        self.assertEqual(kept, set(before[:2]), 'the two areas accepted before the stop are kept')
        self.assertEqual(ended['said'], 'Research stopped. Kept: 2 of 4 research areas.')
        # The third area's answer came after the stop: it was not adopted, and is gathered
        # again with the fourth. The two kept areas are not.
        self.assertEqual(sorted(areas(self.done())), sorted({('area', unit_cases.area_of(f'question-{n}')) for n in range(4)} - kept))
        attempts = {row['id']: len(row['attempts']) for row in self.collection()['workstreams']}
        self.assertEqual({attempts[ident] for _, ident in kept}, {1}, 'the evidence accepted before the stop is the evidence used')
        self.assertEqual(attempts[before[2][1]], 2, 'the late answer was finished, never accepted, and the area tried again')

    def test_a_stop_while_combining_keeps_the_evidence_and_the_kept_drafts(self):
        self.change = None
        sections_of = lambda done: [item for item in done if item[0] == 'section']
        ended = self.stop_then_go_on(lambda phase, execution, done: done[0] == 'section'
                                     and len(sections_of(self.done_so_far())) == 3, limit=1)
        drafted = sections_of(self.done(before=True))
        self.assertEqual(ended['part'], 'research')
        self.assertEqual(ended['said'], 'Research stopped. Kept: 4 of 4 research areas and 2 of 4 section drafts.')
        after = self.done()
        self.assertFalse([item for item in after if item[0] == 'area'], 'no area is gathered again')
        self.assertEqual(sorted(sections_of(after)), sorted({('section', unit_cases.area_of(f'question-{n}')) for n in range(4)}
                                                            - set(drafted[:2])),
                         'only the drafts not kept are written')
        self.assertEqual(after.count(('final',)), 1)

    def test_a_stop_while_writing_the_final_brief_keeps_every_draft(self):
        self.change = None
        ended = self.stop_then_go_on(lambda phase, execution, done: done == ('final',))
        self.assertEqual(ended['part'], 'final-brief')
        self.assertEqual(ended['said'], 'Research stopped during the final brief. All 4 section drafts are kept; '
                                        'only the final brief is written again.')
        after = self.done()
        self.assertFalse([item for item in after if item[0] in ('area', 'section')],
                         'no area is gathered and no kept draft is written again')
        self.assertEqual(after.count(('final',)), 1)

    def test_going_on_with_a_changed_request_does_not_reuse_the_evidence(self):
        # A changed question names another case: nothing gathered for the old one is used.
        self.change = None
        self.stop_at = lambda phase, execution, done: done[0] == 'area' and len(
            [item for item in self.done_so_far() if item[0] == 'area']) == 3
        with self.assertRaises(InterruptedError):
            self.run_units(limit=1)
        self.cancel.clear()
        self.stop_at, self.resumed_at = None, len(self.events)
        self.task['planning_questions'][3]['question'] = 'Synthetic question 3, asked another way'
        facts, _ = self.run_units(restart_stopped=True, limit=1)
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual(len([item for item in self.done() if item[0] == 'area']), 4, 'every area is gathered for the new request')

    def test_a_collection_saved_for_another_request_starts_its_next_generation(self):
        # The guard behind the case's name: were the same case asked something else, the
        # paused collection is not resumed with evidence gathered for the old request.
        self.change = None
        self.stop_at = lambda phase, execution, done: done[0] == 'area' and len(
            [item for item in self.done_so_far() if item[0] == 'area']) == 3
        with self.assertRaises(InterruptedError):
            self.run_units(limit=1)
        self.assertEqual(self.collection()['status'], 'paused')
        case = self.case()
        basis = case.parent.name
        self.cancel.clear()
        self.stop_at, self.resumed_at = None, len(self.events)
        self.task['planning_questions'][3]['question'] = 'Synthetic question 3, asked another way'
        with mock.patch.object(research_run.session, 'case_basis', return_value=basis):
            facts, _ = self.run_units(restart_stopped=True, limit=1)
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual(self.case(), case)
        self.assertEqual(self.collection()['generation'], 2)
        self.assertEqual(len([item for item in self.done() if item[0] == 'area']), 4, 'every area is gathered for the new request')

    def stop_on_the_third_area(self):
        self.change = None
        self.stop_at = lambda phase, execution, done: done[0] == 'area' and len(
            [item for item in self.done_so_far() if item[0] == 'area']) == 3

    def test_a_request_edged_with_a_byte_order_mark_goes_on_without_gathering_again(self):
        # Harness Research trims as JavaScript does, a byte order mark too: the request it
        # keeps is still this one, and going on uses what it accepted.
        self.task['planning_questions'][3]['question'] = '\ufeffSynthetic question 3\ufeff'
        self.stop_on_the_third_area()
        with self.assertRaises(InterruptedError):
            self.run_units(limit=1)
        self.cancel.clear()
        self.stop_at, self.resumed_at = None, len(self.events)
        facts, _ = self.run_units(restart_stopped=True, limit=1)
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual(self.collection()['generation'], 1, 'the same collection went on')
        self.assertEqual(len([item for item in self.done() if item[0] == 'area']), 2, 'only the unfinished areas')

    def test_a_pause_that_fails_keeps_the_evidence_and_still_stops(self):
        # A failure other than changed inputs (here a lock not released in time) leaves the
        # collection as it is: never stopped, nothing gathered again.
        real = self.workflow.command
        failure = TimeoutError('Synthetic: the research lock was not released in time.')
        def command(root, group, action, value=None, **flags):
            if (group, action) == ('collection', 'pause'):
                raise failure
            return real(root, group, action, value, **flags)
        self.stop_on_the_third_area()
        with mock.patch.object(self.workflow, 'command', command), self.assertRaises(InterruptedError) as raised:
            self.run_units(limit=1)
        self.assertIs(raised.exception.__cause__, failure, 'the stop names its cause')
        ended = self.states[-1]['ended_in']
        self.assertEqual((ended['part'], ended['how']), ('research', 'stopped'))
        self.assertNotIn('regathers', ended)
        self.assertEqual(ended['said'], 'Research stopped. Kept: 2 of 4 research areas.')
        self.assertEqual(self.collection()['status'], 'active')
        self.cancel.clear()
        self.stop_at, self.resumed_at = None, len(self.events)
        facts, _ = self.run_units(restart_stopped=True, limit=1)
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual(self.collection()['generation'], 1)
        self.assertEqual(len([item for item in self.done() if item[0] == 'area']), 2, 'only the unfinished areas')

    def test_an_unconfirmed_attempt_is_said_before_a_changed_request_begins_again(self):
        self.stop_on_the_third_area()
        with self.assertRaises(InterruptedError):
            self.run_units(limit=1)
        case = self.case()
        # An attempt whose end was never confirmed, as a lost transport leaves it.
        path = case / '.harness-research/collection.json'
        state = json.loads(path.read_text())
        state['workstreams'][-1]['attempts'].append({'number': 9, 'investigator': 'investigator-synthetic',
            'invocation': 'research-invocation-synthetic', 'status': 'running',
            'started_at': '2026-12-11T00:00:00.000Z', 'receipts': []})
        path.write_text(json.dumps(state))
        self.cancel.clear()
        self.stop_at = None
        self.task['planning_questions'][3]['question'] = 'Synthetic question 3, asked another way'
        with mock.patch.object(research_run.session, 'case_basis', return_value=case.parent.name), \
                self.assertRaises(ValueError) as raised:
            self.run_units(restart_stopped=True, limit=1)
        self.assertEqual(str(raised.exception), 'An earlier research invocation has no confirmed terminal '
                         'observation. Confirm it ended before retrying; saved evidence is kept.')
        self.assertEqual(json.loads(path.read_text())['generation'], 1, 'nothing was begun again')

    def done_so_far(self):
        return [event[1] for event in self.events if event[0] == 'do']

    def test_a_stop_while_checking_again_names_the_part(self):
        ended = self.stop_then_go_on(lambda phase, execution, done: done[0] == 'unit' and execution['round'] == 2)
        self.assertIn(ended['part'], ('review-unit', 'whole-check'))

    def test_a_stop_in_the_first_check_keeps_its_accepted_parts(self):
        self.change = None
        ended = self.stop_then_go_on(lambda phase, execution, done: done[0] == 'unit'
                                     and sum(event[1][0] == 'unit' for event in self.events if event[0] == 'do') == 3, limit=1)
        self.assertEqual(ended['part'], 'review-unit')
        self.assertIn('The checks of the other 2 parts are kept', ended['said'])

    def test_a_pause_is_called_a_pause(self):
        self.change = None
        paused = threading.Event()
        # The first part's job pauses research: allowed() turns False, nothing is stopped.
        self.stop_at = lambda phase, execution, done: done[0] == 'unit' and (paused.set() or False)
        with self.assertRaisesRegex(InterruptedError, 'paused'):
            self.workflow.run(self.root, self.task, self.invoke, progress=self.states.append,
                              section_policy=unit_cases.sections.pin(), section_context={'combining': 'synthetic-medium'},
                              review_units=self.units, limit=1, cancelled=lambda: False, allowed=lambda: not paused.is_set())
        ended = self.states[-1]['ended_in']
        self.assertEqual(ended['how'], 'paused')
        self.assertTrue(ended['said'].startswith('Research paused during the independent check of “'), ended['said'])


# Snapshots at which what will be done again is decided and said: a correction round, a stop
# or pause, changed originals, and an attention stop that retries every area.
DECIDED = ('needs-revision', 'stopped', 'paused', 'invalidated', 'needs-attention', 'check-incomplete')


class Recorder(list):
    """The progress callback: each snapshot, in order with the jobs the run starts."""

    def __init__(self, test):
        super().__init__()
        self.test = test

    def append(self, state):
        with self.test.walk_lock:
            super().append(state)
            self.test.events.append(('state', state))


@unittest.skipUnless(RUNTIME and units.capability(RUNTIME), 'Harness Research 1.6.0 or newer required.')
class OneSentenceTests(unittest.TestCase):
    """P2: one ending, one sentence, computed once every peer has ended."""
    run_units = unit_cases.UnitCheckTests.run_units
    invoke = unit_cases.UnitCheckTests.invoke
    case = unit_cases.UnitCheckTests.case
    units_status = unit_cases.UnitCheckTests.units_status
    fail_first = unit_cases.UnitCheckTests.fail_first

    def setUp(self):
        unit_cases.UnitCheckTests.setUp(self)

    def test_a_failed_part_is_said_once_with_what_its_peers_finished(self):
        # The failing part ends first, while its peers still work: the sentence waits for them.
        slow = unit_cases.area_of('question-2')
        def before(unit, payload):
            if payload['assignment']['unit']['areas'] == [slow] and not getattr(self, 'failed', False):
                self.failed = True
                raise ValueError('Synthetic reviewer failure')
        self.before = before
        with self.assertRaises(ValueError) as raised:
            self.run_units()
        last = self.states[-1]
        said = ('The independent check of “Synthetic question 2” could not finish: Synthetic reviewer failure. '
                'The checks of the other 3 parts are kept; only what is left is checked again, then the whole research.')
        self.assertEqual(last['ended_in']['said'], said)
        self.assertEqual(str(raised.exception), said, 'what a studio shows of the failure is the same sentence')
        self.assertEqual(transport.describe(last), said)
        self.assertEqual(last['counts']['check']['kept'], 3)

    def test_showing_a_unit_can_never_change_the_check(self):
        real = research_run.Run.unit_seen
        def broken(run, action, value, result):
            real(run, action, value, result)
            if isinstance(result, dict):
                result.clear()          # what is shown is a copy: the helper's answer is untouched
            raise RuntimeError('Synthetic: the page could not be told.')
        with mock.patch.object(research_run.Run, 'unit_seen', broken):
            facts, _ = self.run_units()
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual({row['status'] for row in self.units_status()['units']}, {'accepted'})

    def test_a_report_that_raises_while_a_unit_is_shown_changes_nothing(self):
        real = research_run.Run.report
        def report(run, *args, **kwargs):
            if any(frame.f_code.co_name == 'unit_seen' for frame in _frames()):
                raise RuntimeError('Synthetic: the progress could not be saved.')
            return real(run, *args, **kwargs)
        with mock.patch.object(research_run.Run, 'report', report):
            facts, _ = self.run_units()
        self.assertTrue(facts['review']['accepted'])
        self.assertEqual({row['status'] for row in self.units_status()['units']}, {'accepted'})


def _frames():
    import sys
    frame = sys._getframe(1)
    while frame:
        yield frame
        frame = frame.f_back


@unittest.skipUnless(RUNTIME, 'Pinned helper required.')
class ChangedOriginalTests(unittest.TestCase):
    setUp = session_cases.SessionTests.setUp
    invoke = session_cases.SessionTests.invoke
    run_session = session_cases.SessionTests.run_session

    def test_a_changed_original_says_the_evidence_is_gathered_again(self):
        self.task['source_mode'] = 'selected'
        self.barrier = None
        original = self.invoke
        def change(phase, *args):
            result = original(phase, *args)
            if phase == 'investigate': self.capture.write_text('Changed source outside a decision')
            return result
        self.invoke = change
        with self.assertRaisesRegex(ValueError, 'selected original changed') as raised:
            self.run_session([{'file': 'sources/notes.txt', 'text': session_cases.TEXT, 'origin': 'Supplied notes',
                               'title': 'Notes', 'original_path': self.capture, 'permission': 'selected'}])
        last = self.states[-1]
        ended = last['ended_in']
        self.assertEqual((ended['how'], ended.get('regathers')), ('invalidated', True))
        self.assertEqual(str(raised.exception), ended['said'], 'the studio shows the same sentence')
        self.assertNotIn('kept', ended['said'].replace('your sources are kept', ''))
        self.assertEqual(ended['said'], 'A selected original changed during research, so the research stopped. '
                         'Capture and approve its new revision; going on then gathers the evidence again.')
        self.assertFalse([row for row in last['streams'] if row['status'] == 'kept'])


@unittest.skipUnless(RUNTIME, 'Pinned helper required.')
class ChangedSourceStopTests(unittest.TestCase):
    setUp = session_cases.SessionTests.setUp
    invoke = session_cases.SessionTests.invoke

    def test_a_stop_after_a_selected_source_changed_says_the_evidence_is_gathered_again(self):
        # The collection cannot be paused once its supplied bytes no longer check out: it
        # is stopped, and the run and the card say going on gathers the evidence again.
        from studio_core import research_session
        self.task['source_mode'] = 'selected'
        self.barrier = None
        cancel = threading.Event()
        original = self.invoke
        def change(phase, guidance, payload, offered, fetch):
            result = original(phase, guidance, payload, offered, fetch)
            if phase == 'investigate' and not cancel.is_set():
                case = research_session.case_for(self.root)
                state = json.loads((case / '.harness-research/collection.json').read_text())
                for supplied in state['request']['supplied_sources']:
                    if supplied.get('file'):
                        with open(case / supplied['file'], 'ab') as kept:
                            kept.write(b'Changed outside a decision')
                cancel.set()   # and the person presses Stop
            return result
        self.invoke = change
        sources = [{'file': 'sources/notes.txt', 'text': session_cases.TEXT, 'origin': 'Supplied notes',
                    'title': 'Notes', 'original_path': self.capture, 'permission': 'selected'}]
        with self.assertRaises(InterruptedError) as raised:
            self.workflow.run(self.root, self.task, self.invoke, sources, progress=self.states.append,
                              cancelled=cancel.is_set, limit=1)
        last = self.states[-1]
        ended = last['ended_in']
        self.assertEqual((ended['how'], ended.get('regathers')), ('stopped', True))
        self.assertEqual(ended['said'], 'Research stopped. Going on gathers the evidence again; your sources are kept.')
        self.assertEqual(ended['next'], 'Next: go on when you are ready; the research starts again from your sources.')
        self.assertEqual(str(raised.exception), ended['said'])
        self.assertEqual(transport.describe(last), ended['said'], 'the card says the same sentence')
        self.assertFalse([row for row in last['streams'] if row['status'] == 'kept'])
        state = json.loads((research_session.case_for(self.root) / '.harness-research/collection.json').read_text())
        self.assertEqual(state['status'], 'stopped')


class ListingTests(unittest.TestCase):
    def test_a_listing_before_the_corrected_dossier_is_planned_calls_nothing_kept(self):
        run = object.__new__(research_run.Run)
        run.state_lock, run.tracked, run.units_plan = threading.RLock(), {'streams': []}, None
        run.units_shown = {'unit-a': {'id': 'unit-a', 'kind': 'content', 'label': 'A', 'status': 'kept', 'attempt': 1}}
        run.report = lambda *args, **kwargs: None
        stale = {'phase': 'needs-plan', 'units': [{'id': 'unit-a', 'kind': 'content', 'status': 'accepted'},
                                                 {'id': 'final', 'kind': 'final', 'status': 'accepted'}]}
        run.unit_seen('status', None, stale)
        self.assertEqual({(unit['status'], unit['again']) for unit in run.units_shown.values()}, {('waiting', True)})
        planned = {**stale, 'phase': 'reviewing', 'plan_file': '.harness-research/plan.json',
                   'units': [{'id': 'unit-a', 'kind': 'content', 'status': 'kept'}, {'id': 'final', 'kind': 'final', 'status': 'pending'}]}
        run.unit_seen('plan', None, planned)
        self.assertEqual({ident: (unit['status'], unit['again']) for ident, unit in run.units_shown.items()},
                         {'unit-a': ('kept', False), 'final': ('waiting', True)})
        self.assertEqual(run.units_plan, '.harness-research/plan.json')


class StopHoldsTests(unittest.TestCase):
    """A person's Stop pauses the collection (#557), and what counts as the same request."""

    def run_with(self, command):
        run = object.__new__(research_run.Run)
        run.state_lock, run.case, run.collection_stopped = threading.RLock(), 'case', False
        run.workflow = mock.Mock()
        run.workflow.command.side_effect = command
        return run

    def test_a_stop_pauses_the_collection(self):
        run = self.run_with(lambda case, group, action, value=None: {'status': 'paused'})
        run.hold()
        self.assertEqual([call.args[1:3] for call in run.workflow.command.call_args_list], [('collection', 'pause')])
        self.assertFalse(run.collection_stopped)

    def test_a_collection_whose_inputs_changed_is_stopped_and_said_to_gather_again(self):
        def command(case, group, action, value=None):
            if action == 'pause':
                raise ValueError('Supplied source bytes changed; invalidate collection before reuse.')
            return {'status': 'stopped'}
        run = self.run_with(command)
        self.assertIsNone(run.hold())
        self.assertEqual([call.args[2] for call in run.workflow.command.call_args_list], ['pause', 'stop'])
        self.assertTrue(run.collection_stopped)

    def test_every_refusal_for_changed_inputs_stops_the_collection(self):
        for said in ('Collection input fingerprint changed; invalidate collection before reuse.',
                     'Asset input snapshot changed; re-intake from the source before reuse.',
                     'Asset intake fingerprint changed; preserve and inspect it.'):
            def command(case, group, action, value=None, said=said):
                if action == 'pause':
                    raise ValueError(said)
                return {'status': 'stopped'}
            run = self.run_with(command)
            self.assertIsNone(run.hold())
            self.assertTrue(run.collection_stopped, said)

    def test_any_other_pause_failure_leaves_the_collection_as_it_is(self):
        failure = TimeoutError('Synthetic: the research lock was not released in time.')
        def command(case, group, action, value=None):
            raise failure
        run = self.run_with(command)
        self.assertIs(run.hold(), failure, 'the failure is returned for the stop to name, never raised')
        self.assertEqual([call.args[2] for call in run.workflow.command.call_args_list], ['pause'], 'never stopped')
        self.assertFalse(run.collection_stopped)

    def test_a_stop_that_fails_too_is_returned_not_raised(self):
        failure = OSError('Synthetic: the helper could not be started.')
        def command(case, group, action, value=None):
            if action == 'pause':
                raise ValueError('Collection input fingerprint changed; invalidate collection before reuse.')
            raise failure
        run = self.run_with(command)
        self.assertIs(run.hold(), failure)
        self.assertFalse(run.collection_stopped)

    def test_the_same_request_is_known_as_harness_research_keeps_it(self):
        run = object.__new__(research_run.Run)
        task = {'topic': '\ufeffTopic', 'audience': 'Readers\u00a0', 'purpose': '', 'scope': 'Scope \u2028', 'source_mode': 'public'}
        run.request = {'schema': 1, **task, 'execution_mode': 'parallel', 'max_investigators': 3,
                       'workstreams': [{'id': 'area1', 'questions': ['\ufeffWhy? ']}]}
        # As collection.mjs keeps it: trimmed as JavaScript trims, an empty purpose its default.
        saved = {**run.request, 'topic': 'Topic', 'audience': 'Readers', 'purpose': research_run.DEFAULT_PURPOSE,
                 'scope': 'Scope', 'max_investigators': 1, 'execution_mode': 'sequential',
                 'workstreams': [{'id': 'area1', 'questions': ['Why?']}]}
        self.assertTrue(run.same_request(saved), 'trimmed text, the default purpose and fewer workers ask the same')
        self.assertFalse(run.same_request({**saved, 'workstreams': [{'id': 'area1', 'questions': ['How?']}]}))
        self.assertFalse(run.same_request({**saved, 'scope': 'Another scope'}))
        self.assertFalse(run.same_request({**saved, 'purpose': 'An explicit purpose'}),
                         'an empty purpose now is not the explicit purpose the evidence was gathered for')
        run.request['purpose'] = ' An explicit purpose\ufeff'
        self.assertTrue(run.same_request({**saved, 'purpose': 'An explicit purpose'}))

    @unittest.skipUnless(RUNTIME, 'Pinned helper required.')
    def test_the_default_purpose_is_the_helpers(self):
        from pathlib import Path
        model = (Path(RUNTIME) / 'scripts/lib/synthesis-model.mjs').read_text()
        self.assertIn(f"export const DEFAULT_PURPOSE = '{research_run.DEFAULT_PURPOSE}';", model)


class WordsTests(unittest.TestCase):
    def test_a_job_that_ends_while_its_peers_work_counts_nothing(self):
        progress = {'combining': [{'status': 'kept'}], 'review_units': [
            {'id': 'unit-a', 'label': 'Costs', 'status': 'failed'}, {'id': 'unit-b', 'label': 'Risks', 'status': 'kept'},
            {'id': 'final', 'status': 'waiting'}]}
        self.assertEqual(transport.job_ended({'unit': 'unit-a'}, progress), ('review-unit', 'Costs'))
        self.assertEqual(transport.job_ended({'unit': 'final'}, progress), ('whole-check', None))
        self.assertEqual(transport.job_ended({'section': 'final'}, progress), ('final-brief', None))
        self.assertEqual(transport.job_words('review-unit', 'Costs', 'It failed'),
                         'The independent check of “Costs” could not finish: It failed. The other parts carry on; '
                         'what they finish is kept.')
        for said in (transport.job_words('review-unit', 'Costs', 'x'), transport.job_words('final-brief', None, 'x')):
            self.assertNotRegex(said, r'\d', 'no count while peers may still work')

    def test_kept_is_said_only_of_what_is_kept(self):
        progress = {'streams': [{'status': 'kept'}, {'status': 'waiting'}, None],
                    'combining': [{'status': 'kept'}, {'status': 'waiting', 'again': True}],
                    'final_brief': {'status': 'waiting', 'again': True},
                    'review_units': [{'status': 'waiting', 'again': True}, {'status': 'waiting', 'again': True}]}
        self.assertEqual(transport.kept_summary(progress), 'Kept: 1 of 2 research areas and 1 of 2 section drafts.')
        self.assertEqual(transport.kept_summary({}), '')
        self.assertEqual(transport.ended_words('research', 'paused', summary=''),
                         'Research paused. Nothing had finished yet; your sources are kept.')

    def test_no_sentence_names_a_button(self):
        for part in ('final-brief', 'review-unit', 'whole-check'):
            for how in ('failed', 'timed-out', 'stopped', 'paused'):
                said = transport.ended_words(part, how, label='Costs', kept=2, total=5, detail='It ended.')
                self.assertNotIn('Try again', said)
                self.assertNotIn('more time', said)
        self.assertTrue(transport.ended_words('review-unit', 'paused', label='Costs', kept=1).startswith(
            'Research paused during the independent check of “Costs”.'))
        self.assertTrue(transport.ended_words('review-unit', 'stopped', label='Is it so?', kept=1).startswith(
            'Research stopped during the independent check of “Is it so?” The checks'), 'one mark ends a question')


if __name__ == '__main__':
    unittest.main()
