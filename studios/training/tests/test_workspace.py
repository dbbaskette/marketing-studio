"""Workspace behaviour. Tests named row_NN cover the state-transition matrix in the plan (A7)."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers
from helpers import CHAIN, TrainingCase
import workspace
from workspace import WorkspaceError


class PlainCase(TrainingCase):
    """A plain training with the optional Yoodli stage on, initialised."""

    def setUp(self):
        super().setUp()
        workspace.init(self.root, 'Topic', yoodli=True, copies=['word'])


class LevelCase(TrainingCase):
    """A training with levels 101 and 301, initialised."""

    def setUp(self):
        super().setUp()
        workspace.init(self.root, 'Topic', levels=['301', '101'], yoodli=True, copies=['word'])

    def through(self, last: str, *levels: str) -> None:
        """Approve the shared artifacts, then each level's chain up to `last`."""
        self.approved('intake', 'research-plan', 'research')
        chain = ('blueprint', 'document', 'brief')
        for level in levels:
            self.approved(*(f'{base}@{level}' for base in chain[:chain.index(last) + 1]))


class HashCacheTests(unittest.TestCase):
    """`sha256_file` keeps a hash only while the file is the same one, unchanged (GitHub issue
    #566). A hash decides what an approval is for, so a changed file never keeps an old one.
    Reads are counted; nothing here is timed."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / 'document.md'
        self.file.write_bytes(b'first words')
        workspace._hashes.clear()
        self.addCleanup(workspace._hashes.clear)
        self.reads = []
        real = workspace._hash_read

        def counted(path):
            self.reads.append(Path(path).name)
            return real(path)
        patcher = mock.patch.object(workspace, '_hash_read', counted)
        patcher.start()
        self.addCleanup(patcher.stop)

    def later(self, seconds: int = 3600):
        """The clock as it will be once the files written so far have settled."""
        at = workspace.time.time_ns() + seconds * 1_000_000_000
        return mock.patch.object(workspace, '_clock_ns', lambda: at)

    @staticmethod
    def of(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def in_place(self, data: bytes) -> None:
        """Write over the file where it is: the same inode and, here, the same size."""
        with open(self.file, 'r+b') as stream:
            stream.write(data)

    def test_a_settled_file_is_read_once(self):
        with self.later():
            found = [workspace.sha256_file(self.file) for _ in range(5)]
            # Another way to name the same file is the same file.
            found.append(workspace.sha256_file(self.file.parent / '.' / self.file.name))
        self.assertEqual(found, [self.of(b'first words')] * 6)
        self.assertEqual(self.reads, ['document.md'])

    def test_what_is_not_a_file_has_no_hash_and_is_not_kept(self):
        self.assertIsNone(workspace.sha256_file(self.file.parent / 'missing.md'))
        self.assertIsNone(workspace.sha256_file(self.file.parent))
        self.assertEqual((self.reads, len(workspace._hashes)), ([], 0))

    def test_a_same_size_rewrite_right_after_the_first_hash_gives_a_new_hash(self):
        # The real clock: the file was written a moment ago, so its hash is not kept at all.
        self.assertEqual(workspace.sha256_file(self.file), self.of(b'first words'))
        self.assertEqual(len(workspace._hashes), 0)
        before = self.file.stat()
        self.in_place(b'other words')
        # As a coarse clock would leave it: the same size and the same modification time.
        os.utime(self.file, ns=(before.st_atime_ns, before.st_mtime_ns))
        after = self.file.stat()
        self.assertEqual((after.st_ino, after.st_size, after.st_mtime_ns),
                         (before.st_ino, before.st_size, before.st_mtime_ns))
        self.assertEqual(workspace.sha256_file(self.file), self.of(b'other words'))
        self.assertEqual(self.reads, ['document.md'] * 2)

    def test_a_hash_is_kept_only_once_the_file_has_settled(self):
        changed = max(self.file.stat().st_mtime_ns, self.file.stat().st_ctime_ns)
        for since, kept in ((-5_000_000_000, 0), (0, 0), (workspace.HASH_SETTLED_NS - 1, 0),
                            (workspace.HASH_SETTLED_NS, 1)):
            with self.subTest(since=since), \
                    mock.patch.object(workspace, '_clock_ns', lambda: changed + since):
                self.assertEqual(workspace.sha256_file(self.file), self.of(b'first words'))
                self.assertEqual(len(workspace._hashes), kept)

    def test_a_same_size_rewrite_of_a_kept_file_gives_a_new_hash(self):
        with self.later():
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'first words'))
            self.assertEqual(len(workspace._hashes), 1)
            self.in_place(b'other words')
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'other words'))
            # And with its modification time put back, which its change time still tells.
            before = self.file.stat()
            self.in_place(b'third words')
            os.utime(self.file, ns=(before.st_atime_ns, before.st_mtime_ns))
            self.assertEqual(self.file.stat().st_mtime_ns, before.st_mtime_ns)
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'third words'))

    def test_a_replaced_file_gives_a_new_hash(self):
        with self.later():
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'first words'))
            before = self.file.stat()
            # Both exist at once, so the new one cannot be given the old one's inode.
            fresh = self.file.with_name('document.md.new')
            fresh.write_bytes(b'other words')
            os.utime(fresh, ns=(before.st_atime_ns, before.st_mtime_ns))
            os.replace(fresh, self.file)
            after = self.file.stat()
            self.assertNotEqual(after.st_ino, before.st_ino)
            self.assertEqual((after.st_size, after.st_mtime_ns),
                             (before.st_size, before.st_mtime_ns))
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'other words'))
            workspace.write_atomic(self.file, b'third words')
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'third words'))

    def test_a_file_changed_while_it_is_read_is_not_kept(self):
        real = workspace._hash_read

        def changing(path):
            digest, before, after = real(path)
            return digest, before, (*after[:3], after[3] + 1, after[4])
        with self.later(), mock.patch.object(workspace, '_hash_read', changing):
            self.assertEqual(workspace.sha256_file(self.file), self.of(b'first words'))
        self.assertEqual(len(workspace._hashes), 0)

    def test_only_so_many_hashes_are_kept_and_the_oldest_go_first(self):
        files = []
        for number in range(5):
            files.append(self.file.with_name(f'{number}.md'))
            files[-1].write_bytes(str(number).encode())
        with self.later(), mock.patch.object(workspace, 'HASHES_KEPT', 3):
            for file in files:
                workspace.sha256_file(file)
            self.assertEqual(len(workspace._hashes), 3)
            self.reads.clear()
            self.assertEqual([workspace.sha256_file(file) for file in files[2:]],
                             [self.of(str(number).encode()) for number in range(2, 5)])
            self.assertEqual(self.reads, [])
            self.assertEqual(workspace.sha256_file(files[0]), self.of(b'0'))
            self.assertEqual((self.reads, len(workspace._hashes)), (['0.md'], 3))


class InitTests(TrainingCase):
    def test_init_creates_a_plain_session_at_intake(self):
        session = workspace.init(self.root, 'Rolling Restarts 101')
        self.assertEqual(session['id'], 'rolling-restarts-101')
        self.assertEqual(session['stage'], 'intake')
        self.assertEqual(session['levels'], [])
        self.assertEqual(session['settings']['brief_kind'], 'product')
        self.assertEqual(session['settings']['stages'], ['document', 'brief', 'deck', 'scenario'])
        self.assertIsNone(session['findings'])
        self.assertEqual(workspace.load(self.root), session)

    def test_init_sorts_and_keeps_levels(self):
        session = workspace.init(self.root, 'Topic', levels=['301', '101'])
        self.assertEqual(session['levels'], ['101', '301'])

    def test_row_46_init_refuses_an_unknown_level(self):
        with self.assertRaisesRegex(WorkspaceError, '101, 201, 301, 401'):
            workspace.init(self.root, 'Topic', levels=['101', '501'])

    def test_init_refuses_a_directory_that_already_has_a_training(self):
        workspace.init(self.root, 'First')
        with self.assertRaisesRegex(WorkspaceError, 'already exists'):
            workspace.init(self.root, 'Second')

    def test_row_38_init_names_deliverable_files_already_present(self):
        self.write('README.md', 'mine\n')
        self.write('document.md', 'mine\n')
        with self.assertRaisesRegex(WorkspaceError, 'README.md, document.md'):
            workspace.init(self.root, 'Topic')
        self.assertFalse((self.root / '.training-studio').exists())

    def test_init_checks_deliverable_names_inside_level_folders(self):
        self.write('301/blueprint.md', 'mine\n')
        with self.assertRaisesRegex(WorkspaceError, '301/blueprint.md'):
            workspace.init(self.root, 'Topic', levels=['301'])

    def test_init_leaves_sources_and_scenarios_alone(self):
        self.write('sources/notes.txt', 'keep me\n')
        self.write('scenario.md', '# Scenario: mine\n')
        workspace.init(self.root, 'Topic')
        self.assertEqual((self.root / 'scenario.md').read_text(), '# Scenario: mine\n')

    def test_row_37_init_refuses_a_directory_holding_the_skill(self):
        package = self.root / 'skills' / 'training-studio'
        package.mkdir(parents=True)
        with mock.patch.object(workspace, 'SKILL_DIR', package):
            with self.assertRaisesRegex(WorkspaceError, 'holds the Training Studio skill'):
                workspace.init(self.root, 'Topic')
            with self.assertRaisesRegex(WorkspaceError, 'holds the Training Studio skill'):
                workspace.init(package, 'Topic')

    def test_init_refuses_unknown_settings(self):
        with self.assertRaisesRegex(WorkspaceError, 'pptx, google'):
            workspace.init(self.root, 'Topic', deck_target='keynote')
        with self.assertRaisesRegex(WorkspaceError, 'product, competitive'):
            workspace.init(self.root, 'Topic', brief_kind='battlecard')


class RecordTests(PlainCase):
    def test_load_refuses_an_unknown_schema(self):
        path = workspace.session_path(self.root)
        session = json.loads(path.read_text())
        session['schema'] = 99
        path.write_text(json.dumps(session))
        with self.assertRaisesRegex(WorkspaceError, 'schema 99'):
            workspace.load(self.root)

    def test_row_35_a_record_that_is_not_json_is_refused_and_left_alone(self):
        path = workspace.session_path(self.root)
        path.write_text('{not json')
        with self.assertRaisesRegex(WorkspaceError, 'not valid JSON'):
            workspace.save(self.root, 'intake')
        self.assertEqual(path.read_text(), '{not json')

    def test_a_record_that_cannot_be_read_is_said_without_the_readers_own_words(self):
        # GitHub issue #544: never the JSON reader's text, nor a path on this computer.
        run = self.root / '.training-studio' / 'run.json'
        run.write_text('{not json')
        with self.assertRaises(WorkspaceError) as refused:
            workspace.read_run(self.root)
        self.assertEqual(str(refused.exception),
                         'The run record is not valid JSON; refusing to change it.')
        # The system's own error names the file by its whole path.
        said = workspace.unreadable('run', OSError(13, 'Permission denied', str(run)))
        self.assertEqual(str(said), 'The run record cannot be read.')
        self.assertEqual(str(workspace.unreadable('session', ValueError('Ours, as a sentence.'))),
                         'Ours, as a sentence.')

    def test_row_35_a_record_missing_a_key_is_refused(self):
        path = workspace.session_path(self.root)
        session = json.loads(path.read_text())
        del session['artifacts']
        path.write_text(json.dumps(session))
        with self.assertRaisesRegex(WorkspaceError, '"artifacts"'):
            workspace.status(self.root)

    def test_commands_refuse_a_directory_without_a_training(self):
        empty = self.root / 'elsewhere'
        empty.mkdir()
        with self.assertRaisesRegex(WorkspaceError, 'No training'):
            workspace.save(empty, 'intake')
        self.assertEqual(list(empty.iterdir()), [])

    def test_store_leaves_only_the_record_behind(self):
        names = sorted(path.name for path in (self.root / '.training-studio').iterdir())
        self.assertEqual(names, ['session.json'])

    def test_row_33_a_held_lock_refuses_a_second_writer(self):
        self.write('intake.md', 'v1\n')
        lock = self.write('.training-studio/lock', str(os.getpid()))
        before = workspace.session_path(self.root).read_text()
        with self.assertRaisesRegex(WorkspaceError, 'Another Training Studio command'):
            workspace.save(self.root, 'intake')
        self.assertEqual(workspace.session_path(self.root).read_text(), before)
        self.assertTrue(lock.exists())

    def test_row_34_a_lock_left_by_a_dead_process_is_taken_over(self):
        finished = subprocess.Popen([sys.executable, '-c', 'pass'])
        finished.wait()
        self.write('.training-studio/lock', str(finished.pid))
        self.write('intake.md', 'v1\n')
        workspace.save(self.root, 'intake')
        self.assertFalse((self.root / '.training-studio' / 'lock').exists())


class ArtifactTests(PlainCase):
    def test_unknown_artifacts_are_refused(self):
        with self.assertRaisesRegex(WorkspaceError, 'Unknown artifact'):
            workspace.save(self.root, 'poster')

    def test_a_plain_training_has_no_level_names(self):
        with self.assertRaisesRegex(WorkspaceError, 'has no levels'):
            workspace.artifact(self.root, workspace.load(self.root), 'blueprint@101')

    def test_the_brief_file_follows_its_kind(self):
        session = workspace.load(self.root)
        self.assertEqual(workspace.artifact(self.root, session, 'brief')['file'],
                         'product-brief.md')
        workspace.checkpoint(self.root, brief_kind='competitive')
        session = workspace.load(self.root)
        self.assertEqual(workspace.artifact(self.root, session, 'brief')['file'],
                         'competitive-brief.md')

    def test_row_16_a_new_scenario_file_is_discovered(self):
        self.assertNotIn('scenario:exec-cost', self.state())
        self.write('scenarios/exec-cost.md', '# Scenario: cost\n')
        state = self.state()
        self.assertEqual(state['scenario:exec-cost'], 'draft')
        self.assertEqual(state['yoodli:exec-cost'], 'not-started')

    def test_scenario_md_is_the_main_scenario(self):
        self.write('scenario.md', '# Scenario: main\n')
        report = workspace.status(self.root)
        self.assertEqual(report['files']['scenario:main'], 'scenario.md')
        self.assertEqual(report['files']['yoodli:main'], 'yoodli/main.md')

    def test_row_18_two_main_scenarios_are_ambiguous(self):
        self.write('scenario.md', '# Scenario: a\n')
        self.write('scenarios/main.md', '# Scenario: b\n')
        with self.assertRaisesRegex(WorkspaceError, 'ambiguous'):
            workspace.status(self.root)

    def test_row_19_other_files_are_ignored_not_adopted(self):
        self.write('scenarios/Draft Notes.md', 'notes\n')
        self.write('notes.md', 'notes\n')
        report = workspace.status(self.root)
        self.assertEqual(report['scenarios'], {'found': {},
                                               'ignored': ['scenarios/Draft Notes.md']})
        self.assertFalse(any(name.startswith('scenario:') for name in report['artifacts']))

    def test_row_26_saving_the_blueprint_updates_modules_and_size(self):
        self.build('intake', 'research-plan', 'research')
        self.write('blueprint.md', '## M1 — One (10 min)\n\n## M2 — Two (10 min)\n')
        workspace.save(self.root, 'blueprint', built=True)
        self.assertEqual(workspace.load(self.root)['sizing'][''],
                         {'size': 'course', 'modules': ['m1', 'm2']})
        self.write('blueprint.md', '## M1 — One (10 min)\n')
        workspace.save(self.root, 'blueprint', built=True)
        self.assertEqual(workspace.load(self.root)['sizing'][''],
                         {'size': 'lesson', 'modules': ['m1']})


class LevelArtifactTests(LevelCase):
    def test_level_artifacts_live_in_level_folders(self):
        report = workspace.status(self.root)
        self.assertEqual(report['files']['blueprint@101'], '101/blueprint.md')
        self.assertEqual(report['files']['brief@301'], '301/product-brief.md')
        self.assertEqual(report['files']['deck@301'], '301/deck.pptx')
        self.assertNotIn('blueprint', report['artifacts'])
        self.assertIn('research', report['artifacts'])

    def test_shared_artifacts_come_first_then_levels_in_order(self):
        names = list(workspace.status(self.root)['artifacts'])
        self.assertEqual(names[:4], ['intake', 'research-plan', 'research', 'blueprint@101'])
        self.assertLess(names.index('deck@101'), names.index('blueprint@301'))

    def test_a_level_artifact_reads_its_own_level(self):
        spec = workspace.artifact(self.root, workspace.load(self.root), 'yoodli:main@301')
        self.assertEqual(spec['file'], '301/yoodli/main.md')
        self.assertEqual(spec['upstream'],
                         ('blueprint@301', 'brief@301', 'scenario:main@301'))

    def test_an_unlisted_level_is_refused(self):
        with self.assertRaisesRegex(WorkspaceError, '101, 301'):
            workspace.artifact(self.root, workspace.load(self.root), 'blueprint@201')

    def test_row_47_scenarios_are_discovered_inside_level_folders(self):
        self.write('101/scenario.md', '# Scenario: a\n')
        self.write('101/scenarios/exec-cost.md', '# Scenario: b\n')
        self.write('scenario.md', '# Scenario: stray\n')
        report = workspace.status(self.root)
        self.assertEqual(report['scenarios']['found'],
                         {'scenario:exec-cost@101': '101/scenarios/exec-cost.md',
                          'scenario:main@101': '101/scenario.md'})
        self.assertEqual(report['scenarios']['ignored'], ['scenario.md'])

    def test_row_43_adding_a_level_leaves_the_others_alone(self):
        self.through('document', '101')
        workspace.checkpoint(self.root, levels=['101'])
        self.assertNotIn('blueprint@301', self.state())
        workspace.checkpoint(self.root, levels=['101', '301'])
        state = self.state()
        self.assertEqual(state['blueprint@301'], 'not-started')
        self.assertEqual((state['blueprint@101'], state['document@101']),
                         ('approved', 'approved'))

    def test_a_levelled_training_keeps_at_least_one_level(self):
        with self.assertRaisesRegex(WorkspaceError, 'at least one level'):
            workspace.checkpoint(self.root, levels=[])


class PlainLevelTests(PlainCase):
    def test_row_45_a_plain_training_cannot_gain_levels(self):
        with self.assertRaisesRegex(WorkspaceError, 'plain training'):
            workspace.checkpoint(self.root, levels=['101'])
        with self.assertRaisesRegex(WorkspaceError, 'plain training'):
            workspace.checkpoint(self.root, add_levels=['101'])


class SaveTests(PlainCase):
    def history(self, name):
        folder = self.root / '.training-studio' / 'history' / name
        return sorted(path.read_text() for path in folder.iterdir())

    def test_save_records_the_file_on_disk(self):
        self.write('intake.md', 'v1\n')
        entry = workspace.save(self.root, 'intake')
        self.assertEqual(entry['sha256'], workspace.sha256_file(self.root / 'intake.md'))
        self.assertEqual(entry['built_from'], {})
        self.assertEqual(self.history('intake'), ['v1\n'])

    def test_row_41_save_from_keeps_a_hand_edit_nobody_saved(self):
        self.write('intake.md', 'hand edit never saved\n')
        incoming = self.write('incoming.md', 'v2\n')
        workspace.save(self.root, 'intake', source=incoming)
        self.assertEqual((self.root / 'intake.md').read_text(), 'v2\n')
        self.assertEqual(self.history('intake'), ['hand edit never saved\n', 'v2\n'])

    def test_row_63_an_edit_from_a_file_keeps_history_and_never_clears_staleness(self):
        self.approved(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        self.assertEqual(self.state()['document'], 'stale')
        incoming = self.write('incoming.md', 'an edit made somewhere else\n')
        workspace.save(self.root, 'document', source=incoming, edit=True)
        self.assertEqual((self.root / 'document.md').read_text(), 'an edit made somewhere else\n')
        self.assertEqual(self.state()['document'], 'stale')
        self.assertEqual(len(self.history('document')), 2)

    def test_save_refuses_when_an_input_is_missing(self):
        self.write('.training-studio/research-plan.json', '{}')
        with self.assertRaisesRegex(WorkspaceError, 'before intake exists'):
            workspace.save(self.root, 'research-plan')

    def test_save_pins_the_inputs_including_settings(self):
        self.build(*CHAIN)
        self.write('deck.pptx', helpers.DECK)
        entry = workspace.save(self.root, 'deck', built=True)
        self.assertEqual(entry['built_from'], {
            'blueprint': workspace.sha256_file(self.root / 'blueprint.md'),
            'document': workspace.sha256_file(self.root / 'document.md'),
            'setting:deck_target': None,
            'setting:brand': None,
        })

    def test_research_cannot_be_written_from_a_file(self):
        self.build('intake', 'research-plan')
        with self.assertRaisesRegex(WorkspaceError, 'harness-research'):
            workspace.save(self.root, 'research', source=self.write('x.md', 'x'))

    def test_row_36_a_symbolic_link_is_not_a_managed_file(self):
        target = self.write('elsewhere.md', 'v1\n')
        (self.root / 'intake.md').symlink_to(target)
        with self.assertRaisesRegex(WorkspaceError, 'symbolic link'):
            workspace.save(self.root, 'intake')

    def test_only_the_deck_takes_reviewed_coverage(self):
        self.write('intake.md', 'v1\n')
        with self.assertRaisesRegex(WorkspaceError, 'Only the deck'):
            workspace.save(self.root, 'intake', coverage={'O1': [2]})

    def test_deck_coverage_is_bound_to_the_deck_and_blueprint(self):
        self.build(*CHAIN)
        self.write('deck.pptx', helpers.DECK)
        entry = workspace.save(self.root, 'deck', built=True, coverage={'O1': [2], 'O2': []})
        review = entry['reviewed_coverage']
        self.assertEqual(review['objectives'], {'O1': [2], 'O2': []})
        self.assertEqual(review['deck_sha256'], entry['sha256'])
        self.assertEqual(review['blueprint_sha256'],
                         workspace.sha256_file(self.root / 'blueprint.md'))

    def test_row_22_bad_coverage_is_refused_and_nothing_is_recorded(self):
        self.build(*CHAIN)
        self.write('deck.pptx', helpers.DECK)
        for coverage, message in (({'O9': [1]}, 'O9 is not an objective'),
                                  ({'O1': [0]}, 'positive whole numbers'),
                                  ({'O1': 'three'}, 'positive whole numbers')):
            with self.assertRaisesRegex(WorkspaceError, message):
                workspace.save(self.root, 'deck', built=True, coverage=coverage)
        self.assertNotIn('deck', workspace.load(self.root)['artifacts'])


class StatusTests(PlainCase):
    def test_nothing_started(self):
        state = self.state()
        self.assertEqual(state['intake'], 'not-started')
        self.assertEqual(state['deck'], 'not-started')

    def test_a_file_never_saved_is_a_draft(self):
        self.write('intake.md', 'v1\n')
        self.assertEqual(self.state()['intake'], 'draft')

    def test_row_01_a_hand_edit_makes_dependents_stale(self):
        self.approved(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        state = self.state()
        self.assertEqual((state['blueprint'], state['document']), ('draft', 'stale'))

    def test_staleness_is_transitive(self):
        self.build(*CHAIN)
        self.write('intake.md', 'changed\n')
        state = self.state()
        self.assertEqual(state['intake'], 'draft')
        for name in ('research-plan', 'research', 'blueprint', 'document'):
            self.assertEqual(state[name], 'stale', name)

    def test_row_03_a_plain_save_never_clears_staleness(self):
        self.approved(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint')
        workspace.save(self.root, 'document')
        self.assertEqual(self.state()['document'], 'stale')

    def test_row_11_a_brand_change_touches_only_the_deck(self):
        self.approved(*CHAIN, 'brief')
        self.write('deck.pptx', helpers.DECK)
        workspace.save(self.root, 'deck', built=True)
        workspace.approve(self.root, 'deck')
        workspace.checkpoint(self.root, brand='Acme')
        state = self.state()
        self.assertEqual((state['deck'], state['document'], state['brief']),
                         ('stale', 'approved', 'approved'))

    def test_row_12_a_new_deck_target_is_a_deck_not_yet_started(self):
        self.approved(*CHAIN, 'deck')
        workspace.checkpoint(self.root, deck_target='google')
        self.assertEqual(self.state()['deck'], 'not-started')

    def test_row_13_a_new_brief_kind_is_a_brief_not_yet_started(self):
        self.approved(*CHAIN, 'brief')
        workspace.checkpoint(self.root, brief_kind='competitive')
        self.assertEqual(self.state()['brief'], 'not-started')

    def test_row_14_editing_a_scenario_touches_only_its_yoodli_output(self):
        self.approved(*CHAIN, 'brief', 'scenario:main', 'yoodli:main')
        self.write('scenario.md', 'rewritten by the user\n')
        state = self.state()
        self.assertEqual((state['scenario:main'], state['yoodli:main']), ('draft', 'stale'))
        self.assertEqual((state['document'], state['brief']), ('approved', 'approved'))

    def test_row_15_a_profile_change_touches_only_yoodli_outputs(self):
        self.approved(*CHAIN, 'brief', 'scenario:main', 'yoodli:main',
                      'scenario:exec-cost', 'yoodli:exec-cost')
        self.profile.write_text('{"revision": 2}\n', encoding='utf-8')
        state = self.state()
        self.assertEqual((state['yoodli:main'], state['yoodli:exec-cost']), ('stale', 'stale'))
        others = {name: value for name, value in state.items()
                  if not name.startswith('yoodli:') and name != 'deck'}
        self.assertEqual(set(others.values()), {'approved'})

    def test_row_17_a_removed_scenario_stays_visible(self):
        self.approved(*CHAIN, 'brief', 'scenario:exec-cost', 'yoodli:exec-cost')
        (self.root / 'scenarios' / 'exec-cost.md').unlink()
        state = self.state()
        self.assertEqual((state['scenario:exec-cost'], state['yoodli:exec-cost']),
                         ('not-started', 'stale'))

    def test_the_status_report_is_flat_and_lists_what_is_stale(self):
        self.build('intake', 'research-plan')
        self.write('intake.md', 'changed\n')
        report = workspace.status(self.root)
        self.assertEqual(report['stale'], ['research-plan'])
        self.assertEqual(report['artifacts']['intake'], 'draft')
        self.assertEqual(report['files']['intake'], 'intake.md')
        self.assertNotIn('events', report)


class LevelStatusTests(LevelCase):
    def test_row_42_editing_one_level_leaves_the_other_alone(self):
        self.through('document', '101', '301')
        self.write('301/blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        state = self.state()
        self.assertEqual((state['blueprint@301'], state['document@301']), ('draft', 'stale'))
        self.assertEqual((state['blueprint@101'], state['document@101']),
                         ('approved', 'approved'))

    def test_row_44_a_research_change_is_settled_level_by_level(self):
        self.through('brief', '101', '301')
        self.write('.harness-research/research-report.md', 'research v2\n')
        workspace.save(self.root, 'research', built=True)
        workspace.approve(self.root, 'research')
        state = self.state()
        self.assertEqual((state['blueprint@101'], state['document@101'], state['brief@101']),
                         ('stale', 'stale', 'stale'))
        workspace.approve(self.root, 'blueprint@101', accept_stale='No new facts for 101')
        workspace.approve(self.root, 'brief@101', accept_stale='No new facts for 101')
        state = self.state()
        self.assertEqual((state['blueprint@101'], state['document@101'], state['brief@101']),
                         ('approved', 'approved', 'approved'))
        self.assertEqual((state['blueprint@301'], state['document@301'], state['brief@301']),
                         ('stale', 'stale', 'stale'))


class ApproveTests(PlainCase):
    def edit_and_reapprove_blueprint(self):
        self.approved(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint')

    def test_approval_holds_until_the_file_changes(self):
        self.approved('intake')
        self.assertEqual(self.state()['intake'], 'approved')
        self.write('intake.md', 'hand edit\n')
        self.assertEqual(self.state()['intake'], 'draft')

    def test_row_40_approving_records_a_hand_edit_first(self):
        self.build('intake')
        self.write('intake.md', 'hand edit\n')
        workspace.approve(self.root, 'intake')
        self.assertEqual(self.state()['intake'], 'approved')
        history = self.root / '.training-studio' / 'history' / 'intake'
        self.assertEqual(len(list(history.iterdir())), 2)

    def test_row_39_approval_needs_upstream_approved_first(self):
        self.build('intake', 'research-plan')
        with self.assertRaisesRegex(WorkspaceError, 'intake is draft'):
            workspace.approve(self.root, 'research-plan')

    def test_a_missing_file_cannot_be_approved(self):
        with self.assertRaisesRegex(WorkspaceError, 'does not exist'):
            workspace.approve(self.root, 'intake')

    def test_row_02_a_rebuild_with_identical_bytes_needs_approval_again(self):
        self.edit_and_reapprove_blueprint()
        self.assertEqual(self.state()['document'], 'stale')
        workspace.save(self.root, 'document', built=True)
        self.assertEqual(self.state()['document'], 'draft')

    def test_row_04_a_stale_artifact_is_not_approved_without_a_reason(self):
        self.edit_and_reapprove_blueprint()
        with self.assertRaisesRegex(WorkspaceError, 'older version'):
            workspace.approve(self.root, 'document')
        self.assertEqual(self.state()['document'], 'stale')

    def test_row_05_accepting_staleness_records_the_lineage_and_reason(self):
        self.edit_and_reapprove_blueprint()
        before = workspace.load(self.root)['artifacts']['document']['built_from']
        workspace.approve(self.root, 'document', accept_stale='Wording only')
        self.assertEqual(self.state()['document'], 'approved')
        decision = workspace.load(self.root)['decisions'][-1]
        self.assertEqual(decision['artifact'], 'document')
        self.assertEqual(decision['reason'], 'Wording only')
        self.assertEqual(decision['from'], before)
        self.assertEqual(decision['to'],
                         {'blueprint': workspace.sha256_file(self.root / 'blueprint.md')})

    def test_row_06_accepting_an_unchanged_plan_keeps_its_research(self):
        self.approved(*CHAIN)
        self.write('intake.md', 'changed\n')
        workspace.approve(self.root, 'intake')
        self.assertEqual(self.state()['research'], 'stale')
        workspace.approve(self.root, 'research-plan', accept_stale='Questions still right')
        state = self.state()
        self.assertEqual((state['research-plan'], state['research'], state['blueprint']),
                         ('approved', 'approved', 'stale'))

    def test_approving_research_copies_the_report_and_indexes_findings(self):
        self.approved('intake', 'research-plan')
        self.build('research')
        self.write('.harness-research/research.json', json.dumps(helpers.RESEARCH))
        outcome = workspace.approve(self.root, 'research')
        self.assertEqual((self.root / 'research-report.md').read_text(), 'research v1\n')
        session = workspace.load(self.root)
        self.assertEqual(session['findings'], helpers.FINDINGS)
        self.assertEqual(session['research']['run'], 'run-1')
        self.assertEqual(outcome['warnings'], ['Research questions still pending: rollback'])

    def test_row_07_an_edited_copy_returns_research_to_draft(self):
        self.approved(*CHAIN)
        self.write('research-report.md', 'tampered\n')
        state = self.state()
        self.assertEqual((state['research'], state['blueprint']), ('draft', 'stale'))

    def test_row_08_a_changed_record_returns_research_to_draft(self):
        self.approved('intake', 'research-plan')
        self.build('research')
        self.write('.harness-research/research.json', json.dumps(helpers.RESEARCH))
        workspace.approve(self.root, 'research')
        self.assertEqual(self.state()['research'], 'approved')
        changed = dict(helpers.RESEARCH, run='run-2')
        self.write('.harness-research/research.json', json.dumps(changed))
        self.assertEqual(self.state()['research'], 'draft')

    def test_row_09_a_changed_live_report_returns_research_to_draft(self):
        self.approved(*CHAIN)
        self.write('.harness-research/research-report.md', 'research v2\n')
        state = self.state()
        self.assertEqual((state['research'], state['blueprint']), ('draft', 'stale'))

    def test_row_10_a_record_from_elsewhere_is_reported_not_guessed(self):
        self.approved('intake', 'research-plan')
        self.build('research')
        for record in ({'schema': 2}, dict(helpers.RESEARCH, owner='someone-else')):
            self.write('.harness-research/research.json', json.dumps(record))
            outcome = workspace.approve(self.root, 'research')
            self.assertIsNone(workspace.load(self.root)['findings'])
            self.assertIn('citation checks will report unavailable', outcome['warnings'][0])


class ExportTests(PlainCase):
    def setUp(self):
        super().setUp()
        self.approved(*CHAIN)
        self.write('document.docx', 'exported v1')

    def exports(self):
        return workspace.status(self.root)['exports']

    def test_an_export_is_missing_until_recorded_then_current(self):
        self.assertEqual(self.exports()['document'], 'missing')
        workspace.export(self.root, 'document')
        self.assertEqual(self.exports()['document'], 'current')

    def test_row_23_editing_the_source_makes_the_export_outdated(self):
        workspace.export(self.root, 'document')
        self.write('document.md', 'edited\n')
        self.assertEqual(self.exports()['document'], 'outdated')

    def test_row_24_a_deleted_export_is_missing(self):
        workspace.export(self.root, 'document')
        (self.root / 'document.docx').unlink()
        self.assertEqual(self.exports()['document'], 'missing')

    def test_an_export_can_be_recorded_as_unavailable(self):
        workspace.export(self.root, 'document', unavailable='No converter on this machine')
        self.assertEqual(self.exports()['document'], 'unavailable')

    def test_an_export_may_use_another_format(self):
        self.write('document.pdf', 'pdf')
        record = workspace.export(self.root, 'document', file='document.pdf')
        self.assertEqual(record['file'], 'document.pdf')

    def test_an_export_must_exist_and_stay_inside_the_directory(self):
        with self.assertRaisesRegex(WorkspaceError, 'does not exist'):
            workspace.export(self.root, 'document', file='nowhere.docx')
        with self.assertRaisesRegex(WorkspaceError, 'inside the training directory'):
            workspace.export(self.root, 'document', file='../yoodli.json')

    def test_only_documents_briefs_and_yoodli_outputs_are_exported(self):
        with self.assertRaisesRegex(WorkspaceError, 'not exported'):
            workspace.export(self.root, 'blueprint')
        self.assertEqual(sorted(self.exports()), ['brief', 'document'])


class SkipTests(PlainCase):
    def test_row_29_the_brief_and_scenarios_stay_while_yoodli_is_wanted(self):
        for stage in ('brief', 'scenario'):
            with self.assertRaisesRegex(WorkspaceError, 'Turn Yoodli off'):
                workspace.skip(self.root, stage, reason='Deck only')

    def test_row_30_yoodli_cannot_be_turned_on_without_the_brief(self):
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.skip(self.root, 'brief', reason='Deck only')
        with self.assertRaisesRegex(WorkspaceError, 'Restore the brief and the scenarios'):
            workspace.skip(self.root, 'yoodli', clear=True)

    def test_skipped_stages_report_skipped(self):
        self.write('scenario.md', '# Scenario\n')
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.skip(self.root, 'scenario', reason='Not now')
        workspace.skip(self.root, 'document', reason='Not now')
        state = self.state()
        self.assertEqual((state['document'], state['scenario:main']), ('skipped', 'skipped'))
        self.assertNotIn('yoodli:main', state)

    def test_the_deck_builds_from_research_when_the_document_is_skipped(self):
        workspace.skip(self.root, 'document', reason='Deck only')
        spec = workspace.artifact(self.root, workspace.load(self.root), 'deck')
        self.assertEqual(spec['upstream'], ('blueprint', 'research'))

    def test_an_unavailable_stage_reports_unavailable(self):
        workspace.skip(self.root, 'deck', reason='harness-slides is not installed',
                       unavailable=True)
        self.assertEqual(self.state()['deck'], 'unavailable')

    def test_clearing_restores_the_stage_in_pipeline_order(self):
        workspace.skip(self.root, 'deck', reason='Later')
        outcome = workspace.skip(self.root, 'deck', clear=True)
        self.assertEqual(outcome['stages'], ['document', 'brief', 'deck', 'scenario', 'yoodli'])

    def test_only_deliverable_stages_can_be_skipped(self):
        with self.assertRaisesRegex(WorkspaceError, 'document, brief, deck, scenario'):
            workspace.skip(self.root, 'research', reason='No time')

    def test_a_skip_needs_a_reason(self):
        with self.assertRaisesRegex(WorkspaceError, 'Give a reason'):
            workspace.skip(self.root, 'deck')


class OptionalYoodliTests(TrainingCase):
    """Yoodli is off unless asked for (matrix rows 58 to 60)."""

    def setUp(self):
        super().setUp()
        workspace.init(self.root, 'Topic')
        self.write('scenario.md', '# Scenario: mine\n')

    def test_row_58_yoodli_is_off_by_default(self):
        state = self.state()
        self.assertEqual(state['scenario:main'], 'draft')
        self.assertFalse(any(name.startswith('yoodli:') for name in state))
        self.assertEqual(workspace.status(self.root)['exports'], {})

    def test_row_59_turning_yoodli_on_lists_its_artifacts(self):
        outcome = workspace.skip(self.root, 'yoodli', clear=True)
        self.assertEqual(outcome['stages'][-1], 'yoodli')
        self.assertEqual(self.state()['yoodli:main'], 'not-started')

    def test_row_60_without_yoodli_the_brief_is_not_tied_to_scenarios(self):
        workspace.skip(self.root, 'brief', reason='Guide only')
        self.assertEqual(self.state()['scenario:main'], 'draft')
        self.assertEqual(self.state()['brief'], 'skipped')

    def test_init_can_turn_yoodli_on(self):
        other = self.root.parent / 'other'
        other.mkdir()
        session = workspace.init(other, 'Topic', yoodli=True)
        self.assertEqual(session['settings']['stages'][-1], 'yoodli')


class CopiesTests(TrainingCase):
    """Copies of the document and the brief are kept only when asked for (matrix rows 64
    to 66 and 69)."""

    def exports(self) -> dict:
        return workspace.status(self.root)['exports']

    def test_row_64_a_training_keeps_no_copies_unless_asked(self):
        session = workspace.init(self.root, 'Topic')
        self.assertEqual(session['settings']['copies'], [])
        self.approved(*CHAIN)
        self.assertEqual(self.exports(), {})

    def test_init_records_the_copies_asked_for(self):
        session = workspace.init(self.root, 'Topic', copies=['word', 'google', 'word'])
        self.assertEqual(session['settings']['copies'], ['google', 'word'])
        self.assertEqual(self.exports(), {'brief': 'missing', 'document': 'missing'})

    def test_an_unknown_kind_of_copy_is_refused(self):
        with self.assertRaisesRegex(WorkspaceError, 'google, word; or none'):
            workspace.init(self.root, 'Topic', copies=['pdf'])
        workspace.init(self.root, 'Topic')
        with self.assertRaisesRegex(WorkspaceError, 'google, word; or none'):
            workspace.checkpoint(self.root, copies=['pdf'])

    def test_row_65_an_export_is_refused_while_word_copies_are_off(self):
        workspace.init(self.root, 'Topic', copies=['google'])
        self.approved(*CHAIN)
        self.write('document.docx', 'exported v1')
        with self.assertRaisesRegex(WorkspaceError, 'checkpoint --copies google word\\.'):
            workspace.export(self.root, 'document')
        self.assertEqual(workspace.load(self.root)['exports'], {})

    def test_row_70_with_google_docs_kept_yoodli_asks_for_no_word_copy(self):
        workspace.init(self.root, 'Topic', yoodli=True, copies=['google'])
        self.write('scenario.md', '# Scenario: mine\n')
        self.assertEqual(self.exports(), {})
        self.approved(*CHAIN, 'brief')
        self.write('product-brief.docx', 'exported v1')
        with self.assertRaisesRegex(WorkspaceError, 'Word copies are off'):
            workspace.export(self.root, 'brief')
        workspace.checkpoint(self.root, copies=['google', 'word'])
        self.assertEqual(sorted(self.exports()), ['brief', 'document', 'yoodli:main'])

    def test_row_66_without_copies_yoodli_takes_the_brief_as_a_word_file(self):
        workspace.init(self.root, 'Topic', yoodli=True)
        self.write('scenario.md', '# Scenario: mine\n')
        self.assertEqual(self.exports(), {'brief': 'missing', 'yoodli:main': 'missing'})
        self.approved(*CHAIN, 'brief')
        self.write('product-brief.docx', 'exported v1')
        workspace.export(self.root, 'brief')
        self.assertEqual(self.exports()['brief'], 'current')

    def test_row_69_copies_can_be_turned_on_and_off_without_staling_anything(self):
        workspace.init(self.root, 'Topic')
        self.approved(*CHAIN)
        before = self.state()
        outcome = workspace.checkpoint(self.root, copies=['word'])
        self.assertEqual(outcome['settings']['copies'], ['word'])
        self.assertEqual(self.exports(), {'brief': 'missing', 'document': 'missing'})
        self.write('document.docx', 'exported v1')
        workspace.export(self.root, 'document')
        self.assertEqual(self.exports()['document'], 'current')
        workspace.checkpoint(self.root, copies=[])
        self.assertEqual(self.exports(), {})
        self.assertEqual(self.state(), before)

    def test_a_checkpoint_that_does_not_mention_copies_leaves_them_alone(self):
        workspace.init(self.root, 'Topic', copies=['google'])
        workspace.checkpoint(self.root, stage='blueprint')
        self.assertEqual(workspace.load(self.root)['settings']['copies'], ['google'])

    def test_a_training_started_before_copies_were_a_choice_keeps_none(self):
        workspace.init(self.root, 'Topic', copies=['word'])
        path = workspace.session_path(self.root)
        session = json.loads(path.read_text(encoding='utf-8'))
        del session['settings']['copies']
        path.write_text(json.dumps(session), encoding='utf-8')
        self.assertEqual(workspace.load(self.root)['settings']['copies'], [])
        self.assertEqual(self.exports(), {})


class CheckpointTests(PlainCase):
    def test_checkpoint_records_where_the_run_is(self):
        workspace.checkpoint(self.root, stage='blueprint', next_step='Present the blueprint',
                             question='Approve the blueprint?')
        report = workspace.status(self.root)
        self.assertEqual(report['stage'], 'blueprint')
        self.assertEqual(report['next_step'], 'Present the blueprint')
        self.assertEqual(report['pending_question'], 'Approve the blueprint?')
        workspace.checkpoint(self.root, clear_question=True)
        self.assertIsNone(workspace.status(self.root)['pending_question'])

    def test_checkpoint_refuses_an_unknown_stage(self):
        with self.assertRaisesRegex(WorkspaceError, 'The stage is one of'):
            workspace.checkpoint(self.root, stage='printing')

    def test_row_239_a_runtime_an_older_version_saved_is_kept_and_never_shown_or_used(self):
        path = self.root / '.training-studio' / 'session.json'
        session = json.loads(path.read_text())
        gone = str(self.root.parent / 'harness-research' / 'versions' / '0.9.0')
        session['pins'] = {'harness-research': {'task': 't-1', 'runtime': gone, 'run': 'run-1'},
                           'harness-slides': {'task': 't-2', 'runtime': gone}}
        path.write_text(json.dumps(session))
        self.assertFalse(Path(gone).exists())
        before = workspace.status(self.root)
        self.assertEqual(before['pins'], {'harness-research': {'task': 't-1', 'run': 'run-1'},
                                          'harness-slides': {'task': 't-2'}})
        self.assertNotIn(gone, json.dumps(before))
        # It loads, saves and carries on; what was saved stays in the record as it was.
        workspace.checkpoint(self.root, next_step='Carry on with the research')
        self.assertEqual(json.loads(path.read_text())['pins'], session['pins'])
        self.assertEqual(workspace.status(self.root)['next_step'], 'Carry on with the research')

    def test_row_54_a_text_file_is_not_a_deck(self):
        self.build(*CHAIN)
        self.write('deck.pptx', 'A placeholder until the real deck is built.')
        with self.assertRaisesRegex(WorkspaceError, 'is not a PowerPoint file'):
            workspace.save(self.root, 'deck', built=True)
        self.assertNotIn('deck', workspace.load(self.root)['artifacts'])


class ApprovalModeTests(PlainCase):
    """Where a gate is decided: in the conversation, or on the page (matrix rows 74 to 81)."""

    def events(self) -> list[dict]:
        return workspace.load(self.root)['events']

    def test_row_74_approval_is_in_chat_unless_asked_for(self):
        report = workspace.status(self.root)
        self.assertEqual((report['approval'], report['settings']['approval']), ('chat', 'chat'))
        self.assertEqual((report['gate'], report['requests']), (None, []))
        other = self.root.parent / 'other'
        other.mkdir()
        session = workspace.init(other, 'Topic', approval='page')
        self.assertEqual(session['settings']['approval'], 'page')
        with self.assertRaisesRegex(WorkspaceError, 'chat, page'):
            workspace.init(self.root.parent / 'another', 'Topic', approval='email')

    def test_row_74_a_training_started_before_the_page_reads_as_chat(self):
        path = workspace.session_path(self.root)
        session = json.loads(path.read_text(encoding='utf-8'))
        del session['settings']['approval'], session['requests'], session['gate']
        path.write_text(json.dumps(session), encoding='utf-8')
        report = workspace.status(self.root)
        self.assertEqual((report['approval'], report['gate'], report['requests']),
                         ('chat', None, []))
        self.build('intake')
        workspace.approve(self.root, 'intake')
        self.assertEqual(self.state()['intake'], 'approved')

    def test_a_record_with_an_unknown_approval_mode_is_refused(self):
        path = workspace.session_path(self.root)
        session = json.loads(path.read_text(encoding='utf-8'))
        session['settings']['approval'] = 'email'
        path.write_text(json.dumps(session), encoding='utf-8')
        with self.assertRaisesRegex(WorkspaceError, 'settings.approval'):
            workspace.status(self.root)

    def test_row_75_a_checkpoint_moves_approval_to_the_page(self):
        outcome = workspace.checkpoint(self.root, approval='page')
        self.assertEqual(outcome['settings']['approval'], 'page')
        self.assertEqual(workspace.status(self.root)['approval'], 'page')
        self.assertEqual(self.events()[-2], {'at': self.events()[-2]['at'], 'event': 'approval',
                                             'mode': 'page', 'by': 'chat'})
        with self.assertRaisesRegex(WorkspaceError, 'chat, page'):
            workspace.checkpoint(self.root, approval='email')

    def test_row_76_only_the_page_moves_approval_back_to_chat(self):
        workspace.checkpoint(self.root, approval='page')
        with self.assertRaisesRegex(WorkspaceError, 'only the page can move it back'):
            workspace.checkpoint(self.root, approval='chat')
        self.assertEqual(workspace.status(self.root)['approval'], 'page')
        workspace.checkpoint(self.root, approval='page', next_step='Still on the page')
        workspace.checkpoint(self.root, approval='chat', by='page')
        self.assertEqual(workspace.status(self.root)['approval'], 'chat')
        self.assertEqual(self.events()[-2]['by'], 'page')
        workspace.checkpoint(self.root, approval='chat')

    def test_row_77_the_command_line_cannot_approve_in_page_mode(self):
        self.approved('intake', 'research-plan')
        self.build('research')
        workspace.checkpoint(self.root, approval='page')
        for call in (lambda: workspace.approve(self.root, 'research'),
                     lambda: workspace.approve(self.root, 'research', accept_stale='Fine'),
                     lambda: workspace.decide(self.root, 'research', 'approve'),
                     lambda: workspace.decide(self.root, 'research', 'accept', 'Fine')):
            with self.assertRaisesRegex(
                    WorkspaceError, 'decided on the page.*training.py desk.*terminal of their own'):
                call()
        self.assertEqual(self.state()['research'], 'draft')
        self.assertFalse((self.root / 'reviews' / 'research.md').exists())

    def test_row_78_intake_is_still_approved_from_the_command_line_in_page_mode(self):
        workspace.checkpoint(self.root, approval='page')
        self.build('intake')
        outcome = workspace.decide(self.root, 'intake', 'approve')
        self.assertEqual((outcome['by'], outcome['approved']['by']), ('chat', 'chat'))
        self.assertEqual(self.state()['intake'], 'approved')

    def test_row_79_the_command_line_cannot_skip_or_restore_in_page_mode(self):
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.checkpoint(self.root, approval='page')
        before = workspace.load(self.root)['settings']['stages']
        for call in (lambda: workspace.skip(self.root, 'deck', reason='Not needed'),
                     lambda: workspace.decide(self.root, 'deck', 'skip', 'Not needed'),
                     lambda: workspace.skip(self.root, 'yoodli', clear=True),
                     lambda: workspace.decide(self.root, 'yoodli', 'restore')):
            with self.assertRaisesRegex(WorkspaceError, 'decided on the page'):
                call()
        self.assertEqual(workspace.load(self.root)['settings']['stages'], before)

    def test_row_80_saying_a_stage_could_not_run_is_not_a_decision(self):
        workspace.checkpoint(self.root, approval='page')
        workspace.skip(self.root, 'deck', reason='harness-slides is not installed',
                       unavailable=True)
        self.assertEqual(self.state()['deck'], 'unavailable')
        workspace.skip(self.root, 'deck', clear=True)
        self.assertEqual(self.state()['deck'], 'not-started')

    def test_row_81_a_request_is_not_made_from_the_command_line_in_page_mode(self):
        self.build('intake')
        workspace.checkpoint(self.root, approval='page')
        for decision in ('revise', 'rebuild'):
            with self.assertRaisesRegex(WorkspaceError, 'decided on the page'):
                workspace.decide(self.root, 'intake', decision, 'Shorter')
        self.assertEqual(workspace.status(self.root)['requests'], [])


class DecisionTests(PlainCase):
    """One function records every decision, from the page or the command line (matrix rows
    82 to 92)."""

    def review(self, name: str = 'document') -> str:
        return (self.root / 'reviews' / f'{name}.md').read_text(encoding='utf-8')

    def stale_document(self) -> None:
        self.approved(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint')

    def at_the_document_gate(self, approval: str = 'page') -> None:
        self.approved(*CHAIN[:-1])
        self.build('document')
        workspace.checkpoint(self.root, approval=approval, gate='document',
                             question='Approve the guide?', next_step='Waiting')

    def test_row_82_a_decision_says_who_made_it(self):
        self.at_the_document_gate()
        outcome = workspace.decide(self.root, 'document', 'approve', by='page')
        self.assertEqual((outcome['decision'], outcome['by'], outcome['approved']['by']),
                         ('approve', 'page', 'page'))
        session = workspace.load(self.root)
        self.assertEqual(session['artifacts']['document']['approved']['by'], 'page')
        self.assertEqual(session['events'][-1]['event'], 'approve')
        self.assertEqual(session['events'][-1]['by'], 'page')
        self.assertEqual(session['artifacts']['blueprint']['approved']['by'], 'chat')
        self.assertEqual(self.state()['document'], 'approved')
        with self.assertRaisesRegex(WorkspaceError, 'chat, page'):
            workspace.decide(self.root, 'document', 'approve', by='someone')

    def test_row_83_accepting_as_it_is_needs_a_reason(self):
        self.stale_document()
        workspace.checkpoint(self.root, approval='page')
        with self.assertRaisesRegex(WorkspaceError, 'Give a reason'):
            workspace.decide(self.root, 'document', 'accept', '  ', by='page')
        with self.assertRaisesRegex(WorkspaceError, 'older version'):
            workspace.decide(self.root, 'document', 'approve', by='page')
        self.assertEqual(self.state()['document'], 'stale')
        workspace.decide(self.root, 'document', 'accept', 'Wording only', by='page')
        self.assertEqual(self.state()['document'], 'approved')
        decision = workspace.load(self.root)['decisions'][-1]
        self.assertEqual((decision['decision'], decision['reason'], decision['by']),
                         ('accepted-stale', 'Wording only', 'page'))
        self.assertIn('accepted as it is on the page', self.review())
        self.assertIn('> Wording only', self.review())

    def test_row_84_asking_for_changes_approves_nothing_and_opens_a_request(self):
        self.at_the_document_gate()
        with self.assertRaisesRegex(WorkspaceError, 'Say what should change'):
            workspace.decide(self.root, 'document', 'revise', by='page')
        self.assertEqual(workspace.status(self.root)['requests'], [])
        outcome = workspace.decide(self.root, 'document', 'revise', 'Shorten the opening',
                                   by='page')
        report = workspace.status(self.root)
        self.assertEqual(report['artifacts']['document'], 'draft')
        self.assertEqual(report['requests'], [{'artifact': 'document', 'kind': 'revise',
                                               'note': 'Shorten the opening',
                                               'at': outcome['request']['at']}])
        self.assertEqual(workspace.load(self.root)['events'][-1],
                         {'at': outcome['request']['at'], 'event': 'request',
                          'artifact': 'document', 'kind': 'revise', 'by': 'page'})

    def test_row_85_a_rebuild_is_a_request_whose_note_is_optional(self):
        self.at_the_document_gate()
        workspace.decide(self.root, 'document', 'rebuild', by='page')
        workspace.decide(self.root, 'document', 'rebuild', 'Start from the new research',
                         by='page')
        requests = workspace.status(self.root)['requests']
        self.assertEqual([(item['kind'], item['note']) for item in requests],
                         [('rebuild', None), ('rebuild', 'Start from the new research')])
        self.assertEqual(self.state()['document'], 'draft')
        with self.assertRaisesRegex(WorkspaceError, 'Nothing to change in brief'):
            workspace.decide(self.root, 'brief', 'rebuild', by='page')

    def test_row_86_a_request_closes_when_the_artifact_is_rebuilt(self):
        self.at_the_document_gate()
        workspace.decide(self.root, 'document', 'revise', 'Shorten the opening', by='page')
        workspace.decide(self.root, 'blueprint', 'rebuild', by='page')
        self.write('document.md', 'a hand edit\n')
        workspace.save(self.root, 'document')
        self.assertEqual(len(workspace.status(self.root)['requests']), 2)
        incoming = self.write('work/pulled.md', 'an edit pulled from elsewhere\n')
        workspace.save(self.root, 'document', source=incoming, edit=True)
        self.assertEqual(len(workspace.status(self.root)['requests']), 2)
        workspace.save(self.root, 'document', built=True)
        self.assertEqual([item['artifact'] for item in workspace.status(self.root)['requests']],
                         ['blueprint'])
        incoming = self.write('work/blueprint.md', helpers.CONTENT['blueprint'] + 'again\n')
        workspace.save(self.root, 'blueprint', source=incoming)
        self.assertEqual(workspace.status(self.root)['requests'], [])

    def test_row_87_a_request_closes_when_the_artifact_is_approved(self):
        self.at_the_document_gate()
        workspace.decide(self.root, 'document', 'revise', 'Shorten the opening', by='page')
        workspace.decide(self.root, 'document', 'approve', by='page')
        self.assertEqual(workspace.status(self.root)['requests'], [])

    def test_row_88_every_decision_clears_the_question_and_says_what_was_decided(self):
        said = {
            'approve': (None, 'The learner guide was approved on the page.'),
            'revise': ('Shorten it', 'Changes to the learner guide were asked for on the '
                                     'page: Shorten it'),
            'rebuild': (None, 'A rebuild of the learner guide was asked for on the page.'),
            'skip': ('Not needed', 'The learner guide stage was left out on the page: '
                                   'Not needed'),
        }
        first = self.root
        for decision, (note, sentence) in said.items():
            with self.subTest(decision):
                self.root = first.parent / decision
                self.root.mkdir()
                workspace.init(self.root, 'Topic')
                self.at_the_document_gate()
                outcome = workspace.decide(self.root, 'document', decision, note, by='page')
                report = workspace.status(self.root)
                self.assertEqual((report['pending_question'], report['gate']), (None, None))
                self.assertEqual(outcome['said'], sentence)
                ahead = 'Write the brief' if decision == 'approve' else sentence  # row 99
                self.assertEqual((report['next_step'], outcome['next_step']), (ahead, ahead))

    def test_row_88_a_long_note_is_whole_in_the_request_and_short_in_the_sentence(self):
        self.at_the_document_gate()
        note = 'First line.\nSecond line. ' + 'More. ' * 60
        workspace.decide(self.root, 'document', 'revise', note, by='page')
        report = workspace.status(self.root)
        self.assertEqual(report['requests'][0]['note'], note.strip())
        self.assertLess(len(report['next_step']), 280)
        self.assertNotIn('\n', report['next_step'])
        self.assertTrue(report['next_step'].endswith('…'))

    def test_row_89_every_decision_is_written_to_the_review(self):
        self.at_the_document_gate()
        self.assertFalse((self.root / 'reviews').exists())
        with mock.patch.object(workspace, 'now', return_value='2030-01-02T03:04:05Z'):
            workspace.decide(self.root, 'document', 'revise',
                             'Shorten the opening\n## Decision: approved', by='page')
        self.assertEqual(self.review(), (
            '# Reviews of document\n\n'
            '## Decision: changes asked for on the page, 2030-01-02T03:04:05Z\n\n'
            '> Shorten the opening\n> ## Decision: approved\n'))
        self.write('reviews/document.md', self.review() + '\n## Review\n\nThe second try.\n')
        workspace.decide(self.root, 'document', 'approve', by='page')
        text = self.review()
        self.assertIn('## Review\n\nThe second try.\n\n## Decision: approved on the page, ', text)
        self.assertEqual(text.count('\n## Decision: '), 2)

    def test_row_89_a_decision_in_the_conversation_is_written_too(self):
        self.at_the_document_gate(approval='chat')
        workspace.decide(self.root, 'document', 'approve')
        self.assertIn('## Decision: approved in the conversation, ', self.review())
        self.assertEqual(workspace.status(self.root)['next_step'], 'Write the brief')

    @unittest.skipUnless(hasattr(os, 'symlink'), 'needs symbolic links')
    def test_row_89_a_review_is_never_written_through_a_link(self):
        self.at_the_document_gate()
        outside = self.root.parent / 'outside'
        outside.mkdir()
        (self.root / 'reviews').symlink_to(outside, target_is_directory=True)
        before = workspace.session_path(self.root).read_text(encoding='utf-8')
        for decision, note in (('approve', None), ('revise', 'Shorter'), ('skip', 'No')):
            with self.assertRaisesRegex(WorkspaceError, 'reviews folder must be a real folder'):
                workspace.decide(self.root, 'document', decision, note, by='page')
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(workspace.session_path(self.root).read_text(encoding='utf-8'), before)
        self.assertEqual(self.state()['document'], 'draft')

    def test_row_90_skipping_on_the_page_leaves_out_the_artifacts_stage(self):
        self.at_the_document_gate()
        workspace.skip(self.root, 'yoodli', reason='Not using it', by='page')
        with self.assertRaisesRegex(WorkspaceError, 'Give a reason'):
            workspace.decide(self.root, 'document', 'skip', by='page')
        outcome = workspace.decide(self.root, 'document', 'skip', 'Deck only', by='page')
        self.assertEqual((outcome['stage'], outcome['stages']),
                         ('document', ['brief', 'deck', 'scenario']))
        self.assertEqual(self.state()['document'], 'skipped')
        self.assertEqual(workspace.load(self.root)['events'][-1]['by'], 'page')
        self.assertIn('its stage left out on the page', self.review())
        with self.assertRaisesRegex(WorkspaceError, 'Only these stages'):
            workspace.decide(self.root, 'blueprint', 'skip', 'No time', by='page')

    def test_row_91_a_stage_left_out_is_brought_back_on_the_page(self):
        self.at_the_document_gate()
        workspace.decide(self.root, 'document', 'skip', 'Deck only', by='page')
        outcome = workspace.decide(self.root, 'document', 'restore', by='page')
        self.assertIn('document', outcome['stages'])
        self.assertEqual(self.state()['document'], 'draft')
        self.assertEqual(workspace.status(self.root)['next_step'],
                         'The learner guide stage was brought back on the page.')
        workspace.decide(self.root, 'yoodli', 'skip', 'Not using it', by='page')
        workspace.decide(self.root, 'yoodli', 'restore', by='page')
        self.assertEqual(workspace.load(self.root)['settings']['stages'][-1], 'yoodli')

    def test_row_92_an_approval_is_of_the_version_that_was_read(self):
        self.at_the_document_gate()
        read = workspace.sha256_file(self.root / 'document.md')
        self.write('document.md', 'rewritten while the page was open\n')
        for decision, note in (('approve', None), ('accept', 'Fine')):
            with self.assertRaisesRegex(WorkspaceError, 'has changed since it was opened'):
                workspace.decide(self.root, 'document', decision, note, by='page', seen=read)
        self.assertEqual(self.state()['document'], 'draft')
        self.assertFalse((self.root / 'reviews').exists())
        now = workspace.sha256_file(self.root / 'document.md')
        workspace.decide(self.root, 'document', 'approve', by='page', seen=now)
        self.assertEqual(self.state()['document'], 'approved')

    def test_a_decision_names_an_artifact_of_this_training(self):
        self.at_the_document_gate()
        for target in ('poster', 'document@101', 'scenario:missing', '../document', ''):
            with self.assertRaisesRegex(WorkspaceError, 'is not an? (stage or an )?artifact'):
                workspace.decide(self.root, target, 'approve', by='page')
            with self.assertRaisesRegex(WorkspaceError, 'is not a stage or an artifact'):
                workspace.decide(self.root, target, 'skip', 'Why', by='page')
        with self.assertRaisesRegex(WorkspaceError, 'A decision is one of'):
            workspace.decide(self.root, 'document', 'publish', by='page')

    def test_a_refused_decision_changes_nothing(self):
        self.at_the_document_gate()
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        before = workspace.session_path(self.root).read_text(encoding='utf-8')
        with self.assertRaisesRegex(WorkspaceError, 'blueprint is draft'):
            workspace.decide(self.root, 'document', 'approve', by='page')
        self.assertEqual(workspace.session_path(self.root).read_text(encoding='utf-8'), before)
        self.assertFalse((self.root / 'reviews').exists())


class LevelDecisionTests(LevelCase):
    def test_a_stage_decision_is_written_to_every_level_of_that_stage(self):
        self.through('document', '101', '301')
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.decide(self.root, 'document@301', 'skip', 'Guides come later', by='page')
        state = self.state()
        self.assertEqual((state['document@101'], state['document@301']),
                         ('skipped', 'skipped'))
        for name in ('document-101', 'document-301'):
            text = (self.root / 'reviews' / f'{name}.md').read_text(encoding='utf-8')
            self.assertIn('its stage left out on the page', text)
        self.assertEqual(workspace.status(self.root)['next_step'],
                         'The learner guide stage was left out on the page: Guides come later')

    def test_a_level_artifact_is_named_in_plain_words(self):
        self.assertEqual(workspace.label('blueprint@301'), 'the level 301 blueprint')
        self.assertEqual(workspace.label('scenario:exec-cost@101'),
                         'the level 101 practice scenario "exec-cost"')
        self.assertEqual(workspace.label('yoodli:main'), 'the Yoodli scenario')
        self.assertEqual(workspace.review_file('scenario:exec-cost@101'),
                         'reviews/scenario-exec-cost-101.md')


class GateTests(PlainCase):
    """Which artifact is at the gate (matrix rows 93 and 94)."""

    def test_row_93_a_checkpoint_records_the_gate_and_no_question_clears_it(self):
        self.build('intake')
        outcome = workspace.checkpoint(self.root, gate='intake', question='Approve it?')
        self.assertEqual(outcome['gate'], 'intake')
        self.assertEqual(workspace.status(self.root)['gate'], 'intake')
        workspace.checkpoint(self.root, next_step='Still waiting')
        self.assertEqual(workspace.status(self.root)['gate'], 'intake')
        workspace.checkpoint(self.root, clear_question=True)
        report = workspace.status(self.root)
        self.assertEqual((report['gate'], report['pending_question']), (None, None))

    def test_row_94_the_gate_names_an_artifact_of_this_training(self):
        for gate in ('poster', 'blueprint@101', 'scenario:missing', 'session.json'):
            with self.assertRaisesRegex(WorkspaceError, 'cannot be at the gate'):
                workspace.checkpoint(self.root, gate=gate, stage='blueprint')
        report = workspace.status(self.root)
        self.assertEqual((report['gate'], report['stage']), (None, 'intake'))


class LevelCheckpointTests(LevelCase):
    def test_checkpoint_records_the_level_in_hand(self):
        workspace.checkpoint(self.root, stage='document', level='301')
        self.assertEqual(workspace.status(self.root)['level'], '301')
        with self.assertRaisesRegex(WorkspaceError, '101, 301'):
            workspace.checkpoint(self.root, level='201')


class MoveOnTests(PlainCase):
    """Approving moves the training on (matrix rows 99 to 104)."""

    def decided(self, *names: str) -> dict:
        """Build each named artifact and approve it as the user would, in order."""
        outcome = {}
        for name in names:
            self.build(name)
            outcome = workspace.decide(self.root, name, 'approve')
        return outcome

    def where(self) -> tuple:
        report = workspace.status(self.root)
        return report['stage'], report['level'], report['next_step']

    def test_row_99_approving_moves_the_training_to_its_next_stage(self):
        for name, stage, step in (
                ('intake', 'research-plan', 'Draft the research questions'),
                ('research-plan', 'research', 'Run the research'),
                ('research', 'blueprint', 'Draft the blueprint'),
                ('blueprint', 'document', 'Write the learner guide'),
                ('document', 'brief', 'Write the brief'),
                ('brief', 'deck', 'Hand the deck to harness-slides'),
                ('deck', 'scenario', 'Prepare the scenarios'),
                ('scenario:main', 'yoodli', 'Write the Yoodli scenarios'),
                ('yoodli:main', 'package', 'Write the index')):
            with self.subTest(name):
                outcome = self.decided(name)
                self.assertEqual(self.where(), (stage, None, step))
                self.assertEqual(outcome['next_step'], step)
                self.assertEqual(outcome['said'], workspace.sentence(
                    f'{workspace.label(name)} was approved in the conversation.'))

    def test_row_99_skipped_unavailable_and_finished_stages_are_passed_over(self):
        self.decided(*CHAIN[:-1])
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.skip(self.root, 'deck', reason='No slides')
        workspace.skip(self.root, 'scenario', reason='No scenarios yet', unavailable=True)
        self.approved('brief')
        self.assertEqual(self.where()[:2], ('document', None))
        self.decided('document')
        self.assertEqual(self.where(), ('package', None, 'Write the index'))

    def test_row_99_accepting_as_it_is_moves_on_too(self):
        self.decided(*CHAIN[:-1])
        self.build('document')
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint')
        workspace.decide(self.root, 'document', 'accept', 'Wording only')
        self.assertEqual(self.where(), ('brief', None, 'Write the brief'))

    def test_row_100_a_stage_with_more_to_approve_stays_where_it_is(self):
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        self.decided(*CHAIN, 'brief', 'deck')
        self.write('scenarios/exec-cost.md', 'scenario:exec-cost v1\n')
        outcome = self.decided('scenario:main')
        expected = ('The practice scenario was approved in the conversation. Still to do at '
                    'this stage: the practice scenario "exec-cost".')
        self.assertEqual(self.where(), ('scenario', None, expected))
        self.assertEqual(outcome['next_step'], expected)
        self.decided('scenario:exec-cost')
        self.assertEqual(self.where(), ('package', None, 'Write the index'))

    def test_row_102_approving_an_earlier_artifact_again_moves_nothing(self):
        self.decided(*CHAIN)
        self.write('document.md', 'a hand edit\n')
        outcome = workspace.decide(self.root, 'document', 'approve')
        expected = ('The learner guide was approved in the conversation. '
                    'Next: write the brief.')
        self.assertEqual(self.where(), ('brief', None, expected))
        self.assertEqual(outcome['next_step'], expected)

    def test_row_103_skipping_the_stage_the_training_is_at_moves_it_on(self):
        self.decided(*CHAIN, 'brief')
        outcome = workspace.decide(self.root, 'deck', 'skip', 'No slides')
        self.assertEqual(self.where(), ('scenario', None, 'Prepare the scenarios'))
        self.assertEqual(outcome['said'],
                         'The deck stage was left out in the conversation: No slides')
        workspace.decide(self.root, 'deck', 'restore')
        self.assertEqual(self.where(), ('scenario', None,
                                        'The deck stage was brought back in the conversation.'))
        workspace.decide(self.root, 'yoodli', 'skip', 'Not using it')
        self.assertEqual(self.where()[:2], ('scenario', None))
        self.build('scenario:main')
        workspace.decide(self.root, 'scenario:main', 'revise', 'Harder')
        workspace.decide(self.root, 'scenario:main', 'rebuild')
        self.assertEqual(self.where()[:2], ('scenario', None))

    def test_row_104_the_old_checkpoint_after_approval_is_harmless(self):
        self.decided(*CHAIN[:-1])
        self.build('document')
        workspace.checkpoint(self.root, gate='document', question='Approve the guide?',
                             next_step='Waiting for approval of document')
        workspace.decide(self.root, 'document', 'approve')
        before = workspace.status(self.root)
        workspace.checkpoint(self.root, stage='brief', next_step='Write the brief',
                             clear_question=True)
        self.assertEqual(workspace.status(self.root), before)


class LevelMoveOnTests(LevelCase):
    def decided(self, *names: str) -> None:
        for name in names:
            self.build(name)
            workspace.decide(self.root, name, 'approve')

    def where(self) -> tuple:
        report = workspace.status(self.root)
        return report['stage'], report['level'], report['next_step']

    def test_row_101_levels_move_on_from_the_blueprints_one_level_at_a_time(self):
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.skip(self.root, 'deck', reason='No slides')
        self.decided('intake', 'research-plan', 'research')
        self.assertEqual(self.where(), ('blueprint', None, 'Draft the blueprint for each level'))
        self.decided('blueprint@101')
        self.assertEqual(self.where(), (
            'blueprint', None, 'The level 101 blueprint was approved in the conversation. '
                               'Still to do at this stage: the level 301 blueprint.'))
        self.decided('blueprint@301')
        self.assertEqual(self.where(), ('document', '101', 'Write the 101 learner guide'))
        before = workspace.status(self.root)
        workspace.checkpoint(self.root, stage='document', level='101', clear_question=True,
                             next_step='Write the 101 learner guide')
        self.assertEqual(workspace.status(self.root), before, 'the old checkpoint is harmless')
        self.decided('document@101')
        self.assertEqual(self.where(), ('brief', '101', 'Write the 101 brief'))
        self.decided('brief@101')
        self.assertEqual(self.where(), ('scenario', '101', 'Prepare the 101 scenarios'))
        self.decided('scenario:main@101')
        self.assertEqual(self.where(), ('document', '301', 'Write the 301 learner guide'))
        self.decided('document@301', 'brief@301', 'scenario:main@301')
        self.assertEqual(self.where(), ('package', '301', 'Write the index'))


class AddLevelTests(LevelCase):
    """Levels are added, and a level with work in it is never dropped (rows 105 to 107)."""

    def test_row_105_setting_the_levels_never_drops_a_level_with_work_in_it(self):
        self.through('blueprint', '101')
        before = workspace.session_path(self.root).read_text(encoding='utf-8')
        with self.assertRaisesRegex(WorkspaceError, r'Level 101 has work in it '
                                    r'\(101/blueprint\.md\).*--add-level.*101/'):
            workspace.checkpoint(self.root, levels=['301'])
        self.assertEqual(workspace.session_path(self.root).read_text(encoding='utf-8'), before)
        self.assertEqual(self.state()['blueprint@101'], 'approved')

    def test_row_106_the_levels_can_be_set_before_a_level_has_work(self):
        self.through('blueprint', '101')
        workspace.checkpoint(self.root, levels=['101', '201'])
        self.assertEqual(workspace.status(self.root)['levels'], ['101', '201'])

    def test_row_107_a_level_is_added_and_the_others_are_kept(self):
        workspace.skip(self.root, 'yoodli', reason='Not using it')
        workspace.skip(self.root, 'deck', reason='No slides')
        workspace.skip(self.root, 'scenario', reason='No scenarios')
        workspace.checkpoint(self.root, stage='research')
        workspace.checkpoint(self.root, add_levels=['201'])
        report = workspace.status(self.root)
        self.assertEqual((report['levels'], report['stage']), (['101', '201', '301'], 'research'))
        self.through('brief', '101', '301')
        workspace.checkpoint(self.root, stage='package', next_step='Write the index')
        outcome = workspace.checkpoint(self.root, add_levels=['401'])
        self.assertEqual(outcome['levels'], ['101', '201', '301', '401'])
        state = self.state()
        self.assertEqual((state['blueprint@401'], state['brief@101'], state['brief@301']),
                         ('not-started', 'approved', 'approved'))
        report = workspace.status(self.root)
        self.assertEqual((report['stage'], report['level'], report['next_step']),
                         ('blueprint', '401', 'Draft the 401 blueprint'))
        workspace.checkpoint(self.root, add_levels=['401'])
        self.assertEqual(workspace.status(self.root)['levels'], ['101', '201', '301', '401'])
        with self.assertRaisesRegex(WorkspaceError, 'not both'):
            workspace.checkpoint(self.root, levels=['101'], add_levels=['201'])
        with self.assertRaisesRegex(WorkspaceError, 'Levels are chosen from'):
            workspace.checkpoint(self.root, add_levels=['501'])


class GateReviewTests(LevelCase):
    def test_row_108_the_gate_names_the_file_its_review_goes_in(self):
        self.through('blueprint', '101')
        outcome = workspace.checkpoint(self.root, gate='blueprint@101', question='Approve?')
        self.assertEqual(outcome['review'], 'reviews/blueprint-101.md')
        self.assertIsNone(workspace.checkpoint(self.root, clear_question=True)['review'])


class WhereNotToStartTests(TrainingCase):
    """Folders a training is never started in, each refused in words of its own (row 111)."""

    def test_row_111_init_refuses_the_home_folder(self):
        with mock.patch.dict(os.environ, {'HOME': str(self.root),
                                          'USERPROFILE': str(self.root)}):
            with self.assertRaisesRegex(WorkspaceError, 'your home folder') as refused:
                workspace.init(self.root, 'Topic')
        self.assertIn('make a folder for this training', str(refused.exception))
        self.assertFalse((self.root / '.training-studio').exists())

    def test_row_111_init_refuses_a_checkout_of_this_repository_by_its_skill(self):
        self.write('skills/training-studio/SKILL.md', '---\nname: training-studio\n---\n')
        (self.root / 'docs').mkdir()
        for folder in (self.root, self.root / 'docs'):
            with self.assertRaisesRegex(WorkspaceError,
                                        'a copy of the Training Studio repository'):
                workspace.init(folder, 'Topic')
        self.assertEqual(list(self.root.rglob('session.json')), [])

    def test_row_111_a_folder_beside_a_checkout_is_not_one(self):
        self.write('skills/other/SKILL.md', 'another skill\n')
        self.assertEqual(workspace.init(self.root, 'Topic')['title'], 'Topic')


class RefusalTests(PlainCase):
    """Every refusal names what puts it right (row 112)."""

    def stale_document(self) -> None:
        self.approved(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint')

    def test_row_112_a_stale_approval_names_what_changed_and_the_flag(self):
        self.stale_document()
        with self.assertRaises(WorkspaceError) as refused:
            workspace.approve(self.root, 'document')
        said = str(refused.exception)
        self.assertIn('older version of the blueprint', said)
        self.assertIn('--accept-stale --reason', said)
        self.assertEqual(self.state()['document'], 'stale')

    def test_row_112_a_changed_setting_is_named_too(self):
        self.approved(*CHAIN, 'deck')
        workspace.checkpoint(self.root, brand='Acme')
        with self.assertRaisesRegex(WorkspaceError, 'older version of the brand setting'):
            workspace.approve(self.root, 'deck')

    def test_row_112_the_page_is_not_told_about_flags(self):
        self.stale_document()
        workspace.checkpoint(self.root, approval='page')
        for decision, note in (('approve', None), ('accept', '  ')):
            with self.assertRaises(WorkspaceError) as refused:
                workspace.decide(self.root, 'document', decision, note, by='page')
            self.assertNotIn('--', str(refused.exception))
        with self.assertRaises(WorkspaceError) as refused:
            workspace.decide(self.root, 'deck', 'skip', '  ', by='page')
        self.assertEqual(str(refused.exception), 'Give a reason.')

    def test_row_112_a_missing_reason_names_reason(self):
        self.stale_document()
        with self.assertRaisesRegex(WorkspaceError, '--reason'):
            workspace.decide(self.root, 'document', 'accept')
        for unavailable in (False, True):
            with self.assertRaisesRegex(WorkspaceError, 'Give a reason: add `--reason'):
                workspace.skip(self.root, 'deck', unavailable=unavailable)

    def test_row_112_an_upstream_not_approved_is_named_as_the_next_step(self):
        self.build('intake', 'research-plan')
        with self.assertRaisesRegex(WorkspaceError, 'intake is draft. Approve intake first.'):
            workspace.approve(self.root, 'research-plan')


class WordCopyTests(PlainCase):
    """`export` makes the Word copy itself when pandoc is on the path (rows 109 and 110)."""

    def setUp(self):
        super().setUp()
        self.approved(*CHAIN)
        self.tools = self.root.parent / 'tools'
        self.tools.mkdir()
        patcher = mock.patch.dict(os.environ, {'PATH': str(self.tools)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def export(self, **options) -> dict:
        return workspace.export(self.root, 'document', convert=workspace.pandoc, **options)

    def exports(self) -> dict:
        return workspace.status(self.root)['exports']

    def test_row_109_export_makes_the_copy_with_pandoc_and_records_it(self):
        helpers.fake_pandoc(self.tools)
        made = self.export()
        self.assertEqual(made['file'], 'document.docx')
        self.assertEqual((self.root / 'document.docx').read_bytes(), b'docx of document v1\n')
        self.assertEqual(self.exports()['document'], 'current')
        (call,) = helpers.pandoc_calls(self.tools)
        self.assertIn('--sandbox', call)
        self.assertEqual(call[-1], str(self.root / 'document.md'))

    def test_row_109_export_again_after_an_edit_brings_the_copy_up_to_date(self):
        helpers.fake_pandoc(self.tools)
        self.export()
        self.write('document.md', 'edited\n')
        self.assertEqual(self.exports()['document'], 'outdated')
        self.export()
        self.assertEqual(self.exports()['document'], 'current')
        self.assertEqual((self.root / 'document.docx').read_bytes(), b'docx of edited\n')

    def test_row_110_without_pandoc_the_copy_is_unavailable_and_says_why(self):
        made = self.export()
        self.assertIn('pandoc', made['unavailable'])
        self.assertIn('not installed', made['unavailable'])
        self.assertEqual(self.exports()['document'], 'unavailable')
        self.assertFalse((self.root / 'document.docx').exists())

    def test_row_110_a_pandoc_that_fails_leaves_nothing_and_says_why_plainly(self):
        helpers.fake_pandoc(self.tools, helpers.PANDOC_FAILS)
        made = self.export()
        self.assertIn('Could not parse', made['unavailable'])
        self.assertNotIn('WARNING', made['unavailable'])
        self.assertNotIn(str(self.root), made['unavailable'])
        self.assertFalse((self.root / 'document.docx').exists())
        self.assertEqual(self.exports()['document'], 'unavailable')

    def test_row_110_a_pandoc_that_never_finishes_is_given_up_on(self):
        helpers.fake_pandoc(self.tools, helpers.PANDOC_HANGS)
        with mock.patch.object(workspace, 'PANDOC_TIMEOUT', 0.5):
            made = self.export()
        self.assertIn('did not finish', made['unavailable'])

    def test_row_110_a_pandoc_without_its_sandbox_converts_only_a_file_without_pictures(self):
        helpers.fake_pandoc(self.tools, helpers.PANDOC_WITHOUT_SANDBOX)
        self.assertEqual(self.export()['file'], 'document.docx')
        self.write('document.md', 'See ![the chart](https://example.com/chart.png).\n')
        self.assertIn('unavailable', self.export())
        self.assertEqual([('--sandbox' in call) for call in helpers.pandoc_calls(self.tools)],
                         [True, False, True])

    def test_row_110_a_copy_made_another_way_is_still_recorded(self):
        self.write('document.docx', 'made by hand')
        self.assertEqual(self.export()['file'], 'document.docx')
        self.assertEqual(self.exports()['document'], 'current')

    def test_row_110_a_copy_of_an_older_version_is_not_recorded_again(self):
        self.write('document.docx', 'made by hand')
        workspace.export(self.root, 'document')
        self.write('document.md', 'edited\n')
        self.assertIn('unavailable', self.export())
        self.assertEqual(self.exports()['document'], 'unavailable')

    def test_a_file_named_or_a_reason_given_never_runs_pandoc(self):
        helpers.fake_pandoc(self.tools)
        self.write('guide.docx', 'mine')
        self.assertEqual(self.export(file='guide.docx')['file'], 'guide.docx')
        self.assertIn('unavailable', self.export(unavailable='No Word wanted after all'))
        self.assertEqual(helpers.pandoc_calls(self.tools), [])

    def test_the_refusals_come_before_pandoc_is_run(self):
        helpers.fake_pandoc(self.tools)
        workspace.checkpoint(self.root, copies=[])
        with self.assertRaisesRegex(WorkspaceError, 'checkpoint --copies'):
            self.export()
        self.assertEqual(helpers.pandoc_calls(self.tools), [])


from runner_support import StudioCase


class FormPlanRowTests(StudioCase):
    def test_row_120(self):
        from studio_core import research_contract
        with mock.patch.object(research_contract, 'snapshot', return_value={'schema': 2, 'version': '1.0.0', 'digest': 'synthetic'}):
            root = self.start(source_scope='supplied-only')
        self.send(root, 'synthetic.md')
        self.engine.supply(root, 'done')
        from runner import pipeline
        plan = json.loads((root / pipeline.PLAN).read_text())
        self.assertEqual(len(plan['items']), 1)
        self.assertTrue(plan['items'][0]['question'].startswith('What do the supplied documents say that serves this goal: '))
        self.assertIsNone(plan['items'][0]['public_query'])
        self.assertEqual(self.workers.of('research-plan'), [])


class DeliveryRowTests(TrainingCase):
    """Row 126: a training's deck is asked once whether it is presented or read."""

    def test_row_126_delivery(self):
        session = workspace.init(self.root, 'Topic')
        self.assertEqual(session['settings']['delivery'], 'live', 'a new deck is a talk')
        # A training saved before the question was asked reads as it began: for reading.
        path = workspace.session_path(self.root)
        saved = json.loads(path.read_text())
        del saved['settings']['delivery']
        path.write_text(json.dumps(saved))
        self.assertEqual(workspace.load(self.root)['settings']['delivery'], 'reading')
        workspace.checkpoint(self.root, next_step='Go on')
        self.assertEqual(workspace.load(self.root)['settings']['delivery'], 'reading')

    def test_row_126_delivery_is_chosen_once(self):
        other = self.root / 'other'
        other.mkdir()
        self.assertEqual(workspace.init(other, 'Topic', delivery='reading')['settings']
                         ['delivery'], 'reading')
        spoken = self.root / 'spoken'
        spoken.mkdir()
        with self.assertRaisesRegex(WorkspaceError, 'Choose live or reading for the deck.'):
            workspace.init(spoken, 'Topic', delivery='spoken')
        self.assertFalse(workspace.session_path(spoken).exists())
        workspace.init(self.root, 'Topic')
        workspace.checkpoint(self.root, delivery='reading')
        self.assertEqual(workspace.load(self.root)['settings']['delivery'], 'reading')
        workspace.checkpoint(self.root, delivery='live')
        (self.root / 'deck').mkdir()
        (self.root / 'deck' / 'outline.json').write_text('{"version": 1}')
        with self.assertRaises(WorkspaceError) as refused:
            workspace.checkpoint(self.root, delivery='reading')
        self.assertEqual(str(refused.exception), 'The deck has been written for a talk. Start '
                                                 'the deck again to change it.')
        self.assertEqual(workspace.load(self.root)['settings']['delivery'], 'live')
        workspace.checkpoint(self.root, delivery='live')   # the same delivery is no change


class WalkthroughRowTests(TrainingCase):
    """Row 127: a deck is approved on its words and its look; walking through each slide's
    design is asked for."""

    def test_row_127_walkthrough(self):
        session = workspace.init(self.root, 'Topic')
        self.assertIs(session['settings']['walkthrough'], False)
        path = workspace.session_path(self.root)
        saved = json.loads(path.read_text())
        del saved['settings']['walkthrough']
        path.write_text(json.dumps(saved))
        self.assertIs(workspace.load(self.root)['settings']['walkthrough'], False)
        other = self.root / 'other'
        other.mkdir()
        self.assertIs(workspace.init(other, 'Topic', walkthrough=True)['settings']
                      ['walkthrough'], True)


class RefreshRequestTests(PlainCase):
    """Asked on the page, the research is brought up to date: its request says so."""

    def test_row_128_a_research_request_may_bring_the_evidence_up_to_date(self):
        self.approved('intake', 'research-plan')
        self.build('research')
        session = workspace.load(self.root)
        session['settings']['approval'] = 'page'
        workspace.store(self.root, session)
        outcome = workspace.decide(self.root, 'research', 'revise', None, by='page',
                                   refresh=True)
        self.assertIs(outcome['request']['refresh'], True)
        self.assertEqual(outcome['request']['note'], 'Bring the evidence up to date.')
        with self.assertRaisesRegex(WorkspaceError, 'Only the research'):
            workspace.decide(self.root, 'intake', 'revise', 'Shorter.', by='page',
                             refresh=True)


class DownstreamTests(LevelCase):
    def test_downstream_lists_what_is_built_from_research(self):
        session = workspace.load(self.root)
        self.assertEqual(workspace.downstream(self.root, session, 'research'), [])
        for name in ('blueprint@101', 'document@101', 'brief@101', 'blueprint@301', 'document@301', 'brief@301'):
            self.write(workspace.artifact(self.root, session, name)['file'], '# Synthetic document\n')
        found = workspace.downstream(self.root, workspace.load(self.root), 'research')
        self.assertEqual(found, ['blueprint@101', 'document@101', 'brief@101', 'blueprint@301', 'document@301', 'brief@301'])


class DeskCase(TrainingCase):
    """A training on the desk, decided on the page, initialised."""

    def setUp(self):
        super().setUp()
        workspace.init(self.root, 'Topic', approval='page', flow='desk')

    def page(self, *names: str) -> None:
        """Build each named artifact and mark it ready on the page, in order."""
        for name in names:
            self.build(name)
            workspace.approve(self.root, name, by='page')

    def saved(self) -> Path:
        """Another folder, holding a training made without the desk."""
        other = self.root.parent / 'saved'
        other.mkdir()
        workspace.init(other, 'Saved')
        return other

    def person(self) -> dict:
        return workspace.person_statuses(self.root, workspace.load(self.root))


class DeskWorkspaceTests(DeskCase):
    def test_a_desk_session_records_its_flow(self):
        self.assertEqual(workspace.load(self.root)['flow'], 'desk')
        self.assertTrue(workspace.on_desk(workspace.load(self.root)))
        other = self.root.parent / 'other'
        other.mkdir()
        with self.assertRaisesRegex(WorkspaceError, '^Choose a listed flow.$'):
            workspace.init(other, 'Other', flow='other')
        self.assertFalse((other / '.training-studio').exists())
        session = workspace.load(self.saved())
        self.assertNotIn('flow', session)
        self.assertFalse(workspace.on_desk(session))

    def test_row_139_a_desk_acceptance_is_not_the_person_s(self):
        self.page('intake', 'research-plan', 'research')
        self.build('blueprint')
        workspace.accept_desk(self.root, 'blueprint')
        self.assertEqual(self.state()['blueprint'], 'approved')
        self.assertEqual(self.person()['blueprint'], 'draft')
        self.assertEqual(self.person()['intake'], 'approved')
        session = workspace.load(self.root)
        self.assertEqual(session['artifacts']['blueprint']['approved']['by'], 'desk')
        event = session['events'][-1]
        self.assertEqual((event['event'], event['artifact'], event['by']),
                         ('continued-on-the-desk', 'blueprint', 'desk'))
        self.assertEqual(session['stage'], 'document')
        with self.assertRaisesRegex(WorkspaceError, '^This training is not on the desk.$'):
            workspace.accept_desk(self.saved(), 'blueprint')

    def test_a_desk_acceptance_refuses_intake_and_a_changed_file(self):
        self.build('intake')
        with self.assertRaises(WorkspaceError):
            workspace.accept_desk(self.root, 'intake')
        workspace.approve(self.root, 'intake', by='page')
        self.page('research-plan', 'research')
        self.build('blueprint')
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        with self.assertRaisesRegex(WorkspaceError, '^This document changed after its checks. '
                                    'Review it before continuing.$'):
            workspace.accept_desk(self.root, 'blueprint')
        self.assertEqual(self.state()['blueprint'], 'draft')

    def test_a_desk_ready_mark_reads_as_the_person_s(self):
        self.page('intake', 'research-plan', 'research')
        self.build('blueprint')
        workspace.accept_desk(self.root, 'blueprint')
        session = workspace.load(self.root)
        session['desk_ready'] = {
            'blueprint': session['artifacts']['blueprint']['approved']['sha256']}
        workspace.store(self.root, session)
        self.assertEqual(self.person()['blueprint'], 'approved')

    def test_a_saved_training_s_person_statuses_are_its_statuses(self):
        other = self.saved()
        session = workspace.load(other)
        self.assertEqual(workspace.person_statuses(other, session),
                         workspace.statuses(other, session))

    def test_a_save_records_how_it_was_made(self):
        self.build('intake', 'research-plan', 'research', 'blueprint')
        source = self.write('incoming/document.md', '# Rewritten\n')
        workspace.save(self.root, 'document', source=source, edit=True, via='rewrite',
                       session_token='ab12')
        event = [event for event in workspace.load(self.root)['events']
                 if event['event'] == 'save'][-1]
        self.assertEqual((event['artifact'], event['via'], event['session']),
                         ('document', 'rewrite', 'ab12'))
        before = (self.root / 'document.md').read_bytes()
        record = workspace.session_path(self.root).read_bytes()
        other = self.write('incoming/typed.md', '# Typed\n')
        with self.assertRaisesRegex(WorkspaceError, '^Choose a listed kind of change.$'):
            workspace.save(self.root, 'document', source=other, edit=True, via='typed')
        self.assertEqual((self.root / 'document.md').read_bytes(), before)
        self.assertEqual(workspace.session_path(self.root).read_bytes(), record)

    def test_a_save_without_via_logs_as_before(self):
        self.build('intake')
        event = workspace.load(self.root)['events'][-1]
        self.assertEqual(event['event'], 'save')
        self.assertNotIn('via', event)
        self.assertNotIn('session', event)

    def test_row_146_keep_as_it_is_takes_the_new_inputs(self):
        import checks
        self.page(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        self.assertEqual(self.state()['document'], 'stale')
        outcome = workspace.keep_as_is(self.root, 'document')
        self.assertEqual(outcome, {'artifact': 'document', 'status': 'approved'})
        self.assertEqual(self.person()['document'], 'approved')
        session = workspace.load(self.root)
        decision = session['decisions'][-1]
        self.assertEqual((decision['artifact'], decision['decision'], decision['reason'],
                          decision['by']),
                         ('document', 'kept-as-is', 'Kept on the desk.', 'page'))
        self.assertEqual(decision['to'],
                         {'blueprint': workspace.sha256_file(self.root / 'blueprint.md')})
        self.assertEqual(session['artifacts']['document']['built_from'], decision['to'])
        self.assertEqual(session['events'][-1]['event'], 'kept-as-is')
        artifacts = [{'name': name, 'stage': workspace.artifact(self.root, session, name)['stage'],
                      'status': status} for name, status in self.state().items()]
        found = checks.readiness(artifacts, {}, [], [], {}, [], decisions=session['decisions'])
        self.assertIn('document was kept as it was after its inputs changed: Kept on the desk.',
                      found['limitations'])

    def test_keeping_a_desk_accepted_material_accepts_it_on_the_desk(self):
        self.page('intake', 'research-plan', 'research', 'blueprint')
        self.build('document')
        workspace.accept_desk(self.root, 'document')
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint', by='page')
        self.assertEqual(self.state()['document'], 'stale')
        workspace.keep_as_is(self.root, 'document', reason='Only a heading moved.')
        session = workspace.load(self.root)
        self.assertEqual(session['artifacts']['document']['approved']['by'], 'desk')
        self.assertEqual(session['decisions'][-1]['reason'], 'Only a heading moved.')
        self.assertEqual((self.state()['document'], self.person()['document']),
                         ('approved', 'draft'))

    def test_keep_as_it_is_waits_for_a_held_input(self):
        self.page(*CHAIN)
        self.write('.harness-research/research-report.md', 'research v2\n')
        self.assertEqual(self.state()['blueprint'], 'stale')
        self.assertEqual(workspace.label('blueprint'), 'the blueprint')
        with self.assertRaisesRegex(WorkspaceError, '^Update or keep the blueprint first.$'):
            workspace.keep_as_is(self.root, 'document')
        self.assertEqual(workspace.load(self.root)['decisions'], [])

    def test_keep_as_it_is_refuses_an_older_view(self):
        self.page(*CHAIN)
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        with self.assertRaisesRegex(WorkspaceError, 'has changed since it was opened. '
                                    'Read the new version before deciding.$'):
            workspace.keep_as_is(self.root, 'document', seen='0' * 64)
        self.assertEqual(self.state()['document'], 'stale')
        workspace.keep_as_is(self.root, 'document',
                             seen=workspace.sha256_file(self.root / 'document.md'))
        self.assertEqual(self.state()['document'], 'approved')

    def test_keep_as_it_is_is_only_on_the_desk(self):
        with self.assertRaisesRegex(WorkspaceError, '^This training is not on the desk.$'):
            workspace.keep_as_is(self.saved(), 'document')

    def test_keep_as_it_is_refuses_what_is_up_to_date(self):
        self.page(*CHAIN)
        before = workspace.session_path(self.root).read_bytes()
        with self.assertRaisesRegex(WorkspaceError, '^This is up to date.$'):
            workspace.keep_as_is(self.root, 'document')
        self.assertEqual(workspace.session_path(self.root).read_bytes(), before)
        self.assertEqual(workspace.load(self.root)['decisions'], [])

    def test_keep_as_it_is_says_plainly_there_is_nothing_to_keep(self):
        self.page('intake', 'research-plan', 'research', 'blueprint')
        for name, said in (('document', 'The learner guide'),
                           ('scenario:extra', 'The practice scenario "extra"')):
            with self.subTest(name=name), self.assertRaisesRegex(
                    WorkspaceError, f'^{said} has nothing to keep yet.$'):
                workspace.keep_as_is(self.root, name)

    def test_keeping_on_the_desk_moves_the_stage_on(self):
        self.page('intake', 'research-plan', 'research', 'blueprint')
        self.build('document')
        self.write('blueprint.md', helpers.CONTENT['blueprint'] + 'edited\n')
        workspace.approve(self.root, 'blueprint', by='page')
        workspace.checkpoint(self.root, stage='document')
        self.assertEqual((self.state()['document'], workspace.load(self.root)['stage']),
                         ('stale', 'document'))
        workspace.keep_as_is(self.root, 'document')
        self.assertEqual(workspace.load(self.root)['artifacts']['document']['approved']['by'],
                         'desk')
        self.assertNotEqual(workspace.load(self.root)['stage'], 'document',
                            'kept on the desk, the stage moves on as accept_desk does')


BLUEPRINT = (helpers.EXAMPLES / 'blueprint.md').read_text(encoding='utf-8')
MAIN_LINE = next(line for line in BLUEPRINT.splitlines() if line.startswith('- main:'))
OTHER_LINE = '- exec-cost: roleplay. Objectives: O1. A finance lead who asks what a restart costs.'


class PracticePlanTests(DeskCase):
    """A desk run's scenario is made from its line in the blueprint's practice plan."""

    def plan(self, root: Path, main: str = MAIN_LINE, other: str = OTHER_LINE) -> None:
        text = BLUEPRINT.replace(MAIN_LINE, f'{main}\n{other}')
        (root / 'blueprint.md').write_text(text, encoding='utf-8')

    def walk(self, root: Path) -> list[str]:
        """Save the main scenario under the plan, then change another scenario's line, then
        the main one's objectives; the scenario's status after each."""
        self.plan(root)
        (root / 'scenario.md').write_text('# Scenario: main\n', encoding='utf-8')
        workspace.save(root, 'scenario:main')
        seen = [workspace.statuses(root, workspace.load(root))['scenario:main']]
        self.plan(root, other=OTHER_LINE.replace('Objectives: O1.', 'Objectives: O1, O2.'))
        seen.append(workspace.statuses(root, workspace.load(root))['scenario:main'])
        self.plan(root, main=MAIN_LINE.replace('O1, O2, O3', 'O1, O2'))
        seen.append(workspace.statuses(root, workspace.load(root))['scenario:main'])
        return seen

    def test_row_158_a_desk_scenario_knows_its_practice_plan(self):
        session = workspace.load(self.root)
        self.assertIs(session['practice_inputs'], True)
        self.assertEqual(workspace.artifact(self.root, session, 'scenario:main')['extras'],
                         ('practice',))
        self.assertEqual(self.walk(self.root), ['draft', 'draft', 'stale'])
        built = workspace.load(self.root)['artifacts']['scenario:main']['built_from']
        self.assertEqual(built, {'practice': hashlib.sha256(MAIN_LINE.encode()).hexdigest()})
        self.assertEqual(workspace.input_label('practice'), 'the practice plan')

    def test_a_saved_training_s_scenario_has_no_inputs(self):
        other = self.saved()
        session = workspace.load(other)
        self.assertNotIn('practice_inputs', session)
        self.assertEqual(workspace.artifact(other, session, 'scenario:main')['extras'], ())
        self.assertEqual(self.walk(other), ['draft', 'draft', 'draft'])
        self.assertEqual(workspace.load(other)['artifacts']['scenario:main']['built_from'], {})

    def test_a_scenario_with_no_line_in_the_plan_is_made_from_none(self):
        self.plan(self.root)
        self.write('scenarios/unplanned.md', '# Scenario: unplanned\n')
        session = workspace.load(self.root)
        self.assertEqual(workspace.inputs(self.root, session, 'scenario:unplanned'),
                         {'practice': 'none'})

    def test_the_practice_line_is_found_by_its_id(self):
        self.assertTrue(MAIN_LINE.startswith('- main: roleplay.'))
        self.assertEqual(workspace.practice_line(BLUEPRINT, 'main'), MAIN_LINE)
        self.assertIsNone(workspace.practice_line(BLUEPRINT, 'other'))
        self.assertIsNone(workspace.practice_line(BLUEPRINT.replace('## Practice plan',
                                                                    '## Other plan'), 'main'))
        indented = BLUEPRINT.replace(MAIN_LINE, f'  {MAIN_LINE}  ')
        self.assertEqual(workspace.practice_line(indented, 'main'), MAIN_LINE)
