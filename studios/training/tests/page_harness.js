// Runs the page's own scripts without a browser, for tests/test_desk.py.
//
//   node page_harness.js markdown        reads markdown on standard input, prints the tree
//                                        markdown.js builds from it
//   node page_harness.js app FILE        runs app.js against the answers in FILE, follows its
//                                        steps, and prints what was on the page at each one
//
// A step is one of: {snapshot: name}, {click: the name of a control}, {fill: the label of a
// box, value: what is typed}, {type: text} for the note in the sheet, {enter: the label of a
// box} for Enter pressed in it, {poll: true} for the page's own refresh, {key: 'Escape'},
// {notification: which one} for a click on a notification the page showed, {attach: the
// label of a file picker, files: what is chosen in it}, {focusDuringPoll: true} for the window focused during the page's own refresh, {polls: how many} for the page's own
// refresh asked for that many times at once, {hidden: true or false} for the tab put behind
// another or brought back, {back: true} for the browser's own Back, {timer: a function's name} for the last timer the page set to
// call it, {tick: the name of a check box} for a click on that box, and {hold: the name of
// a control} (or {holdBox: the label of a box}) to follow that very node, {compose: the
// label of a box} and {composed: true} for a word typed with an input method, {command: a title} to choose that title in Search and
// jump (with a plan of {shell: true}), and {edit: a material's Edit control} to open it for
// editing where it is not open already: each
// snapshot then says, in `still`, which of those held are still on the page, and in `asked`
// how many requests had been made by then. A box that is filled is left as a
// person leaves it, unless the step says {stay: true}: then they are still typing in it. A chosen file is {name, text} or {name,
// bytes}; {size} says how large it claims to be, for one too large to write out here.
//
// An answer may be a picture: {status: 200, picture: its bytes in base64}. The page keeps
// one in memory under an address it makes up, and each snapshot says which pictures are on
// the screen and which are still held; what was let go is listed beside the requests.
// Nothing is laid out here, so nothing scrolls into view by itself: {see: the words a
// picture's place begins with} says that it has. A plan with {unwatched: true} is a browser
// that cannot say when anything comes into view. A plan with {state} opens the page at that
// history entry, as an address or the browser's way back does; {transitions: true} is a
// browser that changes screens with a view transition, which draws the next screen a moment
// later. An answer {pending: true} is a request that is never answered while the plan runs.
// A plan with {narrow: true} is a phone:
// the page's own width queries match, and what the kit's stylesheet hides on a phone (the
// filters behind Filters) or shows only there (Filters itself) is hidden or shown here too.
//
// Each snapshot also says how the screen is laid out: the toolbar's controls in order, each
// filled or quiet; the ledes; the heading tags of each card; how many cards sit inside
// another; the parts' names in order (card titles, sheet parts and a selection's count); the
// boxes that are ticked; and the words of the selection bar.
//
// The document here has no HTML parser at all. A script that tried to set innerHTML would
// throw, so anything that reaches the page as markup fails the test that runs this.
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const PAGE = path.join(__dirname, '..', 'skills', 'training-studio', 'scripts', 'desk');
const NATIVE = ['BUTTON', 'A', 'SUMMARY', 'INPUT', 'TEXTAREA', 'SELECT'];
const report = { errors: [], requests: [], notifications: [], strayListeners: [], paces: [],
  released: [], reloads: 0 };
// Each notification the page showed, to be clicked by a step.
const shown = [];
// The pictures the page holds in memory: the address it made up for each, and what it is of.
const kept = new Map();
const watchers = [];
// The nodes a step said to follow, each with its name when it was held.
const followed = [];
// The box a word is being composed in ({compose}).
let composing = null;

// --- a document with no parser -------------------------------------------------------

class FakeNode {
  constructor() {
    this.childNodes = [];
    this.parentNode = null;
  }

  remove() {
    if (!this.parentNode) return;
    const held = this.parentNode.childNodes;
    held.splice(held.indexOf(this), 1);
    this.parentNode = null;
  }

  contains(node) {
    for (let at = node; at; at = at.parentNode) if (at === this) return true;
    return false;
  }

  get isConnected() { return Boolean(document.body?.contains(this)); }

  get nextSibling() {
    if (!this.parentNode) return null;
    const held = this.parentNode.childNodes;
    return held[held.indexOf(this) + 1] || null;
  }

  // Where a question asked in place (Drafting.confirmInPlace) sits: just after its row.
  after(...nodes) {
    const parent = this.parentNode;
    if (!parent) return;
    const next = this.nextSibling;
    for (const node of nodes) parent.insertBefore(node, next);
  }
}

class FakeText extends FakeNode {
  constructor(text) {
    super();
    this.nodeType = 3;
    this.data = String(text);
  }

  get textContent() {
    return this.data;
  }
}

function refuseMarkup() {
  throw new Error('The page tried to write markup. It must only ever set text.');
}

class FakeElement extends FakeNode {
  constructor(tag) {
    super();
    this.nodeType = tag === '#fragment' ? 11 : 1;
    this.tagName = tag.toUpperCase();
    this.attributes = {};
    this.dataset = {};
    this.listeners = {};
    this.style = {};
    this.hidden = false;
    this.off = false;
    this.readOnly = false;
    this.inert = false;
    this.open = false;
    this.value = '';
    this.checked = false;
    this.indeterminate = false;
    const owner = this;
    this.classList = {
      add: (...names) => { owner.className = [...new Set([...owner.classes(), ...names])].join(' '); },
      remove: (...names) => {
        owner.className = owner.classes().filter((name) => !names.includes(name)).join(' ');
      },
      contains: (name) => owner.classes().includes(name),
    };
  }

  classes() {
    return (this.attributes.class || '').split(/\s+/).filter(Boolean);
  }

  get disabled() {
    return this.off;
  }

  // A control that is switched off while it has the focus loses it, as it does in a browser.
  set disabled(value) {
    this.off = Boolean(value);
    if (this.off && document.activeElement === this) document.activeElement = document.body;
  }

  get className() {
    return this.attributes.class || '';
  }

  set className(value) {
    this.attributes.class = String(value);
  }

  get id() {
    return this.attributes.id || '';
  }

  set id(value) {
    this.attributes.id = String(value);
  }

  set innerHTML(value) { refuseMarkup(); }

  set outerHTML(value) { refuseMarkup(); }

  insertAdjacentHTML() { refuseMarkup(); }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }

  getAttribute(name) {
    return name in this.attributes ? this.attributes[name] : null;
  }

  removeAttribute(name) {
    delete this.attributes[name];
  }

  append(...nodes) {
    for (const given of nodes) {
      const node = typeof given === 'string' ? new FakeText(given) : given;
      if (node.nodeType === 11) {
        this.append(...node.childNodes.slice());
        continue;
      }
      node.remove();
      node.parentNode = this;
      this.childNodes.push(node);
    }
  }

  prepend(node) {
    const held = this.childNodes.slice();
    this.replaceChildren(node, ...held);
  }

  get firstChild() {
    return this.childNodes[0] || null;
  }

  insertBefore(node, before) {
    if (!before) {
      this.append(node);
      return node;
    }
    node.remove();
    node.parentNode = this;
    this.childNodes.splice(this.childNodes.indexOf(before), 0, node);
    return node;
  }

  replaceWith(...nodes) {
    const parent = this.parentNode;
    if (!parent) return;
    for (const node of nodes) parent.insertBefore(node, this);
    this.remove();
  }

  replaceChildren(...nodes) {
    for (const child of this.childNodes.slice()) child.remove();
    this.append(...nodes);
  }

  get children() {
    return this.childNodes.filter((node) => node.nodeType === 1);
  }

  get textContent() {
    return this.childNodes.map((node) => node.textContent).join('');
  }

  set textContent(value) {
    this.replaceChildren(new FakeText(value));
  }

  addEventListener(type, listener) {
    (this.listeners[type] = this.listeners[type] || []).push(listener);
    if (type === 'click' && this.nodeType === 1 && !NATIVE.includes(this.tagName)) {
      report.strayListeners.push(this.tagName);
    }
  }

  dispatch(type, event) {
    for (const listener of this.listeners[type] || []) listener(event);
  }

  // Behind an inert part of the page, as everything is behind an open sheet.
  get behind() {
    for (let at = this; at; at = at.parentNode) if (at.inert) return true;
    return false;
  }

  // What a click, or Enter or Space on a native control, does. The control has the focus,
  // as it does for anyone who reached it with the keyboard. Nothing inert can be reached.
  click() {
    if (this.disabled || this.behind) return;
    document.activeElement = this;
    const event = { target: this, currentTarget: this, preventDefault() {} };
    this.dispatch('click', event);
    if (this.tagName === 'SUMMARY' && this.parentNode) {
      // A disclosure opens or closes, and says so, as a browser's does.
      this.parentNode.open = !this.parentNode.open;
      this.parentNode.dispatch('toggle', { target: this.parentNode, currentTarget: this.parentNode });
    }
    if (this.tagName === 'BUTTON' && this.type === 'submit') {
      for (let at = this.parentNode; at; at = at.parentNode) {
        if (at.tagName === 'FORM') at.dispatch('submit', event);
      }
    }
  }

  scrollIntoView() {} // Geometry is verified in the real browser journey.
  focus() {
    document.activeElement = this;
  }

  select() {}

  all() {
    const found = [];
    for (const child of this.children) found.push(child, ...child.all());
    return found;
  }

  querySelectorAll(selector) {
    return this.all().filter((node) => selector.split(',').some((one) => matches(node, one.trim())));
  }

  closest(selector) {
    for(let node=this;node;node=node.parentNode)if(node.nodeType === 1 && matches(node,selector))return node;
    return null;
  }

  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
}

// Selectors as the page uses them: tag, .class, #id, [attribute] and [attribute="value"],
// together or one inside another.
function matchesOne(node, simple) {
  const parts = simple.match(/^[a-z0-9]+|[.#][\w-]+|\[[^\]]+\]/gi) || [];
  return parts.every((part) => {
    if (part.startsWith('.')) return node.classes().includes(part.slice(1));
    if (part.startsWith('#')) return node.id === part.slice(1);
    if (part.startsWith('[')) {
      const [name, value] = part.slice(1, -1).split('=');
      const held = name.startsWith('data-')
        ? node.dataset[name.slice(5).replace(/-(\w)/g, (whole, letter) => letter.toUpperCase())]
        : name === 'open' ? (node.open ? '' : undefined) : node.attributes[name];
      if (held === undefined) return false;
      return value === undefined || held === value.replace(/^"|"$/g, '');
    }
    return node.tagName === part.toUpperCase();
  });
}

function matches(node, selector) {
  const chain = selector.replace(/\s*>\s*/g, ' ').split(/\s+/);
  if (!matchesOne(node, chain.pop())) return false;
  let at = node.parentNode;
  while (chain.length && at) {
    if (at.nodeType === 1 && matchesOne(at, chain[chain.length - 1])) chain.pop();
    at = at.parentNode;
  }
  return !chain.length;
}

const documentListeners = {};
const windowListeners = {};
const document = {
  body: new FakeElement('body'),
  activeElement: null,
  hidden: false,
  title: '',
  createElement: (tag) => new FakeElement(tag),
  createElementNS: (space, tag) => new FakeElement(tag),
  createTextNode: (text) => new FakeText(text),
  createDocumentFragment: () => new FakeElement('#fragment'),
  getElementById: (id) => document.body.all().find((node) => node.id === id) || null,
  querySelector: (selector) => document.body.querySelector(selector),
  querySelectorAll: (selector) => document.body.querySelectorAll(selector),
  addEventListener: (type, listener) => {
    (documentListeners[type] = documentListeners[type] || []).push(listener);
  },
  removeEventListener: (type, listener) => {
    const held = documentListeners[type] || [];
    if (held.includes(listener)) held.splice(held.indexOf(listener), 1);
  },
  execCommand: () => false,
};

function tree(node) {
  if (node.nodeType === 3) return node.data;
  const shown = { tag: node.tagName.toLowerCase() };
  for (const name of ['href', 'rel', 'target', 'start', 'scope']) {
    if (node[name] !== undefined) shown[name] = node[name];
  }
  if (node.className) shown.class = node.className;
  if (node.childNodes.length) shown.children = node.childNodes.map(tree);
  return shown;
}

// --- markdown ----------------------------------------------------------------------

function markdown() {
  global.document = document;
  const renderer = require(path.join(PAGE, 'markdown.js'));
  const text = fs.readFileSync(0, 'utf8');
  // A third word, "files", draws it as a document that lists its training's own files.
  console.log(JSON.stringify(tree(renderer.render(text, { files: process.argv[3] === 'files' }))));
}

// --- the page itself ---------------------------------------------------------------

function settle() {
  return new Promise((resolve) => setImmediate(() => setImmediate(() => setImmediate(resolve))));
}

// The kit's phone rules for a filter row: on a phone only the search shows until Filters
// opens the rest; on a desktop there is no Filters button.
let phone = false;

function styledAway(at) {
  if (at.nodeType !== 1) return false;
  const classes = at.classes();
  if (classes.includes('filters-toggle')) return !phone;
  const row = at.parentNode;
  if (!phone || !row || row.nodeType !== 1 || !row.classes().includes('filter-bar')) return false;
  if (row.classes().includes('filters-open')) return false;
  return classes.includes('more-filters') || (classes.includes('field') && !classes.includes('search'));
}

function visible(node) {
  for (let at = node; at; at = at.parentNode) {
    if (at.hidden || styledAway(at) || (at.tagName === 'DETAILS' && !at.open && node !== at
        && !at.children.filter((child) => child.tagName === 'SUMMARY').some((s) => s.contains(node)))) {
      return false;
    }
  }
  return true;
}

function labelOf(node) {
  for (let at = node.parentNode; at; at = at.parentNode) if (at.tagName === 'LABEL') return at;
  if (!node.id) return null;
  return document.body.querySelectorAll('label').find((label) => label.htmlFor === node.id) || null;
}

function name(node) {
  if (node.tagName === 'INPUT' && !node.getAttribute('aria-label')) {
    const label = labelOf(node);
    return label ? (label.textContent || '').trim() : '';
  }
  return (node.getAttribute('aria-label') || node.textContent || '').trim();
}

// A check box, by the words of its label.
function checkbox(label) {
  const all = document.body.querySelectorAll('input').filter((node) => node.type === 'checkbox'
    && visible(node));
  const exact = all.filter((node) => name(node) === label);
  const found = exact.length ? exact : all.filter((node) => name(node).startsWith(label));
  if (!found.length) throw new Error('No check box on the page is labelled "' + label + '".');
  return found[0];
}

// How the screen is laid out, for the layout rules the tests hold every screen to.
const HEADINGS = ['H1', 'H2', 'H3', 'H4', 'H5', 'H6'];

function inside(node, root, className) {
  for (let at = node.parentNode; at && at !== root; at = at.parentNode) {
    if (at.nodeType === 1 && at.classes().includes(className)) return true;
  }
  return false;
}

function layout() {
  const main = document.getElementById('main');
  const sheet = document.getElementById('sheet');
  const actions = document.getElementById('actions');
  const cards = main.querySelectorAll('.card').filter(visible);
  const bar = document.body.querySelectorAll('.selection-bar').filter(visible)[0];
  return {
    // The toolbar's own actions: a menu is its opener, not the items it opens on.
    toolbar: actions.children.map((node) => (node.tagName === 'DETAILS'
      ? node.children.find((child) => child.tagName === 'SUMMARY') : node))
      .filter((node) => node && visible(node)).map((node) => ({
        name: name(node), filled: node.classes().includes('button-filled'),
        quiet: node.classes().includes('button-quiet') })),
    ledes: [main, sheet].filter((part) => visible(part))
      .flatMap((part) => part.querySelectorAll('.lede').filter(visible))
      .map((node) => node.textContent.trim()),
    cardHeadings: cards.map((card) => [...new Set(card.all()
      // A document read in a card keeps its own outline: its headings are not the card's.
      .filter((node) => HEADINGS.includes(node.tagName) && visible(node)
        && !inside(node, card, 'card') && !inside(node, card, 'md'))
      .map((node) => node.tagName.toLowerCase()))].sort()),
    nested: cards.filter((card) => inside(card, main, 'card')).length,
    parts: document.body.querySelectorAll('.card-title, .sheet-part, .selection-count')
      .filter(visible).map((node) => words(node).replace(/\s+/g, ' ').trim()),
    ticked: document.body.querySelectorAll('input')
      .filter((node) => node.type === 'checkbox' && node.checked && visible(node)).map(name),
    bar: bar ? words(bar).replace(/\n+/g, '\n').trim() : '',
  };
}

// A closed list shows the one option chosen in it, not every option it holds.
function words(node) {
  if (node.nodeType === 3) return node.data;
  if (node.hidden || styledAway(node)) return '';
  if (node.tagName === 'SELECT') {
    const options = node.querySelectorAll('option');
    const chosen = options.find((option) => option.value === node.value) || options[0];
    return chosen ? chosen.textContent : '';
  }
  const inline = ['SPAN', 'CODE', 'STRONG', 'EM', 'A', 'BUTTON', 'P', 'LI', 'H1', 'H2', 'H3',
    'TIME', 'TH', 'TD', 'LABEL', 'SUMMARY'];
  return node.childNodes.map(words).join(inline.includes(node.tagName) ? '' : '\n');
}

// The boxes a person can type in, each under the words of its label.
function boxes() {
  const found = [];
  for (const label of document.body.querySelectorAll('label').filter(visible)) {
    const box = label.htmlFor ? document.getElementById(label.htmlFor) : null;
    if (box && visible(box)) found.push([name(label), box]);
  }
  for (const input of document.body.querySelectorAll('input, textarea, select').filter(visible)) {
    const label = input.getAttribute('aria-label');
    if (label && !found.some((entry) => entry[1] === input)) found.push([label, input]);
  }
  return found;
}

function box(label) {
  const all = boxes();
  const exact = all.filter(([words]) => words === label);
  const found = exact.length ? exact : all.filter(([words]) => words.startsWith(label));
  if (!found.length) throw new Error('No box on the page is labelled "' + label + '".');
  return found[0][1];
}

// There are no object URLs here. The page is handed a made-up address for what it fetched,
// and letting go of one is remembered, so a test can see what is held and what was let go.
const objects = {
  made: 0,
  createObjectURL(fetched) {
    this.made += 1;
    kept.set('memory:' + this.made, fetched.from);
    return 'memory:' + this.made;
  },
  revokeObjectURL(address) {
    if (kept.has(address)) report.released.push(kept.get(address));
    kept.delete(address);
  },
};

// What says a picture's place has come into view. Here only a step says so.
class IntersectionObserver {
  constructor(seen) {
    this.seen = seen;
    this.watched = [];
    watchers.push(this);
  }

  observe(node) { this.watched.push(node); }

  unobserve(node) { this.watched = this.watched.filter((other) => other !== node); }

  disconnect() { this.watched = []; }
}

function see(words) {
  for (const watcher of watchers) {
    const found = watcher.watched.filter((node) => document.body.contains(node)
      && visible(node) && name(node).startsWith(words));
    if (found.length) watcher.seen(found.map((target) => ({ target, isIntersecting: true })));
  }
}

// A picture is the page's own when it is shown from memory. Any other is from somewhere else.
// The page's own: a picture it fetched with its key, and the one frame it may make, the
// deck's draft, sandboxed with nothing allowed and opened at its framed address by ticket.
function own(node) {
  if (node.tagName === 'IFRAME') {
    return node.getAttribute('sandbox') === '' && !node.srcdoc
      && /^\/api\/deck-draft\?ticket=[\w-]+$/.test(String(node.src || ''));
  }
  return node.tagName === 'IMG' && kept.has(node.src);
}

function snapshot() {
  const controls = document.body.querySelectorAll('button, a, summary, textarea, input');
  const unnamed = [];
  for (const control of controls) {
    if (control.tagName === 'TEXTAREA' || control.tagName === 'INPUT') {
      if (control.getAttribute('aria-hidden') === 'true') continue;
      const labelled = document.body.querySelectorAll('label')
        .some((label) => label.htmlFor && label.htmlFor === control.id && name(label))
        || Boolean(labelOf(control)?.textContent.trim());
      if (!labelled && !control.getAttribute('aria-label')) unnamed.push(control.tagName);
    } else if (!name(control)) {
      unnamed.push(control.tagName + '.' + control.className);
    }
  }
  const sheet = document.getElementById('sheet');
  const badge = document.getElementById('needs-count');
  return {
    title: document.title,
    heading: document.getElementById('title').textContent,
    tip: document.getElementById('title').title || '',
    text: words(document.body).replace(/\n+/g, '\n'),
    sheetAlerts: sheet.querySelectorAll('[role="alert"]').filter(visible).map((node) => node.textContent),
    buttons: controls.filter((node) => node.tagName !== 'A' && visible(node)).map(name),
    toolbarButtons: document.getElementById('actions').querySelectorAll('button')
      .filter(visible).map(name),
    filled: document.body.querySelectorAll('.button-filled').filter(visible).map(name),
    pressed: document.body.querySelectorAll('.seg-option').filter(visible)
      .filter((node) => node.getAttribute('aria-pressed') === 'true').map(name),
    beads: [...new Set(document.body.querySelectorAll('.bead').map((node) => node.dataset.state))],
    // What a phone reads under a row of beads, where their names have no room.
    captions: document.body.querySelectorAll('.beads-caption').filter(visible)
      .map((node) => node.textContent),
    bareBeads: document.body.querySelectorAll('.bead')
      .filter((node) => !name(node.parentNode)).length,
    unnamed,
    foreign: document.body.querySelectorAll('img, script, iframe, object, embed')
      .filter((node) => !own(node)).length,
    pictures: document.body.querySelectorAll('img').filter((node) => own(node) && visible(node))
      .map((node) => ({ alt: node.alt || '', of: kept.get(node.src) })),
    held: [...kept.values()],
    focus: document.activeElement === document.body ? '(nowhere)'
      : document.activeElement ? (document.activeElement.id || name(document.activeElement)) : '',
    notice: document.getElementById('notice').hidden ? '' : document.getElementById('notice').textContent,
    current: document.body.querySelectorAll('[aria-current]').filter(node => node.getAttribute('aria-current') !== 'step').map(name),
    // The list of the training's parts (StudioShell.parts): each group's heading and its parts,
    // each named as a screen reader hears it, the one shown marked '> '.
    partsList: document.body.querySelectorAll('.parts-group').filter(visible).map((group) => [
      group.querySelector('.parts-group-title').textContent, group.querySelectorAll('.parts-item')
        .map((item) => (item.getAttribute('aria-current') === 'true' ? '> ' : '') + name(item))]),
    partsControl: document.body.querySelectorAll('.parts-toggle').filter(visible).map((node) => [name(node),
      node.getAttribute('aria-expanded')]),
    sheet: sheet.hidden ? '' : words(sheet).replace(/\n+/g, '\n'),
    toasts: document.body.querySelectorAll('.toast').map((node) => node.textContent),
    links: document.body.querySelectorAll('a').filter((node) => visible(node) && node.href)
      .map((node) => ({ name: name(node), href: node.href, rel: node.rel,
        target: node.target })),
    off: controls.filter((node) => visible(node) && node.disabled)
      .map((node) => name(node) || node.id),
    posts: report.requests.filter(request => request.method === 'POST' && request.address !== '/api/intake-draft').length,
    intakePosts: report.requests.filter(request => request.method === 'POST' && request.address === '/api/intake-draft').length,
    deskSummary: document.body.querySelector('.desk-summary') ? words(document.body.querySelector('.desk-summary')) : '',
    intakeText: document.body.querySelector('.intake-body')?.textContent || '',
    intakePressed: document.body.querySelectorAll('.intake-body [aria-pressed="true"]').map(name),
    intakeTicked: document.body.querySelectorAll('.intake-body input').filter(n => n.checked).map(name),
    intakeValues: Object.fromEntries(document.body.querySelectorAll('.intake-body input, .intake-body textarea, .intake-body select').map(node => [node.id || node.dataset.key,node.value])),
    badge: badge.hidden ? '' : badge.textContent,
    fields: Object.fromEntries(boxes().map(([label, held]) => [label, held.value])),
    // What each of the browser's own lists offers, in order, under the words of its label.
    lists: Object.fromEntries(boxes().filter(([, held]) => held.tagName === 'SELECT')
      .map(([label, held]) => [label, held.querySelectorAll('option')
        .map((option) => option.textContent)])),
    // The groups a list puts its entries in, each with its name, where it has any.
    groups: Object.fromEntries(boxes().filter(([, held]) => held.tagName === 'SELECT'
      && held.querySelector('optgroup'))
      .map(([label, held]) => [label, held.children.map((part) => (part.tagName === 'OPTGROUP'
        ? [part.label, part.children.map((option) => option.textContent)]
        : part.textContent))])),
    locked: boxes().filter(([, held]) => held.readOnly).map(([label]) => label),
    invalid: boxes().filter(([, held]) => held.getAttribute('aria-invalid') === 'true')
      .map(([label]) => label),
    trainingChecked: document.body.querySelectorAll('input').filter(visible)
      .filter(node => node.type === 'checkbox' && node.checked
        && /^(level |material |practice |copy |walkthrough$)/.test(node.dataset.key || '')).map(name),
    chosen: document.body.querySelectorAll('.chip').filter(visible)
      .filter((node) => node.getAttribute('aria-pressed') === 'true').map(name),
    working: document.body.querySelectorAll('.working').filter(visible).length,
    sidebar: !document.getElementById('sidebar').hidden,
    inert: document.body.all().filter((node) => node.inert).map((node) => node.id),
    pace: report.paces[report.paces.length - 1] || 0,
    asked: report.requests.length,
    still: followed.filter(([node]) => document.body.contains(node)).map(([, named]) => named),
    ...layout(),
  };
}

// There is no File API here. A chosen file is its name, its size and its bytes, and the one
// way the page reads a file is stood in for: the bytes, in base64, after a few words and a
// comma, handed over a moment later.
function chosen(file) {
  const bytes = Buffer.from(file.bytes || file.text || '');
  return { name: file.name, type: file.type || '', bytes,
    size: file.size === undefined ? bytes.length : file.size };
}

class FileReader {
  readAsDataURL(file) {
    queueMicrotask(() => {
      this.result = 'data:' + (file.type || 'application/octet-stream') + ';base64,'
        + file.bytes.toString('base64');
      if (this.onload) this.onload();
    });
  }
}

// Enter in a box. In a single line of a form it does what a browser does: it clicks the
// form's first submit button, unless that is switched off, and the form is sent. The focus
// stays in the box. In a textarea Enter starts a new line, and nothing is sent.
function enter(held) {
  held.focus();
  if (held.tagName !== 'INPUT') return;
  let form = held.parentNode;
  while (form && form.tagName !== 'FORM') form = form.parentNode;
  const first = form ? form.all().find((node) => node.tagName === 'BUTTON'
    && node.type === 'submit') : null;
  if (!first || first.disabled || first.behind) return;
  const event = { target: first, preventDefault() {} };
  first.dispatch('click', event);
  form.dispatch('submit', event);
}

function control(label, index = 0) {
  const all = document.body.querySelectorAll('button, summary, a').filter(visible);
  const exact = all.filter((node) => name(node) === label);
  const found = exact.length ? exact : all.filter((node) => name(node).startsWith(label));
  if (!found.length) throw new Error('Nothing on the page is named "' + label + '".');
  return found[index];
}

// The page's own shell, read from index.html. It is the one piece of markup there is, it is
// ours, and it is read here only to stand the document up: the scripts never parse any.
function build(shell) {
  const [, bodyAttributes, body] = /<body\b([^>]*)>([\s\S]*)<\/body>/.exec(shell);
  for (const [, key, value] of bodyAttributes.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) {
    document.body.setAttribute(key, value || '');
  }
  const open = [document.body];
  const token = /<!--[\s\S]*?-->|<\/(\w+)>|<(\w+)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*>|([^<]+)/g;
  for (const [, closing, tag, attributes, text] of body.matchAll(token)) {
    const parent = open[open.length - 1];
    if (closing) {
      open.pop();
    } else if (tag) {
      const node = new FakeElement(tag);
      for (const [, key, value] of (attributes || '').matchAll(/([\w-]+)(?:="([^"]*)")?/g)) {
        if (key === 'hidden') node.hidden = true;
        else if (key === 'type') node.type = value;
        else node.setAttribute(key, value || '');
      }
      if (tag === 'noscript') node.hidden = true;
      parent.append(node);
      open.push(node);
    } else if (text && text.trim()) {
      parent.append(new FakeText(text.trim()));
    }
  }
}

// Existing field-focused journeys use the real Back/Next controls to reach an intake
// field. No hidden control is edited and no validation or final Create outline is bypassed.
async function reachIntake(step, strict) {
  if(strict)return;
  const kind=step.click ? 'click' : step.fill !== undefined || step.attach !== undefined
    || step.enter !== undefined || step.select !== undefined ? 'box' : step.tick ? 'tick' : '';
  let label=step.click || step.fill || step.attach || step.enter || step.select || step.tick;
  if((!kind || !label) && step.intakePage === undefined)return;
  const lookup=()=>kind === 'click' ? control(label) : kind === 'tick' ? checkbox(label) : box(label);
  if(step.intakePage === undefined){try{lookup();return;}catch(_){}}
  const body=document.body.querySelector('.intake-body');if(!body)return;
  if(label === 'Cancel'){step.click='Save and close';return;}
  const fieldName=node => node.getAttribute('aria-label') || labelOf(node)?.textContent?.trim() || name(node);
  const candidate=body.all().find(n => ['BUTTON','SUMMARY','INPUT','TEXTAREA','SELECT'].includes(n.tagName)
    && (fieldName(n) === label || fieldName(n).startsWith(label)));
  const target=candidate?.closest('.create-step');
  const destination=step.intakePage !== undefined ? step.intakePage : label === 'Create outline' ? body.children.length-1 : target ? body.children.indexOf(target) : -1;
  if(destination < 0)return;
  for(let tries=0;tries<4;tries++){
    const index=body.children.findIndex(n => !n.hidden);
    if(index === destination){
      // Open the same review rows a person must open to reach their checkboxes.
      const row=candidate?.closest('.training-row');
      if(row && !row.open && !visible(candidate))row.querySelector('summary').click();
      return;
    }
    const direction=document.body.querySelector('[data-key="'+(destination < index ? 'intake-back' : 'continue')+'"]');
    if(!direction || direction.disabled)return;
    direction.click();await settle();
    if(body.children.findIndex(n => !n.hidden) === index){if(label === 'Create outline')step.click='Next';return;}
  }
}

async function app(file) {
  const plan = JSON.parse(fs.readFileSync(file, 'utf8'));
  const answers = plan.answers;
  const timers = [];
  const storage = { ...(plan.storage || {}) };
  report.storage = storage;
  phone = Boolean(plan.narrow);
  build(fs.readFileSync(path.join(PAGE, 'index.html'), 'utf8'));
  // A browser with view transitions draws the next screen after the current task.
  if (plan.transitions) {
    document.startViewTransition = (update) => {
      const done = new Promise((resolve) => setImmediate(() => { update(); resolve(); }));
      return { ready: done, finished: done, updateCallbackDone: done };
    };
  }

  class Notification {
    constructor(title, options) {
      report.notifications.push({ title, body: options && options.body });
      this.onclick = null;
      shown.push(this);
    }

    close() {
      report.notifications[shown.indexOf(this)].closed = true;
    }

    static requestPermission() {
      Notification.permission = 'granted';
      return Promise.resolve('granted');
    }
  }
  Notification.permission = plan.notifications || 'default';

  const window = {
    document,
    TextEncoder,
    // Every question is asked in place (Drafting.confirmInPlace): a blocking dialog fails.
    confirm(message) {
      throw new Error('A blocking window.confirm() was used: ' + message);
    },
    localStorage: {
      get length() { return Object.keys(storage).length; },
      key: index => Object.keys(storage)[index] ?? null,
      getItem: key => storage[key] || null,
      setItem: (key, value) => { if (plan.storageFails) throw new Error('Storage full.'); storage[key] = String(value); },
      removeItem: key => { delete storage[key]; },
    },
    // A plan with {session} gives the tab's memory what an earlier visit kept in it.
    ...(plan.session ? { sessionStorage: {
      getItem: key => (key in plan.session ? plan.session[key] : null),
      setItem: (key, value) => { plan.session[key] = String(value); },
      removeItem: key => { delete plan.session[key]; },
    } } : {}),
    Notification,
    // A plan with {at: {protocol, hostname, port}} says where the page was served from.
    location: { ...(plan.at || {}), hash: plan.hash === undefined ? '#token=the-test-key' : plan.hash,
      reload() { report.reloads += 1; } },
    history: {
      state: plan.state || null,
      // A plan with {earlier: [states]} has been there before: Back goes to them in turn.
      earlier: (plan.earlier || []).slice(),
      pushState(state) {
        this.earlier.push(this.state);
        this.state = state;
      },
      // A new address is kept in the report (`address`) and its fragment becomes the page's.
      replaceState(state, title, url) {
        this.state = state;
        if (typeof url === 'string') {
          report.address = url;
          const at = url.indexOf('#');
          window.location.hash = at < 0 ? '' : url.slice(at);
        }
      },
      // The browser's own way back: the state before this one, announced to the page.
      back() {
        if (!this.earlier.length) return;
        this.state = this.earlier.pop();
        for (const listener of windowListeners.popstate || []) listener({ state: this.state });
      },
      // Several entries back at once (go(-n)), announced to the page once, as a browser does.
      go(steps) {
        if (!(steps < 0) || !this.earlier.length) return;
        for (let left = -steps; left > 0 && this.earlier.length; left -= 1) this.state = this.earlier.pop();
        for (const listener of windowListeners.popstate || []) listener({ state: this.state });
      },
    },
    navigator: { clipboard: { writeText: () => Promise.resolve() } },
    FileReader,
    addEventListener: (type, listener) => {
      (windowListeners[type] = windowListeners[type] || []).push(listener);
    },
    scrollTo() {},
    focus() {},
    // A plan with {narrow: true} is a phone: the page's width queries match.
    matchMedia: (query) => ({ matches: Boolean(plan.narrow) && /max-width/.test(query) }),
    setTimeout: (callback, delay) => {
      if ((callback.name === 'refresh' || /refresh\(true\)/.test(String(callback)))) report.paces.push(delay);
      return timers.push(callback);
    },
    clearTimeout() {},
    URLSearchParams,
    URL: objects,
    ...(plan.unwatched ? {} : { IntersectionObserver }),
    console,
    fetch: async (address, options) => {
      const method = (options && options.method) || 'GET';
      const key = method + ' ' + address.split('?')[0];
      // Older page scenarios describe authoritative responses, not idle probes.
      // Keep those reads live; scenarios testing probes can supply their own signal.
      if (key === 'GET /api/updates' && !answers[key]) {
        return {ok: true, status: 200,
          json: async () => ({revision: 'scripted-active', complete: true, active: true})};
      }
      report.requests.push({ method, address, keepalive: !!options?.keepalive, headers: (options && options.headers) || {},
        body: options && options.body ? JSON.parse(options.body) : null });
      // An answer can be kept for one address, query and all, or for every query of it.
      const held = answers[method + ' ' + address] || answers[key];
      if (!held && address.split('?')[0] === '/api/intake-draft') {
        plan.intake ||= {revision:0,draft:null};
        const sent=options?.body ? JSON.parse(options.body) : {action:'read'};
        if(sent.action !== 'read')plan.intake={revision:plan.intake.revision+1,
          draft:sent.action === 'discard' ? null : {...(plan.intake.draft || {}),...sent.patch}};
        return {ok:true,status:200,json:async () => JSON.parse(JSON.stringify(plan.intake))};
      }
      if (!held) return { ok: false, status: 404, json: async () => ({ error: 'No answer for ' + key }) };
      const answer = held.length > 1 ? held.shift() : held[0];
      if (answer.pending) return new Promise(() => {});
      if (answer.picture === undefined) {
        return { ok: answer.status === 200, status: answer.status, json: async () => answer.body };
      }
      // A picture is answered as bytes: what the page is handed says what kind they are, how
      // many there are, and which request they answer.
      // Its headers, as the server sent them, are read by name in any case.
      const sent = Object.fromEntries(Object.entries(answer.headers || {})
        .map(([name, value]) => [name.toLowerCase(), value]));
      return { ok: true, status: 200, json: async () => { throw new Error('Not JSON.'); },
        headers: { get: (name) => sent[String(name).toLowerCase()] ?? null },
        blob: async () => ({ type: answer.type || 'image/png',
          size: Buffer.from(answer.picture, 'base64').length, from: address }) };
    },
  };
  window.window = window;
  window.navigator.clipboard.writeText = () => Promise.resolve();
  const context = vm.createContext(window);
  context.navigator = window.navigator;
  // The desk base is the shared core's, served beside the page: the parts app.js draws and
  // speaks with, loaded before it as index.html loads it.
  const base = path.join(PAGE, '..', 'studio_core', 'deck_web', 'desk-base.js');
  vm.runInContext(fs.readFileSync(base, 'utf8'), context, { filename: 'desk-base.js' });
  // The deck panels are the shared core's, served beside the page.
  const panels = path.join(PAGE, '..', 'studio_core', 'deck_web', 'deck-panels.js');
  vm.runInContext(fs.readFileSync(panels, 'utf8'), context, { filename: 'deck-panels.js' });
  const lists = path.join(PAGE, '..', 'studio_core', 'deck_web', 'lists.js');
  vm.runInContext(fs.readFileSync(lists, 'utf8'), context, { filename: 'lists.js' });
  // The Document Library's sheet is the shared core's, checked on its own by the
  // repository's tests/library_page_check.js. A plan with {library: picks} stands in for it:
  // Add from library hands the page those picks as Use selected does, and the report says
  // which studio asked and where focus went afterwards.
  if (plan.library) {
    window.StudioLibrary = { pick: async (adapter) => {
      report.library = [...(report.library || []), { studio: adapter.studio, max: adapter.max }];
      await adapter.use(plan.library);
      const back = adapter.refocus && adapter.refocus();
      if (back) back.focus();
      report.library[report.library.length - 1].refocus = back ? back.dataset.key : null;
      return true;
    } };
  }
  // The list of a project's parts is the shell kit's own (StudioShell.parts), checked on its
  // own by the repository's tests/shell_page_check.js. It is loaded here by itself, drawing
  // on this page's document, so every plan's desk lists its parts as a browser shows them.
  const kit = vm.createContext({ document: { createElement: (tag) => document.createElement(tag),
    get activeElement() { return document.activeElement; }, get body() { return document.body; },
    querySelector: (selector) => document.querySelector(selector),
    querySelectorAll: (selector) => document.querySelectorAll(selector),
    documentElement: { style: {} }, readyState: 'loading', addEventListener() {} },
  navigator: { platform: '' }, location: { hash: '', protocol: '', hostname: '', port: '' },
  // The kit's way back (StudioShell.suite) keeps its key in this page's own tab memory; a
  // page with none has none here either, as in a browser that refuses it.
  get sessionStorage() {
    if (window.sessionStorage) return window.sessionStorage;
    throw new ReferenceError('sessionStorage is not defined');
  },
  URLSearchParams });
  vm.runInContext(fs.readFileSync(path.join(PAGE, '..', 'studio_core', 'deck_web', 'shell.js'), 'utf8')
    + '\nthis.StudioShell = StudioShell;', kit, { filename: 'shell.js' });
  window.StudioShell = { parts: kit.StudioShell.parts, suite: kit.StudioShell.suite, connect() {}, commands() {} };
  // The rest of the shell kit is the shared core's too, checked on its own by the repository's
  // tests/shell_page_check.js. A plan with {shell: true} stands it in: it keeps the lists the
  // page hands Search and jump, for a {command: a title} step to choose from, and the report
  // says which workbench parts the desk asked it for (`shell`) and what was listed
  // (`commands`: group, title and hint).
  const commandLists = [];
  const shellAsked = [];
  if (plan.shell) {
    const part = (tag, className, key) => {
      const node = document.createElement(tag);
      node.className = className;
      if (key) node.dataset.key = key;
      return node;
    };
    window.StudioShell = {
      parts: kit.StudioShell.parts,
      suite: kit.StudioShell.suite,
      connect() {},
      // Continue in another studio: Marketing Studio's link when a plan names its home
      // (`continueHome`), as the shell gives it when Marketing Studio opened the page; else null.
      continueLink(doc) {
        const id = doc && (doc.id || doc.document);
        return plan.continueHome && id && Number.isInteger(doc.revision)
          ? plan.continueHome + '/#token=home-key&continue=' + id + '@' + doc.revision : null;
      },
      commands(provide) { if (typeof provide === 'function') commandLists.push(provide); },
      track(stages, label) {
        const line = part('ol', 'track');
        line.setAttribute('aria-label', label || 'Progress');
        for (const stage of stages || []) {
          const item = part('li', 'track-stage');
          item.dataset.state = stage.state;
          item.append(stage.label);
          line.append(item);
        }
        return line;
      },
      arc(spec, label) {
        const line = part('ol', 'track track-arc', 'workbench-arc');
        line.dataset.zone = 'rail';
        line.dataset.live = String(Boolean(spec.note && !spec.yours && !spec.finished));
        line.setAttribute('aria-label', label);
        shellAsked.push(['arc', label, { at: spec.at, yours: Boolean(spec.yours),
          finished: Boolean(spec.finished), note: spec.note || '' }, line]);
        return line;
      },
      pulse(state) {
        shellAsked.push(['pulse', state]);
        const node = part('div', 'workbench-pulse');
        node.setAttribute('aria-hidden', 'true');
        node.dataset.state = state;
        node.dataset.zone = 'top';
        return node;
      },
      move(spec) {
        shellAsked.push(spec.working
          ? ['move', spec.title, Boolean(spec.calm), true]
          : ['move', spec.title, Boolean(spec.calm)]);
        const card = part('section', 'move-card'
          + (spec.working ? ' move-card-working' : spec.calm ? ' move-card-calm' : ''), 'workbench-move');
        card.dataset.zone = 'rail';
        if (!spec.calm) {
          card.setAttribute('aria-label', spec.working ? 'Working' : 'Your move');
          const label = part('p', 'move-label');
          label.append(spec.working ? 'Working' : 'Your move');
          card.append(label);
        }
        const title = part('h2', 'move-title');
        title.append(spec.title);
        card.append(title);
        if (spec.text) {
          const said = part('p', spec.calm ? 'quiet' : '');
          said.append(spec.text);
          card.append(said);
        }
        return card;
      },
    };
  }
  // The shared desk kit before app.js, and the training desk, built on both, after it. The
  // shared activity lines (activity.js) come first, as index.html loads them; a plan with
  // {activity: false} leaves them out, as a page without them would be. A plan with
  // {research: true} loads the shared research panel (research.js) too.
  for (const script of [...(plan.activity === false ? [] : ['activity.js']),
    ...(plan.research ? ['research.js'] : []), 'markdown.js', 'drafting.js', 'app.js',
    'lessons.js', 'drafts.js']) {
    vm.runInContext(fs.readFileSync(path.join(PAGE, script), 'utf8'), context, { filename: script });
  }
  await settle();
  const shots = {};
  for (const step of plan.steps) {
    try {
      await reachIntake(step, plan.strictIntake);
      if (step.storageUpdate) Object.assign(storage, step.storageUpdate);
      if (step.storageReplace) {
        for (const key of Object.keys(storage)) delete storage[key];
        Object.assign(storage, step.storageReplace);
      }
      if (step.captureStorage) {
        report.storageSnapshots = report.storageSnapshots || {};
        report.storageSnapshots[step.captureStorage] = { ...storage };
      }
      if(step.disclose){const d=document.body.querySelector('[data-key="'+step.disclose+'"]');if(d && !d.open)d.querySelector('summary').click();}
      if (step.snapshot) {
        shots[step.snapshot] = snapshot();
        // What the browser keeps with the screen now, and how many entries lie behind it.
        shots[step.snapshot].history = { state: window.history.state, behind: window.history.earlier.length };
      }
      if (step.click) control(step.click, step.index || 0).click();
      // {edit: a material's Edit control}: open it for editing unless it is open already, as
      // it is while it holds recovered or unsaved text.
      if (step.edit) {
        const open = document.body.querySelectorAll('button').filter(visible)
          .find((node) => name(node) === step.edit);
        if (open) open.click();
      }
      if (step.type !== undefined) {
        const held = document.getElementById('note-text');
        held.value = step.type;
        held.dispatch('input', { target: held });
      }
      if (step.select !== undefined) {
        const held = box(step.select);
        held.selectionStart = step.start; held.selectionEnd = step.end;
        held.dispatch('select', { target: held });
      }
      if (step.enter !== undefined) enter(box(step.enter));
      if (step.notification !== undefined) shown[step.notification].onclick({});
      if (step.fill !== undefined) {
        const held = box(step.fill);
        held.focus();
        held.value = step.value;
        held.dispatch('input', { target: held });
        if (!step.stay) held.dispatch('change', { target: held });
      }
      if (step.attach !== undefined) {
        const held = box(step.attach);
        held.focus();
        held.files = step.files.map(chosen);
        held.dispatch('change', { target: held });
      }
      if (step.see !== undefined) see(step.see);
      // The browser's own Back.
      if (step.back) window.history.back();
      if (step.poll) await timers.filter((timer) => (timer.name === 'refresh' || /refresh\(true\)/.test(String(timer)))).pop()();
      if (step.timer) {
        const tick = timers.filter((timer) => timer && (timer.name === step.timer
          || step.timer === 'save' && /k.save\(held, part\)/.test(String(timer)))).pop()();
        if (!step.background) await tick;
      }
      // The page's own refresh, with the window brought to the front while it is under way.
      if (step.focusDuringPoll) {
        const going = timers.filter((timer) => (timer.name === 'refresh' || /refresh\(true\)/.test(String(timer)))).pop()();
        for (const listener of windowListeners.focus || []) listener({});
        await going;
      }
      if (step.polls) {
        const refresh = timers.filter((timer) => (timer.name === 'refresh' || /refresh\(true\)/.test(String(timer)))).pop();
        await Promise.all(Array.from({ length: step.polls }, () => refresh()));
      }
      if (step.beforeunload) {
        const event = { preventDefault: () => { report.closePrevented = true; } };
        for (const listener of windowListeners.beforeunload || []) listener(event);
      }
      if (step.pagehide) {
        for (const listener of windowListeners.pagehide || []) listener({});
      }
      if (step.hidden !== undefined) {
        document.hidden = step.hidden;
        for (const listener of [...(documentListeners.visibilitychange || [])]) listener({});
      }
      if (step.tick !== undefined) {
        const held = checkbox(step.tick);
        if (!held.disabled && !held.behind) {
          held.focus();
          held.checked = !held.checked;
          held.indeterminate = false;
          held.dispatch('change', { target: held, currentTarget: held });
        }
      }
      if (step.hold !== undefined) followed.push([control(step.hold), step.hold]);
      // {holdBox: a box's label} follows that very box, as {hold} follows a control.
      if (step.holdBox !== undefined) followed.push([box(step.holdBox), step.holdBox]);
      // {compose: a box's label} begins a word with an input method in that box, and
      // {composed: true} ends it, each said as a browser says it, to the whole document.
      if (step.compose !== undefined) {
        composing = box(step.compose);
        composing.focus();
        for (const listener of [...(documentListeners.compositionstart || [])]) {
          listener({ target: composing });
        }
      }
      if (step.composed) {
        for (const listener of [...(documentListeners.compositionend || [])]) {
          listener({ target: composing });
        }
      }
      if (step.command !== undefined) {
        const listed = commandLists.flatMap((provide) => provide() || []);
        report.commands = listed.map((one) => [one.group || '', one.title, one.hint || '']);
        const chosen = listed.find((one) => one.title === step.command);
        if (!chosen) throw new Error('Search and jump lists no ' + step.command);
        chosen.run();
      }
      if (step.pressFocused) {
        const event = { key: step.pressFocused, preventDefault() {}, stopPropagation() {} };
        document.activeElement.dispatch('keydown', event);
        // A keydown can move focus. The browser releases the key on the new control.
        document.activeElement.dispatch('keyup', event);
      }
      if (step.key) for (const listener of documentListeners.keydown || []) listener({ key: step.key });
    } catch (failure) {
      report.errors.push(String(failure && failure.stack ? failure.stack : failure));
    }
    await settle();
  }
  if (plan.shell) {
    report.shell = shellAsked.map((one) => one[0] === 'arc'
      ? ['arc', one[1], { ...one[2], live: one[3].dataset.live }] : one);
  }
  // The way back to Marketing Studio as the page left it: shown or not, and where it goes.
  const wayBack = document.getElementById('go-suite');
  report.wayBack = wayBack ? { hidden: Boolean(wayBack.hidden), href: wayBack.href || wayBack.getAttribute('href'),
    target: wayBack.getAttribute('target') } : null;
  console.log(JSON.stringify({ ...report, snapshots: shots }));
}

process.on('unhandledRejection', (failure) => {
  report.errors.push('Unhandled: ' + String(failure && failure.stack ? failure.stack : failure));
});

const [mode, file] = process.argv.slice(2);
if (mode === 'markdown') markdown();
else app(file).catch((failure) => {
  console.log(JSON.stringify({ ...report, errors: [...report.errors, String(failure.stack)] }));
});
