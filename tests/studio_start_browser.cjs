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
      await button('Start').click();
      await page.locator('.lesson-outline').waitFor({timeout: 15000});
      await page.locator('.lesson-expand').first().click();
      await page.locator('.lesson-fields:visible [data-key$="-title"]').first().waitFor();
      assert.equal(await page.locator('.toast:visible').count(), 0);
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
