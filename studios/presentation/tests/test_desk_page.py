"""The deck desk's page (deck-desk.js), run for real in page_harness.js: the start in three
steps, a desk deck's progress with only the look pick to ask for, and the desk itself, with a
card per slide under its section, the slide and whole-deck notes, Stop, the Outline tab and
Deliver.

Each view the page reads is what the runner's page answers for a real desk deck over the
tests' stand-ins, changed only where a test says so. Nothing starts an agent, looks at the real
computer or touches the network.
"""
import base64
import copy
import json
import subprocess
import unittest
from pathlib import Path
from datetime import UTC, datetime
from unittest import mock
from urllib.parse import urlencode

import runner_support
import test_desk
from test_desk import FORBIDDEN_WORDS, NODE, ok
from test_runner_page import PageCase

NOT_THERE = {'GET /api/run': [{'status': 404, 'body': {'error': 'There is no deck there.'}}]}
STARTED = {'POST /api/decks': [ok({'path': '/nowhere', 'id': 'x'})]}
WORDS_LINE = ('A note changes how the slide is drawn. To change its words, edit them on the '
              'Outline tab.')
NOTHING_NEEDED = 'Nothing needed from you. The deck opens here when it is ready.'
NO_RECORD = 'This computer has no record yet of how long that takes.'
LOOK_PAUSE = 'One thing needs you: pick the look. The deck is drawn in it.'
WAITS = ('The deck cannot be delivered yet: a change to it is still waiting or under way. '
         'Deliver when it is done.')
KEEP_CHOICES = ('Keep in library', 'Only this project')   # where a file added on the desk is kept


def cards_of(desk: dict) -> list:
    return [card for part in desk['sections'] for card in part['slides']]


def to(number: int) -> dict:
    """The step that chooses a slide in the desk's navigator."""
    return {'click': f'Slide {number}:'}


def plan_on(number: int):
    """A scripted plan job for a Selected changes deck: the second run of the slide's second
    object, made shorter."""
    def act(tools, job):
        spec = tools.job['artifacts']['patch']
        plan = {'sourceSha256': spec['sha256'], 'operations': [
            {'slide': number, 'object': '3', 'expectedHash': spec['objects'][f'{number}:3'],
             'runs': [{'index': 1, 'text': 'in minutes.'}]}]}
        made = tools.submit_artifact('patch', json.dumps(plan))
        assert made[0], made[1]
    return act


@unittest.skipUnless(NODE, 'Node is needed to run the page scripts without a browser')
class DeskPageCase(test_desk.ScriptedPage, PageCase):
    answers = test_desk.ScreenTests.answers
    setup_with = test_desk.ScreenTests.setup_with

    def setUp(self):
        super().setUp()
        self.brand.run.offers_looks = True
        self.brand.run.guides = True
        self.workers.outline_said = runner_support.LONG_OUTLINE

    def desk_deck(self, **changes) -> str:
        """A deck started from the desk's start with the brand's default look: it runs with
        no stop to the desk."""
        path = self.started(flow='desk', look='default', **changes)
        self.assertEqual(self.run_of(path)['gate']['name'], 'gate:build')
        self.assertTrue(self.run_of(path)['desk']['arrived'])
        return path

    def open_deck(self, path: str, view: dict, steps: list, **more) -> dict:
        """The deck's own screen, opened as a reload opens it, with `view` as its run. A saved
        record is checked as its screen opens, and the check answers `view` unless `more`
        says otherwise."""
        if (view or {}).get('saved_record'):
            more = {'POST /api/saved-check': [ok(view)], **more}
        return self.run_page(self.answers(**{'GET /api/run': [ok(view)], **more}), steps,
                             state={'screen': 'deck', 'path': path})

    def new_deck(self, steps: list, *, intake_title=False, strictIntake=False, **more) -> dict:
        if intake_title:
            steps = list(steps)
            at = next(i + 1 for i, step in enumerate(steps) if step.get("click") in ("An idea", "A document", "An existing deck"))
            if steps[at-1]['click'] == 'A document':
                steps[at:at] = [{'click': 'Paste the text'}, {'fill': 'The text', 'value': 'Synthetic notes.'}]
                at += 2
            elif steps[at-1]['click'] == 'An existing deck':
                steps[at:at] = [{'attach': 'The deck, as a .pptx',
                                 'files': [{'name': 'old.pptx', 'bytes': test_desk.DECK.decode('latin-1')}]}]
                at += 2  # Select the requested change before leaving Source.
            steps[at:at] = [{"fill": "A short title", "value": "Synthetic deck"}, {"intakePage": 0}]
        return self.run_page(self.answers(**{**STARTED, **NOT_THERE, **more}),
                             [{'click': 'New deck'}, *steps], strictIntake=strictIntake)


class StartTests(DeskPageCase):
    """Task 1.12: New deck opens the desk's start, in three numbered steps."""

    def test_the_start_is_three_numbered_steps(self):
        result = self.new_deck([{'snapshot': 'kinds'}, {'click': 'An idea'},
            {'snapshot': 'source'}, {'click': 'Next'}, {'snapshot': 'audience'},
            {'fill': 'A short title', 'value': 'Synthetic deck'}, {'click': 'Next'},
            {'snapshot': 'review'}], strictIntake=True)
        shots = result['snapshots']
        for key, title, primary in [('source', '1. What you start from', 'Next'),
                                    ('audience', '2. Audience and goal', 'Next'),
                                    ('review', '3. Review research and settings', 'Start')]:
            shot = shots[key]
            self.assertEqual([part for part in shot['parts'] if part[:2] in ('1.', '2.', '3.')], [title])
            self.assertEqual(shot['filled'], [primary])
            self.assertIn('Save and close', shot['buttons'])
            self.assertIn('Discard draft', shot['buttons'])
            self.assertNotIn('Review level', shot['sheet'])
        self.assertEqual(self.posts(result), [])
        self.assertGreater(shots['review']['intakePosts'], 0)


    def test_an_idea_sends_the_desk_form(self):
        result = self.new_deck([
            {'click': 'An idea'}, {'fill': 'A short title', 'value': 'Rolling restarts'},
            {'fill': 'What should they take away?', 'value': 'When capacity holds.'},
            {'fill': 'What should it cover? (optional)', 'value': ' Rollback first. '},
            {'intakePage': 2}, {'click': 'Advanced · Design'}, {'click': 'Pick it when the samples are drawn'}, {'click': 'Start'}])
        (address, body), = self.posts(result)
        self.assertEqual(address, '/api/decks')
        form = body['form']
        self.assertEqual((form['route'], form['flow'], form['look'], form['title'],
                          form['notes']),
                         ('scratch', 'desk', 'pick', 'Rolling restarts', 'Rollback first.'))
        for gone in ('review_level', 'review_seen', 'review_default', 'initial_review',
                     'reading'):
            self.assertNotIn(gone, form)
        # What the page sends is what the server takes: a deck on the desk.
        made = self.post('decks', body)
        shown = self.run_of(made['path'])
        self.assertIsNotNone(shown['desk'])
        self.assertEqual(shown['gate']['name'], 'gate:look')

    def test_the_look_choice_is_offered_with_the_default_named_second(self):
        result = self.new_deck([{'click': 'An idea'}, {'intakePage': 2}, {'click': 'Advanced · Design'}, {'snapshot': 'idea'},
                                {'click': 'Use the brand’s default look'},
                                {'fill': 'A short title', 'value': 'Rolling restarts'},
                                {'intakePage': 2}, {'snapshot': 'default'}, {'click': 'Start'}], intake_title=True)
        idea, default = result['snapshots']['idea'], result['snapshots']['default']
        looks = [name for name in idea['buttons']
                 if name in ('Pick it when the samples are drawn', 'Use the brand’s default look')]
        self.assertEqual(looks, ['Pick it when the samples are drawn',
                                 'Use the brand’s default look'])
        # The brand's default look is the start's own choice: the run does not stop for it
        # unless the person chooses to pick.
        self.assertEqual([name for name in idea['pressed'] if name in looks],
                         ['Use the brand’s default look'])
        self.assertIn('Use the brand’s default look', default['pressed'])
        (_, body), = self.posts(result)
        self.assertEqual(body['form']['look'], 'default')
        made = self.post('decks', body)
        self.assertEqual(self.run_of(made['path'])['gate']['name'], 'gate:build')

    def test_a_document_may_say_how_to_read_it(self):
        result = self.new_deck([
            {'click': 'A document'}, {'snapshot': 'document'},
            {'click': 'Paste the text'}, {'fill': 'The text', 'value': 'Synthetic notes.'},
            {'fill': 'A short title', 'value': 'Synthetic deck'},
            {'click': 'It is material to build from'}, {'snapshot': 'material'},
            {'click': 'Start'}])
        document, material = result['snapshots']['document'], result['snapshots']['material']
        for line in ('It lays out the slides', 'It is material to build from'):
            self.assertIn(line, document['buttons'])
        # Unset, the document is read first, as it is now.
        self.assertEqual([name for name in document['pressed']
                          if name.startswith('It ')], [])
        self.assertIn('It is read first, to tell a finished script from material to build '
                      'from.', document['sheet'])
        self.assertIn('It is material to build from', material['pressed'])
        (_, body), = self.posts(result)
        form = body['form']
        self.assertEqual((form['route'], form['flow'], form['reading'], form['source']),
                         ('document', 'desk', 'material', {'kind': 'paste',
                                                           'text': 'Synthetic notes.'}))
        made = self.post('decks', body)
        self.assertEqual(self.run_of(made['path'])['route'], 'document')

    def test_a_document_left_unread_sends_no_reading(self):
        result = self.new_deck([
            {'click': 'A document'}, {'click': 'Paste the text'},
            {'fill': 'The text', 'value': 'Synthetic notes.'},
            {'fill': 'A short title', 'value': 'Synthetic deck'}, {'click': 'Start'}])
        (_, body), = self.posts(result)
        self.assertNotIn('reading', body['form'])

    def test_research_offers_your_documents_your_sites_and_the_web(self):
        sites = ['blog.example.com/platform', 'docs.example.com']
        result = self.new_deck([
            {'click': 'A document'}, {'tick': 'Research the approved story'}, {'snapshot': 'research'},
            {'fill': 'What should the research answer? (optional)', 'value': 'Why?'},
            {'click': 'Paste the text'}, {'fill': 'The text', 'value': 'Synthetic notes.'},
            {'fill': 'A short title', 'value': 'Synthetic deck'}, {'click': 'Start'}],
            **{'GET /api/setup': [self.setup_with(research_sites=sites)]}, intake_title=True)
        shot = result['snapshots']['research']
        self.assertIn('Research from', shot['sheet'])
        for choice in ('your documents', 'your sites (2)', 'the public web'):
            self.assertIn(choice, shot['buttons'])
        self.assertEqual(shot['ticked'], ['Research the approved story', 'your documents'])
        self.assertIn('One Quick scan proposes a story. Edit and approve it before targeted research', shot['sheet'])
        self.assertNotIn('You approve the research plan', shot['sheet'])
        (_, body), = self.posts(result)
        self.assertEqual(body['form']['research_from'],
                         {'documents': True, 'sites': [], 'web': False})
        self.assertEqual(body['form']['research_questions'], ['Why?'])

    def test_the_source_comes_first_then_the_goal_then_the_settings(self):
        result = self.new_deck([{'click': 'An idea'}, {'snapshot': 'source'},
            {'click': 'Next'}, {'snapshot': 'goal'},
            {'fill': 'A short title', 'value': 'Synthetic deck'}, {'click': 'Next'},
            {'snapshot': 'settings'}, {'click': 'Advanced · Design, output and assistant'}, {'snapshot': 'options'}], strictIntake=True)
        shots = result['snapshots']
        self.assertIn('What should it cover? (optional)', shots['source']['fields'])
        self.assertNotIn('A short title', shots['source']['fields'])
        self.assertIn('A short title', shots['goal']['fields'])
        self.assertNotIn('Research the approved story', shots['goal']['buttons'])
        self.assertIn('Research the approved story', shots['settings']['buttons'])
        self.assertNotIn('Its model', shots['settings']['fields'])
        self.assertIn('Its model', shots['options']['fields'])
        self.assertIn('What happens after Start', shots['settings']['sheet'])
        self.assertEqual(shots['options']['keyedTwice'], [])
        self.assertEqual(self.posts(result), [])


    def test_start_checks_every_step_and_focuses_the_first_gap(self):
        result = self.new_deck([{'click': 'A document'}, {'click': 'Next'}, {'snapshot': 'source'},
            {'click': 'Paste the text'}, {'fill': 'The text', 'value': 'Notes'},
            {'click': 'Next'}, {'click': 'Next'}, {'snapshot': 'title'}], strictIntake=True)
        self.assertIn('Give it a title first.', result['snapshots']['title']['sheet'])
        missing = result['snapshots']['source']
        self.assertEqual(missing['posts'], 0)
        self.assertIn('Choose the file first.', missing['sheet'])
        self.assertEqual(missing['focus'], 'new-file')


    def plan_of(self, shot: dict) -> str:
        return shot['sheet'][shot['sheet'].index('What happens after Start'):]

    def test_an_idea_is_researched_whatever_a_document_was_marked(self):
        result = self.new_deck([
            {'click': 'A document'}, {'tick': 'Research the approved story'},
            {'click': 'It lays out the slides'}, {'intakePage': 2}, {'snapshot': 'script'},
            {'click': 'An idea'}, {'intakePage': 2}, {'snapshot': 'idea'}], intake_title=True)
        self.assertNotIn('Research the approved story', result['snapshots']['script']['buttons'])
        self.assertNotIn('Targeted research.', self.plan_of(result['snapshots']['script']))
        plan = self.plan_of(result['snapshots']['idea'])
        self.assertIn('Targeted research. Only the approved sections and questions', plan)
        self.assertLess(plan.index('Approve the slide story.'), plan.index('Approve the slide text.'))

    def test_a_redesign_lists_its_look_before_its_changes(self):
        default = self.get('setup').get('output')
        other = 'Google Slides' if default == 'pptx' else 'PowerPoint (.pptx)'
        result = self.new_deck([
            {'click': 'An existing deck'}, {'click': 'Redesign, keep content'},
            {'intakePage': 2}, {'click': 'Advanced · Design'}, {'click': 'Pick it when the samples are drawn'},
            {'intakePage': 2}, {'snapshot': 'pick'}, {'click': 'Use the brand’s default look'},
            {'intakePage': 2}, {'snapshot': 'default'},
            {'click': other}, {'intakePage': 2}, {'snapshot': 'changed'}], intake_title=True)
        shots = result['snapshots']
        # The runner reads the deck, draws the looks, waits for the pick, then changes it.
        pick = self.plan_of(shots['pick'])
        order = ['Pick the look.', 'The changes are made.', 'Review the deck.', 'Deliver.']
        self.assertEqual([pick.index(step) for step in order],
                         sorted(pick.index(step) for step in order))
        self.assertIn('Pick the look. The brand draws a slide in each of its looks', pick)
        self.assertIn('A brand with no looks to show uses its own, with no stop.', pick)
        self.assertNotIn('Approve the slide text.', pick)
        self.assertIn('Before the desk, it waits for you to pick the look.', pick)
        default_plan = self.plan_of(shots['default'])
        self.assertIn('The brand’s default look. The slides are designed in it, with no '
                      'stop.', default_plan)
        self.assertLess(default_plan.index('The brand’s default look.'),
                        default_plan.index('The changes are made.'))
        # The defaults line says when this deck no longer uses them.
        self.assertNotIn('Changed for this deck', shots['default']['sheet'])
        self.assertIn('Changed for this deck', shots['changed']['sheet'])
        self.assertIn(other, shots['changed']['sheet'])

    def test_a_finished_script_skips_research_even_after_changing_the_route(self):
        result = self.new_deck([
            {'click': 'A document'}, {'tick': 'Research the approved story'},
            {'fill': 'What should the research answer? (optional)', 'value': 'Why?'},
            {'click': 'It lays out the slides'}, {'click': 'Start'}], intake_title=True)
        (_, body), = self.posts(result)
        self.assertEqual(body['form']['reading'], 'spec')
        self.assertFalse(body['form']['research'])
        self.assertNotIn('research_from', body['form'])
        self.assertEqual(body['form']['research_questions'], [''])
        self.assertNotIn('research_inputs', body)

    def test_what_happens_after_start_follows_the_choices(self):
        result = self.new_deck([
            {'click': 'An idea'}, {'intakePage': 2}, {'click': 'Advanced · Design'}, {'click': 'Pick it when the samples are drawn'},
            {'intakePage': 2}, {'snapshot': 'idea'},
            {'click': 'Use the brand’s default look'}, {'intakePage': 2}, {'snapshot': 'default'},
            {'click': 'A document'}, {'click': 'Paste the text'}, {'fill': 'The text', 'value': 'Notes'},
            {'tick': 'Research the approved story'}, {'intakePage': 2}, {'snapshot': 'unread'},
            {'click': 'It lays out the slides'}, {'intakePage': 2}, {'snapshot': 'script'},
            {'click': 'It is material to build from'}, {'intakePage': 2}, {'snapshot': 'material'}], intake_title=True)
        shots = result['snapshots']

        def plan(name):
            sheet = shots[name]['sheet']
            return sheet[sheet.index('What happens after Start'):]

        idea = plan('idea')
        self.assertIn('Before the desk, it waits for you twice: to approve the slide text, '
                      'then to pick the look.', idea)
        self.assertNotIn('Research.', idea)
        self.assertIn('Once the text is approved, the brand draws a slide in each of its '
                      'looks', idea)
        # The look choice tells the plan again in place, with no stop for the default.
        default = plan('default')
        self.assertIn('Before the desk, it waits for you to approve the slide text.', default)
        self.assertIn('The brand’s default look.', default)
        self.assertNotIn('Pick the look.', default)
        # Research on a document whose reading is left to the runner is said as maybe; a
        # finished script is never researched; material is.
        self.assertIn('Approve the slide story. Only if your document turns out to be material to build '
                      'from.', plan('unread'))
        self.assertNotIn('Research.', plan('script'))
        self.assertIn('Targeted research. Only the approved sections and questions', plan('material'))
        for name in shots:
            self.assertNotIn('It stops once', shots[name]['text'])

    def test_another_kind_of_deck_keeps_what_was_typed_and_chosen(self):
        sites = ['blog.example.com/platform', 'docs.example.com']
        refused = {'status': 400, 'body': {'error': 'The workspace is busy.'}}
        result = self.new_deck([
            {'click': 'An idea'},
            {'fill': 'A short title', 'value': 'Rolling restarts'},
            {'fill': 'Who is it for?', 'value': 'Operators'},
            {'fill': 'What should they take away?', 'value': 'When capacity holds.'},
            {'fill': 'About how long, in minutes (optional)', 'value': '20'},
            {'click': 'A handout'}, {'click': 'Advanced · Design'}, {'click': 'Use the brand’s default look'},
            {'tick': 'Research the approved story'}, {'tick': 'your sites'},
            {'fill': 'What should the research answer? (optional)', 'value': 'Why now?'},
            {'click': 'A document'},
            {'attach': 'The document', 'files': [{'name': 'notes.md', 'bytes': '# Notes'}]},
            {'snapshot': 'document'},
            {'click': 'An existing deck'}, {'snapshot': 'existing'},
            {'attach': 'The deck, as a .pptx',
             'files': [{'name': 'old.pptx', 'bytes': test_desk.DECK.decode('latin-1')}]},
            {'click': 'A document'}, {'snapshot': 'back'},
            {'fill': 'A short title', 'value': ''}, {'click': 'Start'},
            {'snapshot': 'missing'},
            {'fill': 'A short title', 'value': 'Rolling restarts'}, {'click': 'Start'},
            {'snapshot': 'refused'}, {'click': 'Start'}],
            **{'GET /api/setup': [self.setup_with(research_sites=sites)],
               'POST /api/decks': [refused, ok({'path': '/nowhere', 'id': 'x'})]}, intake_title=True)
        shots = result['snapshots']
        typed = {'A short title': 'Rolling restarts', 'Who is it for?': 'Operators',
                 'What should they take away?': 'When capacity holds.',
                 'About how long, in minutes (optional)': '20'}
        for name in ('document', 'existing', 'back', 'refused'):
            with self.subTest(shot=name):
                shot = shots[name]
                self.assertEqual({key: shot['intakeValues'].get({'A short title':'new-title','Who is it for?':'new-audience','What should they take away?':'new-goal','About how long, in minutes (optional)':'new-minutes'}[key]) for key in typed}, typed)
                self.assertIn('A handout', shot['intakePressed'])
        # A document keeps the research and where it may look, and the look chosen.
        for name in ('document', 'back', 'refused'):
            with self.subTest(shot=name):
                shot = shots[name]
                self.assertIn('Research the approved story', shot['intakeTicked'])
                self.assertIn('your sites (2)', shot['intakeTicked'])
                self.assertEqual(shot['intakeValues']['research-questions'],
                                 'Why now?')
                self.assertIn('Use the brand’s default look', shot['intakePressed'])
                self.assertIn('Chosen: notes.md', shot['intakeText'])
        # Each kind keeps its own file: the deck is not offered the document, and the document
        # comes back when its kind does.
        self.assertIn('Nothing chosen yet.', shots['existing']['sheet'])
        self.assertNotIn('notes.md', shots['existing']['sheet'])
        self.assertNotIn('old.pptx', shots['back']['sheet'])
        self.assertIn('Give it a title first.', shots['missing']['sheet'])
        self.assertIn('Your answers are still here.', shots['refused']['sheet'])
        posted = [body for address, body in self.posts(result) if address == '/api/decks']
        self.assertEqual(len(posted), 2)
        self.assertEqual(posted[0], posted[1])
        form = posted[1]['form']
        self.assertEqual((form['route'], form['title'], form['audience'], form['goal'],
                          form['minutes'], form['delivery'], form['look'], form['research'],
                          form['research_questions'], form['source']),
                         ('document', 'Rolling restarts', 'Operators', 'When capacity holds.',
                          20, 'reading', 'default', True, ['Why now?'],
                          {'kind': 'upload', 'name': 'notes.md'}))
        self.assertEqual(form['research_from'], {'documents': True, 'sites': sites,
                                                 'web': True})
        self.assertEqual(set(posted[1]['uploads']), {'notes.md'})

    def test_an_existing_deck_shows_its_levels_on_the_first_step(self):
        result = self.new_deck([
            {'click': 'An existing deck'}, {'snapshot': 'existing'},
            {'click': 'Start'}, {'snapshot': 'missing'},
            {'click': 'Selected changes'}, {'snapshot': 'selected'},
            {'fill': 'Which slides, and what to fix', 'value': 'Slide 2: shorten it.'},
            {'click': 'Redesign, keep content'}, {'snapshot': 'redesign'},
            {'click': 'Selected changes'},
            {'attach': 'The deck, as a .pptx',
             'files': [{'name': 'old.pptx', 'bytes': test_desk.DECK.decode('latin-1')}]},
            {'fill': 'A short title', 'value': 'Old deck'}, {'click': 'Start'}])
        shots = result['snapshots']
        existing, selected = shots['existing'], shots['selected']
        self.assertEqual([part for part in existing['parts'] if part[:2] in ('1.', '2.', '3.')],
                         ['1. What you start from'])
        sheet = existing['sheet']
        first = sheet[sheet.index('1. What you start from'):]
        for level in ('Brand only', 'Polish', 'Redesign, keep content', 'Full rework',
                      'Selected changes'):
            self.assertIn(level, first)
        self.assertNotIn('Which slides, and what to fix', existing['fields'])
        # The deck itself is in the first step, before its levels; an existing deck has no
        # research, and no look to pick until it is redesigned.
        self.assertLess(first.index('The deck, as a .pptx'), first.index('Brand only'))
        for gone in ('Research the approved story', 'Pick it when the samples are drawn', 'Review level',
                     'Where it stops'):
            self.assertNotIn(gone, sheet)
        self.assertIn('Choose the file first.', shots['missing']['sheet'])
        self.assertEqual(shots['missing']['posts'], 0)
        self.assertIn('Which slides, and what to fix', selected['fields'])
        first = selected['sheet']
        self.assertIn('Which slides, and what to fix', first)
        self.assertIn('Pick it when the samples are drawn', shots['redesign']['intakeText'])
        self.assertNotIn('Which slides, and what to fix', shots['redesign']['fields'])
        (_, body), = self.posts(result)
        form = body['form']
        self.assertEqual((form['route'], form['flow'], form['level'], form['selected'],
                          form['source'], form['title']),
                         ('existing', 'desk', 'selected', 'Slide 2: shorten it.',
                          {'kind': 'upload', 'name': 'old.pptx'}, 'Old deck'))
        self.assertFalse(form['research'])
        for gone in ('review_level', 'review_seen', 'review_default', 'initial_review'):
            self.assertNotIn(gone, form)
        # What the page sends is what the server takes: a deck on the desk.
        self.workers.then('patch', plan_on(2))
        made = self.post('decks', body)
        shown = self.run_of(made['path'])
        self.assertIsNotNone(shown['desk'])
        self.assertEqual(shown['gate']['name'], 'gate:build', shown['sentence'])


NO_SOURCES = 'Add readable sources or allow additional external search before starting.'


class ResearchStartTests(DeskPageCase):
    """Issue #255: Start with Research the approved story on, through the shared source editor the page
    loads (research.js), for a deck from an idea and one from a document, with sources and
    without. Each answer the editor reads is the runner's own for that request, and the deck
    is started by sending the runner what the page sent."""

    TEXT = 'Synthetic reference: rolling restarts keep one instance serving.'

    def drafts(self, *steps) -> list:
        """The runner's answers to the source editor, in order: the draft it creates, then
        each change. A step is ('text', words) or ('external', on)."""
        made = [self.post('research-sources', {'action': 'create'})]
        for kind, value in steps:
            last = {'id': made[-1]['id'], 'expected': made[-1]['revision']}
            if kind == 'text':
                made.append(self.post('research-sources', {**last, 'action': 'capture',
                                                           'kind': 'text',
                                                           'name': 'Pasted notes',
                                                           'text': value}))
            else:
                made.append(self.post('research-sources', {**last, 'action': 'configure',
                                                           'external': value}))
        return [ok(one) for one in made]

    def goal(self) -> list:
        return [{'fill': 'A short title', 'value': 'Rolling restarts'},
                {'fill': 'Who is it for?', 'value': 'Platform teams'},
                {'fill': 'What should they take away?', 'value': 'When capacity holds.'}]

    def start(self, route_steps: list, steps: list, drafts: list, more=None, **plan) -> dict:
        return self.run_page(self.answers(**{**STARTED, **NOT_THERE,
                                             'POST /api/research-sources': drafts,
                                             **(more or {})}),
                             [{'click': 'New deck'}, *route_steps, *self.goal(),
                              {'tick': 'Research the approved story'}, *steps,
                              {'click': 'Start'}, {'snapshot': 'started'}],
                             research=True, **plan)

    def started_here(self, result: dict) -> dict:
        """The deck the runner starts from what the page sent, and the body it was sent."""
        body = next(body for address, body in self.posts(result) if address == '/api/decks')
        self.assertLessEqual({'form', 'uploads', 'research_inputs'}, set(body))
        self.assertLessEqual(set(body), {'form', 'uploads', 'research_inputs', 'library'})
        with mock.patch.object(self.engine, 'wake'):
            made = self.post('decks', body)
        return self.engine._load(Path(made['path'])), body

    def pasted(self) -> list:
        return [{'click': 'Paste text'}, {'fill': 'Source text', 'value': self.TEXT},
                {'click': 'Add text'}]

    def test_an_idea_with_a_pasted_source_starts_and_is_researched(self):
        result = self.start([{'click': 'An idea'}], self.pasted(),
                            self.drafts(('text', self.TEXT)))
        shot = result['snapshots']['started']
        self.assertNotIn(NO_SOURCES, shot['text'])
        self.assertEqual(shot['sheet'], '', 'the sheet closes once the deck is started')
        record, body = self.started_here(result)
        self.assertTrue(body['form']['research'])
        self.assertEqual(body['form']['research_from'],
                         {'documents': True, 'sites': [], 'web': False})
        self.assertEqual(record['form']['research_from'],
                         {'documents': True, 'sites': [], 'web': False})
        self.assertEqual(record['research_inputs']['count'], 1)
        # Its run researches first: the research stop is among its steps.
        from runner import stages
        self.assertIn('gate:research', {step.name for step in stages.steps(record)})

    def test_an_idea_with_no_sources_is_refused_beside_them(self):
        result = self.start([{'click': 'An idea'}], [], self.drafts())
        shot = result['snapshots']['started']
        self.assertEqual(shot['posts'], 1, 'only the source draft is made')
        self.assertIn(NO_SOURCES, shot['sheet'])
        self.assertIn('Complete this step before continuing.', shot['sheet'])
        # The first gap is where sources are added.
        self.assertEqual(shot['focusKey'], 'research-urls')

    def test_an_idea_with_no_sources_starts_once_external_search_is_allowed(self):
        result = self.start([{'click': 'An idea'}],
                            [{'click': 'Start'}, {'snapshot': 'refused'},
                             {'tick': 'Search for additional external sources'},
                             {'snapshot': 'allowed'}],
                            self.drafts(('external', True)))
        self.assertIn(NO_SOURCES, result['snapshots']['refused']['sheet'])
        # Once the sources can be used, the refusal goes.
        self.assertNotIn(NO_SOURCES, result['snapshots']['allowed']['sheet'])
        record, body = self.started_here(result)
        self.assertEqual(body['form']['research_from'],
                         {'documents': False, 'sites': [], 'web': True})
        self.assertEqual(record['research_inputs']['count'], 0)
        self.assertEqual(record['form']['research_from']['web'], True)

    def document(self) -> list:
        return [{'click': 'A document'}, {'click': 'Paste the text'},
                {'fill': 'The text', 'value': 'Synthetic notes to build from.'}]

    def test_a_document_with_a_pasted_source_starts_and_is_researched(self):
        result = self.start(self.document(), [{'snapshot': 'research'}, *self.pasted()],
                            self.drafts(('text', self.TEXT)))
        self.assertIn('Your source document is included with these references.',
                      result['snapshots']['research']['sheet'])
        self.assertEqual(result['snapshots']['started']['sheet'], '')
        record, body = self.started_here(result)
        self.assertEqual(body['form']['route'], 'document')
        self.assertEqual(record['research_inputs']['count'], 1)
        self.assertTrue(record['form']['research_from']['documents'])

    def test_a_document_with_no_other_sources_starts_on_its_own(self):
        result = self.start(self.document(), [], self.drafts())
        shot = result['snapshots']['started']
        self.assertNotIn(NO_SOURCES, shot['text'])
        self.assertEqual(shot['sheet'], '')
        record, body = self.started_here(result)
        self.assertEqual(body['form']['research_from'],
                         {'documents': True, 'sites': [], 'web': False})
        self.assertEqual(record['research_inputs']['count'], 0)

    # --- the research choices are form checkboxes, and say what will happen (item 5) -------

    def test_research_first_and_external_search_are_checkboxes_that_say_what_happens(self):
        result = self.start([{'click': 'An idea'}],
                            [{'snapshot': 'only'},
                             {'tick': 'Search for additional external sources'},
                             {'snapshot': 'web'}],
                            self.drafts(('external', True)))
        only, web = result['snapshots']['only'], result['snapshots']['web']
        # Both are native checkboxes in a label, ticked as the choices stand.
        self.assertEqual(only['ticked'], ['Research the approved story'])
        self.assertEqual(web['ticked'], ['Research the approved story',
                                         'Search for additional external sources'])
        self.assertEqual(only['chosen'], [], 'no chip button is left for Research the approved story')
        self.assertIn('Only your sources are used. Tick to also search the web.', only['sheet'])
        self.assertIn('Your sources are used, and the public web is searched too.', web['sheet'])
        for shot in (only, web):
            self.assertNotIn('Use supplied sources', shot['sheet'])

    # --- the start's sources and the desk's Sources card (#255, item 3) ---------------------

    def library(self):
        """A disposable Document Library holding one readable brief."""
        import os
        import tempfile
        from studio_core import document_library
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        patcher = mock.patch.dict(os.environ, {'STUDIOS_LIBRARY': place.name + '/library'})
        patcher.start()
        self.addCleanup(patcher.stop)
        return document_library.opened(create=True).add_upload(
            'brief.md', b'# Brief\n\nCapacity holds with two instances.\n')

    def test_the_start_offers_the_desks_add_from_library_and_keep_choice(self):
        result = self.start([{'click': 'An idea'}], [{'snapshot': 'sources'}], self.drafts())
        shot = result['snapshots']['sources']
        for offered in ('Add links', 'Choose files', 'Paste text', 'Add from library',
                        'Use saved research'):
            self.assertIn(offered, shot['buttons'])
        # An uploaded file is kept in the library unless Only this project, as on the desk.
        self.assertIn('Where an uploaded file is kept', shot['sheet'])
        self.assertEqual([name for name in shot['pressed'] if name in KEEP_CHOICES],
                         ['Keep in library'])

    def test_a_library_document_chosen_at_the_start_is_pinned_as_a_deck_source(self):
        from runner import documents
        brief = self.library()
        pick = {'id': brief['id'], 'revision': brief['revision']}
        read = self.post('library-document', pick)
        result = self.start([{'click': 'An idea'}],
                            [{'click': 'Add from library'}, {'snapshot': 'picked'}],
                            self.drafts(), {'POST /api/library-document': [ok(read)]},
                            library=[pick])
        picked = result['snapshots']['picked']
        self.assertEqual(result['library'], [{'studio': 'presentation', 'max': 40,
                                              'refocus': 'research-library'}])
        self.assertIn('brief\nFrom the Document Library, revision 1', picked['sheet'])
        self.assertIn('Remove brief', picked['buttons'])
        # The library document is research's own material: no other source is needed.
        self.assertNotIn('Add material here', picked['sheet'])
        self.assertEqual(result['snapshots']['started']['sheet'], '')
        record, body = self.started_here(result)
        self.assertEqual(body['library'], [pick])
        self.assertEqual(body['form']['research_from'],
                         {'documents': True, 'sites': [], 'web': False})
        root = self.deck_root(record)
        listed = documents.listed(root)
        self.assertEqual([(one['title'], one['library']['id']) for one in listed],
                         [('brief', brief['id'])])
        sources = self.engine._desk_view(root, record)['sources']
        self.assertEqual([one['title'] for one in sources], ['brief'])

    def document_with_library(self, library) -> dict:
        """What the page sends for a researched deck from a pasted document, with `library`."""
        draft = self.post('research-sources', {'action': 'create'})
        return {'form': {**runner_support.FORM, 'flow': 'desk', 'route': 'document',
                         'research': True, 'source': {'kind': 'paste',
                                                      'text': 'The talk, slide by slide.'}},
                'uploads': {}, 'library': library,
                'research_inputs': {'id': draft['id'], 'expected': draft['revision']}}

    def test_a_library_pick_beside_a_document_is_never_read_as_that_document(self):
        # Review of #255: the outline and the classification read the person's document
        # alone; a library pick beside it is a separately labelled supporting source.
        from runner.steps import intake, outline
        brief = self.library()
        with mock.patch.object(self.engine, 'wake'):
            made = self.post('decks', self.document_with_library(
                [{'id': brief['id'], 'revision': brief['revision']}]))
        root = Path(made['path'])
        # The intake step takes the pasted document in, beside the pin.
        intake.take_document(root, {'kind': 'paste', 'text': 'The talk, slide by slide.'})
        self.assertEqual(list(outline._document_texts(root)), ['Pasted text'])
        self.assertEqual(list(outline._supporting_texts(root)), ['Supporting source: brief'])
        record = self.engine._load(root)
        shown = self.engine._show_classify(root, record)
        self.assertEqual([one['title'] for one in shown['documents']], ['Pasted text'])

    def test_a_bad_library_pick_is_refused_before_anything_is_made(self):
        from runner import decks as deck_files
        before = sorted(path.parent for path in self.engine.space().root.rglob(deck_files.RUN))
        # A malformed pick is the request's fault.
        for bad in ([{'id': 'x'}], [{'id': 'a' * 32, 'revision': '1'}], 'brief'):
            with self.subTest(bad=bad):
                self.post('decks', self.document_with_library(bad), expect=400)
        # One that is well formed but not in the library makes nothing, not even a commit.
        self.library()
        commits = self.engine.space().repo
        log = subprocess.run(['git', '-C', str(commits), 'rev-list', '--all',
                                             '--count'], capture_output=True, text=True).stdout
        refused = self.post('decks', self.document_with_library(
            [{'id': 'f' * 32, 'revision': 1}]), expect=409)
        self.assertIn('error', refused)
        after = sorted(path.parent for path in self.engine.space().root.rglob(deck_files.RUN))
        self.assertEqual(after, before)
        self.assertEqual(subprocess.run(
            ['git', '-C', str(commits), 'rev-list', '--all', '--count'],
            capture_output=True, text=True).stdout, log)

    def test_add_from_library_waits_once_forty_are_chosen(self):
        brief = self.library()
        read = self.post('library-document', {'id': brief['id'], 'revision': brief['revision']})
        picks = [{'id': f'{number:032x}', 'revision': 1} for number in range(40)]
        result = self.start([{'click': 'An idea'}],
                            [{'click': 'Add from library'}, {'snapshot': 'full'},
                             {'click': 'Add from library'}],
                            self.drafts(), {'POST /api/library-document': [ok(read)]},
                            library=picks)
        full = result['snapshots']['full']
        self.assertEqual([asked['max'] for asked in result['library']], [40])
        self.assertIn('Add from library', full['off'])
        self.assertIn('40 documents from the library is the most a new deck takes. Remove one '
                      'to add another.', full['sheet'])
        # The second press asks for nothing more, and Start sends the forty.
        body = next(body for address, body in self.posts(result) if address == '/api/decks')
        self.assertEqual(body['library'], picks)

    def deck_root(self, record: dict):
        """The folder of the one deck the runner started here."""
        found = [path.parent for path in self.engine.space().root.rglob('run.json')
                 if '.research-sources' not in path.parts]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def test_the_desk_lists_the_sources_research_was_given_at_the_start(self):
        from studio_core import research_sources
        from runner import documents
        result = self.start([{'click': 'An idea'}], self.pasted(),
                            self.drafts(('text', self.TEXT)))
        record, _ = self.started_here(result)
        root = self.deck_root(record)
        sources = self.engine._desk_view(root, record)['sources']
        self.assertEqual([(one['title'], one['readable'], one['given']) for one in sources],
                         [('Pasted notes', True, 'given at the start, for research')])
        # Every source research reads is listed, and the words jobs read them too.
        read = [*documents.sources(root)[0],
                *research_sources.sources(root, record['research_inputs'])[0]]
        self.assertEqual(len(read), len(sources))
        self.assertIn(self.TEXT, self.engine._desk_sources(root, record))
        # The card says where it came from.
        path = self.desk_deck()
        view = self.run_of(path)
        view['desk']['sources'] = sources
        shot = self.open_deck(path, view, [{'snapshot': 'desk'}])['snapshots']['desk']
        self.assertIn('Pasted notes · given at the start, for research', shot['text'])
        self.assertNotIn('No sources yet.', shot['text'])


class NamesTests(DeskPageCase):
    """#255, item 4: each kind of deck has one name on Home, New deck, a deck's header and
    the Decks filter, and the brand one name at the start and at the look."""

    KINDS = ('From an idea', 'From a document', 'From an existing deck')
    OLD = ('Start from scratch', 'From scratch', 'Start from a document',
           'Redesign an existing deck')

    def test_each_kind_of_deck_has_one_name_everywhere(self):
        path = self.desk_deck()
        result = self.run_page(self.answers(), [
            {'snapshot': 'home'}, {'click': 'New deck'}, {'snapshot': 'new'},
            {'click': 'Cancel'}, {'click': 'Decks'}, {'snapshot': 'decks'}])
        shots = {**result['snapshots'], **self.open_deck(
            path, self.run_of(path), [{'snapshot': 'deck'}])['snapshots']}
        for kind in self.KINDS:
            self.assertIn(kind, shots['home']['buttons'])
        self.assertEqual(shots['decks']['lists']['How it began'], ['Any', *self.KINDS])
        self.assertIn('From an idea', shots['deck']['text'])
        # New deck asks what it starts from, by the same names.
        for kind in ('An idea', 'A document', 'An existing deck'):
            self.assertTrue(any(name.startswith(kind) for name in shots['new']['buttons']))
        for name, shot in shots.items():
            for gone in self.OLD:
                with self.subTest(shot=name, gone=gone):
                    self.assertNotIn(gone, shot['text'] + shot['sheet'])

    def test_the_start_names_the_brand_as_the_look_does(self):
        result = self.new_deck([{'click': 'An idea'}, {'fill':'A short title','value':'Synthetic deck'}, {'intakePage':2}, {'snapshot':'idea'}])
        self.assertIn('Example Co (light) · ',
                      result['snapshots']['idea']['sheet'])


class ProgressTests(DeskPageCase):
    """Task 1.13: before the desk, progress, with only the look pick to ask for."""

    def working(self, path: str, **changes) -> dict:
        """The desk deck as it is while its first steps run, before it reaches the desk."""
        shown = self.run_of(path)
        desk = {**shown['desk'], 'arrived': False, 'working': None,
                'progress': {'minutes_left': None,
                             'started_at': datetime.now(UTC).isoformat()}}
        shown.update({'state': 'working', 'gate': None, 'sentence': 'Drafting the outline.',
                      'desk': desk, 'question': None, 'problem': None, **changes})
        return shown

    def test_progress_says_nothing_is_needed_and_how_long(self):
        path = self.desk_deck()
        view = self.working(path)
        result = self.open_deck(path, view, [{'snapshot': 'progress'}])
        shot = result['snapshots']['progress']
        lines = shot['text'].split('\n')
        at = lines.index(NOTHING_NEEDED)
        self.assertEqual(lines[at + 1], NO_RECORD)
        self.assertEqual(shot['ledes'], [NOTHING_NEEDED])
        self.assertIn('Drafting the outline.', shot['text'])
        self.assertEqual(shot['filled'], [])
        # A record of the steps here says how long, in piece 3's words.
        timed = self.working(path)
        timed['desk']['progress']['minutes_left'] = 4
        shot = self.open_deck(path, timed, [{'snapshot': 'timed'}])['snapshots']['timed']
        self.assertIn('Nothing needed from you. The deck opens here when it is ready, in about '
                      '4 minutes.', shot['text'])
        self.assertNotIn(NO_RECORD, shot['text'])

    def test_before_the_desk_the_parts_list_says_what_is_made_and_what_is_to_come(self):
        # GitHub issue #544: the slide story, the slide text and the look have the desk's list
        # of parts down the left, from the deck's own steps.
        self.engine.content_first = True
        path = self.started(flow='desk', look='pick')
        text = self.run_of(path)
        self.assertEqual(text['gate']['name'], 'gate:outline')
        self.assertFalse(text['desk']['arrived'])
        result = self.open_deck(path, text, [
            {'snapshot': 'text'}, {'click': 'Look'}, {'snapshot': 'look'}, {'back': True},
            {'snapshot': 'back'}])
        shots = result['snapshots']
        self.assertEqual(shots['text']['partsList'], [['Deck', [
            '> Slide text, Needs you', 'Look, Queued', 'Slides, Queued']]])
        self.assertLayout(shots['text'])
        # A part still to be made says so above the work, which stays where it was.
        self.assertIn('> Look, Queued', shots['look']['partsList'][0][1])
        lines = shots['look']['text'].split('\n')
        at = lines.index('Not made yet. It is made after the slide text.')
        self.assertEqual(lines[at - 1], 'Look')
        self.assertIn('Review slide text', lines)
        self.assertEqual(shots['look']['state']['deskPart'], 'look')
        self.assertEqual(shots['look']['filled'], shots['text']['filled'])
        self.assertIn('> Slide text, Needs you', shots['back']['partsList'][0][1])
        self.assertNotIn('Not made yet. It is made after the slide text.', shots['back']['text'])
        # Approved, the slide text is made, and the look waits on the person.
        self.decided(path, 'gate:outline', expected=text['gate']['expected'])
        look = self.run_of(path)
        self.assertEqual(look['gate']['name'], 'gate:look')
        result = self.open_deck(path, look, [{'snapshot': 'look'}, {'click': 'Slide text'},
                                             {'snapshot': 'made'}])
        shots = result['snapshots']
        self.assertEqual(shots['look']['partsList'], [['Deck', [
            'Slide text, Done', '> Look, Needs you', 'Slides, Queued']]])
        self.assertIn('Approved. On the desk it is the Outline, where its words can still be '
                      'changed.', shots['made']['text'])
        # While it is drawn, the part being made is the one shown, and the work is in the middle.
        drawing = copy.deepcopy(look)
        drawing.update(state='working', gate=None, sentence='Building the slides.')
        for row in drawing['timeline']:
            row['state'] = 'upcoming' if row['stage'] == 'build' else 'done'
        next(row for row in drawing['timeline'] if row['stage'] == 'build')['state'] = 'current'
        shot = self.open_deck(path, drawing, [{'snapshot': 'drawing'}])['snapshots']['drawing']
        self.assertEqual(shot['partsList'], [['Deck', ['Slide text, Done', 'Look, Done',
                                                       '> Slides, Writing']]])
        self.assertIn(NOTHING_NEEDED, shot['text'])
        self.assertLayout(shot)
        # A researched deck lists its slide story and its research first, each in its turn.
        scanning = copy.deepcopy(drawing)
        scanning['timeline'] = [
            {'name': 'intake-source', 'stage': 'intake', 'label': 'Get', 'state': 'done'},
            {'name': 'scan', 'stage': 'story', 'label': 'Scan', 'state': 'current'},
            {'name': 'gate:story', 'stage': 'story', 'label': 'Story', 'state': 'upcoming'},
            {'name': 'research', 'stage': 'research', 'label': 'Do', 'state': 'upcoming'},
            *[{**row, 'state': 'upcoming'} for row in drawing['timeline']
              if row['stage'] in ('outline', 'look', 'build')]]
        shot = self.open_deck(path, scanning, [{'snapshot': 'scan'}])['snapshots']['scan']
        self.assertEqual(shot['partsList'], [['Deck', [
            '> Slide story, Writing', 'Research, Queued', 'Slide text, Queued', 'Look, Queued',
            'Slides, Queued']]])

    def test_the_look_pause_leads_the_screen(self):
        path = self.started(flow='desk', look='pick')
        view = self.run_of(path)
        self.assertEqual(view['gate']['name'], 'gate:look')
        self.assertFalse(view['desk']['arrived'])
        looks = view['gate']['offered']['looks']
        picked = self.run_of(path)
        result = self.open_deck(path, view, [
            {'snapshot': 'pause'}, {'click': looks[1]['name']},
            {'click': 'Draw the deck in this look'}, {'snapshot': 'picked'}],
            **{'POST /api/desk-look': [ok(picked)]})
        pause = result['snapshots']['pause']
        self.assertEqual(pause['parts'][0], 'Pick the look')
        # The brand by the name New deck gives it, not its ID (#255).
        self.assertIn('Made in Example Co (light).', pause['text'])
        lines = pause['text'].split('\n')
        self.assertEqual(lines[lines.index('Pick the look') + 1], LOOK_PAUSE)
        self.assertEqual(pause['filled'], ['Draw the deck in this look'])
        # The pick is the only thing asked: nothing else on the screen is a decision.
        for gone in ('Approve', 'Ask for changes', 'Choose another brand', NOTHING_NEEDED):
            self.assertNotIn(gone, pause['buttons'] + [pause['text']])
        self.assertEqual(self.posts(result),
                         [('/api/desk-look', {'path': path, 'look': looks[1]['id']})])
        # What the page sends is what the server takes.
        after = self.post('desk-look', {'path': path, 'look': looks[1]['id']})
        self.assertEqual(after['gate']['name'], 'gate:build')

    def test_the_brands_default_look_is_chosen_until_another_is_picked(self):
        """#256: Draw works straight away, with the brand's default."""
        path = self.started(flow='desk', look='pick')
        view = self.run_of(path)
        offered = view['gate']['offered']
        self.assertEqual(offered['default'], offered['looks'][0]['id'])
        result = self.open_deck(path, view, [
            {'snapshot': 'pause'}, {'click': 'Draw the deck in this look'}],
            **{'POST /api/desk-look': [ok(view)]})
        self.assertEqual(self.posts(result), [('/api/desk-look', {
            'path': path, 'look': offered['default']})])
        # Without a default, a look is still asked for before anything is sent.
        bare = copy.deepcopy(view)
        bare['gate']['offered']['default'] = None
        result = self.open_deck(path, bare, [
            {'click': 'Draw the deck in this look'}, {'snapshot': 'unpicked'}])
        self.assertIn('Pick a look first.', result['snapshots']['unpicked']['text'])
        self.assertEqual(self.posts(result), [])

    def test_the_looks_are_one_radio_group_for_the_keyboard(self):
        """#256: one Tab stop; the arrow keys move the choice, and Space picks."""
        path = self.started(flow='desk', look='pick')
        view = self.run_of(path)
        looks = view['gate']['offered']['looks']
        first, second = looks[0]['name'], looks[1]['name']
        result = self.open_deck(path, view, [
            {'snapshot': 'pause'}, {'press': 'ArrowRight', 'on': first}, {'snapshot': 'moved'},
            {'press': 'ArrowLeft', 'on': second}, {'snapshot': 'back'},
            {'press': 'End', 'on': first}, {'click': 'Draw the deck in this look'}],
            **{'POST /api/desk-look': [ok(view)]})
        shots = result['snapshots']
        self.assertEqual(shots['pause']['radios'], [[first, 'true', 0], [second, 'false', -1]])
        self.assertEqual(shots['moved']['radios'], [[first, 'false', -1], [second, 'true', 0]])
        self.assertEqual(shots['moved']['focus'], second)
        self.assertEqual(shots['back']['radios'], [[first, 'true', 0], [second, 'false', -1]])
        self.assertEqual(self.posts(result), [('/api/desk-look', {
            'path': path, 'look': looks[-1]['id']})])

    def test_a_question_and_a_problem_come_before_progress(self):
        path = self.desk_deck()
        view = self.working(path, question={'id': 'q1', 'from': 'The worker drafting the outline',
                                            'text': 'Should rollback come first?'},
                            problem={'state': 'failed', 'why': 'The outline step timed out.',
                                     'action': 'more-time', 'seconds': 600})
        result = self.open_deck(path, view, [{'snapshot': 'asked'}])
        shot = result['snapshots']['asked']
        text = shot['text']
        asked = text.index('Should rollback come first?')
        failed = text.index('The outline step timed out.')
        self.assertLess(asked, failed)
        self.assertLess(failed, text.index(NOTHING_NEEDED) if NOTHING_NEEDED in text
                        else text.index('Drafting the outline.'))
        self.assertEqual(shot['parts'][0], 'Needs you')
        self.assertIn('Give it more time and try again', shot['buttons'])
        self.assertEqual(shot['filled'], ['Send answer'])

    def test_a_note_on_a_preview_is_one_note_box(self):
        path = self.desk_deck()
        progress = {'incomplete': False, 'slides': [
            {'ref': 'a' * 32, 'number': 3, 'title': 'Capacity holds', 'part': 'section-1',
             'revision': 'b' * 64}]}
        view = self.working(path, build_progress=progress)
        result = self.open_deck(path, view, [
            {'snapshot': 'previews'},
            {'fill': 'How should this slide change?', 'value': 'Fewer words.'},
            {'click': 'Send note'}, {'snapshot': 'sent'}],
            **{'POST /api/build-feedback': [ok(view)]})
        shot = result['snapshots']['previews']
        self.assertIn('Slides taking shape', shot['parts'])
        self.assertIn('How should this slide change?', shot['text'])
        self.assertIn('Send note', shot['buttons'])
        for gone in ('Send slide feedback', 'Note for the next step',
                     'Ask for changes to this slide'):
            self.assertNotIn(gone, shot['text'])
            self.assertNotIn(gone, shot['buttons'])
        self.assertEqual(self.posts(result), [('/api/build-feedback', {
            'path': path, 'ref': 'a' * 32, 'note': 'Fewer words.', 'number': 3})])


class DeskTests(DeskPageCase):
    """Task 1.14: the desk, with its cards, notes, Stop, the Outline tab and Deliver."""

    def test_the_desk_is_a_navigator_beside_one_slide(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [{'snapshot': 'desk'}, to(3), {'snapshot': 'three'},
                                             {'click': 'Next slide'}, {'snapshot': 'four'}])
        shot, three, four = (result['snapshots'][name] for name in ('desk', 'three', 'four'))
        self.assertEqual(shot['filled'], ['Deliver'])
        self.assertEqual(shot['toolbar'][0], {'name': 'Deliver', 'filled': True, 'quiet': False})
        self.assertIn('Download', [control['name'] for control in shot['toolbar']])
        # The deck's parts down the left: the Outline, then each section with its slides, the
        # one whose slide is shown marked. They replace the Slides and Outline tabs.
        self.assertEqual(shot['partsList'], [['Deck', ['Outline', '> Cover, 1 slide',
            'Section 1, 3 slides', 'Section 2, 3 slides', 'Closing, 1 slide']]])
        self.assertNotIn('Slides', shot['buttons'])
        self.assertEqual(three['partsList'][0][1][2], '> Section 1, 3 slides',
                         'choosing a slide marks its section')
        numbered = [part['number'] for part in view['desk']['sections'] if not part['lead']]
        self.assertEqual(numbered, [1, 2])
        # The navigator names every slide; the first is the one shown.
        cards = cards_of(view['desk'])
        for card in cards:
            self.assertTrue(any(name.startswith(f"Slide {card['number']}: ")
                                for name in shot['buttons']), card['number'])
        self.assertEqual([name for name in shot['current'] if name.startswith('Slide')],
                         [f"Slide 1: {cards[0]['words']['title']}"])
        self.assertIn('Slide 1 of 8', shot['text'].split('\n'))
        lead = [card['number'] for card in cards if card['lead']]
        self.assertEqual(lead, [1, 8])
        # A lead slide takes no note; a content slide takes one, and only it is shown.
        self.assertFalse([name for name in shot['buttons'] if name.startswith('Redraw slide')])
        self.assertIn('Slide 3 · Section 1', three['parts'])
        self.assertEqual([name for name in three['buttons'] if name.startswith('Redraw slide')],
                         ['Redraw slide 3'])
        self.assertEqual(three['text'].count('How should this slide change?'), 1)
        # The focus stays on what was pressed: the slide in the navigator, then Next.
        self.assertEqual(three['focus'], three['current'][-1])
        self.assertTrue(three['focus'].startswith('Slide 3: '))
        self.assertIn('Slide 4 of 8', four['text'].split('\n'))
        self.assertEqual(four['focus'], 'Next slide')
        self.assertEqual([name for name in four['buttons'] if name.startswith('Redraw slide')],
                         ['Redraw slide 4'])
        # No card holds another.
        for one in (shot, three, four):
            self.assertEqual(one['nested'], 0)

    def test_a_slide_note_shows_its_price_and_posts_the_deck_on_screen(self):
        path = self.desk_deck()
        view = self.run_of(path)
        card = next(card for card in cards_of(view['desk']) if card['number'] == 3)
        self.assertTrue(card['price'])
        after = copy.deepcopy(view)
        result = self.open_deck(path, view, [
            to(3), {'snapshot': 'desk'}, {'click': 'Redraw slide 3'}, {'snapshot': 'empty'},
            {'fill': 'How should this slide change? Slide 3', 'value': 'Shorter.'},
            {'click': 'Redraw slide 3'}, {'snapshot': 'sent'}],
            **{'POST /api/desk-note': [ok(after)]})
        shots = result['snapshots']
        self.assertIn(card['price'], shots['desk']['text'])
        self.assertIn('Say how the slide should change.', shots['empty']['text'])
        self.assertEqual(self.posts(result), [('/api/desk-note', {
            'path': path, 'number': 3, 'note': 'Shorter.', 'expected': view['desk']['expected']})])
        # What the page sends is what the server takes.
        done = self.post('desk-note', {'path': path, 'number': 3, 'note': 'Shorter.',
                                       'expected': view['desk']['expected']})
        noted = next(one for one in cards_of(done['desk']) if one['number'] == 3)
        self.assertEqual(noted['note']['status'], 'done')

    def test_the_outline_tab_line_is_gone_once_words_are_edited_here(self):
        path = self.desk_deck()
        view = self.run_of(path)
        content = [card for card in cards_of(view['desk']) if not card['lead']]
        shot = self.open_deck(path, view, [to(content[0]['number']), {'snapshot': 'desk'}])[
            'snapshots']['desk']
        self.assertNotIn('To change its words, edit them on the Outline tab.', shot['text'])
        self.assertNotIn(WORDS_LINE, shot['text'])
        # The price still comes straight under the note's button.
        lines = shot['text'].split('\n')
        self.assertEqual(lines[lines.index(f"Redraw slide {content[0]['number']}") + 1],
                         content[0]['price'])
        # The words and the speaker notes are boxes on the card now.
        number = content[0]['number']
        self.assertEqual(shot['fields'][f'Title of slide {number}'],
                         content[0]['words']['title'])
        self.assertEqual(shot['fields'][f'Speaker notes for slide {number}'],
                         content[0]['notes'])

    def test_a_redraw_in_progress_offers_stop(self):
        path = self.desk_deck()
        view = self.run_of(path)
        busy = copy.deepcopy(view)
        busy['state'] = 'working'
        busy['desk']['working'] = {'what': 'Redrawing: 1 of 2 sections', 'done': 1, 'total': 2}
        for card in cards_of(busy['desk']):
            card['busy'] = card['section'] == 'section-2'
        result = self.open_deck(path, busy, [
            to(5), {'snapshot': 'working'}, to(3), {'snapshot': 'three'}, {'click': 'Stop'},
            {'snapshot': 'stopped'}],
            **{'POST /api/desk-stop': [ok(view)]})
        shot = result['snapshots']['working']
        lines = shot['text'].split('\n')
        self.assertIn('Redrawing: 1 of 2 sections', lines)
        self.assertLess(lines.index('Redrawing: 1 of 2 sections'), lines.index('Slide 5 of 8'))
        self.assertEqual(self.posts(result), [('/api/desk-stop', {'path': path})])
        # A slide whose section is redrawn says so, in the navigator too, and its controls wait.
        self.assertIn('Redrawing…', shot['text'])
        for number in (5, 6, 7):
            self.assertTrue(any(name.startswith(f'Slide {number}: ')
                                and name.endswith(', redrawing') for name in shot['buttons']))
        self.assertIn('Redraw slide 5', shot['off'])
        self.assertNotIn('Redraw slide 3', result['snapshots']['three']['off'])
        self.assertIn('Redraw slide 3', result['snapshots']['three']['buttons'])
        self.assertIn('Deliver', shot['off'])

    def test_the_whole_deck_note_says_its_price_and_redraws_every_section(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            {'snapshot': 'desk'}, {'click': 'Change the whole deck'}, {'snapshot': 'open'},
            {'fill': 'How should the whole deck change?', 'value': 'Fewer words.'},
            {'click': 'Redraw every section'}],
            **{'POST /api/desk-deck-note': [ok(view)]})
        shot, opened = result['snapshots']['desk'], result['snapshots']['open']
        # A second way to change the deck, folded under the slide, that says what it redraws.
        self.assertNotIn('How should the whole deck change?', shot['fields'])
        self.assertIn('How should the whole deck change?', opened['fields'])
        self.assertIn(view['desk']['deck_price'], opened['text'])
        self.assertIn('This redraws every section of the deck: 2 sections, 8 slides.',
                      opened['text'])
        self.assertLess(opened['text'].index('Slide 1 of 8'),
                        opened['text'].index('How should the whole deck change?'))
        self.assertEqual(self.posts(result), [('/api/desk-deck-note', {
            'path': path, 'note': 'Fewer words.', 'expected': view['desk']['expected']})])

    def test_the_outline_tab_prices_a_save_before_it_posts(self):
        path = self.desk_deck()
        view = self.run_of(path)
        outline = view['desk']['outline']
        edited = copy.deepcopy(outline['slides'])
        edited[2]['title'] = 'Capacity holds with two instances'
        priced = self.post('desk-outline-price', {'path': path, 'slides': edited})
        self.assertTrue(priced['says'])
        result = self.open_deck(path, view, [
            {'click': 'Outline'}, {'snapshot': 'outline'},
            {'fill': 'Title of slide 3', 'value': 'Capacity holds with two instances'},
            {'snapshot': 'priced'}, {'click': 'Save'}, {'snapshot': 'saved'}],
            **{'POST /api/desk-outline-price': [ok(priced)],
               'POST /api/desk-outline': [ok(view)]})
        shots = result['snapshots']
        self.assertIn('Save', shots['outline']['off'], 'nothing to save until it is edited')
        self.assertNotIn('How should this slide change?', shots['outline']['text'])
        self.assertIn(priced['says'], shots['priced']['text'])
        self.assertNotIn('Save', shots['priced']['off'])
        posts = self.posts(result)
        self.assertEqual([address for address, _ in posts],
                         ['/api/desk-outline-price', '/api/desk-outline'])
        self.assertEqual(posts[0][1], {'path': path, 'slides': edited})
        # The slides priced are the slides saved, against the outline the page read; the
        # price above is the server's own answer for them.
        self.assertEqual(posts[1][1], {'path': path, 'slides': edited,
                                       'expected': outline['expected']})

    def test_the_outline_tab_changes_the_look_and_the_reading_at_their_price(self):
        path = self.desk_deck()
        view = self.run_of(path)
        read = copy.deepcopy(view)
        read['route'] = 'document'
        read['desk']['outline']['reading'] = {'kind': 'material',
                                              'price': 'Redraws every section. Expect minutes.'}
        result = self.open_deck(path, read, [
            {'click': 'Outline'}, {'snapshot': 'outline'}, {'click': 'Read it the other way'},
            {'click': 'Change the look'}],
            **{'POST /api/desk-reread': [ok(read)], 'POST /api/desk-look-again': [ok(read)]})
        shot = result['snapshots']['outline']
        look = view['desk']['outline']['look']
        self.assertIn('Read as material to build from.', shot['text'])
        self.assertIn('Redraws every section. Expect minutes.', shot['text'])
        self.assertIn(look['price'], shot['text'])
        self.assertIn(look['name'], shot['text'])
        self.assertEqual(self.posts(result), [('/api/desk-reread', {'path': path, 'kind': 'spec'}),
                                              ('/api/desk-look-again', {'path': path})])

    def test_deliver_with_a_blocker_asks_first(self):
        path = self.desk_deck()
        view = self.run_of(path)
        desk = view['desk']
        blocked = copy.deepcopy(view)
        blocked['desk']['blockers'] = [{'number': 3, 'says': 'Text runs off the slide.'}]
        result = self.open_deck(path, blocked, [
            {'click': 'Deliver'}, {'snapshot': 'sheet'}, {'click': 'Deliver anyway'}],
            **{'POST /api/desk-deliver': [ok(view)]})
        sheet = result['snapshots']['sheet']['sheet']
        self.assertIn('Slide 3: Text runs off the slide.', sheet)
        self.assertIn('The brand check found 1 problem that blocks delivery. Deliver anyway, or '
                      'fix them first.', sheet)
        self.assertIn('This deck was reviewed.', sheet)
        self.assertEqual(result['snapshots']['sheet']['filled'], ['Deliver anyway'])
        self.assertEqual(self.posts(result), [('/api/desk-deliver', {
            'path': path, 'expected': desk['expected'],
            'blockers_seen': blocked['desk']['blockers_seen']})])

    def test_two_blockers_are_problems_and_none_delivers_on_the_deck_on_screen(self):
        path = self.desk_deck()
        view = self.run_of(path)
        blocked = copy.deepcopy(view)
        blocked['desk']['blockers'] = [{'number': 3, 'says': 'Text runs off the slide.'},
                                       {'number': 5, 'says': 'A logo is missing.'}]
        shot = self.open_deck(path, blocked, [{'click': 'Deliver'}, {'snapshot': 'two'}])
        self.assertIn('The brand check found 2 problems that block delivery.',
                      shot['snapshots']['two']['sheet'])
        clear = copy.deepcopy(view)
        clear['desk'].update(blockers=[], reviewed=True)
        result = self.open_deck(path, clear, [
            {'click': 'Deliver'}, {'snapshot': 'clear'}, {'click': 'Deliver'}],
            **{'POST /api/desk-deliver': [ok(view)]})
        sheet = result['snapshots']['clear']['sheet']
        self.assertIn('The brand check found nothing that blocks delivery.', sheet)
        self.assertNotIn('Deliver anyway', sheet)
        self.assertIn('This deck was reviewed.', sheet)
        self.assertEqual(self.posts(result), [('/api/desk-deliver', {
            'path': path, 'expected': view['desk']['expected']})])

    def test_a_delivered_deck_says_its_revision_and_what_a_change_makes(self):
        path = self.desk_deck()
        view = self.run_of(path)
        delivered = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected'],
                                               'blockers_seen': view['desk']['blockers_seen']})
        self.assertEqual(delivered['desk']['delivered']['revision'], 1)
        shot = self.open_deck(path, delivered, [{'snapshot': 'delivered'}])['snapshots']
        self.assertIn('Delivered as revision 1 to Google Slides.', shot['delivered']['text'])
        changed = self.post('desk-note', {'path': path, 'number': 3, 'note': 'Shorter.',
                                          'expected': delivered['desk']['expected']})
        self.assertTrue(changed['desk']['revision'])
        shot = self.open_deck(path, changed, [{'snapshot': 'again'}])['snapshots']['again']
        self.assertIn(changed['desk']['revision'], shot['text'])
        self.assertEqual(shot['filled'], ['Deliver'])

    def test_a_deck_with_no_drawing_here_offers_to_draw_it(self):
        path = self.desk_deck()
        view = self.run_of(path)
        away = copy.deepcopy(view)
        away['desk'].update(drawn_here=False, no_drawing='There is no drawing of this deck on '
                            'this computer.', draw_here_price='Redraws every section. Expect '
                            'minutes, not seconds.')
        result = self.open_deck(path, away, [{'snapshot': 'away'}, {'click': 'Draw it here'}],
                                **{'POST /api/desk-draw-here': [ok(view)]})
        shot = result['snapshots']['away']
        for said in ('There is no drawing of this deck on this computer.',
                     'Redraws every section. Expect minutes, not seconds.'):
            self.assertIn(said, shot['text'])
        self.assertEqual(self.posts(result), [('/api/desk-draw-here', {'path': path})])

    def test_no_word_a_person_should_not_read(self):
        path = self.desk_deck()
        view = self.run_of(path)
        blocked = copy.deepcopy(view)
        blocked['desk']['blockers'] = [{'number': 3, 'says': 'Text runs off the slide.'}]
        result = self.open_deck(path, blocked, [
            {'snapshot': 'desk'}, {'click': 'Outline'}, {'snapshot': 'outline'},
            {'click': 'Cover'}, {'click': 'Deliver'}, {'snapshot': 'deliver'}])
        for name, shot in result['snapshots'].items():
            with self.subTest(name):
                said = shot['text'] + shot['sheet']
                self.assertIsNone(FORBIDDEN_WORDS.search(said))
                self.assertNotIn(view['desk']['expected'], said)
                self.assertNotIn(view['desk']['expected'][:12], said)
                self.assertNotIn(view['desk']['blockers_seen'][:12], said)
        self.assertIn('Section 1', json.dumps(result['snapshots']['desk']['headings']))


class SecondReviewTests(DeskPageCase):
    """What the second review of the desk found on the page."""

    def test_change_the_look_on_the_desk_leads_with_the_look_pause(self):
        path = self.desk_deck()
        again = self.post('desk-look-again', {'path': path})
        self.assertTrue(again['desk']['arrived'])
        self.assertEqual(again['gate']['name'], 'gate:look')
        looks = again['gate']['offered']['looks']
        picked = self.run_of(path)
        result = self.open_deck(path, again, [
            {'snapshot': 'pause'}, {'click': looks[1]['name']},
            {'click': 'Draw the deck in this look'}],
            **{'POST /api/desk-look': [ok(picked)]})
        pause = result['snapshots']['pause']
        self.assertEqual(pause['parts'][0], 'Pick the look')
        lines = pause['text'].split('\n')
        self.assertEqual(lines[lines.index('Pick the look') + 1], LOOK_PAUSE)
        self.assertEqual(pause['filled'], ['Draw the deck in this look'])
        self.assertIn('Deliver', pause['off'])
        self.assertNotIn('Redrawing', pause['text'])
        self.assertEqual(self.posts(result),
                         [('/api/desk-look', {'path': path, 'look': looks[1]['id']})])
        after = self.post('desk-look', {'path': path, 'look': looks[1]['id']})
        self.assertEqual(after['gate']['name'], 'gate:build')

    def test_a_redraw_that_stopped_offers_stop_beside_the_problem(self):
        path = self.desk_deck()
        view = self.run_of(path)
        halted = copy.deepcopy(view)
        halted['state'] = 'failed'
        halted['problem'] = {'state': 'failed', 'why': 'A section could not be drawn.',
                             'action': 'retry'}
        halted['desk'].update(deliverable=False, working={
            'what': 'The redraw stopped. Stop it to keep what was redrawn, or carry on.',
            'done': 1, 'total': 2, 'halted': True})
        result = self.open_deck(path, halted, [{'snapshot': 'halted'}, {'click': 'Stop'}],
                                **{'POST /api/desk-stop': [ok(view)]})
        shot = result['snapshots']['halted']
        self.assertIn('The redraw stopped. Stop it to keep what was redrawn, or carry on.',
                      shot['text'].split('\n'))
        self.assertIn('Try again', shot['buttons'])
        self.assertIn('Stop', shot['buttons'])
        self.assertEqual(self.posts(result), [('/api/desk-stop', {'path': path})])

    def test_deliver_waits_while_the_deck_is_not_deliverable(self):
        path = self.desk_deck()
        view = self.run_of(path)
        self.assertIs(view['desk']['deliverable'], True)
        waiting = copy.deepcopy(view)
        waiting['desk']['deliverable'] = False
        shot = self.open_deck(path, waiting, [{'snapshot': 'waiting'}])['snapshots']['waiting']
        self.assertIn('Deliver', shot['off'])
        # A sheet opened before the deck moved on says why, and sends nothing.
        answers = self.answers(**{'GET /api/run': [ok(view), ok(view), ok(waiting)]})
        result = self.run_page(answers, [
            {'click': 'Deliver'}, {'poll': True}, {'click': 'Deliver'}, {'snapshot': 'sheet'}],
            state={'screen': 'deck', 'path': path})
        self.assertIn('Deliver the deck', result['snapshots']['sheet']['sheet'])
        self.assertIn(WAITS, result['snapshots']['sheet']['sheet'])
        self.assertEqual(self.posts(result), [])

    def test_a_blocker_with_no_slide_has_no_slide_prefix(self):
        path = self.desk_deck()
        view = self.run_of(path)
        blocked = copy.deepcopy(view)
        blocked['desk']['blockers'] = [{'number': None, 'says': 'The deck has no title slide.'}]
        sheet = self.open_deck(path, blocked, [{'click': 'Deliver'}, {'snapshot': 'sheet'}])[
            'snapshots']['sheet']['sheet']
        self.assertIn('The deck has no title slide.', sheet)
        self.assertNotIn('Slide null', sheet)
        self.assertNotIn('Slide None', sheet)

    def test_save_waits_while_the_deck_is_redrawn(self):
        path = self.desk_deck()
        view = self.run_of(path)
        busy = copy.deepcopy(view)
        busy['state'] = 'working'
        busy['desk'].update(deliverable=False, working={
            'what': 'Redrawing: 1 of 2 sections', 'done': 1, 'total': 2})
        result = self.open_deck(path, busy, [
            {'click': 'Outline'},
            {'fill': 'Title of slide 3', 'value': 'Capacity holds with two instances'},
            {'snapshot': 'edited'}, {'click': 'Save'}])
        shot = result['snapshots']['edited']
        self.assertIn('Save', shot['off'])
        self.assertIn('The deck is being redrawn now. Save the outline when that ends.',
                      shot['text'])
        self.assertEqual(self.posts(result), [])


def long_deck(view: dict, count: int) -> dict:
    """The deck on screen made up to `count` slides from its own: its cover, one section of
    content slides and its closing slide, each content slide a copy of its first."""
    shown = copy.deepcopy(view)
    cards = cards_of(shown['desk'])
    cover, closing = cards[0], cards[-1]
    model = next(card for card in cards if not card['lead'])
    content = []
    for number in range(2, count):
        card = copy.deepcopy(model)
        card.update(number=number, id=f'synthetic-{number}', section='section-1',
                    image={'kind': 'build', 'ref': number})
        card['words']['title'] = f'Synthetic slide {number}'
        content.append(card)
    shown['desk']['sections'] = [
        {'id': None, 'lead': True, 'number': None, 'slides': [cover]},
        {'id': 'section-1', 'lead': False, 'number': 1, 'slides': content},
        {'id': None, 'lead': True, 'number': None, 'slides': [{**closing, 'number': count}]}]
    return shown


def reviewed_on(view: dict, number: int) -> dict:
    """The deck on screen with a fix the review proposed for one slide, to apply or skip. As
    the runner makes it, the proposal is the slide's own review finding."""
    shown = copy.deepcopy(view)
    card = next(card for card in cards_of(shown['desk']) if card['number'] == number)
    finding = {'severity': 'major', 'about': 'drawing', 'question': None,
               'note': 'The labels overlap the chart.', 'fix': 'Move the labels under the chart.'}
    card['findings'] = [finding]
    shown['desk']['finishing'] = {'review': {'job': 'review-job', 'kind': 'finish-review',
                                             'items': [{
        'id': 'finding-1', 'number': number, 'part': card['id'], 'state': 'open',
        'present': True, 'severity': 'major', 'about': 'drawing', 'note': finding['note'],
        'fix': finding['fix'], 'after': finding['fix'],
        'price': 'Redraws section 1. Expect minutes, not seconds.'}]}}
    return shown


class WorkbenchTests(DeskPageCase):
    """Issue 218: the Slides tab is a workbench. A summary says what stands before Deliver
    and goes to each slide it names; the navigator reaches any slide at once; the slide
    chosen and the words typed on it stay through the tabs, Finishing and the sheets."""

    def test_any_of_thirty_slides_is_one_choice_away_on_a_desktop_and_a_phone(self):
        path = self.desk_deck()
        view = long_deck(self.run_of(path), 30)
        for narrow in (False, True):
            with self.subTest(phone=narrow):
                result = self.run_page(self.answers(**{'GET /api/run': [ok(view)]}), [
                    {'snapshot': 'first'}, to(17), {'snapshot': 'seventeen'},
                    {'press': 'End', 'on': 'Slide 17:'}, {'snapshot': 'last'},
                    {'click': 'Next slide'}, {'snapshot': 'still'},
                    {'press': 'ArrowLeft', 'on': 'Slide 30:'}, {'snapshot': 'back'}],
                    state={'screen': 'deck', 'path': path}, narrow=narrow)
                shots = result['snapshots']
                first = shots['first']
                self.assertEqual(len([name for name in first['buttons']
                                      if name.startswith('Slide ')]), 30)
                self.assertIn('Slide 1 of 30', first['text'].split('\n'))
                # The summary stays short: past five slides, the rest are counted.
                self.assertRegex(first['text'], r'\nAnd \d+ more\. The navigator marks each '
                                                r'slide\.\n')
                self.assertLessEqual(len([line for line in first['text'].split('\n')
                                          if line.endswith('brand warning.')]), 5)
                seventeen = shots['seventeen']
                self.assertIn('Slide 17 of 30', seventeen['text'].split('\n'))
                self.assertIn('Slide 17 · Section 1', seventeen['parts'])
                self.assertEqual(seventeen['fields']['Title of slide 17'], 'Synthetic slide 17')
                # Only the slide chosen has boxes.
                self.assertEqual({label.rsplit(' ', 1)[-1] for label in seventeen['fields']
                                  if ' of slide ' in label or ' for slide ' in label}, {'17'})
                # End goes to the last slide, and the focus follows it.
                self.assertIn('Slide 30 of 30', shots['last']['text'].split('\n'))
                self.assertTrue(shots['last']['focus'].startswith('Slide 30: '))
                # Next at the last slide stays there, and says it is off.
                self.assertIn('Slide 30 of 30', shots['still']['text'].split('\n'))
                self.assertIn('Slide 29 of 30', shots['back']['text'].split('\n'))
                self.assertTrue(shots['back']['focus'].startswith('Slide 29: '))
                self.assertEqual(self.posts(result), [])

    def test_a_slide_chosen_moves_the_navigator_s_mark_without_building_it_again(self):
        """Issue 564: choosing a slide marks it in the navigator that is there, so the list,
        its pictures and where it is scrolled stay."""
        path = self.desk_deck()
        view = long_deck(self.run_of(path), 8)
        result = self.run_page(self.answers(**{'GET /api/run': [ok(view)]}), [
            {'hold': 'Slide 6:'}, {'hold': 'Next slide'}, {'snapshot': 'first'}, to(6),
            {'snapshot': 'six'}, {'click': 'Next slide'}, {'snapshot': 'seven'}],
            state={'screen': 'deck', 'path': path})
        shots = result['snapshots']
        for name, number in (('first', 1), ('six', 6), ('seven', 7)):
            with self.subTest(shot=name):
                shot = shots[name]
                self.assertEqual(shot['still'], ['Slide 6:', 'Next slide'])
                self.assertIn(f'Slide {number} of 8', shot['text'].split('\n'))
                marked = [one for one in shot['current'] if one.startswith('Slide ')]
                self.assertEqual(len(marked), 1, marked)
                self.assertTrue(marked[0].startswith(f'Slide {number}:'), marked)
        self.assertEqual(shots['seven']['focus'], 'Next slide')
        self.assertEqual(self.posts(result), [])

    def test_slide_pictures_are_fetched_four_at_once_the_one_looked_at_first(self):
        """Issue 564: pictures come four at a time, not one after another, and the slide
        being looked at is asked for before the navigator's."""
        path = self.desk_deck()
        view = long_deck(self.run_of(path), 12)
        five = cards_of(view['desk'])[4]
        result = self.run_page(self.answers(**{'GET /api/run': [ok(view)],
                                               'GET /api/slide': [{'pending': True}]}),
                               [{'snapshot': 'open'}],
                               state={'screen': 'deck', 'path': path, 'deskSlide': five['id'],
                                      'deskNumber': 5}, unwatched=True)
        asked = [request['address'] for request in result['requests']
                 if request['address'].startswith('/api/slide?')]
        self.assertEqual(len(asked), 4, asked)
        self.assertEqual(len(set(asked)), 4, asked)
        self.assertIn('Slide 5 of 12', result['snapshots']['open']['text'].split('\n'))
        self.assertIn('number=5', asked[0].split('&'))

    def test_pictures_still_coming_for_a_screen_left_hold_their_places(self):
        """Issue 564: pictures still being fetched for a deck that was left count against the
        four at once, so opening it again never has more than four under way."""
        path = self.desk_deck()
        view = long_deck(self.run_of(path), 12)
        result = self.run_page(self.answers(**{'GET /api/run': [ok(view)],
                                               'GET /api/slide': [{'pending': True}]}),
                               [{'snapshot': 'open'}, {'click': 'Back'}, {'snapshot': 'left'},
                                {'click': 'Open Rolling restarts'}, {'snapshot': 'again'}],
                               state={'screen': 'deck', 'path': path}, unwatched=True)
        asked = [request['address'] for request in result['requests']
                 if request['address'].startswith('/api/slide?')]
        self.assertIn('Open Rolling restarts', result['snapshots']['left']['buttons'])
        self.assertIn('Slide 1 of 12', result['snapshots']['again']['text'].split('\n'))
        self.assertEqual(len(asked), 4, asked)

    def test_the_slide_and_its_unsaved_words_stay_through_tabs_finishing_and_deliver(self):
        path = self.desk_deck()
        view = self.run_of(path)
        title, note = 'Title of slide 3', 'How should this slide change? Slide 3'
        result = self.open_deck(path, view, [
            to(3), {'fill': title, 'value': 'Typed, not saved', 'stay': True},
            {'fill': note, 'value': 'Shorter.'},
            {'click': 'Outline'}, {'snapshot': 'outline'}, {'click': 'Section 1'},
            {'snapshot': 'tabs'},
            {'click': 'Finishing'}, {'click': 'Rehearse'}, {'snapshot': 'finishing'},
            {'click': 'Close Finishing'}, {'snapshot': 'closed'},
            {'click': 'Deliver'}, {'snapshot': 'sheet'}, {'click': 'Cancel'},
            {'snapshot': 'cancelled'}])
        shots = result['snapshots']
        self.assertNotIn('Slide 3 of 8', shots['outline']['text'].split('\n'))
        for name in ('tabs', 'finishing', 'closed', 'cancelled'):
            with self.subTest(name):
                shot = shots[name]
                self.assertIn('Slide 3 of 8', shot['text'].split('\n'))
                self.assertEqual(shot['fields'][title], 'Typed, not saved')
                self.assertEqual(shot['fields'][note], 'Shorter.')
                # The summary says the words are not saved yet, and goes to their slide.
                self.assertIn('Slide 3: Words not saved yet.', shot['text'].split('\n'))
        # The sheet is over the same slide, and Cancel gives the focus back to Deliver.
        self.assertIn('Deliver the deck', shots['sheet']['sheet'])
        self.assertEqual(shots['cancelled']['focus'], 'Deliver')
        # Nothing was sent: no words saved, no note drawn, no version kept.
        self.assertEqual(self.posts(result), [])

    def test_a_reload_opens_the_deck_at_the_slide_chosen(self):
        path = self.desk_deck()
        view = self.run_of(path)
        card = next(card for card in cards_of(view['desk']) if card['number'] == 5)
        chosen = self.open_deck(path, view, [to(5), {'snapshot': 'chosen'}])
        kept = chosen['snapshots']['chosen']['state']
        self.assertEqual((kept['screen'], kept['path'], kept['deskSlide']),
                         ('deck', path, card['id']))
        reloaded = self.run_page(self.answers(**{'GET /api/run': [ok(view)]}),
                                 [{'snapshot': 'again'}], state=kept)
        self.assertIn('Slide 5 of 8', reloaded['snapshots']['again']['text'].split('\n'))
        # A slide since moved keeps its place by its ID; one since removed falls back.
        gone = self.run_page(self.answers(**{'GET /api/run': [ok(view)]}),
                             [{'snapshot': 'gone'}], state={**kept, 'deskSlide': 'not-there',
                                                            'deskNumber': 4})
        self.assertIn('Slide 4 of 8', gone['snapshots']['gone']['text'].split('\n'))

    def test_a_section_says_writing_or_needs_you_from_its_slides(self):
        path = self.desk_deck()
        view = self.run_of(path)
        shown = copy.deepcopy(view)
        cards = {card['number']: card for card in cards_of(shown['desk'])}
        cards[3]['busy'] = True                                           # being drawn again
        shown['desk']['blockers'] = [{'number': 5, 'says': 'Text runs off the slide.'}]
        result = self.open_deck(path, shown, [
            {'snapshot': 'desk'}, {'click': 'Outline'},
            {'fill': 'Title of slide 1', 'value': 'A cover'}, {'click': 'Cover'},
            {'snapshot': 'outline'}],
            **{'POST /api/desk-outline-price': [ok({'says': 'No section changes.', 'sections': []})]})
        shots = result['snapshots']
        # Only work under way moves; a waiting state is said in words, never by colour alone.
        # The desk opens at the slide that blocks delivery, so its section is the one shown.
        self.assertEqual(shots['desk']['partsList'], [['Deck', ['Outline', 'Cover, 1 slide',
            'Section 1, Writing', '> Section 2, Needs you', 'Closing, 1 slide']]])
        # A change on the Outline not saved yet waits on the person, as the summary says.
        self.assertEqual(shots['outline']['partsList'][0][1][:2], ['Outline, Needs you', '> Cover, 1 slide'])

    def test_a_part_chosen_shows_its_slides_and_back_returns_to_the_one_before(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            {'snapshot': 'opened'}, {'click': 'Section 2'}, {'snapshot': 'section'},
            to(7), {'click': 'Outline'}, {'snapshot': 'outline'}, {'back': True},
            {'snapshot': 'back'}, {'back': True}, {'snapshot': 'first'}])
        shots = result['snapshots']
        self.assertEqual((shots['opened']['state']['deskTab'], shots['opened']['history']['behind']),
                         ('slides', 0), 'opening says what it shows, adding no entry')
        # A section shows its first slide, marked in the list, the focus kept on the part.
        self.assertIn('Slide 5 of 8', shots['section']['text'].split('\n'))
        self.assertIn('> Section 2, 3 slides', shots['section']['partsList'][0][1])
        self.assertEqual(shots['section']['focus'], 'Section 2, 3 slides')
        self.assertEqual(shots['outline']['state']['deskStep'], 2)
        self.assertIn('> Outline', shots['outline']['partsList'][0][1])
        # Back returns to the section, at the slide last shown in it, then to the first part.
        self.assertIn('Slide 7 of 8', shots['back']['text'].split('\n'))
        self.assertIn('> Section 2, 3 slides', shots['back']['partsList'][0][1])
        self.assertIn('Slide 1 of 8', shots['first']['text'].split('\n'))
        self.assertIn('> Cover, 1 slide', shots['first']['partsList'][0][1])

    def test_a_reload_opens_the_outline_it_showed_and_back_leaves_past_the_parts(self):
        path = self.desk_deck()
        view = self.run_of(path)
        kept = {'screen': 'deck', 'path': path, 'deskTab': 'outline', 'deskStep': 1}
        answers = self.answers(**{'GET /api/run': [ok(view)]})
        result = self.run_page(answers, [{'snapshot': 'reloaded'}, {'back': True},
                                         {'snapshot': 'before'}], state=kept,
                               earlier=[{'screen': 'decks', 'path': None},
                                        {**kept, 'deskTab': 'slides', 'deskStep': 0}])
        shots = result['snapshots']
        self.assertIn('> Outline', shots['reloaded']['partsList'][0][1])
        self.assertIn('The outline', shots['reloaded']['parts'])
        self.assertIn('> Cover, 1 slide', shots['before']['partsList'][0][1])
        # The toolbar's Back, after a part was chosen here, leaves the screen past its parts.
        left = self.run_page(answers, [{'click': 'Back'}, {'snapshot': 'left'}],
                             state={**kept, 'deskStep': 2},
                             earlier=[{'screen': 'decks', 'path': None},
                                      {**kept, 'deskTab': 'slides', 'deskStep': 0},
                                      {**kept, 'deskTab': 'slides', 'deskStep': 1}])
        self.assertEqual(left['snapshots']['left']['state'], {'screen': 'decks', 'path': None})

    def test_the_summary_goes_to_each_slide_and_keeps_warnings_apart_from_blockers(self):
        path = self.desk_deck()
        view = self.run_of(path)
        shown = copy.deepcopy(view)
        cards = {card['number']: card for card in cards_of(shown['desk'])}
        shown['desk']['blockers'] = [{'number': 3, 'says': 'Text runs off the slide.'}]
        cards[3]['audit'] = [{'says': 'Text runs off the slide.', 'kind': 'error'}]
        cards[5]['audit'] = [{'says': 'A colour is not in the palette.', 'kind': 'warning'}]
        cards[6]['findings'] = [{'severity': 'minor', 'about': 'drawing', 'question': None,
                                 'note': 'The chart is hard to read from the back.',
                                 'fix': 'Make the bars wider.'}]
        result = self.open_deck(path, shown, [
            {'snapshot': 'summary'}, {'click': 'Go to slide 5'}, {'snapshot': 'five'},
            {'click': 'Go to slide 6'}, {'snapshot': 'six'}])
        summary, five, six = (result['snapshots'][name] for name in ('summary', 'five', 'six'))
        lines = summary['text'].split('\n')
        # The slide that blocks delivery is the one shown first.
        self.assertIn('Slide 3 of 8', lines)
        self.assertIn('The brand check: Text runs off the slide. It blocks delivery.', lines)
        self.assertEqual(summary['sheet'], '')
        self.assertIn('1 problem blocks delivery. Deliver asks you before it sends the deck '
                      'anyway.', lines)
        blocks, looks = lines.index('Blocks delivery'), lines.index('Worth a look')
        self.assertEqual(lines[blocks + 2], 'Slide 3: Text runs off the slide.')
        self.assertEqual(lines[looks + 1], 'These do not block delivery.')
        # What Deliver will use is said before its sheet is opened.
        delivery = lines.index('What Deliver will use')
        for line in ('Slide 5: 1 brand warning.', 'Slide 6: 1 review finding.'):
            self.assertIn(line, lines[looks:delivery])
        self.assertNotIn('Slide 3: Text runs off the slide.', lines[looks:delivery])
        self.assertLess(next(i for i,line in enumerate(lines) if '1 blocker' in line), delivery)
        self.assertEqual(lines[delivery + 1], 'The 8 slides as they are drawn now, reviewed as '
                         'they are. It goes to Google Slides. Nothing is sent until you '
                         'confirm it in Deliver.')
        # The navigator says the same of each slide, a blocker apart from a warning.
        self.assertTrue([name for name in summary['buttons']
                         if name.startswith('Slide 3: ') and name.endswith(', blocks delivery')])
        self.assertTrue([name for name in summary['buttons']
                         if name.startswith('Slide 5: ') and name.endswith(', worth a look')])
        # A line of the summary goes to its slide, and the focus to the slide itself.
        self.assertIn('Slide 5 of 8', five['text'].split('\n'))
        self.assertEqual(five['focus'], 'desk-slide-title')
        self.assertIn('The brand check: A colour is not in the palette. A warning: it does not '
                      'block delivery.', five['text'].split('\n'))
        self.assertNotIn('It blocks delivery.', five['text'])
        # The review's finding, in its words, with its severity and what it suggests.
        self.assertIn('MinorAbout how it was drawnThe chart is hard to read from the back.'
                      'Suggested: Make the bars wider.', six['text'].split('\n'))
        self.assertEqual(self.posts(result), [])

    def test_five_selected_fixes_make_one_explicit_redraw_request(self):
        path = self.desk_deck()
        shown = reviewed_on(self.run_of(path), 4)
        proposals = shown['desk']['finishing']['review']
        proposals['items'] = [dict(proposals['items'][0], id=f'fix-{i}', note=f'Fix {i}')
                              for i in range(5)]
        steps = [{'disclose': 'desk-summary'}, {'click': 'Go to slide 4'},
                 {'click': 'Select all fixes'}, {'snapshot': 'picked'}]
        selected = self.open_deck(path, shown, steps)
        self.assertEqual(self.posts(selected), [])
        self.assertIn('5 of 5 selected', selected['snapshots']['picked']['text'])
        result = self.open_deck(path, shown, steps + [{'click': 'Apply and redraw once'}],
                                **{'POST /api/desk-apply': [ok(shown)]})
        self.assertEqual(self.posts(result), [('/api/desk-apply', {
            'path': path, 'set': 'review-job', 'ids': [f'fix-{i}' for i in range(5)],
            'seen': shown['desk']['seen']})])

    def test_a_fix_found_on_a_slide_says_what_it_redraws_before_it_is_applied_or_skipped(self):
        path = self.desk_deck()
        shown = reviewed_on(self.run_of(path), 4)
        (item,) = shown['desk']['finishing']['review']['items']
        result = self.open_deck(path, shown, [
            {'snapshot': 'summary'}, {'disclose':'desk-summary'}, {'click': 'Go to slide 4'}, {'snapshot': 'found'},
            {'click': 'Apply'}, {'snapshot': 'priced'}, {'click': 'Apply and redraw slide 4'}],
            **{'POST /api/desk-apply': [ok(shown)]})
        shots = result['snapshots']
        summary = shots['summary']['text'].split('\n')
        # What the review left is a note, worth a look: the deck never waits on it.
        self.assertIn('Slide 4: 1 review note.', summary)
        self.assertNotIn('Waiting for you', summary)
        # The finding the note was made from is counted, and shown, once: as the note.
        self.assertNotIn('Slide 4: 1 review finding.', summary)
        found = shots['found']['text'].split('\n')
        self.assertIn('Proposed by the review Major', found)
        self.assertIn(item['note'], found)
        self.assertEqual(shots['found']['text'].count(item['note']), 1)
        self.assertIn('Suggested: ' + item['fix'], found)
        priced = shots['priced']['text'].split('\n')
        self.assertEqual(priced[priced.index(item['price']) + 1:priced.index(item['price']) + 3],
                         ['Apply and redraw slide 4', 'Cancel'])
        self.assertEqual(shots['priced']['posts'], 0, 'nothing is sent before the price')
        self.assertEqual(self.posts(result), [('/api/desk-apply', {
            'path': path, 'set': 'review-job', 'ids': [{'id': item['id']}],
            'seen': shown['desk']['seen']})])
        # Each button names its fix (#257), and no two on the screen share a name.
        self.assertIn('Apply the review’s fix to slide 4', shots['found']['buttons'])
        self.assertIn('Skip the review’s fix to slide 4', shots['found']['buttons'])
        self.assertIn('Apply and redraw slide 4: the review’s fix to slide 4',
                      shots['priced']['buttons'])
        gone = copy.deepcopy(shown)
        gone['desk']['finishing']['review']['items'][0]['state'] = 'skipped'
        skipped = self.open_deck(path, shown, [
            {'disclose':'desk-summary'}, {'click': 'Go to slide 4'}, {'click': 'Skip the review’s fix to slide 4'},
            {'snapshot': 'skipped'}], **{'POST /api/desk-skip': [ok(gone)],
                                         'GET /api/run': [ok(shown), ok(shown), ok(gone)]})
        self.assertEqual(self.posts(skipped), [('/api/desk-skip', {
            'path': path, 'set': 'review-job', 'ids': [item['id']]})])
        # Skipped, the focus goes to the slide's heading, where nothing more is found.
        self.assertEqual(skipped['snapshots']['skipped']['focus'], 'desk-slide-title')

    def test_the_slide_shown_first_stays_when_what_drew_the_desk_to_it_is_resolved(self):
        path = self.desk_deck()
        view = self.run_of(path)
        blocked = copy.deepcopy(view)
        blocked['desk']['blockers'] = [{'number': 4, 'says': 'Text runs off the slide.'}]
        next(card for card in cards_of(blocked['desk']) if card['number'] == 4)['audit'] = [
            {'says': 'Text runs off the slide.', 'kind': 'error'}]
        result = self.open_deck(path, blocked, [
            {'snapshot': 'first'}, {'fill': 'Title of slide 4', 'value': 'A shorter title'},
            {'timer': 'flush'}, {'snapshot': 'saved'}],
            **{'POST /api/desk-words': [ok(view)]})
        first, saved = result['snapshots']['first'], result['snapshots']['saved']
        self.assertIn('Slide 4 of 8', first['text'].split('\n'))
        # The save answers with the blocker gone: the desk stays on slide 4, in its box.
        self.assertNotIn('Blocks delivery', saved['text'].split('\n'))
        self.assertIn('Slide 4 of 8', saved['text'].split('\n'))
        self.assertEqual(saved['focus'], 'desk-title-4')
        self.assertEqual(saved['state']['deskNumber'], 4)

    def test_a_brand_fix_for_a_blocker_is_shown_and_counted_once(self):
        path = self.desk_deck()
        with mock.patch.object(self.brand, 'audit', return_value=BLOCKED):
            checked = self.post('desk-finish', {'path': path, 'tool': 'brand', 'again': True})
        (item,) = checked['desk']['finishing']['brand']['items']
        result = self.open_deck(path, checked, [{'snapshot': 'three'}])
        shot = result['snapshots']['three']
        lines = shot['text'].split('\n')
        self.assertIn('Slide 3 of 8', lines)
        # The check's line is the fix: once on the slide, with its tag, and once in the summary.
        self.assertEqual(shot['text'].count(item['says']), 2)
        self.assertNotIn('The brand check: Text runs off the slide. It blocks delivery.', lines)
        self.assertIn('Proposed by the brand check Blocks delivery', lines)
        self.assertIn('Slide 3: Text runs off the slide.', lines)
        self.assertFalse([line for line in lines if line.startswith('Slide 3: 1 fix')])

    def test_a_slide_the_stopped_whole_deck_note_left_says_to_redraw_it(self):
        path = self.desk_deck()
        view = copy.deepcopy(self.run_of(path))
        next(card for card in cards_of(view['desk']) if card['number'] == 6)['note'] = {
            'status': 'set aside', 'whole': True, 'note': 'Fewer words.'}
        shot = self.open_deck(path, view, [{'snapshot': 'desk'}])['snapshots']['desk']
        self.assertTrue([name for name in shot['buttons']
                         if name.startswith('Slide 6: ') and name.endswith(', not redrawn')])
        self.assertIn('Slide 6: Not redrawn when the whole-deck note was stopped: Redraw slide 6 '
                      'draws it again.', shot['text'].split('\n'))

    def test_the_first_key_typed_marks_the_slide_and_keeps_the_box(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(3), {'fill': 'Title of slide 3', 'value': 'Typed', 'stay': True},
            {'snapshot': 'typed'}])
        shot = result['snapshots']['typed']
        self.assertIn('Slide 3: Words not saved yet.', shot['text'].split('\n'))
        self.assertTrue([name for name in shot['buttons']
                         if name.startswith('Slide 3: ') and name.endswith(', waits for you')])
        self.assertEqual(shot['focus'], 'desk-title-3')
        self.assertEqual(shot['fields']['Title of slide 3'], 'Typed')
        self.assertEqual(self.posts(result), [])

    def test_with_no_deliver_here_the_summary_says_where_the_deck_stands(self):
        path = self.desk_deck()
        view = self.run_of(path)
        delivered = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected'],
                                               'blockers_seen': view['desk']['blockers_seen']})
        shot = self.open_deck(path, delivered, [{'snapshot': 'delivered'}])['snapshots'][
            'delivered']
        lines = shot['text'].split('\n')
        self.assertTrue(any(line.startswith('Where the deck stands') for line in lines))
        self.assertNotIn('Before you deliver', lines)
        self.assertNotIn('Nothing blocks delivery.', lines)
        self.assertNotIn('What Deliver will use', lines)
        self.assertIn('The brand check found nothing that blocks delivery.', lines)

    def test_the_caveat_and_source_are_folded_and_the_whole_deck_note_comes_last(self):
        path = self.desk_deck()
        view = self.run_of(path)
        card = next(card for card in cards_of(view['desk'])
                    if not card['lead'] and (card['words'].get('caveat')
                                             or card['words'].get('source')))
        number = card['number']
        result = self.open_deck(path, view, [
            to(number), {'snapshot': 'folded'}, {'click': 'Caveat and source'},
            {'snapshot': 'open'}])
        folded, opened = result['snapshots']['folded'], result['snapshots']['open']
        boxes = [label for label in opened['fields']
                 if label.startswith(('Caveat', 'Source')) and label.endswith(f'slide {number}')]
        self.assertTrue(boxes)
        for label in boxes:
            self.assertNotIn(label, folded['fields'])
        lines = folded['text'].split('\n')
        self.assertLess(lines.index(f'Slide {number} of 8'), lines.index('Change the whole deck'))
        # The note's price says the section it redraws, and the slides in it.
        self.assertIn(card['price'], lines)
        self.assertIn('Redraws section', card['price'])


SESSION_SHAPE = r'^[0-9a-f]{16}$'


class WordsTests(DeskPageCase):
    """Task 2.5: a slide's words, its speaker notes and its History, on its card."""

    def card(self, view: dict, number: int) -> dict:
        return next(card for card in cards_of(view['desk']) if card['number'] == number)

    def test_first_dirty_status_and_autosave_preserve_notes_focus(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(1),
            {'fill': 'Speaker notes for slide 1', 'value': 'One sentence at a time.', 'stay': True},
            {'snapshot': 'typing'}, {'timer': 'flush'}, {'snapshot': 'saved'}],
            **{'POST /api/desk-notes': [ok(view)]})
        self.assertEqual(result['snapshots']['typing']['focus'], 'desk-notes-1')
        self.assertEqual(result['snapshots']['saved']['focus'], 'desk-notes-1')
        self.assertIn('One sentence at a time.', str(result['requests']))

    def test_typing_saves_a_second_after_the_last_key(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(3), {'fill': 'Title of slide 3', 'value': 'Batches restart in turn'},
            {'snapshot': 'typed'}, {'timer': 'flush'}, {'snapshot': 'saved'}],
            **{'POST /api/desk-words': [ok(view)]})
        self.assertEqual(result['snapshots']['typed']['posts'], 0, 'nothing is sent while typing')
        (address, body), = self.posts(result)
        self.assertEqual(address, '/api/desk-words')
        self.assertRegex(body.pop('session'), SESSION_SHAPE)
        self.assertEqual(body, {'path': path, 'number': 3, 'field': 'title',
                                'text': 'Batches restart in turn',
                                'seen': view['desk']['seen']})
        self.assertIn('Saved.', result['snapshots']['saved']['text'])
        # What the page sends is what the server takes.
        after = self.post('desk-words', {**body, 'session': 'a' * 16})
        self.assertEqual(self.card(after, 3)['words']['title'], 'Batches restart in turn')

    def test_a_point_saves_by_its_place_in_the_slide(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(3), {'fill': 'Point 2 text of slide 3', 'value': 'Requests are dropped.'},
            {'timer': 'flush'}], **{'POST /api/desk-words': [ok(view)]})
        (_, body), = self.posts(result)
        self.assertEqual((body['field'], body['text']), (['points', 1, 'text'],
                                                          'Requests are dropped.'))

    def test_an_old_form_is_said_on_its_card_and_keeps_the_words(self):
        path = self.desk_deck()
        view = self.run_of(path)
        refused = {'status': 400, 'body': {'error': 'This slide changed since you opened '
                                                    'it. Reload to see the latest.'}}
        result = self.open_deck(path, view, [
            to(3), {'fill': 'Title of slide 3', 'value': 'Batches restart in turn'},
            {'timer': 'flush'}, {'snapshot': 'refused'}],
            **{'POST /api/desk-words': [refused]})
        shot = result['snapshots']['refused']
        self.assertIn('This slide changed since you opened it.', shot['text'])
        self.assertEqual(shot['fields']['Title of slide 3'], 'Batches restart in turn')

    def test_speaker_notes_are_their_own_box(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(3), {'snapshot': 'desk'},
            {'fill': 'Speaker notes for slide 3', 'value': 'Say why one instance drops.'},
            {'timer': 'flush'}], **{'POST /api/desk-notes': [ok(view)]})
        shot = result['snapshots']['desk']
        # Its own box, labelled "Speaker notes", and the slide named for a screen reader.
        self.assertIn('Speaker notes for slide 3', shot['text'].split('\n'))
        self.assertEqual(shot['fields']['Speaker notes for slide 3'], self.card(view, 3)['notes'])
        self.assertNotIn('Speaker notes: ', shot['text'])
        (address, body), = self.posts(result)
        self.assertEqual(address, '/api/desk-notes')
        self.assertRegex(body.pop('session'), SESSION_SHAPE)
        self.assertEqual(body, {'path': path, 'number': 3, 'text': 'Say why one instance drops.',
                                'seen': view['desk']['seen']})
        after = self.post('desk-notes', {**body, 'session': 'b' * 16})
        self.assertEqual(self.card(after, 3)['notes'], 'Say why one instance drops.')

    def test_selecting_words_shows_the_shared_selection_bar(self):
        path = self.desk_deck()
        view = self.run_of(path)
        title = self.card(view, 3)['words']['title']
        start = title.index('more than one')
        result = self.open_deck(path, view, [
            to(3), {'snapshot': 'none'},
            {'select': 'Title of slide 3', 'start': start, 'end': start + len('more than one')},
            {'snapshot': 'selected'}, {'click': 'Shorten'}],
            **{'POST /api/desk-selection': [ok(view)]})
        shots = result['snapshots']
        self.assertNotIn('Rephrase', shots['none']['buttons'])
        selected = shots['selected']
        for action in ('Rephrase', 'Shorten', 'Expand', 'Fix', 'Ask…'):
            self.assertIn(action, selected['buttons'])
        self.assertLessEqual(len(selected['filled']), 1)
        self.assertEqual(self.posts(result), [('/api/desk-selection', {
            'path': path, 'number': 3, 'field': 'title', 'start': start,
            'end': start + len('more than one'), 'action': 'shorten',
            'seen': view['desk']['seen'], 'passage': 'more than one'})])

    def test_ask_asks_what_should_change_first(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(3), {'select': 'Title of slide 3', 'start': 0, 'end': 8}, {'click': 'Ask…'},
            {'click': 'Go'}, {'snapshot': 'empty'},
            {'fill': 'What should change in the selected words?', 'value': 'Say it plainly.'},
            {'click': 'Go'}], **{'POST /api/desk-selection': [ok(view)]})
        self.assertIn('Say what should change in the words first.',
                      result['snapshots']['empty']['text'])
        (_, body), = self.posts(result)
        self.assertEqual((body['action'], body['instruction'], body['start'], body['end']),
                         ('ask', 'Say it plainly.', 0, 8))

    def test_an_unfit_edit_offers_redraw_with_the_price_or_discard(self):
        path = self.desk_deck()
        view = self.run_of(path)
        unfit = copy.deepcopy(view)
        card = self.card(unfit, 3)
        card['unfit'] = {'number': 3, 'field': 'title', 'text': 'A much longer title',
                         'lines': ['when-capacity-holds: the title runs off the slide.'],
                         'at': '2026-10-27T09:00:00Z',
                         'says': 'These words do not fit the slide as it is drawn.'}
        result = self.open_deck(path, unfit, [
            to(3), {'snapshot': 'unfit'}, {'click': 'Redraw with these words'}, {'click': 'Discard'}],
            **{'POST /api/desk-redraw-words': [ok(unfit)], 'POST /api/desk-discard': [ok(view)]})
        shot = result['snapshots']['unfit']
        lines = shot['text'].split('\n')
        for said in ('These words do not fit the slide as it is drawn.',
                     'when-capacity-holds: the title runs off the slide.'):
            self.assertIn(said, shot['text'])
        self.assertIn('A much longer title', shot['text'] + json.dumps(shot['fields']))
        self.assertEqual(lines[lines.index('Redraw with these words') + 2], card['price'])
        self.assertIn('Discard', shot['buttons'])
        self.assertEqual(self.posts(result), [
            ('/api/desk-redraw-words', {'path': path, 'number': 3, 'field': 'title',
                                        'text': 'A much longer title',
                                        'expected': view['desk']['expected']}),
            ('/api/desk-discard', {'path': path, 'number': 3})])

    def test_history_compares_words_and_pictures(self):
        path = self.desk_deck()
        first = self.run_of(path)
        card = self.card(first, 3)
        self.post('desk-words', {'path': path, 'number': 3, 'field': 'title',
                                 'text': 'Batches restart in turn', 'seen': first['desk']['seen'],
                                 'session': 'c' * 16})
        view = self.run_of(path)
        found = self.get('desk-versions', path=path, slide=card['id'])
        self.assertEqual(found['versions'][0]['source'], 'save')
        self.assertTrue(found['versions'][0]['picture'])
        result = self.open_deck(path, view, [
            to(3), {'click': 'History of slide 3'}, {'snapshot': 'history'}, {'click': 'Restore'}],
            **{'GET /api/desk-versions': [ok(found)], 'POST /api/desk-restore': [ok(view)]})
        shot = result['snapshots']['history']
        sheet = shot['sheet']
        self.assertIn('History of slide 3', sheet)
        self.assertIn('Before words you typed', sheet)
        # The words then, compared with the words now.
        self.assertIn(card['words']['title'].split()[0], sheet)
        self.assertIn('Batches restart in turn', sheet)
        kinds = sorted(picture['of'].split('kind=')[1].split('&')[0]
                       for picture in shot['pictures'])
        self.assertIn('version', kinds)
        self.assertIn('build', kinds)
        self.assertEqual(self.posts(result), [('/api/desk-restore', {
            'path': path, 'slide': card['id'], 'index': 0, 'seen': view['desk']['seen'],
            'stamp': found['versions'][0]['stamp']})])
        asked = [request['address'] for request in result['requests']
                 if request['address'].startswith('/api/desk-versions')]
        self.assertTrue(asked)
        # What the page sends is what the server takes.
        after = self.post('desk-restore', self.posts(result)[0][1])
        self.assertEqual(self.card(after, 3)['words']['title'], card['words']['title'])

    def test_restore_is_bound_to_the_version_by_its_stamp(self):
        path = self.desk_deck()
        view = self.run_of(path)
        card = self.card(view, 3)
        older = {'at': '2026-10-27T08:00:00Z', 'source': 'save', 'stamp': 'b' * 16,
                 'words': {**card['words'], 'title': 'An older title', 'notes': card['notes']},
                 'picture': None}
        newer = {**older, 'at': '2026-10-27T09:00:00Z', 'stamp': 'a' * 16,
                 'words': {**older['words'], 'title': 'A newer title'}}
        result = self.open_deck(path, view, [
            to(3), {'click': 'History of slide 3'}, {'snapshot': 'history'},
            {'click': 'Restore the version kept'}],
            **{'GET /api/desk-versions': [ok({'versions': [newer, older]})],
               'POST /api/desk-restore': [ok(view)]})
        sheet = result['snapshots']['history']['sheet']
        self.assertLess(sheet.index('A newer title'), sheet.index('An older title'))
        self.assertEqual(self.posts(result), [('/api/desk-restore', {
            'path': path, 'slide': card['id'], 'index': 0, 'seen': view['desk']['seen'],
            'stamp': 'a' * 16})])

    def test_words_typed_and_not_saved_offer_no_selection_bar(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            to(3), {'fill': 'Title of slide 3', 'value': 'Batches restart in turn'},
            {'select': 'Title of slide 3', 'start': 0, 'end': 7}, {'snapshot': 'typed'}])
        self.assertNotIn('Rephrase', result['snapshots']['typed']['buttons'])
        unfit = copy.deepcopy(view)
        self.card(unfit, 3)['unfit'] = {
            'number': 3, 'field': 'title', 'text': 'A much longer title', 'lines': ['Too long.'],
            'at': '2026-10-27T09:00:00Z', 'says': 'These words do not fit the slide as it is '
                                                  'drawn.'}
        result = self.open_deck(path, unfit, [
            to(3), {'select': 'Title of slide 3', 'start': 0, 'end': 6}, {'snapshot': 'unfit'}])
        self.assertNotIn('Rephrase', result['snapshots']['unfit']['buttons'])

    def test_a_restore_that_does_not_fit_shows_the_version_and_redraws_it(self):
        path = self.desk_deck()
        view = self.run_of(path)
        unfit = copy.deepcopy(view)
        card = self.card(unfit, 3)
        kept = {**card['words'], 'title': 'An older, much longer title',
                'caveat': 'An older caveat.', 'notes': 'Older notes.'}
        card['unfit'] = {'number': 3, 'field': 'restore', 'text': '', 'words': kept,
                         'lines': ['when-capacity-holds: the title runs off the slide.'],
                         'at': '2026-10-27T09:00:00Z',
                         'says': 'These words do not fit the slide as it is drawn.'}
        result = self.open_deck(path, unfit, [
            to(3), {'snapshot': 'unfit'}, {'click': 'Redraw with these words'}],
            **{'POST /api/desk-redraw-words': [ok(view)]})
        text = result['snapshots']['unfit']['text']
        for said in ('These words do not fit the slide as it is drawn.',
                     'An older, much longer title', 'An older caveat.', 'Older notes.',
                     kept['points'][0]['text']):
            self.assertIn(said, text)
        self.assertNotIn('Your words: “”', text)
        self.assertEqual(self.posts(result), [('/api/desk-redraw-words', {
            'path': path, 'number': 3, 'field': 'restore', 'text': '',
            'expected': view['desk']['expected']})])

    def test_the_boxes_take_as_many_characters_as_the_runner(self):
        path = self.desk_deck()
        shot = self.open_deck(path, self.run_of(path), [to(3), {'snapshot': 'desk'}])[
            'snapshots']['desk']
        self.assertEqual(shot['limits']['Speaker notes for slide 3'], 4000)
        self.assertEqual(shot['limits']['Title of slide 3'], 2000)
        self.assertEqual(shot['limits']['Point 1 text of slide 3'], 2000)

    def test_a_lead_slide_s_words_are_boxes_with_no_points(self):
        path = self.desk_deck()
        view = self.run_of(path)
        shot = self.open_deck(path, view, [{'snapshot': 'desk'}])['snapshots']['desk']
        self.assertEqual(shot['fields']['Title of slide 1'], self.card(view, 1)['words']['title'])
        self.assertFalse([label for label in shot['fields'] if label.startswith('Point')
                          and label.endswith('of slide 1')])
        self.assertNotIn('How should this slide change? Slide 1', shot['fields'])

    def test_no_word_a_person_should_not_read_on_the_words(self):
        path = self.desk_deck()
        view = self.run_of(path)
        card = self.card(view, 3)
        found = {'versions': [{'at': '2026-10-27T09:00:00Z', 'source': 'save',
                               'words': {**card['words'], 'notes': card['notes']},
                               'stamp': 'abcdef1234567890', 'picture': None}]}
        result = self.open_deck(path, view, [
            to(3), {'select': 'Title of slide 3', 'start': 0, 'end': 8}, {'snapshot': 'bar'},
            {'click': 'History of slide 3'}, {'snapshot': 'history'}],
            **{'GET /api/desk-versions': [ok(found)]})
        for name, shot in result['snapshots'].items():
            with self.subTest(name):
                said = shot['text'] + shot['sheet']
                self.assertIsNone(FORBIDDEN_WORDS.search(said))
                self.assertNotIn('abcdef1234567890', said)


STRICT_WORDS = ("This deck keeps your own deck's words exactly. Change them in your deck, or "
                'start again at Redesign, keep content.')
OWN_NOTES = ('Speaker notes in your own deck are kept as they are. Selected changes changes '
             'only the text on the slides.')


class LeadCardTests(DeskPageCase):
    """#516: a cover, section or closing slide's words are typed on its own card and saved a
    second after the last key, as any card's words are (`desk-words`, with its limit and its
    "does not fit" refusal), with no price; the Outline tab then shows the same words."""

    @staticmethod
    def card_of(view: dict, number: int) -> dict:
        return next(card for card in cards_of(view['desk']) if card['number'] == number)

    def test_a_cover_s_title_is_saved_as_it_is_typed_and_the_outline_tab_agrees(self):
        path = self.desk_deck()
        view = self.run_of(path)
        title = 'Rolling restarts, plainly'
        result = self.open_deck(path, view, [
            to(1), {'snapshot': 'card'}, {'fill': 'Title of slide 1', 'value': title},
            {'snapshot': 'typed'}, {'timer': 'flush'}, {'snapshot': 'saved'}],
            **{'POST /api/desk-words': [ok(view)]})
        card = result['snapshots']['card']
        self.assertEqual(card['fields']['Title of slide 1'], 'Rolling restarts')
        self.assertEqual(card['limits']['Title of slide 1'], 2000)
        self.assertIn('Subtitle of slide 1', card['fields'])
        # No price: a lead slide's words are put in its drawing with no assistant.
        lead = card['text'][card['text'].index('Slide 1 · Cover'):card['text'].index('History')]
        for priced in ('Last time', 'Its price is worked out', 'Redraw slide 1', 'Save'):
            self.assertNotIn(priced, lead)
        self.assertEqual(result['snapshots']['typed']['posts'], 0, 'nothing is sent while typing')
        (address, body), = self.posts(result)
        self.assertEqual(address, '/api/desk-words')
        self.assertRegex(body.pop('session'), SESSION_SHAPE)
        self.assertEqual(body, {'path': path, 'number': 1, 'field': 'title', 'text': title,
                                'seen': view['desk']['seen']})
        self.assertIn('Saved.', result['snapshots']['saved']['text'])
        # What the page sends is what the server takes, and both views read the same words.
        after = self.post('desk-words', {**body, 'session': 'a' * 16})
        self.assertEqual(self.card_of(after, 1)['words']['title'], title)
        self.assertEqual(after['desk']['outline']['slides'][0]['title'], title)
        again = self.open_deck(path, after, [to(1), {'snapshot': 'card'}, {'click': 'Outline'},
                                             {'snapshot': 'outline'}])['snapshots']
        self.assertEqual(again['card']['fields']['Title of slide 1'], title)
        self.assertEqual(again['outline']['fields']['Title of slide 1'], title)

    def test_a_lead_slide_s_detail_is_a_box_on_its_card_saved_the_same_way(self):
        # The slides tool's lead layouts take one line under the title, so no deck here has a
        # lead slide with a detail: the card is shown one to see its box and what it sends.
        path = self.desk_deck()
        view = self.run_of(path)
        shown = copy.deepcopy(view)
        self.card_of(shown, 1)['words']['detail'] = 'Thirty minutes.'
        result = self.open_deck(path, shown, [
            to(1), {'snapshot': 'card'}, {'fill': 'Detail of slide 1', 'value': 'Twenty minutes.'},
            {'timer': 'flush'}], **{'POST /api/desk-words': [ok(view)]})
        self.assertEqual(result['snapshots']['card']['fields']['Detail of slide 1'],
                         'Thirty minutes.')
        (address, body), = self.posts(result)
        self.assertEqual((address, body['number'], body['field'], body['text']),
                         ('/api/desk-words', 1, 'detail', 'Twenty minutes.'))

    def test_an_unsaved_outline_title_is_said_on_the_lead_card(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            {'click': 'Outline'}, {'fill': 'Title of slide 1', 'value': 'A cover'},
            {'click': 'Cover'}, to(1), {'snapshot': 'card'}],
            **{'POST /api/desk-outline-price': [ok({'says': 'No section changes.',
                                                    'sections': []})]})
        self.assertIn('On the Outline tab its title is “A cover”, not saved yet.',
                      result['snapshots']['card']['text'])


class ExistingDeskTests(DeskPageCase):
    """An existing deck shows the current slide first, with its original on demand.
    Brand only and Polish explain why the slide text is read-only.
    Selected changes exposes editable text boxes and keeps the original notes."""

    def existing(self, level: str, **more) -> tuple[str, dict]:
        self.workers.queued['outline'] = [runner_support.read_word_for_word(self)]
        if level == 'selected':
            self.workers.then('patch', plan_on(2))
            more.setdefault('selected', 'Shorten the words on slide 2')
        path = self.started(route='existing', level=level, title='Old deck', flow='desk',
                            look='default', source={'kind': 'upload', 'name': 'old.pptx'},
                            uploads={'old.pptx': test_desk.DECK}, **more)
        view = self.run_of(path)
        self.assertEqual(view['gate']['name'], 'gate:build', view['sentence'])
        return path, view

    def test_an_existing_deck_fetches_the_original_only_for_comparison(self):
        path, view = self.existing('polish')
        card = next(card for card in cards_of(view['desk']) if card['number'] == 2)
        self.assertEqual(card['before'], {'kind': 'original', 'ref': 2})
        result = self.open_deck(path, view, [
            to(2), {'snapshot': 'desk'}, {'disclose': 'compare-slide-2'},
            {'see': 'Slide 2 as it was in your deck'}, {'see': 'Slide 2'}, {'snapshot': 'seen'}])
        shot = result['snapshots']['desk']
        self.assertIn('Compare with original', shot['text'])
        self.assertNotIn('Slide 2 as it was in your deck', shot['text'])
        self.assertIn('Slide 2 as it was in your deck',
                      [image['alt'] for image in result['snapshots']['seen']['pictures']])
        kinds = sorted(picture['of'].split('kind=')[1].split('&')[0]
                       for picture in result['snapshots']['seen']['pictures'])
        self.assertIn('original', kinds)
        self.assertIn('build', kinds)

    def test_brand_only_cards_show_words_read_only_with_the_reason(self):
        path, view = self.existing('brand-only')
        self.assertEqual(view['desk']['words_locked'], STRICT_WORDS)
        result = self.open_deck(path, view, [
            to(2), {'snapshot': 'desk'},
            {'fill': 'Speaker notes for slide 2', 'value': 'Two minutes.'}, {'timer': 'flush'}],
            **{'POST /api/desk-notes': [ok(view)]})
        shot = result['snapshots']['desk']
        self.assertIn(STRICT_WORDS, shot['text'])
        boxes = list(shot['fields'])
        self.assertFalse([label for label in boxes if label.startswith(('Title', 'Point',
                                                                        'Subtitle'))], boxes)
        self.assertIn('Speaker notes for slide 2', boxes)
        card = next(card for card in cards_of(view['desk']) if card['number'] == 2)
        self.assertIn(card['words']['title'], shot['text'])
        self.assertEqual([address for address, _ in self.posts(result)], ['/api/desk-notes'])
        # A note on the slide still redraws it.
        self.assertIn('Redraw slide 2', shot['buttons'])

    def test_selected_changes_hide_the_notes_box_with_the_reason(self):
        path, view = self.existing('selected')
        self.assertEqual(view['desk']['notes_locked'], OWN_NOTES)
        card = next(card for card in cards_of(view['desk']) if card['number'] == 2)
        self.assertEqual(card['objects'][1]['runs'], ['Ship apps ', 'in minutes.'])
        result = self.open_deck(path, view, [
            {'snapshot': 'first'}, to(2), {'snapshot': 'desk'},
            {'fill': 'Text box 2, part 1 of slide 2', 'value': 'Ship fast'},
            {'timer': 'flush'}], **{'POST /api/desk-words': [ok(view)]})
        shot = result['snapshots']['desk']
        self.assertIn(OWN_NOTES, shot['text'])
        self.assertFalse([label for label in shot['fields'] if 'Speaker notes' in label])
        self.assertEqual(shot['fields']['Text box 2, part 2 of slide 2'], 'in minutes.')
        first = next(card for card in cards_of(view['desk']) if card['number'] == 1)
        self.assertEqual(result['snapshots']['first']['fields']['Text box 1 of slide 1'],
                         first['objects'][0]['runs'][0])
        # Your own deck has no sections and no whole-deck note; its slides take a note.
        self.assertFalse([heading for heading in shot['headings']
                          if heading.startswith('Section')])
        self.assertNotIn('Redraw every section', shot['buttons'])
        self.assertNotIn('History of slide 2', shot['buttons'])
        # A note plans the slide's changes again: nothing of your own deck is redrawn.
        self.assertIn('Change slide 2', shot['buttons'])
        self.assertFalse([name for name in shot['buttons'] if name.startswith('Redraw')])
        self.assertNotIn('Outline', shot['buttons'])
        # The slide navigator is enough when there is no outline or second group.
        self.assertEqual(shot['partsList'], [])
        self.assertIn('Compare with original', shot['text'].split('\n'))
        (address, body), = self.posts(result)
        self.assertEqual(address, '/api/desk-words')
        self.assertEqual((body['number'], body['field'], body['text']),
                         (2, ['object', '3', 0], 'Ship fast'))
        # What the page sends is what the server takes.
        after = self.post('desk-words', body)
        self.assertEqual(next(card for card in cards_of(after['desk'])
                              if card['number'] == 2)['objects'][1]['runs'],
                         ['Ship fast ', 'in minutes.'])

    def test_a_change_your_deck_could_not_take_offers_only_discard(self):
        path, view = self.existing('selected')
        view = copy.deepcopy(view)
        card = next(card for card in cards_of(view['desk']) if card['number'] == 2)
        refused = ('This change could not be made to the copy of your deck, so the copy is as '
                   'it was before it.')
        card['unfit'] = {'number': 2, 'field': ['object', '3', 0], 'text': 'Ship fast',
                         'lines': ['slide 2, object 3: geometry-style-or-relationships-changed.'],
                         'says': refused}
        result = self.open_deck(path, view, [to(2), {'snapshot': 'desk'}, {'click': 'Discard'}],
                                **{'POST /api/desk-discard': [ok(self.run_of(path))]})
        shot = result['snapshots']['desk']
        self.assertIn(refused, shot['text'])
        self.assertEqual(shot['fields']['Text box 2, part 1 of slide 2'], 'Ship fast')
        self.assertNotIn('Redraw with these words', shot['buttons'])
        self.assertEqual(self.posts(result), [('/api/desk-discard', {'path': path, 'number': 2})])

    def test_no_word_a_person_should_not_read_on_an_existing_deck(self):
        for level in ('brand-only', 'selected'):
            path, view = self.existing(level)
            result = self.open_deck(path, view, [{'snapshot': 'desk'}])
            with self.subTest(level):
                said = result['snapshots']['desk']['text']
                self.assertIsNone(FORBIDDEN_WORDS.search(said))
                self.assertNotIn(view['desk']['expected'], said)


class UpgradePageTests(DeskPageCase):
    """Issue #538: a Selected changes deck offers Upgrade to Redesign, keep content in its
    head, saying what is locked and why, and where its speaker notes would be; it is asked in
    place, spends nothing, and the deck then waits for Start on a step that states the cost.
    No other level offers it."""

    UPGRADE = 'Upgrade to Redesign, keep content'
    existing = ExistingDeskTests.existing

    def test_selected_changes_offers_upgrade_under_redesign_and_where_notes_are_locked(self):
        from runner import desk as desks
        path, view = self.existing('selected')
        offer = view['desk']['upgrade']
        result = self.open_deck(path, view, [
            {'disclose': 'desk-upgrade-options'}, {'snapshot': 'head'}, to(2),
            {'snapshot': 'card'}, {'click': self.UPGRADE},
            {'snapshot': 'asked'}, {'click': 'Upgrade'}, {'snapshot': 'after'}],
            **{'POST /api/desk-upgrade': [ok(view)]})
        shots = result['snapshots']
        self.assertIn(desks.UPGRADE_LOCKED, shots['head']['text'])
        self.assertIn(desks.OWN_NOTES, shots['card']['text'])
        # Once under Redesign and once where the speaker notes are locked. Neither is filled, so
        # Deliver stays the one filled action.
        self.assertEqual(shots['card']['buttons'].count(self.UPGRADE), 2)
        self.assertNotIn(self.UPGRADE, shots['card']['filled'])
        self.assertEqual(shots['card']['off'], [name for name in shots['card']['off']
                                                if name != self.UPGRADE])
        # Asked in place, saying what happens; nothing is sent until it is answered.
        asked = shots['asked']
        self.assertIn(offer['confirm'], asked['text'])
        self.assertIn('This cannot be undone.', asked['text'])
        self.assertIn('Keep Selected changes', asked['buttons'])
        self.assertEqual(asked['dialogs'], [])
        self.assertIn('Upgraded to Redesign, keep content. Nothing is spent until you press '
                      'Start.', shots['after']['toasts'])
        (address, body), = self.posts(result)
        self.assertEqual((address, body), ('/api/desk-upgrade', {
            'path': path, 'expected': view['desk']['expected']}))
        # What the page sends is what the server takes: the deck waits on its priced step.
        upgraded = self.post('desk-upgrade', body)
        self.assertEqual(upgraded['gate']['name'], 'gate:redesign')

    def test_keeping_selected_changes_sends_nothing(self):
        path, view = self.existing('selected')
        result = self.open_deck(path, view, [{'click': self.UPGRADE},
                                             {'click': 'Keep Selected changes'},
                                             {'snapshot': 'kept'}])
        self.assertEqual(self.posts(result), [])
        self.assertNotIn('Keep Selected changes', result['snapshots']['kept']['buttons'])
        self.assertIn(self.UPGRADE, result['snapshots']['kept']['buttons'])

    def test_a_refused_upgrade_says_why_beside_it(self):
        from runner import desk as desks
        path, view = self.existing('selected')
        view = copy.deepcopy(view)
        view['desk']['upgrade']['refused'] = desks.UPGRADE_HALTED
        result = self.open_deck(path, view, [{'disclose': 'desk-upgrade-options'},
                                             {'snapshot': 'desk'}, to(2), {'snapshot': 'card'}])
        shot = result['snapshots']['card']
        # Said in the head and beside the locked speaker notes, as text a touch screen shows,
        # and both buttons are off.
        self.assertEqual(shot['text'].count(desks.UPGRADE_HALTED), 2)
        self.assertEqual(shot['off'].count(self.UPGRADE), 2)

    def test_no_other_level_offers_the_upgrade(self):
        from runner import desk as desks
        for level in ('polish', 'redesign'):
            path, view = self.existing(level)
            self.assertIsNone(view['desk']['upgrade'])
            result = self.open_deck(path, view, [to(2), {'snapshot': 'desk'}])
            with self.subTest(level):
                self.assertNotIn(self.UPGRADE, result['snapshots']['desk']['buttons'])
                self.assertNotIn(desks.UPGRADE_LOCKED, result['snapshots']['desk']['text'])

    def test_the_priced_step_states_the_cost_and_start_begins_the_redesign(self):
        path, view = self.existing('selected')
        upgraded = self.post('desk-upgrade', {'path': path, 'expected': view['desk']['expected']})
        gate = upgraded['gate']
        result = self.open_deck(path, upgraded, [
            {'snapshot': 'step'}, {'click': 'Start the redesign'}],
            **{'POST /api/desk-redesign-start': [ok(upgraded)]})
        shot = result['snapshots']['step']
        self.assertIn(gate['price']['says'], shot['text'])
        self.assertIn('Nothing has been spent', shot['text'])
        self.assertIn(gate['upgraded']['says'], shot['text'])
        # Start is the screen's one filled action.
        self.assertEqual(shot['filled'], ['Start the redesign'])
        self.assertNotIn(self.UPGRADE, shot['buttons'])
        self.assertIsNone(FORBIDDEN_WORDS.search(shot['text']))
        self.assertEqual(self.posts(result), [('/api/desk-redesign-start', {'path': path})])
        # The server takes it: the deck is read as it is now and redrawn, in the brand's
        # default look as its start chose, back to the desk.
        started = self.post('desk-redesign-start', {'path': path})
        self.assertEqual(started['gate']['name'], 'gate:build', started['sentence'])
        self.assertEqual(started['desk']['level'], 'redesign')

    def test_the_priced_step_on_another_computer_says_where_to_start_it(self):
        from runner import desk as desks
        path, view = self.existing('selected')
        upgraded = copy.deepcopy(self.post('desk-upgrade', {
            'path': path, 'expected': view['desk']['expected']}))
        upgraded['gate']['elsewhere'] = desks.REDESIGN_ELSEWHERE
        shot = self.open_deck(path, upgraded, [{'snapshot': 'step'}])['snapshots']['step']
        self.assertIn(desks.REDESIGN_ELSEWHERE, shot['text'])
        self.assertNotIn('Start the redesign', shot['buttons'])

    def test_a_deck_stopped_at_the_priced_step_says_to_resume_it_first(self):
        from runner import desk as desks
        path, view = self.existing('selected')
        self.post('desk-upgrade', {'path': path, 'expected': view['desk']['expected']})
        stopped = self.post('run', {'path': path, 'action': 'stop'})
        self.assertIsNone(stopped['gate'])
        self.assertEqual(stopped['desk']['redesign_stopped'], desks.REDESIGN_STOPPED)
        shot = self.open_deck(path, stopped, [{'snapshot': 'step'}])['snapshots']['step']
        self.assertIn(desks.REDESIGN_STOPPED, shot['text'])
        self.assertNotIn('Start the redesign', shot['buttons'])
        self.assertIn('Resume', shot['buttons'])

    def test_earlier_deliveries_are_listed_while_the_deck_is_redrawn(self):
        path, view = self.existing('selected')
        delivered = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected']})
        upgraded = self.post('desk-upgrade', {'path': path,
                                              'expected': delivered['desk']['expected']})
        shot = self.open_deck(path, upgraded, [{'snapshot': 'step'}])['snapshots']['step']
        self.assertIn('Delivered before', shot['text'])
        self.assertIn('Revision 1 · Google Slides', shot['text'])
        self.assertIn(upgraded['desk']['upgraded']['says'], shot['text'])


BLOCKED = {'status': 'BLOCKED', 'warnings': [],
           'blockers': [{'slide': 3, 'says': 'Text runs off the slide.', 'code': 'OUT_OF_BOUNDS'}]}


class FinishingPageTests(DeskPageCase):
    """Task 4.6: Sources and Research in the desk's aside, and Finishing as a panel."""

    def research_deck(self) -> str:
        return self.desk_deck(research=True)

    def test_add_a_source_is_an_aside_with_a_file_and_pasted_text(self):
        path = self.desk_deck()
        view = self.run_of(path)
        self.assertEqual(view['desk']['sources'], [])
        result = self.open_deck(path, view, [
            {'snapshot': 'desk'},
            {'attach': 'A file', 'files': [{'name': 'runbook.md',
                                            'text': '# Runbook\n\nTwo batches at a time.\n'}]},
            {'polls': 1},
            {'click': 'Add the pasted text'}, {'snapshot': 'empty'},
            {'fill': 'Or paste its text', 'value': 'Health checks gate each batch.'},
            {'fill': 'Its title', 'value': 'Pasted notes'},
            {'click': 'Add the pasted text'}],
            **{'POST /api/desk-source': [ok(view), ok(view)]})
        shot = result['snapshots']['desk']
        lines = shot['text'].split('\n')
        # The aside comes after the slides, under its own heading.
        self.assertLess(lines.index('Change the whole deck'), lines.index('Sources'))
        self.assertIn('Add a source', lines)
        for label in ('A file', 'Or paste its text', 'Its title'):
            self.assertIn(label, shot['fields'])
        self.assertIn('No sources yet.', shot['text'])
        self.assertNotIn('Research again', shot['buttons'], 'a deck with no research')
        self.assertIn('Paste the text of the source first.', result['snapshots']['empty']['text'])
        # Keep in library is the visible default, chosen before the file is, and it holds for
        # pasted text too (#257): what it says is what is stored.
        self.assertIn('Keep the file or text', shot['text'].split('\n'))
        self.assertEqual([name for name in shot['pressed'] if name in KEEP_CHOICES],
                         ['Keep in library'])
        self.assertLess(lines.index('Keep the file or text'), lines.index('A file'))
        self.assertIn('Keep in library also saves the file, or the text you paste, in the '
                      'Document Library on this computer', shot['text'])
        self.assertIn('It is shared with no one either way.', shot['text'])
        (file_address, sent_file), (text_address, sent_text) = self.posts(result)
        self.assertEqual((file_address, text_address), ('/api/desk-source', '/api/desk-source'))
        self.assertEqual((sent_file['path'], sent_file['name'], sent_file['library']),
                         (path, 'runbook.md', True))
        self.assertEqual(base64.b64decode(sent_file['content']),
                         b'# Runbook\n\nTwo batches at a time.\n')
        self.assertEqual(sent_text, {'path': path, 'text': 'Health checks gate each batch.',
                                     'title': 'Pasted notes', 'library': True})
        # What the page sends is what the server takes, and nothing is drawn.
        jobs = len(self.workers.jobs)
        kept = self.post('desk-source', sent_file)['library_upload']
        added = self.post('desk-source', sent_text)
        self.assertEqual([one['title'] for one in added['desk']['sources']],
                         ['runbook', 'Pasted notes'])
        self.assertEqual(len(self.workers.jobs), jobs)
        # The library has the file as it was sent, kept locally; the deck's own copy is an
        # ordinary supplied source, as it is with Only this project.
        from studio_core import document_library
        row = document_library.opened().describe(kept['id'])
        self.assertEqual((kept['state'], row['studio'], row['kind'], row['scope'],
                          row['original_name']),
                         ('kept', 'presentation', 'upload', 'local', 'runbook.md'))
        self.assertEqual(document_library.opened().download(kept['id'], 1, 'original')[2],
                         b'# Runbook\n\nTwo batches at a time.\n')
        self.assertNotIn('library', added['desk']['sources'][0])
        # The pasted text is kept there too, as the Markdown the deck keeps of it.
        pasted = added['library_upload']
        self.assertEqual(pasted['state'], 'kept')
        self.assertEqual(document_library.opened().download(pasted['id'], 1, 'original')[2],
                         b'Health checks gate each batch.')
        # Only this project keeps pasted text out of it.
        alone = self.post('desk-source', {**sent_text, 'title': 'Pasted alone',
                                          'library': False})
        self.assertNotIn('library_upload', alone)
        shot = self.open_deck(path, added, [{'snapshot': 'listed'}])['snapshots']['listed']
        self.assertIn('Pasted notes', shot['text'].split('\n'))
        # Added, the focus goes to its row in Sources, not to the page (#257).
        after = copy.deepcopy(added)
        after['desk']['sources'].append({'name': 'more.md', 'title': 'More notes',
                                         'readable': True})
        moved = self.open_deck(path, added, [
            {'fill': 'Or paste its text', 'value': 'More.'},
            {'fill': 'Its title', 'value': 'More notes'},
            {'click': 'Add the pasted text'}, {'snapshot': 'added'}],
            **{'POST /api/desk-source': [ok(after)],
               'GET /api/run': [ok(added), ok(after)]})['snapshots']['added']
        self.assertEqual(moved['focusKey'], 'desk-source 2')
        self.assertEqual(moved['fields']['Or paste its text'], '')

    def test_only_this_project_keeps_the_file_out_of_the_library(self):
        from studio_core import document_library
        path = self.desk_deck()
        view = self.run_of(path)
        upload = {'name': 'limits.md', 'text': '# Limits\n\nForty at most.\n'}
        failed = {**view, 'library_upload': {'state': 'failed', 'problem': 'Not kept: busy.'}}
        # Every refresh after the opening answers with other sources, so the card is drawn
        # again after the failure: what the library said must still be there.
        polled = copy.deepcopy(view)
        polled['desk']['sources'] = [{'name': 'other.md', 'title': 'other', 'readable': True}]
        result = self.open_deck(path, view, [
            {'click': 'Only this project'}, {'snapshot': 'chosen'},
            {'attach': 'A file', 'files': [upload]}, {'polls': 1},
            {'click': 'Keep in library'},
            {'attach': 'A file', 'files': [{**upload, 'name': 'other.md'}]}, {'polls': 1},
            {'poll': True}, {'snapshot': 'failed'}],
            **{'POST /api/desk-source': [ok(view), ok(failed)],
               'GET /api/run': [ok(view), ok(polled)]})
        self.assertIn('other', result['snapshots']['failed']['text'].split('\n'),
                      'the card was drawn again from the refresh')
        self.assertEqual([name for name in result['snapshots']['chosen']['pressed']
                          if name in KEEP_CHOICES], ['Only this project'])
        (_, only), (_, keep) = self.posts(result)
        self.assertEqual((only['library'], keep['library']), (False, True))
        # A failed library save is said on the card; the deck still has the source.
        self.assertIn('Not kept: busy.', result['snapshots']['failed']['text'])
        # The server keeps nothing in the library for Only this project.
        before = document_library.opened(create=True).catalog(limit=50)['total']
        added = self.post('desk-source', only)
        self.assertNotIn('library_upload', added)
        self.assertEqual(document_library.opened().catalog(limit=50)['total'], before)
        self.assertEqual([one['name'] for one in added['desk']['sources']], ['limits.md'])
        # When the library cannot keep it, the deck has its source all the same.
        with mock.patch.object(document_library, 'opened',
                               side_effect=document_library.LibraryError('The library is busy.')):
            said = self.post('desk-source', {**only, 'name': 'other.md', 'library': True})
        self.assertEqual(said['library_upload']['state'], 'failed')
        self.assertIn('The library is busy.', said['library_upload']['problem'])
        self.assertEqual([one['name'] for one in said['desk']['sources']],
                         ['limits.md', 'other.md'])
        refused = self.post('desk-source', {**only, 'name': 'third.md', 'library': 'yes'},
                            expect=400)
        self.assertIn('Keep in library or Only this project', json.dumps(refused))

    def test_a_delivered_deck_says_pdf_saved_only_when_the_library_has_it(self):
        path = self.desk_deck()
        view = self.run_of(path)
        delivered = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected'],
                                               'blockers_seen': view['desk']['blockers_seen']})
        self.assertEqual(delivered['desk']['library']['pdf'], 'saved')
        shot = self.open_deck(path, delivered, [{'snapshot': 'kept'}])['snapshots']['kept']
        # Said on the Delivered card, after the receipts, named apart from the deck's revision
        # (#257): the library counts its own.
        lines = shot['text'].split('\n')
        at = lines.index('Document Library')
        self.assertGreater(at, lines.index('Delivered'))
        self.assertLess(at, lines.index('Sources'))
        self.assertEqual(lines[at + 1], 'PDF saved.')
        self.assertIn('Kept from deck revision 1 as a PDF and its slide Markdown, for any studio '
                      'on this computer. The library numbers its own copies apart from the '
                      'deck: this is library revision '
                      f"{delivered['desk']['library']['revision']}.", shot['text'])
        self.assertNotIn('Keep in library again', shot['buttons'])
        without = copy.deepcopy(delivered)
        without['desk']['library'].update(pdf='needs-export', pdf_note='No PDF was left here.')
        shot = self.open_deck(path, without, [{'snapshot': 'kept'}])['snapshots']['kept']
        self.assertIn('PDF needs export.', shot['text'])
        self.assertIn('No PDF was left here.', shot['text'])
        self.assertNotIn('PDF saved', shot['text'])
        self.assertIn('Keep in library again', shot['buttons'])

    def test_research_again_says_its_price_before_it_posts(self):
        path = self.research_deck()
        view = self.run_of(path)
        desk = view['desk']
        self.assertTrue(desk['research_price'])
        first = desk['research_items'][0]
        result = self.open_deck(path, view, [
            {'snapshot': 'research'}, {'tick': 'Leave out ' + first['title']},
            {'click': 'Leave out the ticked findings'}, {'click': 'Research again'}],
            **{'POST /api/desk-leave-out': [ok(view)],
               'POST /api/desk-research-again': [ok(view)]})
        shot = result['snapshots']['research']
        lines = shot['text'].split('\n')
        self.assertEqual(lines[lines.index('Research again') + 1], desk['research_price'])
        self.assertEqual(lines[lines.index('Leave out the ticked findings') + 1],
                         desk['leave_out_price'])
        self.assertIn('Leave out the ticked findings', shot['off'], 'nothing is ticked yet')
        self.assertEqual(self.posts(result), [
            ('/api/desk-leave-out', {'path': path, 'ids': [first['id']]}),
            ('/api/desk-research-again', {'path': path, 'expected': desk['expected']})])
        # What the page sends is what the server takes.
        again = self.post('desk-research-again', {'path': path, 'expected': desk['expected']})
        self.assertIsNotNone(again['desk'])

    def test_finishing_opens_as_a_panel_with_four_tools(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            {'snapshot': 'desk'}, {'click': 'Finishing'}, {'snapshot': 'panel'},
            {'click': 'Rehearse'}, {'snapshot': 'rehearse'}, {'click': 'All tools'},
            {'click': 'Close'}, {'snapshot': 'closed'}])
        shots = result['snapshots']
        self.assertNotIn('All tools', shots['desk']['buttons'])
        panel = shots['panel']
        for tool in ('Brand check', 'Review the deck', 'Speaker notes', 'Rehearse'):
            self.assertTrue(any(name.startswith(tool) for name in panel['buttons']), tool)
        self.assertIn('Finishing', panel['headings'])
        self.assertEqual(panel['filled'], ['Deliver'])
        self.assertEqual(panel['toolbar'][0]['name'], 'Deliver')
        self.assertIn(view['desk']['rehearse']['says'], shots['rehearse']['text'])
        self.assertNotIn('Rehearse', shots['closed']['headings'])
        self.assertEqual(self.posts(result), [], 'opening a tool that proposes nothing posts '
                         'nothing')

    def test_finishing_and_the_aside_sit_beside_the_slides(self):
        path = self.desk_deck()
        view = self.run_of(path)
        result = self.open_deck(path, view, [
            {'snapshot': 'desk'}, {'click': 'Finishing'}, {'snapshot': 'panel'}, {'poll': True},
            {'snapshot': 'polled'}, {'click': 'Outline'}, {'snapshot': 'outline'},
            {'click': 'Close'}, {'snapshot': 'closed'}])
        shots = result['snapshots']
        # The slides in a column, and beside it the aside, or Finishing while it is open.
        self.assertEqual(shots['desk']['desks'], [{'classes': ['desk-layout'],
                                                   'children': [['desk-column'], ['desk-aside']]}])
        for name in ('panel', 'polled'):
            self.assertEqual(shots[name]['desks'], [{
                'classes': ['desk-layout', 'desk-finishing'],
                'children': [['desk-column'], ['desk-finish']]}], name)
            lines = shots[name]['text'].split('\n')
            self.assertLess(lines.index('Change the whole deck'), lines.index('Sources'), name)
            self.assertLess(lines.index('Sources'), lines.index('Finishing'), name)
        # The Outline tab has no aside: the column alone, until Finishing opens beside it.
        self.assertEqual(shots['outline']['desks'][0]['children'],
                         [['desk-column'], ['desk-finish']])
        self.assertEqual(shots['closed']['desks'], [])

    def test_apply_on_a_finding_shows_the_redraw_price_first(self):
        path = self.desk_deck()
        with mock.patch.object(self.brand, 'audit', return_value=BLOCKED):
            checked = self.post('desk-finish', {'path': path, 'tool': 'brand', 'again': True})
        brand = checked['desk']['finishing']['brand']
        (item,) = brand['items']
        self.assertTrue(item['price'])
        result = self.open_deck(path, checked, [
            {'click': 'Finishing'}, {'click': 'Brand check'}, {'snapshot': 'brand'},
            {'click': 'Apply'}, {'snapshot': 'priced'}, {'click': 'Apply and redraw slide 3'}],
            **{'POST /api/desk-apply': [ok(checked)]})
        shots = result['snapshots']
        self.assertIn('Text runs off the slide.', shots['brand']['text'])
        self.assertIn('Blocks delivery', shots['brand']['text'])
        noted = f"Its note: “{item['after']}”"
        brand_lines, priced = shots['brand']['text'].split('\n'), shots['priced']['text'].split('\n')
        self.assertEqual(brand_lines[brand_lines.index(noted) + 1], 'Apply')
        # Apply says what it redraws first, beside the button that sends it.
        self.assertEqual(priced[priced.index(noted) + 1:priced.index(noted) + 4],
                         [item['price'], 'Apply and redraw slide 3', 'Cancel'])
        self.assertEqual(shots['priced']['posts'], 0, 'nothing is sent before the price')
        self.assertEqual(self.posts(result), [('/api/desk-apply', {
            'path': path, 'set': brand['job'], 'ids': [{'id': item['id']}],
            'seen': checked['desk']['seen']})])
        # What the page sends is what the server takes: slide 3's section is redrawn.
        drawn = len(self.workers.of('section'))
        done = self.post('desk-apply', self.posts(result)[0][1])
        self.assertEqual(done['finished'], {'applied': 1, 'left': []})
        self.assertEqual(len(self.workers.of('section')), drawn + 1)

    def test_rehearse_shows_the_long_slides(self):
        path = self.desk_deck()
        view = self.run_of(path)
        long = copy.deepcopy(view)
        long['desk']['rehearse'] = {
            'slides': [{'number': 4, 'minutes': 11}, {'number': 5, 'minutes': 1}],
            'total': 27, 'long': [4],
            'says': "Slide 4's notes take about 11 minutes; the deck's notes take about 27 of "
                    'your 25 minutes.'}
        result = self.open_deck(path, long, [{'click': 'Finishing'}, {'click': 'Rehearse'},
                                             {'snapshot': 'rehearse'}])
        text = result['snapshots']['rehearse']['text']
        self.assertIn(long['desk']['rehearse']['says'], text)
        self.assertIn('The slides that run long', text)
        self.assertIn('Slide 4: about 11 minutes', text)
        self.assertNotIn('Slide 5: about', text)
        self.assertEqual(self.posts(result), [])

    def test_speaker_notes_show_the_old_and_new_and_apply_with_no_redraw(self):
        path = self.desk_deck()
        proposed = self.post('desk-finish', {'path': path, 'tool': 'notes'})
        proposed = self.run_of(path)
        kept = proposed['desk']['finishing']['notes']
        first = kept['items'][0]
        result = self.open_deck(path, proposed, [
            {'click': 'Finishing'}, {'click': 'Speaker notes'}, {'snapshot': 'notes'},
            {'click': 'Apply'}],
            **{'POST /api/desk-apply': [ok(proposed)]})
        shot = result['snapshots']['notes']
        self.assertIn(proposed['desk']['finish_prices']['notes'], shot['text'])
        self.assertIn('Before', shot['text'].split('\n'))
        self.assertIn(first['after'], shot['text'])
        self.assertEqual(self.posts(result), [('/api/desk-apply', {
            'path': path, 'set': kept['job'], 'ids': [{'id': first['id']}],
            'seen': proposed['desk']['seen']})])
        drawn = len(self.workers.of('section'))
        self.post('desk-apply', self.posts(result)[0][1])
        self.assertEqual(len(self.workers.of('section')), drawn)

    def test_what_the_review_left_is_notes_folded_away_that_never_wait(self):
        path = self.desk_deck()
        shown = reviewed_on(self.run_of(path), 4)
        shown['desk'].update(reviewed=True, review_pass={
            'found': 3, 'done': True, 'left': 1, 'rechecked': True})
        result = self.open_deck(path, shown, [
            {'snapshot': 'desk'}, {'disclose': 'desk-summary'}, {'snapshot': 'summary'},
            {'click': 'Finishing'}, {'click': 'Review the deck'}, {'snapshot': 'review'}])
        shots = result['snapshots']
        review = shots['review']['text']
        self.assertIn('The review found 3 things and made one pass of fixes, which put 2 '
                      'right. 1 note is left to read. The deck does not wait on it: deliver '
                      'when you are ready.', review)
        self.assertIn('1 review note', review)
        self.assertIn('Leaving them changes nothing.', review)
        for gone in ('to review.', 'to apply or skip', 'proposal'):
            self.assertNotIn(gone, review)
        # A note is worth a look; nothing on the desk says the deck waits on it.
        summary = shots['summary']['text'].split('\n')
        self.assertIn('Slide 4: 1 review note.', summary)
        self.assertNotIn('Waiting for you', summary)
        self.assertEqual(shots['desk']['toolbar'][0],
                         {'name': 'Deliver', 'filled': True, 'quiet': False})
        self.assertEqual(self.posts(result), [])

    def test_a_deliver_that_cannot_be_pressed_says_why_beside_it(self):
        path = self.desk_deck()
        shown = copy.deepcopy(self.run_of(path))
        shown['desk'].update(deliverable=False, reviewing=True, working={
            'what': 'Fixing what the review found: drawing 2 sections again', 'done': 0,
            'total': 0})
        result = self.open_deck(path, shown, [{'snapshot': 'desk'}])
        lines = result['snapshots']['desk']['text'].split('\n')
        # The reason, a sentence of its own beside Deliver, as well as the line with Stop.
        self.assertIn('Fixing what the review found: drawing 2 sections again.', lines)
        self.assertIn('Fixing what the review found: drawing 2 sections again', lines)

    def test_no_word_a_person_should_not_read_in_finishing(self):
        path = self.research_deck()
        with mock.patch.object(self.brand, 'audit', return_value=BLOCKED):
            checked = self.post('desk-finish', {'path': path, 'tool': 'brand', 'again': True})
        result = self.open_deck(path, checked, [
            {'snapshot': 'aside'}, {'click': 'Finishing'}, {'snapshot': 'tools'},
            {'click': 'Brand check'}, {'snapshot': 'brand'}, {'click': 'All tools'},
            {'click': 'Review the deck'}, {'snapshot': 'review'}])
        for name, shot in result['snapshots'].items():
            with self.subTest(name):
                said = shot['text'] + shot['sheet']
                self.assertIsNone(FORBIDDEN_WORDS.search(said))
                self.assertNotIn(checked['desk']['expected'][:12], said)
                self.assertNotIn(checked['desk']['finishing']['brand']['job'][:12], said)


class OpenOnDeskPageTests(DeskPageCase):
    """Task 5.1: a saved deck, delivered the gated way, opens on the desk from its screen."""

    def delivered(self, state: str = 'delivered') -> str:
        """A deck started the gated way, approved stop by stop with the first look, and
        delivered, as the saved flow left it (tests/fixtures/saved/<state>/)."""
        return str(self.load_saved(state))

    def test_open_on_the_desk_says_what_the_deck_s_level_lets_change(self):
        path = self.delivered()
        view = self.post('saved-check', {'path': path})   # as its screen asks on opening
        said = {None: 'Open it on the desk to note a slide, or change its words or its speaker '
                      'notes.',
                'redesign': 'Open it on the desk to note a slide, or change its words or its '
                            'speaker notes.',
                'brand-only': 'Open it on the desk to note a slide or change its speaker '
                              'notes. Its words stay your own deck’s.',
                'polish': 'Open it on the desk to note a slide or change its speaker notes. '
                          'Its words stay your own deck’s.',
                'selected': 'Open it on the desk to change your deck’s words on a copy, or '
                            'note a slide.'}
        for level, line in said.items():
            with self.subTest(level):
                shown = copy.deepcopy(view)
                shown['level'] = level
                text = self.open_deck(path, shown, [{'snapshot': 'delivered'}])[
                    'snapshots']['delivered']['text']
                self.assertIn(line + ' It stays delivered until you change it; a change '
                              'makes the next revision.', text)
                self.assertNotIn('to change a slide, its words or its speaker notes', text)

    def test_an_opened_powerpoint_delivery_still_goes_to_google_slides(self):
        path = self.delivered('delivered-pptx')
        opened = self.post('desk-open', {'path': path})
        self.assertTrue(opened['deliver']['to_google'])
        result = self.open_deck(path, opened, [
            {'snapshot': 'desk'}, {'click': 'Send to Google Slides'}, {'snapshot': 'asked'},
            {'click': 'Cancel'}, {'snapshot': 'cancelled'}, {'click': 'Send to Google Slides'},
            {'click': 'Send to Google Slides'}],
            **{'POST /api/deliver': [ok(opened)]})
        self.assertIn('Send to Google Slides', result['snapshots']['desk']['buttons'])
        # Nothing goes to Google on the first press: a sheet says what goes, as which revision
        # (#257).
        asked = result['snapshots']['asked']
        self.assertIn('Revision 1, delivered as a PowerPoint file, goes to Google Slides as '
                      'revision 2.', asked['sheet'])
        self.assertEqual(result['snapshots']['cancelled']['posts'], 0)
        self.assertEqual(self.posts(result), [('/api/deliver', {'path': path})])

    def test_a_delivered_deck_offers_open_on_the_desk(self):
        path = self.delivered()
        view = self.post('saved-check', {'path': path})   # as its screen asks on opening
        self.assertIsNone(view['desk'])
        opened = self.post('desk-open', {'path': path})
        result = self.open_deck(path, view, [
            {'snapshot': 'delivered'}, {'click': 'Open on the desk'}, {'snapshot': 'desk'}],
            # Its screen checks it as it opens, and looks at the run again after that.
            **{'POST /api/desk-open': [ok(opened)],
               'GET /api/run': [ok(view), ok(view), ok(view), ok(opened)]})
        delivered, desk = result['snapshots']['delivered'], result['snapshots']['desk']
        self.assertIn('Open on the desk', delivered['buttons'])
        # The one filled action of a finished saved deck (fix round, ruling 3).
        self.assertEqual(delivered['filled'], ['Open on the desk'])
        self.assertIn('Delivered', delivered['text'])
        self.assertEqual(self.posts(result), [('/api/saved-check', {'path': path}),
                                              ('/api/desk-open', {'path': path})])
        # The screen is the desk now: the navigator and the slide chosen, still delivered.
        self.assertIn('Previous slide', desk['buttons'])
        self.assertIn('Delivered as revision 1 to Google Slides.', desk['text'])
        self.assertNotIn('Open on the desk', desk['buttons'])
        # A deck on the desk already is not offered it again.
        shot = self.open_deck(path, opened, [{'snapshot': 'again'}])['snapshots']['again']
        self.assertNotIn('Open on the desk', shot['buttons'])


APPROVE_TEXT = 'Approve text & design deck'


class SlideTextStopTests(DeskPageCase):
    """#256: the slide text waits for approval, and nothing typed there is dropped; every
    stop says where the deck is in the words of the button that answers it."""

    def setUp(self):
        super().setUp()
        self.engine.content_first = True

    def text_deck(self, **changes) -> tuple[str, dict]:
        path = self.started(flow='desk', **{'look': 'default', **changes})
        view = self.run_of(path)
        self.assertEqual(view['gate']['name'], 'gate:outline')
        self.assertTrue(view['gate']['content_first'])
        return path, view

    def test_approve_with_a_typed_change_asks_before_it_drops_it(self):
        path, view = self.text_deck()
        typed = 'Make slide 4 title shorter.'
        steps = [{'click': 'Ask your assistant for slide-text changes'},
                 {'fill': 'Changes to slide text', 'value': typed},
                 {'click': APPROVE_TEXT}, {'snapshot': 'asked'}]
        dropped = self.open_deck(path, view, [*steps, {'click': 'Approve without them'}],
                                 **{'POST /api/decide': [ok(view)]})
        asked = dropped['snapshots']['asked']
        self.assertIn('You typed a change to the slide text. Send these changes first, or '
                      'approve without them?', asked['text'])
        self.assertEqual(asked['posts'], 0, 'nothing is decided before the person chooses')
        self.assertEqual(asked['focus'], 'Send these changes first')
        self.assertEqual(self.posts(dropped), [('/api/decide', {
            'path': path, 'gate': 'gate:outline', 'decision': 'approve', 'note': None,
            'expected': view['gate']['expected']})])
        sent = self.open_deck(path, view, [*steps, {'click': 'Send these changes first'}],
                              **{'POST /api/decide': [ok(view)]})
        self.assertEqual(self.posts(sent), [('/api/decide', {
            'path': path, 'gate': 'gate:outline', 'decision': 'changes', 'note': typed,
            'expected': view['gate']['expected']})])

    def test_approve_is_the_toolbars_filled_action(self):
        path, view = self.text_deck()
        shot = self.open_deck(path, view, [{'snapshot': 'text'}])['snapshots']['text']
        self.assertEqual(shot['toolbar'][0], {'name': APPROVE_TEXT, 'filled': True,
                                              'quiet': False})
        self.assertEqual(shot['filled'], [APPROVE_TEXT])
        self.assertLayout(shot)
        # Pressed with nothing typed, it approves at once.
        result = self.open_deck(path, view, [{'click': APPROVE_TEXT}],
                                **{'POST /api/decide': [ok(view)]})
        self.assertEqual(self.posts(result), [('/api/decide', {
            'path': path, 'gate': 'gate:outline', 'decision': 'approve', 'note': None,
            'expected': view['gate']['expected']})])

    def test_a_one_word_fix_is_approved_with_no_assistant_job(self):
        from runner.steps import outline as outlines
        path, view = self.text_deck()
        slides = view['gate']['slides']
        fixed = slides[3]['title'] + ' now'
        result = self.open_deck(path, view, [
            {'click': 'Next slide'}, {'click': 'Next slide'}, {'click': 'Next slide'},
            {'fill': 'Title of slide 4', 'value': fixed}, {'click': APPROVE_TEXT}],
            **{'POST /api/decide': [ok(view)]})
        ((address, sent),) = self.posts(result)
        edited = copy.deepcopy(slides)
        edited[3]['title'] = fixed
        self.assertEqual(sent, {'path': path, 'gate': 'gate:outline', 'decision': 'approve',
                                'note': None, 'expected': view['gate']['expected'],
                                'extra': {'edited': edited}})
        # The server takes it as it is sent: the title is saved, and the outline is not
        # drafted again by an assistant.
        drafted = len(self.workers.of('outline'))
        self.post('decide', sent)
        saved = json.loads((Path(path) / outlines.OUTLINE).read_text(encoding='utf-8'))
        self.assertEqual(saved['slides'][3]['title'], fixed)
        self.assertEqual(len(self.workers.of('outline')), drafted)
        self.assertNotEqual(self.run_of(path)['gate'] and self.run_of(path)['gate']['name'],
                            'gate:outline')

    def test_the_research_found_is_reached_from_the_slide_text(self):
        path, view = self.text_deck(research=True)
        self.assertTrue(view['desk']['research_items'])
        shot = self.open_deck(path, view, [{'snapshot': 'text'}])['snapshots']['text']
        lines = shot['text'].split('\n')
        self.assertIn('What the research found', shot['buttons'])
        self.assertLess(lines.index('What the research found'), lines.index('Review slide text'))

    def test_every_stop_says_where_it_is_as_its_screen_does(self):
        path, view = self.text_deck(look='pick')
        said = {}

        def stop(name, run):
            brief = next(one for one in self.get('decks')['needs'] if one['path'] == path)
            shot = self.open_deck(path, run, [{'snapshot': name}])['snapshots'][name]
            said[name] = (run['sentence'], brief['sentence'],
                          next(line for line in shot['text'].split('\n')
                               if line.startswith('From an idea · ')))

        stop('text', view)
        self.decided(path, 'gate:outline', expected=view['gate']['expected'])
        looked = self.run_of(path)
        stop('look', looked)
        self.post('desk-look', {'path': path, 'look': looked['gate']['offered']['default']})
        rested = self.run_of(path)
        stop('desk', rested)
        self.assertEqual(said, {
            'text': ('Waiting for you to approve the slide text.',) * 2
            + ('From an idea · Slide text',),
            'look': ('Waiting for you to pick the look.',) * 2 + ('From an idea · Look',),
            'desk': ('Ready to deliver.',) * 2 + ('From an idea · On the desk',)})
        delivered = self.post('desk-deliver', {'path': path,
                                               'expected': rested['desk']['expected'],
                                               'blockers_seen': rested['desk']['blockers_seen']})
        shot = self.open_deck(path, delivered, [{'snapshot': 'done'}])['snapshots']['done']
        self.assertIn('From an idea · Delivered', shot['text'])
        brief = next(one for one in self.get('decks')['finished'] if one['path'] == path)
        # The link is a button of its own, never text in the sentence.
        self.assertEqual(brief['sentence'], 'Delivered as revision 1 to Google Slides.')
        self.assertNotIn('http', delivered['sentence'])

    def test_slide_text_editor_does_not_cover_itself_with_its_own_reminder(self):
        path, view = self.text_deck()
        listed = self.get('decks')
        first = copy.deepcopy(listed)
        first['needs'] = []
        result = self.open_deck(path, view, [{'poll': True}, {'snapshot': 'editing'}],
                                **{'GET /api/decks': [ok(first), ok(listed)]})
        editing = result['snapshots']['editing']
        self.assertIn('Review slide text', editing['text'])
        self.assertEqual(editing['toasts'], [])

    def test_a_deck_has_one_waiting_toast_and_none_once_it_is_decided(self):
        path, view = self.text_deck()
        listed = self.get('decks')
        later = copy.deepcopy(listed)
        later['needs'][0]['sentence'] = 'Waiting for you to pick the look.'
        decided = copy.deepcopy(listed)
        decided['working'], decided['needs'] = decided['needs'], []
        decided['working'][0].update(state='working', sentence='Drawing the deck.', needs=False)
        first = copy.deepcopy(listed)
        first['needs'] = []
        result = self.run_page(self.answers(**{'GET /api/decks': [
            ok(first), ok(listed), ok(later), ok(decided)]}), [
            {'snapshot': 'home'}, {'poll': True}, {'snapshot': 'waits'}, {'poll': True},
            {'snapshot': 'later'}, {'poll': True}, {'snapshot': 'decided'}])
        shots = result['snapshots']
        title = listed['needs'][0]['title']
        self.assertEqual(shots['waits']['toasts'],
                         [title + ': Waiting for you to approve the slide text.'])
        # The newer waiting line takes the place of the earlier one; once nothing waits, the
        # deck's toast goes.
        self.assertEqual(shots['later']['toasts'], [title + ': Waiting for you to pick the look.'])
        self.assertEqual(shots['decided']['toasts'], [])

    def test_the_badge_and_the_greeting_count_the_same(self):
        setup = self.get('setup')
        upkeep = {**(setup.get('upkeep') or {}), 'versions': {'key': 'newer', 'dismissed': False,
                                                            'rows': []}}
        answers = self.answers(**{'GET /api/setup': [ok({**setup, 'upkeep': upkeep})]})
        home = self.run_page(answers, [{'snapshot': 'home'}])['snapshots']['home']
        self.assertIn('Nothing needs you right now.', home['text'])
        self.assertEqual(home['badge'], '')
        self.assertFalse(home['title'].startswith('('))
        self.text_deck()
        answers = self.answers(**{'GET /api/setup': [ok({**setup, 'upkeep': upkeep})]})
        home = self.run_page(answers, [{'snapshot': 'home'}])['snapshots']['home']
        self.assertIn('One thing needs you.', home['text'])
        self.assertEqual(home['badge'], '1 thing needs you')
        self.assertTrue(home['title'].startswith('(1) '))


# Runs deck-desk.js's own rebased() and outlineChanges() on outlines given as JSON: each case
# is [from, work, now], each a list of [id, title]. Prints [[ids and titles], unsaved] each.
REBASE = r'''
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
const grab = (name) => { const at = src.indexOf('  function ' + name + '(');
  return src.slice(at, src.indexOf('\n  }\n', at) + 4); };
const changes = grab('outlineChanges').replace(
  /function outlineChanges\(run\) \{[\s\S]*?const edit = outlineEdit\(outline\);/,
  'function outlineChanges(run, edit) { const outline = run.desk.outline;');
const kit = new Function('h', grab('copied') + grab('rebased') + changes
  + '; return { rebased, outlineChanges };')({ list: (v) => (Array.isArray(v) ? v : []) });
const slides = (rows) => rows.map(([id, title]) => ({ id, title }));
const cases = JSON.parse(process.argv[2]);
console.log(JSON.stringify(cases.map(([from, work, now]) => {
  const made = kit.rebased({ from: slides(from), work: slides(work) }, slides(now));
  return [made.map((one) => one.id + ':' + one.title),
    kit.outlineChanges({ desk: { outline: { slides: slides(now) } } }, { work: made })];
})));
'''


@unittest.skipUnless(NODE, 'Node is needed to run the page scripts without a browser')
class OutlineRebaseTests(unittest.TestCase):
    """#257: edits on the Outline tab carried onto an outline read again keep the outline's
    own order, unless the person reordered; and only then is the order theirs to save."""

    def rebased(self, *cases):
        page = Path(__file__).parents[1] / 'skills/presentation-studio/scripts/desk/deck-desk.js'
        done = subprocess.run([NODE, '-e', REBASE, str(page), json.dumps(cases)],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_the_outline_keeps_its_own_order_unless_the_person_reordered(self):
        abc = [['a', 'A'], ['b', 'B'], ['c', 'C']]
        retitled = [['a', 'A'], ['b', 'New'], ['c', 'C']]
        title = 'the title of slide {}, now “New”'
        found = self.rebased(
            # Reordered underneath: its order stands, with the person's title.
            [abc, retitled, [['c', 'C'], ['a', 'A'], ['b', 'B']]],
            # A slide inserted underneath stays where it was put.
            [abc, retitled, [['a', 'A'], ['n', 'N'], ['b', 'B'], ['c', 'C']]],
            # A slide deleted underneath stays deleted.
            [abc, retitled, [['a', 'A'], ['b', 'B']]],
            # The person moved c first; a slide inserted underneath keeps its neighbours.
            [abc, [['c', 'C'], ['a', 'A'], ['b', 'B']],
             [['a', 'A'], ['n', 'N'], ['b', 'B'], ['c', 'C']]],
            # The person removed b; underneath, c was moved first. b stays removed.
            [abc, [['a', 'A'], ['c', 'C']], [['c', 'C'], ['a', 'A'], ['b', 'B']]])
        self.assertEqual(found, [
            [['c:C', 'a:A', 'b:New'], [title.format(3)]],
            [['a:A', 'n:N', 'b:New', 'c:C'], [title.format(3)]],
            [['a:A', 'b:New'], [title.format(2)]],
            [['c:C', 'n:N', 'a:A', 'b:B'], ['the order of the slides']],
            [['c:C', 'a:A'], ['slide 3 removed']]])


def summary_lines(shot: dict) -> list:
    """The lines of the desk's summary, from its heading to what Deliver will use."""
    lines = shot['deskSummary'].split('\n')
    return lines[:lines.index('What Deliver will use')]


class DeskFollowThroughTests(DeskPageCase):
    """#257: focus after the desk's actions, Finishing on a phone, unsaved Outline edits,
    every delivery's receipt and the Document Library's word on it."""

    def test_finishing_on_a_phone_is_a_sheet_with_its_heading_focused(self):
        path = self.desk_deck()
        view = self.run_of(path)
        tabs = [{'key': 'Tab'}, {'snapshot': 'tab-1'}, *[{'key': 'Tab'}] * 4,
                {'snapshot': 'tab-5'}, {'key': 'Tab'}, {'snapshot': 'tab-6'}]
        result = self.run_page(self.answers(**{'GET /api/run': [ok(view)]}), [
            {'click': 'More'}, {'click': 'Finishing'}, {'snapshot': 'open'}, *tabs, {'click': 'Brand check'},
            {'snapshot': 'tool'}, {'key': 'Escape'}, {'snapshot': 'closed'}],
            state={'screen': 'deck', 'path': path}, narrow=True)
        shots = result['snapshots']
        self.assertEqual(shots['open']['focus'], 'desk-finish-title')
        self.assertEqual(shots['open']['desks'][0]['children'][-1],
                         ['desk-finish', 'desk-finish-sheet'])
        self.assertEqual(shots['open']['dialogs'], [['true', 'desk-finish-title']])
        # It is modal: Tab goes round its own controls, its Close and its four tools, and
        # never reaches the desk behind it.
        self.assertEqual(shots['tab-1']['focusKey'], 'desk-finish-close')
        self.assertEqual(shots['tab-5']['focusKey'], 'desk-finish Rehearse')
        self.assertEqual(shots['tab-6']['focusKey'], 'desk-finish-close')
        self.assertEqual(shots['tool']['focus'], 'desk-finish-title')
        # Escape puts it away, and the focus goes back to Finishing in the toolbar.
        self.assertEqual(shots['closed']['desks'][0]['children'], [['desk-column'],
                                                                   ['desk-aside']])
        self.assertEqual(shots['closed']['focusKey'], 'desk-more')

    def test_finishing_beside_the_slides_keeps_the_asides_width(self):
        css = (Path(__file__).parents[1] / 'skills/presentation-studio/scripts/desk/deck.css'
               ).read_text(encoding='utf-8')
        kit_css = (Path(__file__).parents[3] / 'ui-kit/style.css').read_text(encoding='utf-8')
        wide = css[css.index('@media (min-width: 1100px) {\n  .desk-layout.desk-finishing'):]
        self.assertIn('grid-template-columns: minmax(0, 1fr) 18rem;', wide.split('}')[0])
        self.assertIn('.desk-finish.desk-finish-sheet', kit_css)

    def test_opening_brand_check_keeps_its_warnings_worth_a_look(self):
        path = self.desk_deck()
        view = self.run_of(path)
        # What opening Brand check asks: the last render's check, as proposals.
        opened = self.post('desk-finish', {'path': path, 'tool': 'brand', 'again': True})
        self.assertTrue(opened['desk']['brand_current'])
        items = opened['desk']['finishing']['brand']['items']
        self.assertIn((2, 'warning'), [(item['number'], item['kind']) for item in items])
        self.assertNotIn('blocker', [item['kind'] for item in items])
        before = self.open_deck(path, view, [{'snapshot': 'before'}])['snapshots']['before']
        result = self.open_deck(path, opened, [
            {'click': 'Finishing'}, {'click': 'Brand check'}, {'snapshot': 'after'}])
        after = result['snapshots']['after']
        lines = summary_lines(before)
        self.assertIn('Worth a look', lines)
        self.assertIn('Slide 2: 1 brand warning.', lines)
        # The proposal is there to apply or skip, and still only worth a look.
        self.assertIn('Apply the brand check’s fix to slide 2', after['buttons'])
        self.assertEqual(summary_lines(after), lines)
        self.assertNotIn('Waits for you', after['text'])

    def test_an_unsaved_outline_edit_is_named_and_holds_deliver(self):
        path = self.desk_deck()
        view = self.run_of(path)
        priced = {'says': 'Saving redraws section 2.'}
        result = self.open_deck(path, view, [
            {'click': 'Outline'}, {'snapshot': 'outline'},
            {'fill': 'Title of slide 4', 'value': 'Batches of two'}, {'click': 'Cover'},
            {'snapshot': 'slides'}, to(4), {'snapshot': 'slide'}, {'click': 'Deliver'},
            {'snapshot': 'sheet'}, {'click': 'Discard them'}, {'snapshot': 'discarded'}],
            **{'POST /api/desk-outline-price': [ok(priced)]})
        shots = result['snapshots']
        outline = shots['outline']
        # The Outline tab says what it is for, and names its moves on each row.
        self.assertEqual(outline['ledes'], ['Change the slides’ titles, their order and which '
                                            'slides the deck has. Nothing changes until you '
                                            'save; saving redraws only the sections whose '
                                            'slides change.'])
        self.assertIn('Move down: “' + cards_of(view['desk'])[0]['words']['title'] + '”',
                      outline['buttons'])
        said = 'the title of slide 4, now “Batches of two”'
        self.assertIn('Outline tab: not saved yet: ' + said + '.', summary_lines(shots['slides']))
        self.assertIn('On the Outline tab its title is “Batches of two”, not saved yet.',
                      shots['slide']['text'])
        sheet = shots['sheet']
        self.assertIn('Your changes on the Outline tab are not saved: ' + said + '.',
                      sheet['sheet'])
        self.assertIn('Deliver', sheet['off'])
        self.assertNotIn('Outline tab: not saved yet', shots['discarded']['text'])
        self.assertNotIn('Deliver', shots['discarded']['off'])
        self.assertNotIn('/api/desk-deliver', [address for address, _ in self.posts(result)])
        # Save them goes to the Outline tab, its price worked out, to save there.
        saved = self.open_deck(path, view, [
            {'click': 'Outline'}, {'fill': 'Title of slide 4', 'value': 'Batches of two'},
            {'click': 'Cover'}, {'click': 'Deliver'}, {'click': 'Save them on the Outline tab'},
            {'snapshot': 'back'}], **{'POST /api/desk-outline-price': [ok(priced)]})
        back = saved['snapshots']['back']
        self.assertEqual(back['sheet'], '')
        self.assertEqual(back['focusKey'], 'desk-outline-save')
        self.assertIn('Saving redraws section 2.', back['text'])

    def test_an_outline_edit_outlasts_words_saved_on_the_slides_tab(self):
        path = self.desk_deck()
        view = self.run_of(path)
        resaved = copy.deepcopy(view)
        resaved['desk']['outline']['expected'] = 'f' * 64
        resaved['desk']['outline']['slides'][0]['subtitle'] = 'Saved from the Slides tab'
        result = self.open_deck(path, view, [
            {'click': 'Outline'}, {'fill': 'Title of slide 4', 'value': 'Batches of two'},
            {'poll': True}, {'snapshot': 'outline'}],
            **{'GET /api/run': [ok(view), ok(resaved)],
               'POST /api/desk-outline-price': [ok({'says': 'Saving redraws section 2.'})]})
        shot = result['snapshots']['outline']
        self.assertEqual(shot['fields']['Title of slide 4'], 'Batches of two')
        self.assertIn('Saved from the Slides tab', shot['text'])

    def test_deliver_puts_the_focus_on_the_delivered_card(self):
        path = self.desk_deck()
        view = self.run_of(path)
        delivered = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected'],
                                               'blockers_seen': view['desk']['blockers_seen']})
        result = self.open_deck(path, view, [
            {'click': 'Deliver'}, {'click': 'Deliver'}, {'snapshot': 'done'}],
            **{'POST /api/desk-deliver': [ok(delivered)],
               'GET /api/run': [ok(view), ok(view), ok(delivered)]})
        self.assertEqual(result['snapshots']['done']['focus'], 'desk-delivered-title')

    def test_a_powerpoint_and_a_google_delivery_both_keep_their_receipts(self):
        path = self.desk_deck(output='pptx')
        view = self.run_of(path)
        first = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected'],
                                           'blockers_seen': view['desk']['blockers_seen']})
        self.assertEqual(first['desk']['delivered']['output'], 'pptx')
        both = self.post('deliver', {'path': path})
        receipts = both['desk']['receipts']
        self.assertEqual([(one['revision'], one['format']) for one in receipts],
                         [(1, 'pptx'), (2, 'google')])
        self.assertTrue(receipts[0]['download'])
        shot = self.open_deck(path, both, [{'snapshot': 'delivered'}])['snapshots']['delivered']
        self.assertIn('Download revision 1', shot['buttons'])
        self.assertIn('Open revision 2 in Google Slides, in a new tab',
                      [link['name'] for link in shot['links']])
        self.assertEqual(shot['toolbar'][0]['name'], 'Download revision 2')
        lines = shot['text'].split('\n')
        self.assertLess(lines.index('Delivered as revision 2 to Google Slides.'),
                        lines.index('Document Library'))
        # Revision 1's file opens: the PowerPoint file that revision delivered.
        status, kind, data, headers = self.raw('GET', '/api/download?' + urlencode(
            {'path': path, 'revision': '1'}))
        self.assertEqual(status, 200)
        self.assertEqual(data, (Path(path) / 'deck.pptx').read_bytes())
        self.assertIn('revision-1.pptx', headers['Content-Disposition'])
        status, _, _, _ = self.raw('GET', '/api/download?' + urlencode(
            {'path': path, 'revision': '2'}))
        self.assertNotEqual(status, 200, 'a Google delivery has no file here')
        # A revision that is not a plain whole number is refused as such, not a failure.
        for odd in ('²', '1.0', '-1', ' 1'):
            status, _, _, _ = self.raw('GET', '/api/download?' + urlencode(
                {'path': path, 'revision': odd}))
            self.assertEqual(status, 400, odd)
        # Lists show where it went in words; the link is a button of its own.
        brief = next(one for one in self.get('decks')['finished'] if one['path'] == path)
        self.assertEqual(brief['sentence'], 'Delivered as revision 2 to Google Slides.')

    def test_add_from_library_refuses_the_decks_own_delivery(self):
        path = self.desk_deck()
        view = self.run_of(path)
        delivered = self.post('desk-deliver', {'path': path, 'expected': view['desk']['expected'],
                                               'blockers_seen': view['desk']['blockers_seen']})
        own = delivered['desk']['own_library']
        self.assertEqual(own, delivered['desk']['library']['document'])
        refused = self.post('desk-library', {'path': path, 'picks': [{'id': own,
                                                                       'revision': 1}]},
                            expect=400)
        self.assertIn('a deck is not a source of itself', refused['error'])
        self.assertEqual(self.run_of(path)['desk']['sources'], [])


class MigrationPageTests(DeskPageCase):
    def test_selected_ready_requires_unchecked_historical_proof_acknowledgment(self):
        from test_desk_migration import ReadyTests
        path = str(ReadyTests.selected_migrated(self))
        view = self.run_of(path)
        context = self.get('desk-ready-context', path=path)
        response = 'I acknowledge missing historical proof and approve the current checked copy.'
        seen = {**context['requirements']['seen'], 'historical_proof_ack': True}
        approved = self.post('desk-ready', {'path': path, 'expected_basis': context['expected_basis'],
            'seen': seen, 'response': response})
        acknowledgment = 'I understand the missing historical byte proof and approve the current checked copy.'
        result = self.open_deck(path, view, [{'click': 'Mark ready'}, {'snapshot': 'unchecked'},
            {'fill': 'Your approval', 'value': response}, {'snapshot': 'typed'},
            {'click': 'Mark ready'}, {'snapshot': 'refused'}, {'tick': acknowledgment},
            {'snapshot': 'acknowledged'}, {'click': 'Mark ready'}, {'snapshot': 'ready'}], **{
                'GET /api/desk-ready-context': [ok(context)], 'POST /api/desk-ready': [ok(approved)],
                'GET /api/run': [ok(view), ok(view), ok(approved)]})
        for name in ('unchecked', 'typed', 'refused'):
            self.assertIn('Mark ready', result['snapshots'][name]['off'])
            self.assertEqual(result['snapshots'][name]['posts'], 0)
        self.assertNotIn('Mark ready', result['snapshots']['acknowledged']['off'])
        self.assertEqual(self.posts(result), [('/api/desk-ready', {'path': path,
            'expected_basis': context['expected_basis'], 'seen': seen, 'response': response})])

    def saved(self):
        root = self.load_saved('build')
        return str(root), self.post('saved-check', {'path': str(root)})

    def test_preview_cancel_preserves_saved_screen_and_has_no_apply(self):
        path, view = self.saved()
        preview = self.get('desk-migration-preview', path=path)
        result = self.open_deck(path, view, [
            {'click': 'Open on the desk'}, {'snapshot': 'preview'}, {'click': 'Cancel'},
            {'snapshot': 'saved'}], **{'GET /api/desk-migration-preview': [ok(preview)]})
        shot = result['snapshots']['preview']
        self.assertIn('existing slide parts', shot['sheet'])
        self.assertIn('Apply', shot['filled'])
        self.assertEqual(shot['sheetCards'], 1)
        self.assertNotIn(preview['expected'], shot['sheet'])
        # Only the check its screen makes as it opens (fix round 2): nothing else is sent.
        self.assertEqual(self.posts(result), [('/api/saved-check', {'path': path})])

    def test_apply_then_explicit_ready_without_delivery(self):
        path, view = self.saved()
        preview = self.get('desk-migration-preview', path=path)
        opened = self.post('desk-migrate', {'path': path, 'expected': preview['expected']})
        context = self.get('desk-ready-context', path=path)
        response = 'I reviewed these slides and approve them as ready.'
        approved = self.post('desk-ready', {'path': path, 'expected_basis': context['expected_basis'],
            'seen': context['requirements']['seen'], 'response': response})
        self.assertEqual(approved['state'], 'ready')
        self.assertIsNone(approved['deliver'])
        result = self.open_deck(path, view, [
            {'click': 'Open on the desk'}, {'click': 'Apply'}, {'snapshot': 'desk'},
            {'click': 'Mark ready'}, {'snapshot': 'approval'},
            {'fill': 'Your approval', 'value': response}, {'click': 'Mark ready'},
            {'snapshot': 'ready'}], **{
                'GET /api/desk-migration-preview': [ok(preview)],
                'POST /api/desk-migrate': [ok(opened)],
                'GET /api/desk-ready-context': [ok(context)],
                'POST /api/desk-ready': [ok(approved)],
                # Its screen checks it as it opens, and looks at the run again after that.
                'GET /api/run': [ok(view), ok(view), ok(view), ok(opened), ok(approved)]})
        self.assertNotIn('Deliver', result['snapshots']['desk']['buttons'])
        self.assertEqual(result['snapshots']['approval']['sheetCards'], 1)
        self.assertIn('nothing has been delivered', result['snapshots']['ready']['text'])
        self.assertEqual([address for address, _ in self.posts(result)],
                         ['/api/saved-check', '/api/desk-migrate', '/api/desk-ready'])


if __name__ == '__main__':
    unittest.main()
