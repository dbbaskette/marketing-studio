"""Marketing Studio's home and shared setup follow the Layout rules in docs/design/ui-kit.md.

One lede a view, one heading a card, the card titles the only titles of a setup step, This
computer's check in its toolbar, and launch cards drawn with the shared tile and status line.
Read from index.html and app.js, and through tests/settings_page_harness.js.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'core/studio_core/setup_web'
HARNESS = ROOT / 'tests/settings_page_harness.js'
VOID = {'meta', 'link', 'input', 'br', 'img', 'hr', 'source', 'area', 'base', 'col', 'wbr'}
HEADINGS = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children, self.text = tag, dict(attrs), parent, [], []

    @property
    def classes(self):
        return (self.attrs.get('class') or '').split()

    def all(self):
        for child in self.children:
            yield child
            yield from child.all()

    def words(self):
        return ' '.join(' '.join([*self.text, *(child.words() for child in self.children)]).split())

    def inside(self, other):
        at = self.parent
        while at:
            if at is other:
                return True
            at = at.parent
        return False


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.root = self.at = Node('#root', {}, None)
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.at)
        self.at.children.append(node)
        if tag not in VOID:
            self.at = node

    def handle_endtag(self, tag):
        at = self.at
        while at.parent and at.tag != tag:
            at = at.parent
        if at.parent:
            self.at = at.parent

    def handle_data(self, data):
        self.at.text.append(data)

    def find(self, id_):
        return next(node for node in self.root.all() if node.attrs.get('id') == id_)


def page():
    return Page((WEB / 'index.html').read_text())


def headings(card):
    """The heading elements of a card, outside any card inside it."""
    nested = [node for node in card.all() if 'card' in node.classes]
    return [node for node in card.all() if node.tag in HEADINGS
            and not any(node.inside(inner) for inner in nested)]


class StaticLayoutTests(unittest.TestCase):
    def test_each_view_has_one_lede(self):
        html = page()
        for view, lede in (('home', 'Start with an idea, a draft or a source document.'),
                           ('settings', 'New work in every studio starts with these choices.'),
                           ('computer', 'Check the tools your studios need on this computer.')):
            with self.subTest(view=view):
                found = [node for node in html.find(view).all() if 'lede' in node.classes]
                self.assertEqual([node.words() for node in found], [lede])

    def test_no_sheet_heading_inside_a_card(self):
        self.assertNotIn('sheet-part', (WEB / 'index.html').read_text())
        self.assertNotIn('sheet-part', (WEB / 'app.js').read_text())
        cards = [node for node in page().root.all() if node.tag == 'section' and 'card' in node.classes]
        self.assertGreaterEqual(len(cards), 10)
        for card in cards:
            with self.subTest(card=card.attrs.get('id') or card.words()[:40]):
                self.assertEqual(len(headings(card)), 1)
                self.assertIn('card-title', headings(card)[0].classes)

    def test_check_computer_sits_in_the_toolbar(self):
        html = page()
        check = html.find('check')
        bar = next(node for node in html.root.all() if 'toolbar-actions' in node.classes)
        self.assertTrue(check.inside(bar))
        self.assertIn('button-filled', check.classes)
        self.assertEqual(check.words(), 'Check computer')

    def test_installations_are_saved_by_the_one_save(self):
        # Piece 1 put the installation folders in the settings form, so one Save writes both
        # (test_research_sites.SettingsPageJourneyTests.test_one_save_writes_settings_and_folders).
        html = page()
        form = html.find('settings-form')
        self.assertTrue(html.find('installations').inside(form))
        submits = [node for node in form.all() if node.tag == 'button' and node.attrs.get('type') == 'submit']
        self.assertEqual([node.attrs.get('id') for node in submits], ['save'])
        self.assertTrue(html.find('save').inside(form))

    def test_each_setup_part_is_a_card_of_its_own(self):
        html = page()
        form = html.find('settings-form')
        cards = [(node.attrs.get('data-step'), headings(node)[0].words()) for node in form.children
                 if node.tag == 'section' and 'card' in node.classes]
        # The four everyday choices first, each a setup step; then Document graphics, an
        # everyday choice only Shared settings shows; then the named Advanced parts, after
        # their Advanced heading.
        self.assertEqual(cards, [
            ('0', 'You and your assistant'), ('1', 'Your workspace'), ('2', 'Brand'),
            ('2', 'Delivery and previews'), ('settings', 'Document graphics'),
            ('settings', 'Models and reasoning'),
            ('settings', 'Research sites'),
            ('settings', 'Studio installations')])
        order = [node.attrs.get('id') for node in form.children if node.attrs.get('id')]
        self.assertLess(order.index('delivery-part'), order.index('advanced-head'))
        self.assertLess(order.index('advanced-head'), order.index('models-part'))
        self.assertNotIn('setup-part', (WEB / 'index.html').read_text())

    def test_first_run_steps_name_their_first_card(self):
        html = page()
        steps = [node.words() for node in html.find('setup-progress').all() if node.tag == 'li']
        self.assertEqual(steps, ['1. You and your assistant', '2. Your workspace', '3. Brand and delivery'])
        script = (WEB / 'app.js').read_text()
        self.assertIn("const labels = ['You and your assistant', 'Your workspace', 'Brand and delivery'];", script)

    def test_moved_setup_controls_are_in_their_new_cards(self):
        html = page()
        for control, title, step in (('model-profiles', 'Models and reasoning', 'settings'),
                                     ('assistant-model', 'Models and reasoning', 'settings'),
                                     ('output', 'Delivery and previews', '2')):
            with self.subTest(control=control):
                node = html.find(control)
                card = node.parent
                while 'card' not in card.classes:
                    card = card.parent
                self.assertEqual(headings(card)[0].words(), title)
                self.assertEqual(card.attrs.get('data-step'), step)

    def test_there_is_no_brand_skill_release_to_choose(self):
        # The brand skill is installed and updated from its repository's main: no part,
        # field, section button or saved value names a release.
        html = page()
        ids = {node.attrs.get('id') for node in html.root.all()}
        self.assertFalse({'brand-release', 'release-part', 'release-more', 'release-owner',
                          'release-state'} & ids)
        source = (WEB / 'index.html').read_text()
        self.assertNotIn('Brand release', source)
        self.assertNotIn('brand.release', source)
        self.assertIn('installed and updated from its <code>main</code> branch', source)
        script = (WEB / 'app.js').read_text()
        self.assertNotIn('brand.release', script)
        self.assertNotIn("'release'", script)

    def test_first_run_setup_is_one_column_in_every_look(self):
        # The one look widens .page; first-run setup keeps the toolbar's and notice's column,
        # and no page opts into a second look that could widen it again.
        kit = (ROOT / 'ui-kit/style.css').read_text()
        self.assertIn('.alone .toolbar-wrap,\n.alone .notice,\n.alone .page {\n  max-width: 46rem;', kit)
        self.assertLess(kit.index('\n.page {\n  max-width: 76rem;'), kit.index('.alone .page {'))
        self.assertNotIn('data-pilot', kit)

    def test_research_sites_are_a_table(self):
        html = page()
        listed = html.find('research-site-list')
        self.assertEqual(listed.tag, 'tbody')
        self.assertIn('table', listed.parent.classes)
        script = (WEB / 'app.js').read_text()
        self.assertIn("element('tr', '', 'site-row')", script)
        self.assertIn("shown.dataset.label = 'Site'", script)


@unittest.skipUnless(shutil.which('node'), 'The page journey needs Node.js.')
class PageLayoutTests(unittest.TestCase):
    SHOWN = {'shared': {'person': {'name': 'Ana'}, 'research': {'sites': []},
                        'review': {'level': 'balanced'}, 'output': 'pptx', 'render': {'previews': None},
                        'team': {'repository': 'https://example.com/team/work.git'}},
             'efforts': {'claude': [], '': []}, 'setup': {'done': True}, 'network': None,
             'studios': [
                 {'id': 'blog', 'name': 'Blog Studio', 'description': 'Write posts.', 'installed': True,
                  'running': False, 'version': '1.0', 'configured_path': '', 'path': '/opt/blog',
                  'workspace': {'state': 'disconnected', 'summary': 'Local Git', 'connect': True}},
                 {'id': 'presentation', 'name': 'Presentation Studio', 'description': 'Make decks.',
                  'installed': True, 'running': True, 'configured_path': '', 'path': '/opt/p',
                  'workspace': {'state': 'connected', 'summary': 'Shared repository'}},
                 {'id': 'training', 'name': 'Training Studio', 'description': 'Make trainings.',
                  'installed': False, 'running': False, 'configured_path': '', 'path': '',
                  'repository': 'https://example.com/training'}]}

    def page(self, steps, **plan):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / 'steps.json'
            file.write_text(json.dumps({'steps': steps, **plan}))
            done = subprocess.run(['node', str(HARNESS), str(file)], capture_output=True, text=True,
                                  timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_search_and_jump_lists_the_work_home_shows_and_opens_it_as_its_row_does(self):
        def item(ident, title, state, action):
            return {'id': ident, 'title': title, 'state': state, 'action': action, 'kind': 'project',
                    'observed_at': '2026-11-20T10:00:00Z'}
        shown = {**self.SHOWN, 'work_overview': {
            'blog': {'items': [item('b1', 'Synthetic post', 'needs-you', 'Review')]},
            'presentation': {'items': [item('p1', 'Synthetic deck', 'recent', 'Open')]}}}
        shots = self.page([{'snapshot': 'empty'}, {'home': shown}, {'snapshot': 'home'},
                           {'show': 'settings'}, {'snapshot': 'settings'},
                           {'show': 'library'}, {'snapshot': 'library'},
                           {'show': 'brands'}, {'snapshot': 'brands'}, {'show': 'home'},
                           {'command': 'Synthetic deck'}, {'snapshot': 'opened', 'read': ['#message']}],
                          responses={'open': {'link': 'http://127.0.0.1:2/#token=x'}})
        self.assertEqual(shots['empty']['commands'], [])
        # Only the rows Home shows, each in its studio's group, with what its button says.
        self.assertEqual(sorted(shots['home']['commands']), [
            ['Blog Studio', 'Synthetic post', 'Review', 'work project needs-you'],
            ['Presentation Studio', 'Synthetic deck', 'Open', 'work project recent']])
        # A page lists only what it shows: none of Home's work while another view is shown.
        for name in ('settings', 'library', 'brands'):
            self.assertEqual(shots[name]['commands'], [], name)
        # Run as the row's own button runs: it asks Marketing Studio to open that work.
        opened = [request['sent'] for request in shots['opened']['requests'] if request['url'].endswith('/open')]
        self.assertEqual(opened, [{'studio': 'presentation', 'resume': 'p1'}])

    PILLS = ("$('#probe').textContent = JSON.stringify($('#studio-verbs').children.map(item => {"
             " const pill = item.children[0]; return [pill.dataset.studio, pill.children[1].textContent,"
             " pill.children[2].textContent, pill.getAttribute('aria-label'), pill.getAttribute('aria-disabled')]; }));")

    @staticmethod
    def pill(studio):
        return ("$('#studio-verbs').children.map(item => item.children[0])"
                ".find(pill => pill.dataset.studio === '%s')" % studio)

    def test_hero_pills_name_each_studio_and_open_it_as_its_card_does(self):
        # A pill opens its studio through the card's own path: the same request, and focus
        # back on the pill once Home is drawn again. One not installed says so and opens nothing.
        tab = "window.open = () => ({location: {href: 'about:blank'}, close() {}});"
        shots = self.page([
            {'home': self.SHOWN}, {'run': self.PILLS}, {'snapshot': 'drawn', 'read': ['#probe']},
            {'run': tab + self.pill('training') + ".fire('click');"}, {'wait': True},
            {'run': self.pill('presentation') + ".fire('click');"}, {'wait': True},
            {'snapshot': 'pill', 'read': []},
            {'press': 'Blog Studio', 'within': '#studio-list'}, {'snapshot': 'card', 'read': []}],
            responses={'open': {'link': 'http://127.0.0.1:2/#token=x'}, 'home': self.SHOWN})
        pills = json.loads(shots['drawn']['read']['#probe']['text'])
        self.assertEqual(pills, [
            ['blog', 'Write', 'Blog', 'Write Blog, open Blog Studio', None],
            ['presentation', 'Present', 'Slides', 'Present Slides, return to Presentation Studio', None],
            ['training', 'Teach', 'Training', 'Teach Training, Training Studio is not installed', 'true']])
        opened = lambda shot: [request['sent'] for request in shots[shot]['requests']
                               if request['url'].endswith('/open')]
        self.assertEqual(opened('pill'), [{'studio': 'presentation'}])
        self.assertEqual(shots['pill']['focused'], 'studio-verbs [data-studio="presentation"]')
        # The card's Open makes the same request, and its focus goes back to its card.
        self.assertEqual(opened('card'), [{'studio': 'presentation'}, {'studio': 'blog'}])
        self.assertEqual(shots['card']['focused'], 'studio-list [data-studio="blog"] .studio-open')

    def test_a_busy_pill_says_it_is_opening_and_keeps_its_mark(self):
        shots = self.page([
            {'home': self.SHOWN}, {'run': self.pill('blog') + ".fire('click');"},
            {'run': self.pill('blog') + ".fire('click');"},
            {'run': "const pill = " + self.pill('blog') + "; $('#probe').textContent = JSON.stringify("
                    "[pill.children.length, pill.children[1].textContent, pill.getAttribute('aria-disabled'),"
                    " pill.dataset.busy]);"},
            {'snapshot': 'busy', 'read': ['#probe', '#announce']}],
            responses={'open': {'hold': True}})
        self.assertEqual(json.loads(shots['busy']['read']['#probe']['text']), [3, 'Opening…', 'true', 'true'])
        self.assertEqual(shots['busy']['read']['#announce']['text'], 'Opening…')
        # A second press while it opens asks nothing more.
        self.assertEqual(sum(request['url'].endswith('/open') for request in shots['busy']['requests']), 1)

    def test_check_computer_shows_only_on_this_computer(self):
        shots = self.page([{'home': self.SHOWN},
                           {'show': 'computer'}, {'snapshot': 'computer', 'ids': ['check']},
                           {'show': 'home'}, {'snapshot': 'home', 'ids': ['check']},
                           {'show': 'settings'}, {'snapshot': 'settings', 'ids': ['check']}])
        self.assertEqual([shots[name]['hidden']['check'] for name in ('computer', 'home', 'settings')],
                         [False, True, True])

    def test_first_run_setup_has_one_title_per_step(self):
        shots = self.page([{'home': {**self.SHOWN, 'setup': {'done': False}}},
                           {'run': "setup = true; step = 0; show('settings');"},
                           {'snapshot': 'first', 'ids': ['step-label', 'settings-title', 'settings-intro',
                                                         'view-title', 'check']}])
        first = shots['first']
        self.assertTrue(first['hidden']['step-label'])
        self.assertTrue(first['hidden']['settings-title'])
        self.assertTrue(first['hidden']['check'])
        self.assertEqual(first['words']['settings-intro'], 'Set up once, and every studio starts with these choices.')
        self.assertEqual(first['words']['view-title'], 'Welcome to Marketing Studio')

    def test_a_card_that_needs_connect_fills_connect(self):
        cards = {card['studio']: card for card in self.page([{'home': self.SHOWN}, {'snapshot': 'home'}])['home']['cards']}
        self.assertEqual(cards['blog']['filled'], ['Connect'])
        self.assertEqual(cards['blog']['plain'], ['Blog Studio'])
        self.assertEqual(cards['blog']['actions'], ['Blog Studio', 'Connect'])
        self.assertEqual(cards['presentation']['filled'], [])
        self.assertEqual(cards['presentation']['plain'], ['Presentation Studio'])

    def test_ready_cards_use_recent_work_and_keep_unavailable_and_missing_distinct(self):
        ready = {'state': 'done', 'label': 'Can open', 'detail': 'Setup complete.'}
        home = {**self.SHOWN, 'studios': [{**studio, 'readiness': ready, 'workspace': None}
                                          if studio['installed'] else studio for studio in self.SHOWN['studios']],
                'work_overview': {'blog': {'state': 'saved', 'pending_omitted': 2, 'pending_more_possible': True,
                                           'items': [{'state': 'needs-you', 'id': '1', 'title': 'Post'},
                                                     {'state': 'draft', 'id': '2', 'title': 'Post idea'}]},
                                  'presentation': {'state': 'unavailable'}}}
        cards = self.page([{'home': home}, {'snapshot': 'home'}])['home']['cards']
        self.assertEqual([card['status'][1] for card in cards],
                         ['3+ to review · 1 draft', 'Recent work unavailable', 'Not installed'])
        self.assertEqual(cards[2]['actions'], ['Install'])

    def test_the_studio_status_is_a_state_with_a_bead(self):
        cards = self.page([{'home': self.SHOWN}, {'snapshot': 'home'}])['home']['cards']
        self.assertEqual(len(cards), 3)
        for card in cards:
            with self.subTest(studio=card['studio']):
                self.assertEqual(card['order'][0], 'studio-symbol')
                self.assertIn('studio-footer', card['order'])
                self.assertIsNotNone(card['status'])
                self.assertFalse(any('studio-status' in name or 'studio-icon' in name for name in card['order']))
        # A card that the server said nothing about is not called ready.
        self.assertEqual({card['studio']: card['status'] for card in cards},
                         {'blog': ['none', 'Not checked'], 'presentation': ['none', 'Not checked'],
                          'training': ['off', 'Not installed']})
        running = {card['studio']: card['running'] for card in cards}
        self.assertIn('Running', running['presentation'])
        self.assertNotIn('Running', running['blog'])

    def test_moved_setup_controls_are_reachable(self):
        shots = self.page([{'home': self.SHOWN}, {'show': 'settings'},
                           {'snapshot': 'settings', 'ids': ['delivery-part', 'installations', 'save']},
                           {'run': "goToPart('delivery-part')"}, {'snapshot': 'delivery', 'ids': ['delivery-part']},
                           {'run': "goToPart('installations')"}, {'snapshot': 'installations', 'ids': ['installations']},
                           {'show': 'computer'}, {'snapshot': 'computer', 'ids': ['check']}])
        settings = shots['settings']['hidden']
        self.assertEqual(settings, {'delivery-part': True, 'installations': True,
                                    'save': False})
        self.assertFalse(shots['delivery']['hidden']['delivery-part'])
        self.assertFalse(shots['installations']['hidden']['installations'])
        self.assertFalse(shots['computer']['hidden']['check'])
        self.assertEqual(shots['settings']['words']['save'], 'Save settings')


@unittest.skipUnless(shutil.which('node'), 'The page journey needs Node.js.')
class SharedSetupJourneyTests(PageLayoutTests):
    """Issue 215: a short everyday setup, named Advanced parts that show their overrides while
    closed, a visible saved state, and launch readiness explained on the card itself."""
    OVERRIDES = {
        'person': {'name': 'Ana'}, 'assistant': {'agent': 'claude', 'model': None, 'effort': None},
        'local': {'root': '/tmp/studios'}, 'team': {'branch': 'main'}, 'share': 'decision',
        'output': 'pptx', 'kept': {'by': 'another tool'},
        'brand': {'repository': 'https://example.com/brand.git', 'release': 'v1.4.0'},
        'models': {'schema': 1, 'agent': 'claude', 'mode': 'by_task', 'profiles': {
            'quick': {'selection': 'explicit', 'model': 'synthetic-small', 'effort': 'low'},
            'main': {'selection': 'inherit'}, 'complex': {'selection': 'provider_default'}}},
        'research': {'sites': ['https://docs.example.com/guide']}}
    STATE = ['save-state', 'models-owner', 'models-state',
             'research-state', 'installations-owner', 'settings-nav', 'advanced-head', 'models-part',
             'research-sites', 'installations', 'done-settings']

    def shown(self, **changes):
        return {**self.SHOWN, 'shared': {**self.OVERRIDES, **changes}, 'computer': None}

    def test_overrides_stay_visible_and_an_everyday_save_sends_only_what_changed(self):
        saved = {**self.shown(), 'shared': {**self.OVERRIDES, 'person': {'name': 'Bea'}}}
        shots = self.page([
            {'run': 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'},
            {'show': 'settings'}, {'snapshot': 'shown', 'ids': self.STATE},
            {'run': "form.elements['person.name'].value = 'Bea'; form.fire('input');"
                    " $('#probe').textContent = JSON.stringify(changesForStep());"},
            {'snapshot': 'typed', 'ids': ['save-state'], 'read': ['#probe']},
            {'show': 'home'}, {'snapshot': 'left'}, {'show': 'settings'},
            {'responses': {'shared': saved}}, {'submit': True},
            {'snapshot': 'saved', 'ids': ['save-state', 'problem'], 'read': ['#problem']}])
        shown = shots['shown']
        self.assertEqual(shown['words']['save-state'], 'All changes saved')
        self.assertEqual(shown['words']['models-owner'], 'Override')
        # The page is given the saved file as it is here, without the kinds the server works
        # out from Main and Complex (test_model_profiles covers those): only Quick is its own.
        self.assertIn('By task: 1 of 6 kinds of work have their own model or reasoning',
                      shown['words']['models-state'])
        # A release an older version saved is not shown anywhere.
        self.assertFalse(any('v1.4.0' in words for words in shown['words'].values()))
        self.assertEqual(shown['words']['research-state'], '1 site')
        self.assertEqual(shown['words']['installations-owner'], 'Found automatically')
        self.assertFalse(any(shown['hidden'][part] for part in ('settings-nav', 'done-settings')))
        self.assertTrue(all(shown['hidden'][part] for part in (
            'advanced-head', 'models-part', 'research-sites', 'installations')))
        self.assertEqual(shots['typed']['words']['save-state'], 'Unsaved changes')
        # Only the leaf that was typed is sent; every override and unknown value is left alone.
        self.assertEqual(json.loads(shots['typed']['read']['#probe']['text']), {'person': {'name': 'Bea'}})
        self.assertIn('not saved yet', ' '.join(shots['left']['toasts']))
        sent = [request['sent'] for request in shots['saved']['requests'] if request['url'].endswith('/api/shared')]
        self.assertEqual(sent, [{'changes': {'person': {'name': 'Bea'}}, 'seen': self.shown()['shared']}])
        self.assertTrue(shots['saved']['words']['save-state'].startswith('Saved at'))
        self.assertTrue(shots['saved']['hidden']['problem'])

    def test_a_refused_save_keeps_the_typed_change_unsaved(self):
        shots = self.page([
            {'run': 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'},
            {'show': 'settings'},
            {'run': "form.elements['person.name'].value = 'Bea'; form.fire('input');"},
            {'responses': {'shared': self.REFUSED}},
            {'submit': True}, {'snapshot': 'refused', 'ids': ['save-state'],
                               'read': ['#problem', '#problem-text', '#problem-newer', '#save']}])
        refused = shots['refused']
        self.assertEqual(refused['words']['save-state'], 'Unsaved changes')
        self.assertIn('“Your name” was changed in another tab or studio', refused['read']['#problem-text']['text'])
        self.assertFalse(refused['read']['#problem']['hidden'])
        self.assertFalse(refused['read']['#problem-newer']['hidden'], 'a conflict offers Load newer settings')
        # Save is back, focusable and not busy, and focus was never moved off it.
        self.assertEqual(refused['read']['#save']['text'], 'Save settings')
        self.assertNotIn('aria-disabled', refused['read']['#save']['attributes'])
        self.assertFalse(refused['read']['#save']['disabled'])

    REFUSED = {'error': '“Your name” was changed in another tab or studio while this page was open, so '
                        'nothing was saved. Choose Load newer settings to compare; your other edits stay on the form.',
               'conflict': {'fields': ['person.name']}}

    def test_a_problem_belongs_to_its_screen_and_can_be_dismissed(self):
        load = 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'
        shots = self.page([
            {'run': load}, {'show': 'settings'},
            {'run': "form.elements['person.name'].value = 'Bea'; form.fire('input');"},
            {'responses': {'shared': {'error': 'The shared settings file could not be written.'}}}, {'submit': True},
            {'snapshot': 'raised', 'read': ['#problem', '#problem-newer']},
            {'show': 'computer'}, {'snapshot': 'elsewhere', 'read': ['#problem', '#problem-text']},
            {'show': 'settings'}, {'submit': True}, {'press': '#problem-dismiss'},
            {'snapshot': 'dismissed', 'read': ['#problem', '#problem-text']}])
        self.assertFalse(shots['raised']['read']['#problem']['hidden'])
        self.assertTrue(shots['raised']['read']['#problem-newer']['hidden'], 'only a conflict offers newer settings')
        self.assertTrue(shots['elsewhere']['read']['#problem']['hidden'])
        self.assertEqual(shots['elsewhere']['read']['#problem-text']['text'], '')
        self.assertTrue(shots['dismissed']['read']['#problem']['hidden'])
        self.assertEqual(shots['dismissed']['focused'], 'view-title')

    def test_load_newer_settings_keeps_other_edits_and_shows_both_values(self):
        load = 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'
        newer = {**self.shown(), 'shared': {**self.OVERRIDES, 'person': {'name': 'Cy'},
                                            'brand': {**self.OVERRIDES['brand'], 'repository': 'https://example.com/brand-2.git'}}}
        probe = ("$('#probe').textContent = JSON.stringify({name: form.elements['person.name'].value,"
                 " output: form.elements.output.value, repository: form.elements['brand.repository'].value,"
                 " notes: conflictNotes.map(held => held.note.children[0].textContent)});")
        shots = self.page([
            {'run': load}, {'show': 'settings'},
            {'run': "form.elements['person.name'].value = 'Bea'; form.elements.output.value = 'google'; form.fire('input');"},
            {'responses': {'shared': self.REFUSED}}, {'submit': True},
            {'responses': {'home': newer}}, {'press': '#problem-newer'}, {'run': probe},
            {'snapshot': 'loaded', 'ids': ['save-state'], 'read': ['#probe', '#problem']},
            {'responses': {'shared': newer}}, {'submit': True}, {'snapshot': 'saved', 'read': []}])
        loaded = shots['loaded']
        form = json.loads(loaded['read']['#probe']['text'])
        # The person's edits stay; the value only someone else changed is the newer one.
        self.assertEqual((form['name'], form['output'], form['repository']),
                         ('Bea', 'google', 'https://example.com/brand-2.git'))
        self.assertEqual(form['notes'], ['Saved in another tab or studio: “Cy”. Yours: “Bea”. Save settings keeps yours.'])
        self.assertEqual(loaded['words']['save-state'], 'Unsaved changes')
        self.assertTrue(loaded['read']['#problem']['hidden'])
        self.assertEqual(loaded['focused'], 'person-name')
        # Load newer settings only reads; the next save sends the newer seen and only the edits.
        # The Brand card looks up installed brands, which changes nothing, when shown and saved.
        urls = [request['url'].split('/api/')[1] for request in shots['saved']['requests']]
        self.assertEqual([url for url in urls if url != 'brands'], ['shared', 'home', 'shared'])
        last = [request['sent'] for request in shots['saved']['requests'] if request['url'].endswith('/api/shared')][-1]
        self.assertEqual(last['seen'], newer['shared'])
        self.assertEqual(last['changes'], {'person': {'name': 'Bea'}, 'output': 'google'})

    def test_load_newer_settings_shows_each_field_the_refusal_names(self):
        # Tab A edits a model profile; another tab changes the assistant; A's save is refused
        # for the assistant, which A never edited. Load newer settings shows it too.
        load = 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'
        newer = {**self.shown(), 'efforts': {'claude': [], 'codex': [], '': []},
                 'shared': {**self.OVERRIDES, 'assistant': {**self.OVERRIDES['assistant'], 'agent': 'codex'}}}
        refused = {'error': '“Assistant” was changed in another tab or studio while this page was open, so '
                            'nothing was saved. Choose Load newer settings to compare; your other edits stay on the form.',
                   'conflict': {'fields': ['assistant.agent']}}
        probe = ("$('#probe').textContent = JSON.stringify({model: form.elements['models.quick.model'].value,"
                 " agent: form.elements['assistant.agent'].value,"
                 " notes: conflictNotes.map(held => held.note.children[0].textContent),"
                 " uses: conflictNotes.map(held => held.note.children.length)});")
        shots = self.page([
            {'run': load}, {'show': 'settings'},
            {'run': "form.elements['models.quick.model'].value = 'synthetic-large'; form.fire('input');"},
            {'responses': {'shared': refused}}, {'submit': True},
            {'responses': {'home': newer}}, {'press': '#problem-newer'}, {'run': probe},
            {'snapshot': 'loaded', 'ids': ['save-state'], 'read': ['#probe']}])
        loaded = shots['loaded']
        form = json.loads(loaded['read']['#probe']['text'])
        self.assertEqual((form['model'], form['agent']), ('synthetic-large', 'codex'))
        self.assertEqual(form['notes'], ['Changed in another tab or studio from “claude” to “codex”. Your edits '
                                         'that depend on it are kept: check them before you save.'])
        self.assertEqual(form['uses'], [1], 'the saved value is already on the form: no Use the saved value')
        self.assertEqual(loaded['words']['save-state'], 'Unsaved changes')
        self.assertEqual(loaded['focused'], 'assistant-agent')
        self.assertTrue(any(toast.startswith('Newer settings loaded, and your other edits kept. Check ')
                            for toast in loaded['toasts']))

    def test_a_late_problem_waits_for_the_screen_its_action_started_on(self):
        load = 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'
        shots = self.page([
            {'run': load}, {'show': 'settings'},
            {'run': "form.elements['person.name'].value = 'Bea'; form.fire('input');"},
            {'responses': {'shared': {'defer': 'save'}}}, {'run': "form.fire('submit');"},
            {'show': 'computer'},
            {'release': 'save', 'answer': {'error': 'The shared settings file could not be written.'}},
            {'snapshot': 'away', 'read': ['#problem', '#problem-text']},
            {'show': 'settings'}, {'snapshot': 'back', 'read': ['#problem', '#problem-text']}])
        self.assertTrue(shots['away']['read']['#problem']['hidden'], 'not shown on This computer')
        self.assertFalse(shots['back']['read']['#problem']['hidden'])
        self.assertEqual(shots['back']['read']['#problem-text']['text'], 'The shared settings file could not be written.')

    def test_busy_buttons_stay_focusable_and_say_what_runs(self):
        load = 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'
        look = {'checked_at': '2026-10-30T12:00:00+00:00', 'ready': True, 'items': []}
        shots = self.page([
            {'run': load}, {'show': 'computer'}, {'responses': {'computer': {'hold': True}}},
            {'run': "$('#check').focus(); void checkComputer();"},
            {'snapshot': 'checking', 'read': ['#check', '#announce']},
            {'run': "void checkComputer();"}, {'snapshot': 'again', 'read': []},
            {'responses': {'computer': {'computer': look}}},
            {'run': "delete $('#check').dataset.busy; $('#check').removeAttribute('aria-disabled'); $('#check').textContent = 'Check computer';"},
            {'run': "$('#check').focus();"}, {'press': '#check'}, {'snapshot': 'checked', 'read': ['#check']},
            # Started from another screen, as Check this computer on Studios does.
            {'show': 'home'}, {'show': 'computer'}, {'run': "void checkComputer(true);"}, {'wait': True},
            {'snapshot': 'from-home'},
            {'show': 'settings'}, {'responses': {'shared': {'hold': True}}},
            {'run': "form.elements['person.name'].value = 'Bea'; form.fire('input'); form.fire('submit');"},
            {'snapshot': 'saving', 'read': ['#save']}])
        checking = shots['checking']['read']['#check']
        self.assertEqual((checking['text'], checking['attributes'].get('aria-disabled'), checking['disabled']),
                         ('Checking…', 'true', False))
        self.assertEqual(shots['checking']['read']['#announce']['text'], 'Checking…')
        self.assertEqual(shots['checking']['focused'], 'check')
        self.assertEqual(len([r for r in shots['again']['requests'] if 'computer' in r['url']]), 1,
                         'a busy button ignores another press')
        checked = shots['checked']['read']['#check']
        self.assertEqual((checked['text'], checked['attributes'].get('aria-disabled')), ('Check computer', None))
        self.assertEqual(shots['checked']['focused'], 'check')
        self.assertEqual(shots['from-home']['focused'], 'computer-results-heading')
        saving = shots['saving']['read']['#save']
        self.assertEqual((saving['text'], saving['attributes'].get('aria-disabled'), saving['disabled']),
                         ('Saving…', 'true', False))

    def test_an_empty_repository_is_marked_at_its_field(self):
        first = {**self.shown(), 'setup': {'done': False}}
        shots = self.page([
            {'run': 'snapshot = ' + json.dumps(first) + '; setup = true; step = 1; fill(); renderHome(); show("settings");'
                    " form.elements.storage.value = 'remote'; form.elements['team.repository'].value = '';"},
            {'submit': True},
            {'snapshot': 'refused', 'read': ['#problem', '#team-repository-error']}])
        refused = shots['refused']
        self.assertEqual(refused['read']['#team-repository-error']['text'], 'Give a repository address, or choose local Git.')
        self.assertTrue(refused['read']['#problem']['hidden'], 'the message is at the field, not in the notice')
        self.assertEqual(refused['focused'], 'team-repository')
        self.assertFalse(any(r['url'].endswith('/api/shared') for r in refused['requests']))

    def test_first_run_setup_resumes_at_the_step_the_person_left(self):
        first = {**self.shown(), 'setup': {'done': False}}
        probe = {'run': "$('#probe').textContent = String(step);"}
        for stored, shared, expected in (('2', first['shared'], '2'),
                                         ('2', {'person': {'name': 'Ana'}}, '1'),
                                         ('9', first['shared'], '0'), ('', first['shared'], '0')):
            with self.subTest(stored=stored, shared=sorted(shared)):
                shots = self.page([{'wait': True}, probe, {'snapshot': 'resumed', 'read': ['#probe']}],
                                  session={'marketing-studio-token': 'synthetic-key',
                                           'marketing-studio-token-setup-step': stored},
                                  responses={'home': {**first, 'shared': shared}})
                self.assertEqual(shots['resumed']['read']['#probe']['text'], expected)
        # Continue remembers the next step in this tab, and finishing forgets it.
        shots = self.page([
            {'run': 'snapshot = ' + json.dumps(first) + '; setup = true; step = 0; fill(); renderHome(); show("settings");'},
            {'responses': {'shared': first}}, {'submit': True}, {'snapshot': 'continued'}])
        self.assertEqual(shots['continued']['session'].get('marketing-studio-token-setup-step'), '1')

    def test_a_phone_sees_one_line_and_the_computer_keeps_the_way_to_the_phone(self):
        home = {**self.SHOWN, 'network': {'address': 'http://192.168.1.5:9000/',
                                          'url': 'http://192.168.1.5:9000/#token=' + 'k' * 43}}
        ids = ['network-access', 'launch-note', 'remote-note']
        phone = self.page([{'home': home}, {'snapshot': 'home', 'ids': ids, 'read': ['#network-link', '#where']}],
                          hostname='192.168.1.5')['home']
        self.assertEqual(phone['hidden'], {'network-access': True, 'launch-note': True, 'remote-note': False})
        self.assertEqual(page().find('remote-note').words(),
                         'You are connected from another device. Work and the assistant stay on the computer.')
        self.assertEqual(phone['read']['#where']['text'], 'On your local network')
        computer = self.page([{'home': home}, {'snapshot': 'home', 'ids': ids}])['home']
        self.assertEqual(computer['hidden'], {'network-access': False, 'launch-note': False, 'remote-note': True})

    def test_first_run_setup_asks_only_the_everyday_choices(self):
        shots = self.page([
            {'run': 'snapshot = ' + json.dumps({**self.shown(), 'setup': {'done': False}})
                    + '; setup = true; step = 0; fill(); renderHome(); show("settings");'},
            {'snapshot': 'first', 'ids': self.STATE + ['assistant-part', 'models-pointer']}])
        first = shots['first']
        self.assertFalse(first['hidden']['assistant-part'])
        for part in ('settings-nav', 'advanced-head', 'models-part', 'research-sites',
                     'installations', 'save-state', 'done-settings'):
            with self.subTest(part=part):
                self.assertTrue(first['hidden'][part])
        self.assertIn('after setup', first['words']['models-pointer'])

    def test_buttons_that_change_the_form_update_the_save_state(self):
        load = 'snapshot = ' + json.dumps(self.shown()) + '; setup = false; fill(); renderHome(); markSaved();'
        walk = "const walk = node => [node, ...(node.children || []).flatMap(walk)];"
        brands = {'skills': [{'name': 'Synthetic brand skill', 'path': '/opt/brand-skill', 'brands': [
            {'name': 'Example', 'brand': 'example', 'variants': ['light']}]},
            {'name': 'Second brand skill', 'path': '/opt/other-skill', 'brands': [
                {'name': 'Other', 'brand': 'other', 'variants': ['dark']}]}], 'store': None}
        shots = self.page([
            {'run': load}, {'show': 'settings'}, {'snapshot': 'shown', 'ids': ['save-state', 'research-state']},
            {'type': 'docs.other.com'}, {'click': 'add'},
            {'snapshot': 'added', 'ids': ['save-state', 'research-state']},
            {'click': 'remove', 'index': 1}, {'snapshot': 'removed', 'ids': ['save-state', 'research-state']},
            {'responses': {'brands': brands}},
            # Choosing a brand only another installed skill offers fills in that skill's folder.
            {'run': "(async () => { await lookUpBrands(); form.elements['brand.brand'].value = 'other';"
                    " form.elements['brand.brand'].fire('change'); })()"},
            {'snapshot': 'brand', 'ids': ['save-state']},
            {'run': load + " show('settings'); form.elements['assistant.agent'].value = 'codex';"
                    " $('#confirm-profiles').fire('click');"},
            {'snapshot': 'profiles', 'ids': ['save-state']}],
            answers={'docs.other.com': {'site': 'https://docs.other.com'}})
        self.assertEqual(shots['shown']['words'], {'save-state': 'All changes saved', 'research-state': '1 site'})
        self.assertEqual(shots['added']['words'], {'save-state': 'Unsaved changes', 'research-state': '2 sites'})
        self.assertEqual(shots['removed']['words'], {'save-state': 'All changes saved', 'research-state': '1 site'})
        self.assertEqual(shots['brand']['words']['save-state'], 'Unsaved changes')
        self.assertEqual(shots['profiles']['words']['save-state'], 'Unsaved changes')

    def test_an_unchanged_group_sends_none_of_the_defaults_the_form_filled_in(self):
        # A config without team, share, output, render, brand or models: the form shows their
        # defaults, and saving another value must not write those defaults unasked.
        sparse = {**self.SHOWN, 'computer': None, 'shared': {
            'person': {'name': 'Ana'}, 'assistant': {'agent': 'claude'}, 'local': {'root': '/tmp/studios'}}}
        probe = "$('#probe').textContent = JSON.stringify(changesForStep());"
        shots = self.page([
            {'run': 'snapshot = ' + json.dumps(sparse) + '; setup = false; fill(); renderHome(); markSaved();'},
            {'run': "form.elements['person.name'].value = 'Bea'; " + probe},
            {'snapshot': 'name', 'read': ['#probe']},
            {'run': "form.elements['models.mode'].value = 'by_task'; " + probe},
            {'snapshot': 'models', 'read': ['#probe']}])
        self.assertEqual(json.loads(shots['name']['read']['#probe']['text']), {'person': {'name': 'Bea'}})
        # A group the person did change is sent whole, as the config needs it.
        models = json.loads(shots['models']['read']['#probe']['text'])['models']
        self.assertEqual((models['schema'], models['agent'], models['mode']), (1, 'claude', 'by_task'))

    def test_a_card_says_what_is_missing_and_recovers_without_launching(self):
        home = {**self.shown(), 'studios': [
            {'id': 'blog', 'name': 'Blog Studio', 'installed': True, 'running': False, 'configured_path': '',
             'path': '/opt/blog', 'readiness': {'state': 'review', 'label': 'Needs setup',
                                                'detail': 'Git was not found on this computer.',
                                                'action': {'view': 'computer', 'label': 'Check this computer'}}},
            {'id': 'presentation', 'name': 'Presentation Studio', 'installed': True, 'running': False,
             'configured_path': '', 'path': '/opt/p', 'readiness': {
                 'state': 'done', 'label': 'Can open', 'detail': 'Setup, Claude Code and Git found.', 'action': None}}]}
        look = {'checked_at': '2026-10-30T12:00:00+00:00', 'ready': False, 'items': [
            {'name': 'Git identity', 'ready': False, 'optional': False, 'detail': 'Set it.'},
            {'name': 'Codex', 'ready': False, 'optional': True, 'detail': 'Not found'}]}
        walk = "const walk = node => [node, ...(node.children || []).flatMap(walk)];"
        shots = self.page([
            {'home': home}, {'snapshot': 'cards', 'ids': ['computer-summary']},
            {'responses': {'computer': {'computer': look}}},
            {'run': '(async () => {' + walk + " walk($('#studio-list')).find(node => /studio-recover/"
                    ".test(node.className || '')).fire('click');"
                    " for (let i = 0; i < 20; i += 1) await null; })()"},
            {'snapshot': 'checked', 'ids': ['computer-summary', 'check'], 'read': []}])
        cards = {card['studio']: card for card in shots['cards']['cards']}
        self.assertEqual(cards['blog']['status'], ['review', 'Needs setup'])
        self.assertEqual(cards['blog']['detail'], 'Git was not found on this computer.')
        self.assertEqual(cards['blog']['recover'], 'Check this computer')
        self.assertEqual((cards['presentation']['status'], cards['presentation']['recover']),
                         (['done', 'Ready to start'], None))
        self.assertIn('checked only when you ask', shots['cards']['words']['computer-summary'])
        # The recovery is a local look at this computer, and the summary then says what it found.
        urls = [request['url'] for request in shots['checked']['requests']]
        self.assertEqual([url.split('/api/')[1] for url in urls], ['computer'])
        self.assertFalse(shots['checked']['hidden']['check'])
        self.assertEqual(shots['checked']['words']['computer-summary'],
                         'Missing: Git identity. This computer says how to fix it.')


    def test_an_unanswered_refresh_draws_each_readiness_line_once(self):
        # Home refreshes every few seconds. While Marketing Studio does not answer, the first
        # failed read marks each card Not checked; later ones leave the card as it is, so a
        # focused control in it keeps its focus.
        probe = (
            "globalThis.swaps = 0; const card = document.createElement('div'); card.dataset.studio = 'blog';"
            "let current = document.createElement('div');"
            "const wire = line => { line.closest = () => card; line.replaceWith = next => { swaps += 1; wire(next); current = next; }; };"
            "wire(current); document.querySelectorAll = selector => selector === '.studio-readiness' ? [current] : [];"
            "globalThis.lineNow = () => current;")
        shots = self.page([{'home': self.SHOWN}, {'run': probe}, {'responses': {'home-status': {'error': 'Not answering.'}}},
                           {'run': 'refreshHomeStatus()'}, {'wait': True},
                           {'run': "globalThis.after = [swaps, JSON.parse(lineNow().dataset.ready).label]"},
                           {'run': 'refreshHomeStatus()'}, {'wait': True},
                           {'run': 'refreshHomeStatus()'}, {'wait': True},
                           {'run': 
                                   "globalThis.result = JSON.stringify([after, swaps]);"
                                   "document.querySelector('#readiness-probe').textContent = result;"},
                           {'snapshot': 'probe', 'read': ['#readiness-probe']}])
        first, total = json.loads(shots['probe']['read']['#readiness-probe']['text'])
        self.assertEqual(first, [1, 'Not checked'])
        self.assertEqual(total, 1, 'later failed reads leave the readiness line as it is')


if __name__ == '__main__':
    unittest.main()
