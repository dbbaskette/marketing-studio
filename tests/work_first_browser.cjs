const { chromium } = require('playwright'),
  { spawn } = require('node:child_process'),
  { once } = require('node:events');
const executablePath = process.env.CHROMIUM || chromium.executablePath();
const cases = {
  training: ['studios/training/tests/ui/training_plan_fixture.py', '--desk', '--yoodli'],
  blog: ['tests/blog_browsing_fixture.py'],
  drawing: ['studios/presentation/tests/ui/intake_fixture.py','--desk'],
  story: ['studios/presentation/tests/ui/story_fixture.py'],
  presentation: ['studios/presentation/tests/ui/intake_fixture.py', '--selected'],
  slides: ['tests/slide_review_fixture.py', 'training', '--rendered', '--review-fixes'],
  home: ['tests/library_visual_server.py'],
  copy: ['studios/infographic/tests/ui/fixture_server.py', '--renderer', executablePath, '--copy'],
  crowded: ['studios/infographic/tests/ui/fixture_server.py', '--renderer', process.env.INFOGRAPHIC_STUDIO_TEST_RENDERER || executablePath, '--crowded'],
  shorten: ['studios/infographic/tests/ui/fixture_server.py', '--renderer', process.env.INFOGRAPHIC_STUDIO_TEST_RENDERER || executablePath, '--crowded'],
  savedPlan: ['studios/infographic/tests/ui/fixture_server.py', '--renderer', executablePath, '--saved-plan'],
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
      await p.locator('.review-index button').last().click();
      await p.locator('.review-part:focus').filter({ hasText: 'Second part' }).waitFor();
      await p.setViewportSize({width: 390, height: 844});
      const jump = p.getByLabel('Jump to section');
      await jump.selectOption({label:'Opening'});
      await p.locator('.review-part[data-part=opening]:focus').waitFor();
      const words = 'Saved in the disposable manuscript.';
      await click('An opening paragraph.');
      await p.locator('.review-editor').fill(words);
      await p
        .locator('.review-editing')
        .filter({ hasText: /^Saved/ })
        .waitFor();
      await p.reload();
      await p.getByText(words, { exact: true }).first().waitFor();
      assert.equal(await p.locator('.passage-figure').count(),0);
      const url = new URL(p.url());
      url.searchParams.set('view','read');
      url.searchParams.delete('stage');
      await p.goto(url.href);
      const section=p.locator('.desk-reading-part[data-part="opening"]');
      const figure=section.locator('.passage-figure');
      const writes=[];
      p.on('request',req=>{if(req.method()==='POST')writes.push(new URL(req.url()).pathname);});
      await figure.locator('summary').click();
      await figure.getByLabel('Figure composition').selectOption('sequence');
      await figure.getByLabel('First label').fill('A & B');
      await figure.getByLabel('Alt text').fill('A synthetic change <only>');
      await figure.getByLabel('Caption').fill('Illustration for this paragraph.');
      await figure.getByRole('button',{name:'Keep in this tab'}).click();
      assert.equal(await section.locator('.doc').innerText(),words);
      await p.reload();
      await figure.getByText('Saved figure · View or edit').click();
      await figure.locator('figcaption').filter({hasText:'Illustration for this paragraph.'}).waitFor();
      assert.equal(await figure.getByLabel('First label').inputValue(),'A & B');
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      if(process.env.ART_SHOTS)await figure.locator('figure').screenshot({path:process.env.ART_SHOTS+'/blog.png'});
      const download=p.waitForEvent('download');
      await figure.getByRole('button',{name:'Download SVG'}).click();
      const bytes=require('node:fs').readFileSync(await (await download).path(),'utf8');
      assert.match(bytes,/A synthetic change &lt;only&gt;/);
      assert.match(bytes,/A &amp; B/);
      await figure.getByRole('button',{name:'Discard figure'}).click();
      await p.reload();
      await figure.getByText('Illustrate this passage').waitFor();
      assert.deepEqual(writes.filter(path=>/google|desk-(save|image|comment|job)/.test(path)),[]);
      url.search = '';
      await p.goto(url.href);
      await p.locator('.studio-start').getByText('Open Google Doc').click();
      await p.locator('#desk-google').waitFor();
      for (const width of [320,390,768,1280,1440]) {
        await p.setViewportSize({width,height:850});
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Google Doc intake overflows at '+width);
      }
      await p.locator('.desk-start button[type=submit]').filter({hasText: 'Open Google Doc'}).waitFor();
      break;
    }
    case 'presentation': {
      const original = p.locator('.slide-original');
      assert.equal(await original.locator('img').count(),0);
      await original.locator('summary').click();
      await original.locator('img').waitFor();
      await original.locator('summary').click();
      await p.setViewportSize({ width: 768, height: 720 });
      await pause(250); // Let the desktop navigator switch to the tablet picker.
      const picker = p.locator('.slide-picker');
      await focusVisible(picker);
      const y = (await picker.boundingBox()).y;
      await picker.selectOption({ index: 1 });
      await pause(400);
      const after = (await picker.boundingBox()).y;
      assert(Math.abs(after - y) < 2, 'Slide picker shifted from '+y+' to '+after);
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
      const pictures = [];
      p.on('request', request => {
        if (request.url().endsWith('/library-download')) pictures.push(request.postDataJSON().revision);
      });
      await p.locator('[data-key=library-art-filter]').click();
      await p.getByText('1 document', {exact: true}).waitFor();
      assert.deepEqual(pictures, []);
      await items.first().click();
      const view = p.locator('.library-visual');
      const compare = view.getByRole('combobox');
      await compare.selectOption('1');
      await view.locator('img').nth(1).waitFor();
      await view.locator('img').evaluateAll(images => Promise.all(images.map(img => img.decode())));
      assert.deepEqual(pictures, [2, 1]);
      const panes = view.locator('figure');
      for (const width of [390, 1440]) {
        await p.setViewportSize({width, height: 850});
        const [a, b] = await Promise.all([panes.first().boundingBox(), panes.last().boundingBox()]);
        assert(width === 390 ? b.y >= a.y + a.height : b.x >= a.x + a.width);
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        if (process.env.ART_SHOTS) await view.screenshot({path: process.env.ART_SHOTS + '/marketing' + width + '.png'});
      }
      await click('Use revision 1');
      await p.getByText('Synthetic landscape 1', {exact: true}).waitFor();
      assert.equal(await compare.inputValue(), '2');
      const download = p.waitForEvent('download');
      await click('Download PNG');
      assert.match((await download).suggestedFilename(), /-r1\.png$/);
      assert.deepEqual(pictures, [2, 1, 1]);
      await click('Use revision 2');
      await p.getByText('Synthetic landscape 2', {exact: true}).waitFor();
      await compare.selectOption('');
      assert.equal(await panes.count(), 1);
      assert.deepEqual(pictures, [2, 1, 1]);
      break;
    }
    case 'info':
      await click('Research first');
      await click('Add a note');
      await p.locator('.ig-sheet textarea:focus').fill('A retained source note');
      await p.locator('.ig-mode').getByText('Use my material').click();
      assert.equal(await p.locator('.ig-sheet textarea').first().inputValue(),'A retained source note');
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
    case 'editor': {
      const line = p.locator('.ig-copy-row').nth(1);
      const copy = await line.locator('span').last().innerText();
      await line.click();
      assert.equal(await p.locator('#ig-words:focus').inputValue(),copy);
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
    }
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

async function checkLauncher(p) {
  // Use the real card hit targets, but stop at the launch boundary in this fixture.
  const original = p.viewportSize();
  await p.evaluate(() => {
    homeRefreshing = true;
    window.launches = [];
    openStudio = studio => window.launches.push(studio.id);
    snapshot.studios = snapshot.studios.map(studio => ({
      ...studio, installed: true, workspace: null,
      readiness: { state: 'done', label: 'Can open', detail: 'Setup complete.' },
    }));
    renderHome(false);
  });
  const cards = p.locator('#studio-list .studio-card');
  assert.equal(await cards.count(), 4);
  for (const width of [1600, 1280, 390, 320]) {
    await p.setViewportSize({ width, height: 850 });
    if (process.env.LAUNCHER_SHOTS) {
      const region = width < 600 ? cards.nth(1) : p.locator('#studio-list');
      await region.evaluate(el => el.scrollIntoView({block: 'center', behavior: 'instant'}));
      await region.screenshot({path: `${process.env.LAUNCHER_SHOTS}/home-${width}.png`});
    }
    for (const card of await cards.all()) {
      const id = await card.getAttribute('data-studio');
      const more = card.locator('summary');
      await more.click();
      await card.locator('.studio-running:visible').waitFor();
      await more.press('Escape');
      assert.equal(await more.evaluate(el => !el.parentElement.open && el === document.activeElement), true);
      assert.equal(await card.evaluate(el => el.scrollWidth <= el.clientWidth + 1), true);
      // A click at the illustration and one in the padding must each activate the title.
      for (const [target, padding] of [[card.locator('.studio-preview'), false], [card, true]]) {
        // Make the whole hit area visible between the sticky header and phone navigation.
        await card.evaluate(el => el.scrollIntoView({block: 'center', behavior: 'instant'}));
        const box = await target.boundingBox();
        await p.mouse.click(box.x + box.width / 2, box.y + (padding ? 10 : box.height / 2));
      }
      const open = card.locator('.studio-open');
      await open.press('Enter');
      await open.press('Space');
      assert.deepEqual(await p.evaluate(() => window.launches.splice(0)), [id, id, id, id], id + ' at ' + width);
    }
  }
  await p.setViewportSize(original);
}

(async () => {
  const browser = await chromium.launch({ executablePath });
  try {
    const failed = [];
    for (const studio of process.argv.length > 2 ? process.argv.slice(2) : Object.keys(cases))
      await fixture(browser, studio, async (p, studio, meta) => {
        if (studio === 'crowded' || studio === 'shorten') {
          await p.setViewportSize({width:studio==='crowded'?390:1440,height:844});
          await p.getByText('Open Explain detection and response',{exact:true}).click();
          const main=p.locator('main');
          const shorten=main.getByRole('button',{name:'Shorten the story',exact:true}).first();
          await shorten.waitFor();
          assert.ok(await shorten.evaluate(b=>b.classList.contains('button-filled')));
          assert.ok(await main.getByRole('button',{name:'Use multiple pages'}).first().isVisible());
          await shorten.click();
          const modal=p.locator('#sheet');
          await modal.getByRole('button',{name:'Create one-page draft'}).waitFor();
          if(studio==='shorten'){
            await modal.getByRole('button',{name:'Create one-page draft'}).click();
            await main.locator('.ig-preview').waitFor({timeout:30000});
          }else{
            await modal.getByRole('button',{name:'Cancel',exact:true}).click();
            await main.getByRole('button',{name:'Use multiple pages'}).first().click();
            await main.getByRole('button',{name:'Page 2',exact:true}).waitFor({timeout:30000});
            await main.getByRole('button',{name:'Page 2',exact:true}).click();
          }
          await p.locator('.ig-preview').evaluate(img=>img.decode());
          assert.equal(await p.locator('.ig-preview').evaluate(img=>img.naturalHeight),studio==='shorten'?1350:2700);
          await main.getByRole('button',{name:'Reading view'}).click();
          const paper=main.locator('.ig-reading');
          await paper.locator('h3').waitFor();
          assert.ok(await paper.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&parseFloat(getComputedStyle(el).fontSize)>=16));
          assert.equal(await main.locator('.ig-preview').isVisible(),false);
          await paper.getByText('Source details').click();
          assert.match(await paper.innerText(),/SHA256/);
          if(studio==='crowded'){
            assert.match(await paper.innerText(),/Page 2 of 2/);
            await paper.getByText('Source details').click();
            await paper.evaluate(el=>el.scrollTop=0);
            if(process.env.ART_SHOTS)await paper.screenshot({path:process.env.ART_SHOTS+'/reading.png'});
            await main.getByRole('button',{name:'Page 1',exact:true}).click();
            assert.ok(await main.locator('.ig-preview').isVisible());
            await main.getByRole('button',{name:'Make a tall poster'}).click();
            await modal.getByRole('button',{name:'Create tall poster'}).click();
            await p.waitForFunction(()=>document.querySelector('.ig-preview')?.naturalHeight===2160,null,{timeout:30000});
            assert.equal(await main.getByRole('button',{name:'Page 2',exact:true}).count(),0);
          }
          assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
          assert.deepEqual(await p.evaluate(async () => (await request('/api/fixture-calls')).calls), []);
          return;
        }
        if (studio === 'savedPlan') {
          await p.getByText('Open Saved plan', {exact:true}).click();
          await p.getByRole('button',{name:'Use saved plan'}).first().click();
          await p.getByText('This story needs a correction').waitFor();
          assert.match(await p.locator('main').innerText(), /Queues decouple senders/);
          assert.equal(await p.getByRole('button',{name:'Use saved plan'}).count(), 0);
          assert.deepEqual(await p.evaluate(async () => (await request('/api/fixture-calls')).calls), []);
          await p.getByRole('button',{name:'Review source material'}).first().click();
          await p.locator('[data-ig-part=sources][open]').waitFor();
          await p.getByRole('button',{name:'Ask for a new plan'}).click();
          await p.getByRole('button',{name:'Use this story'}).first().waitFor();
          assert.deepEqual(await p.evaluate(async () => (await request('/api/fixture-calls')).calls), ['story']);
          return;
        }
        if (studio === 'copy') {
          await p.getByText('Open Explain detection and response', {exact:true}).click();
          await p.getByRole('button',{name:'Edit story copy'}).first().click();
          await p.getByLabel('Headline',{exact:true}).fill('Revised headline');
          await p.getByRole('button',{name:'Save copy'}).click();
          await p.locator('#sheet').waitFor({state:'hidden'});
          await p.getByRole('button',{name:'Build page',exact:true}).first().click();
          await p.locator('#sheet').getByRole('heading',{name:'Revised headline',exact:true}).waitFor();
          const sheet=p.locator('#sheet');
          assert.equal(await sheet.getByLabel('Page design').inputValue(),'technical');
          assert.ok(await sheet.getByRole('button',{name:'Create draft'}).isVisible());
          assert.match(await sheet.locator('.ig-design-proof').innerText(), /Local layout/);
          await sheet.getByText('Review story copy',{exact:true}).click();
          await sheet.getByText('Collection, analysis, review and approved action.',{exact:true}).waitFor();
          return;
        }
        if (studio === 'drawing') {
          await p.getByText('Review',{exact:true}).first().click();
          await p.setViewportSize({width:768,height:900});
          const picker=p.locator('.slide-picker');
          await picker.selectOption({index:1});
          const insert=p.getByRole('button',{name:'Illustrate this slide',exact:true});
          const note=p.locator('textarea[id^=desk-note-]').first();
          await note.fill('Preserve the first diagram.');
          await insert.click();await insert.click();
          assert.match(await note.inputValue(),/^Preserve the first diagram/);
          assert.equal((await note.inputValue()).split('original illustration').length,2);
          assert.ok(await note.evaluate(el=>el===document.activeElement));
          return;
        }
        if (studio === 'story') {
          await p.evaluate(path => show('deck',{path}),meta.path);
          await p.locator('.story-index input[type=checkbox]').first().waitFor();
          const strip=p.locator('.visual-strip');
          assert.equal(await strip.locator('svg').count(),3);
          for(const width of [1440,768,390,320]){
            await p.setViewportSize({width,height:850});
            assert.ok(await strip.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
            if(width===768&&process.env.ART_SHOTS)await strip.screenshot({path:process.env.ART_SHOTS+'/strip.png'});
          }
          await strip.locator('button').first().press('Enter');
          await p.locator('.story-section input:focus').waitFor();
          await p.locator('.story-section summary').first().click();
          await p.getByRole('button',{name:'Clear research choices'}).click();
          await p.getByRole('button',{name:'Research all sections'}).waitFor();
          assert.equal(await p.locator('.story-index input:checked').count(),0);
          await p.getByRole('button',{name:'Approve & write slide text'}).waitFor();
          await p.locator('.story-index input[type=checkbox]').first().check();
          await p.getByRole('button',{name:'Approve story & research'}).waitFor();
          const section=p.locator('.story-section').first();
          const title=section.locator('input');
          await section.locator('summary').click();
          await title.fill('Edited section');
          await section.locator('summary').click();
          assert.match(await section.innerText(),/Edited section/);
          assert.match(await strip.innerText(),/Edited section/);
          await p.locator('[data-key=story-add]').click();
          await p.locator('.story-section input:focus').waitFor();
          await p.locator('.story-section input:focus').fill('');
          await p.locator('.story-section summary').last().click();
          await p.locator('[data-key=story-save]').click();
          await p.locator('.story-section input[aria-invalid=true]:focus').waitFor();
          await p.getByRole('button',{name:'Remove section 3'}).click();
          await p.getByRole('button',{name:'Clear research choices'}).click();
          await p.getByRole('button',{name:'Approve & write slide text'}).click();
          await p.getByText('Sketch an illustration',{exact:true}).click({timeout:20000});
          await p.getByLabel('Sketch composition').selectOption('mechanism');
          await p.getByLabel('First label').fill('Before & after');
          await p.getByRole('button',{name:'Switch colors'}).click();
          const drawing=p.waitForEvent('download');
          await p.getByRole('button',{name:'Download SVG'}).click();
          const svg=require('node:fs').readFileSync(await (await drawing).path(),'utf8');
          assert.match(svg,/Before &amp; after/);
          assert.doesNotMatch(svg,/<script|href=|foreignObject/);
          return;
        }
        if (['training', 'presentation', 'slides'].includes(studio))
          await p.getByText('Review', { exact: true }).first().click();
        if (studio === 'home') {
          await p.locator('#shared-recovery button:visible').waitFor();
          assert.equal(await p.locator('.studio-recover:visible').count(),0);
          await checkLauncher(p);
          await p.evaluate(() => {
            const rows=snapshot.studios.slice(0,2).map(({id})=>[id,{state:'saved',items:[
              {id:'item',state:'needs-you',title:id,action:'Review',observed_at:'2026-01-01T12:00:00Z'}
            ]}]);
            snapshot.work_overview=Object.fromEntries(rows);renderWorkOverview();
          });
          const filter=p.locator('#work-studio');
          await filter.selectOption({index:1});
          const id=await filter.inputValue();
          assert.equal(await p.locator('.work-summary').count(),1);
          assert.equal(await p.locator('.work-summary').getAttribute('data-studio'),id);
          await filter.selectOption({index:0});
          assert.equal(await p.locator('.work-summary').count(),2);
          await p.evaluate(()=>{
            const group=Object.values(snapshot.work_overview)[0];
            for(let n=0;n<7;n++)group.items.push({...group.items[0],id:'saved-'+n,title:'Saved '+n});
            renderWorkOverview();
          });
          await p.locator('.work-more').click();
          assert.equal(await p.locator('.work-summary').count(),9);
          await p.locator('.work-more').click();
          assert.equal(await p.locator('.work-summary').count(),6);
          await p.getByText('Open the Library', { exact: true }).first().click();
        }
        if (studio === 'info') await p.getByText('New infographic', { exact: true }).first().click();
        await pause(550);
        if (['stopped', 'completed'].includes(studio)) {
          await p.getByText('Open', { exact: true }).first().click();
          await pause(400);
        }
        if (studio === 'editor') {
          await p.getByText('Open Explain detection and response', { exact: true }).click();
          await pause(350);
          const pulse = p.locator('#ig-pulse');
          const initial = await pulse.getAttribute('data-state');
          for (const state of ['working', 'yours', 'still']) {
            await pulse.evaluate((el, value) => { el.dataset.state = value; }, state);
            assert.equal((await pulse.boundingBox()).height, 6);
            assert.equal(await pulse.evaluate(el => getComputedStyle(el).animationName), 'none');
            assert.equal(await pulse.evaluate(el => getComputedStyle(el).backgroundImage), 'none');
          }
          await p.emulateMedia({ reducedMotion: 'no-preference' });
          await pulse.evaluate(el => { el.dataset.state = 'working'; });
          assert.equal(await pulse.evaluate(el => getComputedStyle(el).animationName), 'pulse-travels');
          await pulse.evaluate((el, value) => { el.dataset.state = value; }, initial);
          await p.emulateMedia({ reducedMotion: 'reduce' });
        }
        if (studio === 'slides') {
          await p.locator('.parts-item').filter({ hasText: 'Deck' }).first().click();
          await pause(350);
        }
        await checkLayout(p, studio);
        await interact(p, studio);
      }).catch((error) => {
        console.error(studio, error.stack);
        failed.push(studio);
      });
    assert.deepEqual(failed, []);
  } finally {
    await browser.close();
  }
})();
