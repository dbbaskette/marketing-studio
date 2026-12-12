/* What an assistant is doing while it works, and a project's Activity log (#294).
 * Shared by every studio that runs assistant jobs. Plain browser JavaScript: no framework,
 * no build step, no request of its own; the studio passes in how to read what it needs.
 *
 *   StudioActivity.live(workers, {load})   the running jobs: label, start, "Now:" and Show
 *                                          activity, or null when none runs
 *   StudioActivity.update(holder, workers, {load})   the same, drawn into `holder` again,
 *                                          keeping the focus, what is open and its scroll
 *   StudioActivity.logCard({key, load, entry})       the Activity log, a card that reads the
 *                                          log when it is opened, and each job's lines when
 *                                          that job is opened
 *
 * A worker is {id, label, started_at, now: {at, text}, count}, as the page polls it
 * (studio_core.activity_log.live): never its lines. While a job's Show activity is open,
 * `load(id, since)` is asked for the lines from the `since`th on ({lines, count, start}); the
 * lines already had are kept here, so each new line is fetched once and the list, its scroll
 * and what was read stay as they were when the page draws it again. A worker may instead
 * carry its `lines` (each {at, text} or a plain string), which are shown as they are.
 * `load.scope`, when the studio sets it, names the project the jobs belong to: a job's kept
 * lines are its project's, its id's and its start's, so another try of the same step, or the
 * same step of another project, starts afresh. Jobs no longer drawn are let go.
 * Every disclosure is a native <details> with a data-key, and stays open when the page draws
 * it again, whether or not the page keeps open disclosures itself. */
'use strict';
const StudioActivity = (() => {
  const make = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  };
  const add = (n, ...children) => { n.append(...children.filter((c) => c != null)); return n; };
  const array = (value) => Array.isArray(value) ? value : [];
  // What this page remembers is bounded (#564): disclosures open, by what each belongs to
  // (a job by its project, a finished job by its log), and the logs and finished jobs read,
  // the least recently drawn let go first.
  const opened = new Set();     // the disclosures open on this page: each one's own name (remembered)
  const OPENED_MOST = 200;
  const logs = new Map();       // log key -> {view, problem, at, loading, load, entry}
  const LOGS_MOST = 12;
  const jobs = new Map();       // scope, id -> {started, lines, count, list, scroll, loading}
  const finished = new Map();   // scope -> [{label, at}]: jobs that ended while shown open
  const KEEP = 200;             // lines this page keeps of one running job, newest
  const ENDED_FOR = 30000;      // ms a job that ended while open is said to have ended
  const entries = new Map();    // a finished job's key -> {lines, dropped, loading, problem}
  const ENTRIES_MOST = 100;
  // Kept as the newest: a Map or Set lists what was put in last, last.
  const touch = (map, key, value) => { map.delete(key); map.set(key, value); };
  function bound(map, most, gone = () => {}) {
    for (const key of map.keys()) { if (map.size <= most) break; const held = map.get(key); if (held && held.loading) continue; map.delete(key); gone(key); }
  }
  function remember(name) { opened.delete(name); opened.add(name); for (const one of opened) { if (opened.size <= OPENED_MOST) break; opened.delete(one); } }
  const STALE = 5000;           // ms before an open log is read again when drawn
  const ENDINGS = {finished: 'done', failed: 'late', stopped: 'review', timeout: 'late', limit: 'review'};
  const later = (fn) => (typeof requestAnimationFrame === 'function' ? requestAnimationFrame(fn) : setTimeout(fn, 0));

  function line(found) {
    if (found && typeof found === 'object') return {at: found.at || null, text: String(found.text || '')};
    return {at: null, text: String(found || '')};
  }

  function stamp(value) {
    const found = value ? new Date(value) : null;
    return found && !Number.isNaN(found.getTime()) ? found : null;
  }

  function clock(value, seconds = true) {
    const found = stamp(value);
    if (!found) return '';
    const options = {hour: 'numeric', minute: '2-digit'};
    if (seconds) options.second = '2-digit';
    return found.toLocaleTimeString([], options);
  }

  function day(value) {
    const found = stamp(value);
    if (!found) return '';
    const today = new Date();
    if (found.toDateString() === today.toDateString()) return 'today';
    return found.toLocaleDateString([], {day: 'numeric', month: 'short',
      ...(found.getFullYear() !== today.getFullYear() ? {year: 'numeric'} : {})});
  }

  const steps = (count) => count + (count === 1 ? ' step' : ' steps');

  // A disclosure that remembers being open, keyed for the page's own keeping too. `opening`
  // is called each time it opens. `name` is what it is remembered by, when its data-key alone
  // could name another's: a job's includes its project, a finished job's its log.
  function disclosure(cls, key, summary, opening, name = key) {
    const node = make('details', cls);
    node.dataset.key = key;
    const head = make('summary', '', summary);
    head.dataset.key = key + ' toggle';
    node.append(head);
    if (opened.has(name)) node.open = true;
    node.addEventListener('toggle', () => {
      if (node.open) { remember(name); if (opening) opening(); } else opened.delete(name);
    });
    return node;
  }

  function lineItem(one) {
    const item = make('li');
    const at = stamp(one.at);
    if (at) {
      const time = make('time', 'activity-time', clock(one.at));
      time.dateTime = at.toISOString();
      time.dataset.clock = '';   // a clock time to the second: a page's "minutes ago" leaves it be
      item.append(time);
    }
    item.append(make('span', 'activity-text', one.text));
    return item;
  }

  // The lines a job said, newest first, each with its time.
  function lineList(lines) {
    const list = make('ol', 'activity-lines');
    for (const one of [...lines].reverse()) list.append(lineItem(one));
    return list;
  }

  // A running job's lines, kept across drawings: the same list, with the newest added at its
  // top, and the place it was scrolled to kept.
  function heldLines(key, started = null, count = 0) {
    let held = jobs.get(key);
    // Another try of the same step, started again or counting from the beginning: afresh.
    if (held && (held.started !== started || count < held.count)) {
      jobs.delete(key);
      held = null;
    }
    if (!held) {
      held = {started, lines: [], count: 0, start: 0, list: make('ol', 'activity-lines'), status: null, scroll: 0, loading: false, problem: '', onRetry: null};
      held.key = key;
      held.list.addEventListener('scroll', () => { held.scroll = held.list.scrollTop; });
      jobs.set(key, held);
    }
    return held;
  }

  function syncHeldStatus(held) {
    if (!held.status) { held.status = make('div', 'activity-live-status'); }
    if (held.problem) {
      const prob = make('p', 'problem', held.problem); prob.setAttribute('role', 'alert');
      const retry = make('button', 'button button-quiet', 'Try again'); retry.type = 'button';
      retry.addEventListener('click', () => { held.problem = ''; if (held.onRetry) held.onRetry(); });
      held.status.replaceChildren(prob, retry); held.status.hidden = false;
    } else if (held.loading && !held.lines.length) {
      held.status.replaceChildren(make('p', 'quiet', 'Reading what it did…'));
      held.status.hidden = false;
    } else {
      held.status.replaceChildren(); held.status.hidden = true;
    }
    return held.status;
  }

  function took(held, found) {
    const arrived = array(found && found.lines).map(line).filter((one) => one.text);
    if (!arrived.length) { held.count = Math.max(held.count, Number(found && found.count) || 0); return; }
    const before = held.list.scrollHeight || 0;
    const first = held.list.firstChild;
    for (const one of arrived) held.list.insertBefore(lineItem(one), held.list.firstChild || null);
    // Someone reading further down keeps reading the same line as new ones arrive above.
    if (first && held.scroll > 0 && held.list.scrollHeight) {
      held.scroll += held.list.scrollHeight - before;
      held.list.scrollTop = held.scroll;
    }
    if (!held.lines.length) held.start = Number(found.start) || 0;   // lines dropped before it was opened
    held.lines.push(...arrived);
    held.count = Number(found.count) || held.lines.length;
    // A long job: only its newest KEEP lines are kept here, as the runner keeps them.
    while (held.list.children.length > KEEP) held.list.removeChild(held.list.lastChild);
    if (held.lines.length > KEEP) {
      held.start += held.lines.length - KEEP;
      held.lines = held.lines.slice(-KEEP);
    }
  }

  async function fetchLines(held, worker, load) {
    if (held.loading || !load) return;
    held.loading = true; held.problem = '';
    syncHeldStatus(held);
    try {
      const found = await load(worker.id, held.count);
      if (jobs.get(held.key) === held) took(held, found);   // not for a try since let go
    } catch (failure) {
      held.problem = (failure && failure.message) || 'What it did could not be read.';
    } finally {
      held.loading = false;
      syncHeldStatus(held);
    }
  }

  function job(worker, load) {
    const given = worker.lines !== undefined ? array(worker.lines).map(line).filter((one) => one.text) : null;
    const now = worker.now ? line(worker.now) : given && given[given.length - 1];
    const item = make('li', 'activity-job');
    const head = add(make('p', 'activity-job-head'), make('span', 'row-title', worker.label || 'An assistant job'));
    if (worker.started_at) add(head, make('span', 'quiet', 'Started ' + clock(worker.started_at, false)));
    item.append(head);
    const started = stamp(worker.started_at);
    if (started) item.append(make('p', 'quiet activity-duration', 'Elapsed ' + duration(Math.max(0, (Date.now() - started.getTime()) / 1000))
      + (now?.at ? ' · Last activity ' + clock(now.at) : ' · No activity reported yet')));
    if (!now || !now.text) return add(item, make('p', 'quiet', 'Just starting.'));
    item.append(add(make('p', 'activity-now'), make('strong', '', 'Now: '), now.text));
    const count = Number.isInteger(worker.count) ? worker.count : given ? given.length : 0;
    const key = 'activity ' + (worker.id || worker.label);
    if (given) {
      const shown = disclosure('activity-more', key, 'Show activity (' + steps(count) + ')');
      shown.append(lineList(given));
      return add(item, shown);
    }
    const held = heldLines(scopeOf(load) + '\n' + (worker.id || worker.label), worker.started_at || null, count);
    held.label = worker.label || 'An assistant job';
    const ask = () => { if (count > held.count || held.problem) fetchLines(held, worker, load); };
    held.onRetry = () => fetchLines(held, worker, load);
    const shown = disclosure('activity-more', key, 'Show activity (' + steps(count) + ')', ask, jobName(held.key));
    shown.append(syncHeldStatus(held), held.list);
    if (held.start > 0) shown.append(make('p', 'quiet activity-note', 'Showing the latest '
      + held.lines.length + '. The Activity log keeps them when the job ends.'));
    if (shown.open) {
      ask();
      // The list was moved here from the last drawing: put it back where it was scrolled to.
      if (held.scroll) later(() => { held.list.scrollTop = held.scroll; });
    }
    return add(item, shown);
  }

  const scopeOf = (load) => String((load && load.scope) || '');
  const jobName = (heldKey) => 'job\n' + heldKey;

  // Let go of the kept lines of this project's jobs that are no longer drawn; one that was
  // open is said, for a little while, to have ended, so its lines do not just vanish.
  function letGo(scope, found) {
    const drawn = new Set(found.map((worker) => scope + '\n' + (worker.id || worker.label)));
    const now = Date.now();
    const said = (finished.get(scope) || []).filter((one) => now - one.at < ENDED_FOR);
    for (const [key, held] of jobs) {
      if (!key.startsWith(scope + '\n') || drawn.has(key)) continue;
      if (held.label && opened.has(jobName(key))) said.push({label: held.label, at: now});
      opened.delete(jobName(key));
      jobs.delete(key);
    }
    if (said.length) finished.set(scope, said); else finished.delete(scope);
    return said;
  }

  // The running jobs, or null when none runs. `title` heads them, when given.
  function live(workers, {title = null, load = null} = {}) {
    const found = array(workers);
    const gone = load ? letGo(scopeOf(load), found) : [];
    if (!found.length) return null;
    const box = make('section', 'activity-live');
    box.setAttribute('aria-label', 'What the assistant is doing');
    if (title) box.append(make('h3', 'card-title', title));
    const list = make('ul', 'activity-jobs');
    for (const worker of found) list.append(job(worker, load));
    add(box, list);
    for (const one of gone) {
      box.append(make('p', 'quiet activity-note', one.label + ' ended. What it did is in the Activity log.'));
    }
    return box;
  }

  // The running jobs drawn into `holder` again: the control that had the focus has it again.
  function update(holder, workers, options = {}) {
    const active = typeof document.activeElement === 'object' ? document.activeElement : null;
    const focused = active && holder.contains && holder.contains(active) && active.dataset ? active.dataset.key : '';
    const shown = live(workers, options);
    holder.replaceChildren(...(shown ? [shown] : []));
    holder.hidden = !shown;
    if (focused) {
      const again = Array.from(holder.querySelectorAll('[data-key]')).find((n) => n.dataset.key === focused);
      if (again) again.focus({preventScroll: true});
    }
    return shown;
  }

  function ended(entry) {
    const words = entry.words || {finished: 'Finished', failed: 'Failed', stopped: 'Stopped',
      timeout: 'Out of time', limit: 'Reached a limit'}[entry.outcome] || 'Ended';
    const mark = make('span', 'bead');
    mark.dataset.state = ENDINGS[entry.outcome] || 'none';
    mark.setAttribute('aria-hidden', 'true');
    return add(make('span', 'state activity-ending'), mark, make('span', '', words));
  }

  // A finished job's lines, read when it is first opened and kept.
  function entryBody(body, entry, logKey) {
    const key = logKey + ' ' + entry.id;
    const held = entries.get(key) || {};
    if (entries.has(key)) touch(entries, key, held);
    const given = entry.lines !== undefined ? {lines: entry.lines, dropped: entry.dropped} : held.lines ? held : null;
    const parts = [entry.detail ? make('p', 'activity-why', entry.detail) : null];
    for (const usage of array(entry.usage)) {
      const tokens = usage.input == null || usage.output == null ? 'Tokens unreported'
        : usage.input + ' input (' + (usage.cached ?? 'unknown') + ' cached) · ' + usage.output + ' output'
          + (usage.partial ? ' · partial token count' : '');
      const price = usage.dollars == null ? 'Cost unreported'
        : usage.dollars > 0 && usage.dollars < 0.005 ? 'Under $0.01' : '$' + usage.dollars.toFixed(2);
      parts.push(make('p', 'quiet', tokens + ' · ' + price));
    }
    if (given) {
      const lines = array(given.lines).map(line).filter((one) => one.text);
      parts.push(lines.length ? lineList(lines) : make('p', 'quiet', 'It said nothing it did.'));
      if (given.dropped) parts.push(make('p', 'quiet activity-note', given.dropped + ' earlier steps are not kept.'));
    } else if (held.problem) {
      const prob = make('p', 'problem', held.problem);
      prob.setAttribute('role', 'alert');
      parts.push(prob);
      const again = make('button', 'button button-quiet', 'Try again');
      again.type = 'button';
      again.dataset.key = 'activity-entry-retry-' + (entry.id || entry.ended_at);
      again.addEventListener('click', () => { readEntry(body, entry, logKey); });
      parts.push(again);
    } else {
      parts.push(make('p', 'quiet', 'Reading what it did…'));
    }
    body.replaceChildren(...parts.filter(Boolean));
  }

  async function readEntry(body, entry, logKey) {
    const kept = logs.get(logKey);
    const key = logKey + ' ' + entry.id;
    const held = entries.get(key) || {};
    if (entry.lines !== undefined || held.lines || held.loading || !kept || !kept.entry) return;
    held.loading = true; held.problem = ''; touch(entries, key, held); bound(entries, ENTRIES_MOST);
    entryBody(body, entry, logKey);
    try {
      const found = await kept.entry(entry.id);
      held.lines = array(found && found.lines); held.dropped = found && found.dropped; held.problem = '';
    } catch (failure) {
      held.problem = (failure && failure.message) || 'What it did could not be read.';
    } finally {
      held.loading = false;
      const entryId = String(entry.id || entry.ended_at);
      const targets = new Set([body]);
      for (const node of document.querySelectorAll('.activity-entry-body')) {
        if (node.dataset && node.dataset.log === logKey && node.dataset.entry === entryId) targets.add(node);
      }
      for (const node of targets) entryBody(node, entry, logKey);
    }
  }

  function logged(entry, logKey) {
    const item = make('li', 'activity-entry');
    const count = Number.isInteger(entry.steps) ? entry.steps : array(entry.lines).length;
    const times = [clock(entry.started_at, false), clock(entry.ended_at, false)].filter(Boolean);
    const body = make('div', 'activity-entry-body');
    body.dataset.log = logKey;
    body.dataset.entry = String(entry.id || entry.ended_at);
    const node = disclosure('activity-entry-lines', 'activity-log ' + (entry.id || entry.ended_at), '',
      () => readEntry(body, entry, logKey), 'entry\n' + logKey + '\n' + (entry.id || entry.ended_at));
    const head = node.querySelector('summary');
    add(head, add(make('span', 'activity-entry-head'), make('span', 'row-title', entry.label || 'An assistant job'),
      ended(entry)),
    make('span', 'quiet activity-entry-when', [times.join('–'), day(entry.ended_at || entry.started_at)].filter(Boolean).join(', ')
      + ' · ' + steps(count)));
    entryBody(body, entry, logKey);
    node.append(body);
    if (node.open) readEntry(body, entry, logKey);
    return add(item, node);
  }

  function fill(body, key) {
    const kept = logs.get(key) || {};
    const view = kept.view;
    const parts = [];
    if (kept.problem) {
      const again = make('button', 'button button-quiet', 'Try again');
      again.type = 'button';
      again.dataset.key = key + ' again';
      again.addEventListener('click', () => read(key, true));
      parts.push(add(make('div', 'activity-problem'), make('p', 'problem', kept.problem), again));
    }
    if (!view) {
      if (!kept.problem) parts.push(make('p', 'quiet', 'Reading the Activity log…'));
      body.replaceChildren(...parts);
      return;
    }
    if (view.timing) parts.push(timingSummary(view.timing));
    // A job still running is shown where the page shows its work, not again here.
    const running = array(view.running).length;
    parts.push(make('p', 'quiet', 'Each assistant job that ended, newest first, with what it did. '
      + 'It is kept on this computer for the latest ' + (view.limit || 200) + ' jobs.'
      + (running ? ' ' + running + (running === 1 ? ' job is' : ' jobs are') + ' still working and will appear here when '
        + (running === 1 ? 'it ends.' : 'they end.') : '')));
    const found = array(view.jobs);
    if (found.length) {
      const list = make('ol', 'activity-entries');
      for (const entry of found) list.append(logged(entry, key));
      parts.push(list);
    } else {
      parts.push(make('p', 'activity-empty', view.empty || 'No activity recorded yet.'));
    }
    const refresh = make('button', 'button button-quiet', kept.loading ? 'Refreshing…' : 'Refresh');
    refresh.type = 'button';
    refresh.dataset.key = key + ' refresh';
    if (kept.loading) refresh.setAttribute('aria-disabled', 'true');
    refresh.addEventListener('click', () => { if (!kept.loading) read(key, true); });
    parts.push(add(make('div', 'bar'), refresh));
    // Redrawn in place: the control that had the focus has it again.
    const active = document.activeElement;
    const focused = active && body.contains && body.contains(active) && active.dataset ? active.dataset.key : '';
    body.replaceChildren(...parts);
    if (focused) {
      const again = Array.from(body.querySelectorAll('[data-key]')).find((n) => n.dataset.key === focused);
      if (again) again.focus({preventScroll: true});
    }
  }

  function duration(seconds) {
    if (typeof seconds !== 'number' || !Number.isFinite(seconds)) return 'not recorded';
    const value = Math.max(0, Math.round(seconds));
    return value < 60 ? value + 's' : Math.floor(value / 60) + 'm ' + (value % 60) + 's';
  }

  function timingSummary(timing) {
    const box = make('section', 'activity-timing');
    box.setAttribute('aria-label', 'Time and saved results');
    add(box, make('p', 'row-title', 'Time and saved results'),
      make('p', 'quiet', 'Elapsed ' + duration(timing.elapsed_seconds)
        + ' · Assistant work ' + duration(timing.model_seconds)
        + ' · Checks ' + duration(timing.check_seconds)
        + ' · Queued ' + duration(timing.queue_seconds)
        + ' · Waiting for you ' + duration(timing.waiting_seconds)),
      make('p', '', timing.first_result_seconds === null
        ? 'No saved result recorded yet.'
        : 'First saved result after ' + duration(timing.first_result_seconds) + '.'),
      make('p', 'quiet', timing.saved_units + ' saved results. Intermediate results can still need checks and your approval.'));
    const milestones = [['First editable outline', timing.first_outline_seconds],
      ['First readable draft', timing.first_draft_seconds], ['First slide text or preview', timing.first_slide_seconds],
      ['Completed', timing.completion_seconds], ['Recorded local work', timing.local_seconds]]
      .filter(([, value]) => typeof value === 'number')
      .map(([label, value]) => label + ' ' + duration(value));
    if (timing.retries) milestones.push('Retries ' + timing.retries);
    if (milestones.length) box.append(make('p', '', milestones.join(' · ')));
    return box;
  }

  function paint(key) {
    for (const body of document.querySelectorAll('.activity-log-body')) {
      if (body.dataset.log === key) fill(body, key);
    }
  }

  async function read(key, fresh = false) {
    const kept = logs.get(key);
    if (!kept || kept.loading) return;
    if (!fresh && kept.view && Date.now() - kept.at < STALE) return;
    kept.loading = true;
    paint(key);
    try {
      kept.view = await kept.load();
      kept.problem = '';
      kept.at = Date.now();
    } catch (error) {
      kept.problem = (error && error.message) || 'The Activity log could not be read.';
    } finally {
      kept.loading = false;
      paint(key);
    }
  }

  // The Activity log, as a card the person opens. It is read when opened, and again when the
  // page is drawn while it is open and what it showed is a few seconds old. `entry(id)` reads
  // one finished job's lines when the person opens that job.
  function logCard({key, load, entry = null, title = 'Activity log', about = null}) {
    const kept = logs.get(key) || {view: null, problem: '', at: 0, loading: false};
    kept.load = load;
    kept.entry = entry;
    // The logs least recently drawn are let go, with the finished jobs read from them.
    touch(logs, key, kept);
    bound(logs, LOGS_MOST, (gone) => { for (const one of [...entries.keys()]) if (one.startsWith(gone + ' ')) entries.delete(one); });
    const node = disclosure('card activity-log', key, '', () => read(key, !kept.view));
    const head = node.querySelector('summary');
    head.className = 'activity-log-summary';
    add(head, make('span', 'card-title', title),
      make('span', 'quiet', about || 'What the assistant did in each job, newest first'));
    const body = make('div', 'activity-log-body');
    body.dataset.log = key;
    node.append(body);
    fill(body, key);
    if (node.open) setTimeout(() => read(key), 0);
    return node;
  }

  return {live, update, logCard, lineList};
})();
if (typeof module === 'object' && module.exports) module.exports = StudioActivity;
