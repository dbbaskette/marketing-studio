"""Explicit installed-brand discovery uses disposable homes and stub commands."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import marketing_studio  # makes the shared core available
from studio_core import brand_catalog


class BrandCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.folder = self.home / '.agents/skills/synthetic-brand'
        (self.folder / 'scripts').mkdir(parents=True)
        (self.folder / 'SKILL.md').write_text('Synthetic brand')
        (self.folder / 'package.json').write_text('{"name":"synthetic-brand"}')
        (self.folder / 'scripts/synthetic-brand.mjs').write_text('// brands')
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict('os.environ', {'BRAND_SKILL_RUNTIME': ''}).start()

    def run_brand(self, *args, **kwargs):
        self.assertEqual(args[0][2:], ['brands', '--json'])
        return subprocess.CompletedProcess(args[0], 0, json.dumps({'brands': [
            {'brand': 'example', 'name': 'Example', 'variants': ['light', 'dark']}]}), '')

    def test_installed_brand_and_variants_are_listed_once_without_writing(self):
        duplicate = self.home / '.claude/skills/synthetic-brand'
        duplicate.parent.mkdir(parents=True)
        duplicate.symlink_to(self.folder)
        result = brand_catalog.choices(home=self.home, run=self.run_brand, which=lambda _: '/synthetic/node')
        self.assertIsNone(result['problem'])
        self.assertEqual(len(result['skills']), 1)
        self.assertEqual(result['skills'][0]['brands'][0]['variants'], ['light', 'dark'])
        self.assertFalse((self.home / '.config').exists())

    def test_missing_node_or_malformed_brand_output_keeps_manual_setup_available(self):
        result = brand_catalog.choices(home=self.home, which=lambda _: None)
        self.assertIn('Node.js', result['problem'])
        def malformed(*args, **kwargs):
            return subprocess.CompletedProcess(args[0], 0, '{"brands":[{"brand":"example","variants":42}]}', '')
        result = brand_catalog.choices(home=self.home, which=lambda _: '/synthetic/node', run=malformed)
        self.assertEqual(result['skills'], [])
        self.assertIn('unreadable variants', result['problem'])

    def test_explicit_folder_does_not_inspect_other_installed_skills(self):
        with mock.patch.object(Path, 'home', return_value=self.home), mock.patch.object(
                brand_catalog.shutil, 'which', return_value=None):
            found = brand_catalog.choices(skill=str(self.home / 'missing'), home=self.home,
                run=self.run_brand, which=lambda _: '/synthetic/node')
        self.assertEqual(found['skills'], [])


class KeptListingTests(unittest.TestCase):
    """A listing is used again for a short while, until a place it was read from changes
    (#513): counted by how often a brand skill is asked, never timed."""

    def setUp(self):
        BrandCatalogTests.setUp(self)
        self.asked, self.node = [], (lambda _: '/synthetic/node')

    def run_brand(self, *args, **kwargs):
        self.asked.append(args[0][1])
        return BrandCatalogTests.run_brand(self, *args, **kwargs)

    def listed(self):
        return brand_catalog.choices(home=self.home, run=self.run_brand, which=self.node)

    def test_a_listing_asked_again_soon_runs_nothing_again(self):
        first = self.listed()
        first['skills'].clear()
        self.assertEqual(len(self.listed()['skills']), 1, 'what was handed out is a copy')
        self.assertEqual(len(self.asked), 1)

    def test_a_skill_installed_or_removed_shows_at_once(self):
        self.listed()
        other = self.home / '.claude/skills/other-brand'
        (other / 'scripts').mkdir(parents=True)
        (other / 'SKILL.md').write_text('Another synthetic brand')
        (other / 'scripts/other-brand.mjs').write_text('// brands')
        self.assertEqual(len(self.listed()['skills']), 2)
        self.assertEqual(len(self.asked), 3, 'both are asked again')
        for path in sorted(other.rglob('*'), reverse=True):
            path.rmdir() if path.is_dir() else path.unlink()
        other.rmdir()
        self.assertEqual(len(self.listed()['skills']), 1)

    def test_an_updated_skill_or_the_time_running_out_asks_again(self):
        self.listed()
        (self.folder / 'scripts/new.mjs').write_text('// a file an update added')
        self.listed()
        self.assertEqual(len(self.asked), 2)
        now = brand_catalog.time.monotonic()
        with mock.patch.object(brand_catalog.time, 'monotonic',
                               return_value=now + brand_catalog.KEPT_FOR + 1):
            self.listed()
        self.assertEqual(len(self.asked), 3)


class OneDiscoveryTests(unittest.TestCase):
    """Every studio looks for a brand skill in the same places (#505)."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve()
        self.addCleanup(mock.patch.stopall)
        self.config = self.home / 'studios-config.json'
        mock.patch.dict('os.environ', {'BRAND_SKILL_RUNTIME': '', 'HARNESS_BRAND_DATA': '',
                                       'STUDIOS_CONFIG': str(self.config)}).start()

    def skill(self, place):
        folder = self.home / place
        name = folder.parent.name if folder.name == 'current' else folder.name
        (folder / 'scripts').mkdir(parents=True)
        (folder / 'SKILL.md').write_text('Synthetic brand')
        (folder / 'package.json').write_text(json.dumps({'name': name}))
        (folder / 'scripts' / f'{name}.mjs').write_text('// brands')
        return folder

    def everywhere(self):
        return [self.skill(place) for place in (
            'Library/Application Support/mac-brand/current', '.local/share/linux-brand/current',
            '.claude/skills/claude-brand', '.agents/skills/agents-brand',
            '.codex/skills/codex-brand', '.cursor/skills/cursor-brand')]

    def test_every_place_in_one_order_and_an_override_is_the_only_place(self):
        from studio_core import brand_skills
        every = self.everywhere()
        self.assertEqual(brand_skills.installed(self.home), every)
        self.assertEqual(brand_skills.locations(home=self.home), every)
        with mock.patch.dict('os.environ', {'BRAND_SKILL_RUNTIME': str(every[4])}):
            self.assertEqual(brand_skills.locations(home=self.home), [every[4]])
            # A chosen folder (the `brand.skill` shared setting) comes before the variable.
            self.assertEqual(brand_skills.locations(every[5], home=self.home), [every[5]])

    def test_marketing_studio_brands_uses_the_same_list(self):
        # The studios' shared runner is checked in Training Studio's test_runner_brand.
        from marketing_studio import brand_skill
        every = self.everywhere()
        self.assertEqual(brand_skill.locations(self.home), every)

    def test_find_installed_brands_reads_every_place_and_the_brands_repository(self):
        every = self.everywhere()
        brands = self.home / 'brands'
        brands.mkdir()
        self.config.write_text(json.dumps({'schema': 1, 'brand': {'brands': str(brands)}}))
        told = []

        def listed(command, **kwargs):
            told.append(kwargs['env'].get('HARNESS_BRAND_DATA'))
            return subprocess.CompletedProcess(command, 0, json.dumps([
                {'brand': 'example', 'name': 'Example', 'variants': ['light']}]), '')

        result = brand_catalog.choices(home=self.home, run=listed, which=lambda _: '/synthetic/node')
        self.assertIsNone(result['problem'])
        self.assertEqual([skill['path'] for skill in result['skills']], [str(one) for one in every])
        self.assertEqual(told, [str(brands)] * len(every))

    def test_a_brands_repository_not_fetched_yet_leaves_the_environment_alone(self):
        from studio_core import brand_skills
        self.config.write_text(json.dumps({'schema': 1, 'brand': {
            'brands': str(self.home / 'not-there')}}))
        self.assertEqual(brand_skills.environment({'HARNESS_BRAND_DATA': 'kept'}),
                         {'HARNESS_BRAND_DATA': 'kept'})
        self.config.write_text('not json')
        self.assertIsNone(brand_skills.brands_folder())

    def test_a_conflict_on_the_brands_repository_names_it_as_the_form_does(self):
        from studio_core import preferences
        self.assertEqual(preferences.label(('brand', 'brands')), 'Brands repository')


class SharedCommandFinderTests(unittest.TestCase):
    """Marketing Studio's brand_skill, the shared runner's brand and the catalog find a
    skill's command with one finder (studio_core.brand_skills), each keeping its own way
    where they differ. Disposable folders; nothing is run."""

    def setUp(self):
        from studio_core import brand_skills
        self.skills = brand_skills
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def skill(self, name, package=None, scripts=None):
        folder = self.root / name
        (folder / 'scripts').mkdir(parents=True)
        (folder / 'SKILL.md').write_text('Synthetic skill')
        if package:
            (folder / 'package.json').write_text(json.dumps({'name': package}))
        for script, text in (scripts or {}).items():
            (folder / 'scripts' / f'{script}.mjs').write_text(text)
        return folder

    def test_names_are_the_package_s_the_folder_s_then_the_hints_each_once(self):
        folder = self.skill('folder-name', 'package-name', {'hinted': '// brands'})
        self.assertEqual(self.skills.companion(folder, 'folder-name', 'hinted'),
                         folder / 'scripts/hinted.mjs')
        self.assertIsNone(self.skills.companion(folder))
        self.assertEqual(self.skills.script_names('a', None, 'a', 'b c', 'x' * 81, 'b'), ['a', 'b'])
        self.assertEqual(self.skills.script_names('x' * 81, named=brand_catalog.NAMED), ['x' * 81])
        self.assertEqual(self.skills.script_names('a\n', named=brand_catalog.NAMED), [])

    def test_the_first_script_that_says_nothing_of_brands_ends_the_look_but_not_the_catalog_s(self):
        folder = self.skill('folder-name', 'package-name', {'package-name': '// nothing here',
                                                            'folder-name': '// brands'})
        self.assertIsNone(self.skills.companion(folder))

        def listed(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, '[]', '')

        found = brand_catalog._scan([folder], {}, '/synthetic/node', listed)
        self.assertEqual([(skill['name'], skill['path']) for skill in found['skills']],
                         [('folder-name', str(folder))])

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'root reads every file')
    def test_a_package_this_program_may_not_read_is_no_skill_only_when_asked(self):
        folder = self.skill('folder-name', 'package-name', {'folder-name': '// brands'})
        (folder / 'package.json').chmod(0)
        self.addCleanup((folder / 'package.json').chmod, 0o600)
        self.assertEqual(self.skills.companion(folder), folder / 'scripts/folder-name.mjs')
        self.assertIsNone(self.skills.companion(folder, refuse_unreadable=True))

    def test_each_skill_is_said_once_by_its_stable_folder_or_by_where_it_leads(self):
        folder = self.skill('real-skill')
        link = self.root / 'link'
        link.symlink_to(folder)
        dead = self.root / 'dead'
        dead.symlink_to(self.root / 'nowhere')
        places = [dead, link, folder, link]
        self.assertEqual(list(self.skills.candidates(places)), [(link, link), (folder, folder)])
        self.assertEqual(list(self.skills.candidates(places, by='real')), [(link, link)])
        # A place turned down is not seen: the next place that leads to it is asked again.
        asked = []
        wanted = lambda one: asked.append(one) or len(asked) > 1  # noqa: E731
        self.assertEqual(list(self.skills.candidates(places, by='real', wanted=wanted)),
                         [(folder, folder)])
        self.assertEqual(asked, [link, folder])

    def test_a_listing_that_failed_or_is_not_json_is_refused(self):
        argv = []
        ask = lambda code, out: lambda command: argv.append(command) or (code, out, '')  # noqa: E731
        self.assertEqual(self.skills.ask_brands(ask(0, '[1]'), 'node', Path('s.mjs')), [1])
        self.assertEqual(argv[0], ['node', 's.mjs', 'brands', '--json'])
        with self.assertRaisesRegex(ValueError, 'readable list'):
            self.skills.ask_brands(ask(1, '[1]'), 'node', Path('s.mjs'))
        with self.assertRaises(ValueError):
            self.skills.ask_brands(ask(0, 'not json'), 'node', Path('s.mjs'))

