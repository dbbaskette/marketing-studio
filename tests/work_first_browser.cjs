const { chromium } = require('playwright'),
  { spawn } = require('node:child_process'),
  { once } = require('node:events');
const executablePath = process.env.CHROMIUM || chromium.executablePath();
const cases = {
  training: ['studios/training/tests/ui/training_plan_fixture.py', '--desk', '--yoodli'],
  blog: ['tests/blog_browsing_fixture.py'],
  presentation: ['studios/presentation/tests/ui/intake_fixture.py', '--selected'],
  slides: ['tests/slide_review_fixture.py', 'training', '--rendered', '--review-fixes'],
  home: ['tests/library_visual_server.py'],
  editor: ['studios/infographic/tests/ui/fixture_server.py', '--renderer', executablePath, '--editor'],
  info: ['studios/infographic/tests/ui/fixture_server.py', '--renderer', executablePath],
  stopped: ['studios/training/tests/ui/training_plan_fixture.py', '--desk', '--stopped-deck'],
  completed: ['studios/presentation/tests/ui/intake_fixture.py', '--saved-delivered'],
};
const sizes = [
  [1920, 1080],
  [1600, 900],
  [1440, 900],
  [1280, 800],
  [1024, 768],
  [768, 1024],
  [390, 844],
  [640, 400],
  [320, 568],
];
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
async function fixture(browser, studio, test) {
  const proc = spawn(process.env.PYTHON || 'python3', ['-B', ...cases[studio]], {
    stdio: ['ignore', 'pipe', 'inherit'],
  });
  let p;
  try {
    const [chunk] = await Promise.race([
      once(proc.stdout, 'data'),
      once(proc, 'exit').then(() => {
        throw Error('fixture stopped');
      }),
    ]);
    const line = chunk.toString().trim(),
      meta = line.startsWith('{') ? JSON.parse(line) : { url: line };
    p = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
    const errors = [];
    p.on('pageerror', (e) => errors.push(e.message));
    p.setDefaultTimeout(6000);
    await p.route('**/*', (route) =>
      ['127.0.0.1', 'localhost'].includes(new URL(route.request().url()).hostname)
        ? route.continue()
        : route.abort(),
    );
    const url = new URL(meta.url);
    if (studio === 'blog')
      url.search = new URLSearchParams({ screen: 'desk', id: meta.id, view: 'review' });
    await p.goto(url.href);
    await pause(550);
    await test(p, studio, meta);
    assert.deepEqual(errors, []);
  } finally {
    if (p) await p.close();
    if (proc.exitCode == null && proc.signalCode == null) {
      proc.kill('SIGTERM');
      await once(proc, 'exit');
    }
  }
}

const assert = require('node:assert/strict');
const first = {
  training: '.desk-section-panel',
  blog: '.review-paper',
  presentation: '#desk-slide-title',
  slides: '.desk-reading-tools',
  home: '.library-row',
  info: '.ig-source-options',
  editor: '[data-key=ig-inspector-toggle]',
  stopped: '[data-key=problem-settings]',
  completed: 'main .button',
};
function upper(top, height) {
  assert(top >= 0 && top < height / 2, 'First content too low or clipped at ' + top);
}
function stable(before, after) {
  assert.deepEqual(after.slice(0, 4), before.slice(0, 4), 'Section, caret or draft changed');
  assert(Math.abs(after[4] - before[4]) < 2, 'Scroll drift during refresh');
}
async function focusVisible(el) {
  await el.focus();
  assert(
    await el.evaluate((node) => {
      const box = node.getBoundingClientRect();
      return (
        document.activeElement === node &&
        node.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2))
      );
    }),
    'Control is covered or lost focus',
  );
}
async function contrast(button) {
  const ratio = await button.evaluate((node) => {
    const style = getComputedStyle(node);
    const light = (color) =>
      color
        .match(/[\d.]+/g)
        .slice(0, 3)
        .reduce((total, component, i) => {
          const n = Number(component) / 255;
          return (
            total +
            [0.2126, 0.7152, 0.0722][i] * (n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4)
          );
        }, 0.05);
    const q = light(style.color) / light(style.backgroundColor);
    return Math.max(q, 1 / q);
  });
  assert(ratio >= 4.5, 'Action label contrast ' + ratio);
}
async function checkLayout(p, studio) {
  const work = p.locator(first[studio]).first();
  await work.waitFor();
  const positions = [];
  for (const [width, height] of sizes) {
    await p.setViewportSize({ width, height });
    await p.evaluate(() => document.fonts.ready);
    await pause(180); // allow the desk's resize handler to switch navigators
    await p.evaluate(() => window.scrollTo(0, 0));
    const top = Math.round((await work.boundingBox()).y);
    positions.push(width + '=' + top);
    assert(
      await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      studio + ' overflows at ' + width,
    );
    if (width >= 768 || width === 390) {
      if (['blog', 'training', 'presentation', 'slides', 'home', 'info'].includes(studio))
        upper(top, height);
      if (studio === 'presentation') {
        const field = p.locator('.deck-desk-words :is(input,textarea)').first();
        const edit = p.locator('.slide-mode button').last();
        if (!(await field.isVisible())) {
          assert((await edit.boundingBox()).y < height);
          await edit.click();
        }
        await field.waitFor();
        assert((await field.boundingBox()).y < height && (await p.evaluate(() => scrollY === 0)));
        if (await edit.isVisible()) await p.locator('.slide-mode button').first().click();
      }
    }
  }
  console.log(studio, positions.join(' '));
  await p.setViewportSize({ width: 1440, height: 900 });
  await pause(250);
}
async function training(p) {
  await p.locator('.parts-item').filter({ hasText: 'Guide' }).first().click();
  const chapter = p.locator('[data-key="desk-card-document-sections"]');
  await chapter.selectOption({ index: 2 });
  await p.getByText('Edit Guide', { exact: true }).click();
  const text = p.locator('textarea[data-key$=":text"]:visible').first();
  await text.fill('A disposable change during an update.');
  await text.evaluate((e) => e.setSelectionRange(0, 1));
  const sample = () =>
    text.evaluate((e) => [
      document.querySelector('[data-key="desk-card-document-sections"]').selectedIndex,
      e.selectionStart,
      e.selectionEnd,
      e.value,
      e.getBoundingClientRect().top,
    ]);
  await pause(1500);
  await focusVisible(text);
  // Hold an old read until the newer one has painted. Both use the fixture's actual draft.
  await p.evaluate(async () => {
    const read = window.ask;
    let release;
    try {
      window.ask = async (name, ...args) => {
        if (name !== 'drafts') return read(name, ...args);
        const old = !release;
        const gate = old
          ? new Promise((resolve) => {
              release = resolve;
            })
          : null;
        const data = await read(name, ...args);
        if (old) await gate;
        return { ...data, title: old ? 'Stale result' : 'Current result' };
      };
      const old = drawDesk(false);
      await drawDesk(false);
      release();
      await old;
      if (deskHeld(view.path).view.title !== 'Current result') throw Error('Stale reply won');
    } finally {
      window.ask = read;
    }
  });
  // Change just a sibling job on each read. No assistant is connected.
  let tick = 0;
  await p.route(/\/api\/drafts\?/, async (route) => {
    const response = await route.fetch();
    const json = await response.json();
    json.progress.running = true;
    json.progress.seconds = ++tick;
    await route.fulfill({ response, json });
  });
  await p.evaluate(() => window.dispatchEvent(new Event('focus')));
  await pause(800);
  const before = await sample();
  assert.deepEqual(before.slice(0, 4), [2, 0, 1, 'A disposable change during an update.']);
  for (let n = 0; n < 30; n++) {
    await pause(2000);
    if (n % 3 === 0) await p.evaluate(() => window.dispatchEvent(new Event('focus')));
    assert(await text.evaluate((node) => node === document.activeElement));
    stable(before, await sample());
  }
  assert(tick >= 5, 'The update path did not run');
  await p.setViewportSize({ width: 1024, height: 768 });
  await pause(350);
  assert.deepEqual((await sample()).slice(0, 4), before.slice(0, 4));
  // Deliberately simulate a reset on the next refresh to verify the guard itself.
  await chapter.evaluate((select) => {
    select.selectedIndex = 0;
  });
  const reset = await sample();
  assert.throws(() => stable(before, reset), /Section, caret or draft/);
}
async function interact(p, studio) {
  const click = (label) => p.getByText(label, { exact: true }).first().click();
  switch (studio) {
    case 'training':
      return training(p);
    case 'blog': {
      const paper = p.locator('.review-paper');
      await paper.evaluate((node) => (node.style.transform = 'translateY(120vh)'));
      const top = (await paper.boundingBox()).y;
      assert.throws(() => upper(top, 900), /First content/);
      await paper.evaluate((node) => node.style.removeProperty('transform'));
      const words = 'Saved in the disposable manuscript.';
      await click('An opening paragraph.');
      await p.locator('.review-editor').fill(words);
      await p
        .locator('.review-editing')
        .filter({ hasText: /^Saved/ })
        .waitFor();
      await p.reload();
      await p.getByText(words, { exact: true }).first().waitFor();
      break;
    }
    case 'presentation': {
      await p.setViewportSize({ width: 768, height: 720 });
      const picker = p.locator('.slide-picker');
      await focusVisible(picker);
      const y = (await picker.boundingBox()).y;
      await picker.selectOption({ index: 1 });
      await pause(400);
      assert(Math.abs((await picker.boundingBox()).y - y) < 2);
      break;
    }
    case 'slides': {
      const picker = p.locator('[data-key="deck:slide-to-review"]');
      await picker.evaluate((el) => el.scrollIntoView({ block: 'center' }));
      const y = (await picker.boundingBox()).y;
      const jobs = [];
      p.on('request', (req) => {
        if (req.url().includes('/api/drafts/finding')) jobs.push(req.postDataJSON());
      });
      await picker.selectOption({ index: 4 });
      await p
        .getByText(/Review & changes/)
        .first()
        .click();
      assert(Math.abs((await picker.boundingBox()).y - y) < 2);
      await click('Select all fixes');
      assert.equal(jobs.length, 0);
      const sent = p.waitForResponse((r) => r.url().includes('/api/drafts/finding'));
      await click('Apply 5 fixes');
      assert((await sent).ok());
      assert.equal(jobs.length, 1);
      assert.equal(jobs[0].ids.length, 5);
      break;
    }
    case 'home': {
      const items = p.locator('.library-row-actions button:first-child');
      assert.equal(await items.count(), 10);
      await focusVisible(items.first());
      await p.keyboard.press('ArrowDown');
      assert(await items.nth(1).evaluate((e) => e === document.activeElement));
      await p.keyboard.press('End');
      assert(await items.last().evaluate((e) => e === document.activeElement));
      await click('Next');
      await p.locator('[data-key=library-count]:focus').waitFor();
      const add = p.locator('#library-add-open');
      for (const colorScheme of ['dark', 'light']) {
        await p.emulateMedia({ colorScheme });
        await pause(300);
        await contrast(add);
      }
      await focusVisible(add);
      await p.keyboard.press('Enter');
      await p.locator('[role=dialog]:visible, dialog[open]').first().waitFor();
      await p.keyboard.press('Escape');
      await p.locator('#library-add-open:focus').waitFor();
      break;
    }
    case 'info':
      await focusVisible(p.locator('.ig-source-options summary'));
      await p.keyboard.press('Enter');
      await p.locator('.ig-source-options[open]').waitFor();
      for (const [width, height] of sizes) {
        await p.setViewportSize({ width, height });
        const sheet = p.locator('.ig-sheet:visible');
        assert(
          await sheet.evaluate((dialog) => {
            const bounds = dialog.getBoundingClientRect();
            const controls = dialog.querySelectorAll('button, input, textarea, summary');
            return Array.from(controls).every((node) => {
              const rect = node.getBoundingClientRect();
              return !rect.width || (rect.left >= bounds.left && rect.right <= bounds.right);
            });
          }),
          'Expanded source picker clips a control at ' + width,
        );
      }
      break;
    case 'editor':
      await p.locator('[data-key=ig-inspector-toggle]').click();
      for (const width of [1280, 1440, 390]) {
        await p.setViewportSize({ width, height: 844 });
        await pause(200);
        const panel = await p.locator('.ig-inspector').boundingBox();
        const preview = await p.locator('.ig-view').boundingBox();
        assert(width === 390 ? panel.y > preview.y : panel.x >= preview.x + preview.width - 1);
      }
      await p.locator('.ig-inspector select').focus();
      await p.keyboard.press('Escape');
      await p.locator('[data-key=ig-inspector-toggle]:focus').waitFor();
      break;
    case 'stopped':
      await p.locator('[data-key=problem-settings]').click();
      await p.locator('#sheet:visible').waitFor();
      await p.evaluate(() => window.dispatchEvent(new Event('focus')));
      await pause(2400);
      for (let i = 0; i < 12; i++) {
        await p.keyboard.press('Tab');
        assert(
          await p.evaluate(() => document.querySelector('#sheet').contains(document.activeElement)),
        );
      }
      await p.keyboard.press('Escape');
      await p.locator('[data-key=problem-settings]:focus').waitFor();
      break;
    case 'completed':
      assert.match(await p.locator('main').innerText(), /Delivered as revision 1/);
      break;
  }
}

(async () => {
  const browser = await chromium.launch({ executablePath });
  try {
    const failed = [];
    for (const studio of process.argv.length > 2 ? process.argv.slice(2) : Object.keys(cases))
      await fixture(browser, studio, async (p, studio, meta) => {
        if (['training', 'presentation', 'slides'].includes(studio))
          await p.getByText('Review', { exact: true }).first().click();
        if (studio === 'home') await p.getByText('Open the Library', { exact: true }).first().click();
        if (studio === 'info') await p.getByText('New infographic', { exact: true }).first().click();
        await pause(550);
        if (['stopped', 'completed'].includes(studio)) {
          await p.getByText('Open', { exact: true }).first().click();
          await pause(400);
        }
        if (studio === 'editor') {
          await p.getByText('Open Explain detection and response', { exact: true }).click();
          await pause(350);
        }
        if (studio === 'slides') {
          await p.locator('.parts-item').filter({ hasText: 'Deck' }).first().click();
          await pause(350);
        }
        await checkLayout(p, studio);
        await interact(p, studio);
      }).catch((error) => {
        console.error(studio, error.message);
        failed.push(studio);
      });
    assert.deepEqual(failed, []);
  } finally {
    await browser.close();
  }
})();
