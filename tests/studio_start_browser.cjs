// Run from the repository root with Playwright available. Every start gets a fresh workspace.
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const assert = require('node:assert/strict');

const fixtures = {
  blog: ['tests/blog_browsing_fixture.py'],
  presentation: ['studios/presentation/tests/ui/intake_fixture.py'],
  training: ['studios/training/tests/ui/training_plan_fixture.py', '--new'],
};

async function check(browser, studio, width, height, colorScheme) {
  const server = spawn(process.env.PYTHON || 'python3', ['-B', ...fixtures[studio]], {
    stdio: ['ignore', 'pipe', 'inherit'],
  });
  let page;
  try {
    const [data] = await Promise.race([
      once(server.stdout, 'data'),
      once(server, 'exit').then(() => { throw new Error('Fixture failed to start'); }),
    ]);
    page = await browser.newPage({ viewport: {width, height}, colorScheme, isMobile: width < 500, hasTouch: width < 500 });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => ['127.0.0.1', 'localhost'].includes(new URL(route.request().url()).hostname)
      ? route.continue() : route.abort());
    page.setDefaultTimeout(8000);
    await page.goto(JSON.parse(data.toString()).url);
    const input = page.locator('#' + studio + '-start-title');
    await input.waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    const text = 'A practical introduction';
    await input.fill(text);
    if (studio === 'blog') {
      await page.evaluate(() => sHome());
      assert.equal(await input.inputValue(), text);
      assert.ok(await input.evaluate(el => el === document.activeElement));
    }
    if (width === 320) await input.press('Enter');
    else await page.locator('.studio-start button[type=submit]').click();
    if (studio === 'presentation') {
      await page.locator('#new-title').waitFor();
      await page.getByRole('button', {name: 'Back', exact: true}).click();
      await page.getByRole('button', {name: 'Next', exact: true}).click();
    }
    const title = page.locator(studio === 'blog' ? '#desk-title' : '#new-title');
    await title.waitFor();
    assert.equal(await title.inputValue(), text);
    const button = name => page.getByRole('button', {name, exact: true});
    if (studio === 'blog') {
      await page.locator('#desk-point').fill('A practical takeaway');
      await button('Next · Writing preferences').click();
      await button('Write draft').waitFor();
    } else if (studio === 'presentation') {
      await page.locator('#new-audience').fill('A new teammate');
      await page.locator('#new-goal').fill('Understand a process');
      await button('Next').click();
      await page.locator('.intake-outcome').waitFor();
      await button('Start').waitFor();
    } else {
      await page.locator('#new-topic').fill('Complete a task');
      await page.locator('#new-audience').fill('A new teammate');
      await button('Next').click();
      const web = page.locator('[data-key="research-external"]');
      await web.waitFor();
      assert.equal(await web.isChecked(), false);
      assert.ok(await web.evaluate(el => el.getBoundingClientRect().bottom < innerHeight));
      await button('Next').click();
      await page.locator('#new-problem:visible').waitFor();
      assert.ok(await web.evaluate(el => document.activeElement === el));
      await web.check();
      await page.locator('#new-problem').waitFor({state: 'hidden'});
      await button('Next').click();
      await page.locator('.intake-outcome').filter({hasText: 'Web search'}).waitFor();
      const levels = page.locator('#training-levels > summary');
      const materials = page.locator('#training-materials > summary');
      assert.match(await levels.innerText(), /101 · Introduction/);
      assert.match(await materials.innerText(), /Learner guide/);
      assert.equal(await page.locator('#new-level-201').isVisible(), false);
      assert.equal(await page.locator('#new-practice-yoodli').isVisible(), false);
      await levels.click();
      await page.locator('#new-level-201').check();
      assert.match(await levels.innerText(), /101 · 201/);
      await page.locator('#new-level-201').uncheck();
      await levels.click();
      await materials.click();
      const yoodli = page.locator('#new-practice-yoodli');
      await yoodli.check();
      assert.match(await materials.innerText(), /Reference brief · Practice scenarios · Yoodli/);
      await button('Define scenarios').click();
      await materials.click();
      await button('Create outline').click();
      const scenario = page.locator('#new-scenario-options textarea').first();
      await scenario.waitFor();
      assert.ok(await scenario.evaluate(el => el === document.activeElement));
      await scenario.fill('A short task');
      await button('Add scenario').click();
      await materials.click();
      await button('Create outline').click();
      const second = page.locator('#new-scenario-options textarea').nth(1);
      assert.ok(await second.evaluate(el => el === document.activeElement));
      await second.fill('A second task');
      await yoodli.uncheck();
      assert.equal(await page.locator('#new-material-scenario').isChecked(), false);
      assert.equal(await page.locator('#new-material-brief').isChecked(), false);
      await materials.click();
      await button('Create outline').click();
      await page.locator('.lesson-outline').waitFor({timeout: 15000});
      const save = button('Save outline');
      const approve = button('Approve outline & research');
      if (width <= 390) {
        const boxes = await Promise.all([save.boundingBox(), approve.boundingBox()]);
        assert.ok(boxes.every(box => box.height >= 44 && box.x >= 0 && box.x + box.width <= width));
        assert.ok(Math.abs(boxes[0].y - boxes[1].y) < 10);
      }
      await page.locator('.lesson-expand').first().click();
      const lesson = page.locator('.lesson-fields:visible [data-key$="-title"]').first();
      await lesson.waitFor();
      assert.equal(await page.locator('.toast:visible').count(), 0);
      await lesson.fill('Updated lesson');
      const saved = page.waitForResponse(r => r.url().endsWith('/api/training-plan') && r.ok());
      await button('Save outline').click();
      await saved;
      await page.reload();
      await page.locator('.lesson-title').filter({hasText: 'Updated lesson'}).waitFor();
    }
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    assert.deepEqual(errors, []);
    console.log('PASS', studio, width);
  } finally {
    server.kill();
    await page?.close();
  }
}

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM});
  try {
    for (const studio of Object.keys(fixtures)) {
      for (const size of [[390, 844, 'dark'], [320, 640, 'light'], [768, 1024, 'light'], [1440, 900, 'light']]) {
        await check(browser, studio, ...size);
      }
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
