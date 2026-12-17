"""One look across every page: page stylesheets lay out their own parts and nothing else.

`ui-kit/style.css` owns the tokens, the shell and the controls. A page's stylesheet may
place a shared control (its size, gaps, grid cell) but never redraw it, may not style bare
controls or headings for the whole page, and takes every colour from a token.

The guard reads selectors. It cannot see a page class that sits on the same element as a
shared one (`class="card studio-card"`), and it does not read nested CSS rules; review
those by hand.
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'ui-kit/style.css'
PAGE_STYLES = (
    ROOT / 'core/studio_core/setup_web/home.css',
    ROOT / 'studios/blog/skills/blog-studio/assets/management/blog.css',
    ROOT / 'studios/presentation/skills/presentation-studio/scripts/desk/deck.css',
    ROOT / 'core/studio_core/deck_web/deck-panels.css',
    ROOT / 'studios/infographic/runner/web/infographic.css',
)
# Folders whose style.css and markdown.js are links into ui-kit/, never copies.
LINKED = (
    *sorted(ROOT.glob('studios/*/skills/*/scripts/desk')),
    ROOT / 'studios/blog/skills/blog-studio/assets/management',
    ROOT / 'core/studio_core/setup_web',
    ROOT / 'marketing_studio/web',
    ROOT / 'studios/infographic/runner/web',
)
PHONE = '(max-width:52rem)'
APP_PAGES = (
    ROOT / 'core/studio_core/setup_web/index.html',
    ROOT / 'studios/blog/skills/blog-studio/assets/management/index.html',
    ROOT / 'studios/presentation/skills/presentation-studio/scripts/desk/index.html',
    ROOT / 'studios/training/skills/training-studio/scripts/desk/index.html',
    ROOT / 'studios/infographic/runner/web/index.html',
)
# Each static page and the folder it is served from. Its stylesheet must be inside that folder.
STATIC_PAGES = {
    ROOT / 'studios/blog/preview/blog-studio.html': ROOT / 'studios/blog',
}
SHELL = (('backdrop',), ('window',), ('sidebar', 'glass'), ('toolbar', 'glass'), ('page',))
COMPONENTS = ('.pick-card', '.pick-cards', '.workflow-steps', '.workflow-step', '.dialog',
              '.dialog-header', '.dialog-content', '.dialog-form', 'label.field',
              'label.seg-option', '.input-typed', '.filter-bar', '.more-filters', '.filters-toggle',
              '.panel-heading', '.select-page', '.selection-bar', '.selection-count',
              '.selection-actions', '.create-flow', '.create-step', '.create-foot',
              '.sheet-heading', '.intake-outcome', '.intake-advanced', '.stack', '.page-head', '.research-choices', '.site-choices',
              '.check', '.parts', '.parts-toggle', '.parts-list', '.parts-group',
              '.parts-group-title', '.parts-items', '.parts-item', '.parts-name', '.parts-state')
SHARED = frozenset({
    'backdrop', 'window', 'sidebar', 'nav-item', 'glass', 'content', 'toolbar-wrap', 'toolbar',
    'page', 'button', 'button-filled', 'button-quiet', 'button-danger', 'button-round', 'field',
    'field-label', 'input', 'input-typed', 'field-hint', 'segmented', 'seg-option', 'chips',
    'chip', 'pick-cards', 'pick-card', 'pick-title', 'pick-says', 'workflow-steps',
    'workflow-step', 'card', 'paper', 'table', 'callout', 'large-title', 'lede', 'card-title',
    'sheet-part', 'state', 'bead', 'tag', 'toasts', 'toast', 'notice', 'sheet', 'dialog',
    'dialog-header', 'dialog-content', 'dialog-form', 'menu', 'filter-bar', 'more-filters',
    'filters-toggle', 'panel-heading', 'select-page', 'selection-bar', 'selection-count',
    'selection-actions', 'create-flow', 'create-step', 'create-foot', 'sheet-heading', 'stack',
    'page-head', 'research-choices', 'site-choices', 'check', 'parts', 'parts-toggle',
    'parts-toggle-label', 'parts-toggle-mark', 'parts-list', 'parts-group', 'parts-group-title',
    'parts-items', 'parts-item', 'parts-name', 'parts-state'})
# The parts Blog Studio drew first, now the kit's, with Blog Studio's values (main efdaa11).
# Each selector's declarations, top level and inside the phone query.
MOVED = {
    '': {
        '.filter-bar': 'display:flex;gap:.7rem;flex-wrap:wrap;align-items:end;margin:0 0 1rem',
        '.filter-bar .search': 'flex:2 1 14rem;min-width:12rem',
        '.filter-bar>.field:not(.search)': 'flex:1 1 9rem;min-width:8rem',
        '.more-filters': 'flex-basis:100%;min-width:0',
        '.more-filters>summary': 'min-height:44px;display:list-item;padding-top:.65rem',
        '.more-filters>.field': 'max-width:20rem;margin-top:.4rem',
        '.filters-toggle': 'display:none',
        '.panel-heading': 'display:flex;justify-content:space-between;gap:1rem;align-items:center',
        '.select-page': 'font-size:.95rem;min-height:44px',
        '.selection-bar': 'position:sticky;top:calc(4.6rem + .6rem);z-index:4;display:flex;'
                          'flex-wrap:wrap;align-items:center;gap:.5rem 1rem;margin:0 0 1rem;'
                          'padding:.6rem .8rem;border-radius:16px',
        '.selection-bar .selection-count': 'flex:1 1 12rem;min-width:0;margin:0',
        '.selection-bar .bar': 'gap:.45rem',
        '.create-flow>*+*': 'margin-top:1rem',
        '.create-step': 'padding-top:.9rem;border-top:1px solid var(--hair)',
        '.create-step:first-child': 'padding-top:0;border-top:0',
        '.create-step>*+*': 'margin-top:.6rem',
        '.create-foot': 'justify-content:flex-start',
        '.sheet-heading': 'position:sticky;top:0;z-index:1;display:flex;align-items:center;'
                          'justify-content:space-between;gap:1rem;background:var(--sheet-fill);'
                          'border-bottom:1px solid var(--hair);padding-bottom:.75rem',
        '.sheet-heading .sheet-title': 'margin:0;min-width:0;overflow-wrap:anywhere',
        '.sheet-heading .button': 'flex-shrink:0',
        '.stack>*+*': 'margin-top:1.1rem',
        '.page-head': 'margin-bottom:1.1rem;display:flex;flex-wrap:wrap;align-items:center;'
                      'justify-content:space-between;gap:.5rem 1.5rem',
        '.page-head>.lede': 'flex:1 1 28rem;min-width:0;margin:0',
        '.research-choices': 'border:0;margin:0;padding:0;min-width:0;display:flex;'
                             'flex-wrap:wrap;gap:.5rem 1.25rem;align-items:center',
        '.research-choices legend': 'padding:0;margin:0 0 .4rem',
        '.research-choices[hidden]': 'display:none',
        '.site-choices[hidden]': 'display:none',
        '.site-choices': 'display:grid;gap:.6rem;margin-top:.75rem;padding:.75rem;'
                         'border:1px solid var(--hair);border-radius:12px;background:var(--paper)',
        '.site-choices .check span': 'overflow-wrap:anywhere',
        '.check': 'display:flex;gap:.7rem;align-items:center;font-weight:400',
        '.check input': 'width:auto',
    },
    '(max-width:52rem)': {
        '.selection-bar': 'position:fixed;top:auto;left:max(var(--gutter),env(safe-area-inset-left));'
                          'right:max(var(--gutter),env(safe-area-inset-right));'
                          'margin:0;gap:.4rem .6rem;padding:.55rem .65rem',
        # Its bottom and z-index changed on purpose: test_bars_sit_above_the_tab_bar_on_a_phone.
        '.selection-bar .bar': 'flex:1 1 100%',
        '.selection-bar .selection-actions': 'display:grid;grid-template-columns:1fr 1fr;gap:.4rem',
        '.selection-bar .selection-actions>.button-filled': 'grid-column:1 / -1',
        '.selection-bar .button': 'padding-inline:.6rem;min-width:0;white-space:normal',
        '.filters-toggle': 'display:inline-flex',
        '.filter-bar:not(.filters-open)>.field:not(.search)': 'display:none',
        '.filter-bar:not(.filters-open)>.more-filters': 'display:none',
        '.filter-bar .search': 'flex-basis:100%',
        '.more-filters>.field': 'max-width:none',
    },
}
ELEMENTS = frozenset({'a', 'button', 'dialog', 'h1', 'h2', 'h3', 'h4', 'input', 'label',
                      'select', 'summary', 'textarea', 'table', 'thead', 'tbody', 'tr', 'th',
                      'td'})
ROOTS = frozenset({'html', 'body'})
LAYOUT = re.compile(
    r'(display|flex(-[a-z]+)?|grid(-[a-z]+)*|gap|row-gap|column-gap|order|align-[a-z]+|'
    r'justify-[a-z]+|place-[a-z]+|(min-|max-)?(width|height|inline-size|block-size)|'
    r'(margin|padding|inset)(-[a-z]+)*|'
    r'position|top|right|bottom|left|z-index|overflow(-[a-z]+)?|white-space|'
    r'text-align|overflow-wrap|word-break|box-sizing|touch-action|aspect-ratio)')
COLOUR = re.compile(r'#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklch|oklab|color)\(|'
                    r'(?<![\w-])(?:white|black|red|green|blue|yellow|orange|purple|pink|gray|grey|'
                    r'silver|navy|teal)(?![\w-])', re.I)


def uncommented(css: str) -> str:
    return re.sub(r'/\*.*?\*/', '', css, flags=re.S)


def rules(css: str):
    """Each style rule as (selector list, declarations), at any depth, in order."""
    for match in re.finditer(r'([^{}]+)\{([^{}]*)\}', uncommented(css)):
        # Text before the last ';' is a statement such as @import or @layer, not the selector.
        selector = match.group(1).rsplit(';', 1)[-1].strip()
        if selector.startswith('@') or re.fullmatch(r'(from|to|[\d.]+%)(\s*,\s*(from|to|[\d.]+%))*', selector):
            continue
        yield selector, match.group(2)


def split_top(text: str, marks: str):
    """Split at any of marks outside brackets and quotes."""
    parts, depth, quote, start = [], 0, '', 0
    for at, char in enumerate(text):
        if quote:
            quote = '' if char == quote else quote
        elif char in '"\'':
            quote = char
        elif char in '([':
            depth += 1
        elif char in ')]':
            depth -= 1
        elif depth == 0 and char in marks:
            parts.append(text[start:at])
            start = at + 1
    return [part for part in parts + [text[start:]] if part.strip()]


def styled(compound: str):
    """The classes and element names a compound styles. :not() and :has() arguments and
    attribute values do not count; :is() and :where() arguments do."""
    text = re.sub(r'\[[^\]]*\]', '', compound)
    text = re.sub(r':(not|has)\((?:[^()]|\([^()]*\))*\)', '', text)
    classes = set(re.findall(r'\.([A-Za-z0-9_-]+)', text))
    tags = set(re.findall(r'(?:^|[(,]\s*)([a-z][a-z0-9]*)', text))
    return classes, tags, text


def selectors(listed: str):
    """Each selector in a list, with what its last compound styles and whether anything
    narrower than an element or the page root scopes it."""
    for one in split_top(listed, ','):
        one = ' '.join(one.split())
        last = split_top(one, ' >+~')[-1]
        classes, tags, _ = styled(last)
        scoped = re.search(r'[.#]', styled(one)[2]) is not None
        yield one, classes, tags | ({'*'} if last.startswith(('*', ':root')) else set()), scoped


def properties(block: str):
    return [part.split(':', 1)[0].strip().lower() for part in block.split(';') if ':' in part]


def colours(css: str):
    """Literal colours in declarations. Selectors such as #add-source are not colours."""
    values = ' '.join(block for _, block in re.findall(r'([^{}]*)\{([^{}]*)\}', uncommented(css)))
    values = re.sub(r'url\([^)]*\)', '', values)
    return sorted({match.group(0) for match in COLOUR.finditer(values)})


def problems(css: str) -> list[str]:
    found = []
    literal = colours(css)
    if literal:
        found.append(f'literal colours {", ".join(literal)}: use a token from ui-kit/style.css')
    for listed, block in rules(css):
        for whole, classes, tags, scoped in selectors(listed):
            if not scoped and tags & ELEMENTS:
                found.append(f'{whole}: styles every {"/".join(sorted(tags & ELEMENTS))} on the page')
                continue
            if classes & SHARED or tags & (ELEMENTS | ROOTS) or (not scoped and '*' in tags):
                drawn = [name for name in properties(block) if not LAYOUT.fullmatch(name)]
                if drawn:
                    found.append(f'{whole}: redraws a shared control ({", ".join(drawn)})')
    return found


def plain(text: str, value: bool = False) -> str:
    """A selector or a value with its spacing and leading zeros made one way."""
    text = ' '.join(text.split())
    text = re.sub(r'\s*([,;])\s*' if value else r'\s*([>~;,]|\+(?=\s*[*.#a-z:\[]))\s*', r'\1', text)
    return re.sub(r'(?<![\d.\w-])0\.', '.', re.sub(r':\s+', ':', text)).strip(';')


def contexts(css: str):
    """Each style rule as (the at-rule it sits in or '', selector, declarations)."""
    css, at, start, found = uncommented(css), [], 0, []
    for index, char in enumerate(css):
        if char == '{':
            head = css[start:index].rsplit(';', 1)[-1].strip()
            at.append(head)
            start = index + 1
        elif char == '}':
            head = at.pop() if at else ''
            if not head.startswith('@'):
                outer = next((plain(a.split(None, 1)[1]) for a in reversed(at) if a.startswith('@media')), '')
                found.append((outer, head, css[start:index]))
            start = index + 1
    return found


def declared(css: str) -> dict:
    """Selector to {property: value} for each context, rules of one selector merged."""
    out = {}
    for context, listed, block in contexts(css):
        for one in split_top(listed, ','):
            into = out.setdefault(context, {}).setdefault(plain(one), {})
            for part in block.split(';'):
                if ':' in part:
                    name, value = part.split(':', 1)
                    into[name.strip().lower()] = plain(value, True)
    return out


def rem(value: str) -> float:
    """A length in rem: 2.75rem is 2.75 and 44px is 2.75."""
    if value.endswith('rem'):
        return float(value[:-3])
    if value.endswith('px'):
        return float(value[:-2]) / 16
    raise ValueError(value)


def wanted(text: str) -> dict:
    return {name: plain(value, True) for name, value in (part.split(':', 1) for part in text.split(';'))}


def inline_styles(html: str) -> str:
    return '\n'.join(re.findall(r'<style\b[^>]*>(.*?)</style>', html, flags=re.S))


def stylesheets(html: str) -> list[str]:
    return re.findall(r'<link\b[^>]*\brel="stylesheet"[^>]*\bhref="([^"]+)"', html)


def missing_classes(html: str, wanted) -> list[str]:
    """Each wanted set of classes that no single element carries."""
    present = [set(found.split()) for found in re.findall(r'\bclass="([^"]*)"', html)]
    return [' '.join(names) for names in wanted if not any(set(names) <= found for found in present)]


class SharedLookTests(unittest.TestCase):
    maxDiff = None

    def test_kit_defines_every_shared_component(self):
        kit = KIT.read_text()
        missing = [name for name in COMPONENTS if not re.search(re.escape(name) + r'\s*[{,:\[>]', kit)]
        self.assertEqual(missing, [], 'ui-kit/style.css does not define these')

    def test_page_stylesheets_only_lay_out(self):
        for sheet in PAGE_STYLES:
            with self.subTest(sheet=sheet.relative_to(ROOT).as_posix()):
                self.assertEqual(problems(sheet.read_text()), [])

    def test_all_five_apps_have_one_look(self):
        # The liquid pilot is the kit's own look now: no stylesheet, page or script opts a
        # page into it, or out of it.
        found = []
        for suffix in ('*.css', '*.html', '*.js'):
            for path in ROOT.rglob(suffix):
                parts = path.relative_to(ROOT).parts
                # .claude holds other checkouts of this repository (worktrees), not this one.
                if {'.git', '.claude', 'node_modules', 'tests'} & set(parts):
                    continue
                if path.is_symlink():
                    continue
                text = path.read_text(encoding='utf-8', errors='replace')
                if 'data-pilot' in text or 'dataset.pilot' in text:
                    found.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(found, [])

    def test_the_look_is_the_kits_own(self):
        # The rules docs/design/ui-kit.md lists under "The look": round, roomy and soft.
        kit = declared(KIT.read_text())
        top, phone = kit[''], kit[PHONE]
        look = {
            ':root': 'card-round:24px',
            '.card': 'padding:1.5rem;border-radius:var(--card-round);box-shadow:var(--soft-shadow)',
            '.card-title': 'color:var(--ink);font-size:1.1rem',
            '.button': 'min-height:44px;border-radius:999px;background:var(--control-face);'
                       'border:1px solid var(--control-line)',
            '.input': 'border:1px solid var(--control-line);border-radius:14px',
            '.window': 'grid-template-columns:15.5rem minmax(0,1fr)',
            '.nav-item': 'min-height:46px;border-radius:14px',
            '.toolbar': 'min-height:4.6rem',
            '.page': 'padding-top:2.8rem',
            '.dialog': 'border-radius:28px',
            '.sheet': 'border-radius:28px',
            '.tag': 'border-radius:999px;background:var(--well);border:1px solid transparent',
            '.desk-flow-stages .desk-flow-step': 'padding:.5rem .75rem',
        }
        for selector, block in look.items():
            want = {name.lstrip('-') if selector == ':root' else name: value
                    for name, value in wanted(block).items()}
            have = top.get(plain(selector), {})
            if selector == ':root':
                have = {name.lstrip('-'): value for name, value in have.items()}
            with self.subTest(selector=selector):
                self.assertEqual({name: have.get(name) for name in want}, want)
        for selector, block in {'.card': 'padding:1.25rem', '.dialog': 'border-radius:24px',
                                '.sheet': 'border-radius:24px', '.nav-item': 'min-height:49px',
                                '.toolbar': 'min-height:4.4rem', '.page': 'padding-top:1.6rem'}.items():
            want = wanted(block)
            with self.subTest(phone=selector):
                self.assertEqual({name: phone.get(plain(selector), {}).get(name) for name in want}, want)

    def test_only_work_under_way_moves(self):
        # A mark that keeps moving says something is running or waiting for the person; a
        # status that is simply true stands still.
        kit = re.sub(r'/\*.*?\*/', '', KIT.read_text(), flags=re.S)
        moving = [selector.strip() for selector, body in re.findall(r'([^{}]+)\{([^{}]*)\}', kit)
                  if re.search(r'animation\s*:[^;]*\binfinite\b', body)]
        under_way = ('[data-state="current"]', '[data-state="working"]', '[data-state="yours"]',
                     '[data-live="true"]', '[data-making="true"]', '.move-working-mark')
        for selector in moving:
            for one in selector.split(','):
                with self.subTest(selector=one.strip()):
                    self.assertTrue(any(mark in one for mark in under_way))
        # Infographic Studio draws a "current" bead for statements too: a saved infographic,
        # the route's step in hand and the ledger's current revision. Those stay still.
        self.assertIn('.ig-project-card:not([data-working]) .bead[data-state="current"]::before,\n'
                      '.ig-roadmap .bead[data-state="current"]::before,\n'
                      '.ig-ledger-item .bead[data-state="current"]::before { animation: none; }',
                      kit)

    def test_app_pages_share_the_shell(self):
        for page in APP_PAGES:
            html = page.read_text()
            with self.subTest(page=page.relative_to(ROOT).as_posix()):
                self.assertEqual([href.lstrip('/') for href in stylesheets(html)][:1], ['style.css'])
                self.assertEqual((page.parent / 'style.css').resolve(), KIT.resolve())
                self.assertEqual(missing_classes(html, SHELL), [])

    def test_app_pages_open_ready_for_a_phone_and_a_screen_reader(self):
        # Under a phone's notch and home bar, in either appearance, with the skip link's
        # target able to take the focus, the backdrop out of the reading order, and no button
        # that submits by accident. Each studio's page says what it needs without JavaScript;
        # shared setup (the first page) does not say so yet.
        for page in APP_PAGES:
            html = page.read_text()
            with self.subTest(page=page.relative_to(ROOT).as_posix()):
                viewport = re.search(r'<meta name="viewport" content="([^"]*)"', html)
                self.assertIn('viewport-fit=cover', viewport.group(1))
                self.assertIn('<meta name="color-scheme" content="light dark">', html)
                self.assertRegex(re.search(r'<main\b[^>]*>', html).group(0), r'\btabindex="-1"')
                backdrop = re.search(r'<div\b[^>]*\bclass="backdrop"[^>]*>', html).group(0)
                self.assertIn('aria-hidden="true"', backdrop)
                untyped = [tag for tag in re.findall(r'<button\b[^>]*>', html) if 'type=' not in tag]
                self.assertEqual(untyped, [])
                self.assertIn('<noscript>', html)

    def test_blog_studio_announces_a_summary_not_its_whole_table(self):
        # A live region around the whole results table read every row again on each change.
        # The count beside the list's heading is the line that is announced instead.
        html = APP_PAGES[1].read_text()
        self.assertEqual(re.search(r'<div id="results"[^>]*>', html).group(0), '<div id="results">')
        count = re.search(r'<span id="count"[^>]*>', html).group(0)
        self.assertIn('role="status"', count)
        self.assertIn('aria-live="polite"', count)

    def test_static_pages_use_the_kit(self):
        for page, served in STATIC_PAGES.items():
            html = page.read_text()
            with self.subTest(page=page.relative_to(ROOT).as_posix()):
                linked = [Path(os.path.normpath(page.parent / href)) for href in stylesheets(html)]
                self.assertIn(KIT.resolve(), [path.resolve() for path in linked])
                outside = [str(path) for path in linked if not path.is_relative_to(served)]
                self.assertEqual(outside, [], f'served from {served.relative_to(ROOT)}')
                self.assertEqual(missing_classes(html, (('toolbar', 'glass'),)), [])
                self.assertEqual(problems(inline_styles(html)), [])

    def test_blog_dialogs_take_the_shared_look(self):
        tags = re.findall(r'<dialog\b[^>]*>', APP_PAGES[1].read_text())
        self.assertTrue(tags)
        self.assertEqual([tag for tag in tags if missing_classes(tag, (('dialog',),))], [])

    def test_the_desk_draws_from_ui_kit(self):
        # The desk's parts are drawn by ui-kit/drafting.js, so their styles are the kit's too,
        # last in it, after the fallbacks, where they sat when Blog Studio's stylesheet drew
        # them. Blog Studio's stylesheet keeps only Review mode's placements of desk parts.
        desk = ('.desk-layout', '.desk-column', '.desk-aside', '.desk-part-head', '.desk-text',
                '.desk-note', '.desk-note-text', '.desk-working', '.desk-working-note',
                '.desk-problem', '.desk-stale', '.desk-save-state', '.desk-selection',
                '.desk-versions', '.desk-version', '.desk-compare-area', '.desk-compare',
                '.desk-plain', '.desk-steps', '.desk-clock', '.desk-finishing', '.desk-finish',
                '.desk-finish-head', '.desk-finish-title', '.desk-finish-body',
                '.desk-finish-sheet', '.desk-finish-tools', '.desk-proposal', '.desk-sides',
                '.desk-side', '.desk-quote', '.desk-edit', '.desk-comments', '.desk-comment',
                '.diff-add', '.diff-remove')
        # And the desk as a workbench beside its list of parts: until 90rem the draft keeps
        # the width, its sources following it and Finishing first.
        placements = {'.review-checking>.desk-working-note', '.review-status>.desk-working-note', '.review-fix>.desk-sides',
                      '.review-quick-list .desk-quote', '.desk-work[data-zone="work"]>.desk-layout',
                      '.desk-work[data-zone="work"]>.desk-layout.desk-finishing',
                      '.desk-work[data-zone="work"]>.desk-layout.desk-finishing>.desk-finish'}

        def named(css):
            found = {}
            for listed, block in rules(css):
                for one in split_top(listed, ','):
                    one = ' '.join(one.split())
                    for name in re.findall(r'\.([A-Za-z0-9_-]+)', one):
                        found.setdefault('.' + name, []).append((one, block))
            return found

        kit = KIT.read_text()
        drawn = named(kit)
        self.assertEqual([name for name in desk if name not in drawn], [], 'ui-kit/style.css')
        start = kit.index('/* --- the desk (drafting.js)')
        self.assertGreater(start, kit.index('/* --- fallbacks'))
        self.assertNotIn('/* ---', kit[start + 1:], 'the desk is the last section of the kit')
        blog = named(PAGE_STYLES[1].read_text())
        left = sorted({one for name in desk for one, _ in blog.get(name, [])} - placements)
        self.assertEqual(left, [], 'blog.css still draws these desk parts')
        for name in desk:
            for one, block in blog.get(name, []):
                with self.subTest(placement=one):
                    self.assertEqual([p for p in properties(block) if not LAYOUT.fullmatch(p)], [])
        # The desk parts only Blog Studio has stay in its stylesheet.
        for name in ('.desk-angles', '.desk-angle', '.desk-angle-picked', '.desk-outline-part',
                     '.desk-images', '.desk-thumb', '.desk-fold'):
            self.assertIn(name, blog)
            self.assertNotIn(name, drawn)
        # The kit draws the gap list (a whole-draft note's problem), so ui-kit draws it for
        # every studio. Blog Studio keeps the same rules too, which its own tests read there
        # (test_blog_runner): the same selectors with the same declarations.
        def gap_rules(found):
            def plain(text):
                text = re.sub(r'\s*([>+~:;,])\s*', r'\1', ' '.join(text.split()))
                return re.sub(r'(?<![\d.])0\.', '.', text).strip(';')

            return sorted(
                (plain(one), sorted(plain(rule) for rule in block.split(';') if rule.strip()))
                for one, block in found['.gap-items']
            )

        self.assertEqual(gap_rules(drawn), gap_rules(blog))
        self.assertEqual(len(gap_rules(drawn)), 4)

    def test_moved_components_are_defined_only_in_the_kit(self):
        moved = {'filter-bar', 'more-filters', 'filters-toggle', 'library-selection',
                 'selection-bar', 'create-flow', 'create-step', 'create-foot', 'sheet-heading',
                 'research-choices', 'site-choices', 'check'}
        for sheet in PAGE_STYLES:
            with self.subTest(sheet=sheet.relative_to(ROOT).as_posix()):
                css = sheet.read_text()
                drawn, named = [], []
                for listed, block in rules(css):
                    for whole, classes, _, _ in selectors(listed):
                        if 'library-selection' in whole or '#studio-page>' in whole.replace(' ', ''):
                            named.append(whole)
                        if classes & moved and any(not LAYOUT.fullmatch(p) for p in properties(block)):
                            drawn.append(whole)
                self.assertEqual(drawn, [])
                self.assertEqual(named, [])

    def test_moved_rules_keep_blog_studios_values(self):
        kit = declared(KIT.read_text())
        for context, moved in MOVED.items():
            for selector, block in moved.items():
                with self.subTest(context=context or 'top level', selector=selector):
                    have = kit.get(context, {}).get(plain(selector), {})
                    want = wanted(block)
                    self.assertEqual({name: have.get(name) for name in want}, want)
        phone = kit['(max-width:52rem)']
        room = phone.get('.content:has(.selection-bar:not([hidden]))', {})
        # The 7rem a phone's page always leaves, and 12rem more for the bar, as Blog Studio had.
        self.assertEqual(room.get('padding-bottom'), 'calc(19rem + env(safe-area-inset-bottom))')
        self.assertEqual(phone['.content'].get('padding-bottom'),
                         'calc(7rem + env(safe-area-inset-bottom))')
        tile = kit[''].get('.card[data-studio]>.studio-symbol', {})
        self.assertEqual(tile, {'background': 'var(--studio-color)', 'color': 'var(--on-studio)',
                                'border-radius': '13px', 'box-shadow': 'var(--face-edge)'})

    def test_blog_studios_bar_keeps_its_id(self):
        html = APP_PAGES[1].read_text()
        bar = re.search(r'<[a-z]+\b[^>]*\bid="library-selection"[^>]*>', html).group(0)
        self.assertEqual(re.search(r'class="([^"]*)"', bar).group(1), 'selection-bar glass')
        page = re.search(r'<[a-z]+\b[^>]*\bid="studio-page"[^>]*>', html).group(0)
        self.assertEqual(re.search(r'class="([^"]*)"', page).group(1), 'stack')
        self.assertEqual(missing_classes(html, (('page-head', 'view-head'),)), [])

    def test_every_shared_control_is_at_least_44px(self):
        kit = declared(KIT.read_text())
        for selector in ('.button', '.nav-item', '.seg-option', '.chip', '.menu-item', '.input',
                         '.select-page', '.more-filters>summary', '.parts-toggle', '.parts-item'):
            with self.subTest(selector=selector):
                self.assertGreaterEqual(rem(kit[''][selector]['min-height']), 2.75)
        for context in (PHONE, '(pointer:coarse)'):
            for selector in ('.link', '.input[type="file"]::file-selector-button', '.check'):
                with self.subTest(context=context, selector=selector):
                    self.assertEqual(kit[context][selector].get('min-height'), '2.75rem')
            self.assertEqual(kit[context]['.link'].get('display'), 'inline-flex')

    def test_bars_sit_above_the_tab_bar_on_a_phone(self):
        kit = declared(KIT.read_text())
        phone = kit[PHONE]
        self.assertEqual(phone[':root'].get('--tab-bar-room'),
                         'calc(4.4rem + env(safe-area-inset-bottom))')
        self.assertEqual(phone['.selection-bar'].get('position'), 'fixed')
        self.assertEqual(phone['.selection-bar'].get('bottom'), 'var(--tab-bar-room)')
        tab_bar = int(phone['.sidebar']['z-index'])
        self.assertEqual(tab_bar, 6)
        self.assertGreater(tab_bar, int(phone['.selection-bar']['z-index']))

    def test_toasts_clear_the_shell_and_the_tab_bar(self):
        kit = declared(KIT.read_text())
        self.assertEqual(kit[PHONE]['.toasts'].get('bottom'),
                         'calc(var(--tab-bar-room) + .6rem + var(--foot-lift))')
        # Presentation Studio widens its toasts on a phone; a desktop keeps the kit's place,
        # clear of the sidebar's foot.
        deck = declared(PAGE_STYLES[2].read_text())
        self.assertEqual([context for context, found in deck.items() if '.toasts' in found], [PHONE])
        self.assertIn('var(--tab-bar-room)', deck[PHONE]['.toasts'].get('bottom', ''))

    def test_studio_stylesheets_take_the_kits_narrow_breakpoints(self):
        for sheet in (PAGE_STYLES[0], PAGE_STYLES[1], PAGE_STYLES[2], PAGE_STYLES[4]):
            with self.subTest(sheet=sheet.relative_to(ROOT).as_posix()):
                narrow = re.findall(r'max-width:\s*([\d.]+(?:rem|px))\)', uncommented(sheet.read_text()))
                self.assertTrue(narrow)
                self.assertEqual(sorted(set(narrow) - {'52rem', '37.5rem'}), [])
                self.assertNotIn('52.01rem', sheet.read_text())

    def test_shared_kit_defines_section_title_decision_notice_and_studio_working_border(self):
        kit = declared(KIT.read_text())['']
        self.assertIn('.section-title', kit)
        self.assertIn('.decision-notice', kit)
        self.assertEqual(kit['.desk-working'].get('border-color'), 'var(--studio-color,var(--accent))')
        self.assertEqual(kit['.toolbar-wrap:has(>.sheet:not([hidden]))'].get('z-index'), '35')

    def test_studio_pages_link_the_kit(self):
        found = []
        for folder in LINKED:
            for name in ('style.css', 'markdown.js'):
                path = folder / name
                if path.exists() or path.is_symlink():
                    found.append(path)
                    with self.subTest(path=path.relative_to(ROOT).as_posix()):
                        self.assertTrue(path.is_symlink())
                        self.assertEqual(path.resolve(), ROOT / 'ui-kit' / name)
        self.assertGreaterEqual(len(found), 8)

    def test_home_css_phone_rules_follow_the_rules_they_change(self):
        # A phone rule with the same weight as its base rule only wins when it comes later:
        # ahead of it, Shared settings would hide its section links and never show the
        # picker that stands in for them, and brand colours would not go to one column.
        css = PAGE_STYLES[0].read_text()
        for base, phone in (
                ('.field.settings-section-picker { display: none; }',
                 '.field.settings-section-picker { display: block; }'),
                ('.settings-nav { display: flex;', '.settings-nav { display: none; }'),
                ('.brand-colours { display: grid;', '.brand-colours { grid-template-columns: 1fr; }')):
            with self.subTest(rule=phone):
                self.assertEqual((css.count(base), css.count(phone)), (1, 1))
                self.assertLess(css.index(base), css.index(phone))
                before = css[:css.index(phone)]
                self.assertEqual(plain(before[before.rindex('@media'):].split('{')[0]),
                                 '@media ' + PHONE)

    def test_home_css_draws_no_shared_control(self):
        # Marketing Studio's launch tile is ui-kit's .studio-symbol, its status ui-kit's
        # .state with a bead, and its research sites ui-kit's .table.
        css = PAGE_STYLES[0].read_text()
        for listed, block in rules(css):
            for whole, classes, _, _ in selectors(listed):
                with self.subTest(selector=whole):
                    self.assertNotIn('studio-icon', whole)
                    self.assertNotIn('studio-status', whole)
                    if 'site-row' in classes:
                        drawn = [p for p in properties(block) if p.startswith(('border', 'padding'))]
                        self.assertEqual(drawn, [])

    def test_a_choice_set_straight_in_a_card_fits_it_at_phone_width(self):
        # Training Studio's "Where this training stops" puts its three levels straight in a
        # card; at 390px they spilled 24px past the screen. They now fit as a field's do.
        kit = uncommented(KIT.read_text())
        wide = {selector.strip(): block for selector, block in rules(kit)}
        fitted = next((block for selector, block in wide.items()
                       if '.card > .segmented' in selector and 'max-width' in block), '')
        self.assertIn('max-width: 100%', fitted)
        wrapped = next((block for selector, block in wide.items()
                        if '.card > .segmented > .seg-option' in selector
                        and 'white-space' in block), '')
        self.assertIn('white-space: normal', wrapped)
        phone = re.search(r'@media \(max-width: 52rem\) \{(.*?)\n\}', kit, flags=re.S)
        narrow = {selector.strip(): block for selector, block in rules(phone.group(1))}
        self.assertTrue(any('.card > .segmented' in selector and 'display: grid' in block
                            for selector, block in narrow.items()), narrow.keys())


class HomeLookTests(unittest.TestCase):
    """Marketing Studio Home's hero, Needs you and launch cards (home.css):
    nothing loops, reduced motion stills all of it, and "make" stays readable anywhere."""

    def css(self):
        # One minified rule writes `@media(`; the readers above expect `@media (`.
        return re.sub(r'@media\(', '@media (', uncommented(PAGE_STYLES[0].read_text()))

    def test_nothing_on_home_loops(self):
        self.assertNotIn('infinite', self.css())
        for _, listed, block in contexts(self.css()):
            for name, value in (part.split(':', 1) for part in block.split(';') if ':' in part):
                if name.strip() in ('animation', 'animation-iteration-count'):
                    with self.subTest(selector=listed.strip()):
                        self.assertNotRegex(value, r'\binfinite\b')

    def test_reduced_motion_stills_every_animation_and_lift(self):
        css = self.css()
        reduced = declared(css).get('(prefers-reduced-motion:reduce)', {})
        moving, lifted = set(), set()
        for context, listed, block in contexts(css):
            if context == '(prefers-reduced-motion:reduce)':
                continue
            values = {name.strip(): plain(value, True) for name, value in
                      (part.split(':', 1) for part in block.split(';') if ':' in part)}
            for one in split_top(listed, ','):
                if values.get('animation', 'none') != 'none' or 'animation-name' in values:
                    moving.add(plain(one))
                if ':hover' in one and values.get('transform', 'none') != 'none':
                    lifted.add(plain(one))
        self.assertIn('.work-pulse', moving)
        self.assertIn('.home-enter .studio-card', moving)
        self.assertIn('.studio-card:is(:hover,:focus-within)', lifted)
        for selector in sorted(moving):
            with self.subTest(moving=selector):
                self.assertEqual(reduced.get(selector, {}).get('animation'), 'none')
        for selector in sorted(lifted):
            with self.subTest(lifted=selector):
                self.assertEqual(reduced.get(selector, {}).get('transform'), 'none')

    def test_the_coloured_word_has_plain_fallbacks(self):
        css = self.css()
        gate = css.index('@supports (background-clip: text)')
        inside = css[gate:css.index('\n}\n', gate)]
        self.assertIn('.launch-word', inside)
        self.assertIn('color: transparent', inside)
        # Transparent words only where the fill is clipped to them.
        self.assertEqual(len(re.findall(r'(?<![\w-])color:\s*transparent', css)), 1)
        forced = declared(css).get('(forced-colors:active)', {}).get('.launch-word', {})
        self.assertEqual(forced.get('color'), 'currentColor')
        self.assertEqual(forced.get('-webkit-text-fill-color'), 'currentColor')
        self.assertEqual(forced.get('background'), 'none')

    def test_the_hero_keeps_the_old_kicker_and_names_the_studios(self):
        html = (ROOT / 'core/studio_core/setup_web/index.html').read_text()
        self.assertNotIn('id="readiness"', html)
        self.assertIn('<ul id="studio-verbs" class="studio-verbs" aria-label="Write. Present. Teach. Explain."></ul>', html)
        self.assertIn('<h2 class="large-title">What will you <span class="launch-word">make</span>?</h2>', html)
        self.assertIn('<button type="button" data-view="library" class="button">Open the Library</button>', html)
        script = (ROOT / 'core/studio_core/setup_web/app.js').read_text()
        # The pills and the cards open a studio through one function.
        self.assertEqual(script.count('async function openStudio('), 1)
        self.assertEqual(script.count('=> openStudio(studio, '), 2)


class PartsListTests(unittest.TestCase):
    """The parts of a project (StudioShell.parts): one shared list, drawn once by the kit."""

    def section(self):
        kit = KIT.read_text()
        start = kit.index('/* --- the parts of a project')
        return uncommented(kit[start:kit.index('/* --- the desk (drafting.js)')])

    def test_training_guide_keeps_status_below_the_reader_on_wide_screens(self):
        css = (ROOT / 'ui-kit/style.css').read_text(encoding='utf-8')
        rule = css.index('body:not([data-focus="reading"]) #main:has(> :is(.guide-work')
        self.assertGreater(rule, css.index('max-width:89.999rem'))
        self.assertIn('[work rail] minmax(0,54rem)', css[rule:css.index('}', rule)])
        self.assertIn('.workbench-rail { grid-column:work; grid-row:auto; }', css[rule:])
        self.assertIn('body:not([data-focus="reading"]) #main:has(.guide-map)', css[rule:])

    def test_presentation_studio_lists_its_parts_before_the_desk_as_the_page_says(self):
        # Review of #544: the per-studio row names the parts a deck has before it reaches the
        # desk, and the page draws those names and states.
        doc = (ROOT / 'docs/design/ui-kit.md').read_text(encoding='utf-8')
        row = next(line for line in doc.splitlines()
                   if line.startswith('| Presentation Studio | On the desk, Deck:'))
        page = (ROOT / 'studios/presentation/skills/presentation-studio/scripts/desk/'
                'deck-desk.js').read_text(encoding='utf-8')
        for name in ('Slide story', 'Research', 'Slide text', 'Outline', 'Look', 'Slides'):
            self.assertIn(name, row)
            self.assertIn("'" + name + "'", page)
        for state in ('Writing', 'Needs you', 'Done', 'Queued'):
            self.assertIn(state, row)
        self.assertIn('Before the deck reaches the desk', row)
        self.assertIn('progressParts', page)

    def test_the_kit_draws_it_once_before_the_desk_and_after_the_fallbacks(self):
        kit = KIT.read_text()
        self.assertLess(kit.index('/* --- fallbacks'), kit.index('/* --- the parts of a project'))
        drawn = self.section()
        for name in ('.parts', '.parts-toggle', '.parts-list', '.parts-item', '.parts-state'):
            self.assertRegex(drawn, re.escape(name) + r'\s*[{,:\[>]', name)
        # Nowhere else in the kit draws it: past its section only the workbench places it.
        rest = uncommented(kit[kit.index('/* --- the desk (drafting.js)'):])
        for listed, block in rules(rest):
            if 'parts-' in listed or re.search(r'\.parts\b', listed):
                with self.subTest(placement=listed.strip()):
                    self.assertEqual([p for p in properties(block) if not LAYOUT.fullmatch(p)
                                      and p not in ('overscroll-behavior',)], [])

    def test_it_is_opaque_and_says_its_states_in_words(self):
        drawn = self.section()
        self.assertNotIn('glass', drawn)
        self.assertNotIn('backdrop-filter', drawn)
        script = (ROOT / 'core/studio_core/deck_web/shell.js').read_text(encoding='utf-8')
        # One vocabulary, the same words in every studio, each with its own tint.
        vocabulary = re.search(r'const PART_STATES = \{(.*?)\};', script, flags=re.S).group(1)
        words = {quoted or bare: tint for quoted, bare, tint
                 in re.findall(r"(?:'([^']+)'|(\w+)):\s*'(\w+)'", vocabulary)}
        self.assertEqual(list(words), ['Writing', 'Queued', 'Needs you', 'Draft', 'Ready',
                                       'Out of date', 'Left out'])
        for tint in ('working', 'yours', 'done', 'stale'):
            self.assertIn('.parts-state[data-state="%s"]' % tint, drawn)

    def test_only_a_part_being_written_moves_and_reduced_motion_stills_it(self):
        drawn = self.section()
        moving = [selector.strip() for selector, body in re.findall(r'([^{}]+)\{([^{}]*)\}', drawn)
                  if re.search(r'animation\s*:[^;]*\binfinite\b', body)]
        self.assertEqual(moving, ['.parts-item[data-making="true"]'])
        reduced = drawn.split('@media (prefers-reduced-motion: reduce)')[1].split('}\n}')[0]
        self.assertIn('.parts-item[data-making="true"] { animation: none; }', reduced)

    def test_narrower_than_the_column_it_is_one_control_and_never_scrolls_sideways(self):
        drawn = self.section()
        self.assertIn('.parts-toggle[aria-expanded="false"] + .parts-list { display: none; }', drawn)
        wide = drawn.split('@media (min-width: 72rem)')[1].split('}\n}')[0]
        self.assertIn('.parts-toggle { display: none; }', wide)
        self.assertNotRegex(drawn, r'overflow-x|nowrap')
        # From 72rem it is the workbench's left column, in view beside the work.
        kit = uncommented(KIT.read_text())
        self.assertIn(':is(.page, .stack) > .parts[data-zone="parts"] {\n    grid-row: 2 / -1;', kit)
        self.assertIn('grid-template-columns: [parts] 13rem [work rail] minmax(0, 1fr);', kit)


# Every folder a page's scripts are served from.
PAGE_SCRIPTS = (ROOT / 'ui-kit', ROOT / 'core/studio_core/deck_web', *LINKED)
BLOCKING_DIALOG = re.compile(r'(?<![\w$.])(?:(?:window|globalThis|self)\s*\.\s*)?'
                             r'(?:confirm|alert|prompt)\s*\(')


def code_only(source):
    """A script without its comments, so prose that names window.confirm() is not code."""
    source = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
    return re.sub(r'(?m)(^|[^:\\])//.*$', r'\1', source)


class QuestionsInPlaceTests(unittest.TestCase):
    """A question is asked in place (Drafting.confirmInPlace, ui-kit.md), never in a blocking
    window.confirm(), alert() or prompt() that stops the page and hides what it is about."""

    def test_no_page_script_opens_a_blocking_dialog(self):
        found = []
        scripts = sorted({path.resolve() for folder in PAGE_SCRIPTS for path in folder.glob('*.js')})
        self.assertGreater(len(scripts), 10)
        for path in scripts:
            for number, line in enumerate(code_only(path.read_text()).splitlines(), 1):
                if BLOCKING_DIALOG.search(line):
                    found.append(f'{path.relative_to(ROOT)}:{number}: {line.strip()[:100]}')
        self.assertEqual(found, [])

    def test_the_guard_sees_each_form_of_a_blocking_dialog(self):
        for code in ('if(!confirm("Sure?"))return;', 'window.confirm(message)',
                     'x = globalThis.confirm (m)', 'alert("Saved")', 'prompt("Name")'):
            self.assertRegex(code_only(code), BLOCKING_DIALOG, code)
        for code in ('// instead of a blocking window.confirm()', 'Drafting.confirmInPlace(b, {})',
                     'confirmed: true', 'view.confirm(x)', 'askConfirm(x)'):
            self.assertNotRegex(code_only(code), BLOCKING_DIALOG, code)


if __name__ == '__main__':
    unittest.main()
