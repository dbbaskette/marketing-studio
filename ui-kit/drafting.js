// The shared desk kit: the parts of a writing desk any studio's page can use, drawn the way
// Blog Studio's desk draws them. Plain JavaScript with no build step; it defines one global,
// Drafting.
//
// Drafting.make and Drafting.add are the kit's own two DOM helpers. Everything else that
// draws comes from Drafting.kit(adapter), which returns the desk's parts bound to what the
// studio passes: its controls (ui), its requests (api, routes), its words, its parts and its
// Finishing tools. kit() reads no member of the adapter when it is called; each part reads
// what it needs when it runs, so a studio may build its kit before it defines the functions
// its adapter names. Every text from a draft is set with textContent, never as markup.
'use strict';
const Drafting = (() => {
  'use strict';
  const DIFF_LIMIT = 4000, SAVE_WAIT = 1000, POLL = 3000, DIFF_WAIT = 150, WATCH_MOST = 30000;
  // The selection bar's actions, as studio_core.drafting.prompts.ACTIONS names them.
  const SELECTION = [['rephrase', 'Rephrase'], ['shorten', 'Shorten'], ['expand', 'Expand'], ['fix', 'Fix']];

  // A node with its text (when given) and class (when given), and a parent with its children
  // (null and undefined left out).
  function make(tag, cls, text) { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (cls) node.className = cls; return node; }
  function add(parent, ...children) { parent.append(...children.filter(child => child !== null && child !== undefined)); return parent; }

  // A decorative preview of the output. No project content, image requests or layout shifts.
  function sample(studio) {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 360 230');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    const ink = 'var(--studio-color)', paper = 'var(--paper)', gold = 'var(--yours-fill)';
    function shape(parent, tag, attrs) {
      const el = document.createElementNS(ns, tag);
      for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
      parent.append(el);
      return el;
    }
    const path = (parent, d, fill, stroke = 'none', width = 0) =>
      shape(parent, 'path', {d, fill, stroke, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'});
    const dot = (parent, cx, cy, r, fill) => shape(parent, 'circle', {cx, cy, r, fill});
    const line = (parent, x, y, length, width, color) => path(parent, 'M'+x+' '+y+'h'+length, 'none', color, width);
    if (studio === 'training') {
      // A small field-guide print. The open edges let it sit on either the page or the cover.
      svg.setAttribute('viewBox', '0 0 400 200');
      svg.setAttribute('class', 'training-landscape');
      const ridge = 'var(--training-vivid)', forest = 'var(--ink)', snow = 'var(--paper)';
      const mist = 'var(--training-wash)';
      dot(svg, 244, 79, 56, gold);
      for (const [x,y,w] of [[137,45,60],[154,38,17],[296,66,65],[322,59,18],[56,79,30]]) {
        line(svg,x,y,w,3,ink);
      }
      for (const [x,y] of [[72,44],[92,34],[111,49]]) {
        path(svg,'M'+x+' '+y+'q6 -1 9 4q3 -5 10 -5','none',forest,2);
      }
      path(svg,'M15 143L76 89L114 113L172 61L212 105L255 87L278 101L319 76L386 145Z',mist);
      path(svg,'M42 144L104 83L115 89L160 27L205 91L221 77L242 96L281 52L348 140Z',ridge);
      path(svg,'M160 27L137 59L148 54L156 62L161 50L182 70Z M281 52L263 72L275 67L284 78L284 66L301 79Z',snow);
      path(svg,'M160 27L205 91L221 77L201 130L180 92L166 98L183 74Z M281 52L346 135L289 124L300 105L280 91L295 88Z',forest);
      path(svg,'M50 137Q119 81 181 116Q243 142 312 98L369 150L280 171L127 168Z',ink);
      path(svg,'M23 152Q76 113 142 121T261 122Q307 103 366 148Q328 175 207 177T23 152',mist);
      path(svg,'M106 183Q96 161 184 151C272 141 256 134 213 130Q164 124 187 114L206 108Q175 121 226 124C305 132 276 149 207 158Q147 166 163 189Z',gold);
      for (const [x,y,h] of [[34,149,23],[49,153,37],[64,157,68],[84,159,45],[100,153,28],
          [306,157,31],[322,161,54],[340,159,71],[359,155,40],[374,150,26]]) {
        const tree=shape(svg,'g',{transform:'translate('+x+' '+y+') scale('+(h/60)+')'});
        path(tree,'M0 -60L-10 -33H-6L-15 -17H-9L-18 -4H18L9 -17H15L6 -33H10Z M-2 -6H2V2H-2Z',forest);
      }
      path(svg,'M12 147Q56 139 112 162L92 171Q49 167 12 147 M255 175Q334 134 388 148Q353 168 255 175',forest);
      path(svg,'M160 28V5','none',forest,2.5);
      path(svg,'M161 5L187 11L161 18Z',gold);
      // Walker and walking pole, on the near bend.
      dot(svg,214,135,4,forest);
      path(svg,'M216 141L212 149L207 157M212 149L218 154M215 142L222 145','none',forest,3.6);
      path(svg,'M223 141L221 155','none',forest,1.7);
      path(svg,'M211 140L208 146','none',ridge,5);
      return svg;
    }
    const wash = 'var(--studio-wash)', shadow = 'var(--ink)';
    if (studio === 'presentation') {
      // A mountain range becomes the line on the speaker's chart.
      path(svg,'M28 193L101 21H260L333 193Z',wash);
      path(svg,'M59 32H300V165H59Z',paper,shadow,4);
      path(svg,'M62 35H297V161H62Z',wash);
      dot(svg,221,87,41,gold);
      path(svg,'M62 132L111 87L145 121L189 77L227 118L267 76L297 104V162H62Z',ink);
      path(svg,'M62 148L125 116L165 136L204 103L239 123L297 96V162H62Z',shadow);
      path(svg,'M84 114L134 76L174 95L250 51M232 51H250L247 69','none',paper,5);
      line(svg,48,29,264,7,shadow);
      line(svg,20,194,321,4,shadow);
      dot(svg,129,112,10,shadow);
      path(svg,'M115 146L121 130L135 128L146 136L160 120','none',gold,8);
      path(svg,'M119 127Q129 120 138 126L140 158H117Z',gold);
      path(svg,'M125 157L119 190M134 157L143 190','none',shadow,9);
      for (const x of [67,104,149,197,243,285]) {
        dot(svg,x,195,12,ink);
        path(svg,'M'+(x-22)+' 220q22 -32 44 0Z',ink);
      }
    } else {
      // A folded manuscript sets sail with a fountain pen for a mast.
      dot(svg,197,115,104,wash);
      dot(svg,234,89,54,gold);
      for (const [x,y] of [[51,77],[85,51],[286,44]]) {
        path(svg,'M'+x+' '+y+'q9 -3 15 6q3 -10 15 -11','none',shadow,3);
      }
      path(svg,'M32 159Q69 116 134 145T325 139L288 166H48Z',ink);
      path(svg,'M173 18L193 58L184 97H163L154 58Z',shadow);
      path(svg,'M173 22V57','none',paper,2);
      dot(svg,173,58,4,paper);
      path(svg,'M158 86H189V155H158Z',shadow);
      path(svg,'M64 127L154 64L176 138L247 79L290 126L211 187H118Z',paper,shadow,3);
      path(svg,'M154 64L133 149L176 138ZM247 79L211 149L290 126Z',wash);
      path(svg,'M64 127L211 153L290 126L211 187H118Z',ink,shadow,3);
      path(svg,'M64 127L211 153L118 187Z',shadow);
      for (let j=0;j<3;j++) line(svg,182-j*7,166+j*6,26-j*4,2,paper);
      path(svg,'M25 174Q62 146 115 176T230 176T338 166Q278 212 171 204T25 174Z',wash);
      path(svg,'M26 174Q62 146 115 176T230 176T338 166M94 194Q133 211 192 204M237 191L270 181','none',ink,4);
      line(svg,59,186,19,3,ink);
      line(svg,201,214,36,3,ink);
    }
    return svg;
  }

  // Local composition studies, separate from any approved document or brand.
  // All labels remain text. The exported file has no external dependencies.
  function illustration(kind, title, labels = [], palette = 'lagoon') {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    const [ink, accent, glow, paper] = palette === 'orchard'
      ? ['#3a1831','#bb4026','#fbc449','#fff1d8']
      : ['#102c40','#02756d','#ffad4c','#e7f7f1'];
    const addShape = (tag, attrs, text) => {
      const node = document.createElementNS(ns, tag);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
      if (text !== undefined) node.textContent = text;
      svg.append(node);
      return node;
    };
    const path = (d, fill, stroke='none', width=0) =>
      addShape('path',{d,fill,stroke,'stroke-linecap':'round','stroke-linejoin':'round','stroke-width':width});
    const disc = (cx,cy,r,fill) => addShape('circle',{cx,cy,r,fill});
    const label = (x,y,words,size,space) => {
      const length = Array.from(words).length;
      addShape('text',{x,y,fill:ink,'font-family':'sans-serif','font-weight':700,
        'font-size':size,'text-anchor':'middle',...(length*size*.65>space?
          {textLength:space,lengthAdjust:'spacingAndGlyphs'}:{})},words);
    };
    svg.setAttribute('viewBox','0 0 720 405');
    svg.setAttribute('width','720');svg.setAttribute('height','405');
    svg.setAttribute('role','img');
    svg.setAttribute('aria-label',[title,...labels].filter(Boolean).join(' — '));
    addShape('title',{},title);
    addShape('rect',{width:720,height:405,fill:paper});
    const fork=kind==='decision', opening=kind==='opening';
    if(opening){
      disc(497,191,162,glow);
      path('M0 253Q113 152 287 231T720 182V405H0Z',accent);
      path('M0 264Q179 192 343 300T720 218V405H0Z',ink);
      path('M133 405Q408 331 361 288T460 214Q345 253 416 291T335 405Z',paper);
      path('M474 223V70L567 97L474 130',accent,ink,7);
      for(const x of [80,126,206])path('M'+x+' '+(103+x%47)+'q12 -10 24 0q12 -10 24 0','none',ink,5);
      label(215,71,title,27,390);
    }else{
      label(360,55,title,30,660);
      const ys=fork?[215,144,288]:[218,160,218],xs=fork?[124,555,555]:[120,360,600];
      if(fork){
        path('M164 215C330 215 271 144 466 144M444 125L467 144L444 163','none',accent,12);
        path('M164 215C330 215 271 288 466 288M444 269L467 288L444 307','none',ink,12);
      }else{
        path('M175 212Q226 209 271 171M249 168L276 167L270 195M418 165Q476 171 519 210M514 185L524 213L494 213','none',ink,9);
      }
      xs.forEach((x,i)=>{
        const y=ys[i];
        disc(x+7,y+7,50,ink);
        disc(x,y,50,i===0?glow:accent);
        if(kind==='sequence')disc(x,y,18,i===0?ink:paper);
        else if(i===0)path('M'+(x-21)+' '+y+'l21 -21l21 21l-21 21Z',ink);
        else if(i===1)path('M'+(x-22)+' '+y+'l14 16l30 -34','none',paper,9);
        else if(fork)path('M'+(x-15)+' '+y+'h30','none',paper,9);
        else path('M'+(x-22)+' '+(y-12)+'l22 -12l22 12v24l-22 12l-22 -12ZM'+(x-22)+' '+(y-12)+'l22 12l22 -12M'+x+' '+y+'v24','none',paper,5);
        label(x,y+87,labels[i]||String(i+1),23,211);
      });
    }
    return svg;
  }

  function saveIllustration(svg) {
    const link=make('a');
    link.href=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)],{type:'image/svg+xml'}));
    link.download='illustration.svg';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }

  function folio(studio, label, heading) {
    return add(make('header','folio-heading'),add(make('div'),make('p','folio-label',label),
      make('h2','doc-title',heading)),sample(studio));
  }

  // A live cover mockup on larger screens. Only the person's own words go on it.
  function cover(studio, label, placeholder) {
    const title = make('p','proof-title'), audience = make('p','proof-audience');
    const node = add(make('div','studio-proof'),make('p','proof-label', label),sample(studio),title,audience);
    node.setAttribute('aria-hidden','true');
    return {node, update(name, reader) {
      title.textContent = name.trim() || placeholder;
      audience.textContent = reader.trim();
    }};
  }

  function optionGroup(label, children, open=false) {
    const group = add(make('details','studio-option'),make('summary','',label),...children);
    group.open = open;
    return group;
  }

  // The existing intake still owns draft recovery, validation and every provider action.
  function studioStart({studio, heading, prompt, hint, placeholder, limit, button: go, begin, more = [], after}) {
    const id = studio+'-start-title';
    const input = make('input','input');
    input.disabled = go.disabled; input.type = 'text'; input.id = id; input.maxLength = limit; input.placeholder = placeholder;
    const label = make('label','field-label',prompt);
    label.htmlFor = id;
    const form = make('form','studio-start-form');
    go.type = 'submit';
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!go.disabled) return begin(input.value.trim(),go);
    });
    add(form, add(make('div','field'), label, input), add(make('div','bar'),go,...(typeof more === 'function' ? more(input) : more)));
    if (after) form.append(add(make('details'), make('summary','','What happens next'), make('p','quiet',after)));
    const intro = make('section','card studio-start');
    if (studio !== 'training') intro.classList.add('field-start');
    return add(intro, make('h2','card-title',heading), make('p','studio-start-hint',hint), form, sample(studio));
  }

  // A page in a background tab asks nothing. `shown()` resolves at once while the page is
  // shown, else as soon as it is shown again, so a polling loop that awaits it before each
  // request pauses while hidden and resumes promptly, without a second timer.
  function hidden() { return typeof document === 'object' && document !== null && document.hidden === true; }
  function shown() {
    if (!hidden()) return Promise.resolve();
    return new Promise(resolve => {
      const back = () => { if (hidden()) return; document.removeEventListener('visibilitychange', back); resolve(); };
      document.addEventListener('visibilitychange', back);
    });
  }

  // Draws `nodes` into `holder` in place of what it held, keeping what the person had there,
  // for a part a poll draws again: each disclosure left open or shut (matched by its data-key,
  // else its summary's words, in order), the focused control (by its data-key, else its
  // place) with its caret, and how far each part was scrolled. Nothing scrolls the page.
  function redraw(holder, ...nodes) {
    const kids = node => Array.from(node.children || []);
    const up = node => node.parentNode || node.parent || null;
    const tag = node => String(node.tagName || '').toLowerCase();
    const every = (node, out = []) => { for (const child of kids(node)) { out.push(child); every(child, out); } return out; };
    const path = node => { const at = []; for (let n = node; n && n !== holder; n = up(n)) { const parent = up(n); if (!parent) return null; at.unshift(kids(parent).indexOf(n)); } return at; };
    const walk = at => { let n = holder; for (const i of at) { n = n && kids(n)[i]; } return n || null; };
    const named = details => { if (details.dataset && details.dataset.key) return 'key:' + details.dataset.key; const head = kids(details).find(c => tag(c) === 'summary'); return 'says:' + (head ? head.textContent : ''); };
    const before = every(holder), disclosures = new Map(), scrolled = [];
    for (const node of before) {
      if (tag(node) === 'details') { const name = named(node); if (!disclosures.has(name)) disclosures.set(name, []); disclosures.get(name).push(!!node.open); }
      if (node.scrollTop > 0) scrolled.push([path(node), tag(node), node.scrollTop]);
    }
    const active = typeof document === 'object' && document ? document.activeElement : null;
    const focus = active && active !== holder && before.includes(active)
      ? { key: active.dataset && active.dataset.key, at: path(active), tag: tag(active), caret: typeof active.selectionStart === 'number' ? [active.selectionStart, active.selectionEnd, active.selectionDirection || 'none'] : null } : null;
    const top = holder.scrollTop || 0;
    holder.replaceChildren(...nodes.filter(node => node !== null && node !== undefined));
    const after = every(holder), seen = new Map();
    for (const node of after) if (tag(node) === 'details') {
      const name = named(node), at = seen.get(name) || 0; seen.set(name, at + 1);
      const was = (disclosures.get(name) || [])[at];
      if (was !== undefined && !!node.open !== was) node.open = was;
    }
    for (const [at, kind, value] of scrolled) { const node = at && walk(at); if (node && tag(node) === kind) node.scrollTop = value; }
    if (top) holder.scrollTop = top;
    if (focus) {
      const target = (focus.key && after.find(node => node.dataset && node.dataset.key === focus.key)) || (focus.at && walk(focus.at));
      if (target && tag(target) === focus.tag && !target.disabled && target.focus) {
        target.focus({ preventScroll: true });
        if (focus.caret && typeof target.setSelectionRange === 'function') {
          const end = String(target.value || '').length;
          try { target.setSelectionRange(Math.min(focus.caret[0], end), Math.min(focus.caret[1], end), focus.caret[2]); } catch (error) { /* a control with no caret */ }
        }
      }
    }
    return holder;
  }

  // A question asked in place, beside the control that asked it, instead of a blocking
  // window.confirm(): what will happen, then the action and a safe way out, which has the
  // focus, as the Document Library's Remove from library asks. Resolves true once the action
  // is pressed, false on the way out or Escape. The control that asked is hidden meanwhile
  // and shown again after; the way out gives it the focus back. The question sits after the
  // control's `.bar` (or after the control itself), or at the top of `place` when the control
  // is somewhere a question cannot sit, such as the toolbar.
  //   await Drafting.confirmInPlace(control, {message, action, keep, danger, place})
  // A page has at most one question open: asking another first answers the open one as its
  // way out (its control shown again), so a stale question can never discard what was changed
  // after it was asked. A question taken off the page unanswered, by a redraw or a change of
  // screen, is answered the same way: nothing is discarded and its control is shown again.
  // The question is brought into view (without smooth scrolling) before its way out takes
  // the focus, so a question at the top of a scrolled page is seen.
  let asking = null;
  function confirmInPlace(control, {message = 'Are you sure?', action = 'Confirm', keep = 'Keep it', danger = true, place = null} = {}) {
    const superseded = Boolean(asking);
    if (asking) asking();
    return new Promise(resolve => {
      const parent = control && (control.parentNode || control.parent);
      const row = parent && String(parent.className || '').split(' ').includes('bar') ? parent : control;
      const box = make('div', 'paper callout confirm-in-place'); box.dataset.kind = 'yours'; box.dataset.key = 'confirm-in-place';
      const said = make('p', '', message); said.setAttribute('role', 'status');
      const go = make('button', 'button ' + (danger ? 'button-danger' : 'button-filled'), action); go.type = 'button'; go.dataset.key = 'confirm-yes';
      const out = make('button', 'button button-quiet', keep); out.type = 'button'; out.dataset.key = 'confirm-keep';
      add(box, said, add(make('div', 'bar'), go, out));
      const wasHidden = control ? control.hidden : false;
      let answered = false, watch = null;
      // `refocus` false when another question takes over: the focus is that one's.
      const done = (answer, refocus = true) => {
        if (answered) return;
        answered = true;
        if (asking === stale) asking = null;
        if (watch) { watch.disconnect(); watch = null; }
        box.remove();
        if (control) {
          control.hidden = wasHidden;
          if (!answer && refocus) giveBack(control);
        }
        resolve(answer);
      };
      const stale = () => done(false, false);
      asking = stale;
      go.addEventListener('click', () => done(true));
      out.addEventListener('click', () => done(false));
      box.addEventListener('keydown', event => { if (event.key === 'Escape') { event.preventDefault?.(); event.stopPropagation?.(); done(false); } });
      if (place) place.prepend(box); else if (row && row.after) row.after(box);
      if (control) control.hidden = true;
      // Watched only once it is on the page: a mutation that leaves it detached answers it.
      if (box.isConnected === true && typeof MutationObserver === 'function' && typeof document === 'object' && document) {
        watch = new MutationObserver(() => { if (!box.isConnected) done(false, focusLost()); });
        watch.observe(document, { childList: true, subtree: true });
      }
      if (typeof box.scrollIntoView === 'function') box.scrollIntoView({ block: 'nearest', behavior: calm() ? 'instant' : 'auto' });
      out.focus({ preventScroll: true });
      // A question this one took over may hand the focus elsewhere as it ends (its page's
      // <main>, say); the way out keeps it.
      if (superseded && typeof setTimeout === 'function') setTimeout(() => { if (!answered && focusLost(box)) out.focus({ preventScroll: true }); }, 0);
    });
  }
  // Reduced motion asks for no smooth scrolling.
  function calm() {
    try { return typeof window === 'object' && window && typeof window.matchMedia === 'function' && Boolean(window.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (error) { return false; }
  }
  // Whether the focus has left `within` (when given) or has nowhere to be.
  function focusLost(within = null) {
    const active = typeof document === 'object' && document ? document.activeElement : null;
    if (!active || active === document.body || active.isConnected === false) return true;
    return Boolean(within && within.contains && !within.contains(active));
  }
  // The way out gives the focus back to the control that asked, or, where a redraw has built
  // that control again, to the one with its data-key.
  function giveBack(control) {
    let target = control;
    if (control.isConnected === false && control.dataset && control.dataset.key && typeof document === 'object' && document && document.querySelectorAll) {
      try { target = Array.from(document.querySelectorAll('[data-key]')).find(node => node.dataset.key === control.dataset.key && !node.disabled && !node.hidden) || control; } catch (error) { target = control; }
    }
    if (target.focus) target.focus({ preventScroll: true });
  }

  // Unfinished creation forms belong to private local storage, never a project or a job.
  // Coalesce changes behind one revision-checked write. Large upload bytes are sent only
  // when that field changes, not again for every character typed into a title.
  class Intake {
    constructor(request) {
      this.request = request; this.revision = 0; this.saved = null; this.encoded = {};
      this.loading = null; this.ready = false; this.pending = null; this.writing = null;
      this.timer = null; this.problem = ''; this.upload = null; this.uploadJSON = '';
    }
    async load() {
      if (this.ready) return this.saved;
      if (!this.loading) this.loading = (async () => {
        try {
          const held = await this.request({action:'read'});
          this.revision = held.revision; this.saved = held.draft;
          for (const [key,value] of Object.entries(held.draft || {})) this.encoded[key] = JSON.stringify(value);
        } catch (error) { this.problem = error.message || 'The saved intake could not be read.'; }
        this.ready = true;
        return this.saved;
      })();
      return this.loading;
    }
    // What a person has typed into the shared source editor and not yet added: links, pasted
    // text and its name, a folder path or Google Drive folder link, and the choices beside them.
    static sourceEntry(editor) { return Object.fromEntries(['urls','text','name','pasting','keep','folderPath'].map(key => [key, editor[key] ?? null])); }
    snapshot(draft, open = true) {
      const found = {};
      for (const [key,value] of Object.entries(draft)) {
        if (['sourceEditor','retell','starting','reading','opened','files'].includes(key)
            || key.startsWith('_') || typeof value === 'function' || value === undefined) continue;
        found[key] = value;
      }
      if (draft.sourceEditor) {
        found.sourceDraft = draft.sourceEditor.spec() || draft.sourceEditor.resume || draft.sourceDraft || null;
        found.sourceEntry = Intake.sourceEntry(draft.sourceEditor);
      }
      found.intakeOpen = open;
      return found;
    }
    status() {
      for (const node of document.querySelectorAll('[data-intake-status]')) {
        node.textContent = this.problem || (this.pending || this.writing ? 'Saving draft…' : 'Saved here · Nothing started yet');
        node.className = this.problem ? 'problem' : 'quiet field-hint';
      }
    }
    queue(draft) {
      this.pending = this.snapshot(draft);
      clearTimeout(this.timer);
      this.timer = setTimeout(() => {this.timer = null; this.drain();},250);
      this.status();
    }
    keep(draft, open = true) {
      clearTimeout(this.timer); this.timer = null;
      this.pending = this.snapshot(draft, open);
      this.status();
      return this.drain();
    }
    drain() {
      if (!this.writing) this.writing = this.write().then(result => {
        this.writing = null;
        if (this.pending) return this.drain();
        this.status();
        return result;
      });
      return this.writing;
    }
    async write() {
      await this.load();
      while (this.pending) {
        const found = this.pending; this.pending = null;
        const encoded = {}, patch = {};
        for (const [key,value] of Object.entries(found)) {
          if (key === 'upload' && value && value === this.upload) encoded[key] = this.uploadJSON;
          else encoded[key] = JSON.stringify(value);
          if (key === 'upload') {this.upload = value; this.uploadJSON = encoded[key];}
          if (encoded[key] !== this.encoded[key]) patch[key] = value;
        }
        if (!Object.keys(patch).length) continue;
        try {
          const held = await this.request({action:'save', expected:this.revision, patch});
          this.revision = held.revision; this.saved = Object.hasOwn(held, 'draft') ? held.draft : found;
          this.encoded = {...this.encoded,...encoded}; this.problem = '';
        } catch (error) {
          this.problem = error.message || 'The intake could not be saved. Your answers are still here.';
          this.pending = null;
          this.failed?.(error);
          return false;
        }
      }
      return true;
    }
    async discard() {
      clearTimeout(this.timer); this.timer = null;
      if (this.pending || this.writing) if (!await this.drain()) return false;
      await this.load();
      try {
        const held = await this.request({action:'discard', expected:this.revision});
        this.revision = held.revision; this.saved = null; this.encoded = {}; this.problem = '';
        return true;
      } catch(error) {this.problem = error.message; this.status(); return false;}
    }
    resumeCard({resume, fresh, discarded}) {
      if(!this.saved)return null;
      const box=add(make('section','paper stack'),make('h2','section-title','Unfinished draft'),make('h3','row-title',this.saved.title||'Untitled draft'),make('p','quiet','Step '+((Number(this.saved.step)||0)+1)+'. Saved privately on this computer. No work has started.'));
      const actions=make('div','bar'),status=make('p','quiet');status.setAttribute('role','status');
      const resumeButton=make('button','button','Resume draft'),start=make('button','button','Start new'),discard=make('button','button button-quiet','Discard draft');
      for(const button of [resumeButton,start,discard])button.type='button';
      resumeButton.addEventListener('click',resume);start.addEventListener('click',fresh);
      let confirming=false;
      discard.addEventListener('click',async()=>{if(!confirming){confirming=true;status.textContent='Discard this unfinished form? Existing projects and captured sources are kept.';discard.textContent='Confirm discard';return;}discard.disabled=true;if(await this.discard())discarded();else{status.textContent=this.problem;discard.disabled=false;}});
      return add(box,add(actions,resumeButton,start,discard),status);
    }
    // Start new over a saved form asks first, in place beside `control` (the button that
    // started it), or at the top of `place` (Drafting.confirmInPlace). A start with no control
    // to sit beside, such as Search and jump's, asks at the top of the page's <main>, and
    // Keep gives the focus to it (unless another question took this one's place: the focus is
    // that one's). Never a blocking window.confirm(); with nowhere to ask, nothing is discarded.
    async startFresh(control = null, place = null){
      await this.load();
      if(this.saved){
        const message='This studio keeps one unfinished form. Discard it and start new? Existing projects and captured sources are kept.';
        const anchor=control&&control.tagName&&(control.parentNode||control.parent)?control:null;
        const where=place||(anchor||typeof document==='undefined'||!document.querySelector?null:document.querySelector('main'));
        if(!anchor&&!where)return false;
        const yes=await confirmInPlace(anchor,{message,action:'Discard and start new',keep:'Keep the saved form',place:where});
        if(!yes){if(!anchor&&where.focus&&!asking)where.focus({preventScroll:true});return false;}
      }
      return !this.saved||this.discard();
    }
    // The guided step row of every studio's start, as the items of an `ol.intake-progress
    // .intake-guided`: each step's name, a tick once it is complete, what was chosen in it
    // (`summaries(i)`), and a press that asks `jump(i)` to open it. A start that draws its own
    // page, as Blog Studio's does, shows the same row with these.
    static steps(names, index, complete, summaries, jump) {
      return names.map((name,i) => {
        const n = make('li',i === index ? 'is-current' : complete.has(i) ? 'is-complete' : '');
        const button = make('button','intake-step',(i + 1) + '. ' + name); button.type = 'button';
        button.dataset.key = 'intake-step-' + i;
        button.setAttribute('aria-label','Go to ' + name);
        if (i === index) button.setAttribute('aria-current','step');
        const mark = make('span','intake-step-mark',complete.has(i) ? '✓' : '');
        mark.setAttribute('aria-hidden','true'); button.prepend(mark);
        button.append(make('span','intake-step-summary',summaries(i)));
        button.addEventListener('click',() => jump(i));
        n.append(button); return n;
      });
    }
    // `validate` only marks local fields; only `start` can create a project or launch work.
    pages(form, {draft, steps, names, validate, start, close, discarded, final = 'Start', summaries = null, preview = null}) {
      const progress = make('ol','intake-progress'); progress.setAttribute('aria-label','Creation progress');
      if (summaries) progress.classList.add('intake-guided');
      const complete = new Set();
      const body = add(make('div','intake-body'),...steps);
      const status = make('p','quiet field-hint'); status.dataset.intakeStatus = 'true'; status.setAttribute('role','status');
      const back = make('button','button button-quiet','Back'); back.type = 'button'; back.dataset.key = 'intake-back';
      const go = make('button','button button-filled','Next'); go.type = 'submit'; go.dataset.key = 'continue';
      const keep = make('button','button button-quiet','Save and close'); keep.type = 'button'; keep.dataset.key = 'cancel';
      const discard = make('button','button button-quiet','Discard draft'); discard.type = 'button'; discard.dataset.key = 'intake-discard';
      const current = () => Math.min(steps.length - 1,Math.max(0,Number(draft.step) || 0));
      if (preview) {
        const proof = cover(preview.studio, preview.label, preview.placeholder);
        const update = () => proof.update(draft.title, draft.audience);
        form.classList.add('illustrated-intake');
        form.addEventListener('input',update);
        form.append(proof.node);
        update();
      }
      const show = (index, focus = true) => {
        draft.step = index;
        steps.forEach((node,i) => {node.hidden = i !== index; node.dataset.intakeStep = String(i);});
        progress.replaceChildren(...(summaries ? Intake.steps(names,index,complete,summaries,i => {
          if (i > current()) for (let at=0;at<i;at++) {
            if (!validate(at)) { show(at); validate(at); return; }
            complete.add(at);
          }
          show(i);
        }) : names.map((name,i) => {
          const n = make('li',i === index ? 'is-current' : complete.has(i) ? 'is-complete' : '');
          if (i === index) n.setAttribute('aria-current','step');
          n.textContent = (i + 1) + '. ' + name; return n;
        })));
        back.hidden = index === 0; go.textContent = index === steps.length - 1 ? final : 'Next';
        if (preview) steps[index].append(discard);
        body.scrollTop = 0;
        if (focus) {const heading = steps[index].querySelector('h3'); if(heading){heading.tabIndex=-1;heading.focus();}}
        this.keep(draft);
      };
      back.addEventListener('click',() => show(current() - 1));
      form.addEventListener('submit',async event => {
        event.preventDefault();
        const index = current();
        if (!validate(index)) return;
        complete.add(index);
        if (index < steps.length - 1) {show(index + 1); return;}
        for (let i=0;i<steps.length;i++) if(!validate(i,true)){show(i);validate(i,true);return;}
        if(!await this.keep(draft))return;
        start(go);
      });
      keep.addEventListener('click',async () => {if(await this.keep(draft,false))close();});
      discard.addEventListener('click',async () => {
        if(!await confirmInPlace(discard,{message:'Discard only this unfinished form? Captured sources and existing projects are kept.',action:'Discard this draft',keep:'Keep draft'}))return;
        if(await this.discard()){discarded();close();}
      });
      for(const name of ['input','change']) form.addEventListener(name,() => {
        if (summaries) {
          for (const index of complete) if (index >= current()) complete.delete(index);
          for (const [index,node] of Array.from(progress.children).entries()) {
            node.classList.toggle('is-complete',complete.has(index) && index !== current());
            node.querySelector('.intake-step-summary').textContent = summaries(index);
            node.querySelector('.intake-step-mark').textContent = complete.has(index) ? '✓' : '';
          }
        }
        if(!draft.starting)this.queue(draft);
      });
      if (preview) {
        // Discard stays away from the primary action. A single scroll owner keeps
        // the source controls and their validation messages reachable at large zoom.
        form.append(progress,body,status,add(make('div','bar create-foot'),keep,back,go));
      } else form.append(progress,body,status,add(make('div','bar create-foot'),back,go,keep,discard));
      // A press that changes the form without an input or change event is saved at once.
      // Back saves through show(), and opening a summary changes nothing that is kept.
      for(const control of form.querySelectorAll('button'))control.addEventListener('click',() => {
        if(['cancel','continue','intake-discard','intake-back'].includes(control.dataset.key))return;
        if(!draft.starting)this.keep(draft);
      });
      show(current(),false);
      this.status();
      return form;
    }
  }

  /*
MIT License

Copyright (c) 2023 Jordan-Gilliam

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
  */
  // Source adaptations of Cult UI Direction Aware Tabs and Toolbar Expandable.
  // Pinned upstream and intentional differences: docs/design/cult-controls.md.
  function cultTabs(rail, selected, previous = selected) {
    const count = rail.querySelectorAll('button').length;
    rail.classList.add('cult-tab-rail');
    let index = previous, animation = null;
    const mark = at => {
      rail.dataset.cultAt = String(at);
      rail.style.setProperty?.('--cult-count',String(count));
      rail.style.setProperty?.('--cult-at',String(at));
    };
    mark(previous);
    const move = (at, content = null) => {
      const direction = Math.sign(at - index);
      mark(at);
      if (!direction) return;
      animation?.cancel(); animation = null;
      const reduced = typeof window === 'object' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      if (!reduced && content?.animate) animation = content.animate([
        {transform:'translateX(' + (24 * direction) + 'px)',opacity:.45},
        {transform:'translateX(0)',opacity:1},
      ], {duration:400,easing:'cubic-bezier(.2,.8,.2,1)'});
      index = at;
    };
    if (previous !== selected && typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(() => {
        if (!rail.isConnected) return;
        rail.getBoundingClientRect(); // Establish the previous pill position once, after mounting.
        move(selected);
      });
    } else { mark(selected); index = selected; }
    return move;
  }

  function cultExpandable(node) {
    if (node.classList.contains('cult-expandable')) return node;
    node.classList.add('cult-expandable');
    const summary = node.querySelector('summary');
    const body = make('div','cult-expand-body');
    for (const child of Array.from(node.childNodes)) if (child !== summary) body.append(child);
    node.append(body);
    return node;
  }

  function trapSheet(event,sheet) {
    if(event.key !== 'Tab' || !sheet || sheet.hidden || document.querySelector('dialog[open]'))return;
    const stops = Array.from(sheet.querySelectorAll('button, [href], input, select, textarea, summary, [tabindex]'))
      .filter(n => !n.disabled && n.tabIndex >= 0 && !n.closest('[hidden]') && !n.closest('[inert]')
        && (n.tagName === 'SUMMARY' || !n.closest('details:not([open])'))
        && (typeof n.getClientRects !== 'function' || n.getClientRects().length)
        && !(n.type === 'radio' && !n.checked && n.name && sheet.querySelector(
          'input[type="radio"][name="' + n.name + '"]:checked')));
    const active=document.activeElement, inside=sheet.contains(active) && active !== sheet;
    if(!stops.length){event.preventDefault();sheet.focus();}
    else if(event.shiftKey && (!inside || active === stops[0])){event.preventDefault();stops.at(-1).focus();}
    else if(!event.shiftKey && (!inside || active === stops.at(-1))){event.preventDefault();stops[0].focus();}
  }

  // Shared content-only approval. Rendering and design belong to the adapter after
  // the exact version shown here has been accepted by the person.
  //
  // A change typed in the box is never dropped by Approve: it asks whether to send it first
  // or approve without it. With `onEdit`, each slide's title, points and speaker notes are
  // boxes the person corrects in place, with no assistant: `edits` is the slides as edited so
  // far (or null), onEdit(slides) is told each change, and onDecision gets the edited slides
  // as a third argument (null when nothing changed). `toolbar` says the studio shows Approve
  // as its toolbar's filled action, so the panel's own is not filled. The panel's `decide`
  // makes a decision as its own buttons do, for that toolbar button.
  class ReviewDraft extends Intake {
    constructor(request, basis) {
      super(request);this.basis=basis;this.conflict=null;this.restored=false;this.notify=()=>{};this.stale=false;this.latest=null;this.recovery=null;
      this.state={basis,edits:null,note:'',selected:0,notes_open:false};
    }
    status(){this.notify(this);}
    async load(){
      const saved=await super.load();
      if(!this.restored){
        this.restored=true;
        if(saved?.basis&&saved.basis!==this.basis)this.conflict=saved;
        else if(saved)Object.assign(this.state,saved,{basis:this.basis});
      }
      return this.state;
    }
    failed(error){if(error.status===409){this.stale=true;this.problem='';this.latest=null;this.recovery=JSON.parse(JSON.stringify(this.state));}}
    async compareLatest(){
      try {this.latest=await this.request({action:'read'});this.problem='';return true;}
      catch(error){this.problem=error.message||'Latest corrections could not be read. Your local corrections are kept.';return false;}
      finally {this.status();}
    }
    useLatest(){
      if(!this.latest)return false;
      const held=this.latest;this.revision=held.revision;this.saved=held.draft;this.encoded={};
      for(const [key,value] of Object.entries(held.draft||{}))this.encoded[key]=JSON.stringify(value);
      this.pending=null;clearTimeout(this.timer);this.timer=null;this.stale=false;this.problem='';
      this.conflict=held.draft?.basis&&held.draft.basis!==this.basis?held.draft:null;
      Object.assign(this.state,{basis:this.basis,edits:null,note:'',selected:0,notes_open:false},this.conflict?{}:held.draft||{});
      this.latest=null;this.status();return true;
    }
    queueReview(){if(!this.conflict&&!this.stale)this.queue(this.state);else this.status();}
    async write(){await this.load();if(this.conflict||this.stale){this.pending=null;this.status();return false;}return super.write();}
    async discardReview(){
      if(this.stale){this.status();return false;}
      if(this.conflict)this.pending=null;
      const done=await super.discard();
      if(done){this.conflict=null;Object.assign(this.state,{basis:this.basis,edits:null,note:'',selected:0,notes_open:false});}
      this.status();return done;
    }
  }

  function slideContent({slides, label, note = '', onNote = () => {}, onDecision, edits = null,
    onEdit = null, sketch = null, toolbar = false, persistence = null, separateDesign = false}) {
    const box = add(make('section', 'paper slide-text-review'),
      make('h2', 'doc-title', label || 'Review slide text'));
    if (separateDesign) box.append(make('p','quiet','Approve the words and speaker notes. Design is a separate choice.'));
    const editing = typeof onEdit === 'function';
    const given = JSON.stringify(slides || []);
    const work = editing ? JSON.parse(Array.isArray(edits) ? JSON.stringify(edits) : given) : null;
    const edited = () => editing && JSON.stringify(work) !== given;
    const saved=make('p','quiet field-hint');saved.setAttribute('role','status');
    const earlier=make('div','paper callout');earlier.hidden=true;
    let selected=0, notesOpen=false;
    const remember=()=>{if(persistence){Object.assign(persistence.state,{basis:persistence.basis,edits:edited()?work:null,note:text.value,selected,notes_open:notesOpen});persistence.queueReview();}};
    if (editing) box.append(make('p', 'quiet', 'Edit the words directly or ask for changes.'));
    const items = make('ol', 'slide-text-list');
    // A box of one slide's words, named for its slide. Its words go into the edited slides.
    let boxes = 0;
    const wordBox = (slide, number, name, value, long, put) => {
      const id = 'slide-text-' + (++boxes);
      const field = make('label', 'field');
      field.htmlFor = id;
      const input = make(long ? 'textarea' : 'input', 'input');
      input.id = id;
      if (long) input.rows = 2; else input.type = 'text';
      input.value = value || '';
      input.dataset.key = 'slide-text ' + number + ' ' + name;
      input.addEventListener('input', () => { put(input.value); onEdit(edited() ? work : null);remember(); });
      return add(field, add(make('span', 'field-label', name), make('span', 'offscreen', ' of slide ' + number)), input);
    };
    const all=()=>editing?work:slides||[];
    const picker=make('select','input');picker.setAttribute('aria-label','Slide to review');picker.dataset.key='slide-text-picker';
    const before=make('button','button','Previous slide'),next=make('button','button','Next slide');before.type=next.type='button';
    before.dataset.key='slide-text-previous';next.dataset.key='slide-text-next';
    const position=make('p','quiet');position.setAttribute('role','status');
    const navigation=add(make('div','bar slide-navigation'),picker,before,next);
    function selectSlide(index,focus=false){
      selected=Math.max(0,Math.min(index,all().length-1));drawSlide();remember();
      if(focus){const heading=items.querySelector('h3');heading?.focus({preventScroll:true});}
    }
    picker.addEventListener('change',()=>selectSlide(Number(picker.value)));
    before.addEventListener('click',()=>selectSlide(selected-1,true));next.addEventListener('click',()=>selectSlide(selected+1,true));
    function drawSlide(){
      const list=all();picker.replaceChildren();
      list.forEach((slide,index)=>{const option=make('option','',(index+1)+'. '+(slide.title||'Untitled slide'));option.value=String(index);picker.append(option);});
      picker.value=String(selected);before.disabled=selected<=0;next.disabled=selected>=list.length-1;
      position.textContent='Slide '+(selected+1)+' of '+list.length+(list.length>1?' · Approval covers all slides.':'');
      items.replaceChildren();boxes=0;
      const slide=list[selected];if(!slide)return;
      const index=selected;
      const number = index + 1;
      const row = make('li', 'slide-text-item');row.value=number;
      const currentTitle=make('h3','row-title','Slide '+number);currentTitle.tabIndex=-1;row.append(currentTitle);
      if (editing) row.append(wordBox(slide, number, 'Title', slide.title, false, (value) => { slide.title = value; }));
      else row.append(make('h3', 'row-title', slide.title || 'Untitled slide'));
      for (const key of ['subtitle', 'detail', 'focal', 'caveat', 'source']) {
        if (typeof slide[key] === 'string' && slide[key].trim()) row.append(make('p', 'desk-plain', slide[key]));
      }
      const points = make(editing ? 'div' : 'ul', editing ? 'fields' : 'outline-points');
      (slide.points || []).forEach((point, at) => {
        if (!editing) {
          const text = typeof point === 'string' ? point : [point.label, point.text].filter(Boolean).join(': ');
          points.append(make('li', '', text));
          return;
        }
        const name = 'Point ' + (at + 1);
        if (typeof point === 'string') { points.append(wordBox(slide, number, name, point, true, (value) => { slide.points[at] = value; })); return; }
        if (point && point.label) points.append(wordBox(slide, number, name + ' label', point.label, false, (value) => { point.label = value; }));
        if (point && typeof point.text === 'string') points.append(wordBox(slide, number, name, point.text, true, (value) => { point.text = value; }));
      });
      if (points.children.length) row.append(points);
      if (sketch && document.createElementNS) row.append(sketch(slide,index,list.length));
      if (editing) {const notes=add(make('details','outline-notes'),make('summary','','Speaker notes and delivery'),wordBox(slide, number, 'Speaker notes', slide.notes, true, (value) => { slide.notes = value; }));notes.open=notesOpen;notes.addEventListener('toggle',()=>{notesOpen=notes.open;remember();});row.append(notes);}
      else if (slide.notes) row.append(add(make('details', 'outline-notes'), make('summary', '', 'Speaker notes'), make('p', 'desk-plain', slide.notes)));
      items.append(row);
    }
    const field = make('label', 'field');
    const text = make('textarea', 'input'); text.value = note; text.rows = 3;
    text.dataset.key = 'slide-text-note';
    add(field, make('span', 'field-label', 'Changes to slide text'), text);
    const problem = make('p', 'problem'); problem.setAttribute('role', 'alert');
    const actions = make('div', 'bar');
    const ask = make('button', 'button', 'Ask for changes');
    const approve = make('button', 'button' + (toolbar ? '' : ' button-filled'), separateDesign ? 'Approve slide text' : 'Approve text & design deck');
    ask.type = approve.type = 'button';
    ask.dataset.key = 'slide-text-changes';
    approve.dataset.key = 'slide-text-approve';
    // Approve with a change still typed asks first: send it, or approve without it.
    const pending = make('div', 'paper callout slide-text-pending');
    pending.setAttribute('role', 'group');
    pending.setAttribute('aria-label', 'Your typed change');
    pending.hidden = true;
    const sendFirst = make('button', 'button', 'Send these changes first');
    const without = make('button', 'button', 'Approve without them');
    sendFirst.type = without.type = 'button';
    sendFirst.dataset.key = 'slide-text-send-first';
    without.dataset.key = 'slide-text-without';
    add(pending, make('p', '', 'You typed a change to the slide text. Send these changes first, or approve without them?'), add(make('div', 'bar'), sendFirst, without));
    const controls = [ask, approve, text, sendFirst, without];
    let busy = false, feedback = null;
    const off = (state) => { busy = state;for(const control of box.querySelectorAll('input,textarea,select,button'))control.disabled=state;for(const control of controls)control.disabled=state;if(!state){before.disabled=selected<=0;next.disabled=selected>=all().length-1;} };
    text.addEventListener('input', () => { onNote(text.value);remember();if (!text.value.trim()) pending.hidden = true; });
    async function decide(kind, typed = 'ask') {
      if (busy) return;
      if(persistence){await persistence.load();if(persistence.conflict||persistence.stale){persistence.status();return;}}
      if (kind === 'changes' && !text.value.trim()) { problem.textContent = 'Say what should change in the slide text.'; if (feedback) feedback.open = true; text.focus(); return; }
      if (kind === 'approve' && typed === 'ask' && text.value.trim()) {
        problem.textContent = ''; pending.hidden = false; sendFirst.focus();
        // Asked from the toolbar, the question is far down: it is brought to the middle, clear of
        // the toasts at the foot of a phone.
        if (typeof pending.scrollIntoView === 'function') pending.scrollIntoView({ block: 'center' });
        return;
      }
      if (kind === 'approve' && typed === 'drop') { text.value = ''; onNote(''); }
      pending.hidden = true;
      off(true); problem.textContent = '';
      try {
        if(persistence){remember();if(!await persistence.keep(persistence.state))throw Error(persistence.problem||'The corrections could not be saved. Copy your changes before reloading.');}
        const said = kind === 'changes' ? text.value.trim() : null;
        if (editing) await onDecision(kind, said, edited() ? work : null);
        else await onDecision(kind, said);
        if(persistence)await persistence.discardReview();
      }
      catch (error) { if(persistence&&error.status===409)persistence.failed(error);problem.textContent = persistence?.stale||persistence?.problem ? '' : error.message; }
      finally { off(false);persistence?.status(); }
    }
    ask.addEventListener('click', () => decide('changes'));
    approve.addEventListener('click', () => decide('approve'));
    sendFirst.addEventListener('click', () => decide('changes'));
    without.addEventListener('click', () => decide('approve', 'drop'));
    box.decide = decide;
    feedback = add(make('details','outline-notes'),make('summary','','Ask your assistant for slide-text changes'),field); feedback.open=Boolean(note);
    if (separateDesign) add(box,add(actions,approve,ask),pending,problem,navigation,position,items,feedback,earlier,saved);
    else add(box,navigation,position,items,feedback,earlier,saved,problem,add(actions,ask,approve),pending);
    drawSlide();
    if(persistence){
      const save=make('button','button','Save corrections'),discard=make('button','button button-quiet','Discard corrections');save.type=discard.type='button';
      box.append(add(make('div','bar'),save,discard));
      const recovery=make('div','paper callout');recovery.hidden=true;box.append(recovery);
      const hydrate=()=>{const value=persistence.state;if(editing){work.splice(0,work.length,...JSON.parse(JSON.stringify(Array.isArray(value.edits)?value.edits:slides||[])));onEdit(edited()?work:null);}text.value=value.note||'';onNote(text.value);selected=Math.max(0,Math.min(value.selected||0,all().length-1));notesOpen=!!value.notes_open;drawSlide();};
      const show=()=>{
        saved.textContent=persistence.stale?(persistence.problem||'Corrections changed in another tab. Your local edits are kept below.'):persistence.conflict?'Earlier corrections need your review.':persistence.problem||((persistence.pending||persistence.writing)?'Saving corrections…':(persistence.saved?'Review draft saved privately. No design work started.':'No local corrections yet. Design waits for approval.'));
        saved.className=persistence.problem?'problem':'quiet field-hint';
        earlier.hidden=!persistence.conflict;
        if(!busy){for(const control of items.querySelectorAll('input,textarea'))control.disabled=Boolean(persistence.conflict||persistence.stale);text.disabled=ask.disabled=approve.disabled=save.disabled=Boolean(persistence.conflict||persistence.stale);discard.disabled=persistence.stale;}
        recovery.hidden=!persistence.recovery;
        if(persistence.recovery){
          const local=make('textarea','input');local.readOnly=true;local.rows=6;local.setAttribute('aria-label','All local corrections');local.value=JSON.stringify(persistence.recovery,null,2);
          const copy=make('button','button','Copy all local corrections');copy.type='button';
          copy.addEventListener('click',async()=>{local.focus();local.select?.();try{await navigator.clipboard.writeText(local.value);copy.textContent='Copied all local corrections';}catch(_){copy.textContent='Selected — copy the complete text';}});
          const compare=make('button','button','Compare latest corrections');compare.type='button';
          compare.addEventListener('click',async()=>{compare.disabled=true;await persistence.compareLatest();});
          recovery.replaceChildren(make('h3','row-title','Recover your corrections'),make('p','','All local slides and feedback are kept here for copying. Copy before closing or reloading this page. Load the latest saved version, then paste any corrections you want to keep into its slide fields. Nothing is merged automatically.'),local,copy);
          if(persistence.stale)recovery.append(compare);
          if(persistence.stale&&persistence.latest){
            const remote=persistence.latest.draft||{},left=persistence.recovery.edits||slides||[],right=remote.edits||slides||[];
            const differences=[];for(let i=0;i<Math.max(left.length,right.length);i++)if(JSON.stringify(left[i])!==JSON.stringify(right[i]))differences.push(String(i+1));
            recovery.append(make('p','', 'Different slides: '+(differences.join(', ')||'none')+'. Feedback '+((persistence.recovery.note||'')===(remote.note||'')?'matches.':'differs.')+(remote.basis&&remote.basis!==persistence.basis?' The saved version belongs to an earlier outline.':'')));
            const latest=make('textarea','input');latest.readOnly=true;latest.rows=6;latest.setAttribute('aria-label','Latest saved corrections');latest.value=JSON.stringify(remote,null,2);recovery.append(latest);
            const use=make('button','button','Use latest corrections');use.type='button';use.addEventListener('click',async()=>{if(!await confirmInPlace(use,{message:'Load the latest saved corrections into this review? Your local recovery copy stays below. No corrections will be overwritten on the server.',action:'Use latest corrections',keep:'Keep mine',danger:false}))return;persistence.useLatest();hydrate();problem.textContent='';show();});recovery.append(use);
          }
        }
        if(persistence.conflict){const value=persistence.conflict;const content=make('textarea','input');content.readOnly=true;content.rows=6;content.setAttribute('aria-label','Earlier saved corrections');content.value=(value.edits||[]).map((slide,i)=>(i+1)+'. '+slide.title+'\n'+(slide.points||[]).map(p=>typeof p==='string'?p:[p.label,p.text].filter(Boolean).join(': ')).join('\n')+'\n'+(slide.notes||'')).join('\n\n')+'\nFeedback: '+(value.note||'');earlier.replaceChildren(make('p','','The outline changed after these corrections were saved. Copy the corrections you need, then discard this earlier draft to review the current outline.'),content);}
      };
      persistence.notify=show;
      save.addEventListener('click',async()=>{remember();await persistence.keep(persistence.state);problem.textContent='';show();});
      discard.addEventListener('click',async()=>{if(!await confirmInPlace(discard,{message:'Discard these saved corrections and use the current outline? The outline and approved files are kept.',action:'Discard corrections'}))return;if(await persistence.discardReview()){hydrate();problem.textContent='';}show();});
      if(persistence.restored){hydrate();show();}
      else {off(true);persistence.load().then(()=>{if(!box.isConnected)return;hydrate();off(false);show();}).catch(error=>{problem.textContent=error.message;off(false);});}
    }
    return box;
  }

  // Words compared by a longest common subsequence, after the words both texts start and end
  // with are set aside; a comparison over about four million word pairs is shown side by side.
  function words(text) { return String(text || '').split(/\s+/).filter(Boolean); }
  function diffWords(before, after) {
    const a = words(before), b = words(after);
    if (a.length > DIFF_LIMIT || b.length > DIFF_LIMIT) return null;
    let head = 0; while (head < a.length && head < b.length && a[head] === b[head]) head++;
    let tail = 0; while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail++;
    const x = a.slice(head, a.length - tail), y = b.slice(head, b.length - tail);
    if (x.length * y.length > DIFF_LIMIT * 1000) return null;
    const cols = y.length + 1, table = new Uint16Array((x.length + 1) * cols);
    for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) table[i * cols + j] = x[i] === y[j] ? table[(i + 1) * cols + j + 1] + 1 : Math.max(table[(i + 1) * cols + j], table[i * cols + j + 1]);
    const out = [], push = (op, word) => { const last = out[out.length - 1]; if (last && last.op === op) last.text += ' ' + word; else out.push({ op, text: word }); };
    for (const word of a.slice(0, head)) push('same', word);
    let i = 0, j = 0;
    while (i < x.length && j < y.length) { if (x[i] === y[j]) { push('same', x[i]); i++; j++; } else if (table[(i + 1) * cols + j] >= table[i * cols + j + 1]) { push('removed', x[i]); i++; } else { push('added', y[j]); j++; } }
    while (i < x.length) push('removed', x[i++]); while (j < y.length) push('added', y[j++]);
    for (const word of a.slice(a.length - tail)) push('same', word);
    return out;
  }
  function age(at) { const then = Date.parse(at || ''); if (!then) return ''; const minutes = Math.round((Date.now() - then) / 60000); if (minutes < 1) return 'just now'; if (minutes < 60) return minutes + (minutes === 1 ? ' minute ago' : ' minutes ago'); const hours = Math.round(minutes / 60); if (hours < 24) return hours + (hours === 1 ? ' hour ago' : ' hours ago'); const days = Math.round(hours / 24); return days + (days === 1 ? ' day ago' : ' days ago'); }

  // The adapter a studio passes to kit():
  //   ui        button(label, action, kind), card(title, ...nodes), pickCard(title, says,
  //             action), choice(label, options, held, key, changed), disclosure(label,
  //             ...nodes), bead(state), openSheet(title, ...nodes), closeSheet(), toast(text),
  //             notice(text, isError), busy(control, label, action), narrow()
  //   api(route, data)  the page's request; throws Error(message) when refused
  //   routes    route names: view, save, versions, restore, note, revise, selection, stop,
  //             retry, finish, apply, skip, proofread
  //   share(id)         the keepalive request when the person leaves
  //   canEdit(held), current(held), page()
  //   hooks     render(held), refresh(held, before), reload(held), beforeJob(held); and, when
  //             the studio has them: beforeFlush(held), saved(held, part, text),
  //             versionNote(version), extra(held, part), left(held, part, card),
  //             started(held, view), landed(held, job), listLead(held) (a node shown
  //             above the tools), groupAfter(held, group) (a node
  //             shown after a Finishing group's tools, such as a choice about that group)
  //   parts     title(view, part), textOf(view, part), nameOf(view, part), single(part),
  //             noted(view, part)
  //   words()   {thing, sources, doing, steps, named, withOpening, chain, ready(tab)}
  //   tools(held)  visible Finishing tools in panel order. tools() returns the full catalog.
  //   progress  stopped(held), show(held)
  // `held` is the studio's screen state for one item, with the field names Blog Studio's desk
  // uses: view, pending, status, stale, saving, saved, session, bar, selection, asking, notes,
  // wholeNote, wholeGo, finish, panel, panelKey, panelStale, panelUnder, cards, wholeCard, tab
  // ('draft' shows the part cards), watching, startWatching and dismissed.
  function kit(a) {
    const k = {};

    // A version compared with the current text: struck words in the version only, marked
    // words added since; too long to compare word by word, the two side by side.
    k.compare = (before, after) => {
      const found = diffWords(before, after), box = make('div', 'paper desk-compare');
      if (!found) { box.append(add(make('div', 'desk-side'), make('h3', 'sheet-part', 'Before'), make('p', 'desk-plain', before)), add(make('div', 'desk-side'), make('h3', 'sheet-part', 'Now'), make('p', 'desk-plain', after))); return box; }
      const text = make('p', 'desk-plain'); text.setAttribute('aria-label', 'Changes from this version to the current text');
      found.forEach((piece, index) => { if (index) text.append(document.createTextNode(' ')); text.append(make(piece.op === 'same' ? 'span' : piece.op === 'added' ? 'ins' : 'del', piece.op === 'same' ? '' : piece.op === 'added' ? 'diff-add' : 'diff-remove', piece.text)); });
      return add(box, text);
    };
    // Before and after side by side: struck words only before, marked words only after.
    k.sides = (before, after) => {
      const found = diffWords(before, after), box = make('div', 'desk-sides');
      const side = (title, shown) => add(make('div', 'paper desk-side'), make('h4', 'sheet-part', title), shown);
      const was = make('p', 'desk-plain'), now = make('p', 'desk-plain');
      if (!found) { was.textContent = before; now.textContent = after; }
      else {
        let x = 0, y = 0; for (const piece of found) {
          if (piece.op !== 'added') { if (x++) was.append(document.createTextNode(' ')); was.append(piece.op === 'removed' ? make('del', 'diff-remove', piece.text) : make('span', '', piece.text)); }
          if (piece.op !== 'removed') { if (y++) now.append(document.createTextNode(' ')); now.append(piece.op === 'added' ? make('ins', 'diff-add', piece.text) : make('span', '', piece.text)); }
        }
      }
      if (!String(before).trim()) was.textContent = '(Nothing yet)';
      if (!String(after).trim()) now.textContent = '(Removed)';
      return add(box, side('Before', was), side('After', now));
    };

    // A hook the studio may leave out.
    const hook = (name, ...x) => { const found = a.hooks && a.hooks[name]; return typeof found === 'function' ? found(...x) : undefined; };
    const stale = error => /changed since/.test(error.message);

    // Saving as you type: one second after the last keystroke, against the revision last
    // seen, with the editing session's token; one save at a time, each against the latest.
    k.typed = (held, part, text) => {
      held.pending[part] = { text, timer: held.pending[part]?.timer };
      if (held.pending[part].timer && typeof clearTimeout === 'function') clearTimeout(held.pending[part].timer);
      held.pending[part].timer = setTimeout(() => k.save(held, part), SAVE_WAIT);
      if (held.status) held.status.textContent = 'Saving…';
    };
    k.save = async (held, part) => {
      if (!held.pending[part] || held.stale) return;
      while (held.saving) await held.saving;
      const pending = held.pending[part]; if (!pending || held.stale) return;
      const text = pending.text;
      held.saving = (async () => {
        try {
          const view = await a.api(a.routes.save, { id: held.id, seen: held.view.revision, part, text, session: held.session });
          if (held.pending[part]?.text === text) delete held.pending[part];
          const before = held.view; held.view = view; held.saved = 'Saved.';
          if (held.status && !held.stale) held.status.textContent = 'Saved.';
          k.counts(held);
          await hook('saved', held, part, text);  // The studio's own follow-up, such as a pasted image.
          // A job starting or ending, or parts added, removed or moved elsewhere, is drawn.
          const order = found => (found?.sections || []).map(section => section.id).join(',');
          if ((!!before.working !== !!view.working || order(before) !== order(view)) && a.current(held)) a.hooks.refresh(held, before);
        } catch (error) {
          if (stale(error)) { held.stale = true; k.stale(held); }
          else if (held.status) held.status.textContent = error.message + ' Your text is kept here.';
        } finally { held.saving = null; }
      })();
      await held.saving;
      if (held.pending[part] && held.pending[part].text !== text && !held.stale) return k.save(held, part);
    };
    k.flush = async held => {
      await hook('beforeFlush', held);  // The studio's own editors first.
      for (const part of Object.keys(held.pending)) { if (held.pending[part]?.timer && typeof clearTimeout === 'function') clearTimeout(held.pending[part].timer); await k.save(held, part); }
    };
    // Each part card's History button follows the view's version counts.
    k.counts = held => { for (const card of a.page().querySelectorAll('.desk-part')) { const count = (held.view.versions || {})[card.dataset.part] || 0, button = card.querySelectorAll('button')[0]; if (button && /^History/.test(button.textContent)) { button.textContent = count ? 'History (' + count + ')' : 'History'; button.disabled = !count; } } };
    // Changed in another window or job: the save state says so, with Reload.
    k.stale = held => {
      if (!held.status) return; held.status.className = 'desk-save-state decision-notice desk-stale';
      held.status.replaceChildren(make('span', '', 'This ' + a.words().thing + ' changed in another window or job. Reload to see the latest; your unsaved text is shown until you do. '), a.ui.button('Reload', async () => { await a.hooks.reload(held); }, 'filled'));
    };
    // Leaving the desk, or hiding its tab, shares the edits typing kept on this computer.
    k.share = async held => { if (!held) return; try { await k.flush(held); await a.share(held.id); } catch (_) { /* Shared with the next change instead. */ } };

    // History: each kept version with its words compared to the current text, and Restore.
    k.history = async (held, part) => {
      await k.flush(held);
      const found = await a.api(a.routes.versions + '?' + new URLSearchParams({ id: held.id, part }));
      const current = a.parts.textOf(held.view, part), list = make('div', 'desk-versions'), compare = make('div', 'desk-compare-area');
      const sources = a.words().sources || {};
      found.versions.forEach((version, index) => {
        const note = hook('versionNote', version) || '';
        const row = add(make('div', 'desk-version'), add(make('div', 'row-text'), make('h3', 'row-title', sources[version.source] || 'Earlier text'), make('p', 'quiet', [age(version.at), version.words + (version.words === 1 ? ' word' : ' words')].filter(Boolean).join(' · ')), note ? make('p', 'quiet', note) : null));
        const restore = a.ui.button('Restore', async control => {
          await a.ui.busy(control, 'Restoring…', async () => {
            try { held.view = await a.api(a.routes.restore, { id: held.id, seen: held.view.revision, part, index }); delete held.pending[part]; a.ui.closeSheet(); a.ui.toast('Restored. The text it replaced is in History.'); a.hooks.render(held); }
            catch (error) { if (stale(error)) { a.ui.closeSheet(); held.stale = true; k.stale(held); } else a.ui.notice(error.message, true); }
          });
        });
        restore.disabled = !a.canEdit(held) || !!held.view.working;
        row.append(add(make('div', 'bar'), a.ui.button('Compare', () => { compare.replaceChildren(make('h3', 'sheet-part', 'This version compared with now'), make('p', 'quiet', 'Struck words are in this version only; marked words were added since.'), k.compare(version.text, current)); }), restore));
        list.append(row);
      });
      a.ui.openSheet('History of ' + a.parts.nameOf(held.view, part), found.versions.length ? list : make('p', '', 'Nothing kept yet.'), compare);
    };

    // A small bar for the selected passage: Rephrase, Shorten, Expand, Fix and Ask….
    k.selected = (held, part, input) => {
      // The selection without the spaces around it, and where it starts in the saved text (a
      // part is kept without its leading spaces), so a repeated word is the one chosen.
      const value = input.value; let start = input.selectionStart, end = input.selectionEnd;
      if (typeof start !== 'number' || typeof end !== 'number') start = end = 0;
      while (start < end && /\s/.test(value[start])) start++; while (end > start && /\s/.test(value[end - 1])) end--;
      const text = value.slice(start, end), lead = value.length - value.replace(/^\s+/, '').length;
      if (!text || held.view.working || !a.canEdit(held)) { if (held.bar && !held.asking) held.bar.hidden = true; return; }
      held.selection = { part, text, start: start - lead }; held.selectionInput = input; held.asking = false; k.barContent(held); held.bar.hidden = false;
    };
    k.selectionBar = held => { const bar = make('div', 'desk-selection glass'); bar.setAttribute('role', 'toolbar'); bar.setAttribute('aria-label', 'Change the selected text'); bar.hidden = true; held.bar = bar; k.barContent(held); return bar; };
    k.barContent = held => {
      const bar = held.bar; if (!bar) return;
      const run = (action, instruction = '') => async control => { const chosen = held.selection; if (!chosen) return; await k.job(held, control, a.routes.selection, { part: chosen.part, text: chosen.text, start: chosen.start, action, ...(action === 'ask' ? { instruction } : {}) }, () => { held.selection = null; held.asking = false; }); };
      if (held.asking) {
        const box = make('input', 'input'); box.type = 'text'; box.maxLength = 2000; box.placeholder = 'What should change?'; box.setAttribute('aria-label', 'What should change in the selected text?');
        const go = a.ui.button('Go', async control => { const instruction = box.value.trim(); if (!instruction) { a.ui.notice('Say what to do with the passage.', true); box.focus({ preventScroll: true }); return; } await run('ask', instruction)(control); }, 'filled');
        const closeAsk = () => {
          held.asking = false; held.selection = null; bar.hidden = true;
          if (held.selectionInput && held.selectionInput.isConnected !== false && typeof held.selectionInput.focus === 'function') held.selectionInput.focus({ preventScroll: true });
        };
        const cancel = a.ui.button('Cancel', closeAsk);
        box.addEventListener('keydown', event => {
          if (event.key === 'Enter') { event.preventDefault(); go.click(); }
          else if (event.key === 'Escape') { event.preventDefault(); closeAsk(); }
        });
        bar.replaceChildren(box, go, cancel);
        if (typeof box.focus === 'function') box.focus({ preventScroll: true });
        return;
      }
      const extra = a.selectionActions?.(held.view) || [];
      bar.replaceChildren(...SELECTION.map(([action, label]) => a.ui.button(label, run(action))),
        ...extra.map(([label, instruction]) => a.ui.button(label, run('ask', instruction))),
        a.ui.button('Ask…', () => { held.asking = true; k.barContent(held); }));
    };

    // A Finishing tool by its key; nothing reads a tool by its place in the list.
    k.tool = key => (a.tools() || []).find(tool => tool.key === key) || null;
    // Whether the job under way changes this part: its own, or every section (and the
    // opening too for the kinds the studio names in words().withOpening).
    k.workingIn = (view, part) => { const job = view?.working; if (!job) return false; return job.part === part || job.part === 'sections' && !a.parts.single(part) && (part !== 'opening' || (a.words().withOpening || []).includes(job.kind)); };
    // The toolbar's line for the job under way: a note for the whole draft says which
    // section of how many; a kind in words().named says which part.
    k.statusWords = held => {
      const view = held.view, job = view.working; if (!job) return '';
      const chain = (a.words().chain || []).includes(job.kind);
      if (chain && job.part === 'opening') return 'Revising ' + a.parts.nameOf(view, 'opening') + '…';
      if (chain && job.total) return 'Revising section ' + (job.index + 1) + ' of ' + job.total + '…';
      const said = a.words();
      return ((said.doing || {})[job.kind] || 'Working') + ((said.named || []).includes(job.kind) ? ' ' + a.parts.nameOf(view, job.part) : '') + '…';
    };
    // What the last job left: a note for the whole draft that missed some sections, a result
    // not applied, or a job that failed, with Dismiss.
    k.problem = held => {
      const last = (held.view.jobs || []).at(-1); if (!last || held.dismissed === last.id) return null;
      const dismiss = () => a.ui.button('Dismiss', () => { held.dismissed = last.id; a.hooks.render(held); });
      const chain = held.view.chain;
      if (last.chain && chain) {
        if (chain.working || !chain.problems.length) return null;
        const opening = a.parts.nameOf(held.view, 'opening'), named = opening.charAt(0).toUpperCase() + opening.slice(1);
        return add(make('div', 'decision-notice desk-problem'), add(make('div', ''), make('p', '', chain.total === 1 && chain.problems[0].part === 'opening' ? 'Your note was not applied:' : 'Revised ' + chain.revised + ' of ' + chain.total + ' sections for your note. These were not:'), add(make('ul', 'gap-items'), ...chain.problems.map(problem => make('li', '', (problem.part === 'opening' ? named : '“' + problem.heading + '”') + ': ' + problem.error)))), dismiss());
      }
      const failed = last.status === 'failed' || last.status === 'ready' && last.applied === false; if (!failed || !last.error) return null;
      const tool = /^finish-/.test(last.kind || '') ? k.tool(last.kind.slice(7)) : null;
      return add(make('div', 'decision-notice desk-problem'), make('p', '', (tool ? tool.name + ' did not finish: ' : last.status === 'failed' ? 'The last change could not finish: ' : 'The last change was not applied: ') + last.error), dismiss());
    };
    // The note for the whole draft: each section revised for it in turn.
    k.whole = held => {
      const thing = a.words().thing, card = a.ui.card('Note for the whole ' + thing);
      const box = make('textarea', 'input'); box.id = 'desk-whole-note'; box.rows = 2; box.maxLength = 4000; box.setAttribute('aria-label', 'Note for the whole ' + thing); box.value = held.wholeNote || ''; box.placeholder = 'For example: tighten throughout, or make it more casual.';
      box.addEventListener('input', () => { held.wholeNote = box.value; });
      const go = a.ui.button('Revise the ' + thing, async control => { const text = (held.wholeNote || '').trim(); if (!text) { a.ui.notice('Write the note for the whole ' + thing + '.', true); return; } await k.job(held, control, a.routes.revise, { note: text }, () => { held.wholeNote = ''; }); }, 'filled');
      go.disabled = !a.canEdit(held) || !!held.view.working; held.wholeGo = go;
      return add(card, box, make('p', 'quiet field-hint', 'Each section is revised for the note with the whole ' + thing + ' in view. Your text is kept as a version first.'), add(make('div', 'bar'), go));
    };
    // A part's card: its name and History, its text typed in place (one line for a single
    // part), what the studio adds under it, feedback on it, the job working on it, and for a
    // part that takes a note, the note box with Rewrite or Write again.
    k.part = (held, part) => {
      const view = held.view, working = k.workingIn(view, part), noted = a.parts.noted(view, part), single = a.parts.single(part), title = a.parts.title(view, part);
      const card = make('section', 'card desk-part' + (working ? ' desk-working' : '')); card.dataset.part = part;
      const heading = make('h2', 'card-title', title);
      const count = (view.versions || {})[part] || 0, history = a.ui.button(count ? 'History (' + count + ')' : 'History', () => k.history(held, part)); history.disabled = !count;
      card.append(add(make('div', 'desk-part-head'), heading, history));
      const text = held.pending[part]?.text ?? a.parts.textOf(view, part);
      const input = make(single ? 'input' : 'textarea', 'input desk-text'); input.value = text; input.setAttribute('aria-label', noted ? 'Text of ' + title : title);
      if (single) { input.type = 'text'; input.maxLength = 500; } else { input.rows = Math.min(24, Math.max(3, Math.ceil(text.length / 90) + text.split('\n').length)); }
      input.readOnly = working || !a.canEdit(held); card.deskInput = input;
      input.addEventListener('input', () => k.typed(held, part, input.value));
      input.addEventListener('select', () => k.selected(held, part, input));
      if (!single) {
        input.addEventListener('mouseup', () => k.selected(held, part, input));
        input.addEventListener('keyup', event => {
          // Escape in Ask returns focus here on keydown. Its keyup is not a new selection.
          if (event?.key === 'Escape') {
            if (held.bar) held.bar.hidden = true;
            held.selection = null;
            return;
          }
          k.selected(held, part, input);
        });
      }
      card.append(input);
      const extra = hook('extra', held, part); if (extra) card.append(extra);
      const comments = k.comments(held, part); if (comments) card.append(comments);
      if (working) { const note = make('p', 'desk-working-note', 'Working on this section'); note.setAttribute('role', 'status'); card.append(note); card.deskWorkingNotes = [note]; if (view.working.note) { const said = make('p', 'quiet', 'Your note: ' + view.working.note); card.append(said); card.deskWorkingNotes.push(said); } }
      if (noted) {
        const typed = (held.notes || {})[part] || '', row = make('div', 'desk-note');
        const box = make('textarea', 'input desk-note-text'); box.rows = typed.includes('\n') ? 4 : 1; box.maxLength = 4000; box.value = typed; box.placeholder = 'How should this change?'; box.setAttribute('aria-label', 'How should ' + title + ' change?');
        const go = a.ui.button(typed.trim() ? 'Rewrite' : 'Write again', async control => { const note = ((held.notes || {})[part] || '').trim(); await k.job(held, control, a.routes.note, { part, note }, () => { if (held.notes) delete held.notes[part]; }); });
        go.disabled = !a.canEdit(held) || !!view.working; card.deskGo = go;
        box.addEventListener('input', () => { held.notes = held.notes || {}; held.notes[part] = box.value; go.textContent = box.value.trim() ? 'Rewrite' : 'Write again'; });
        card.append(add(row, box, go));
      }
      card.addEventListener('focusout', () => hook('left', held, part, card));
      return card;
    };
    // Notes and selection edits start a job; the desk follows it until it ends.
    k.job = async (held, control, route, data, done) => {
      await a.ui.busy(control, 'Starting…', async () => {
        try {
          await k.flush(held); await a.hooks.beforeJob(held); if (held.stale) return;
          const before = held.view; held.view = await a.api(route, { id: held.id, seen: held.view.revision, ...data }); if (done) done();
          a.hooks.refresh(held, before); k.watch(held);
        } catch (error) { if (stale(error)) { held.stale = true; k.stale(held); } else a.ui.notice(error.message, true); }
      });
    };
    k.watch = held => {
      if (!held.view.working || held.watching) return; held.watching = true;
      // A failed read is tried again, each wait twice the last up to WATCH_MOST, and the
      // first answer puts it back to the usual beat: one failure never ends the follow.
      let failures = 0;
      const follow = async () => {
        // A tab nobody is looking at asks nothing; shown again, it asks at once, with no
        // second timer.
        await shown();
        if (!a.current(held)) { held.watching = false; return; }
        try {
          await k.flush(held); const view = await a.api(a.routes.view + '?id=' + encodeURIComponent(held.id)); if (!a.current(held)) { held.watching = false; return; }
          failures = 0;
          const ended = !view.working, before = held.view; held.view = view; a.hooks.refresh(held, before);
          if (ended) {
            held.watching = false; const last = (view.jobs || []).at(-1);
            if (last?.applied) a.ui.toast(hook('landed', held, last) || (/^finish-/.test(last.kind) ? 'Suggestions are ready in Finishing.' : 'Done. The earlier text is in History.'));
            if (held.finish?.tool === 'proofread' && !/^finish-/.test(last?.kind || '')) await k.proofread(held);
            return;
          }
        } catch (error) { failures += 1; if (held.status) held.status.textContent = error.message; }
        setTimeout(follow, failures ? Math.min(WATCH_MOST, POLL * 2 ** failures) : POLL);
      };
      setTimeout(follow, POLL);
    };

    // A start under way: nothing is needed from the person; the draft opens on its own.
    k.starting = view => !!view?.start && !view.start.ended_at;
    k.elapsed = start => { const then = Date.parse(start.started_at || ''); return then ? Math.max(0, (Date.now() - then) / 60000) : 0; };
    k.spent = start => { const minutes = Math.floor(k.elapsed(start)); return minutes < 1 ? 'under a minute' : minutes + (minutes === 1 ? ' minute' : ' minutes'); };
    k.clock = start => { const spent = k.spent(start); return spent.charAt(0).toUpperCase() + spent.slice(1) + ' so far, for the whole start.'; };
    // About how long is left, from recent runs of each step here; an overrun step says so.
    k.estimate = (start, what) => { if (start.over) return 'Nothing needed from you. Taking longer than usual; still working, ' + k.spent(start) + ' so far. ' + what + ' opens here when it is ready.'; const left = Math.max(1, start.minutes_left || start.minutes || 1); return 'Nothing needed from you. ' + what + ' opens here when it is ready, in about ' + left + (left === 1 ? ' minute.' : ' minutes.'); };
    // The progress screen's parts; the studio frames the page. `what` names what opens, as
    // "The draft". A stopped start's notice and its exits are the studio's (progress.stopped).
    k.progress = (held, what) => {
      const view = held.view, start = view.start, problem = start.problem;
      const stop = start.busy ? a.ui.button('Stop', async control => { await a.ui.busy(control, 'Stopping…', async () => { try { held.view = await a.api(a.routes.stop, { id: held.id, job: start.job }); a.progress.show(held); } catch (error) { a.ui.notice(error.message, true); } }); }) : null;
      if (stop) stop.disabled = !a.canEdit(held);
      const lede = make('p', 'lede', problem ? 'This start stopped before ' + what.toLowerCase() + ' was ready. Retry the step when you are ready.' : k.estimate(start, what));
      lede.setAttribute('role', 'status');
      const steps = make('ol', 'rows desk-steps'), at = start.steps.indexOf(start.step), names = a.words().steps || {}; steps.setAttribute('aria-label', 'Steps of this start');
      start.steps.forEach((step, index) => {
        const state = index < at ? 'done' : index === at ? (problem ? 'late' : 'current') : 'none';
        const now = index === at && !problem ? (start.phase || (start.status === 'queued' ? 'Queued' : 'Under way')) : '';
        steps.append(add(make('li', 'row step'), a.ui.bead(state), add(make('div', 'row-text'), make('h3', 'row-title', names[step] || step), now ? make('p', 'row-says', now) : null)));
      });
      return { stop, above: problem ? 'Stopped' : 'Writing on its own', lede, stopped: problem ? a.progress.stopped(held) : null, card: a.ui.card('Progress', steps, make('p', 'quiet desk-clock', k.clock(start))) };
    };
    // Followed until the draft (or the outline) opens, then the studio's ready line.
    // A hidden page asks nothing until it is shown again. A failed read is said once and
    // asked again later each time (up to eight times as long); the first answer resets it.
    k.followStart = held => {
      if (held.startWatching) return; held.startWatching = true;
      const failures = held.startFailures || 0;
      setTimeout(async () => {
        await shown();
        held.startWatching = false; if (!a.current(held)) return;
        try {
          const view = await a.api(a.routes.view + '?id=' + encodeURIComponent(held.id)); held.startFailures = 0; if (!a.current(held)) return; held.view = view;
          if (k.starting(view)) return a.progress.show(held);
          a.hooks.started(held, view); a.hooks.render(held); k.watch(held); a.ui.toast(a.words().ready(held.tab));
        } catch (error) { held.startFailures = failures + 1; if (!failures) a.ui.notice(error.message, true); k.followStart(held); }
      }, POLL * Math.min(8, 2 ** failures));
    };

    // Finishing: an optional side panel of tools that propose. Each proposal is previewed
    // before and after, then applied, edited or skipped; nothing changes until Apply, and each
    // Apply keeps the earlier text in History. On a phone the panel is a full-screen sheet.
    //
    // A tool, as a.tools() lists them in panel order: {key, name, says}; for one that runs a
    // job, run (its button) and doing (its working line), sent as `finish` with {tool: key}
    // and data(f); optional start (the panel state it begins with), options(held, f) (controls
    // above run), ready(f) (whether run is on), open(held) (takes over its own opening, in
    // place of the panel), opened(held, first) (called once it shows: first when the panel
    // opens at it), view(held) (a whole view in place of proposals), and the shape of its
    // proposals: verdicts (a tag per claim, supported ones folded, Keep it, and source(held)
    // for Add a source), groups ([[part, name]] of alternatives, Use this), comments ({aspect:
    // name}, feedback that can become a note), applyAll, counted ([one, many]), empty (the
    // line for an empty set), said(set, said) (more of the set's line), flagged(n), and
  // status(held, set) (its line in the tool list, for a set that proposes no changes).
  // After an apply or a skip, focus goes to the next proposal's first control, or to the
  // panel's title when none is left, so a keyboard user keeps their place (refocus).
    const commenting = () => (a.tools() || []).find(tool => tool.comments) || null;
    k.finishOpen = (held, key = null) => {
      const tool = key ? k.tool(key) : null;
      if (tool && tool.open) return tool.open(held);
      if (!held.finish) { held.finish = { tool: null, editing: {}, noted: {} }; for (const each of a.tools() || []) Object.assign(held.finish, each.start || {}); }
      held.finish.tool = key; a.hooks.render(held);
      if (tool && tool.opened) return tool.opened(held, true);
    };
    k.finishClose = held => { held.finish = null; a.hooks.render(held); hook('finishClosed',held); };
    k.finishTool = (held, key) => {
      const tool = k.tool(key);
      if (tool.open) return tool.open(held);
      held.finish.tool = key; k.panelShow(held);
      if (tool.opened) return tool.opened(held, false);
      const title = held.panel?.querySelector?.('.desk-finish-title');
      if (title && typeof title.focus === 'function') { title.tabIndex = -1; title.focus({ preventScroll: true }); }
    };
    k.panel = held => {
      const f = held.finish, tool = f.tool ? k.tool(f.tool) : null;
      const panel = make('aside', 'desk-finish' + (a.ui.narrow() ? ' desk-finish-sheet' : '')); panel.setAttribute('aria-label', 'Finishing');
      const head = make('div', 'desk-finish-head glass');
      if (tool) head.append(a.ui.button('All tools', () => {
        f.tool = null; k.panelShow(held);
        const title = held.panel?.querySelector?.('.desk-finish-title');
        if (title && typeof title.focus === 'function') { title.tabIndex = -1; title.focus({ preventScroll: true }); }
      }));
      const title = make('h2', 'desk-finish-title', tool ? tool.name : 'Finishing'); title.tabIndex = -1;
      head.append(title, a.ui.button('Close', () => k.finishClose(held)));
      const body = make('div', 'desk-finish-body'); body.append(...(tool ? k.toolView(held, f.tool) : k.toolList(held)));
      panel.addEventListener('focusout', () => setTimeout(() => { if (held.panelStale && held.panel === panel) k.panelSync(held, true); }, 0));
      panel.hidden = !!held.panelUnder;  // Under a sheet opened from it, on a narrower screen.
      return add(panel, head, body);
    };
    // What the panel shows, so a poll redraws it only when that changed.
    k.panelKey = held => { const view = held.view, f = held.finish || {}; return JSON.stringify([f.tool, view.finishing || {}, view.working && [view.working.id, view.working.kind, view.working.status], (view.jobs || []).filter(job => /^finish-/.test(job.kind)).slice(-4).map(job => [job.id, job.status, job.error]), view.google_suggestions, view.revision, view.source_names?.length]); };
    k.panelShow = held => { if (!held.finish || !held.panel) return; const panel = k.panel(held); held.panel.replaceWith(panel); held.panel = panel; held.panelKey = k.panelKey(held); held.panelStale = false; };
    // A redraw the person did not ask for waits while they use a control in the panel, and
    // happens as soon as focus leaves it.
    k.panelSync = (held, force = false) => {
      if (!held.finish || !held.panel || (!force && k.panelKey(held) === held.panelKey)) return true;
      const focused = typeof document.activeElement === 'object' ? document.activeElement : null;
      if (focused && ['INPUT', 'TEXTAREA', 'SELECT', 'BUTTON', 'SUMMARY'].includes(String(focused.tagName).toUpperCase()) && typeof held.panel.contains === 'function' && held.panel.contains(focused)) { held.panelStale = true; return false; }
      k.panelShow(held); return true;
    };
    k.toolList = held => {
      const list = make('div', 'pick-cards desk-finish-tools');
      const groups=new Map();
      for(const tool of a.tools(held) || []){const group=tool.group||'';if(!groups.has(group))groups.set(group,[]);groups.get(group).push(tool);}
      for(const [group,tools] of groups){
        if(group)list.append(make('h3','desk-tool-group',group));
        for(const tool of tools)list.append(a.ui.pickCard(tool.name, k.toolSays(held, tool.key) || tool.says, () => k.finishTool(held, tool.key)));
        const after=group?hook('groupAfter', held, group):null;if(after)list.append(after);
      }
      const lead = hook('listLead', held);
      return [...(lead ? [lead] : []), make('p', 'quiet', 'Each tool proposes changes. Preview each one, then apply, edit or skip it. Nothing changes until you apply, and the earlier text stays in History.'), list];
    };
    k.toolSays = (held, key) => {
      const job = held.view.working; if (job && job.kind === 'finish-' + key) return 'Working on it…';
      const set = (held.view.finishing || {})[key]; if (!set) return '';
      const tool = k.tool(key), said = tool && tool.status ? tool.status(held, set) : '';
      if (said) return said;
      const open = set.items.filter(item => item.state === 'open').length;
      return open ? open + ' to review.' : 'Nothing left to review.';
    };
    k.toolView = (held, key) => {
      const tool = k.tool(key);
      if (tool.view) return tool.view(held);
      const view = held.view, f = held.finish, kind = 'finish-' + key, set = (view.finishing || {})[key], working = view.working;
      const parts = [make('p', 'quiet', tool.says)];
      if (tool.options) parts.push(...tool.options(held, f));
      const run = a.ui.button(set ? tool.run + ' again' : tool.run, control => k.job(held, control, a.routes.finish, { tool: key, ...(tool.data ? tool.data(f) : {}) }), 'filled');
      run.disabled = !a.canEdit(held) || !!working || (tool.ready ? !tool.ready(f) : false);
      parts.push(add(make('div', 'bar'), run));
      if (working && working.kind === kind) { const note = make('p', 'desk-working-note', tool.doing); note.setAttribute('role', 'status'); parts.push(note); }
      else if (working) parts.push(make('p', 'quiet', 'Another change is under way. This can run when it ends.'));
      const last = (view.jobs || []).filter(job => job.kind === kind).at(-1);
      if (last && !last.busy && last.error && (!set || set.job !== last.id)) parts.push(make('p', 'problem', last.error));
      if (set) parts.push(...k.proposals(held, key, set));
      return parts;
    };
    k.proposals = (held, key, set) => {
      const tool = k.tool(key), items = set.items, open = items.filter(item => item.state === 'open'), out = [];
      if (tool.comments) {
        if (set.summary) out.push(a.ui.card('Overall', make('p', '', set.summary)));
        if (!items.length) out.push(make('p', '', 'No comments.'));
        const order = ['whole', 'title', 'opening', ...(held.view.sections || []).map(section => section.id)];
        for (const item of [...items].sort((x, y) => order.indexOf(x.part) - order.indexOf(y.part))) out.push(k.comment(held, set, item, true));
        return out;
      }
      const checked = tool.verdicts ? open.filter(item => item.verdict !== 'supported') : open;
      const [one, many] = tool.counted || [' suggestion', ' suggestions'];
      const said = [items.length + (items.length === 1 ? one : many), checked.length + ' to review'];
      if (set.level) said.unshift('Found at ' + set.level);
      if (tool.said) tool.said(set, said);
      if (set.dropped) said.push(set.dropped + ' left out because ' + (set.dropped === 1 ? 'it did not' : 'they did not') + ' match the text');
      out.push(make('p', 'quiet', said.join(' · ') + '.'));
      if (!items.length) { out.push(make('p', '', tool.empty || 'Nothing to change at this level.')); return out; }
      // Apply all: every open proposal that still fits; flagged ones wait to be checked one by one.
      const ready = open.filter(item => item.present && !item.flag && 'after' in item);
      if (tool.applyAll && ready.length > 1) {
        const flagged = open.filter(item => item.flag).length;
        const all = a.ui.button('Apply all (' + ready.length + ')', control => k.apply(held, set, ready.map(item => ({ id: item.id })), control)); all.disabled = !a.canEdit(held) || !!held.view.working;
        out.push(add(make('div', 'bar'), all), flagged ? make('p', 'quiet', tool.flagged ? tool.flagged(flagged) : flagged + (flagged === 1 ? ' flagged suggestion is' : ' flagged suggestions are') + ' left for you to check one by one.') : null);
      }
      if (tool.groups) {
        for (const [part, name] of tool.groups) { const group = items.filter(item => item.part === part); if (group.length) out.push(make('h3', 'sheet-part', name + ' alternatives'), ...group.map(item => k.proposal(held, set, item, key))); }
        return out.filter(Boolean);
      }
      const supported = items.filter(item => item.verdict === 'supported');
      out.push(...items.filter(item => item.verdict !== 'supported').map(item => k.proposal(held, set, item, key)));
      if (supported.length) out.push(a.ui.disclosure('Supported (' + supported.length + ')', ...supported.map(item => k.proposal(held, set, item, key))));
      return out.filter(Boolean);
    };
    k.proposal = (held, set, item, key) => {
      const tool = k.tool(key), f = held.finish, card = make('section', 'card desk-proposal'); card.dataset.item = item.id;
      const head = add(make('div', 'desk-part-head'), make('h3', 'row-title', tool.groups ? 'Alternative' : 'In ' + a.parts.nameOf(held.view, item.part)));
      if (item.verdict) head.append(make('span', 'tag', (tool.verdicts || {})[item.verdict]));
      card.append(head);
      if (item.flag) card.append(make('p', 'decision-notice', item.flag));
      const editing = f.editing[item.id], hasAfter = 'after' in item;
      let sides = null;
      if (hasAfter || editing !== undefined) { sides = k.sides(item.before, editing !== undefined ? editing : item.after); card.append(sides); }
      else card.append(make('blockquote', 'desk-quote', item.before));
      if (item.note) card.append(make('p', 'quiet', item.note));
      if (item.verdict && item.verdict !== 'supported' && !item.passage) card.append(make('p', 'quiet', 'No passage in your sources says this.'));
      if (item.passage) card.append(make('p', 'quiet', 'From ' + (item.source || 'your sources') + ': “' + item.passage + '”'));
      if (item.state !== 'open') { card.append(make('p', 'quiet', item.state === 'applied' ? 'Applied. The earlier text is in History.' : item.state === 'retired' ? k.noLonger(item) : item.verdict ? 'Kept as it is.' : 'Skipped.')); return card; }
      const skip = a.ui.button(item.verdict ? 'Keep it' : 'Skip', control => k.skip(held, set, [item.id], control)); skip.disabled = !a.canEdit(held);
      if (!item.present) { card.append(make('p', 'quiet', 'The text changed since this was suggested, so it no longer fits.'), add(make('div', 'bar'), skip)); return card; }
      if (item.verdict === 'supported') return card;
      const editable = a.canEdit(held) && !held.view.working;
      if (editing !== undefined) {
        const box = make('textarea', 'input desk-edit'); box.id = 'desk-edit-' + item.id; box.rows = Math.min(12, Math.max(3, Math.ceil(editing.length / 60))); box.value = editing; box.setAttribute('aria-label', 'Your wording');
        // The comparison follows the typing once it pauses, so a key never waits for it.
        let compare = null;
        box.addEventListener('input', () => {
          f.editing[item.id] = box.value; clearTimeout(compare);
          compare = setTimeout(() => { compare = null; const next = k.sides(item.before, f.editing[item.id] ?? box.value); if (sides) sides.replaceWith(next); sides = next; }, DIFF_WAIT);
        });
        const use = a.ui.button('Apply this', control => k.apply(held, set, [{ id: item.id, after: f.editing[item.id] }], control), 'filled'); use.disabled = !editable;
        const cancelEdit = a.ui.button('Cancel', () => {
          delete f.editing[item.id]; k.panelShow(held);
          const editBtn = held.panel?.querySelector(`[data-item="${item.id}"] [data-action="edit"]`) || held.panel?.querySelector('.desk-finish-title');
          if (editBtn && typeof editBtn.focus === 'function') editBtn.focus({ preventScroll: true });
        });
        card.append(box, add(make('div', 'bar'), use, cancelEdit));
        return card;
      }
      const edit = a.ui.button(hasAfter ? 'Edit' : 'Fix the wording', () => {
        f.editing[item.id] = hasAfter ? item.after : item.before; k.panelShow(held);
        const input = held.panel?.querySelector('#desk-edit-' + item.id);
        if (input && typeof input.focus === 'function') input.focus({ preventScroll: true });
      });
      edit.dataset.action = 'edit'; edit.disabled = !editable;
      const apply = hasAfter ? a.ui.button(tool.groups ? 'Use this' : 'Apply', control => k.apply(held, set, [{ id: item.id }], control), 'filled') : null; if (apply) apply.disabled = !editable;
      const source = item.verdict && tool.source ? a.ui.button('Add a source', () => tool.source(held)) : null; if (source) source.disabled = !a.canEdit(held);
      card.append(add(make('div', 'bar'), apply, edit, source, skip));
      return card;
    };
    // Why a retired proposal no longer fits: the suggestion that changed its words, by the
    // number a screen gave it (`byNumber`), else the reason the studio kept with it.
    k.noLonger = item => {
      if (item.byNumber) return 'No longer fits: its words were changed by suggestion #' + item.byNumber + '.';
      const reason = String(item.reason || '');
      return reason ? 'No longer fits: ' + reason.charAt(0).toLowerCase() + reason.slice(1) : 'No longer fits: another change replaced these words.';
    };
    // What an apply did to the other proposals, when the studio says: the ones that took in
    // its words (`carried`), and the ones whose words it changed (`retired`).
    k.finishedSaid = done => {
      const carried = (done && done.carried) || 0, retired = (done && done.retired) || 0;
      return (carried ? ' ' + carried + (carried === 1 ? ' other suggestion was updated to fit.' : ' other suggestions were updated to fit.') : '') + (retired ? ' ' + retired + (retired === 1 ? ' suggestion no longer fits: its words were changed.' : ' suggestions no longer fit: their words were changed.') : '');
    };
    k.apply = async (held, set, items, control) => {
      await a.ui.busy(control, 'Applying…', async () => {
        try {
          await k.flush(held); if (held.stale) return;
          const before = held.view; held.view = await a.api(a.routes.apply, { id: held.id, seen: held.view.revision, job: set.job, items });
          for (const chosen of items) delete held.finish.editing[chosen.id];
          const done = held.view.finished || { applied: items.length, left: [] }, left = (done.left || []).length;
          a.ui.toast((done.applied === 1 ? 'Applied.' : 'Applied ' + done.applied + '.') + ' The earlier text is in History.' + k.finishedSaid(done) + (left ? ' ' + left + (left === 1 ? ' no longer fits and is' : ' no longer fit and are') + ' left for you.' : ''));
          a.hooks.refresh(held, before); k.panelShow(held); k.refocus(held);
        } catch (error) { if (stale(error)) { held.stale = true; k.stale(held); } else a.ui.notice(error.message, true); }
      });
    };
    k.skip = async (held, set, ids, control) => {
      await a.ui.busy(control, 'Setting aside…', async () => { try { const before = held.view; held.view = await a.api(a.routes.skip, { id: held.id, job: set.job, items: ids }); a.hooks.refresh(held, before); k.panelShow(held); k.refocus(held); } catch (error) { a.ui.notice(error.message, true); } });
    };
    k.refocus = held => {
      const panel = held.panel; if (!panel || typeof panel.querySelectorAll !== 'function') return;
      const next = Array.from(panel.querySelectorAll('.desk-proposal')).map(card => Array.from(card.querySelectorAll('button')).find(button => !button.disabled)).find(Boolean);
      const title = panel.querySelector('.desk-finish-title'), target = next || title;
      if (!target || typeof target.focus !== 'function') return;
      if (target === title) title.setAttribute('tabindex', '-1');
      target.focus();
    };
    // Feedback: comments shown in the panel and in their part's card, each a note in one click.
    k.commentKey = (view, part) => { const tool = commenting(), set = tool && (view?.finishing || {})[tool.key]; return set ? JSON.stringify(set.items.filter(item => item.part === part && item.state === 'open').map(item => item.id)) : ''; };
    k.comments = (held, part) => {
      const tool = commenting(), set = tool && (held.view.finishing || {})[tool.key]; if (!set) return null;
      const items = set.items.filter(item => item.part === part && item.state === 'open'); if (!items.length) return null;
      const box = make('div', 'desk-comments'); box.setAttribute('aria-label', 'Feedback on this part');
      box.append(make('h3', 'sheet-part', 'Feedback'), ...items.map(item => k.comment(held, set, item, false)));
      return box;
    };
    k.comment = (held, set, item, inPanel) => {
      const thing = a.words().thing, aspects = (commenting() || {}).comments || {};
      const card = make(inPanel ? 'section' : 'div', inPanel ? 'card desk-proposal desk-comment' : 'desk-comment'); card.dataset.item = item.id;
      if (inPanel) card.append(add(make('div', 'desk-part-head'), make('h3', 'row-title', item.part === 'whole' ? 'The whole ' + thing : 'In ' + a.parts.nameOf(held.view, item.part)), make('span', 'tag', aspects[item.aspect] || Object.values(aspects)[0])));
      if (item.quote) card.append(make('blockquote', 'desk-quote', item.quote));
      card.append(make('p', '', item.comment));
      if (item.state !== 'open') { card.append(make('p', 'quiet', 'Dismissed.')); return card; }
      const section = (held.view.sections || []).some(found => found.id === item.part), noted = (held.finish?.noted || {})[item.id];
      const turn = a.ui.button(noted ? 'In the note' : section ? 'Make it a note' : 'Make it the whole-' + thing + ' note', () => k.toNote(held, item)); turn.disabled = !a.canEdit(held);
      const dismiss = a.ui.button('Dismiss', control => k.skip(held, set, [item.id], control)); dismiss.disabled = !a.canEdit(held);
      card.append(add(make('div', 'bar'), turn, dismiss));
      return card;
    };
    // A comment made a note: added to whatever note is there already, never over it. The
    // parts are drawn on the `draft` tab.
    k.toNote = (held, item) => {
      const thing = a.words().thing, section = (held.view.sections || []).find(found => found.id === item.part);
      const comment = item.comment + (item.quote ? ' (About: “' + item.quote + '”)' : ''), join = had => (had.trim() ? had.replace(/\s+$/, '') + '\n\n' : '') + comment;
      if (section) { held.notes = held.notes || {}; held.notes[item.part] = join(held.notes[item.part] || '').slice(0, 4000); } else held.wholeNote = join(held.wholeNote || '').slice(0, 4000);
      if (held.finish) held.finish.noted[item.id] = true;
      if (held.finish && a.ui.narrow()) held.finish = null;  // On a phone the sheet steps aside for the note.
      const prepared = hook('noteTarget', held, item);
      if (prepared || held.tab !== 'draft' || !held.cards || (section && !held.cards[item.part]) || a.ui.narrow()) { held.tab = 'draft'; a.hooks.render(held); }
      else {
        if (section) { const card = k.part(held, item.part); held.cards[item.part].replaceWith(card); held.cards[item.part] = card; }
        else { const whole = k.whole(held); held.wholeCard.replaceWith(whole); held.wholeCard = whole; }
        k.panelShow(held);
      }
      const target = section ? held.cards?.[item.part]?.querySelector('.desk-note-text') : held.wholeCard?.querySelector('textarea');
      if (target) { target.focus(); if (typeof target.scrollIntoView === 'function') target.scrollIntoView({ block: 'center' }); }
      a.ui.toast(section ? 'Now the note for “' + section.heading + '”. Choose Rewrite when you are ready.' : 'Now the note for the whole ' + thing + '. Choose Revise the ' + thing + ' when you are ready.');
    };
    // Quick check (the key and route say proofread): in place, at once; Fix rewrites only the
    // sentence a finding is in.
    k.proofread = async (held, control) => {
      const go = async () => { try { await k.flush(held); const found = await a.api(a.routes.proofread + '?' + new URLSearchParams({ id: held.id })); if (!held.finish) return; held.finish.proof = found; held.finish.proofProblem = ''; } catch (error) { if (held.finish) held.finish.proofProblem = error.message; } k.panelShow(held); };
      if (control) await a.ui.busy(control, 'Checking…', go); else await go();
    };
    k.proofView = held => {
      const f = held.finish, found = f.proof;
      const again = a.ui.button(found ? 'Check again' : 'Check now', control => k.proofread(held, control), 'filled');
      const parts = [make('p', 'quiet', k.tool('proofread').says + ' Fix rewrites only the sentence a finding is in, and keeps the earlier text in History.'), add(make('div', 'bar'), again)];
      if (f.proofProblem) parts.push(make('p', 'problem', f.proofProblem));
      if (!found) return parts;
      if (found.revision !== held.view.revision) parts.push(make('p', 'quiet', 'The ' + a.words().thing + ' changed since this check. Check again for the latest.'));
      if (!found.findings.length) { parts.push(make('p', '', 'Nothing found by these checks.')); return parts; }
      parts.push(make('p', 'quiet', found.findings.length + (found.findings.length === 1 ? ' finding' : ' findings') + (found.more ? ', and ' + found.more + ' more' : '') + '. ' + found.limitations));
      for (const finding of found.findings) parts.push(k.finding(held, finding));
      return parts;
    };
    k.finding = (held, finding) => {
      const card = make('section', 'card desk-proposal');
      card.append(add(make('div', 'desk-part-head'), make('h3', 'row-title', 'In ' + a.parts.nameOf(held.view, finding.part))), make('p', '', finding.label));
      const said = make('p', 'desk-plain desk-quote'), at = finding.at - finding.start;
      if (at >= 0 && finding.sentence.slice(at, at + finding.target.length) === finding.target) said.append(document.createTextNode(finding.sentence.slice(0, at)), make('mark', '', finding.target), document.createTextNode(finding.sentence.slice(at + finding.target.length)));
      else said.textContent = finding.sentence;
      const still = a.parts.textOf(held.view, finding.part).slice(finding.start, finding.start + finding.sentence.length) === finding.sentence;
      const fix = a.ui.button('Fix', control => k.job(held, control, a.routes.selection, { part: finding.part, text: finding.sentence, start: finding.start, action: 'fix', instruction: finding.fix })); fix.disabled = !a.canEdit(held) || !!held.view.working || !still;
      return add(card, said, add(make('div', 'bar'), fix), still ? null : make('p', 'quiet', 'This sentence changed since the check.'));
    };
    // Where Finishing sits: a full-screen sheet on a phone, a drawer below 68.75rem (1100px),
    // else beside the draft.
    k.floating = () => a.ui.narrow() || (typeof window === 'object' && typeof window.matchMedia === 'function' && !!window.matchMedia('(max-width: 68.749rem)').matches);
    k.layout = () => a.ui.narrow() ? 'phone' : k.floating() ? 'drawer' : 'wide';

    return k;
  }

  return { DIFF_LIMIT, SAVE_WAIT, POLL, DIFF_WAIT, SELECTION, make, add, studioStart, cover, sample, illustration, saveIllustration, folio, optionGroup, hidden, shown, redraw, confirmInPlace, words, diffWords, age, kit, slideContent, ReviewDraft, Intake, trapSheet, cultTabs, cultExpandable };
})();
if (typeof module === 'object' && module.exports) module.exports = Drafting;
