'use strict';
const $ = selector => document.querySelector(selector);
const standalone = document.body.dataset.standalone === 'true';
const product = document.body.dataset.product;
const tokenHeader = document.body.dataset.tokenHeader;
const sessionKey = standalone ? product.toLowerCase().replaceAll(' ', '-') + '-setup-token' : 'marketing-studio-token';
const launchOptions = new URLSearchParams(location.hash.slice(1));
// Continue in another studio, asked for by a studio (StudioShell.continueLink): `continue=
// <id>@<revision>` opens the Library on that document with the chooser showing. Only the
// library's own id format and a revision number are taken; the server checks them again.
function libraryContinue(options) {
  const found = /^([a-z0-9][a-z0-9-]{0,63})@([1-9][0-9]{0,3})$/.exec(options.get('continue') || '');
  return found && Number(found[2]) <= 1000 ? {id: found[1], revision: Number(found[2])} : null;
}
let continueWanted = libraryContinue(launchOptions);
const requestedView = launchOptions.get('view') === 'settings' ? 'settings' : continueWanted ? 'library' : 'home';
// The screen the page opens on once its first snapshot arrives. A Continue in another studio
// asked for meanwhile (a `continue=` link to this tab before it had loaded) opens the Library
// then, rather than waiting for the next time the person opens it; setup, which has no
// Library, drops it.
function firstView() {
  if (setup || standalone) { continueWanted = null; return 'settings'; }
  return continueWanted ? 'library' : requestedView;
}
// A studio can open one part of Shared settings, such as the workspace repository a Team
// library uses. Only a part this page lists is accepted, and only after first-run setup.
function launchPart(options, known) {
  const part = options.get('part') || '';
  return known.includes(part) ? part : '';
}
// The private key in a link's fragment: `token=…`, or for a standalone studio's setup the bare key.
function linkKey(hash, bare) {
  const fragment = String(hash).replace(/^#/, '');
  const first = fragment.split('&')[0];
  return new URLSearchParams(fragment).get('token') || (bare && /^[A-Za-z0-9_-]+$/.test(first) ? first : '');
}
const tokenInLink = linkKey(location.hash, standalone);
if (tokenInLink) { sessionStorage.setItem(sessionKey, tokenInLink); history.replaceState(null, '', location.pathname); }
const token = tokenInLink || sessionStorage.getItem(sessionKey) || '';
// The shell kit saves the appearance through this page's own key.
if (typeof StudioShell !== 'undefined') StudioShell.connect({ header: tokenHeader, token, home: standalone ? '/onboarding/api/' : '/api/' });
// Search and jump finds the work Home lists (#work-overview) by its name, in its studio's
// group with what its row's button says, and opens it as that button does. Nothing else, and
// nothing while Home is not the view shown (Settings, Library or Brands).
function homeCommands() {
  if (view !== 'home' || $('#home')?.hidden) return [];
  return [...document.querySelectorAll('#work-overview .work-summary')].filter(row => row.resumeItem && row.resumeStudio)
    .map(row => ({ title: row.resumeItem.title, group: row.resumeStudio.name, hint: row.resumeItem.action,
      keywords: 'work project ' + (row.dataset.state || ''), run: () => row.querySelector('button')?.click() }));
}
if (typeof StudioShell !== 'undefined') StudioShell.commands(homeCommands);
// A new link opened in a tab that already shows this page changes only the fragment, which
// does not reload it: after a restart the page would keep the old key. Start again with the new one.
window.addEventListener('hashchange', () => {
  const next = linkKey(location.hash, standalone);
  if (next && next !== token) { location.reload(); return; }
  // A studio's Continue in another studio, sent to this tab while it is open.
  const wanted = standalone ? null : libraryContinue(new URLSearchParams(location.hash.slice(1)));
  if (!wanted) return;
  history.replaceState(null, '', location.pathname);
  continueWanted = wanted;
  if (snapshot && !setup) show('library');
});
// Studios opened from here link back to this tab by its name.
if (!standalone) window.name = 'marketing-studio';
function withHome(link, tab = false) {
  return link + (link.includes('#') ? '&' : '#') + 'home=' + encodeURIComponent(location.origin)
    + '&homeToken=' + encodeURIComponent(token) + (tab ? '&back=tab' : '');
}
// A phone cannot bring another tab forward, so a studio opens in this tab there and its way
// back returns to this tab, which still holds this page's key.
function inThisTab(media) {
  return media('(pointer: coarse)') || media('(max-width: 52rem)');
}
let snapshot, setup = false, step = 0, view = 'home', profileAgent;
let settingsPart = 'assistant-part';
const labels = ['You and your assistant', 'Your workspace', 'Brand and delivery'];  // announced
// Blog Studio's own setup: a blog on the writing desk has no stops and no slides.
const blogAlone = () => setup && standalone && ['Blog Studio', 'Infographic Studio'].includes(product);
const form = $('#settings-form');
const modelPickers = new Map(), catalogs = {};
const customModel = '__manual model__';
let modelRequest = 0;
const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
// The problem notice belongs to the screen that raised it: it clears when the person leaves
// that screen or its action next succeeds, and Dismiss clears it by hand. `newer` offers Load
// newer settings, for a save someone else's change refused. `where` is the screen the action
// started on: a problem that arrives after the person left it waits until they return there.
let problemView = null, heldProblem = null, conflictFields = [];
function inform(message, error = false, newer = false, where = view) {
  if (error) {
    if (where !== view) { heldProblem = {message, newer, where}; return; }
    heldProblem = null;
    problemView = where;
    $('#problem-text').textContent = message;
    $('#problem-newer').hidden = !newer;
    $('#problem').hidden = false;
    return;
  }
  // Toasts are timed as they are in every studio; anything with a link stays in #message.
  const node = element('p', message, 'toast glass'); $('#toasts').append(node);
  setTimeout(() => { node.classList.add('toast-leaving'); setTimeout(() => node.remove(), calm() ? 0 : 260); }, 4200);
}
// A refused request's problem, on the screen its action started on (api() records it).
function problem(error, newer = false) {
  conflictFields = newer ? error.answer?.conflict?.fields || [] : [];
  inform(error.message, true, newer, error.where || view);
}
function clearProblem() {
  problemView = null;
  $('#problem').hidden = true;
  $('#problem-text').textContent = '';
  $('#problem-newer').hidden = true;
}
$('#problem-dismiss').addEventListener('click', () => { clearProblem(); $('#view-title').focus({preventScroll: true}); });
// A long action keeps its button: still focusable and named, marked busy, its label saying
// what runs. The returned function ends it. A busy button ignores another press. `shown` is
// the part of the button whose words change, for a button with more inside it than words.
function busy(button, words, shown = button) {
  const label = shown.textContent;
  button.setAttribute('aria-disabled', 'true'); button.dataset.busy = 'true'; shown.textContent = words;
  $('#announce').textContent = words;
  return () => { button.removeAttribute('aria-disabled'); delete button.dataset.busy; if (shown.textContent === words) shown.textContent = label; };
}
const isBusy = button => button.dataset.busy === 'true';
// A value the form cannot send is marked at its field, which takes focus, rather than in the
// notice at the top of the page.
function fieldProblem(name, message) {
  const failure = new Error(message); failure.field = form.elements[name]; return failure;
}
function markInvalid(input, message) {
  const id = `${input.id}-error`;
  let note = $(`#${id}`);
  if (!note) { note = element('p', '', 'field-hint problem'); note.id = id; input.after(note); }
  note.textContent = message;
  input.setAttribute('aria-invalid', 'true');
  const described = (input.getAttribute('aria-describedby') || '').split(' ').filter(Boolean);
  if (!described.includes(id)) input.setAttribute('aria-describedby', [id, ...described].join(' '));
  input.addEventListener('input', () => clearInvalid(input), {once: true});
  revealSetting(input);
  input.focus();
}
function clearInvalid(input) {
  const id = `${input.id}-error`;
  input.removeAttribute('aria-invalid');
  $(`#${id}`)?.remove();
  const described = (input.getAttribute('aria-describedby') || '').split(' ').filter(word => word && word !== id);
  if (described.length) input.setAttribute('aria-describedby', described.join(' ')); else input.removeAttribute('aria-describedby');
}
// First-run setup remembers its step in this tab, so a reload resumes where the person was.
const stepKey = sessionKey + '-setup-step';
function rememberStep() {
  try { if (setup) sessionStorage.setItem(stepKey, String(step)); else sessionStorage.removeItem(stepKey); } catch (failure) {}
}
function resumeStep(shared) {
  let at = 0;
  try { at = Number(sessionStorage.getItem(stepKey) || 0); } catch (failure) {}
  if (!Number.isInteger(at) || at < 0 || at > 2) at = 0;
  // The last step needs the workspace an earlier step saved; another tab may have reset it.
  if (at === 2 && !(shared?.team?.repository || shared?.local?.root)) at = 1;
  return at;
}
async function api(path, body) {
  // The screen this request was made from, so its problem is shown there.
  const where = view;
  let response;
  try {
    response = await fetch(`${standalone ? "/onboarding" : ""}/api/${path}`, { method: body === undefined ? 'GET' : 'POST',
      headers: { [tokenHeader]: token, ...(body === undefined ? {} : {'Content-Type': 'application/json'}) },
      ...(body === undefined ? {} : {body: JSON.stringify(body)}) });
  } catch (error) {
    const failure = new Error(`This page has lost touch with ${product}, so it cannot read or save anything. Run ${standalone ? 'the studio command' : 'marketing-studio'} again in your terminal and use the new link.`);
    failure.where = where; throw failure;
  }
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    // The refusal's other words, such as which settings conflict, stay with it.
    const failure = new Error(result.error || 'This request could not be completed.');
    failure.answer = result; failure.where = where; throw failure;
  }
  return result;
}
function syncSegments() {
  for (const group of form.querySelectorAll('.segmented')) {
    const options = [...group.querySelectorAll('input[type="radio"]')];
    group.dataset.at = String(Math.max(0, options.findIndex(option => option.checked)));
  }
}
function element(tag, text, className) {
  const node = document.createElement(tag); if (text) node.textContent = text;
  if (className) node.className = className; return node;
}
function stateLine(kind, text) {
  const node = element('span', '', 'state'), mark = element('span', '', 'bead');
  mark.dataset.state = kind; mark.setAttribute('aria-hidden', 'true');
  node.append(mark, element('span', text)); return node;
}
let announceTimer = null;
// Home rises into view once, the first time it is shown: never again when it is drawn again
// (its status is read every 5 seconds), and never for someone who asked for less motion.
let homeEntered = false;
function enterHome() {
  if (homeEntered || view !== 'home' || !snapshot) return;
  homeEntered = true;
  if (calm()) return;
  const home = $('#home'); home.classList.add('home-enter');
  setTimeout(() => home.classList.remove('home-enter'), 1400);
}
function show(next) {
  window.scrollTo(0, 0);
  const previousView=view;
  view = setup ? 'settings' : next;
  // A problem describes the screen that raised it, and is not carried to another.
  if (problemView !== null && problemView !== view) clearProblem();
  // A problem that arrived after the person left its screen is shown on their return.
  if (heldProblem?.where === view) { const held = heldProblem; inform(held.message, true, held.newer, held.where); }
  if(view==='home'&&previousView!=='home'&&snapshot)void refreshHomeStatus();
  // Leaving the form keeps what was typed on it; say so, since nothing was saved.
  if (previousView === 'settings' && view !== 'settings' && unsaved()) inform('Your shared settings changes are not saved yet. They stay on the Shared settings page until you save or reload.');
  if (previousView === 'brands' && view !== 'brands' && window.StudioBrands?.hasUnsaved?.()) inform('Your brand changes are not saved yet. Reopen Brands to save them.');
  if (view === 'computer' && snapshot?.computer) renderComputer(snapshot.computer);
  if (view === 'library') void openLibrary();
  if (view === 'brands') void openBrands(); else window.StudioBrands?.leave();
  for (const name of ['loading', 'home', 'settings', 'computer', 'library', 'brands']) $(`#${name}`).hidden = name !== view;
  enterHome();
  $('#view-title').textContent = setup ? `Welcome to ${product}` : ({home: 'Studios', settings: 'Shared settings', computer: 'This computer', library: 'Library', brands: 'Brands'})[view];
  document.querySelectorAll('[data-view]').forEach(button => {
    if (button.classList.contains('nav-item')) {
      if (button.dataset.view === view && !setup) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    }
  });
  // Before setup, and in a studio's own setup, there is one screen and no sidebar to leave it by.
  document.querySelector('.sidebar').hidden = setup || standalone;
  document.body.classList.toggle('alone', setup || standalone);
  $('#back-to-studio').hidden = !(standalone && !setup);
  $('#back-to-studio').textContent = `Back to ${product}`;
  // In setup the numbered list names the step, and the step's card is titled with it.
  $('#settings-title').textContent = 'Shared settings';
  $('#settings-title').hidden = setup;
  $('#settings-intro').textContent = setup ? 'Set up once, and every studio starts with these choices.' : 'New work in every studio starts with these choices.';
  $('#step-label').textContent = '';
  $('#step-label').hidden = true;
  // This computer's one action is its toolbar's.
  $('#check').hidden = view !== 'computer';
  // The Library's one filled action is its toolbar's too: Add documents.
  $('#library-add-open').hidden = view !== 'library';
  // Brands draws its own toolbar actions once it knows what it can offer.
  if (view !== 'brands') for (const id of ['brands-new', 'brands-new-library', 'brands-back']) $(`#${id}`).hidden = true;
  $('#setup-progress').hidden = !setup;
  $('#setup-progress').querySelectorAll('li').forEach((node, index) => {
    if (index === step) node.setAttribute('aria-current', 'step'); else node.removeAttribute('aria-current');
  });
  form.querySelectorAll('[data-step]').forEach(section => { section.hidden = setup && Number(section.dataset.step) !== step; });
  // Blog Studio's own first run asks only what Blog Studio uses.
  $('#delivery-part').hidden = blogAlone() || (setup && step !== 2);
  $('#back').hidden = !setup || step === 0;
  if (!isBusy($('#save'))) $('#save').textContent = saveWords();
  $('#installations').hidden = setup || standalone;
  // Setup asks the four everyday choices; section links, owners and Advanced come after it.
  $('#settings-nav').hidden = setup;
  $('#settings-section-picker').hidden = setup;
  $('#settings-section').querySelector('option[value="installations"]').disabled = standalone;
  $('#settings-owners').hidden = setup;
  $('#nav-installations').hidden = standalone;
  if (!setup) selectSettingsPart(settingsPart);
  $('#done-settings').hidden = setup || standalone;
  // After setup, Save and its state stay in view: toolbar material, as a selection bar has.
  for (const name of ['save-bar', 'glass']) $('#save-bar').classList.toggle(name, !setup);
  if (standalone) {
    $('#prepare-note').textContent = 'Finish setup prepares this studio. Other studios will use these settings when you open them. Models and research sites are under Shared settings, Advanced, afterwards.';
  }
  $('#prepare-note').hidden = !setup || step !== 2;
  describeAdvanced(); saveState();
  if (view === 'settings' && snapshot && (!setup || step === 2)) void lookUpBrands();
  // Model lists are read only when Models and reasoning is open: browsing asks no assistant.
  if (view === 'settings' && !setup && $('#models-more').open) loadModels();
  // As in every studio, focus moves to the toolbar title. The step is announced.
  if (snapshot) $('#view-title').focus({preventScroll: true});
  // A moment after the focus move, so a screen reader does not drop it behind the title.
  clearTimeout(announceTimer);
  if (setup) announceTimer = setTimeout(() => { if (setup) $('#announce').textContent = `Step ${step + 1} of 3: ${labels[step]}`; }, 150);
}
// What Save says on this step: Continue, Finish setup, or Save settings.
function saveWords() {
  if (standalone) return setup && step < 2 ? 'Continue' : `Save and open ${product}`;
  return setup ? (step === 2 ? 'Finish setup' : 'Continue') : 'Save settings';
}
function efforts(selected) {
  profileLevels(form.elements['assistant.effort'], selected, form.elements['assistant.model'].value);
}
function catalogModel(value) {
  return catalogs[form.elements['assistant.agent'].value]?.models.find(model => model.name === value);
}
function modelPicker(input, title) {
  const select = element('select', '', 'input');
  const named = input.id ? document.querySelector(`label[for="${input.id}"]`) : null;
  if (named) { select.id = `${input.id}-choice`; named.htmlFor = select.id; } else select.setAttribute('aria-label', title);
  if (input.getAttribute('aria-describedby')) select.setAttribute('aria-describedby', input.getAttribute('aria-describedby'));
  input.setAttribute('aria-label', `Custom model ID for ${title}`);
  input.before(select);
  const picker = {select, input, title, manual: false}; modelPickers.set(input.name, picker);
  select.addEventListener('change', () => {
    picker.manual = select.value === customModel;
    if (!picker.manual) input.value = select.value;
    input.hidden = !picker.manual;
    if (picker.manual) input.focus();
    updateModelLevels(picker);
  });
  input.addEventListener('input', () => updateModelLevels(picker));
  renderModelPicker(picker);
}
function updateModelLevels(picker) {
  const name = picker.input.name.replace(/model$/, 'effort');
  const effort = form.elements[name];
  if (effort && snapshot) profileLevels(effort, effort.value, picker.input.value);
}
function renderModelPicker(picker) {
  const {select, input} = picker, value = input.value;
  const entries = catalogs[form.elements['assistant.agent'].value]?.models || [];
  select.replaceChildren(new Option(input.name === 'assistant.model' ? 'Assistant’s default' : 'Choose a model…', ''));
  for (const model of entries) select.add(new Option(model.label || model.name, model.name));
  if (value && !entries.some(model => model.name === value)) select.add(new Option(`${value} (saved or custom)`, value));
  select.add(new Option('Enter a model ID…', customModel));
  select.value = picker.manual ? customModel : value;
  input.hidden = !picker.manual;
  updateModelLevels(picker);
}
function renderCatalogStatus(result) {
  $('#model-catalog-status').textContent = result.problem || (result.agent === 'claude'
    ? `${result.source}. Reference choices; availability depends on your account.`
    : `${result.source}. You can also enter a model ID.`);
}
let finishModelsBusy = null;
async function loadModels(refresh = false) {
  const agent = form.elements['assistant.agent'].value;
  if (!refresh && catalogs[agent]) { renderCatalogStatus(catalogs[agent]); return; }
  const request = ++modelRequest;
  if (!finishModelsBusy) finishModelsBusy = busy($('#refresh-models'), refresh ? 'Refreshing…' : 'Loading…');
  $('#model-catalog-status').textContent = 'Loading model choices… You can keep working.';
  try {
    const result = await api(refresh ? 'models' : `models?agent=${encodeURIComponent(agent)}`, refresh ? {agent} : undefined);
    if (request !== modelRequest || agent !== form.elements['assistant.agent'].value) return;
    catalogs[agent] = result;
    for (const picker of modelPickers.values()) renderModelPicker(picker);
    renderCatalogStatus(result);
  } catch (error) {
    if (request !== modelRequest) return;
    $('#model-catalog-status').textContent = 'Model choices could not be loaded. Your selections are kept; use Enter a model ID or Refresh models.';
  } finally {
    if (request === modelRequest) { finishModelsBusy?.(); finishModelsBusy = null; }
  }
}
function validateModelChoices() {
  for (const picker of modelPickers.values()) {
    const name = picker.input.name;
    if (name.startsWith('models.') && (form.elements['models.mode'].value !== 'by_task'
      || form.elements[name.replace(/model$/, 'selection')].value !== 'explicit')) continue;
    const model = catalogModel(picker.input.value), effort = form.elements[name.replace(/model$/, 'effort')].value;
    if (model && effort && !model.levels.includes(effort)) throw fieldProblem(name.replace(/model$/, 'effort'), `Choose a supported reasoning level for ${picker.title}, or use the assistant’s default.`);
  }
}

// Saved or not: the form as it was last filled from the shared settings, against what it holds
// now. Typed values, the research list and the installation folders all count.
let savedForm = '', savedAt = '';
function formState() {
  const named = [...form.querySelectorAll('input[name], select[name]')]
    .filter(input => input.type !== 'radio' || input.checked).map(input => [input.name, input.value]);
  const folders = [...$('#path-fields').children].map(field => field.children?.[1]?.value ?? '');
  return JSON.stringify([named, researchSites, folders, profileAgent ?? null]);
}
function unsaved() { return Boolean(snapshot) && !setup && formState() !== savedForm; }
function markSaved(when = '') { savedForm = formState(); savedAt = when; rememberShown(); saveState(); }
function saveState(saving = false) {
  const node = $('#save-state');
  node.hidden = setup || !snapshot;
  if (node.hidden) return;
  const pending = unsaved();
  node.dataset.pending = String(pending);
  node.replaceChildren(saving ? stateLine('current', 'Saving…')
    : pending ? stateLine('review', 'Unsaved changes')
      : stateLine('done', savedAt ? `Saved at ${savedAt}` : 'All changes saved'));
  describeAdvanced();
}
// Each Advanced part says what it holds while it is closed, and whether it overrides an
// automatic choice, so an override is never hidden by the disclosure.
function owner(id, override, plain = 'Shared') { const tag = $(id); tag.textContent = override ? 'Override' : plain; tag.dataset.override = String(override); }
function describeAdvanced() {
  const value = name => (form.elements[name]?.value || '').trim();
  const byTask = form.elements['models.mode']?.value === 'by_task';
  const model = value('assistant.model'), effort = value('assistant.effort');
  const single = `${model || 'the assistant’s default model'}${effort ? `, ${effort} reasoning` : model ? '' : ' and reasoning'}`;
  // A kind of work is its own when it has a model or a reasoning level of its own.
  const chosen = profileNames.filter(name => (form.elements[`models.${name}.selection`]?.value || 'inherit') !== 'inherit'
    || value(`models.${name}.effort`)).length;
  $('#models-state').textContent = !byTask ? `One model: ${single}`
    : chosen === profileNames.length ? 'By task: every kind of work has its own model or reasoning'
    : chosen ? `By task: ${chosen} of ${profileNames.length} kinds of work have their own model or reasoning; the rest use ${single}` : `By task: every kind of work uses ${single}`;
  owner('#models-owner', byTask || Boolean(model || effort));
  $('#models-pointer').textContent = `Uses ${byTask ? 'models chosen by task' : single}. ${setup ? 'You can change this in Shared settings, Advanced, after setup.' : 'Change it under Advanced: Models and reasoning.'}`;
  describeQuick();
  const overrides = ['brand.repository', 'brand.skill'].filter(name => value(name)).length;
  $('#brand-more-state').textContent = overrides ? `· ${overrides === 1 ? 'one' : 'both'} set` : '· none set';
  $('#research-state').textContent = researchSites.length ? `${researchSites.length} ${researchSites.length === 1 ? 'site' : 'sites'}` : 'No sites yet';
  const folders = [...$('#path-fields').children].filter(field => (field.children?.[1]?.value || '').trim()).length;
  $('#installations-state').textContent = folders ? `${folders} ${folders === 1 ? 'folder' : 'folders'} set by you` : 'Every studio found automatically';
  owner('#installations-owner', Boolean(folders), 'Found automatically');
}
// Sections keep their controls mounted: navigation never discards edits or saves.
function selectSettingsPart(id) {
  if (setup) return;
  const buttons = [...document.querySelectorAll('[data-part]')];
  if (!buttons.some(button => button.dataset.part === id) || (standalone && id === 'installations')) id = 'assistant-part';
  settingsPart = id;
  $('#settings-section').value = id;
  for (const button of buttons) {
    const selected = button.dataset.part === id;
    button.setAttribute('aria-current', String(selected));
    button.setAttribute('aria-controls', button.dataset.part);
    const part = $('#' + button.dataset.part); if (part) part.hidden = !selected;
  }
  $('#advanced-head').hidden = true;
  const details = $('#' + id)?.querySelector('details.advanced');
  if (details) details.open = true;
}
function revealSetting(control) {
  const part = control?.closest?.('section.card');
  if (part && !setup) selectSettingsPart(part.id);
  const details = control?.closest?.('details'); if (details) details.open = true;
}
function goToPart(id) {
  const part = $('#' + id); if (!part) return;
  selectSettingsPart(id);
  const target = part.querySelector('summary') || part.querySelector('.card-title');
  if (target) { if (target.tagName !== 'SUMMARY') target.setAttribute('tabindex', '-1'); target.focus({preventScroll: true}); }
}
document.querySelectorAll('[data-part]').forEach(button => button.addEventListener('click', () => goToPart(button.dataset.part)));
$('#settings-section').addEventListener('change', event => goToPart(event.target.value));
form.addEventListener('invalid', event => revealSetting(event.target), true);
form.addEventListener('input', () => saveState());
form.addEventListener('change', () => saveState());
$('#models-more').addEventListener('toggle', () => { if ($('#models-more').open && snapshot) loadModels(); });
$('#done-settings').addEventListener('click', () => show('home'));
// A reload or a closed tab would lose typed changes: the browser asks first.
window.addEventListener('beforeunload', event => { if (unsaved() || Boolean(window.StudioBrands?.hasUnsaved?.())) { event.preventDefault(); event.returnValue = ''; } });

function storage() {
  const local = form.elements.storage.value === 'local';
  $('#local-fields').hidden = !local; $('#remote-fields').hidden = local;
  syncSegments();
}
function fill() {
  const shared = snapshot.shared;
  for (const input of form.querySelectorAll('input[name], select[name]')) {
    if (input.name === 'storage' || input.name === 'assistant.effort' || input.name.startsWith('models.')) continue;
    const keys = input.name.split('.'); let value = keys.length === 2 ? shared[keys[0]]?.[keys[1]] : shared[keys[0]];
    value ??= ({'assistant.agent': 'claude', 'local.root': '~/Studios', 'team.branch': 'main', output: 'pptx', share: 'decision'})[input.name] || '';
    input.value = value;
  }
  form.elements.storage.value = shared.team?.repository ? 'remote' : 'local';
  researchSites = [...(shared.research?.sites || [])]; renderSites();
  efforts(shared.assistant?.effort); storage(); fillProfiles(); renderGraphics();
  for (const picker of modelPickers.values()) renderModelPicker(picker);
  // The brand skill overrides stay closed unless one is set.
  $('#brand-more').open = Boolean(shared.brand?.repository || shared.brand?.skill);
  renderVariants(); renderBrandStore();
}
// Document graphics: who draws pictures, the Gemini model, and whether a key is here. The
// key itself never comes back to this page: only whether one is set, and where from.
function graphicsProvider() {
  return form.elements['graphics.provider'].value || snapshot?.graphics?.chosen?.provider
    || (form.elements['assistant.agent'].value === 'codex' ? 'codex' : 'gemini');
}
function renderGraphics(said = '') {
  if (!snapshot) return;
  const chosen = form.elements['graphics.provider'].value, provider = graphicsProvider();
  const key = snapshot.graphics?.key || {set: false, source: null}, gemini = provider === 'gemini';
  $('#graphics-provider-hint').textContent = chosen ? (gemini
    ? 'Gemini draws the pictures, billed to your Gemini API key.'
    : 'Codex draws with its built-in image tool, under your Codex sign-in. There is no model to choose and no key to enter.')
    : `Following your assistant: ${gemini ? 'Gemini draws for Claude Code, and needs an API key' : 'Codex draws with its own image tool'}.`;
  $('#graphics-model-field').hidden = !gemini; $('#graphics-key-block').hidden = !gemini;
  $('#graphics-key-state').textContent = key.source === 'environment'
    ? 'A key from this computer’s launch environment (GEMINI_API_KEY) is in use. A saved key is used only when that one is absent.'
    : key.set ? 'A key is saved on this computer.' : 'No key yet. Gemini cannot draw until you save one.';
  $('#graphics-key-clear').hidden = key.source !== 'saved';
  if (said) $('#graphics-model-hint').textContent = said;
  else if (!$('#graphics-model-hint').textContent) $('#graphics-model-hint').textContent = key.set
    ? 'List models from Gemini to choose one your key can use.' : 'Save a key to list the models it can use, or enter a model ID.';
}
async function listGraphicsModels() {
  const button = $('#graphics-models-refresh'), hint = $('#graphics-model-hint');
  if (isBusy(button)) return;
  const finish = busy(button, 'Listing…'); hint.textContent = 'Asking Gemini for its picture models…';
  try {
    const found = await api('graphics', {models: 'gemini'});
    snapshot.graphics = {...(snapshot.graphics || {}), key: found.key};
    const list = $('#graphics-model-list'); list.replaceChildren();
    for (const model of found.models) { const option = element('option'); option.value = model.name; option.label = model.label; list.append(option); }
    renderGraphics(found.problem || `${found.models.length} picture ${found.models.length === 1 ? 'model' : 'models'} listed from your key. Choose one, then Save settings.`);
    if (!found.problem && !form.elements['graphics.model'].value && found.models.length === 1) form.elements['graphics.model'].value = found.models[0].name;
  } catch (error) { hint.textContent = error.message; }
  finally { finish(); saveState(); }
}
async function saveGraphicsKey(clear) {
  const input = $('#graphics-key'), state = $('#graphics-key-state');
  if (!clear && !input.value.trim()) { state.textContent = 'Paste the key first.'; input.focus(); return; }
  const button = clear ? $('#graphics-key-clear') : $('#graphics-key-save');
  if (isBusy(button)) return;
  const finish = busy(button, clear ? 'Removing…' : 'Saving…');
  try {
    const answer = await api('graphics', clear ? {clear: true} : {key: input.value.trim()});
    snapshot.graphics = {...(snapshot.graphics || {}), key: answer.key}; input.value = '';
    renderGraphics();
    if (!clear) { state.textContent = 'Key saved on this computer.'; await listGraphicsModels(); }
  } catch (error) { state.textContent = error.message; }
  finally { finish(); }
}
form.elements['graphics.provider'].addEventListener('change', () => renderGraphics());
$('#graphics-models-refresh').addEventListener('click', listGraphicsModels);
$('#graphics-key-save').addEventListener('click', () => saveGraphicsKey(false));
$('#graphics-key-clear').addEventListener('click', () => saveGraphicsKey(true));
// Research sites: canonical https://host[/path], shown as host/path. Each site is checked
// by the server when it is added (core/studio_core/research_sites.py), and again on save:
// one rule everywhere.
let researchSites = [];
const MOST_SITES = 50;
function siteShown(site) { return site.replace(/^https:\/\//, ''); }
function renderSites() {
  const list = $('#research-site-list'); list.replaceChildren();
  researchSites.forEach((site, index) => {
    const row = element('tr', '', 'site-row'), remove = element('button', 'Remove', 'button button-quiet');
    remove.type = 'button'; remove.setAttribute('aria-label', `Remove ${siteShown(site)}`);
    remove.addEventListener('click', () => {
      researchSites.splice(index, 1); renderSites();
      $('#research-site-hint').textContent = `${siteShown(site)} removed. Save settings to keep the list.`;
      (list.querySelectorAll('.site-row .button')[Math.min(index, researchSites.length - 1)] || $('#research-site-input')).focus();
    });
    const shown = element('td', siteShown(site)), action = element('td');
    shown.dataset.label = 'Site'; action.append(remove);
    row.append(shown, action); list.append(row);
  });
  $('#research-site-table').hidden = researchSites.length === 0;
  $('#research-site-empty').hidden = researchSites.length > 0;
  // A site added or removed by its button changes the form as typing does.
  saveState();
}
async function addSite() {
  const input = $('#research-site-input'), button = $('#research-site-add');
  if (isBusy(button)) return;
  const typed = input.value.trim();
  if (!typed) { $('#research-site-hint').textContent = 'Type a site first, such as docs.example.com/guide.'; input.focus(); return; }
  const finish = busy(button, 'Adding…');
  try {
    const {site} = await api('research-site', {site: typed});
    if (researchSites.includes(site)) throw new Error(`${siteShown(site)} is already in your list.`);
    if (researchSites.length >= MOST_SITES) throw new Error(`Keep at most ${MOST_SITES} research sites.`);
    researchSites.push(site); renderSites(); input.value = '';
    $('#research-site-hint').textContent = `${siteShown(site)} added. Save settings to keep the list.`;
  } catch (error) { $('#research-site-hint').textContent = error.message; }
  finally { finish(); }
  input.focus();
}
$('#research-site-add').addEventListener('click', addSite);
$('#research-site-input').addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); addSite(); } });
const profileNames = ['quick', 'research', 'combining', 'checking', 'writing', 'fixing'];
const profileTitles = {quick: 'Quick', research: 'Research', combining: 'Combining', checking: 'Checking', writing: 'Writing', fixing: 'Fixing'};
const profileDescriptions = {
  quick: 'Sorting and extracting, and the quick scan that drafts a training outline',
  research: 'Searching and reading sources',
  combining: 'Turning research findings into the report',
  checking: 'Independent checks and reviews of research, drafts and decks',
  writing: 'Outlines, plans, drafts, slides and materials',
  fixing: 'Repairs after a check keeps failing'
};
function profileLevels(select, selected, model = null) {
  const levels = catalogModel(model)?.levels || snapshot.efforts[form.elements['assistant.agent'].value];
  // A kind on the shared model with no reasoning of its own uses the shared reasoning.
  const kind = /^models\.(\w+)\.effort$/.exec(select.name)?.[1];
  const inherited = kind && (form.elements[`models.${kind}.selection`]?.value || 'inherit') === 'inherit';
  select.replaceChildren(new Option(inherited ? 'Same as the shared reasoning' : 'Assistant’s default', ''));
  for (const level of levels) select.add(new Option(level, level));
  if (selected && !levels.includes(selected)) select.add(new Option(`${selected} (review for this model)`, selected));
  select.value = selected || '';
}
function profilesChanged() {
  const byTask = form.elements['models.mode'].value === 'by_task';
  $('#model-profiles').hidden = !byTask;
  $('#profile-review').hidden = !byTask || profileAgent === form.elements['assistant.agent'].value;
  for (const name of profileNames) {
    const selection = form.elements[`models.${name}.selection`].value;
    const card = document.querySelector(`[data-profile="${name}"]`);
    card.querySelector('.profile-model').hidden = selection !== 'explicit';
    card.querySelector('.profile-effort').hidden = selection === 'provider_default';
    // On the shared model, no reasoning of its own means the shared reasoning.
    const effort = form.elements[`models.${name}.effort`];
    const unset = effort.options?.[0];
    if (unset && !unset.value) unset.text = selection === 'inherit' ? 'Same as the shared reasoning' : 'Assistant’s default';
  }
  syncSegments();
}
function describeQuick() {
  const node = $('#quick-effective');if (!node) return;
  const value = name => form.elements[name]?.value || '';
  const routed = value('models.mode') === 'by_task';
  const choice = routed ? value('models.quick.selection') || 'inherit' : 'inherit';
  const model = choice === 'provider_default' ? 'assistant default' : choice === 'explicit' ? value('models.quick.model') : value('assistant.model') || 'assistant default';
  const effort = choice === 'provider_default' ? 'assistant default' : (routed && value('models.quick.effort')) || value('assistant.effort') || 'assistant default';
  node.textContent = `Current choice: ${model}, ${effort} reasoning.`;
  $('#apply-quick').disabled = value('models.quick.selection') === 'provider_default' || (profileAgent && profileAgent !== value('assistant.agent'));
}
$('#apply-quick').addEventListener('click', () => {
  const effort = form.elements['models.quick.effort'];
  if (!effort || $('#apply-quick').disabled) return;
  if (![...effort.options].some(option => option.value === $('#quick-effort').value)) effort.add(new Option($('#quick-effort').value, $('#quick-effort').value));
  effort.value = $('#quick-effort').value;
  form.elements['models.mode'].value = 'by_task';
  profilesChanged();$('#models-more').open = true;saveState();describeQuick();
});
$('#review-quick').addEventListener('click', () => {
  if (!setup) selectSettingsPart('models-part');
  $('#models-more').open = true;
  form.elements['models.mode'].value = 'by_task';
  profilesChanged();
  saveState();
  if (snapshot) void loadModels();
  form.elements['models.quick.selection']?.focus();
});

function fillProfiles() {
  profileAgent = snapshot.shared.models?.agent || form.elements['assistant.agent'].value;
  form.elements['models.mode'].value = snapshot.shared.models?.mode || 'single';
  const cards = $('#profile-cards'); cards.replaceChildren();
  // The kinds as the server works them out (with those not yet saved), else the saved file.
  const shownModels = snapshot.models_shown || snapshot.shared.models || {};
  const fresh = (shownModels.new || []).filter(name => profileNames.includes(name));
  const note = $('#profile-new');
  note.hidden = fresh.length === 0;
  note.textContent = fresh.length ? `New: ${fresh.map(name => profileTitles[name]).join(', ')}. ` +
    'Until you choose otherwise, they use your earlier Main and Complex choices, with Research, Combining and Checking at medium reasoning.' : '';
  for (const name of profileNames) {
    const saved = shownModels.profiles?.[name] || {};
    const title = profileTitles[name];
    const card = element('fieldset', '', 'paper profile-card'); card.dataset.profile = name;
    card.append(element('legend', title, 'field-label'), element('p', profileDescriptions[name], 'field-hint quiet'));
    const choice = element('div', '', 'field');
    const choiceLabel = element('label', `${title} model choice`, 'field-label'); choiceLabel.htmlFor = `models-${name}-selection`;
    const selection = element('select', '', 'input'); selection.id = choiceLabel.htmlFor; selection.name = `models.${name}.selection`;
    for (const [value, text] of [['inherit', 'Use shared model above'], ['provider_default', 'Assistant’s default'], ['explicit', 'Choose a model']]) selection.add(new Option(text, value));
    selection.value = saved.selection || 'inherit'; selection.addEventListener('change', profilesChanged);
    choice.append(choiceLabel, selection); card.append(choice);
    const modelField = element('div', '', 'field profile-model'), modelLabel = element('label', `${title} model`, 'field-label');
    const input = element('input', '', 'input'); input.id = modelLabel.htmlFor = `models-${name}-model`;
    input.name = `models.${name}.model`; input.maxLength = 100; input.autocomplete = 'off'; input.value = saved.model || '';
    modelField.append(modelLabel, input);
    const effortField = element('div', '', 'field profile-effort'), effortLabel = element('label', `${title} reasoning`, 'field-label');
    const effort = element('select', '', 'input'); effort.id = effortLabel.htmlFor = `models-${name}-effort`; effort.name = `models.${name}.effort`;
    effortField.append(effortLabel, effort);
    card.append(modelField, effortField); cards.append(card);
    profileLevels(effort, saved.effort, saved.model);
    modelPicker(input, `${title} model`);
  }
  profilesChanged();
}
form.querySelectorAll('[name="models.mode"]').forEach(input => input.addEventListener('change', profilesChanged));
$('#confirm-profiles').addEventListener('click', () => { profileAgent = form.elements['assistant.agent'].value; profilesChanged(); saveState(); });
const drawings = {
  launch: 'M5 22 21 6M7 6h14v14',
  blog: 'M5 4h10l4 4v14H5zM14 4v5h5M8 13h8M8 17h6',
  presentation: 'M3 5h20v14H3zM13 19v5M8 24h10M7 14l4-4 4 3 4-5',
  training: 'm2 9 11-5 11 5-11 5zM6 12v7c4 3 10 3 14 0v-7M24 9v10',
  infographic: 'M4 3h18v22H4zM8 8h10M8 13h4M8 18h10M15 12v4h4v-4z'
};
// A studio's tile: ui-kit's .studio-symbol, in the card's studio colours, its drawing an svg.
function studioSymbol(id) {
  const tile = element('div', '', 'studio-symbol'); tile.setAttribute('aria-hidden', 'true');
  tile.append(studioDrawing(id)); return tile;
}
// A studio's drawing, as its tile and its pill in Home's hero show it.
function studioDrawing(id) {
  const space = 'http://www.w3.org/2000/svg', drawing = document.createElementNS(space, 'svg');
  for (const [name, value] of Object.entries({class: 'icon', viewBox: '0 0 26 28', fill: 'none', stroke: 'currentColor',
    'stroke-width': '1.6', 'stroke-linecap': 'round', 'stroke-linejoin': 'round'})) drawing.setAttribute(name, value);
  const line = document.createElementNS(space, 'path'); line.setAttribute('d', drawings[id] || '');
  drawing.append(line); return drawing;
}

const studioPurposes = {
  blog: 'Draft a new blog or polish someone else’s writing.',
  presentation: 'Turn ideas and reference material into a branded deck.',
  training: 'Create a lesson, learner guide, slides and practice.',
  infographic: 'Explain an idea with diagrams, charts and concise labels.'
};
// Small output-format illustrations, never generated work or project previews: a page of
// text, stacked slides, a lesson's checklist and a chart, drawn from tokens so they follow
// the appearance.
function studioPreview(id) {
  const node = element('div', '', 'studio-preview'); node.setAttribute('aria-hidden', 'true');
  const space = 'http://www.w3.org/2000/svg', svg = document.createElementNS(space, 'svg');
  for (const [key, value] of Object.entries({viewBox: '0 0 120 90', focusable: 'false'})) svg.setAttribute(key, value);
  // Each drawing sits inside a 120 by 90 box with at least 10 units clear on every side, its
  // middle at the box's middle, so the four line up and a hover nudge never clips them. The
  // page is the control face (near white, and lighter than the card in dark), framed in the
  // studio's colour; its lines are the quiet ink, so both read on every studio's wash.
  const paper = 'var(--control-face)', edge = 'color-mix(in srgb, var(--studio-color) 45%, transparent)', ink = 'var(--studio-color)';
  const line = 'color-mix(in srgb, var(--quiet) 60%, transparent)', tint = share => `color-mix(in srgb, var(--studio-color) ${share}%, transparent)`;
  const sheet = (x, y, width, height, more = {}) => ['rect', {x, y, width, height, rx: 6, fill: paper, stroke: edge, 'stroke-width': 1.2, ...more}];
  const bar = (x, y, width, height, fill) => ['rect', {x, y, width, height, rx: height / 2, fill}];
  const shapes = {
    blog: [sheet(26, 10, 68, 70), bar(36, 20, 40, 6, ink), bar(36, 33, 48, 4, line), bar(36, 41, 44, 4, line),
      bar(36, 49, 38, 4, line), bar(36, 63, 26, 5, tint(45))],
    presentation: [sheet(32, 15, 66, 42, {transform: 'rotate(6 65 36)'}), sheet(20, 29, 76, 46),
      bar(29, 38, 34, 5, ink), ['rect', {x: 29, y: 49, width: 24, height: 18, rx: 3, fill: tint(40)}],
      bar(59, 51, 28, 4, line), bar(59, 59, 20, 4, line)],
    training: [sheet(18, 12, 84, 66), ['circle', {cx: 32, cy: 29, r: 7, fill: ink}],
      ['path', {d: 'M28.5 29l2.5 2.5 4.5-5', stroke: 'var(--on-studio)', 'stroke-width': 2, fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}],
      bar(45, 26.5, 44, 5, line), ['circle', {cx: 32, cy: 48, r: 6.5, fill: 'none', stroke: ink, 'stroke-width': 2}],
      bar(45, 45.5, 34, 5, line), bar(28, 63, 64, 4, line), bar(28, 63, 40, 4, ink)],
    infographic: [sheet(18, 12, 84, 66), bar(28, 21, 36, 5, line),
      ['rect', {x: 28, y: 50, width: 9, height: 18, rx: 2.5, fill: tint(50)}], ['rect', {x: 41, y: 38, width: 9, height: 30, rx: 2.5, fill: ink}],
      ['rect', {x: 54, y: 44, width: 9, height: 24, rx: 2.5, fill: tint(50)}],
      ['circle', {cx: 82, cy: 50, r: 11, fill: 'none', stroke: tint(30), 'stroke-width': 6}],
      ['path', {d: 'M82 39a11 11 0 0 1 9.53 16.5', fill: 'none', stroke: ink, 'stroke-width': 6}]]
  };
  for (const [tag, attrs] of shapes[id] || []) {
    const shape = document.createElementNS(space, tag);
    for (const [key, value] of Object.entries(attrs)) shape.setAttribute(key, String(value));
    svg.append(shape);
  }
  node.append(svg); return node;
}
// What a Connect action did, in one message that stays on the page.
function connectedWords(done) {
  const to = done.to?.repository ? `${done.to.repository} (${done.to.branch})` : `local Git at ${done.to?.root}`;
  if (done.already) return `${done.name} is already connected to ${to}.`;
  const counts = Object.entries(done.carried || {}).filter(([, count]) => count).map(([noun, count]) => `${count} ${count === 1 ? noun.replace(/s$/, '') : noun}`);
  let text = `${done.name} is connected to ${to}. ${counts.length ? `Carried over: ${counts.join(', ')}.` : 'There was nothing to carry over.'}`;
  if (done.left?.length) text += ` Left where it was: ${done.left.map(item => `${item.id} (${item.why})`).join('; ')}`;
  if (done.from?.root) text += ` Your earlier workspace stays at ${done.from.root}.`;
  if (done.notice) text += ` ${done.notice}`;
  if (done.stopped) text += ` ${done.name} was stopped to connect it; open it again.`;
  return text;
}
// What preparing the studios said that should stay on the page: a join whose first push was refused.
function showNotices() {
  const studioName = id => snapshot.studios.find(studio => studio.id === id)?.name || id;
  const notices = Object.entries(snapshot.prepared || {}).filter(([, result]) => result.notice).map(([id, result]) => `${studioName(id)}: ${result.notice}`);
  if (snapshot.prepare_problem) inform(snapshot.prepare_problem, true);
  if (!notices.length) return;
  const message = $('#message'); message.textContent = notices.join(' '); message.hidden = false;
}
function savedWords() {
  const names = Object.entries(snapshot.prepared || {}).filter(([, result]) => result.connect).map(([id]) => snapshot.studios.find(studio => studio.id === id)?.name).filter(Boolean);
  showNotices();
  return names.length ? `Shared settings saved. Connect ${names.join(' and ')} from the studio cards to use the new storage.` : 'Shared settings saved.';
}
function studioReadiness(studio){
  return studio.readiness || (studio.installed
    ? {state: 'none', label: 'Not checked', detail: 'Marketing Studio has not said what this studio needs yet.', action: null}
    : {state: 'off', label: 'Not installed', detail: 'Install it yourself to open it here.', action: null});
}
// What a card can honestly say before its studio opens, in words on the card rather than a
// tooltip, with the one way to fix what is missing. Opening, sign-in and paid work are not
// part of it: each studio checks those when a task needs them.
// Summaries are bounded. Name a lower bound when older work may be missing.
function studioActivity(studio) {
  const saved = snapshot.work_overview?.[studio.id];
  if (saved?.state === 'unavailable') return 'Recent work unavailable';
  const items = saved?.items || [];
  const count = state => items.filter(row => row.state === state).length;
  const pending = count('needs-you') + (saved?.pending_omitted || 0);
  const drafts = count('draft');
  const labels = [];
  if (pending) labels.push(`${pending}${saved.pending_more_possible ? '+' : ''} to review`);
  if (drafts) labels.push(`${drafts} draft${drafts === 1 ? '' : 's'}`);
  if (labels.length) return labels.join(' · ');
  if (items.length) return `${items.length}${saved.limited ? '+' : ''} saved`;
  return saved?.limited ? 'See saved work in studio' : 'Ready to start';
}
function readinessBlock(studio) {
  const ready = studioReadiness(studio), block = element('div', '', 'studio-readiness');
  block.dataset.ready = JSON.stringify(ready);
  const activity = ready.state === 'done' && !ready.action ? studioActivity(studio) : '';
  block.dataset.activity = activity;
  block.id = 'studio-state-' + studio.id;
  const unavailable = activity && snapshot.work_overview?.[studio.id]?.state === 'unavailable';
  block.append(stateLine(unavailable ? 'none' : ready.state, activity || ready.label));
  if (ready.state !== 'done' || ready.action) block.append(element('p', ready.detail, 'studio-readiness-detail quiet'));
  if (ready.action) {
    const fix = element('button', ready.action.label, 'button button-quiet studio-recover'); fix.type = 'button';
    fix.addEventListener('click', () => recover(ready.action.view));
    block.append(fix);
  }
  return block;
}
function readinessDetails(details, ready) {
  if (!details) return;
  const old = details.querySelector('.studio-readiness-detail');
  if (ready.state !== 'done' || ready.action) { if (old) old.remove(); return; }
  if (old) old.textContent = ready.detail;
  else details.append(element('p', ready.detail, 'studio-readiness-detail quiet'));
}
// The recovery actions: shared settings, or a look at this computer that changes nothing.
function recover(where) {
  show(where);
  if (where === 'computer') void checkComputer(true);
}
// Keep each studio's status, but offer an identical setup action just once.
// The full readiness object is the key so different problems stay separate.
function sharedRecovery(studios) {
  const host=$('#shared-recovery');
  if(!host)return;
  const groups=new Map();
  for(const studio of studios){
    const ready=studioReadiness(studio);
    if(!ready.action)continue;
    const key=JSON.stringify(ready);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(studio.name);
  }
  const shared=[...groups].filter(([,names])=>names.length>1);
  const key=JSON.stringify(shared);
  if(host.dataset.groups!==key){
    host.dataset.groups=key;
    host.hidden=!shared.length;
    host.replaceChildren(...shared.map(([id,names])=>{
      const ready=JSON.parse(id), row=element('section','','paper shared-setup');
      const copy=element('div');
      copy.append(element('h3',names.join(' · '),'folio-label'),element('p',ready.detail));
      const fix=element('button',ready.action.label,'button');
      fix.type='button';fix.addEventListener('click',()=>recover(ready.action.view));
      row.append(copy,fix);
      return row;
    }));
  }
  for(const block of document.querySelectorAll('#studio-list .studio-readiness')){
    const repeated=(groups.get(block.dataset.ready)?.length||0)>1;
    for(const child of block.querySelectorAll('.studio-readiness-detail, .studio-recover'))child.hidden=repeated;
  }
}
function renderComputerSummary() {
  const look = snapshot.computer, needs = (look?.items || []).filter(item => !item.ready && !item.optional);
  const when = look?.checked_at ? new Date(look.checked_at).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}) : '';
  $('#computer-summary').textContent = !look
    ? 'Git identity, Node.js and the other tools are checked only when you ask. A check reads this computer and changes nothing.'
    : needs.length ? `Missing: ${needs.map(item => item.name).join(', ')}. This computer says how to fix ${needs.length === 1 ? 'it' : 'each'}.`
      : `Checked${when ? ` at ${when}` : ''}: the tools every studio needs are here.`;
}
let homeRefreshing=false;
async function refreshHomeStatus(){
  if(standalone||!snapshot||setup||view!=='home'||document.hidden||homeRefreshing)return;
  homeRefreshing=true;
  try{
    const before=snapshot;
    const found=await api('home-status');
    if(snapshot!==before||setup||view!=='home'||document.hidden)return;
    const structural=JSON.stringify(snapshot.studios.map(s=>[s.id,s.installed,s.path]))!==JSON.stringify(found.studios.map(s=>[s.id,s.installed,s.path]));
    snapshot.studios=found.studios;
    snapshot.work_overview=found.work_overview;
    workOverviewStale=false;
    renderWorkOverview();
    if('computer' in found){snapshot.computer=found.computer;renderComputerSummary();}
    if(structural){renderHome(false);return;}
    for(const studio of found.studios){
      const card=$(`#studio-list [data-studio="${studio.id}"]`);if(!card)continue;
      const line=card.querySelector('.studio-readiness');
      // Rebuilt only when it changed, so a focused recovery button keeps its focus.
      const ready=studioReadiness(studio);
      if(line&&(line.dataset.ready!==JSON.stringify(ready) ||
          (ready.state==='done'&&!ready.action&&line.dataset.activity!==studioActivity(studio)))) {
        line.replaceWith(readinessBlock(studio));
      }
      readinessDetails(card.querySelector('.studio-repository'),ready);
      const running=card.querySelector('.studio-running');if(running)running.textContent=`${studio.running?'Running · ':''}${studio.version||'Version not reported'}`;
      const pill=$(`#studio-verbs [data-studio="${studio.id}"]`);if(pill&&pill.dataset.words)pill.setAttribute('aria-label',pill.dataset.words+studioVerbSaid(studio));
    }
    sharedRecovery(found.studios);
  }catch(failure){
    sharedRecovery([]);
    workOverviewStale=true;renderWorkOverview();
    // Retain the last readable state while reconnecting, but never show stale green lights.
    // Drawn again only when it changes, so each later failed read leaves the cards (and a
    // focused control in them) as they are.
    for(const line of document.querySelectorAll('.studio-readiness')){const card=line.closest('[data-studio]'),studio=snapshot.studios.find(s=>s.id===card?.dataset.studio)||{installed:true};const offline={...studio,readiness:{state:'review',label:'Not checked',detail:'Marketing Studio did not answer, so this was not checked. If it was restarted, open the new private link from its terminal.',action:null}};if(line.dataset.ready===JSON.stringify(studioReadiness(offline)))continue;readinessDetails(card?.querySelector('.studio-repository'),{state:'review'});line.replaceWith(readinessBlock(offline));}
  }finally{homeRefreshing=false;}
}
async function resumeWork(studio, item, button) {
  if (isBusy(button)) return;
  const sameTab=inThisTab(query=>window.matchMedia(query).matches);
  const tab=sameTab?null:window.open('about:blank',`marketing-${studio.id}`);
  const finish=busy(button,'Opening…');
  try {
    const result=await api('open',{studio:studio.id,resume:item.id});
    if(sameTab)location.href=withHome(result.link,true);
    else if(tab)tab.location.href=withHome(result.link);
    else{const link=element('a','Open saved work','button');link.href=withHome(result.link);link.target=`marketing-${studio.id}`;$('#message').replaceChildren(link);$('#message').hidden=false;link.focus();}
  }catch(error){if(tab)tab.close();problem(error);finish();}
}
let workOverviewStale=false,workOverviewDrawn='';
function renderWorkOverview(){
  const host=$('#work-overview');if(!host)return;
  // The home page reads every 5 seconds: what it says is drawn again only when it changed (#564).
  const picker=$('#work-studio'), filter=$('#work-filter');
  const options=snapshot.studios.filter(s=>snapshot.work_overview?.[s.id]?.items?.length);
  if(picker&&filter){
    const key=JSON.stringify(options.map(s=>[s.id,s.name]));
    if(picker.dataset.options!==key){
      const previous=picker.value;
      picker.dataset.options=key;
      picker.replaceChildren(...[{id:'',name:'All studios'},...options].map(studio=>{
        const option=element('option',studio.name);option.value=studio.id;return option;
      }));
      picker.value=options.length>1&&options.some(s=>s.id===previous)?previous:'';
      picker.onchange=renderWorkOverview;
      filter.hidden=options.length<2;
    }
  }
  const selectedStudio=picker?.value||'';
  const included=snapshot.studios.filter(s=>!selectedStudio||s.id===selectedStudio);
  const coverage=included.map(s=>snapshot.work_overview?.[s.id]).filter(Boolean);
  // Scan duration and filesystem counters change even when every visible row is identical.
  const drawing=JSON.stringify([workOverviewStale,selectedStudio,host.dataset.expandedWork,
    snapshot.studios.map(({id,name})=>{
      const row=snapshot.work_overview?.[id];
      return [id,name,row?.state,row?.items,row?.pending_omitted,row?.pending_more_possible,row?.limited];
    })]);
  if(drawing===workOverviewDrawn&&host.querySelector('.work-coverage'))return;
  workOverviewDrawn=drawing;
  const active=document.activeElement, wasInside=host.contains(active), scroll=window.scrollY;
  const old=new Map([...host.querySelectorAll('.work-summary')].map(row=>[row.dataset.workKey,row]));
  const groups=new Map([...host.querySelectorAll('[data-work-group]')].map(group=>[group.dataset.workGroup,group]));
  const rows=[];
  for(const studio of included)for(const item of snapshot.work_overview?.[studio.id]?.items||[])rows.push({studio,item});
  const usedGroups=[];
  for(const [state,title] of [['draft','Unfinished drafts'],['needs-you','Needs you'],['in-progress','In progress'],['recent','Recent work']]){
    const all=rows.filter(row=>row.item.state===state).sort((a,b)=>b.item.observed_at.localeCompare(a.item.observed_at)||a.item.id.localeCompare(b.item.id));
    const expanded=host.dataset.expandedWork===selectedStudio+':'+state;
    const selected=expanded?all:all.slice(0,6);if(!selected.length)continue;
    const group=groups.get(state)||element(state==='recent'?'details':'section','',state==='recent'?'stack work-recent':'stack');group.dataset.workGroup=state;
    let heading=group.querySelector('h2');if(!heading){
      heading=element('h2',title,'section-title');heading.tabIndex=-1;
      if(state==='recent'){const summary=element('summary','','work-recent-heading');summary.append(heading,element('span','','quiet work-recent-count'));group.append(summary);}
      // Needs you: an amber dot that pulses three times when the group first appears, then
      // stands still, and how many wait, in words for a screen reader.
      else if(state==='needs-you'){const head=element('div','','work-needs-heading'),pulse=element('span','','work-pulse');pulse.setAttribute('aria-hidden','true');head.append(pulse,heading,element('span','','work-count'));group.append(head);}
      else group.append(heading);
    }
    if(state==='recent')group.querySelector('.work-recent-count').textContent=String(all.length);
    if(state==='needs-you'){const number=element('span',String(all.length));number.setAttribute('aria-hidden','true');group.querySelector('.work-count').replaceChildren(number,element('span',`${all.length} waiting for you`,'offscreen'));}
    const wanted=[];
    for(const {studio,item} of selected){
      const id=studio.id+':'+item.id;
      const row=old.get(id)||element('article','','paper work-summary');row.dataset.workKey=id;row.resumeStudio=studio;row.resumeItem=item;
      if(row.dataset.summary!==JSON.stringify(item)){
        let copy=row.querySelector('.work-summary-copy'),button=row.querySelector('button');
        if(!copy){copy=element('div','','stack work-summary-copy');button=element('button','','button button-quiet');button.type='button';button.addEventListener('click',()=>resumeWork(row.resumeStudio,row.resumeItem,button));row.append(copy,button);}
        // In its studio's colour, and amber where it is the person's move, as on every desk.
        row.dataset.studio=studio.id;row.dataset.state=state;
        copy.replaceChildren(state==='needs-you'?element('p','Your move · '+studio.name,'move-label'):element('p',studio.name,'field-hint'),element('h3',item.title,'card-title'));
        if(state==='in-progress'){
          const observed=new Date(item.observed_at);
          const saved=Number.isFinite(observed.getTime())?'Last saved '+observed.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}):'Last saved as in progress';
          copy.append(element('p',saved+' · Open to check current activity.','quiet'));
        }
        const usage=[];
        if(Number.isFinite(item.assistant_seconds)){
          const seconds=Math.round(item.assistant_seconds);
          usage.push('Assistant work '+(seconds<60?seconds+'s':Math.floor(seconds/60)+'m '+seconds%60+'s'));
        }
        if(Number.isFinite(item.reported_dollars))usage.push('Reported cost '+(item.reported_dollars>0&&item.reported_dollars<0.01?'under $0.01':'$'+item.reported_dollars.toFixed(2)));
        if(usage.length)copy.append(element('p',usage.join(' · '),'quiet'));
        if(item.kind==='intake')copy.append(element('p','Step '+(item.step+1)+' · Saved '+item.observed_at.slice(0,16).replace('T',' ')+' UTC','quiet'));
        if(!isBusy(button))button.textContent=item.action;
        row.dataset.summary=JSON.stringify(item);
      }
      wanted.push(row);
    }
    for(const row of [...group.querySelectorAll('.work-summary')])if(!wanted.includes(row))row.remove();
    wanted.forEach((row,index)=>{if(group.children[index+1]!==row)group.insertBefore(row,group.children[index+1]||null);});
    let moreButton=group.querySelector('.work-more');
    if(all.length>6){
      if(!moreButton){
        moreButton=element('button','','button button-quiet work-more');
        moreButton.type='button';
        moreButton.onclick=()=>{
          const key=(picker?.value||'')+':'+state;
          const opening=host.dataset.expandedWork!==key;
          host.dataset.expandedWork=opening?key:'';
          renderWorkOverview();
          if(opening)group.querySelectorAll('.work-summary')[6]?.querySelector('button')?.focus();
          else heading.focus();
        };
        group.append(moreButton);
      }
      moreButton.textContent=expanded?'Show fewer':'Show '+(all.length-6)+' more';
      moreButton.setAttribute('aria-expanded',String(expanded));
    }else if(moreButton)moreButton.remove();
    let omitted=group.querySelector('.work-omitted');if(omitted)omitted.remove();
    if(state==='needs-you'){
      const known=coverage.reduce((n,value)=>n+(value.pending_omitted||0),0);
      const more=coverage.some(value=>value.pending_more_possible);
      if(known||more){omitted=element('p',`${known?known+' more known pending '+(known===1?'decision':'decisions')+'. ':''}${more?'Some decisions may be in older work. ':''}Open the studio below for all its work.`,'quiet work-omitted');group.append(omitted);}
    }
    usedGroups.push(group);
  }
  for(const group of groups.values())if(!usedGroups.includes(group))group.remove();
  usedGroups.forEach((group,index)=>{if(host.children[index]!==group)host.insertBefore(group,host.children[index]||null);});
  let status=host.querySelector('.work-coverage');if(!status){status=element('p','','quiet work-coverage');status.setAttribute('role','status');host.append(status);}
  const values=coverage,unavailable=included.filter(studio=>snapshot.work_overview?.[studio.id]?.state==='unavailable');
  status.textContent=workOverviewStale?'Connection interrupted. Saved work shown may be out of date; reconnecting.'
    :!rows.length?(unavailable.length?''
      :values.some(row=>row.limited)?'No recent work found. Open a studio to see all saved work.'
        :values.length?'No saved work yet. Choose a studio to get started.':'Open a studio to see your saved work.')
      :values.some(row=>row.limited)?'Recent saved work. Open a studio to see everything.'
        :'Saved work. Open an item to check its latest status.';
  if(!workOverviewStale&&unavailable.length)status.textContent='Recent work unavailable for '+unavailable.map(s=>s.name).join(', ')+'. Open the studio to see saved work.';
  // Saved work that could not be read, or a lost connection, is a message: the kit's amber callout.
  const warn=Boolean(workOverviewStale||unavailable.length);status.className=warn?'paper callout work-coverage':'quiet work-coverage';
  if(warn)status.dataset.kind='yours';else delete status.dataset.kind;
  if(wasInside){if(active.isConnected)active.focus({preventScroll:true});else (host.querySelector('h2')||$('#view-title')).focus({preventScroll:true});window.scrollTo(0,scroll);}
}

// Open a studio, or return to it, from its card's button or its pill in Home's hero: one
// request, one busy state and one problem either way. On a phone it opens in this tab;
// otherwise in its own named tab. `back` is where the focus goes once Home is drawn again,
// and `shown` the part of the button whose words say it is opening.
async function openStudio(studio, button, back, shown = button) {
  if (isBusy(button)) return;
  if (inThisTab((query) => window.matchMedia(query).matches)) {
    const finish = busy(button, 'Opening…', shown); clearProblem();
    try { location.href = withHome((await api('open', {studio: studio.id})).link, true); }
    catch (error) { problem(error); finish(); }
    return;
  }
  let blocked = false;
  // Reserve the named tab during the click so popup protection does not lose it.
  const tab = window.open('about:blank', `marketing-${studio.id}`);
  const finish = busy(button, 'Opening…', shown); clearProblem(); $('#message').hidden = true;
  try {
    const result = await api('open', {studio: studio.id});
    if (tab) tab.location.href = withHome(result.link);
    else {
      const link = element('a', `Open ${studio.name}`); link.href = withHome(result.link); link.target = `marketing-${studio.id}`;
      const message = $('#message'); message.replaceChildren(document.createTextNode('Your browser blocked the new tab. '), link); message.hidden = false;
      link.focus(); blocked = true;
    }
    snapshot = await api('home'); renderHome();
    // The card was rebuilt, so put focus back on its button, unless the link above has it.
    if (!blocked) $(back)?.focus();
  } catch (error) { if (tab && tab.location.href === 'about:blank') tab.close(); problem(error); }
  finally { finish(); }
}
// Home's hero names the four studios by what they make. Each pill opens its studio as the
// card does; one not installed says so and opens nothing.
const studioVerbs = [['blog', 'Write', 'Blog'], ['presentation', 'Present', 'Slides'],
  ['training', 'Teach', 'Training'], ['infographic', 'Explain', 'Infographic']];
function studioVerbSaid(studio) {
  return !studio.installed ? `, ${studio.name} is not installed` : studio.running ? `, return to ${studio.name}` : `, open ${studio.name}`;
}
function renderStudioVerbs() {
  const list = $('#studio-verbs'), pills = [];
  for (const [id, verb, kind] of studioVerbs) {
    const studio = snapshot.studios.find(one => one.id === id);
    if (!studio) continue;
    const item = element('li'), pill = element('button', '', 'studio-verb'), mark = element('span', '', 'studio-verb-mark');
    pill.type = 'button'; pill.dataset.studio = id; mark.setAttribute('aria-hidden', 'true'); mark.append(studioDrawing(id));
    const words = element('span', verb, 'studio-verb-word');
    // Named by what it shows, then what a press does: "Write Blog, open Blog Studio".
    pill.dataset.words = `${verb} ${kind}`; pill.setAttribute('aria-label', pill.dataset.words + studioVerbSaid(studio));
    pill.append(mark, words, element('span', kind, 'studio-verb-kind'));
    if (studio.installed) pill.addEventListener('click', () => openStudio(studio, pill, `#studio-verbs [data-studio="${id}"]`, words));
    else pill.setAttribute('aria-disabled', 'true');
    item.append(pill); pills.push(item);
  }
  list.replaceChildren(...pills);
  const art=$('#launch-art');
  if(!art.firstElementChild)art.append(launchSketch());
}

// An open sketchbook. The four ink colors match the studio launchers.
function launchSketch(){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 360 230');
  svg.setAttribute('focusable','false');
  const ink='var(--ink)', paper='var(--paper)', sun='var(--yours-fill)';
  const blue='var(--blog-vivid)', violet='var(--training-vivid)', teal='var(--infographic-vivid)';
  function draw(d,fill,stroke='none',width=0){
    const path=document.createElementNS('http://www.w3.org/2000/svg','path');
    for(const [key,value] of Object.entries({d,fill,stroke,'stroke-width':width,'stroke-linejoin':'round','stroke-linecap':'round'}))path.setAttribute(key,value);
    svg.append(path);
  }
  draw('M28 100Q40 8 137 27T304 52Q350 77 320 159T125 205Q16 189 28 100', 'var(--blog-wash)');
  draw('M30 83Q96 61 169 86Q218 63 307 75L331 191Q250 185 174 215Q103 185 11 195Z',blue,ink,3);
  draw('M44 66Q111 51 168 80Q215 47 291 58L314 175Q230 173 173 204Q104 172 28 179Z',paper,ink,3);
  draw('M168 80L173 204','none',ink,2);
  draw('M61 91Q109 86 143 103','none',blue,9);
  for(let y=112;y<165;y+=13)draw('M56 '+y+'q45 -4 87 11','none',ink,3);
  draw('M217 100a23 23 0 1 0 46 0a23 23 0 1 0 -46 0',sun);
  draw('M190 141L223 95L245 116L270 88L290 149Q231 152 192 175Z',violet);
  draw('M191 155L217 125L233 141L270 110L290 149Q231 152 192 175Z',teal);
  draw('M244 139L305 18L324 28L263 149L242 166Z','var(--presentation-vivid)',ink,3);
  draw('M244 139L263 149L242 166Z',paper,ink,2);
  draw('M248 157L242 166L244 155Z',ink,ink,2);
  draw('M302 29l16 8','none',paper,4);
  draw('M93 14v24M81 26h24M336 85v16M328 93h16','none',sun,5);
  return svg;
}

function renderHome(refreshPaths = true) {
  renderWorkOverview();
  renderStudioVerbs();
  const list = $('#studio-list'); list.replaceChildren();
  for (const studio of snapshot.studios) {
    const card = element('article', '', 'card studio-card cult-launch-card');
    card.dataset.studio = studio.id;
    const title = element('h3', '', 'studio-name');
    if (studio.installed) {
      // The button's hit area fills the card. Details and recovery are separate controls.
      const button = element('button', '', 'studio-open');
      const name = element('span', studio.name);
      const arrow = element('span', '', 'studio-arrow');
      arrow.setAttribute('aria-hidden', 'true');
      arrow.append(studioDrawing('launch'));
      button.type = 'button';
      button.setAttribute('aria-label', `Open ${studio.name}`);
      button.setAttribute('aria-describedby', 'studio-state-' + studio.id);
      button.append(name, arrow);
      button.addEventListener('click', () => openStudio(studio, button, `#studio-list [data-studio="${studio.id}"] .studio-open`, name));
      title.append(button);
    } else title.textContent = studio.name;
    card.append(studioSymbol(studio.id), title,
      element('p', studioPurposes[studio.id] || studio.description, 'studio-says'), studioPreview(studio.id));
    const footer = element('div', '', 'studio-footer');
    footer.append(readinessBlock(studio));
    card.append(footer);
    const actions = element('div','','studio-actions');
    const details = element('details','','studio-repository');
    const summary = element('summary','⋯');
    summary.title = `Details for ${studio.name}`;
    summary.setAttribute('aria-label', summary.title);
    details.addEventListener('keydown', event => {
      if (event.key === 'Escape' && details.open) { details.open = false; summary.focus(); }
    });
    details.append(summary,element('p',`${studio.running?'Running · ':''}${studio.version||'Version not reported'}`,'quiet studio-running'));
    readinessDetails(details, studioReadiness(studio));
    const link = studio.workspace;
    if (link) {
      // Where its work lives, read from the studio's own records.
      const line = element('div', '', 'studio-link');
      const connected=link.state === 'connected' && product === 'Marketing Studio';
      line.append(stateLine(link.state === 'connected' ? 'done' : link.state === 'disconnected' ? 'review' : 'none', connected ? 'Shared repository connected' : link.summary));
      if (connected) line.append(element('p',[link.summary,link.detail].filter(Boolean).join('\n'),'studio-link-detail quiet'));
      else if (link.detail) line.append(element('span', link.detail, 'studio-link-detail quiet'));
      details.append(line);
      if (link.state === 'disconnected') {
        const warning=stateLine('review',link.summary);warning.classList.add('studio-warning');footer.append(warning);
      }
    }
    footer.append(details);
    if (studio.installed && link?.connect) {
      const connect = element('button', 'Connect', 'button studio-connect button-filled'); connect.type = 'button';
      connect.setAttribute('aria-label', `Connect ${studio.name} to the shared storage`);
      connect.addEventListener('click', async () => {
        if (isBusy(connect)) return;
        const finish = busy(connect, 'Connecting…'); clearProblem(); $('#message').hidden = true;
        try {
          snapshot = await api('connect', {studio: studio.id});
          const done = snapshot.connected; renderHome();
          const message = $('#message'); message.textContent = connectedWords(done); message.hidden = false;
          $(`#studio-list [data-studio="${studio.id}"] .studio-open`)?.focus();
        } catch (error) { problem(error); finish(); }
      });
      actions.append(connect);
    }
    if (!studio.installed) {
      const install = element('a', 'Install', 'button');
      install.setAttribute('aria-label', `Install ${studio.name}`);
      install.href = studio.repository; install.target = '_blank'; install.rel = 'noreferrer';
      actions.append(install);
    }
    if (actions.children.length) card.append(actions);
    list.append(card);
  }
  sharedRecovery(snapshot.studios);
  const network = snapshot.network;
  const remote = !['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
  // The way to the phone, and the terminal note, are this computer's. A phone gets one line.
  $('#network-access').hidden = standalone || !network || remote;
  $('#network-link').value = remote ? '' : network?.url || '';
  $('#launch-note').hidden = remote;
  $('#remote-note').hidden = !remote || standalone;
  if (!standalone && !remote && network?.url) void drawLinkCode(network.url);
  $('#where').textContent = remote ? 'On your local network' : 'On this computer';
  $('#nav-brands').hidden = remote || standalone;
  renderComputerSummary();
  if(!refreshPaths)return;
  const fields = $('#path-fields'); fields.replaceChildren();
  for (const studio of snapshot.studios) {
    const field = element('div', '', 'field full');
    const label = element('label', studio.name, 'field-label'); label.htmlFor = `path-${studio.id}`;
    const input = element('input', '', 'input'); input.id = label.htmlFor; input.dataset.studio = studio.id;
    input.value = studio.configured_path; input.placeholder = studio.path || 'Absolute path to the studio installation';
    field.append(label, input); fields.append(field);
  }
  saveState();
}
// What the form holds, group by group, shaped as the studios config is.
function wantedValues() {
  const value = name => form.elements[name].value.trim() || null;
  const wanted = {};
  if (!setup || step === 0) {
    wanted.models = {schema: 1, agent: profileAgent, mode: form.elements['models.mode'].value, profiles: {}};
    for (const name of profileNames) wanted.models.profiles[name] = {selection: value(`models.${name}.selection`), model: value(`models.${name}.model`), effort: value(`models.${name}.effort`)};
    wanted.person = {name: value('person.name')};
    wanted.assistant = {agent: value('assistant.agent'), model: value('assistant.model'), effort: value('assistant.effort')};
  }
  if (!setup || step === 1) {
    const local = form.elements.storage.value === 'local';
    wanted.local = {root: value('local.root') || '~/Studios'};
    wanted.team = {repository: local ? null : value('team.repository'), branch: value('team.branch') || 'main'};
    if (!local && !wanted.team.repository) throw fieldProblem('team.repository', 'Give a repository address, or choose local Git.');
    wanted.share = value('share');
  }
  if (!setup || step === 2) {
    wanted.brand = Object.fromEntries(['repository', 'brand', 'variant', 'skill', 'brands'].map(key => [key, value(`brand.${key}`)]));
    if (!blogAlone()) {
      wanted.output = value('output');
      wanted.render = {previews: value('render.previews')};
    }
  }
  // Research sites and document graphics are kept in Shared settings, not in first-run setup.
  if (!setup) {
    wanted.graphics = {provider: value('graphics.provider'), model: value('graphics.model')};
    wanted.research = {sites: [...researchSites]};
  }
  return wanted;
}
// The groups as the form was last filled, after setup: a group nobody changed sends nothing,
// so the defaults the form fills in for a value the config lacks are never written unasked.
let shownWanted = null;
function rememberShown() {
  try { shownWanted = setup ? null : wantedValues(); } catch (error) { shownWanted = null; }
}
function changesForStep() {
  validateModelChoices();
  const wanted = wantedValues();
  for (const group of Object.keys(wanted)) {
    if (shownWanted && !setup && JSON.stringify(wanted[group]) === JSON.stringify(shownWanted[group])) delete wanted[group];
  }
  // Send just the leaves changed from what this form was shown. A group that was changed
  // sends every leaf that differs from the config, as before, so it stays complete.
  function changed(wanted, seen) {
    const result = {};
    for (const [key, value] of Object.entries(wanted)) {
      if (Array.isArray(value)) {
        if (JSON.stringify(value) !== JSON.stringify(seen?.[key] ?? [])) result[key] = value;
      } else if (value !== null && typeof value === 'object') {
        const inner = changed(value, seen?.[key]);
        if (Object.keys(inner).length) result[key] = inner;
      } else if (value !== (seen?.[key] ?? null)) result[key] = value;
    }
    return result;
  }
  const diff = changed(wanted, snapshot.shared);
  return diff;
}
// The installation folders, when one was changed on this form: every studio's, as the
// form now has them. Null when none changed.
function folderChanges() {
  if (setup || standalone) return null;
  const inputs = [...$('#path-fields').children].map(field => field.children[1]);
  const shown = Object.fromEntries((snapshot.studios || []).map(studio => [studio.id, studio.configured_path || '']));
  const now = Object.fromEntries(inputs.filter(Boolean).map(input => [input.dataset.studio, input.value.trim()]));
  return Object.keys(now).some(id => now[id] !== (shown[id] ?? '')) ? now : null;
}
const clock = () => new Date().toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
form.addEventListener('submit', async event => {
  event.preventDefault();
  const save = $('#save');
  if (isBusy(save)) return;
  const done = busy(save, setup && step === 2 ? 'Finishing…' : 'Saving…');
  clearProblem(); saveState(true);
  form.querySelectorAll('[aria-invalid="true"]').forEach(clearInvalid);
  try {
    const folders = folderChanges();
    const changes = changesForStep(); snapshot = await api('shared', {changes, seen: snapshot.shared});
    clearConflicts();
    // One save: the folders go after the shared settings, and a refusal says what was kept.
    if (folders) {
      try { snapshot = await api('paths', {paths: folders}); }
      catch (error) { fill(); renderHome(); markSaved(); inform(`Your shared settings were saved. The installation folders were not: ${error.message}`, true, false, error.where || view); return; }
    }
    if (setup && step < 2) { step++; rememberStep(); show('settings'); }
    else if (setup) { brandsSaved(snapshot.brands_saved); snapshot = await api('setup', {done: true, prepare: true}); if (standalone) return openNative(); setup = false; rememberStep(); fill(); renderHome(); markSaved(); show('home'); showNotices(); inform('Your studios are ready.'); }
    else { if (standalone) { await api('setup', {done: true}); markSaved(); return openNative(); } fill(); renderHome(); markSaved(clock());
      // The save bar already says Saved at…; a toast says only what still needs doing.
      const words = savedWords(); if (words !== 'Shared settings saved.') inform(words);
      brandsSaved(snapshot.brands_saved); void lookUpBrands(); }
  } catch (error) {
    if (error.field) markInvalid(error.field, error.message);
    else problem(error, Boolean(error.answer?.conflict));
  }
  finally { done(); save.textContent = saveWords(); saveState(); }
});
$('#back').addEventListener('click', () => { step--; rememberStep(); show('settings'); });
// Load newer settings, after a save someone else's change refused: the config is read again,
// the person's edits to values nobody else changed are kept, and each value both changed
// shows the two side by side. Save stays pending, and the next save sends the newer `seen`.
let conflictNotes = [];
function clearConflicts() {
  for (const {note, control} of conflictNotes) {
    note.remove();
    const described = (control.getAttribute?.('aria-describedby') || '').split(' ').filter(word => word && word !== note.id);
    if (described.length) control.setAttribute('aria-describedby', described.join(' ')); else control.removeAttribute?.('aria-describedby');
  }
  conflictNotes = [];
}
function applyControls(values) {
  for (const [name, value] of Object.entries(values)) if (form.elements[name]) form.elements[name].value = value;
  // Choices that depend on the assistant or a model are rebuilt with the wanted levels.
  efforts(values['assistant.effort'] ?? form.elements['assistant.effort'].value);
  for (const name of profileNames) {
    const effort = form.elements[`models.${name}.effort`], key = `models.${name}.effort`;
    if (effort) profileLevels(effort, values[key] ?? effort.value, form.elements[`models.${name}.model`]?.value);
  }
  for (const picker of modelPickers.values()) renderModelPicker(picker);
  storage(); profilesChanged(); saveState();
}
// How a value reads on the form: an option's words, or the text typed.
function shownValue(control, value) {
  if (Array.isArray(value)) return value.length ? value.map(siteShown).join(', ') : 'no sites';
  const options = control?.options ? [...control.options] : control?.length ? [...control] : [];
  const choice = options.find(item => item.value === value);
  const words = String((choice ? choice.text || choice.parentElement?.textContent : value) || '').trim();
  return words ? `“${words}”` : 'nothing';
}
function fieldLabel(name, control) {
  if (name === 'research') return 'Research sites';
  if (name === 'storage') return 'Workspace storage';
  const label = control?.id && (document.querySelector(`label[for="${control.id}"]`)
    || document.querySelector(`label[for="${control.id}-choice"]`));
  return label?.textContent?.replace(/\s*\(optional\)\s*$/, '').trim() || name;
}
// A control a person can be sent to: a radio group's chosen button, or the control itself.
function focusable(control) {
  if (control?.focus) return control;
  return control?.length ? [...control].find(item => item.checked) || control[0] : null;
}
// The form control a refused field names: person.name is the control person.name, a model
// profile's leaf is models.<profile>.<leaf>, and research.sites is the research list.
function fieldControlName(path) {
  const parts = String(path).split('.');
  if (parts[0] === 'research') return 'research';
  if (parts[0] === 'models' && parts[1] === 'profiles' && parts.length === 4) return `models.${parts[2]}.${parts[3]}`;
  return path === 'models.agent' ? null : path;
}
// `edited` is a value both sides changed: both are shown, and the person may take the saved
// one. Otherwise only the other side changed it, and the person's edits rest on it.
function showConflict({name, theirs, mine, edited = true}) {
  const control = name === 'research' ? $('#research-site-input') : form.elements[name];
  const anchor = name === 'storage' ? $('#remote-fields') : name === 'research' ? $('#research-site-table') : control;
  if (!control || !anchor) return;
  if (name === 'research') $('#research-more').open = true;
  else if (control.closest?.('details')) control.closest('details').open = true;
  const id = `conflict-${name.replaceAll('.', '-')}`, label = fieldLabel(name, control);
  const note = element('div', '', 'paper callout conflict-note'); note.id = id; note.dataset.kind = 'yours';
  if (!edited) {
    note.append(element('p', `Changed in another tab or studio from ${shownValue(control, mine)} to ${shownValue(control, theirs)}. Your edits that depend on it are kept: check them before you save.`));
  } else {
    note.append(element('p', `Saved in another tab or studio: ${shownValue(control, theirs)}. Yours: ${shownValue(control, mine)}. Save settings keeps yours.`));
    const bar = element('div', '', 'bar'), use = element('button', 'Use the saved value', 'button');
    use.type = 'button'; use.setAttribute('aria-label', `Use the saved value for ${label}`);
    use.addEventListener('click', () => {
      if (name === 'research') { researchSites = [...theirs]; renderSites(); } else applyControls({[name]: theirs});
      note.remove(); conflictNotes = conflictNotes.filter(held => held.note !== note);
      (focusable(control) || $('#save')).focus();
      saveState();
    });
    bar.append(use); note.append(bar);
  }
  (name === 'storage' ? anchor.before.bind(anchor) : anchor.after.bind(anchor))(note);
  const described = focusable(control);
  if (described) {
    const ids = (described.getAttribute('aria-describedby') || '').split(' ').filter(Boolean);
    described.setAttribute('aria-describedby', [id, ...ids].join(' '));
  }
  conflictNotes.push({note, control: described || control, label});
}
async function loadNewer() {
  const button = $('#problem-newer');
  if (isBusy(button)) return;
  const done = busy(button, 'Loading newer settings…');
  const base = JSON.parse(savedForm), mine = JSON.parse(formState());
  try {
    snapshot = await api('home');
    clearConflicts(); fill(); renderHome(); markSaved();
    const theirs = JSON.parse(savedForm), conflicts = [];
    const [was, now, held] = [base, mine, theirs].map(state => Object.fromEntries(state[0]));
    const kept = {};
    for (const [name, value] of Object.entries(now)) {
      if (value === was[name]) continue;   // not edited here: the newer value stands
      kept[name] = value;
      if (held[name] !== was[name] && held[name] !== value) conflicts.push({name, theirs: held[name], mine: value});
    }
    applyControls(kept);
    if (JSON.stringify(mine[1]) !== JSON.stringify(base[1])) {
      if (JSON.stringify(theirs[1]) !== JSON.stringify(base[1]) && JSON.stringify(theirs[1]) !== JSON.stringify(mine[1]))
        conflicts.push({name: 'research', theirs: theirs[1], mine: mine[1]});
      researchSites = [...mine[1]]; renderSites();
    }
    [...$('#path-fields').children].forEach((field, index) => {
      const input = field.children?.[1];
      if (input && mine[2][index] !== base[2][index]) input.value = mine[2][index];
    });
    if (mine[3] !== base[3]) { profileAgent = mine[3]; profilesChanged(); }
    // Each value the refusal named is shown too, even one the person did not edit here: a
    // model profile edit is refused when the assistant it was made for changed.
    const unseen = new Set();
    for (const field of conflictFields) {
      const name = fieldControlName(field);
      if (name === null) { unseen.add('Models and reasoning'); continue; }
      if (conflicts.some(conflict => conflict.name === name)) continue;
      const [before, after] = name === 'research' ? [base[1], theirs[1]] : [was[name], held[name]];
      if (JSON.stringify(before) !== JSON.stringify(after)) conflicts.push({name, theirs: after, mine: before, edited: false});
      else unseen.add(fieldLabel(name, name === 'research' ? null : form.elements[name]));
    }
    conflictFields = [];
    clearProblem(); saveState();
    conflicts.forEach(showConflict);
    const names = conflictNotes.map(held => held.label);
    for (const label of unseen) if (!names.includes(label)) names.push(label);
    if (names.length) {
      inform(`Newer settings loaded, and your other edits kept. Check ${names.join(' and ')}, then save.`);
      const first = focusable(conflictNotes[0]?.control);
      revealSetting(first);
      (first || $('#save')).focus();
    } else {
      inform(unsaved() ? 'Newer settings loaded, and your edits kept. Save when you are ready.' : 'Newer settings loaded.');
      $('#save').focus();
    }
  } catch (error) {
    // The refusal's fields are kept for the next try.
    inform(error.message, true, true, error.where || view);
  }
  finally { done(); }
}
$('#problem-newer').addEventListener('click', () => void loadNewer());
// The Brand card in one pass: the installed brands are looked up when the card is shown and
// after a save, and offered in the Default brand and variant fields; the saved brands folder
// says what it holds. Only a Git address waits for Get brands, the one action that fetches.
let brandLook = 0, brandFound = null, brandStore = null, brandReplaced = '';
const brandCount = names => `${names.length} brand${names.length === 1 ? '' : 's'}${names.length ? ` (${names.join(', ')})` : ''}`;
// What a brands folder holds, as the lookup said it: its brand ids, or over the network a count.
const brandsHeld = store => store.brands ? brandCount(store.brands) : `${store.count} brand${store.count === 1 ? '' : 's'}`;
const heldNone = store => store.brands ? !store.brands.length : !store.count;
// A folder's path, when this computer's paths were given; a phone is told none.
const brandWhere = (store, words) => store.folder ? `${words} ${store.folder}` : '';
const gitAddress = text => /^(https?:\/\/|ssh:\/\/|[\w.-]+@[\w.-]+:)/.test(text || '');
let brandLookupSkill = '';
function installedBrands() {
  return (brandFound?.skills || []).flatMap(skill => (skill.brands || []).map(brand => ({skill, brand})));
}
// Whether the lookup named each skill's folder: on this computer it does; a phone is told none.
const placed = () => (brandFound?.skills || []).every(skill => typeof skill.path === 'string');
async function lookUpBrands() {
  const asked = ++brandLook;
  const skill = (snapshot?.shared?.brand?.skill || '').trim();
  $('#brand-catalog-status').textContent = 'Looking up installed brands… This installs nothing.';
  if (!brandStore) $('#brand-brands-status').textContent = 'Looking at the brands folder…';
  try {
    const found = await api('brands', {skill: skill || null});
    if (asked !== brandLook) return;
    brandFound = found; brandStore = found.store || null; brandLookupSkill = skill;
  } catch (error) {
    if (asked !== brandLook) return;
    // Neither lookup answered: say so in both places, and keep Get brands for a saved address.
    brandFound = {skills: [], problem: `${error.message} You can still enter a brand ID.`};
    brandStore = {state: 'unknown', said: `The brands folder could not be looked at: ${error.message}`};
    brandLookupSkill = skill;
  }
  renderBrandChoices(); renderBrandStore();
}
function renderBrandChoices() {
  const list = $('#brand-brand-list'); list.replaceChildren();
  const found = installedBrands(), many = (brandFound?.skills || []).length > 1;
  for (const {skill, brand} of found) {
    const option = element('option'); option.value = brand.brand;
    option.label = many ? `${brand.name} · ${skill.name}` : brand.name; list.append(option);
  }
  renderVariants(); renderBrandFrom();
  const status = $('#brand-catalog-status');
  if (!brandFound) return;
  if (!found.length) { status.textContent = brandFound.problem || 'No installed brands were found. You can still enter a brand ID.'; return; }
  const typed = form.elements['brand.brand'].value.trim();
  const missing = typed && !found.some(item => item.brand.brand === typed);
  // A phone is told no skill folders, so a brand only another installed skill offers is
  // chosen with that skill on the computer.
  const offers = brandOffers(), elsewhere = !placed() && !brandLookupSkill && offers.length
    && !offers.some(item => item.skill === brandFound.skills[0]);
  status.textContent = `${found.length === 1 ? 'One installed brand' : `${found.length} installed brands`}: ${found.map(item => item.brand.name).join(', ')}. Choose one below, then save.`
    + (missing ? ` ${typed} is not among them, so the studios cannot use it until it is installed.` : '')
    + (elsewhere ? ` ${offers[0].brand.name} comes from another installed brand skill, which is chosen on the computer Marketing Studio runs on.` : '');
}
// The installed skills that offer the brand typed, and the one the form names now.
function brandOffers() {
  const typed = form.elements['brand.brand'].value.trim();
  return installedBrands().filter(item => item.brand.brand === typed);
}
function brandMatch() {
  const offers = brandOffers(), skill = form.elements['brand.skill'].value.trim();
  return offers.find(item => item.skill.path === skill) || offers[0] || null;
}
// The variants of the brand chosen, offered for Default variant.
function renderVariants() {
  const match = brandMatch();
  const list = $('#brand-variant-list'); list.replaceChildren();
  for (const variant of match?.brand.variants || []) { const option = element('option'); option.value = variant; list.append(option); }
  const variants = match?.brand.variants || [];
  $('#brand-variant-hint').textContent = variants.length
    ? `${match.brand.name} offers ${variants.join(', ')}. Leave blank to use ${variants[0]}.`
    : 'Such as light or dark. Leave blank to use the brand’s first variant.';
}
// When more than one installed skill offers the brand, the person says which.
function renderBrandFrom() {
  const offers = brandOffers(), field = $('#brand-from-field'), select = $('#brand-from');
  field.hidden = offers.length < 2 || !placed();
  if (field.hidden) return;
  select.replaceChildren(...offers.map(item => new Option(item.skill.name, item.skill.path)));
  select.value = brandMatch().skill.path;
}
// A brand's skill, as Shared settings keep it: empty when the skill the studios find by
// themselves offers it, else that skill's folder. A lookup made through a saved folder lists
// only that skill's brands, so the folder stays as it is.
function useBrandSkill(match) {
  if (!match || brandLookupSkill || !placed()) return;
  const skill = form.elements['brand.skill'];
  const wanted = match.skill === brandFound.skills[0] ? '' : match.skill.path;
  if (skill.value.trim() !== wanted) { skill.value = wanted; if (wanted) $('#brand-more').open = true; }
}
// A brand chosen from the list: its variants are offered, a variant it does not have is
// cleared, and the brand skill folder always agrees with the skill that offers it.
function brandChosen() {
  const offers = brandOffers();
  const match = offers.find(item => item.skill === brandFound.skills[0]) || offers[0] || null;
  if (match) {
    const variant = form.elements['brand.variant'];
    if (variant.value.trim() && match.brand.variants?.length && !match.brand.variants.includes(variant.value.trim())) variant.value = '';
    useBrandSkill(match);
  }
  renderBrandChoices(); saveState();
}
$('#brand-from').addEventListener('change', () => {
  useBrandSkill(brandOffers().find(item => item.skill.path === $('#brand-from').value));
  renderVariants(); saveState();
});
form.elements['brand.brand'].addEventListener('change', brandChosen);
form.elements['brand.brand'].addEventListener('input', () => { renderVariants(); renderBrandFrom(); });
form.elements['brand.brands'].addEventListener('input', () => renderBrandStore());
// What the saved brands folder holds, and whether Harness Brand reads it.
function renderBrandStore() {
  const status = $('#brand-brands-status'), bar = $('#get-brands-bar'), button = $('#get-brands');
  bar.hidden = true;
  const store = brandStore;
  if (!store) return;
  const typed = form.elements['brand.brands'].value.trim(), saved = (snapshot?.shared?.brand?.brands || '').trim();
  if (typed !== saved) {
    status.textContent = typed ? 'Save settings to use this brands folder. A folder on this computer is read as you save; a Git address is fetched after it.'
      : 'Save settings to use the brands folder Harness Brand already reads.';
    return;
  }
  const offer = words => { if (!isBusy(button)) button.textContent = words; bar.hidden = false; };
  if (store.state === 'none') status.textContent = store.said;
  else if (store.state === 'unknown') {
    status.textContent = store.said;
    // The address is saved: fetching it does not need the look that failed.
    if (gitAddress(saved)) { status.textContent += ` Get brands copies ${saved} to this computer.`; offer('Get brands'); }
  } else if (store.state === 'following') status.textContent = store.exists
    ? `Harness Brand reads ${brandsHeld(store)}${brandWhere(store, ' from')}.`
    : `Harness Brand reads its brands from ${store.folder || 'a folder'} that is not there yet.`;
  else if (store.state === 'local') {
    const at = store.folder || 'The brands folder';
    if (!store.exists) status.textContent = `There is no folder at ${store.folder || 'the saved place'} yet. Brands can make the first brand in it.`;
    else if (heldNone(store)) status.textContent = `${at} holds no brands yet. Make one under Brands, or choose another folder.`;
    else if (store.read) status.textContent = `Harness Brand reads ${brandsHeld(store)}${brandWhere(store, ' from')}.`;
    else { status.textContent = `${at} holds ${brandsHeld(store)}, but Harness Brand reads another folder. Use this folder to change that.`; offer('Use this folder'); }
  } else if (!store.fetched) {
    status.textContent = `The brands have not been fetched yet. Get brands copies ${store.address || saved} to this computer.`; offer('Get brands');
  } else {
    status.textContent = `${brandsHeld(store)} copied from ${store.address || saved}${brandWhere(store, ' to')}.${store.read ? '' : ' Harness Brand reads another folder until you get them again.'}`;
    offer(store.read ? 'Update brands' : 'Get brands');
  }
  // Which folder Harness Brand read before this page moved it, said once beside the folder.
  if (brandReplaced && store.read) status.textContent += ` Until now Harness Brand read ${brandReplaced}.`;
}
// A brands folder on this computer saved just now: Harness Brand reads it from now on.
function brandsSaved(done) {
  if (!done) return;
  if (done.problem) inform(`Your settings were saved, but Harness Brand was not told to read the brands folder: ${done.problem}`, true);
  else { brandReplaced = done.replaced || ''; inform(`Harness Brand reads ${brandCount(done.brands)} from this folder from now on.`); }
}
$('#get-brands').addEventListener('click', async () => {
  const button = $('#get-brands'), status = $('#brand-brands-status');
  if (isBusy(button)) return;
  const saved = (snapshot?.shared?.brand?.brands || '').trim();
  const remote = brandStore?.state === 'remote' || (brandStore?.state === 'unknown' && gitAddress(saved));
  const done = busy(button, remote ? 'Getting brands…' : 'Using this folder…');
  status.textContent = remote ? `Copying the brands from ${brandStore?.address || saved} to this computer. This can take a minute; your form is kept.` : 'Telling Harness Brand to read this folder…';
  try {
    const got = await api('brands-repository', {});
    const how = {cloned: 'Copied', updated: 'Updated', used: 'Using'}[got.action] || 'Using';
    brandReplaced = got.replaced || '';
    inform(`${how} ${brandCount(got.brands)}. Harness Brand reads them from this folder from now on.`);
    done(); await lookUpBrands();
  } catch (error) { done(); status.textContent = `${error.message} Your form is kept.`; $('#get-brands-bar').hidden = false; }
});
form.elements['assistant.agent'].addEventListener('change', () => { efforts(''); form.elements['assistant.model'].value = ''; for (const name of profileNames) { const select = form.elements[`models.${name}.effort`]; profileLevels(select, select.value); } for (const picker of modelPickers.values()) renderModelPicker(picker); profilesChanged(); if ($('#models-more').open) loadModels(); });
form.querySelectorAll('[name="storage"]').forEach(input => input.addEventListener('change', storage));
document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => show(button.dataset.view)));
$('#home-link').addEventListener('click', event => { event.preventDefault(); show('home'); });
$('#back-to-studio').addEventListener('click', () => openNative());
function renderComputer(look) {
  const list = $('#computer-results'); list.replaceChildren();
  for (const item of look.items) {
    const kind = item.ready ? 'done' : item.optional ? 'none' : 'review';
    const row = element('li', '', 'computer-item'), top = element('div', '', 'computer-top');
    top.append(element('p', item.name, 'row-title'), stateLine(kind, item.ready ? 'Available' : item.optional ? 'Optional' : 'Needs setup'));
    row.append(top, element('p', item.detail, 'facts')); list.append(row);
  }
}
// A look at this computer: local commands and Git settings only. Nothing signs in or installs.
// Pressed in the toolbar, focus stays on Check computer; started from another screen, it
// moves to the results once they are listed.
async function checkComputer(toResults = false) {
  const button = $('#check');
  if (isBusy(button)) return;
  const done = busy(button, 'Checking…');
  if (problemView === 'computer') clearProblem();
  try {
    const result = await api('computer', {}); snapshot.computer = result.computer;
    renderComputer(result.computer); renderComputerSummary();
    $('#announce').textContent = `Check finished. ${$('#computer-summary').textContent}`;
    if (toResults && view === 'computer') $('#computer-results-heading').focus();
  } catch (error) { problem(error); } finally { done(); }
}
$('#check').addEventListener('click', () => void checkComputer());

// The private link as a QR code, drawn on this computer from qr.js, which is loaded only here.
let drawnLink = '';
// A script this page loads when first needed: each one is asked for once, and every caller
// waits on the same load. One that failed to load may be asked for again (#564).
const kitLoads = new Map();
function kitScript(src, ready, failure) {
  if (ready()) return Promise.resolve();
  if (!kitLoads.has(src)) kitLoads.set(src, new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    script.onload = () => resolve();
    script.onerror = () => { kitLoads.delete(src); script.remove(); reject(new Error(failure)); };
    document.head.append(script);
  }));
  return kitLoads.get(src);
}
function codeKit() { return kitScript('/qr.js', () => window.StudioQR, 'qr.js'); }
async function drawLinkCode(link) {
  if (link === drawnLink) return;
  drawnLink = link;
  try {
    await codeKit();
    if (link !== drawnLink) return;
    const image = window.StudioQR.svg(link, 'QR code for the private session link above. Scan it with your phone’s camera to open Marketing Studio there.');
    $('#network-qr-code').replaceChildren(...(image ? [image] : []));
    $('#network-qr').hidden = !image;
  } catch (failure) {
    // Copy link still works; the code is a convenience.
    $('#network-qr').hidden = true; drawnLink = '';
  }
}
$('#copy-network').addEventListener('click', async () => {
  const input = $('#network-link');
  try { await navigator.clipboard.writeText(input.value); inform('Private link copied. Open it on your phone.'); }
  catch (error) { input.focus(); input.select(); input.setSelectionRange(0, input.value.length); inform('Select and copy the private link, then open it on your phone.'); }
});
function openNative() {
  const samePage = location.pathname === '/' && !location.search;
  location.replace('/#' + (product === 'Blog Studio' ? token : 'token=' + token));
  // Setup can be served at the native root. A fragment change alone keeps its DOM.
  if (samePage) location.reload();
}
// The Brands screen, from brands.js, which only Marketing Studio serves and loads when it is
// opened: a front for Harness Brand's pack commands and the assistant. It is not offered over
// the network: the sources, the assistant and the repository are on the computer.
function brandsKit() { return kitScript('/brands.js', () => window.StudioBrands, 'The Brands page could not be loaded. Reload this page.'); }
// A file the Brands screen shows or downloads: a picture (brand-file) or a brand's document
// template (brand-document), as a URL for this page.
async function brandFile(body, route = 'brand-file') {
  const response = await fetch(`/api/${route}`, {method: 'POST', headers: {[tokenHeader]: token, 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || (route === 'brand-file' ? 'The picture could not be shown.' : 'The file could not be downloaded.'));
  return URL.createObjectURL(await response.blob());
}
async function openBrands() {
  if (standalone) return;
  try {
    await brandsKit();
    window.StudioBrands.open({api, element, stateLine, busy, isBusy, inform, problem, clearProblem,
                              file: brandFile, here: () => view === 'brands',
                              agent: () => runtimeName(snapshot?.shared?.assistant?.agent || snapshot?.assistant_default)});
  } catch (error) { problem(error); }
}
const runtimeName = agent => ({codex: 'Codex', claude: 'Claude Code'})[agent] || 'your assistant';
// The Document Library screen: the list first, Add documents as the toolbar's one filled
// action, and Add existing work beside the lede. It selects nothing for a project; each
// studio's Add from library does that for its own work.
let libraryCatalog = null;
function libraryKit() { return kitScript('/library.js', () => window.StudioLibrary, 'The library page could not be loaded. Reload this page.'); }
// Add existing work is a one-time step: prominent until something has been added from a
// studio's workspace, then a quiet button.
function libraryIntake(answer) {
  if (!answer) return;
  const imported = Boolean(answer.imported);
  $('#library-existing-open').className = imported ? 'button button-quiet' : 'button';
  $('#library-existing-hint').hidden = imported;
  if (answer.location) $('#library-where').textContent = `Kept in ${answer.location} on this computer.`;
}
// Keep only the two most recent approved exports in this tab. A download still
// verifies the file afresh. Neither catalog searches nor row rendering fetch art.
const visualCache = new Map();
async function previewArtwork(row, image) {
  const key = row.id + '/' + row.revision;
  let pending = visualCache.get(key);
  visualCache.delete(key);
  if (!pending) {
    pending = api('library-download', {id: row.id, revision: row.revision, format: 'png'}).then(found => {
      if (found.media !== 'image/png') throw new Error('Missing PNG');
      return new Blob([Uint8Array.from(atob(found.content), c => c.charCodeAt(0))], {type: 'image/png'});
    });
  }
  visualCache.set(key, pending);
  if (visualCache.size > 2) visualCache.delete(visualCache.keys().next().value);
  try {
    const blob = await pending;
    if (!image.isConnected) return;
    const url = URL.createObjectURL(blob);
    const release = () => URL.revokeObjectURL(url);
    image.addEventListener('load', release, {once: true});
    image.addEventListener('error', release, {once: true});
    image.src = url;
  } catch (error) {
    if (visualCache.get(key) === pending) visualCache.delete(key);
    throw error;
  }
}

async function openLibrary() {
  if (standalone) return;
  try {
    await libraryKit();
    if (!libraryCatalog) {
      libraryCatalog = new window.StudioLibrary.Catalog({
        studio: 'marketing',
        manage: true,      // Remove from library, Show hidden and Restore
        said: message => inform(message),
        post: (route, body) => api(route, body),
        visual: previewArtwork,
        download: async (row, format) => {
          try {
            const found = await api('library-download', {id: row.id, revision: row.revision, format});
            const bytes = Uint8Array.from(atob(found.content), c => c.charCodeAt(0));
            const link = document.createElement('a');
            // Download the original bytes even if the preview is cached.
            link.href = URL.createObjectURL(new Blob([bytes], {type: found.media}));
            link.download = found.name; document.body.append(link); link.click(); link.remove();
            setTimeout(() => URL.revokeObjectURL(link.href), 1000);
          } catch (error) { problem(error); }
        },
        // Continue in another studio: the installed studios, each opened as its card opens it.
        continueIn: {studios: continueStudios, open: continueInStudio},
      }, {onChange: () => libraryIntake(libraryCatalog && libraryCatalog.answer)});
      $('#library-catalog').replaceChildren(libraryCatalog.node);
    } else void libraryCatalog.load();
    if (continueWanted) {
      const {id, revision} = continueWanted;
      continueWanted = null;
      await libraryCatalog.continueWith(id, revision);
    }
  } catch (error) { problem(error); }
}
// The studios Continue in another studio offers: every installed one, ready when its card
// says it can open, else with what its card says it needs.
function continueStudios() {
  return (snapshot?.studios || []).filter(studio => studio.installed).map(studio => {
    const ready = studioReadiness(studio);
    const can = ready.state === 'done';
    return {id: studio.id, name: studio.name, ready: can, label: can ? '' : ready.label, note: can ? '' : ready.detail};
  });
}
// Opens a studio with a library document, as Open on its card does: in its own named tab on
// a desktop, in this tab on a phone. The tab is reserved during the click so a popup blocker
// does not lose it; the link names the document only by the id and revision the server checked.
async function continueInStudio(doc, studio) {
  const sameTab = inThisTab(query => window.matchMedia(query).matches);
  const tab = sameTab ? null : window.open('about:blank', `marketing-${studio.id}`);
  try {
    const result = await api('open', {studio: studio.id, library: {id: doc.id, revision: doc.revision}});
    if (sameTab) { location.href = withHome(result.link, true); return; }
    if (tab) { tab.location.href = withHome(result.link); return; }
    const link = element('a', `Open ${studio.name}`); link.href = withHome(result.link); link.target = `marketing-${studio.id}`;
    const message = $('#message'); message.replaceChildren(document.createTextNode('Your browser blocked the new tab. '), link); message.hidden = false;
    link.focus();
  } catch (error) {
    if (tab && tab.location.href === 'about:blank') tab.close();
    throw error;
  }
}
// The Library's two sheets. Escape and Close return focus to what opened them; neither
// closes while its work is landing.
const librarySheets = {busy: false};
function openLibrarySheet(dialog, opener, first) {
  dialog.returnTo = opener;
  dialog.showModal();
  if (first) first.focus();
}
function closeLibrarySheet(dialog) { if (!librarySheets.busy) dialog.close(); }
for (const dialog of [$('#library-add-sheet'), $('#library-existing')]) {
  dialog.addEventListener('cancel', event => { if (librarySheets.busy) event.preventDefault(); });
  dialog.addEventListener('close', () => {
    if (dialog.id === 'library-add-sheet') { libraryRetryFiles = null; libraryBatch.clear(); $('#library-files').value = ''; }
    const back = dialog.returnTo;
    if (back && document.body.contains(back) && !back.hidden) back.focus();
  });
}
$('#library-existing-open').addEventListener('click', () => {
  $('#library-existing-result').replaceChildren();
  const foot = $('#library-existing-foot'); if (foot) { foot.replaceChildren(); foot.hidden = true; }
  openLibrarySheet($('#library-existing'), $('#library-existing-open'), $('#library-existing-preview'));
});
$('#library-existing-close').addEventListener('click', () => closeLibrarySheet($('#library-existing')));
// Add existing work to library: a preview of what the studios' remembered workspaces hold,
// then an import only when it is confirmed. The confirm carries the preview's signature, so
// it adds exactly what was shown or refuses when the workspaces changed since.
function existingRow(title, lines, tagText) {
  const item = element('li', '', 'library-row');
  const text = element('div', '', 'library-row-text');
  text.append(element('span', title, 'row-title'));
  for (const [line, kind] of lines) if (line) text.append(element('span', line, kind || 'quiet'));
  item.append(text);
  if (tagText) item.append(element('span', tagText, 'tag'));
  return item;
}
function showExisting(found) {
  const box = $('#library-existing-result');
  const places = element('ul', '', 'library-list');
  places.setAttribute('aria-label', 'Workspaces looked at');
  for (const place of found.workspaces) {
    places.append(existingRow(place.label, [[place.summary], [place.shown ? `Workspace: ${place.shown}` : ''],
      ...place.gaps.map(gap => [gap])]));
  }
  // Said to a screen reader as the confirm's result is: what the preview found.
  const said = element('p', found.adding ? `${found.adding === 1 ? '1 item' : `${found.adding} items`} can be added. Nothing is added until you confirm.`
    : found.total ? 'Everything found is already in the library.' : 'No existing work was found to add.', 'quiet');
  said.setAttribute('role', 'status');
  said.tabIndex = -1; said.id = 'library-existing-said';
  const parts = [said, element('h3', 'Workspaces', 'card-subtitle'), places];
  if (found.total) {
    const counts = [found.new && `${found.new} new`, found.changed && `${found.changed} with a newer revision`,
      found.kept && `${found.kept} already in the library`].filter(Boolean).join(', ');
    parts.push(element('h3', `${found.total === 1 ? '1 item' : `${found.total} items`} found: ${counts}`, 'card-subtitle'));
    const items = element('ul', '', 'library-list');
    items.setAttribute('aria-label', 'Existing work found');
    for (const item of found.items) {
      const meta = [item.kind_label, item.studio_label, item.note, item.format_labels.join(', ')].filter(Boolean).join(' · ');
      items.append(existingRow(item.title, [[meta], ...item.gaps.map(gap => [gap])], item.state_label));
    }
    parts.push(items);
    if (found.total > found.items.length) parts.push(element('p', `${found.total - found.items.length} more are not listed here; adding includes them.`, 'quiet'));
  }
  const foot = $('#library-existing-foot');
  const bar = element('div', '', 'bar');
  if (found.adding) {
    const go = element('button', found.adding === 1 ? 'Add 1 to library' : `Add ${found.adding} to library`, 'button button-filled');
    go.type = 'button'; go.id = 'library-existing-add';
    go.addEventListener('click', () => adoptExisting(found.signature, go));
    bar.append(go);
  }
  const cancel = element('button', found.adding ? 'Cancel' : 'Close', 'button button-quiet');
  cancel.type = 'button';
  cancel.addEventListener('click', () => { box.replaceChildren(); if (foot) { foot.replaceChildren(); foot.hidden = true; } $('#library-existing-preview').focus(); });
  bar.append(cancel);
  parts.push(element('p', 'Adding keeps a local copy in the Document Library. Nothing is shared with your team or changed in a studio.', 'field-hint quiet'));
  box.replaceChildren(...parts);
  if (foot) { foot.replaceChildren(bar); foot.hidden = false; } else box.append(bar);
}
async function adoptExisting(signature, button) {
  const box = $('#library-existing-result'), foot = $('#library-existing-foot');
  if (librarySheets.busy || isBusy(button)) return;
  const finish = busy(button, 'Adding…'); librarySheets.busy = true;
  try {
    const done = await api('library-adopt', {signature});
    const said = [done.added && `${done.added} added`, done.revised && `${done.revised} with a new revision`,
      done.unchanged && `${done.unchanged} already there`].filter(Boolean).join(', ') || 'Nothing to add';
    const parts = [element('p', `${said}.`, '')];
    parts[0].setAttribute('role', 'status');
    for (const failed of done.failed) parts.push(element('p', `${failed.title}: ${failed.problem}`, 'problem'));
    if (done.failed.length) parts.push(element('p', 'Preview again to try those once more; what was added is not added twice.', 'quiet'));
    box.replaceChildren(...parts);
    if (foot) { foot.replaceChildren(); foot.hidden = true; }
    inform(done.failed.length ? 'Some existing work could not be added.' : 'Existing work was added to the library.');
    if (libraryCatalog) void libraryCatalog.load();
    $('#library-existing-preview').focus();
  } catch (error) {
    const problem = element('p', error.message, 'problem');
    problem.setAttribute('role', 'alert');
    box.prepend(problem);
    finish();
  } finally { librarySheets.busy = false; }
}
// The button stays focusable while the preview loads, so focus moves to what it found.
$('#library-existing-preview').addEventListener('click', async () => {
  const button = $('#library-existing-preview');
  if (isBusy(button)) return;
  const finish = busy(button, 'Checking…');
  try { showExisting(await api('library-existing', {})); }
  catch (error) {
    const foot = $('#library-existing-foot'); if (foot) { foot.replaceChildren(); foot.hidden = true; }
    const problem = element('p', error.message, 'problem');
    problem.setAttribute('role', 'alert'); problem.tabIndex = -1; problem.id = 'library-existing-said';
    $('#library-existing-result').replaceChildren(problem);
  }
  finally { finish(); }
  const result = $('#library-existing-said');
  if (result) result.focus();
});
// Add documents: each file is added on its own and reported by name, and a refusal never
// stops the rest. A file keeps its operation ID for as long as this page is open, so a retry
// (or choosing it again) is the same upload and never keeps it twice; what was added leaves
// the selection, so Add to library again tries only what was refused. libraryKept only
// words the answer: the server decides every time.
const libraryOperations = new Map(), libraryKept = new Map();
const fileKey = file => [file.name, file.size, file.lastModified].join('|');
function operationId(file) {
  const key = fileKey(file);
  if (!libraryOperations.has(key)) {
    const bytes = new Uint8Array(16); crypto.getRandomValues(bytes);
    libraryOperations.set(key, [...bytes].map(b => b.toString(16).padStart(2, '0')).join(''));
  }
  return libraryOperations.get(key);
}
async function uploadOne(file) {
  if (file.size > 8_000_000) return {state: 'refused', detail: 'It is larger than 8 MB, the most one document can be.'};
  // The server is always asked, even for a file added from this page before: it says when
  // the file is already there, shows again one removed since, and repairs one whose kept
  // files changed. The same operation ID keeps a retry from adding it twice.
  const key = fileKey(file), before = libraryKept.has(key);
  try {
    const bytes = new Uint8Array(await file.arrayBuffer()); let binary = '';
    for (let i = 0; i < bytes.length; i += 8192) binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
    const found = await api('library-upload', {operation: operationId(file), name: file.name, content: btoa(binary)});
    const kept = found.document;
    libraryKept.set(key, kept.title);
    $('#library-where').textContent = `Kept in ${found.location} on this computer.`;
    if (kept.restored) return {state: 'added', detail: `Shown again as “${kept.title}”: it had been removed from the library.`};
    if (kept.repaired) return {state: 'added', detail: `Kept again as “${kept.title}”: the library’s earlier copy had changed or gone missing.`};
    if (kept.already || before) return {state: 'already', detail: `Already in the library as “${kept.title}”, so it was not added again.`};
    // A file kept with no text to read was added as asked: its note is not a "but".
    if (kept.state === 'kept') return {state: 'added', detail: `Added as “${kept.title}”. ${kept.problem}`};
    return {state: 'added', detail: kept.readable ? `Added as “${kept.title}”.` : `Added as “${kept.title}”, but ${kept.problem}`};
  } catch (error) { return {state: 'refused', detail: error.message}; }
}
$('#library-add-open').addEventListener('click', () => {
  libraryRetryFiles = null; libraryBatch.clear(); $('#library-files').value = '';
  $('#library-add-results').replaceChildren();
  $('#library-add-cancel').textContent = 'Cancel';
  openLibrarySheet($('#library-add-sheet'), $('#library-add-open'), $('#library-files'));
});
for (const id of ['#library-add-close', '#library-add-cancel']) $(id).addEventListener('click', () => closeLibrarySheet($('#library-add-sheet')));
const libraryBatch = new Map();
let libraryRetryFiles = null;
$('#library-files').addEventListener('change', () => { libraryRetryFiles = null; libraryBatch.clear(); });
$('#library-add').addEventListener('click', async () => {
  const input = $('#library-files'), box = $('#library-add-results'), button = $('#library-add');
  const files = libraryRetryFiles || [...input.files];
  if (librarySheets.busy || isBusy(button)) return;
  if (!files.length) {
    const said = element('p','Choose one or more files first.','problem');said.setAttribute('role','alert');
    box.replaceChildren(said);input.focus();return;
  }
  for(const file of files){operationId(file);libraryBatch.set(fileKey(file),{file,state:'queued',detail:'Waiting to be added.'});}
  const said = element('p','','');said.setAttribute('role','status');said.setAttribute('aria-live','polite');said.tabIndex=-1;
  const notice = element('p','Keep this page open while files are being added. Completed files are kept immediately. Stop after this file leaves queued files ready to retry. Close is available when this batch finishes.','quiet field-hint');
  const list = element('ul','','library-list');list.setAttribute('aria-label','Files');
  let stopRemaining=false;
  const stop=element('button','Stop after this file','button button-quiet');stop.type='button';
  stop.addEventListener('click',()=>{if(isBusy(stop))return;stopRemaining=true;busy(stop,'Finishing the current file…');});
  box.replaceChildren(said,notice,stop,list);
  const draw = () => list.replaceChildren(...[...libraryBatch.values()].map(one => existingRow(one.file.name,
    [[one.detail,one.state === 'refused' ? 'problem' : 'quiet']],
    ({queued:'Queued',reading:'Reading',added:'Added',already:'Already there',refused:'Not added'})[one.state])));
  const closures = ['#library-add-close','#library-add-cancel'].map(id => $(id));
  librarySheets.busy=true;const finishAdd = busy(button,'Adding…');input.disabled=true;
  for(const control of closures)control.disabled=true;
  let completed=0;
  try {
    for(const file of files){
      if(stopRemaining){libraryBatch.set(fileKey(file),{file,state:'refused',detail:'Not added: the batch was stopped before this file started.'});draw();continue;}
      libraryBatch.set(fileKey(file),{file,state:'reading',detail:'Reading this file…'});
      said.textContent=`${completed} of ${files.length} processed. Reading ${file.name}.`;draw();
      const outcome = await uploadOne(file);
      libraryBatch.set(fileKey(file),{file,...outcome});completed++;
      said.textContent=`${completed} of ${files.length} processed.`;draw();
    }
  } finally {
    librarySheets.busy=false;finishAdd();input.disabled=false;
    for(const control of closures)control.disabled=false;
    stop.remove();
  }
  const outcomes=[...libraryBatch.values()],refused=outcomes.filter(one => one.state === 'refused');
  libraryRetryFiles=refused.map(one => one.file);
  try {const left=new DataTransfer();for(const one of refused)left.items.add(one.file);input.files=left.files;}
  catch(_){if(!refused.length)input.value='';}
  const count=state => outcomes.filter(one => one.state === state).length;
  const added=count('added'),already=count('already');
  said.textContent=[added && `${added} added`,already && `${already} already in the library`,refused.length && `${refused.length} not added`].filter(Boolean).join(', ')+'.';
  notice.textContent=refused.length ? 'Only files not added will be retried with the same operation identity. Successful files stay in this list and in the library. Choose files to begin another batch.' : 'All files were processed. Added files are kept in the library. Choose files to begin another batch.';
  if(added || already)$('#library-add-cancel').textContent='Done';
  said.focus();
  if(added)inform(added === 1 ? 'Added 1 document to the library.' : `Added ${added} documents to the library.`);
  if(libraryCatalog)void libraryCatalog.load();
});
modelPicker(form.elements['assistant.model'], 'Shared model');
$('#refresh-models').addEventListener('click', () => { if (!isBusy($('#refresh-models'))) loadModels(true); });
(async () => {
  try {
    if (!token) { $('#loading').hidden = true; inform(`This page needs its private link. Run ${standalone ? 'the studio command' : 'marketing-studio'} in your terminal to open it again.`, true); return; }
    snapshot = await api('home'); setup = !snapshot.setup.done; step = setup ? resumeStep(snapshot.shared) : 0; rememberStep(); fill(); renderHome(); markSaved(); show(firstView()); if (snapshot.shared_problem) inform(snapshot.shared_problem, true);
    const part = setup ? '' : launchPart(launchOptions, [...document.querySelectorAll('[data-part]')].map(button => button.dataset.part));
    if (part) { if (view !== 'settings') show('settings'); goToPart(part); }
  }
  catch (error) { $('#loading').hidden = true; problem(error); }
})();

// Local inventory only: never launches studios, reads credentials or starts providers.
if(!standalone){
  setInterval(refreshHomeStatus,5000);
  window.addEventListener('focus',refreshHomeStatus);
  window.addEventListener('pageshow',refreshHomeStatus);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)void refreshHomeStatus();});
}
