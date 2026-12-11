/* Infographic Studio's page script does only the work each moment needs (#564): its real
 * functions, cut from runner/web/app.js, over a disposable stand-in page. No browser, server,
 * provider or studio state.
 *
 *   node speed_check.js
 *
 * It checks that typing in Edit words neither writes this tab's storage nor makes the Element
 * list again on every keystroke, that Save words draws the infographic once, that the
 * one-second tick moves only the elapsed clock, and that only work the server follows in
 * Activity is asked after while its request is open. The last line it prints is the list of
 * verbs it asks after, as JSON, for test_page_speed.py to hold against the server's own list.
 */
'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');

class Element {
  constructor(tag = 'div') {
    this.tagName = tag.toUpperCase(); this.nodeType = 1; this.children = []; this.parent = null; this.dataset = {};
    this.attributes = {}; this.listeners = {}; this.className = ''; this._text = ''; this.style = {};
    this.hidden = false; this.disabled = false; this.value = ''; this.id = ''; this.rebuilt = 0;
  }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
  set textContent(value) { this.children = []; this._text = String(value); }
  get classList() { const node = this; return { add: c => { node.className = (node.className + ' ' + c).trim(); } }; }
  append(...nodes) { for (const n of nodes) { if (n.parent) n.remove(); n.parent = this; this.children.push(n); } }
  replaceChildren(...nodes) { this.rebuilt++; for (const c of this.children) c.parent = null; this.children = []; this._text = ''; this.append(...nodes); }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this); this.parent = null; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k] ?? null; }
  addEventListener(kind, fn) { (this.listeners[kind] ||= []).push(fn); }
  fire(kind) { for (const fn of this.listeners[kind] || []) fn({ target: this, currentTarget: this }); }
  focus() { document.activeElement = this; }
  matches(selector) {
    return selector.split(',').some(one => {
      const parts = one.trim().match(/^[a-z0-9]+|[.#][\w-]+|\[[^\]]+\]/gi) || [];
      return parts.every(part => part[0] === '.' ? this.className.split(' ').includes(part.slice(1))
        : part[0] === '#' ? this.id === part.slice(1)
        : part[0] === '[' ? this.dataset[part.slice(6, -1).replace(/-(\w)/g, (_, c) => c.toUpperCase())] !== undefined
        : this.tagName === part.toUpperCase());
    });
  }
  querySelectorAll(selector) { const found = [], walk = node => { for (const c of node.children) { if (c.matches(selector)) found.push(c); walk(c); } }; walk(this); return found; }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}
const body = new Element('body');
const document = { body, hidden: false, activeElement: null, createElement: tag => new Element(tag),
  createTextNode: text => { const t = new Element('#text'); t._text = text; return t; },
  addEventListener() {}, removeEventListener() {},
  querySelectorAll: selector => body.querySelectorAll(selector), querySelector: selector => body.querySelector(selector) };

// Timers run only when a check says, so it can see each one waiting.
const timers = new Map(); let timerId = 0;
const later = repeat => (fn, ms) => { const id = ++timerId; timers.set(id, { fn, ms, repeat }); return id; };
const stop = id => { timers.delete(id); };
const waiting = ms => [...timers.values()].filter(t => t.ms === ms).length;
function run(ms) { for (const [id, t] of [...timers.entries()]) if (t.ms === ms) { if (!t.repeat) timers.delete(id); t.fn(); } }
async function settle() { for (let i = 0; i < 40; i++) await Promise.resolve(); }

// One function, as written in the page's script: from `function name(` to its closing brace.
function cut(source, name) {
  const start = source.search(new RegExp('(async )?function ' + name + '\\s*\\('));
  assert.ok(start >= 0, name + ' is in the script');
  let depth = 0;
  const at = start + /\)\s*\{/.exec(source.slice(start)).index;
  for (let i = source.indexOf('{', at); i < source.length; i++) {
    if (source[i] === '{') depth++;
    else if (source[i] === '}' && --depth === 0) return source.slice(start, i + 1);
  }
  throw Error('Unbalanced ' + name);
}
// One statement the page's script runs at its top level, by how it starts.
function line(source, start) { const at = source.indexOf(start); assert.ok(at >= 0, start + ' is in the script'); return source.slice(at, source.indexOf('\n', at)); }

const root = path.join(__dirname, '..', '..');
const source = fs.readFileSync(path.join(root, 'runner/web/app.js'), 'utf8');
const stored = [], pageListeners = {};
const sessionStorage = { setItem: (k, v) => stored.push([k, v]), getItem: () => null, removeItem() {} };
const page = vm.createContext({ document, console, JSON, Object, Array, String, Number, Math, Date, Promise, Error, Set, Map,
  sessionStorage, setTimeout: later(false), clearTimeout: stop, setInterval: later(true), clearInterval: stop,
  requestAnimationFrame: fn => fn(), scrollTo() {}, scrollY: 0,
  addEventListener: (kind, fn) => { (pageListeners[kind] ||= []).push(fn); } });
page.window = page;
vm.runInContext(fs.readFileSync(path.join(root, 'runner/web/drafting.js'), 'utf8') + '\nthis.Drafting = Drafting;', page);
vm.runInContext('const {make, add} = Drafting; let fieldNumber = 0;', page);
const byId = id => (id && (body.id === id ? body : body.querySelectorAll('*').find(n => n.id === id))) || null;
Element.prototype.querySelectorAll = function (selector) {
  if (selector === '*') { const all = [], walk = n => { for (const c of n.children) { all.push(c); walk(c); } }; walk(this); return all; }
  const found = [], walk = node => { for (const c of node.children) { if (c.matches(selector)) found.push(c); walk(c); } }; walk(this); return found;
};
page.$ = byId;
page.detail = (title, ...parts) => { const node = new Element('details'); node.append(...parts.filter(Boolean)); return node; };

// --- Edit words: typing keeps its words a moment later, and the list only when it changes ---
for (const name of ['button', 'field', 'keepBenchSoon', 'keepBench', 'inspector', 'saveWords', 'restoreBench']) vm.runInContext(cut(source, name), page);
for (const start of ['let bench={', 'let benchStore=', 'let benchShown=', 'let benchTimer=', "window.addEventListener('pagehide',()=>{if(benchTimer)"]) vm.runInContext(line(source, start), page);

const elements = [{ id: 'title', label: 'Title', text: 'Synthetic title', location: 'Top', bounds: [0, 0, 1, 0.1] },
  { id: 'note', label: 'Note', text: 'Synthetic note', location: 'Foot', bounds: [0, 0.9, 1, 0.1] }];
let renders = 0, answer = null;
page.held = { project: { id: 'one', revision: 1, brief: { title: 'Synthetic' } }, elements, page_revision: 1, deliveries: [{ current: true }] };
page.lastError = '';
page.here = () => true;
page.renderProject = () => {
  renders++;
  const panel = vm.runInContext('inspector(held.project, held.elements, null, make("div"))', page);
  body.replaceChildren(panel);
  vm.runInContext('restoreBench()', page);
};
page.action = async (verb, values) => {
  assert.equal(verb, 'edit-text');
  // As the real action does: the answer, then the infographic read again and drawn once.
  if (answer.ok) page.held = { ...page.held, project: { id: 'one', revision: 2, brief: { title: 'Synthetic' } }, page_revision: 2,
    elements: elements.map(e => e.id === values.element_id ? { ...e, text: values.text } : e) };
  else page.lastError = 'Synthetic refusal.';
  page.renderProject();
  return answer.ok ? { revision: 2 } : undefined;
};
vm.runInContext("bench={project:'one',element:'title',drafts:{},saved:null,failed:'',unchanged:false,focus:false,scroll:null}", page);
page.renderProject(); renders = 0;
const words = () => byId('ig-words'), list = () => byId('ig-element'), said = () => byId('ig-save-state').textContent;
const madeBefore = list().rebuilt;
for (const typed of ['S', 'Sy', 'Syn', 'Synt', 'Synth']) { words().value = typed; words().fire('input'); }
assert.equal(stored.length, 0, 'no keystroke writes this tab’s storage');
assert.equal(list().rebuilt - madeBefore, 1, 'the Element list is made again once, when Title became unsaved, not per keystroke');
assert.deepEqual(list().children.map(o => o.textContent), ['Title (unsaved)', 'Note']);
assert.equal(waiting(300), 1, 'one save waits, a moment after the last key');
run(300);
assert.equal(stored.length, 1, 'the words are kept once typing pauses');
assert.deepEqual(JSON.parse(stored[0][1]).drafts, { one: { title: 'Synth' } });
// Leaving the field keeps them at once; so does the page being hidden or left.
words().value = 'Synthe'; words().fire('input'); words().fire('blur');
assert.equal(stored.length, 2); assert.equal(waiting(300), 0, 'nothing is left waiting');
words().value = 'Synthes'; words().fire('input');
for (const fn of pageListeners.pagehide) fn();
assert.equal(stored.length, 3); assert.equal(JSON.parse(stored[2][1]).drafts.one.title, 'Synthes');
// Typing back to the saved words makes the list again, once, without "(unsaved)".
const madeNow = list().rebuilt;
words().value = 'Synthetic title'; words().fire('input'); words().value = 'Synthetic title'; words().fire('input');
assert.equal(list().rebuilt - madeNow, 1);
assert.deepEqual(list().children.map(o => o.textContent), ['Title', 'Note']);

// --- Save words: the action draws the infographic once, and the editor says the outcome ---
(async () => {
  words().value = 'Synthetic new title'; words().fire('input');
  answer = { ok: true }; renders = 0;
  await vm.runInContext('saveWords()', page); await settle();
  assert.equal(renders, 1, 'a saved edit draws the infographic once');
  assert.match(said(), /^Saved Title as revision 2\./);
  assert.equal(words().value, 'Synthetic new title');
  assert.deepEqual(list().children.map(o => o.textContent), ['Title', 'Note']);
  assert.equal(document.activeElement, words(), 'the focus returns to the words');
  // A refused save is drawn once too, keeping the words and saying why.
  words().value = 'Refused words'; words().fire('input');
  answer = { ok: false }; renders = 0;
  await vm.runInContext('saveWords()', page); await settle();
  assert.equal(renders, 1, 'a refused edit draws the infographic once');
  assert.equal(said(), 'Synthetic refusal. Your words are kept here.');
  assert.equal(words().value, 'Refused words');
  assert.deepEqual(list().children.map(o => o.textContent), ['Title (unsaved)', 'Note']);
  // Unchanged words still say so after one drawing.
  words().value = 'Synthetic new title'; words().fire('input'); renders = 0;
  await vm.runInContext('saveWords()', page);
  assert.equal(renders, 1); assert.match(said(), /^Nothing changed/);

  // --- The one-second tick moves only the elapsed clock ---
  let paints = 0, guards = 0;
  page.paintWork = () => { paints++; };
  page.guard = () => { guards++; };
  for (const name of ['shownWork', 'elapsedWords', 'tickWork', 'beginWork', 'endWork', 'lockArrivals']) vm.runInContext(cut(source, name), page);
  vm.runInContext("const running=new Map(); let reading=null, workTimer=null; const WAITING='';", page);
  const band = new Element('section'); band.dataset.workStatus = '';
  const clock = new Element('span'); clock.dataset.workClock = ''; band.append(clock);
  const other = new Element('p'); other.textContent = 'Kept words'; band.append(other);
  body.replaceChildren(band);
  const realNow = Date.now; let now = 1_000_000; Date.now = () => now;
  const owner = vm.runInContext("beginWork('Rendering the preview', 0, 'one')", page);
  assert.equal(paints, 1, 'beginning work draws it once');
  assert.equal(waiting(1000), 1, 'one clock');
  for (let s = 1; s <= 3; s++) { now += 1000; run(1000); }
  assert.equal(paints, 1, 'the tick draws nothing else');
  assert.equal(guards, 0, 'the tick looks for no controls');
  assert.equal(clock.textContent, '0:03 elapsed');
  assert.equal(other.textContent, 'Kept words');
  // Controls that arrive while the work runs are locked as they arrive; text alone is not looked at.
  vm.runInContext('lockArrivals', page)([{ addedNodes: [document.createTextNode('0:04 elapsed')] }]);
  assert.equal(guards, 0);
  vm.runInContext('lockArrivals', page)([{ addedNodes: [new Element('button')] }]);
  assert.equal(guards, 1);
  vm.runInContext('endWork', page)(owner);
  assert.equal(waiting(1000), 0, 'the clock stops with the work');
  vm.runInContext('lockArrivals', page)([{ addedNodes: [new Element('button')] }]);
  assert.equal(guards, 1, 'nothing is locked once the work ended');
  Date.now = realNow;

  // --- Only followed work is asked after while its request is open ---
  for (const name of ['followed', 'action']) vm.runInContext(cut(source, name), page);
  vm.runInContext(line(source, 'const workLabels = {'), page);
  for (const extra of source.match(/^workLabels\['[a-z-]+'\]=.*$/gm)) vm.runInContext(extra, page);
  const asked = [];
  let release = null;
  page.request = (route, data) => { asked.push(data ? data.action : route); return data ? new Promise(resolve => { release = resolve; }) : Promise.resolve({ activity: null }); };
  Object.assign(page, { error() {}, toast() {}, closeSheet() {}, openProject: async () => {}, lockControls: () => () => {},
    finished: () => '', progressNotice() {}, connectionUncertain() {}, elsewhere() {}, recoveredNotice() {}, recoverySheet() {},
    recoverActivity: async () => ({ state: 'complete', result: {} }), here: () => true });
  page.held = { project: { id: 'one', revision: 2, brief: { title: 'Synthetic' } } };
  const polls = async (verb, reply) => {
    const going = vm.runInContext('action', page)(verb, {});
    await settle();
    const set = [...timers.values()].filter(t => t.ms === 2000).length;
    release(reply); await going; await settle();
    assert.equal(waiting(2000), 0, verb + ' leaves no poll behind');
    return set;
  };
  const followedVerbs = Object.keys(vm.runInContext('workLabels', page));
  for (const verb of ['edit-text', 'select', 'keep-stale', 'layout', 'check', 'restore', 'image-cancel'])
    assert.equal(await polls(verb, { result: { revision: 3 } }), 0, verb + ' answers in its request: no Activity poll');
  for (const verb of ['preview', 'visual-layout', 'image-recover'])
    assert.equal(await polls(verb, { result: { revision: 3 } }), 1, verb + ' runs in its request with Activity: polled');
  for (const verb of ['build', 'suggest', 'export', 'approve'])
    assert.equal(await polls(verb, { job: { stoppable: true } }), 1, verb + ' is background work: polled until it answers');
  console.log(JSON.stringify(followedVerbs.sort()));
})().catch(failure => { console.error(failure); process.exit(1); });
