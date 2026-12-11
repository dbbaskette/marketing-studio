'use strict';
// Marketing Studio's Brands screen: brand packs and icon libraries in the configured brands
// repository, and the working copies that make and update them. It is a front for Harness
// Brand's pack commands and the person's assistant: every change happens on a working copy,
// and storage changes only when the person saves. Loaded by app.js, which hands it the page's
// own helpers (open).
(() => {
  const $ = selector => document.querySelector(selector);
  let ctx = null, key = null, timer = null, pictures = [], listed = null, pending = null, pictureEpoch = 0, lastBasis = null;
  // A hidden tab asks nothing: each poll waits for the page to be shown (one wait each, which
  // leave() lets go) and then reads at once. A failed read is said once and tried again, each
  // wait twice the last up to POLL_MOST; the first answer puts it back to the usual beat (#564).
  const POLL = 1500, POLL_MOST = 30000, waits = new Map(), failures = {work: 0, rebrand: 0};
  function later(name) { return Math.min(POLL_MOST, POLL * 2 ** failures[name]); }
  function whenShown(name, run) {
    const held = waits.get(name);
    if (held) { held.run = run; return; }   // the newest asker is run, still one wait
    const wait = {run, back: () => { if (document.hidden) return; document.removeEventListener('visibilitychange', wait.back); waits.delete(name); wait.run(); }};
    waits.set(name, wait);
    document.addEventListener('visibilitychange', wait.back);
  }
  function stopWaiting() {
    for (const wait of waits.values()) document.removeEventListener('visibilitychange', wait.back);
    waits.clear(); failures.work = 0; failures.rebrand = 0;
  }
  function failed(name, error) { if (!failures[name]++) ctx.problem(error); }
  const words = {brand: 'brand pack', library: 'icon library'};

  function el(tag, text, className, attributes = {}) {
    const node = ctx.element(tag, text, className);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    return node;
  }
  const locked = (node, running) => { if (running) node.setAttribute('aria-disabled', 'true'); return node; };
  function button(label, kind, action) {
    const node = el('button', label, kind ? `button ${kind}` : 'button', {type: 'button'});
    node.dataset.action = label;
    node.addEventListener('click', async () => {
      if (ctx.isBusy(node) || node.getAttribute('aria-disabled') === 'true') return;
      const done = ctx.busy(node, `${label}…`);
      try { await action(node); } catch (error) { ctx.problem(error); } finally { done(); }
    });
    return node;
  }
  function card(title, ...parts) {
    const node = el('section', '', 'card');
    if (title) node.append(el('h3', title, 'card-title'));
    node.append(...parts.filter(Boolean));
    return node;
  }
  function bar(...buttons) { const node = el('div', '', 'bar'); node.append(...buttons.filter(Boolean)); return node; }
  function forget() { pictureEpoch++; for (const url of pictures) URL.revokeObjectURL(url); pictures = []; }
  function picture(path, alt, className) {
    const image = el('img', '', className, {alt, loading: 'lazy', decoding: 'async'});
    const epoch = pictureEpoch;
    ctx.file({key, path}).then(url => { if (epoch !== pictureEpoch) { URL.revokeObjectURL(url); return; } pictures.push(url); image.src = url; })
      .catch(() => image.replaceWith(el('p', `${alt}: the picture could not be shown.`, 'field-hint quiet')));
    return image;
  }
  function body() { return $('#brands-body'); }
  function toolbar(list) {
    $('#brands-back').hidden = !key;
    $('#brands-new').hidden = Boolean(key) || !list;
    $('#brands-new-library').hidden = Boolean(key) || !list;
  }
  function size(bytes) {
    return bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : bytes >= 1e3 ? `${Math.round(bytes / 1e3)} KB` : `${bytes} bytes`;
  }

  // --- the list ------------------------------------------------------------------------
  async function showList() {
    key = null; delete body().dataset.work; clearTimeout(timer); forget();
    toolbar(null);
    body().replaceChildren(el('p', 'Looking for your brand packs…', 'quiet'));
    listed = await ctx.api('brand-list', {});
    if (key || !ctx.here()) return;
    const parts = [el('div', '', 'intro')];
    parts[0].append(el('h2', 'Brands', 'large-title'),
      el('p', 'Brand packs and icon libraries the studios use. Making or updating one runs Harness Brand and your assistant on a working copy on this computer; storage changes only when you save.', 'lede'));
    if (listed.unavailable) {
      parts.push(el('p', listed.unavailable, 'paper callout'));
      body().replaceChildren(...parts);
      return;
    }
    toolbar(listed);
    if (listed.work.length) {
      const list = el('ul', '', 'brand-rows');
      for (const work of listed.work) {
        const row = el('li', '', 'brand-row');
        const text = el('div', '', 'brand-row-text');
        text.append(el('span', work.name, 'row-title'),
          el('span', `${work.update ? 'Updating the' : 'New'} ${words[work.kind]} ${work.id}${work.task === 'running' ? ', working now' : ''}`, 'quiet'));
        row.append(text, bar(button('Continue', '', () => openWork(work.key)),
          button('Discard', 'button-quiet', node => discard(work, node))));
        list.append(row);
      }
      parts.push(card('In progress', list));
    }
    if (listed.rebrand) parts.push(rebrandCard(listed.rebrand));
    parts.push(card('Brand packs', packTable(listed.packs)), card('Icon libraries', libraryTable(listed.libraries)));
    const unshared = [...listed.packs, ...listed.libraries].filter(item => item.unshared).length;
    if (listed.team && listed.push?.commits) {
      const pushNode = card('Not pushed yet', el('p', `${unshared === 1 ? 'One saved brand or library is' : `${unshared} saved brands and libraries are`} committed on this computer and not in the brands repository yet.`),
        pushOffer(listed.push));
      pushNode.classList.add('brand-push');
      parts.push(pushNode);
    }
    parts.push(el('p', `Kept in ${listed.where}. ${listed.skill.name} ${listed.skill.version || ''} reads them.`, 'quiet'));
    body().replaceChildren(...parts);
    const heading = parts[0].querySelector('h2');
    if (heading && !body().contains(document.activeElement)) { heading.tabIndex = -1; heading.focus({preventScroll: true}); }
  }
  function checkCell(check) {
    const cell = el('td');
    if (check.ok === null) { cell.append(el('span', 'Checked when saved', 'quiet')); return cell; }
    cell.append(ctx.stateLine(check.ok ? 'done' : 'review', check.ok ? 'Passes pack check' : 'Does not pass'));
    if (!check.ok && check.problems.length) cell.append(el('p', check.problems[0], 'field-hint quiet'));
    return cell;
  }
  function table(caption, heads, rows, empty) {
    if (!rows.length) return el('p', empty, 'field-hint quiet');
    const node = el('table', '', 'table');
    node.append(el('caption', caption, 'offscreen'));
    const head = el('thead'), line = el('tr');
    for (const name of heads) line.append(el('th', name, '', {scope: 'col'}));
    head.append(line);
    const rowsNode = el('tbody');
    for (const row of rows) {
      [...row.children].forEach((cell, index) => {
        if (cell.tagName === 'TD' && heads[index] && !cell.hasAttribute('data-label')) cell.dataset.label = heads[index];
      });
    }
    rowsNode.append(...rows);
    node.append(head, rowsNode);
    const scroll = el('div', '', 'brand-table', {tabindex: '0', role: 'region', 'aria-label': caption});
    scroll.append(node);
    return scroll;
  }
  function packTable(packs) {
    return table('Brand packs', ['Brand', 'Variants', 'Slides', 'Check', 'Action'], packs.map(pack => {
      const row = el('tr');
      const name = el('th', '', '', {scope: 'row'});
      name.append(el('span', pack.name, 'row-title'), el('span', ` ${pack.id}`, 'quiet'), templates(pack));
      const action = el('td');
      action.append(button('Update', '', () => start({kind: 'brand', id: pack.id, update: true})));
      row.append(name, el('td', pack.variants.join(', ') || 'None'), el('td', pack.slides ? 'Yes' : 'Writing only'), checkCell(pack.check), action);
      return row;
    }), 'No brand packs yet. New brand makes one from its sources.');
  }
  // A brand's Word document templates, under its name: Harness Brand is asked only when the
  // person opens them, and each one downloads from the page server, which offers exactly the
  // files Harness Brand listed for that brand.
  function templates(pack) {
    const more = el('details', '', 'brand-lines brand-documents');
    const summary = el('summary', 'Document templates');
    const holder = el('div', '', 'brand-document-list', {'aria-live': 'polite'});
    more.append(summary, holder);
    let asked = false;
    more.addEventListener('toggle', async () => {
      if (!more.open || asked) return;
      asked = true;
      holder.replaceChildren(el('p', 'Asking Harness Brand for the templates…', 'field-hint quiet'));
      try {
        const found = await ctx.api('brand-documents', {id: pack.id});
        const left = found.left ? el('p', `${found.left === 1 ? 'One template' : `${found.left} templates`} could not be shown: Harness Brand listed ${found.left === 1 ? 'it' : 'them'} without saying what ${found.left === 1 ? 'it is' : 'they are'}.`, 'field-hint quiet') : null;
        if (!found.documents.length) { holder.replaceChildren(...(left ? [left] : [el('p', `${pack.name} has no document templates.`, 'field-hint quiet')])); return; }
        const list = el('ul', '', 'brand-document-rows');
        for (const template of found.documents) list.append(templateRow(pack, template));
        holder.replaceChildren(...[list, left].filter(Boolean));
      } catch (error) {
        asked = false;
        holder.replaceChildren(el('p', `${error.message} Close and open this again to retry.`, 'field-hint'));
      }
    });
    return more;
  }
  function templateRow(pack, template) {
    const item = el('li', '', 'brand-document');
    const text = el('div', '', 'brand-row-text');
    text.append(el('span', `${template.name}${template.page ? `, ${template.page}` : ''}`, 'row-title'));
    if (template.useWhen) text.append(el('span', template.useWhen, 'quiet'));
    if (template.notes) text.append(el('span', template.notes, 'field-hint quiet'));
    text.append(el('span', template.file, 'field-hint quiet'));
    const get = button('Download', '', async () => {
      const url = await ctx.file({id: pack.id, template: template.id}, 'brand-document');
      const link = el('a', '', '', {href: url, download: template.file});
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
      ctx.inform(`Downloaded ${template.file}.`);
    });
    get.setAttribute('aria-label', `Download ${template.name}`);
    item.append(text, bar(get));
    return item;
  }
  // --- Rebrand a Google file -----------------------------------------------------------
  // Harness Brand's rebrand run, one at a time: the person pastes a Google Slides or Docs
  // link and chooses a brand; Harness Brand is asked whether it can, the page says what will
  // happen, and only then does the copy start. The job runs on the computer, so a reload or
  // another screen finds it where it was. The card polls only while it runs.
  let rebrandTimer = null, rebrandDraft = null;
  const kindWords = {slides: 'Google Slides deck', docs: 'Google Doc'};
  function rebrandCard(state) {
    clearTimeout(rebrandTimer);
    const node = card('Rebrand a Google file');
    node.classList.add('brand-rebrand');
    const job = state.job;
    if (job) node.append(...rebrandJob(job));
    if (!job || job.state !== 'running') node.append(...rebrandForm(state, Boolean(job)));
    if (job?.state === 'running') rebrandTimer = setTimeout(() => refreshRebrand(node), POLL);
    return node;
  }
  async function refreshRebrand(node) {
    if (key || !ctx.here() || !node.isConnected) return;
    if (document.hidden) { whenShown('rebrand', () => refreshRebrand(node)); return; }
    let state;
    try { state = await ctx.api('brand-rebrand', {}); }
    catch (error) {
      if (key || !ctx.here() || !node.isConnected) return;
      failed('rebrand', error);
      clearTimeout(rebrandTimer); rebrandTimer = setTimeout(() => refreshRebrand(node), later('rebrand'));
      return;
    }
    failures.rebrand = 0;
    if (key || !ctx.here() || !node.isConnected) return;
    try { swap(node, rebrandCard(state)); } catch (error) { ctx.problem(error); }
  }
  function rebrandJob(job) {
    const shown = [];
    const words = {running: 'Working', done: 'Finished', failed: 'Did not finish', stopped: 'Stopped'}[job.state];
    const top = el('div', '', 'part-head');
    top.append(el('p', `${job.brandName} copy of a ${kindWords[job.kind] || 'Google file'}`, 'row-title'),
      ctx.stateLine(job.state === 'done' ? 'done' : job.state === 'running' ? 'current' : 'review', words));
    shown.push(top);
    if (job.state === 'running') {
      shown.push(el('p', 'Harness Brand is making a new copy in your Google Drive; the original stays as it is. You can leave this page: it keeps running.', 'quiet'));
      const last = job.lines[job.lines.length - 1];
      if (last) shown.push(el('p', `Now: ${last}`, 'activity-now'));
    }
    const result = job.result;
    const copy = result?.url || job.copy;
    if (job.state === 'done') {
      shown.push(el('p', `Harness Brand’s verdict: ${result.verdict}.${result.next ? ` ${result.next}` : ''}`));
      shown.push(el('p', job.review
        ? `${ctx.agent()} reviewed the pages: ${result.review || 'no review was reported'}. Look at the copy before you use it.`
        : 'Awaiting your visual check: open the copy and look at every page before you use it. Harness Brand checked that every word was kept, not how it looks.', 'paper callout'));
    } else if (job.state !== 'running') {
      shown.push(el('p', job.detail, job.state === 'failed' ? 'paper callout' : 'quiet'));
      if (result) shown.push(el('p', `Harness Brand’s verdict: ${result.verdict}.${result.next ? ` ${result.next}` : ''}`, 'quiet'));
    }
    if (copy) {
      const link = el('a', 'Open the new copy in Google Drive', 'button', {href: copy, target: '_blank', rel: 'noreferrer'});
      shown.push(bar(link));
    }
    if (result?.report) {
      const more = el('details', '', 'brand-lines');
      more.dataset.key = 'rebrand-report';
      more.append(el('summary', 'Show the report'), el('pre', result.report, 'brand-code'));
      if (result.reportPath) more.append(el('p', `Kept on this computer at ${result.reportPath}${result.reportWhole ? '' : ', where it is longer than shown here'}.`, 'field-hint quiet'));
      shown.push(more);
    }
    if (job.lines.length > 1) {
      const more = el('details', '', 'brand-lines');
      more.dataset.key = 'rebrand-lines';
      more.append(el('summary', 'Show activity'));
      const list = el('ol', '', 'quiet');
      for (const line of job.lines) list.append(el('li', line));
      more.append(list);
      shown.push(more);
    }
    if (job.state === 'running') shown.push(bar(button('Stop', 'button-quiet', async () => {
      const node = body().querySelector('.brand-rebrand');
      const state = await ctx.api('brand-rebrand-stop', {});
      if (node) swap(node, rebrandCard({...state, brands: rebrandDraft?.brands || []}));
      ctx.inform('Stopping the rebrand.');
    })));
    else shown.push(bar(button('Put this result away', 'button-quiet', async () => {
      const node = body().querySelector('.brand-rebrand');
      const state = await ctx.api('brand-rebrand-clear', {});
      if (node) swap(node, rebrandCard({...state, brands: rebrandDraft?.brands || []}));
    })));
    return shown;
  }
  function rebrandForm(state, another) {
    rebrandDraft = {...(rebrandDraft || {}), brands: state.brands || []};
    const shown = [el('p', another ? 'Rebrand another file:' : 'Make a copy of an existing Google Slides deck or Google Doc in one of your brands. Harness Brand makes the copy; the original stays as it is.', 'quiet')];
    if (!state.brands?.length) { shown.push(el('p', 'There are no brands in the brands folder yet.', 'field-hint quiet')); return shown; }
    const grid = el('div', '', 'field-grid');
    const linkField = el('div', '', 'field full');
    const link = el('input', '', 'input', {id: 'brand-rebrand-link', type: 'url', inputmode: 'url', autocomplete: 'off', spellcheck: 'false',
      placeholder: 'https://docs.google.com/presentation/d/…', 'aria-describedby': 'brand-rebrand-link-hint'});
    link.value = rebrandDraft.link || '';
    link.addEventListener('input', () => { rebrandDraft.link = link.value; });
    linkField.append(el('label', 'Google Slides or Google Docs link', 'field-label', {for: 'brand-rebrand-link'}), link,
      el('p', 'Only a Google Slides or Google Docs file. You need to be able to open and copy it.', 'field-hint quiet', {id: 'brand-rebrand-link-hint'}));
    const brandField = el('div', '', 'field');
    const select = el('select', '', 'input', {id: 'brand-rebrand-brand'});
    for (const brand of state.brands) select.append(new Option(brand.name === brand.id ? brand.id : `${brand.name} (${brand.id})`, brand.id));
    if (rebrandDraft.brand && state.brands.some(brand => brand.id === rebrandDraft.brand)) select.value = rebrandDraft.brand;
    select.addEventListener('change', () => { rebrandDraft.brand = select.value; });
    brandField.append(el('label', 'Brand', 'field-label', {for: 'brand-rebrand-brand'}), select);
    grid.append(linkField, brandField);
    const review = el('input', '', '', {type: 'checkbox', id: 'brand-rebrand-review', 'aria-describedby': 'brand-rebrand-review-hint'});
    review.checked = rebrandDraft.review === true;
    review.addEventListener('change', () => { rebrandDraft.review = review.checked; });
    const tick = el('label', '', 'check');
    tick.append(review, el('span', `Ask ${ctx.agent()} to review the pages`));
    const reviewField = el('div', '', 'field');
    reviewField.append(tick, el('p', `Off unless you tick it. A review sends the pages and their text to ${ctx.agent()}’s provider.`, 'field-hint quiet', {id: 'brand-rebrand-review-hint'}));
    const said = el('div', '', 'brand-rebrand-said', {'aria-live': 'polite'});
    const go = button('Check and rebrand', '', async () => {
      said.replaceChildren();
      if (!link.value.trim()) { link.focus(); throw new Error('Paste the link of the Google Slides or Google Docs file first.'); }
      let checked;
      try { checked = await ctx.api('brand-rebrand-check', {source: link.value.trim(), brand: select.value}); }
      catch (error) {
        // Harness Brand's own reason, kept beside the form, and what to do.
        said.replaceChildren(el('p', error.message, 'paper callout', {role: 'alert'}));
        return;
      }
      confirmRebrand(said, go, checked, review.checked);
    });
    shown.push(grid, reviewField, bar(go), said);
    return shown;
  }
  // What will happen, stated before anything runs; Cancel has the focus.
  function confirmRebrand(said, control, checked, review) {
    const box = el('div', '', 'paper callout confirm-in-place', {role: 'group', 'aria-label': 'Before the copy is made'});
    box.dataset.kind = 'yours';
    const points = el('ul', '', 'brand-rebrand-points');
    for (const point of [
      `A new copy of this ${checked.what}, in ${checked.name}, is made in your Google Drive.`,
      'The original is not changed.',
      'This computer’s Google sign-in (gcloud) is used to read the original and make the copy.',
      review ? `The pages and their text are sent to ${ctx.agent()}’s provider for review.`
        : 'Nothing is sent to an assistant provider: you look at the copy yourself afterwards.']) points.append(el('li', point));
    const make = el('button', 'Make the copy', 'button', {type: 'button'}), keep = el('button', 'Cancel', 'button button-quiet', {type: 'button'});
    box.append(el('p', 'Before it starts:', 'row-title'), points, bar(make, keep));
    const done = () => { box.remove(); control.hidden = false; };
    keep.addEventListener('click', () => { done(); control.focus({preventScroll: true}); });
    box.addEventListener('keydown', event => { if (event.key === 'Escape') { event.preventDefault(); done(); control.focus({preventScroll: true}); } });
    make.addEventListener('click', async () => {
      if (ctx.isBusy(make)) return;
      const finish = ctx.busy(make, 'Starting…');
      try {
        const state = await ctx.api('brand-rebrand-start', {source: checked.source, brand: checked.brand, review, confirm: true});
        rebrandDraft = {brands: state.brands};
        const node = body().querySelector('.brand-rebrand');
        if (node) swap(node, rebrandCard(state));
      } catch (error) { finish(); done(); said.replaceChildren(el('p', error.message, 'paper callout', {role: 'alert'})); }
    });
    said.replaceChildren(box);
    control.hidden = true;
    keep.focus({preventScroll: true});
  }
  function libraryTable(libraries) {
    return table('Icon libraries', ['Library', 'Kind', 'Icons', 'Used by', 'Check', 'Action'], libraries.map(library => {
      const row = el('tr');
      const name = el('th', '', '', {scope: 'row'});
      name.append(el('span', library.name, 'row-title'), el('span', ` ${library.id}`, 'quiet'));
      const action = el('td');
      action.append(button('Update', '', () => start({kind: 'library', id: library.id, update: true})));
      row.append(name, el('td', library.kind === 'picture' ? 'Picture' : library.kind === 'glyph' ? 'Glyph' : 'Unknown'),
        el('td', library.count == null ? '—' : String(library.count)), el('td', library.usedBy.join(', ') || 'No brand yet'),
        checkCell(library.check), action);
      return row;
    }), 'No icon libraries yet. A brand can use any library kept here.');
  }
  // A question asked in place after the control's row, as the Document Library and the
  // shared desk kit ask (Drafting.confirmInPlace, which this page does not load): what will
  // happen, the action, and Keep it, which has the focus and gives it back to the control.
  // One question at a time: asking another first answers the open one with Keep it.
  let asking = null;
  function ask(control, message, action, {keepControl = false, returnFocus = null} = {}) {
    if (asking) asking();
    return new Promise(resolve => {
      const row = control.closest('.bar') || control;
      const box = el('div', '', 'paper callout confirm-in-place');
      box.dataset.kind = 'yours';
      const go = el('button', action, 'button button-danger', {type: 'button'}), out = el('button', 'Keep it', 'button button-quiet', {type: 'button'});
      box.append(el('p', message, '', {role: 'status'}), bar(go, out));
      const wasHidden = control.hidden;
      const focusBack = returnFocus || control;
      let answered = false;
      // `refocus` false when another question takes over: the focus is that one's.
      const done = (answer, refocus = true) => {
        if (answered) return;
        answered = true;
        if (asking === stale) asking = null;
        box.remove();
        if (!keepControl) control.hidden = wasHidden;
        if (!answer && refocus) focusBack?.focus({preventScroll: true});
        resolve(answer);
      };
      const stale = () => done(false, false);
      asking = stale;
      go.addEventListener('click', () => done(true));
      out.addEventListener('click', () => done(false));
      box.addEventListener('keydown', event => { if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); done(false); } });
      row.after(box);
      if (!keepControl) control.hidden = true;
      out.focus({preventScroll: true});
    });
  }
  async function discard(work, control) {
    const message = `Discard the working copy of ${work.name}? Its sources and proposals go; storage stays as it is.`;
    if (!await ask(control, message, 'Discard working copy')) return;
    await ctx.api('brand-discard', {key: work.key});
    ctx.inform(`Discarded the working copy of ${work.name}.`);
    await showList();
  }
  async function start(sent) {
    const work = await ctx.api('brand-start', sent);
    await openWork(work.key, work);
  }

  // --- New, in a sheet -----------------------------------------------------------------
  let sheetKind = 'brand';
  function openSheet(kind, opener) {
    sheetKind = kind;
    const sheet = $('#brands-sheet');
    $('#brands-sheet-title').textContent = kind === 'brand' ? 'New brand' : 'New icon library';
    $('#brands-new-kind').hidden = kind !== 'library';
    const problemNode = $('#brands-sheet-problem');
    if (problemNode) { problemNode.hidden = true; problemNode.textContent = ''; }
    $('#brands-sheet-form').reset();
    sheet.returnTo = opener;
    sheet.showModal();
    $('#brands-new-name').focus();
  }
  function slug(text) { return text.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 63); }

  // --- one working copy ----------------------------------------------------------------
  async function openWork(which, given) {
    if (key !== which) failures.work = 0;   // another brand's failures are not this one's
    key = which; forget();
    const work = given || await ctx.api('brand-work', {key});
    if (key !== which || !ctx.here()) return;
    toolbar(listed);
    render(work);
  }
  // The step the person is on: Sources, Extract, Review (a brand only), then Save.
  function step(work) {
    if (!work.extracted && !(work.update && work.kind === 'brand')) return work.sources.length ? 1 : 0;
    if (work.kind === 'library') return 2;
    return work.ready ? 2 : 3;
  }
  function render(work, savedPart = null) {
    clearTimeout(timer);
    const basis = JSON.stringify({...work, task: null, ready: null});
    if (!savedPart && lastBasis === basis && body().dataset.work === work.key && body().querySelector('.brand-task')) {
      // Only the task and save cards change: drawn again only when what they say changed,
      // keeping Show activity open or shut, its scroll and the focus as the person left them.
      const said = JSON.stringify([work.task, work.ready]);
      if (body().dataset.said !== said) {
        body().dataset.said = said;
        swap(body().querySelector('.brand-task'), taskCard(work));
        const save = body().querySelector('.brand-save');
        if (save) swap(save, saveCard(work));
      }
      if (work.task?.state === 'running') timer = setTimeout(() => refresh(work.key), POLL);
      return;
    }
    delete body().dataset.said;
    lastBasis = basis;
    forget();
    const scroll = window.scrollY;
    const sameWork = body().dataset.work === work.key;
    const detailKey = node => node.dataset.key || node.querySelector('summary')?.textContent || '';
    const drafts = sameWork ? [...body().querySelectorAll('textarea[id], input[id]:not([type=file]), select[id]')]
      .filter(node => node.id !== `brand-part-${work.key}-${savedPart}`
        && (node.type === 'checkbox' ? node.checked !== node.defaultChecked : node.tagName === 'SELECT' || node.value !== node.defaultValue))
      .map(node => node.type === 'checkbox'
        ? {id: node.id, checkbox: true, checked: node.checked}
        : {id: node.id, value: node.value, start: node.selectionStart, end: node.selectionEnd}) : [];
    const active = sameWork ? document.activeElement : null;
    const focusId = active?.id;
    const focusPart = active?.closest('[data-part]')?.dataset.part;
    const focusButton = active?.tagName === 'BUTTON' ? active.dataset.action : null;
    const opened = sameWork ? [...body().querySelectorAll('details[open]')].map(detailKey) : [];
    const parts = [];
    const head = el('div', '', 'intro');
    const heading = el('h2', work.name, 'large-title');
    heading.tabIndex = -1;
    head.append(heading,
      el('p', `${work.update ? 'Updating the' : 'A new'} ${words[work.kind]}, ${work.id}${work.kind === 'library' ? `, ${work.libraryKind}` : ''}. Changes stay in this working copy until you save.`, 'lede'));
    parts.push(head);
    const names = work.kind === 'library' ? ['1. Sources', '2. Extract', '3. Save'] : ['1. Sources', '2. Extract', '3. Review', '4. Save'];
    const steps = el('ol', '', 'workflow-steps', {'aria-label': 'Steps'});
    const at = step(work);
    names.forEach((name, index) => {
      const item = el('li', name, 'workflow-step');
      if (index === at) item.setAttribute('aria-current', 'step');
      steps.append(item);
    });
    parts.push(steps);
    if (work.task) parts.push(taskCard(work));
    parts.push(sourcesCard(work), extractCard(work));
    if (work.kind === 'brand' && (work.extracted || work.update)) parts.push(...reviewCards(work));
    parts.push(saveCard(work));
    body().replaceChildren(...parts);
    body().dataset.work = work.key;
    for (const draft of drafts) {
      const node = document.getElementById(draft.id);
      if (!node) continue;
      if (draft.checkbox) { node.checked = draft.checked; continue; }
      if (node.tagName === 'SELECT' && ![...node.options].some(option => option.value === draft.value)) continue;
      node.value = draft.value;
      if (draft.start !== null && node.setSelectionRange) node.setSelectionRange(draft.start, draft.end);
    }
    for (const detail of body().querySelectorAll('details')) if (opened.includes(detailKey(detail))) detail.open = true;
    let focus = focusId ? document.getElementById(focusId) : null;
    if (!focus && focusButton) focus = [...body().querySelectorAll('button')].find(node => node.dataset.action === focusButton && (!focusPart || node.closest('[data-part]')?.dataset.part === focusPart));
    if (!focus && focusPart) focus = body().querySelector(`[data-part="${focusPart}"] button`);
    if (!focus && !sameWork) focus = heading;
    focus?.focus({preventScroll: true});
    window.scrollTo(0, scroll);
    if (work.task?.state === 'running') timer = setTimeout(() => refresh(work.key), POLL);
  }
  // `old` gives way to `next`, which keeps each disclosure open or shut (by its key or summary), how
  // far its lists were scrolled, and the focused button (by its action).
  function swap(old, next) {
    const named = node => node.dataset.key || node.querySelector('summary')?.textContent || '';
    const shut = new Map([...old.querySelectorAll('details')].map(node => [named(node), node.open]));
    const scrolled = new Map([...old.querySelectorAll('details')].map(node => [named(node), node.querySelector('ol')?.scrollTop || 0]));
    const active = old.contains(document.activeElement) ? document.activeElement.dataset.action : null;
    for (const node of next.querySelectorAll('details')) {
      const name = named(node);
      if (shut.has(name)) node.open = shut.get(name);
    }
    old.replaceWith(next);
    for (const node of next.querySelectorAll('details')) { const list = node.querySelector('ol'); if (list && scrolled.get(named(node))) list.scrollTop = scrolled.get(named(node)); }
    if (active) [...next.querySelectorAll('button')].find(node => node.dataset.action === active)?.focus({preventScroll: true});
  }
  // A hidden tab asks nothing: the working copy is read again as soon as it is shown.
  async function refresh(which) {
    if (key !== which || !ctx.here()) return;
    if (document.hidden) { whenShown('work', () => refresh(which)); return; }
    let work;
    try { work = await ctx.api('brand-work', {key: which}); }
    catch (error) {
      if (key !== which || !ctx.here()) return;
      failed('work', error);
      clearTimeout(timer); timer = setTimeout(() => refresh(which), later('work'));
      return;
    }
    failures.work = 0;
    if (key !== which || !ctx.here()) return;
    try { render(work); } catch (error) { ctx.problem(error); }
  }
  function taskCard(work) {
    const task = work.task;
    const what = task.kind === 'extract' ? 'Extract' : task.part ? 'The assistant, for one part' : 'The assistant';
    const says = {running: 'Working', done: 'Finished', failed: 'Did not finish', stopped: 'Stopped'}[task.state];
    const node = card(null);
    node.className = 'card brand-task';
    const top = el('div', '', 'part-head');
    top.append(el('h3', what, 'card-title'), ctx.stateLine(task.state === 'done' ? 'done' : task.state === 'running' ? 'current' : 'review', says));
    node.append(top);
    const last = task.lines[task.lines.length - 1];
    if (last) node.append(el('p', `${task.state === 'running' ? 'Now: ' : ''}${last}`, 'activity-now'));
    if (task.detail) node.append(el('p', task.detail, task.state === 'failed' ? 'paper callout' : 'quiet'));
    if (task.lines.length > 1) {
      const more = el('details', '', 'brand-lines');
      more.dataset.key = 'task-lines';
      more.append(el('summary', 'Show activity'));
      const list = el('ol', '', 'quiet');
      for (const line of task.lines) list.append(el('li', line));
      more.append(list);
      node.append(more);
    }
    if (task.state === 'running') node.append(bar(button('Stop', 'button-quiet', async () => render(await ctx.api('brand-stop', {key: work.key})))));
    return node;
  }
  function sourcesCard(work) {
    const node = card('Sources');
    node.append(el('p', work.kind === 'library'
      ? 'The icons, as received: SVG files, an icons.json, or a ZIP archive of them.'
      : 'What the pack is made from, as received: the PowerPoint template for each variant, the design-system export, brand guides and logos.', 'quiet'));
    if (work.sources.length) {
      const list = el('ul', '', 'brand-files');
      for (const source of work.sources) {
        const item = el('li', '', 'brand-file');
        item.append(el('span', source.name, 'row-title'), el('span', size(source.size), 'quiet'));
        list.append(item);
      }
      node.append(list);
    } else node.append(el('p', 'No sources yet.', 'field-hint quiet'));
    for (const name of work.clashes) {
      const ask = el('div', '', 'paper callout', {role: 'group', 'aria-label': `Which ${name} to keep`});
      ask.append(el('p', `${name} is already a source. Which do you keep?`),
        bar(button('The one there', '', () => keep(work, name, 'there')),
          button('The new one', '', () => keep(work, name, 'new')),
          button('Both', '', () => keep(work, name, 'both'))));
      node.append(ask);
    }
    const field = el('div', '', 'field');
    const id = `brand-files-${work.key}`;
    const input = el('input', '', 'input', {type: 'file', id, multiple: '', ...(work.kind === 'library' ? {accept: '.svg,.json,.zip'} : {})});
    field.append(el('label', 'Add files', 'field-label', {for: id}), input,
      el('p', 'Each file is copied into this working copy, up to 40 MB each. A file whose name is taken waits until you say which to keep.', 'field-hint quiet'));
    node.append(field, bar(button('Add to sources', '', async () => {
      const files = [...input.files];
      if (!files.length) { input.focus(); throw new Error('Choose the files to add first.'); }
      let latest = null, waiting = 0, added = 0;
      const failed = [];
      for (const chosen of files) {
        if (chosen.size > 40_000_000) {
          failed.push(`${chosen.name}: it is larger than 40 MB.`);
          continue;
        }
        try {
          const content = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
            reader.onerror = () => reject(new Error(`${chosen.name} could not be read.`));
            reader.readAsDataURL(chosen);
          });
          const answer = await ctx.api('brand-source', {key: work.key, name: chosen.name, content});
          latest = answer.work; if (answer.clash) waiting++; else added++;
        } catch (error) {
          failed.push(`${chosen.name}: ${error.message}`);
        }
      }
      if (!failed.length) input.value = '';
      if (latest) render(latest);
      if (added || waiting) ctx.inform(`Added ${added} of ${files.length} file${files.length === 1 ? '' : 's'}${waiting ? `; ${waiting} wait${waiting === 1 ? 's' : ''} for your choice` : ''}.`);
      if (failed.length) throw new Error(failed.join(' '));
    })));
    return node;
  }
  async function keep(work, name, which) {
    const answer = await ctx.api('brand-keep', {key: work.key, name, which});
    ctx.inform(which === 'there' ? `Kept the ${name} that was there.` : which === 'new' ? `Kept the new ${name}.` : `Kept both; the new one is ${answer.kept}.`);
    render(answer.work);
  }

  // --- Extract -------------------------------------------------------------------------
  function extractCard(work) {
    const node = card('Extract');
    const running = work.task?.state === 'running';
    if (work.kind === 'library') {
      node.append(el('p', 'Harness Brand’s pack icons makes the library from the sources and draws a contact sheet. An icon that cannot be used is left out and named.', 'quiet'));
      node.append(bar(locked(button(work.extracted ? 'Extract again' : 'Extract', work.extracted ? '' : 'button-filled', async () => {
        if (running) return; render(await ctx.api('brand-extract', {key: work.key}));
      }), running)));
      if (work.extracted) node.append(...libraryResults(work));
      return node;
    }
    const choices = work.choices;
    node.append(el('p', 'Harness Brand reads the tokens from the design-system export, measures each template, draws a preview of each layout and, for a new pack, drafts the rest for review.', 'quiet'));
    const grid = el('div', '', 'field-grid');
    const exportId = `brand-export-${work.key}`;
    const exportField = el('div', '', 'field');
    const exportSelect = el('select', '', 'input', {id: exportId});
    if (work.update) exportSelect.append(new Option('Keep the tokens there are', ''));
    for (const name of choices.exports) exportSelect.append(new Option(name, name));
    if (!choices.exports.length && !work.update) exportSelect.append(new Option('Add a design-system export first', ''));
    if (work.extracted?.tokens && choices.exports.includes(work.extracted.tokens)) exportSelect.value = work.extracted.tokens;
    exportField.append(el('label', 'Design-system export', 'field-label', {for: exportId}), exportSelect);
    grid.append(exportField);
    const variants = [];
    choices.templates.forEach((template, index) => {
      const field = el('div', '', 'field');
      const id = `brand-variant-${work.key}-${index}`;
      const useId = `${id}-use`;
      const input = el('input', '', 'input input-typed', {id, value: template.variant, maxlength: '31', autocomplete: 'off', spellcheck: 'false'});
      const use = el('input', '', '', {type: 'checkbox', id: useId, checked: ''});
      const check = el('label', '', 'check', {for: useId});
      check.append(use, el('span', `Measure ${template.source}`));
      field.append(check, el('label', `Variant for ${template.source}`, 'field-label', {for: id}), input);
      variants.push({source: template.source, input, use});
      grid.append(field);
    });
    node.append(grid);
    let libraries = [];
    if (!work.update && choices.libraries.length) {
      const set = el('fieldset', '', 'research-choices');
      set.append(el('legend', 'Icon libraries the brand uses', 'field-label'));
      libraries = choices.libraries.map(id => {
        const libId = `brand-library-${work.key}-${id}`;
        const box = el('input', '', '', {type: 'checkbox', id: libId, value: id});
        const label = el('label', '', 'check', {for: libId}); label.append(box, el('span', id)); set.append(label);
        return box;
      });
      node.append(set);
    }
    if (!choices.templates.length) node.append(el('p', 'No PowerPoint template among the sources: the pack will be for writing only, without slides.', 'field-hint quiet'));
    node.append(bar(locked(button(work.extracted ? 'Extract again' : 'Extract', work.extracted ? '' : 'button-filled', async () => {
      if (running) return;
      const sent = {key: work.key, tokens: exportSelect.value || null,
                    templates: variants.filter(item => item.use.checked).map(item => ({source: item.source, variant: item.input.value.trim()})),
                    icons: libraries.filter(box => box.checked).map(box => box.value)};
      render(await ctx.api('brand-extract', sent));
    }), running)));
    if (work.extracted || work.tokens) node.append(...brandResults(work));
    return node;
  }
  function libraryResults(work) {
    const shown = [];
    const found = work.extracted;
    shown.push(el('p', `${found.icons} ${found.kind} icon${found.icons === 1 ? '' : 's'} in the library.`, 'row-title'));
    if (found.skipped.length) {
      const more = el('details', '', 'brand-lines');
      more.dataset.key = 'library-skipped';
      more.append(el('summary', `Left out: ${found.skipped.length}`));
      const list = el('ul');
      for (const left of found.skipped) list.append(el('li', `${left.source}: ${left.file}: ${left.reason}`));
      more.append(list);
      shown.push(more);
    }
    if (work.library?.sheet) {
      const figure = el('figure', '', 'brand-sheet');
      figure.append(picture(work.library.sheet, 'Contact sheet of the icons', 'brand-sheet-image'), el('figcaption', 'Contact sheet', 'field-hint quiet'));
      shown.push(figure);
    }
    return shown;
  }
  function swatch(value, label) {
    const node = el('span', '', 'brand-swatch', {'aria-hidden': 'true'});
    if (value) node.style.background = value; else node.dataset.missing = 'true';
    node.title = label;
    return node;
  }
  function brandResults(work) {
    const shown = [];
    for (const [variant, problemText] of Object.entries(work.extracted?.previews || {})) {
      if (problemText) shown.push(el('p', `No previews for ${variant}. ${problemText}`, 'paper callout'));
    }
    if (work.tokens) {
      const colours = el('ul', '', 'brand-colours', {'aria-label': 'Colours, light and dark'});
      for (const colour of work.tokens.colors) {
        const item = el('li', '', 'brand-colour');
        const pair = el('span', '', 'brand-pair');
        pair.append(swatch(colour.light, `${colour.name}, light: ${colour.light || 'none'}`), swatch(colour.dark || colour.light, `${colour.name}, dark: ${colour.dark || colour.light || 'none'}`));
        const text = el('span', '', 'brand-colour-text');
        text.append(el('span', colour.name, 'row-title'),
          el('span', `Light ${colour.light || '—'} · Dark ${colour.dark || 'the same'}`, 'quiet'));
        if (colour.usage) text.append(el('span', colour.usage, 'field-hint quiet'));
        item.append(pair, text);
        colours.append(item);
      }
      shown.push(el('p', 'Colours', 'field-label'), colours);
      if (work.tokens.styles.length) {
        shown.push(el('p', 'Type styles', 'field-label'), table('Type styles', ['Style', 'Group', 'Size', 'Line height', 'Weight'],
          work.tokens.styles.map(style => {
            const row = el('tr');
            row.append(el('th', style.name, '', {scope: 'row'}), el('td', style.group || '—'), el('td', style.fontSize || '—'),
              el('td', style.lineHeight || '—'), el('td', style.fontWeight == null ? '—' : String(style.fontWeight)));
            return row;
          }), ''));
      }
    }
    for (const [variant, layouts] of Object.entries(work.layouts || {})) {
      const grid = el('ul', '', 'brand-layouts', {'aria-label': `Layouts, ${variant}`});
      for (const layout of layouts) {
        const item = el('li', '', 'brand-layout');
        if (layout.preview) item.append(picture(layout.preview, `${layout.name} preview`, 'brand-preview'));
        else item.append(el('span', 'No preview', 'brand-preview brand-preview-none quiet'));
        item.append(el('span', layout.name, 'row-title'),
          el('span', `${layout.id}${layout.relationship ? ` · ${layout.relationship}` : ''}${layout.used ? '' : ' · no example slide'}`, 'field-hint quiet'));
        grid.append(item);
      }
      shown.push(el('p', `Layouts, ${variant}`, 'field-label'), grid);
    }
    if (work.extracted?.draft?.length) {
      const list = el('ul', '', 'quiet');
      for (const line of work.extracted.draft) list.append(el('li', line));
      shown.push(el('p', 'What the draft leaves to review', 'field-label'), list);
    }
    return shown;
  }

  // --- Review --------------------------------------------------------------------------
  function reviewCards(work) {
    const running = work.task?.state === 'running';
    const cards = [];
    const intro = card('Review');
    const agent = ctx.agent();
    intro.append(el('p', work.update
      ? `Only the parts that differ from the current pack wait for you. ${agent} can propose new versions from the sources; you accept, edit or send back each part.`
      : `${agent} proposes each part from the sources, following Harness Brand’s guide to building a pack. You accept, edit or send back each part. It may write only these judgement files.`, 'quiet'));
    intro.append(bar(locked(button(`Ask ${agent} for every part`, work.parts.some(p => p.by === 'assistant') ? '' : 'button-filled', async () => {
      if (running) return; render(await ctx.api('brand-interpret', {key: work.key}));
    }), running)));
    if (work.notes?.length) {
      const notes = el('div', '', 'paper callout');
      notes.append(el('p', 'Where the sources disagree', 'row-title'));
      const list = el('ul'); for (const note of work.notes) list.append(el('li', note)); notes.append(list);
      intro.append(notes);
    }
    cards.push(intro);
    for (const part of work.parts) cards.push(partCard(work, part, running));
    return cards;
  }
  function partCard(work, part, running) {
    const node = card(null);
    node.className = 'card brand-part';
    node.dataset.part = part.id;
    const top = el('div', '', 'part-head');
    const label = {accepted: 'Accepted', unchanged: 'Unchanged', review: 'Waiting for you'}[part.state];
    top.append(el('h3', part.title, 'card-title'), ctx.stateLine(part.state === 'review' ? 'review' : 'done', label));
    node.append(top, el('p', `${part.file}, ${part.by === 'you' ? 'as you edited it' : part.by === 'assistant' ? `as ${ctx.agent()} proposed it` : part.by === 'draft' ? 'as pack scaffold drafted it' : 'as the current pack has it'}.`, 'field-hint quiet'));
    if (part.state === 'unchanged') {
      const more = el('details', '', 'brand-lines');
      more.dataset.key = `part-${part.id}-show`;
      more.append(el('summary', 'Show it'), el('pre', part.content, 'brand-code'));
      node.append(more);
      return node;
    }
    if (part.id === 'roles' && work.roles) {
      for (const [variant, roles] of Object.entries(work.roles)) {
        const list = el('ul', '', 'brand-colours', {'aria-label': `Colour roles, ${variant}`});
        for (const role of roles) {
          const item = el('li', '', 'brand-colour');
          const text = el('span', '', 'brand-colour-text');
          text.append(el('span', role.role, 'row-title'), el('span', `${role.color}${role.value ? `, ${role.value}` : ', not in tokens.json'}`, 'quiet'));
          item.append(swatch(role.value, `${role.role}: ${role.value || 'missing'}`), text);
          list.append(item);
        }
        node.append(el('p', `Colour roles, ${variant}`, 'field-label'), list);
      }
    }
    if (part.quotes.length) {
      const more = el('details', '', 'brand-lines');
      more.dataset.key = `part-${part.id}-quotes`;
      more.append(el('summary', `Where each rule comes from (${part.quotes.length})`));
      const list = el('ul');
      for (const quote of part.quotes) list.append(el('li', `${quote.rule || ''} — ${quote.source || 'no source given'}`));
      more.append(list);
      node.append(more);
    }
    if (part.current !== null && part.current !== undefined) {
      const before = el('details', '', 'brand-lines');
      before.dataset.key = `part-${part.id}-current`;
      before.append(el('summary', 'The current pack’s version'), el('pre', part.current, 'brand-code'));
      node.append(before);
    }
    const id = `brand-part-${work.key}-${part.id}`;
    const field = el('div', '', 'field');
    const text = el('textarea', '', 'input brand-text', {id, rows: String(Math.min(24, Math.max(8, part.content.split('\n').length))), spellcheck: part.id === 'guide' ? 'true' : 'false'});
    text.defaultValue = part.content;
    text.value = part.content;
    field.append(el('label', part.id === 'guide' ? 'guide.md' : `${part.file}${part.id === 'layouts' ? ', the fields that say what each layout is for' : ''}`, 'field-label', {for: id}), text);
    node.append(field);
    const noteId = `${id}-note`;
    const back = el('details', '', 'brand-lines');
    back.dataset.key = `part-${part.id}-note`;
    const note = el('textarea', '', 'input', {id: noteId, rows: '3', maxlength: '4000'});
    back.append(el('summary', 'Send back with a note'));
    const noteField = el('div', '', 'field');
    noteField.append(el('label', 'What should change', 'field-label', {for: noteId}), note);
    back.append(noteField, bar(locked(button('Send back', '', async () => {
      if (running) return;
      if (!note.value.trim()) { note.focus(); throw new Error('Say in the note what should change.'); }
      render(await ctx.api('brand-interpret', {key: work.key, part: part.id, note: note.value.trim()}));
    }), running)));
    node.append(bar(
      part.state === 'review' ? button('Accept', 'button-filled', async () => {
        if (text.value !== text.defaultValue) throw new Error('Save your edit of this part before accepting it.');
        render(await ctx.api('brand-part', {key: work.key, part: part.id, action: 'accept'}));
      }) : null,
      button('Save my edit', '', async () => {
        render(await ctx.api('brand-part', {key: work.key, part: part.id, action: 'edit', content: text.value}), part.id);
        ctx.inform(`Kept your edit of ${part.file}.`);
      })), back);
    return node;
  }

  // --- Save and push -------------------------------------------------------------------
  function saveCard(work) {
    const node = card('Save');
    node.classList.add('brand-save');
    node.append(el('p', work.kind === 'brand'
      ? 'Save runs pack check, seals the pack, puts the pack and its sources in storage and commits them together.'
      : 'Save checks the library, puts it and its sources in storage and commits them together.', 'quiet'));
    if (work.checked && !work.checked.ok) {
      const said = el('div', '', 'paper callout');
      said.append(el('p', 'pack check says:', 'row-title'));
      const list = el('ul'); for (const line of work.checked.problems) list.append(el('li', line)); said.append(list);
      node.append(said);
    }
    if (work.ready) node.append(el('p', work.ready, 'field-hint'));
    node.append(bar(work.ready ? null : button('Save', 'button-filled', async () => {
      if ([...body().querySelectorAll('.brand-part textarea:not([maxlength])')].some(node => node.value !== node.defaultValue)) throw new Error('Save your edits to each part before saving the brand pack.');
      let saved;
      try { saved = await ctx.api('brand-save', {key: work.key}); }
      catch (error) {
        if (error.answer?.problems) { try { render(await ctx.api('brand-work', {key: work.key})); } catch (ignored) {} }
        throw error;
      }
      ctx.inform(saved.committed ? `Saved: ${saved.message}.` : `Saved ${saved.name}; nothing had changed, so there was nothing to commit.`);
      pending = saved.push || null;
      await showList();
      if (pending && pending.commits) {
        body().querySelector('.brand-push')?.remove();
        const offer = card('Push to the brands repository?', pushOffer(pending));
        offer.classList.add('brand-push');
        const intro = body().querySelector('.intro');
        if (intro) intro.after(offer); else body().prepend(offer);
      }
    }), button('Discard', 'button-quiet', node => discard(work, node))));
    return node;
  }
  function pushWords(push) {
    return `Push ${push.commits} saved commit${push.commits === 1 ? '' : 's'} to ${push.address} (${push.branch}) for ${push.items.join(', ')}. Nothing is pushed until you say yes.`;
  }
  function pushOffer(push) {
    if (push.blocked) return el('p', push.blocked, 'paper callout');
    const disclosure = el('div', '', 'stack');
    disclosure.append(el('p', pushWords(push)), bar(button(`Push ${push.commits} saved commit${push.commits === 1 ? '' : 's'}`, 'button-filled', async () => {
      const done = await ctx.api('brand-push', {confirm: true, expected: push.expected});
      ctx.inform(`Pushed to ${done.address} (${done.branch}).`);
      pending = null;
      await showList();
    }), button('Not now', 'button-quiet', async () => { pending = null; await showList(); ctx.inform('The save is committed on this computer. Push it from Brands when you are ready.'); })));
    return disclosure;
  }

  // --- wiring --------------------------------------------------------------------------
  let wired = false, sheetBusy = false;
  function hasUnsaved() {
    return key !== null && [...body().querySelectorAll('.brand-part textarea[id]:not([maxlength])')].some(node => node.value !== node.defaultValue);
  }
  function wire() {
    if (wired) return; wired = true;
    $('#brands-back').addEventListener('click', async () => {
      try {
        if (hasUnsaved()) {
          const anchor = body().firstElementChild;
          if (anchor && !await ask(anchor, 'Leave this working copy without saving your part edits?', 'Leave without saving', {keepControl: true, returnFocus: $('#brands-back')})) return;
        }
        await showList();
      } catch (error) { ctx.problem(error); }
    });
    $('#brands-new').addEventListener('click', () => openSheet('brand', $('#brands-new')));
    $('#brands-new-library').addEventListener('click', () => openSheet('library', $('#brands-new-library')));
    const sheet = $('#brands-sheet'), name = $('#brands-new-name'), id = $('#brands-new-id');
    let typed = false;
    name.addEventListener('input', () => { if (!typed) id.value = slug(name.value); });
    id.addEventListener('input', () => { typed = Boolean(id.value); });
    sheet.addEventListener('cancel', event => { if (sheetBusy) event.preventDefault(); });
    for (const close of ['#brands-sheet-close', '#brands-sheet-cancel']) $(close).addEventListener('click', () => { if (!sheetBusy) sheet.close(); });
    sheet.addEventListener('close', () => { typed = false; const back = sheet.returnTo; sheet.returnTo = null; if (!key && back && !back.hidden) back.focus(); });
    $('#brands-sheet-form').addEventListener('submit', async event => {
      event.preventDefault();
      const submit = $('#brands-sheet-start'), problemNode = $('#brands-sheet-problem');
      if (sheetBusy || ctx.isBusy(submit)) return;
      if (problemNode) { problemNode.hidden = true; problemNode.textContent = ''; }
      sheetBusy = true;
      const done = ctx.busy(submit, 'Starting…');
      try {
        const kind = sheetKind === 'library' ? 'library' : 'brand';
        const libraryKind = kind === 'library' ? $('#brands-sheet-form').elements.kind.value : null;
        const work = await ctx.api('brand-start', {kind, id: id.value.trim(), name: name.value.trim(), libraryKind});
        key = work.key;
        sheet.close();
        await openWork(work.key, work);
      } catch (error) {
        if (problemNode) {
          problemNode.textContent = error.message;
          problemNode.hidden = false;
          problemNode.tabIndex = -1;
          problemNode.focus({preventScroll: true});
        } else ctx.problem(error);
      }
      finally { sheetBusy = false; done(); }
    });
  }

  window.StudioBrands = {
    open(context) {
      ctx = context; wire();
      const again = key ? openWork(key) : showList();
      again.catch(error => { ctx.problem(error); if (key) { key = null; showList().catch(() => {}); } });
    },
    hasUnsaved,
    leave() { clearTimeout(timer); clearTimeout(rebrandTimer); stopWaiting(); forget(); lastBasis = null; },
  };
})();
