// Training Studio's guide reader. A local reading check never grants approval, starts a job,
// or changes the material. Keep only revision-bound section IDs in this tab.
'use strict';
const GuideReview = (() => {
  function sectionsOf(saved) {
    return [...(saved.opening ? [{id: 'opening', heading: 'Opening', text: saved.opening}] : []),
      ...list(saved.sections)];
  }

  function reviewed(material) {
    const key = 'training-studio-reviewed:' + material.id;
    const version = JSON.stringify([material.loadedSeen, material.view.revision]);
    if (material.reading?.version !== version) {
      let saved;
      try { saved = JSON.parse(sessionStorage.getItem(key)); } catch (_) { /* memory only */ }
      material.reading = {version, ids: saved?.version === version ? list(saved.ids) : []};
    }
    const {ids} = material.reading;
    return {
      ids,
      toggle(id) {
        if (ids.includes(id)) ids.splice(ids.indexOf(id), 1);
        else ids.push(id);
        try { sessionStorage.setItem(key, JSON.stringify({version, ids})); } catch (_) { /* optional */ }
      }
    };
  }

  function goalsOf(section, saved) {
    return [...new Set(list(section.covers).flatMap(id => saved.point_goals?.[id] || [id]))];
  }

  // Report declared mappings and missing evidence. The author judges relevance and depth.
  function teachingCheck(saved, sections) {
    const goals = Object.entries(saved.outcomes || {});
    const box = add(make('details', 'lesson-check'), make('summary', '', 'Teaching review'));
    box.dataset.key = 'guide-teaching-check';
    const misses = [];
    for (const module of list(saved.teaching_modules)) {
      if (!module.has_example) misses.push(module.title + ' — check for a worked example.');
      if (!list(module.objectives).some(id => Object.hasOwn(saved.outcomes || {}, id)))
        misses.push(module.title + ' — check whether this lesson serves a learning goal.');
    }
    for (const [id, goal] of goals) {
      const matches = sections.filter(s => s.text?.trim() && goalsOf(s, saved).includes(id));
      const missing = [!matches.length && 'guide coverage', !goal.task && 'practice',
        !goal.success && 'success criterion'].filter(Boolean);
      if (missing.length) misses.push(goal.outcome + ' — missing ' + missing.join(', '));
      add(box, make('h3', 'sheet-part', goal.outcome),
        matches.length ? make('p', 'quiet', 'Covered in ' + matches.map(s => s.heading).join(', ')) : null,
        goal.task ? make('p', '', 'Practice · ' + goal.task) : null,
        goal.success ? make('p', '', 'Look for · ' + goal.success) : null);
    }
    if (goals.length) {
      const unlinked = sections.filter(s => list(s.covers).length &&
        !goalsOf(s, saved).some(id => Object.hasOwn(saved.outcomes, id)));
      for (const s of unlinked) misses.push(s.heading + ' — check the link to a learning goal.');
    } else misses.push('No mapped objectives are available for this guide. Check it against your outline.');
    const summary = box.querySelector('summary');
    if (misses.length) {
      summary.textContent += ' · ' + count(misses.length, 'item to check', 'items to check');
      box.insertBefore(bullets(misses), summary.nextSibling);
    }
    box.append(make('p', 'quiet', 'Check the examples against your audience. Could the learner do the task and explain the result? Cut any detail that doesn’t help. These links describe the plan, not a score.'));
    return box;
  }

  function map(material, name) {
    const sections = sectionsOf(material.view);
    if (!sections.length) return null;
    const {ids} = reviewed(material);
    const at = material.section || readingPosition(name);
    const active = sections.some(s => s.id === at) ? at : sections[0].id;
    const nav = add(make('div', 'guide-map'), make('h2', 'guide-map-title', 'Lesson map'),
      make('p', 'quiet', ids.length + ' of ' + sections.length + ' sections reviewed'));
    const meter = make('progress', 'desk-draft-meter');
    meter.max = sections.length; meter.value = ids.length;
    meter.setAttribute('aria-label', 'Sections reviewed in this tab');
    nav.append(meter);
    const modules = list(material.view.teaching_modules);
    if (modules.length) {
      const total = modules.reduce((sum, item) => sum + item.minutes, 0);
      const plan = add(make('details','lesson-schedule'), make('summary','', total + ' min planned'));
      plan.dataset.key = 'guide-plan ' + name;
      for (const item of modules) plan.append(make('p','quiet', item.title + ' · ' + item.minutes + ' min'));
      nav.append(plan);
    }
    sections.forEach((section, index) => {
      const seen = ids.includes(section.id);
      const item = button('', 'guide-jump', () => showSection(material, name, section.id),
        'guide-jump ' + name + ' ' + section.id);
      item.setAttribute('aria-current', String(section.id === active));
      item.setAttribute('aria-label', 'Section ' + (index + 1) + ' · ' + section.heading + (seen ? ' · Reviewed' : ''));
      add(item, make('span', 'guide-number', seen ? '✓' : String(index + 1)), make('span', '', section.heading));
      nav.append(item);
    });
    return nav;
  }

  function showSection(material, name, id, picker = false) {
    readingPosition(name, id);
    material.section = id;
    const desk = deskHeld(view.path);
    desk.drawn = '';
    paintDesk(false);
    const panel = byId('desk-material-panel');
    if (!panel) return;
    if (picker) { focusKey(headingId(name) + '-sections'); return; }
    panel.tabIndex = -1;
    panel.focus({preventScroll:true});
    const top = panel.getBoundingClientRect?.().top;
    if (top < 60 || top > 140) panel.scrollIntoView({block:'start'});
  }

  function reviewBar(material, found, sections) {
    const review = reviewed(material);
    const index = sections.findIndex(s => s.id === material.section);
    const here = sections[index];
    const seen = review.ids.includes(here.id);
    const next = sections[index + 1];
    const prior = sections[index - 1];
    const key = 'section-review ' + found.name;
    const step = (other, label) => {
      if (!other) return null;
      const go = capsule(label, 'quiet', () => showSection(material, found.name, other.id), key + label);
      go.setAttribute('aria-label', label + ' section');
      return go;
    };
    const mark = capsule(seen ? 'Undo review' : next ? 'Review & continue' : 'Mark reviewed', 'quiet', () => {
      review.toggle(here.id);
      if (!seen && next) showSection(material, found.name, next.id);
      else {
        deskHeld(view.path).drawn = '';
        paintDesk(false);
        focusKey(key);
      }
    }, key);
    return add(make('div', 'guide-review-bar'),
      make('p', 'quiet', review.ids.length + ' of ' + sections.length + ' reviewed in this tab. Approval applies to the whole guide.'),
      add(make('div', 'bar'), step(prior, 'Previous'), mark, step(next, 'Next')));
  }

  // The table is the source for the guide, history, exports and diagram. Never
  // infer changes from prose, or hide rich cells (links, emphasis, citations).
  function comparison(wrap) {
    const rows = Array.from(wrap.querySelectorAll('tr'), row => Array.from(row.children));
    if (rows.length < 2 || rows.length > 7 || rows.some(row => row.length !== 3 ||
        row.some(cell => cell.children.length || !cell.textContent.trim() || cell.textContent.length > 80))) return;
    const [head, ...items] = rows.map(row => row.map(cell => cell.textContent.trim()));
    if (head[1].toLowerCase() !== 'before' || head[2].toLowerCase() !== 'after') return;
    return items;
  }

  function diagram(items) {
    const box = make('figure', 'lesson-change');
    const caption = make('figcaption', '', 'What changes?');
    const states = make('div', 'lesson-states');
    const lines = [];
    for (const [subject, before, after] of items) {
      const row = make('div', 'lesson-transition');
      const result = make('strong', 'lesson-result', after);
      const arrow = make('span', 'lesson-arrow', '→');
      arrow.setAttribute('aria-hidden', 'true');
      add(row, make('strong', 'lesson-subject', subject),
        add(make('div', 'lesson-state'), make('span', '', 'Before'), make('strong', '', before)),
        arrow, add(make('div', 'lesson-state'), make('span', '', 'After'), result));
      lines.push({result, after});
      states.append(row);
    }
    const hint = make('p', 'quiet', 'Predict the result, then reveal it.');
    hint.setAttribute('aria-live', 'polite');
    let shown = false;
    const toggle = capsule('Reveal outcome', 'quiet', () => {
      shown = !shown;
      for (const {result, after} of lines) result.textContent = shown ? after : '?';
      toggle.textContent = shown ? 'Try again' : 'Reveal outcome';
      toggle.setAttribute('aria-expanded', String(shown));
      hint.textContent = shown ? items.map(([label, , after]) => label + ' — ' + after).join('. ')
        : 'Predict the result, then reveal it.';
      hint.className = shown ? 'offscreen' : 'quiet';
    });
    for (const {result} of lines) result.textContent = '?';
    toggle.setAttribute('aria-expanded', 'false');
    const save = capsule('Download diagram', 'quiet', () => downloadDiagram(items));
    return add(box, caption, states, hint, add(make('div','bar'), toggle, save));
  }

  // Build a standalone static SVG from text nodes only. Preserve the labels
  // as text for reuse in a slide or job aid. No guide markup or external URLs.
  function downloadDiagram(items) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const height = 98 + 152 * items.length;
    svg.setAttribute('viewBox', '0 0 1000 ' + height);
    svg.setAttribute('width', '1000');
    svg.setAttribute('height', height);
    function mark(tag, attrs, value) {
      const el = document.createElementNS(svg.namespaceURI, tag);
      for (const [key, val] of Object.entries(attrs)) el.setAttribute(key, val);
      if (value !== undefined) el.textContent = value;
      svg.append(el);
    }
    function label(value, x, y, color, size = 22) {
      // Native textLength constrains even a long, unbroken label to its column.
      const chars = Array.from(value);
      const length = size === 22 ? 30 : 60;
      for (let i = 0; i < chars.length; i += length) {
        const part = chars.slice(i, i + length).join('');
        mark('text', {x, y:y + 26 * (i / length), fill:color, 'font-size':size,
          'font-family':'monospace', 'xml:space':'preserve',
          textLength:Math.min(length, chars.length - i) * size * .6, lengthAdjust:'spacingAndGlyphs'}, part);
      }
    }
    mark('title', {}, 'Before and after');
    mark('desc', {}, items.map(([name, a, b]) => name + ' — ' + a + ' → ' + b).join('. '));
    mark('rect', {width:1000, height, rx:26, fill:'#12273f'});
    label('Before', 40, 51, '#cdb6ff', 26);
    label('After', 560, 51, '#83e8d1', 26);
    items.forEach(([name, a, b], i) => {
      const y = i * 152 + 75;
      mark('path', {d:'M40 ' + y + 'h920', stroke:'#62788d'});
      label(name, 40, y + 28, '#ffcf72', 19);
      label(a, 40, y + 88, '#ffffff');
      label(b, 560, y + 88, '#ffffff');
      mark('path', {d:'M465 ' + (y + 84) + 'h64l-14 -14m14 14 -14 14', fill:'none', stroke:'#83e8d1', 'stroke-width':4});
    });
    const link = make('a');
    link.href = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], {type:'image/svg+xml'}));
    link.download = 'before-and-after.svg';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  function illustrate(root) {
    for (const wrap of root.querySelectorAll('.md-table')) {
      const items = comparison(wrap);
      if (!items) continue;
      const figure = diagram(items);
      wrap.replaceWith(figure);
      figure.append(add(make('details','lesson-table'),make('summary','','View table'),wrap));
    }
    return root;
  }

  // All changes pass through the existing editor, including its version checks.
  function diagramEditor(input) {
    const form = add(make('details', 'lesson-builder'),make('summary','','Add a before-and-after diagram'));
    const fields = ['What changes?', 'Before', 'After'].map(name => {
      const field = make('input','input');
      field.maxLength = 80;
      field.placeholder = name;
      field.setAttribute('aria-label', name);
      return field;
    });
    const message = make('p','quiet','Enter one change. You can edit the table in the text.');
    message.setAttribute('role','status');
    const insert = capsule('Insert diagram','quiet', () => {
      if (input.readOnly || input.disabled) return;
      const values = fields.map(f => f.value.trim());
      const bad = values.findIndex(v => !v || /[|*_`[\]<>\\~]/.test(v));
      if (bad !== -1) {
        message.textContent = 'Use short, plain text in all three fields without Markdown or vertical bars.';
        fields[bad].focus(); return;
      }
      const table = '| Item | Before | After |\n| --- | --- | --- |\n| ' + values.join(' | ') + ' |';
      const next = input.value.trimEnd() + (input.value.trim() ? '\n\n' : '') + table + '\n';
      if (input.maxLength > 0 && next.length > input.maxLength) {
        message.textContent = 'Shorten the text to make room for the diagram.'; return;
      }
      input.value = next;
      input.dispatchEvent(new Event('input', {bubbles:true}));
      fields.forEach(f => { f.value = ''; });
      message.textContent = 'Diagram added. Review the table in the text above.';
      input.focus();
      input.setSelectionRange(next.length,next.length);
    });
    return add(form, message, add(make('div','lesson-fields'), ...fields), insert);
  }

  // Use the saved Markdown renderer for both surfaces. Never execute text from a guide.
  function content(section) {
    const rendered = window.StudioMarkdown.render(section.text || '');
    for (const heading of rendered.querySelectorAll('h3, h4, h5')) {
      if (/^(how it works|process|sequence)\b/i.test(heading.textContent)
          && heading.nextElementSibling?.tagName === 'OL')
        heading.nextElementSibling.classList.add('lesson-sequence');
      if (/^(worked example|worked decision|try it|your turn|quick check)\b/i.test(heading.textContent))
        heading.classList.add('lesson-example');
    }
    return illustrate(rendered);
  }

  // Pair numbered checks only with a one-to-one answer list. Unstructured answer
  // keys remain intact on their own page. No scoring is inferred from free text.
  function practice(body, sections) {
    const key = sections.find(s => /^answer key\b/i.test(s.heading));
    if (!key) return;
    if (sections.filter(s => /^(check your understanding|knowledge check|your turn)\b/i.test(s.heading)).length !== 1) return;
    const answers = content(key);
    const listItems = node => Array.from(node.children).filter(el => el.tagName === 'OL');
    const [questions, extra] = listItems(body);
    const [solutions, other] = listItems(answers);
    if (!questions || extra || !solutions || other || questions.children.length !== solutions.children.length
        || (questions.start || 1) !== (solutions.start || 1)) return;
    const pairs = Array.from(solutions.children);
    Array.from(questions.children).forEach((question, index) => {
      const response = make('div', 'lesson-response');
      response.append(...Array.from(pairs[index].childNodes));
      question.append(add(make('details', 'lesson-answer'), make('summary', '', 'Check answer ' + (index + 1)), response));
    });
  }

  function learnerView(material, sections, opener) {
    let index = sections.findIndex(s => s.id === material.section);
    const root = make('article', 'guide-preview doc');
    const close = capsule('Back to review', 'quiet', closeSheet, 'guide-return');
    const title = add(make('div', 'sheet-heading'), sheetTitle('Learner view'), close);
    const pick = make('select', 'input');
    pick.setAttribute('aria-label', 'Preview section');
    sections.forEach((s, n) => {
      const option = make('option', '', (n + 1) + '. ' + s.heading);
      option.value = String(n); pick.append(option);
    });
    const prev = capsule('Previous', 'quiet', () => show(index - 1));
    const next = capsule('Next', 'quiet', () => show(index + 1));
    function show(n) {
      if (!sections[n]) return;
      index = n; pick.value = String(n);
      const current = sections[n];
      const heading = make('h3', 'doc-title', current.heading);
      prev.disabled = n === 0; next.disabled = n === sections.length - 1;
      const body = content(current);
      if (current.id === 'opening' && body.querySelector('h2')) heading.classList.add('offscreen');
      if (/^(check your understanding|knowledge check|your turn)\b/i.test(current.heading)) practice(body, sections);
      const answer = /^(?:answer key|answers\b|solutions\b)/i.test(current.heading);
      root.replaceChildren(heading, answer ? add(make('details','lesson-answer'),
        make('summary', '', 'Reveal answers and reasoning'), body) : body);
      root.scrollTop = 0;
      if (view.sheet === 'desk-kit') pick.focus({preventScroll:true});
    }
    pick.addEventListener('change', () => show(Number(pick.value)));
    const tools = add(make('div','guide-preview-tools'), pick, prev, next);
    root.tabIndex = 0;
    show(index);
    DESK.kitSheet = [title, tools, root];
    openSheet('desk-kit', opener)();
  }

  function controls(material, found, sections, toggle) {
    const name = found.name;
    const key = 'guide-preview ' + name;
    const preview = capsule('Learner view', 'quiet', () => learnerView(material, sections, key), key);
    const pick = make('select','input');
    pick.setAttribute('aria-label', 'Section of ' + cardTitle(found));
    pick.dataset.key = headingId(name) + '-sections';
    sections.forEach((s, index) => {
      const option = make('option', '', (index + 1) + '. ' + s.heading);
      option.value = s.id; pick.append(option);
    });
    pick.value = material.section;
    pick.addEventListener('change', () => showSection(material, name, pick.value, true));
    return add(make('div','guide-tools'), pick, add(make('div','bar'), toggle, preview));
  }

  // Reuse the existing selection route and its exact text, version and history checks.
  function editingActions(saved) {
    if (saved.kind !== 'document') return [];
    return [
      ['Simplify', 'Explain this in plain language for the intended learner. Preserve qualifications and citations.'],
      ['Illustrate', 'For an actual change, use a Markdown table with headers Item | Before | After and 1–6 plain-text rows, each cell at most 80 characters. Keep supporting prose and citations outside the table. For a process without a state change use a short numbered sequence. Never invent a change.'],
      ['Add an example', 'Add a short, clearly hypothetical worked example of the learner’s task. Keep the existing evidence and citations.']
    ];
  }
  return {map, controls, content, illustrate, diagramEditor, reviewBar, teachingCheck, editingActions};
})();
