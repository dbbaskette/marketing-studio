// The desk base Presentation Studio's and Training Studio's pages both load, served by the
// shared page server beside the deck panels, after the shell kit and before each page's
// app.js: the small parts both pages draw and speak with, once, in place of a copy in each.
// Each part is plain: it is handed everything it works on and keeps no page state. A page
// takes them by name from window.StudioDesk. Plain DOM, no build step, and no markup: every
// value is set as text.
//
// Its second half, after window.StudioDesk, is the page code both desks had line for line:
// talking to the server, slide pictures, set-up and agents, versions and upkeep, and asking
// again. Classic scripts share one global scope, so those functions are written against the
// names each page's app.js declares (view, PLACES, TOKEN_HEADER, NOTICES, ICONS, draw, toast,
// show and the like), and are only called once app.js has loaded. Where the two pages differ,
// app.js says how: PRODUCT, TOO_LARGE_SAYS, noticeOf, pictureAsked, pictureLoaded, setupHere,
// setupWith and setupSaved.
'use strict';

(function () {
  'use strict';

  const byId = (id) => document.getElementById(id);

  const main = () => byId('main');

  function make(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function add(parent, ...children) {
    for (const child of children) {
      if (child) parent.append(child);
    }
    return parent;
  }

  function count(number, one, many) {
    return number + ' ' + (number === 1 ? one : many);
  }

  function list(value) {
    return Array.isArray(value) ? value : [];
  }

  // Several things named in a row: "one, two and three".
  function series(items) {
    return items.length < 2 ? items.join('')
      : items.slice(0, -1).join(', ') + ' and ' + items[items.length - 1];
  }

  function ago(then) {
    const minutes = Math.round((Date.now() - then) / 60000);
    if (minutes < 1) return 'just now';
    if (minutes < 60) return count(minutes, 'minute', 'minutes') + ' ago';
    const hours = Math.round(minutes / 60);
    if (hours < 24) return count(hours, 'hour', 'hours') + ' ago';
    const days = Math.round(hours / 24);
    if (days < 30) return count(days, 'day', 'days') + ' ago';
    return new Date(then).toLocaleDateString(undefined,
      { year: 'numeric', month: 'short', day: 'numeric' });
  }

  function when(stamp) {
    const then = Date.parse(stamp);
    if (Number.isNaN(then)) return make('span', 'quiet', 'not recorded');
    const node = make('time', '', ago(then));
    node.dateTime = new Date(then).toISOString();
    node.title = new Date(then).toLocaleString();
    return node;
  }

  // A limit, in the round numbers a limit is set in: 8,000,000 bytes is 8 MB.
  function megabytes(bytes) {
    return String(Math.round(bytes / 100000) / 10) + ' MB';
  }

  function pathInto(node, path) {
    String(path).split('/').forEach((part, index) => {
      if (index) add(node, '/', document.createElement('wbr'));
      add(node, part);
    });
    return node;
  }

  function button(label, className, action, key) {
    const node = make('button', className, label);
    node.type = 'button';
    if (key) node.dataset.key = key;
    node.addEventListener('click', action);
    return node;
  }

  // A capsule of glass. The highlight on it follows the pointer.
  function capsule(label, kind, action, key) {
    return button(label, 'button shine' + (kind ? ' button-' + kind : ''), action, key);
  }

  // The filled button of a form. Pressing it, or Enter in one of the form's boxes, sends it.
  function submitButton(label, key) {
    const node = make('button', 'button shine button-filled', label);
    node.type = 'submit';
    node.dataset.key = key;
    return node;
  }

  // A form in the page's narrow column. The browser checks nothing in it: `sent` does, and
  // says what is wrong beside each box.
  function pageForm(sent) {
    const node = make('form', 'narrow');
    node.noValidate = true;
    node.addEventListener('submit', (event) => {
      event.preventDefault();
      sent();
    });
    return node;
  }

  function card(title, className) {
    const node = make('section', 'card shine' + (className ? ' ' + className : ''));
    return add(node, make('h2', 'card-title', title));
  }

  function bullets(items, className) {
    const node = make('ul', className || 'plain');
    for (const item of items) node.append(make('li', '', item));
    return node;
  }

  function callout(kind, ...children) {
    const node = make('div', 'paper callout');
    if (kind) node.dataset.kind = kind;
    return add(node, ...children);
  }

  // A control with two answers, or three. Its glass thumb slides to the one that is chosen.
  function segmented(label, options, at, choose, key) {
    const node = make('div', 'segmented');
    node.setAttribute('role', 'group');
    node.setAttribute('aria-label', label);
    node.dataset.at = String(at);
    node.dataset.count = String(options.length);
    const thumb = make('span', 'seg-thumb');
    thumb.setAttribute('aria-hidden', 'true');
    node.append(thumb);
    options.forEach((text, index) => {
      const option = button(text, 'seg-option', () => {
        if (index !== Number(node.dataset.at)) choose(index, node);
      }, key + ' ' + index);
      option.setAttribute('aria-pressed', String(index === at));
      node.append(option);
    });
    return node;
  }

  function slide(node, at) {
    node.dataset.at = String(at);
    node.querySelectorAll('.seg-option').forEach((option, index) => {
      option.setAttribute('aria-pressed', String(index === at));
    });
  }

  // A line beside a control that says why it was refused. It is read out when it appears.
  function alertLine(id) {
    const node = make('p', 'problem');
    node.id = id;
    node.setAttribute('role', 'alert');
    node.hidden = true;
    return node;
  }

  // A phone: the page's own width query for the narrow layout matches.
  function narrow() {
    return Boolean(window.matchMedia && window.matchMedia('(max-width: 52rem)').matches);
  }

  function money(dollars) {
    return '$' + Number(dollars).toFixed(2);
  }

  function lasted(seconds) {
    const whole = Math.round(Number(seconds));
    if (whole < 60) return count(whole, 'second', 'seconds');
    const minutes = Math.round(whole / 60);
    if (minutes < 60) return count(minutes, 'minute', 'minutes');
    return count(Math.floor(minutes / 60), 'hour', 'hours') + ' '
      + count(minutes % 60, 'minute', 'minutes');
  }

  function lower(text) {
    return String(text).charAt(0).toLowerCase() + String(text).slice(1);
  }

  function capital(text) {
    return String(text).charAt(0).toUpperCase() + String(text).slice(1);
  }

  // A word the runner uses for a kind or a state, as a person would write it.
  function spoken(word) {
    return capital(String(word).replace(/[-_]+/g, ' '));
  }

  function given(value) {
    return value !== null && value !== undefined;
  }

  function cell(label, ...children) {
    const node = make('td');
    node.dataset.label = label;
    return add(node, ...children);
  }

  async function saidBy(response) {
    try {
      return await response.json();
    } catch (failure) {
      return null;
    }
  }

  function notify(text) {
    byId('notice').textContent = text;
    byId('notice').hidden = !text;
  }

  function copyBySelection(text) {
    const holder = make('textarea', 'offscreen');
    holder.value = text;
    holder.readOnly = true;
    holder.setAttribute('aria-hidden', 'true');
    document.body.append(holder);
    holder.select();
    let copied = false;
    try {
      copied = document.execCommand('copy');
    } catch (failure) {
      copied = false;
    }
    holder.remove();
    return copied;
  }

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (failure) {
      return copyBySelection(text);
    }
  }

  // A toolbar's actions: the one filled action first, then the rest, each quiet. A screen
  // passes at most one filled action. On a phone they wrap under the title.
  function ordered(actions) {
    actions = list(actions).filter(Boolean);
    const filled = (node) => Boolean(node.classList && node.classList.contains('button-filled'));
    const lead = actions.filter(filled);
    const rest = actions.filter((node) => !filled(node));
    for (const node of rest) {
      const control = node.tagName === 'DETAILS' ? node.querySelector('summary') : node;
      if (control && control.classList && control.classList.contains('button')
          && !control.classList.contains('button-danger')) control.classList.add('button-quiet');
    }
    return [...lead, ...rest];
  }

  // A screen's header: the one sentence that says what the screen is for, and the view's own
  // actions in a bar beside it.
  function pageHead(lede, beside) {
    const actions = list(beside).filter(Boolean);
    return add(make('div', 'page-head'), typeof lede === 'string' ? make('p', 'lede', lede) : lede,
      actions.length ? add(make('div', 'bar'), ...actions) : null);
  }

  function focusKey(key) {
    for (const node of document.querySelectorAll('[data-key]')) {
      if (node.dataset.key === key && !node.disabled) {
        node.focus({ preventScroll: true });
        return true;
      }
    }
    return false;
  }

  // Puts each held question back among `nodes`, in place. One whose part has gone goes too;
  // Drafting.confirmInPlace then answers it with its way out, so nothing is discarded.
  function placeAsking(nodes, pending) {
    for (const [node, after] of pending) {
      if (after === null) { nodes.unshift(node); continue; }
      const at = nodes.indexOf(after);
      if (at < 0) node.remove();
      else nodes.splice(at + 1, 0, node);
    }
  }

  // --- a screen drawn in parts ---------------------------------------------------------
  // Each part of a screen that is drawn in parts, and what it was drawn from. A screen drawn
  // again keeps every part whose source has not changed exactly as it is: its focus, its
  // caret, what is typed in it, its Undo and a word still being composed.
  const PARTS = new WeakMap();

  // A question asked in place (Drafting.confirmInPlace) that sits between a holder's parts, at
  // the top of <main> or in the item askedBeside puts under a list row, stays through a redraw
  // where it was put: first, or just after its part. That part is held as it was, with the
  // control that asked waiting behind the question, until the question is answered; then
  // askedBeside draws the screen again. Each is [node, the part before it, or null when first].
  function questionsIn(holder) {
    const found = [];
    let before = null;
    for (const node of Array.from(holder.children)) {
      if (PARTS.has(node)) { before = node; continue; }
      const box = node.dataset && node.dataset.key === 'confirm-in-place' ? node
        : node.querySelector && node.querySelector('[data-key="confirm-in-place"]');
      if (box) found.push([node, before]);
    }
    return found;
  }

  function partName(node) {
    return String(PARTS.get(node) || '').split('\n')[0];
  }

  // Put parts in a holder in order. A part is [name, what it is drawn from, how it is built],
  // and a node already there that was built from the same is kept where it is, untouched.
  // A fourth item fills a part, whether it was kept or built: a list inside it is fitted
  // the same way, one item at a time. `made`, when given, is shown each part built afresh
  // before it is put on the screen.
  function fit(holder, parts, fresh, made) {
    const kept = new Map();
    const pending = fresh ? [] : questionsIn(holder);
    const asked = new Map(pending.filter(([, after]) => after)
      .map(([, after]) => [partName(after), after]));
    for (const node of fresh ? [] : Array.from(holder.children)) {
      if (PARTS.has(node)) kept.set(PARTS.get(node), node);
    }
    const nodes = [];
    for (const [name, from, build, fill] of parts.filter(Boolean)) {
      const mark = name + '\n' + JSON.stringify(from);
      let node = kept.get(mark) || asked.get(name);
      if (!node) {
        node = build();
        if (!node) continue;
        PARTS.set(node, mark);
        if (made) made(node);
      }
      kept.delete(mark);
      if (fill) fill(node);
      nodes.push(node);
    }
    placeAsking(nodes, pending);
    // Remove replaced parts before ordering the survivors. Moving a retained editor in
    // front of an obsolete sibling detaches it, which drops focus on the first key typed.
    const wanted = new Set(nodes);
    for (const node of Array.from(holder.children)) {
      if (!wanted.has(node)) node.remove();
    }
    let at = holder.firstChild;
    for (const node of nodes) {
      if (node === at) at = at.nextSibling;
      else holder.insertBefore(node, at);
    }
    while (at) {
      const next = at.nextSibling;
      at.remove();
      at = next;
    }
  }

  // What each disclosure in `holder` showed, by its data-key: with `shut`, open or closed, for
  // each one that has a key; otherwise only which were open.
  function disclosed(holder, shut) {
    const all = Array.from(holder.querySelectorAll('details'));
    if (shut) {
      return new Map(all.filter((node) => node.dataset.key)
        .map((node) => [node.dataset.key, Boolean(node.open)]));
    }
    return new Map(all.filter((node) => node.open).map((node) => [node.dataset.key, true]));
  }

  // Each disclosure in `root`, itself among them, put back as `was` says it was.
  function disclose(root, was) {
    if (!was.size) return;
    const all = [...(root.tagName === 'DETAILS' ? [root] : []),
      ...Array.from(root.querySelectorAll ? root.querySelectorAll('details') : [])];
    for (const node of all) {
      if (was.has(node.dataset.key)) node.open = was.get(node.dataset.key);
    }
  }

  // Put a screen drawn in parts in place, in <main>. A screen drawn again keeps the reader's
  // place: what had the focus has it again, with its caret, and what was open stays open. The
  // toolbar is drawn again only when `spec.mark` changes. `how` is the page's own:
  // `toolbar(spec)` draws its toolbar, `state` keeps the toolbar's mark (`barred`) and says
  // whether a sheet is open (`sheet`), `shut` keeps a disclosure the person closed closed, and
  // `away()` names where the focus goes when what had it is gone.
  function placeParts(spec, parts, fresh, how) {
    const holder = main();
    const state = how.state;
    const active = document.activeElement;
    const focused = !fresh && active && active.dataset && !state.sheet ? active.dataset.key : '';
    const anchor = !fresh && !state.sheet && focused && holder.contains?.(active)
      ? active.getBoundingClientRect?.().top : null;
    const caret = focused && typeof active.selectionStart === 'number'
      ? [active.selectionStart, active.selectionEnd, active.selectionDirection] : null;
    const was = fresh ? new Map() : disclosed(holder, how.shut);
    const bar = JSON.stringify(spec.mark);
    if (fresh || bar !== state.barred) how.toolbar(spec);
    state.barred = bar;
    // A part built afresh is opened as it was while it is still off the screen, so its
    // height does not animate open again on every poll and move the reader's place.
    fit(holder, parts, fresh, (node) => disclose(node, was));
    disclose(holder, was);
    if (fresh) {
      window.scrollTo(0, 0);
      // Under an open sheet the focus stays in it: the sheet is aria-modal.
      if (!state.sheet) byId('title').focus({ preventScroll: true });
    } else if (focused && !document.body.contains(active) && !focusKey(focused)) {
      byId(how.away ? how.away() : 'title').focus({ preventScroll: true });
    }
    if (caret && document.activeElement && document.activeElement.dataset
        && document.activeElement.dataset.key === focused && document.activeElement !== active
        && document.activeElement.setSelectionRange) {
      document.activeElement.setSelectionRange(...caret);
    }
    // Preserve an on-screen editor's visual anchor across sibling updates. Let the
    // browser handle ordinary document scrolling and never move a background sheet.
    const current = document.activeElement;
    if (anchor >= 0 && anchor < window.innerHeight && Number.isFinite(anchor)
        && current?.dataset?.key === focused && current.getBoundingClientRect) {
      const delta = current.getBoundingClientRect().top - anchor;
      if (Math.abs(delta) >= 1) window.scrollBy?.({top: delta, behavior: 'instant'});
    }
  }

  function sheetTitle(text) {
    const node = make('h2', 'sheet-title', text);
    node.id = 'sheet-title';
    return node;
  }

  function problemLine() {
    const node = make('p', 'problem');
    node.id = 'sheet-problem';
    node.setAttribute('role', 'alert');
    node.hidden = true;
    return node;
  }

  // A question asked in place (Drafting.confirmInPlace): beside the control that asked; under
  // its row where it sits in a list row, which lays its parts out in a line; or at the top of
  // the page where the control is in the toolbar or there is none. `ask(place)` asks it.
  function askedFrom(control) {
    return control && control.closest && control.closest('main') ? null : main();
  }

  function alerts() {
    return typeof Notification === 'undefined' ? 'none' : Notification.permission;
  }

  function about(pairs) {
    const node = make('dl', 'about');
    for (const [name, value] of pairs) {
      if (given(value) && value !== '') add(node, make('dt', '', name), make('dd', '', value));
    }
    return node;
  }

  // What is asked of the check: exactly where the work would be kept, and nothing else.
  // A folder or a branch that nobody has chosen is not asked about: the check says what it found.
  function placeAsked(form) {
    const text = (value) => String(value).trim() || null;
    const chosen = (name) => (form.touched[name] || form.existing ? text(form[name]) : null);
    return { repository: form.where ? null : text(form.repository),
      path: form.where ? text(form.path) : null,
      folder: chosen('folder'), branch: chosen('branch') };
  }

  // A different place was named. What was found in the last one says nothing about this one.
  function forgetFound(form) {
    for (const name of ['folder', 'branch', 'name']) {
      if (!form.existing && form.touched[name]) continue;
      form[name] = '';
      form.touched[name] = false;
    }
    form.existing = false;
    form.check = null;
  }

  // A numbered step of a sheet that makes something: "2. What it is about", then its parts.
  function createStep(number, title, ...nodes) {
    return add(make('section', 'create-step'), make('h3', 'sheet-part', number + '. ' + title),
      ...nodes);
  }

  // A file as the runner takes it, in base64. The browser reads it, and puts a few words about
  // its kind in front, up to a comma, which are left off.
  function base64Of(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const read = String(reader.result);
        const at = read.indexOf(',');
        resolve(at < 0 ? '' : read.slice(at + 1));
      };
      reader.onerror = () => reject(new Error('This browser could not read it.'));
      reader.readAsDataURL(file);
    });
  }

  function slideName(slide) {
    return 'Slide ' + slide.number + (slide.title ? ': ' + slide.title : '');
  }

  // Slides by their numbers: "slide 3", "slides 3 to 5", or "slides 3, 5 and 8".
  function slidesNamed(numbers) {
    const held = list(numbers);
    if (held.length < 2) return held.length ? 'slide ' + held[0] : 'no slide';
    const row = held.length > 2 && held.every((number, index) => !index
      || number === held[index - 1] + 1);
    return 'slides ' + (row ? held[0] + ' to ' + held[held.length - 1]
      : series(held.map(String)));
  }

  // A note as the hint repeats it: the first line and a half, at most.
  function shortNote(text) {
    const flat = String(text || '').replace(/\s+/g, ' ').trim();
    return flat.length > 160 ? flat.slice(0, 159).trimEnd() + '…' : flat;
  }

  // What a stop kept: a sentence and, where it names things one a line, those as a list.
  function keptPart(text) {
    const lines = String(text || '').split('\n').map((line) => line.trim()).filter(Boolean);
    const items = lines.filter((line) => line.startsWith('- ')).map((line) => line.slice(2));
    const said = lines.filter((line) => !line.startsWith('- ')).join(' ');
    return add(make('div', 'kept'), add(make('p', ''), make('strong', '', 'What was kept: '), said),
      items.length ? bullets(items, 'plain kept-list') : null);
  }

  function nameOf(driver) {
    return String((driver && driver.name) || '').trim() || 'A teammate';
  }

  // What this computer knows of work a teammate runs: when it was last shared and where it
  // stood then. It never says what is happening now, because that is not known here.
  function lastLine(last, className) {
    if (!last) return null;
    const node = make('p', className);
    if (!Number.isNaN(Date.parse(last.at))) add(node, 'Last shared ', when(last.at), '. ');
    return add(node, (last.says ? String(last.says).trim() + ' ' : '')
      + 'It may have moved on since: this computer knows only what was shared.');
  }

  // A run that waits for its turn, and how many are ahead of it.
  function queued(run) {
    return Boolean(run && run.queue && given(run.queue.ahead));
  }

  function spentSays(spent) {
    if (given(spent.reported_dollars)) return money(spent.reported_dollars) + ' reported · partial';
    if (spent.dollars === 0) return '$0.00 reported';
    if (given(spent.dollars) && Number(spent.dollars) > 0) {
      return Number(spent.dollars) < 0.005 ? 'less than $0.01' : money(spent.dollars);
    }
    return given(spent.tokens) ? Number(spent.tokens).toLocaleString() + ' tokens'
      : 'Not reported yet';
  }

  function wantedCompanions(found) {
    return list(found && found.companions).filter((one) => ['missing', 'older']
      .includes(one.state));
  }

  function updating(found) {
    return Boolean(found && found.update && found.update.state === 'running');
  }

  function upgradeOf(found) {
    return (found && found.upgrade) || {};
  }

  // The brand skill's install: what it would install, from where, and how the last one went.
  function brandOf(found) {
    return (found && found.brand) || {};
  }

  function wantedRows(found) {
    return list(found && found.rows).filter((row) => ['update', 'missing'].includes(row.state));
  }

  function releasesLine(found) {
    const releases = (found && found.releases) || {};
    if (releases.on === false) {
      return make('p', 'quiet', 'Looking online for updates is turned off, in Settings.');
    }
    if (releases.problem) return make('p', 'fix', releases.problem);
    if (!releases.at || Number.isNaN(Date.parse(releases.at))) {
      return make('p', 'quiet', 'Updates have not been looked for yet.');
    }
    return add(make('p', 'quiet'), 'Updates were last looked for ', when(releases.at),
      list(releases.newer).length ? '.' : '. Nothing newer was found.');
  }

  function linkToken() {
    const found = /(?:^#|&)token=([A-Za-z0-9_-]+)/.exec(window.location.hash);
    return found ? found[1] : '';
  }

  function forgetLibraryLink() {
    try {
      const params = new URLSearchParams(String(window.location.hash || '').replace(/^#/, ''));
      if (!params.has('library')) return;
      params.delete('library');
      const kept = params.toString();
      window.history.replaceState(window.history.state, '', (window.location.pathname || '')
        + (window.location.search || '') + (kept ? '#' + kept : ''));
    } catch (failure) {
      // A browser that cannot change its address keeps it: the sheet opens once per load.
    }
  }

  function libraryFromLink(hash) {
    const given = new URLSearchParams(String(hash || '').replace(/^#/, '')).get('library') || '';
    const found = /^([a-z0-9][a-z0-9-]{0,63})@([1-9][0-9]{0,3})$/.exec(given);
    if (!found || Number(found[2]) > 1000) return null;
    return { id: found[1], revision: Number(found[2]) };
  }

  window.StudioDesk = Object.freeze({ byId, main, make, add, count, list, series, ago, when,
    megabytes, pathInto, button, capsule, submitButton, pageForm, card, bullets, callout,
    segmented, slide, alertLine, narrow, money, lasted, lower, capital, spoken, given, cell,
    saidBy, notify, copyBySelection, copy, ordered, pageHead, focusKey, placeAsking, fit,
    placeParts, sheetTitle,
    problemLine, askedFrom, alerts, about, placeAsked, forgetFound, createStep, base64Of,
    slideName, slidesNamed, shortNote, keptPart, nameOf, lastLine, queued, spentSays,
    wantedCompanions, updating, upgradeOf, brandOf, wantedRows, releasesLine, linkToken,
    forgetLibraryLink, libraryFromLink });
})();

// --- the page half: what both desks' pages do the same way ----------------------------------
// Written against the names each page's app.js declares, as the head of this file says.

// --- small builders

function icon(name) {
  const node = document.createElementNS(DRAWING, 'svg');
  node.setAttribute('class', 'icon');
  node.setAttribute('viewBox', '0 0 24 24');
  node.setAttribute('aria-hidden', 'true');
  node.setAttribute('focusable', 'false');
  for (const line of ICONS[name]) {
    const path = document.createElementNS(DRAWING, 'path');
    path.setAttribute('d', line);
    node.append(path);
  }
  return node;
}

// A bead that says a state by its shape. The words beside it say the same thing.
function bead(kind) {
  const node = make('span', 'bead');
  node.dataset.state = kind;
  node.setAttribute('aria-hidden', 'true');
  if (BEAD_ICONS[kind]) node.append(icon(BEAD_ICONS[kind]));
  return node;
}

function state(kind, text) {
  return add(make('span', 'state'), bead(kind), make('span', '', text));
}

// Refuse what is in a field, beside it, before anything is sent. Returns the field.
function refuse(id, text) {
  const input = byId(id);
  say(byId(id + '-problem'), text);
  if (text) input.setAttribute('aria-invalid', 'true');
  else input.removeAttribute('aria-invalid');
  return input;
}

// One choice among two or three, with its name above it and what it means below.
function choice(label, options, at, choose, key, hint) {
  const control = segmented(label, options, at, (index, node) => {
    slide(node, index);
    choose(index);
  }, key);
  return add(make('div', 'field'), make('p', 'field-label', label), control,
    hint ? make('p', 'quiet field-hint', hint) : null);
}

// A choice with what each of its answers means spelled out under it. The one that is chosen
// is marked there too.
function explained(label, options, says, at, choose, key) {
  const meanings = make('ul', 'reasons meanings');
  const mark = (chosen) => Array.from(meanings.children).forEach((item, index) => {
    if (index === chosen) item.dataset.chosen = 'true';
    else delete item.dataset.chosen;
  });
  for (const text of says) meanings.append(make('li', '', text));
  mark(at);
  return [choice(label, options, at, (index) => {
    choose(index);
    mark(index);
  }, key), meanings];
}

// One thing chosen from several, in the browser's own list. Where there is only one, there
// is nothing to choose, and it is said in a line.
function oneOf(id, label, options, held, name, changed) {
  if (options.length > 1) return field(id, label, held, name, { options, changed });
  return add(make('div', 'field'), make('p', 'field-label', label),
    make('p', '', options.length ? options[0][1] : 'None'));
}

// Where the shared settings are changed: Marketing Studio's own page, with the key kept in
// the fragment.
function settingsAddress() {
  return '/onboarding/#token=' + view.token;
}

// --- talking to the server

class PageError extends Error {
  constructor(kind, message, status) {
    super(message);
    this.kind = kind;
    this.status = status || 0;
  }
}

// One request to the server. With no answer at all, the page has lost touch with it.
async function reach(endpoint, options) {
  try {
    return await fetch('/api/' + endpoint, options);
  } catch (failure) {
    throw new PageError('stopped', noticeOf('stopped'));
  }
}

// The refusal an answer that says no makes. What an answer says is read by saidBy. Too
// large: the private network link says what to do; where a studio says more of its own
// limit (TOO_LARGE_SAYS), that is said too.
function refusal(response, body) {
  let said = body && body.error ? String(body.error)
    : PRODUCT + ' gave no answer this page can read.';
  if (TOO_LARGE_SAYS && response.status === 413 && !/Send something smaller/.test(said)) {
    said += (/[.!?]$/.test(said) ? ' ' : '. ') + TOO_LARGE_SAYS;
  }
  return new PageError(response.status === 403 ? 'refused' : 'failed', said, response.status);
}

async function call(endpoint, options) {
  const response = await reach(endpoint, options);
  const body = await saidBy(response);
  if (response.ok && body) return body;
  throw refusal(response, body);
}

function ask(endpoint, params) {
  const query = params ? '?' + new URLSearchParams(params).toString() : '';
  return call(endpoint + query, { headers: { [TOKEN_HEADER]: view.token }, cache: 'no-store' });
}

// Bytes the server sends, read with the key in the header, which an address written into
// the page could not send.
async function bytes(response, kind) {
  if (!response.ok) throw refusal(response, await saidBy(response));
  let held = null;
  try {
    held = await response.blob();
  } catch (failure) {
    held = null;
  }
  if (!held) throw new PageError('failed', 'It did not arrive whole.');
  if (kind && !kind.test(held.type)) {
    throw new PageError('failed', 'What came back is not a picture.');
  }
  return held;
}

// One slide's picture, as its bytes.
async function picture(params) {
  return bytes(await reach('slide?' + new URLSearchParams(params).toString(),
    { headers: { [TOKEN_HEADER]: view.token }, cache: 'no-store' }), /^image\/png\b/);
}

function send(endpoint, body, options = {}) {
  return call(endpoint, {
    method: 'POST',
    headers: { [TOKEN_HEADER]: view.token, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    cache: 'no-store',
    ...options,
  });
}

function calm() {
  return Boolean(window.matchMedia
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

// --- copying

function copyButton(label, done, text, key) {
  return capsule(label, '', async () => {
    toast(await copy(text) ? done : 'Not copied. Select the text instead.');
  }, key);
}

// --- pictures of slides

// What says when a picture's place comes into view.
function watcher() {
  if (!view.watcher) {
    view.watcher = new IntersectionObserver((seen) => {
      for (const found of seen) {
        if (!found.isIntersecting) continue;
        view.watcher.unobserve(found.target);
        wantPicture(PLACES.get(found.target), false);
      }
    }, { rootMargin: '200px' });
  }
  return view.watcher;
}

// Put a picture in line to be fetched. `first` puts it at the head of the line.
function wantPicture(place, first) {
  let held = view.pictures.get(place.key);
  if (!held) {
    held = { state: 'wanted', where: place.where, url: '', says: '' };
    view.pictures.set(place.key, held);
  }
  if (held.state !== 'wanted') return;
  const at = view.wanted.indexOf(place.key);
  if (at >= 0 && !first) return;
  if (at >= 0) view.wanted.splice(at, 1);
  if (first) view.wanted.unshift(place.key);
  else view.wanted.push(place.key);
  fetchSoon();
}

// The line is begun once the screen being drawn has asked for all it shows, so the one being
// looked at goes first even where the others were asked for before it.
function fetchSoon() {
  if (view.picturesSoon) return;
  view.picturesSoon = true;
  Promise.resolve().then(() => {
    view.picturesSoon = false;
    fetchPictures();
  });
}

// Up to PICTURES_AT_ONCE are fetched at once, the head of the line first, so the one being
// looked at comes first and a deck's strip of slides does not wait on each in turn.
function fetchPictures() {
  while (view.picturing < PICTURES_AT_ONCE && view.wanted.length) {
    const key = view.wanted.shift();
    const held = view.pictures.get(key);
    if (!held || held.state !== 'wanted') continue;
    held.state = 'fetching';
    view.picturing += 1;
    fetchPicture(key, held).finally(() => {
      // Counted down whether or not its screen was left meanwhile: a fetch still under way
      // for a screen left behind holds its place, so never more than PICTURES_AT_ONCE run.
      view.picturing -= 1;
      fetchPictures();
    });
  }
}

async function fetchPicture(key, held) {
  let found = null;
  try {
    found = await picture(pictureAsked(held.where));
  } catch (failure) {
    held.says = failure.message;
  }
  // The screen was left meanwhile, or this picture is no longer on it: it is not kept.
  if (view.pictures.get(key) !== held) return;
  held.state = found ? 'here' : 'failed';
  if (found) held.url = URL.createObjectURL(found);
  for (const node of document.querySelectorAll('.frame')) {
    if (PLACES.get(node).key === key) fillFrame(node);
  }
}

// What a picture's place shows: the picture once it is here, and words until then. A picture
// that cannot be had says so in its place, and never leaves a gap.
function fillFrame(node) {
  const place = PLACES.get(node);
  const held = view.pictures.get(place.key);
  const says = (className, text) => add(make('span', 'frame-says ' + className),
    make('span', 'offscreen', place.alt + '. '), text);
  if (held && held.state === 'here') {
    const image = make('img', 'picture');
    image.alt = place.alt;
    image.addEventListener('load', () => pictureLoaded(place));
    image.src = held.url;
    image.addEventListener('error', () => {
      node.replaceChildren(says('problem', 'What was fetched cannot be shown as a picture.'));
    });
    node.replaceChildren(image);
  } else if (held && held.state === 'failed') {
    const again = place.again ? button('Try this picture again', 'link', () => {
      view.pictures.delete(place.key);
      wantPicture(place, true);
      fillFrame(node);
      node.focus({ preventScroll: true });
    }, 'picture-again') : null;
    node.replaceChildren();
    add(node, says('problem', 'Its picture could not be fetched. ' + held.says
      + (again ? ' The deck itself is as it was.' : '')), again);
  } else {
    node.replaceChildren(says('quiet', 'Its picture is on its way.'));
  }
}

// The place a picture goes. `where` is what it is of, `alt` says so in words, and `mark`
// changes when a newer picture of the same thing is made. `about.first` is for the one being
// looked at, and `about.again` offers another try where one could not be fetched.
function pictureAt(where, alt, mark, about) {
  const spec = about || {};
  const node = make('span', 'frame');
  const place = { key: JSON.stringify([where, mark || '']), where, alt,
    again: Boolean(spec.again) };
  PLACES.set(node, place);
  if (place.again) node.tabIndex = -1;
  fillFrame(node);
  // A browser that cannot say when a place comes into view is asked for each in turn.
  if (spec.first || typeof IntersectionObserver === 'undefined') wantPicture(place, spec.first);
  else if (!view.pictures.has(place.key)) watcher().observe(node);
  return node;
}

// A picture that nothing on the screen shows any more, such as one of an earlier round, is
// let go.
function tidyPictures() {
  const shown = new Set(Array.from(document.querySelectorAll('.frame'))
    .map((node) => PLACES.get(node).key));
  for (const [key, held] of Array.from(view.pictures)) {
    if (shown.has(key)) continue;
    if (held.url) URL.revokeObjectURL(held.url);
    view.pictures.delete(key);
  }
  view.wanted = view.wanted.filter((key) => shown.has(key));
}

// Leaving a screen lets go of every picture it held, and stops waiting for the rest.
function letGo() {
  for (const held of view.pictures.values()) {
    if (held.url) URL.revokeObjectURL(held.url);
  }
  view.pictures = new Map();
  view.wanted = [];
  if (view.watcher) view.watcher.disconnect();
}

// --- the window: sidebar, toolbar, sheet

// Change screens with the browser's own transition where it has one, and a fade where not.
function swap(update) {
  if (document.startViewTransition && !calm()) {
    const moving = document.startViewTransition(update);
    // A transition that is overtaken by the next one is dropped; the screen is drawn anyway.
    moving.ready.catch(() => {});
    moving.finished.catch(() => {});
    return moving.updateCallbackDone;
  }
  const done = update();
  const holder = main();
  holder.classList.remove('arrive');
  holder.classList.add('arrive');
  return done;
}

// A screen that could not be read says why, and the way back, where it was being opened. One
// already on the screen stays as it is. Where the page has lost touch, the notice says so too.
function unopened(failure, shown, fresh, about) {
  const spec = about || {};
  if (failure.kind === 'stopped') notify(failure.message);
  if (shown) return;
  place({ title: spec.title || 'This cannot be opened', back: true },
    [make('p', 'problem', failure.message), spec.said ? make('p', 'quiet', spec.said) : null,
      capsule(spec.back || 'Back to home', 'filled', spec.to || (() => show('home')), 'home')],
    fresh);
}

// --- home

function greeting() {
  const hour = new Date().getHours();
  const hello = hour < 12 ? 'Good morning.' : hour < 18 ? 'Good afternoon.' : 'Good evening.';
  const things = view.needs < COUNTED.length ? COUNTED[view.needs]
    : view.needs + ' things need';
  return hello + ' ' + things + ' you' + (view.needs ? '.' : ' right now.');
}

function intakeStore() {
  if (!privateIntake) privateIntake = new Drafting.Intake(sent => sent.action === 'read' ? ask('intake-draft') : send('intake-draft', sent));
  return privateIntake;
}

async function restoreIntake() {
  const saved = await intakeStore().load();
  if (!view.draft && saved) view.draft = Object.assign(newDraft(), saved, {starting:false, reading:false});
  return saved;
}

async function askedBeside(control, ask) {
  const row = control && control.closest ? control.closest('li.row') : null;
  const holder = row ? make('li', '') : null;
  if (holder) row.after(holder);
  try {
    return await ask(holder || askedFrom(control));
  } finally {
    if (holder) holder.remove();
    // The row a question sat under was held as it was (fit): draw it as it is now.
    if (holder && row.isConnected) draw(false);
  }
}

function computerLine() {
  const node = make('p', 'foot-line');
  const result = view.computer;
  if (!result) {
    add(node, make('span', '', 'This computer has not been checked yet.'));
  } else if (result.ready) {
    add(node, state('done', 'This computer is ready.'));
  } else {
    add(node, state('late', count(list(result.wrong).length, 'thing needs', 'things need')
      + ' putting right on this computer.'));
  }
  return add(node, button(result ? 'See the details' : 'Check it on the status screen',
    'link', () => show('status'), 'computer'));
}

// --- status

function fact(found, optional) {
  const shape = found.state === 'ok' ? 'done'
    : found.state === 'problem' && !optional ? 'late' : 'none';
  const words = found.label + (found.detail ? ': ' + found.detail : '')
    + (found.state === 'ok' && !found.detail ? ': yes' : '');
  return add(make('li', 'fact'), bead(shape), make('span', '', words));
}

// --- with the runner behind the page

function frame() {
  const alone = unset();
  byId('sidebar').hidden = alone;
  if (alone) document.body.classList.add('alone');
  else document.body.classList.remove('alone');
}

async function shareNow() {
  if (view.sharing) return;
  view.sharing = true;
  draw(false);
  let found;
  try {
    found = await send('share', {});
    toast(found.shared ? 'Shared. Your team can see it now.'
      : 'It is not shared yet. The work is still kept on this computer.');
  } catch (failure) {
    found = { shared: false, notice: failure.message };
    toast('It could not be shared. The work is still kept on this computer.');
  }
  // The set-up may have been read again meanwhile; the answer goes on the one that is held now.
  if (view.setup && view.setup.workspace) {
    view.setup.workspace.shared = Boolean(found.shared);
    view.setup.workspace.notice = found.notice || null;
  }
  view.sharing = false;
  draw(false);
  if (!focusKey('share')) byId('title').focus({ preventScroll: true });
}

// Set-up, filled in with the team repository every studio now shares.
function joinShared() {
  view.joining = true;
  show('setup');
}

// How previews are made, as it can be on this computer now: the way that was chosen, or
// else the first way there is, or nothing where there is none. Drive is not asked about
// while LibreOffice makes them, and a way not asked about is still offered.
function previewsNow(found) {
  const can = PREVIEWS.filter((how) => found[how] || found[how] === null);
  return can.includes(found.how) ? found.how : can[0] || null;
}

// How previews are made as it is set now, in a few words for Settings.
function previewsSays(found) {
  if (found.how) {
    return PREVIEW_WORDS[found.how] + (found[found.how] ? ''
      : ', which this computer cannot do now');
  }
  return found.drive || found.local ? 'not chosen yet: choose how in the set-up'
    : 'cannot be made on this computer yet';
}

// --- set-up

function paintChecks() {
  const form = view.form;
  const holder = byId('setup-checks');
  if (!form || !holder) return;
  const nodes = [];
  if (form.checking) {
    nodes.push(make('p', 'quiet', 'Checking…'));
  } else if (form.unchecked) {
    nodes.push(make('p', 'problem', 'This could not be checked. ' + form.unchecked),
      make('p', 'quiet', 'Nothing was changed. Try “Check again”.'));
  } else if (form.check) {
    const checks = list(form.check.checks);
    const wrong = checks.filter((found) => !found.ok).length;
    const items = make('ul', 'plain check-items');
    for (const found of checks) items.append(checkItem(found));
    nodes.push(items, form.check.ok
      ? state('done', 'This is ready to use.')
      : state('late', (wrong ? count(wrong, 'thing needs', 'things need') : 'Something needs')
        + ' putting right before this can be saved. Then choose “Check again”.'));
  } else {
    nodes.push(make('p', 'quiet', form.where
      ? 'It is checked as soon as you say which folder.'
      : 'It is checked as soon as you give the address.'));
  }
  holder.replaceChildren(...nodes);
}

async function checkSetup() {
  const form = view.form;
  const asked = placeAsked(form);
  form.turn += 1;
  const turn = form.turn;
  form.unchecked = '';
  if (!asked.repository && !asked.path) {
    form.check = null;
    form.checking = false;
    fillFound({});
    paintChecks();
    return false;
  }
  form.checking = true;
  paintChecks();
  try {
    const found = await send('setup/check', asked);
    if (view.form !== form || turn !== form.turn) return false;
    form.check = found;
    fillFound(found.found || {});
  } catch (failure) {
    if (view.form !== form || turn !== form.turn) return false;
    form.check = null;
    form.unchecked = failure.message;
  }
  form.checked = JSON.stringify(placeAsked(form));
  form.checking = false;
  paintChecks();
  return Boolean(form.check && form.check.ok);
}

function paintAgents() {
  const holder = byId('agents');
  if (!holder) return;
  const nodes = [];
  if (view.looking && !view.agents) {
    nodes.push(make('p', 'quiet', 'Looking for the agents on this computer…'));
  } else if (view.unlooked) {
    nodes.push(make('p', 'problem', 'The agents could not be looked for. ' + view.unlooked),
      make('p', 'quiet', 'Nothing was changed. Try “Look again”.'));
  } else if (view.agents) {
    const items = make('ul', 'computer-items');
    for (const found of view.agents) items.append(agentItem(found));
    nodes.push(items);
    if (!view.agents.length) {
      nodes.push(make('p', 'problem', 'No agent was found on this computer. Install Claude '
        + 'Code or Codex, sign in to it, then choose “Look again”.'));
    }
  }
  holder.replaceChildren(...nodes);
}

async function readAgents() {
  if (view.looking) return;
  view.looking = true;
  paintAgents();
  try {
    view.agents = list((await ask('agents')).agents);
    view.unlooked = '';
  } catch (failure) {
    view.unlooked = failure.message;
  }
  view.looking = false;
  paintAgents();
}

// A reasoning level as a person would say it.
function levelName(level) {
  return LEVEL_NAMES[level] || spoken(level);
}

// The model and the reasoning level, in words that follow an agent's name. With `own`, a
// model left to the agent is said so.
function draftModelWords(draft) {
  const held = view.setup?.agent || {};
  return view.setup?.shared?.models?.mode === 'by_task' && draft.agent === held.default
    && draft.model.trim() === (held.model || '') && draft.effort === (held.effort || '')
    ? ', using the models chosen for each kind of work'
    : modelWords(draft.model.trim(), draft.effort, true);
}

function modelWords(model, effort, own) {
  const level = effort ? 'reasoning set to ' + lower(levelName(effort)) : '';
  if (model || own) {
    return ', with the model ' + (model || 'it chooses itself') + (level ? ' and ' + level : '');
  }
  return level ? ', with ' + level : '';
}

// What the runner listed for an agent: its models, and the levels a model it does not list
// may be given. Nothing while it is being asked, or where it could not be listed.
function listedFor(agent) {
  const found = view.models[agent];
  return found && found.models ? found : null;
}

// The levels the chosen model takes, or null while that is not known.
function levelsFor(held) {
  const found = listedFor(held.agent);
  if (!found) return null;
  const model = held.other ? null : found.models.find((one) => one.name === held.model);
  return list(model ? model.levels : found.levels);
}

// Hold a choice to what the agent listed: a model it does not list is typed in as another,
// and a level the model does not take is left to the agent again.
function settlePick(held) {
  const found = listedFor(held.agent);
  if (!found) return;
  if (held.model && !found.models.some((one) => one.name === held.model)) held.other = true;
  if (held.effort && !levelsFor(held).includes(held.effort)) held.effort = '';
}

// Ask the runner which models an agent has. It is asked apart from the page's refresh and
// holds nothing up: the choice is drawn again when the list comes. A list is asked for once,
// and one that could not be made again a minute later, or at once with `again`.
async function readModels(agent, again) {
  const known = view.models[agent];
  if (known && (known.asking || known.models
    || (!again && Date.now() - known.at < MODELS_AGAIN))) return;
  view.models[agent] = { asking: true };
  paintPick();
  let found;
  try {
    found = await ask('models', { agent });
  } catch (failure) {
    found = { problem: failure.message };
  }
  view.models[agent] = found.problem ? { problem: String(found.problem), at: Date.now() }
    : { models: list(found.models).filter((one) => one && typeof one.name === 'string'),
      levels: list(found.levels), source: found.source || '' };
  paintPick();
}

function paintPick() {
  if (!view.picking) return;
  settlePick(view.picking.held);
  view.picking.fill();
}

// The model, from the agent's own list, and how hard it reasons, from the levels that model
// takes. Models of one family are a group, and what the agent says of a model follows its
// name. "Another model…" is for a name the list does not have, and stays where the list
// could not be made. A model that takes no level is offered none.
function modelFields(held, prefix, fill, told) {
  const name = AGENT_NAMES[held.agent] || held.agent;
  const known = view.models[held.agent] || { asking: true };
  const found = listedFor(held.agent);
  const listed = found ? found.models : [];
  const model = held.other ? null : listed.find((one) => one.name === held.model);
  const options = [['', OWN_CHOICE], ...listed.map((one) => [one.name,
    (one.label || one.name) + (one.about ? ': ' + one.about : ''), one.family || ''])];
  // Until the list comes, a model already chosen is offered as it is.
  if (!found && held.model && !held.other) options.push([held.model, held.model]);
  options.push([OTHER_MODEL, 'Another model…']);
  const pick = { model: held.other ? OTHER_MODEL : held.model };
  const nodes = [field(prefix + '-model', 'Its model', pick, 'model', { options,
    changed: () => {
      if (pick.model === OTHER_MODEL) {
        if (!held.other && found) held.model = '';
        held.other = true;
      } else {
        held.other = false;
        held.model = pick.model;
      }
      settlePick(held);
      fill();
    },
    hint: 'As ' + (found && found.source ? 'the ' + found.source + ',' : name) + ' lists '
      + 'them. Its own choice is the model it uses when none is named.' })];
  if (known.asking) {
    nodes.push(make('p', 'quiet', 'Asking ' + name + ' which models it has…'));
  } else if (!found) {
    const problem = make('p', 'problem', name + '’s models could not be listed. '
      + known.problem);
    problem.setAttribute('role', 'status');
    nodes.push(problem, make('p', 'quiet', 'Choose “Another model…” to give one by its name, '
      + 'or try “Look again”.'));
  }
  if (held.other) {
    nodes.push(field(prefix + '-model-name', 'The model’s name', held, 'model', { typed: told,
      hint: 'As ' + name + ' knows it, with no spaces.' }));
  }
  const levels = levelsFor(held);
  if (model && !list(model.levels).length) {
    nodes.push(make('p', 'quiet', (model.label || model.name) + ' takes no reasoning level.'));
    return nodes;
  }
  const usual = model && model.default_level
    ? ' (' + lower(levelName(model.default_level)) + ')' : '';
  const choices = [['', OWN_CHOICE + usual], ...list(levels).map((level) => [level,
    levelName(level)])];
  if (!levels && held.effort) choices.push([held.effort, levelName(held.effort)]);
  nodes.push(field(prefix + '-effort', 'Its reasoning level', held, 'effort', {
    options: choices, changed: told,
    hint: 'How much it thinks before it answers: more is slower, and costs more. Only the '
      + 'levels this model takes are offered.' }));
  return nodes;
}

// Which agent, which of its models, and how hard it reasons. The same questions are asked at
// set-up, for the default, and at the last step of a new deck or training, for that one.
// `told` is called whenever the answer changes.
function agentFields(held, prefix, label, told) {
  const found = make('div', 'agents');
  found.id = 'agents';
  found.setAttribute('role', 'status');
  const picks = make('div', 'fields');
  settlePick(held);
  const fill = () => {
    const active = document.activeElement;
    const focused = active && active.dataset && picks.contains(active) ? active.dataset.key : '';
    picks.replaceChildren(...modelFields(held, prefix, fill, told));
    if (focused) focusKey(focused);
    if (told) told();
  };
  view.picking = { held, fill };
  fill();
  return [found,
    add(make('div', 'bar'), capsule('Look again', 'quiet', () => {
      readAgents();
      readModels(held.agent, true);
    }, 'agents-again')),
    choice(label, AGENTS.map((name) => AGENT_NAMES[name]), AGENTS.indexOf(held.agent),
      (index) => {
        held.agent = AGENTS[index];
        held.model = '';
        held.other = false;
        settlePick(held);
        fill();
        readModels(held.agent);
      }, prefix + '-agent'),
    picks];
}

function shareCard(form) {
  return add(card('When your team sees the work'), ...explained('Share',
    ['After each decision', 'Only when I ask'], SHARE_SAYS, form.share, (index) => {
      form.share = index;
    }, 'share-when'));
}

// The brand skills found on this computer, each as the runner names it and where it is.
function brandSkills() {
  return list(((view.setup || {}).brand || {}).skills).filter((skill) => skill && skill.path);
}

// The brands a deck can be made in, as the brand skill on this computer lists them.
function brandsFound() {
  const found = (view.setup && view.setup.brand) || {};
  return found.found ? list(found.brands) : [];
}

function drawSetup(fresh) {
  if (view.setup.remote) return paintSetupElsewhere(fresh);
  if (!fresh && view.drawn === 'setup') return;
  if (!view.form) view.form = setupForm();
  paintSetup(true);
  checkSetup();
  readAgents();
  readModels(view.form.agent);
}

// A limit as a number, or nothing when what was typed is not one that can be used.
function limit(id, text, whole) {
  const value = Number(String(text).trim());
  const fine = String(text).trim() !== '' && Number.isFinite(value) && value > 0
    && (!whole || Number.isInteger(value));
  refuse(id, fine ? '' : whole ? 'Give a whole number, 1 or more.'
    : 'Give a number greater than 0.');
  return fine ? value : null;
}

// --- one deck or training: what it asks

// What "Give it more time and try again" does, after a step ran out of the time it may take.
function moreTime(found, thing) {
  if (!found.seconds) return '';
  return 'Give it more time and try again lets each step of this ' + thing + ' take up to '
    + lasted(2 * found.seconds) + ', and runs this step again from the start. Raising the '
    + 'limit in Settings, under Limits, is the other way on, for every ' + thing + '.';
}

// --- one deck or training: its activity and research notes

// The Activity log of a deck or a training: each assistant job that ended, newest first,
// with what it did. It is read when the person opens it, while the work goes on and after.
function activityLogCard(path) {
  if (typeof StudioActivity === 'undefined' || !path) return null;
  return StudioActivity.logCard({ key: 'activity-log ' + path, load: () => ask('activity', { path }),
    entry: (entry) => ask('activity', { path, entry }) });
}

// The research panel's notes on one piece of work: read and saved through this page.
function researchNoteHooks(path) {
  return {notesScope:path,notes:(id,sent)=>sent.action==='read'?ask('research-note',{path,id}):send('research-note',{path,id,...sent})};
}

// --- with a team

// Who runs a deck or a training and since when, in a sentence.
function whoSays(driver, className) {
  const node = make('p', className);
  const who = driver.here ? 'This computer runs it'
    : nameOf(driver) + ' runs it from another computer';
  if (Number.isNaN(Date.parse(driver.since))) return add(node, who + '.');
  return add(node, who + ', and took it ', when(driver.since), '.');
}

// Where what this computer set aside is kept, for someone who brings it back with git. The
// sentence beside it has already said, in plain words, that it is kept and can come back.
function keptLine(names) {
  const kept = list(names).filter(Boolean);
  if (!kept.length) return null;
  const space = view.setup && view.setup.workspace;
  const node = make('p', 'quiet', 'A detail for whoever brings it back: it is in this '
    + 'computer’s copy of the workspace' + (space && space.path ? ' (' + space.path + ')' : '')
    + ', where git keeps it under the name' + (kept.length > 1 ? 's ' : ' '));
  kept.forEach((name, index) => add(node, index ? ', ' : '', pathInto(make('code'), name)));
  return add(node, '. It is on this computer only, and is never sent to your team.');
}

// --- with a team: every run at once

// What last went wrong in what the runner does by itself in the background, in its own
// words, and when. It is said until that work goes right again.
function backgroundLine() {
  const wrong = view.status && view.status.background;
  if (!wrong || !wrong.says) return null;
  const node = add(make('p', 'fix'), String(wrong.says));
  if (!Number.isNaN(Date.parse(wrong.at))) add(node, ' This was ', when(wrong.at), '.');
  return node;
}

// --- with a team: the computer's own notification

async function setNotify(index, node) {
  if (view.notifying) return;
  view.notifying = true;
  view.unnotified = '';
  slide(node, index);
  try {
    setupSaved(await send('setup', setupWith({ notify: Boolean(index) })));
    toast(index ? 'On. This computer tells you when no page is open.'
      : 'Off. This computer says nothing when no page is open.');
  } catch (failure) {
    // The thumb slides home again: the card is not built again when it says what it said.
    slide(node, index ? 0 : 1);
    view.unnotified = failure.message + ' Nothing was changed.';
  }
  view.notifying = false;
  if (view.screen === 'settings') draw(false);
}

// Settings: the notification for when no page is open. It is the computer's own, and is kept
// apart from the browser's, which is the card above.
function notifyCard() {
  const setup = setupHere();
  const found = setup ? setup.notify : null;
  if (!found) return null;
  const node = add(card('When this page is closed'), make('p', '', NOTIFY_SAYS));
  if (found.can) {
    add(node, add(make('div', 'setting'),
      make('p', 'row-title', 'Tell me when no page is open'),
      segmented('Tell me when no page is open', ['Off', 'On'], found.on ? 1 : 0, setNotify,
        'notify')));
    if (found.problem) add(node, make('p', 'fix', found.problem));
  } else {
    add(node, state('off', found.on ? 'Turned on, but this computer cannot do it now.'
      : 'This computer cannot do this.'),
    make('p', 'fix', found.problem || 'It has no way to show a notification of its own.'));
  }
  const problem = alertLine('notify-problem');
  say(problem, view.unnotified);
  return add(node, problem, make('p', 'quiet', NOTIFY_DIFFERS));
}

// --- the studio and its skills
// What the runner found when it last looked at its links, the companion skills and where
// each main branch is. It puts back by itself only what the installer placed. A companion is
// brought only once the person says yes in the sheet, and a newer one is only ever said.

function upkeepOf() {
  const setup = setupHere();
  return setup ? setup.upkeep || null : null;
}

// What the update in hand is doing, or how the last one went. None before there was one.
function updateLine(found) {
  const update = (found && found.update) || {};
  if (!update.state) return null;
  const node = add(make('p', ''), state(update.state === 'running' ? 'current'
    : update.state === 'done' ? 'done' : 'late', update.says || ''));
  if (update.state === 'running' && !Number.isNaN(Date.parse(update.since))) {
    add(node, ' Started ', when(update.since), '.');
  }
  return node;
}

// The way to the sheet that asks before the companions are brought.
function updateBar(found) {
  if (!found || !found.update || !found.update.offered) return null;
  return add(make('div', 'bar'), capsule('Update the skills', '', openSheet('companions',
    'update-skills'), 'update-skills'));
}

// --- versions: what is installed, the newest, and upgrading the studio

function versionsOf() {
  const found = upkeepOf();
  return found && found.versions ? found.versions : null;
}

// Whether Home tells of the versions: an upgrade or a brand install in hand or how it went,
// an upgrade waiting for a restart, or something newer or missing, until it is dismissed.
function versionsNotice() {
  const found = versionsOf();
  if (!found) return false;
  if (['running', 'restart', 'restarting', 'failed'].includes(upgradeOf(found).state)) return true;
  if (['running', 'failed', 'changed'].includes(brandOf(found).state)) return true;
  return Boolean(found.key && !found.dismissed);
}

// What the upgrade in hand is doing, or how it went, with Restart once it is installed.
function upgradeParts(found) {
  const upgrade = upgradeOf(found);
  if (!upgrade.state) return [];
  const shape = { running: 'current', restart: 'done', restarting: 'current' }[upgrade.state]
    || 'late';
  const parts = [add(make('p', ''), state(shape, upgrade.says || ''))];
  if (upgrade.state === 'restart' && upgrade.restart) {
    const go = capsule('Restart', 'quiet', () => restartNow(go), 'restart');
    parts.push(add(make('div', 'bar'), go));
  }
  return parts;
}

// What the brand skill's install in hand is doing, or how it went.
function brandParts(found) {
  const brand = brandOf(found);
  if (!brand.state) return [];
  const shape = { running: 'current', done: 'done' }[brand.state] || 'late';
  const node = add(make('p', ''), state(shape, brand.says || ''));
  if (brand.state === 'running' && !Number.isNaN(Date.parse(brand.since))) {
    add(node, ' Started ', when(brand.since), '.');
  }
  return [node];
}

// The ways on from the versions: upgrade, the companions' own update, the brand skill's
// install, or the command a checkout is upgraded with.
function versionsBar(found, dismiss) {
  const upkeep = upkeepOf();
  const upgrade = upgradeOf(found);
  const buttons = [];
  if (upgrade.offered) {
    const companions = wantedCompanionRows(found).length > 0;
    buttons.push(capsule(companions ? 'Upgrade everything' : 'Upgrade', '',
      openSheet('upgrade', 'upgrade'), 'upgrade'));
  } else if (!upgrade.state && upkeep && upkeep.update && upkeep.update.offered) {
    buttons.push(capsule('Update the skills', '', openSheet('companions', 'update-skills'),
      'update-skills'));
  }
  const brand = brandOf(found);
  if (brand.offered && brand.state !== 'running') {
    buttons.push(capsule(brand.action + ' the brand skill', '', openSheet('brand', 'brand'),
      'brand'));
  }
  if (dismiss && found.key && !upgrade.state) {
    buttons.push(capsule('Dismiss', 'quiet', () => dismissVersions(found.key), 'dismiss'));
  }
  const parts = buttons.length ? [add(make('div', 'bar'), ...buttons)] : [];
  if (found.checkout && found.command && wantedRows(found).length) {
    parts.unshift(make('p', 'sentence', found.command));
    parts.push(add(make('div', 'bar'), copyButton('Copy the command', 'Command copied',
      found.command, 'copy-update')));
  }
  return parts;
}

function suiteLine() {
  const [before, rest] = SUITE_SAYS.split('marketing-studio update');
  return add(make('p', ''), before,
    make('code', '', 'marketing-studio update' + rest.replace(/\.$/, '')), '.');
}

function updatesCard() {
  const upkeep = upkeepOf();
  if (!upkeep) return null;
  const found = versionsOf();
  if (!versionsNotice() && !updating(upkeep)) return null;
  const node = card('Updates');
  if (found && versionsNotice()) {
    const wanted = wantedRows(found);
    if (found.suite === 'marketing-studio') {
      add(node, suiteLine());
      for (const row of wanted) add(node, add(make('p', ''), state('review', row.says)));
    } else if (wanted.length && !['restart', 'restarting'].includes(upgradeOf(found).state)) {
      add(node, make('p', '', 'Newer versions are ready for this computer:'),
        bullets(wanted.map(versionStep)));
      for (const row of wanted) add(node, add(make('p', ''), state('review', row.says)));
    }
    add(node, ...upgradeParts(found), ...brandParts(found));
  }
  if (updating(upkeep)) add(node, updateLine(upkeep));
  else if (found && versionsNotice()) add(node, ...versionsBar(found, true));
  return node;
}

// Status: a row for the studio, each companion and the brand skill, with everything that
// was said of each.
function versionsCard() {
  const found = versionsOf();
  if (!found) return null;
  const node = card('Versions');
  node.id = 'versions';
  const table = make('table', 'table');
  const head = make('tr');
  for (const title of ['Skill', 'Installed', 'Newest', 'Pinned to', 'State']) {
    const top = make('th', '', title);
    top.scope = 'col';
    head.append(top);
  }
  const body = make('tbody');
  for (const row of list(found.rows)) {
    const name = make('th', '', row.name);
    name.scope = 'row';
    const [shape, words] = VERSION_STATES[row.state] || VERSION_STATES.unknown;
    const pinned = row.pinned ? row.pinned + (row.next && row.next !== row.pinned
      ? ', ' + row.next + ' with the newest ' + PRODUCT : '') : '—';
    body.append(add(make('tr'), name, cell('Installed', row.installed || 'not installed'),
      cell('Newest', row.newest || 'not known'), cell('Pinned to', pinned),
      cell('State', state(shape, words))));
  }
  add(node, add(table, add(make('thead'), head), body));
  const facts = make('ul', 'facts');
  for (const row of list(found.rows)) {
    for (const said of [row.says, row.beyond, row.reports]) {
      if (said) facts.append(add(make('li', 'fact'), bead(said === row.says
        ? (VERSION_STATES[row.state] || VERSION_STATES.unknown)[0] : 'none'),
      make('span', '', said)));
    }
  }
  add(node, facts, found.suite === 'marketing-studio' ? suiteLine() : null,
    ...upgradeParts(found), ...brandParts(found), ...versionsBar(found, false));
  const releases = (upkeepOf() || {}).releases || {};
  const known = (list(found.rows)[0] || {}).known_at;
  add(node, releasesLine(upkeepOf()));
  if (releases.problem && known && !Number.isNaN(Date.parse(known))) {
    add(node, add(make('p', 'quiet'), 'What is shown was last known ', when(known), '.'));
  }
  return node;
}

// The sheet that asks before the studio is upgraded: what, from where, and what next.
function upgradeSheet() {
  const found = versionsOf();
  const upgrade = upgradeOf(found);
  const cancel = capsule('Cancel', 'quiet', closeSheet, 'cancel');
  if (!upgrade.offered) {
    return [sheetTitle('Upgrade ' + PRODUCT + '?'), make('p', '', upgrade.says
      || 'There is nothing to upgrade now.'), add(make('div', 'bar'), cancel)];
  }
  const own = list(found.rows)[0] || {};
  const companions = wantedCompanionRows(found);
  const problem = problemLine();
  const confirm = capsule('Upgrade now', 'filled', () => settleUpgrade(problem, confirm),
    'send');
  const parts = [sheetTitle('Upgrade ' + PRODUCT + ' to ' + upgrade.version + '?'),
    make('h3', 'sheet-part', 'What happens'),
    bullets([PRODUCT + ' ' + upgrade.version + ' is fetched from ' + (upgrade.from || 'main')
      + (upgrade.commit ? ', at revision ' + upgrade.commit + ',' : '')
      + ' in ' + PRODUCT + '’s own repository, and its own installer checks it.',
    'It is installed beside ' + (own.installed || 'this version') + '. ' + UPGRADE_KEEPS,
    'Then you restart ' + PRODUCT + ' to use it. This page comes back by itself.'])];
  if (companions.length) {
    parts.push(make('h3', 'sheet-part', 'Then the skills'),
      make('p', '', 'After the restart, Home offers the companion skills ' + PRODUCT + ' '
        + upgrade.version + ' is made with, to bring with one more yes:'),
      bullets(companions.map(versionStep)));
  }
  return [...parts, make('p', 'quiet', UPGRADE_WAITS), problem,
    add(make('div', 'bar'), confirm, cancel)];
}

async function settleUpgrade(problem, pressed) {
  if (view.busy) return;
  const turn = view.turn;
  view.busy = true;
  pressed.disabled = true;
  let answered;
  try {
    answered = await send('upgrade', { version: upgradeOf(versionsOf()).version });
  } catch (failure) {
    view.busy = false;
    if (turn !== view.turn) return;
    say(problem, failure.message + ' Nothing was changed.');
    pressed.disabled = false;
    pressed.focus();
    return;
  }
  view.busy = false;
  if (turn !== view.turn) return;
  if (view.setup && answered) view.setup = { ...view.setup, upkeep: answered.upkeep };
  closeSheet();
  toast('Upgrading ' + PRODUCT + '. Home and the Status screen say how it goes.');
  draw(false);
}

// The sheet that asks before the brand skill is installed: the repository, its main branch
// and its revision, and what happens. Nothing is fetched or run before the yes.
function brandSheet() {
  const brand = brandOf(versionsOf());
  const cancel = capsule('Cancel', 'quiet', closeSheet, 'cancel');
  // A phone does not start an install or an upgrade (#552): it is told where one is done.
  if (view.setup && view.setup.remote) {
    return [sheetTitle('Install the brand skill?'), make('p', '', BRAND_ELSEWHERE),
      add(make('div', 'bar'), cancel)];
  }
  if (!brand.offered) {
    return [sheetTitle('Install the brand skill?'), make('p', '', brand.says
      || 'There is nothing to install now.'), add(make('div', 'bar'), cancel)];
  }
  const problem = problemLine();
  const confirm = capsule(brand.action + ' it now', 'filled', () => settleBrandInstall(problem,
    confirm), 'send');
  // The brand skill is installed from its repository's main branch, at the commit shown.
  return [sheetTitle(brand.action === 'Upgrade'
    ? 'Upgrade the brand skill from ' + brand.installed + ' to its main branch?'
    : 'Install the brand skill from its main branch?'),
  make('h3', 'sheet-part', 'What is installed'),
  bullets(['Its main branch, at revision ' + brand.commit + '.',
    'From ' + brand.repository + '.']),
  make('h3', 'sheet-part', 'What happens'), bullets(BRAND_STEPS),
  make('p', '', BRAND_TRUST), make('p', 'quiet', BRAND_WAITS), problem,
  add(make('div', 'bar'), confirm, cancel)];
}

async function settleBrandInstall(problem, pressed) {
  if (view.busy) return;
  const turn = view.turn;
  view.busy = true;
  pressed.disabled = true;
  let answered;
  try {
    answered = await send('brand/install', { commit: brandOf(versionsOf()).commit });
  } catch (failure) {
    view.busy = false;
    if (turn !== view.turn) return;
    say(problem, failure.message + ' Nothing was changed.');
    pressed.disabled = false;
    pressed.focus();
    return;
  }
  view.busy = false;
  if (turn !== view.turn) return;
  if (view.setup && answered) view.setup = { ...view.setup, upkeep: answered.upkeep };
  closeSheet();
  toast('Installing the brand skill. Home and the Status screen say how it goes.');
  draw(false);
}

async function dismissVersions(key) {
  try {
    const answered = await send('versions', { dismiss: key });
    if (view.setup && answered) view.setup = { ...view.setup, upkeep: answered.upkeep };
  } catch (failure) {
    toast(failure.message);
    return;
  }
  toast('Dismissed. Home says so again when a newer version is out.');
  setTitle();
  draw(false);
}

// Restart: the runner stops and opens its newer version, on the same address and with the
// same key, so this page waits for it and then loads the newer page.
async function restartNow(pressed) {
  if (view.restarting) return;
  const { version, installs } = upgradeOf(versionsOf());
  pressed.disabled = true;
  let answered;
  try {
    answered = await send('restart', {});
  } catch (failure) {
    pressed.disabled = false;
    toast(failure.message);
    return;
  }
  if (view.setup && answered) view.setup = { ...view.setup, upkeep: answered.upkeep };
  view.restarting = true;
  view.comingBack = { version, installs, tries: 0 };
  toast('Restarting ' + PRODUCT + '. This page comes back by itself.');
  draw(false);
  window.setTimeout(comeBack, 1000);
}

// Asked once a second: whether the newer version answers yet. Once it does, its page is
// loaded. If it never does, the person is told to open it again.
async function comeBack() {
  const waiting = view.comingBack;
  if (!waiting) return;
  try {
    const found = await ask('capabilities');
    // The copy it was installed as, when the runner said it: main's version may not change.
    if (found && (waiting.installs ? found.install === waiting.installs
      : found.version === waiting.version)) {
      window.location.reload();
      return;
    }
  } catch (failure) {
    // Not there yet, while it stops and starts again.
  }
  waiting.tries += 1;
  if (waiting.tries < COME_BACK_TRIES) {
    window.setTimeout(comeBack, 1000);
    return;
  }
  view.restarting = false;
  view.comingBack = null;
  notify(PRODUCT + ' did not come back by itself. Open it again with its command or '
    + 'its launcher.');
}

// What set-up says, and a browser notification once for each newer version Home tells of.
function tookSetup(found) {
  view.setup = found;
  view.setupAt = Date.now();
  const versions = versionsOf();
  const key = versions && versions.key && !versions.dismissed ? versions.key : null;
  const before = view.versionsTold;
  view.versionsTold = key;
  if (before === undefined || !key || key === before || alerts() !== 'granted') return;
  try {
    const note = new Notification(PRODUCT + ' can be upgraded',
      { body: wantedRows(versions).map(versionStep).join('; '), tag: 'versions' });
    note.onclick = () => {
      window.focus();
      note.close();
      show('home');
    };
  } catch (failure) {
    // A browser that will not show one still has the count in the tab title.
  }
}

function linkWords(link) {
  if (link.state === 'ok') return ['done', link.assistant + ': ' + PRODUCT + ' is linked.'];
  if (link.state === 'repaired') return ['done', link.says];
  return [link.state === 'missing' ? 'late' : 'none', link.says];
}

// Status: everything that was found, what was put back, and the update.
function skillsCard() {
  const found = upkeepOf();
  if (!found) return null;
  const node = card(PRODUCT + ' and its skills');
  add(node, make('p', '', PRODUCT + ' ' + found.version + '.'
    + (found.guidance && found.guidance.says ? ' ' + found.guidance.says : '')));
  if (found.checking) {
    return add(node, make('p', 'quiet', 'Looking at the skills on this computer.'));
  }
  if (found.problem) add(node, make('p', 'fix', found.problem));
  const facts = make('ul', 'facts');
  for (const link of list(found.links)) {
    const [shape, words] = linkWords(link);
    facts.append(add(make('li', 'fact'), bead(shape), make('span', '', words)));
  }
  for (const one of list(found.companions)) {
    facts.append(add(make('li', 'fact'), bead(COMPANION_BEADS[one.state] || 'none'),
      make('span', '', one.says)));
  }
  add(node, facts);
  for (const said of list(found.repaired)) {
    if (!list(found.links).some((link) => link.says === said)) {
      add(node, add(make('p', ''), state('done', said)));
    }
  }
  return add(node, updateLine(found), updating(found) ? null : updateBar(found));
}

// The sheet that asks before the companions are brought: what, from where, and how.
function updateSheet() {
  const wanted = wantedCompanions(upkeepOf());
  const head = sheetTitle('Update the companion skills?');
  const cancel = capsule('Cancel', 'quiet', closeSheet, 'cancel');
  if (!wanted.length) {
    return [head, make('p', '', 'Every companion skill is already as new as this ' + PRODUCT
      + ' was made with.'), add(make('div', 'bar'), cancel)];
  }
  const problem = problemLine();
  const confirm = capsule('Update them now', 'filled', () => settleUpdate(problem, confirm),
    'send');
  return [head, make('h3', 'sheet-part', 'What is brought'),
    bullets(wanted.map((one) => one.name + ' ' + one.wanted + ' or newer: the main branch of '
      + one.repository + ', as it is now.')),
    make('p', '', UPDATE_SAYS),
    ...wanted.filter((one) => one.note).map((one) => make('p', '', one.note)),
    make('p', 'quiet', UPDATE_WAITS), problem,
    add(make('div', 'bar'), confirm, cancel)];
}

async function settleUpdate(problem, pressed) {
  if (view.busy) return;
  const turn = view.turn;
  view.busy = true;
  pressed.disabled = true;
  let answered;
  try {
    answered = await send('companions', {});
  } catch (failure) {
    view.busy = false;
    if (turn !== view.turn) return;
    say(problem, failure.message + ' Nothing was changed.');
    pressed.disabled = false;
    pressed.focus();
    return;
  }
  view.busy = false;
  if (turn !== view.turn) return;
  if (view.setup && answered) view.setup = { ...view.setup, upkeep: answered.upkeep };
  closeSheet();
  toast('Updating the skills. The Status screen says how it goes.');
  draw(false);
}

async function setLook(index, node) {
  if (view.turningLook) return;
  view.turningLook = true;
  view.lookRefused = '';
  slide(node, index);
  try {
    setupSaved(await send('setup', setupWith({ look_for_updates: Boolean(index) })));
    toast(index ? 'On. ' + PRODUCT + ' looks for updates once a day.'
      : 'Off. ' + PRODUCT + ' no longer looks online for updates.');
  } catch (failure) {
    slide(node, index ? 0 : 1);
    view.lookRefused = failure.message + ' Nothing was changed.';
  }
  view.turningLook = false;
  if (view.screen === 'settings') draw(false);
}

// Settings, with the runner: whether it looks online for updates.
function lookCard() {
  const setup = setupHere();
  const found = setup ? setup.updates : null;
  if (!found) return null;
  const node = add(card('Updates'), make('p', '', LOOK_SAYS),
    add(make('div', 'setting'), make('p', 'row-title', 'Look for updates once a day'),
      segmented('Look for updates once a day', ['Off', 'On'], found.look ? 1 : 0, setLook,
        'look')));
  const problem = alertLine('look-problem');
  say(problem, view.lookRefused);
  return add(node, problem, add(make('div', 'bar'),
    capsule('See the versions', 'quiet', () => show('status'), 'see-versions')));
}

// --- staying up to date

function rest() {
  window.clearTimeout(view.timer);
  if (view.resting) return;
  view.resting = true;
  Drafting.shown().then(() => {
    view.resting = false;
    refresh();
  });
}

function later() {
  window.clearTimeout(view.timer);
  if (resting()) {
    rest();
    return;
  }
  view.timer = window.setTimeout(() => refresh(true), pace());
}

// One refresh at a time, so an older answer never lands after a newer one. One asked for
// while another is in hand is done once that one is, and once however often it was asked.
async function refresh(compact = false) {
  window.clearTimeout(view.timer);
  // The timer's own read waits while the tab rests (resting).
  if (compact && resting()) {
    rest();
    return undefined;
  }
  if (view.refreshing) {
    view.again = true;
    if (!compact) view.forceRefresh = true;
    return view.refreshing;
  }
  view.refreshing = (async () => {
    do {
      view.again = false;
      const onlySignal = compact && !view.forceRefresh;view.forceRefresh = false;
      await catchUp(onlySignal);
    } while (view.again);
  })();
  try {
    await view.refreshing;
  } finally {
    view.refreshing = null;
  }
  later();
  return undefined;
}

// Continue in another studio, for work this studio kept in the Document Library: the link
// to Marketing Studio's Library on that document, with the studios to continue in. Only
// when Marketing Studio opened this page (StudioShell.continueLink gives null otherwise); it
// opens where the way back to Marketing Studio does.
function continueAction(doc, name) {
  const link = typeof StudioShell !== 'undefined' && StudioShell.continueLink
    ? StudioShell.continueLink(doc) : null;
  if (!link) return null;
  const node = make('a', 'button button-quiet', 'Continue in another studio');
  node.href = link;
  const suite = byId('go-suite');
  if (suite && suite.getAttribute('target')) {
    node.target = suite.getAttribute('target');
    node.rel = 'noopener';
  }
  if (name) node.setAttribute('aria-label', 'Continue in another studio: ' + name);
  node.dataset.key = 'continue ' + (doc.id || doc.document);
  return node;
}
