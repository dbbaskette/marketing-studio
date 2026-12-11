"""Each studio offers a way back to the Marketing Studio tab that opened it.

Marketing Studio adds its own address to the link of a studio it opens. The studio accepts
it only for the same scheme and host on another port, and then shows a link that targets
the Marketing Studio tab by name. A phone cannot bring another tab forward, so there Marketing
Studio opens the studio in its own tab and says so (back=tab); the way back then leaves in that
same tab, where Marketing Studio still holds its key.

A studio page can also be reached without that link: an old tab, a bookmark, a link from the
terminal. Marketing Studio therefore tells each studio it starts the port of its home page, the
studio's server names that port on its HTML page, and the page builds the way back from it on
its own host.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

import marketing_studio  # noqa: F401  (puts the shared core on the path)
from studio_core.server import for_product as server_for, suite_port, with_suite_port

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / 'core/studio_core/setup_web/app.js'
SHELL = ROOT / 'core/studio_core/deck_web/shell.js'
STUDIOS = (
    ROOT / 'studios/blog/skills/blog-studio/assets/management',
    ROOT / 'studios/presentation/skills/presentation-studio/scripts/desk',
    ROOT / 'studios/training/skills/training-studio/scripts/desk',
    ROOT / 'studios/infographic/runner/web',
)
HERE = {'protocol': 'http:', 'hostname': '127.0.0.1', 'port': '8791'}
CASES = [
    ('#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790', 'http://127.0.0.1:8790'),
    ('#abc&home=http%3A%2F%2F127.0.0.1%3A8790', 'http://127.0.0.1:8790'),
    ('#token=abc', ''),
    ('', ''),
    ('#token=abc&home=http%3A%2F%2Felsewhere.example%3A8790', ''),
    ('#token=abc&home=https%3A%2F%2F127.0.0.1%3A8790', ''),
    ('#token=abc&home=http%3A%2F%2F127.0.0.1%3A8791', ''),
    ('#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790%2Fapi', ''),
    ('#token=abc&home=javascript%3Aalert(1)', ''),
    ('#token=abc&home=http%3A%2F%2F127.0.0.1%3A99999', ''),
]
# The port Marketing Studio names on a studio's page, and the way back each one gives.
PORTS = [
    ('8790', 'http://127.0.0.1:8790'),
    ('65535', 'http://127.0.0.1:65535'),
    ('8791', ''),
    ('0', ''),
    ('65536', ''),
    ('99999', ''),
    ('08790', ''),
    ('-1', ''),
    ('87 90', ''),
    ('8790/api', ''),
    ('abc', ''),
    ('', ''),
    (None, ''),
]
class SuiteLinks(HTMLParser):
    """Inspect the return-link contract while allowing decorative child icons."""

    def __init__(self, source):
        super().__init__()
        self.links = []
        self.active = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag == 'a' and dict(attrs).get('id') == 'go-suite':
            self.active = {'attrs': dict(attrs), 'text': ''}
            self.links.append(self.active)

    def handle_data(self, data):
        if self.active is not None:
            self.active['text'] += data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.active = None


def function(source: str, name: str) -> str:
    found = re.search(r'function ' + name + r'\([^)]*\) \{[\s\S]*?\n\}', source)
    if not found:
        raise AssertionError(name + ' is not defined as a top-level function')
    return found.group(0)


# The way back is the shell kit's one implementation (StudioShell.suite), which every studio
# page loads before its own script. This loads the real shell.js over a stand-in page and names
# its helpers as the studios once did. Its tab memory is whatever `sessionStorage` the test's
# own script defines, looked up when a helper runs; a script that defines none has no tab memory.
SUITE = '''const SHELL_PATH = ''' + json.dumps(str(SHELL)) + ''';
const StudioShellSuite = (() => {
  const vm = require('node:vm');
  const context = vm.createContext({
    document: {body: {dataset: {}}, documentElement: {style: {}}, querySelector: () => null,
      querySelectorAll: () => [], readyState: 'loading', addEventListener() {}},
    navigator: {platform: ''}, location: {hash: '', protocol: '', hostname: '', port: ''},
    get sessionStorage() {
      try { return sessionStorage; } catch (_) { throw new ReferenceError('sessionStorage is not defined'); }
    },
    URLSearchParams});
  vm.runInContext(require('node:fs').readFileSync(SHELL_PATH, 'utf8') + '\\nthis.StudioShell = StudioShell;', context);
  return context.StudioShell.suite;
})();
const suiteHome = (hash, here) => StudioShellSuite.home(hash, here);
const rememberedSuiteHome = (here) => StudioShellSuite.remembered(here);
const suiteReturn = (home, hash, here) => StudioShellSuite.returnTo(home, hash, here);
const suitePort = (port, here) => StudioShellSuite.port(port, here);
const suiteBack = (hash) => StudioShellSuite.back(hash);
'''


@unittest.skipUnless(shutil.which('node'), 'needs Node.js')
class SuiteLinkTests(unittest.TestCase):
    def evaluate(self, source: str, expression: str):
        done = subprocess.run(['node', '-e', source + '\nprocess.stdout.write(JSON.stringify('
                               + expression + '));'], capture_output=True, text=True, timeout=10)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_every_studio_uses_the_shell_kits_one_way_back(self):
        for folder in STUDIOS:
            with self.subTest(studio=folder.relative_to(ROOT).as_posix()):
                text = (folder / 'app.js').read_text()
                for name in ('suiteHome', 'rememberedSuiteHome', 'suiteReturn', 'suitePort', 'suiteBack'):
                    self.assertNotIn('function ' + name + '(', text)
                self.assertIn('shellSuite.returnTo(', text)
                self.assertIn('shellSuite.back(', text)
                # A page whose shell kit did not load (or an older one without `suite`) still
                # runs, with no way back: the script reaches the kit's way back only through
                # `shellSuite`, which is null then, never through StudioShell.suite directly.
                guard = "const shellSuite = typeof StudioShell !== 'undefined' && StudioShell.suite ? StudioShell.suite : null;"
                self.assertEqual(text.count(guard), 1)
                code = '\n'.join(line for line in text.replace(guard, '').splitlines()
                                  if not line.lstrip().startswith('//'))
                self.assertNotIn('StudioShell.suite', code)
                # The shell kit is loaded before the studio's own script.
                page = (folder / 'index.html').read_text()
                self.assertLess(page.index('shell.js"'), page.index('app.js"'))
        shell = SHELL.read_text()
        self.assertIn('home: suiteHome, remembered: rememberedSuiteHome, returnTo: suiteReturn,', shell)

    def test_return_keys_are_fragment_only_and_bound_to_the_validated_home(self):
        source = SUITE + '\nconst here = ' + json.dumps(HERE) + ''';
let saved = null;
const sessionStorage = {getItem: () => saved, setItem: (name, value) => {saved = value;}};
const home = 'http://127.0.0.1:8790';
const initial = '#home=' + encodeURIComponent(home) + '&homeToken=synthetic-home-key';
const first = suiteReturn(home, initial, here);
const restored = suiteReturn(home, '', here);
const other = suiteReturn('http://127.0.0.1:8792', '', here);
const external = suiteReturn('http://outside.invalid:8790', initial, here);
saved = null;
const invalid = suiteReturn(home, '#home=' + encodeURIComponent(home) + '&homeToken=' + encodeURIComponent('invalid&query=key'), here);
'''
        found = self.evaluate(source, '[first, restored, other, external, invalid]')
        self.assertEqual(found, ['http://127.0.0.1:8790/#token=synthetic-home-key',
                                 'http://127.0.0.1:8790/#token=synthetic-home-key',
                                 'http://127.0.0.1:8792/', '', 'http://127.0.0.1:8790/'])

    def test_a_home_kept_in_the_tab_is_used_only_with_a_valid_key(self):
        source = SUITE + '\nconst here = ' + json.dumps(HERE) + ''';
let saved = null;
const sessionStorage = {getItem: () => saved, setItem: (name, value) => {saved = value;}};
const kept = (value) => { saved = JSON.stringify(value); return rememberedSuiteHome(here); };
'''
        found = self.evaluate(source, '[kept({home: "http://127.0.0.1:8790", token: "synthetic-home-key"}), '
                                      'kept({home: "http://127.0.0.1:8790", token: "short"}), '
                                      'kept({home: "http://outside.invalid:8790", token: "synthetic-home-key"}), '
                                      'kept({home: "http://127.0.0.1:8791", token: "synthetic-home-key"}), '
                                      'kept(null)]')
        self.assertEqual(found, ['http://127.0.0.1:8790', '', '', '', ''])

    def test_return_link_works_without_tab_storage(self):
        source = SUITE + '\nconst sessionStorage = {getItem: () => {throw Error("disabled");}};'
        found = self.evaluate(source, 'suiteReturn("http://127.0.0.1:8790", '
                              '"#home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=synthetic-home-key", '
                              + json.dumps(HERE) + ')')
        self.assertEqual(found, 'http://127.0.0.1:8790/#token=synthetic-home-key')
        self.assertEqual(self.evaluate(SUITE, 'rememberedSuiteHome(' + json.dumps(HERE) + ')'), '')

    def test_studios_accept_only_marketing_studio_on_the_same_host(self):
        found = self.evaluate(SUITE, json.dumps([hash for hash, _ in CASES])
                              + '.map((hash) => suiteHome(hash, ' + json.dumps(HERE) + '))')
        self.assertEqual(found, [wanted for _, wanted in CASES])

    def test_studios_find_marketing_studio_by_the_port_their_page_names(self):
        lan = {'protocol': 'http:', 'hostname': '192.168.1.20', 'port': '51234'}
        found = self.evaluate(SUITE, json.dumps([port for port, _ in PORTS])
                              + '.map((port) => suitePort(port, ' + json.dumps(HERE) + '))')
        self.assertEqual(found, [wanted for _, wanted in PORTS])
        # On the private network the home page shares this page's host as well.
        self.assertEqual(self.evaluate(SUITE, 'suitePort("8790", ' + json.dumps(lan) + ')'),
                         'http://192.168.1.20:8790')
        for folder in STUDIOS:
            with self.subTest(studio=folder.relative_to(ROOT).as_posix()):
                text = (folder / 'app.js').read_text()
                # The link's own address comes first, then the page's port, then the tab's memory.
                wiring = text[text.index('shellSuite.home('):]
                key = 'infographic-studio-home' if folder.name == 'web' else 'marketing-studio-home'
                wiring = wiring[:wiring.index("sessionStorage.getItem('" + key + "')")]
                self.assertIn('shellSuite.port(document.body?.dataset?.suitePort, ', wiring)
                self.assertIn('shellSuite.remembered(', wiring)

    def test_marketing_studio_names_itself_in_studio_links(self):
        text = HOME.read_text()
        self.assertIn("if (!standalone) window.name = 'marketing-studio';", text)
        source = 'const location = {origin: "http://127.0.0.1:8790"}; const token = "home-fixture-token";\n' + function(text, 'withHome')
        found = self.evaluate(source, '[withHome("http://127.0.0.1:8791/#token=abc"), '
                                      'withHome("http://127.0.0.1:8792/#abc")]')
        self.assertEqual(found, ['http://127.0.0.1:8791/#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=home-fixture-token',
                                 'http://127.0.0.1:8792/#abc&home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=home-fixture-token'])

    def test_a_phone_opens_a_studio_in_the_same_tab_and_says_so(self):
        text = HOME.read_text()
        source = 'const location = {origin: "http://127.0.0.1:8790"}; const token = "home-fixture-token";\n' + function(text, 'withHome')
        found = self.evaluate(source, '[withHome("http://127.0.0.1:8791/#token=abc", true), '
                                      'withHome("http://127.0.0.1:8791/#token=abc", false)]')
        self.assertEqual(found, ['http://127.0.0.1:8791/#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=home-fixture-token&back=tab',
                                 'http://127.0.0.1:8791/#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=home-fixture-token'])
        chosen = self.evaluate(function(text, 'inThisTab'), json.dumps([
            ['(pointer: coarse)'], ['(max-width: 52rem)'], [], ['(hover: hover)']])
            + '.map((matching) => inThisTab((query) => matching.some((m) => query.includes(m))))')
        self.assertEqual(chosen, [True, True, False, False])
        self.assertIn('if (inThisTab(', text)

    def test_studios_leave_in_the_same_tab_when_opened_in_it(self):
        hashes = ['#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=home-fixture-token&back=tab',
                  '#abc&home=http%3A%2F%2F127.0.0.1%3A8790&homeToken=home-fixture-token&back=tab',
                  '#token=abc&home=http%3A%2F%2F127.0.0.1%3A8790', '#token=abc&back=other', '']
        found = self.evaluate(SUITE, json.dumps(hashes) + '.map((hash) => suiteBack(hash))')
        self.assertEqual(found, [True, True, False, False, False])
        for folder in STUDIOS:
            with self.subTest(studio=folder.relative_to(ROOT).as_posix()):
                source = (folder / 'app.js').read_text()
                wiring = source + (folder / 'runner.js').read_text() \
                    if (folder / 'runner.js').exists() else source
                self.assertIn('shellSuite.back(', source)
                self.assertIn("removeAttribute('target')", wiring)
                self.assertIn('marketing-studio-back', wiring)

    def test_a_new_link_in_an_open_tab_is_used(self):
        text = HOME.read_text()
        found = self.evaluate(function(text, 'linkKey'), json.dumps([
            ['#token=abc', False], ['#token=abc&view=settings', False], ['#abc', True],
            ['#abc', False], ['', False], ['#home=x', True]])
            + '.map(([hash, bare]) => linkKey(hash, bare))')
        self.assertEqual(found, ['abc', 'abc', 'abc', '', '', ''])
        self.assertIn("window.addEventListener('hashchange'", text)
        self.assertIn("window.addEventListener('hashchange'", (STUDIOS[0] / 'runner.js').read_text())

    def test_studio_pages_hold_a_hidden_link_back(self):
        for folder in STUDIOS:
            with self.subTest(studio=folder.relative_to(ROOT).as_posix()):
                links = SuiteLinks((folder / 'index.html').read_text()).links
                self.assertEqual(len(links), 1)
                attrs = links[0]['attrs']
                self.assertEqual(set(attrs['class'].split()), {'nav-item', 'suite-link'})
                self.assertEqual(attrs['target'], 'marketing-studio')
                self.assertIn('hidden', attrs)
                self.assertNotIn('href', attrs)
                self.assertEqual(links[0]['text'].strip(), 'Marketing Studio')


class SuitePortTests(unittest.TestCase):
    """A studio Marketing Studio started names the home page's port on its page, and only then."""

    def test_only_a_valid_port_is_taken(self):
        for value, wanted in (('8790', 8790), ('1', 1), ('65535', 65535), ('0', None), ('65536', None),
                              ('123456', None), ('-1', None), (' 8790', None), ('8790\n', None),
                              ('\u0663', None), ('abc', None), ('', None)):
            with self.subTest(value=value):
                self.assertEqual(suite_port({'MARKETING_STUDIO_HOME_PORT': value}), wanted)
        self.assertIsNone(suite_port({}))

    def test_the_port_goes_on_the_body_only(self):
        page = b'<!doctype html><html><body data-product="Training Studio"><p>x</p></body></html>'
        self.assertEqual(with_suite_port(page, 8790), page.replace(
            b'<body data-product', b'<body data-suite-port="8790" data-product'))
        self.assertEqual(with_suite_port(b'<body>', 8790), b'<body data-suite-port="8790">')
        self.assertEqual(with_suite_port(page, None), page)
        self.assertEqual(with_suite_port(b'<bodyguard>', 8790), b'<bodyguard>')
        self.assertEqual(with_suite_port(b'no page', 8790), b'no page')

    def test_a_studio_server_names_the_port_on_its_html_page_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            pages = Path(folder)
            (pages / 'index.html').write_text('<html><body data-product="Fixture Studio"></body></html>')
            (pages / 'app.js').write_text("document.body.dataset.suitePort;\n")
            served = server_for('_suite_port_fixture', 'Fixture Studio', 'X-Fixture-Token', pages,
                                {'/': ('index.html', 'text/html; charset=utf-8'),
                                 '/app.js': ('app.js', 'text/javascript; charset=utf-8')},
                                None, ValueError)
            page = served.Page(4321)

            class Headers(dict):
                def get_all(self, name, default=None):
                    return [self[name]] if name in self else default

            headers = Headers(Host='127.0.0.1:4321')
            for value, wanted in (('8790', True), ('0', False), ('x', False), (None, False)):
                with self.subTest(value=value):
                    environment = {key: item for key, item in os.environ.items()
                                   if key != 'MARKETING_STUDIO_HOME_PORT'}
                    if value is not None:
                        environment['MARKETING_STUDIO_HOME_PORT'] = value
                    with mock.patch.dict(os.environ, environment, clear=True):
                        html = page.answer('/', headers)[2]
                        script = page.answer('/app.js', headers)[2]
                    self.assertEqual(b'<body data-suite-port="8790" ' in html, wanted)
                    self.assertEqual(html.count(b'data-suite-port'), int(wanted))
                    self.assertEqual(script, b"document.body.dataset.suitePort;\n")


if __name__ == '__main__':
    unittest.main()
