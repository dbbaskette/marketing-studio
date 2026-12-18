// The training desk: a new training's start in three numbered steps, and one desk per
// training started there. The desk shows the start's progress band, what needs the person,
// the level and material tabs, one section or slide at a time, Research & sources,
// and Mark this level ready. It reads GET /api/drafts (runner/drafts.py `view`) and sends
// the person's decisions to /api/drafts/*, each answered with the desk again.
//
// It is loaded after app.js and draws with app.js's own parts (make, add, button, capsule,
// card, segmented, openSheet and the rest), so nothing here is a second copy of how the page
// makes a box, a button or a request. The shared desk kit (ui-kit/drafting.js) is bound to
// this page in deskKit. Every value from the server is set as text: nothing here writes
// markup.
'use strict';

const DESK_WORDS = {
  lede: 'Read and edit a material. Mark it ready when it is right.',
  // What each card is called, by the kind of material it holds.
  kinds: { blueprint: 'Plan', document: 'Guide', brief: 'Brief', deck: 'Deck',
    scenario: 'Practice', yoodli: 'Yoodli' },
  // The shape beside a card's state; its words are the card's own sentence.
  beads: { writing: 'current', queued: 'none', decide: 'review', draft: 'none', ready: 'done',
    held: 'late', needs: 'late', 'left-out': 'out' },
  // A material tab's state, as the runner's one standing names it (runner/drafts.py).
  tabs: { writing: 'Writing', queued: 'Queued', decide: 'Needs your text approval',
    needs: 'Needs attention', held: 'Needs updating', ready: 'Ready', draft: 'Draft' },
  noResearch: 'The research is not written yet. It opens here when it is.',
  kept: 'Your documents stay on this computer and are never shared with your team. Passages '
    + 'quoted from them appear in the research report, which is shared.',
  documentsHint: 'Optional. Research reads them first, and starts once they are all added. '
    + 'You can choose several at once.',
  // Add a source, once research has run: what is chosen waits for Update the research.
  sourceHint: 'They wait, unread, until you choose Update the research. You can choose '
    + 'several at once.',
};
// The sheets the desk opens over itself: a level's downloads, its Google Docs, and one the
// shared kit asks for.
const DESK_SHEETS = ['desk-delivery', 'desk-download', 'desk-copies', 'desk-kit'];
// The files the runner reads as documents (runner/documents.py).
const DESK_TYPES = ['.txt', '.md', '.html', '.htm', '.docx', '.pdf'];
// The desk's routes, as the shared kit names them: `view` is one card with its parts (the
// whole desk is `drafts`). Note, revise, selection and the rest are served once their jobs
// and Finishing come.
const DESK_ROUTES = { view: 'drafts/card', save: 'drafts/save', versions: 'drafts/versions',
  restore: 'drafts/restore', note: 'drafts/note', revise: 'drafts/revise',
  selection: 'drafts/selection', stop: 'drafts/stop', retry: 'drafts/retry',
  finish: 'drafts/finish', apply: 'drafts/apply', skip: 'drafts/skip',
  proofread: 'drafts/proofread' };

// What this page holds of each desk, by the training's folder: the desk as last read, the
// level shown, whether a phone shows Sources, what the last decision said, and documents the
// start could not add. It outlives a screen change, so a start's documents are still known
// on the desk it opens.
const DESK = { held: {}, kitSheet: [] };

function noticeBox(role, text = '') {
  const node = make('p', 'notice', text);
  node.setAttribute('role', role);
  node.hidden = !text;
  return node;
}

// Refit the commands once at the phone breakpoint, without waiting for a data poll.
globalThis.matchMedia?.('(max-width: 52rem)').addEventListener?.('change', () => {
  if (view.screen === 'run' && onTheDesk(view.run) && !view.sheet && !view.busy) paintDesk(false);
});

function deskHeld(path) {
  if (!DESK.held[path]) {
    DESK.held[path] = { view: null, level: null, sources: false, material: {}, said: '', unsent: null,
      drawn: '', materials: {}, recovery: readDeskRecovery(path), opened: readOpened(path) };
  }
  return DESK.held[path];
}

// --- the training's parts -----------------------------------------------------------------
// Down the left of the desk, the shared list of a project's parts (StudioShell.parts): one
// group per level with its materials, then Behind it: Research & sources. Several scenarios
// or Yoodli layouts of one level are one part, chosen between inside it as before. Each
// material's state is said in the shared words (docs/design/ui-kit.md); its own sentence
// stays on its card.
const PART_WORDS = { writing: 'Writing', queued: 'Queued', decide: 'Needs you', needs: 'Needs you',
  held: 'Out of date', ready: 'Ready', draft: 'Draft', 'left-out': 'Left out' };
// A part that holds several materials says the most pressing of their states.
const PART_ORDER = ['writing', 'decide', 'needs', 'held', 'queued', 'draft', 'ready'];

// A level's parts: its materials in order, several scenarios or Yoodli layouts as one.
function levelParts(found, level) {
  const available = list(found.cards).filter(one => (one.level || '') === level && one.state !== 'left-out');
  const groups = {};
  for (const kind of ['scenario', 'yoodli']) {
    const items = available.filter(one => one.kind === kind);
    if (items.length > 1) groups[kind] = items;
  }
  const groupId = one => groups[one.kind] ? 'group:' + one.kind : one.name;
  const options = [];
  for (const one of available) {
    const id = groupId(one);
    if (options.some(option => option.id === id)) continue;
    const items = groups[one.kind];
    const state = items ? PART_ORDER.find(word => items.some(item => item.state === word)) : one.state;
    options.push({ id, items: items || [one], state: PART_WORDS[state] || 'Draft',
      name: items ? DESK_WORDS.kinds[one.kind] + ' · ' + items.length : cardTitle(one) });
  }
  return { available, groups, groupId, options };
}

function deskParts(found, held, shownId) {
  if (typeof StudioShell === 'undefined' || !StudioShell.parts) return null;
  const named = list(found.levels).filter(Boolean);
  const groups = (named.length ? named : ['']).map(level => ({
    title: level ? 'Level ' + level : 'Materials',
    parts: levelParts(found, level).options.map(option => ({ id: JSON.stringify([level, option.id]),
      name: option.name, state: view.run?.course?.depth && option.items[0]?.kind === 'document'
        && option.state === 'Queued' && lessonRows(view.run).some(row => row.evidence?.lesson)
        ? 'Drafting' : option.state })) }));
  const counted = found.sources?.account?.sources;
  const sources = counted ? (Number(counted.yours) || 0) + (Number(counted.public) || 0) : 0;
  groups.push({ title: 'Behind it', parts: [{ id: 'sources', name: 'Research & sources',
    count: sources ? sources + (sources === 1 ? ' source' : ' sources') : '' }] });
  return StudioShell.parts({ label: 'Parts of this training', key: 'desk-parts', groups,
    chosen: held.sources ? 'sources' : JSON.stringify([held.level || '', shownId]),
    choose: id => {
      if (id === 'sources') return deskChoosePart(held, { sources: true });
      const [level, option] = JSON.parse(id);
      const items = levelParts(found, level).groups[String(option).replace('group:', '')];
      const kept = held.material[level];
      deskChoosePart(held, { level, material: !items ? option : (items.find(one => one.name === kept)
        || items.find(one => ['needs', 'held', 'decide'].includes(one.state)) || items[0]).name });
    } });
}

// The part shown is kept with the screen in the browser's history (`deskPart`): choosing one
// adds an entry, so Back returns to the part before, and a reload opens the same part. A
// refresh only says again what is shown; it never moves the person.
function deskPartShown(held) {
  return { level: held.level || '', sources: Boolean(held.sources),
    material: held.sources ? null : held.material[held.level || ''] || null };
}

function deskAddress(held, push) {
  const now = window.history && window.history.state;
  if (!now || now.screen !== 'run' || now.path !== view.path) return;
  const part = deskPartShown(held), was = now.deskPart;
  if (was && was.level === part.level && was.sources === part.sources && was.material === part.material) return;
  try {
    if (push && was) window.history.pushState({ ...now, deskPart: part, deskStep: (now.deskStep || 0) + 1 }, '');
    else window.history.replaceState({ ...now, deskPart: part }, '');
  } catch (failure) { /* a browser that keeps nothing with the screen keeps the part for this page */ }
}

// The part an entry of the history names, set as the part shown.
function deskFromAddress(held, state) {
  const part = state && state.deskPart;
  if (!part || typeof part !== 'object') return false;
  held.level = typeof part.level === 'string' ? part.level : held.level;
  held.sources = Boolean(part.sources);
  if (!held.sources && typeof part.material === 'string') held.material[held.level || ''] = part.material;
  return true;
}

// The browser's Back or Forward between two parts of the desk on screen: shown at once,
// without opening the screen again. Anything else is a screen change, for open().
function deskReturnTo(state) {
  if (!state || state.screen !== 'run' || view.screen !== 'run' || state.path !== view.path
      || !state.deskPart || !DESK.held[view.path]?.view) return false;
  deskFromAddress(DESK.held[view.path], state);
  paintDesk(false);
  return true;
}

// A part chosen by the person: from the list, the needs line or a sheet's Open.
function deskChoosePart(held, { level = held.level, material = null, sources = false }) {
  held.sources = sources;
  held.level = level || '';
  if (material) held.material[held.level] = material;
  deskAddress(held, true);
  paintDesk(false);
  revealPart();
}

// After a part is chosen, what it shows starts in view: on a wide screen the work's top, and
// narrower the control above it, just under the toolbar.
function revealPart() {
  const nav = main().querySelector('.parts');
  if (!nav || typeof nav.getBoundingClientRect !== 'function') return;
  const toggle = nav.querySelector('.parts-toggle');
  const column = !toggle || (typeof toggle.getClientRects === 'function' && !toggle.getClientRects().length);
  const target = column ? main().querySelector('[data-zone="work"]') : nav;
  if (!target) return;
  const toolbar = byId('toolbar').getBoundingClientRect();
  const top = target.getBoundingClientRect().top;
  if (top < toolbar.bottom || top > window.innerHeight * 0.6) window.scrollBy(0, top - toolbar.bottom - 8);
}

// The version of each material the person opened on this desk, kept for the browser tab so
// that a reload still knows what was reviewed. Mark reviewed materials ready sends only these.
const OPENED_KEY = 'training-studio-opened:';
function readOpened(path) {
  try {
    const kept = JSON.parse(sessionStorage.getItem(OPENED_KEY + path) || '{}');
    return kept && typeof kept === 'object' && !Array.isArray(kept) ? kept : {};
  } catch (failure) { return {}; }
}
function keepOpened(path, opened) {
  try { sessionStorage.setItem(OPENED_KEY + path, JSON.stringify(opened)); } catch (failure) { /* kept in memory alone */ }
}

// The way to the person's next action from another screen or from the needs line: its
// level, its material and, for a deck review finding, its slide. Opening never starts work.
function deskGoTo(held, standing, name) {
  const next = standing && standing.next;
  if (!next || !next.material || (name && next.material !== name)) return;
  held.level = next.level || '';
  held.sources = false;
  held.material[held.level] = next.material;
  if (next.slide) {
    held.slide ||= {};
    held.slide[next.material] = next.slide;
  }
}

// A training started on the desk: the runner's view of its run says so in `flow`.
function onTheDesk(run) {
  return Boolean(run) && run.flow === 'desk';
}

// --- the shared kit, bound to this page -------------------------------------------------
// The kit names each item by one id: here the JSON of [the training's folder, the material's
// name or null]. Its requests are translated to the {path, name} the runner takes, with
// every other field the kit sent, from a query or a body alike.

const NO_ID = 'The desk asked about something it does not name.';

function deskItem(id) {
  let found = null;
  try {
    found = JSON.parse(id);
  } catch (failure) {
    found = null;
  }
  if (!Array.isArray(found) || typeof found[0] !== 'string' || !found[0]
      || (found[1] !== null && typeof found[1] !== 'string')) {
    throw new Error(NO_ID);
  }
  return found[1] ? { path: found[0], name: found[1] } : { path: found[0] };
}

function deskApi(route, data) {
  const [endpoint, query] = String(route).split('?');
  if (!data) {
    const asked = Object.fromEntries(new URLSearchParams(query || ''));
    const { id, ...rest } = asked;
    return ask(endpoint, { ...rest, ...deskItem(id) });
  }
  const { id, ...rest } = data;
  const item = deskItem(id), material = deskHeld(item.path).materials[item.name];
  if (endpoint === 'drafts/restore' && Object.keys(material?.pending || {}).length) {
    throw new Error('Save or reload your pending text before restoring a version.');
  }
  if (endpoint === 'drafts/save' && material?.editSeen?.[rest.part] !== undefined) {
    rest.seen = material.editSeen[rest.part];
  }
  if (material?.view.whole && ['drafts/note', 'drafts/revise', 'drafts/layout'].includes(endpoint)) {
    rest.seen = material.view.seen;
  }
  const body = { ...item, ...rest };
  const sent = send(endpoint, body, endpoint === 'drafts/save' && smallDeskSave(body)
    ? { keepalive: true } : {});
  if (endpoint !== 'drafts/save' || !material) return sent;
  // Why a save was refused, in Training Studio's own words, until a save is taken.
  return sent.then((answer) => { material.refused = ''; return answer; },
    (failure) => { material.refused = failure.message; throw failure; });
}

// The shared kit is loaded before this script; without it there is no desk to draw.
if (typeof Drafting === 'undefined') {
  throw new Error('Training Studio’s desk needs drafting.js, loaded before drafts.js.');
}

const deskKit = Drafting.kit({
  selectionActions: GuideReview.editingActions,
  ui: {
    button: (label, action, kind) => {
      const node = capsule(label, kind === 'filled' && view.sheet ? 'filled' : 'quiet', () => action(node));
      return node;
    },
    card: (title, ...nodes) => add(card(title), ...nodes),
    pickCard: (title, says, action) => add(button('', 'pick-card', action),
      make('span', 'pick-title', title), make('span', 'pick-says', says)),
    choice: (label, options, held, key, changed) => choice(label, options,
      Math.max(0, options.indexOf(held[key])), (index) => {
        held[key] = options[index];
        if (changed) changed();
      }, key),
    disclosure: (label, ...nodes) => add(make('details', 'card-part'), make('summary', '', label),
      ...nodes),
    bead: (kind) => bead(kind),
    openSheet: (title, ...nodes) => {
      DESK.kitSheet = [sheetTitle(title), ...nodes];
      openSheet('desk-kit', '')();
    },
    closeSheet: () => closeSheet(),
    toast: (text) => toast(text),
    notice: (text) => {
      deskHeld(view.path).said = text;
      paintDesk(false);
    },
    busy: async (control, label, action) => {
      const was = control.textContent;
      control.disabled = true;
      control.textContent = label;
      try {
        await action();
      } finally {
        control.disabled = false;
        control.textContent = was;
      }
    },
    narrow: () => narrow(),
  },
  api: deskApi,
  routes: DESK_ROUTES,
  share: (id) => send('drafts/share', { path: deskItem(id).path }),
  canEdit: (held) => deskCanChange() && !held.view.readonly,
  current: (held) => view.screen === 'run' && deskItem(held.id).path === view.path,
  page: () => main(),
  hooks: {
    saved: (held, part) => {
      // Only an acknowledged save of our text advances an outstanding edit's basis.
      if (held.pending[part]) held.editSeen[part] = held.view.revision;
      else if (held.editSeen) delete held.editSeen[part];
      if (!held.pending[part] && held.recoveredParts) delete held.recoveredParts[part];
      keepDeskRecovery(deskItem(held.id).path);
      if (held.view.desk) {
        // A save to a Ready material makes it a draft again: said once, as it happens.
        const desk = deskHeld(deskItem(held.id).path), name = deskItem(held.id).name;
        const was = list(desk.view?.cards).find((one) => one.name === name);
        const now = list(held.view.desk.cards).find((one) => one.name === name);
        desk.view = held.view.desk;
        held.loadedSeen = now?.seen;
        if (was?.state === 'ready' && now && now.state !== 'ready') {
          toast(backToDraftWords(now, held.view.desk));
          // Drawn again at once, the typing kept where it is, so the card says Draft.
          deskMaterialChanged(held);
        }
      }
    },
    render: (held) => deskMaterialChanged(held),
    refresh: (held) => deskMaterialChanged(held),
    finishClosed: () => focusFinishing(),
    reload: async (held) => {
      held.view = await ask('drafts/card', deskItem(held.id));
      held.pending = {}; held.editSeen = {}; held.recoveredParts = {};
      keepDeskRecovery(deskItem(held.id).path);
      held.stale = false; held.saved = '';
      deskMaterialChanged(held);
    },
    beforeJob: (held) => {
      if (Object.keys(held.pending).length || pendingDeckWords(held)) throw new Error('Save your text before starting a change.');
    },
    extra: (held, part) => {
      const section = list(held.view.sections).find((one) => one.id === part);
      return section && list(section.covers).length
        ? make('p', 'quiet', 'Covers ' + section.covers.join(', ')) : null;
    },
  },
  parts: {
    title: (found, part) => part === 'opening' ? (found.whole ? 'Whole file' : 'Opening') : part === 'title' ? 'Title'
      : (list(found.sections).find((one) => one.id === part) || {}).heading || '',
    textOf: (found, part) => part === 'opening' ? found.opening || '' : part === 'title'
      ? found.title || '' : (list(found.sections).find((one) => one.id === part) || {}).text || '',
    nameOf: (found, part) => part === 'opening' ? (found.whole ? 'Whole file' : 'Opening')
      : (list(found.sections).find((one) => one.id === part) || {}).heading || 'this section',
    single: (part) => part === 'title',
    noted: (found) => deskCanChange() && !found.readonly && !found.whole && found.kind !== 'blueprint',
  },
  words: () => ({ thing: 'material', sources: { save: 'Saved', rewrite: 'Rewritten',
    google: "Before Google's text", earlier: 'An earlier version', restore: 'Restored',
    selection: 'Selection', finishing: 'Finishing', 'revise-all': 'Revised with the whole note' }, doing: {}, steps: {}, named: [],
    withOpening: [], chain: [], ready: () => 'It is on the desk.' }),
  tools: () => finishingTools(),
  progress: { stopped: () => null, show: () => paintDesk(false) },
});

const FINISHING_TOOLS = [
  { key: 'sources', name: 'Check against sources', kinds: ['document', 'brief'], run: 'Check against sources',
    says: 'Check each claim against the saved research. This does not run research.',
    verdicts: { supported: 'Supported', 'not in the sources': 'Not in the sources', contradicted: 'Contradicted' } },
  { key: 'time', name: 'Fit the learner’s time', kinds: ['document', 'deck'], run: 'Fit the time',
    says: 'Propose cuts or additions for the time in your intake.' },
  { key: 'answers', name: 'Check the answer key', kinds: ['document'], run: 'Check answers',
    says: 'Explain why each answer is right and a plausible alternative is wrong.' },
  { key: 'humanize', name: 'Humanize', kinds: ['document', 'brief'], run: 'Humanize wording',
    says: 'Make the wording natural while keeping facts and references.', start: { level: 'medium' },
    data(f) { return { level: f.level }; } },
  { key: 'level', name: 'Level check', kinds: ['document', 'brief'], run: 'Check the level',
    says: 'Find passages that teach what an earlier level already taught.' },
  { key: 'proofread', name: 'Proofread', kinds: ['document', 'brief'], run: 'Proofread',
    says: 'Mechanical checks, sentence by sentence. Fix rewrites only that sentence.' },
  { key: 'coverage', name: 'Coverage', kinds: ['document'], run: 'Check coverage',
    says: 'Objectives and key points no section teaches.' },
  { key: 'claims', name: 'Claims with no reference', kinds: ['document', 'brief'], run: 'Check references',
    says: 'Sentences that state a fact with no reference.' },
  { key: 'practice', name: 'Scenario format', kinds: ['scenario'], run: 'Check scenario format',
    says: 'What each scenario is missing for Yoodli.' },
  { key: 'yoodli', name: 'Yoodli limits', kinds: ['yoodli'], run: 'Check Yoodli limits',
    says: 'Fields over Yoodli’s limits.' },
].map((tool) => ({ ...tool, doing: 'Checking…', empty: 'Nothing found by this check.' }));

function pendingDeckWords(material) {
  if (material.view.kind !== 'deck') return false;
  const held = deskHeld(deskItem(material.id).path);
  return Object.keys(held.slideText || {}).some((key) => key.startsWith(material.view.name + ':'));
}

function finishingMaterial() {
  const held = deskHeld(view.path);
  return Object.values(held.materials).find((material) => material.finish
    && (material.view.level || '') === held.level && material.view.name === held.material[held.level]);
}

function finishingTools() {
  const kind = finishingMaterial()?.view.kind;
  return FINISHING_TOOLS.filter((tool) => !kind || tool.kinds.includes(kind)).map((tool) => ({
    ...tool, options: (held, f) => {
      const price = held.view.finish_prices?.[tool.key];
      const rows = price ? [make('p', 'quiet', 'Expect about ' + Math.max(1, Math.round(price.minutes)) + ' minutes.')] : [];
      const job = held.view.working;
      if (job?.kind === 'finish-' + tool.key) {
        const stop = capsule('Stop check', 'quiet', () => stopDeskChange(held, job.id, stop));
        rows.push(stop);
      }
      if (tool.key === 'humanize') {
        rows.push(segmented('Humanize level', ['Light', 'Medium', 'Strong'],
          ['light', 'medium', 'strong'].indexOf(f.level || 'medium'), (index) => {
            f.level = ['light', 'medium', 'strong'][index]; deskKit.panelShow(held);
          }, 'humanize-level'));
      }
      return rows;
    },
  }));
}

// Finishing opens on the material in front of the person, with no second choice; All
// materials is the way to another material of the level. `choose` asks which.
function openFinishing(choose = false) {
  for (const menu of document.querySelectorAll('.menu')) menu.open = false;
  const held = deskHeld(view.path);
  const choices = list(held.view?.cards).filter((one) => one.seen
    && (one.level || '') === held.level && deskCanChange()
    && FINISHING_TOOLS.some((tool) => tool.kinds.includes(one.kind)));
  const open = async (one) => {
    const path = view.path, turn = view.turn, level = held.level;
    const selected = held.material[level], sheet = view.sheet;
    await loadDeskMaterial(path, held, one);
    if (view.path !== path || view.turn !== turn || held.level !== level
        || held.material[level] !== selected || view.sheet !== sheet) return;
    const material = held.materials[one.name];
    if (!material || held.materialErrors?.[one.name] || material.view.readonly) {
      held.said = held.materialErrors?.[one.name] || 'This material is not available for editing.';
      closeSheet(); held.drawn = ''; paintDesk(false); return;
    }
    for (const other of Object.values(held.materials)) other.finish = null;
    held.sources = false;
    held.material[held.level] = material.view.name;
    closeSheet(); deskKit.finishOpen(material);
    revealFinishing();
  };
  const current = !held.sources && choices.find((one) => one.name === held.material[held.level]);
  if (!choose && current) { open(current); return; }
  // What is shown has no checks of its own (the plan, or the sources): said, with the
  // materials that do.
  const shown = list(held.view?.cards).find((one) => one.name === held.material[held.level]);
  const none = choose ? '' : held.sources ? 'Research & sources has no Finishing checks. '
    : shown ? capital(cardTitle(shown).toLowerCase() === 'plan' ? 'the plan' : cardTitle(shown))
      + ' has no Finishing checks. ' : '';
  DESK.kitSheet = [sheetTitle('Finishing'), make('p', '', none + 'Choose the material to check.'),
    make('h3', 'sheet-part', '1. Choose a material'),
    ...choices.map((one) => capsule(cardTitle(one), 'quiet', () => open(one))),
    choices.length ? null : make('p', '', 'A guide, brief, practice or Yoodli layout opens here once it is written.'),
    capsule('Cancel', 'quiet', () => closeSheet())].filter(Boolean);
  openSheet('desk-kit', '')();
}

// Finishing, once open: its heading is brought into view under the toolbar and focused.
function revealFinishing() {
  const title = main().querySelector('.desk-finish-title');
  if (!title) return;
  title.tabIndex = -1;
  title.focus({ preventScroll: true });
  if (typeof title.getBoundingClientRect !== 'function') return;
  const top = title.getBoundingClientRect().top;
  const under = byId('toolbar').getBoundingClientRect().bottom;
  const foot = narrow() ? byId('sidebar').getBoundingClientRect().height : 0;
  if (top < under || top + 48 > window.innerHeight - foot) window.scrollBy(0, top - under - 12);
}

// The way back from Finishing, by Close or Escape: the Finishing button, or More on a phone,
// where the button is one of its items.
function focusFinishing() {
  if (narrow() ? focusKey('more') : focusKey('desk-finishing')) return;
  byId('title').focus({ preventScroll: true });
}

// Escape puts Finishing away when the focus is in it and nothing over it is open. It is
// heard first, so a menu or a sheet open over the page is put away by the page instead.
if (typeof document !== 'undefined') document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape' || view.screen !== 'run' || !byId('sheet').hidden
      || document.querySelector('dialog[open]')) return;
  if (Array.from(document.querySelectorAll('.menu')).some((menu) => menu.open)) return;
  const material = finishingMaterial();
  const panel = main().querySelector('.desk-finish');
  const active = document.activeElement;
  if (!material || !panel || !(panel.contains(active) || active === document.body)) return;
  deskKit.finishClose(material);
}, true);

// Before/after are labels inside a proposal card, keeping one heading level per card.
const finishingSides = deskKit.sides;
deskKit.sides = (before, after) => {
  const sides = finishingSides(before, after);
  for (const label of sides.querySelectorAll('h4')) label.replaceWith(make('p', 'sheet-part', label.textContent));
  return sides;
};

const finishingProposal = deskKit.proposal;
deskKit.proposal = (held, set, item, key) => {
  if (!item.instruction) {
    const card = finishingProposal(held, set, item, key);
    if (!('after' in item) && item.state === 'open' && item.present && held.finish.editing[item.id] === undefined) {
      const apply = capsule('Apply', 'quiet', () => deskKit.apply(held, set, [{ id: item.id }], apply));
      apply.disabled = !deskCanChange() || !!held.view.working || !!held.view.readonly;
      card.append(add(make('div', 'bar'), apply));
    }
    return card;
  }
  const card = add(make('section', 'card desk-proposal'),
    make('h3', 'card-title', item.note), make('p', 'quiet', item.instruction));
  if (item.state !== 'open') return add(card, make('p', 'quiet', 'Skipped.'));
  const apply = capsule('Apply', 'quiet', () => deskKit.apply(held, set, [{ id: item.id }], apply));
  apply.disabled = !deskCanChange() || !!held.view.working || !!held.view.readonly || !item.present;
  const skip = capsule('Skip', 'quiet', () => deskKit.skip(held, set, [item.id], skip));
  skip.disabled = !deskCanChange();
  return add(card, !item.present ? make('p', 'quiet', 'This part changed since the check. Check again.') : null,
    add(make('div', 'bar'), apply, skip));
};

deskKit.apply = async (held, set, items, control) => {
  control.disabled = true;
  try {
    await deskKit.flush(held);
    if (held.stale || Object.keys(held.pending).length || pendingDeckWords(held)) throw new Error('Save your text before applying a suggestion.');
    held.view = await deskApi('drafts/apply', { id: held.id, seen: held.view.revision, job: set.job, items });
    for (const item of items) delete held.finish.editing[item.id];
    if (held.view.slide_result) {
      const found = held.view.desk.cards.find((card) => card.name === held.view.name);
      const sent = held.view.slide_edit, slide = found.slides.find((one) => one.id === sent.slide);
      await slideWordResult(found, slide, sent, held.view.slide_result, () => { deskMaterialChanged(held); });
      deskMaterialChanged(held);
      return;
    }
    const note = held.view.note;
    if (note) {
      // Existing author notes survive a proposal handoff, just as pending text does.
      if (held.view.whole) held.wholeNote = [held.wholeNote, note.text].filter(Boolean).join('\n');
      else held.notes[note.part] = [held.notes[note.part], note.text].filter(Boolean).join('\n');
      held.finish = null;
      toast('The note is ready to edit. Rewrite when you are ready.');
    } else toast(held.view.queued ? 'The sentence fix was requested.' : 'Applied. The earlier text is in History.');
    deskMaterialChanged(held);
    if (note) focusKey(held.id + ':' + (held.view.whole ? 'whole-note' : note.part + ':note'));
    deskKit.watch(held);
  } catch (error) {
    deskHeld(view.path).said = error.message;
    deskHeld(view.path).drawn = ''; paintDesk(false);
  } finally { control.disabled = false; }
};

// Plan changes are whole-plan jobs; its parts can be typed but not sent as jobs.
const selectDeskPart = deskKit.selected;
deskKit.selected = (held, part, input) => {
  if (held.view.kind !== 'blueprint' && !held.view.whole) selectDeskPart(held, part, input);
};

// A pending edit keeps the revision of the text the person actually saw. Job polling
// may replace the card view, but must never rebase text whose save was refused.
// Recovery is reviewed part by part. Every kit save path (timer, flush, History and
// polling) goes through this guard; typing one part never authorizes another.
function hasDeskRecovery(held) { return Object.keys(held.recoveredParts || {}).length > 0; }
const saveDeskPart = deskKit.save;
deskKit.save = (held, part) => held.recoveredParts?.[part]
  ? Promise.resolve() : saveDeskPart(held, part);
const typeDeskPart = deskKit.typed;
deskKit.typed = (held, part, text) => {
  held.editSeen = held.editSeen || {};
  if (held.editSeen[part] === undefined) held.editSeen[part] = held.view.revision;
  if (held.recoveredParts) delete held.recoveredParts[part];
  typeDeskPart(held, part, text);
  keepDeskRecovery(deskItem(held.id).path);
};

const RECOVERY_PREFIX = 'training-studio-unsaved:';
let recoverySequence = 0;
function recoveryPrefix(path) { return RECOVERY_PREFIX + encodeURIComponent(path) + ':'; }
function readDeskRecovery(path) {
  const edits = [];
  try {
    const storage = window.localStorage, prefix = recoveryPrefix(path);
    for (let index = 0; index < storage.length; index++) {
      const key = storage.key(index);
      if (!key?.startsWith(prefix)) continue;
      // One damaged entry must not hide other sessions' recoverable text.
      try {
        const edit = JSON.parse(storage.getItem(key));
        if (edit && typeof edit.name === 'string' && typeof edit.part === 'string'
            && typeof edit.text === 'string' && Number.isInteger(edit.seen)
            && typeof edit.session === 'string' && Number.isFinite(edit.at)) {
          edits.push({ ...edit, recoveryKey: key });
        }
      } catch (_) { /* Keep unreadable entries untouched. */ }
    }
  } catch (_) { /* Storage may be unavailable in this browser. */ }
  return edits.sort((left, right) => left.at - right.at);
}
function pendingDeskEdits(path) {
  const held = DESK.held[path];
  const edits = (held.recovery || []).filter((edit) => !held.materials[edit.name]);
  for (const material of Object.values(held.materials)) {
    for (const [part, pending] of Object.entries(material.pending)) edits.push({
      ...deskItem(material.id), part, text: pending.text,
      seen: material.editSeen?.[part] ?? material.view.revision, session: material.session });
  }
  return edits;
}
function keepDeskRecovery(path) {
  try {
    const held = DESK.held[path], storage = window.localStorage;
    for (const material of Object.values(held.materials)) {
      material.recoveryOwn ||= {};
      material.recoveryFrom ||= {};
      for (const [part, pending] of Object.entries(material.pending)) {
        if (material.recoveredParts?.[part] && material.recoveryFrom[part]
            && storage.getItem(material.recoveryFrom[part]) !== null) continue;
        const edit = { ...deskItem(material.id), part, text: pending.text,
          seen: material.editSeen?.[part] ?? material.view.revision, session: material.session };
        const serialized = JSON.stringify(edit), previous = material.recoveryOwn[part];
        if (previous?.serialized === serialized && storage.getItem(previous.key) !== null) continue;
        // Immutable snapshots let another tab acknowledge exactly what it recovered,
        // without deleting newer typing from the original session. Write before removing.
        const key = recoveryPrefix(path) + encodeURIComponent(material.session) + ':'
          + Date.now() + ':' + (++recoverySequence);
        storage.setItem(key, JSON.stringify({ ...edit, at: Date.now() }));
        material.recoveryOwn[part] = { key, serialized };
        if (previous) storage.removeItem(previous.key);
      }
      for (const part of new Set([...Object.keys(material.recoveryOwn),
        ...Object.keys(material.recoveryFrom)])) {
        if (material.pending[part]) continue;
        // Only an acknowledged save or explicit Reload clears this session's entries.
        const keys = [material.recoveryOwn[part]?.key, material.recoveryFrom[part]].filter(Boolean);
        for (const key of keys) storage.removeItem(key);
        held.recovery = held.recovery.filter((edit) => !keys.includes(edit.recoveryKey));
        delete material.recoveryOwn[part];
        delete material.recoveryFrom[part];
      }
    }
    return true;
  } catch (_) { return false; }
}
function recoverDeskMaterial(path, material) {
  const name = deskItem(material.id).name;
  for (const edit of deskHeld(path).recovery.filter((edit) => edit.name === name)) {
    material.pending[edit.part] = { text: edit.text };
    material.editSeen = { ...material.editSeen, [edit.part]: edit.seen };
    material.recoveryFrom = { ...material.recoveryFrom, [edit.part]: edit.recoveryKey };
    material.recoveredParts = { ...material.recoveredParts, [edit.part]: true };
    material.saved = 'Recovered unsaved text. Review it before saving.';
  }
}
function smallDeskSave(body) {
  // Fetch keepalive has a 64 KiB shared queue. Large edits remain in browser recovery.
  return new TextEncoder().encode(JSON.stringify(body)).length <= 60000;
}

// Start every pending write during pagehide itself, not after awaiting another request.
// Unacknowledged text stays in browser recovery, including conflicts, network failures,
// keepalive queue overflow and edits too large for the browser's keepalive allowance.
function leaveDesk(path) {
  const held = DESK.held[path];
  if (!held) return;
  keepDeskRecovery(path);
  const edits = pendingDeskEdits(path);
  const requests = edits.map((edit) => {
    const material = held.materials[edit.name];
    if (!material || material.recoveredParts?.[edit.part]) return Promise.reject(
      new Error('Review recovered text before saving it.'));
    if (material?.pending[edit.part]?.timer) clearTimeout(material.pending[edit.part].timer);
    const body = { ...edit, path };
    if (!smallDeskSave(body)) return Promise.reject(new Error('This edit is too large to save while closing.'));
    return send('drafts/save', body, { keepalive: true }).then((answer) => {
      if (material && material.pending[edit.part]?.text === edit.text) {
        delete material.pending[edit.part];
        if (material.editSeen) delete material.editSeen[edit.part];
        material.view = answer;
        material.saved = 'Saved.';
      }
      keepDeskRecovery(path);
    });
  });
  return Promise.allSettled(requests).then(async (results) => {
    if (results.some((one) => one.status === 'rejected') || pendingDeskEdits(path).length) {
      held.said = 'Some text could not be saved. It is kept in this browser; return to this training to save it.';
      if (!keepDeskRecovery(path)) held.said = 'Some text could not be saved or kept in this browser. Keep this page open and copy your text.';
      if (view.path === path && view.screen === 'run') paintDesk(false);
      return;
    }
    const unsavedSlides = Object.keys(held.slideText || {}).length > 0;
    if (unsavedSlides) {
      held.said = 'Unsaved slide text edits remain on this page; save them before leaving.';
      if (view.path === path && view.screen === 'run') paintDesk(false);
    }
    try { await send('drafts/share', { path }, { keepalive: true }); }
    catch (_) {
      // Slide text still unsaved is not said to be saved.
      held.said = unsavedSlides ? 'Unsaved slide text edits remain on this page, and sharing did not finish.'
        : 'Your text was saved, but sharing did not finish.';
    }
  });
}

async function stopDeskChange(material, job, control) {
  control.disabled = true;
  try {
    material.view = await send('drafts/stop', { path: deskItem(material.id).path, job });
    deskMaterialChanged(material);
  } catch (error) { deskHeld(view.path).said = error.message; paintDesk(false); }
  finally { control.disabled = false; }
}

// --- the start ----------------------------------------------------------------------------

function timeField(draft) {
  return field('new-time', 'How long it should take (optional)', draft, 'time',
    { hint: 'Include time for practice, e.g. 30 minutes.' });
}

// The documents, added here before Start and listed with Remove. The page holds the files
// until the training is made; Start then adds each, and says they are all added.
// With `keep`, the Keep in library choice is offered for what is added (Add a source).
function documentsPart(draft, changed = retell, keep = false, hint = DESK_WORDS.documentsHint) {
  const node = make('div', 'fields desk-documents');
  const fill = () => {
    const files = list(draft.files);
    const items = make('ul', 'rows');
    for (const file of files) {
      const remove = capsule('Remove', 'quiet', () => {
        draft.files = list(draft.files).filter((one) => one !== file);
        fill();
        changed();
        focusKey('new-documents');
      }, 'remove ' + file.name);
      remove.setAttribute('aria-label', 'Remove ' + file.name);
      items.append(add(make('li', 'row step'), add(make('div', 'row-text'),
        make('p', 'step-name', file.name), make('p', 'quiet', size(Number(file.size) || 0))),
      remove));
    }
    node.replaceChildren();
    add(node, field('new-documents', 'Add documents', {}, '', {
      picked: (input) => {
        const chosen = Array.from(input.files || []);
        const names = chosen.map((file) => file.name);
        // A file chosen again under the same name takes the place of the one held.
        draft.files = [...list(draft.files).filter((file) => !names.includes(file.name)),
          ...chosen];
        input.value = '';
        fill();
        changed();
        focusKey('new-documents');
      },
      accept: DESK_TYPES.join(',') + ',application/pdf',
      hint }),
    files.length ? add(make('div', 'card-part'), make('p', 'row-title',
      count(files.length, 'document', 'documents') + ' to add'), items) : null,
    keep ? keepChoice('new-documents-keep') : null, make('p', 'quiet', DESK_WORDS.kept));
  };
  fill();
  return node;
}

// The Sources step in a few words: everything research will read, whichever way it was added
// (links, uploaded files, pasted text and library documents), and what could not be read.
function startSourcesSay(draft) {
  const held = list(draft.sourceEditor && draft.sourceEditor.value && draft.sourceEditor.value.sources);
  const ready = held.filter((source) => source.status === 'ready').length + startPicks(draft).length;
  const unread = held.filter((source) => source.status === 'needs-attention').length;
  const policy = draft.sourceEditor ? draft.sourceEditor.choice(startPicks(draft).length > 0) : researchChoice(draft);
  const search = policy.web ? 'Web search' : list(policy.sites).length ? 'Approved sites' : '';
  return [search, ready ? count(ready, 'source', 'sources') : '', unread ? unread + ' not read' : '']
    .filter(Boolean).join(' · ') || 'Choose sources';
}

// Where research looks, in one line, said again whenever a document or a choice changes.
function researchLine(draft, line) {
  if (draft.sourceEditor) {
    const chosen = draft.sourceEditor.choice(startPicks(draft).length > 0);
    draft.research = {documents: chosen.documents, sites: Boolean(chosen.sites.length), web: chosen.web, picked: chosen.sites, added: []};
  } else draft.research.documents = list(draft.files).length > 0;
  line.textContent = researchProblem(draft)
    || 'Research ' + researchSummary(researchChoice(draft)) + '.';
}

function sourcesStep(draft, brand, looks, depth, researchSummaryLine) {
  const limits = (view.setup && view.setup.limits) || {};
  const drafted = make('p', 'quiet');
  const told = () => {
    drafted.textContent = 'It is drafted by ' + AGENT_NAMES[draft.agent]
      + draftModelWords(draft) + '.';
  };
  told();
  researchLine(draft, looks);
  if (!draft.sourceEditor && typeof StudioResearch !== 'undefined') {
    // Training Studio offers Keep in library for each file the editor captures.
    draft.sourceEditor = new StudioResearch.Editor({request: sent => send('research-sources', sent),
      resume: draft.sourceDraft, entry: draft.sourceEntry, keepChoice: true,
      compactSources: true,
      policyHint: state => state.external
        ? 'With your permission the outline can use up to two public pages. Lesson research starts after approval.'
        : 'Add your material below or allow web search. You approve the outline before research.',
      // Add from library: documents kept on this computer, pinned when the training starts.
      library: (editor) => pickStartLibrary(draft, editor),
      libraryFull: () => startPicks(draft).length >= START_PICKS,
      extra: () => startPickList(draft),
      onChange: () => { if (draft.retell) draft.retell();
        if (draft.retellOutline && !draft._outlineReading) draft.retellOutline();
        // The step's own count follows the editor, which changes without a form event.
        const said = draft.sourceEditor && draft.sourceEditor.node.closest('form')?.querySelectorAll('.intake-step-summary')[1];
        if (said) said.textContent = startSourcesSay(draft);
        if (view.draft === draft && draft.step === 1 && !researchProblem(draft)
            && !questionsProblem(draft.researchQuestions) && byId('new-problem')) say(byId('new-problem'), '');
        if(view.sheet === 'new' && view.draft === draft && !draft.starting)intakeStore().keep(draft); }});
  }
  const researchOptions = trainingRow('training-research', 'Advanced · Research', researchSummaryLine,
    questionsField(draft), depth);
  return {researchOptions, sources:[draft.sourceEditor ? draft.sourceEditor.node : documentsPart(draft, retell, true),
    ...(draft.sourceEditor ? [] : [researchFields(draft, retell, ['documents']), looks]),
    researchOptions,
    add(make('div', 'field'),
      trainingTick('Decide flagged research myself', draft.flagsReview,
        (on) => { draft.flagsReview = on; retell(); }, 'flags-review'),
      make('p', 'quiet field-hint', 'Review uncertain passages before writing. Clear this to let the assistant decide and record its reasons.'))],
    advanced:[brand, copiesOption(draft),
    trainingOptions('Assistant and limits', 'training-assistant',
      ...agentFields(draft, 'new', 'For this training', told), drafted,
      make('p', 'quiet', limitsSays(limits) || 'No limits are set for this computer.'),
      make('p', 'quiet', 'Limits are changed in Settings.'))]};
}

// The Document Library's documents chosen in New training, each {id, revision, title}: held
// here until Start, which pins them before research starts. Nothing is sent before then.
const START_PICKS = 40;
function startPicks(draft) {
  if (!Array.isArray(draft.library)) draft.library = [];
  return draft.library;
}

// Add from library, in the sources editor: the shared sheet (library.js). Each chosen
// revision is read once, for its title and to refuse one with no text to read.
function pickStartLibrary(draft, editor) {
  if (!window.StudioLibrary) {
    toast('The Document Library could not be loaded. Reload the page.');
    return;
  }
  const held = startPicks(draft);
  window.StudioLibrary.pick({
    studio: 'training', max: START_PICKS - held.length, noun: 'training',
    post: (route, body) => send(route, body),
    refocus: () => Array.from(document.querySelectorAll('[data-key]'))
      .find((node) => node.dataset.key === 'research-library') || null,
    use: async (picks) => {
      const found = [];
      for (const pick of picks) {
        const read = await send('library-document', { id: pick.id, revision: pick.revision });
        if (!read.readable) {
          throw new Error('“' + (read.title || 'That document') + '” has no text that can be '
            + 'read. Choose another.');
        }
        found.push({ id: pick.id, revision: pick.revision, title: read.title || 'Untitled' });
      }
      const chosen = new Set(found.map((one) => one.id));
      const kept = [...held.filter((one) => !chosen.has(one.id)), ...found];
      if (kept.length > START_PICKS) throw new Error(START_PICKS + ' documents from the library '
        + 'is the most a new training takes. Remove one to add another.');
      draft.library = kept;
      editor.render();
      editor.changed();
      toast((found.length === 1 ? 'It is added.' : found.length + ' documents are added.')
        + ' Research reads ' + (found.length === 1 ? 'it' : 'them') + ' when the training '
        + 'starts.');
    },
  });
}

// The library's documents chosen so far, under the editor's own list, each with Remove.
function startPickList(draft) {
  const held = startPicks(draft);
  if (!held.length) return null;
  return add(make('ul', 'research-source-list'), ...held.map((one) => {
    const remove = capsule('Remove', 'quiet', () => {
      draft.library = held.filter((other) => other.id !== one.id);
      draft.sourceEditor.render();
      draft.sourceEditor.changed();
      focusKey('research-library');
    }, 'research-library-remove ' + one.id);
    remove.setAttribute('aria-label', 'Remove ' + one.title);
    return add(make('li', 'research-source-row'), add(make('div', 'research-source-copy'),
      make('p', 'row-title', one.title), make('p', 'quiet', 'From the Document Library, '
        + 'revision ' + one.revision)), remove);
  }));
}

// The ways a training can start, as the form names them, each with what it makes.
function reviewLabel(draft) {
  const count = draft.materials.length + Number(Boolean(DECKS[draft.deck][0])) + Number(draft.yoodli);
  if (!count) return 'Choose materials';
  if (count === 1 && draft.materials.includes('document')) return 'Learner guide';
  return count + (count === 1 ? ' format' : ' formats');
}

// Set a draft up for one way of starting. Practice only: a brief, scenarios and Yoodli
// layouts, no deck, and research that reads the person's documents and nothing else.
function startKind(draft, practiceOnly) {
  draft.practiceOnly = practiceOnly;
  draft.impliedMaterials = [];
  draft.materials = practiceOnly ? ['brief', 'scenario'] : ['document'];
  draft.yoodli = practiceOnly;
  draft.deck = DECKS.length - 1;
  settleDeck(draft);
  if (practiceOnly) {
    draft.research.web = draft.research.sites = false;
    draft.sourceEditor?.act('configure', { external: false });
  }
}

// The person's own outline for the training, given on the first step as a file or as a link
// to a Google Doc or a page. It is read like any other source, so it is listed under Sources
// and research can read it, and Start names it as the plan the training follows. Before the
// sources have loaded, a saved choice stands; once they have, it holds only while that
// source is still among them and was read.
function startOutline(draft) {
  const held = draft.outline;
  if (!held) return null;
  const editor = draft.sourceEditor;
  if (!editor || !editor.value) return held;
  return list(editor.value.sources).some((source) => source.id === held.source
    && source.status === 'ready') ? held : null;
}

const OUTLINE_TYPES = '.pdf,application/pdf,.docx,.txt,.md,.markdown,.html,.htm';

function outlineField(draft) {
  const file = make('input');
  file.type = 'file';
  file.hidden = true;
  file.accept = OUTLINE_TYPES;
  file.setAttribute('aria-label', 'Upload your outline');
  const problem = alertLine('new-outline-problem');
  const shown = make('div', 'outline-upload');
  const kept = () => {
    if (view.sheet === 'new' && view.draft === draft && !draft.starting) intakeStore().keep(draft);
  };
  // Read one outline through the source editor: `read` captures it, and `same` finds it
  // again when it was already among the sources. `named` is what a refusal calls it.
  const take = async (named, read, same, back) => {
    const editor = draft.sourceEditor;
    say(problem, '');
    if (!editor || !editor.value) {
      say(problem, 'The form is still loading its sources. Try again in a moment.');
      return;
    }
    const before = new Set(list(editor.value.sources).map((source) => source.id));
    draft._outlineReading = named;
    draw();
    await read(editor);
    draft._outlineReading = '';
    const sources = list(editor.value && editor.value.sources);
    const found = sources.find((source) => !before.has(source.id)) || sources.find(same);
    if (found && found.status === 'ready') {
      draft.outline = { source: found.id, name: found.name };
      draft.outlineLink = '';
      // What it should teach is now answered: a box refused for being empty no longer is.
      if (byId('new-topic') && byId('new-topic').getAttribute('aria-invalid')) refuse('new-topic', '');
    } else {
      const told = (found && found.problem) || editor.problem || 'It could not be read.';
      // A network error is said in words a person can act on.
      const why = /^\[Errno/.test(told) ? 'It could not be reached. Check the address, and '
        + 'that this computer is online.' : told;
      // One that could not be read is not left among the sources to block the start.
      if (found && !before.has(found.id)) await editor.act('remove', { source: found.id });
      say(problem, named + ': ' + why);
    }
    draw();
    kept();
    focusKey(draft.outline ? 'new-outline-remove' : back);
  };
  const useLink = () => {
    const url = (draft.outlineLink || '').trim();
    let parsed = null;
    try { parsed = new URL(url); } catch (_) { parsed = null; }
    if (!parsed) {
      say(problem, url ? 'Check this link: ' + url : 'Paste the link to your outline first.');
      focusKey('new-outline-link');
      return;
    }
    if (parsed.protocol.replace(':', '') !== 'https' || parsed.username || parsed.password) {
      say(problem, 'Use an HTTPS link without embedded credentials.');
      focusKey('new-outline-link');
      return;
    }
    take('The link', (editor) => editor.run(() => editor.act('capture', { kind: 'url', url },
      'Reading link…')), (source) => source.origin === url, 'new-outline-link');
  };
  const draw = () => {
    const held = startOutline(draft);
    if (!held && draft.outline) delete draft.outline;
    if (draft._outlineReading) {
      const reading = make('p', 'quiet field-hint', draft._outlineReading === 'The link'
        ? 'Reading the link…' : 'Reading ' + draft._outlineReading + '…');
      reading.setAttribute('role', 'status');
      shown.replaceChildren(reading);
    } else if (held) {
      const remove = capsule('Remove', 'quiet', async () => {
        const editor = draft.sourceEditor;
        delete draft.outline;
        if (editor && editor.value) await editor.act('remove', { source: held.source });
        draw();
        kept();
        focusKey('new-outline');
      }, 'new-outline-remove');
      remove.setAttribute('aria-label', 'Remove the outline ' + held.name);
      const said = make('p', 'quiet', 'Your outline. The training follows it, and your other '
        + 'sources fill in its detail. What you type above is optional.');
      said.setAttribute('role', 'status');
      shown.replaceChildren(add(make('div', 'research-source-row'),
        add(make('div', 'research-source-copy'), make('p', 'row-title', held.name), said),
        remove));
    } else {
      const choose = capsule('Upload an outline', 'quiet', () => file.click(), 'new-outline');
      choose.setAttribute('aria-describedby', 'new-outline-hint new-outline-problem');
      const hint = make('p', 'quiet field-hint', 'Or give your outline, agenda or syllabus as '
        + 'a file, tables and all, or as a link. It is followed as written, and what you type '
        + 'above becomes optional.');
      hint.id = 'new-outline-hint';
      const link = field('new-outline-link', 'Link to your outline', draft, 'outlineLink',
        { hint: 'A Google Doc or a web page. A Google Doc is read with your existing Google '
          + 'sign-in.' });
      const box = link.querySelector('input');
      box.type = 'url';
      box.placeholder = 'Paste the link';
      // Enter here reads the link. It does not send the form on to its next step.
      box.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter') return;
        event.preventDefault();
        useLink();
      });
      shown.replaceChildren(add(make('div', 'bar'), choose), hint,
        add(make('div', 'research-link-entry'), link,
          capsule('Use this link', 'quiet', useLink, 'new-outline-use-link')));
    }
  };
  file.addEventListener('change', () => {
    const chosen = file.files && file.files[0];
    file.value = '';
    if (!chosen) { say(problem, ''); return; }
    take(chosen.name, (editor) => editor.files([chosen]),
      (source) => source.name === chosen.name, 'new-outline');
  });
  // The Sources step can remove the same source: this line follows it.
  draft.retellOutline = draw;
  draw();
  return add(make('div', 'field'), shown, file, problem);
}

// The new-training sheet: three numbered steps in the order they are filled in, then Start
// and a persistent footer. The runner prepares one outline review before building the
// selected materials. Saved runs keep their original review behavior.
function exportTrainingText(name, text) {
  const link = make('a', 'offscreen', 'Download');
  link.href = URL.createObjectURL(new Blob([text], {type:'text/plain;charset=utf-8'}));
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}

// A local planning worksheet. Nothing is sent to an assistant and no search permission changes.
function outlineOnly(draft) {
  const box = make('details', 'training-options');
  const text = make('textarea', 'input');
  text.rows = 10;
  text.setAttribute('aria-label', 'Outline worksheet');
  text.addEventListener('input', () => { draft.worksheet = text.value; });
  box.addEventListener('toggle', () => {
    if (box.open && !text.value) text.value = draft.worksheet || [
      '# ' + draft.title, 'Audience: ' + draft.audience, 'Learning goal: ' + draft.topic,
      'Time: ' + (draft.time || 'To decide'), '', '## 1. What learners need first',
      'What should they be able to do? What can we leave out?', '',
      '## 2. Work through an example', 'Demonstrate one idea and explain what happens.', '',
      '## 3. Try a different case', 'Change one condition. What would count as success?'
    ].join('\n');
  });
  return add(box, make('summary', '', 'Download an outline worksheet'),
    make('p', 'quiet', 'Edit and download this worksheet locally. Add sources or allow search when you want a checked guide.'),
    text, capsule('Download outline', 'quiet', () => exportTrainingText('outline.md', text.value), 'worksheet-download'));
}

function deskStart() {
  const draft = view.draft;
  const problem = alertLine('new-problem');
  if (draft.start_problem) say(problem, draft.start_problem);
  const status = make('p', 'quiet');
  status.id = 'new-status';
  status.setAttribute('role', 'status');
  status.hidden = true;
  const form = make('form', 'create-flow training-intake');
  form.noValidate = true;
  const [title, topic, audience, purpose] = topicStep(draft);
  // With the shared source editor, a long outline can be uploaded in place of typing it.
  if (typeof StudioResearch !== 'undefined') {
    const existing = add(make('details','outline-notes'), make('summary','','Use an existing outline'), outlineField(draft));
    existing.open = Boolean(draft.outline || draft.outlineLink);
    topic.append(existing);
  }
  const brand = brandOption(draft);
  const looks = make('p', 'quiet research-line');
  const goalLine = make('span','training-selection');
  const researchLineText = make('span','training-selection');
  const scope = make('p','training-scope');
  const summary = add(make('div','intake-outcome training-next'),
    make('strong','','First, an editable outline'),
    make('p','','Approve the lessons before writing starts. Read each draft as it arrives.'), scope);
  const depth = field('new-depth', 'Research depth', draft, 'depth', {options:[
    ['auto','Auto · match the topic'], ['essential','Essential · one source per lesson'],
    ['standard','Standard · up to two sources per lesson'], ['deep','Deep · full research and teaching plan']
  ], hint:'Auto keeps introductory lessons short. Multiple levels use Deep.'});
  const topicBox = topic.querySelector('textarea');
  let suggested = draft.topic.trim().slice(0,120);
  topicBox.addEventListener('input', () => {
    if (!draft.title || draft.title === suggested) {
      draft.title = draft.topic.trim().slice(0,120);
      title.querySelector('input').value = draft.title;
      if (draft.title) refuse('new-title','');
    }
    suggested = draft.topic.trim().slice(0,120);
  });
  // A deck chosen or put away shows or hides its brand, a step on; a document or a source
  // changed says again where research looks.
  draft.retell = () => {
    if (brand) brand.hidden = DECKS[draft.deck][0] === null;
    researchLine(draft, looks);
    goalLine.textContent = [draft.title.trim() !== draft.topic.trim() ? draft.title.trim() : '',
      draft.time.trim() || 'No time limit', PURPOSES[draft.purpose]].filter(Boolean).join(' · ');
    const questions = (draft.researchQuestions || '').split('\n').filter(q => q.trim()).length;
    const guide = draft.materials.includes('document');
    depth.hidden = !guide;
    const depthName = !guide ? '' : draft.levels.length > 1 ? 'Deep · multiple levels'
      : ({auto:'Auto', essential:'Essential', standard:'Standard', deep:'Deep'})[draft.depth];
    researchLineText.textContent = [depthName, questions ? count(questions,'question','questions') : 'No extra questions'].filter(Boolean).join(' · ');
    scope.textContent = [startSourcesSay(draft), depthName && depthName !== 'Auto' ? depthName : '',
      draft.flagsReview ? 'You review flags' : 'Assistant reviews flags'].filter(Boolean).join(' · ');
  };
  const {sources, advanced, researchOptions} = sourcesStep(draft,brand,looks,depth,researchLineText);
  form.append(problem,status);
  const kinds = choice('Starting point', ['Guide first', 'Yoodli practice'], draft.practiceOnly ? 1 : 0,
    index => {
      if (Boolean(draft.practiceOnly) !== Boolean(index)) {
        startKind(draft, index === 1);
        drawSheet();
        focusKey('start-kind ' + index);
      }
    }, 'start-kind', draft.practiceOnly ? 'Uses your documents to prepare scenarios and a reference brief. Web search starts off.' : '');
  const goalOptions = trainingRow('training-goal','Advanced · Title, time and purpose',goalLine,
    title,timeField(draft),purpose);
  if(startOutline(draft) && !draft.title.trim())goalOptions.open=true;
  // Topic changes also update the suggested title. A custom title stays put.
  goalOptions.addEventListener('input',retell);
  topicBox.addEventListener('input',retell);
  researchOptions.addEventListener('change',retell);
  researchOptions.addEventListener('input',()=>{
    retell();
    if(!researchProblem(draft)&&!questionsProblem(draft.researchQuestions))say(problem,'');
  });
  const steps = [createStep(1,'Goal and audience',topic,audience,kinds,goalOptions),
    createStep(2,'Sources and questions',...sources,outlineOnly(draft)),
    createStep(3,'Review your plan',summary,...shapeStep(draft),trainingOptions('Advanced settings','training-advanced',...advanced))];
  const validate = (index,final = false) => {
    if(index === 0){
      const missing = [['new-topic',startOutline(draft) ? draft.topic || 'outline' : draft.topic,'Say what it should teach, or upload your outline, first.'],['new-title',draft.title,'Give it a title first.'],['new-audience',draft.audience,'Say who it is for first.']]
        .filter(([id,value,message]) => {refuse(id,value.trim() ? '' : message);return !value.trim();});
      if(missing.some(([id])=>id==='new-title'))goalOptions.open=true;
      if(missing.length){focusKey(missing[0][0]);return false;}
      return true;
    }
    if(index === 1){
      const why = researchProblem(draft) || questionsProblem(draft.researchQuestions);
      say(problem,why);
      if(why){
        const target = researchProblem(draft)
          ? draft.sourceEditor?.node.querySelector('[data-key="research-external"]') || problem
          : byId('research-questions') || problem;
        if (target === problem) target.tabIndex = -1;
        if (target.id === 'research-questions') byId('training-research').open = true;
        target.focus();
        return false;
      }
      return true;
    }
    return startReady(draft);
  };
  intakeStore().pages(form,{draft,steps,names:['Goal','Sources','Review'],validate,start:startTraining,
    final:'Create outline', preview:{studio:'training',label:'Training',placeholder:'Your new training'},
    summaries:index => {
      if (index === 0) return draft.title.trim() || 'Title and audience';
      if (index === 1) return startSourcesSay(draft);
      return reviewLabel(draft);
    },
    close:closeSheet,discarded:() => {view.draft = null;}});
  return [add(make('div', 'sheet-heading'), sheetTitle('New training')), copiedNote(draft),
    libraryStartNote(draft), form].filter(Boolean);
}

// What Start sends: the form, as a desk training, with no review level.
function deskBody(draft) {
  const deck = DECKS[settleDeck(draft).deck][0];
  const outline = draft.sourceEditor ? startOutline(draft) : null;
  return {
    title: draft.title.trim(),
    // With an outline uploaded and nothing typed, the outline is what it should teach.
    topic: draft.topic.trim() || (outline ? 'The course in my outline, “' + outline.name + '”.' : ''),
    audience: draft.audience.trim(),
    ...(outline ? { outline_source: outline.source } : {}),
    purpose: PURPOSES[draft.purpose],
    levels: LEVELS.filter((level) => draft.levels.includes(level)),
    brief_kind: draft.brief ? 'competitive' : 'product',
    time_limit: draft.time.trim() || null,
    research_from: draft.sourceEditor ? draft.sourceEditor.choice(startPicks(draft).length > 0)
      : researchChoice(draft),
    ...(draft.sourceEditor ? {research_inputs: draft.sourceEditor.spec()} : {}),
    ...(draft.sourceEditor && startPicks(draft).length ? { library: startPicks(draft)
      .map(({ id, revision }) => ({ id, revision })) } : {}),
    research_questions: (draft.researchQuestions || '').split('\n'),
    ...(draft.flagsReview ? { flags_review: true } : {}),
    ...(draft.materials.includes('document') ? {guide_first: true, research_depth:draft.depth || 'auto'} : {}),
    deck_target: deck,
    brand: deck ? { brand: draft.brand, variant: draft.variant || null } : null,
    ...(deck ? { delivery: DELIVERIES[draft.delivery || 0][0],
      walkthrough: !draft.materials.includes('document') && Boolean(draft.walkthrough),
      ...(!draft.materials.includes('document') && draft.slideTextReview === false ? { slide_text_review: false } : {}) } : {}),
    copies: COPIES.map((kind) => kind[0]).filter((kind) => draft.copies.includes(kind)),
    yoodli: draft.yoodli, materials: draft.materials,
    scenario_plan: draft.materials.includes('scenario') ? scenarioPlanBody(draft) : {mode: 'ai', scenarios: []},
    agent: draft.agent, model: draft.model.trim() || null, effort: draft.effort || null,
    flow: 'desk',
  };
}

// --- Change settings (#296) ------------------------------------------------------------------
// A training's start form, filled in with what it was started with, on the same sheet the
// start uses: three numbered steps, then what the change does, then its save and Cancel
// together. Nothing changes until the save, and nothing starts until the person presses
// Continue.

// Offered on the stop's card and in the desk's toolbar while the run is not working.
function settingsOffered(run) {
  return Boolean(run && run.settings && run.settings.may && run.mine !== false);
}

function settingsButton(run, key, kind = '') {
  return settingsOffered(run)
    ? capsule('Change settings', kind, () => openChangeSettings(key), key) : null;
}

// --- Use the current model settings ----------------------------------------------------------
// A training keeps the model and reasoning it started with for each kind of work. This brings
// a stopped one up to date with Settings: the sheet lists each kind that changes, before and
// after, and nothing changes until the person saves it. What stopped it stays as it was.

function modelsOffered(run) {
  return Boolean(run && run.current_models && run.current_models.may && run.mine !== false);
}

function modelsButton(run, key, kind = 'quiet') {
  return modelsOffered(run)
    ? capsule('Use the current model settings', kind, () => openModels(key), key) : null;
}

async function openModels(opener) {
  const path = view.path;
  view.usingModels = { path, shown: null };
  openSheet('use-models', opener)();
  let shown;
  try {
    shown = await ask('training-models', { path });
  } catch (failure) {
    shown = { failed: failure.message };
  }
  if (view.sheet !== 'use-models' || !view.usingModels || view.usingModels.path !== path) return;
  view.usingModels.shown = shown;
  drawSheet();
  byId('sheet').focus();
}

// A model and reasoning level as the sheet says them.
function choiceWords(choice) {
  const model = (choice && choice.model) || 'the assistant’s default model';
  return model + ' · ' + ((choice && choice.effort) ? choice.effort + ' reasoning'
    : 'default reasoning');
}

function modelsSheet() {
  const found = (view.usingModels || {}).shown;
  const head = add(make('div', 'sheet-heading'), sheetTitle('Use the current model settings'));
  const cancel = capsule(found && !found.failed && found.may && list(found.changes).length
    ? 'Cancel' : 'Close', 'quiet', () => { view.usingModels = null; closeSheet(); }, 'cancel');
  if (!found) return [head, make('p', 'quiet', 'Reading what would change.'),
    add(make('div', 'bar'), cancel)];
  if (found.failed || !found.may) {
    return [head, make('p', '', (found.failed || found.why) + ' Nothing was changed.'),
      add(make('div', 'bar'), cancel)];
  }
  const changes = list(found.changes);
  if (!changes.length) {
    return [head, make('p', '', 'This training already uses the current model settings, so '
      + 'there is nothing to change.'), add(make('div', 'bar'), cancel)];
  }
  const rows = add(make('ul', 'plain'), ...changes.map((change) => add(make('li', ''),
    make('strong', '', change.title + ': '),
    choiceWords(change.before) + ' → ' + choiceWords(change.after))));
  const problem = problemLine();
  const save = capsule('Use these models', 'filled', () => saveModels(problem, save), 'send');
  return [head,
    make('p', 'quiet', 'Settings choose a model and reasoning level for each kind of work. '
      + 'This training started with earlier choices. Using the current ones changes:'),
    rows, make('p', 'quiet', found.kept), problem, add(make('div', 'bar'), save, cancel)];
}

async function saveModels(problem, pressed) {
  const using = view.usingModels;
  if (!using || !using.shown || pressed.disabled) return;
  pressed.disabled = true;
  try {
    const done = await send('training-models', { path: using.path,
      expected: using.shown.expected });
    if (done && done.state) view.run = done;
    view.usingModels = null;
    closeSheet();
    toast('It uses the current model settings for the jobs still to run.');
    paintRun(false);
    refresh();
  } catch (failure) {
    pressed.disabled = false;
    say(problem, failure.kind === 'stopped'
      ? failure.message + ' It is not known whether the change was saved: close this and '
        + 'open the training again to see.'
      : failure.message + ' Nothing was changed.');
  }
}

async function openChangeSettings(opener) {
  const path = view.path;
  let shown;
  let sources = null;
  try {
    shown = await ask('training-settings', { path });
    if (!shown.may) throw new Error(shown.why);
  } catch (failure) {
    toast(failure.message);
    return;
  }
  if (!(shown.locked || {}).sources && typeof StudioResearch !== 'undefined') {
    try {
      sources = await send('training-settings/sources', { path });
    } catch (failure) {
      // Its captures may be on another computer: what research reads stays as it is, and
      // the rest of the form can still be changed. The save then sends no sources.
      shown.locked = { ...(shown.locked || {}), sources: failure.message
        + ' What research reads stays as it is.' };
    }
  }
  const values = shown.values;
  const purposes = PURPOSES.includes(values.purpose) || !values.purpose ? PURPOSES.slice()
    : [...PURPOSES, values.purpose];
  const deck = DECKS.findIndex((kind) => kind[0] === values.deck_target);
  const changing = {
    path, shown, purposes, stage: 'form', preview: null,
    draft: { topic: values.topic || '', audience: values.audience || '',
      time: values.time_limit || '', purpose: Math.max(0, purposes.indexOf(values.purpose)),
      levels: list(values.levels).slice(), brief: values.brief_kind === 'competitive' ? 1 : 0,
      materials: list(values.materials).slice(), yoodli: Boolean(values.yoodli),
      deck: deck < 0 ? DECKS.length - 1 : deck,
      brand: (values.brand && values.brand.brand) || '',
      variant: (values.brand && values.brand.variant) || '',
      delivery: Math.max(0, DELIVERIES.findIndex((kind) => kind[0] === values.delivery)),
      walkthrough: Boolean(values.walkthrough),
      scenarioPlan: {mode: values.scenario_plan?.mode || 'ai',
        scenarios: list(values.scenario_plan?.scenarios).map(row => ({...row}))},
      researchQuestions: list(values.research_questions).join('\n'), again: false },
  };
  if (sources) {
    changing.editor = new StudioResearch.Editor({ request: (sent) => send('research-sources', sent),
      keepChoice: true, value: sources, label: 'What research reads',
      onChange: () => settingsEdited() });
  }
  view.changing = changing;
  openSheet('change-settings', opener)();
  settingsFocus();
}

// Change settings keeps all section inputs mounted while only one is visible.
function showSettingsSection(index) {
  if (!view.changing) return;
  view.changing.section = index;
  const body = byId('change-sections');
  if (body) Array.from(body.children).forEach((node, at) => { node.hidden = at !== index; });
  const choices = byId('change-section-nav')?.querySelector('.segmented');
  if (choices) slide(choices, index);
  const status = byId('change-section-status');
  if (status) status.textContent = settingsSectionSummary(view.changing);
  if (body?.parentNode) body.parentNode.scrollTop = 0;
}
function settingsSectionSummary(changing) {
  const index = changing.section || 0, draft = changing.draft;
  return 'Section ' + (index + 1) + ' of 3 · ' + (index === 0
    ? (draft.audience.trim() || 'Goal and audience') : index === 1
      ? settingsMade(draft) : 'Sources and research questions');
}
// What a training makes, in a line: its materials, its deck and its levels.
function settingsMade(draft) {
  const made = [...MATERIALS.filter(([id]) => draft.materials.includes(id)).map(([, name]) => name),
    ...(draft.yoodli ? ['Yoodli scenarios'] : []),
    ...(DECKS[draft.deck][0] ? ['Slide deck'] : [])];
  return (made.length ? made.join(', ') : 'Nothing chosen yet')
    + (draft.levels.length ? ' · Levels ' + draft.levels.join(', ') : '');
}
function revealChangedSetting(id) {
  showSettingsSection(id === 'change-questions' ? 2
    : ['change-scenario-options', 'change-materials'].includes(id) ? 1 : 0);
}

// The first thing on the form that can be changed: the topic, unless it is locked.
function settingsFocus() {
  const visible = Array.from(byId('sheet').querySelectorAll('textarea, input, .seg-option')).find(node => !node.disabled && !node.closest('[hidden]'));
  if (visible) visible.focus({ preventScroll: true });
}

// Where research looks, said again as the sources change; a change after the review asks
// for the review again before it can be saved.
function settingsEdited() {
  const changing = view.changing;
  if (!changing) return;
  const status = byId('change-section-status');
  if (status) status.textContent = settingsSectionSummary(changing);
  const line = byId('change-research-line');
  if (line && changing.editor) {
    line.textContent = 'Research ' + researchSummary(changing.editor.choice(
      Number(changing.shown.documents) > 0)) + '.';
  }
  if (changing.stage !== 'review') return;
  changing.stage = 'form';
  changing.preview = null;
  paintSettings();
}

function paintSettings() {
  if (view.sheet !== 'change-settings' || !view.changing) return;
  byId('sheet').replaceChildren(...settingsSheet());
}

// A part of the form that cannot be changed now: what it is, and why.
function settingsLocked(label, said, why) {
  return add(make('div', 'field'), make('p', 'field-label', label), make('p', '', said),
    make('p', 'quiet field-hint', why));
}

// What the save sends: every value on the form, checked against the revision it was read at.
function settingsBody(changing) {
  const { draft, shown, purposes } = changing;
  const deck = DECKS[draft.deck][0];
  return {
    path: changing.path, expected: shown.revision,
    topic: draft.topic.trim(), audience: draft.audience.trim(),
    purpose: purposes[draft.purpose], time_limit: draft.time.trim() || null,
    levels: LEVELS.filter((level) => draft.levels.includes(level)),
    brief_kind: draft.brief ? 'competitive' : 'product',
    materials: MATERIALS.map(([id]) => id).filter((id) => draft.materials.includes(id)),
    yoodli: Boolean(draft.yoodli),
    scenario_plan: scenarioPlanBody(draft),
    research_questions: draft.researchQuestions.split('\n'),
    deck_target: deck,
    brand: deck ? { brand: draft.brand, variant: draft.variant || null } : null,
    delivery: DELIVERIES[draft.delivery || 0][0], walkthrough: Boolean(draft.walkthrough),
    ...(changing.editor ? { research_inputs: changing.editor.spec() } : {}),
    research_again: Boolean(draft.again),
  };
}

function settingsReady(changing) {
  const { draft } = changing;
  if (!draft.materials.length && DECKS[draft.deck][0] === null) {
    say(byId('change-problem'), 'Choose at least one material to make, or a slide deck.');
    revealChangedSetting('change-materials');
    byId('change-materials')?.querySelector('input:not(:disabled)')?.focus();
    return false;
  }
  const scenarioProblem = draft.materials.includes('scenario') ? scenarioPlanProblem(draft) : '';
  if (scenarioProblem) {
    say(byId('change-problem'), scenarioProblem);
    revealChangedSetting('change-scenario-options');
    focusScenarioProblem('change');
    return false;
  }
  const missing = [['change-topic', draft.topic, 'Say what it should teach first.'],
    ['change-audience', draft.audience, 'Say who it is for first.']]
    .filter(([id, value, text]) => byId(id) && refuse(id, value.trim() ? '' : text)
      .getAttribute('aria-invalid'));
  const asked = byId('change-questions') ? questionsProblem(draft.researchQuestions) : '';
  if (asked) {
    refuse('change-questions', asked);
    missing.push(['change-questions']);
  }
  if (missing.length) {
    say(byId('change-problem'), 'Something above needs you.');
    revealChangedSetting(missing[0][0]);
    byId(missing[0][0]).focus();
    return false;
  }
  if (changing.editor && !changing.editor.valid(Number(changing.shown.documents) > 0)) {
    showSettingsSection(2);
    say(byId('change-problem'), 'Add readable sources or allow additional external search first.');
    return false;
  }
  return true;
}

async function previewSettings(pressed) {
  const changing = view.changing;
  if (!changing || pressed.disabled || !settingsReady(changing)) return;
  pressed.disabled = true;
  try {
    changing.preview = await send('training-settings', { ...settingsBody(changing), preview: true });
    changing.stage = 'review';
    paintSettings();
    focusKey('change-review');
    const review = document.activeElement;
    if (review && review.dataset.key === 'change-review' && review.scrollIntoView) {
      review.scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' });
    }
  } catch (failure) {
    pressed.disabled = false;
    say(byId('change-problem'), failure.message);
  }
}

async function saveSettings(pressed) {
  const changing = view.changing;
  if (!changing || pressed.disabled) return;
  pressed.disabled = true;
  try {
    const done = await send('training-settings', { ...settingsBody(changing),
      confirmed: Boolean(changing.preview && changing.preview.confirm) });
    // A saved change whose run could not be read with it is read again below.
    if (done && done.state) view.run = done;
    view.changing = null;
    closeSheet();
    toast('Its settings are changed. Nothing starts until you press Continue.');
    paintRun(false);
    refresh();
  } catch (failure) {
    pressed.disabled = false;
    say(byId('change-problem'), failure.kind === 'stopped'
      ? failure.message + ' It is not known whether the change was saved: close this and '
        + 'open the training again to see.'
      : failure.message + ' Nothing was changed.');
  }
}

function cancelSettings() {
  view.changing = null;
  closeSheet();
}

function settingsSheet() {
  const changing = view.changing;
  const { draft, shown } = changing;
  const locked = shown.locked || {};
  const values = shown.values;
  const edited = () => settingsEdited();
  const typed = (node) => {
    for (const box of node.querySelectorAll('input, textarea, select')) {
      box.addEventListener('input', edited);
      box.addEventListener('change', edited);
    }
    return node;
  };
  const fixed = (name, label, said) => (locked[name] ? settingsLocked(label, said, locked[name]) : null);
  // 1. What it teaches.
  const topic = fixed('topic', 'What should it teach?', values.topic)
    || typed(field('change-topic', 'What should it teach?', draft, 'topic', { long: true,
      hint: 'What learners should be able to do, the depth you want, and any topics or '
        + 'examples to include.' }));
  const audience = fixed('audience', 'Who is it for?', values.audience)
    || typed(field('change-audience', 'Who is it for?', draft, 'audience', { long: true,
      hint: 'Their role, and what they already know.' }));
  const time = typed(field('change-time', 'How long it should take (optional)', draft, 'time',
    { hint: 'The learner’s time, including examples and practice.' }));
  const purpose = fixed('purpose', 'What it is for', values.purpose)
    || choice('What it is for', changing.purposes, draft.purpose, (index) => {
      draft.purpose = index;
      edited();
    }, 'change-purpose');
  // 2. What is made.
  const made = list(shown.made_levels);
  const levels = locked.levels ? settingsLocked('Levels', 'None', locked.levels)
    : checkChoices('Levels', LEVELS.map((level) => [level, level]),
      (level) => draft.levels.includes(level), (level, on) => {
        draft.levels = draft.levels.filter((other) => other !== level);
        if (on) draft.levels.push(level);
        edited();
      }, 'change-level', made.length ? 'A level with work in it stays: ' + series(made) + '.'
        : 'Each selected level gets its own materials, and its own cost.');
  for (const level of made) {
    const box = levels.querySelector('input[data-key="change-level ' + level + '"]');
    if (box) box.disabled = true;
  }
  // Which materials are made. One with work in it stays; the practice scenarios stay as
  // chosen once the blueprint, which plans the practice, is written.
  const madeMaterials = list(shown.made_materials);
  const scenarioFields = scenarioPlanFields(draft, edited, 'change');
  const yoodli = add(make('div', 'field'), trainingTick('Yoodli scenarios', draft.yoodli,
    (on) => { draft.yoodli = on; edited(); }, 'change-yoodli'),
  make('p', 'quiet field-hint', 'Yoodli scenarios are built from the reference brief and the '
    + 'practice scenarios, so they need both.'));
  const settleMaterials = () => {
    scenarioFields.hidden = !draft.materials.includes('scenario');
    const able = ['brief', 'scenario'].every((id) => draft.materials.includes(id));
    if (!able) draft.yoodli = false;
    const box = yoodli.querySelector('input');
    box.checked = draft.yoodli;
    box.disabled = !able || madeMaterials.includes('yoodli');
  };
  const stays = [...MATERIALS.filter(([id]) => madeMaterials.includes(id)).map(([, name]) => name),
    ...(madeMaterials.includes('yoodli') ? ['Yoodli scenarios'] : [])];
  const materials = checkChoices('Materials to make', MATERIALS,
    (id) => draft.materials.includes(id), (id, on) => {
      draft.materials = MATERIALS.map(([key]) => key)
        .filter((key) => (key === id ? on : draft.materials.includes(key)));
      settleMaterials();
      say(byId('change-problem'), '');
      edited();
    }, 'change-material', [stays.length ? 'What has work in it stays: ' + series(stays) + '.' : '',
      shown.blueprint_made ? 'The blueprint is written and plans the practice, so practice '
        + 'scenarios stay as they were chosen.' : '',
      'Each one you add is written after research, at its own cost.'].filter(Boolean).join(' '));
  materials.id = 'change-materials';
  for (const [id] of MATERIALS) {
    const box = materials.querySelector('input[data-key="change-material ' + id + '"]');
    if (box && (madeMaterials.includes(id) || (id === 'scenario' && shown.blueprint_made))) box.disabled = true;
  }
  settleMaterials();
  const brief = choice('What the brief is about', ['One product or technology', 'A comparison'],
    draft.brief, (index) => { draft.brief = index; edited(); }, 'change-brief');
  let decks;
  if (locked.deck_target) {
    decks = [settingsLocked('The slide deck', (DECKS.find((kind) => kind[0] === values.deck_target)
      || DECKS[DECKS.length - 1])[1], locked.deck_target)];
  } else {
    settleDeck(draft);
    const able = brandsFound().length > 0;
    const used = choice('How is this deck used?', DELIVERIES.map((kind) => kind[1]),
      draft.delivery || 0, (index) => { draft.delivery = index; edited(); }, 'change-delivery');
    const walk = add(make('div', 'field'), trainingTick('Walk through each slide’s design before '
      + 'it is built', draft.walkthrough, (on) => { draft.walkthrough = on; edited(); },
    'change-walkthrough'));
    const brand = able ? typed(brandFields(draft)) : null;
    const showDeck = () => {
      const none = DECKS[draft.deck][0] === null;
      for (const node of [used, walk, brand]) if (node) node.hidden = none;
    };
    const deck = choice('The slide deck', DECKS.map((kind) => kind[1]), draft.deck, (index) => {
      draft.deck = index;
      showDeck();
      edited();
    }, 'change-deck');
    for (const option of able ? [] : deck.querySelectorAll('.seg-option[aria-pressed="false"]')) {
      option.disabled = true;
      option.classList.add('seg-absent');
    }
    showDeck();
    decks = [deck, brand, used, walk];
  }
  // 3. Research.
  const researched = shown.research || {};
  const line = make('p', 'quiet research-line');
  line.id = 'change-research-line';
  line.textContent = 'Research ' + researchSummary(changing.editor
    ? changing.editor.choice(Number(shown.documents) > 0) : values.research_from) + '.';
  const sources = locked.sources ? settingsLocked('What research reads',
    'Research ' + researchSummary(values.research_from) + '.', locked.sources)
    : changing.editor ? changing.editor.node : null;
  const questions = fixed('research_questions', 'What should the research answer?',
    list(values.research_questions).join(' ') || 'No questions of your own.')
    || typed(field('change-questions', 'What should the research answer? (optional)', draft,
      'researchQuestions', { long: true,
        hint: 'One question a line, at most 8, each up to 300 characters.' }));
  const again = researched.accepted ? add(make('div', 'field'),
    trainingTick('Research again with the new settings', draft.again,
      (on) => { draft.again = on; edited(); }, 'change-again'),
    make('p', 'quiet field-hint', 'The finished research report is kept unless this is ticked.'))
    : null;
  // What the change does, once it is reviewed, then the save.
  const preview = changing.stage === 'review' ? changing.preview : null;
  const review = preview ? add(make('section', 'create-step'),
    make('h3', 'sheet-part', 'What this change does'),
    bullets(list(preview.words), 'reasons'),
    preview.confirm ? make('p', 'problem', 'This discards research and cannot be undone. '
      + 'Cancel changes nothing.') : null) : null;
  if (review) {
    review.tabIndex = -1;
    review.dataset.key = 'change-review';
    review.setAttribute('role', 'status');
  }
  const go = preview
    ? capsule(preview.confirm ? 'Discard and save' : 'Save the change', 'filled',
      (event) => saveSettings(event.currentTarget), 'change-save')
    : submitButton('Review the change', 'change-preview');
  const back = preview ? capsule('Change the form', 'quiet', () => {
    changing.stage = 'form';
    changing.preview = null;
    paintSettings();
    settingsFocus();
  }, 'change-back') : null;
  const form = make('form', 'create-flow');
  form.noValidate = true;
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (!preview) previewSettings(go);
  });
  const sections = add(make('div', 'stack'),
    createStep(1, 'What it teaches', topic, audience, time, purpose),
    createStep(2, 'What is made', materials, yoodli, levels, brief, scenarioFields, ...decks),
    createStep(3, 'Research', sources, line, questions, again));
  sections.id = 'change-sections';
  Array.from(sections.children).forEach((node, index) => { node.hidden = index !== (changing.section || 0); });
  const navigation = choice('Settings section', ['Teaching', 'Materials', 'Research'],
    changing.section || 0, showSettingsSection, 'change-section');
  navigation.id = 'change-section-nav'; navigation.hidden = Boolean(preview);
  sections.hidden = Boolean(preview);
  const sectionStatus = make('p','quiet field-hint',settingsSectionSummary(changing));
  sectionStatus.id = 'change-section-status'; sectionStatus.hidden = Boolean(preview);
  add(form,
    make('p', 'quiet', 'Review and save your changes. Work stays paused until you press Continue.'),
    navigation, sectionStatus, add(make('div', 'intake-body'), sections, review), alertLine('change-problem'),
    add(make('div', 'bar create-foot'), go, back,
      capsule('Cancel', 'quiet', cancelSettings, 'cancel')));
  return [add(make('div', 'sheet-heading'), sheetTitle('Change settings'),
    make('p', 'quiet', shown.title)), form];
}

// Each held document, added in turn. What could not be added is kept for the desk to offer
// again; once all are in, the runner is told that is all of them and research starts.
async function addHeld(path, files, status) {
  const held = deskHeld(path);
  const left = [];
  const why = [];
  for (const [index, file] of files.entries()) {
    if (status) say(status, 'Adding ' + (index + 1) + ' of ' + files.length + ': ' + file.name);
    try {
      const content = await base64Of(file);
      await send('documents', { path, action: 'add', name: file.name, content,
        keep: keepUploads() });
    } catch (failure) {
      left.push(file);
      why.push(failure.message);
      // With no answer at all, there is nobody to send the rest to.
      if (failure.kind === 'stopped') {
        left.push(...files.slice(index + 1));
        break;
      }
    }
  }
  if (status) say(status, '');
  if (left.length) {
    held.unsent = { files: left, why: why.join(' ') };
    return false;
  }
  return allAdded(path);
}

async function allAdded(path) {
  const held = deskHeld(path);
  try {
    await send('documents', { path, action: 'done' });
  } catch (failure) {
    // With no answer, saying it again is all there is to do. A refusal is the runner's own
    // sentence, said on the desk, whose documents card then shows what is added.
    if (failure.kind === 'stopped') {
      held.unsent = { files: [], why: failure.message };
    } else {
      held.unsent = null;
      held.said = failure.message;
    }
    return false;
  }
  // Said, it carries on: what an earlier attempt was refused for is no longer so.
  held.unsent = null;
  held.said = '';
  return true;
}

async function startOnDesk(pressed) {
  const draft = view.draft;
  if (!draft || draft.starting) return;
  const turn = view.turn;
  const problem = byId('new-problem');
  draft.start_problem = '';
  say(problem, '');
  const files = list(draft.files);
  // The documents research reads are the files held here.
  draft.research.documents = files.length > 0;
  if (!startReady(draft)) return;
  // Somewhere research may look, or it does not start; the runner refuses the same.
  const nowhere = researchProblem(draft);
  if (nowhere) {
    say(problem, nowhere);
    focusKey(draft.research.sites ? 'research-sites' : 'research-web');
    return;
  }
  const asked = questionsProblem(draft.researchQuestions);
  if (asked) {
    say(problem, asked);
    refuse('research-questions', asked).focus();
    return;
  }
  const body = deskBody(draft);
  draft.starting = true;
  pressed.disabled = true;
  pressed.textContent = 'Creating…';
  const form = byId('sheet').querySelector('form');
  if (form) form.inert = true;
  let started;
  try {
    started = await send('trainings', body);
  } catch (failure) {
    draft.starting = false;
    if (turn !== view.turn || view.draft !== draft) return;
    draft.start_problem = failure.message + (failure.kind === 'stopped' ? ''
      : ' Nothing was started.') + ' Your answers are still here.';
    // A shared preference may have changed. Reload it before another start, keeping every
    // answer.
    const setup = await ask('setup').catch(() => null);
    if (turn !== view.turn || view.draft !== draft) return;
    if (setup) view.setup = setup;
    paintNew();
    focusKey('continue');
    return;
  }
  // Research waits for the documents, so each is added before the desk opens on it.
  const added = files.length ? await addHeld(started.path, files, byId('new-status')) : true;
  await intakeStore().discard();
  if (view.draft === draft) view.draft = null;
  view.sheet = '';
  if (turn !== view.turn) {
    drawSheet();
    refresh();
    return;
  }
  if (!added) toast('Started. It waits for your documents.');
  else if (!draft.sourceEditor) toast('Started. It is working on its own now.');
  show('run', { path: started.path }, true);
  refresh();
}

// --- the desk -----------------------------------------------------------------------------

function deskOurs() {
  const found = deskHeld(view.path).view;
  return Boolean(found && found.team && found.team.ours !== false)
    && !(view.run && view.run.mine === false);
}

// Ownership still permits explicit Ready; page typing and jobs require runner ownership.
function deskCanChange() {
  return deskOurs() && deskHeld(view.path).view?.execution !== 'conversation';
}

async function drawDesk(fresh) {
  const turn = view.turn;
  const path = view.path;
  const held = deskHeld(path);
  const request = held.request = (held.request || 0) + 1;
  // Opened from the history (a reload, Back or Forward): at the part it was showing.
  if (fresh) deskFromAddress(held, window.history && window.history.state?.path === path ? window.history.state : null);
  try {
    const found = await ask('drafts', { path });
    if (turn !== view.turn || held.request !== request || view.busy) return;
    held.view = found;
    if (view.run?.guide_first && view.run.outline?.waiting && !held.sources
        && !held.material[held.level || '']) held.reviewTextLevel = view.run.outline.level || '';
    if (Object.hasOwn(held, 'reviewTextLevel')) {
      const level = held.reviewTextLevel;
      const deck = list(found.cards).find(one => one.kind === 'deck' && (one.level || '') === level);
      if (deck) {
        held.level = level;
        held.sources = false;
        held.material[level] = deck.name;
      }
      delete held.reviewTextLevel;
    }
    await loadDeskMaterials(path, held, found);
    if (turn !== view.turn || held.request !== request || held.view !== found) return;
  } catch (failure) {
    if (turn !== view.turn || held.request !== request) return;
    unopened(failure, Boolean(held.view), fresh,
      { said: 'Nothing was changed. The training itself is as it was.' });
    if (!held.view) return;
  }
  if (!view.busy && !view.sheet) paintDesk(fresh, true);
}

function selectedDeskCard(found, held) {
  const levels = list(found.levels).filter(Boolean);
  if (!levels.includes(held.level)) held.level = levels[0] || '';
  const cards = list(found.cards).filter(one => (one.level || '') === held.level && one.state !== 'left-out');
  if (!cards.some(one => one.name === held.material[held.level])) {
    held.material[held.level] = (cards.find(one => one.seen && ['needs', 'held'].includes(one.state)
      || one.state === 'decide') || cards.find(one => one.seen) || cards[0])?.name;
  }
  return held.sources ? null : cards.find(one => one.name === held.material[held.level]);
}

function protectedDeskMaterial(material) {
  return material && (material.saving || Object.keys(material.pending).length || material.stale);
}

// Fetch only the editor being read. In-flight reads are shared; pending local edits own
// their revision. A late response cannot replace a newer metadata version or repaint
// another screen. Cached editors retain their per-material state between selections.
async function loadDeskMaterial(path, held, one, force = false) {
  if (!one?.seen || protectedDeskMaterial(held.materials[one.name])) return;
  held.materialLoads ||= {}; held.materialErrors ||= {};
  if (held.materialLoads[one.name]) return held.materialLoads[one.name];
  if (!force && held.materials[one.name]?.loadedSeen === one.seen) return;
  if (held.materialErrors[one.name]) held.drawn = '';
  delete held.materialErrors[one.name];
  const loading = (async () => {
    try {
      const material = await ask('drafts/card', { path, name: one.name });
      if (!Number.isInteger(material.revision)) throw new Error('This material is not ready to open yet.');
      if (list(held.view?.cards).find(card => card.name === one.name)?.seen !== one.seen) return;
      let current = held.materials[one.name];
      if (protectedDeskMaterial(current)) return;
      if (current) {
        if (JSON.stringify(current.view) !== JSON.stringify(material) || current.loadedSeen !== one.seen) held.drawn = '';
        current.view = material; current.loadedSeen = one.seen;
      }
      else {
        held.drawn = '';
        current = held.materials[one.name] = { id: JSON.stringify([path, one.name]), view: material,
          loadedSeen: one.seen, pending: {}, notes: {}, session: String(Date.now()) + Math.random(), tab: 'draft' };
        recoverDeskMaterial(path, current);
      }
      current.loadedState = one.state;
    } catch (failure) { held.materialErrors[one.name] = failure.message; held.drawn = ''; }
    finally { delete held.materialLoads[one.name]; }
  })();
  held.materialLoads[one.name] = loading;
  return loading;
}

async function loadDeskMaterials(path, held, found) {
  const card = selectedDeskCard(found, held);
  const cached = held.materials[card?.name];
  // A background rewrite can change working status before it changes the file hash.
  await loadDeskMaterial(path, held, card, Boolean(cached?.view?.working || card?.state === 'writing'
    || (cached && cached.loadedState !== card?.state)));
}

function ensureDeskMaterial(held, one) {
  if (!one?.seen || protectedDeskMaterial(held.materials[one.name])
      || held.materials[one.name]?.loadedSeen === one.seen || held.materialLoads?.[one.name]
      || held.materialErrors?.[one.name]) return;
  const path = view.path, turn = view.turn;
  void loadDeskMaterial(path, held, one).then(() => {
    if (view.path === path && view.turn === turn && view.screen === 'run' && !view.busy && !view.sheet) paintDesk(false);
  });
}

function deskMaterialLoading(found, held) {
  if (!found.seen) return null;
  const problem = held.materialErrors?.[found.name];
  const box = make('div', 'card-part');
  box.setAttribute('role', problem ? 'alert' : 'status');
  add(box, make('p', '', problem ? 'Could not open this material. ' + problem : 'Opening ' + cardTitle(found).toLowerCase() + '…'));
  if (problem) add(box, capsule('Try opening again', 'quiet', async () => {
    const path = view.path, turn = view.turn;
    const loading = loadDeskMaterial(path, held, found, true);
    paintDesk(false);
    await loading;
    if (view.path === path && view.turn === turn && view.screen === 'run' && !view.sheet) paintDesk(false);
  }, 'desk-load-retry ' + found.name));
  return box;
}

function deskMaterialChanged(material) {
  const item = deskItem(material.id), held = deskHeld(item.path);
  if (material.view.desk) {
    held.view = material.view.desk;
    material.loadedSeen = list(held.view.cards).find(one => one.name === item.name)?.seen;
    if (held.materialErrors) delete held.materialErrors[item.name];
  }
  held.drawn = '';
  if (view.path === item.path && view.screen === 'run') paintDesk(false);
}

async function shareDesk(path) {
  const held = DESK.held[path];
  if (!held || !Object.keys(held.materials).length) return;
  try {
    await flushDesk(held);
    await send('drafts/share', { path }, { keepalive: true });
  } catch (_) { /* The next change will share what remains. */ }
}

// The level a desk shows, and whether a phone shows its Sources in place of the cards.
// Where the level shown stands, from the runner's one standing: how many of its materials
// are Ready, still to write, drafts to mark ready, or need attention or a decision. A
// material is Ready on its own; the level is complete once all of its materials are.
function levelStanding(found, level) {
  const counts = found.standing && found.standing.levels && found.standing.levels[level || ''];
  if (!counts || !counts.materials) return null;
  const cards = list(found.cards).filter(one => (one.level || '') === (level || '') && one.state !== 'left-out');
  const available = cards.filter(one => one.seen).length;
  const remaining = cards.filter(one => !one.seen);
  const parts = [counts.ready + ' of ' + counts.materials + ' marked ready'];
  // While the rest is still being written, a finished draft is only ready to read: the line
  // above already counts it, and nothing here should say the training waits on the person.
  if (counts.drafts && found.standing.state === 'needs-you') parts.push(count(counts.drafts, 'draft', 'drafts') + ' awaiting your review');
  if (counts.attention) parts.push(counts.attention + (counts.attention === 1 ? ' needs' : ' need') + ' attention');
  if (counts.decision) parts.push(counts.decision + (counts.decision === 1 ? ' needs' : ' need') + ' your decision');
  const node = make('section', 'desk-level-standing');
  node.setAttribute('aria-label', level ? 'Review level ' + level : 'Review materials');
  // One line says where the level stands; what is still being written is a detail under it.
  const left = remaining.length ? add(make('details', 'desk-level-left'),
    make('summary', '', 'What is left'),
    make('p', 'quiet', 'Still to write: ' + remaining.map(one => cardTitle(one) + ' (' + (DESK_WORDS.tabs[one.state] || 'Queued').toLowerCase() + ')').join(', ') + '.'),
    make('p', 'quiet', 'Read each finished draft and mark it ready now, on its card or together with the others you have read.')) : null;
  if (left) {
    left.dataset.key = 'desk-level-left ' + (level || '');
    left.querySelector('summary').dataset.key = 'desk-level-left-toggle ' + (level || '');
  }
  add(node, make('h2', 'section-title', level ? 'Review materials · Level ' + level : 'Review materials'),
    make('p', 'row-title', count(available, 'draft', 'drafts') + ' available'
      + (remaining.length ? ' · ' + remaining.length + (found.progress?.running ? ' being written' : ' queued') : '')),
    make('p', 'quiet', parts.join(' · ') + '.'),
    left);

  return node;
}

function readyExplanation() {
  const node = make('details','desk-ready-explanation');node.dataset.key='desk-ready-explanation';
  return add(node,make('summary','','About Ready and delivery'),make('p','quiet',
    'Ready is your approval of the version you read. A level is complete once all its materials are ready. '
    + 'Edit, check or download each material on its own. Google Docs and delivery remain separate choices.'));
}

// The tabs inside one material: its sections, a slide's tasks. Reading navigation never
// approves or starts work. On a phone the tabs are one row that scrolls sideways, and
// choosing one brings what it shows into view.
function workspaceTabs(label, options, selected, choose, key) {
  const bar = make('div', 'desk-workspace-tabs');
  bar.setAttribute('role', 'tablist'); bar.setAttribute('aria-label', label);
  const chosen = (index) => {
    choose(options[index].id);
    const tab = byId(key + '-' + index);
    if (tab) tab.focus({ preventScroll: true });
    revealTabs(tab);
  };
  options.forEach((option, index) => {
    const go = capsule(option.label, 'quiet', () => chosen(index), key + ' ' + index);
    go.setAttribute('role', 'tab'); go.id = key + '-' + index;
    go.setAttribute('aria-selected', String(option.id === selected));
    go.tabIndex = option.id === selected ? 0 : -1;
    go.setAttribute('aria-controls', key + '-panel');
    if (/ · Writing$/.test(option.label)) go.dataset.making = 'true';   // shimmers while it is made
    go.addEventListener('keydown', event => {
      const step = {ArrowRight: 1, ArrowLeft: -1}[event.key];
      if (!step && !['Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? options.length - 1
        : (index + step + options.length) % options.length;
      chosen(next);
    });
    bar.append(go);
  });
  return bar;
}

// After a tab is chosen: its row scrolls sideways to it, and, when what it shows would start
// below the first screen, the page scrolls so the tabs sit just under the toolbar.
function revealTabs(tab) {
  const bar = tab && tab.parentNode;
  if (!bar || typeof bar.getBoundingClientRect !== 'function') return;
  if (bar.scrollWidth > bar.clientWidth) {
    bar.scrollLeft = Math.max(0, tab.offsetLeft - (bar.clientWidth - tab.offsetWidth) / 2);
  }
  // On a phone the tabs always go to the top: what they show starts under them. Elsewhere
  // only when its first lines (about 10rem of it) would be out of view.
  const panel = byId(tab.getAttribute('aria-controls'));
  const toolbar = byId('toolbar').getBoundingClientRect();
  const top = bar.getBoundingClientRect().top;
  const shown = panel ? panel.getBoundingClientRect().top + 160 : top;
  if (narrow() || shown > window.innerHeight || top < toolbar.bottom) {
    window.scrollBy(0, top - toolbar.bottom - 8);
  }
}

function workspacePanel(key, index, node) {
  const panel = make('section', 'stack'); panel.id = key + '-panel';
  panel.setAttribute('role', 'tabpanel'); panel.setAttribute('aria-labelledby', key + '-' + index);
  return add(panel, node);
}

function cardTitle(found) {
  const kind = DESK_WORDS.kinds[found.kind] || capital(found.kind);
  const ident = String(found.name).split('@')[0].split(':')[1];
  return ident && ident !== 'main' ? kind + ' “' + ident + '”' : kind;
}

function headingId(name) {
  return 'desk-card-' + String(name).replace(/[^A-Za-z0-9_-]/g, '-');
}

// What a material is called in a sentence: "this guide", "the plan".
function deskNoun(found) {
  return { blueprint: 'plan', document: 'guide', brief: 'brief', deck: 'deck',
    scenario: 'scenario', yoodli: 'Yoodli layout' }[found.kind] || 'material';
}

// What Mark this level ready would mark: the level's drafts, each with the version shown.
function levelWaiting(cards) {
  return list(cards).filter(one => one.state === 'draft' && one.seen);
}

function levelCanBeReviewed(cards) {
  const selected = list(cards).filter(one => one.state !== 'left-out');
  return selected.length > 0 && selected.every(one => one.seen && ['draft', 'ready'].includes(one.state));
}

// What was checked for you, from the checks that take milliseconds.
function checkedPart(checks, name, description = '') {
  const passed = Number(checks && checks.passed) || 0;
  const problems = list(checks && checks.problems);
  if (!passed && !problems.length) return null;
  if (!problems.length) {
    const details = make('details', 'desk-checks'); details.dataset.key = 'desk-checks ' + name;
    return add(details, make('summary', 'quiet', 'Checked for you: ' + count(passed, 'check passed', 'checks passed') + '.'),
      make('p', 'quiet', description || 'Automatic checks passed. Mark ready is still your review decision.'));
  }
  const node = make('div', 'card-part');
  add(node, make('p', 'quiet', 'Checked for you: ' + count(passed, 'check passed', 'checks passed')
    + (problems.length ? '; ' + count(problems.length, 'check', 'checks') + ' did not.' : '.')));
  const said = problems.flatMap((problem) => list(problem.problems).map(String));
  if (said.length) add(node, bullets(said, 'reasons'));
  return node;
}

// What updating a held card makes it again from, in the words of its sentence.
function updateLabel(found) {
  const from = /^Built from an earlier (.+?)\./.exec(found.says || '');
  return from ? 'Update from the ' + from[1] : 'Update it';
}

function deskCard(found) {
  if (found.state === 'left-out') return make('p', 'quiet desk-left-out', found.says);
  const node = card(cardTitle(found), 'desk-card' + (['held', 'needs'].includes(found.state)
    ? ' card-needs' : ''));
  const heading = node.querySelector('.card-title');
  heading.id = headingId(found.name);
  heading.dataset.key = heading.id;
  heading.tabIndex = -1;
  node.setAttribute('aria-labelledby', heading.id);
  const actions = list(found.actions);
  const press = (label, route, sent, key) => {
    const control = capsule(label, '', () => deskDecide(route, sent, control), key);
    return control;
  };
  const bar = make('div', 'bar');
  // Each finished draft is the person's to mark as soon as it is written: what comes after
  // is built from it. Only marking the whole level at once waits for the level's drafts.
  if (actions.includes('ready')) {
    const mark = press(view.run?.guide_first && found.kind === 'document' ? 'Approve guide' : 'Mark ready', 'ready', { name: found.name, seen: found.seen },
      'desk-ready ' + found.name);
    if (!view.sheet && !view.run?.problem && !view.run?.question && !view.after && !deskHeld(view.path).unsent && !view.run?.outline?.waiting && !adding(view.run)) {
      mark.classList.add('button-filled');
    }
    bar.append(mark);
  }
  // The way back from Ready, on purpose: quiet, and bound to the version shown. What the
  // Document Library keeps is said beside it.
  if (actions.includes('draft')) {
    const back = capsule('Return to draft', 'quiet', () => deskDecide('draft',
      { seen: { [found.name]: found.seen } }, back), 'desk-draft ' + found.name);
    if ((deskHeld(view.path).view?.library || {})[found.name]?.state === 'kept') {
      back.setAttribute('aria-describedby', headingId(found.name) + '-library');
    }
    bar.append(back);
  }
  if (actions.includes('update')) {
    const update = capsule(updateLabel(found), '', () => {
      if (['document', 'brief', 'deck'].includes(found.kind)) previewUpdate(found);
      else deskDecide('update', { name: found.name }, update);
    }, 'desk-update ' + found.name);
    bar.append(update);
  }
  if (actions.includes('keep')) {
    bar.append(press('Keep as it is', 'keep', { name: found.name, seen: found.seen },
      'desk-keep ' + found.name));
  }
  if (actions.includes('send')) {
    bar.append(press('Send to its copies', 'send', { name: found.name },
      'desk-send ' + found.name));
  }
  if (actions.includes('download')) {
    const download = downloadButton(found);
    if (narrow()) { download.setAttribute('aria-label', download.getAttribute('aria-label') || download.textContent); download.textContent = 'Download'; }
    bar.append(download);
  }
  // A deck waiting for its slide text to be approved: nothing is writing it, and the one
  // way on is the decision, which this takes the person straight to.
  const text = view.run && view.run.outline;
  if (!view.run?.guide_first && found.state === 'decide' && text && text.content_first && text.waiting) {
    // Quiet: the approval itself holds the screen's one filled button.
    bar.append(capsule('Review slide text', 'quiet', () => {
      const review = byId('slide-text-review');
      const title = review && review.querySelector('h2, h3');
      if (title) { title.tabIndex = -1; title.focus(); }
    }, 'desk-text ' + found.name));
  }
  const held = deskHeld(view.path), cached = held.materials[found.name];
  const material = cached && (protectedDeskMaterial(cached) || cached.loadedSeen === found.seen) ? cached : null;
  if (material && found.kind === 'document' && deskCanChange() && !material.view.readonly) {
    const menu = make('details', 'menu'); menu.dataset.key = 'whole-menu ' + found.name;
    const again = capsule('Write the whole guide again', 'quiet', () => {
      menu.open = false;
      return deskKit.job(material, again, 'drafts/write-whole', {});
    });
    again.disabled = !!material.view.working;
    const summary = make('summary', 'button button-quiet', narrow() ? 'More' : 'Guide actions');
    summary.setAttribute('aria-label', 'Guide actions');
    const download = view.run?.guide_first && Array.from(bar.children).find(item => item.dataset.key === 'desk-download ' + found.name);
    bar.append(add(menu, summary, add(make('div', 'menu-list'), download, again)));
  }
  const editing = found.kind === 'deck' ? deckParts(found) : material ? materialParts(material, found) : deskMaterialLoading(found, held);
  const compact = found.seen && ['draft', 'ready'].includes(found.state)
    && !list(found.needs).length && (!list(found.notes).length || found.kind === 'deck')
    && !list(found.checks?.problems).length;
  if (compact) {
    node.classList.add('desk-card-compact');
    const status = found.kind === 'document' && view.run?.guide_first && found.checks?.passed ? DESK_WORDS.tabs[found.state]
      : found.checks?.passed ? DESK_WORDS.tabs[found.state]
      + (found.state === 'draft' ? ' · Available to read' : ' · Approved by you') : found.says;
    node.replaceChildren(add(make('div', 'desk-material-head'),
      add(make('div', 'desk-material-title'), heading, state(DESK_WORDS.beads[found.state] || 'none', status)),
      bar.childNodes.length ? bar : null));
    if (view.run?.guide_first && found.kind === 'document' && material && !deskEditing(material, found)) {
      node.classList.add('guide-heading');
      const tools = editing.querySelector('.guide-tools');
      if (tools) {
        const controls = tools.querySelector('.bar');
        if (controls) bar.prepend(controls);
      }
      // Keep decisions next to the end of the review, with a shortcut for a returning author.
      const mark = Array.from(bar.children).find(item => item.dataset.key === 'desk-ready ' + found.name);
      if (mark) {
        const decision = add(make('div', 'guide-decision'), make('p','quiet',
          'Approval covers the entire saved guide. Slide design has its own approval.'), mark);
        editing.append(decision);
        const jump = capsule('Jump to approval', 'quiet', () => {
          if (menu) menu.closest('details').open = false;
          mark.focus({preventScroll:true}); mark.scrollIntoView({block:'center'});
        }, 'guide-approval ' + found.name);
        const menu = bar.querySelector('.menu-list');
        if (menu) menu.prepend(jump);
        else bar.append(jump);
      }
    }
    // Keep the reading and editing tools next to the title. Checks stay with the material.
    add(editing || node, checkedPart(found.checks, found.name, found.says), deskLibraryKept(found));
  } else add(node, state(DESK_WORDS.beads[found.state] || 'none', found.says),
    checkedPart(found.checks, found.name), bar.childNodes.length ? bar : null, deskLibraryKept(found));
  if (list(found.needs).length) add(node, add(make('details', 'card-part'),
    make('summary', '', 'What waits on you'), bullets(found.needs, 'reasons')));
  // What the review left after its one pass of fixes: to read, collapsed, never a stop.
  if (list(found.notes).length) {
    const notes = add(make('details', 'card-part'),
      make('summary', '', 'Review notes (' + found.notes.length + ')'),
      make('p', 'quiet', 'The review fixed what it could and left these. Nothing here waits on you.'),
      bullets(found.notes, 'reasons'));
    notes.dataset.key = found.name + ':review-notes';
    add(compact && editing ? editing : node, notes);
  }
  if (found.kind === 'blueprint') add(node, updateChainPart(found.level));
  return editing ? add(make('div', 'desk-material-group stack'), node, editing) : node;
}

function updateChainPart(level) {
  if (!deskCanChange()) return null;
  const updates = deskHeld(view.path).view?.sources?.updates;
  if (!updates) return null;
  const chain = updates.chain;
  if (chain?.status === 'working' && (level === undefined || chain.level == null || chain.level === level)) {
    const stop = capsule('Stop updates', 'quiet', () =>
      deskDecide('stop-updates', { chain: chain.id }, stop, { flush: false }));
    return add(make('div', 'card-part'),
      make('p', 'quiet', 'Updating in order. Stop leaves the update under way to finish.'), stop);
  }
  const preview = level === undefined ? updates.all : updates.levels?.[level];
  if (!preview?.names?.length || updates.busy) return null;
  const label = level === undefined ? 'Update every level' : 'Update everything below';
  return add(make('div', 'card-part'), bullets(preview.names),
    make('p', 'quiet', preview.price), capsule(label, 'quiet', async () => {
      const path = view.path;
      try {
        await flushDesk(deskHeld(path));
        const fresh = await ask('drafts', { path });
        if (view.path !== path) return;
        deskHeld(path).view = fresh;
        const priced = level === undefined ? fresh.sources?.updates?.all
          : fresh.sources?.updates?.levels?.[level];
        if (!priced?.names?.length) throw new Error('Nothing needs updating now.');
        const go = capsule('Update', 'filled', async () => {
          const result = await deskDecide('update-all', level === undefined ? {} : { level }, go);
          if (result) closeSheet();
        });
        DESK.kitSheet = [sheetTitle(label), make('h3', 'sheet-part', '1. Materials to update'),
          bullets(priced.names), make('p', 'quiet', 'Newly affected materials follow in order. You can stop the waiting updates.'),
          make('h3', 'sheet-part', '2. Estimated price'), make('p', '', priced.price),
          add(make('div', 'bar'), go, capsule('Cancel', 'quiet', () => closeSheet()))];
        openSheet('desk-kit', '')();
      } catch (failure) {
        deskHeld(path).said = failure.message;
        paintDesk(false);
      }
    }));
}

// Slide cards keep their writing opaque; approval, History and looks use the shared sheet.
// The slide being looked at (`first`) is fetched before any other.
function slidePicture(found, number, section, first = false) {
  return pictureAt({ path: view.path, artifact: found.name, number,
    ...(section ? { section } : {}) }, section ? 'Look sample ' + number : 'Slide ' + number,
    found.seen, { again: true, first });
}

function slideWordsText(value) {
  return typeof value === 'object' && value ? value.text || '' : value || '';
}

function slideWordsLines(words) {
  return [words.title, words.subtitle,
    ...list(words.points).map((point) => [point.label, point.text].filter(Boolean).join(': ')),
    slideWordsText(words.caveat), slideWordsText(words.source), words.notes].filter(Boolean).join('\n');
}

function deckOutline(found) {
  const held = deskHeld(view.path); held.outlines ||= {};
  const original = list(found.outline?.slides || found.slides);
  let edit = held.outlines[found.name];
  if (!edit || edit.seen !== found.seen) edit = held.outlines[found.name] = {
    seen: found.seen, work: JSON.parse(JSON.stringify(original)), priced: '' };
  const editable = !held.view.readonly && found.local && found.change?.status !== 'working';
  const rows = make('ol', 'plain');
  const said = make('p', 'quiet'); said.setAttribute('role', 'status');
  const error = noticeBox('alert');
  const now = () => JSON.stringify(edit.work);
  const changed = () => now() !== JSON.stringify(original);
  const save = capsule('Save outline', 'filled', async () => {
    if (edit.priced !== now()) {
      await price();
      if (edit.priced !== now()) return;
    }
    const sent = { level: found.level, slides: edit.work, seen: found.seen };
    const result = await deskDecide('deck-outline', sent, save);
    if (!result) { say(error, held.said); return; }
    slideWordResult(found, {}, sent, result, () => { delete held.outlines[found.name]; });
  });
  const price = async () => {
    save.disabled = true; say(error, '');
    const asked = now(); edit.asking = asked;
    const result = await deskDecide('deck-outline-price', { level: found.level,
      slides: JSON.parse(asked), seen: found.seen });
    if (edit.asking !== asked) return;
    if (!result) { say(error, held.said); save.disabled = !editable || !changed(); return; }
    edit.priced = asked; said.textContent = result.price;
    save.disabled = !editable || !changed();
  };
  const paint = () => {
    rows.replaceChildren();
    save.disabled = !editable || !changed();
    edit.work.forEach((slide, index) => {
      const row = make('li', 'outline-slide');
      row.append(make('p', 'quiet', 'Slide ' + (index + 1)));
      if (editable) {
        const box = make('input', 'input'); box.value = slide.title; box.maxLength = 300;
        box.dataset.key = 'outline-title-' + index;
        box.setAttribute('aria-label', 'Outline title of slide ' + (index + 1));
        box.addEventListener('input', () => { slide.title = box.value;
          if (!original.some((item) => item.id === slide.id)) slide.understand = box.value;
          save.disabled = !editable || !changed(); });
        box.addEventListener('change', price);
        row.append(add(make('label', 'field'), make('span', 'field-label', 'Title'), box));
      } else row.append(make('p', 'row-title', slide.title));
      add(row, make('p', 'desk-plain', slideWordsLines({ ...slide, title: '' })),
        make('p', '', slide.understand || ''),
        make('p', 'quiet', 'Serves: ' + list(slide.sources || slide.serves).join(', ')));
      if (editable) {
        const move = (by) => { const [one] = edit.work.splice(index, 1);
          const next = index + by;
          edit.work.splice(next, 0, one); paint(); price();
          focusKey('outline-' + (by < 0 ? 'up-' : 'down-') + next) || focusKey('outline-title-' + next); };
        const up = capsule('Move up', 'quiet', () => move(-1), 'outline-up-' + index); up.disabled = index === 0;
        const down = capsule('Move down', 'quiet', () => move(1), 'outline-down-' + index); down.disabled = index === edit.work.length - 1;
        const remove = capsule('Remove slide', 'quiet', () => { edit.work.splice(index, 1); paint(); price();
          focusKey('outline-remove-' + Math.min(index, edit.work.length - 1))
            || focusKey('outline-title-' + Math.min(index, edit.work.length - 1)); }, 'outline-remove-' + index);
        remove.disabled = edit.work.length < 2;
        up.setAttribute('aria-label', 'Move up: ' + slide.title);
        down.setAttribute('aria-label', 'Move down: ' + slide.title);
        remove.setAttribute('aria-label', 'Remove slide: ' + slide.title);
        row.append(add(make('div', 'bar'), up, down, remove));
      }
      rows.append(row);
    });
  };
  const adding = make('div', 'paper stack');
  if (editable) {
    const title = make('input', 'input'); title.maxLength = 300;
    const objectives = make('input', 'input');
    const notes = make('textarea', 'input'); notes.rows = 3; notes.maxLength = 2000;
    const field = (label, box) => { box.setAttribute('aria-label', label);
      adding.append(add(make('label', 'field'), make('span', 'field-label', label), box)); };
    field('A new slide’s title', title); field('Objectives for the new slide', objectives);
    adding.append(make('p', 'quiet', 'Choose objectives separated by commas: '
      + [...new Set(original.flatMap((slide) => list(slide.sources)))].join(', ')));
    field('What the presenter says on it', notes);
    adding.append(make('p', 'quiet', 'Speaker notes are required for a deck presented live.'));
    adding.append(capsule('Add slide', 'quiet', () => {
      if (found.outline_delivery === 'live' && !notes.value.trim()) {
        say(error, 'Write what the presenter says on this slide.'); return;
      }
      if (!title.value.trim() || !objectives.value.trim()) {
        say(error, 'Give the new slide a title and the objectives it serves.'); return;
      }
      const base = 'added-' + (title.value.toLowerCase().replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '').slice(0, 35) || 'slide');
      let id = base, number = 2;
      while (edit.work.some((slide) => slide.id === id)) {
        const suffix = '-' + number++;
        id = base.slice(0, 41 - suffix.length) + suffix;
      }
      const slide = { id, kind: 'content', title: title.value.trim(), understand: title.value.trim(),
        relation: 'none', rhythm: 'breathing', points: [],
        sources: objectives.value.split(',').map((value) => value.trim()).filter(Boolean),
        ...(notes.value.trim() ? { notes: notes.value.trim() } : {}) };
      const closing = edit.work.findIndex((item) => item.kind === 'closing');
      edit.work.splice(closing < 0 ? edit.work.length : closing, 0, slide);
      title.value = ''; objectives.value = ''; notes.value = ''; paint(); price();
    }));
  }
  paint();
  DESK.kitSheet = [sheetTitle('Slide text'), make('p', '', 'Each slide’s words, in order. Saving redraws only changed sections.'),
    rows, adding, said, error, add(make('div', 'bar'), editable ? save : null,
      editable ? capsule('Put it back as it was', 'quiet', () => { edit.work = JSON.parse(JSON.stringify(original));
        edit.priced = ''; said.textContent = ''; say(error, ''); paint(); }) : null,
      capsule('Close', 'quiet', () => closeSheet()))];
  openSheet('desk-kit', '')();
}

function wholeDeckNote(found) {
  const held = deskHeld(view.path); held.deckNotes ||= {};
  const box = make('textarea', 'input'); box.rows = 3; box.maxLength = 4000;
  box.setAttribute('aria-label', 'Note for the whole deck'); box.value = held.deckNotes[found.name] || '';
  box.dataset.key = found.name + ':whole-note';
  box.addEventListener('input', () => { held.deckNotes[found.name] = box.value; });
  const go = capsule('Revise the whole deck', 'quiet', async () => {
    const result = await deskDecide('deck-note', { level: found.level, seen: found.seen, note: box.value }, go);
    if (result) delete held.deckNotes[found.name];
  });
  go.disabled = found.change?.status === 'working';
  const node = add(card('Note for the whole deck'), box, make('p', 'quiet', found.look_price), go);
  if (found.change) {
    const progress = make('p', '', found.change.done + ' of ' + found.change.total + ' sections'
      + (found.change.status === 'stopped' ? ' · Stopped' : found.change.status === 'done' ? ' · Done' : ''));
    progress.setAttribute('role', 'status'); node.append(progress);
    if (found.change.status === 'working') node.append(capsule('Stop deck change', 'quiet', () =>
      deskDecide('deck-stop', { level: found.level })));
  }
  return node;
}

function slideSelectionBar(found) {
  const bar = make('div', 'desk-selection glass'); bar.hidden = true;
  bar.setAttribute('role', 'toolbar'); bar.setAttribute('aria-label', 'Change selected slide words');
  const selected = (slide, field, box, savedText) => {
    const start = box.selectionStart, end = box.selectionEnd;
    if (start === end) { bar.hidden = true; return; }
    const passage = box.value.slice(start, end);
    const run = async (action, instruction = '') => {
      if (box.value !== savedText) { toast('Save this field before changing a selection.'); return; }
      const answer = await deskDecide('slide-selection', { level: found.level, slide: slide.id,
        field, action, start, passage, text: box.value, seen: found.seen, instruction });
      if (answer) bar.hidden = true;
    };
    bar.replaceChildren(...[['rephrase', 'Rephrase'], ['shorten', 'Shorten'], ['expand', 'Expand'],
      ['fix', 'Fix']].map(([action, label]) => capsule(label, 'quiet', () => run(action))),
      capsule('Ask…', 'quiet', () => {
        const question = make('textarea', 'input'); question.rows = 2;
        question.setAttribute('aria-label', 'What should change in the selected text?');
        bar.replaceChildren(question, capsule('Go', 'quiet', () => run('ask', question.value)),
          capsule('Cancel', 'quiet', () => { bar.hidden = true; }));
      }));
    bar.hidden = false;
  };
  return { bar, selected };
}

function deckParts(found) {
  const area = make('div', 'stack desk-slide-cards');
  const ours = deskCanChange();
  const selection = slideSelectionBar(found);
  const deckActions = add(make('details', 'card-part'), make('summary', '', 'Deck actions'));
  deckActions.dataset.key = found.name + ':deck-actions';
  if (ours) area.append(selection.bar);
  const rebranded = rebrandStatus(found);
  if (rebranded) area.append(rebranded);
  if (list(found.slides).length) deckActions.append(capsule('Review slide text', 'quiet', () => deckOutline(found)));
  if (ours && found.local && list(found.slides).length) deckActions.append(add(make('details', 'card-part'),
    make('summary', '', 'Change the whole deck'), wholeDeckNote(found)));
  if (found.selection) {
    const job = found.selection, result = job.result;
    const status = make('p', 'quiet', job.error || (['queued', 'working'].includes(job.status)
      ? job.says : result?.error || (result?.cancelled ? 'Selected words discarded.' : result?.fits
        ? 'Selected words saved.' : result?.approval || result?.fits === false
          ? 'Selected words are ready to review.' : 'This selection did not finish. Select the words again.')));
    status.setAttribute('role', job.error || result?.error ? 'alert' : 'status'); area.append(status);
    if (ours && result && (result.approval || result.fits === false)) area.append(
      capsule('Review selected words', 'quiet', () => slideWordResult(found,
        list(found.slides).find((slide) => slide.id === job.part),
        { ...result.sent, selection: job.id }, result, () => {})));
  }
  if (ours && list(found.slides).length) {
    const again = capsule(found.local ? 'Try another look' : 'Draw it here', 'quiet', async () => {
      if (!found.local) return deskDecide('draw-here', { level: found.level, seen: found.seen }, again);
      const answer = await deskDecide('look-samples', { level: found.level }, again);
      if (answer) lookSheet(found, answer.look);
    });
    // Offered once the deck is drawn here, and only where there is another brand to choose.
    const rebrand = list(found.rebrand?.skills).length || (found.local && brandOptions(found).length > 1)
      ? capsule('Change brand', 'quiet', () => deckBrandSheet(found), found.name + ':deck-brand') : null;
    add(deckActions, add(make('div', 'bar'), again, rebrand), make('p', 'quiet', found.look_price));
  }
  const slides = list(found.slides), heldDeck = deskHeld(view.path);
  heldDeck.slide ||= {};
  heldDeck.slideTask ||= {};
  const issues = list(found.proposals?.review?.items).filter(item => item.state === 'open' && item.present !== false);
  heldDeck.slide[found.name] ||= readingPosition(found.name);
  if (slides.length && !slides.some(slide => slide.id === heldDeck.slide[found.name])) {
    if (heldDeck.slide[found.name]) area.append(make('p','quiet','The saved slide changed. Showing slide 1.'));
    readingPosition(found.name, slides[0].id);
    heldDeck.slide[found.name] = slides[0]?.id;
  }
  const preview = make('div', 'desk-slide-preview');
  if (slides.length) {
    const label = make('label', 'field'), select = make('select', 'input');
    select.setAttribute('aria-label', 'Slide to review');
    select.dataset.key = found.name + ':slide-to-review';
    for (const slide of slides) {
      const option = make('option', '', slide.number + '. ' + slide.title
        + (issues.some(item => item.part === slide.id) ? ' · Review note' : ''));
      option.value = slide.id; select.append(option);
    }
    select.value = heldDeck.slide[found.name];
    select.addEventListener('change', () => {
      heldDeck.slide[found.name] = select.value;
      readingPosition(found.name, select.value);
      // This is an in-place review choice, not navigation to another page.
      // Keep the selector mounted, including its focus and viewport position.
      selection.bar.hidden = true;
      preview.replaceChildren(renderSlide());
      // The slide turned away from lets go of its picture.
      tidyPictures();
    });
    // Back and Next walk the deck in order; the list still jumps to any slide.
    const turn = (by) => {
      const to = slides[slides.findIndex(slide => slide.id === select.value) + by];
      if (!to) return;
      select.value = to.id;
      select.dispatchEvent(new Event('change'));
    };
    const back = capsule('Previous', '', () => turn(-1), found.name + ':slide-back');
    const next = capsule('Next', '', () => turn(1), found.name + ':slide-next');
    back.setAttribute('aria-label', 'Previous slide'); next.setAttribute('aria-label', 'Next slide');
    const place = make('span', 'field-label', '');
    const ends = () => {
      const index = slides.findIndex(slide => slide.id === select.value);
      back.disabled = index <= 0; next.disabled = index >= slides.length - 1;
      place.textContent = 'Slide to review · ' + (index + 1) + ' of ' + slides.length;
    };
    select.addEventListener('change', ends);
    ends();
    area.append(add(make('div', 'desk-reading-tools'), add(label, place, select),
      add(make('div', 'bar desk-section-navigation'), back, next)));
  }
  function renderSlide() {
    const slide = slides.find(slide => slide.id === heldDeck.slide[found.name]);
    const node = card(slide.number + '. ' + slide.title, 'desk-slide-card');
    const title = node.querySelector('.card-title');
    if (title) title.classList.add('offscreen');
    const picture = make('div', 'stack desk-slide-canvas');
    picture.setAttribute('aria-label', 'Slide preview');
    const changes = make('div', 'stack');
    if (slide.picture) picture.append(slidePicture(found, slide.number, undefined, true));
    else picture.append(make('p', 'quiet', 'Words only. The drawing is kept on the computer that made it.'));
    const history = capsule(slide.history ? 'History (' + slide.history + ')' : 'History',
      'quiet', () => slideHistory(found, slide));
    history.disabled = !slide.history;
    const words = make('div', 'stack');
    if (found.state === 'ready' && ours && found.local) words.append(readyEditWarning(found));
    const fields = [['title', 'Title'], ['subtitle', 'Subtitle']];
    list(slide.points).forEach((point, i) => fields.push(
      ['points[' + i + '].label', 'Point ' + (i + 1) + ' label'],
      ['points[' + i + '].text', 'Point ' + (i + 1) + ' text']));
    fields.push(['caveat', 'Caveat'], ['source', 'Source'], ['notes', 'Speaker notes']);
    const fieldSavers = [];
    let saveAll = null;
    const syncSlideDirty = () => {
      for (const item of fieldSavers) item.sync();
      if (saveAll) saveAll.disabled = !fieldSavers.some(item => item.isDirty());
    };
    for (const [field, label] of fields) {
      const match = /^points\[(\d+)\]\.(label|text)$/.exec(field);
      const text = slideWordsText(match ? slide.points[Number(match[1])][match[2]] : slide[field]);
      if (!ours || !found.local) {
        if (field !== 'title' && text) add(words, make('p', 'sheet-part', label), make('p', 'desk-plain', text));
        continue;
      }
      const box = make('textarea', 'input');
      box.rows = field === 'notes' ? 3 : 2;
      box.maxLength = field === 'notes' ? 4000 : 2000;
      box.value = text;
      box.setAttribute('aria-label', 'Slide ' + slide.number + ' ' + label.toLowerCase());
      box.dataset.key = found.name + ':' + slide.id + ':' + field;
      const saved = deskHeld(view.path);
      saved.slideText ||= {};
      if (saved.slideText[box.dataset.key] !== undefined) box.value = saved.slideText[box.dataset.key];
      const isDirty = () => box.value !== text;
      const dirtyNote = make('span', 'quiet', 'Unsaved');
      dirtyNote.hidden = !isDirty();
      const go = capsule('Save ' + label.toLowerCase(), 'quiet', async () => {
        const sent = { level: found.level, slide: slide.id, seen: found.seen, field, text: box.value };
        const answer = await deskDecide(field === 'notes' ? 'slide-speaker-notes' : 'slide-words', sent, go);
        if (answer) slideWordResult(found, slide, sent, answer, () => {
          delete saved.slideText[box.dataset.key];
          syncSlideDirty();
        });
      });
      const sync = () => {
        const dirty = isDirty();
        go.disabled = !dirty;
        dirtyNote.hidden = !dirty;
      };
      sync();
      // One of several saved in a row (Save all changes). Each save keeps a new version of
      // the deck, so it is sent against `seen`, the version the save before it left (the
      // first against the one shown here), and answers with the version it left, or false
      // when it did not save.
      const saveField = async (seen) => {
        if (!isDirty()) return seen;
        const sent = { level: found.level, slide: slide.id, seen, field, text: box.value };
        const answer = await deskDecide(field === 'notes' ? 'slide-speaker-notes' : 'slide-words', sent, go);
        if (!answer) return false;
        await slideWordResult(found, slide, sent, answer, () => {
          delete saved.slideText[box.dataset.key];
          syncSlideDirty();
        });
        if (saved.slideText[box.dataset.key] !== undefined) return false;
        return list(answer.cards).find(one => one.name === found.name)?.seen || seen;
      };
      fieldSavers.push({ isDirty, sync, save: saveField });
      box.addEventListener('input', () => {
        if (box.value === text) delete saved.slideText[box.dataset.key];
        else saved.slideText[box.dataset.key] = box.value;
        syncSlideDirty();
      });
      for (const event of ['select', 'mouseup', 'keyup']) box.addEventListener(event,
        () => selection.selected(slide, field, box, text));
      add(words, add(make('label', 'field'), make('span', 'field-label', label), box),
        add(make('div', 'bar'), go, dirtyNote));
    }
    if (ours && found.local && fieldSavers.length) {
      saveAll = capsule('Save all changes', '', async () => {
        let seen = found.seen;
        for (const item of fieldSavers.filter(one => one.isDirty())) {
          seen = await item.save(seen);
          if (!seen) break;
        }
      }, found.name + ':' + slide.id + ':save-all');
      saveAll.disabled = !fieldSavers.some(item => item.isDirty());
      words.append(saveAll);
    }
    const suggestions = slideReviewChoices(found, slide, ours);
    if (suggestions) changes.append(suggestions);
    if (ours && found.local && slide.redraw !== false && slide.price) {
      const note = make('textarea', 'input'); note.rows = 2; note.maxLength = 4000;
      note.setAttribute('aria-label', 'How should slide ' + slide.number + ' change?');
      const held = deskHeld(view.path); held.slideNotes ||= {};
      const noteKey = found.name + ':' + slide.id;
      note.value = held.slideNotes[noteKey] || '';
      note.dataset.key = found.name + ':' + slide.id + ':note';
      note.addEventListener('input', () => { held.slideNotes[noteKey] = note.value; });
      const go = capsule('Redraw slide ' + slide.number, 'quiet', async () => {
        if (!note.value.trim()) { toast('Write a note first.'); return; }
        const answer = await deskDecide('slide-note', { level: found.level, slide: slide.id,
          note: note.value, seen: found.seen }, go);
        if (answer) delete held.slideNotes[noteKey];
      });
      const manual = suggestions ? add(make('details', 'card-part'), make('summary', '', 'Request a different change')) : changes;
      if (suggestions) { manual.dataset.key = noteKey + ':manual-change'; changes.append(manual); }
      add(manual, add(make('label', 'field'), make('span', 'field-label', 'How should this slide change?'), note),
        make('p', 'quiet', slide.price), go);
    }
    const count = issues.filter(item => item.part === slide.id).length;
    if (!changes.childNodes.length) changes.append(make('p', 'quiet', 'No review notes for this slide.'));
    const tasks = [{id:'preview',label:'Preview'}, {id:'text',label:'Text & notes'},
      {id:'review',label:'Review & changes' + (count ? ' (' + count + ')' : '')}];
    const inspector = add(make('section', 'desk-slide-inspector stack'), words, changes);
    inspector.setAttribute('aria-label', 'Slide inspector');
    const key = 'desk-slide-task';
    const chosen = () => tasks.findIndex(task => task.id === (heldDeck.slideTask[found.name] || 'preview'));
    let moveTask = null;
    const showTask = () => {
      const index = chosen();
      [...tabs.children].forEach((tab, i) => {
        tab.setAttribute('aria-selected', String(i === index)); tab.tabIndex = i === index ? 0 : -1;
      });
      words.hidden = index !== 1; changes.hidden = index !== 2;
      inspector.hidden = index === 0;
      panel.dataset.task = tasks[index].id;
      moveTask?.(index, index === 1 ? words : index === 2 ? changes : picture);
      panel.setAttribute('aria-labelledby', key + '-' + index);
      selection.bar.hidden = true;
    };
    const tabs = workspaceTabs('Slide task', tasks, tasks[chosen()].id, id => {
      heldDeck.slideTask[found.name] = id; showTask();
    }, key);
    const back = capsule('Back to preview', 'quiet desk-inspector-back', () => {
      heldDeck.slideTask[found.name] = 'preview'; showTask();
      tabs.children[0].focus({preventScroll:true});
    });
    inspector.prepend(back);
    const panel = workspacePanel(key, chosen(), picture);
    panel.append(inspector);
    panel.classList.add('desk-slide-workspace');
    moveTask = Drafting.cultTabs(tabs, chosen());
    showTask();
    return add(node, add(make('div', 'desk-slide-tools'), tabs, history), panel);
  }
  if (slides.length) preview.append(renderSlide());
  area.append(preview);
  if (deckActions.childNodes.length > 1) area.append(deckActions);
  return area;
}

// Review several fixes before starting one redraw. Selection is local UI state;
// it survives polling and slide navigation, but never crosses a deck/review revision.
function slideReviewChoices(found, slide, ours) {
  const proposals = found.proposals?.review;
  const all = list(proposals?.items).filter(item => item.part === slide.id && item.state === 'open');
  const items = all.filter(item => item.present !== false), older = all.length - items.length;
  if (!all.length) return null;
  // What the review left after its one pass of fixes: notes to read, behind the slide's
  // Review & changes tab, which is never the one a slide opens on.
  const box = add(make('section', 'stack'),
    make('p', 'sheet-part', 'Review notes (' + all.length + ')'));
  box.append(make('p', 'quiet', 'The review fixed what it could and left these. Nothing here waits on you.'));
  if (older) box.append(make('p', 'quiet', older + (older === 1 ? ' note refers' : ' notes refer')
    + ' to an earlier drawing. Check the updated slide before requesting more changes.'));
  if (!items.length) return box;
  if (ours) box.append(make('p', 'quiet', 'To act on any, choose them and apply them together. Selecting one starts no work.'));
  const held = deskHeld(view.path); held.reviewChoices ||= {};
  const basis = proposals.job + ':' + found.seen;
  let choices = held.reviewChoices[found.name];
  if (!choices || choices.basis !== basis) choices = held.reviewChoices[found.name] = {basis, slides:{}};
  const picked = choices.slides[slide.id] ||= new Set();
  const allowed = new Set(items.map(item => item.id));
  for (const id of picked) if (!allowed.has(id)) picked.delete(id);
  const can = ours && found.local && slide.redraw !== false && found.state !== 'working';
  const count = make('p', 'quiet'); count.setAttribute('role', 'status');
  const inputs = [];
  const selectAll = capsule('Select all fixes', 'quiet', () => {for (const item of items) picked.add(item.id); update();});
  const clear = capsule('Clear selection', 'quiet', () => {picked.clear(); update();});
  const apply = capsule('Apply selected fixes', 'quiet', () => decide('apply', apply));
  const dismiss = capsule('Dismiss selected', 'quiet', () => decide('skip', dismiss));
  const update = () => {
    count.textContent = picked.size + ' of ' + items.length + ' selected';
    for (const [input, id] of inputs) {input.checked = picked.has(id); input.disabled = !ours || view.busy;}
    selectAll.disabled = !ours || view.busy || picked.size === items.length;
    clear.disabled = !ours || view.busy || !picked.size;
    apply.disabled = !can || view.busy || !picked.size;
    dismiss.disabled = !ours || view.busy || !picked.size;
    if (!view.busy) apply.textContent = picked.size ? 'Apply ' + picked.size + (picked.size === 1 ? ' fix' : ' fixes') : 'Apply selected fixes';
  };
  async function decide(action, button) {
    if (view.busy || !picked.size || (action === 'apply' && !can)) return;
    const ids = items.filter(item => picked.has(item.id)).map(item => item.id);
    button.textContent = action === 'apply' ? 'Queuing fixes…' : 'Dismissing…';
    const promise = deskDecide('finding', {level: found.level, seen: found.seen, job: proposals.job, ids, action}, button);
    update();
    const answer = await promise;
    if (!answer) return; // The normal error keeps the current selection for retry.
    for (const id of ids) if (!list(answer.left).includes(id)) picked.delete(id);
    if (action === 'apply') {
      const total = answer.applied ?? ids.length;
      toast(total ? total + (total === 1 ? ' fix queued' : ' fixes queued')
        + ' together. The section redraw and deck check follow.' : 'No fixes were queued. The remaining notes are kept.',
        total ? {label:'View progress', key:'desk-queued-progress', run:() => {
          const target = byId('desk-flow-summary');
          if (target) { target.focus(); target.scrollIntoView({block:'start'}); }
        }} : null);
    } else toast('Selected notes dismissed. No redraw started.');
  }
  if (ours) box.append(count, add(make('div', 'bar'), selectAll, clear));
  items.forEach((item, index) => {
    const label = 'Include note ' + (index + 1);
    const choice = trainingTick(label, picked.has(item.id), on => {
      if (on) picked.add(item.id); else picked.delete(item.id); update();
    }, found.name + ':' + slide.id + ':review:' + item.id);
    inputs.push([choice.querySelector('input'), item.id]);
    box.append(add(make('section', 'card-part'), ours ? choice : make('p', 'sheet-part', 'Note ' + (index + 1)),
      make('p', '', item.reason || item.says), make('p', 'desk-plain', item.after),
      item.ask ? make('p', 'quiet', 'The review asked you: ' + item.ask) : null));
  });
  if (ours) add(box, make('p', 'quiet', 'Apply sends the selected fixes in one section redraw, followed by a deck check.'), make('p', 'quiet', items[0].price || slide.price
    || 'Selected fixes are sent together in one redraw, followed by a deck check.'),
    !can ? make('p', 'quiet', !found.local ? 'Draw the deck here before applying fixes.'
      : found.state === 'working' ? 'Wait for the current drawing to finish before applying fixes.'
      : 'This fixed-layout slide cannot be redrawn here.') : null,
    add(make('div', 'bar'), apply, dismiss));
  update();
  return box;
}

async function slideWordResult(found, slide, sent, answer, saved) {
  const settle = async (action) => !sent.selection || deskDecide(
    'slide-selection-settle', { job: sent.selection, action });
  if (answer.approval) { slideApproval(found, slide, sent, answer.approval, saved); return; }
  if (answer.fits === false) {
    const error = noticeBox('alert');
    const redraw = capsule('Redraw with these words', 'filled', async () => {
      const route = sent.approval ? 'slide-words-decide' : sent.stamp ? 'slide-restore' : 'slide-words';
      const { approval, ...words } = sent;
      const result = await deskDecide(route, { ...(approval || words), redraw: true }, redraw);
      if (result && await settle('saved')) { saved(); closeSheet(); }
      else say(error, deskHeld(view.path).said);
    });
    DESK.kitSheet = [sheetTitle('These words need another drawing'),
      make('h3', 'sheet-part', '1. Your words'), make('p', 'desk-plain', sent.text),
      make('p', '', answer.said), make('h3', 'sheet-part', '2. Redraw this section'),
      make('p', 'quiet', answer.price || slide.price),
      answer.can_redraw === false ? make('p', '', 'This slide uses a fixed layout. Shorten its words before saving.') : null,
      error, add(make('div', 'bar'), answer.can_redraw === false ? null : redraw,
        capsule('Discard', 'quiet', async () => {
          if (sent.approval) {
            const result = await deskDecide('slide-words-decide', { proposal: sent.approval.proposal, decision: 'cancel' });
            if (!result) { say(error, deskHeld(view.path).said); return; }
          }
          if (!await settle('discard')) { say(error, deskHeld(view.path).said); return; }
          saved(); closeSheet();
        }))].filter(Boolean);
    openSheet('desk-kit', '')();
  } else if (await settle('saved')) { saved(); closeSheet(); }
}

function slideApproval(found, slide, sent, approval, saved) {
  const response = make('textarea', 'input'); response.rows = 3; response.maxLength = 4000;
  response.setAttribute('aria-label', 'Your response');
  const error = noticeBox('alert');
  const cancel = capsule('Cancel', 'quiet', async () => {
    const result = await deskDecide('slide-words-decide', { proposal: approval.token, decision: 'cancel' }, cancel);
    if (result) closeSheet(); else say(error, deskHeld(view.path).said);
  });
  const approve = capsule('Approve updated words', 'filled', async () => {
    if (!response.value.trim()) { say(error, 'Answer the displayed design question first.'); return; }
    const answer = await deskDecide('slide-words-decide', { proposal: approval.token,
      decision: 'approve', seen: sent.seen, question: approval.question.id,
      revision: approval.revision, response: response.value }, approve);
    if (answer) slideWordResult(found, slide, { ...sent, approval: { proposal: approval.token,
      decision: 'approve', seen: sent.seen, question: approval.question.id,
      revision: approval.revision, response: response.value } }, answer, saved);
    else say(error, deskHeld(view.path).said);
  });
  const question = approval.question;
  const options = make('div', 'stack');
  for (const option of list(question.options)) {
    const text = typeof option === 'string' ? option : option.label || option.text || option.title || '';
    if (text) options.append(/^Approve\b/i.test(text)
      ? capsule(text, 'quiet', () => { response.value = text; }) : make('p', '', text));
  }
  DESK.kitSheet = [sheetTitle('Approve updated words'),
    make('h3', 'sheet-part', '1. Exact change'), make('p', 'quiet', 'Before'),
    make('p', 'desk-plain', approval.before), make('p', 'quiet', 'After'),
    make('p', 'desk-plain', approval.after), make('h3', 'sheet-part', '2. Design question'),
    make('p', 'desk-plain', question.text || question.prompt || question.question || ''), options,
    add(make('label', 'field'), make('span', 'field-label', 'Your response'), response), error,
    add(make('div', 'bar'), approve, cancel)];
  openSheet('desk-kit', '')();
}

async function slideHistory(found, slide) {
  try {
    const answer = await ask('drafts/slide-versions', { path: view.path, level: found.level, slide: slide.id });
    const rows = make('div', 'stack');
    const error = noticeBox('alert');
    for (const version of list(answer.versions)) {
      const row = add(make('section', 'card'), make('h3', 'card-title', version.at),
        make('p', 'quiet', ({save: 'Saved', selection: 'Selection', note: 'Slide note',
          redraw: 'Redrawn', restore: 'Restored', outline: 'Outline changed', finishing: 'Finishing',
          open: 'Opened on the desk', update: 'Updated', review: 'Before the review corrected its words'})[version.source] || 'An earlier version'), make('p', 'desk-plain', version.words.title),
        make('p', 'quiet', version.drawing ? 'Words and drawing' : 'Words only'));
      if (version.picture) row.append(pictureAt({ path: view.path, artifact: found.name,
        number: slide.number, version: slide.id + '/' + version.stamp }, 'Earlier slide ' + slide.number, version.stamp));
      for (const [key, value] of Object.entries(version.words || {})) {
        if (key === 'title' || !value) continue;
        row.append(make('p', 'desk-plain', key === 'points'
          ? list(value).map((point) => [point.label, point.text].filter(Boolean).join(': ')).join('\n')
          : slideWordsText(value)));
      }
      const comparison = make('div');
      row.append(capsule('Compare', 'quiet', () => comparison.replaceChildren(
        make('p', 'quiet', 'Struck words are in this version only; marked words were added since.'),
        deskKit.compare(slideWordsLines(version.words), slideWordsLines(slide)))));
      row.append(comparison);
      if (deskCanChange()) {
        const restore = capsule('Restore', 'quiet', async () => {
          const sent = { level: found.level, slide: slide.id, stamp: version.stamp, seen: found.seen };
          const result = await deskDecide('slide-restore', sent, restore);
          if (result) slideWordResult(found, slide, { ...sent, text: JSON.stringify(version.words) }, result, () => {});
          else say(error, deskHeld(view.path).said);
        });
        row.append(restore);
      }
      rows.append(row);
    }
    DESK.kitSheet = [sheetTitle('Slide ' + slide.number + ' History'), error, rows,
      add(make('div', 'bar'), capsule('Close', 'quiet', () => closeSheet()))];
    openSheet('desk-kit', '')();
  } catch (failure) { deskHeld(view.path).said = failure.message; paintDesk(false); }
}

function lookSheet(found, look) {
  const picked = { choice: '', words: '' };
  const options = window.DeckPanels.lookPicker({ name: found.name, looks: list(look?.looks),
    defaultId: look?.default, sheet: look?.sheet, notes: list(look?.notes), failed: look?.failed,
    picked, changed: (now) => Object.assign(picked, now),
    picture: (number, alt) => pictureAt({ path: view.path, artifact: found.name,
      section: 'look', number }, alt, look?.at || found.seen, { again: true }) });
  const error = noticeBox('alert');
  const retry = capsule('Try again', 'quiet', async () => {
    const answer = await deskDecide('look-samples', { level: found.level }, retry);
    if (answer) lookSheet(found, answer.look); else say(error, deskHeld(view.path).said);
  });
  const fallback = capsule('Carry on in the brand’s default look', 'quiet', async () => {
    const answer = await deskDecide('look', { level: found.level, choice: 'default', seen: found.seen }, fallback);
    if (answer) closeSheet(); else say(error, deskHeld(view.path).said);
  });
  const apply = capsule('Use this look', 'filled', async () => {
    if (!picked.choice) { say(error, 'Choose a look first.'); return; }
    const answer = await deskDecide('look', { level: found.level, choice: picked.choice,
      words: picked.words, seen: found.seen }, apply);
    if (answer) closeSheet(); else say(error, deskHeld(view.path).said);
  });
  DESK.kitSheet = [sheetTitle('Try another look'), make('h3', 'sheet-part', '1. Choose a look'),
    make('p', '', look?.message), options, make('h3', 'sheet-part', '2. Redraw the whole deck'),
    make('p', '', found.look_price), error, add(make('div', 'bar'), list(look?.looks).length ? apply : null,
      look?.failed ? retry : null, look?.default_available ? fallback : null,
      capsule('Cancel', 'quiet', () => closeSheet()))];
  openSheet('desk-kit', '')();
}

// Change brand: the brands this computer can draw the deck in, the one it is in now, and
// what choosing another does. Nothing is sent until the person confirms.
function brandOptions(found) {
  const options = [];
  for (const entry of list(found.brand?.choices)) {
    const variants = list(entry.variants);
    for (const variant of variants.length ? variants : [null]) {
      options.push({ brand: entry.brand, variant,
        label: (entry.name || entry.brand) + (variant ? ' · ' + variant : '') });
    }
  }
  return options;
}

function deckBrandSheet(found) {
  const error = make('p', 'notice'); error.setAttribute('role', 'alert'); error.hidden = true;
  const say = (words) => { error.textContent = words || ''; error.hidden = !words; };
  const parts = [sheetTitle('Change brand')];
  // 1. A copy in another brand, made by a rebranding skill: minutes, nothing drawn again.
  const skills = list(found.rebrand?.skills);
  if (skills.length) {
    const pick = make('select', 'input'); pick.dataset.key = 'deck-rebrand-skill';
    for (const one of skills) { const option = make('option', '', one.name); option.value = one.id; pick.append(option); }
    const copy = capsule('Make a rebranded copy', 'filled', async () => {
      const answer = await deskDecide('deck-brand-copy', { level: found.level, seen: found.seen,
        skill: pick.value }, copy);
      if (answer) closeSheet(); else say(deskHeld(view.path).said);
    }, 'deck-rebrand-apply');
    parts.push(make('h3', 'sheet-part', 'Rebrand this deck as a copy'),
      make('p', '', 'Your deck goes to the brand’s rebranding skill as it is. It comes back as a '
        + 'new Google Slides copy in that brand, with the same words, slide order, notes, '
        + 'charts and pictures. Nothing is drawn again, so this takes minutes. This deck and '
        + 'the training stay as they are.'),
      add(make('label', 'field'), make('span', 'field-label', 'Rebrand as'), pick),
      add(make('div', 'bar'), copy));
  }
  // 2. The whole deck drawn again in another of the brand skill's brands.
  const options = brandOptions(found), now = found.brand?.now || {};
  const same = (one) => one.brand === now.brand && (one.variant || null) === (now.variant || null);
  if (found.local && options.length > 1) {
    const select = make('select', 'input');
    select.dataset.key = 'deck-brand-choice';
    options.forEach((one, index) => {
      const option = make('option', '', one.label + (same(one) ? ' · the brand it is in now' : ''));
      option.value = String(index); select.append(option);
    });
    select.value = String(Math.max(options.findIndex((one) => !same(one)), 0));
    const apply = capsule('Redraw in this brand', skills.length ? '' : 'filled', async () => {
      const one = options[Number(select.value)];
      if (!one || same(one)) { say('Choose a brand the deck is not in already.'); return; }
      const answer = await deskDecide('deck-brand', { level: found.level, seen: found.seen,
        brand: { brand: one.brand, variant: one.variant } }, apply);
      if (answer) closeSheet(); else say(deskHeld(view.path).said);
    }, 'deck-brand-apply');
    const redraw = [add(make('label', 'field'), make('span', 'field-label', 'Brand for the deck'), select),
      make('p', '', 'What the deck says stays as you approved it. Every slide is drawn again in '
        + 'the brand you choose, in that brand’s default look, and reviewed again. Each slide as '
        + 'it is now is kept in its History. The brand is the training’s, so a deck at another '
        + 'level is redrawn too.'),
      make('p', 'quiet', found.look_price), add(make('div', 'bar'), apply)];
    parts.push(skills.length
      ? add(make('details', 'card-part'), make('summary', '', 'Or draw the whole deck again in another brand'), ...redraw)
      : make('h3', 'sheet-part', 'Draw the whole deck again in another brand'), ...(skills.length ? [] : redraw));
  }
  parts.push(error, add(make('div', 'bar'), capsule('Cancel', 'quiet', () => closeSheet())));
  DESK.kitSheet = parts;
  openSheet('desk-kit', found.name + ':deck-brand')();
}

// The last rebranded copy asked for, said on the deck: being made, made with its address,
// or what went wrong.
function rebrandStatus(found) {
  const last = found.rebrand?.last;
  if (!last) return null;
  const line = make('p', last.state === 'failed' ? 'notice' : 'quiet');
  line.setAttribute('role', last.state === 'failed' ? 'alert' : 'status');
  line.dataset.key = found.name + ':rebrand-status';
  if (last.state === 'working') line.textContent = 'Making a ' + last.name + ' copy of this deck. It takes a few minutes; you can keep working.';
  else if (last.state === 'done') {
    const link = make('a', 'link', 'Open the ' + last.name + ' copy in Google Slides');
    link.href = last.url; link.target = '_blank'; link.rel = 'noopener';
    add(line, link, last.exceptions ? ' It was made with exceptions; read its report before you use it.' : '');
  } else {
    line.textContent = 'The ' + last.name + ' copy was not finished. ' + (last.said || '');
    if (last.url) { const link = make('a', 'link', ' Open what was made'); link.href = last.url; link.target = '_blank'; link.rel = 'noopener'; line.append(link); }
  }
  return line;
}

// Whether a material is open for editing. It opens to read, as learners will receive it;
// Edit opens its parts. Text not saved yet, recovered text, a selection or a change note (one
// Finishing opened, say) keeps it open, so nothing typed is ever hidden. The choice outlives a change of tab, level or check.
function deskEditing(held, found) {
  if (!deskCanChange() || held.view.readonly) return false;
  const desk = deskHeld(deskItem(held.id).path);
  return Boolean((desk.editing || {})[found.name] || keptOpen(held));
}

// Why a material stays open for editing whatever the person chose, in a sentence, or ''.
function keptOpen(held) {
  if (Object.keys(held.pending || {}).length) {
    return hasDeskRecovery(held) ? 'Recovered text is waiting to be saved, so it stays open '
      + 'for editing. Save it, or change it, first.'
      : 'Your text is not saved yet, so it stays open for editing.';
  }
  if (hasDeskRecovery(held)) return 'Recovered text is waiting to be saved, so it stays open '
    + 'for editing. Save it, or change it, first.';
  if (String(held.wholeNote || '').trim()
      || Object.values(held.notes || {}).some((note) => String(note || '').trim())) {
    return 'A change note is written and not sent, so it stays open for editing. Send it or '
      + 'clear it first.';
  }
  if (held.selection) return 'A passage is selected for a change, so it stays open for editing.';
  return '';
}

function editToggle(held, found, editing) {
  if (!deskCanChange() || held.view.readonly) return null;
  const go = capsule(editing ? 'Done editing' : 'Edit ' + cardTitle(found), 'quiet', async () => {
    const desk = deskHeld(deskItem(held.id).path);
    desk.editing ||= {};
    if (editing) {
      // What was typed is saved before the reading view shows the saved text.
      try { await deskKit.flush(held); } catch (failure) { /* said below */ }
      desk.editing[found.name] = false;
      const why = keptOpen(held);
      if (why) {
        // A refused save says why, in Training Studio's words, before what that means here.
        desk.said = (held.refused && Object.keys(held.pending || {}).length
          ? held.refused + ' ' : '') + why;
        desk.drawn = ''; paintDesk(false);
        return;
      }
      desk.drawn = ''; paintDesk(false);
      focusKey('desk-edit ' + found.name);
      return;
    }
    desk.editing[found.name] = !editing;
    desk.drawn = '';
    paintDesk(false);
    focusKey('desk-edit ' + found.name);
  }, 'desk-edit ' + found.name);
  return go;
}

// One part as learners receive it: its Markdown rendered on an opaque reading surface, the
// exact saved text to copy, and its teaching details folded away.
// Persist identifiers only. A qualified name includes the level.
function readingPosition(name, value) {
  const key = 'training-studio-position:' + JSON.stringify([view.path, name]);
  try {
    if (value === undefined) return sessionStorage.getItem(key);
    sessionStorage.setItem(key, value);
  } catch (_) { /* Private storage may be disabled. */ }
  return null;
}

function readingPart(held, found, section) {
  const text = section.id === 'opening' ? held.view.opening || '' : section.text || '';
  const node = make('article', 'paper doc desk-reading');
  node.setAttribute('aria-label', section.heading);
  const guide = found.kind === 'document' && view.run?.guide_first;
  if (guide) {
    node.classList.add('guide-paper');
    const index = list(held.view.sections).findIndex(s => s.id === section.id);
    const position = index + 1 + (held.view.opening ? 1 : 0);
    node.append(make('p', 'guide-kicker', 'Section ' + position + ' of '
      + (list(held.view.sections).length + (held.view.opening ? 1 : 0))));
  }
  const heading = make('h2', 'doc-title', section.heading);
  if (guide && section.id === 'opening' && /^#\s/.test(text.trim())) heading.classList.add('offscreen');
  node.append(heading);
  if (held.view.working && (held.view.working.part === section.id
      || held.view.working.part === 'whole')) {
    const working = make('p', 'quiet', 'Being changed now. The saved text is shown.');
    working.setAttribute('role', 'status');
    node.append(working);
  }
  node.append(text.trim() ? (guide ? GuideReview.content({text}) : window.StudioMarkdown.render(text))
    : make('p', 'quiet', 'Nothing is written here yet.'));
  if (held.view.outcomes) {
    const ids = section.id === 'opening' ? Object.keys(held.view.outcomes)
      : list(section.covers).flatMap(key => held.view.point_goals?.[key] || [key]);
    const outcomes = [...new Set(ids)].map(key => held.view.outcomes[key]).filter(Boolean);
    if (outcomes.length) {
      const course = guide && view.run.course?.depth;
      const goals = add(make('details', course ? 'outline-notes instructor-notes' : 'card-part'),
        make('summary', '', course ? 'Instructor notes' : 'What learners should be able to do'));
      goals.dataset.key = 'lesson-goals-' + section.id;
      for (const goal of outcomes) {
        add(goals, make('h3','sheet-part',goal.outcome),
          goal.task ? make('p','',goal.task) : null,
          goal.success ? make('p','quiet','Look for — ' + goal.success) : null);
      }
      if (course) node.insertBefore(goals, heading.nextSibling);
      else if (guide) node.append(goals);
      else node.insertBefore(goals,node.querySelector('h2').nextSibling);
    }
  } else if (list(section.covers).length) {
    node.append(add(make('details', 'card-part'), make('summary', '', 'Teaching details'),
      make('p', 'quiet', 'Covers ' + section.covers.join(', '))));
  }
  return add(node, add(make('div', 'bar'),
    copyButton('Copy text', 'Copied.', text, 'desk-copy ' + found.name + ' ' + section.id)));
}

function materialParts(held, found) {
  const area = make('div', 'desk-material stack');
  held.area = area;
  const editing = deskEditing(held, found);
  const sections = [...(held.view.opening || held.view.whole ? [{id: 'opening', heading: held.view.whole ? 'Whole file' : 'Opening', text: held.view.opening || ''}] : []),
    ...list(held.view.sections)];
  const fielded = found.kind === 'yoodli' && !editing && list(held.view.fields).length;
  if (fielded) sections.splice(0, sections.length);
  const guide = found.kind === 'document' && sections.length > 0 && view.run?.guide_first;
  const usePicker = guide || sections.length > 3;
  const status = make('p', 'quiet desk-save-state', held.refused
    && Object.keys(held.pending || {}).length ? held.refused + ' Your text is kept here.'
    : held.saved || '');
  status.setAttribute('role', 'status');
  held.status = status;
  const toggle = editToggle(held, found, editing);
  add(area, toggle && !usePicker ? add(make('div', 'bar'), toggle) : null,
    editing && found.state === 'ready' ? readyEditWarning(found) : null, status,
    editing ? deskKit.selectionBar(held) : null, held.view.readonly
      ? make('p', 'quiet', held.view.readonly) : null);
  if (editing) {
    const whole = add(make('details', 'card-part'),
      make('summary', '', 'Change the whole ' + cardTitle(found).toLowerCase()),
      materialNote(held, found));
    // A note for the whole material, from Finishing or typed earlier, is never folded away.
    if (String(held.wholeNote || '').trim()) whole.open = true;
    area.append(whole);
  } else if (hasDeskRecovery(held)) {
    // Text recovered here that cannot be saved now is shown as it is, to be copied.
    const kept = card('Recovered text not saved');
    kept.append(make('p', 'quiet', 'It cannot be saved here now. Copy it to keep it.'));
    for (const [part, edit] of Object.entries(held.pending || {})) {
      if (!(held.recoveredParts || {})[part]) continue;
      const heading = part === 'opening' ? 'Opening'
        : list(held.view.sections).find((section) => section.id === part)?.heading || part;
      kept.append(add(make('div', 'card-part'), make('p', 'row-title', heading),
        make('p', 'desk-plain', edit.text),
        copyButton('Copy', 'Copied.', edit.text, 'desk-recovered ' + part)));
    }
    area.append(kept);
  }
  if (hasDeskRecovery(held) && deskCanChange() && !held.view.readonly) {
    const save = capsule('Save recovered text', 'quiet', async () => {
      held.recoveredParts = {};
      await deskKit.flush(held);
      deskMaterialChanged(held);
    });
    area.append(save);
  }
  const item = deskItem(held.id);
  const otherRecovery = deskHeld(item.path).recovery.filter((edit) => edit.name === item.name
    && held.recoveryFrom?.[edit.part] !== edit.recoveryKey);
  if (otherRecovery.length) {
    const copies = add(make('details', 'card'), make('summary', '', 'Other recovered text'));
    for (const edit of otherRecovery) copies.append(add(make('section', 'card-part'),
      make('h3', 'card-title', edit.part === 'opening' ? 'Opening'
        : list(held.view.sections).find((section) => section.id === edit.part)?.heading || edit.part),
      make('p', 'desk-plain', edit.text), copyButton('Copy', 'Copied.', edit.text)));
    area.append(copies);
  }
  held.section ||= readingPosition(found.name);
  if (sections.length && !sections.some(section => section.id === held.section)) {
    if (held.section) status.textContent = 'The saved section changed. Showing the first section.';
    held.section = sections[0].id;
    readingPosition(found.name, held.section);
  }
  const sectionKey = headingId(found.name) + '-sections';
  // A Yoodli layout is read as Yoodli takes it: its fields once, in order, each to copy.
  if (guide && !editing) {
    area.append(GuideReview.controls(held, found, sections, toggle));
  } else if (usePicker) {
    const select = make('select', 'input'); select.setAttribute('aria-label', 'Section of ' + cardTitle(found));
    select.dataset.key = sectionKey;
    for (const section of sections) { const option = make('option', '', section.heading); option.value = section.id; select.append(option); }
    select.value = held.section;
    const chooseSection = (id, key) => {
      readingPosition(found.name, id);
      held.section = id; deskHeld(view.path).drawn = ''; paintDesk(false);
      if (!focusKey(key)) focusKey(sectionKey);
    };
    select.addEventListener('change', () => chooseSection(select.value, sectionKey));
    const index = sections.findIndex(section => section.id === held.section);
    const previous = capsule('Previous', '', () => chooseSection(sections[index - 1].id, sectionKey + '-previous'), sectionKey + '-previous');
    const next = capsule('Next', '', () => chooseSection(sections[index + 1].id, sectionKey + '-next'), sectionKey + '-next');
    previous.setAttribute('aria-label', 'Previous section'); next.setAttribute('aria-label', 'Next section');
    previous.disabled = index === 0; next.disabled = index === sections.length - 1;
    area.append(add(make('div', 'desk-reading-tools'),
      add(make('label', 'field'), make('span', 'field-label', 'Section · ' + (sections.findIndex(section => section.id === held.section) + 1) + ' of ' + sections.length), select),
      add(make('div', 'bar desk-section-navigation'), previous, next), toggle));
  } else if (sections.length > 1) area.append(workspaceTabs('Section of ' + cardTitle(found),
    sections.map(section => ({id: section.id, label: section.heading})), held.section,
    id => { readingPosition(found.name, id); held.section = id; deskHeld(view.path).drawn = ''; paintDesk(false); }, sectionKey));
  for (const section of sections.filter(section => section.id === held.section)) {
    let part;
    if (!editing) {
      part = readingPart(held, found, section);
    } else if (section.locked) {
      part = add(make('section', 'card desk-part'), make('h2', 'card-title', section.heading),
        make('p', 'quiet', 'Kept from the findings cited.'), make('p', 'desk-plain', section.text));
    } else part = materialPart(held, section.id);
    if (usePicker) {
      const panel = make('section', 'desk-section-panel'); panel.setAttribute('aria-label', sections.find(section => section.id === held.section).heading);
      area.append(add(panel, part));
    } else area.append(sections.length > 1 ? workspacePanel(sectionKey, sections.indexOf(section), part) : part);
  }
  if (guide && !editing) {
    area.append(GuideReview.reviewBar(held, found, sections),
      GuideReview.teachingCheck(held.view, sections));
  }
  if (fielded) area.append(...deskYoodliFields(held, found));
  const job = held.view.working || list(held.view.jobs).at(-1);
  if (job) {
    const checks = make('div', 'card');
    add(checks, make('h2', 'card-title', 'Checked for you'));
    if (job.chain && job.total) checks.append(make('p', '',
      Math.min(job.index + 1, job.total) + ' of ' + job.total + ' sections'));
    if (job.says) checks.append(make('p', '', job.says));
    if (job.error) checks.append(make('p', 'notice', job.error));
    const flags = Array.isArray(job.checks) ? job.checks : job.checks ? [job.checks] : [];
    for (const flag of flags) checks.append(make('p', 'quiet', String(flag)));
    if (list(job.dropped).length) {
      if (!job.says) checks.append(make('p', '', job.dropped.map((number) =>
        'This change dropped reference [' + number + '].').join(' ')));
      checks.append(capsule('Restore', 'quiet', () => deskKit.history(held,
        job.part === 'whole' ? 'opening' : job.part)));
    }
    if (deskCanChange()) {
      const working = ['queued', 'working'].includes(job.status);
      if (working || ['stopped', 'failed'].includes(job.status) || (job.applied === false && !job.proposed)) {
        const route = working ? 'stop' : 'retry';
        const go = capsule(working ? 'Stop change' : 'Retry change', 'quiet', () =>
          working ? stopDeskChange(held, job.id, go)
            : deskKit.job(held, go, 'drafts/' + route, { job: job.id }));
        checks.append(go);
      }
    }
    if (checks.childNodes.length > 1) area.append(checks);
  }
  const problem = deskKit.problem(held);
  if (problem) area.append(problem);
  if (held.stale) deskKit.stale(held);
  if (!hasDeskRecovery(held)) deskKit.watch(held);
  return area;
}

// A Yoodli layout to copy from: how to use it in Yoodli folded away, then one list of its
// fields in Yoodli's order, each with its name, the characters it uses of Yoodli's limit, its
// text, and a Copy button named after it.
function deskYoodliFields(held, found) {
  const whole = String(held.view.opening || '');
  const first = whole.search(/^## /m);
  const intro = first > 0 ? whole.slice(0, first).trim() : '';
  const how = add(make('details', 'card-part'), make('summary', '', 'How to use these fields in Yoodli'));
  how.dataset.key = 'yoodli-how ' + found.name;
  if (intro) how.append(window.StudioMarkdown.render(intro));
  how.append(add(make('div', 'bar'), copyButton('Copy the whole layout', 'Copied.', whole,
    'desk-copy ' + found.name + ' whole')));
  const rows = make('ul', 'rows desk-yoodli-fields');
  for (const field of list(held.view.fields)) {
    const name = list(field.heading).join(' / ');
    const text = String(field.text || '');
    const over = Boolean(field.limit && text.length > Number(field.limit));
    const used = text.length.toLocaleString() + (field.limit ? ' of '
      + Number(field.limit).toLocaleString() : '') + ' characters' + (over ? ' (over limit)' : '');
    const counter = make('p', over ? 'problem' : 'quiet', used);
    const go = copyButton('Copy', 'Copied ' + name + '.', text, 'desk-yoodli-copy ' + name);
    go.setAttribute('aria-label', 'Copy ' + name);
    rows.append(add(make('li', 'row step desk-yoodli-field'),
      add(make('div', 'row-text'), make('p', 'row-title', name), counter,
        make('p', 'desk-plain', text)), go));
  }
  return [add(card('Yoodli fields'), make('p', 'quiet', 'Paste each field into the Yoodli '
    + 'Builder field of the same name, in this order.'), how, rows)];
}

// Said as a Ready material opens for editing, before anything is typed: a saved change
// makes it a draft again, and what the Document Library keeps meanwhile.
function readyEditWarning(found) {
  const kept = (deskHeld(view.path).view?.library || {})[found.name];
  return make('p', 'desk-ready-edit', 'Saving a change returns this ' + deskNoun(found)
    + ' to Draft.' + (kept && kept.state === 'kept' ? ' The Document Library keeps revision '
      + kept.revision + ' until you mark it ready again.' : ''));
}

// Said once a save made a Ready material a draft again, with what the library keeps.
function backToDraftWords(found, desk) {
  const kept = (desk.library || {})[found.name];
  return capital(cardTitle(found)) + ' is back to Draft. Mark it ready again once you have read it.'
    + (kept && kept.state === 'earlier' ? ' ' + libraryEarlier(found, kept) : '');
}

function materialPart(held, part) {
  const node = deskKit.part(held, part);
  // A person may keep typing while a rewrite runs; the server compares the part before landing.
  node.deskInput.dataset.key = held.id + ':' + part + ':text';
  const note = node.querySelector('.desk-note-text');
  if (note) note.dataset.key = held.id + ':' + part + ':note';
  node.deskInput.readOnly = !deskCanChange() || !!held.view.readonly;
  if (view.run?.guide_first && held.view.kind === 'document' && !node.deskInput.readOnly &&
      node.deskInput.tagName === 'TEXTAREA') {
    node.insertBefore(GuideReview.diagramEditor(node.deskInput), node.deskInput.nextSibling);
  }
  return node;
}

deskKit.counts = (held) => {
  for (const node of held.area?.querySelectorAll('.desk-part') || []) {
    const count = (held.view.versions || {})[node.dataset.part] || 0;
    const button = node.querySelector('button');
    if (button) { button.textContent = count ? 'History (' + count + ')' : 'History'; button.disabled = !count; }
  }
};

async function flushDesk(held) {
  await Promise.all(Object.values(held.materials).map((material) => deskKit.flush(material)));
  if (Object.values(held.materials).some((material) => Object.keys(material.pending).length)) {
    throw new Error('Save your text before continuing. Your text is kept here.');
  }
}

function materialNote(held, found) {
  const own = held.view.own;
  const noun = found.kind === 'blueprint' ? 'plan' : found.kind === 'document' ? 'guide'
    : found.kind === 'yoodli' ? 'Yoodli layout' : found.kind === 'scenario' ? 'scenario' : 'brief';
  const title = own ? 'Lay out this scenario in your words' : 'Note for the whole ' + noun;
  const box = make('textarea', 'input'); box.rows = 2; box.maxLength = 4000;
  box.dataset.key = held.id + ':whole-note';
  box.setAttribute('aria-label', title); box.value = held.wholeNote || '';
  box.addEventListener('input', () => { held.wholeNote = box.value; });
  const go = capsule(own ? 'Lay out in my words' : 'Revise the ' + noun, 'quiet', () => {
    const note = (held.wholeNote || '').trim();
    if (!note) { toast('Write a note first.'); return; }
    return deskKit.job(held, go, own ? 'drafts/layout' : 'drafts/revise',
      { note, ...(held.view.whole ? { seen: held.view.seen } : {}) },
      () => { held.wholeNote = ''; });
  });
  go.disabled = !!held.view.working;
  return add(card(title), own ? make('p', 'quiet', 'Your words are kept. Only the layout changes.')
    : null, box, go);
}

async function previewUpdate(found) {
  const path = view.path;
  try {
    await flushDesk(deskHeld(path));
    const preview = await ask('drafts/update-preview', { path, name: found.name });
    if (view.path !== path || view.screen !== 'run') return;
    if (preview.message) {
      const keep = capsule('Keep as it is', 'filled', async () => {
        const answer = await deskDecide('keep', { name: found.name, seen: found.seen }, keep);
        if (answer) closeSheet();
      });
      DESK.kitSheet = [sheetTitle(updateLabel(found)), make('p', '', preview.message),
        add(make('div', 'bar'), keep, capsule('Cancel', 'quiet', () => closeSheet(), 'cancel'))];
      openSheet('desk-kit', '')();
      return;
    }
    const update = capsule('Update', 'filled', async () => {
      const answer = await deskDecide('update', { name: found.name }, update);
      if (answer) closeSheet();
    });
    DESK.kitSheet = [sheetTitle(updateLabel(found)),
      make('h3', 'sheet-part', '1. Sections to update'),
      list(preview.parts).length ? bullets(preview.parts, 'reasons')
        : make('p', 'quiet', 'No sections need updating.'),
      make('h3', 'sheet-part', '2. Estimated price'), make('p', '', preview.price),
      add(make('div', 'bar'), update, capsule('Cancel', 'quiet', () => closeSheet()))];
    openSheet('desk-kit', '')();
  } catch (failure) {
    deskHeld(path).said = failure.message;
    paintDesk(false);
  }
}

function downloadButton(found) {
  const name = String(found.name).replace(/[^A-Za-z0-9._-]+/g, '-')
    + (found.kind === 'deck' ? '.pptx' : '.md');
  const control = capsule('Download ' + cardTitle(found), 'quiet', (event) => downloadFile(view.path,
    { artifact: found.name }, name, event.currentTarget), 'desk-download ' + found.name);
  control.setAttribute('aria-label', 'Download ' + found.label + ', as saved');
  return control;
}

// The one line that names the cards needing the person, each a way to its card, then
// anything else that keeps the training from being ready.
function needsPart(found, held, run) {
  const needs = list(found.needs);
  if (!needs.length) return null;
  const cards = list(found.cards);
  const asked = run.question ? 'A question is waiting for you: ' + run.question.text : '';
  const stopped = run.problem ? run.problem.what : '';
  const named = needs.map((need) => cards.find((one) => one.label === need)).filter(Boolean);
  const rest = needs.filter((need) => !cards.some((one) => one.label === need)
    && need !== asked && need !== stopped);
  const node = make('div', 'desk-needs');
  if (named.length) {
    const line = add(make('p', ''), make('strong', '', 'Needs you: '));
    named.forEach((one, index) => {
      if (index) line.append(index === named.length - 1 ? ' and ' : ', ');
      line.append(capsule(capital(one.label), 'quiet', () => {
        held.level = one.level;
        held.sources = false;
        held.material[held.level || ''] = one.name;
        deskGoTo(held, found.standing, one.name);
        deskAddress(held, true);
        paintDesk(false);
        const heading = byId(headingId(one.name));
        if (heading) heading.focus();
      }, 'desk-jump ' + one.name));
    });
    node.append(line);
  }
  for (const need of rest) node.append(make('p', '', need));
  return node.childNodes.length ? node : null;
}

// An overall map reads the same survey/cards as the desk. Navigation starts no work.
function progressMap(found, held, canOpenMaterials, hasPlanReview, compact = false) {
  const flow = found.progress?.map;
  if (!flow?.stages?.length) return null;
  const stages = flow.stages;
  const selected = stages.find(stage => stage.id === held.mapStage);
  const box = make('section', 'desk-flow'); box.setAttribute('aria-label', 'Training workflow');
  const route = make('ol', 'desk-flow-stages');
  const details = make('section', 'desk-flow-detail'); details.id = 'desk-flow-detail';
  details.hidden = !selected;
  const openMaterial = material => {
    held.level = material.level || ''; held.sources = false;
    held.material[held.level] = material.name;
    deskGoTo(held, found.standing, material.name);
    paintDesk(false);
    const heading = byId(headingId(material.name));
    if (heading) { heading.focus(); heading.scrollIntoView({block:'start'}); }
  };
  for (const [index, stage] of stages.entries()) {
    const key = 'desk-flow-' + stage.id;
    const button = capsule('', 'quiet desk-flow-step', () => {
      held.mapStage = selected?.id === stage.id ? null : stage.id;
      paintDesk(false); focusKey(key);
    }, key);
    button.id = key; button.dataset.state = stage.state;
    button.setAttribute('aria-expanded', String(selected?.id === stage.id));
    button.setAttribute('aria-controls', 'desk-flow-detail');
    if (flow.current === stage.id) button.setAttribute('aria-current', 'step');
    const mark = make('span', 'desk-flow-number', stage.warning ? '!' : stage.state === 'complete' ? '✓' : String(index + 1));
    mark.setAttribute('aria-hidden', 'true');
    const arrow = make('span', 'desk-flow-arrow', selected?.id === stage.id ? '▾' : '▸');
    arrow.setAttribute('aria-hidden', 'true');
    add(button, add(make('span', 'desk-flow-label'), mark, stage.label, arrow),
      make('span', 'desk-flow-state', stage.words),
      stage.total !== undefined ? make('span', 'quiet desk-flow-count', stage.id === 'review'
        ? stage.ready + '/' + stage.total + ' ready' : stage.available + '/' + stage.total + ' drafts') : null);
    route.append(add(make('li'), button));
  }
  const current = stages.find(stage => stage.id === flow.current);
  const materials = stages.find(stage => stage.id === 'materials');
  const summary = make('div', 'desk-flow-summary'); summary.id = 'desk-flow-summary'; summary.dataset.key = summary.id; summary.tabIndex = -1;
  const status = make('div', 'desk-flow-status');
  add(status, make('p', 'row-title', current ? current.label + ' · ' + current.words : 'Training workflow'),
    materials?.total ? make('p', 'quiet', materials.available + ' of ' + materials.total + ' drafts available.') : null,
    current?.warning ? make('p', 'desk-flow-warning', current.warning) : null);
  if (materials?.total) {
    const meter = make('progress', 'desk-draft-meter');
    meter.max = materials.total; meter.value = materials.available;
    meter.setAttribute('aria-label', 'Drafts available'); status.append(meter);
  }
  const available = canOpenMaterials && list(found.cards).find(card => card.seen && card.state !== 'left-out');
  const open = available ? capsule('Open draft', 'quiet', () => openMaterial(available), 'desk-open-draft') : null;
  if (open) open.setAttribute('aria-label', 'Open draft: ' + available.label);
  add(summary, status, open);
  if (!compact) box.append(summary);
  else if (current?.warning) box.append(make('p', 'desk-flow-warning', current.warning));
  if (flow.note) box.append(make('p', 'quiet', flow.note));
  const expanded = make('details', 'desk-flow-expanded'); expanded.dataset.key = 'desk-flow-expanded';
  const toggle = make('summary', '', 'Explore workflow'); toggle.dataset.key = 'desk-flow-toggle';
  expanded.append(toggle, route);
  if (selected) {
    details.setAttribute('aria-labelledby', 'desk-flow-' + selected.id);
    add(details, make('p', '', selected.detail), selected.warning ? make('p', 'desk-flow-warning', selected.warning) : null,
      selected.decision ? make('p', 'quiet', selected.decision) : null,
      selected.phase ? make('p', 'row-title', selected.phase) : null,
      ...list(selected.counts).map(count => make('p', 'quiet', count.done + ' of ' + count.total + ' ' + count.label + '.')));
    const items = names => {
      const rows = make('ul', 'desk-flow-items');
      for (const name of names) {
        const material = list(found.cards).find(card => card.name === name);
        if (!material) continue;
        const open = canOpenMaterials && (material.seen || material.state === 'decide')
          ? capsule('Open', 'quiet', () => openMaterial(material), 'desk-flow-open ' + name) : null;
        if (open) open.setAttribute('aria-label', 'Open ' + material.label);
        rows.append(add(make('li'), add(make('div'), make('p', 'row-title', capital(material.label)),
          make('p', 'quiet', material.state === 'ready' ? 'Marked ready' : material.state === 'draft' ? 'Draft available'
            : material.says), material.seen && ['queued','writing','held'].includes(material.state)
            ? make('p', 'quiet', 'Previous draft available.') : null), open));
      }
      return rows;
    };
    for (const branch of list(selected.branches)) {
      const group = add(make('section', 'desk-flow-branch'),
        make('h3', 'row-title', branch.label + ' · ' + branch.words),
        make('p', 'quiet', branch.available + ' of ' + branch.total + ' drafts available.'),
        branch.detail ? make('p', 'quiet', branch.detail) : null, items(branch.materials));
      details.append(group);
    }
    if (selected.materials) details.append(items(selected.materials));
    if (hasPlanReview && ['outline','plan'].includes(selected.id)) details.append(capsule('Review ' + (selected.id === 'outline' ? 'outline' : 'teaching plan'), 'quiet', () => {
      const panel = byId('desk-plan-review'); if (panel) { panel.focus(); panel.scrollIntoView({block:'start'}); }
    }, 'desk-flow-review-plan'));
    if (selected.id === 'research' && canOpenMaterials) details.append(capsule('Open research & sources', 'quiet', () => {
      deskChoosePart(held, { sources: true });
      const part = main().querySelector('.parts-item[aria-current="true"]');
      if (part) part.focus({preventScroll:true});
    }, 'desk-flow-research'));
  }
  expanded.append(details); box.append(Drafting.cultExpandable(expanded));
  return box;
}

// The start's progress band, while it works: whether the person is needed, the step in
// hand, and one clock for the whole start. Documents the start could not add come first.
function progressPart(found, held, lead) {
  if (held.unsent) return unsentPart(held, lead === 'unsent');
  const progress = found.progress || {};
  const run = view.run;
  const controls = make('div', 'bar');
  if (deskOurs()) {
    if (['working', 'waiting', 'paused'].includes(run.state)) controls.append(
      capsule('Stop training', 'quiet', openSheet('stop-run', 'stop'), 'stop'));
    if (['paused', 'stopped'].includes(run.state)) {
      const resume = capsule('Resume training', 'quiet', () => steer('resume', resume), 'resume');
      controls.append(resume);
    }
  }
  if (!progress.running && !controls.childNodes.length) return null;
  if (run.guide_first && run.research_progress?.phase === 'complete' && !progress.running)
    return controls.childNodes.length ? controls : null;
  if (researching(run) && ['standard','essential'].includes(run.course?.depth) && !run.problem
      && ['investigate','synthesize','review'].includes(run.research_progress.phase)) {
    const rows = lessonRows(run);
    const n = rows.filter(row => row.evidence?.lesson).length;
    const label = {investigate:'Writing lessons', synthesize:'Assembling lessons',review:'Checking sources'}[run.research_progress.phase];
    const summary = make('strong','',label + ' · ' + n + ' of ' + rows.length + ' drafted');
    summary.setAttribute('role','status');
    const info = add(make('details','outline-notes'),make('summary','','Research activity'),researchActivity(run));
    info.dataset.key = 'course-progress';
    return add(make('div','course-progress'),add(make('div','course-tools'),summary,controls),info);
  }
  if (researching(run)) return researchActivity(run, controls);
  // The line is blank while something on the desk needs the person.
  const line = progress.line ? make('p', '', progress.line) : null;
  if (line) line.setAttribute('role', 'status');
  const building = progress.running ? make('h3', 'card-title', progress.doing || 'Preparing your training') : null;
  const materials = list(found.cards).filter(one => one.state !== 'left-out');
  const available = materials.filter(one => one.seen).length;
  const status = progress.running ? make('p', 'quiet', run.training_plan_pending
    ? 'Next: review the topics and teaching plan before the materials are built.'
    : materials.length ? available + ' of ' + materials.length + ' drafts available.'
      : 'Preparing the first material. It will appear here when it is ready.') : null;
  // The current step is already above; the selected queued material explains its wait.
  const next = progress.next ? make('p', 'quiet', 'Up next: ' + progress.next.label + '.') : null;
  // What each assistant working now is doing, with Show activity (ui-kit/activity.js).
  const doing = progress.running && typeof StudioActivity !== 'undefined'
    ? StudioActivity.live(run.workers, { load: jobLines(view.path) }) : null;
  const activity = doing ? add(make('details', 'desk-progress-activity'),
    make('summary', '', list(run.workers).length > 1
      ? 'Activity · ' + list(run.workers).length + ' assistants' : 'Activity'), doing) : null;
  if (activity) {
    activity.dataset.key = 'desk-progress-activity';
    activity.querySelector('summary').dataset.key = 'desk-progress-activity-toggle';
  }
  // Keep the latest reported work visible without repeating the worker's heading/clock.
  const workers = list(run.workers);
  const now = progress.running && workers.length === 1 && workers[0].now?.text;
  const latest = now ? add(make('p', 'activity-now'), make('strong', '', 'Now: '), now) : null;
  // Time is a detail, never an estimate of what is left: elapsed time keeps growing.
  const timing = run.timing ? timeDetails(measuredTime(run)) : progress.started_at
    ? timeDetails(make('p', 'quiet desk-clock', deskKit.clock(progress))) : null;
  const band = add(make('section', 'desk-progress'),
    add(make('div', 'desk-progress-head'), building, controls.childNodes.length ? controls : null),
    line, found.progress?.map ? null : status, next, latest,
    activity || timing ? add(make('div', 'desk-progress-details'), activity, timing) : null);
  band.setAttribute('aria-label', 'Training progress');
  return add(make('div'), band, researchActivity(run));
}

function timeDetails(line) {
  if (!line) return null;
  const node = add(make('details', 'desk-time'), make('summary', '', 'Time so far'), line,
    make('p', 'quiet', 'Elapsed time includes waiting. It is not an estimate of what is left.'));
  node.dataset.key = 'desk-time';
  node.querySelector('summary').dataset.key = 'desk-time-toggle';
  return node;
}

function unsentPart(held, lead) {
  const path = view.path;
  const files = list(held.unsent.files);
  const again = async (control, sent) => {
    if (view.busy) return;
    const turn = view.turn;
    view.busy = true;
    control.disabled = true;
    const added = sent.length ? await addHeld(path, sent) : await allAdded(path);
    view.busy = false;
    if (turn !== view.turn) return;
    if (added) toast('That is all of them. It carries on from here.');
    paintDesk(false);
    refresh();
  };
  if (!files.length) {
    const done = capsule('That is all of them', lead ? 'filled' : '',
      () => again(done, []), 'desk-all-added');
    return callout('late', make('p', '', 'Your documents are added, but saying that is all '
      + 'of them did not reach Training Studio.'), make('p', 'quiet', held.unsent.why),
    add(make('div', 'bar'), done));
  }
  const names = files.map((file) => file.name);
  const one = files.length === 1;
  const retry = capsule(one ? 'Add it again' : 'Add them again', lead ? 'filled' : '',
    () => again(retry, files), 'desk-add-again');
  const without = capsule(one ? 'Start without it' : 'Start without them', '',
    () => again(without, []), 'desk-without');
  return callout('late', make('p', '', (one ? 'One document could not be added: '
    : count(files.length, 'document', 'documents') + ' could not be added: ') + series(names)
    + (one ? '. Add it again, or start without it.' : '. Add them again, or start without them.')),
  held.unsent.why ? make('p', 'quiet', held.unsent.why) : null,
  add(make('div', 'bar'), retry, without));
}

async function addSource() {
  const path = view.path;
  try {
    const price = await ask('drafts/source-price', { path });
    if (view.path !== path || view.screen !== 'run') return;
    const chosen = { files: [] };
    const status = noticeBox('status');
    let sending = false;
    // A document pinned from the library while files were being added is drawn once they are.
    let pinned = null;
    const update = capsule('Update the research', 'filled', async () => {
      if (sending || !chosen.files.length) return;
      sending = true;
      update.disabled = true;
      say(status, 'Adding documents and updating the research…');
      try {
        const files = await Promise.all(chosen.files.map(async (file) =>
          ({ name: file.name, content: await base64Of(file) })));
        if (view.path !== path) return;
        const answer = await deskDecide('source', { files, keep: keepUploads() }, update);
        if (answer) {
          closeSheet();
          const kept = list(answer.library_kept);
          const missed = kept.filter((one) => one.state !== 'kept');
          if (kept.length) {
            toast(missed.length ? 'Added, but not kept in the Document Library: '
              + missed.map((one) => one.problem).join(' ') : 'Kept in the Document Library too.');
          }
        } else say(status, deskHeld(path).said || 'The source could not be added. Try again.');
      } catch (failure) {
        say(status, failure.message);
      } finally {
        sending = false;
        update.disabled = !chosen.files.length;
        if (pinned) {
          view.run = pinned;
          pinned = null;
          if (view.path === path) drawDesk(false);
        }
      }
    });
    update.disabled = true;
    // Or documents kept in the Document Library: pinned at once, with no upload and no new
    // library entry, and read only when the research is updated.
    const fromLibrary = libraryAdd(path, 'desk-source-library', (run) => {
      if (sending) {
        pinned = run;
        return;
      }
      view.run = run;
      // Files chosen here stay chosen: Update the research adds them and reads both.
      if (chosen.files.length) {
        say(status, 'Added from the Document Library. Update the research reads it with '
          + 'your files; until then nothing is read.');
        focusKey('desk-source-library');
        return;
      }
      closeSheet();
      deskHeld(path).sources = true;
      drawDesk(false).then(() => focusKey('desk-update-research'));
    });
    DESK.kitSheet = [sheetTitle('Add a source'),
      make('p', 'quiet', 'Add documents and read what updating the research will change.'),
      make('h3', 'sheet-part', '1. Add'),
      documentsPart(chosen, () => { update.disabled = sending || !chosen.files.length; }, true,
        DESK_WORDS.sourceHint),
      add(make('div', 'bar'), fromLibrary),
      make('h3', 'sheet-part', '2. What it changes'), make('p', '', price.words),
      make('p', '', price.afterwards), price.widened ? make('p', '', price.widened) : null,
      status, add(make('div', 'bar'), update, capsule('Cancel', 'quiet', () => {
        if (!sending) closeSheet();
      }))].filter(Boolean);
    openSheet('desk-kit', '')();
  } catch (failure) {
    deskHeld(path).said = failure.message;
    paintDesk(false);
  }
}

// The Sources, shared by every level: the account of the research, the research plan and
// the documents.
function sourcesPart(found) {
  const sources = found.sources || {};
  const account = sources.account;
  const node = card('Sources', 'desk-sources');
  if (account) {
    add(node, make('p', '', account.check && account.check.said), make('p', 'quiet', account.read),
      list(account.gaps).length ? add(make('div', 'card-part'),
        make('p', 'row-title', 'What the research could not settle'), bullets(account.gaps))
        : null,
      add(make('details', 'card-part'), make('summary', '', 'Read the research'),
        researchReading(account)));
  } else {
    add(node, make('p', 'quiet', DESK_WORDS.noResearch));
  }
  // Research that passed verification is kept in the Document Library too: said here.
  const kept = account && sources.library;
  if (kept && kept.state === 'kept') {
    add(node, make('p', 'quiet', 'Kept in the Document Library as research, revision '
      + kept.revision + '. Other studios can start from it.'));
  } else if (kept && kept.problem) add(node, make('p', 'quiet', kept.problem));
  const marks = sources.marked || {};
  for (const [id, mark] of Object.entries(marks)) {
    const finding = list(account && account.findings).find((one) => one.id === id);
    add(node, make('p', 'quiet', (mark === 'new' ? 'New: ' : 'Changed: ')
      + (finding ? finding.title : id)));
  }
  if (deskCanChange()) add(node, capsule('Add a source', 'quiet', addSource));
  add(node, updateChainPart());
  const plan = list(sources.plan).map((item) => (item && item.question) || String(item || ''))
    .filter(Boolean);
  if (plan.length) {
    add(node, add(make('div', 'card-part'), make('p', 'row-title', 'The research plan'),
      bullets(plan)));
  }
  const documents = list(sources.documents);
  if (documents.length) {
    add(node, add(make('div', 'card-part'), make('p', 'row-title', 'Your documents'),
      bullets(documents.map((one) => one.name + (one.readable === false
        ? ': it could not be read' : '')))));
  }
  add(node, deskLibraryPart());
  const aside = make('aside', 'desk-aside');
  aside.setAttribute('aria-label', 'Sources');
  return add(aside, node);
}

// The Document Library on the desk's Sources: documents pinned from it, a newer revision
// taken only when pressed, and Add from library. What is added waits, unread, until Update
// the research, which says first what it changes. Offered only where the research reads
// documents: Add a source is the way to widen it.
function deskLibraryPart() {
  const run = view.run || {};
  const held = run.documents;
  if (!deskCanChange() || !held || held.waiting) return null;
  const path = view.path;
  const after = (answer) => {
    view.run = answer;
    drawDesk(false);
  };
  const part = add(make('div', 'card-part desk-library'), make('p', 'row-title', 'From the Document Library'));
  const pinned = list(held.added).filter((one) => one.library);
  if (pinned.length) {
    const rows = make('ul', 'rows');
    for (const one of pinned) {
      rows.append(add(make('li', 'row'), add(make('div', 'row-text'),
        make('p', 'step-name', one.title || one.name), libraryWords(one)),
      one.update ? libraryUpdate(path, one, after) : null));
    }
    part.append(rows);
  } else {
    part.append(make('p', 'quiet', 'Choose documents kept on this computer for this training only.'));
  }
  const later = list(held.later).map((one) => one.name);
  const bar = add(make('div', 'bar'), libraryAdd(path, 'desk-library-add', after));
  if (later.length) {
    part.append(make('p', '', 'Not read yet: ' + series(later) + '. The research reads '
      + (later.length === 1 ? 'it' : 'them') + ' once you update it.'));
    bar.append(capsule('Update the research', '', openSheet('update-research',
      'desk-update-research'), 'desk-update-research'));
  }
  return add(part, bar);
}

// What the Document Library holds of a Ready guide or brief: kept, or the retry. Keeping it
// again changes no material and starts no job, so, like Mark ready, the person who runs the
// training is offered it while it is worked on in a conversation too; a teammate reads it.
function deskLibraryKept(found) {
  const kept = (deskHeld(view.path).view?.library || {})[found.name];
  if (!kept) return null;
  if (kept.state === 'kept') {
    // Return to draft keeps the revision: nothing in the library is removed.
    const line = make('p', 'quiet', 'Kept in the Document Library as Markdown, revision '
      + kept.revision + '.' + (list(found.actions).includes('draft')
        ? ' Return to draft leaves that revision in the library.' : ''));
    line.id = headingId(found.name) + '-library';
    // From the library, another studio can start from it.
    const onward = kept.document ? continueAction({ id: kept.document, revision: kept.revision },
      cardTitle(found)) : null;
    return onward ? add(make('div', 'card-part'), line, add(make('div', 'bar'), onward)) : line;
  }
  // A draft again, after an edit, Undo or Return to draft: the library still has it.
  if (kept.state === 'earlier') {
    return make('p', 'quiet', libraryEarlier(found, kept));
  }
  const said = kept.state === 'failed'
    ? make('p', 'problem', 'Not kept in the Document Library: ' + kept.problem)
    : make('p', 'quiet', 'Not kept in the Document Library yet.');
  if (!deskOurs()) return add(make('div', 'card-part'), said);
  const again = capsule(kept.state === 'failed' ? 'Keep in library again' : 'Keep in library', 'quiet',
    () => deskDecide('library-keep', { name: found.name }, again), 'desk-library-keep ' + found.name);
  return add(make('div', 'card-part'), said, add(make('div', 'bar'), again));
}

// What the Document Library holds of a guide or brief that is a draft again.
function libraryEarlier(found, kept) {
  return 'The Document Library keeps revision ' + kept.revision + ' of this '
    + deskNoun(found) + ' until you mark it ready again.';
}

function deskLead(run, held, ours) {
  if (view.sheet || view.after || !ours) return '';
  if (held.unsent) return 'unsent';
  if (run.question) return 'answer';
  if (run.problem && run.problem.action) return 'problem';
  if (adding(run)) return 'documents';
  if (run.training_plan && run.state === 'waiting') return 'training-plan';
  if (run.outline?.content_first && run.outline.waiting) return 'slide-text';
  // Mark this level ready leads only while something of the level waits for it.
  const shown = list(held.view?.cards).filter((one) => (one.level || '') === (held.level || ''));
  return levelCanBeReviewed(shown) && levelWaiting(shown).length ? 'ready' : '';
}

function slideTextReview(outline, held) {
  const path=view.path,turn=view.turn,key=outline.level||'';
  held.slideTextReviews ||= {};
  let state=held.slideTextReviews[key];
  if(!state||state.basis!==outline.sha256){
    state=held.slideTextReviews[key]={basis:outline.sha256,note:'',edits:null,
      draft:new Drafting.ReviewDraft(sent=>sent.action==='read'?ask('slide-text-draft',{path,level:outline.level||''}):send('slide-text-draft',{path,level:outline.level||null,...sent}),outline.sha256)};
  }
  const review=Drafting.slideContent({slides:outline.slides, separateDesign:Boolean(view.run.guide_first),
    label:'Review slide text'+(outline.level?' · Level '+outline.level:''),persistence:state.draft,
    note:state.note,onNote:note=>state.note=note,
    // Words written with each slide's design are corrected by asking for changes: an edit
    // here would leave the design describing other words.
    edits:outline.design?null:state.edits,onEdit:outline.design?null:slides=>state.edits=slides,
    onDecision:async(decision,note,edited)=>{
      const result=await send('outline',{path,level:outline.level||null,
        decision:decision==='changes'?'revise':'approve',note,seen:outline.sha256,
        draft_revision:state.draft.revision,
        ...(edited?{edited}:{})});
      if(view.turn!==turn)return;
      // Stay where the person was reading: the desk is redrawn in place, not from the top.
      state.note='';state.edits=null;view.run=result;await drawDesk(false);
      if (view.turn === turn && result.production?.expected) focusKey('production-start');
    }});
  review.id='slide-text-review';
  if (view.run.guide_first) review.append(slideTextExport(() => state.edits || outline.slides));
  return review;
}

function slideTextExport(read) {
  return capsule('Download slide text', 'quiet', () => {
    const text = read().map((slide, index) => [
      '## ' + (index + 1) + '. ' + slide.title, ...[slide.subtitle, slide.detail, slide.focal].map(slideWordsText),
      ...list(slide.points).map(point => '- ' + (typeof point === 'string' ? point
        : [point.label, point.text].filter(Boolean).join(' — '))),
      slideWordsText(slide.caveat), slideWordsText(slide.source), slide.notes && 'Speaker notes\n' + slide.notes
    ].filter(Boolean).join('\n\n')).join('\n\n');
    exportTrainingText('slide-text.md', text);
  }, 'export-slide-text');
}

function productionChoice(run) {
  const gate = run.production;
  if (!gate?.expected || run.state !== 'waiting' || run.question || run.problem) return null;
  const path = view.path, turn = view.turn;
  const design = gate.id.split('@')[0] === 'design';
  const title = (design ? 'Slide text approved' : 'Guide approved') + (gate.id.includes('@') && !gate.id.startsWith('level@')
    ? ' · ' + gate.id.split('@')[1] : '');
  const box = moveCard({ title, text: design
    ? 'Download the words or start visual design and rendering.'
    : 'This next step starts additional work and may incur cost.' });
  const problem = make('p', 'problem'); problem.setAttribute('role','alert');
  const start = capsule(gate.label, 'filled', async () => {
    if (view.busy) return;
    view.busy = true; start.disabled = true;
    try {
      const result = await send('production', {path, action:gate.id, expected:gate.expected});
      if (turn !== view.turn) return;
      view.run = result;
      const held = deskHeld(path);
      held.sources = false; held.level = gate.target.split('@')[1] || '';
      held.material[held.level] = gate.target;
    } catch (error) { problem.textContent = error.message; return; }
    finally { view.busy = false; start.disabled = false; }
    if (turn === view.turn) {
      await drawDesk(false);
      if (turn === view.turn) byId(headingId(gate.target))?.focus();
    }
  }, 'production-start');
  return add(box, add(make('div','bar'), start,
    design && run.outline ? slideTextExport(() => run.outline.slides) : null), problem);
}

function slideTextNotice(outline,held,shown){
  const deck=shown.find(one=>one.kind==='deck');
  const open=capsule('Review slide text','quiet',()=>{
    if(deck){held.sources=false;held.material[held.level||'']=deck.name;paintDesk(false);}
    const review=byId('slide-text-review'),heading=review?.querySelector('h2');
    if(review)review.scrollIntoView({block:'start'});
    if(heading){heading.tabIndex=-1;heading.focus({preventScroll:true});}
  },'desk-open-slide-text');
  return add(make('section','paper slide-text-notice'),make('h2','doc-title','Deck text needs your approval'),
    make('p','quiet','Review and correct the slide text in Deck before design starts. The other training materials stay available below.'),open);
}

// The provisional teaching scope is edited locally; only explicit approval starts research.
function outlinePlanReview(plan, held) {
  const path=view.path,turn=view.turn;
  if(!held.outlineEdit || (!held.outlineDirty && held.outlineBasis!==plan.expected)){
    held.outlineBasis=plan.expected;
    held.outlineEdit=JSON.parse(JSON.stringify(plan.outline));held.outlineRaw={};
  }
  const value=held.outlineEdit;
  const saved=make('p','quiet',held.outlineDirty?'Unsaved outline edits. Save outline or approve this version.':'Outline saved.');saved.setAttribute('role','status');
  const box=add(make('section','paper slide-text-review'),
    make('h2','doc-title','Review the training outline'));
  const status=plan.inputs_changed ? 'The inputs changed since this scan. Revise this starting outline for the current goal and source choices; no extra scan ran automatically.' : plan.scan.fallback ? 'The quick scan ended before a complete outline was accepted. This starting outline is incomplete and ready for your edits.' : 'One Quick scan prepared this provisional outline.';
  const allowed=plan.research_from||{};
  const scope=[allowed.documents?'your supplied documents':'',list(allowed.sites).length?'your selected sites':'',allowed.web?'the public web':''].filter(Boolean).join(', ');
  const actionBar = make('div','bar lesson-actions');
  if (plan.guide_first) box.classList.add('lesson-outline');
  else box.append(actionBar, saved);
  if (plan.guide_first) {
    const brief = plan.brief || {};
    const goal = add(make('details', 'outline-notes'), make('summary', '', 'Check against your original goal'),
      make('p', '', brief.topic), make('p','quiet',brief.audience));
    const heading = box.querySelector('h2');
    const headingRow = add(make('div','lesson-heading'), heading, Drafting.sample('training'));
    box.prepend(headingRow);
    box.append(make('p', 'lesson-purpose', value.overview));
    if (plan.course?.depth) {
      const {depth,requested,reason} = plan.course;
      const label = depth[0].toUpperCase() + depth.slice(1) + ' research';
      const route = add(make('div','course-route'),
        make('strong','', (requested === 'auto' ? 'Auto · ' : '') + label), make('span','',reason));
      box.append(route);
      const pages = list(plan.scan.suggestions);
      if (pages.length && !plan.inputs_changed) {
        const details = add(make('details','outline-notes'),make('summary','','Pages considered for the outline · ' + pages.length));
        for (const page of pages) {
          const link = make('a','',page.title);
          if (/^https?:\/\//i.test(page.url)) {
            link.href = page.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
            details.append(add(make('p',''),link));
          }
        }
        box.append(details);
      }
    }
    box.append(goal);
  }
  const consequence = make('p','quiet','Approval starts research from '+(scope || 'your selected sources')+'.');
  if (!plan.guide_first) box.append(consequence);
  if(plan.inputs_changed||plan.scan.fallback)box.append(make('p','quiet',status));
  const sampled = plan.scan.inputs || [];
  if (sampled.length) {
    const missing = sampled.filter(item => item.status === 'Empty' || item.status.startsWith('Skipped')).length;
    const label = 'Quick scan sources · ' + (sampled.length - missing) + ' of ' + sampled.length + ' with text';
    const details = make('details', 'outline-notes');
    const summary = make('summary', '', label);
    details.dataset.key = 'quick-scan-sources';
    summary.dataset.key = 'quick-scan-sources-toggle';
    box.append(add(details, summary,
      ...sampled.map(item => make('p', '', item.source + ' · ' + item.status))));
  }
  const overview=add(make('details','outline-notes'),make('summary','','Research approach, scan and limits'),
    make('p','quiet',(plan.inputs_changed||plan.scan.fallback?'':status+' ')+'The scan supplies no teaching evidence.'),
    make('p','quiet','Up to '+Math.min(plan.workers,value.sections.length)+' areas run in parallel; combining and independent checking follow.'),
    ['essential','standard'].includes(plan.course?.depth) ? make('p','quiet','Each lesson combines research, an example and practice. An independent reviewer checks the sources before guide approval.') :
    plan.research_policy?make('p','quiet','Focused first draft: up to '+plan.research_policy.facts_per_area+' essential facts and '+plan.research_policy.sources_per_area+' sources per area, including useful tutorials or labs. Optional depth stays in gaps. Read and download saved sections while checking continues.'):null,
    make('p','quiet','Outline limit: '+plan.limits.seconds+' seconds. Public pages saved: '+(plan.scan.captured || 0)+'.'),
    make('p','',value.overview),bullets(value.key_terms,'outline-points'),
    ...list(value.coverage).map(one=>make('p','',one.source+': '+one.covers)),bullets(value.gaps,'outline-points'));
  overview.dataset.key='outline-approach';
  overview.querySelector('summary').dataset.key='outline-approach-toggle';
  if (!plan.guide_first) box.append(overview);
  const local=(label,initial,key,update,long=true)=>{
    const node=make(long?'textarea':'input','input');if(long)node.rows=3;else node.type='text';
    node.id=key;node.dataset.key=key;node.value=held.outlineRaw[key]??initial;
    node.addEventListener('input',()=>{held.outlineRaw[key]=node.value;update(node.value);node.removeAttribute('aria-invalid');held.outlineDirty=true;saved.textContent='Unsaved outline edits. Save outline or approve this version.';});
    const field=add(make('label','field'),make('span','field-label',label),node);field.htmlFor=key;
    return field;
  };
  const array=raw=>raw.split('\n').map(s=>s.trim()).filter(Boolean);
  const sections=make('ol',plan.guide_first ? 'outline-lessons' : 'slide-text-list');
  const picker=make('select','input');
  picker.dataset.key='outline-picker';
  picker.setAttribute('aria-label','Lesson to edit');
  const duration=make('p','quiet');
  const validTime = section => Number.isInteger(section.minutes) && section.minutes > 0 && section.minutes <= 1440;
  const tally=()=>{
    const minutes = value.sections.reduce((sum, section) => sum + (validTime(section) ? section.minutes : 0), 0);
    const time=plan.brief?.['time limit'];
    duration.textContent=count(value.sections.length,'lesson','lessons')+(minutes?' · '+minutes+' min planned':'')
      +(time && time!=='None given'?' · Requested '+time:'');
  };
  const choose=id=>{
    held.lesson=id;
    picker.value=id;
    for (const item of sections.children) {
      const active = item.dataset.lesson === id;
      if (!plan.guide_first) item.hidden = !active;
      else {
        item.querySelector('.lesson-fields').hidden = !active;
        item.querySelector('.lesson-expand').setAttribute('aria-expanded', String(active));
      }
    }
  };
  picker.addEventListener('change',()=>choose(picker.value));
  for(const [index,section] of value.sections.entries()){
    const key='outline-'+section.id;
    const unit = plan.guide_first ? 'Lesson ' : 'Section ';
    const remove=capsule('Remove '+unit.toLowerCase()+(index+1),'quiet',()=>{
      value.sections.splice(index,1);for(const field of Object.keys(held.outlineRaw))if(field.startsWith(key+'-'))delete held.outlineRaw[field];held.outlineDirty=true;paintDesk(true);focusKey('outline-add');
    },key+'-remove');remove.disabled=value.sections.length<=1;
    const row=add(make('li','slide-text-item'),make('h3','sheet-part','Section '+(index+1)),
      local(unit+(index+1)+' title',section.title,key+'-title',text=>section.title=text,false),
      local(unit+(index+1)+' learning objectives',section.objectives.join('\n'),key+'-objectives',text=>section.objectives=array(text)),
      local(unit+(index+1)+' research questions',section.questions.join('\n'),key+'-questions',text=>section.questions=array(text)),
      make('p','field-hint','One objective per line, up to six. One research question per line, up to three.'),remove);
    const option=make('option','',(index+1)+'. '+section.title);
    option.value=section.id;picker.append(option);
    row.dataset.lesson=section.id;
    row.querySelector('input').addEventListener('input',()=>{option.textContent=(index+1)+'. '+section.title;});
    if(plan.guide_first){
      const optional=(label,field,long=true)=>local(label,section[field]??'',key+'-'+field,raw=>{
        if(raw.trim())section[field]=field==='minutes'?Number(raw):raw.trim();
        else delete section[field];
        tally();
      },long);
      const more=add(make('details','outline-notes'),make('summary','','Research questions and options'),
        row.querySelector('[data-key="'+key+'-questions"]').closest('label'),row.querySelector('.field-hint'),remove);
      row.append(optional('Practice and success criteria','exercise'),optional('Leave out','exclude',false),
        optional('Minutes','minutes',false),more);
    }
    if (plan.guide_first) {
      const fields = make('div', 'lesson-fields');
      fields.id = key + '-fields';
      const title = make('span','lesson-title');
      const time = make('span','lesson-time');
      const aim = make('p','lesson-aim');
      const practice = make('p','lesson-practice');
      const summary = () => {
        title.textContent = section.title || 'Untitled lesson';
        time.textContent = validTime(section) ? section.minutes + ' min' : 'Set time';
        aim.textContent = section.objectives.join(' · ') || 'Add a learning goal.';
        practice.textContent = section.exercise ? 'Practice · ' + section.exercise : '';
        practice.hidden = !section.exercise;
      };
      summary();
      for (const field of Array.from(row.querySelectorAll('input,textarea'))) field.addEventListener('input', summary);
      const expand = button('', 'lesson-expand', () => choose(held.lesson === section.id ? '' : section.id), key + '-expand');
      expand.setAttribute('aria-controls', fields.id);
      add(expand, make('span', 'guide-number', String(index + 1)), title, time, make('span','lesson-chevron'));
      fields.append(...Array.from(row.childNodes).slice(1));
      row.replaceChildren(expand, aim, practice, fields);
    }
    sections.append(row);
  }
  tally();
  choose(value.sections.some(s=>s.id===held.lesson)?held.lesson:plan.guide_first?'':value.sections[0].id);
  if (plan.guide_first) {
    duration.className = 'guide-kicker';
    box.append(add(make('div','lesson-tally'),duration, make('p','field-hint','Select a lesson to edit.')));
  } else box.append(duration,picker);
  const addSection=capsule(plan.guide_first ? 'Add lesson' : 'Add section','quiet',()=>{
    let at=1;while(value.sections.some(one=>one.id==='section-new-'+at))at++;
    const id='section-new-'+at;
    value.sections.push({id,title:plan.guide_first ? 'New lesson' : 'New section',objectives:['Describe the learning objective.'],questions:['What should research establish for this section?']});
    held.lesson=id;held.outlineDirty=true;paintDesk(true);focusKey('outline-'+id+'-title');
  },'outline-add');addSection.disabled=value.sections.length>=8;
  const extra = local('Your additional research questions',value.personal_questions.join('\n'),'outline-personal',text=>value.personal_questions=array(text));
  const hint = make('p','field-hint','Research includes every question you keep. Up to eight, one per line.');
  box.append(sections);
  if (plan.guide_first) {
    const questions = add(make('details','outline-notes'),make('summary','','Additional questions'), extra, hint);
    questions.dataset.key = 'outline-questions';
    questions.open = value.personal_questions.length > 0;
    const statusRow = add(make('div','lesson-status'),saved,consequence);
    box.append(statusRow,actionBar,addSection,questions,overview);
  } else box.append(addSection,extra,hint);
  const problem=make('p','problem');problem.setAttribute('role','alert');
  if(held.outlineBasis!==plan.expected)problem.textContent='The inputs or saved outline changed while you edited. Your answers are kept here. Copy them before reloading the latest outline.';
  const save=capsule('Save outline','quiet',()=>decide('save'),'outline-save');
  const approve=capsule('Approve outline & research','filled',()=>decide('approve'),'training-plan-build');
  async function decide(decision){
    if(view.busy)return;
    problem.textContent='';
    const fail=(key,message)=>{problem.textContent=message;const node=box.querySelector('[data-key="'+key+'"]');if(node){const row=node.closest('[data-lesson]');if(row)choose(row.dataset.lesson);
      const more=node.closest('details');if(more)more.open=true;
      node.setAttribute('aria-invalid','true');node.focus();}return false;};
    for(const [index,section] of value.sections.entries()){
      const key='outline-'+section.id,at=(plan.guide_first?'Lesson ':'Section ')+(index+1)+': ';
      if(section.minutes!==undefined&&!validTime(section))return fail(key+'-minutes',at+'use 1 to 1,440 whole minutes.');
      for(const field of ['exercise','exclude'])if(section[field]?.length>500)return fail(key+'-'+field,at+'use at most 500 characters.');
      if(!section.title.trim()||section.title.length>160)return fail(key+'-title',at+'give a title of 160 characters or fewer.');
      if(!section.objectives.length||section.objectives.length>6||section.objectives.some(s=>s.length>500))return fail(key+'-objectives',at+'keep one to six learning objectives, each at most 500 characters.');
      if(!section.questions.length||section.questions.length>3||section.questions.some(s=>s.length>400))return fail(key+'-questions',at+'ask one to three research questions, each at most 400 characters.');
    }
    if(value.personal_questions.length>8||value.personal_questions.some(s=>s.length>300))return fail('outline-personal','Keep up to eight additional questions, each at most 300 characters.');
    view.busy=true;
    const controls=[...box.querySelectorAll('input,textarea,button')].filter(node=>!node.disabled);controls.forEach(node=>node.disabled=true);
    try{
      const result=await send('training-plan',{path,expected:held.outlineBasis,decision,outline:value});
      if(view.turn!==turn)return;
      held.outlineDirty=false;held.outlineBasis=null;view.run=result;
      if(decision==='save')toast('Outline saved. No assistant work started.');
    }catch(error){problem.textContent=error.message;}
    finally{view.busy=false;controls.forEach(node=>node.disabled=false);}
    if(view.turn===turn&&!problem.textContent) {
      await drawDesk(decision!=='approve');
      // One deliberate transition. Polls never scroll the page.
      if (view.turn === turn && decision === 'approve' && plan.course?.depth) window.scrollTo(0,0);
    }
  }
  add(actionBar,approve,save,problem);
  return box;
}

async function openOutlineFlow(){
  const path=view.path;
  try{
    const preview=await ask('outline-flow',{path});
    const problem=make('p','problem');problem.setAttribute('role','alert');
    const use=capsule('Use the outline-first flow','filled',async()=>{
      if(view.busy)return;
      view.busy=true;use.disabled=true;
      try{
        view.run=await send('outline-flow',{path,expected:preview.expected});
        closeSheet();await drawDesk(true);toast('Flow changed. Resume training starts the quick scan.');
      }catch(error){problem.textContent=error.message;}
      finally{view.busy=false;use.disabled=false;}
    },'outline-flow-adopt');
    DESK.kitSheet=[sheetTitle('Plan before research'),
      make('p','',preview.reason||'Choose the outline before paying for detailed research.'),
      make('h3','sheet-part','What is kept'),bullets(preview.keeps,'outline-points'),
      make('h3','sheet-part','What is replaced'),bullets(preview.replaces,'outline-points'),
      make('p','quiet',preview.next),problem,
      add(make('div','bar'),preview.can_adopt?use:null,capsule('Cancel','quiet',closeSheet,'cancel'))];
    openSheet('desk-kit','outline-flow')();
  }catch(error){toast(error.message);}
}


function trainingPlanReview(plan, held) {
  if(plan.outline_first)return outlinePlanReview(plan,held);
  const path = view.path, turn = view.turn;
  const box = add(make('section', 'paper slide-text-review'),
    make('h2', 'doc-title', 'Here’s what this training will cover'),
    make('p', 'quiet', 'Check the topics, depth and order. Ask for changes, or let me build the selected materials from this plan.'));
  for (const level of list(plan.levels)) {
    if (level.level) box.append(make('h3', 'sheet-part', 'Level ' + level.level));
    if (list(level.objectives).length) box.append(bullets(level.objectives, 'outline-points'));
    const modules = make('ol', 'slide-text-list');
    for (const module of list(level.modules)) {
      const row = add(make('li', 'slide-text-item'), make('h3', 'row-title', module.title),
        make('p', 'quiet', module.minutes + ' minutes'), bullets(module.items, 'outline-points'));
      const practice = make('details', 'outline-notes');
      add(practice, make('summary', '', 'Examples and exercises'),
        module.example ? make('p', '', module.example) : null,
        ...list(module.practice).map(text => make('p', '', text)));
      row.append(practice); modules.append(row);
    }
    box.append(modules);
    if (level.gaps && level.gaps.trim()) box.append(add(make('details'),
      make('summary', '', 'Source gaps and exclusions'), make('p', 'desk-plain', level.gaps)));
  }
  const label = make('label', 'field');
  const input = make('textarea', 'input'); input.rows = 3; input.value = held.planNote || '';
  input.id = 'training-plan-note'; input.maxLength = 4000; label.htmlFor = input.id;
  input.dataset.key = 'training-plan-note';
  input.addEventListener('input', () => { held.planNote = input.value; });
  add(label, make('span', 'field-label', 'Anything to change?'), input);
  const levels = list(plan.levels).map(level => level.level).filter(Boolean);
  const scope = make('label', 'field');
  const select = make('select', 'input'); select.dataset.key = 'training-plan-scope';
  select.setAttribute('aria-label', 'Apply changes to');
  select.setAttribute('aria-describedby', 'training-plan-scope-help');
  for (const [value, text] of [['auto', 'Automatic — from my request'], ...levels.map(level => [level, 'Level ' + level + ' only']), ['all', 'All levels']]) {
    const option = make('option', '', text); option.value = value; select.append(option);
  }
  select.value = held.planScope || 'auto';
  const scopeNote = make('p', 'field-hint');
  scopeNote.id = 'training-plan-scope-help';
  const scopeChanged = () => {
    held.planScope = select.value;
    scopeNote.textContent = select.value === 'auto' ? 'Name a level in your request to revise only that plan. Choose All levels for broader changes.' : select.value === 'all' ? 'Revise every level’s plan. The research is kept.' : 'Revise only level ' + select.value + '. Other levels and the research are kept.';
  };
  select.addEventListener('change', scopeChanged); scopeChanged();
  add(scope, make('span', 'field-label', 'Apply changes to'), select, scopeNote);
  const problem = make('p', 'problem'); problem.setAttribute('role', 'alert');
  const change = capsule('Ask for changes', '', () => decide('changes'), 'training-plan-changes');
  const build = capsule('Build the training', 'filled', () => decide('approve'), 'training-plan-build');
  async function decide(decision) {
    if (view.busy) return;
    if (decision === 'changes' && !input.value.trim()) { problem.textContent = 'Say which topics, depth or examples should change.'; input.focus(); return; }
    view.busy = true; build.disabled = change.disabled = true; problem.textContent = '';
    try {
      const run = await send('training-plan', {path, expected: plan.expected, decision,
        note: decision === 'changes' ? input.value.trim() : null,
        ...(decision === 'changes' && select.value !== 'auto' ? {levels: select.value === 'all' ? levels : [select.value]} : {})});
      if (view.turn !== turn) return;
      held.planNote = ''; held.planScope = 'auto'; view.run = run;
    } catch (error) { problem.textContent = error.message; }
    finally { view.busy = false; build.disabled = change.disabled = false; }
    if (view.turn === turn && !problem.textContent) await drawDesk(true);
  }
  return add(box, label, levels.length > 1 ? scope : null, problem, add(make('div', 'bar'), change, build));
}

// --- the workbench -------------------------------------------------------------------
// On a wide screen the desk is three columns: the training's parts, the material itself,
// and one rail for everything about the assistant. Each part of the page says which it
// belongs to; the shared stylesheet lays them out, and on a narrow screen they simply
// follow one another as before.
function zoned(zone, node) {
  if (node && node.dataset) node.dataset.zone = zone;
  return node;
}

// Several parts that share a zone, kept together as one: the rail is then as tall as its
// own parts and no taller, whatever the work beside it needs.
function gathered(zone, nodes) {
  const inside = nodes.filter(Boolean);
  if (!inside.length) return null;
  const box = add(make('div', 'workbench-' + zone), ...inside);
  box.dataset.zone = zone;
  return box;
}

// Where the training is in the one arc every studio shares: Brief, Plan, Make, Ship.
function workbenchPhase(found, run, { preparingPlan, waitingPlan }) {
  const counts = found.standing?.counts || {};
  const yours = found.standing?.state === 'needs-you';
  // Reading and marking drafts ready is still Make: Ship begins once nothing is left to
  // write, read or decide, and the training only has to be sent.
  const at = preparingPlan || waitingPlan ? 1
    : counts.to_write || researching(run) || !counts.materials
      || counts.drafts || counts.attention || counts.decision ? 2 : 3;
  const finished = Boolean(run.finished) && !counts.drafts && !counts.attention && !counts.decision;
  return { at, yours: yours || Boolean(waitingPlan), finished };
}

// The shared arc (StudioShell.arc), as Blog Studio's and Presentation Studio's desks draw it:
// numbered marks, the wash as far as the work has come, and a light that travels the line
// while the assistant works. Its note says whose turn the phase in hand is.
function workbenchArc(found, run, flags) {
  if (typeof StudioShell === 'undefined' || !StudioShell.arc) return null;
  const { at, yours, finished } = workbenchPhase(found, run, flags);
  const notes = ['', yours && at === 1 ? 'yours to approve' : '', yours && at === 2 ? 'yours to review' : '',
    'ready to send'];
  const line = StudioShell.arc({ at, yours, finished, note: finished ? '' : notes[at] },
    'Where this training is');
  // The light travels only while the assistant is at work, never under "ready to send".
  line.dataset.live = String(Boolean(found.progress?.running) && !yours && !finished);
  return line;
}

// A line of light across the top of the desk: moving in the studio's colour while the
// assistant works, amber while something waits for the person, still otherwise.
function workbenchPulse(found, run) {
  if (typeof StudioShell === 'undefined' || !StudioShell.pulse) return null;
  return StudioShell.pulse(found.standing?.state === 'needs-you' ? 'yours'
    : found.progress?.running ? 'working' : 'still');
}

// The move card is the shared one (StudioShell.move); the desk adds its own controls under
// it, so their keys keep the focus where it was. Without the shell kit the same card is
// drawn plainly.
function moveCard({ title, text = '', calm = false, working = false }) {
  if (typeof StudioShell !== 'undefined' && StudioShell.move) return StudioShell.move({ title, text, calm, working });
  const card = add(make('section', 'move-card' + (working ? ' move-card-working' : calm ? ' move-card-calm' : '')),
    calm ? null : working ? make('p', 'move-label', 'Working') : make('p', 'move-label', 'Your move'),
    make('h2', 'move-title', title), text ? make('p', calm || working ? 'quiet' : '', text) : null);
  card.dataset.zone = 'rail'; card.dataset.key = 'workbench-move';
  if (!calm) card.setAttribute('aria-label', working ? 'Working' : 'Your move');
  return card;
}

// The one thing that waits for the person, said as a question with its one action. With
// nothing waiting it says so, so the rail never leaves that in doubt.
function workbenchMove(found, held, run) {
  const standing = found.standing;
  if (!standing) return null;
  const next = standing.next;
  // The open draft already offers its own Mark ready action.
  if (next?.material && !held.sources && next.material === held.material[held.level]
      && levelWaiting(list(found.cards)).some(card => card.name === next.material)) return null;
  // Open a material's card on the desk: its level, the material, then into view.
  const open = (to) => {
    deskGoTo(held, { next: to }, null);
    paintDesk(false);
    const target = to.material ? byId(headingId(to.material))
      : byId({ plan: 'desk-plan-review' }[to.kind] || '') || main().querySelector('.move-target');
    if (target) { target.scrollIntoView({ block: 'start' }); target.focus({ preventScroll: true }); }
  };
  if (standing.state !== 'needs-you' || !next) {
    // Nothing waits on the person, but there may be something they can do now: mark a
    // finished draft ready while the rest is made, or resume a run they halted.
    const offer = standing.offer;
    const act = !offer || !deskOurs() ? null : offer.kind === 'resume'
      ? capsule(offer.label, '', (event) => steer('resume', event.currentTarget), 'workbench-move-resume')
      : capsule(offer.label, 'quiet', () => open(offer), 'workbench-move-offer');
    const isWorking = Boolean(found.progress?.running && !offer && standing.phase !== 'ready');
    const calm = moveCard({ calm: !isWorking, working: isWorking,
      title: standing.phase === 'ready' ? 'Everything here is ready'
        : offer?.kind === 'resume' ? standing.words + ': resume when you are ready'
        : offer ? 'Drafts are ready to mark while work continues'
        : isWorking ? (standing.words || 'Working on it')
        : 'Nothing is yours right now',
      text: standing.phase === 'ready' ? 'Send it where it goes from Export & share.'
        : offer ? offer.says
        : isWorking ? (standing.sentence || 'Read what is finished while the rest is made.')
          : standing.sentence || '' });
    if (act) calm.append(add(make('div', 'bar'), act));
    return calm;
  }
  const go = capsule((next.label || 'Open it').replace(/blueprint/gi, 'plan'), '', () => open(next), 'workbench-move-go');
  // The move counts the whole training; the standing below it counts the level in view.
  const levels = Object.keys(standing.levels || {}).filter(Boolean);
  const across = levels.length > 1 ? ' That is across levels '
    + levels.slice(0, -1).join(', ') + ' and ' + levels.at(-1) + '.' : '';
  const card = moveCard({ title: standing.words, text: standing.sentence ? standing.sentence + across : '' });
  card.append(add(make('div', 'bar'), go));
  return card;
}

// What the earlier runner left when saved work was opened on the desk: a pause or stop, a
// failure, a worker's question. Each is History: nothing is resumed, tried again or answered.
function savedHistory(saved) {
  const said = [];
  if (saved.halt) said.push('The earlier runner was ' + saved.halt + '.');
  if (saved.problem && saved.problem.what) {
    // The saved words end their sentence, with or without the full stop they were kept with.
    // A closing bracket or quote ends one only after a sentence's own stop: "(timeout)" does not.
    const what = String(saved.problem.what).trim();
    said.push('The earlier runner stopped on a failure: ' + what
      + (/[.!?…][”"’')\]]*$/.test(what) ? '' : '.') + ' That step stays unfinished and is not tried again.');
  }
  if (saved.question && saved.question.text) {
    said.push('A worker asked: “' + saved.question.text + '” It was not answered, and that '
      + 'step stays unfinished.');
  }
  // What the saved work holds that did not open on the desk, each kept as it is: an outline
  // that could not be read, a file written but never saved, what was never made (#547).
  for (const note of Array.isArray(saved.notes) ? saved.notes : []) {
    if (typeof note === 'string' && note) said.push(note);
  }
  return add(card('Saved runner history'), ...said.map((text) => make('p', '', text)),
    make('p', 'quiet', 'This remains in the original saved records; no work was resumed.'));
}

// What the progress card is drawn from that moves while a training works: the time so far,
// each assistant at work, how far research has come and what it has cost. A change to these
// alone draws that card again where it stands and leaves the rest of the desk exactly as it
// is, so a poll never takes away what is being typed, its Undo, or the slide or section
// being read.
const DESK_TICKING = ['timing', 'workers', 'research_progress', 'spent', 'decided'];

function deskTicking(run) {
  return JSON.stringify(DESK_TICKING.map((name) => run[name]));
}

// Everything else the run says, so that any of it the desk shows, today's fields or a later
// one, draws the desk again when it changes.
function deskSettled(run) {
  const rest = { ...run };
  for (const name of DESK_TICKING) delete rest[name];
  return rest;
}

// The progress card in each rail drawn, and what it was drawn from.
const DESK_PROGRESS = new WeakMap();

// A word being composed with an input method is never drawn over: the desk waits for it, and
// is drawn once the word is done.
if (typeof document !== 'undefined' && document.addEventListener) {
  document.addEventListener('compositionstart', (event) => {
    if (event.target && event.target.dataset) event.target.dataset.composing = 'true';
  });
  document.addEventListener('compositionend', (event) => {
    if (event.target && event.target.dataset) delete event.target.dataset.composing;
    const held = view.screen === 'run' && view.path ? deskHeld(view.path) : null;
    if (held && held.composedLate) {
      held.composedLate = false;
      paintDesk(false);
    }
  });
}

// The progress card in a rail kept from an earlier draw, drawn again where it stands once what
// it is drawn from has moved. A disclosure in it stays as the person left it.
function deskProgress(box, progress, ticking) {
  const kept = DESK_PROGRESS.get(box);
  if (!kept || kept.ticking === ticking) return;
  kept.ticking = ticking;
  if (!kept.node || kept.node.parentNode !== box) return;
  const next = progress();
  if (next) {
    const was = new Map(Array.from(kept.node.querySelectorAll('details'))
      .filter((node) => node.dataset.key).map((node) => [node.dataset.key, node.open]));
    for (const node of next.querySelectorAll('details')) {
      if (was.has(node.dataset.key)) node.open = was.get(node.dataset.key);
    }
    box.insertBefore(next, kept.node);
  }
  kept.node.remove();
  kept.node = next;
}

// These are saved contributions from the existing bounded research workers. Only the
// checked guide can be approved. Keep a readable lesson selected as its peers arrive.
function lessonRows(run) {
  const progress = run.research_progress;
  if (!progress || run.problem?.creator_review || ['invalidated', 'creator-approved'].includes(progress.phase)) return [];
  const combined = list(progress.combining);
  return list(progress.streams).map(area => {
    const lesson = run.lessons?.[area.id];
    const row = combined.find(item => item.id === area.id);
    if (row?.preview || !lesson || !area.evidence?.facts?.length || area.status !== 'kept')
      return {...(row || area), lesson, evidence:area.status === 'kept' ? area.evidence : null};
    // Show the approved task alongside accepted evidence immediately, even when
    // another investigation stalls. Never claim that a writer has finished it.
    const evidence = area.evidence;
    if (evidence.lesson) return {id:area.id,lesson,evidence,status:'kept',
      preview:{sections:[{title:lesson.title,text:evidence.lesson.explanation}],
        digest:run.lesson_previews?.[area.id]?.expected || evidence.basis}};
    const sections = [{title:lesson.title, text:lesson.objectives.join('\n')},
      {title:'What the sources say',text:evidence.facts.map(fact => fact.statement).join('\n\n')}];
    if (lesson.exercise) sections.push({title:'Try it', text:lesson.exercise});
    return {id:area.id, lesson, evidence, status:row?.status || 'evidence', early:true,
      preview:{sections,sources:evidence.sources,truncated:evidence.truncated,
        digest:JSON.stringify([evidence.basis,evidence.generation,evidence.attempt])}};
  });
}

// A live lesson always uses the accepted packet for its own outline ID. An edit
// stays local until Save and never changes the source check under way.
function courseReader(rows, selected, picker, sources, held) {
  const {id, lesson, evidence} = selected;
  const snapshot = view.run.lesson_previews?.[id];
  const words = snapshot?.words || evidence.lesson;
  const edits = held.courseEdits ||= {};
  const editing = edits[id];
  const path = view.path;
  const chapter = rows.indexOf(selected) + 1;
  const title = make('h2','course-title',lesson.title);
  const eyebrow = make('p','course-kicker','Lesson ' + chapter + ' of ' + rows.length
    + (lesson.minutes ? '   ·   ' + lesson.minutes + ' min' : ''));
  const top = add(make('header','course-mast'),add(make('div',''),eyebrow,title),Drafting.sample('training'));
  const paper = add(make('article','paper course-page'),top,picker);
  const repaint = () => { held.drawn = ''; paintDesk(false); };
  const status = make('p','quiet', snapshot?.saved ? 'Your wording is saved. The source check covers the original text.'
    : 'Draft · Source check pending');
  const tools = add(make('div','course-tools'),status);
  paper.append(tools);
  if (editing) {
    status.textContent = 'Your edits go into the guide after checking. The reviewer checks the original draft.';
    const problem = make('p','problem',editing.error || '');
    problem.setAttribute('role','alert');
    for (const [key,label] of Object.entries({explanation:'Explanation',example:'Worked example',exercise:'Try it',answer:'Answer'})) {
      const control = field('lesson-' + key,label,editing.words,key,{long:true,rows:key === 'explanation' ? 6 : 3});
      control.querySelector('textarea').maxLength = 4000;
      paper.append(control);
      if (key === 'example') paper.append(GuideReview.diagramEditor(control.querySelector('textarea')));
    }
    const save = capsule('Save lesson','filled', async () => {
      if (editing.saving) return;
      editing.saving = save.disabled = true;
      try {
        const result = await send('lesson-edit',{path,stream:id,expected:editing.expected,words:editing.words});
        if (view.path !== path) return;
        if (view.run.lesson_previews?.[id]) view.run.lesson_previews[id] = result;
        delete edits[id];
        held.justSavedLesson = id;
      } catch (error) { editing.error = error.message; }
      finally { editing.saving = false; if (view.path === path) repaint(); }
    },'lesson-save');
    save.disabled = editing.saving || snapshot?.expected !== editing.expected;
    if (snapshot?.expected !== editing.expected) problem.textContent = 'Checking finished or the lesson changed. Copy your wording into the latest guide.';
    paper.append(problem,add(make('div','bar'),save,capsule('Discard edits','quiet',() => {
      delete edits[id]; repaint();
    },'lesson-discard')));
  } else {
    if (snapshot && deskOurs() && !view.run.problem) tools.append(capsule('Edit lesson','quiet',() => {
      edits[id] = {expected:snapshot.expected,words:{...words}}; repaint(); focusKey('lesson-explanation');
    },'lesson-edit'));
    const render = text => window.StudioMarkdown.render(text);
    const example = add(make('section','course-example'), make('h3','','Worked example'),
      GuideReview.illustrate(render(words.example)));
    const answer = add(make('details','lesson-answer'),make('summary','','Show answer'),render(words.answer));
    answer.dataset.key = 'answer-' + id;
    paper.append(render(words.explanation), example, make('h3','','Try it'),render(words.exercise),answer);
  }
  if (held.justSavedLesson === id) {
    delete held.justSavedLesson;
    requestAnimationFrame(() => {
      if (paper.isConnected) {
        title.tabIndex = -1;
        title.focus({preventScroll:true});
        paper.scrollIntoView({block:'start'});
      }
    });
  }
  paper.append(sources);
  return paper;
}

function lessonChanges(held, run) {
  const saved = Object.entries(run.lesson_edits || {});
  const local = Object.entries(held.courseEdits || {});
  if (!saved.length && !local.length) return null;
  const notes = add(make('details','outline-notes'),make('summary','',local.length
    ? 'Unsaved lesson edits · copy before leaving' : 'Your lesson edits'),
    make('p','quiet','Compare with the guide. Source checks cover original drafts. Changed or excluded passages keep their review decisions.'));
  notes.dataset.key = 'author-edits';
  for (const [items, label] of [[local,'Unsaved'],[saved,'Saved']]) {
    for (const [id,item] of items) {
      const lesson = items === local ? run.lessons?.[id] : Object.values(run.lessons || {}).find(l => l.id === id);
      const text = ['explanation','example','exercise','answer'].map(key => item.words[key]).join('\n\n');
      notes.append(add(make('div','course-tools'), make('strong','',label + ' · ' + (lesson?.title || 'Earlier lesson')),
        copyButton('Copy edits', 'Copied.', text)), make('p','desk-plain',text));
    }
  }
  return notes;
}

function lessonPreview(rows, held) {
  const states = {kept:'Saved', evidence:'Evidence available', working:'Writing', waiting:'Queued',
    failed:'Needs attention', stopped:'Stopped'};
  const available = rows.filter(row => row.preview?.sections?.length);
  const selected = available.find(row => row.id === held.previewID)
    || available.find(row => !row.early) || available[0];
  held.previewID = selected.id;
  const picker = make('select', 'input');
  picker.dataset.key = 'provisional-lesson';
  picker.setAttribute('aria-label', 'Preview lesson');
  rows.forEach((row, index) => {
    const title = row.lesson?.title || row.preview?.sections?.[0]?.title || 'Lesson ' + (index + 1);
    const option = make('option', '', title + ' · ' + (states[row.status] || 'Queued'));
    option.value = row.id;
    option.disabled = !row.preview?.sections?.length;
    picker.append(option);
  });
  picker.value = selected.id;
  picker.addEventListener('change', () => {
    held.previewID = picker.value;
    held.drawn = '';
    paintDesk(false);
    focusKey('provisional-lesson');
  });
  const preview = selected.preview;
  const sources = add(make('details','outline-notes'), make('summary','','Lesson sources'));
  // Citations refer to the investigation's own source IDs, before the final registry is assembled.
  const evidence = selected.evidence;
  const catalog = list(evidence?.sources);
  for (const fact of list(evidence?.facts)) {
    const item = add(make('details','outline-notes'), make('summary','',fact.statement));
    for (const cite of list(fact.citations)) {
      const source = catalog.find(entry => entry.id === cite.source);
      item.append(make('p','quiet',[source?.title || cite.source, cite.locator].filter(Boolean).join(' · ')),
        make('blockquote','desk-plain',cite.quote));
    }
    sources.append(item);
  }
  for (const note of list(evidence?.limitations)) sources.append(make('p','quiet',note));
  for (const source of catalog.length ? catalog : list(preview.sources))
    sources.append(make('p','quiet',[source.title,source.origin,source.permission].filter(Boolean).join(' · ')));
  sources.dataset.key = 'preview-sources-' + selected.id;
  if (evidence?.lesson) return courseReader(rows,selected,picker,sources,held);
  return add(make('section','paper stack'), make('h2','doc-title',selected.early ? 'Lesson evidence' : 'Lesson preview'),
    make('p','quiet',rows.filter(row => row.preview && !row.early).length + ' of ' + rows.length
      + ' lessons drafted. ' + (selected.early ? 'Early findings for your learning goal. ' : '')
      + 'Provisional only. Edit and approve in the finished guide.'),
    picker, ...preview.sections.flatMap((part, index) => [
      make('h3','doc-title', index === 0 && selected.lesson?.title && /^Section section-/.test(part.title)
        ? selected.lesson.title : part.title),
      make('p','desk-plain',part.text)]),
    preview.truncated ? make('p','quiet','Showing an excerpt of the saved lesson.') : null, sources);
}

function paintDesk(fresh, fromPoll = false) {
  const active = document.activeElement;
  const editing = !fresh && active && ['TEXTAREA', 'INPUT'].includes(active.tagName)
    && main().contains(active) ? { key: active.dataset.key, id: active.id, start: active.selectionStart,
      end: active.selectionEnd, direction: active.selectionDirection } : null;
  const run = view.run;
  const held = deskHeld(view.path);
  const found = held.view;
  if (!run || !found) return;
  if (!fresh && active && active.dataset && active.dataset.composing === 'true'
      && main().contains(active)) {
    held.composedLate = true;
    return;
  }
  held.composedLate = false;
  // A timing update does not replace an outline somebody is still typing.
  if (editing && run.training_plan?.expected && held.typingOutlineBasis === run.training_plan.expected) return;
  held.typingOutlineBasis = run.training_plan?.expected;
  const ours = deskOurs();
  const conversation = found.execution === 'conversation';
  // The level is settled first: what leads depends on what of it waits for Mark ready.
  if(!fresh&&held.slideTextBasis===run.outline?.sha256&&run.outline?.content_first&&run.outline.waiting&&document.activeElement?.closest?.('#slide-text-review'))return;
  held.slideTextBasis=run.outline?.sha256;
  const selectedMaterial = selectedDeskCard(found, held);
  ensureDeskMaterial(held, selectedMaterial);
  const lead = deskLead(run, held, ours);
  const lessons = run.guide_first && selectedMaterial?.kind === 'document' && !selectedMaterial.seen
    ? lessonRows(run) : [];
  const preview = lessons.some(row => row.preview?.sections?.length);
  const partialStop = preview && run.problem?.action === 'more-time'
    && !run.problem.creator_review && !run.problem.objections && !run.problem.ways?.length
    && !run.problem.settings && !run.question && !held.unsent && ours
    && lessons.some(row => row.status === 'failed');
  const revisions = preview ? lessons.map(row => [row.id,row.status,row.preview?.digest]) : null;
  const drawn = JSON.stringify([found, deskSettled(run), revisions,
    researching(run), view.issued, view.setup && view.setup.workspace,
    held.level, held.sources, held.material, held.said, held.mapStage, Boolean(view.sheet),
    held.unsent && list(held.unsent.files).map((file) => file.name), held.unsent
      && held.unsent.why, lead, narrow()]);
  const ticking = deskTicking(run);
  if (!fresh && drawn === held.drawn && ticking === held.ticking) return;
  // Everything else on the desk is built again only when what it is drawn from has changed
  // (`round`); a change to the progress alone draws only its card again.
  if (fresh || drawn !== held.drawn) held.round = (held.round || 0) + 1;
  held.drawn = drawn;
  held.ticking = ticking;
  const round = held.round;
  const named = list(found.levels).filter(Boolean);
  const level = held.level;
  const shown = list(found.cards).filter((one) => (one.level || '') === level);
  const waitingPlan = ours && run.training_plan && run.state === 'waiting';
  const preparingPlan = ours && run.training_plan_pending && !list(found.cards).some(one => one.kind !== 'blueprint' && one.seen);
  const actions = [];
  // Offered only while something of the level waits for it, and confirmed in a sheet that
  // names each material, whether it was opened, and what the Document Library keeps.
  // It marks only what was opened in its current version; the sheet says what it leaves.
  // Offered once the level's materials are all written, or while two or more drafts wait.
  const waiting = levelWaiting(shown);
  const otherWaiting = waiting.length === 0 && named.length > 1 ? levelWaiting(list(found.cards)) : [];
  if (ours && !conversation && lead !== 'slide-text' && !preparingPlan && !waitingPlan
      && (levelCanBeReviewed(shown) || waiting.length > 1) && waiting.length) {
    const mark = capsule(named.length ? 'Mark this level ready' : 'Mark every material ready',
      '', () => confirmLevel(level), 'desk-level-ready');
    // A phone's toolbar has one row: shorter words that still say the whole level is marked,
    // apart from a card's own Mark ready, with the level in its name.
    if (narrow()) {
      mark.textContent = named.length ? 'Mark level ready' : 'Mark all ready';
      if (named.length) mark.setAttribute('aria-label', 'Mark level ready: ' + level);
    }
    actions.push(mark);
  } else if (ours && !conversation && lead !== 'slide-text' && !preparingPlan && !waitingPlan
      && otherWaiting.length > 0) {
    const markOthers = capsule(narrow() ? 'Other levels ready' : 'Mark other levels ready',
      '', () => confirmLevel(level, undefined, true), 'desk-level-ready');
    actions.push(markOthers);
  }
  // The toolbar's Download is the whole level's; each material's own is on its card.
  if (!preparingPlan && !waitingPlan) actions.push(capsule('Export & share', '',
    openSheet('desk-delivery', narrow() ? 'more' : 'desk-delivery'), 'desk-delivery'));
  if (ours && !conversation && !preparingPlan && !waitingPlan) {
    actions.push(capsule('Finishing', '', () => openFinishing(), 'desk-finishing'));
  }
  // Change settings, while the run is not working (#296).
  if (ours && !conversation) {
    if(!run.outline_first && (run.state === 'stopped' || run.state === 'paused' || run.problem))actions.push(capsule('Plan before research','',openOutlineFlow,'outline-flow'));
    const change = !partialStop && settingsButton(run, 'desk-settings');
    if (change) actions.push(change);
    const models = !partialStop && modelsButton(run, 'desk-models', '');
    if (models) actions.push(models);
  }
  // A finished training: its index to read, and Publish, as the Published screen says.
  const finished = ours && !conversation && run.finished && found.index_written
    ? run.finished : null;
  if (finished) {
    actions.push(capsule('Open the index', lead === '' && !view.sheet && !actions.some((node) =>
      node.classList.contains('button-filled')) ? 'filled' : '',
    () => show('index', { path: view.path, artifact: finished.index || 'README.md' }),
    'index'));
  }
  const published = view.issued && view.issued.path === view.path ? view.issued : null;
  const notice = held.said ? make('p', 'notice', held.said) : null;
  if (notice) notice.setAttribute('role', 'alert');
  const available = shown.filter(one => one.state !== 'left-out');
  const selected = held.sources ? 'sources' : held.material[level];
  // The version of each material shown here, for the Mark this level ready sheet.
  const opened = !held.sources && !preparingPlan && !waitingPlan
    && available.find((one) => one.name === selected);
  if (opened?.seen && (opened.kind === 'deck' || held.materials[opened.name]?.loadedSeen === opened.seen)) {
    if ((held.opened ||= {})[opened.name] !== opened.seen) {
      held.opened[opened.name] = opened.seen;
      keepOpened(view.path, held.opened);
    }
  }
  // The level's parts, as the list down the left names them (deskParts).
  const { groups, groupId, options } = levelParts(found, level);
  const selectedCard = available.find(one => one.name === selected);
  const selectedTab = selectedCard ? groupId(selectedCard) : selected;
  // The part shown is the one the address keeps (deskAddress).
  deskAddress(held, false);
  const partsList = () => {
    if (preparingPlan || waitingPlan) return null;
    const parts = deskParts(found, held, selectedTab);
    if (parts && preview && lessons.some(row => row.evidence?.lesson)) {
      const nav = add(make('nav','guide-map course-map'),make('h2','guide-map-title','Lesson map'));
      const readable = lessons.filter(row => row.preview);
      const current = readable.find(row => row.id === held.previewID) || readable[0];
      lessons.forEach((row,index) => {
        const key = 'course-jump-' + row.id;
        const jump = button('', 'guide-jump', () => {
          held.previewID = row.id; held.drawn = ''; paintDesk(false); focusKey(key);
        },key);
        jump.disabled = !row.preview;
        jump.setAttribute('aria-current',String(current === row));
        const stage = row.evidence?.lesson ? 'Draft' : row.preview ? 'Evidence' :
          ({working:'Writing',waiting:'Queued',failed:'Needs attention'}[row.status] || 'Pending');
        add(jump,make('span','guide-number',String(index + 1)),
          add(make('span',''),make('span','',row.lesson?.title),make('small','',stage)));
        nav.append(jump);
      });
      parts.prepend(nav);
    }
    if (parts && guideReader && !editable) {
      const map = GuideReview.map(materialHeld, selectedCard.name);
      if (map) parts.prepend(map);
    }
    return parts;
  };
  // Runtime timing and sibling jobs must not tear down an unchanged reading surface.
  // Explicit navigation/editing always draws; a changed document or permissions does too.
  const materialView = held.materials[selectedCard?.name]?.view;
  const {desk: ignoredDesk, start: ignoredProgress, ...readerView} = materialView || {};
  const readerStamp = JSON.stringify([selectedTab, options.map(one => one.id), selectedCard, readerView,
    groups[selectedCard?.kind], ours, found.execution, revisions, Boolean(view.sheet), run.outline?.waiting, run.outline?.sha256,
    found.library?.[selectedCard?.name], narrow()]);
  // A material being edited, with the focus in it or typing not saved yet, is kept through
  // every redraw the person did not cause, with what is typed in it and its Undo, whatever
  // else the training moved meanwhile. Only a change to the material itself, made elsewhere
  // once all that was typed is saved, is drawn in it.
  const materialHeld = held.materials[selectedCard?.name];
  const unsaved = Boolean(materialHeld && Object.keys(materialHeld.pending || {}).length);
  const materialStamp = JSON.stringify(readerView);
  const editable = Boolean(materialView && deskEditing(materialHeld, selectedCard));
  const guideReader = run.guide_first && selectedCard?.kind === 'document' && materialView && !held.sources
    && materialHeld.loadedSeen === selectedCard.seen && !finishingMaterial();
  if (guideReader && held.previewID && run.course?.depth && !editable) {
    const title = run.lessons?.[held.previewID]?.title;
    const section = list(materialView.sections).find(item => item.heading === title);
    if (section) {
      materialHeld.section = section.id;
      readingPosition(selectedCard.name, section.id);
    }
    held.previewID = null;
  }
  const editingReader = editable && Boolean(unsaved
    || (held.reader?.node && active && held.reader.node.contains(active)));
  const keepReader = fromPoll && !fresh && !held.sources
    && !finishingMaterial() && !preparingPlan && !waitingPlan && (preview || materialView || selectedCard?.kind === 'deck')
    && held.reader?.node.parentNode === main()
    && (editingReader ? held.reader.material === selectedCard.name && held.reader.editing
      && (unsaved || held.reader.materialStamp === materialStamp)
      : held.reader?.stamp === readerStamp);
  // The material in the middle: the one already on the screen where nothing it is drawn from
  // has changed, else built afresh.
  const reader = () => {
    let layout;
    if (keepReader) layout = held.reader.node;
    else {
      const column = add(make('div', 'desk-column'), ...(preview ? [lessonPreview(lessons, held)] : shown.filter(one => one.name === selected).map(deskCard)));
      if (guideReader) {
        const changes = lessonChanges(held, run);
        if (changes) column.prepend(changes);
      }
      if (selectedCard && groups[selectedCard.kind]) {
        const items = groups[selectedCard.kind], select = make('select', 'input');
        const label = DESK_WORDS.kinds[selectedCard.kind] + ' to review';
        select.setAttribute('aria-label', label); select.dataset.key = 'desk-material-item';
        for (const one of items) {
          const option = make('option', '', cardTitle(one) + ' · ' + (DESK_WORDS.tabs[one.state] || 'Draft'));
          option.value = one.name; select.append(option);
        }
        select.value = selected;
        select.addEventListener('change', () => { held.material[level] = select.value; paintDesk(false); });
        const picker = add(make('label', 'field'), make('span', 'field-label', label), select);
        // Every scenario or Yoodli layout that waits, marked together after one confirmation.
        const together = levelWaiting(items);
        if (ours && !conversation && together.length > 1) {
          const all = capsule('Mark all ' + together.length + ' ready', '',
            () => confirmLevel(level, selectedCard.kind), 'desk-group-ready');
          all.setAttribute('aria-label', 'Mark all ' + together.length + ' '
            + DESK_WORDS.kinds[selectedCard.kind] + ' drafts ready');
          column.prepend(add(make('div', 'desk-reading-tools'), picker,
            add(make('div', 'bar desk-section-navigation'), all)));
        } else column.prepend(picker);
      }
      if(ours&&run.outline?.content_first&&run.outline.waiting&&shown.some(one=>one.name===selected&&one.kind==='deck'))column.prepend(slideTextReview(run.outline,held));
      if (!shown.length) column.append(make('p', 'quiet', 'Nothing is made at this level.'));
      const finishing = finishingMaterial();
      if (finishing) {
        finishing.panel = deskKit.panel(finishing); finishing.panelKey = deskKit.panelKey(finishing);
        // Finishing is scoped to this material; All materials is the way to check another.
        const others = capsule('All materials', 'quiet', () => openFinishing(true), 'desk-finishing-all');
        others.setAttribute('aria-label', 'Finishing: choose another material of this level');
        finishing.scope = add(make('p', 'quiet desk-finishing-scope'),
          'Checking ' + cardTitle(finishing.view) + ' only. ', others);
      }
      // Finishing sits beside the material on a wide screen, and above it on a phone, so it
      // opens where the person is looking.
      const reading = !finishing ? add(make('div', 'stack'), column)
        : narrow() ? add(make('div', 'stack'), finishing.scope, finishing.panel, column)
          : add(make('div', 'stack'), finishing.scope, add(make('div', 'desk-layout desk-finishing'),
            column, finishing.panel));
      // The part shown, in the middle, named as the list down the left names it.
      layout = add(make('section', 'stack'), held.sources ? sourcesPart(found) : reading);
      layout.id = 'desk-material-panel';
      if (guideReader) layout.classList.add('guide-work');
      if (preview) layout.classList.add('guide-early');
      layout.setAttribute('aria-label', held.sources ? 'Research & sources'
        : options.find(one => one.id === selectedTab)?.name || 'The material');
    }
    held.reader = keepReader && editingReader ? held.reader
      : { stamp: readerStamp, node: layout, material: selectedCard?.name, editing: editable,
        materialStamp };
    return layout;
  };
  const planReview = () => {
    const node = waitingPlan ? trainingPlanReview(run.training_plan, held) : null;
    if (node) {
      node.id = 'desk-plan-review'; node.tabIndex = -1;
      node.dataset.key = 'desk-plan-review';
    }
    return node;
  };
  // Everything about whose turn it is, in one rail beside the work. Its progress card is
  // drawn again by itself as the run moves (deskProgress).
  const progress = () => (conversation || waitingPlan || partialStop ? null : progressPart(found, held, lead));
  const railPart = () => {
    const progressNode = progress();
    const recovery = Boolean(list(run.problem?.ways).length);
    const box = gathered('rail', [
      waitingPlan || recovery || preview || run.production || run.outline?.waiting ? null : workbenchArc(found, run, { preparingPlan, waitingPlan }),
      ours && !run.problem && !preview && !waitingPlan && !run.outline?.waiting
        ? productionChoice(run) || workbenchMove(found, held, run) : null,
      waitingPlan || found.progress?.map ? null : pageHead(preparingPlan ? (run.outline_first ? 'One Quick scan prepares an editable outline. Detailed research waits for your approval.' : 'I’ll prepare the topics and teaching plan for you to check, then build the training.') : conversation ? 'Read the retained materials. Make checked edits in conversation; only you mark a material ready.' : DESK_WORDS.lede),
      notice,
      conversation ? add(card('Editing in conversation'), make('p', '', 'No work is scheduled. Checked edits to the listed existing material parts and explicit broader scope changes happen in conversation; Mark ready is your decision.')) : null,
      found.saved_status ? savedHistory(found.saved_status) : null,
      !ours && run.mine === false ? theirsPart(run, !view.sheet && !run.driver) : null,
      ours && run.notice ? noticePart(run) : null,
      recovery ? problemPart(run, lead === 'problem') : null,
      ours ? needsPart(found, held, run) : null,
      progressNode,
      ours && run.outline?.content_first && run.outline.waiting && selectedCard?.kind !== 'deck' ? slideTextNotice(run.outline, held, shown) : null,
      run.question && ours ? questionPart(run, found.title) : null,
      run.problem && !recovery ? problemPart(run, lead === 'problem', partialStop ? lessons : null) : null,
      ours && run.deck_aside ? deckAsidePart() : null,
      adding(run) && ours && !held.unsent ? documentsCard(run, lead === 'documents') : null,
      preparingPlan || waitingPlan || preview || (guideReader && available.length === 1)
        ? null : levelStanding(found, level),
      finished ? publishCard(run, published) : null,
    ]);
    if (box && partialStop) box.classList.add('guide-interrupted');
    if (box) DESK_PROGRESS.set(box, { node: progressNode, ticking });
    return box;
  };
  // What is built afresh is built in the order the desk was always built in: what one part
  // sets as it is built, another may read.
  const builders = [['desk-parts', partsList],
    ['desk-work', () => zoned('work', preparingPlan || waitingPlan ? null : reader())],
    ['desk-plan', () => zoned('work', planReview())],
    ['desk-top', () => zoned('top', workbenchPulse(found, run))], ['desk-rail', railPart],
    // Under the work: the steps behind the four phases, what Ready means, and what the
    // assistant did in each job. None of it is about whose turn it is.
    ['desk-map', () => zoned('foot', progressMap(found, held, !preparingPlan && !waitingPlan,
      waitingPlan, Boolean(guideReader || preview || (waitingPlan && run.guide_first))))],
    ['desk-ready', () => zoned('foot', preparingPlan || waitingPlan ? null : readyExplanation())],
    ['desk-log', () => zoned('foot', conversation ? null : activityLogCard(view.path))]];
  const built = new Map(held.drawnRound === round ? []
    : builders.map(([name, build]) => [name, build()]));
  held.drawnRound = round;
  const part = (name, fill) => [name, round, () => (built.has(name) ? built.get(name)
    : builders.find(([one]) => one === name)[1]()), fill];
  // A direct question, decision or failure still precedes the work. Routine status follows
  // the selected draft in DOM order and sits beside it when the work area is wide enough.
  const workFirst = !(preview && run.course?.depth) && !run.production?.expected && (selectedCard?.seen || preview) && !preparingPlan && !waitingPlan && !run.question
    && !run.problem && !held.unsent && !run.notice && !adding(run) && !run.outline?.waiting;
  const rail = part('desk-rail', (box) => deskProgress(box, progress, ticking));
  placeParts({ title: found.title || 'Untitled', back: true, compact: narrow(),
    above: named.length ? [make('span', '', levelsText(named))] : [],
    actions: folded(actions, true), mark: ['desk', view.path, round] }, [
    part('desk-top'),
    workFirst ? null : rail,
    part('desk-parts'),
    part('desk-plan'),
    part('desk-work'),
    workFirst ? rail : null,
    part('desk-map'),
    part('desk-ready'),
    part('desk-log'),
  ], fresh);
  tidyPictures();
  if (editing) {
    const restored = editing.key && focusKey(editing.key);
    const node = restored ? document.activeElement : editing.id && byId(editing.id);
    if (node && main().contains(node)) {
      node.focus({preventScroll:true});
      if (typeof editing.start === 'number') node.setSelectionRange(editing.start,editing.end,editing.direction || 'none');
    }
  }
}

// One of the person's decisions on the desk, answered with the desk again. What it was
// refused for, or where Mark this level ready stopped, is said on the desk.
async function deskDecide(route, sent, pressed, { flush = true, path: at = null } = {}) {
  if (view.busy) return null;
  const turn = view.turn;
  // A decision offered on one training's desk (Undo) is sent for that training, wherever
  // the person is when they press it.
  const path = at || view.path;
  const held = deskHeld(path);
  held.request = (held.request || 0) + 1;
  view.runRead = (view.runRead || 0) + 1;
  view.busy = true;
  held.said = '';
  if (pressed) pressed.disabled = true;
  let answer = null;
  // What was Ready before, so a change that makes one a draft again says so.
  const wasReady = new Set(list(held.view?.cards).filter((one) => one.state === 'ready')
    .map((one) => one.name));
  try {
    if (flush) await flushDesk(held);
    if (sent.seen && typeof sent.seen === 'string' && held.materials[sent.name]) {
      sent = { ...sent, seen: held.materials[sent.name].view.seen };
    }
    if (route === 'reviewed-ready' || (route === 'draft' && !sent.undo)) {
      sent = { ...sent, seen: { ...sent.seen } };
      // A draft the person chose to mark without opening it is marked as it is now: the
      // version shown on its card, never an older one opened before it changed.
      const unread = new Set(list(sent.unopened));
      for (const name of Object.keys(sent.seen)) {
        if (held.materials[name] && !unread.has(name)) sent.seen[name] = held.materials[name].view.seen;
      }
    }
    const { undo, ...body } = sent;
    answer = await send('drafts/' + route, { path, ...body });
    if (turn === view.turn) held.view = answer;
    if (turn === view.turn && view.run?.guide_first && ['ready','reviewed-ready','draft'].includes(route)) {
      const updated = await ask('run', {path});
      if (turn === view.turn && view.path === path) view.run = updated;
    }
  } catch (failure) {
    if (turn === view.turn) held.said = failure.message;
  }
  view.busy = false;
  if (turn !== view.turn) return null;
  const here = view.screen === 'run' && view.path === path;
  if (answer && route === 'reviewed-ready') {
    // What the runner refused of what was sent (a version changed since): said on the desk.
    const refused = list(answer.left).filter((one) => one.why === 'refused');
    if (refused.length) held.said = refused.map((one) => one.said).join(' ');
    if (list(answer.marked).length) readyToast(answer, answer.marked);
    else if (!refused.length) toast('Nothing you opened was waiting to be marked ready.');
  } else if (answer && route === 'ready') {
    readyToast(answer, [sent.name]);
  } else if (answer && route === 'draft') {
    draftToast(answer, list(answer.returned), sent.undo);
    // The person's own decision: the list's next look does not tell them it needs them.
    (view.ownDecision ||= new Set()).add(path);
  } else if (answer && route === 'keep') {
    toast('Kept as it is.');
  } else if (answer && route === 'library-keep') {
    toast('Kept in the Document Library.');
  } else if (answer && route === 'update') {
    toast('It is being made again from what it is built from now.');
  } else if (answer && route === 'send') {
    // What Google refused is said by material: {name: sentence}.
    const problems = answer.problems && typeof answer.problems === 'object'
      ? Object.values(answer.problems).filter(Boolean).map(String) : [];
    toast(problems.length ? problems.join(' ') : 'Sent to its copies.');
  }
  // Any other change that made a Ready material a draft again, slide words among them.
  if (answer && route !== 'draft') {
    for (const one of list(answer.cards)) {
      if (wasReady.has(one.name) && one.state !== 'ready') toast(backToDraftWords(one, answer));
    }
  }
  if (pressed) pressed.disabled = false;
  if (!here) {
    if (!answer && held.said) toast(held.said);   // its desk is not shown to say it
    return answer;
  }
  if (view.sheet && DESK_SHEETS.includes(view.sheet)) drawSheet();
  paintDesk(false);
  // A card's Mark ready or Return to draft is gone once pressed: the toast's Undo, or the
  // card's Mark ready again, or its heading, takes the focus.
  if (answer && route === 'ready' && !(view.run.production?.expected && focusKey('production-start'))
      && !focusKey('desk-ready ' + sent.name)) focusKey('desk-undo');
  if (answer && route === 'draft' && !sent.undo) {
    const name = Object.keys(sent.seen || {})[0];
    if (name && !focusKey('desk-ready ' + name)) byId(headingId(name))?.focus();
  }
  return answer;
}

// Mark reviewed materials ready: what the sheet would mark and what it leaves, and why. A
// material is marked only when it is a draft the person opened in the version it is now.
// `every` takes the whole training's levels; `kind` only its scenarios or Yoodli layouts.
const LEFT_WORDS = {
  unopened: 'Not opened yet', changed: 'Changed since you opened it',
  held: 'Held: update it or keep it as it is first', needs: 'Needs your decision first',
  writing: 'Still being written',
};
function reviewedBatch(found, opened, level, kind, every) {
  const mark = [], left = [];
  for (const one of list(found && found.cards)) {
    if (!every && (one.level || '') !== (level || '')) continue;
    if (kind && one.kind !== kind) continue;
    if (['ready', 'left-out'].includes(one.state)) continue;
    let why = null;
    if (one.state === 'held') why = 'held';
    else if (['needs', 'decide'].includes(one.state)) why = 'needs';
    else if (one.state !== 'draft' || !one.seen) why = 'writing';
    else if (opened[one.name] !== one.seen) why = opened[one.name] ? 'changed' : 'unopened';
    if (why) left.push({ one, why }); else mark.push(one);
  }
  return { mark, left };
}

// `unread` are the drafts the person chose to mark without opening them as they are now:
// sent as `unopened`, so they are marked in the version on their card and the approval record
// says how many were not opened.
function markReviewed(level, mark, pressed, kind, every, unread = []) {
  const seen = {};
  for (const one of mark) seen[one.name] = one.seen;
  const unopened = unread.map((one) => one.name);
  return deskDecide('reviewed-ready', { level, scope: every ? 'training' : 'level', seen,
    ...(kind ? { kind } : {}), ...(unopened.length ? { unopened } : {}) }, pressed);
}

// The confirmation before Mark this level ready (or every level, or every scenario): what it
// marks, and what it leaves with why, with a way to open what was not read. By default only
// what was opened as it is now is marked; one unticked choice, `also`, marks the drafts not
// opened too, as Mark this level ready always did. Held materials and ones still being written
// are left whatever is ticked. Nothing is sent until the person confirms; Cancel changes
// nothing and returns to the button.
function confirmLevel(level, kind, every = false, also = false) {
  const held = deskHeld(view.path);
  const found = held.view;
  const opened = held.opened || {};
  const named = list(found && found.levels).filter(Boolean);
  const batch = reviewedBatch(found, opened, level, kind, every);
  const unread = batch.left.filter(({ why }) => ['unopened', 'changed'].includes(why))
    .map(({ one }) => one);
  const mark = also ? [...batch.mark, ...unread] : batch.mark;
  const left = also ? batch.left.filter(({ one }) => !unread.includes(one)) : batch.left;
  const where = (one) => every && one.level ? ' · Level ' + one.level : '';
  const open = (one) => {
    const control = capsule('Open ' + cardTitle(one), 'quiet', () => {
      closeSheet();
      deskChoosePart(deskHeld(view.path), { level: one.level || '', material: one.name });
      const heading = byId(headingId(one.name));
      if (heading) heading.focus();
    }, 'desk-level-open ' + one.name);
    // Every level lists each kind once a level: its name says which.
    if (where(one)) control.setAttribute('aria-label', 'Open ' + cardTitle(one) + where(one));
    return control;
  };
  const marked = make('ul', 'rows');
  for (const one of mark) {
    const read = batch.mark.includes(one);
    marked.append(add(make('li', 'row step'), add(make('div', 'row-text'),
      make('p', 'step-name', cardTitle(one) + where(one)), make('p', 'quiet', read ? 'Opened'
        : opened[one.name] ? 'Changed since you opened it: marked as it is now, as you chose'
          : 'Not opened: marked as you chose')), read ? null : open(one)));
  }
  const leftRows = make('ul', 'rows');
  for (const { one, why } of left) {
    leftRows.append(add(make('li', 'row step'), add(make('div', 'row-text'),
      make('p', 'step-name', cardTitle(one) + where(one)), make('p', 'quiet', LEFT_WORDS[why])),
      ['unopened', 'changed', 'held', 'needs'].includes(why) ? open(one) : null));
  }
  // The choice to mark what was not opened as well: unticked whenever the sheet opens.
  const names = unread.map((one) => cardTitle(one) + where(one));
  const choice = unread.length ? add(make('div', 'field'),
    trainingTick(unread.length === 1 ? 'Also mark the one I have not opened'
      : 'Also mark the ' + unread.length + ' I have not opened', also, (on) => {
      confirmLevel(level, kind, every, on);
      focusKey('desk-level-also');
    }, 'desk-level-also'),
    make('p', 'quiet field-hint', 'Not opened as they are now: ' + series(names) + '. Ticked, '
      + (unread.length === 1 ? 'it is' : 'they are') + ' marked ready unread.')) : null;
  const kept = mark.filter((one) => ['document', 'brief'].includes(one.kind)).map(cardTitle);
  const go = mark.length ? capsule('Mark ' + count(mark.length, 'material', 'materials') + ' ready',
    'filled', async () => {
      const answer = await markReviewed(level, mark, go, kind, every, also ? unread : []);
      if (view.sheet === 'desk-kit') closeSheet();
      // The button is gone once nothing waits: the toast's Undo is the way back.
      if (answer && !(kind && focusKey('desk-group-ready'))) focusKey('desk-undo');
    }, 'desk-level-ready-confirm') : null;
  // A training with levels can be marked level by level or all at once.
  const scope = !kind && named.length > 1 ? segmented('Mark',
    ['Level ' + level, 'Every level'], every ? 1 : 0, (index) => {
      confirmLevel(level, kind, index === 1, also);
      focusKey('desk-level-scope ' + index);
    }, 'desk-level-scope') : null;
  const lede = 'Ready is your approval of the version you read. '
    + (also ? 'You chose to mark what you have not opened too.'
      : 'Only what you opened as it is now is marked.')
    + (unread.length && !also ? ' Not opened yet: ' + series(names) + '.'
      : mark.length && !left.length && !also ? ' You opened each of them.' : '');
  const every_ = kind === 'yoodli' ? 'every Yoodli layout' : 'every practice scenario';
  DESK.kitSheet = [sheetTitle(kind ? 'Mark ' + every_ + (level ? ' of level ' + level : '') + ' ready?'
    : every ? 'Mark every level ready?' : level ? 'Mark level ' + level + ' ready?' : 'Mark every material ready?'),
    scope,
    make('p', '', lede),
    make('h3', 'sheet-part', '1. Materials to mark ready'),
    mark.length ? marked : make('p', 'quiet', 'Nothing yet: open a material to read it, then mark it ready here or on its card.'),
    choice,
    left.length ? make('h3', 'sheet-part', '2. Left as they are') : null,
    left.length ? leftRows : null,
    make('h3', 'sheet-part', (left.length ? '3' : '2') + '. The Document Library'),
    make('p', '', kept.length ? series(kept) + (kept.length === 1 ? ' is' : ' are')
      + ' kept in the Document Library as Markdown, as learners read '
      + (kept.length === 1 ? 'it.' : 'them.')
      : 'Nothing here goes to the Document Library: only a guide or a brief does.'),
    add(make('div', 'bar'), go, capsule(go ? 'Cancel' : 'Close', 'quiet', () => closeSheet(), 'cancel'))]
    .filter(Boolean);
  if (view.sheet === 'desk-kit') drawSheet();
  else openSheet('desk-kit', kind ? 'desk-group-ready' : 'desk-level-ready')();
}

// What Mark ready did, said with Undo while each version is the one marked: Undo returns
// them to exactly what they were, and says what the Document Library keeps.
function readyToast(answer, names) {
  const cards = list(answer.cards).filter((one) => list(names).includes(one.name)
    && one.state === 'ready');
  if (!cards.length) {
    toast('Marked ready.');
    return;
  }
  const library = answer.library || {};
  const kept = cards.filter((one) => (library[one.name] || {}).state === 'kept').map(cardTitle);
  const text = (cards.length === 1 ? cardTitle(cards[0]) + ' is marked ready.'
    : count(cards.length, 'material is', 'materials are') + ' marked ready.')
    + (kept.length ? ' ' + series(kept) + (kept.length === 1 ? ' is' : ' are')
      + ' kept in the Document Library.' : '');
  const undoable = cards.filter((one) => list(one.actions).includes('draft'));
  if (!undoable.length) {
    toast(text);
    return;
  }
  const seen = Object.fromEntries(undoable.map((one) => [one.name, one.seen]));
  const path = view.path;   // the training these were marked on, whatever is shown later
  toast(text, { label: 'Undo', key: 'desk-undo', run: async (control) => {
    const undone = await deskDecide('draft', { seen, undo: true }, control, { path });
    if (undone && view.screen === 'run' && view.path === path
        && !focusKey('more')) {
      if (!focusKey('desk-ready ' + undoable[0].name)) byId('title').focus({ preventScroll: true });
    }
  } });
}

// What Return to draft or Undo did, with what the Document Library still keeps.
function draftToast(answer, names, undo) {
  const cards = list(answer.cards).filter((one) => names.includes(one.name));
  const library = answer.library || {};
  const text = (undo ? 'Undone. ' : '') + (cards.length === 1
    ? cardTitle(cards[0]) + ' is a draft again.'
    : count(cards.length, 'material is a draft', 'materials are drafts') + ' again.')
    + cards.filter((one) => (library[one.name] || {}).state === 'earlier')
      .map((one) => ' ' + (cards.length === 1 ? libraryEarlier(one, library[one.name])
        : 'The Document Library keeps revision ' + library[one.name].revision + ' of '
          + cardTitle(one) + ' until you mark it ready again.')).join('');
  toast(text);
}

// --- the desk's sheets --------------------------------------------------------------------

function deskSheet(kind) {
  if (kind === 'desk-kit') return DESK.kitSheet;
  const held = deskHeld(view.path);
  const found = held.view || { cards: [] };
  const level = held.level || '';
  const shown = list(found.cards).filter((one) => (one.level || '') === level);
  const where = level ? 'level ' + level : 'this training';
  const close = capsule('Close', 'quiet', closeSheet, 'cancel');
  if (kind === 'desk-delivery') {
    const download = add(make('div','delivery-option'),
      capsule(level ? 'Download level ' + level : 'Download all', 'quiet',
        openSheet('desk-download',narrow() ? 'more' : 'desk-delivery'), 'desk-download-all'),
      make('p','quiet','Get saved drafts or ready materials as files.'));
    const docs = deskOurs() && found.execution !== 'conversation' ? add(make('div','delivery-option'),
      capsule('Google Doc','quiet',openSheet('desk-copies',narrow() ? 'more' : 'desk-delivery'),'desk-copies'),
      make('p','quiet','Create or update a Google Doc after reviewing the changes.')) : null;
    return [sheetTitle('Export & share'), make('p','quiet','For ' + where + '.'),
      add(make('div','delivery-options'), download, docs), add(make('div','bar'),close)];
  }
  if (kind === 'desk-download') {
    const ready = shown.filter((one) => list(one.actions).includes('download'));
    const items = make('ul', 'rows');
    for (const one of ready) {
      items.append(add(make('li', 'row step'), add(make('div', 'row-text'),
        make('p', 'step-name', cardTitle(one)), make('p', 'quiet', one.says)),
      downloadButton(one)));
    }
    // One ZIP of them all, with the index once it is written; each one alone below it.
    const named = list(found.levels).filter(Boolean);
    const anyDownload = list(found.cards).some((one) => list(one.actions).includes('download'));
    const zip = level ? 'Download level ' + level + ' (.zip)' : 'Download all (.zip)';
    const bundle = capsule(zip, 'filled', (event) => downloadFile(view.path,
      { bundle: 'level', level }, (level ? 'level-' + level + '-' : '') + 'materials.zip',
      event.currentTarget), 'desk-download-zip');
    const allLevels = named.length > 1 && anyDownload ? capsule('Download all levels (.zip)',
      ready.length ? 'quiet' : 'filled', (event) => downloadFile(view.path,
        { bundle: 'training' }, 'all-levels-materials.zip', event.currentTarget), 'desk-download-all-zip') : null;
    return [sheetTitle(level ? 'Download level ' + level : 'Download all'),
      make('p', '', 'Every written material of ' + where + ', exactly as it is saved now, Ready '
      + 'or a draft, in one ZIP' + (found.index_written ? ' with the index' : '') + '. Each '
      + 'file is named by ' + (level ? 'its level and ' : '') + 'what it is. Downloading marks '
      + 'nothing ready and sends nothing.'),
      found.index_written ? null : make('p', 'quiet', 'The index is not written yet, so it '
        + 'is not in the ZIP.'),
      ready.length || allLevels ? add(make('div', 'bar'), ready.length ? bundle : null, allLevels) : null,
      ready.length ? make('h3', 'sheet-part', 'One at a time') : null,
      ready.length ? items : make('p', 'quiet', 'Nothing of ' + where + ' is written yet.'),
    add(make('div', 'bar'), close)].filter(Boolean);
  }
  const docs = found.docs || {};
  const automatic = Object.values(docs).some((doc) => doc.automatic);
  if (automatic) {
    // A training started with Google Docs keeps them as it always did.
    const copied = shown.filter((one) => list(one.actions).includes('send'));
    const items = make('ul', 'rows');
    for (const one of copied) {
      const go = capsule('Send', '', () => deskDecide('send', { name: one.name }, go),
        'desk-send ' + one.name);
      go.setAttribute('aria-label', 'Send ' + one.label + ' to its Google Doc');
      items.append(add(make('li', 'row step'), add(make('div', 'row-text'),
        make('p', 'step-name', cardTitle(one)), make('p', 'quiet', one.says)), go));
    }
    return [sheetTitle('Google Doc'), make('p', '', 'This training keeps its Google Docs up '
      + 'to date by itself: marking a guide or brief Ready updates its Doc. Send updates it '
      + 'now, as it stands, before it is Ready.'),
    copied.length ? items : make('p', 'quiet', 'Every Google Doc of ' + where + ' is up to '
      + 'date, or waits for its material to be written.'),
    add(make('div', 'bar'), close)];
  }
  // Made with local copies: Ready is the person's approval here and sends nothing. A Doc of
  // one guide or brief is made, or updated, only when they ask, one version at a time.
  const items = make('ul', 'rows');
  const offered = shown.filter((one) => docs[one.name]);
  for (const one of offered) {
    const doc = docs[one.name];
    const text = add(make('div', 'row-text'), make('p', 'step-name', cardTitle(one)),
      make('p', 'quiet', doc.problem || docWords(doc)), copyLink({ link: doc.url }, 'Google Doc',
        'Google Doc of ' + one.label));
    const bar = make('div', 'bar');
    const offer = (label, act, key) => {
      const go = capsule(label, 'quiet', act, key + ' ' + one.name);
      go.setAttribute('aria-label', label + ' of ' + one.label);
      bar.append(go);
      return go;
    };
    if (!doc.problem && deskOurs()) {
      if (doc.changed) {
        // Changed in Google: bring its changes in, or leave it and make a new Doc.
        const pull = offer('Bring the Doc’s changes in', () => pullDoc(one.name, pull), 'desk-doc-pull');
        offer('Make a new Google Doc', () => docSheet(one.name, { fresh: true }), 'desk-doc-new');
      } else {
        offer(doc.action === 'update' ? 'Update the Google Doc' : 'Make a Google Doc',
          () => docSheet(one.name), 'desk-doc');
      }
    }
    items.append(add(make('li', 'row step'), text, bar.childNodes.length ? bar : null));
  }
  return [sheetTitle('Google Doc'), make('p', '', 'This training keeps its materials on this '
    + 'computer. Ready is your approval here and sends nothing. Make a Google Doc of a guide '
    + 'or brief when you want one; it is updated only when you ask.'),
  offered.length ? items : make('p', 'quiet', 'Nothing of ' + where + ' goes to a Google Doc: '
    + 'only a learner guide or a brief does.'),
  add(make('div', 'bar'), close)];
}

// Where one guide or brief stands in Google Docs, in a sentence.
function docWords(doc) {
  if (doc.uncertain) return 'The last try may have made a Doc: Google did not say.';
  if (!doc.url) return 'No Google Doc yet. Your download stays as it is.';
  if (doc.changed || doc.conflict) return 'Someone changed the Google Doc since it was last '
    + 'sent, so it is left as it is. Bring its changes in here, or make a new Google Doc; '
    + 'the edited Doc is kept either way.';
  return doc.current ? 'Its Google Doc has this version.'
    : 'Its Google Doc has an earlier version.';
}

// Bring a Doc's changes in from Google, as the person asks on the Google Doc sheet. Where
// both sides changed, the Doc's version is chosen only on a second, explicit press; this
// version stays in History.
async function pullDoc(name, control, choose) {
  const path = view.path, turn = view.turn;
  if (view.busy) return;
  view.busy = true; control.disabled = true;
  let answer = null, said = '';
  try {
    await flushDesk(deskHeld(path));
    answer = await send('copies', { path, pull: name, ...(choose ? { choose } : {}) });
    said = answer.said || '';
    deskHeld(path).view = await ask('drafts', { path });
  } catch (failure) {
    said = failure.message;
  } finally {
    view.busy = false; control.disabled = false;
  }
  if (view.turn !== turn) return;
  const both = answer && !choose && /Choose which to keep/.test(said);
  const theirs = both ? capsule('Use the Google Doc’s version', 'filled',
    () => pullDoc(name, theirs, 'theirs'), 'desk-doc-theirs') : null;
  DESK.kitSheet = [sheetTitle('Bring the Doc’s changes in'), make('p', '', said),
    both ? make('p', 'quiet', 'Your version on the desk stays in History.') : null,
    add(make('div', 'bar'), theirs, capsule('Close', 'quiet', closeSheet, 'cancel'))]
    .filter(Boolean);
  openSheet('desk-kit', '')();
  paintDesk(false);
}

// The one explicit delivery: which material, which version, where it goes, and whether it
// makes a new Doc or updates the linked one. The filled button authorizes exactly that.
// `fresh` makes a new Doc beside one that was changed in Google, which is left as it is.
// `said` is what the last try was answered with, shown again on the sheet drawn afresh.
async function docSheet(name, { fresh = false, said = '' } = {}) {
  const path = view.path, turn = view.turn;
  let doc;
  try {
    // The last seconds of typing are saved first, so the version shown is the one sent.
    await flushDesk(deskHeld(path));
    doc = await ask('drafts/doc-preview', { path, name });
  } catch (failure) {
    deskHeld(path).said = failure.message; closeSheet(); paintDesk(false); return;
  }
  if (view.turn !== turn) return;
  const status = noticeBox('status', said);
  const creating = fresh || doc.action !== 'update';
  const facts = add(make('dl', 'about'),
    make('dt', '', 'Material'), make('dd', '', capital(doc.label)),
    make('dt', '', 'Version'), make('dd', '', 'As it is saved on the desk now ('
      + String(doc.seen).slice(0, 8) + ')'),
    make('dt', '', 'Goes to'), make('dd', '', creating ? 'A new Google Doc named “' + doc.title
      + '”, in the Google Drive this computer is signed in to'
      : 'The Google Doc “' + doc.title + '” it is linked to'));
  const deliver = async (control, again) => {
    if (view.busy) return;
    view.busy = true; control.disabled = true;
    say(status, creating ? 'Making the Google Doc…' : 'Updating the Google Doc…');
    let refused = null;
    try {
      const answer = await send('drafts/doc', { path, name, seen: doc.seen, again, fresh });
      if (view.turn !== turn) return;
      deskHeld(path).view = answer;
      const done = answer.doc;
      DESK.kitSheet = [sheetTitle(done.result === 'created' ? 'Google Doc made'
        : 'Google Doc updated'),
      add(make('p', ''), (done.result === 'created' ? 'Made “' : 'Updated “') + done.title
        + '” with the version saved at ', when(done.at), '. Nothing was marked ready.'),
      copyLink({ link: done.url }, 'Google Doc', 'Google Doc of ' + doc.label),
      add(make('div', 'bar'), capsule('Close', 'quiet', closeSheet, 'cancel'))];
      openSheet('desk-kit', '')();
      paintDesk(false);
    } catch (failure) {
      refused = failure.message;
      say(status, refused);
    } finally {
      view.busy = false; control.disabled = false;
    }
    // Drawn again from what is true now: after an answer Google never gave, the one way on
    // is Make the Doc anyway; after a change in Google, the sheet's own two ways.
    if (refused && view.turn === turn) docSheet(name, { fresh, said: refused });
  };
  const label = doc.uncertain && creating ? 'Make the Doc anyway'
    : fresh ? 'Make a new Doc' : creating ? 'Make the Doc' : 'Update the Doc';
  const go = doc.changed && !fresh ? null : capsule(label, 'filled',
    () => deliver(go, Boolean(doc.uncertain)), 'desk-doc-go');
  DESK.kitSheet = [sheetTitle(fresh ? 'Make a new Google Doc' : creating ? 'Make a Google Doc'
    : 'Update the Google Doc'), facts,
  make('p', '', (fresh ? 'It makes one new Doc of exactly this version. The Doc that was '
    + 'changed in Google is left exactly as it is, and this material is linked to the new one.'
    : creating ? 'It makes one new Doc of exactly this version.'
      : 'It replaces the Doc’s text with exactly this version, unless someone changed the Doc '
      + 'since it was last sent.') + ' Nothing is marked ready, your file is kept as it is, '
    + 'and nothing else is sent.'),
  doc.uncertain ? make('p', 'notice', 'The last try may have made a Google Doc named “'
    + doc.title + '”: Google did not say. Look in Google Drive first. If there is none, '
    + 'make it anyway.') : null,
  doc.changed && !fresh ? make('p', 'notice', docWords(doc)) : null,
  status, add(make('div', 'bar'), go, capsule(go ? 'Cancel' : 'Close', 'quiet', closeSheet,
    'cancel'))].filter(Boolean);
  openSheet('desk-kit', '')();
}
