"""source_intake: a folder or a spreadsheet as ordinary uploads, over disposable folders.

Every folder and workbook is synthetic and made in a temporary folder; no Google Drive
folder is read, no network is used and no assistant or provider job is started.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import marketing_studio  # noqa: F401  puts the core on the import path
from studio_core import source_folders, source_intake
import xlsx_fixture

ACCEPTS = {'.md', '.txt', '.pdf', '.docx'}


class FolderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        env = mock.patch.dict(os.environ, {'HOME': str(self.base / 'home')})
        env.start()
        self.addCleanup(env.stop)
        self.folder = self.base / 'Compete'
        (self.folder / 'Battlecards').mkdir(parents=True)
        (self.folder / 'notes.md').write_text('# Notes\n\nSynthetic notes for a fictional product.\n')
        (self.folder / 'Battlecards/card.txt').write_text('A fictional battlecard.\n')
        (self.folder / 'Battlecards/Pipeline.xlsx').write_bytes(xlsx_fixture.workbook(xlsx_fixture.SAMPLE))
        (self.folder / 'picture.png').write_bytes(b'\x89PNG\r\n\x1a\nnot really')
        (self.folder / '.hidden.md').write_text('# Hidden\n')

    def test_a_local_folder_becomes_uploads_with_a_plain_report(self):
        found = source_intake.take(str(self.folder), local=True, accepts=ACCEPTS, room=10, spare=10_000_000, taken=('brief.md',))
        self.assertEqual(sorted(found['uploads']), ['Battlecards - Pipeline.xlsx.md', 'Battlecards - card.txt', 'notes.md'])
        self.assertEqual(found['uploads']['notes.md'], (self.folder / 'notes.md').read_bytes())
        # The workbook is read with xlsx_sheets: every sheet under its name.
        self.assertEqual(found['uploads']['Battlecards - Pipeline.xlsx.md'].decode(), xlsx_fixture.SAMPLE_TEXT)
        self.assertEqual({row['name']: row['from'] for row in found['documents']},
                         {'Battlecards - Pipeline.xlsx.md': 'Battlecards/Pipeline.xlsx',
                          'Battlecards - card.txt': 'Battlecards/card.txt', 'notes.md': 'notes.md'})
        self.assertEqual([(row['name'], row['code']) for row in found['skipped']], [('picture.png', 'unsupported')])
        self.assertEqual(found['said'], 'Added 3 documents from “Compete”; 1 was not added. '
                         'Not added: 1 not a type that can be read. 1 hidden file or folder was not looked at.')
        self.assertIsNone(found['next'])
        self.assertEqual(found['report']['added'], 3)

    def test_room_space_and_names_already_taken_are_kept_to(self):
        found = source_intake.take(str(self.folder), local=True, accepts=ACCEPTS, room=1, spare=10_000_000, taken=('NOTES.md',))
        self.assertEqual(len(found['uploads']), 1)
        self.assertTrue(all(name.casefold() != 'notes.md' for name in found['uploads']), found['uploads'])
        self.assertIn('over-limit', {row['code'] for row in found['skipped']})
        self.assertEqual(found['next'], 'Give a smaller folder for the rest.')
        tight = source_intake.take(str(self.folder), local=True, accepts=ACCEPTS, room=10, spare=30)
        self.assertEqual(list(tight['uploads']), ['Battlecards - card.txt'])
        self.assertIn('the space left', ' '.join(row['reason'] for row in tight['skipped']))

    def test_a_folder_on_this_computer_is_read_only_for_a_person_at_this_computer(self):
        with mock.patch.object(source_intake.research_sources.Sources, 'add_folder',
                               side_effect=AssertionError('read')):
            with self.assertRaisesRegex(ValueError, 'only on this computer'):
                source_intake.take(str(self.folder), local=False, accepts=ACCEPTS, room=10, spare=10_000_000)
            (self.base / 'home/Documents').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'only on this computer'):
                source_intake.take('~/Documents', local=False, accepts=ACCEPTS, room=10, spare=10_000_000)
        # An uploaded file is the person's own, from wherever they are.
        found = source_intake.take(local=False, given={'name': 'notes.md', 'data': b'# Notes\n'},
                                   accepts=ACCEPTS, room=5, spare=100)
        self.assertEqual(found['uploads'], {'notes.md': b'# Notes\n'})
        # The caller must say which it is.
        with self.assertRaises(TypeError):
            source_intake.take(str(self.folder), accepts=ACCEPTS, room=10, spare=10_000_000)
        with self.assertRaises(ValueError):
            source_intake.take(str(self.folder), local='yes', accepts=ACCEPTS, room=10, spare=10_000_000)

    def test_a_path_given_from_afar_is_refused_without_looking_whether_it_is_there(self):
        # One sentence for a folder that is here, one that is not, a part of a path and
        # another person's home, and nothing on this computer is looked at to say it.
        looked = AssertionError('looked at this computer')
        with mock.patch.object(source_folders.Path, 'is_dir', side_effect=looked), \
                mock.patch.object(source_folders.Path, 'expanduser', side_effect=looked):
            for given in (str(self.folder), str(self.base / 'missing'), 'Compete/Battlecards',
                          '~nobody-here/Documents', f'"{self.folder}"'):
                with self.subTest(given=given), self.assertRaises(ValueError) as refused:
                    source_intake.take(given, local=False, accepts=ACCEPTS, room=10, spare=10_000_000)
                self.assertEqual(str(refused.exception), source_intake.REMOTE)
        # A link that is not a Google Drive folder is still told what a link must be.
        with self.assertRaisesRegex(ValueError, 'starts with https://drive.google.com/drive/folders/'):
            source_intake.take('https://example.invalid/folder', local=False, accepts=ACCEPTS,
                               room=10, spare=10_000_000)
        # At this computer a folder that is not there is still said to be missing.
        with self.assertRaisesRegex(ValueError, 'was not found on this computer'):
            source_intake.take(str(self.base / 'missing'), local=True, accepts=ACCEPTS,
                               room=10, spare=10_000_000)

    def test_the_draft_made_in_a_store_the_caller_gave_is_removed(self):
        sources = source_intake.research_sources.Sources(self.base / 'store')
        found = source_intake.take(str(self.folder), local=True, accepts=ACCEPTS, room=10, spare=10_000_000,
                                   store=sources)
        self.assertEqual(len(found['uploads']), 3)
        left = [path.name for path in (self.base / 'store').iterdir() if path.is_dir()]
        self.assertEqual(left, [], 'no source draft outlives the call')

    def test_what_was_given_is_refused_with_a_sentence(self):
        for given in ('relative/folder', str(self.base / 'missing'), 'https://example.invalid/folders/x', ''):
            with self.subTest(given=given), self.assertRaises(ValueError):
                source_intake.take(given, local=True, accepts=ACCEPTS, room=10, spare=10_000_000)


class FileTests(unittest.TestCase):
    def test_a_workbook_is_read_as_text_and_a_taken_type_passes_as_it_is(self):
        book = xlsx_fixture.workbook(xlsx_fixture.SAMPLE)
        found = source_intake.take(local=True, given={'name': 'Pipeline.xlsx', 'data': book}, accepts=ACCEPTS, room=5, spare=1_000_000)
        self.assertEqual(found['uploads'], {'Pipeline.xlsx.md': xlsx_fixture.SAMPLE_TEXT.encode()})
        self.assertEqual(found['said'], 'Added “Pipeline.xlsx”. It was read as text.')
        plain = source_intake.take(local=True, given={'name': 'notes.md', 'data': b'# Notes\n'}, accepts=ACCEPTS, room=5, spare=100)
        self.assertEqual(plain['uploads'], {'notes.md': b'# Notes\n'})
        # A studio that keeps workbooks as files is given the workbook itself.
        kept = source_intake.take(local=True, given={'name': 'Pipeline.xlsx', 'data': book}, accepts={'.xlsx'}, room=5, spare=1_000_000)
        self.assertEqual(kept['uploads'], {'Pipeline.xlsx': book})

    def test_what_cannot_be_taken_is_said_and_a_damaged_workbook_is_refused(self):
        left = source_intake.take(local=True, given={'name': 'photo.png', 'data': b'png'}, accepts=ACCEPTS, room=5, spare=100)
        self.assertEqual((left['uploads'], left['skipped'][0]['code']), ({}, 'unsupported'))
        self.assertTrue(left['said'].startswith('“photo.png” was not added. Not a type that can be read.'))
        full = source_intake.take(local=True, given={'name': 'notes.md', 'data': b'# Notes\n'}, accepts=ACCEPTS, room=0, spare=100)
        self.assertEqual(full['skipped'][0]['code'], 'over-limit')
        with self.assertRaises(ValueError):
            source_intake.take(local=True, given={'name': 'broken.xlsx', 'data': b'PK not a workbook'}, accepts=ACCEPTS, room=5, spare=100)
        with self.assertRaises(ValueError):
            source_intake.take(local=True, given={'name': 'empty.md', 'data': b''}, accepts=ACCEPTS, room=5, spare=100)

    def test_names_are_plain_and_never_repeat(self):
        used = {'notes.md'}
        self.assertEqual(source_intake.flat('a/b/notes.md', set()), 'a - b - notes.md')
        self.assertEqual(source_intake.flat('notes.md', used), 'notes (2).md')
        self.assertEqual(source_intake.flat('x:\u202ey/.secret.md', set()), 'x-y - secret.md')
        self.assertLessEqual(len(source_intake.flat('/'.join(['folder' * 5] * 10) + '/end.md', set(), 40)), 40)


if __name__ == '__main__':
    unittest.main()
