"""Showing the home list, the desk and the activity poll does not read, hash and validate
every saved byte again; a change on disk is still noticed, and every decision reads in full.

Work is counted (bytes read and hashed, validations, source reads), never timed.
"""
import hashlib
import os
import time
from unittest import mock

from helpers import Isolated
import test_desk_engine as fixtures
from runner import server, sources, workspace
from runner.contracts import Invalid
from runner.engine import Engine
from runner.workspace import Store

SHOWN = ('/api/projects', '/api/desk', '/api/activity')


class Work:
    """Counts what a request does while it is open."""
    def __enter__(self):
        self.hashed = self.hashed_bytes = self.validated = self.read = self.read_bytes = self.sources = 0
        sha, validate, contents, source = hashlib.sha256, workspace.validate_project, workspace._contents, sources.read

        def counted_sha(data=b'', **options):
            self.hashed += 1
            self.hashed_bytes += len(data)
            return sha(data, **options)

        def counted_validate(project):
            self.validated += 1
            return validate(project)

        def counted_contents(stream, limit):
            raw = contents(stream, limit)
            self.read += 1
            self.read_bytes += len(raw)
            return raw

        def counted_source(*given):
            self.sources += 1
            return source(*given)
        self.patches = [mock.patch.object(hashlib, 'sha256', counted_sha),
                        mock.patch.object(workspace, 'validate_project', counted_validate),
                        mock.patch.object(workspace, '_contents', counted_contents),
                        mock.patch.object(sources, 'read', counted_source)]
        for patch in self.patches:
            patch.start()
        return self

    def __exit__(self, *failure):
        for patch in self.patches:
            patch.stop()


def rewrite(path, raw, *, replace=False):
    """Change a saved file behind the store's back, hiding what can be hidden: the same size
    and the same modification time, in place (the same file) or as a replacement file."""
    before = path.stat()
    assert len(raw) == before.st_size
    if replace:
        other = path.with_name(path.name + '.swap')
        other.write_bytes(raw)
        os.chmod(other, 0o600)
        os.replace(other, path)
    else:
        os.chmod(path, 0o600)
        with open(path, 'r+b') as stream:
            stream.write(raw)
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


class KeptReadsTests(Isolated):
    def setUp(self):
        super().setUp()
        fixtures.setup_desk(self)
        manifest = self.engine.preview(self.ident, expected_revision=self.revision())
        self.engine.manual_review(self.ident, manifest['id'], ['Inspected the actual page and its reading order.'],
                                  expected_revision=self.revision())
        self.engine.check(self.ident, expected_revision=self.revision())
        self.later(10)
        self.page = server.Page(0, self.store, self.engine)

    def later(self, seconds):
        """Every saved file was last changed at least `seconds` before it is read."""
        patch = mock.patch.object(workspace, '_now_ns', lambda: time.time_ns() + seconds * 1_000_000_000)
        patch.start()
        self.addCleanup(patch.stop)

    def revision(self):
        return self.store.read(self.ident)['revision']

    def approve(self):
        return self.engine.approve_and_export(self.ident, expected_revision=self.revision())

    def cold(self):
        """A page over a store that has kept nothing."""
        store = Store(self.store.root, self.store.owner)
        return server.Page(0, store, Engine(store, renderer=self.renderer))

    def shown(self, page, path):
        try:
            return page.read(path, lambda name: {'id': self.ident}[name])
        except Invalid as failure:
            return 'refused: ' + str(failure)

    def current_file(self):
        pointer = workspace._json(self.store.root, f'projects/{self.ident}/current.json', 10_000)
        return self.store.root / f"projects/{self.ident}/versions/{pointer['revision']}-{pointer['sha256']}.json"

    def source_file(self, key='file'):
        return self.store.root / 'projects' / self.ident / self.store.read(self.ident)['sources'][0][key]

    def test_every_shown_answer_is_the_one_a_cold_store_gives(self):
        self.approve()
        for path in SHOWN:
            with self.subTest(path=path):
                first, again, cold = self.shown(self.page, path), self.shown(self.page, path), self.shown(self.cold(), path)
                self.assertNotIsInstance(cold, str)
                self.assertEqual(first, cold)
                self.assertEqual(again, cold)
        desk = self.engine.inspect(self.ident)
        self.assertTrue(any(d['approved_current'] for d in desk['deliveries']))
        self.assertEqual(desk['history'], Engine(self.cold().store).inspect(self.ident)['history'])
        # What a caller is handed is its own: changing it changes nothing that is kept.
        desk['project']['brief']['title'] = 'Changed by a caller'
        desk['deliveries'][0]['files'].clear()
        self.assertEqual(self.shown(self.page, '/api/desk'), self.shown(self.cold(), '/api/desk'))

    def test_showing_again_reads_hashes_and_validates_less(self):
        self.approve()
        for path in SHOWN:
            with self.subTest(path=path):
                with Work() as cold:
                    self.shown(self.cold(), path)
                self.shown(self.page, path)
                with Work() as warm:
                    self.shown(self.page, path)
                self.assertGreater(cold.validated, 0)
                self.assertEqual(warm.validated, 0)          # no saved revision is validated again
                self.assertLess(warm.read_bytes, cold.read_bytes)
                self.assertLess(warm.hashed_bytes, cold.hashed_bytes)
                self.assertLess(warm.read, cold.read)
                if path == '/api/desk':
                    self.assertEqual((cold.sources, warm.sources), (1, 0))   # sources: by stat alone
                if path == '/api/activity':
                    self.assertEqual(warm.hashed, 0)
                    # The pointer and the workspace marker are always read; the revision is not.
                    self.assertEqual(warm.read, 2)

    def test_a_file_changed_under_two_seconds_before_it_was_read_is_not_kept(self):
        changed = max(self.current_file().stat().st_mtime_ns, self.current_file().stat().st_ctime_ns)
        store = Store(self.store.root, self.store.owner)
        with mock.patch.object(workspace, '_now_ns', lambda: changed + workspace.SETTLED_NS - 1):
            for _ in range(2):
                with Work() as work:
                    store.read(self.ident, glance=True)
                self.assertEqual(work.validated, 1)
        with mock.patch.object(workspace, '_now_ns', lambda: changed + workspace.SETTLED_NS):
            counts = []
            for _ in range(2):
                with Work() as work:
                    store.read(self.ident, glance=True)
                counts.append(work.validated)
        self.assertEqual(counts, [1, 0])

    def test_reading_without_a_glance_or_under_the_lock_verifies_every_byte(self):
        size = self.current_file().stat().st_size
        self.store.read(self.ident, glance=True)
        for read in (lambda: self.store.read(self.ident), self.locked_read):
            with Work() as work:
                read()
            self.assertEqual(work.validated, 1)
            self.assertGreaterEqual(work.hashed_bytes, size)
            self.assertGreaterEqual(work.read_bytes, size)

    def locked_read(self):
        with self.store.locked():
            return self.store.read(self.ident, glance=True)

    def test_a_revision_changed_behind_what_is_kept_is_noticed(self):
        self.approve()
        path = self.current_file()
        original = path.read_bytes()
        saved = path.stat()
        tampered = original.replace(b'Restart one instance', b'Restart ten instance')
        self.assertEqual(len(tampered), len(original))
        self.assertNotEqual(tampered, original)
        before = {route: self.shown(self.page, route) for route in SHOWN}
        for label, change in (('edited in place', lambda: rewrite(path, tampered)),
                              ('replaced', lambda: rewrite(path, tampered, replace=True)),
                              ('deleted', path.unlink)):
            for route in SHOWN:
                self.shown(self.page, route)        # kept
            change()
            for route in SHOWN:
                with self.subTest(change=label, route=route):
                    seen = self.shown(self.page, route)
                    self.assertEqual(seen, self.shown(self.cold(), route))
                    self.assertNotEqual(seen, before[route])
            self.assertIn('problem', self.store.listing()[0])
            with self.assertRaises(Invalid):
                self.engine.inspect(self.ident)
            path.write_bytes(original)
            # History displays the revision file's mtime. Restore that input too,
            # even when the test crossed a whole second or recreated the file.
            os.utime(path, ns=(saved.st_atime_ns, saved.st_mtime_ns))
            for route in SHOWN:
                self.assertEqual(self.shown(self.page, route), before[route])

    def test_an_earlier_revision_or_a_manifest_changed_behind_what_is_kept_is_noticed(self):
        self.approve()
        folder = self.store.root / 'projects' / self.ident
        earlier = next(folder.glob('versions/3-*.json'))
        manifest = next(p for p in folder.glob('exports/e_*/manifest.json') if b'"draft":false' in p.read_bytes())
        for path, old, new in ((earlier, b'One instance restarts', b'Ten instance restarts'),
                               (manifest, b'"draft":false', b'"draft":true ')):
            original = path.read_bytes()
            self.assertIn(old, original)
            before = self.shown(self.page, '/api/desk')
            self.assertEqual(before, self.shown(self.page, '/api/desk'))
            for replace in (False, True):
                rewrite(path, original.replace(old, new), replace=replace)
                with self.subTest(path=path.name, replace=replace):
                    seen = self.shown(self.page, '/api/desk')
                    self.assertEqual(seen, self.shown(self.cold(), '/api/desk'))
                    self.assertNotEqual(seen, before)
                    self.assertEqual(self.shown(self.page, '/api/projects'), self.shown(self.cold(), '/api/projects'))
                rewrite(path, original, replace=replace)
                self.assertEqual(self.shown(self.page, '/api/desk'), before)

    def test_a_source_changed_behind_what_is_kept_is_noticed(self):
        self.approve()
        approved = lambda: [d['approved_current'] for d in self.engine.inspect(self.ident)['deliveries'] if not d['draft']]
        for key in ('file', 'normalized_file'):
            path = self.source_file(key)
            original = path.read_bytes()
            tampered = original.replace(b'One', b'Ten')
            for label, change in (('edited in place', lambda: rewrite(path, tampered)),
                                  ('replaced', lambda: rewrite(path, tampered, replace=True)),
                                  ('deleted', path.unlink)):
                self.assertEqual(approved(), [True])
                with Work() as work:
                    self.assertEqual(approved(), [True])
                self.assertEqual(work.sources, 0)       # looked at by stat alone
                change()
                with self.subTest(file=key, change=label):
                    self.assertEqual(approved(), [False])
                    self.assertEqual(self.shown(self.page, '/api/desk'), self.shown(self.cold(), '/api/desk'))
                path.write_bytes(original)

    def kept_stale(self, path, tampered):
        """The worst case: the file changes and what was kept still answers for it, as if
        the change had left no trace in the file's signature."""
        name = path.relative_to(self.store.root).as_posix()
        entry = self.store._kept._entries[name]
        rewrite(path, tampered)
        self.store._kept.put(name, self.store.signatures([name])[0], entry[1], entry[2])

    def test_check_approve_and_export_refuse_a_tampered_revision_whatever_is_kept(self):
        path = self.current_file()
        original = path.read_bytes()
        tampered = original.replace(b'Restart one instance', b'Restart ten instance')
        revision = self.revision()
        self.shown(self.page, '/api/desk')
        self.kept_stale(path, tampered)
        # A glance is answered from what was kept; nothing that decides is.
        self.assertEqual(self.store.read(self.ident, glance=True)['brief']['title'], 'Restart one instance')
        for decide in (lambda: self.engine.check(self.ident, expected_revision=revision),
                       lambda: self.engine.approve(self.ident, expected_revision=revision),
                       lambda: self.engine.preview(self.ident, expected_revision=revision),
                       lambda: self.store.read(self.ident)):
            with self.assertRaisesRegex(Invalid, 'changed unexpectedly'):
                decide()
        path.write_bytes(original)
        approved = self.approve()
        self.assertIsNone(approved['problem'])
        path = self.current_file()
        original = path.read_bytes()
        self.shown(self.page, '/api/desk')
        self.kept_stale(path, original.replace(b'Restart one instance', b'Restart ten instance'))
        with self.assertRaisesRegex(Invalid, 'changed unexpectedly'):
            self.engine.preview(self.ident, expected_revision=approved['revision'], draft=False)

    def test_check_approve_and_export_refuse_a_tampered_source_whatever_is_kept(self):
        path = self.source_file()
        original = path.read_bytes()
        tampered = original.replace(b'One', b'Ten')
        project = self.store.read(self.ident)
        source = project['sources'][0]
        names = [f'projects/{self.ident}/{source[key]}' for key in ('file', 'normalized_file')]

        def tamper():
            """Change the source and leave it remembered as verified."""
            sources.unchanged(self.store, self.store.read(self.ident), source)
            rewrite(path, tampered)
            self.store._kept.put(('source', self.ident, workspace.digest(source)), self.store.signatures(names), None, True)
            sources.unchanged(self.store, self.store.read(self.ident), source)     # a glance is taken in

        tamper()
        with self.assertRaisesRegex(Invalid, 'original source no longer matches'):
            self.engine.approve(self.ident, expected_revision=self.revision())
        with self.store.locked(), self.assertRaisesRegex(Invalid, 'original source no longer matches'):
            sources.unchanged(self.store, project, source)      # under the lock: every byte
        checked = self.engine.check(self.ident, expected_revision=self.revision())
        self.assertEqual(next(c for c in checked['checks'] if c['kind'] == 'facts')['status'], 'failed')
        path.write_bytes(original)
        self.engine.check(self.ident, expected_revision=self.revision())
        approved = self.engine.approve(self.ident, expected_revision=self.revision())
        tamper()
        with self.assertRaisesRegex(Invalid, 'original source no longer matches'):
            self.engine.preview(self.ident, expected_revision=approved['revision'], draft=False)
        # Deliveries read for a decision (Google delivery, the Document Library, sharing) too.
        self.assertFalse(any(d['approved_current'] for d in self.engine.deliveries(self.ident)))
        path.write_bytes(original)
        manifest = self.engine.preview(self.ident, expected_revision=approved['revision'], draft=False)
        self.assertFalse(manifest['draft'])

    def test_what_is_kept_is_bounded(self):
        kept = workspace._Kept(limit=1000)
        for index in range(10):
            kept.put(index, ('s', index), b'x' * 300, True)
        self.assertEqual(sorted(kept._entries), [7, 8, 9])
        self.assertIsNotNone(kept.get(7, ('s', 7)))
        kept.put(10, ('s', 10), b'x' * 300, True)
        self.assertEqual(sorted(kept._entries), [7, 9, 10])     # the least recently used went
        self.assertIsNone(kept.get(9, ('other',)))
        kept.put(11, ('s', 11), b'x' * 5000, True)
        self.assertNotIn(11, kept._entries)
