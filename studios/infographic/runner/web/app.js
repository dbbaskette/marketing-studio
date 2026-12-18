/* Infographic Studio's native editing desk. No build step, remote libraries or implicit provider calls. */
'use strict';
const {make, add} = Drafting;
const launch = new URLSearchParams(location.hash.slice(1));
let token = launch.get('token') || '';
// Continue in another studio: Marketing Studio names a Document Library revision to start from,
// `library=<id>@<revision>`. Read and checked here, before the fragment is cleared.
function libraryLink(value) {
  const found = /^([a-z0-9][a-z0-9-]{0,63})@([1-9][0-9]{0,3})$/.exec(String(value || ''));
  return found && Number(found[2]) <= 1000 ? {id: found[1], revision: Number(found[2])} : {invalid: true};
}
const libraryStart = launch.has('library') ? libraryLink(launch.get('library')) : null;
try { if(token)sessionStorage.setItem('infographic-studio-token',token); else token=sessionStorage.getItem('infographic-studio-token')||''; }catch(f){}
// The shell kit saves the appearance through this page's own key.
if(typeof StudioShell!=='undefined')StudioShell.connect({header:'X-Infographic-Studio-Token',token:()=>token});
// Search and jump finds each infographic Home lists by its name and opens it as its card
// does, with what its card says of it, while Home is the screen shown. New infographic is
// always there.
let listedProjects=[];
function infographicCommands(){
  return [...listedProjects.map(p=>({title:p.title||'Unreadable infographic',group:'Infographics',hint:p.problem?'Needs attention':workingNow(p)?'Working now':p.readiness?.summary||'Saved',keywords:'infographic project work',run:()=>openProject(p.id)})),
    {title:'New infographic',group:'Start',keywords:'create start new infographic',run:()=>startNewIntake(null,$('ig-column')||$('main'))}];
}
if(typeof StudioShell!=='undefined')StudioShell.commands(infographicCommands);
function requestId(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');}
window.addEventListener('hashchange',()=>{const next=new URLSearchParams(location.hash.slice(1)).get('token');if(next&&next!==token)location.reload();});
const launchHash = '#' + launch.toString();
// The way back to Marketing Studio is the shell kit's (StudioShell.suite); without the kit there is none.
const shellSuite = typeof StudioShell !== 'undefined' && StudioShell.suite ? StudioShell.suite : null;
let homeLink = shellSuite ? shellSuite.home(launchHash, location) || shellSuite.remembered(location) || shellSuite.port(document.body?.dataset?.suitePort, location) : '';
let sameTab = shellSuite ? shellSuite.back(launchHash) : false;
try {
  if (shellSuite) homeLink = homeLink || shellSuite.home('#home=' + encodeURIComponent(sessionStorage.getItem('infographic-studio-home') || ''), location);
  if (homeLink) sessionStorage.setItem('infographic-studio-home', homeLink);
  if (launch.has('home')) sessionStorage.setItem('marketing-studio-back', sameTab ? 'tab' : 'window');
  else sameTab = sessionStorage.getItem('marketing-studio-back') === 'tab';
} catch (failure) {}
if(location.hash)history.replaceState(null,'',location.pathname);
const $ = id => document.getElementById(id);
let held = null, busy = false, picture = null, preferences = null;
// The open infographic's toolbar primary action: the page shows that control at most once more.
let primary = '';
// The page sizes, as the server's one table (contracts.PRESETS) names them: [id, label,
// dimensions, what it suits]. Read once from /api/status before the New sheet draws them.
let PAGE_SIZES=[];
async function pageSizes(){
  if(!PAGE_SIZES.length){const found=await request('/api/status');PAGE_SIZES=(found.sizes||[]).map(s=>[s.id,s.label,s.detail,s.suits||'']);}
  return PAGE_SIZES;
}
const emptyIntake = () => ({research_first:false, materials: [], library: [], imported: [], step: 0, title: '', text: '', direction: 'suggest', audience: '', purpose: '', must: '', locked: '', exclusions: '', preset: 'poster'});
const draft = emptyIntake();
let intakeLoaded=false, missingCaptures=[];
const privateIntake = new Drafting.Intake(async sent => {
  const found=sent.action==='read'?await request('/api/intake-draft'):await request('/api/intake-draft',sent);
  missingCaptures=found.missing||[];
  return found;
});
async function keepIntake(open=true) {
  if(!await privateIntake.keep(draft,open))throw Error(privateIntake.problem||'The unfinished brief could not be saved. Your answers are kept here.');
}
function resetIntake(){for(const key of Object.keys(draft))delete draft[key];Object.assign(draft,emptyIntake());}

// One problem, said once: in the open sheet when there is one, otherwise in the notice above
// the page, which sits in the page's flow (so it covers nothing) and has its own Dismiss.
let lastError = '';
function error(message) {
  lastError = message || '';
  const inSheet = !!message && $('sheet').open;
  for (const node of document.querySelectorAll('[data-work-error]')) { node.textContent = inSheet ? message : ''; node.hidden = !inSheet; }
  const notice = $('notice');
  if (!message || inSheet) { notice.hidden = true; notice.replaceChildren(); return; }
  const dismiss = button('Dismiss', () => error('')); dismiss.dataset.free = '';
  notice.replaceChildren(make('span', 'ig-notice-text', message), dismiss);
  notice.hidden = false;
  showNotice();
}
// Bring the notice fully into view below the sticky toolbar, never under it.
function showNotice() {
  const notice = $('notice'); if (notice.hidden) return;
  const box = notice.getBoundingClientRect(), below = document.querySelector('.toolbar-wrap').getBoundingClientRect().bottom;
  if (box.top < below + 8 || box.bottom > innerHeight) scrollTo(0, Math.max(0, scrollY + box.top - below - 12));
}
// The shared toast: it slides in, is read out once and leaves by itself after 4.2 seconds,
// straight away when motion is reduced, as in Presentation Studio and shared setup.
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
function toast(message) {
  const node = make('p', 'toast glass', message); $('toasts').replaceChildren(node);
  setTimeout(() => { node.classList.add('toast-leaving'); setTimeout(() => node.remove(), calm() ? 0 : 260); }, 4200);
}
function button(label, action, primary=false) { const node = make('button', 'button' + (primary ? ' button-filled' : ''), label); node.type = 'button'; node.addEventListener('click', action); return node; }
// A field's own problem: beside it, announced once, with the field marked invalid and
// described by it. An empty message clears it. Returns false when a problem is shown.
function invalid(f, message) {
  f.wrap.querySelector('.ig-field-error')?.remove();
  const described = (f.input.getAttribute('aria-describedby') || '').split(' ').filter(id => id && id !== f.input.id + '-error');
  if (!message) { f.input.removeAttribute('aria-invalid'); if (described.length) f.input.setAttribute('aria-describedby', described.join(' ')); else f.input.removeAttribute('aria-describedby'); return true; }
  const note = make('span', 'problem ig-field-error', message); note.id = f.input.id + '-error'; note.setAttribute('role', 'alert');
  f.wrap.append(note); f.input.setAttribute('aria-invalid', 'true'); f.input.setAttribute('aria-describedby', [...described, note.id].join(' '));
  f.input.focus(); return false;
}
// Document text as it reads: a Markdown document, research report or Document Library item is
// drawn by the shared ui-kit/markdown.js (text is never parsed as markup); anything else, and
// any page without the kit, keeps its plain text.
const MARKDOWN_KINDS=new Set(['markdown','research','handoff','google-doc']);
function documentText(text,kind){
  if(MARKDOWN_KINDS.has(kind)&&window.StudioMarkdown){const node=window.StudioMarkdown.render(text);node.classList.add('ig-document');return node;}
  return make('pre','ig-csv-preview',text);
}
function card(title, ...parts) { return add(make('section', 'card stack'), make('h2', 'card-title', title), ...parts); }
function detail(title, ...parts) {
  const node = add(make('details'), make('summary', '', title), ...parts);
  return ['Brief and requirements','Sources and facts','Layout alternatives'].includes(title)
    ? Drafting.cultExpandable(node) : node;
}
let fieldNumber = 0;
function field(label, value='', kind='input') { const wrap = make('label', 'field'); const input = make(kind, 'input'); input.value = value; const caption=make('span','field-label',label);caption.id='field-caption-'+(++fieldNumber);input.id='field-'+fieldNumber;wrap.htmlFor=input.id;input.setAttribute('aria-labelledby',caption.id);add(wrap, caption, input); return {wrap, input}; }
function stateLine(kind,words){const bead=make('span','bead');bead.dataset.state=kind;bead.setAttribute('aria-hidden','true');return add(make('p','state'),bead,document.createTextNode(words));}
function lines(value) { return value.split('\n').map(v => v.trim()).filter(Boolean); }
function list(items) { return add(make('ul'), ...items.map(item => make('li', '', item))); }
// A sheet: the shared sticky heading at its top and, when its last part is a bar of actions,
// a sticky foot, so the main action and Cancel stay in reach on a phone.
function foot(...controls) { return add(make('div', 'ig-sheet-foot'), add(make('div', 'create-foot bar'), ...controls.filter(Boolean))); }
function sheet(title, ...nodes) {
  const heading = make('h2', 'sheet-title', title); heading.id = 'sheet-title';
  // Only the band's label and "Now:" line are a live region (paintWork), not the band.
  const status=make('section','callout ig-work');status.dataset.workStatus='';status.setAttribute('aria-label','Work in progress');
  const problem=make('p','problem');problem.dataset.workError='';problem.hidden=true;problem.setAttribute('role','alert');
  const parts = nodes.filter(node => node != null && node !== false);
  const last = parts.at(-1);
  if (last?.classList?.contains('bar') && !last.closest?.('.ig-sheet-foot')) parts[parts.length - 1] = add(make('div', 'ig-sheet-foot'), last);
  $('sheet-body').replaceChildren(add(make('div', 'ig-sheet stack'), add(make('div', 'ig-sheet-top'), add(make('div', 'sheet-heading'), heading)), status, problem, ...parts));
  if (!$('sheet').open) $('sheet').showModal(); paintWork();
}
// The one number a person is told for a saved revision: its page revision (history.Pages).
// Checks, reviews and approvals save revisions of their own but leave the page as it was.
function pageOf(saved){return saved?.page_revision??saved?.revision;}
function closeSheet() { $('sheet').close(); paintWork(); }
// Long work belongs to one infographic. While it runs, only that infographic's conflicting
// controls are locked: the sidebar, Home, Settings and other infographics stay usable, and
// Stop waiting leaves the work running on this computer. `running` holds the work this tab is
// waiting on, by infographic ID; `reading` is a sheet's own short read (a linked document).
const running = new Map();
let reading = null, workTimer = null;
// Which screen is showing, so finished work never pulls the person back to it.
let screen = 'home';
function shownWork() { return reading || (held && running.get(held.project.id)) || null; }
const workLabels = {'suggest':'Finding the story','build':'Building the page','art-direct':'Writing the art direction','image-start':'Generating artwork','inspect-images':'Inspecting the page','revise-story':'Revising the story','revise-art':'Revising the artwork','repair':'Repairing the page','preview':'Rendering the preview','export':'Preparing your files','google-deliver':'Delivering the Google Doc'};
workLabels['image-recover']='Recovering saved artwork locally';
workLabels['visual-layout']='Building the visual diagram layout';
workLabels['approve']='Approving and preparing your files';
workLabels['review']='Recording your review and running checks';
workLabels['refresh-page']='Updating the page';
const WAITING='This can take a few minutes. You can stop waiting and come back: the work keeps running on this computer, and your saved work is kept.';
// What the line of light shows when nothing is working: `yours` or, once delivered, `still`.
let benchRest='yours';
function paintWork() {
  const work=shownWork();
  $('main').setAttribute('aria-busy',String(!!work));
  const light=$('ig-pulse'),busyHere=Boolean(held&&running.has(held.project.id));
  if(light){light.dataset.state=busyHere?'working':benchRest;
    const status=document.querySelector('.ig-standing');if(status)status.dataset.move=!busyHere&&benchRest==='yours'?'yours':'';}
  for(const surface of document.querySelectorAll('[data-work-status]')) {
    const inSheet=$('sheet').contains(surface),show=!!work&&(!$('sheet').open||inSheet);
    surface.hidden=!show;if(!show)continue;
    // The band is built once for each piece of work and its controls, then only its words
    // change: a control keeps the focus, and only the label and "Now:" line are announced.
    // It is built again only when the work, its pending image, quiet or Cancel changes, so
    // the handlers made here stay right: Stop waiting holds nothing, and Cancel calls the
    // `cancel` of the work it was made for, which stays the same while that shape does.
    const shape=(work.id||'')+'|'+(work.pending||'')+'|'+(work.quiet?'q':'')+'|'+(work.cancel?'c':'')+'|'+(work.stoppable?'s':'');
    if(surface.dataset.shape!==shape) {
      surface.dataset.shape=shape;
      const bead=make('span','bead');bead.dataset.workBead='';bead.setAttribute('aria-hidden','true');
      const clock=make('span','quiet ig-work-clock');clock.dataset.workClock='';clock.setAttribute('aria-hidden','true');
      const said=make('div','ig-work-said');said.setAttribute('role','status');said.setAttribute('aria-live','polite');
      const label=make('strong','');label.dataset.workLabel='';
      const now=make('p','ig-work-now');now.dataset.workNow='';now.hidden=true;
      add(said,label,now);
      const detail=make('p','quiet');detail.dataset.workDetail='';
      surface.replaceChildren(add(make('div','ig-work-heading'),bead,said,clock),detail);
      const controls=make('div','bar');
      // Stop waiting leaves the work running; nothing is cancelled or repeated.
      if(work.id&&!work.quiet){const stop=button('Stop waiting',()=>{closeSheet();void home();});stop.dataset.free='';stop.dataset.key='ig-work-stop-waiting';controls.append(stop,make('span','quiet','The job keeps running.'));}
      // Stop ends the work itself: its assistant or image worker ends on this computer.
      if(work.id&&work.stoppable){const end=button('Stop',async()=>{if(!await Drafting.confirmInPlace(end,{message:'Stop '+work.label.charAt(0).toLowerCase()+work.label.slice(1)+'? Its assistant or image worker ends now. Saved work is kept; this step is not.',action:'Stop',keep:'Keep working'}))return;stopWork(work);});end.dataset.free='';end.dataset.key='ig-work-stop';end.classList.add('ig-work-end');controls.append(end);}
      if(work.cancel){const cancel=button('Cancel this request',()=>work.cancel());cancel.dataset.free='';cancel.dataset.key='ig-work-cancel';controls.append(cancel);}
      if(controls.childElementCount)surface.append(controls);
    }
    const text=(node,value)=>{if(node.textContent!==value)node.textContent=value;};
    surface.querySelector('[data-work-bead]').dataset.state=work.connected?'current':'review';
    text(surface.querySelector('[data-work-label]'),work.label);
    text(surface.querySelector('[data-work-detail]'),work.detail);
    const now=surface.querySelector('[data-work-now]'),doing=work.worker&&work.worker.now?work.worker.now.text:'';
    now.hidden=!doing;text(now,doing?'Now: '+doing:'');
    surface.querySelector('[data-work-clock]').textContent=elapsedWords(work);
  }
  paintDoing(work);
  drawParts();
  guard();
}
function elapsedWords(work){const seconds=Math.max(0,Math.floor((Date.now()-work.started)/1000));return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')+' elapsed';}
// The one-second tick moves only the elapsed clock. Everything else the band, the parts and
// the locked controls say changes only when the work does, and paintWork draws it then (#564).
function tickWork(){
  const work=shownWork();if(!work)return;
  const words=elapsedWords(work);
  for(const clock of document.querySelectorAll('[data-work-clock]'))if(clock.textContent!==words)clock.textContent=words;
}
// What the assistant is doing, with Show activity, in the page itself rather than the sticky
// band (ui-kit/activity.js): drawn again only when a new line arrives, keeping the focus, what
// is open and where its list was scrolled to.
function paintDoing(work) {
  const holder=$('ig-doing');
  if(!holder)return;
  const worker=work&&work.id&&held?.project.id===work.id&&work.worker?work.worker:null;
  const signature=worker?worker.id+'|'+worker.count:'';
  if(holder.dataset.shown===signature)return;
  holder.dataset.shown=signature;
  if(!worker||typeof StudioActivity==='undefined'){holder.replaceChildren();holder.hidden=true;return;}
  const id=work.id;
  if(!holder.querySelector('.ig-doing-jobs'))holder.replaceChildren(make('h2','card-title','What the assistant is doing'),make('div','ig-doing-jobs'));
  const load=(job,since)=>request('/api/activity-log?'+new URLSearchParams({id,job,since}));load.scope=id;
  StudioActivity.update(holder.querySelector('.ig-doing-jobs'),[worker],{load});
  holder.hidden=false;
}
// Lock the open infographic's own controls while its work runs, and release them after.
// Navigation, Stop waiting, the view controls and the downloads (immutable files) stay free.
function guard() {
  const busyHere=!!(held&&running.has(held.project.id));
  for(const node of document.querySelectorAll('#actions button, #main button, #sheet button')){
    if(node.dataset.free!==undefined)continue;
    if(busyHere&&node.dataset.locked===undefined){node.dataset.locked=node.disabled?'1':'';node.disabled=true;}
    else if(!busyHere&&node.dataset.locked!==undefined){node.disabled=node.dataset.locked==='1';delete node.dataset.locked;}
  }
}
// Controls drawn while this infographic's work runs, by a later read (a sheet's result, older
// history), are locked as they arrive, without the one-second tick looking for them (#564).
function lockArrivals(records){
  if(!(held&&running.has(held.project.id)))return;
  if(records.some(r=>Array.from(r.addedNodes||[]).some(n=>n.nodeType===1&&(n.tagName==='BUTTON'||!!n.querySelector?.('button')))))guard();
}
if(typeof MutationObserver==='function'&&document.body)new MutationObserver(lockArrivals).observe(document.body,{childList:true,subtree:true});
function free(node){node.dataset.free='';return node;}
// Work kept after a brief or source change, out of date until the person updates it or keeps
// it as it is (stale.py). Approval, prepared files and delivery wait for every part.
const STALE_ORDER=['facts','stories','page','artwork'];
const STALE_WHAT={facts:'The facts',stories:'The story',page:'The page',artwork:'The artwork'};
function staleCard(p){
  const held=p.stale||{},parts=STALE_ORDER.filter(part=>held[part]);
  if(!parts.length)return null;
  const update={facts:['Update facts and stories',()=>action('suggest',{fresh:true}),'Your assistant reads the current sources again and proposes facts and stories. Choosing a new story replaces the page built from the earlier one.'],
    stories:['Update the story',()=>action('suggest',{fresh:true}),'Your assistant proposes stories for the current brief and sources. You choose one; the page follows the story you choose.'],
    page:['Update the page',()=>action('refresh-page'),'Lays the page out again on this computer from the current brief and story, with its artwork. No assistant or image request.'],
    artwork:['Update the art direction',()=>action('art-direct'),'Your assistant writes art direction for the current page. The artwork is current once new artwork from it is made and placed on the page; a new direction alone does not change it.']};
  const rows=parts.map(part=>{
    const [label,run,help]=update[part];
    const keep=button('Keep as it is',()=>action('keep-stale',{part}));keep.setAttribute('aria-label','Keep '+STALE_WHAT[part].toLowerCase()+' as it is');
    const go=button(label,run);
    // Facts whose source was replaced or removed could not be kept: each is named, with why.
    // Stories that used a dropped fact were removed: they are named too. The newest hundred of
    // each are named; any more are counted.
    const named=key=>{const items=held[part][key]||[],more=held[part][key+'_more']||0;if(!items.length)return null;
      const total=items.length+more,noun=key==='dropped'?['One fact was dropped',total+' facts were dropped']:['One story was removed',total+' stories were removed'];
      return add(make('div','stack'),make('p','',(total===1?noun[0]:noun[1])+': '+items[0].why),list([...items.map(d=>d.statement),...(more?['and '+more+' more']:[])]));};
    const dropped=add(make('div','stack'),named('dropped'),named('removed'));
    return add(make('div','ig-stale-row stack'),stateLine('review',STALE_WHAT[part]+' was made before the '+held[part].because+' changed.'),dropped,make('p','quiet',help),add(make('div','bar'),go,keep));
  });
  const node=card('Out of date after your change',make('p','','Your work is kept. Update each part, or keep it as it is. Approval, prepared files and delivery wait until nothing is out of date.'),...rows);
  node.id='ig-stale';node.classList.add('ig-stale');return node;
}
// Work an earlier run of Infographic Studio left unfinished: never shown as running.
function interruptedCard(found){
  const id=held.project.id;
  const node=card('Work was interrupted',stateLine('review',found.problem),make('p','',found.next),
    add(make('div','bar'),button('Clear this notice',async()=>{try{await request('/api/action-control',{id,action:'dismiss'});await openProject(id);}catch(f){error(f.message);}})));
  node.classList.add('ig-interrupted');return node;
}
async function stopWork(owner){
  owner.stoppable=false;owner.label='Stopping';owner.detail='Stopping now. Saved work is kept.';paintWork();
  try{await request('/api/action-control',{id:owner.id,action:'stop'});}
  catch(f){error(f.message);}
}
// `id` names the infographic the work belongs to; without one it is a sheet's own read.
function beginWork(label, elapsed=0, id=null) {
  const owner={label,id,started:Date.now()-elapsed*1000,connected:true,detail:id?WAITING:'This can take a few minutes. Your saved work is kept.',title:held?.project.id===id?held.project.brief.title:''};
  if(id)running.set(id,owner);else reading=owner;
  // The elapsed clock ticks only while the page is shown; it is drawn again on return.
  if(!workTimer)workTimer=setInterval(()=>{if(!Drafting.hidden())tickWork();},1000);
  paintWork();return owner;
}
function endWork(owner) {
  if(owner.id&&running.get(owner.id)===owner)running.delete(owner.id);
  if(reading===owner)reading=null;
  if(!running.size&&!reading){clearInterval(workTimer);workTimer=null;}
  paintWork();
}
document.addEventListener('visibilitychange',()=>{if(!Drafting.hidden()&&workTimer)paintWork();});
function connectionUncertain(owner) { owner.connected=false;owner.label='Checking the connection';owner.detail='The connection was interrupted. Work may still be running on this computer. No request was repeated.';paintWork(); }
// Briefly locks every control, navigation too, for a short sheet-bound request.
function lockControls() {
  const controls=[...document.querySelectorAll('button')].map(node=>[node,node.disabled]);controls.forEach(([node])=>node.disabled=true);
  return ()=>controls.forEach(([node,disabled])=>node.disabled=disabled);
}
// Finished work for an infographic the person has left: say so where they are, and
// refresh Home's cards. They open it themselves to see the result.
function elsewhere(owner,problem) {
  const name='“'+(owner.title||'Your infographic')+'”';
  if(problem)error(name+' could not finish: '+problem);else toast(name+' is ready. Open it to see the result.');
  if(screen==='home')void drawHome();
}
function progressNotice(progress,owner,id) {
  if(running.get(id)!==owner)return;
  const current=progress.activity;
  if(current?.state==='running'){owner.label=current.label;owner.started=Date.now()-current.elapsed_seconds*1000;owner.connected=true;owner.detail=current.stopping?'Stopping now. Saved work is kept.':WAITING;owner.worker=current.worker||null;owner.stoppable=!!current.stoppable&&!current.stopping;paintWork();}
  const pending=progress.recovery?.find(r=>!r.local_artwork_available&&['queued','running','unknown'].includes(r.state));
  if(pending&&owner.pending!==pending.attempt_id){owner.pending=pending.attempt_id;
    owner.cancel=async()=>{try{const latest=await request('/api/activity?id='+encodeURIComponent(id));await request('/api/action',{action:'image-cancel',id,expected_revision:latest.revision,request_id:pending.attempt_id});toast('Local adoption cancelled. Remote charges may remain unknown.');}catch(f){error(f.message);}};
    paintWork();
  }
}
async function recoverActivity(id,owner) {
  let failures=0;
  for(;;){
    await Drafting.shown();   // a hidden tab asks nothing; it asks at once when shown again
    try{const progress=await request('/api/activity?id='+encodeURIComponent(id));failures=0;progressNotice(progress,owner,id);
      if(progress.activity?.state!=='running')return progress.activity;
    }catch(f){connectionUncertain(owner);if(++failures>=5)throw Error('The connection could not be restored. Work may still be running. Reopen this infographic to check before retrying.');}
    await new Promise(resolve=>setTimeout(resolve,2000));
  }
}
// Said of the infographic: what research keeps is said on its own card (#379).
const stoppedWords='Stopped. Nothing is running for it now, and your saved infographic is kept.';
function inlinePlanIssue(result) {
  return result?.reason==='proposal-review' && held?.planning_response?.blocked && !held.project.stories.length;
}
function recoveredNotice(result) {
  if(inlinePlanIssue(result))return;
  if(result?.state==='stopped'){toast(stoppedWords);return;}
  if(result?.state==='interrupted'){error(result.problem+' '+result.next);return;}
  if(result?.state==='complete')toast('Finished. Your saved work is ready to review.');
  else if(result?.state==='outdated')toast('The earlier result was kept and did not replace newer work.');
  else error(result?.state==='failed'?(result.problem||'The operation could not finish. Your saved work is kept.'):result?.state==='cancelled'?'The image request was cancelled. Remote charges may remain unknown.':'The earlier outcome could not be confirmed. Check the saved work and recovery controls before retrying.');
}
function here(id){return screen==='project'&&held?.project.id===id;}
async function resumeActivity(id,current) {
  if(running.has(id))return;
  const owner=beginWork(current.label,current.elapsed_seconds,id);owner.stoppable=!!current.stoppable&&!current.stopping;paintWork();
  try{const result=await recoverActivity(id,owner);
    if(here(id)){await openProject(id);recoveredNotice(result);}
    else elsewhere(owner,['complete','outdated'].includes(result?.state)?'':(result?.problem||'The earlier outcome could not be confirmed. Open it to check the saved work.'));
  }catch(f){if(here(id))error(f.message);else elsewhere(owner,f.message);}finally{endWork(owner);}
}
// A page opened on this computer (not through the network link) may add a folder here.
const here_local = ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
async function request(route, data) {
  const labels={'/api/remote-preview':'Reading the linked document','/api/source-preview':'Reading the uploaded file','/api/research-preview':'Reading the selected research'};
  const owner=!shownWork()&&data!==undefined&&labels[route]?beginWork(labels[route]):null;
  try{const response = await fetch(route, {method: data === undefined ? 'GET' : 'POST', headers: {'X-Infographic-Studio-Token': token, ...(here_local ? {'X-Infographic-Studio-Local': '1'} : {}), ...(data === undefined ? {} : {'Content-Type': 'application/json'})}, ...(data === undefined ? {} : {body: JSON.stringify(data)})});
    const answer = await response.json(); if (!response.ok){const failure=Error(answer.error || 'This request could not be completed.');failure.status=response.status;failure.recovery=answer.recovery;throw failure;}return answer;
  }finally{if(owner)endWork(owner);}
}
// Normalized image outcomes. Each says what happened and the next safe step; nothing is retried.
// When saved artwork was found, every surface leads with that (image_jobs.FOUND): the notice,
// Image work needs attention, Where this stands and the usage row.
const imageFound='The image was made but not handed back. Choose Recover saved artwork to place it on the page on this computer, without a new image request.';
const imageUncertain='This image request has not said how it ended, and no saved artwork was found on this computer. Nothing was resent. Cancel it under Image work needs attention before starting new image work.';
const imageProblems={
  'image-tool-unavailable':'The image worker finished without handing back an image, and no saved artwork was found on this computer. Your installed Codex may not offer its image tool here. Nothing was resent.',
  'sign-in-required':'Sign in to your selected assistant on this computer, then start the image request again. Your earlier work is kept.',
  'quota':'The image provider reported a usage or rate limit. Your earlier work is kept. Try again when your allowance resets.',
  'invalid-asset':'The returned image was not a usable PNG, so it was not added. Your earlier work is kept.',
  'gemini-key-required':'Save a Gemini API key in Marketing Studio, Shared settings, Document graphics, then start the image request again.',
  'image-model-unavailable':'Choose a Gemini picture model your key can use in Shared settings, Document graphics.'
};
// One image request in words: which provider did what, and how it ended. Saved artwork that
// was found or recovered is said first, as Image work needs attention says it.
function usageWords(a){
  const who=({codex:'Codex',gemini:'Gemini'}[a.provider]||a.provider)+' '+({generate:'image generation',edit:'reference edit'}[a.operation]||'image request');
  const how=a.recovered?'recovered from saved artwork on this computer, without a new request'
    :a.local_artwork_available?'the image was made but not handed back; saved artwork was found on this computer'
    :({queued:'waiting to start',running:'running now',complete:'finished',failed:'did not hand back an image',cancelled:'cancelled','cancelled locally':'cancelled on this computer',unknown:'has not said how it ended','pending or interrupted':'pending or interrupted'}[a.state]||'outcome not recorded');
  return who+': '+how+'.';
}
// What a finished action did, in words, once the infographic has been read again.
function finished(verb){
  const n=held?.page_revision;
  return {'image-recover':'Recovered the saved artwork on this computer and placed it on the page, revision '+n+'. No new image request was made.',
    'preview':'Preview updated: it shows revision '+n+'.','check':'Checks ran for revision '+n+'.',
    'review':'Review recorded and checks ran for revision '+n+'.','inspect-images':'Your assistant inspected revision '+n+' and the checks ran.',
    'export':'Approved files are ready for revision '+n+'.','approve':'You approved revision '+n+'.','build':'Page built: revision '+n+'.',
    'visual-layout':'Visual layout rebuilt: revision '+n+'.','layout':'Layout changed: revision '+n+'.',
    'select':'Story chosen. Build the page when you are ready.','keep-stale':'Kept as it is. Nothing else changed.','refresh-page':'Page updated: revision '+n+'.','suggest':'Stories proposed. Choose one to build.',
    'restore':'Restored as revision '+n+'. Approval is not restored.','image-cancel':'The image request was cancelled on this computer. Remote charges may remain unknown.'}[verb]||'Saved.';
}
function followed(verb){return Object.prototype.hasOwnProperty.call(workLabels,verb);}
async function action(verb, values={}, revision=null, options={}) {
  const id = held.project.id; if (running.has(id)) return; error('');
  const label=verb==='suggest'&&held.planning_response?.available&&!values.fresh?'Checking the saved proposal':workLabels[verb];
  // A quiet action is short and belongs to an open sheet that reads its result, so it keeps
  // every control still until it returns.
  const unlock=options.quiet?lockControls():()=>{},owner=beginWork(label||'Saving your changes',0,id);
  if(options.quiet){owner.quiet=true;owner.detail='This can take a moment. Your saved work is kept.';paintWork();}
  let checking=false;
  // Only work the server follows in Activity is asked after while its request is open: the
  // background actions (action_jobs.BACKGROUND) and the in-request ones it tracks
  // (activity.LABELS), which are exactly the verbs workLabels names. Anything else (edit
  // words, choose a story, keep as it is, a layout) answers in its request: nothing to ask (#564).
  const polling=followed(verb)&&setInterval(async()=>{if(checking||document.hidden)return;checking=true;try{progressNotice(await request('/api/activity?id='+encodeURIComponent(id)),owner,id);}catch(f){connectionUncertain(owner);}finally{checking=false;}},2000);
  try {
    let answer = await request('/api/action', {action:verb, id, expected_revision:revision??held.project.revision, ...values});
    if(answer.job){
      // A long action answers at once and runs on in the background: follow it until it
      // ends, with Stop, then read its outcome as the request used to return it.
      clearInterval(polling);owner.stoppable=!!answer.job.stoppable;paintWork();
      const ended=await recoverActivity(id,owner);
      if(ended?.state!=='complete'){
        if(!options.quiet&&!here(id)){elsewhere(owner,ended?.state==='stopped'?'':(ended?.problem||'The earlier outcome could not be confirmed. Open it to check the saved work.'));return;}
        closeSheet();await openProject(id);
        if(ended?.state==='stopped')toast(stoppedWords);
        else if(ended?.recovery)recoverySheet(ended.recovery);
        else if(ended)recoveredNotice(ended);
        return;
      }
      answer={result:ended.result};
    }
    if(!options.quiet&&!here(id)){const result=answer.result,state=result?.state;elsewhere(owner,['unknown','failed'].includes(state)?(imageProblems[result.reason]||imageUncertain):'');return result;}
    clearInterval(polling);
    closeSheet(); await openProject(id); if(options.quiet)return answer.result;
    const found=held?.recovery?.some(r=>r.local_artwork_available);
    if(['unknown','failed'].includes(answer.result?.state)&&found)error(imageFound);
    else if(answer.result?.state==='unknown')error(imageUncertain);
    else if(answer.result?.state==='failed')error(imageProblems[answer.result.reason]||'The image provider could not finish. Your earlier work is kept.');
    else if(answer.result?.state==='outdated')toast('The earlier result was kept privately and did not replace newer work.');
    else if(['suggest','select','build','approve','review','export'].includes(verb)&&held.roadmap){
      // Only a deliberate change of step moves to the new work. Polls, text edits
      // and checks in the background never move the page.
      if(here(id)&&!$('sheet').open){
        $('toasts').replaceChildren();
        $('title').focus({preventScroll:true});window.scrollTo(0,0);
      }
    }else toast(finished(verb));
    return answer.result;
  } catch (failure) {
    if(followed(verb)&&(!failure.status||failure.status>=500)){
      clearInterval(polling);connectionUncertain(owner);
      try{const result=await recoverActivity(id,owner);
        if(!here(id))elsewhere(owner,['complete','outdated'].includes(result?.state)?'':(result?.problem||failure.message));
        else{await openProject(id);if(result)recoveredNotice(result);else error(failure.message);}
      }catch(f){if(here(id))error(f.message);else elsewhere(owner,f.message);}
    }else if(here(id)||options.quiet){await openProject(id);if(failure.recovery){closeSheet();recoverySheet(failure.recovery);}else error(failure.message);}
    else elsewhere(owner,failure.message);
  }
  finally { clearInterval(polling); endWork(owner);unlock(); }
}
function heading(title, ...actions) {
  for(const id of ['home','settings']){if((id==='settings')===(screen==='settings'))$(id).setAttribute('aria-current','page');else $(id).removeAttribute('aria-current');}
  const lead=$('toolbar-lead');
  if(lead)lead.replaceChildren(...(screen==='project'?[actions.shift()].filter(Boolean):[]));
  $('title').textContent = title; $('actions').replaceChildren(...actions.filter(Boolean)); $('title').focus({preventScroll:true});
}
function resetPicture() { if (picture) URL.revokeObjectURL(picture); picture = null; pictureFor = ''; }
function reviewCapturedSources(){
  const section=[...$('main').querySelectorAll('details')].find(node=>node.firstElementChild?.textContent==='Sources and facts');
  if(section){error('');section.open=true;section.scrollIntoView({block:'start'});section.firstElementChild.focus();}
}
// Where the person is, kept in this tab so a reload returns there: the screen, the open
// infographic, its scroll position and open sections.
function remember(where){screen=where;try{sessionStorage.setItem('infographic-studio-screen',where);}catch(f){}}
function keepPlace(){
  if(screen!=='project'||!held)return;
  const open=[...$('main').querySelectorAll('details[open] > summary')].map(s=>s.textContent);
  try{sessionStorage.setItem('infographic-studio-place',JSON.stringify({id:held.project.id,y:Math.round(scrollY),open}));}catch(f){}
}
let placeTimer=null;
window.addEventListener('scroll',()=>{clearTimeout(placeTimer);placeTimer=setTimeout(keepPlace,250);},{passive:true});
window.addEventListener('pagehide',keepPlace);
function returnToPlace(id){
  let place=null;try{place=JSON.parse(sessionStorage.getItem('infographic-studio-place')||'null');}catch(f){}
  if(!place||place.id!==id)return;
  const open=new Set(Array.isArray(place.open)?place.open:[]);
  for(const summary of $('main').querySelectorAll('details > summary'))if(open.has(summary.textContent))summary.parentElement.open=true;
  if(typeof place.y==='number')requestAnimationFrame(()=>requestAnimationFrame(()=>scrollTo(0,place.y)));
}
let homeTimer=null,homeWaiting=false;
// Whether an infographic is working now: its saved activity says so, or this page started it.
// Home's card and Search and jump both ask this.
function workingNow(p){return p.researching||p.activity?.state==='running'||running.has(p.id);}
async function home() {
  resetPicture(); held = null; error(''); remember('home');
  heading('Infographics', button('New infographic', event => startNewIntake(event.currentTarget,$('main'),$('main').querySelector('.ig-start input')?.value||''), true),button('Team repository',teamSheet));
  delete $('main').dataset.home;
  await drawHome();
}
// Home's cards, with the work each infographic is doing now. While any runs, the cards are
// read again every few seconds; reading starts and repeats nothing.
// A small print sample made from the same geometry as the format picker.
// No project data or network requests are needed to draw it.
function printSample(){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 420 264');svg.setAttribute('aria-hidden','true');
  const shape=(tag,attrs,parent=svg)=>{
    const el=document.createElementNS(svg.namespaceURI,tag);
    for(const [name,value] of Object.entries(attrs))el.setAttribute(name,value);
    parent.append(el);return el;
  };
  const teal='var(--infographic-vivid)',gold='var(--yours-fill)',ink='var(--ink)',paper='var(--paper)';
  for(const [i,x,y,turn] of [[0,40,45,-13],[1,250,35,13],[2,139,10,-2]]){
    const g=shape('g',{transform:'translate('+x+' '+y+') rotate('+turn+' 69 101)'});
    const base=[teal,gold,paper][i],pen=[paper,ink,teal][i];
    shape('rect',{width:142,height:201,rx:4,fill:base,stroke:'var(--hair)'},g);
    for(const [j,width] of [77,48].entries())shape('rect',{x:15,y:17+j*10,width,height:5,fill:pen},g);
    if(i===0){
      for(let j=0;j<8;j++)shape('circle',{cx:63,cy:108,r:7+j*7,stroke:pen,'stroke-width':2,fill:'none'},g);
    }else if(i===1){
      for(let j=0;j<6;j++)shape('rect',{x:18+j*18,y:136-j*15,width:11,height:28+j*15,fill:pen},g);
    }else{
      for(const [j,r] of [48,35,22].entries()){
        shape('circle',{cx:71,cy:101,r,fill:'none',stroke:'var(--well)','stroke-width':10},g);
        shape('circle',{cx:71,cy:101,r,fill:'none',stroke:[teal,ink,gold][j],'stroke-width':10,
          'stroke-dasharray':(r*[4.9,3.8,2.6][j])+' 400',transform:'rotate(-90 71 101)'},g);
      }
      for(let j=0;j<3;j++){
        shape('circle',{cx:19+j*40,cy:174,r:4,fill:[teal,ink,gold][j]},g);
        shape('rect',{x:26+j*40,y:172,width:20,height:4,fill:ink},g);
      }
    }
  }
  return svg;
}
function studioIntro(empty){
  const intro=make('div','intro ig-intro');
  if(!empty)return add(intro,make('h2','large-title','Your infographics'));
  intro.classList.add('ig-blank');
  const title=make('h2','large-title','What do you want to explain?');
  const topic=field('Topic');
  topic.input.placeholder='Name a process, comparison or idea';
  const start=make('form','ig-start');
  const go=button('Start with a topic',()=>{},true);go.type='submit';
  const files=button('Use my material',()=>begin(false));
  const begin=research=>startNewIntake(research?go:files,$('main'),topic.input.value,research);
  start.addEventListener('submit',event=>{event.preventDefault();void begin(true);});
  add(start,topic.wrap,add(make('div','bar'),go,files));
  return add(intro,printSample(),title,make('p','lede','Research a topic or bring your own notes. Pick a story, then choose a layout.'),start);
}
function sourceChoice(notes){
  const group=make('div','segmented');group.setAttribute('role','group');group.setAttribute('aria-label','Starting material');
  const hint=make('p','field-hint'),controls=[];
  const write=button('Add a note',()=>{
    notes.hidden=false;write.hidden=true;notes.querySelector('textarea').focus();
  });
  function choose(research){
    draft.research_first=research;
    group.dataset.at=research?'1':'0';
    controls.forEach((node,index)=>node.setAttribute('aria-pressed',String(index===Number(research))));
    // Sources provided alongside research stay visible and are still included.
    notes.hidden=research&&!draft.text.trim();
    write.hidden=!notes.hidden;
    hint.replaceChildren(research?'Choose search sources after saving your brief. ':'Paste notes or add a source. ',write);
  }
  for(const [index,label] of ['Use my material','Research first'].entries()){
    const pick=button(label,()=>{choose(index===1);privateIntake.queue(draft);});
    pick.className='seg-option';controls.push(pick);
  }
  const thumb=make('span','seg-thumb');thumb.setAttribute('aria-hidden','true');
  add(group,thumb,...controls);choose(draft.research_first);
  group.classList.add('ig-mode');return {group,hint};
}
function formatSample(preset){
  const page=make('span','ig-format-page');
  page.dataset.size=preset;page.setAttribute('aria-hidden','true');
  return add(page,make('span'),make('span'),make('span'));
}

async function drawHome() {
  clearTimeout(homeTimer);
  if (screen !== 'home') return;
  // A hidden tab reads nothing: Home is read again as soon as it is shown.
  if (Drafting.hidden()) { if (!homeWaiting) { homeWaiting = true; await Drafting.shown(); homeWaiting = false; void drawHome(); } return; }
  try {
    const data = await request('/api/projects');
    await privateIntake.load();
    if (screen !== 'home') return;
    // Redraw only when something a card says has changed, so focus and place stay put.
    const said = privateIntake.revision+JSON.stringify(data.projects.map(p => [p.id, p.title, p.problem, p.page_revision, p.readiness, p.researching, p.activity?.state, p.activity?.label, running.has(p.id)]));
    if ($('main').dataset.home === said) { if (data.projects.some(workingNow)) homeTimer = setTimeout(drawHome, 2000); return; }
    $('main').dataset.home = said;
    listedProjects = data.projects;
    const cards = data.projects.map(p => {
      const working=workingNow(p);
      const state=working?stateLine('current','Working now: '+(p.activity?.label||running.get(p.id)?.label||(p.researching?'Researching':'Working'))):p.activity?.state==='interrupted'?stateLine('review','Interrupted: '+p.activity.label+'. Open it to see what to do next.'):stateLine(p.readiness?.state||'current',p.readiness?.summary||'Saved');
      const node=card(p.title || 'Unreadable infographic', ...(p.problem?[make('p','problem',p.problem)]:[state,make('p','quiet','Revision '+pageOf(p))]), button('Open ' + (p.title || p.id), () => openProject(p.id)));
      node.classList.add('ig-project-card'); if(working)node.dataset.working=''; return node;
    });
    const intro=studioIntro(!cards.length);
    $('actions').firstElementChild.classList.toggle('button-filled',cards.length>0);
    $('main').replaceChildren(intro, add(make('div','ig-project-list'),...cards));
    const unfinished=privateIntake.resumeCard({resume:()=>newSheet(),fresh:event=>startNewIntake(event?.currentTarget),discarded:()=>{resetIntake();void home();}});if(unfinished)$('main').prepend(unfinished);
    if(!cards.length&&!unfinished)$('main').querySelector('.ig-project-list').hidden=true;
    if (cards.some(node => node.dataset.working !== undefined)) homeTimer = setTimeout(drawHome, 2000);
  } catch (failure) { error(failure.message); }
}
async function bytes(file) { if (file.size > 16_000_000) throw Error('Choose a source no larger than 16 MB.'); return new Uint8Array(await file.arrayBuffer()); }
// In pieces, so a large source does not hold the page still while it is prepared.
function encoded(raw) { let binary=''; for (let at=0; at<raw.length; at+=0x8000) binary += String.fromCharCode.apply(null, raw.subarray(at, at+0x8000)); return btoa(binary); }
function retain(input, key) { input.addEventListener('input', () => { draft[key] = input.value; }); }
// Opens New infographic with the Document Library revision from the link already picked, and
// says so. Nothing is created until the person saves the brief.
let startingFrom='';
async function startFromLibrary(pick){
  if(!await privateIntake.startFresh(null,$('main')))return;
  resetIntake();intakeLoaded=true;startingFrom='';
  let problem='';
  if(pick.invalid)problem='The link to the Document Library could not be read, so nothing was picked.';
  else{
    try{const [row]=await libraryRows([pick]);draft.library.push({...row,acknowledged:false});startingFrom=row.title;}
    catch(f){problem='The Document Library item could not be used: '+f.message+' It may be hidden or no longer there.';}
  }
  await newSheet();
  if(problem)error(problem+' The New infographic sheet is open without it.');
}
async function startNewIntake(control=null,place=null,title='',research=false){
  if(!await privateIntake.startFresh(control,place))return;
  resetIntake();draft.title=title.trim();draft.research_first=research;
  // A topic plus an explicit research choice already answers the first step.
  if(research&&draft.title)draft.step=1;
  intakeLoaded=true;await newSheet();
}
async function newSheet() {
  try{await pageSizes();if(!intakeLoaded){const saved=await privateIntake.load();if(saved)Object.assign(draft,saved);intakeLoaded=true;}await keepIntake();}catch(failure){error(failure.message);return;}
  error('');
  // Two steps, each headed as a part of the sheet. The studio says what is missing beside the
  // field itself, rather than leaving it to the browser's own check.
  if (draft.step > 1) draft.step = 1;
  const form = make('form', 'create-flow'); form.noValidate = true;
  const names = ['Topic and sources', 'Audience and page'];
  // The same guided step row as the other studios' starts: what each step holds so far, and a
  // press that opens it. Going on to the second step is checked as Continue checks it.
  const says=index=>index===0?(draft.title.trim()||'Title and information')
    :(PAGE_SIZES.find(([value])=>value===draft.preset)?.[1]||'Page')+(draft.audience.trim()?' · '+draft.audience.trim():'');
  const stepRow=make('ol','intake-progress intake-guided');stepRow.setAttribute('aria-label','Creation progress');
  stepRow.append(...Drafting.Intake.steps(names,draft.step,new Set(draft.step?[0]:[]),says,async index=>{
    if(index===draft.step)return;
    if(index>draft.step){form.requestSubmit();return;}
    try{draft.step=index;await keepIntake();await newSheet();}catch(failure){problem.textContent=failure.message;}
  }));
  const retell=()=>stepRow.querySelectorAll('.intake-step-summary').forEach((node,index)=>{node.textContent=says(index);});
  form.addEventListener('input',retell);form.addEventListener('change',retell);
  form.append(stepRow);
  if(startingFrom&&draft.library.some(one=>one.title===startingFrom))form.append(add(make('p','callout ig-starting'),make('strong','','Starting from: '),document.createTextNode(startingFrom+', from the Document Library. Nothing is made until you save the brief.')));
  const problem = make('p', 'problem'); problem.setAttribute('role','alert');
  let title = null;
  if (draft.step === 0) {
    title = field('Working title',draft.title);title.input.placeholder='What should the page explain?'; const text = field('Notes or text',draft.text,'textarea'); text.input.classList.add('ig-source-input');
    retain(title.input,'title'); retain(text.input,'text'); add(form,title.wrap);
    title.input.addEventListener('input',()=>{if(title.input.value.trim())invalid(title,'');});
    const upload = field('Upload files — text, Markdown, CSV, PDF, Word, HTML or Excel');
    upload.input.type = 'file'; upload.input.accept = '.txt,.md,.csv,.pdf,application/pdf,.docx,.html,.htm,.xlsx'; upload.input.multiple = true;
    upload.input.addEventListener('change', async () => {
      problem.textContent = '';
      try {
        const files = [...upload.input.files];
        if (!files.length) return;
        if (files.length > 12 || files.reduce((n,f) => n + f.size, 0) > 64_000_000) throw Error('Choose at most 12 files and 64 MB in one selection.');
        if (files.some(f => f.name.toLowerCase().endsWith('.csv')) && files.length !== 1) throw Error('Add a CSV on its own so you can confirm its rows, columns and units.');
        const prepared = [];
        for (const file of files) {
          const raw = await bytes(file), suffix = file.name.toLowerCase().split('.').pop();
          const kinds = {txt:'text', md:'markdown', csv:'csv', pdf:'pdf', docx:'docx', html:'html', htm:'html', xlsx:'xlsx'};
          if (!kinds[suffix]) throw Error('Choose text, Markdown, CSV, PDF, Word (.docx), HTML or Excel (.xlsx).');
          if (suffix === 'csv') {
            new TextDecoder('utf-8',{fatal:true}).decode(raw);
            draft.upload = {data:encoded(raw),kind:'csv',name:file.name}; draft.selection = null;draft.upload_added=false;
            draft.csv = await request('/api/csv-preview',{data:draft.upload.data}); csvSheet(); return;
          }
          const preview = await request('/api/source-preview',{data:encoded(raw),kind:kinds[suffix],name:file.name});
          prepared.push({preview, acknowledged:false});
        }
        draft.materials.push(...prepared);
        await newSheet();
      } catch (failure) { problem.textContent = failure.message; }
    });
    const sources=make('details','ig-source-options');
    const names=[...draft.library.map(one=>one.title),...draft.materials.map(one=>one.preview.name)];
    if(draft.upload)names.push(draft.upload.name);
    const opener=make('summary','button','Add sources'+(names.length?' ('+names.length+')':''));
    opener.dataset.key='ig-add-sources';
    const chips=add(make('div','bar ig-source-chips'),...names.map(name=>make('span','tag',name)));
    add(sources,opener,upload.wrap,make('p','quiet',draft.upload?'Selected: '+draft.upload.name:'Files are read locally. No OCR, linked-resource fetch or assistant work starts during this preview.'));
    text.input.placeholder='Paste the facts, steps or examples you want to show.';
    const researchChoice=sourceChoice(text.wrap);
    const fromLibrary=button('Add from Document Library',()=>libraryPick(draftLibrary).then(done=>{if(done)void newSheet();}));fromLibrary.dataset.key='ig-new-library';
    const sourceBar=add(make('div','bar'),
      button('Add a folder',()=>folderSheet(found=>{draft.materials.push(...found.map(preview=>({preview,acknowledged:false})));void newSheet();})),
      button('Import selected studio material',()=>handoffSheet(preview=>{draft.materials.push({preview,acknowledged:false});void newSheet();})),
      fromLibrary,
      button('Add a Google Doc, Slides, public page or a file of links',()=>remoteSheet(preview=>{draft.materials.push({preview,acknowledged:false});void newSheet();},previews=>{for(const preview of previews)draft.materials.push({preview,acknowledged:false});void newSheet();})));
    sources.append(sourceBar);
    // The controls stay beside the brief even when new sources extend the form.
    title.wrap.after(researchChoice.group,sources,chips,researchChoice.hint,text.wrap);
    chips.hidden=!names.length;
    for(const chosen of draft.library){
      const kept=card(chosen.title,make('p','quiet','From the Document Library, revision '+chosen.revision+' · '+chosen.characters+' readable characters. It becomes a source when you save the brief.'),list(chosen.gaps));
      if(chosen.gaps.length){const ack=make('input');ack.type='checkbox';ack.checked=chosen.acknowledged;ack.addEventListener('change',()=>{chosen.acknowledged=ack.checked;});kept.append(add(make('label','check'),ack,document.createTextNode('I reviewed these gaps. Use only the readable text.')));}
      kept.append(button('Remove '+chosen.title,()=>{draft.library=draft.library.filter(one=>one!==chosen);void newSheet();}));
      form.append(kept);
    }
    if(draft.upload)form.append(button('Remove selected CSV',()=>{draft.upload=null;draft.csv=null;draft.selection=null;draft.upload_added=false;void newSheet();}));
    for (const material of draft.materials) {
      const preview = material.preview;
      const coverage = card(preview.name,make('p','quiet',preview.characters+' readable characters · '+preview.locations.length+' located parts'),
        detail('Preview readable text',documentText(preview.excerpt,preview.kind)),list(preview.warnings));
      if(missingCaptures.includes(preview.id))coverage.append(make('p','problem','This saved source capture is unavailable. Remove it and add the source again; your other answers are kept.'));
      if (!preview.readable) coverage.append(make('p','problem','No readable text was found. Remove this file and supply an accessible text or Word version.'));
      if (preview.warnings.length && preview.readable) {
        const ack = make('input'); ack.type = 'checkbox'; ack.checked = material.acknowledged;
        ack.addEventListener('change',()=>{material.acknowledged=ack.checked;});
        coverage.append(add(make('label','check'),ack,document.createTextNode('I reviewed these gaps. Use only the readable text.')));
      }
      coverage.append(button('Remove '+preview.name,()=>{draft.materials=draft.materials.filter(m=>m!==material);void newSheet();}));
      form.append(coverage);
    }
  } else if(draft.step===1) {
    const direction = field('How should we find the story?',draft.direction,'select');
    for(const [value,label] of [['direct','I know what to show'],['suggest','Suggest the story'],['hybrid','Build on my ideas']]) { const option=make('option','',label); option.value=value; direction.input.append(option); } direction.input.value=draft.direction; retain(direction.input,'direction');
    const audience=field('Audience and prior knowledge',draft.audience);
    audience.input.placeholder='Who will read this?';
    const purpose=field('Desired takeaway or purpose',draft.purpose);
    purpose.input.placeholder='What should readers remember?';
    retain(audience.input,'audience');retain(purpose.input,'purpose');
    const next=draft.research_first
      ? ['Choose research sources next','Save your brief, then choose where to look. Search starts only when you ask.']
      : ['Save your brief','Ask for story ideas when you’re ready.'];
    form.append(add(make('div','intake-outcome'),make('strong','',next[0]),make('p','',next[1])));
    add(form,audience.wrap,purpose.wrap);
    const constraints=Drafting.optionGroup('Advanced · Story and wording',[direction.wrap]);
    constraints.classList.add('intake-advanced');
    const choice=make('span','intake-choice');
    constraints.firstElementChild.append(choice);
    const describe=()=>{
      const count=lines(draft.must).length+lines(draft.locked).length+lines(draft.exclusions).length;
      choice.textContent=direction.input.selectedOptions[0].textContent+(count?' · '+count+(count===1?' instruction':' instructions'):'');
    };
    constraints.addEventListener('input',describe);
    constraints.addEventListener('change',describe);
    describe();
    for(const [key,label] of [['must','Must-show ideas — one per line'],['locked','Exact wording to preserve — one phrase per line'],['exclusions','Leave out — one item per line']]){
      const f=field(label,draft[key],'textarea');retain(f.input,key);constraints.append(f.wrap);
    }
    if(draft.must||draft.locked||draft.exclusions||draft.direction!=='suggest')constraints.open=true;
    const preset=field('Page size',draft.preset,'select');for(const [value,label] of PAGE_SIZES) { const option=make('option','',label);option.value=value;preset.input.append(option); }preset.input.value=draft.preset;retain(preset.input,'preset');
    const sample=formatSample(draft.preset);
    form.append(add(make('div','ig-size'),sample,preset.wrap));
    preset.input.addEventListener('change',()=>{sample.dataset.size=preset.input.value;});
    // What the chosen size holds, said at the point of choosing it, so a refusal later is no surprise.
    const suits=make('p','field-hint ig-size-suits');suits.id='ig-size-suits';suits.setAttribute('aria-live','polite');
    const tell=()=>{const found=PAGE_SIZES.find(([value])=>value===preset.input.value);suits.textContent=[found?.[2],found?.[3]].filter(Boolean).join(' · ');suits.hidden=!suits.textContent;};
    preset.input.setAttribute('aria-describedby',suits.id);preset.input.addEventListener('change',tell);tell();form.append(suits);
    form.append(constraints);
    try {
      const [prefs,capability]=await Promise.all([request('/api/preferences'),request('/api/computer')]);
      preferences=prefs;
      constraints.append(make('p','quiet','Brand: '+(prefs.brand.brand||'Choose in shared settings before composing.')),make('p','quiet',capability.disclosure));
    }catch(failure){problem.textContent=failure.message;}
  }
  const go=button(draft.step===1?(draft.research_first?'Save and set up research':'Save brief'):'Continue',()=>{},true);go.type='submit';
  const recoverSlot=make('div','bar');
  form.addEventListener('submit',async event=>{event.preventDefault();problem.textContent='';recoverSlot.replaceChildren();
    if(draft.step===0 && !draft.title.trim()) {invalid(title,'Give this infographic a working title.');return;}
    if(draft.step===0 && !draft.research_first && !draft.text.trim() && !draft.upload && !draft.materials.length && !draft.library.length) {
      problem.textContent='Paste notes, add a source or choose Research first.';
      form.querySelector('.ig-source-input').focus();return;
    }
    if(draft.materials.some(m=>!m.preview.readable || (m.preview.warnings.length&&!m.acknowledged)) || draft.library.some(one=>one.gaps.length&&!one.acknowledged)) {problem.textContent='Review the file previews and acknowledge readable-only coverage, or remove unreadable files.';return;}
    if(draft.step===0 && draft.materials.reduce((n,m)=>n+m.preview.characters, draft.library.reduce((n,one)=>n+one.characters,draft.text.length))>120000){problem.textContent='Choose smaller files or explicit excerpts within 120,000 readable characters for one story-planning job. Nothing was sent to an assistant.';return;}
    if(draft.upload?.kind==='csv' && !draft.selection) {problem.textContent='Preview and confirm the CSV selection first.';return;}
    if(missingCaptures.length){problem.textContent='A saved source capture is unavailable. Return to Information, remove it and add the source again.';return;}
    if(draft.step<1) {try{draft.step++;await keepIntake();await newSheet();}catch(failure){problem.textContent=failure.message;}return;}
    const controls=[...form.querySelectorAll('input,textarea,select,button')], disabled=controls.map(node=>node.disabled);controls.forEach(node=>node.disabled=true);
    try { draft.request_id=draft.request_id||requestId();await keepIntake();
      let p=draft.created;
      if(p){const current=(await request('/api/project?id='+encodeURIComponent(p.id))).project;if(current.revision!==p.revision)throw Error('The saved infographic changed after this form was saved. Open the saved draft to continue from its current version.');}
      if(!p) {draft.request_id=draft.request_id||requestId();p=(await request('/api/projects',{title:draft.title,preset:draft.preset,direction:draft.direction,request_id:draft.request_id})).project;draft.created=p;await keepIntake();if(p.revision!==0)throw Error('This saved infographic already has work. Open the kept infographic to continue; nothing was overwritten.');}
      p=(await request('/api/project',{id:p.id,expected_revision:p.revision,brief:{...p.brief,title:draft.title,preset:draft.preset,direction:draft.direction,audience:draft.audience,purpose:draft.purpose,must_show:lines(draft.must).map((text,i)=>({id:'r'+i,text})),locked_words:lines(draft.locked),exclusions:lines(draft.exclusions)}})).project;draft.created=p;await keepIntake();
      for (const material of draft.materials) {
        if (draft.imported.includes(material.preview.id)) continue;
        p=(await request('/api/action',{action:'source-import',id:p.id,expected_revision:p.revision,capture_id:material.preview.id,acknowledge_warnings:material.acknowledged})).result;
        draft.created=p; draft.imported.push(material.preview.id);await keepIntake();
      }
      if (draft.library.length && !draft.library_added) {
        p=(await request('/api/action',{action:'library',id:p.id,expected_revision:p.revision,picks:draft.library.map(({id,revision})=>({id,revision})),acknowledge_warnings:draft.library.some(one=>one.gaps.length)})).result;
        draft.created=p; draft.library_added=true;await keepIntake();
      }
      if (draft.upload && !draft.upload_added) {
        p=(await request('/api/action',{action:'source',id:p.id,expected_revision:p.revision,...draft.upload,selection:draft.selection})).result;
        draft.created=p;draft.upload_added=true;await keepIntake();
      }
      if (draft.text.trim() && draft.notes_text !== draft.text) {
        p=(await request('/api/action',{action:'source',id:p.id,expected_revision:p.revision,data:encoded(new TextEncoder().encode(draft.text)),kind:'text',name:'Pasted notes',...(draft.notes_source?{replace_id:draft.notes_source}:{})})).result;
        draft.created=p; draft.notes_text=draft.text; draft.notes_source=p.sources.find(source=>source.name==='Pasted notes').id;await keepIntake();
      }
      const researchFirst=draft.research_first;
      if(!await privateIntake.discard())throw Error(privateIntake.problem);
      closeSheet();resetIntake();await openProject(p.id);if(researchFirst&&here(p.id))await researchSheet();
    }catch(failure){problem.textContent=failure.message+' Your answers are still here.';if(draft.created)recoverSlot.replaceChildren(button('Open the kept infographic',()=>{closeSheet();openProject(draft.created.id);}));}finally{controls.forEach((node,index)=>node.disabled=disabled[index]);}
  });
  const saved=make('p','quiet field-hint');saved.dataset.intakeStatus='true';saved.setAttribute('role','status');
  for(const event of ['input','change'])form.addEventListener(event,()=>privateIntake.queue(draft));
  const discard=button('Discard draft',async()=>{if(!await Drafting.confirmInPlace(discard,{message:'Discard this unfinished form? Captured sources and any saved infographic stay in place.',action:'Discard draft'}))return;if(await privateIntake.discard()){resetIntake();closeSheet();void home();}else problem.textContent=privateIntake.problem;});
  add(form,problem,recoverSlot,saved,draft.created||draft.request_id?button('Open the saved draft',async()=>{await keepIntake(false);closeSheet();void home();openProject(draft.created?.id||draft.request_id);}):null,
    detail('Draft options',discard),
    foot(go,draft.step?button('Back',async()=>{draft.step--;await keepIntake();await newSheet();}):null,
      button('Save and close',async()=>{try{await keepIntake(false);closeSheet();void home();}catch(failure){problem.textContent=failure.message;}})));
  sheet('New infographic',form);privateIntake.status();
  $('sheet').scrollTop=0;
  if(title&&!draft.title)title.input.focus({preventScroll:true});
  else if(draft.step===1){
    stepRow.querySelector('[aria-current="step"]')?.focus({preventScroll:true});
  }


}
// A folder on this computer (only from a page opened here) or a Google Drive folder link: every
// readable document in it becomes a preview to review, as an uploaded file does.
function folderSheet(use){
  const where=field(here_local?'Folder on this computer or Google Drive folder link':'Google Drive folder link');
  where.input.placeholder=here_local?'~/Documents/Launch notes or https://drive.google.com/drive/folders/…':'https://drive.google.com/drive/folders/…';
  const problem=make('p','problem');problem.setAttribute('role','alert');
  const go=button('Read the folder',async()=>{
    if(!where.input.value.trim()){invalid(where,'Give a folder.');return;}
    go.disabled=true;problem.textContent='';
    try{
      const taken=[...draft.materials.map(m=>m.preview.name),...draft.library.map(one=>one.title)];
      const found=await request('/api/source-folder',{folder:where.input.value.trim(),taken});
      closeSheet();use(found.previews);
      const words=[found.said,found.next].filter(Boolean).join(' ');
      if(words)toast(words);
    }catch(f){problem.textContent=f.message;}finally{go.disabled=false;}
  },true);
  sheet('Add a folder',make('p','',here_local?'Every readable document in the folder is read on this computer and shown for review before anything is saved. A Google Drive folder is read with your Google sign-in.':'From a phone, give a Google Drive folder link, or upload the files. A folder on the computer can be added only on the computer.'),where.wrap,problem,add(make('div','bar'),go,button('Cancel',()=>{closeSheet();newSheet();})));
}
function csvSheet() {
  const data=draft.csv, form=make('form','ig-fields'); const rows=field('Data-row numbers, separated by commas',Array.from({length:data.row_count},(_,i)=>i+1).join(','));
  add(form,make('p','',data.row_count+' data rows. Choose exact rows and column types; numbers are never inferred.'),detail('CSV preview',make('pre','ig-csv-preview',JSON.stringify({columns:data.columns,rows:data.rows.slice(0,20)},null,2)),make('p','quiet','Preview shows at most 20 rows; selected row numbers control capture.')),rows.wrap);
  const columns=data.columns.map(name=>{const type=field(name+' type','text','select');for(const k of ['text','number','date']){const option=make('option','',k);option.value=k;type.input.append(option);}const unit=field(name+' unit (required for numbers)');const use=make('input');use.type='checkbox';use.checked=true;const label=add(make('label','check'),use,document.createTextNode('Include '+name));add(form,card(name,label,type.wrap,unit.wrap));return{name,type:type.input,unit:unit.input,use};});
  const problem=make('p','problem');problem.setAttribute('role','alert');const go=button('Confirm selected rows and columns',()=>{},true);go.type='submit';
  form.addEventListener('submit',async event=>{event.preventDefault();try{const selected=rows.input.value.split(',').map(v=>Number(v.trim())); if(selected.some(n=>!Number.isInteger(n)||n<1||n>data.row_count)||new Set(selected).size!==selected.length)throw Error('Choose unique data-row numbers from 1 to '+data.row_count+'.');const chosen=columns.filter(c=>c.use.checked).map(c=>({name:c.name,type:c.type.value,unit:c.unit.value}));if(!chosen.length||chosen.some(c=>c.type==='number'&&!c.unit.trim()))throw Error('Choose columns and explicit units for numeric columns.');const selection={confirmed:true,sha256:data.sha256,rows:selected,columns:chosen};await request('/api/csv-selection',{data:draft.upload.data,selection});draft.selection=selection;closeSheet();newSheet();}catch(failure){problem.textContent=failure.message;}});
  add(form,problem,add(make('div','bar'),go,button('Back to information',()=>{closeSheet();newSheet();})));closeSheet();sheet('Select CSV data',form);
}
async function openProject(id) {
  try { if(held?.project.id!==id)resetPicture(); const found=await request('/api/desk?id='+encodeURIComponent(id));
    clearTimeout(homeTimer);held=found;remember('project');renderProject();
    if(!listedProjects.length)void request('/api/projects').then(data=>{if(data?.projects)listedProjects=data.projects;}).catch(()=>{});
    try{sessionStorage.setItem('infographic-studio-project',id);}catch(f){}
    // Work this tab is already waiting on shows its own progress; work found running after a
    // reload, or started elsewhere, is followed without being started again.
    if(!running.has(id)&&held.activity?.state==='running')void resumeActivity(id,held.activity);
    else if(!running.has(id)&&held.activity?.state==='failed'&&held.activity.problem&&!inlinePlanIssue(held.activity))error(held.activity.problem);
  }
  catch(failure) {error(failure.message);}
}
async function deliveryBlob(manifest,format) {
  const route='/api/download?id='+encodeURIComponent(held.project.id)+'&export='+encodeURIComponent(manifest.id)+'&format='+format;
  const response=await fetch(route,{headers:{'X-Infographic-Studio-Token':token}});if(!response.ok)throw Error('This saved delivery could not be read.');
  return response.blob();
}
async function download(manifest,format,view=false) {
  const url=URL.createObjectURL(await deliveryBlob(manifest,format));if(view) return url;
  const link=make('a');link.href=url;link.download=(manifest.draft?'draft-':'')+'infographic.'+({text:'txt'}[format]||format);link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
// The desk follows the same saved request as the sheet. Only the status line and
// the next action change, so a person reading the brief never loses their place.
function followResearch(desk,toolbar,sourceLink,route,story,next,needs,first){
  const id=desk.project.id,initial=benchRest,lead=route.querySelector('.ig-needs');
  const hint=make('p','quiet');hint.setAttribute('role','status');
  const supply=first&&!desk.project.sources.length?button('Add my own sources',()=>sourceSheet()):null;
  if(supply)route.append(supply);
  route.append(hint);
  let timer,sequence=0;
  const active=()=>held===desk&&here(id)&&route.isConnected;
  const steps=route.querySelectorAll('.workflow-step');
  if(first)lead.setAttribute('role','status');
  const update=(state)=>{
    if(!active())return;
    clearTimeout(timer);const mine=++sequence;
    if(state?.current===false)state=null;
    const live=['working','pausing','stopping'].includes(state?.state);
    const phase=state?.phase||state?.progress?.phase;
    desk.research=state?{state:state.state,phase}:null;
    const note=({discovery:'Finding public references',fetch:'Reading public references',investigate:'Collecting evidence',
      synthesize:'Combining findings',review:'Checking sources'})[phase]||'Research in progress';
    const words=({working:note,pausing:'Pausing research',stopping:'Stopping research',paused:'Research paused',
      complete:'Research is ready for review',failed:'Research needs attention',stopped:'Research stopped',
      'needs-attention':'Check the last research request'})[state?.state];
    const label=live?'View research':state?.state==='complete'?'Review research':state?'Open research':'Research this topic';
    const evidence=first&&(!desk.project.sources.length||!!state);
    const text=(node,value)=>{if(node.textContent!==value)node.textContent=value;};
    text(sourceLink,label);
    if(first){
      primary=evidence?label:next[0];
      text(toolbar,primary);
      const hideStory=live||state?.state==='complete';
      if(story&&story.hidden!==hideStory){story.hidden=hideStory;drawParts();}
      const current=evidence?0:1;
      if(steps[current]?.getAttribute('aria-current')!=='step'){
        for(const [index,step] of Array.from(steps).slice(0,2).entries()){
          step.dataset.state=index===current?'current':index<current?'done':'waiting';
          step.querySelector('.bead').dataset.state=index>current?'none':step.dataset.state;
          step.setAttribute('aria-label',step.textContent+(index<current?' (done)':''));
          if(index===current)step.setAttribute('aria-current','step');
          else step.removeAttribute('aria-current');
        }
      }
      if(supply)supply.hidden=!!state;
      text(lead.querySelector('strong'),live?'Now: ':'Needs you: ');
      const prompt=words||'Research this topic or add your own sources before finding the story.';
      if(lead.lastChild.textContent!==(evidence?prompt:needs))lead.lastChild.textContent=evidence?prompt:needs;
      benchRest=live?'working':initial;
    }
    hint.hidden=!state||first;
    if(!hint.hidden&&hint.dataset.words!==words){
      hint.dataset.words=words;
      hint.replaceChildren(make('span','',words),button(label,researchSheet));
    }
    toolbar.dataset.research=String(evidence);
    if(first&&$('ig-pulse')){
      $('ig-pulse').dataset.state=running.has(id)?'working':benchRest;
      route.dataset.move=benchRest==='yours'&&!running.has(id)?'yours':'';
    }
    if(live)timer=setTimeout(async function check(){
      if(Drafting.hidden())await Drafting.shown();
      if(mine!==sequence||!active())return;
      if($('sheet').open){timer=setTimeout(check,2500);return;}
      try{
        const result=await request('/api/research-status?id='+encodeURIComponent(id));
        if(mine===sequence&&active())update(result);
      }catch(f){
        if(mine===sequence&&active()){
          text(sourceLink,'Check research');
          if(first)text(toolbar,'Check research');
          timer=setTimeout(check,5000);
        }
      }
    },2500);
  };
  desk.showResearch=update;
  update(desk.research);
}
function planRecovery(plan) {
  const fresh=()=>action('suggest',{fresh:true});
  const review=button('Review source material',reviewCapturedSources);
  const request=button('Ask for a new plan',fresh);
  if(plan.blocked){
    const issue=card('This story needs a correction',make('p','',plan.detail),
      make('p','quiet','Check the source or ask the assistant for a different story using the same material. Only a new plan uses assistant allowance.'),
      add(make('div','bar'),review,request));
    issue.setAttribute('role','status');
    return {label:'Review source material',run:reviewCapturedSources,
      needs:'One or more claims could not be verified. Your sources are saved.',card:issue};
  }
  const run=()=>action('suggest',{saved_only:true});
  return {label:'Use saved plan',run,needs:'Check the saved plan on this computer, then choose a story. No assistant request.',
    card:card('Your plan is saved',make('p','','You can continue with your existing research.'),
      button('Use saved plan',run),detail('Other options',review,
        make('p','quiet','A new plan starts another assistant request.'),request))};
}

function renderProject() {
  const p=held.project, selected=p.stories.find(s=>s.id===p.selected_story);
  const nativeReady=canSetType(selected,p);
  const currentDelivery=held.deliveries.find(d=>d.current), checked=held.review_checked&&p.checks.length&&p.checks.every(c=>c.status==='passed'), approved=p.approval&&checked, needsArtwork=p.scene?.art_regions?.length&&!p.scene.elements.some(e=>e.kind==='artwork');
  const savedPlan=held.planning_response?.available;
  const stage=held.roadmap?.stage, approvedFiles=held.deliveries.find(d=>d.approved_current);
  // One rule picks the toolbar's primary action, and Needs you always names it: the stage's
  // action from the roadmap, unless saved artwork, an older plan or layout comes first.
  const run={
    story:()=>action('suggest'),
    choose:()=>{const group=$('story-choice');group.scrollIntoView({behavior:calm()?'auto':'smooth'});group.querySelector('button')?.focus({preventScroll:true});},
    build:compose, preview:()=>action('preview'), review:()=>reviewSheet(currentDelivery),
    check:()=>action('check'), approve:approveRevision, export:()=>action('export',{draft:false}),
    deliver:()=>approvedFiles&&deliverySheet(approvedFiles),
    updates:()=>{const node=$('ig-stale');if(node){node.scrollIntoView({behavior:calm()?'auto':'smooth',block:'start'});node.querySelector('button')?.focus({preventScroll:true});}}};
  let next=[held.roadmap?.action||'Find the story',run[stage]||run.story],needs=held.roadmap?.needs||'Find the story: your assistant proposes source-backed explanations.';
  if(stage==='choose')needs=p.stories.length>1?'Pick the version that makes your point clearest.':'Use this story or ask for changes.';
  const recovery=savedPlan&&!p.stories.length?planRecovery(held.planning_response):null;
  if(recovery&&(!stage||stage==='story')){next=[recovery.label,recovery.run];needs=recovery.needs;}
  if(p.scene&&needsArtwork){next=['Build page',compose];needs='Build page: this page still needs its artwork.';}
  if(selected&&!nativeReady&&!held.editorial_available&&(!p.scene||!p.scene.visual_version)){next=['Make this story visual',()=>reviseStorySheet(selected,true)];needs='Make this story visual: its labels are too long for diagrams, so your assistant suggests a visual plan first.';}
  else if(selected&&p.scene&&!p.scene.visual_version){next=['Rebuild visual layout',()=>action('visual-layout')];needs='Rebuild visual layout: this page uses an older layout. Rebuilding runs on this computer.';}
  const failedStep=held.workflow_recovery;
  if(failedStep?.current&&failedStep.state==='failed'&&failedStep.next_action){next=[failedStep.next_label,()=>action(failedStep.next_action,failedStep.next_values,failedStep.revision)];needs=failedStep.next_label+': '+failedStep.label+' could not finish. Completed work is kept.';}
  const longStory=failedStep?.current&&['shorten','edit-section'].includes(failedStep.fix)&&p.stories.find(s=>s.id===p.selected_story);
  if(longStory&&failedStep.fix==='edit-section'){
    next=['Edit story copy',()=>storyCopy(longStory)];
    needs=failedStep.message;
  }else if(longStory){
    next=['Shorten the story',()=>fitStory(longStory,failedStep)];
    needs=longStory.blocks.length>1?'Choose a one-page draft or keep every section on multiple pages.':'Shorten the story to fit one page.';
  }
  const recoverable=held.recovery.find(r=>r.local_artwork_available),uncertain=held.recovery.find(r=>!r.local_artwork_available);
  // New image work is refused while a request is uncertain, so cancelling it comes first.
  if(uncertain&&!recoverable){next=['Cancel uncertain request',()=>action('image-cancel',{request_id:uncertain.attempt_id})];needs='Cancel uncertain request: '+imageUncertain.charAt(0).toLowerCase()+imageUncertain.slice(1).replace(' Cancel it under Image work needs attention before starting new image work.',' New image work can start once it is cancelled.');}
  if(recoverable){next=['Recover saved artwork',()=>action('image-recover',{request_id:recoverable.attempt_id})];needs='Recover saved artwork: '+imageFound.charAt(0).toLowerCase()+imageFound.slice(1).replace(' Choose Recover saved artwork to place',' Recovering places');}
  primary=next[0];
  const first=!p.stories.length&&!savedPlan&&next[1]===run.story;
  const toolbar=button(next[0],()=>toolbar.dataset.research==='true'?researchSheet():next[1](),true);
  heading(p.brief.title,free(button('Infographics',home)),toolbar);
  const delivery=held.deliveries.find(d=>d.current) || held.deliveries[0];
  const doing=make('section','card ig-doing');doing.id='ig-doing';doing.hidden=true;doing.setAttribute('aria-label','What the assistant is doing');
  const finished=stage==='deliver'&&Boolean(approvedFiles)&&next[1]===run.deliver;
  const route=standing(held.roadmap,p,delivery,needs,finished);
  const parts=[doing,route];
  if(held.activity?.state==='interrupted')parts.push(interruptedCard(held.activity));
  parts.push(staleCard(p));
  if(failedStep?.state==='failed' && failedStep.current)parts.push(card(longStory?'Choose how to fit the story':'Continue from the saved step',recoveryContent(failedStep)));
  if(held.recovery.length) parts.push(card('Image work needs attention',...held.recovery.map(r=>add(make('div','stack'),make('p','',r.message),r.local_artwork_available?button('Recover saved artwork',()=>action('image-recover',{request_id:r.attempt_id})):button('Cancel uncertain request',()=>action('image-cancel',{request_id:r.attempt_id}))))));
  if(selected&&((p.scene&&!p.scene.visual_version)||(!nativeReady&&!held.editorial_available))){
    parts.push(card('Make this a visual infographic',make('p','','Earlier versions and captured facts are kept. A visual plan uses concise labels, diagrams and comparisons rather than paragraph blocks.'),
      button('Make this story visual',()=>reviseStorySheet(selected,true)),
      nativeReady?button('Rebuild visual layout',()=>action('visual-layout')):make('p','quiet','This older plan uses sentence-length labels. Make a visual plan first so the diagrams remain readable.')));
  }
  if(recovery)parts.push(partAt('story',recovery.card));
  else if(!p.stories.length&&p.sources.length)parts.push(partAt('story',card('Your brief',make('p','',p.brief.purpose||p.brief.title),make('p','quiet',[p.brief.audience,p.sources.length+(p.sources.length===1?' source':' sources')].filter(Boolean).join(' · ')),button('Find the story',()=>action('suggest')),detail('Advanced: author in your conversation',make('p','','Your assistant can save located facts and story proposals directly from a conversation, using Infographic Studio’s action JSON, without this page or a nested planning assistant. See docs/conversation.md.')))));
  if(held.planning_response?.problem)parts.push(card('Saved planning response needs attention',make('p','problem',held.planning_response.problem)));
  let chosenStory=null;
  if(p.stories.length){
    const choices=storyChoices(p,selected);
    if(!p.scene)parts.push(choices);
    else{
      delete choices.dataset.igPart;
      chosenStory=partAt('story',detail('Story: '+selected.headline,choices));
    }
  }
  if(selected&&!p.scene&&!longStory){
    const ready=card('Ready to build',make('p','quiet',p.brand?'Using '+p.brand.identity.name+'.':'Your current brand will be saved with this page.'),button('Build page',compose));
    ready.append(button('Edit story copy',()=>storyCopy(selected)));
    parts.push(partAt('page',ready));
  }
  // With a page built, the page comes first and the chosen story waits below it.
  if(delivery||p.scene){const page=workbench(p,delivery);if(page&&page.dataset){page.dataset.zone='work';page.dataset.igPart='page';}parts.push(page);}
  parts.push(chosenStory);
  if(p.scene) {
    parts.push(detail('Layout alternatives',
      !p.scene.page_count&&p.brief.preset!=='poster'&&nativeReady&&!Object.keys(p.stale||{}).length?button('Make a tall poster',()=>posterSheet(p)):null,
      button('Visual infographic',()=>nativeReady?action('visual-layout'):reviseStorySheet(selected,true)),button('Stacked blocks',()=>action('layout',{arrangement:'stack'})),button('Two columns',()=>action('layout',{arrangement:'columns'}))));
    if(p.scene.art_regions?.length)parts.push(partAt('artwork',detail('Artwork and image brief',card('Explanatory artwork',button('Revise this artwork',reviseArtSheet),make('p','',p.scene.art_mode==='editorial'?'The whole poster is one image. Revise it to correct printed text or artwork.':'Labels and chart marks stay editable alongside the illustration.'),...p.assets.map(a=>button('Compose saved image '+a.id,()=>action('compose-image',{asset_id:a.id}))),button('Suggest precise art direction',()=>action('art-direct')),detail('Advanced: write the art direction yourself',button('Describe subjects and relationships',artSheet)),...p.image_briefs.map(b=>detail('Saved image brief',make('pre','ig-csv-preview',b.prompt),button('Generate artwork using selected provider',()=>startImage(b))))))));
    if(delivery?.current)parts.push(partAt('review',finishCard(p,delivery,checked,approved)));
  }
  for(const sent of held.google_deliveries||[])parts.push(card((sent.current?'Google delivery':'Earlier Google delivery')+' · revision '+pageOf(sent),sent.url?googleLink(sent.url,'Open delivered Google Doc'):make('p','quiet','Outcome uncertain. Read-only reconciliation checks for the saved request; it never resends.'),sent.url?null:button('Reconcile Google delivery',()=>action('google-deliver',{export_id:sent.export_id,request_id:sent.request_id,account:sent.account,folder:sent.folder,reconcile:true},sent.revision))));
  if(held.visual_review)parts.push(detail('Visual review: '+held.visual_review.status,list(held.visual_review.observations),...held.visual_review.findings.map(f=>card(f.region_id+': '+(f.blocking?'Needs correction':'Suggestion'),make('p','',f.message),make('p','',f.correction)))));
  if(p.checks.length)parts.push(partAt(delivery?.current&&p.scene?'':'review',card('Checks for this page',...p.checks.map(c=>add(make('div','stack'),make('strong','',({'coverage':'Required content','facts':'Factual support','layout':'Page layout','brand-accessibility':'Brand and accessibility','visual':'Visual review'}[c.kind]||c.kind)+': '+c.status),list(c.findings || []))))));
  const editBrief=button('Edit brief',()=>briefSheet());editBrief.dataset.key='ig-edit-brief';
  const updateSources=button('Add or update supplied information',()=>sourceSheet());updateSources.dataset.key='ig-source-update';
  const importMaterial=button('Import selected studio material',()=>handoffSheet(preview=>sourceImportSheet(preview,'','ig-source-material')));importMaterial.dataset.key='ig-source-material';
  const research=button('Research this topic',researchSheet);research.dataset.key='ig-research';
  parts.push(partAt('brief',detail('Brief and requirements',editBrief,make('p','',p.brief.audience||'Audience not specified'),list(p.brief.must_show.map(r=>r.text)))));
  parts.push(partAt('sources',detail('Sources and facts',updateSources,importMaterial,libraryAddButton(),make('p','quiet',LIBRARY_CLEARS),research,...p.sources.map(s=>card(s.name||s.id,make('p','quiet',s.characters+' captured characters'),...libraryNote(s),button('Review '+(s.name||s.id),()=>sourceTextSheet(s)))),list(held.source_findings.map(f=>f.message)),...p.facts.map(f=>card(f.statement,make('p','quiet','Supplied assertion; not independently corroborated.'),list((f.evidence||[]).map(q=>q.source_id+' ['+q.start+'–'+q.end+']: '+(q.quote||''))))))));
  if(held.image_history?.length)parts.push(detail('Image requests and usage',...held.image_history.map(a=>add(make('div','stack'),make('p','',usageWords(a)),make('p','quiet',a.usage?'Reported tokens: '+(a.usage.input_tokens??'unknown')+' in / '+(a.usage.output_tokens??'unknown')+' out. Cost: '+(a.usage.cost??'not reported')+'.':'Usage not reported; no estimate was invented.'),button('Inspect saved image request',()=>imageRequestSheet(a.id))))));
  if(held.deliveries.length)parts.push(partAt('files',detail('Saved files',make('p','quiet','Every rendered revision keeps its files. Approved files never change; an edit makes a new draft.'),...held.deliveries.map(savedFiles))));
  // What the assistant did in each job, newest first, read only when it is opened.
  if(typeof StudioActivity!=='undefined')parts.push(StudioActivity.logCard({key:'activity-log '+p.id,load:()=>request('/api/activity-log?id='+encodeURIComponent(p.id)),
    entry:entry=>request('/api/activity-log?'+new URLSearchParams({id:p.id,entry}))}));
  let moreHistory=null;
  if(held.history.length>=100&&held.history.at(-1).revision>0)moreHistory=button('Older revisions',()=>olderHistory(moreHistory));
  parts.push(partAt('history',detail('History',make('p','quiet','Each saved revision is kept. Restoring makes new work and never brings back an approval.'),add(make('div','desk-versions'),...historyGroups(held.history).map((g,i)=>historyGroup(g,i===0))),moreHistory)));
  // Where this stands is this studio's one status surface: the route, Needs you, the
  // revisions and the downloads. The shell adds only the line of light above it; the page
  // itself takes the middle and everything else the rail beside it. paintWork keeps the
  // light and the card's amber edge true as work starts and ends, without drawing again.
  if(typeof StudioShell!=='undefined'){
    benchRest=finished?'still':'yours';
    const light=StudioShell.pulse(benchRest);light.id='ig-pulse';parts.unshift(light);
  }
  const shown=parts.filter(Boolean),light=shown[0]?.id==='ig-pulse'?shown.shift():null;
  const listed=typeof StudioShell!=='undefined'&&typeof StudioShell.parts==='function';
  const canvas=shown.find(node=>node.dataset?.igPart==='page'&&node.dataset?.zone==='work');
  if(canvas&&!held.recovery.length&&held.activity?.state!=='interrupted'&&held.workflow_recovery?.state!=='failed'&&!Object.values(p.stale||{}).some(Boolean)){
    shown.splice(shown.indexOf(canvas),1);
    shown.unshift(canvas);
  }
  let column=shown;
  if(listed&&!shown.some(node=>node.dataset?.zone==='work')){const work=add(make('div','stack ig-column'),...shown);work.id='ig-column';work.dataset.zone='work';column=[work];}
  if(!partShown||partShown.project!==p.id){const kept=history.state?.infographicPart;partShown=kept&&kept.project===p.id&&typeof kept.part==='string'?{project:p.id,part:kept.part}:null;}
  $('main').replaceChildren(...[light,...column].filter(Boolean));
  if(route)followResearch(held,toolbar,research,route,shown.find(node=>node.dataset.igPart==='story'),next,needs,first);
  partsSaid='';
  paintWork();     // this infographic's running work, its list of parts and its locked controls
  if(partShown)revealPart(partShown.part,{focus:false,scroll:false});   // the part marked stays open
  restoreBench();
}
// --- the parts of this infographic ------------------------------------------------------
// Down the left of the page (StudioShell.parts; docs/design/ui-kit.md, "The parts of a
// project"), one control above it narrower. The page stays one scrolling column: choosing a
// part brings it into view, opened, with the focus on its heading, and marks it current. The
// part chosen is kept in this tab's history state (`infographicPart`, beside the address,
// never in its fragment), so Back returns to the part before and a reload marks it again.
// A part says Writing while work on it runs, Out of date from the page's own stale marks,
// Needs you while the story waits to be chosen or the page to be reviewed or approved, and
// the page Draft or Ready (approved). Nothing else is said: no state is invented.
function partAt(id,node){if(node&&id)node.dataset.igPart=id;return node;}
const PART_NAMES={story:'Story',page:'Page',artwork:'Artwork',review:'Review and checks',files:'Saved files',brief:'Brief',sources:'Sources and facts',history:'History'};
const WORK_PARTS={suggest:'story','revise-story':'story',build:'page',repair:'page',preview:'page','visual-layout':'page','refresh-page':'page','art-direct':'artwork','image-start':'artwork','revise-art':'artwork','image-recover':'artwork','inspect-images':'review',review:'review',approve:'files',export:'files','google-deliver':'files'};
const STALE_PARTS={facts:'sources',stories:'story',page:'page',artwork:'artwork'};
let partShown=null,partsSaid='';
function partWorking(){const work=held&&running.get(held.project.id);if(!work)return '';const verb=Object.keys(workLabels).find(key=>workLabels[key]===work.label);return WORK_PARTS[verb]||'';}
function partState(id){
  const p=held.project,stage=held.roadmap?.stage;
  if(partWorking()===id)return 'Writing';
  if(Object.keys(STALE_PARTS).some(key=>STALE_PARTS[key]===id&&p.stale?.[key]))return 'Out of date';
  if(id==='story'&&stage==='choose'||id==='review'&&['review','approve'].includes(stage))return 'Needs you';
  if(id==='page'&&p.scene)return held.deliveries.some(d=>d.current&&d.approved_current)?'Ready':'Draft';
  return '';
}
function partGroups(){
  const p=held.project,here=new Set(Array.from($('main').querySelectorAll('[data-ig-part]'),node=>node.hidden?null:node.dataset.igPart));
  const part=id=>here.has(id)?{id,name:PART_NAMES[id],state:partState(id),
    count:id==='sources'?p.sources.length+(p.sources.length===1?' source':' sources'):id==='files'?held.deliveries.length+(held.deliveries.length===1?' revision':' revisions'):undefined}:null;
  return [{title:'Infographic',parts:['story','page','artwork','review','files'].map(part).filter(Boolean)},
    {title:'Behind it',parts:['brief','sources','history'].map(part).filter(Boolean)}];
}
// The list said again whenever what it says changes (paintWork asks on every change of work);
// the part the person is on in it keeps the focus.
function drawParts(){
  if(screen!=='project'||!held||typeof StudioShell==='undefined'||typeof StudioShell.parts!=='function')return;
  const main=$('main'),old=Array.from(main.children).find(node=>node.matches('nav.parts'));
  const groups=partGroups(),chosen=partShown?.project===held.project.id?partShown.part:null,said=JSON.stringify([groups,chosen]);
  if(old&&said===partsSaid)return;
  partsSaid=said;
  const nav=StudioShell.parts({label:'Parts of this infographic',key:'ig-parts',groups,chosen,choose:choosePart});
  for(const control of nav.querySelectorAll('button'))free(control);   // a way around the page stays free while work runs
  const focused=old&&old.contains(document.activeElement)?document.activeElement.dataset.key:'';
  const light=$('ig-pulse');
  if(old)old.replaceWith(nav);else if(light&&light.parentElement===main)light.after(nav);else main.prepend(nav);
  if(focused)Array.from(nav.querySelectorAll('button')).find(node=>node.dataset.key===focused)?.focus({preventScroll:true});
}
// A part brought into view: every disclosure around it opened, and the focus on its heading
// (a disclosure's own summary, or the card's title).
function revealPart(id,{focus=true,scroll=true}={}){
  const main=$('main'),node=main.querySelector('[data-ig-part="'+id+'"]');if(!node)return false;
  for(let at=node;at&&at!==main;at=at.parentElement)if(at.tagName==='DETAILS')at.open=true;
  const head=node.tagName==='DETAILS'?node.querySelector(':scope > summary'):node.querySelector('h2');
  if(scroll)node.scrollIntoView({block:'start',behavior:calm()?'auto':'smooth'});
  if(focus&&head){if(head.tagName!=='SUMMARY')head.tabIndex=-1;head.focus({preventScroll:true});}
  return true;
}
function choosePart(id){
  const project=held.project.id;
  if(!(partShown?.project===project&&partShown.part===id)){
    partShown={project,part:id};
    try{history.pushState({...(history.state||{}),infographicPart:partShown},'');}catch(f){}
  }
  drawParts();revealPart(id);
}
// Back and Forward between parts: the part the entry names, on its infographic (opened again
// when the person had left it); an entry before the first part chosen is the page's top.
async function partsReturn(event){
  const kept=event.state?.infographicPart,id=kept&&typeof kept.project==='string'&&/^[A-Za-z0-9_-]{1,64}$/.test(kept.project)?kept.project:'';
  if(id&&(screen!=='project'||held?.project.id!==id)){await openProject(id);if(!here(id))return;}
  if(screen!=='project'||!held)return;
  partShown=id&&typeof kept.part==='string'?{project:id,part:kept.part}:null;
  drawParts();
  if(partShown)revealPart(partShown.part);else scrollTo({top:0,behavior:calm()?'auto':'smooth'});
}
window.addEventListener('popstate',partsReturn);
// The visual editor keeps its place across saves, reloads and other actions in this tab:
// the selected element, unsaved words for each element, and the last saved confirmation.
let bench={project:'',element:'',drafts:{},saved:null,failed:'',unchanged:false,focus:false,scroll:null};
// Every infographic's unsaved words and selected element, by project then element.
let benchStore={drafts:{},elements:{}};
// The editor last drawn: its words field and how it says its state again in place.
let benchShown=null;
try{const kept=JSON.parse(sessionStorage.getItem('infographic-studio-bench')||'null');
  if(kept&&typeof kept==='object'&&kept.drafts&&typeof kept.drafts==='object'&&!Array.isArray(kept.drafts))benchStore={drafts:kept.drafts,elements:kept.elements&&typeof kept.elements==='object'?kept.elements:{}};}catch(f){}
// Typing keeps its words in this tab a moment after the last key, and at once when the field
// is left or the page hidden, rather than on every keystroke (#564).
let benchTimer=null;
function keepBenchSoon(){clearTimeout(benchTimer);benchTimer=setTimeout(keepBench,300);}
window.addEventListener('pagehide',()=>{if(benchTimer)keepBench();});
function keepBench(){
  clearTimeout(benchTimer);benchTimer=null;
  if(bench.project){benchStore.elements[bench.project]=bench.element;if(Object.keys(bench.drafts).length)benchStore.drafts[bench.project]=bench.drafts;else delete benchStore.drafts[bench.project];}
  try{sessionStorage.setItem('infographic-studio-bench',JSON.stringify(benchStore));}catch(f){}
}
function when(value){const date=value?new Date(value):null;return date&&!isNaN(date)?date.toLocaleString([], {dateStyle:'medium',timeStyle:'short'}):'';}
function ledgerItem(name,words,state,detail){
  const bead=make('span','bead');bead.dataset.state=state;bead.setAttribute('aria-hidden','true');
  return add(make('div','ig-ledger-item'),make('span','quiet',name),add(make('strong','state'),bead,document.createTextNode(words)),detail?make('span','quiet ig-ledger-detail',detail):null);
}
function posterSheet(p){
  if(Object.keys(bench.drafts).length){error('Save or discard your unsaved words before changing the layout.');return;}
  sheet('Make a tall poster?',make('p','','Fit the saved story on one editable page. Keep every section, caption and source. No image request.'),
    make('p','quiet','This replaces the current layout and clears approval. Page-only edits and artwork stay in History.'),
    add(make('div','bar'),button('Create tall poster',async()=>{
      if(await rendererReady()&&here(p.id))await action('visual-layout',{poster:true},p.revision);
    },true),button('Cancel',closeSheet)));
}
// Read the same immutable file as Download text. An earlier preview can be on
// screen during editing, so the current project is not a safe transcript.
function readingView(delivery,scroll,fit,actual){
  const paper=make('article','ig-reading');
  paper.tabIndex=0;
  paper.setAttribute('aria-label','Reading view, revision '+pageOf(delivery));
  paper.hidden=true;
  let state='idle';
  const read=free(button('Reading view',async()=>{
    scroll.hidden=true;paper.hidden=false;
    for(const control of [fit,actual])control.setAttribute('aria-pressed','false');
    read.setAttribute('aria-pressed','true');
    if(state!=='idle')return;
    state='loading';
    paper.textContent='Opening saved text…';
    try{
      const content=await (await deliveryBlob(delivery,'text')).text();
      const [title,status,...lines]=content.split(/\r?\n/);
      paper.replaceChildren(make('span','folio-label',status),make('h3','',title));
      const notes=detail('Source details');
      let sources=false;
      for(const line of lines){
        if(!line.trim())continue;
        if(line.startsWith('Source identities ('))sources=true;
        const page=/^Page [0-9]+ of [0-9]+$/.test(line);
        (sources?notes:paper).append(make(page?'h4':'p',line.includes(' → ')?'ig-relation':'',line));
      }
      if(sources)paper.append(notes);
      state='ready';
    }catch(f){state='idle';paper.textContent=f.message+' Select Reading view to retry.';}
  }));
  read.setAttribute('aria-pressed','false');
  function close(){
    paper.hidden=true;scroll.hidden=false;
    read.setAttribute('aria-pressed','false');
    const original=!!scroll.querySelector('.ig-preview-actual');
    actual.setAttribute('aria-pressed',String(original));fit.setAttribute('aria-pressed',String(!original));
  }
  for(const control of [fit,actual])control.addEventListener('click',close);
  return {read,paper,close};
}

function workbench(p,delivery){
  if(bench.project!==p.id){keepBench();bench={project:p.id,element:String(benchStore.elements[p.id]||''),drafts:{...(benchStore.drafts[p.id]||{})},saved:null,failed:'',unchanged:false,focus:false,scroll:null};}
  const names=held.elements||[],n=held.page_revision;
  // With no current page there is nothing to update: say which page this is and the next step.
  const stage=held.roadmap?.stage,again=stage==='build'?'Build the page again to edit or approve it.':(stage==='choose'?'Choose a story':held.planning_response?.blocked?'Review source material':held.planning_response?.available?'Use saved plan':'Find the story')+' and build the page again to edit or approve it.';
  const kept=delivery&&!delivery.current&&p.approval;      // a rename kept the approval
  const view=make('section','card stack ig-view');view.append(make('h2','card-title',!delivery?'Page preview':!p.scene?'Earlier page (revision '+pageOf(delivery)+')':kept?'Approved revision '+n+': prepare its files':!delivery.current?'Earlier preview: update it to see your changes':delivery.draft&&p.approval?'Approved revision '+n+': prepare its files':delivery.draft?'Draft page':delivery.approved_current?'Approved delivery':pageOf(delivery)===n?'Approval withdrawn: approve revision '+n+' again':'Earlier approval: review the current revision'));
  const mark=make('div','ig-mark');mark.hidden=true;mark.setAttribute('aria-hidden','true');
  let img=null,figure=null;
  if(delivery){
    img=make('img','ig-preview');img.alt='Rendered '+(delivery.draft?'draft':'approved')+' infographic, revision '+pageOf(delivery);
    if(p.scene){img.width=Math.round(p.scene.width);img.height=Math.round(p.scene.height);}
    figure=add(make('div','ig-figure'),img,mark);
    // The page's scroll region takes focus, so a keyboard can pan the page at actual pixels
    // with the arrow keys, Page Up/Down, Home and End. The zoom controls sit just before it.
    const scroll=add(make('div','ig-preview-scroll'),figure);scroll.tabIndex=0;scroll.setAttribute('role','region');
    const fit=free(button('Fit page',()=>zoom(false))),actual=free(button('Actual pixels',()=>zoom(true)));
    function zoom(original){img.classList.toggle('ig-preview-actual',original);figure.classList.toggle('ig-actual',original);fit.setAttribute('aria-pressed',String(!original));actual.setAttribute('aria-pressed',String(original));scroll.setAttribute('aria-label',original?'Page at actual pixels':'Page preview');}
    zoom(false);
    const reader=readingView(delivery,scroll,fit,actual);
    const zooming=add(make('div','ig-page-tools ig-zoom'),fit,actual,reader.read);
    view.closeReading=reader.close;
    if(delivery.current&&p.scene?.page_count){
      const count=p.scene.page_count;
      if(!Object.keys(p.stale||{}).length)zooming.append(button('Make a tall poster',()=>posterSheet(p)));
      view.append(make('p','quiet',count+' pages · PDF keeps page breaks. PNG and SVG scroll as one image.'));
      for(let i=0;i<count;i++)zooming.append(free(button('Page '+(i+1),()=>{
        reader.close();
        const jump=()=>{scroll.scrollTop=img.clientHeight*i/count;};
        if(img.naturalHeight)jump();else img.addEventListener('load',jump,{once:true});
        scroll.focus({preventScroll:true});
      })));
    }
    const tools=make('div','ig-page-tools');
    const which=delivery.draft?' draft':delivery.approved_current?'':' (earlier approved)';
    for(const format of ['png','pdf','svg','text'])tools.append(free(button('Download '+FORMAT_NAMES[format]+which,async()=>{try{await download(delivery,format);}catch(f){error(f.message);}})));
    if(delivery.approved_current){if(primary!=='Deliver approved page')tools.append(button('Deliver approved page',()=>deliverySheet(delivery)));tools.append(button('Share to team repository',()=>shareSheet(delivery)));}
    const library=delivery.approved_current?keptPart(delivery):null;
    if(!p.scene)view.append(make('p','','Your current work, revision '+n+', has no page yet. '+again),make('p','quiet','This is revision '+pageOf(delivery)+(delivery.draft?', a draft.':'. Its approved files stay downloadable and unchanged.')));
    else if(kept)add(view,make('p','quiet','Shows approved revision '+pageOf(delivery)+'. Prepare the approved files for revision '+n+' on this computer so they carry its title. Nothing is sent anywhere.'),primary==='Prepare approved files'?null:button('Prepare approved files',()=>action('export',{draft:false}),true));
    else view.append(make('p','quiet',delivery.current?'Revision '+pageOf(delivery)+(delivery.approved_current?' · Approved files are ready.':p.scene.art_mode==='editorial'?' · Editorial poster. Check every word before approval.':' · Select text on the page to edit.'):'Shows revision '+pageOf(delivery)+'. Your current work is revision '+n+'.'));
    if(!delivery.current&&p.scene&&!kept&&primary!=='Update preview')view.append(button('Update preview',()=>action('preview')));
    if(delivery.approved_current){
      const mainFile=tools.firstElementChild;
      view.append(add(make('div','ig-output bar'),mainFile,detail('More formats and sharing',tools)));
    }
    if(p.scene?.art_mode==='editorial'&&delivery.current){
      zooming.append(button('Revise poster',reviseArtSheet));
      view.append(detail('Original copy',make('p','ig-transcript',p.scene.transcript+'\n\n'+p.scene.source_line)));
    }
    view.append(zooming,scroll,reader.paper);
    if(!delivery.approved_current)view.append(detail('Download '+(delivery.draft?'draft':'earlier files'),tools));
    if(library)view.append(library);
    showPicture(delivery,img,p.id);
  }else if(p.scene){
    add(view,make('p','quiet','Create a preview to see the layout. Rendering is local and starts no assistant or image request.'),
      primary==='Create preview'?null:button('Create preview',()=>action('preview')));
  }
  const parts=[view];
  if(p.scene&&names.length){
    const panel=inspector(p,names,img,mark);
    panel.id='ig-inspector';
    const toggle=free(button('Edit words',()=>showInspector(panel.hidden)));
    toggle.dataset.key='ig-inspector-toggle';
    toggle.setAttribute('aria-controls',panel.id);
    function showInspector(open,focus=true){
      if(open)view.closeReading?.();
      bench.inspect=open;
      panel.hidden=!open;mark.hidden=!open||!img;
      toggle.textContent=open?'Close editor':'Edit words';
      toggle.setAttribute('aria-expanded',String(open));
      if(focus)(open?panel.querySelector('select'):toggle).focus();
    }
    showInspector(bench.inspect??Boolean(Object.keys(bench.drafts).length),false);
    (view.querySelector('.ig-zoom')||view).append(toggle);
    if(!delivery){
      // Read the saved words before a render. Use the same editor (and unsaved
      // buffers) as a click on a rendered page, without inventing a layout.
      const copy=add(make('section','ig-copy'),make('h3','folio-label','Saved copy · Revision '+n),
        make('p','quiet','Choose any line to edit it.'));
      for(const item of names){
        const row=free(button('',()=>{
          showInspector(true,false);
          const choice=panel.querySelector('select');
          choice.value=item.id;choice.dispatchEvent(new Event('change'));
          panel.querySelector('textarea').focus();
        }));
        row.className='ig-copy-row';
        row.append(make('span','ig-copy-label',item.label),make('span','',item.text||'Add words'));
        copy.append(row);
      }
      view.append(copy);
    }
    panel.addEventListener('keydown',event=>{
      if(event.key==='Escape'){event.stopPropagation();showInspector(false);}
    });
    panel.append(button('Back to preview',()=>showInspector(false)));
    parts.push(panel);
  }
  return add(make('div','ig-workbench'),...parts);
}
function inspector(p,names,img,mark){
  if(!names.some(n=>n.id===bench.element))bench.element=names[0].id;
  const panel=make('section','card stack ig-inspector');panel.setAttribute('aria-labelledby','ig-inspector-title');
  const title=make('h2','card-title','Edit words');title.id='ig-inspector-title';
  const choice=field('Element','','select');choice.input.id='ig-element';choice.wrap.htmlFor='ig-element';
  const where=make('p','quiet');where.id='ig-element-where';
  const words=field('Words','','textarea');words.input.id='ig-words';words.wrap.htmlFor='ig-words';words.input.rows=4;words.input.setAttribute('aria-describedby','ig-element-where ig-save-state');
  const state=make('p','ig-save-state');state.id='ig-save-state';state.setAttribute('role','status');state.setAttribute('aria-live','polite');
  const advanced=make('p','quiet');
  const save=button('Save words',()=>saveWords());save.id='ig-save-words';
  // The list is made again only when what it says changes (an element gains or loses
  // "(unsaved)"), not on every keystroke (#564).
  let listed='';
  function options(){
    const labels=names.map(n=>n.label+(bench.drafts[n.id]!==undefined&&bench.drafts[n.id]!==n.text?' (unsaved)':'')),said=JSON.stringify(labels);
    if(said!==listed){listed=said;choice.input.replaceChildren(...names.map((n,i)=>{const o=make('option','',labels[i]);o.value=n.id;return o;}));}
    if(choice.input.value!==bench.element)choice.input.value=bench.element;
  }
  function show(){
    const chosen=names.find(n=>n.id===bench.element);
    words.wrap.querySelector('.field-label').textContent='Words for '+chosen.label;
    words.input.value=bench.drafts[chosen.id]??chosen.text;where.textContent=chosen.location+'.';advanced.textContent='Element ID: '+chosen.id;
    const [x,y,w,h]=chosen.bounds;Object.assign(mark.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:h*100+'%'});mark.hidden=!img;
    pending();
  }
  function pending(){
    const chosen=names.find(n=>n.id===bench.element),unsaved=words.input.value!==chosen.text;
    if(bench.failed){state.className='ig-save-state problem';state.textContent=bench.failed+' Your words are kept here.';return;}
    if(bench.unchanged&&!unsaved){state.className='ig-save-state';state.textContent='Nothing changed, so no revision was made. These words are already in revision '+held.page_revision+'.';return;}
    if(bench.saved&&!unsaved&&bench.saved.revision===held.project.revision){
      // The toolbar's Update preview is the one control for this; the words say so.
      const stale=!held.deliveries.find(d=>d.current),earlier=held.deliveries.length>0;state.className='ig-save-state';
      state.textContent='Saved '+bench.saved.label+' as revision '+held.page_revision+'. '+(stale?(earlier?'The preview still shows an earlier revision. Choose Update preview to see this change before review.':'No preview has been created yet. Choose Create preview to see this change before review.'):'');
      return;
    }
    state.className='ig-save-state quiet';state.textContent=unsaved?'Unsaved words. Saving makes a new revision; approval is never carried over.':'Saving makes a new revision. Approval is never carried over.';
  }
  choice.input.addEventListener('change',()=>{bench.element=choice.input.value;bench.saved=null;bench.failed='';bench.unchanged=false;keepBench();show();});
  words.input.addEventListener('input',()=>{const chosen=names.find(n=>n.id===bench.element);if(words.input.value===chosen.text)delete bench.drafts[chosen.id];else bench.drafts[chosen.id]=words.input.value;bench.failed='';bench.unchanged=false;keepBenchSoon();options();pending();});
  words.input.addEventListener('blur',()=>{if(benchTimer)keepBench();});
  if(img){
    img.addEventListener('click',event=>{
      const box=img.getBoundingClientRect(),x=(event.clientX-box.left)/box.width,y=(event.clientY-box.top)/box.height;
      const hit=names.filter(n=>x>=n.bounds[0]&&x<=n.bounds[0]+n.bounds[2]&&y>=n.bounds[1]&&y<=n.bounds[1]+n.bounds[3]).sort((a,b)=>a.bounds[2]*a.bounds[3]-b.bounds[2]*b.bounds[3])[0];
      if(!hit)return;bench.element=hit.id;bench.saved=null;bench.failed='';bench.unchanged=false;keepBench();options();show();
      if(panel.hidden)document.querySelector('[data-key="ig-inspector-toggle"]').click();
      words.input.focus();
    });
    img.title='Select words on the page to edit them';
  }
  options();show();
  benchShown={input:words.input,show:()=>{options();show();}};
  panel.append(title,make('p','quiet','Choose an element here or select it on the page. Each save keeps your place.'),choice.wrap,where,words.wrap,add(make('div','bar'),save),state,detail('Advanced',advanced));
  return panel;
}
async function saveWords(){
  const chosen=(held.elements||[]).find(n=>n.id===bench.element),input=$('ig-words');if(!chosen||!input)return;
  const text=input.value;bench.scroll=window.scrollY;bench.saved=null;bench.failed='';bench.unchanged=false;
  if(text===chosen.text){delete bench.drafts[chosen.id];bench.unchanged=true;keepBench();bench.focus=true;renderProject();return;}
  const id=held.project.id,before=held.project.revision,result=await action('edit-text',{element_id:chosen.id,text});
  // The person moved to another screen meanwhile: this result belongs to that infographic's
  // own saved state, never to whatever is open now. Typed words stay in its kept drafts.
  if(!here(id)||bench.project!==id)return;
  if(result&&typeof result.revision==='number'){delete bench.drafts[chosen.id];if(result.revision>before)bench.saved={revision:result.revision,label:chosen.label};else bench.unchanged=true;}
  else{bench.drafts[chosen.id]=text;bench.failed=lastError||'These words could not be saved.';}
  keepBench();bench.focus=true;
  // The action has read this infographic again and drawn it once: only the editor says the
  // outcome now, rather than the whole page being drawn a second time (#564).
  if(held?.project.id===bench.project&&benchShown&&$('ig-words')===benchShown.input){benchShown.show();restoreBench();}
}
function restoreBench(){
  if(!bench.focus)return;bench.focus=false;
  const target=$('ig-words');if(!target)return;
  target.focus({preventScroll:true});
  if(typeof bench.scroll==='number'){const y=bench.scroll;requestAnimationFrame(()=>window.scrollTo(0,y));}
}
// One preview download per saved delivery; re-rendering the page reuses it.
let pictureFor='';
function showPicture(delivery,img,id){
  if(picture&&pictureFor===delivery.id){img.src=picture;return;}
  download(delivery,'png',true).then(url=>{if(held?.project.id===id&&document.body.contains(img)){resetPicture();picture=url;pictureFor=delivery.id;img.src=url;}else URL.revokeObjectURL(url);}).catch(f=>error(f.message));
}
// One label per format, everywhere a file is offered.
const FORMAT_NAMES={png:'PNG',pdf:'PDF',svg:'SVG',text:'text'};
function savedFiles(d){
  const words=(d.draft?'Draft':'Approved')+' · revision '+pageOf(d)+(d.approved_current?' · current approval':d.current?' · matches current work':' · earlier');
  return add(make('div','desk-version'),make('span','',words),add(make('div','ig-page-tools'),...['png','pdf','svg','text'].map(format=>{const node=free(button(format==='text'?'Text':FORMAT_NAMES[format],async()=>{try{await download(d,format);}catch(f){error(f.message);}}));node.setAttribute('aria-label','Download '+FORMAT_NAMES[format]+', '+(d.draft?'draft':'approved')+' revision '+pageOf(d));return node;})));
}
// History by page revision: each group is the revision that changed the page, then what the
// revisions after it recorded (checks, a review, an approval, art direction, image requests).
// Compare and Restore belong to the group, so a bookkeeping entry offers neither.
function historyGroups(entries){
  const groups=[];
  for(const v of entries){const page=pageOf(v);let group=groups.at(-1);if(!group||group.page!==page){group={page,entries:[]};groups.push(group);}group.entries.push(v);}
  return groups;
}
function historyGroup(group,current){
  const newest=group.entries[0],oldest=group.entries.at(-1),head=oldest.revision===group.page?oldest:null;
  const later=(head?group.entries.slice(0,-1):group.entries).slice().reverse();
  const facts=[when((head||oldest).saved_at),'Revision '+group.page+(current?' (current)':''),head?.affected?.length?'Changed: '+head.affected.join(', '):'',newest.approved?'Approved':''].filter(Boolean).join(' · ');
  return add(make('div','desk-version'),add(make('div','ig-entry'),make('strong','',head?.summary||'Revision '+group.page),make('span','quiet',facts),
      later.length?make('span','quiet','Then: '+[...new Set(later.map(v=>v.summary))].join('; ')+'.'):null),
    current?null:add(make('div','bar'),button('Compare revision '+group.page+' with current',()=>compareSheet(newest,group.page)),button('Restore revision '+group.page,()=>restoreSheet(newest,group.page))));
}
// Where this stands: the one status surface. The route, the one next step (named as the
// toolbar names it), the three revisions that matter, and what can be downloaded.
// The story in use says so in words; it is not a button, and not a second filled one.
function chosenMark(){const mark=make('span','tag','Selected');mark.dataset.state='done';return mark;}
// A story is one choice among peers, so each card's Use this story is a quiet button that
// names its story, never a filled one: the toolbar's next step stays the view's one main action.
function useStory(s){const node=button('Use this story',()=>action('select',{story_id:s.id}));node.classList.add('button-quiet');node.setAttribute('aria-label','Use this story: '+s.headline);return node;}
function standing(map,p,delivery,needs,finished){
  if(!map)return null;
  const waiting=!p.stories.length&&!p.sources.length;
  const route=[{id:'sources',label:'Sources',state:waiting?'current':'done'},
    ...map.steps.map(step=>waiting?{...step,state:'waiting'}:step)];
  const short={sources:'Sources',story:'Story',draft:'Draft',review:'Review',delivery:'Deliver'};
  const steps=add(make('ol','workflow-steps ig-roadmap'),...route.map(step=>{
    const item=make('li','workflow-step');const bead=make('span','bead');bead.dataset.state=step.state==='done'?'done':step.state==='current'?'current':'none';bead.setAttribute('aria-hidden','true');
    item.append(bead,document.createTextNode(short[step.id]||step.label));
    item.dataset.state=step.state;
    item.setAttribute('aria-label',step.label+(step.state==='done'?' (done)':''));
    if(step.state==='current')item.setAttribute('aria-current','step');
    return item;}));
  steps.setAttribute('aria-label','Steps to an approved delivery');
  const line=(name,words,cls='')=>add(make('p',cls),make('strong','',name+' '),document.createTextNode(words));
  let ledger=null;
  if(delivery||p.scene){
    const n=held.page_revision,approvedFiles=held.deliveries.find(d=>d.approved_current)||held.deliveries.find(d=>!d.draft);
    ledger=add(make('div','ig-ledger'),
      ledgerItem('Current work','Revision '+n,'current',held.readiness?.summary),
      ledgerItem('Preview',delivery?'Revision '+pageOf(delivery):'Not rendered yet',delivery?.current?'done':'review',delivery?(delivery.current?(pageOf(delivery)===n?'Shows your current work.':'Shows the same page as your current work, saved earlier as revision '+pageOf(delivery)+'.'):'Outdated: it does not show your latest changes.'):'Create a preview to see the page.'),
      ledgerItem('Approved delivery',approvedFiles?'Revision '+pageOf(approvedFiles)+(!approvedFiles.approved_current&&pageOf(approvedFiles)===n?' (withdrawn)':''):'None yet',approvedFiles?.approved_current?'done':'review',approvedFiles?(approvedFiles.approved_current?'Matches your current work.':pageOf(approvedFiles)===n?'Approval withdrawn by a new review until you approve again. The files are kept unchanged.':'Earlier files, kept unchanged.'):'Approve a checked revision to deliver it.'));
    ledger.setAttribute('aria-label','Revisions');ledger.setAttribute('role','group');
  }
  const info=ledger?detail('Revision details',ledger,line('Downloads:',map.downloads)):null;
  const status=add(make('section','card stack ig-standing'),make('h2','offscreen','Where this stands'),
    steps,finished?line('Approved.','Download your files or send a copy.','ig-needs'):line('Needs you:',needs,'ig-needs'),info);
  status.setAttribute('aria-label','Where this stands');
  return status;
}
// Review and finish: the steps still to do, with finished ones folded into one line and
// Review again behind a disclosure. Nothing here reads as required once it is done.
function finishCard(p,delivery,checked,approved){
  const n=held.page_revision,prepared=held.deliveries.some(d=>d.approved_current);
  const step=(title,words,...controls)=>add(make('div','stack ig-finish-step'),make('strong','',title),make('p','',words),...controls.filter(Boolean));
  const reviewing=()=>add(make('div','bar'),button('Review page',()=>reviewSheet(delivery)),button('Inspect page with assistant',()=>action('inspect-images',{then_check:true})));
  const checking=()=>add(make('div','bar'),button('Run checks again',()=>action('check')),p.checks.some(c=>c.status!=='passed')?button('Repair findings',repairSheet):null);
  const again=(words)=>detail('Review again',make('p','quiet',words),reviewing(),checking());
  if(approved)return card('Review and finish',stateLine('done',held.approval_words+' '+(prepared?'Download its files from the page above, or from Saved files further down.':'Prepare its files on this computer; nothing is sent anywhere.')),
    prepared||primary==='Prepare approved files'?null:button('Prepare approved files',()=>action('export',{draft:false}),true),
    again('A new review, or running the checks again, withdraws this approval until you approve again. The approved files stay unchanged in Saved files.'));
  if(checked)return card('Review and finish',stateLine('done','Reviewed and checked: revision '+n+'. The checks passed against your latest review.'),
    again('Review the page again or rerun the checks if something changed outside this page. Approval still waits for you.'),
    step('Approve (your decision)','Approval applies to revision '+n+' only. Its final files are prepared on this computer straight after; a later change needs a new review.',button('Approve revision '+n,approveRevision)));
  return card('Review and finish',
    step('Review revision '+n,'Check the facts, labels and layout. Recording your review runs the checks on this computer.',reviewing()),
    detail('Checks and approval',make('p','','Approve once the page passes. Approval prepares the files locally. You choose where to send them.'),checking()));
}
async function approveRevision(){
  const id=held.project.id,result=await action('approve',{then_export:true});
  if(!here(id))return;     // said where the person is now (elsewhere)
  if(result?.approved&&result.problem)error('Revision '+pageOf(result)+' is approved, but its files are not ready: '+result.problem+' Choose Prepare approved files to try again on this computer.');
  else if(result?.approved&&result.library?.state==='failed')error('Revision '+pageOf(result)+' is approved and its files are ready, but they were not kept in the Document Library: '+result.library.problem+' Choose Keep in Document Library again.');
}
// The shared Document Library (library.js). Add from library makes chosen revisions sources
// of this infographic, Use revision N takes a newer one only when pressed, and approved files
// say whether their text and PDF were kept there. Choosing documents starts no research,
// assistant or image work and changes no research setting.
function libraryPick(use){
  if(!window.StudioLibrary){error('The library could not be loaded. Reload the page.');return Promise.resolve(false);}
  // This infographic's own kept export cannot be a source for itself; the server refuses it too.
  const own=held?.library?.own||null;
  return window.StudioLibrary.pick({title:'Add from Document Library',studio:'infographic',noun:'infographic',max:40,post:(route,body)=>request('/api/'+route,body),use,
    unavailable:row=>own&&row.id===own?{label:'This infographic',detail:'Its own approved page cannot be a source for it.'}:null,
    refocus:()=>{const found=document.querySelector('[data-key="ig-library-add"]')||document.querySelector('[data-key="ig-new-library"]');if(found)found.closest('details')?.setAttribute('open','');return found;}});
}
async function libraryRows(picks){
  // Each choice is read once to show its title and extraction gaps before anything changes.
  const rows=[];
  for(const pick of picks){
    const found=await request('/api/library-document',{id:pick.id,revision:pick.revision});
    if(!found.readable)throw Error('"'+found.title+'" cannot be added: '+(found.problem||'it has no readable text.'));
    rows.push({id:pick.id,revision:pick.revision,title:found.title,characters:found.characters,gaps:found.gaps||[]});
  }
  return rows;
}
async function draftLibrary(picks){
  // Before there is an infographic nothing can be cleared; choices are checked again, all or
  // none, when the brief is saved.
  if(picks.some(pick=>draft.library.some(one=>one.id===pick.id)))throw Error('A chosen document is already listed for this infographic.');
  draft.library.push(...(await libraryRows(picks)).map(row=>({...row,acknowledged:false})));
}
const LIBRARY_CLEARS='Adding or updating a source keeps the facts, story, page and artwork built from the earlier sources and marks them out of date: you update each or keep it as it is. The approval is cleared. Earlier work stays in History, and nothing starts by itself.';
// 'a', 'a and b', 'a, b and c'.
function joined(words){return words.length<3?words.join(' and '):words.slice(0,-1).join(', ')+' and '+words.at(-1);}
// What a source change clears: the approval. Facts that quote a source being replaced cannot
// point at text that is gone, so those facts alone are dropped (and named afterwards).
function libraryClears(){return held.project.approval?['approval']:[];}
function citing(replacing){return replacing?held.project.facts.filter(f=>(f.evidence||[]).some(e=>e.source_id===replacing)).length:0;}
// What a source change keeps and marks out of date.
function libraryMarks(){
  const p=held.project;
  return [p.facts.length?'facts':'',p.stories.length?'story':'',p.scene?'page':''].filter(Boolean);
}
// What a brief change clears: the approval. Captured facts come from the sources, so they stay.
function briefClears(){return held.project.approval?['approval']:[];}
// What a brief change keeps and marks out of date.
function briefMarks(){const p=held.project;return [p.stories.length?'story':'',p.scene?'page':''].filter(Boolean);}
// Back to the control that started an action, opening its section, once the page is drawn.
function refocus(key){const found=key&&document.querySelector('[data-key="'+key+'"]');if(found){found.closest('details')?.setAttribute('open','');found.focus();}return found;}
// Says what an action will clear and asks first; with nothing to clear, it simply runs.
// Cancel changes nothing: `cancel` returns to the sheet that asked, with what was typed;
// otherwise focus returns to `back`, the control that started the action.
function clearsConfirm(title,label,{clears,marks=[],kept='',run,back,parts=[],check=()=>true,cancel=null}){
  if(!clears.length&&!marks.length&&!parts.length){run();return;}
  const problem=make('p','problem');problem.setAttribute('role','alert');
  const said=[];
  if(marks.length)said.push(make('p','','This keeps this infographic’s '+joined(marks)+' and marks '+(marks.length>1?'them':'it')+' out of date: you update each or keep it as it is.'+(kept?' '+kept:'')));
  if(clears.length)said.push(make('p','','This clears this infographic’s '+joined(clears)+'.'+(marks.length||!kept?'':' '+kept)+' Earlier work stays in History. Nothing starts by itself.'));
  const go=button(label,async()=>{
    if(go.disabled)return;
    const refused=check();if(refused!==true){problem.textContent=refused;return;}
    go.disabled=true;try{await run();}finally{go.disabled=false;}
  },true);
  sheet(title,...said,...parts,problem,add(make('div','create-foot bar'),go,button('Cancel',cancel||(()=>{closeSheet();refocus(back);}))));
}
// Says what will be cleared and asks first when there is work to clear, and asks the person
// to confirm readable-only coverage when a document has extraction gaps; otherwise runs.
function libraryConfirm(title,label,rows,run,back='ig-library-add'){
  const gaps=rows.some(row=>row.gaps.length);
  const ack=make('input');ack.type='checkbox';
  const clears=libraryClears(),marks=libraryMarks();
  if(!clears.length&&!marks.length&&!gaps){run(false);return;}
  const parts=rows.map(row=>card(row.title,make('p','quiet','Revision '+row.revision+' · '+row.characters+' readable characters'),row.gaps.length?list(row.gaps):make('p','quiet','No extraction gaps.')));
  if(gaps)parts.push(add(make('label','check'),ack,document.createTextNode('I reviewed these gaps. Use only the readable text.')));
  clearsConfirm(title,label,{clears,marks,parts,back,run:()=>run(gaps),
    check:()=>!gaps||ack.checked||'Review the gaps and confirm using only the readable text first.'});
}
// Every route that changes sources asks first when facts, a story, a page or an approval exist.
function sourceConfirm(name,replacing,run,back,cancel){
  const label=replacing?'Replace source':'Add as a source';
  clearsConfirm(replacing?'Replace '+(held.project.sources.find(s=>s.id===replacing)?.name||'this source'):'Add '+name,label,
    {clears:libraryClears(),marks:libraryMarks(),kept:citing(replacing)?(citing(replacing)===1?'One fact quotes this source; it is dropped and named.':citing(replacing)+' facts quote this source; they are dropped and named.'):'',back,cancel,run:async()=>{await run();refocus(back);}});
}
function libraryAddButton(){
  let rows=null;
  const node=button('Add from Document Library',()=>libraryPick(async picks=>{
    if(running.has(held.project.id))throw Error('This infographic is still working. Add from the Document Library once it has finished.');
    rows=await libraryRows(picks);
  }).then(done=>{
    if(!done||!rows)return;
    const chosen=rows;rows=null;
    libraryConfirm(chosen.length===1?'Add '+chosen[0].title:'Add '+chosen.length+' documents','Add as sources',chosen,async acknowledged=>{
      const result=await action('library',{picks:chosen.map(({id,revision})=>({id,revision})),acknowledge_warnings:acknowledged},null,{quiet:true});
      if(result)toast((chosen.length===1?'The document is a source now.':chosen.length+' documents are sources now.')+' Nothing was started; find the story again when you are ready.');
      const again=document.querySelector('[data-key="ig-library-add"]');if(again){again.closest('details')?.setAttribute('open','');again.focus();}
    });
  }));
  node.dataset.key='ig-library-add';return node;
}
function libraryNote(s){
  const pinned=held.library?.sources?.[s.id];
  if(!pinned)return [];
  const from='From the Document Library'+(s.provenance?.studio?' ('+s.provenance.studio+')':'')+', revision '+pinned.revision;
  const words=pinned.update?from+'. Revision '+pinned.head+' is available.':pinned.note?from+'. '+pinned.note:from+'.';
  const parts=[make('p','quiet',words),list(s.coverage?.warnings||[])];
  if(pinned.update){
    const use=button('Use revision '+pinned.head+' of '+(s.name||s.id),async()=>{
      try{
        const rows=await libraryRows([{id:pinned.id,revision:pinned.head}]);
        libraryConfirm('Use revision '+pinned.head+' of '+(s.name||s.id),'Use revision '+pinned.head,rows,async acknowledged=>{
          const result=await action('library-update',{document:pinned.id,revision:pinned.head,acknowledge_warnings:acknowledged},null,{quiet:true});
          if(result)toast('Revision '+pinned.head+' is the source now. Nothing was started.');
          refocus('ig-library-add');
        },use.dataset.key);
      }catch(failure){error(failure.message);}
    });
    use.dataset.key='ig-library-use-'+s.id;parts.push(use,make('p','quiet',LIBRARY_CLEARS));
  }
  return parts;
}
function keptPart(delivery){
  const kept=held.library?.kept;
  if(kept&&kept.export===delivery.id&&kept.state==='kept'){
    const said=make('p','quiet','Kept in the Document Library: approved revision '+pageOf(kept)+', with its text and PDF (library revision '+kept.library_revision+').');
    // Shown only when Marketing Studio opened this page: it opens the Library on this item.
    const link=typeof StudioShell!=='undefined'&&StudioShell.continueLink?StudioShell.continueLink({document:kept.document,revision:kept.library_revision}):null;
    if(!link)return said;
    const go=make('a','button','Continue in another studio');go.href=link;go.dataset.free='';if(!sameTab)go.target='marketing-studio';
    return add(make('div','stack'),said,go);
  }
  const again=button(kept&&kept.export===delivery.id?'Keep in Document Library again':'Keep in Document Library',async()=>{
    const result=await action('library-keep',{export_id:delivery.id},null,{quiet:true});
    if(result?.state==='kept')toast('Kept in the Document Library.');else if(result?.problem)error('Not kept in the Document Library: '+result.problem);
  });
  if(kept&&kept.export===delivery.id)return add(make('div','stack'),make('p','problem','Not kept in the Document Library: '+kept.problem),again);
  return add(make('div','stack'),make('p','quiet','These approved files are not in the Document Library yet.'),again);
}
function receiptCard(title,state,words,...controls){
  const bead=make('span','bead');bead.dataset.state=state;bead.setAttribute('aria-hidden','true');
  return add(make('section','card stack'),make('h3','card-title',title),add(make('p','state'),bead,document.createTextNode(words)),...controls.filter(Boolean));
}
function receiptSheet(delivery,receipts){
  const parts=receipts.map(r=>{
    if(r.kind==='pdf')return receiptCard('PDF',r.ok?'done':'late',r.ok?'Downloaded: approved revision '+pageOf(delivery)+'.':'Not downloaded: '+r.message,
      button(r.ok?'Download PDF again':'Retry PDF download',async()=>{try{await download(delivery,'pdf');toast('PDF downloaded again.');}catch(f){error(f.message);}}));
    const result=r.result||{};
    if(result.url)return receiptCard('Google Doc','done','Delivered: approved revision '+pageOf(delivery)+'.',googleLink(result.url,'Open Google Doc'));
    const saved=(held?.google_deliveries||[]).some(g=>g.request_id===r.request_id);
    const uncertain=saved&&(!r.result||result.state==='unknown');
    const resend=async()=>{const request_id=requestId();const again=await action('google-deliver',{export_id:delivery.id,request_id,folder:r.folder},delivery.revision,{quiet:true});receiptSheet(delivery,receipts.map(x=>x===r?{...r,request_id,result:again,problem:again?null:lastError}:x));};
    const check=async()=>{const again=await action('google-deliver',{export_id:delivery.id,request_id:r.request_id,folder:r.folder,reconcile:true},delivery.revision,{quiet:true});receiptSheet(delivery,receipts.map(x=>x===r?{...r,result:again}:x));};
    if(!saved)return receiptCard('Google Doc','late','Not delivered: '+(result.message||r.problem||'The request did not start.')+' No Google request was saved.',button('Send again',resend));
    return receiptCard('Google Doc',uncertain?'review':'late',(uncertain?'Not confirmed: ':'Not delivered: ')+(result.message||r.problem||'The outcome could not be confirmed.')+' Nothing was resent.',
      button('Check again without resending',check),uncertain?null:button('Send again',resend));
  });
  const partial=receipts.some(r=>r.kind==='pdf'?!r.ok:!r.result?.url)&&receipts.some(r=>r.kind==='pdf'?r.ok:!!r.result?.url);
  sheet('Delivery receipt',make('p','','Approved revision '+pageOf(delivery)+'. Each format you chose is listed with what happened.'),...parts,
    partial?make('p','quiet','What succeeded is kept. Retrying the PDF is a download on this computer and sends nothing to Google.'):null,add(make('div','create-foot bar'),button('Done',closeSheet,true)));
}
// What to ask the assistant when a story is too long for its page: how far over, and the ways
// that make room without changing what it says.
function shortenInstruction(r){
  return 'Shorten this story so it fits one page at a readable size'+(r.over?': it is about '+r.over+'% too long':'')+'. Either combine it into two sections, or keep three sections and leave the item captions empty or at three words at most. Use at most three items in a section and keep each section summary to one short sentence. Keep the meaning and the required wording.';
}
function multiplePages(story,r){
  if(story.blocks.length<2)return null;
  return button('Use multiple pages',async()=>{
    if(await rendererReady())await action('build',{request_id:requestId(),art_mode:'multipage'},r.revision);
  });
}
async function fitStory(story,r){
  const id=held.project.id;
  const status=make('p','','Checking the fit on this computer…');
  status.setAttribute('role','status');
  sheet('Fit on one page',status,button('Cancel',closeSheet));
  try{
    const {result}=await request('/api/action',{action:'fit-story',id,expected_revision:r.revision});
    if(!here(id)||!status.isConnected||!$('sheet').open)return;
    const cuts=result.removed||[];
    const complete=!result.problem;
    const build=button('Create one-page draft',async()=>{
      if(await rendererReady())await action('build',{request_id:requestId(),art_mode:'shorten'},r.revision);
    },true);
    sheet(complete?'Fit on one page':'Choose another layout',
      make('p','',result.problem||(cuts.length?'Review the captions that would be left off the page.':'Everything fits on one page. All wording stays.')),
      cuts.length?list(cuts.map(c=>c.section+' · '+c.label+' — '+c.caption)):null,
      make('p','quiet','Your original story stays saved. No assistant or image request.'),
      add(make('div','bar'),complete?build:null,multiplePages(story,r),button('Edit story copy',()=>storyCopy(story)),button('Cancel',closeSheet)));
  }catch(f){if(status.isConnected)status.textContent=f.message;}
}
function recoveryContent(r) {
  if(!r.current)return add(make('div','stack'),make('p','','An earlier step failed: '+r.label+'. Your page has changed since then.'),make('p','quiet','This failure does not describe the current page. Use the current page action above to continue; nothing was retried automatically.'),r.diagnostic?make('p','field-hint','Earlier diagnostic reference: '+r.diagnostic):null);
  const story=held?.project?.stories?.find(s=>s.id===held.project.selected_story);
  if(story&&r.fix==='edit-section')return add(make('div','stack'),make('p','',r.help),
    add(make('div','bar'),button('Edit story copy',()=>storyCopy(story),true),button('Edit brief',()=>briefSheet())));
  if(r.current&&r.fix==='shorten')return add(make('div','stack'),
    make('p','',r.over?'The story is about '+r.over+'% too long for one page.':'The story needs more space.'),
    make('p','quiet','Shorten shows any cuts first. '+(story?.blocks.length>1?'Choose multiple pages to keep all the text. ':'')+'Your original story stays saved.'),
    story?add(make('div','bar'),button('Shorten the story',()=>fitStory(story,r),true),multiplePages(story,r)):make('p','quiet','Choose a story first.'),
    story?detail('More options',button('Edit story copy',()=>storyCopy(story)),
      button('Ask the assistant to rewrite',()=>reviseStorySheet(story,false,shortenInstruction(r))),
      r.diagnostic?make('p','field-hint','Diagnostic reference: '+r.diagnostic):null):null);
  const retry=r.current&&r.next_action?button(r.next_label,async()=>{if(['build','preview','export'].includes(r.next_action)&&!(await rendererReady()))return;return action(r.next_action,r.next_values,r.revision);},true):null;
  return add(make('div','stack'),make('p','',r.message||r.label+' could not finish.'),r.help?make('p','quiet',r.help):null,make('p','quiet','Completed: '+(r.completed.join(', ')||'Earlier saved work')+'.'),make('p','quiet','Your saved page, artwork and image request identity are kept. '+(['preview','export','compose-image'].includes(r.next_action)?'This local retry does not generate artwork.':'Retry composition continues the saved build, including artwork when the page requires it.')),r.diagnostic?make('p','field-hint','Diagnostic reference: '+r.diagnostic):null,retry);
}
function recoverySheet(r){sheet(r.fix==='shorten'?'Choose how to fit the story':r.fix==='edit-section'?'A section needs more room':'Continue from the saved step',recoveryContent(r),button('Back to the page',closeSheet));}
// Drawing a page needs a renderer on this computer. Without one, say so and give the way to
// Settings, before any work is started that could only fail.
function rendererSheet(){
  sheet('Set up the page renderer',make('p','','No page renderer is set up on this computer, so the page cannot be drawn yet.'),make('p','quiet','Choose one in Settings, Page renderer, then build the page again. Your story and saved work are kept.'),add(make('div','bar'),button('Open Settings',()=>{closeSheet();showSettings();},true),button('Not now',closeSheet)));
}
async function rendererReady(){
  try{if((await request('/api/computer')).renderer_available)return true;}catch(failure){error(failure.message);return false;}
  rendererSheet();return false;
}
function storyCopy(story){
  const {revision}=held.project;
  const headline=field('Headline',story.headline),takeaway=field('Takeaway',story.takeaway,'textarea');
  const blocks=story.blocks.map((block,index)=>{
    const title=field('Block '+(index+1)+' title',block.title);
    const body=field('Block '+(index+1)+' text',block.text,'textarea');
    const facts=held.project.facts.filter(f=>block.fact_ids.includes(f.id)).map(f=>f.statement);
    return {id:block.id,title,body,node:card('Block '+(index+1),title.wrap,body.wrap,detail('Supporting facts',list(facts)))};
  });
  sheet('Edit story copy',make('p','quiet','Save wording locally before design. Keep the claims consistent with the supporting facts. No assistant or image request.'),
    headline.wrap,takeaway.wrap,...blocks.map(b=>b.node),
    add(make('div','bar'),button('Save copy',()=>action('story-copy',{story_id:story.id,copy:{
      headline:headline.input.value.trim(),takeaway:takeaway.input.value.trim(),
      blocks:Object.fromEntries(blocks.map(b=>[b.id,{title:b.title.input.value.trim(),text:b.body.input.value.trim()}]))
    }},revision),true),button('Cancel',closeSheet)));
}
function canSetType(selected,p){return selected&&selected.blocks.every(b=>b.visual||b.kind==='numbers'||b.quantitative===true||(b.quantitative!==false&&b.fact_ids.every(id=>typeof p.facts.find(f=>f.id===id)?.value==='number'))||(b.fact_ids.length<=4&&b.fact_ids.every(id=>(p.facts.find(f=>f.id===id)?.statement||'').split(/\s+/).length<=8)));}
async function compose(){
  try {
    const capability=await request('/api/computer');
    if(!capability.renderer_available){rendererSheet();return;}
    const p=held.project,story=p.stories.find(s=>s.id===p.selected_story);
    const planned=p.scene?p.scene.art_regions?.length:story.blocks.some(b=>b.illustration);
    const format=field('Page design','','select');
    const canDraw=capability.state!=='unavailable';
    const option=(value,label)=>{
      const item=make('option','',label);item.value=value;format.input.append(item);
    };
    if(!p.scene){
      if(canDraw&&canSetType(story,p)&&(planned||held.editorial_available))option('illustrated','Editable with illustration');
      if(held.editorial_available&&canDraw)option('editorial','Editorial poster · single image');
      if(held.local_design==='data')option('data','Data graphic · exact values');
      else option('technical','Technical poster · editable');
      option('diagram','Editable graphics');
      if(story.blocks.length>1)option('multipage','Multiple pages · keep all text');
      format.input.value=held.editorial_available&&canDraw?(canSetType(story,p)?'illustrated':'editorial'):held.local_design||'diagram';
    }
    const note=make('p','quiet');note.setAttribute('aria-live','polite');
    const proof=make('div','ig-design-proof');
    const explain=()=>{
      const mode=p.scene?(p.scene.art_mode==='story'?planned?'illustrated':'diagram':p.scene.art_mode||'diagram'):format.input.value;
      const generated=mode==='illustrated'||mode==='editorial';
      const access=capability.state==='unverified'?'Access unverified':capability.state==='unavailable'?'Unavailable':capability.state==='manual-review'?'Manual review required':'Access verified';
      const status=generated?[capability.image_provider,capability.image_model,access].filter(Boolean).join(' · '):'Local layout · No image request';
      const example=add(make('div','ig-proof-page'),make('strong','',story.headline),
        make('span','',story.takeaway));
      example.setAttribute('aria-hidden','true');
      proof.dataset.design=mode;
      proof.replaceChildren(example,add(make('div'),make('strong','',mode==='editorial'?'One image, including lettering':mode==='illustrated'?'Illustration + editable type':'Editable type and graphics'),make('p','quiet',status)));
      if(!canDraw&&!generated)proof.lastElementChild.append(make('p','quiet','Image generation is unavailable.'));
      note.textContent=mode==='technical'?'Draw the story on this computer. You can edit the labels and keep each connection intact.':
        mode==='data'?'Chart marks use the saved values and units. No image request.':mode==='multipage'?'Split at section boundaries. Download a multipage PDF or a continuous PNG or SVG. No image request.':mode==='editorial'?
        'Your image provider receives the page copy and source names. Changing printed words requires a new image. '+capability.disclosure:
        mode==='illustrated'?'The provider receives an art brief and any reference images. Correct labels locally without redrawing. '+capability.disclosure:
        (canDraw?'':'Image generation is unavailable. ')+'Build with editable text and graphics on this computer. No image request.';
    };
    format.input.addEventListener('change',explain);
    explain();
    sheet('Build this page',make('h3','card-title',story.headline),make('p','',story.takeaway),
      p.scene?null:detail('Review story copy',...story.blocks.map(block=>add(make('div','stack'),
        make('strong','',block.title),make('p','',block.text),
        ...(block.visual?.nodes||[]).map(node=>make('p','quiet',[node.label,node.caption].filter(Boolean).join(' — '))))),
        story.qualifications.length?list(story.qualifications):null,button('Edit story copy',()=>storyCopy(story))),
      p.scene?null:format.wrap,proof,
      note,add(make('div','bar'),button('Create draft',async()=>{
      if(held.project.id!==p.id||held.project.revision!==p.revision){error('The page changed. Open Build page again to review the current copy.');return;}
      const art_mode=p.scene?'story':format.input.value;
      if(!p.brand){try{await request('/api/brand-current',{id:p.id,expected_revision:p.revision});await openProject(p.id);}catch(f){error(f.message);return;}}
      // A build draws its page itself (once, after any artwork is placed) and shows it: there
      // is no second preview to ask for.
      await action('build',{request_id:requestId(),art_mode});
    },true),button('Cancel',closeSheet)));
  }catch(f){error(f.message);}
}
function artSheet(){const raw=field('Precise image direction JSON (advanced)','','textarea');raw.input.rows=12;raw.input.placeholder='style, reading_order, acceptance, objects [{id, region_id, count, description, relationships, preserve}]';const hint=make('pre','ig-csv-preview',JSON.stringify(held.project.scene.art_regions,null,2));const save=button('Save image brief',async()=>{try{await action('image-brief',{data:JSON.parse(raw.input.value)});}catch(f){error(f.message);}},true);sheet('Describe the explanatory artwork',make('p','','Specify concrete subjects, exact relationships and what must remain empty. The actual prompt is saved before any provider call.'),detail('Planned artwork regions',hint),raw.wrap,add(make('div','bar'),save,button('Cancel',closeSheet)));}
async function startImage(brief){
  try{preferences=await request('/api/preferences');const capability=await request('/api/computer');sheet('Generate artwork',make('p','',capability.disclosure),make('p','','This starts a provider request using the saved brief. Unknown outcomes are kept for explicit recovery; reopening never resubmits.'),add(make('div','bar'),button('Generate artwork',()=>action('image-start',{brief_id:brief.id,provider:preferences.image_provider,request_id:requestId()}),true),button('Cancel',closeSheet)));}catch(f){error(f.message);}
}
// What the person inspected is required: an empty review is refused beside the field, once.
function reviewSheet(delivery){
  const observations=field('What did you inspect on the actual composed page?','','textarea');
  observations.input.addEventListener('input',()=>{if(lines(observations.input.value).length)invalid(observations,'');});
  const scene=held.project.scene,poster=scene?.art_mode==='editorial';
  const confirm=make('input');confirm.type='checkbox';
  const expected=poster?add(make('div','stack'),
    detail('Compare with original copy',make('p','ig-transcript',scene.transcript+'\n\n'+scene.source_line)),
    add(make('label','check'),confirm,make('span','','I verified the wording, sources, colors and readability, including labels in the artwork.'))):null;
  const record=()=>{
    if(poster&&!confirm.checked){confirm.setCustomValidity('Check the poster against the original copy first.');confirm.reportValidity();confirm.focus();return;}
    const seen=lines(observations.input.value);if(!seen.length){invalid(observations,'Record what you inspected on the actual page.');return;}return action('review',{export_id:delivery.id,observations:seen,then_check:true,...(poster?{copy_checked:true}:{})});};
  confirm.addEventListener('change',()=>confirm.setCustomValidity(''));
  const picture=make('img','ig-review-page');picture.alt='Draft revision '+pageOf(delivery);
  const preview=scene?.page_count?add(make('div','ig-review-pages'),picture):picture;
  if(scene?.page_count){preview.tabIndex=0;preview.setAttribute('aria-label','Review all '+scene.page_count+' pages');}
  sheet('Review page',add(make('div','ig-review-layout'),preview,add(make('div','stack'),
    make('p','',(scene?.page_count?'Review all '+scene.page_count+' pages. ':'')+'Check the facts, text and layout in revision '+pageOf(delivery)+'. Approval comes after the checks.'),expected,observations.wrap)),detail('Optional: ask your assistant to inspect it',make('p','quiet','Your assistant looks at the actual page and artwork and records located findings. It uses your assistant allowance and never approves.'),button('Inspect page with assistant',()=>action('inspect-images',{then_check:true}))),add(make('div','bar'),button('Record review and run checks',record,true),button('Cancel',closeSheet)));
  showPicture(delivery,picture,held.project.id);
}
// `page` is the page revision the person chose; `version` is its newest saved revision.
function restoreSheet(version,page=pageOf(version)){sheet('Restore revision '+page+'?',make('p','','Creates a new revision with this page. Current sources, images and deliveries remain in history; approval is not restored.'),detail('Advanced',make('p','quiet','Restores saved revision '+version.revision+', exact identity '+version.sha256.slice(0,12)+'.')),add(make('div','bar'),button('Restore as a new revision',()=>action('restore',{revision:version.revision,sha256:version.sha256}),true),button('Cancel',closeSheet)));}
async function showSettings() {
  remember('settings');
  held = null;
  resetPicture();
  // A sidebar screen: its title as the sidebar names it, a lede, and no Back.
  heading('Settings');
  try {
    preferences = await request('/api/preferences');
    const capability = await request('/api/computer');
    const sharedLink = make('a', 'button', 'Shared settings: assistant, brand and document graphics');
    sharedLink.href = '/onboarding/#token=' + encodeURIComponent(token) + '&view=settings';
    const teamEmail=field('Team Git email',preferences.native.team_email||'');
    teamEmail.wrap.append(make('span','field-hint','The email your shared infographics are committed under in the team repository. Leave empty to use your Git email.'));
    const googleAccount=field('Google account email',preferences.native.google_account||''),googleFolder=field('Google Drive destination folder ID (optional)',preferences.native.google_folder||'');
    const renderer = field('Installed headless renderer path', preferences.native.renderer || '');
    renderer.input.placeholder = preferences.renderer || 'Use the renderer included in a prepared download';
    // Provider status in the team's words: what is ready, what to do, and when the rest is
    // checked. Nothing here signs in, generates or reads a credential.
    const messages = {
      'assistant-missing': 'Install the selected assistant on this computer before starting assistant work.',
      'sign-in-required': 'Sign in to the selected assistant on this computer.',
      'gemini-key-required': 'Save a Gemini API key in Shared settings, Document graphics.',
      'gemini-model-required': 'Choose a Gemini picture model in Shared settings, Document graphics.',
      'image-model-unavailable': 'Choose a Gemini picture model your key can use, in Shared settings, Document graphics.',
      'image-tool-unavailable': 'The installed Codex does not offer its image tool on this computer.',
      'manual-image-review-required': 'Review the actual page yourself; your assistant cannot inspect images here.',
      'sign-in-not-checked': 'Sign-in is checked the first time you start assistant work.',
      'image-tool-not-checked': 'Image generation hasn’t been tried on this computer yet. It’s checked the first time you build artwork.',
      'image-model-access-not-checked': 'Your Gemini image model hasn’t been tried on this computer yet. It’s checked the first time you build artwork.',
      'image-inspection-not-checked': 'Assistant page inspection hasn’t been tried on this computer yet. It’s checked the first time you ask your assistant to inspect a page.',
      'generation-and-editing-not-live-verified': 'Artwork generation and artwork revisions are checked the first time you use them.'
    };
    const imageDefaults = [];
    // The picture model is a shared setting now; an earlier choice made here still applies until one is saved there.
    if (preferences.image_provider === 'gemini') imageDefaults.push(make('p', 'quiet', 'Gemini picture model: ' + (preferences.image_model || 'none chosen yet') + '. Change it in Shared settings, Document graphics.'));
    const save = async (changes, said) => {
      try {
        await request('/api/preferences', {expected: preferences.native_revision, changes});
        await showSettings();
        toast(said);
      } catch (failure) { error(failure.message); }
    };
    imageDefaults.push(detail('Advanced Google account override',make('p','quiet','Leave empty to use the same existing Google sign-in as Blog Studio.'),googleAccount.wrap,googleFolder.wrap),make('p','quiet','Uses the selected existing gcloud sign-in only when you explicitly read or deliver a Google Doc. No login or account access starts here.'),detail('Advanced renderer setting', renderer.wrap),
      make('p', 'quiet', 'Defaults apply to new work. Your existing workspace and saved brand stay in place.'),
      button('Save defaults', () => {
        const changes = {renderer: renderer.input.value,google_account:googleAccount.input.value,google_folder:googleFolder.input.value};
        return save(changes, 'Defaults saved.');
      }, true));
    $('main').replaceChildren(
      add(make('div','page-head'),make('p','lede','How Infographic Studio works on this computer: your assistant, the page renderer, the team repository and the defaults for new infographics.')),
      card('Assistant and image provider',
        make('p', '', capability.assistant + ' · ' + capability.image_provider),
        make('p', '', capability.state === 'unavailable' ? 'Finish these steps before building artwork.' : 'Ready on this computer. Your assistant and image provider are checked the first time you use them.'),
        make('p', '', capability.disclosure),
        list([...capability.problems, ...capability.unknown].map(code => messages[code] || code))),
      card('Page renderer', make('p', '', capability.renderer_available
        ? 'Installed renderer found. Preview checks actual fonts, layout, and output.'
        : preferences.native.renderer ? 'The renderer named below is no longer at that path, so pages cannot be drawn.'
        : 'No page renderer is set up, so pages cannot be drawn yet. No browser is downloaded here.'),
        ...(capability.renderer_available ? [] : capability.renderer_found.length
          ? [make('p', 'quiet', 'A headless renderer another tool installed is already on this computer. If that tool removes it later, choose one here again.'),
             ...capability.renderer_found.map((path, n) => add(make('div', 'bar'), make('code', 'field-hint', path),
               button(n ? 'Use this one' : 'Use this renderer', () => save({renderer: path}, 'Page renderer set. Pages can be drawn now.'), !n)))]
          : [make('p', 'quiet', 'Give the full path of an installed Chromium headless shell under Infographic defaults, Advanced renderer setting, or use a prepared download that includes one.')])),
      card('Shared settings', sharedLink, make('p', 'quiet', 'Your infographic workspace stays local. Team connection and sharing happen only when you choose them in the team repository.')),
      card('Team repository', make('p','quiet','Shared infographics live in the team repository set in shared settings. It is separate from the Document Library on this computer.'),
        teamEmail.wrap, button('Save team email', () => save({team_email: teamEmail.input.value}, 'Team email saved.'))),
      card('Infographic defaults', ...imageDefaults));
  } catch (failure) { error(failure.message); }
}
$('home').addEventListener('click',home);$('settings').addEventListener('click',showSettings);
if (homeLink) {
  $('go-suite').hidden = false;
  $('go-suite').href = shellSuite.returnTo(homeLink, launchHash, location);
  if (sameTab) $('go-suite').removeAttribute('target');
}
async function startDesk() {
  if(libraryStart){await home();await startFromLibrary(libraryStart);return;}
  if(launch.get('resume-intake')==='1'){await home();await newSheet();return;}
  const resumeId=launch.get('resume');
  if(resumeId&&/^[A-Za-z0-9_-]{1,64}$/.test(resumeId)){await openProject(resumeId);return;}
  // Back from shared settings: reopen the same infographic and sheet. Connecting stays a choice.
  let back=null;try{back=JSON.parse(sessionStorage.getItem('infographic-studio-return')||'null');sessionStorage.removeItem('infographic-studio-return');}catch(f){}
  if(back&&typeof back==='object'&&!Array.isArray(back)){
    if(typeof back.project==='string'&&/^[A-Za-z0-9_-]{1,64}$/.test(back.project))await openProject(back.project);else await home();
    if(back.sheet==='team')await teamSheet();
    return;
  }
  // A reload returns to the same screen: the last infographic, at the same place, in any
  // state, unless the person had gone back to Home or Settings.
  let id='',where='';try{id=sessionStorage.getItem('infographic-studio-project')||'';where=sessionStorage.getItem('infographic-studio-screen')||'';}catch(f){}
  if(where==='settings'){await showSettings();return;}
  if(id&&where!=='home'){await openProject(id);if(held?.project.id===id){returnToPlace(id);return;}error('');}
  await home();
  const saved=await privateIntake.load();if(saved?.intakeOpen||launch.get('resume-intake')==='1')await newSheet();
}
$('sheet').addEventListener('close',paintWork);
if(!token)error('Open Infographic Studio using the private link printed in your terminal.');else void startDesk();
// Back from shared settings with the browser's Back button restores this page from its cache,
// without running startDesk: drop the return marker and re-read an open Team repository sheet.
window.addEventListener('pageshow',event=>{
  if(!event.persisted||!token)return;
  try{sessionStorage.removeItem('infographic-studio-return');}catch(f){}
  if($('sheet').open&&$('sheet-title')?.textContent==='Team repository')void teamSheet();
});

function reviseArtSheet(){const change=field('What should change?','','textarea'),preserve=field('What should stay the same?',held.project.scene?.art_mode==='editorial'?'Preserve the supplied copy, composition and brand.':'Keep all other subjects, relationships, brand, empty label regions and composition.','textarea');sheet('Revise the artwork',make('p','','This sends the saved original as a reference to your selected image provider. It uses provider allowance; the earlier artwork remains in history.'),change.wrap,preserve.wrap,add(make('div','bar'),button('Create referenced revision',()=>action('revise-art',{change:change.input.value,preserve:preserve.input.value,request_id:requestId()}),true),button('Cancel',closeSheet)));}
// Compare shows what a person can see: words by element, sources, story, layout and a
// thumbnail of each side. The saved fields themselves wait behind Advanced.
async function compareSheet(version,page=pageOf(version)){
  try{
    const found=(await request('/api/action',{action:'compare',id:held.project.id,expected_revision:held.project.revision,before:version.revision,after:held.project.revision})).result;
    const parts=[];
    if(found.same){
      parts.push(make('p','','No changes to the page. Revision '+page+' and the current revision show the same page.'));
      if(found.since.length)parts.push(make('p','quiet','The revisions in between only recorded: '+found.since.join('; ')+'.'));
    }else{
      const urls=[];
      const side=(label,which)=>{
        const shown=held.deliveries.find(d=>d.id===which?.export);if(!shown)return null;
        const img=make('img','ig-compare-thumb');img.alt=label+': rendered revision '+pageOf(shown);
        download(shown,'png',true).then(url=>{urls.push(url);img.src=url;}).catch(()=>{img.replaceWith(make('p','quiet','The '+label.toLowerCase()+' page could not be shown.'));});
        return add(make('figure','ig-compare-side'),img,make('figcaption','quiet',label+' · revision '+pageOf(shown)));
      };
      const before=side('Before',found.before),after=side('Now',found.after);
      if(before||after)parts.push(add(make('div','ig-compare'),before,after));
      $('sheet').addEventListener('close',()=>urls.forEach(url=>URL.revokeObjectURL(url)),{once:true});
      parts.push(add(make('div','stack'),...found.changes.map(c=>add(make('div','stack ig-change'),make('strong','',c.what),
        c.before!=null?make('p','','Before: '+c.before):null,c.after!=null?make('p','','Now: '+c.after):null))));
    }
    parts.push(detail('Advanced',make('p','quiet','The saved fields that differ, exactly as stored.'),...Object.entries(found.advanced).map(([key,value])=>detail(key,make('pre','ig-csv-preview',JSON.stringify(value,null,2))))));
    sheet('Changes since revision '+page,...parts,add(make('div','create-foot bar'),button('Done',closeSheet,true)));
  }catch(f){error(f.message);}
}
// `kept` brings back what was typed or chosen when a confirmation is cancelled.
function sourceSheet(kept=null) {
  const value=field('New or replacement supplied information',kept?.text||'','textarea');
  const replacement=field('Source to replace (leave empty to add another)','','select');
  const empty=make('option','','Add as another source'); empty.value=''; replacement.input.append(empty);
  for(const source of held.project.sources){const option=make('option','',source.name);option.value=source.id;replacement.input.append(option);}
  const upload=field('Or upload a source file'); upload.input.type='file'; upload.input.accept='.txt,.md,.pdf,application/pdf,.docx,.html,.htm';
  const shown=make('div','stack'),problem=make('p','problem'); problem.setAttribute('role','alert');
  replacement.input.value=kept?.replace||'';
  let preview=kept?.preview||null,acknowledged=Boolean(kept?.acknowledged);
  const again=()=>sourceSheet({text:value.input.value,replace:replacement.input.value,preview,acknowledged});
  function showPreview(){
    shown.replaceChildren(make('p','',preview.name+' · '+preview.characters+' readable characters'),make('pre','ig-csv-preview',preview.excerpt),list(preview.warnings));
    if(preview.warnings.length){const ack=make('input');ack.type='checkbox';ack.checked=acknowledged;ack.addEventListener('change',()=>{acknowledged=ack.checked;});shown.append(add(make('label','check'),ack,document.createTextNode('I reviewed these gaps. Use only the readable text.')));}
    if(!preview.readable)problem.textContent='No readable text was found. Supply an accessible Word or text version.';
  }
  const go=button('Save supplied information',async()=>{
    problem.textContent='';const replace=replacement.input.value;
    if(preview){
      if(value.input.value.trim()){problem.textContent='Use either a file or pasted text for this source.';return;}
      if(!preview.readable || (preview.warnings.length&&!acknowledged)){problem.textContent='Review the readable coverage before importing this source.';return;}
      const sent={capture_id:preview.id,acknowledge_warnings:acknowledged,...(replace?{replace_id:replace}:{})};
      sourceConfirm(preview.name,replace,()=>action('source-import',sent),'ig-source-update',again);
    }else{
      if(!value.input.value.trim()){problem.textContent='Paste source text or choose a readable file.';return;}
      const sent={data:encoded(new TextEncoder().encode(value.input.value)),kind:'text',name:'Updated supplied information',...(replace?{replace_id:replace}:{})};
      sourceConfirm('supplied information',replace,()=>action('source',sent),'ig-source-update',again);
    }
  },true);
  upload.input.addEventListener('change',async()=>{
    const file=upload.input.files[0]; if(!file)return; go.disabled=true; problem.textContent='';
    try{
      const kinds={txt:'text',md:'markdown',pdf:'pdf',docx:'docx',html:'html',htm:'html'},kind=kinds[file.name.toLowerCase().split('.').pop()];
      if(!kind)throw Error('Choose text, Markdown, PDF, Word (.docx) or HTML. Add selected CSV through a new information preview.');
      preview=await request('/api/source-preview',{data:encoded(await bytes(file)),kind,name:file.name}); acknowledged=false;
      showPreview();
    }catch(failure){preview=null;problem.textContent=failure.message;}finally{go.disabled=false;}
  });
  sheet('Update supplied information',make('p','',LIBRARY_CLEARS+' You are asked first when there is work to clear.'),replacement.wrap,value.wrap,upload.wrap,button('Use a Google Doc, Slides or public page',()=>remoteSheet(result=>{preview=result;acknowledged=false;sourceImportSheet(result,replacement.input.value,'ig-source-update');})),shown,problem,add(make('div','bar'),go,button('Cancel',closeSheet)));
  if(preview)showPreview();
}
async function sourceTextSheet(source,start=0){
  try{
    const found=await request('/api/source?id='+encodeURIComponent(held.project.id)+'&source='+encodeURIComponent(source.id)+'&start='+start);
    sheet('Captured source: '+source.name,make('p','quiet','Saved text '+found.start+'–'+found.end+' of '+found.total+' characters. This view does not fetch a newer source.'),list(source.coverage?.warnings||[]),documentText(found.text,source.kind),add(make('div','bar'),start?button('Previous text',()=>sourceTextSheet(source,Math.max(0,start-20000))):null,found.end<found.total?button('More text',()=>sourceTextSheet(source,found.end)):null,button('Done',closeSheet)));
  }catch(failure){error(failure.message);}
}

function reviseStorySheet(story,visual=false,asked=''){const scope=field('Scope','','select'),instruction=field('What should change?',asked?asked:visual?'Make this an infographic with concise labels, diagrams, component maps and visual comparisons. Keep the meaning and required wording. Use charts only for supplied numbers.':'','textarea');const all=make('option','','Whole story');all.value='';scope.input.append(all);for(const block of story.blocks){const option=make('option','',block.title);option.value=block.id;scope.input.append(option);}scope.wrap.hidden=visual;sheet(visual?'Make this story visual':'Refine this story',make('p','',visual?'Uses your configured assistant to revise the saved facts into a visual plan. No new research or image generation. Review and choose the result before rebuilding.':'Your selected assistant revises the supplied explanation. A named block preserves all other content. Review and choose the revised story before rebuilding.'),scope.wrap,instruction.wrap,add(make('div','bar'),button(visual?'Suggest visual plan':'Suggest revision',()=>action('revise-story',{story_id:story.id,block_id:scope.input.value||null,instruction:instruction.input.value}),true),button('Cancel',closeSheet)));}
function repairSheet(){sheet('Repair current findings',make('p','','Apply the recorded artwork correction, or try the other layout. Artwork correction uses your selected provider and the original as a reference. Layout and image repairs share a two-attempt budget; nothing is approved automatically.'),add(make('div','bar'),button('Apply bounded repair',()=>action('repair',{request_id:requestId()}),true),button('Cancel',closeSheet)));}

// A proposal shows the actual words available for its first diagram. A flow has
// reading order. A set of parts has no implied sequence or invented measurements.
function storyThumbnail(story){
  const block=story?.blocks?.[0];if(!block)return null;
  const kind=block.kind;
  const names={process:'Process flow',timeline:'Timeline',parts:'Component map',comparison:'Comparison',numbers:'Key figures',concept:'Concept diagram'};
  const ordered=kind==='process'||kind==='timeline';
  const panel=make('div','ig-sketch');panel.dataset.kind=kind;
  const labels=block.visual?.nodes?.map(node=>node.label)||block.fact_ids.map(id=>{
    const fact=held.project.facts.find(f=>f.id===id);
    if(kind==='numbers'&&fact?.value!=null)return [fact.literal??fact.value,fact.unit].filter(v=>v!==''&&v!=null).join(' ');
    return fact?.statement;
  });
  const items=labels.filter(Boolean);
  const group=make(ordered?'ol':'ul',ordered?'ig-flow':'ig-map');
  for(const [index,label] of items.slice(0,4).entries()){
    const sign=make('span','ig-sigil',ordered?String(index+1):'');
    sign.setAttribute('aria-hidden','true');
    add(group,add(make('li'),sign,make('span','ig-sample-label',label)));
  }
  const extra=items.length-4;
  const more=story.blocks.length>1?' · '+story.blocks.length+' sections':extra>0?' · +'+extra+' more':'';
  return add(panel,make('p','ig-sketch-name',(names[kind]||block.title)+more),items.length?group:make('p','',block.title));
}
function proposal(story,selected){
  const revisions=button('Ask for a revision',()=>reviseStorySheet(story));
  const notes=detail('Story details',make('p','quiet',story.rationale),list(story.blocks.map(b=>b.title+' — '+b.text)));
  const choices=add(make('div','bar'),selected?chosenMark():useStory(story),revisions);
  const panel=card(story.headline,storyThumbnail(story),make('p','',story.takeaway),
    story.qualifications.length?list(story.qualifications):null,
    story.omissions.length?make('p','problem','Required omissions: '+story.omissions.join(', ')):null,choices,notes);
  panel.classList.add('ig-proposal');
  return panel;
}
function storyChoices(p,selected){
  const group=make('section','stack ig-choices');group.id='story-choice';group.dataset.igPart='story';
  const others=p.stories.filter(s=>s!==selected);
  const grid=()=>add(make('div','ig-story-grid'),...others.map(story=>proposal(story,false)));
  if(!selected)return add(group,make('h2','card-title',others.length===1?'Your story':others.length+' ways to tell it'),grid());
  add(group,proposal(selected,true));
  if(others.length)group.append(detail('Other stories ('+others.length+')',grid()));
  return group;
}

async function imageRequestSheet(id){try{const saved=await request('/api/image-request?id='+encodeURIComponent(held.project.id)+'&request='+encodeURIComponent(id));sheet('Saved image request',make('p','',saved.provider+' · '+saved.operation),make('pre','ig-csv-preview',saved.brief.prompt),make('p','quiet','Remote cancellation and cost remain unknown unless the provider reported them.'),button('Done',closeSheet));}catch(f){error(f.message);}}
async function olderHistory(btn){
  try{
    const last=held.history.at(-1);
    const result=await request('/api/history-before?id='+encodeURIComponent(held.project.id)+'&before='+last.revision);
    held.history.push(...result.history);
    const box=btn?.closest?.('details')?.querySelector('.desk-versions')||$('main')?.querySelector('[data-ig-part="history"] .desk-versions');
    if(box){
      box.replaceChildren(...historyGroups(held.history).map((g,i)=>historyGroup(g,i===0)));
      if(btn&&(!result.history.length||held.history.at(-1).revision<=0))btn.remove();
    }else{
      renderProject();
      document.querySelectorAll('details').forEach(d=>{if(d.firstChild.textContent==='History')d.open=true;});
    }
  }catch(f){error(f.message);}
}

// The working title alone is a rename that marks nothing. Any other change keeps the story and
// page built from the earlier brief, marks them out of date and clears the approval, so it
// asks first when they exist.
// `typed` brings back what was typed when the confirmation is cancelled.
function briefSheet(typed=null){
  const p=held.project,fields={};
  for(const[key,label,value]of[['title','Working title',p.brief.title],['audience','Audience',p.brief.audience],['purpose','Desired takeaway',p.brief.purpose],['must','Must-show ideas — one per line',p.brief.must_show.map(r=>r.text).join('\n')],['locked','Exact wording to preserve',p.brief.locked_words.join('\n')],['exclusions','Leave out',p.brief.exclusions.join('\n')]])fields[key]=field(label,typed?typed[key]:value,['must','locked','exclusions'].includes(key)?'textarea':'input');
  const save=async()=>{
    const brief={...p.brief,title:fields.title.input.value,audience:fields.audience.input.value,purpose:fields.purpose.input.value,must_show:lines(fields.must.input.value).map((text,i)=>({id:p.brief.must_show[i]?.id||'r_'+requestId().slice(0,12),text})),locked_words:lines(fields.locked.input.value),exclusions:lines(fields.exclusions.input.value)};
    const rest=b=>JSON.stringify({...b,title:undefined}),story=rest(brief)!==rest(p.brief),renamed=brief.title!==p.brief.title;
    if(!story&&!renamed){closeSheet();refocus('ig-edit-brief');toast('Nothing changed, so no revision was made.');return;}
    const clears=story?briefClears():[],marks=story?briefMarks():[];
    const said=!story?(p.approval?'Renamed. The story, page and approval are kept. Prepare the approved files again so they carry the new title.':p.stories.length||p.scene?'Renamed. The story and page are kept.':'Renamed.')
      :marks.length?'Brief saved. The '+joined(marks)+' '+(marks.length>1?'are':'is')+' kept and marked out of date: update each or keep it as it is.':'Brief saved.';
    // One save at a time: a second click would only meet the revision the first one made.
    const send=async()=>{
      if(busy)return;busy=true;const unlock=lockControls();
      try{await request('/api/project',{id:p.id,expected_revision:p.revision,brief});closeSheet();unlock();busy=false;await openProject(p.id);toast(said);refocus('ig-edit-brief');}
      catch(f){error(f.message);}
      finally{if(busy){unlock();busy=false;}}
    };
    const typedNow=Object.fromEntries(Object.entries(fields).map(([key,f])=>[key,f.input.value]));
    clearsConfirm('Save the brief','Save brief',{clears,marks,kept:p.facts.length?'Captured facts stay.':'',run:send,back:'ig-edit-brief',cancel:()=>briefSheet(typedNow)});
  };
  sheet('Edit brief and requirements',make('p','','Renaming keeps the story, page and approval. Changing anything else keeps the story and page, marks them out of date, and clears the approval built from the earlier brief after asking first. Captured facts, earlier versions and saved files are kept.'),...Object.values(fields).map(f=>f.wrap),add(make('div','bar'),button('Save brief',save,true),button('Cancel',()=>{closeSheet();refocus('ig-edit-brief');})));
}

function googleLink(url,label){const link=make('a','button',label);link.href=url;link.target='_blank';link.rel='noopener noreferrer';return link;}
// `many`, where the caller can take several previews at once: a file of links, each read and
// previewed like a pasted one. A link that cannot be read does not stop the others.
async function remoteSheet(done,many){
  const url=field('Document or page link'),tabs=field('Tab IDs, or slides as slide-2, slide-5, comma separated (optional; otherwise all)');
  url.input.type='url';url.input.placeholder='Paste a Google Docs, Google Slides or public HTTPS link';
  const problem=make('p','problem');problem.setAttribute('role','alert');
  const go=button('Read and preview',async()=>{go.disabled=true;problem.textContent='';try{
    const value=url.input.value.trim();let parsed;try{parsed=new URL(value);}catch(f){throw Error('Paste the full https link copied from Share or the address bar.');}
    const sent={kind:parsed.hostname==='docs.google.com'?'google-doc':'url',url:value};
    if(sent.kind==='google-doc'&&tabs.input.value.trim())sent.tabs=tabs.input.value.split(',').map(t=>t.trim());
    const preview=await request('/api/remote-preview',sent);done(preview);
  }catch(f){problem.textContent=f.message;}finally{go.disabled=false;}},true);
  let fromFile=null;
  if(many&&typeof StudioResearch!=='undefined'){
    const picked=field('Or add every link in a file');picked.input.type='file';picked.input.accept='.txt,.md,.markdown,.csv,.html,.htm,text/plain,text/csv';
    picked.wrap.append(make('span','field-hint','A text, Markdown, CSV or saved web page file. Each https link in it is read and previewed.'));
    picked.input.addEventListener('change',async()=>{
      const chosen=(picked.input.files||[])[0];if(!chosen)return;
      let found;try{found=await StudioResearch.linksInFile(chosen);}catch(f){found={links:[],left:0,problem:'This file could not be read as text.'};}
      if(found.problem){problem.textContent=found.problem;return;}
      const taken=found.links,previews=[],failed=[];
      go.disabled=true;picked.input.disabled=true;
      try{for(const link of taken){problem.textContent='Reading link '+(previews.length+failed.length+1)+' of '+taken.length+'…';
        try{previews.push(await request('/api/remote-preview',{kind:new URL(link).hostname==='docs.google.com'?'google-doc':'url',url:link}));}catch(f){failed.push(link+' ('+f.message+')');}}}
      finally{go.disabled=false;picked.input.disabled=false;}
      const said=[];
      if(failed.length)said.push((failed.length===1?'1 link was':failed.length+' links were')+' not read: '+failed.slice(0,3).join('; ')+(failed.length>3?'; and '+(failed.length-3)+' more':'')+'.');
      if(found.left)said.push(found.left+(found.left===1?' was':' were')+' not usable and left out.');
      if(!previews.length){problem.textContent=said.join(' ');return;}
      many(previews);
      toast('Read '+previews.length+' of '+found.links.length+(found.links.length===1?' link':' links')+' from '+chosen.name+'. Review each before saving.');
      if(said.length)error(said.join(' '));
    });
    fromFile=picked.wrap;
  }
  sheet('Add a document or page',make('p','','Paste a Google Docs, Google Slides or public page link. Uses your existing Google sign-in, just like Blog Studio. Review captured text before importing.'),url.wrap,detail('Choose specific tabs or slides',tabs.wrap),fromFile,problem,add(make('div','bar'),go,button('Cancel',()=>{closeSheet();if(!held)newSheet();})));
}

function sourceImportSheet(preview,replaceId,back='ig-research',acknowledgedBefore=false){
  let acknowledged=acknowledgedBefore;const problem=make('p','problem');problem.setAttribute('role','alert');const ack=make('input');ack.type='checkbox';ack.checked=acknowledged;ack.addEventListener('change',()=>{acknowledged=ack.checked;});
  const madeFor=preview.made_for&&preview.different?add(make('section','callout stack ig-made-for'),make('strong','','This research was made for something else'),
    make('p','','It was made for '+(preview.made_for.purpose||'another purpose')+(preview.made_for.audience?', for '+preview.made_for.audience:'')+'. Its findings are used as they are; check they fit this infographic.')):null;
  sheet('Review captured information',make('p','',preview.name+' · '+preview.characters+' readable characters'),madeFor,documentText(preview.excerpt,preview.kind),list(preview.warnings),preview.warnings.length?add(make('label','check'),ack,document.createTextNode('I reviewed these gaps. Use only readable text.')):make('p','quiet','Captured text is stored locally; import does not read the remote document again.'),problem,add(make('div','bar'),button('Import this capture',()=>{if(!preview.readable||(preview.warnings.length&&!acknowledged)){problem.textContent='Review readable coverage and acknowledge gaps before import.';return;}const sent={capture_id:preview.id,acknowledge_warnings:acknowledged,...(replaceId?{replace_id:replaceId}:{})};sourceConfirm(preview.name,replaceId||'',()=>action('source-import',sent),back,()=>sourceImportSheet(preview,replaceId,back,acknowledged));},true),button('Cancel',()=>{closeSheet();refocus(back);})));
}
async function deliverySheet(delivery){
  if(held.project.scene?.page_count){
    sheet('Download the approved PDF',make('p','','All '+held.project.scene.page_count+' pages are included. Google Docs delivery is available for single pages.'),
      add(make('div','bar'),button('Download PDF',async()=>{try{await download(delivery,'pdf');closeSheet();}catch(f){error(f.message);}},true),button('Cancel',closeSheet)));
    return;
  }
  try{preferences=await request('/api/preferences');}catch(f){error(f.message);return;}
  const format=field('Output',preferences.delivery_default||'pdf','select');for(const[value,label]of[['both','Google Doc and PDF'],['google','Google Doc'],['pdf','PDF']]){const option=make('option','',label);option.value=value;format.input.append(option);}format.input.value=preferences.delivery_default||'pdf';
  const folder=field('Destination folder ID (optional)',preferences.google?.folder||'');
  const folderDetails=detail('Choose a destination folder',folder.wrap);
  const problem=make('p','problem');problem.setAttribute('role','alert');const savedRequest=requestId();
  const syncFolder=()=>{folderDetails.hidden=format.input.value==='pdf';};
  format.input.addEventListener('change',syncFolder);syncFolder();
  const go=button('Deliver approved page',async()=>{go.disabled=true;problem.textContent='';
    const choice=format.input.value,receipts=[];
    try{
      if(choice!=='google'){try{await download(delivery,'pdf');receipts.push({kind:'pdf',ok:true});}catch(f){receipts.push({kind:'pdf',ok:false,message:f.message});}}
      if(choice!=='pdf'){const result=await action('google-deliver',{export_id:delivery.id,request_id:savedRequest,folder:folder.input.value},null,{quiet:true});receipts.push({kind:'google',result,request_id:savedRequest,folder:folder.input.value,problem:result?null:lastError});}
      receiptSheet(delivery,receipts);
    }finally{go.disabled=false;}},true);
  sheet('Deliver approved page',make('p','','Approved revision '+pageOf(delivery)+'. To download its PNG, SVG or text instead, use the Download buttons beside the page.'),make('p','','PDF preserves the exact approved one-page render. A new Google Doc contains that page as an image, plus editable text and source notes. Your original document is kept. Google conversion layout requires visual review in Docs.'),make('p','quiet','Starts with your shared Marketing Studio delivery choice and existing Google sign-in.'),format.wrap,folderDetails,problem,add(make('div','bar'),go,button('Cancel',closeSheet)));
}

async function handoffSheet(done){
  try{preferences=await request('/api/preferences');}catch(f){error(f.message);return;}
  const studio=field('Originating studio','blog','select');for(const[value,label]of[['blog','Blog Studio'],['presentation','Presentation Studio'],['training','Training Studio']]){const option=make('option','',label);option.value=value;studio.input.append(option);}studio.input.value='blog';
  const root=field('Studio materials folder',preferences.material_folders.blog),results=make('div','stack'),problem=make('p','problem');problem.setAttribute('role','alert');
  studio.input.addEventListener('change',()=>{root.input.value=preferences.material_folders[studio.input.value];results.replaceChildren();});
  const scan=button('List available materials',async()=>{scan.disabled=true;problem.textContent='';try{
    const found=await request('/api/handoff-inventory',{root:root.input.value,studio:studio.input.value});
    results.replaceChildren(...found.files.map(file=>button(file.view==='job-aid'?'One-page job aid · '+file.file:file.file+' · '+file.bytes+' bytes',async()=>{try{scan.disabled=true;const preview=await request('/api/handoff-preview',{root:found.root,studio:found.studio,file:file.file,expected_sha256:file.sha256,view:file.view});done(preview);}catch(f){problem.textContent=f.message;}finally{scan.disabled=false;}})));
    if(!found.files.length)problem.textContent='No supported materials are available in this studio folder.';
  }catch(f){problem.textContent=f.message;}finally{scan.disabled=false;}});
  sheet('Import a selected studio material',make('p','','Lists readable materials from the studio-owned folder. Select one file to preview; nothing else is imported or shared.'),studio.wrap,root.wrap,scan,problem,results,button('Cancel',()=>{closeSheet();if(!held)newSheet();}));
}
async function researchSheet(){
  const desk=held,{id:ident,revision,sources,brief}=desk.project;
  const status=make('div','stack ig-research'),problem=make('p','problem'),notice=make('p','quiet');
  const actions=make('div','bar ig-research-actions'),close=button('Close',closeSheet);
  close.dataset.free='';problem.setAttribute('role','alert');notice.setAttribute('role','status');
  const visible=()=>$('sheet').open&&$('sheet-body').contains(status)&&held===desk;
  let timer,serial=0,busy=false,editor=null,startButton=null,latest=null;
  function message(words='',error=''){
    notice.textContent=words;notice.hidden=!words;problem.textContent=error;problem.hidden=!error;
  }
  function footer(...buttons){actions.replaceChildren(...buttons,close);}
  function top(){
    $('sheet').scrollTop=0;
    const heading=$('sheet-title');
    if(heading){heading.tabIndex=-1;heading.focus({preventScroll:true});}
  }
  function setup(){
    clearTimeout(timer);serial++;message();actions.dataset.state='';
    $('sheet-title').textContent='Research this topic';
    startButton=button('Start research',()=>{
      if(editor.valid(sources.length>0))void send('start',editor.spec());
    },true);
    const update=()=>{startButton.disabled=busy||!editor?.valid(sources.length>0);};
    editor=new StudioResearch.Editor({
      request:sent=>request('/api/research-sources',sent),compactSources:true,onChange:update,
      policyHint:s=>s.external?(s.restricted?'Search only your approved sites.':'Search public pages for references about this topic.')
        :sources.length||s.sources.some(item=>item.status==='ready')?'Use only the sources you supplied.':'Allow web search or add at least one source below.'
    });
    update();
    const intro=add(make('div','stack'),make('h3','card-title',brief.title),
      make('p','quiet',sources.length?'Your infographic’s sources are included. Choose any additional references.':'Choose where to look. You can review the findings before adding them to your infographic.'));
    status.replaceChildren(intro,editor.node,detail('Already have reviewed research?',button('Import a reviewed case',researchImportSheet)));
    footer(startButton);top();
  }
  function show(state){
    if(!visible())return;
    clearTimeout(timer);
    latest=state;
    desk.showResearch?.(state);
    if(!state||state.current===false){
      if(!editor)setup();
      else footer(startButton);
      return;
    }
    editor=null;
    const current=state.state,live=['working','pausing','stopping'].includes(current);
    const progress=state.progress||{},phase=current==='working'?progress.phase:current;
    const title=$('sheet-title');
    const name=state.assistant?' · '+state.assistant:'';
    if(title&&title.textContent!=='Research'+name)title.textContent='Research'+name;
    const lines=(job,since)=>request('/api/activity-log?'+new URLSearchParams({id:ident,job,since}));
    lines.scope='research '+ident;
    const hooks={workers:state.workers||[],lines,compactProgress:true};
    const buttons=[],parts=[];
    const command=(label,verb,primary=false)=>{
      const control=button(label,()=>send(verb),primary);control.dataset.key='research-'+verb;return control;
    };
    if(live){
      if(current==='working')buttons.push(command('Pause','pause'));
      if(current!=='stopping')buttons.push(command('Stop','stop'));
      hooks.activityNote='You can close this panel. Research continues on this computer.';
      if(current==='pausing')hooks.activityNote='Active work will finish before the pause takes effect.';
      if(current==='stopping')hooks.activityNote='Waiting for active work to stop. Saved evidence stays here.';
    }else{
      hooks.activityNote='';
      const fresh=button('New research',setup);
      if(current==='complete'){
        buttons.push(command('Use research','use',true),command('Preview','preview'));
        hooks.activityNote='Preview the findings first, or use them as a source and ask your assistant for a story.';
      }else if(!progress.agents?.unconfirmed){
        if(current==='paused')buttons.push(command('Resume research','resume',true));
        else if(['failed','stopped'].includes(current))buttons.push(command('Retry','retry',true));
      }
      if(['failed','stopped','paused','complete'].includes(current)&&!progress.agents?.unconfirmed){
        if(current!=='complete'&&state.assistant)parts.push(make('p','quiet','Continue with '+state.assistant+' or choose New research to use your current settings.'));
        parts.push(fresh);
      }
    }
    const timing={...progress.timing,elapsed_seconds:state.elapsed_seconds};
    parts.unshift(StudioResearch.progress({...progress,phase,timing},hooks));
    if(state.problem&&state.problem!==progress.ended_in?.said)parts.unshift(make('p','problem',state.problem));
    if(state.kept){
      const saved=state.kept.state==='kept';
      parts.splice(1,0,make('p',saved?'quiet':'problem',saved?'Saved in the Document Library.':'Research is complete. '+(state.kept.problem||'The Document Library copy could not be saved.')));
    }
    Drafting.redraw(status,...parts);
    const key=current+' '+buttons.map(b=>b.textContent).join(' ');
    if(actions.dataset.state!==key){
      const focused=actions.contains(document.activeElement);
      footer(...buttons);actions.dataset.state=key;
      if(focused&&!busy)close.focus({preventScroll:true});
    }
    if(live)timer=setTimeout(poll,1500);
  }
  // Polling and commands share a generation. A delayed read cannot undo a pause,
  // repaint a newer sheet or re-enable Start while its answer is in flight.
  async function poll(){
    clearTimeout(timer);
    const mine=++serial;
    if(Drafting.hidden())await Drafting.shown();
    if(!visible()||mine!==serial||busy)return;
    try{
      const state=await request('/api/research-status?id='+encodeURIComponent(ident));
      if(!visible()||mine!==serial)return;
      message();show(state);
    }catch(f){
      if(!visible()||mine!==serial)return;
      message('','Could not refresh research. '+f.message);
      if(latest&&['working','pausing','stopping'].includes(latest.state))timer=setTimeout(poll,4000);
      else footer(button('Check status',poll));
    }
  }
  async function send(verb,inputs){
    if(busy||!visible())return;
    busy=true;clearTimeout(timer);serial++;
    message(({start:'Starting research…',preview:'Opening findings…',use:'Adding research…'})[verb]||'Updating research…');
    status.inert=true;actions.inert=true;
    if(verb==='start')startButton.textContent='Starting…';
    for(const b of actions.querySelectorAll('button'))b.disabled=true;
    try{
      const result=verb==='start'
        ?await request('/api/research-job',{id:ident,expected_revision:revision,research_inputs:inputs})
        :await request('/api/research-control',{id:ident,action:verb});
      if(!visible()){
        if(held===desk&&verb!=='preview'&&verb!=='use')desk.showResearch?.(result);
        if(held===desk&&result.project&&here(ident)&&!$('sheet').open)await openProject(ident);
        return;
      }
      message();
      if(result.needs_acknowledgement){sourceImportSheet(result.preview);return;}
      if(verb==='preview'){
        const refs=new Map();
        const excerpt=result.excerpt.replace(/\[(f-[a-f0-9]{32})\]\(evidence\.md#\1\)/gi,(_,key)=>{
          if(!refs.has(key))refs.set(key,refs.size+1);
          return '['+refs.get(key)+']';
        });
        const preview=detail('Research preview',documentText(excerpt,result.kind),
          refs.size?detail('Evidence references',list(Array.from(refs,([id,n])=>'['+n+'] '+id))):null,
          result.characters>result.excerpt.length?make('p','quiet','Showing the first '+result.excerpt.length.toLocaleString()+' characters.'):null,
          result.warnings.length?list(result.warnings):null);
        preview.open=true;status.prepend(preview);top();
        actions.querySelector('[data-key="research-preview"]').hidden=true;
        return;
      }
      if(verb==='use'){
        closeSheet();await openProject(ident);
        if(here(ident)&&held!==desk)await action('suggest',{fresh:true});
        return;
      }
      show(result);top();
    }catch(f){
      if(!visible())return;
      message('',f.message);
      if(!f.status||f.status>=500){
        // Only check the outcome of a lost response. Never replay a write.
        actions.dataset.state='';footer(button('Check status',poll));
      }else if(!editor&&['working','pausing','stopping'].includes(latest?.state))timer=setTimeout(poll,4000);
    }finally{
      busy=false;status.inert=false;actions.inert=false;
      if(verb==='start')startButton.textContent='Start research';
      for(const b of actions.querySelectorAll('button'))b.disabled=false;
    }
  }
  message('Checking for saved research…');footer();
  sheet('Research',notice,problem,status,actions);
  await poll();
}
async function researchImportSheet(){
  const mode=field('Research source mode','selected','select');for(const[value,label]of[['selected','Supplied documents only'],['mixed','Supplied documents and public sources'],['public','Public sources']]){const option=make('option','',label);option.value=value;mode.input.append(option);}mode.input.value='selected';
  const task=make('pre','ig-csv-preview'),path=field('Reviewed Harness Research case folder'),problem=make('p','problem');problem.setAttribute('role','alert');
  async function show(){try{task.textContent=JSON.stringify(await request('/api/research-task?id='+encodeURIComponent(held.project.id)+'&source_mode='+mode.input.value),null,2);}catch(f){problem.textContent=f.message;}}
  mode.input.addEventListener('change',show);await show();
  const go=button('Verify and preview reviewed research',async()=>{go.disabled=true;try{const preview=await request('/api/research-preview',{id:held.project.id,expected_revision:held.project.revision,case:path.input.value,source_mode:mode.input.value});sourceImportSheet(preview);}catch(f){problem.textContent=f.message;}finally{go.disabled=false;}},true);
  // Research kept in the Document Library can be chosen too, even when it was made for
  // something else: the preview says what it was made for.
  const fromLibrary=button('Choose research from the Document Library',()=>{
    if(!window.StudioLibrary){error('The library could not be loaded. Reload the page.');return;}
    let preview=null;
    window.StudioLibrary.pick({title:'Choose research',studio:'infographic',noun:'infographic',max:1,post:(route,body)=>request('/api/'+route,body),
      unavailable:row=>row.kind==='research'?null:{label:'Not research',detail:'Choose a research item.'},
      use:async picks=>{preview=await request('/api/research-library-preview',{id:held.project.id,expected_revision:held.project.revision,document:picks[0].id,revision:picks[0].revision,source_mode:mode.input.value});},
      refocus:()=>null}).then(done=>{if(done&&preview)sourceImportSheet(preview);});
  });
  fromLibrary.dataset.key='ig-research-library';
  sheet('Use reviewed research',make('p','','Optional: give this purpose-led task to Harness Research, then import its complete independently reviewed case. This screen starts no research or public search.'),mode.wrap,detail('Infographic research task',task),path.wrap,problem,fromLibrary,add(make('div','bar'),go,button('Cancel',closeSheet)));
}
// Shared settings own the team repository. Going there keeps this infographic and this
// sheet to come back to; nothing connects until the person asks again.
function sharedSettingsLink(label,part){
  const link=make('a','button',label);
  link.href='/onboarding/#token='+encodeURIComponent(token)+'&view=settings'+(part?'&part='+encodeURIComponent(part):'');
  link.addEventListener('click',()=>{try{sessionStorage.setItem('infographic-studio-return',JSON.stringify({project:held?.project.id||'',sheet:part==='workspace-part'?'team':''}));}catch(f){}});
  return link;
}
function syncedWords(value){
  const when=value?new Date(value):null;
  return when&&!isNaN(when)?'Last synced '+when.toLocaleString([], {dateStyle:'medium',timeStyle:'short'})+'.':'Not synced yet.';
}
async function teamSheet(){
  const problem=make('p','problem'),items=make('div','stack'),summary=make('div','stack');problem.setAttribute('role','alert');
  const explain=detail('What connecting and sharing do',list(['Connect or sync copies the team repository’s shared infographics into a private folder on this computer. Nothing of yours is sent.','Share to team repository, from an approved infographic, sends only the files you review and confirm.','Opening the team repository or changing it never shares a draft, source or artwork. The Document Library on this computer is separate.']));
  const configure=sharedSettingsLink('Configure shared repository','workspace-part');
  const failed=failure=>{problem.textContent=failure.message;problem.hidden=false;};
  let sync=null;
  async function connect(){sync.disabled=true;problem.hidden=true;try{await request('/api/team',{operation:'connect'});await show();toast('Team repository synced.');}catch(f){failed(f);sync.textContent='Retry connection';}finally{sync.disabled=false;}}
  async function show(){
    let state;
    try{state=await request('/api/team');}catch(f){failed(f);return;}
    items.replaceChildren();
    if(!state.configured){
      configure.classList.add('button-filled');
      summary.replaceChildren(stateLine('review','No shared repository yet'),
        make('p','','Sharing uses the team repository set in shared settings. Choose Shared repository under Your workspace, save, and come back here to connect.'),
        make('p','quiet','Other studios keep their work in that repository too. Infographic Studio keeps its own work in your local workspace.'),
        ...(state.problem?[make('p','problem',state.problem)]:[]),add(make('div','bar'),configure),explain);
      return;
    }
    configure.classList.remove('button-filled');configure.textContent='Change shared repository';
    sync=button(state.connected?'Sync team repository':'Connect team repository',connect,true);
    summary.replaceChildren(stateLine(state.connected?'done':'review',state.connected?'Connected':'Not connected yet'),
      make('p','','Repository: '+state.repository+' · branch '+state.branch),
      make('p','quiet',state.connected?syncedWords(state.synced_at)+' The list below is your last synced copy; syncing again is explicit.':'Connect to copy the team repository’s shared infographics to this computer.'),
      add(make('div','bar'),sync,configure),explain);
    if(state.workspace_owner)items.append(make('p','quiet','Your workspace owner ID: '+state.workspace_owner));
    if(state.pending)items.append(add(make('div','stack'),make('p','',state.pending===1?'One shared commit has not reached the team repository.':state.pending+' shared commits have not reached the team repository.'),button('Retry pending team push',async()=>{try{await request('/api/team',{operation:'retry',expected_commit:state.head});await show();}catch(f){failed(f);}})));
    if(state.connected&&!state.items.length)items.append(make('p','quiet','No infographics are shared yet. Share one from an approved delivery.'));
    for(const entry of state.items){
      const cardNode=card(entry.title,make('p','quiet',(typeof entry.page_revision==='number'?'Shared approved revision '+entry.page_revision:'Shared approved infographic')+' · driver '+entry.claim.owner),list([...entry.missing.map(f=>'Missing or changed: '+f),...(entry.unshared_sources||[]).map(f=>'Private source not shared: '+f),...(entry.unshared_assets||[]).map(f=>'Private artwork not shared: '+f)]));
      const pdf=entry.files.find(f=>f.file==='delivery/page.pdf');if(pdf)cardNode.append(button('Download shared PDF',()=>downloadShared(entry,'pdf')));
      cardNode.append(button('Take over this shared infographic',async()=>{try{await request('/api/team',{operation:'claim',id:entry.id,expected_head:state.head,expected_claim:entry.claim});await show();}catch(f){failed(f);}}));
      if(entry.editable)cardNode.append(button('Import claimed editable copy',async()=>{try{const result=await request('/api/team',{operation:'take',id:entry.id,expected_head:state.head,expected_claim:entry.claim});closeSheet();await openProject(result.project.id);if(result.missing_sources.length||result.missing_assets.length)error('Editable copy imported without approval. Some private sources or artwork were not shared; supply them before rebuilding.');}catch(f){failed(f);}}));
      const owner=field('New driver workspace owner ID');cardNode.append(detail('Hand over to a teammate',owner.wrap,button('Hand over shared driver',async()=>{try{await request('/api/team',{operation:'claim',id:entry.id,expected_head:state.head,expected_claim:entry.claim,new_owner:owner.input.value});await show();}catch(f){failed(f);}})));items.append(cardNode);
    }
  }
  problem.hidden=true;
  sheet('Team repository',summary,problem,items,add(make('div','create-foot bar'),button('Done',closeSheet)));await show();
}
// Share to team repository. Its primary action never has to fail: with no repository set it
// is Configure shared repository, and with one set but not connected it is Connect.
async function shareSheet(delivery){
  let state;
  try{state=await request('/api/team');}catch(f){error(f.message);return;}
  if(!state.configured){
    const configure=sharedSettingsLink('Configure shared repository','workspace-part');configure.classList.add('button-filled');
    sheet('Share to team repository',stateLine('review','No shared repository yet'),make('p','','Sharing sends reviewed files to the team repository set in shared settings, and none is set up yet. Choose Shared repository under Your workspace, save, and come back to share.'),make('p','quiet','Nothing is shared until you review the exact files. The Document Library on this computer is separate.'),add(make('div','bar'),configure,button('Cancel',closeSheet)));
    return;
  }
  if(!state.connected){
    const problem=make('p','problem');problem.setAttribute('role','alert');
    const connect=button('Connect team repository',async()=>{connect.disabled=true;problem.textContent='';try{await request('/api/team',{operation:'connect'});toast('Team repository synced.');await shareSheet(delivery);}catch(f){problem.textContent=f.message;connect.textContent='Retry connection';}finally{connect.disabled=false;}},true);
    sheet('Share to team repository',stateLine('review','Not connected yet'),make('p','','Repository: '+state.repository+' · branch '+state.branch),make('p','','Connect first: it copies the team repository’s shared infographics to this computer and sends nothing of yours. Then choose the files to share.'),problem,add(make('div','bar'),connect,button('Cancel',closeSheet)));
    return;
  }
  const editable=make('input');editable.type='checkbox';const include=add(make('label','check'),editable,document.createTextNode('Include editable project (private brief, facts and source metadata)'));
  const picks=make('div','stack'),sourceIds=new Set(),assetIds=new Set();
  for(const[kind,records,selected]of[['source',held.project.sources,sourceIds],['artwork',held.project.assets,assetIds]])for(const record of records){const check=make('input');check.type='checkbox';check.disabled=true;editable.addEventListener('change',()=>{check.disabled=!editable.checked;if(!editable.checked){check.checked=false;selected.clear();}});check.addEventListener('change',()=>{if(check.checked)selected.add(record.id);else selected.delete(record.id);});picks.append(add(make('label','check'),check,document.createTextNode('Include private '+kind+': '+(record.name||record.id))));}
  const problem=make('p','problem');problem.setAttribute('role','alert');const preview=button('Review exact files to share',async()=>{preview.disabled=true;try{
    const selection={export_id:delivery.id,include_editable:editable.checked,source_ids:[...sourceIds],asset_ids:[...assetIds]};
    const result=(await request('/api/action',{action:'team-preview',id:held.project.id,expected_revision:held.project.revision,...selection})).result;
    const confirmProblem=make('p','problem');confirmProblem.setAttribute('role','alert');
    const confirm=make('input');confirm.type='checkbox';confirm.addEventListener('change',()=>{if(confirm.checked)confirmProblem.textContent='';});
    const send=button('Share these files',async()=>{if(selection.include_editable&&!confirm.checked){confirmProblem.textContent='Confirm the displayed private inventory before sharing.';confirm.focus();return;}send.disabled=true;confirmProblem.textContent='';try{await action('team-share',{...selection,inventory_digest:result.inventory_digest,expected_head:result.expected_head,expected_claim:result.expected_claim,expected_connection:result.expected_connection,confirm_private:confirm.checked});}finally{send.disabled=false;}},true);
    sheet('Confirm team sharing',make('p','','Only these files are committed and pushed to the configured team repository. Prompts and image job records are excluded.'),list(result.files.map(f=>f.file+' · '+f.bytes+' bytes')),selection.include_editable?add(make('label','check'),confirm,document.createTextNode('I am allowed to share the selected private project, sources and artwork.')):make('p','quiet','Approved delivery and title only.'),confirmProblem,add(make('div','bar'),send,button('Cancel',closeSheet)));
  }catch(f){problem.textContent=f.message;}finally{preview.disabled=false;}},true);
  sheet('Share to team repository',make('p','','Default: the approved delivery and its title, shared to '+state.repository+'. Optional editable content needs separate selection.'),include,picks,problem,detail('More team repository actions',button('Open team repository',teamSheet)),add(make('div','bar'),preview,button('Cancel',closeSheet)));
}
async function downloadShared(entry,format){try{const response=await fetch('/api/team-download?id='+encodeURIComponent(entry.id)+'&format='+format,{headers:{'X-Infographic-Studio-Token':token}});if(!response.ok)throw Error('This shared delivery is unavailable.');const url=URL.createObjectURL(await response.blob());const link=make('a');link.href=url;const safeTitle=(String(entry.title||'infographic').replace(/[^A-Za-z0-9._-]+/g,'-').replace(/^-+|-+$/g,'')||'infographic');link.download=safeTitle+'.'+format;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(f){error(f.message);}}
