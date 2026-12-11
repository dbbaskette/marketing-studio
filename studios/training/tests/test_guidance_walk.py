"""The stage references, walked as written (GitHub issues #547 and #554). The reader of SKILL.md
and the references is an assistant doing desk work in a conversation. Each step a stage
reference teaches is run here, in its order, against a disposable conversation-owned desk
training (workers faked, nothing real started), and what happens is what the reference says
happens, to the end: handed to the runner, the training gets its index and reaches ready.

Then every reference is scanned: no helper command that refuses desk work is named, however
it is named, and nothing it tells the person to mark Ready is a material `ready` refuses."""
import contextlib
import io
import json
import re
from pathlib import Path

import helpers  # noqa: F401
import training
import workspace
from runner_support import BLUEPRINT, BRIEF, CHOSEN, DOCUMENT, OUTLINE, SCENARIO, YOODLI, drawn
from runner import desk_chat
import test_desk_chat
from test_runner_deck import DeckCase
from workspace import WorkspaceError

SKILL = Path(training.__file__).resolve().parents[1]
GUIDANCE = [SKILL / 'SKILL.md', *sorted((SKILL / 'references').rglob('*.md'))]
# Every way the guidance names a helper command: `training.py save`, training.py save,
# `<helper> save`, and the helper's `save`, `checkpoint` and `export`.
NAMED = (re.compile(r'training\.py`?\s+`?([a-z][a-z-]*)'),
         re.compile(r'<helper>`?\s+`?([a-z][a-z-]*)'))
LISTED = re.compile(r"helper's\s+((?:`[a-z][a-z-]*`(?:,\s*|\s+and\s+|\s+or\s+)?)+)")
# What a reference tells the person to mark Ready, and what it says is not marked so.
MARKED = re.compile(r'\bReady only when\b|\bmarks? (?:it|them|each) (?:so|ready|Ready)\b')
NOT_MARKED = re.compile(r'not\s+marked\s+Ready')
TARGET = re.compile(r'--target ([a-z][a-z:<>-]*)|context for `([a-z][a-z:-]*)`|'
                    r'target `([a-z][a-z:-]*)`')


def named_commands() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in GUIDANCE:
        text = path.read_text(encoding='utf-8')
        names = [match.group(1) for pattern in NAMED for match in pattern.finditer(text)]
        for match in LISTED.finditer(text):
            names += re.findall(r'`([a-z][a-z-]*)`', match.group(1))
        for name in names:
            found.setdefault(name, set()).add(path.name)
    return found


def marking(path: Path) -> list[tuple[str, bool]]:
    """Each (target, whether it is to be marked Ready) a reference says, the target being the
    last one it named before the sentence."""
    text, said, last = path.read_text(encoding='utf-8'), [], None
    events = [(match.start(), 'target', next(group for group in match.groups() if group))
              for match in TARGET.finditer(text)]
    events += [(match.start(), 'marked', True) for match in MARKED.finditer(text)]
    events += [(match.start(), 'marked', False) for match in NOT_MARKED.finditer(text)]
    for _, kind, value in sorted(events, key=lambda event: event[0]):
        if kind == 'target':
            last = value.replace('<id>', 'main')
        elif last:
            said.append((last, value))
    return said


class GuidanceWalkTests(DeckCase):
    create = test_desk_chat.ConversationTests.create
    submit = test_desk_chat.ConversationTests.submit
    supply_research = test_desk_chat.ConversationTests.supply_research

    def ready_context(self, root, target):
        return desk_chat.context(self.engine, root, 'ready/' + target)

    def ready(self, root, target):
        context = self.ready_context(root, target)
        return desk_chat.ready(self.engine, root, {
            'target': target, 'expected_basis': context['expected_basis'],
            'seen': context['requirements']['seen'],
            'response': 'The person read it and said it is ready.'})

    def status(self, root):
        return workspace.person_statuses(root, workspace.load(root))

    def helper(self, root, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = training.main(['--dir', str(root), *argv])
        return code, json.loads(out.getvalue())

    def walked(self, walk):
        """The stage references' steps, in order, each checked as the reference says it."""
        root = self.create(materials=['document', 'brief', 'scenario'], deck_target='pptx',
                           brand=CHOSEN, scope=list(desk_chat.KINDS))
        # research-plan, research-handoff: submitting accepts each on the desk; neither is
        # marked Ready, and a handoff keeps both.
        self.supply_research(root)
        status = self.status(root)
        walk.append(('research-plan, research', 'submit each',
                     (status['research-plan'], status['research'])))
        self.assertEqual((status['research-plan'], status['research']), ('approved', 'approved'))
        for target in ('research-plan', 'research'):
            with self.assertRaises(WorkspaceError) as refused:
                self.ready(root, target)
            walk.append((target, 'mark ready', 'refused: ' + str(refused.exception)))
        # blueprint, document, brief, scenario: a draft until the person marks it ready.
        for target, kind, text in (('blueprint', 'outline', BLUEPRINT),
                                   ('document', 'text', DOCUMENT), ('brief', 'text', BRIEF),
                                   ('scenario:main', 'text', SCENARIO)):
            self.submit(root, target, kind, {'text': text})
            submitted = self.status(root)[target]
            self.ready(root, target)
            walk.append((target, 'submit, then the person marks it ready',
                         (submitted, self.status(root)[target])))
            self.assertEqual((submitted, self.status(root)[target]), ('draft', 'approved'))
        code, checked = self.helper(root, 'check')
        walk.append(('check', '`training.py check`', (code, checked['checks_passed'])))
        self.assertEqual((code, checked['checks_passed']), (0, True))
        # deck: outline, the person's look answer, the drawing, then Ready.
        self.submit(root, 'deck-outline', 'outline', {'outline': OUTLINE})
        self.brand.offers_looks = True
        context = desk_chat.context(self.engine, root, 'look')
        desk_chat.answer(self.engine, root, {
            'target': 'look', 'expected_basis': context['expected_basis'],
            'answer': {'questionId': context['requirements']['questionId'],
                       'choice': 'default', 'response': 'Use the displayed default.'}})
        context = desk_chat.context(self.engine, root, 'deck')
        sections = {ident: drawn(spec['artifacts']['section'])
                    for ident, spec in context['requirements']['sections'].items()}
        desk_chat.submit(self.engine, root, {'kind': 'drawing', 'target': 'deck',
                         'expected_basis': context['expected_basis'],
                         'payload': {'sections': sections}})
        submitted = self.status(root)['deck']
        self.ready(root, 'deck')
        walk.append(('deck', 'outline, look answer, drawing, then Ready',
                     (submitted, self.status(root)['deck'])))
        self.assertEqual((submitted, self.status(root)['deck']), ('draft', 'approved'))
        # yoodli: turned on with scope, then a draft until marked ready.
        context = desk_chat.context(self.engine, root, 'scope')
        desk_chat.set_scope(self.engine, root, context['expected_basis'], context['scope'],
                            yoodli=True)
        self.assertIn('yoodli', workspace.load(root)['settings']['stages'])
        self.submit(root, 'yoodli:main', 'text', {'text': YOODLI})
        submitted = self.status(root)['yoodli:main']
        self.ready(root, 'yoodli:main')
        walk.append(('yoodli', 'scope yoodli on, submit, then Ready',
                     (submitted, self.status(root)['yoodli:main'])))
        self.assertEqual((submitted, self.status(root)['yoodli:main']), ('draft', 'approved'))
        # package, before the handoff: not ready, for the deck's coverage and the copies, and
        # no index.
        code, checked = self.helper(root, 'check', '--complete', '--all')
        walk.append(('package', '`training.py check --complete --all`, before the handoff',
                     (code, checked['ready'], checked['blocking'])))
        self.assertEqual((code, checked['ready']), (1, False))
        self.assertTrue(any('coverage' in reason for reason in checked['blocking']))
        self.assertTrue(any('export' in reason for reason in checked['blocking']))
        self.assertFalse((root / 'README.md').exists())
        # package: `studio desk handoff` finishes it. The runner keeps the research submitted
        # in the conversation and, while it stays current, researches nothing; it reviews the
        # deck drawn here for coverage, makes the brief's copy and writes the index.
        context = desk_chat.context(self.engine, root, 'handoff')
        jobs = len(self.workers.jobs)
        desk_chat.handoff(self.engine, root, context['expected_basis'], context['scope'])
        record = self.record(root)
        ran = [kind for kind, _, _ in self.workers.jobs[jobs:]]
        walk.append(('package', '`studio desk handoff`', ran))
        self.assertEqual(record['execution'], 'runner')
        self.assertEqual(record['research_contract'], desk_chat.IMPORTED)
        self.assertEqual(ran, ['review'])
        self.assertIsNone(record.get('problem'))
        session = workspace.load(root)
        self.assertEqual(session['artifacts']['deck']['reviewed_coverage']['deck_sha256'],
                         session['artifacts']['deck']['sha256'])
        self.assertIn('brief', session['exports'])
        self.assertEqual(set(self.status(root).values()), {'approved'})
        code, checked = self.helper(root, 'check', '--complete', '--all')
        walk.append(('package', '`training.py check --complete --all`, after the handoff',
                     (code, checked['ready'], checked['blocking'])))
        self.assertEqual((code, checked['ready'], checked['blocking']), (0, True, []))
        self.assertTrue((root / 'README.md').is_file())
        self.assertEqual(workspace.load(root)['stage'], 'done')
        walk.append(('package', 'index', 'written'))
        return root

    def test_every_stage_reference_does_what_it_says_in_a_conversation(self):
        self.walked([])
        # The package and conversation references say what the walk found: handoff to the
        # runner finishes desk work in a conversation, keeping its research.
        package = (SKILL / 'references/stages/package.md').read_text(encoding='utf-8')
        self.assertIn('Desk work in a conversation is finished by handing it to the runner '
                      'with `studio desk handoff`', package)
        self.assertIn('does not research on its own while it stays current', package)
        self.assertIn('researched again with the installed Harness Research', package)
        self.assertNotIn('never researches again', package)
        self.assertNotIn('gets no index', package)
        self.assertNotIn('does not reach `ready` either', package)
        conversation = (SKILL / 'references/conversation.md').read_text(encoding='utf-8')
        self.assertIn('Handoff is how conversation work is finished', conversation)
        self.assertNotIn('Copies, Google delivery or incompatible scope refuse', conversation)

    def test_nothing_is_marked_ready_that_ready_refuses(self):
        """Every material a reference tells the person to mark Ready can be, and what it
        says is not marked Ready cannot be."""
        root = self.walked([])
        said = [(path.name, target, marked) for path in GUIDANCE
                for target, marked in marking(path)]
        self.assertTrue(any(marked for _, _, marked in said))
        self.assertTrue(any(not marked for _, _, marked in said))
        for name, target, marked in said:
            with self.subTest(reference=name, target=target, marked=marked):
                if marked:
                    self.ready_context(root, target)
                else:
                    with self.assertRaises(WorkspaceError):
                        self.ready_context(root, target)


class HandoffFinishesTests(DeckCase):
    """GitHub issue #554: `studio desk handoff` finishes desk work in a conversation. The
    copies and a Google Slides deck the runner draws are its own steps after the handoff,
    made in the pretend Drive and slides tool, never Google. A Google Slides deck drawn in
    the conversation is a local draft no runner step delivers, so the handoff refuses it."""
    create = test_desk_chat.ConversationTests.create
    submit = test_desk_chat.ConversationTests.submit
    supply_research = test_desk_chat.ConversationTests.supply_research
    ready = GuidanceWalkTests.ready
    ready_context = GuidanceWalkTests.ready_context
    status = GuidanceWalkTests.status
    helper = GuidanceWalkTests.helper

    def made_here(self, draw=True, **values):
        """A guide, a brief and a deck made in the conversation, the two materials marked
        Ready, and the deck drawn unless `draw` is false."""
        root = self.create(**{'materials': ['document', 'brief'], 'deck_target': 'pptx',
                              'brand': CHOSEN, 'scope': list(desk_chat.KINDS), **values})
        self.supply_research(root)
        for target, kind, text in (('blueprint', 'outline', BLUEPRINT),
                                   ('document', 'text', DOCUMENT), ('brief', 'text', BRIEF)):
            self.submit(root, target, kind, {'text': text})
            self.ready(root, target)
        self.submit(root, 'deck-outline', 'outline', {'outline': OUTLINE})
        self.brand.offers_looks = True
        context = desk_chat.context(self.engine, root, 'look')
        desk_chat.answer(self.engine, root, {
            'target': 'look', 'expected_basis': context['expected_basis'],
            'answer': {'questionId': context['requirements']['questionId'],
                       'choice': 'default', 'response': 'Use the displayed default.'}})
        if draw:
            context = desk_chat.context(self.engine, root, 'deck')
            sections = {ident: drawn(spec['artifacts']['section'])
                        for ident, spec in context['requirements']['sections'].items()}
            desk_chat.submit(self.engine, root, {'kind': 'drawing', 'target': 'deck',
                             'expected_basis': context['expected_basis'],
                             'payload': {'sections': sections}})
        return root

    def handed(self, root):
        context = desk_chat.context(self.engine, root, 'handoff')
        jobs = len(self.workers.jobs)
        desk_chat.handoff(self.engine, root, context['expected_basis'], context['scope'])
        return [kind for kind, _, _ in self.workers.jobs[jobs:]]

    def finished(self, root):
        code, checked = self.helper(root, 'check', '--complete', '--all')
        self.assertEqual((code, checked['ready'], checked['blocking']), (0, True, []))
        self.assertTrue((root / 'README.md').is_file())

    def test_the_runner_makes_the_requested_copies_after_the_handoff(self):
        root = self.made_here(copies=['google', 'word'])
        self.ready(root, 'deck')
        self.assertEqual(self.copies.drive.docs, {})
        self.assertEqual(self.handed(root), ['review'])
        session = workspace.load(root)
        self.assertEqual(set(session['exports']), {'document', 'brief'})
        self.assertEqual(len(self.copies.drive.docs), 2)
        self.assertEqual(set(self.status(root).values()), {'approved'})
        self.finished(root)

    def test_a_google_slides_deck_drawn_in_the_conversation_is_not_handed_on(self):
        root = self.made_here(deck_target='google')
        self.assertTrue(workspace.load(root)['pending_local_decks'])
        context = desk_chat.context(self.engine, root, 'handoff')
        before = desk_chat._files(root)
        with self.assertRaises(WorkspaceError) as refused:
            desk_chat.handoff(self.engine, root, context['expected_basis'], context['scope'])
        self.assertEqual(str(refused.exception), desk_chat.LOCAL_DRAFT)
        self.assertEqual(desk_chat._files(root), before)
        self.assertEqual(self.record(root)['execution'], 'conversation')
        self.assertEqual(self.slides.imported, [])

    def test_only_a_google_slides_deck_is_refused_as_a_local_draft(self):
        """The local-draft refusal is about a Google Slides deck: a PowerPoint training with a
        local-draft marker left in its record is not refused for it."""
        root = self.made_here()
        self.ready(root, 'deck')
        with workspace.locked(root):
            session = workspace.load(root)
            sha = session['artifacts']['deck']['sha256']
            session['pending_local_decks'] = {'deck': {
                'schema': 1, 'sha256': sha, 'delivered_sha256': sha,
                'delivered_approval': None, 'at': workspace.now()}}
            workspace.store(root, session)
        scope = desk_chat.context(self.engine, root, 'handoff')['scope']
        try:
            desk_chat._handoff_check(self.engine, root, self.record(root), scope)
        except WorkspaceError as refusal:
            self.assertNotEqual(str(refusal), desk_chat.LOCAL_DRAFT)
        with workspace.locked(root):
            session = workspace.load(root)
            session['settings']['deck_target'] = 'google'
            workspace.store(root, session)
        with self.assertRaises(WorkspaceError) as refused:
            desk_chat._handoff_check(self.engine, root, self.record(root), scope)
        self.assertEqual(str(refused.exception), desk_chat.LOCAL_DRAFT)

    def test_the_runner_draws_a_google_slides_deck_handed_on_before_it_is_drawn(self):
        root = self.made_here(deck_target='google', draw=False)
        self.assertEqual(self.handed(root), ['section', 'section', 'review'])
        self.assertEqual(len(self.slides.imported), 1)
        session = workspace.load(root)
        self.assertNotIn('deck', session.get('pending_local_decks') or {})
        link = root / workspace.artifact(root, session, 'deck')['file']
        self.assertEqual(link.name, 'deck-link.md')
        self.assertEqual(self.status(root)['deck'], 'draft')
        self.assertFalse((root / 'README.md').exists())
        # The person marks the deck Ready on the desk, and the runner writes the index.
        self.engine.mark_ready(root, 'deck', workspace.sha256_file(link))
        self.finished(root)

    def test_research_made_stale_after_the_handoff_is_researched_again_on_the_installed_tool(self):
        """The runner never researches on its own while the conversation's research stays
        current. A document added later makes it stale: the runner pins the installed
        Harness Research in place of the imported contract before it hands anything over,
        researches, and never checks the imported bundle as that version's."""
        from runner import documents as real_documents
        from studio_core import document_library
        root = self.made_here()
        self.ready(root, 'deck')
        self.assertEqual(self.handed(root), ['review'])
        self.assertEqual(self.record(root)['research_contract'], desk_chat.IMPORTED)
        imported = self.record(root)['research']['digest']
        self.engine.documents = real_documents
        library = document_library.opened(create=True)
        row = library.add_upload('capacity.md', b'# Capacity\n\nThe cluster holds 40 nodes.\n')
        calls = []
        run = self.research.run

        def seen(command, cwd=None):
            record = self.record(root)
            calls.append((tuple(str(part) for part in command[2:4]),
                          record['research_contract'], dict(record.get('research') or {})))
            return run(command, cwd)
        self.research.run = seen
        jobs = len(self.workers.jobs)
        self.engine.library_add(root, [{'id': row['id'], 'revision': 1}])
        self.assertEqual(self.workers.jobs[jobs:], [], 'Nothing is researched on its own')
        self.assertEqual(self.record(root)['research_contract'], desk_chat.IMPORTED)
        self.engine.update_research(root)
        self.to_end(root)
        self.assertIn('research-result', [kind for kind, _, _ in self.workers.jobs[jobs:]])
        record = self.record(root)
        self.assertIsNone(record.get('problem'))
        contract = record['research_contract']
        self.assertNotIn('imported', contract)
        self.assertTrue(contract.get('digest') and contract.get('version'))
        self.assertEqual(workspace.load(root)['research_contract'], contract)
        self.assertNotIn('imported', record['research'])
        self.assertNotEqual(record['research']['digest'], imported)
        verified = [call for call in calls if call[0] == ('synthesis', 'verify')]
        self.assertTrue(verified)
        for command, held, research in calls:
            with self.subTest(command=command):
                self.assertEqual(held, contract)
                self.assertNotIn('imported', research)
        self.assertEqual(workspace.statuses(root, workspace.load(root))['research'], 'approved')

    def test_a_conversation_deck_is_reviewed_by_the_runner_whatever_its_coverage_says(self):
        """The deck's entry already holds coverage for the file as it is: the runner still
        reviews the round drawn in the conversation, then keeps it as reviewed."""
        root = self.made_here()
        self.ready(root, 'deck')
        with workspace.locked(root):
            session = workspace.load(root)
            entry = session['artifacts']['deck']
            blueprint = workspace.artifact(root, session, 'blueprint')['file']
            entry['reviewed_coverage'] = {
                'deck_sha256': entry['sha256'], 'at': workspace.now(), 'objectives': {},
                'blueprint_sha256': workspace.sha256_file(root / blueprint)}
            workspace.store(root, session)
        self.assertEqual(self.handed(root), ['review'])
        kept = self.record(root)['deck']['']['saved']
        self.assertTrue(kept['reviewed_by_runner'])
        self.assertIsNone(self.record(root).get('problem'))
        self.finished(root)

    def test_a_review_interrupted_before_the_deck_is_kept_resumes_with_the_keep(self):
        """The runner stops after its review and before keeping the deck: started again, it
        keeps the reviewed round without reviewing it twice."""
        from unittest import mock
        from runner import engine as engines
        root = self.made_here()
        self.ready(root, 'deck')

        def stopped(self, *args, **kwargs):
            raise RuntimeError('The computer went to sleep.')
        with mock.patch.object(engines.Engine, '_keep', stopped):
            self.assertEqual(self.handed(root), ['review'])
        self.assertFalse((self.record(root)['deck']['']['saved'] or {}).get('reviewed_by_runner'))
        self.assertFalse((root / 'README.md').exists())
        jobs = len(self.workers.jobs)
        record = self.record(root)
        record['problem'] = None
        (root / '.training-studio/run.json').write_text(json.dumps(record), encoding='utf-8')
        again = self.make()
        again.wake(root)
        self.assertEqual(self.workers.jobs[jobs:], [], 'The review is not run twice')
        self.assertTrue(self.record(root)['deck']['']['saved']['reviewed_by_runner'])
        self.finished(root)

    def test_the_report_step_never_verifies_an_imported_bundle(self):
        """Reached with the imported contract, the report step pins the installed tool and
        sends the research back to be handed over: no helper command checks the bundle."""
        root = self.made_here()
        self.ready(root, 'deck')
        self.handed(root)
        calls = []
        run = self.research.run
        self.research.run = lambda command, cwd=None: (calls.append(command[2:4]),
                                                       run(command, cwd))[1]
        record = self.record(root)
        step = next(step for step in self.engine._survey(root, record).steps
                    if step.id == 'research-report')
        self.assertFalse(self.engine._report_kept(root, step))
        self.assertEqual(calls, [])
        record = self.record(root)
        self.assertNotIn('imported', record['research_contract'])
        self.assertNotIn('imported', record['research'])
        self.assertNotIn('plan', record['research'])

    def test_handoff_without_research_from_the_conversation_is_refused(self):
        root = self.create(materials=['document'], scope=list(desk_chat.KINDS))
        self.submit(root, 'blueprint', 'outline', {'text': BLUEPRINT})
        context = desk_chat.context(self.engine, root, 'handoff')
        before = desk_chat._files(root)
        with self.assertRaises(WorkspaceError) as refused:
            desk_chat.handoff(self.engine, root, context['expected_basis'], context['scope'])
        self.assertEqual(str(refused.exception), desk_chat.NO_RESEARCH)
        self.assertEqual(desk_chat._files(root), before)
        self.assertFalse(self.record(root).get('research_contract'))


class GuidanceScanTests(DeckCase):
    def test_no_helper_command_named_any_way_is_refused_for_desk_work(self):
        named = named_commands()
        known = set(training.parser()._subparsers._group_actions[0].choices)
        self.assertLessEqual({'save', 'checkpoint', 'export', 'check', 'status'}, set(named))
        for command, files in sorted(named.items()):
            with self.subTest(command=command, files=sorted(files)):
                self.assertIn(command, known)
                self.assertNotIn(command, (*training.ENDED_COMMANDS, 'init'))

    def test_the_scan_finds_the_helper_however_it_is_named(self):
        """The scan is not fooled by another spelling of the same instruction."""
        import tempfile
        global GUIDANCE
        kept = GUIDANCE
        with tempfile.TemporaryDirectory() as folder:
            for text in ('Run `training.py approve blueprint`.', 'Then training.py skip deck.',
                         'Use `<helper> pin harness-slides`.',
                         "Record it with the helper's `research-import`.",
                         "The helper's `save` and `approve` record it."):
                with self.subTest(text=text):
                    probe = Path(folder) / 'probe.md'
                    probe.write_text(text)
                    GUIDANCE = [probe]
                    try:
                        self.assertTrue(set(named_commands()) & set(training.ENDED_COMMANDS))
                    finally:
                        GUIDANCE = kept
