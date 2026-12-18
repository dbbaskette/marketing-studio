// Play the runner, including the real local research helper. No provider or personal state.
const {chromium} = require('playwright');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const assert = require('node:assert/strict');

async function course(browser, width, height, colorScheme) {
  const fixture = spawn(process.env.PYTHON || 'python3', ['-B', 'studios/training/tests/ui/course_fixture.py'],
    {stdio:['ignore','pipe','inherit']});
  const page = await browser.newPage({viewport:{width,height},colorScheme,reducedMotion:'reduce'});
  const errors = [];
  page.on('pageerror', e => { errors.push(e.message); console.error(e.message); });
  page.setDefaultTimeout(14000);
  await page.route('**/*', route => new URL(route.request().url()).hostname === '127.0.0.1' ? route.continue() : route.abort());
  const shot = async name => {
    if (process.env.COURSE_SHOTS) await page.screenshot({path:process.env.COURSE_SHOTS + '/' + name + '-' + width + '.png'});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), name);
  };
  try {
    const [chunk] = await Promise.race([once(fixture.stdout,'data'),once(fixture,'exit').then(()=>{ throw Error('Fixture exited'); })]);
    // Release the initial draft lookup *after* typing. A late reply must not replace the field.
    let releaseLookup;
    const lookup = new Promise(resolve => { releaseLookup = resolve; });
    await page.route('**/api/intake-draft*', async route => {
      await lookup;
      await route.fallback();
    });
    const restored = page.waitForResponse(response => response.url().includes('/api/intake-draft'));
    await page.goto(JSON.parse(chunk.toString()).url);
    const get = s => page.locator(s), click = name => page.getByRole('button',{name,exact:true}).click();
    const topic = 'Rolling restarts';
    await get('#training-start-title').fill(topic);
    releaseLookup();
    await restored;
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    assert.equal(await get('#training-start-title').inputValue(), topic);
    await get('#training-start-title').press('Enter');
    assert.equal(await get('#new-topic').inputValue(),topic);
    assert.equal(await get('#new-audience').inputValue(),'Beginners');
    await shot('goal');
    await click('Next');
    const web = get('[data-key="research-external"]');
    assert.equal(await web.isChecked(),false);
    await web.check();
    await click('Next');
    await click('Create outline');
    await get('.course-route').filter({hasText:'Essential'}).waitFor();
    await shot('outline');
    await click('Approve outline & research');
    await get('.course-page').waitFor();
    await get('.course-progress').filter({hasText:'Checking sources'}).waitFor();
    assert.ok(await get('.course-title').evaluate(el => el.getBoundingClientRect().top > 0));
    const diagram = get('.course-example .lesson-change');
    await diagram.waitFor();
    assert.equal(await diagram.locator('.lesson-result').innerText(), '?');
    await click('Reveal outcome');
    assert.equal(await diagram.locator('.lesson-result').innerText(), 'One');
    await shot('reader');
    await click('Try again');
    const exported = page.waitForEvent('download');
    await click('Download diagram');
    const svg = require('node:fs').readFileSync(await (await exported).path(), 'utf8');
    assert.match(svg, /Serving instances/);
    assert.match(svg, />One</);
    assert.doesNotMatch(svg, /<script|<foreignObject|href=/);
    assert.deepEqual(await page.evaluate(() => {
      const render = text => GuideReview.content({text}).querySelectorAll('.lesson-change').length;
      const header = '| Item | Before | After |\n| --- | --- | --- |\n';
      return [render(header+'| Widget | On | |'),render(header+'| A | B | [Source](https://example.org) |'),
        render(header.replace('After','Cost')+'| A | B | C |'),render(header+'| A | B | C |')];
    }),[0,0,0,1]);
    if (width >= 1152) await get('.course-map button').nth(1).click();
    else await get('.course-page select').selectOption({index:1});
    const selected = await get('.course-title').innerText();
    await click('Edit lesson');
    await get('#lesson-example').fill('My example for the learner.');
    await get('.lesson-builder summary').click();
    await get('.lesson-fields input').nth(0).fill('Capacity');
    await get('.lesson-fields input').nth(1).fill('Three');
    await get('.lesson-fields input').nth(2).fill('Two');
    await click('Insert diagram');
    await page.waitForTimeout(2300);
    assert.equal(await get('.course-title').innerText(),selected);
    assert.match(await get('#lesson-example').inputValue(), /My example for the learner[.][\s\S]*Capacity [|] Three [|] Two/);
    await click('Save lesson');
    await get('.course-example').filter({hasText:'My example'}).waitFor();
    fixture.kill('SIGUSR1');
    await get('.guide-paper').waitFor();
    await get('.guide-paper').filter({hasText:'My example for the learner.'}).waitFor();
    await get('.guide-paper .lesson-change').filter({hasText:'Capacity'}).waitFor();
    await shot('guide');
    await get('.guide-paper .instructor-notes summary').click();
    await get('.instructor-notes').filter({hasText:'Look for'}).waitFor();
    await click('Learner view');
    await get('.guide-preview').filter({hasText:'My example for the learner.'}).waitFor();
    assert.equal(await get('.guide-preview .instructor-notes').count(),0);
    await get('.guide-preview .lesson-change').filter({hasText:'Capacity'}).waitFor();
    await get('.guide-preview').getByRole('button',{name:'Reveal outcome'}).click();
    assert.equal(await get('.guide-preview .lesson-result').innerText(),'Two');
    await click('Back to review');
    assert.deepEqual(errors,[]);
    console.log('Course passed at',width);
  } catch (error) {
    console.error((await page.locator('body').innerText()).slice(0,1450));
    throw error;
  } finally { fixture.kill(); await page.close(); }
}

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const size of [[1440,900,'light'],[390,844,'dark'],[768,1024,'light']])
      await course(browser,...size);
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
