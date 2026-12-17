// Exercise the actual desk functions with a disposable DOM and controlled API responses.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
  constructor(tag='div'){this.tagName=tag;this.children=[];this.attributes={};this.listeners={};this.hidden=false;this.disabled=false;this.value='';this.textContent='';this.className='';this.dataset={};if(tag==='textarea')Object.defineProperty(this,'type',{get:()=> 'textarea'});}
  append(...given){const children=given.map(child=>{if(typeof child!=='string')return child;const node=new Element('#text');node.textContent=child;return node;});for(const child of children){if(child.parent)child.remove();this.children.push(child);child.parent=this;}}
  get childNodes(){return this.children;}
  get classList(){return {add:name=>{if(!this.className.split(' ').includes(name))this.className=(this.className+' '+name).trim();},contains:name=>this.className.split(' ').includes(name)};}
  get style(){return {setProperty:(name,value)=>{this.styles||={};this.styles[name]=value;}};}
  get firstElementChild(){return this.children[0]||null;}
  get parentElement(){return this.parent||null;}
  get parentNode(){return this.parent||null;}
  // As a browser's: the same kind of node, the same attributes and words, the same children.
  isEqualNode(other){const shown=node=>JSON.stringify([node.tagName,node.className,node.textContent,node.hidden,node.disabled,node.attributes,node.dataset,node.type||'',node.open||false]);return !!other&&shown(this)===shown(other)&&this.children.length===other.children.length&&this.children.every((child,at)=>child.isEqualNode(other.children[at]));}
  prepend(...children){this.children.unshift(...children);for(const child of children)child.parent=this;}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(child=>child!==this);this.parent=null;}
  before(...nodes){this.place(nodes,0);}
  after(...nodes){this.place(nodes,1);}
  place(nodes,offset){const parent=this.parent;if(!parent)return;for(const node of nodes)if(node.parent)node.remove();parent.children.splice(parent.children.indexOf(this)+offset,0,...nodes);for(const node of nodes)node.parent=parent;}
  replaceWith(node){if(!this.parent)return;const at=this.parent.children.indexOf(this);this.parent.children[at]=node;node.parent=this.parent;this.parent=null;}
  contains(node){return node===this||descendants(this).includes(node);}
  insertBefore(child,before){if(before)before.before(child);else this.append(child);}
  replaceChildren(...children){this.children=[];this.append(...children);}
  setAttribute(key,value){this.attributes[key]=value;}
  getAttribute(key){return Object.hasOwn(this.attributes,key)?this.attributes[key]:null;}
  removeAttribute(key){delete this.attributes[key];}
  addEventListener(key,fn){this.listeners[key]=fn;}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  querySelectorAll(selector){return this.children.flatMap(c=>[...(selector.startsWith('.')&&c.className.split(' ').includes(selector.slice(1))?[c]:selector==='[type=submit]'&&c.type==='submit'?[c]:selector==='[data-key]'&&c.dataset&&c.dataset.key!==undefined?[c]:selector==='details[data-key]'&&c.tagName==='details'&&c.dataset&&c.dataset.key!==undefined?[c]:['form','button','input','textarea','select','summary'].includes(selector)&&c.tagName===selector?[c]:[]),...c.querySelectorAll(selector)]);}
  showModal(){this.open=true;}
  close(){this.open=false;}
  focus(){this.focused=true;}
  select(){this.selected=true;}
}
// The older voice tools are switched off by default; a journey of them turns them on.
function voicesOn(f){f.run('sVoicesOn=()=>true');}
function descendants(node){return node.children.flatMap(c=>[c,...descendants(c)]);}
function deferred(){let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};}
function fixture(responder=()=>({items:[],total:0}),hash='#fixture'){
  const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
  const document={getElementById:get,createElement:t=>new Element(t),createElementNS:(_,t)=>new Element(t),createDocumentFragment:()=>new Element('fragment'),createTextNode:text=>{const node=new Element('#text');node.textContent=text;return node;},querySelector:s=>s==='dialog[open]'?[...nodes.values()].find(n=>n.open):null,querySelectorAll:s=>[...nodes.values()].flatMap(n=>n.querySelectorAll(s))};
  const stored=new Map();let intake={revision:0,draft:null};
  const context=vm.createContext({document,location:{hash,pathname:'/'},sessionStorage:{getItem:key=>stored.get(key)||'',setItem:(key,value)=>stored.set(key,value),removeItem:key=>stored.delete(key)},history:{replaceState:()=>{},pushState:()=>{}},window:{},URLSearchParams,AbortController,Uint8Array,TextEncoder,btoa,atob,clearTimeout:()=>{},FormData:class{constructor(form){this.values=descendants(form).filter(e=>e.name).map(e=>[e.name,e.value]);}[Symbol.iterator](){return this.values[Symbol.iterator]();}},confirm:message=>{throw Error('A blocking window.confirm() was used: '+message);},crypto:{getRandomValues:values=>require('node:crypto').webcrypto.getRandomValues(values)},setInterval:()=>0,clearInterval:()=>{},setTimeout:()=>0,fetch:async(url,options)=>{if(url==='/api/intake-draft'){const sent=JSON.parse(options.body);if(sent.action!=='read'&&sent.expected!==intake.revision)return {ok:false,status:409,json:async()=>({error:'This intake changed in another tab.'})};if(sent.action==='save')intake={revision:intake.revision+1,draft:{...(intake.draft||{}),...sent.patch}};if(sent.action==='discard')intake={revision:intake.revision+1,draft:null};return {ok:true,status:200,json:async()=>JSON.parse(JSON.stringify(intake))};}const result=await responder(url,options);return result&&result.__http?{ok:false,status:result.__http,json:async()=>result}:{ok:true,status:200,json:async()=>result};},console});
  // The list of a blog's parts is the shell kit's own (StudioShell.parts), checked on its own
  // by the repository's tests/shell_page_check.js. It is loaded here by itself, drawing on this
  // page's stand-in document, so the desk lists its parts as a browser shows them.
  const kit=vm.createContext({document:{createElement:t=>new Element(t),get activeElement(){return document.activeElement;},body:{dataset:{}},querySelector:()=>null,querySelectorAll:s=>document.querySelectorAll(s),documentElement:{style:{}},readyState:'loading',addEventListener(){}},navigator:{platform:''},location:{hash:'',protocol:'',hostname:'',port:''},sessionStorage:{getItem:()=>null,setItem(){}},URLSearchParams});
  vm.runInContext(fs.readFileSync('skills/blog-studio/scripts/studio_core/deck_web/shell.js','utf8')+'\nthis.StudioShell = StudioShell;',kit,{filename:'shell.js'});
  context.StudioShell={parts:kit.StudioShell.parts,PART_STATES:kit.StudioShell.PART_STATES,suite:kit.StudioShell.suite,connect(){},commands(){}};
  const source=fs.readFileSync('skills/blog-studio/assets/management/app.js','utf8').split("for(const b of document.querySelectorAll('[data-view]'))")[0];
  vm.runInContext(source,context);
  vm.runInContext("access={status:'local-only',message:'Local only',actions:{edit:true,memory:false,refresh:false}}",context);
  return {enableBand:()=>{for(const key of ['arc','pulse','move'])context.StudioShell[key]=kit.StudioShell[key];},get,nodes,run:code=>vm.runInContext(code,context),set:(name,value)=>{context[name]=value;},loadRunner:()=>{vm.runInContext(fs.readFileSync('skills/blog-studio/assets/management/markdown.js','utf8'),context);vm.runInContext(fs.readFileSync('skills/blog-studio/assets/management/runner.js','utf8').split('// Keep initialization below this marker')[0],context);vm.runInContext(fs.readFileSync('skills/blog-studio/assets/management/drafting.js','utf8'),context);vm.runInContext(fs.readFileSync('skills/blog-studio/assets/management/desk.js','utf8'),context);}};
}
async function check(){
  const lan=fixture();
  assert.equal(lan.run('typeof crypto.randomUUID'),'undefined');
  assert.match(lan.run('operationId()'),/^[0-9a-f]{32}$/);
  assert.notEqual(lan.run('operationId()'),lan.run('operationId()'));
  assert.equal(lan.run("operationFor('save',{id:'fixture'})"),lan.run("operationFor('save',{id:'fixture'})"));
  const f=fixture();const dialog=f.get('detail-dialog');dialog.open=true;
  f.run("notice('Reload before saving.',true)");
  assert.equal(dialog.querySelector('.dialog-notice').textContent,'Reload before saving.');
  assert.equal(dialog.querySelector('.dialog-notice').attributes.role,'alert');
  assert.equal((f.get('notice').querySelector('.notice-text')||f.get('notice')).textContent,'');
  dialog.open=false;
  f.set('result',{receipts:[{label:'Reference',message:'Shared with the Team Hub.'},{label:'Blog',message:'Saved locally; Hub sync needs attention.'}]});
  f.run('savedNotice(result)');assert.match((f.get('notice').querySelector('.notice-text')||f.get('notice')).textContent,/Blog: Saved locally/);
  // Dismiss takes the notice and its words away.
  assert.equal(f.get('notice').hidden,false);assert.equal(f.get('notice').children[1].textContent,'Dismiss');
  // Dismiss holds the focus when pressed, so the focus moves to the page with it.
  f.set('pressed',f.get('notice').children[1]);f.run('document.activeElement=pressed');
  f.get('notice').children[1].listeners.click();f.run('document.activeElement=undefined');
  assert.equal(f.get('notice').hidden,true);assert.equal(f.get('notice').querySelector('.notice-text'),null);
  assert.equal(f.get('main').focused,true,'focus moves to the page');
  const pending=fixture(()=>({items:[{id:'fixture',label:'Blog',sharing:'pending-review',message:'Waiting for contribution review.',retry:true}]}));
  pending.run('access.actions.edit=true');await pending.run('loadReceipts()');assert.equal(pending.get('sync-status').hidden,false);
  assert.equal(pending.get('sync-status').children[0].children[1].textContent,'Retry sync');
  await capabilityAndMemory();
  await articleDisclosure();
  await requestOrdering();
  await searchRecoveryAndHiddenPolling();
  await curationConflict();
  await historicalImport();
  await diffOnlyForms();
  await privacyChoiceAndIdentity();
  await unreadableBlogsAndBadges();
  await busyAnalysis();
  await refreshWithNewSelection();
  await guidedRuns();
  await unfinishedMigration();
  await savedReadOnlyRecord();
  await savedRecordStates();
  await manuscriptEditing();
  await reviewInteractions();
  await editorTransitions();
  await editorRunsNameNoLevel();
  await commentCompletionAndFailure();
  await pendingEditorSaves();
  await manualEditingJourneys();
  await taskJourneys();
  await phase4Starts();
  await phase4GoogleHandoff();
  await phase4ReviewAside();
  await phase4FileKeep();
  await revisionCompletion();
  await deliveryRecovery();
  await brandInputs();
  await contextualTools();
  await sharedSettings();
  await interviewVoice();
  await staleSharedForms();
  await sharedPattern();
  await whereThisRunStops();
  await phase3ResearchDefaults();
  await researchFromJourney();
  await phase3ResearchAccount();
  await phase5BringResearchUpToDate();
  await oneVocabulary();
  await honestBlogCopy();
  await finishAndDelete();
  await filesJourney();
  await voiceLinksJourney();
  await libraryAddJourney();
  await importJobs();
  await documentLibraryHandoff();
  await libraryWordsAndBatches();
  await libraryScreen();
  await librarySelectAll();
  await voicesForEveryAuthor();
  await voicesBatchLimit();
  await authorClarify();
  await createVoiceSources();
  await movedControls();
  await paletteCommands();
  await libraryPicker();
  await deskLength();
  await voicesAndStyles();
  await voiceCandidates();
  await runVoiceChange();
  await toolsAreNamed();
  await voiceSwitch();
  await voiceGuides();
  await failureRecovery();
  await deskJourneys();
  await deskOpenFinished();
  await deskLibraryUpdate();
  await deskOpenFromLists();
  await firstRouteWaitsForScripts();
  await startUpWaitsForScripts();
  await deskLeaveShares();
  await deskReturnAndGoogle();
  await deskReviewReturnAndSend();
  await deskIntakePersistence();
  await deskTopicStart();
  await solutionBriefStart();
  await deskOutlineStarts();
  await deskOtherWaysIn();
  await deskPolishStart();
  await geoReportJourney();
  await activityViews();
  await findTextJourney();
  await deskResearchSites();
  await deskResearchDefault();
  await deskProgress();
  await deskProofreadingReadiness();
  await deskCurrentStatus();
  await deskOutlineTab();
  await deskPartsList();
  await deskAddSource();
  await deskFinishing();
  await deskMetaDescription();
  await deskGeoAdditions();
  await deskStartTakeOver();
  await deskImages();
  await deskFocusJourney();
  await deskReviewMode();
  await deskReviewHumanize();
  await deskReviewHumanizeFixes();
  await deskReviewIndependent();
  await deskSaveReorder();
  await oneNameEach();
  await deskStartOrder();
  await blogReadingAndUnifiedSources();
  await polishVoiceChoice();
  await polishVoiceInFirstReviewAndLinkedDoc();
  await deskPasteAndUpload();
  await deskPublishKeeps();
  await deskGoogleDoc();
  await deskStartReopensALinkedDoc();
  await deskViewOnlyGoogleCopy();
  await deskStartShowsTheSelectedGoogleTab();
  await deskGoogleStartIsOneActionAndRetrySafe();
  await deskStartReadsAGoogleDocAgainAfterAFailure();
  await deskReviewDocSuggestions();
  await deskOrderAndOnePath();
  await deskGoogleRoundTrip();
  await oldIntakeAddressesOpenTheDeskStart();
  await deskStartRecovery();
  await deskTakeOver();
  await frontendRequests564();
  pageDefinesEveryElement();
  noUnusedPageParts();
  const checks=['Review mode with suggestions that meet: a cut beside a word another fix changes keeping that word as context and still accepted, two that add the same word at one place never both landing, and Accept all leaving a rewrite that would retire a flagged fix','Review mode’s Accept all sending what is shown and not flagged from both sets in one request, a hidden fix never accepted, the toast counting what was accepted, carried and no longer fits, and a retired suggestion naming the one that changed its words; keys that carry their set; the Consistency label; a choice made while a paragraph is open closing it; Fix, Dismiss, the filter and the checkbox keeping focus across a redraw; Quick check read again after a pause, not on every save; and a dismissed finding staying dismissed when text before it moves','Review mode with human-sounding suggestions: the polish start’s checkbox with a strength shown in place, Copy edit then Humanize with Stop and the line for each, the fixes acted on while Humanize works, both tools’ suggestions in reading order with their labels and one count, a wording fix’s alternatives picked then accepted, a rewrite of words an accepted fix changed retiring and naming the fix, the Show filter, Accept all leaving flagged ones from both, Quick check’s findings listed with Fix and Dismiss, Check again rerunning both, the choice in Review mode’s own first check, and the paragraph being edited kept while Humanize lands','a save that finds sections reordered elsewhere draws them, the field typed in kept','Review mode, the polish start’s Check spelling and grammar: Copy edit queued and a calm line with Stop while it checks, the draft as readable text with its headings and an image thumbnail, each fix marked inline with its reason, Accept and Reject, Accept all leaving a flagged fix, Reject all, a paragraph edited in place with a fix that no longer fits dropping out, Check again, Review Google changes previewing suggestions and comments before a single Send action, a new paragraph, a removed one and a comment listed, none said to stay here, Copy and Download otherwise, Edit everything and back, and the fixes stacked on a phone','typing on the desk while a poll and a job land: the title, the opening, a section’s text, section notes, the whole-draft note, an Outline brief, Finishing’s edit box and Review mode’s paragraph editor keep focus, caret and words, a field focused while its own section was rewritten shows the rewrite and types on from it, a section added meanwhile is drawn around the field, and a card the job changed is drawn again once focus leaves it','images on the desk: each part’s text shows its references as typed and no field holds image data, thumbnails under the parts that refer to them, an image kept nowhere said to be missing, the images read once and kept, autosaves free of image data, a pasted image shown as its reference, and Copy and Download with the images back at the end','Apply a voice in Finishing: a voice guide chosen, retired ones left out, each part before and after, Apply all leaving a part that changes a fact, code or its shape, and Skip','voice guides: the sidebar screen, a guide written by hand, one made from samples then read and edited, one being made discarded, and a saved one edited or retired','the voice switch: off by default, no Write as, Default voice, Change the voice, voice learning, Create voices for every author or voice-sample choices; kinds of post on their own screen with Back; on, each returns','The Reader aids and AI search group’s GEO additions: every tool listed in its group with the post’s Include a GEO review choice after them, an FAQ of 3 to 6 questions each ticked, edited or dropped and placed (before a closing call to action by default) and added all or ticked, the new form of an FAQ the post has, an out-of-date one only skipped, key takeaways after the opening, alt text said to come from what the post says, search questions as advice with Copy, Before publishing’s GEO review done, waiting, under way or out of date with Run GEO review beside the pre-publish check, and New blog’s choice off unless ticked','Repurpose’s SEO meta description counted in characters, refused over 155, kept with the post rather than made a new blog, copied, and said to be out of date after a change','Finishing on the desk: every tool listed with Copy edit first and Quick check in place of Proofread, Copy edit opening Review mode, Humanize previewed before and after with Apply, Edit, Skip and Apply all (a flagged change left), Quick check with Fix, facts with Add a source and Keep it, facts never applied all at once, headline alternatives, feedback in place and added to a typed note, the pre-publish check, a repurposed copy as a new blog, the Google Doc send with every change a suggestion or a comment, a full-screen sheet on a phone, a sheet opened from the panel on top on a phone and a tablet, a redraw on turning the screen, and no redraw under a focused control','an interview’s outline, a saved blog’s details and the old wizard’s address opening the desk start, the old Polish, paste and Google Doc addresses opening its polishing screen, a saved draft brought as it is','a GEO report for a published post: Home’s task and New blog’s link to it, a link read and shown before one press starts one job, the report as opaque paper with changes marked, additions where they go, no score, both downloads, a new Google Doc checked then sent, Run again saying what changed, Edit this post on the desk opening Finishing, and Blogs marking a GEO report; a published page built by scripts: the no-text refusal offering Ask Codex to find the post’s text only on a press, on the GEO report start, Run again and the start form, its progress with Stop and focus, a failure with the paste advice and Ask again, focus on the offer after each read that found no text, a found address read again and said quietly in the preview, Run again going ahead once found, a changed link letting the offer go, and read-only access unable to press it; review an existing post for AI search: the GEO first pass opening Finishing, Link to a published post read then started, a team collection post; polishing a draft on one screen: no kind of post or step tabs, Check spelling and grammar by default with its line and no style, landing in Review mode, no silent Proofread and tighten, feedback first, a kind only to reshape, optional tone and sources, and A draft switching to it','the parts of a blog down the left of its desk: each with its state, the part shown marked, a part chosen with a history entry, Back without reading the desk again, a poll that never moves the person, Sources brought into view, Finishing’s open tools, and a reload at the outline or a section','desk starts: a kind of post, a topic with three editable angles, an outline written from or shaped first, sources and research ticks, the progress screen with its clock, Stop and Retry, the draft opening on its own, an overrun said as such, the Outline reordering, writing a section and the draft, bringing back a removed section, and Add a source with a file, a library post and a link, kept with the blog unless ticked','Open on the desk from Home’s finished drafts, Blogs and the manuscript editor','a desk address opened with a fresh key: the first route waits for the page’s scripts, desk.js last, before drawing the desk, and a script that did not load said with Reload','every start-up step that calls into a later script waiting for it: a library= address, an address with no screen and a resumed desk start','the writing desk: a pasted draft started, typing saved with its revision and session, a section note rewritten while its card works, a selection shortened, History compared and restored, a stale save, a whole-draft note, and a finished run opened on the desk','keep or not, file by file','review aside open by default and folded per blog','Open as a Google Doc, confirmed, private, once','starts on Home: a topic, an outline or notes, a draft, and the Done card’s Pre-publish and Repurpose','feedback','access and memory kinds','request ownership','curation conflicts','article/finding disclosures',
    'historical import preview/batching and source controls','diff-only saves and explicit ready/published confirmation',
    'analysis disclosure and per-operation choice','unreadable-blog notes','badge class whitelist','busy state',
    'refresh with a new selection','a finished run’s stage page: its document, its checks and Ask for changes alone; Home’s Needs you','a Google Doc already a blog here reopening on the desk from the polishing start, an unreadable answer said there with the link kept','review selection, preserved wording, late reads and in-flight saves','manual feedback and comments-only completion','an editor’s run naming no review level, in its About card and in what Ask for changes says','a check left waiting before its review said as stopped, with Start again keeping its research','brand skill inputs and confirmation','shared settings refusal/reload/retry, with the default voice','Interview me writes as a chosen voice','Settings linking to shared settings, with no review level of its own','one name for each thing','a finished run’s stage page saying what each document is and where a change comes back','a finished run’s Done card, typed-title delete and restore','your files on the desk start: one request, per-file text and roles, a refused role said, kept with the blog unless ticked, a Google Doc; a finished revision’s draft read with its check detail lines','voice samples from a list of links: suggested author, scope check, one site, batches, byline keep and learning','add to the library: files, links and a Doc checked then added, each post’s own author grouped, renamed, merged and completed, marked as samples and learned from with the usual confirmation','the library screen: role, kind and author filters, a selection, and its three actions','select all on the page and every match through the server, kept across filters','create voices for every author: two readable posts, one confirmation, updates not duplicates, each job reviewed, who was not queued, and a batch of at most the server’s limit','create a voice: links, uploads, a LinkedIn export and library posts in one samples list','moved controls: each view’s one primary action, Refresh Hub, Import, Upload and More filters','a name that might be one person: suggested, confirmed as the same person or kept apart, and an author edited in Review details','from the library on the desk start, with a learned style’s samples pre-ticked','Length on the desk start, for new writing only','voices and kinds of post sheet, style learning and the LinkedIn export','sample candidates and pending sources','a run’s voice and kind of post, with a confirmed change','Tools and Voices and kinds of post in plain sight','setup that opens Writing preferences and shows an assistant that is not installed','the desk start’s research ticks following Settings, changed for one blog','your sites on the desk start: the shared list prefilled, a site for one blog checked by the server, none ticked refused; the sites named on a run’s research stage','a desk blog another computer drives: read only, Take over, Take this blog and Hand over, each with the desk’s version','a stopped desk start: Try again with more time, Continue without research confirmed, Open Status with what the assistant said, Retry and Delete this start','Make a Google Doc on the desk, confirmed, then Google Doc and suggestions; a Doc an older run links offers Open its run','Mark as published on the desk keeps the draft in the team library, and says so','the paste field up to 200,000 characters, and a library upload edited on the desk with the file’s text','the desk start puts the idea and one source inventory before optional writing preferences','one name each, and page sentences that name the page: first pass, Tools, kinds of post, voice guides, Settings, Home, Sources and a desk blog’s details','a desk start that stopped on another computer: who drives it, Take over or Take this blog with the desk’s version, then Retry','no page code nothing calls: the brand notice, the old run renderers, the Writing runs view and unused mode descriptions','Keep in library or Only this blog at upload, and Update available on the desk taken only with Use revision N','element ids','what the assistant is doing and the Activity log: a running job’s latest line and Show activity on the run page, the desk, a GEO report, with its lines read from the since’th on only when opened and a new line drawn without the page around it, the focus kept on its control and each disclosure open or closed as it was when a poll draws the page again, and the log read only when opened, on the run page, the desk, a GEO report and Status','every saved blog of the earlier flow as a saved record: one that opens on the desk through its preview, one finished with its Done card, one waiting with Stop the step, Finish opening on the desk, Take over, its waiting task or new work, none continued, and the lists saying what the small records prove'];
  // The summary says only what is still checked: nothing of the checks retired with the
  // earlier flow's stops, gates, research rounds and Finish.
  const retired=['guided run decisions','stops, now line','phone toolbar','copy that says what the gates do','finish, done card','angles gate','refused research case','research rounds under way','what Try again does','Finish confirmed at every review level','failures that say what to do','where the time limit lives','older run’s research gate','where new work stops'];
  assert.deepEqual(retired.filter(words=>checks.join('; ').includes(words)),[],'the summary names checks that are gone');
  console.log(JSON.stringify({status:'passed',checks:checks.join('; ')}));
}
function controlled(){
  const requests=[];
  const f=fixture((url,options)=>{
    if(url==='/api/receipts')return {items:[]};
    const pending=deferred();requests.push({url,options,...pending});return pending.promise;
  });
  return {...f,requests};
}
async function manuscriptEditing(){
  let state={id:'fixture',title:'Synthetic author draft',content:'The delay matters.',expected:'v1',google:{url:'https://docs.google.com/document/d/fixture/edit'},proposals:[],findings:[],baseline:'The delay matters.',diff:[],checks:{polish:{status:'not-run'}},working:false};
  const writes=[];const f=fixture((url,options)=>{
    if(url.startsWith('/api/manuscript?'))return state;
    if(url.startsWith('/api/run?'))return state.operation;
    if(url==='/api/run-options')return {sources:[]};
    if(options?.body){const data=JSON.parse(options.body);writes.push({url,data});
      if(url==='/api/editor-check'){state={...state,operation:{id:'fixture',expected:'run1',status:'working',error:'',enabled:true,next:'review',editor_check:'polish'},working:true};return state.operation;}
      if(url==='/api/editor-proposals'){state={...state,proposals:data.proposals,expected:'v3'};return state;}
      if(url==='/api/editor-google-plan')return {plan:'a'.repeat(32),target:state.google.url,count:state.proposals.length,mode:'auto',expected:state.expected,proposals:state.proposals};
      if(url==='/api/editor-google-send')return {status:'verified-pending'};
    }return {items:[]};
  });f.loadRunner();await f.run("sRoute('editor','fixture')");
  const nodes=()=>descendants(f.get('studio-page'));
  assert.equal(nodes().find(e=>e.id==='editor-check').value,'polish');
  assert.equal(nodes().some(e=>e.textContent==='Polish writing'),true);
  const form=nodes().find(e=>e.tagName==='form');await form.listeners.submit({preventDefault(){}});
  assert.equal(writes[0].url,'/api/editor-check');assert.equal(writes[0].data.research,'none');
  assert.equal(f.run('studio.screen'),'editor');assert.ok(nodes().some(e=>e.textContent==='Polishing your document'));
  state={...state,working:false,operation:{...state.operation,status:'waiting-for-approval'},findings:[{id:'plain',kind:'edit',before:'delay',after:'wait',reason:'Plainer wording.',evidence:'Editorial judgment',verdict:'editorial'}]};
  await f.run('sPoll()');
  assert.ok(nodes().some(e=>e.textContent==='wait'),'show proposed replacement beside original');
  assert.equal(f.get('actions').children.some(e=>e.textContent==='Approve'),false);
  await f.run("sRoute('gate','fixture','review')");assert.equal(f.run('studio.screen'),'editor','old focused-review links use the workflow');
  const preferred=nodes().find(e=>e.id==='wording-0');preferred.value='pause';preferred.listeners.input();
  await descendants(f.get('actions')).find(e=>e.textContent==='Use this change').listeners.click();
  assert.equal(state.proposals.length,1);assert.equal(state.proposals[0].after,'pause');
  assert.equal(writes.some(r=>r.url==='/api/editor-google-send'),false,'finish preview only reads Google');
  assert.equal(writes.filter(r=>r.url==='/api/editor-google-plan').length,1);
  assert.ok(nodes().some(e=>e.textContent==='Send to the original Google Doc'));
  await nodes().find(e=>e.textContent==='Send feedback to Google').listeners.click();
  assert.equal(writes.find(r=>r.url==='/api/editor-google-send').data.confirmed,true);
  assert.ok(nodes().some(e=>e.textContent==='Feedback sent'));
  assert.equal(nodes().some(e=>e.textContent==='Send feedback to Google'),false,'verified delivery does not offer a duplicate send');
  assert.equal(writes.filter(r=>r.url==='/api/editor-google-plan').length,1,'success does not prepare another write');
  f.run('studio.editorDelivery=null');await f.run("sRoute('editor','fixture','finish')");
  assert.ok(nodes().some(e=>e.textContent==='Feedback sent'),'refresh keeps the verified delivery result');
  // Polish another document starts on the writing desk with a draft, not the old intake.
  await nodes().find(e=>e.textContent==='Polish another document').listeners.click();
  assert.equal(f.run('studio.screen'),'desk-start');assert.equal(f.run('studio.deskStart.have'),'draft');
  await f.run("sRoute('editor','fixture','finish')");
  assert.equal(writes.filter(r=>r.url==='/api/editor-google-plan').length,1);

  f.run("studio.editorDelivery={id:'fixture',expected:'v3',status:'local',message:'Saved locally'}");await f.run("sRoute('editor','fixture','finish')");
  assert.ok(nodes().some(e=>e.textContent==='Send feedback to Google'),'saving locally still permits sending selected feedback');
  assert.equal(nodes().some(e=>e.textContent==='Apply selected edits to local draft'),false);

}

async function reviewInteractions(){
  let state={id:'selection',title:'Selection fixture',content:'Old wording. Other wording.',expected:'v1',google:null,proposals:[],findings:[{id:'one',kind:'edit',before:'Old wording.',after:'New wording.',reason:'Clearer.'},{id:'two',kind:'comment',before:'Other wording.',reason:'Explain this.'}],checks:{},working:false};
  const writes=[];let refuse=true;
  const f=fixture((url,options)=>{if(url.startsWith('/api/manuscript?'))return state;if(url==='/api/editor-proposals'){writes.push(JSON.parse(options.body));if(refuse)return {__http:409,error:'Reload before saving.'};state={...state,expected:'v2',proposals:writes.at(-1).proposals};return state;}return {items:[]};});f.loadRunner();await f.run("sRoute('editor','selection','changes')");
  const nodes=()=>descendants(f.get('studio-page')),next=()=>descendants(f.get('actions')).find(e=>e.className.includes('review-continue')),boxes=()=>nodes().filter(e=>e.type==='checkbox');
  assert.equal(boxes().every(box=>box.checked),true,'default selection is visible');
  assert.equal(next().textContent,'Use all 2 changes');
  await nodes().find(e=>e.textContent==='Clear selection').listeners.click();
  assert.equal(next().disabled,true);assert.ok(nodes().some(e=>e.textContent==='0 of 2 selected'));
  await next().listeners.click();assert.equal(writes.length,0,'clearing the selection never falls back to all changes');
  boxes()[0].checked=true;boxes()[0].listeners.change();
  const wording=nodes().find(e=>e.id==='wording-0');wording.value='Better wording.';wording.listeners.input();
  const manual=nodes().find(e=>e.id==='proposal-reason');manual.value='Keep this unfinished note.';manual.listeners.input();
  await f.run("sRoute('editor','selection','prepare')");await f.run("sRoute('editor','selection','changes')");
  assert.deepEqual(boxes().map(box=>box.checked),[true,false],'step navigation keeps skipped changes');
  assert.equal(nodes().find(e=>e.id==='wording-0').value,'Better wording.');
  assert.equal(nodes().find(e=>e.id==='proposal-reason').value,'Keep this unfinished note.');
  await next().listeners.click();
  assert.equal(writes.length,1);assert.equal(writes[0].proposals.length,1);assert.equal(writes[0].proposals[0].after,'Better wording.');
  assert.equal(nodes().find(e=>e.id==='wording-0').value,'Better wording.','a save conflict keeps the adjusted wording');
  assert.deepEqual(boxes().map(box=>box.checked),[true,false]);
  refuse=false;await next().listeners.click();assert.equal(f.run('studio.stage'),'finish');
  assert.equal(writes.at(-1).proposals[0].id,'one');
  state={...state,expected:'v3',proposals:[],findings:[{id:'fresh',kind:'edit',before:'Old wording.',after:'Fresh wording.',reason:'Fresh pass.'}]};
  await f.run("sRoute('editor','selection','changes')");
  assert.equal(boxes().length,1);assert.equal(nodes().find(e=>e.id==='wording-0').value,'Fresh wording.','a new document version resets old review choices');
  f.run('access.actions.edit=false');await f.run("sRoute('editor','selection','changes')");assert.equal(next().disabled,true);
}

async function editorTransitions(){
  const state={id:'race',title:'Stable title',content:'Saved text.',expected:'v1',google:null,proposals:[],findings:[],checks:{},working:false};
  let pending=false;const reads=[];
  const f=fixture(url=>{if(url.startsWith('/api/manuscript?')){if(!pending)return state;const next=deferred();reads.push(next);return next.promise;}return {items:[]};});f.loadRunner();await f.run("sRoute('editor','race','prepare')");
  const visible=f.get('studio-page').children[0];pending=true;
  const older=f.run("sRoute('editor','race','changes')");
  assert.equal(f.get('studio-page').children[0],visible,'step changes retain the current document while loading');
  assert.equal(f.get('title').textContent,'Stable title');assert.equal(f.get('studio-page').attributes['aria-busy'],'true');
  const latest=f.run("sRoute('editor','race','prepare')");
  reads[1].resolve(state);await latest;reads[0].resolve({...state,title:'Late title'});await older;
  assert.equal(f.get('title').textContent,'Stable title','an older same-document response cannot overwrite the current step');
  assert.equal(f.get('studio-page').attributes['aria-busy'],undefined);
  const plans=[];let sent;
  const google={...state,google:{url:'https://docs.google.com/document/d/fixture/edit'},proposals:[{id:'one',kind:'comment',before:'Saved text.',reason:'Clarify.'}]};
  const g=fixture((url,options)=>{if(url.startsWith('/api/manuscript?'))return google;if(url==='/api/editor-google-plan'){const plan=deferred();plans.push(plan);return plan.promise;}if(url==='/api/editor-google-send'){sent=JSON.parse(options.body);return {status:'verified-comments'};}return {items:[]};});g.loadRunner();
  const first=g.run("sRoute('editor','race','finish')");await new Promise(resolve=>setImmediate(resolve));
  const second=g.run("sEditor('race')");await new Promise(resolve=>setImmediate(resolve));
  plans[1].resolve({plan:'b'.repeat(32),expected:'v1',count:1,mode:'comments'});await second;
  plans[0].resolve({plan:'a'.repeat(32),expected:'v1',count:1,mode:'auto'});await first;
  await descendants(g.get('studio-page')).find(e=>e.textContent==='Send feedback to Google').listeners.click();
  assert.equal(sent.plan,'b'.repeat(32),'a late delivery preview cannot restore an older plan');
}

// A run the manuscript editor's check made accepted its own steps: its About card and what
// Ask for changes says never claim the saved review level, which the check did not apply.
async function editorRunsNameNoLevel(){
  const found={id:'checked',title:'Checked blog',status:'complete',complete:true,next:null,approval:'page',expected:'v1',enabled:false,directory:'/synthetic/articles/checked',seconds:600,engine:'codex',mode:'review',editor_check:'revise',existing:true,review_level:null,decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},publication:null,stages:[{stage:'research-plan',label:'Research plan',path:'derived/blog-research-plan.md',status:'approved'},{stage:'research',label:'Research findings',path:'derived/blog-research.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'approved'},{stage:'review',label:'Review',path:'derived/blog-review.md',status:'approved'}],ahead:{steps_left:0,next_gate:null,next_stop:null}};
  const f=fixture(url=>url.startsWith('/api/run?')?found:{items:[],total:0});f.loadRunner();
  const text=()=>descendants(f.get('studio-page')).map(e=>e.textContent).join('|');
  for(const level of [null,'balanced','step_by_step']){
    f.set('found',{...found,review_level:level});f.run('sRun(found)');
    assert.ok(text().includes('The manuscript editor’s check accepted its own steps · Drafted by Codex.'),'an editor run says its check accepted its steps: '+level);
    assert.ok(!/(Balanced|Step by step|Automatic draft) review/.test(text()),'an editor run names no review level: '+level);
  }
  // Asked to change its draft, the check writes it again and goes on to its review, at any level.
  f.set('found',{...found,review_level:'step_by_step',ahead:{steps_left:2,next_gate:'review',next_stop:'Review'}});
  assert.equal(f.run("sChangedSays(found,'draft')"),'Your changes are noted. The draft is written again and the run goes on to the review, where you see it.');
  assert.equal(f.run("sChangedSays(found,'review')"),'Your changes are noted. The next review comes back for your review.');
}

async function commentCompletionAndFailure(){
  const state={id:'comments',title:'Local comments',content:'Keep this text.',expected:'v1',google:null,proposals:[{id:'one',kind:'comment',before:'Keep this text.',reason:'Explain the audience.'}],findings:[],checks:{},working:false};
  const f=fixture(url=>url==='/api/run-options'?{sources:[]}:state);f.loadRunner();f.run('sDownload=async value=>{window.downloaded=value;}');await f.run("sRoute('editor','comments','finish')");
  const nodes=()=>descendants(f.get('studio-page'));
  assert.equal(nodes().some(e=>e.textContent==='Save 0 edits to my draft'),false);
  await nodes().find(e=>e.textContent==='Download feedback').listeners.click();
  assert.match(f.run('window.downloaded.content'),/Explain the audience/);assert.match(f.run('window.downloaded.content'),/> Keep this text/);
  state.proposals=[];state.operation={status:'failed',error:'A synthetic detailed validation error.',editor_check:'polish',next:'review'};
  await f.run("sRoute('editor','comments','prepare')");
  assert.ok(nodes().some(e=>e.textContent==='This review couldn’t finish'));
  assert.ok(nodes().some(e=>e.textContent==='Try again'));
  assert.equal(nodes().some(e=>e.textContent==='No changes suggested'),false,'failure never reads as a successful clean review');
  assert.equal(nodes().find(e=>e.textContent===state.operation.error).parentElement.tagName,'details','technical diagnostics remain secondary');
  assert.equal(nodes().find(e=>e.textContent==='2. Choose changes').disabled,false,'manual feedback remains available after a failed pass');
  state.findings=[{id:'old',kind:'edit',before:'Keep this text.',after:'Keep the text.',reason:'Earlier pass.'}];state.expected='v2';
  await f.run("sRoute('editor','comments')");
  assert.ok(nodes().some(e=>e.textContent==='This review couldn’t finish'),'a failed latest pass is shown before earlier feedback');
  await f.run("sRoute('editor','comments','changes')");
  assert.ok(nodes().some(e=>e.textContent==='The latest pass failed. These are earlier saved suggestions; no new results were added.'));
  state.operation.editor_check='factual-support';f.run('studio.editorChoices={}');await f.run("sRoute('editor','comments','prepare')");
  assert.equal(nodes().find(e=>e.id==='editor-check').value,'factual-support','reopening a failed pass retains its action instead of switching to polish');
  // Where research is chosen, before the pass starts, the screen says it runs through its
  // steps, research included, without stopping for approval.
  assert.ok(nodes().some(e=>e.id==='editor-research-hint'&&e.textContent==='This pass runs through each of its steps, research included, to its review without stopping for your approval.'),'the research choice says the pass does not stop for approval');
  assert.ok(nodes().some(e=>e.textContent==='Try again'));
  // A check of several steps says which one is under way, and one stopped before its review
  // says so and how to go on, even with earlier feedback saved.
  state.operation={status:'working',error:'',enabled:true,editor_check:'factual-support',next:'research',steps:['research-plan','research','review'],stopped:false};state.working=true;state.expected='v3';
  await f.run("sRoute('editor','comments')");
  assert.ok(nodes().some(e=>e.textContent==='Researching · step 2 of 3. The review follows on its own.'),nodes().map(e=>e.textContent).join('|'));
  state.operation={...state.operation,status:'stopped',enabled:false,stopped:true};state.working=false;state.expected='v4';
  await f.run("sRoute('editor','comments')");
  assert.ok(nodes().some(e=>e.textContent==='This pass was stopped'));
  assert.ok(nodes().some(e=>/stopped before its review, at the research findings\. Nothing more runs/.test(e.textContent||'')));
  assert.ok(nodes().some(e=>e.textContent==='Start again'));
  assert.equal(nodes().some(e=>e.textContent==='This review couldn’t finish'),false,'a stop is not said as a failure');
  // A check found waiting before its review (as 4.20 and 4.21 left some) is said as stopped at
  // that step, never as a blank start, and Start again starts the same check, research and all.
  const sent=[],stuck={...state,expected:'v5',working:false,operation:{status:'waiting-for-approval',error:'',enabled:false,editor_check:'factual-support',next:'research-plan',steps:['research-plan','research','review'],stopped:true,research:'web-allowed'}};
  const g=fixture((url,options)=>{if(url==='/api/editor-check')sent.push(JSON.parse(options.body));return url==='/api/run-options'?{sources:[]}:stuck;});g.loadRunner();g.run('studio.editorChoices={}');await g.run("sRoute('editor','comments','prepare')");
  const shown=()=>descendants(g.get('studio-page'));
  assert.ok(shown().some(e=>e.textContent==='This pass was stopped'),shown().map(e=>e.textContent).join('|'));
  assert.ok(shown().some(e=>/stopped before its review, at the research plan\. Nothing more runs/.test(e.textContent||'')));
  assert.equal(shown().find(e=>e.id==='editor-research').value,'web-allowed','Start again keeps the research the check was started with');
  assert.ok(shown().some(e=>e.textContent==='Start again'));
  await shown().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual([sent[0]?.check,sent[0]?.research],['factual-support','web-allowed'],JSON.stringify(sent));
}

async function pendingEditorSaves(){
  const pending=deferred();let state={id:'typing',title:'Typing fixture',content:'Original.',expected:'v1',google:null,proposals:[],findings:[],checks:{},working:false};
  const f=fixture((url,options)=>{if(url.startsWith('/api/manuscript?'))return state;if(url==='/api/editor-save')return pending.promise;return {items:[]};});f.loadRunner();await f.run("sRoute('editor','typing','prepare')");
  const nodes=()=>descendants(f.get('studio-page')),input=nodes().find(e=>e.attributes['aria-label']==='Manuscript Markdown');
  input.value='Submitted text.';input.listeners.input();const saving=nodes().find(e=>e.textContent==='Save local edits').listeners.click();
  input.value='Submitted text. More typing.';input.listeners.input();
  state={...state,content:'Submitted text.',expected:'v2'};pending.resolve({...state,preservation:{needs_review:false}});await saving;
  assert.equal(nodes().find(e=>e.attributes['aria-label']==='Manuscript Markdown').value,'Submitted text. More typing.','typing during a save is not discarded');
  assert.equal(f.run('studio.editorDraft.baseContent'),'Submitted text.');assert.equal(f.run('studio.editorDraft.expected'),'v2');
  const selected=deferred(),review={...state,id:'leave',content:'Original.',expected:'v1',findings:[{id:'one',kind:'edit',before:'Original.',after:'Revised.',reason:'Clearer.'}]};
  const g=fixture(url=>url.startsWith('/api/manuscript?')?review:url==='/api/editor-proposals'?selected.promise:{items:[]});g.loadRunner();await g.run("sRoute('editor','leave','changes')");
  const page=()=>descendants(g.get('studio-page'));const next=descendants(g.get('actions')).find(e=>e.className.includes('review-continue'));
  const keeping=next.listeners.click();assert.equal(page().find(e=>e.type==='checkbox').disabled,true,'selection is stable during its save');
  assert.equal(page().find(e=>e.id==='wording-0').disabled,true);
  await g.run("sRoute('guides')");selected.resolve(review);await keeping;
  assert.equal(g.run('studio.screen'),'guides','a completed save does not pull the person back after navigation');
}

async function manualEditingJourneys(){
  let state={id:'manual',title:'Manual fixture',content:'Revised text.',baseline:'Original text.',expected:'v1',google:{url:'https://docs.google.com/document/d/fixture/edit'},proposals:[],findings:[],checks:{},working:false};
  const writes=[];const f=fixture((url,options)=>{if(url.startsWith('/api/manuscript?'))return state;if(options?.body){writes.push({url,data:JSON.parse(options.body)});if(url==='/api/editor-proposals'){state={...state,proposals:writes.at(-1).data.proposals,expected:'v2'};return state;}}return {items:[]};});f.loadRunner();await f.run("sRoute('editor','manual','prepare')");
  const nodes=()=>descendants(f.get('studio-page'));
  assert.equal(nodes().find(e=>e.textContent==='3. Finish').disabled,false,'saved manual Google edits can reach delivery preparation');
  await f.run("sRoute('editor','manual','finish')");assert.ok(nodes().some(e=>e.textContent==='Prepare your edits for Google'));
  assert.equal(writes.length,0,'opening manual preparation never sends feedback or starts a model');
  await nodes().find(e=>e.textContent==='Add quoted feedback instead').listeners.click();
  for(const [id,value]of [['proposal-before','Revised text.'],['proposal-after','Better text.'],['proposal-reason','Clearer wording.']]){const input=nodes().find(e=>e.id===id);input.value=value;input.listeners.input();}
  await nodes().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(writes[0].url,'/api/editor-proposals');assert.equal(writes[0].data.proposals[0].after,'Better text.');
  assert.equal(writes.some(write=>write.url==='/api/editor-check'||write.url==='/api/editor-google-send'),false);
}

async function deliveryRecovery(){
  let attempts=0,plans=0;const tokens=[];
  const state={id:'retry',title:'Retry fixture',content:'Old wording.',expected:'v1',google:{url:'https://docs.google.com/document/d/fixture/edit'},proposals:[{id:'one',kind:'edit',before:'Old',after:'New',reason:'Clearer'}],findings:[],checks:{},working:false};
  const f=fixture((url,options)=>{
    if(url.startsWith('/api/manuscript?'))return state;
    if(url==='/api/editor-google-plan'){plans++;return {plan:'b'.repeat(32),expected:'v1',count:1,mode:'auto'};}
    if(url==='/api/editor-google-send'){tokens.push(JSON.parse(options.body).plan);return {status:++attempts===1?'uncertain':'verified-comments'};}
    return {items:[]};
  });f.loadRunner();await f.run("sRoute('editor','retry','finish')");
  const nodes=()=>descendants(f.get('studio-page'));
  await nodes().find(e=>e.textContent==='Send feedback to Google').listeners.click();
  assert.ok(nodes().some(e=>e.textContent==='Check delivery'));assert.equal(plans,1);
  f.run('studio.editorDelivery=null');await f.run("sRoute('editor','retry','finish')");
  assert.ok(nodes().some(e=>e.textContent==='Check delivery'),'uncertain attempt survives refresh');
  await nodes().find(e=>e.textContent==='Check delivery').listeners.click();
  assert.equal(plans,1);assert.deepEqual(tokens,['b'.repeat(32),'b'.repeat(32)]);
  assert.ok(nodes().some(e=>e.textContent==='Feedback sent'));
  state.proposals=[];state.expected='v2';state.operation={editor_check:'polish',next:'review',status:'waiting-for-approval'};
  await f.run("sRoute('editor','retry','changes')");
  assert.ok(nodes().some(e=>e.textContent==='No changes suggested'));
  assert.equal(nodes().some(e=>e.textContent==='Use all 0 changes'),false);
}

async function revisionCompletion(){
  const state={id:'revised',title:'Revised local draft',content:'The revised wording.',expected:'v1',google:null,proposals:[],findings:[],checks:{},working:false,operation:{editor_check:'revise',next:'review',status:'waiting-for-approval'}};
  const f=fixture(()=>state);f.loadRunner();await f.run("sRoute('editor','revised')");
  const nodes=()=>descendants(f.get('studio-page'));
  assert.ok(nodes().some(e=>e.textContent==='Your revised draft'));
  assert.equal(nodes().some(e=>e.textContent==='No wording changes found'),false);
  await nodes().find(e=>e.textContent==='Use revised draft').listeners.click();
  assert.ok(nodes().some(e=>e.textContent==='Download polished document'));
}

async function phase4FileKeep(){
  const calls=[],f=fixture((route,options)=>{const data=options?.body?JSON.parse(options.body):null;calls.push({route,data});return {id:data.id,kept:data.keep};});f.loadRunner();
  f.run("studio.screen='desk-start';studio.options={settings:{defaults:{}},sources:[],styles:[],profiles:[]};held={files:[{id:'one',filename:'one.md',state:'ready',chars:10,kept:false,role:'material'},{id:'two',filename:'two.md',state:'ready',chars:10,kept:true,role:'material'}],keep:false,role:'material'};draw=()=>sPage(sFilesCard(held,sNode('p'),draw,()=>{}));draw()");
  const rows=()=>descendants(f.get('studio-page')).filter(n=>n.tagName==='li'&&n.className.includes('row'));
  for(const [at,where] of [[0,'Just this blog'],[1,'To the team library']])assert.ok(descendants(rows()[at]).some(n=>n.textContent.endsWith(where)),'each row says where its file goes');
  await descendants(rows()[0]).find(n=>n.textContent==='Keep in the team library').listeners.click();
  assert.equal(f.run('held.files[0].kept'),true);assert.equal(f.run('held.files[1].kept'),true);assert.equal(f.run('held.keep'),false);
  await descendants(rows()[1]).find(n=>n.textContent==='Keep it to this blog').listeners.click();
  assert.equal(f.run('held.files[1].kept'),false);
  // Nothing goes to the library until Start or Add: the choice is kept on the page.
  assert.deepEqual(calls,[]);
}

async function phase4ReviewAside(){
  const f=fixture();f.loadRunner();
  const found={id:'aside',title:'A draft',mode:'write',next:'draft',approval:'page',expected:'v1',complete:false,stages:[{stage:'draft',label:'Draft',status:'draft'}]};
  const shown={stage:'draft',label:'Draft',status:'draft',expected:'v1',content:'# Draft',notes:'A real note.',checks:[{label:'2 em dashes',passed:false,detail:['line 3: —']}],previous:null};
  f.set('found',found);f.set('shown',shown);f.run('sGate(found,shown)');
  const aside=()=>descendants(f.get('studio-page')).find(n=>n.tagName==='details'&&n.children.some(c=>c.textContent==='Review notes and checks'));
  assert.equal(aside().open,true);aside().open=false;aside().listeners.toggle();
  f.run('sGate(found,shown)');assert.equal(aside().open,false);
  f.run("sGate({...found,id:'other'},shown)");assert.equal(aside().open,true);
}

async function phase4GoogleHandoff(){
  const requests=[],url='https://docs.google.com/document/d/fixture-doc/edit';
  const found={id:'finished',title:'Finished draft',status:'complete',complete:true,approval:'page',expected:'v1',enabled:true,decisions:[],directory:'/synthetic/articles/finished',mode:'write',stages:[{stage:'draft',label:'Draft',path:'DRAFT.md',status:'approved'}],brief:{goal:'Explain',audience:'Authors'},engine:'codex',seconds:600};
  const f=fixture((route,options)=>{requests.push({route,data:options?.body?JSON.parse(options.body):null});return route==='/api/google-open'?{id:'finished',url,transfer:'one'}:{items:[]};});f.loadRunner();f.set('done',found);f.run("studio.screen='run';studio.id=done.id;sPage(sDoneCard(done))");
  const nodes=()=>descendants(f.get('studio-page')),sheet=()=>descendants(f.get('sheet'));
  await nodes().find(n=>n.textContent==='Open as a Google Doc').listeners.click();
  assert.ok(sheet().some(n=>/private to you. Nothing is shared/.test(n.textContent)));
  assert.equal(requests.length,0);
  await sheet().find(n=>n.textContent==='Cancel').listeners.click();
  assert.equal(requests.length,0);
  await nodes().find(n=>n.textContent==='Open as a Google Doc').listeners.click();
  await sheet().find(n=>n.textContent==='Make the Google Doc').listeners.click();
  assert.equal(requests.filter(r=>r.route==='/api/google-open').length,1);
  assert.equal(requests[0].data.id,'finished');assert.equal(requests[0].data.expected,'v1');assert.equal(requests[0].data.confirmed,true);
  assert.ok(nodes().some(n=>n.textContent==='Open the Google Doc ↗'&&n.href===url));
  assert.equal(nodes().some(n=>n.textContent==='Open as a Google Doc'),false);
  const pending={...found,google:null,google_pending:{url}};
  let attempts=0;
  const retry=fixture((route)=>route==='/api/google-open'?(++attempts===1?{__http:409,error:'The readback needs reconciliation.'}:{id:found.id,url,transfer:'one'}):pending);
  retry.loadRunner();retry.set('done',{...found,google:null});retry.run("studio.screen='run';studio.id=done.id;sPage(sDoneCard(done))");
  const retryNodes=()=>descendants(retry.get('studio-page')),retrySheet=()=>descendants(retry.get('sheet'));
  await retryNodes().find(n=>n.textContent==='Open as a Google Doc').listeners.click();
  await retrySheet().find(n=>n.textContent==='Make the Google Doc').listeners.click();
  assert.ok(retrySheet().some(n=>n.href===url));
  assert.ok(retrySheet().some(n=>n.textContent==='Check the existing Google Doc'));
  await retrySheet().find(n=>n.textContent==='Check the existing Google Doc').listeners.click();
  assert.equal(attempts,2);
  assert.ok(retryNodes().some(n=>n.textContent==='Open the Google Doc ↗'&&n.href===url));
}

async function phase4Starts(){
  const f=fixture(url=>url==='/api/run-options'?{settings:{defaults:{engine:'codex',seconds:600,research:'supplied-only',tone:'',author:''}},sources:[],profiles:[],styles:[],agents:{codex:true}}:{items:[]});
  f.loadRunner();f.run('sHome()');
  const nodes=()=>descendants(f.get('studio-page'));
  for(const title of ['Start writing','Use my outline','Edit a draft','Write a solution brief'])assert.ok(nodes().some(n=>n.textContent===title));
  for(const title of ['Outline only','Revise or review a draft','New blog from my files'])assert.ok(!nodes().some(n=>n.textContent===title),title+' is no longer a way to start');
  // A draft the person brings opens on the writing desk.
  await nodes().find(n=>n.textContent==='Edit a draft').listeners.click();
  assert.equal(f.run('studio.screen'),'desk-start');assert.equal(f.run('studio.deskStart.have'),'draft');
  f.set('done',{id:'done',stages:[{stage:'draft'}],complete:true});
  f.run("sPage(sDoneCard(done))");
  for(const title of ['Pre-publish check','Repurpose'])assert.equal(nodes().find(n=>n.textContent===title).disabled,false);
}

async function taskJourneys(){
  const defaults={engine:'codex',seconds:600,research:'web-allowed',tone:'Clear',author:''};
  const f=fixture((url)=>{
    if(url==='/api/run-options')return {settings:{defaults},sources:[],profiles:[],agents:{codex:true}};
    return {items:[],total:0};
  });f.loadRunner();f.run('sHome()');
  const nodes=()=>descendants(f.get('studio-page'));
  for(const label of ['Start writing','Use my outline','Edit a draft'])assert.ok(nodes().some(e=>e.textContent===label));
  // Setting up voices, styles and the library is on Home, without starting a blog.
  assert.ok(nodes().some(e=>e.textContent==='Set up before you write'),'Home offers setting up before writing');
  for(const label of ['Kinds of post','Team library'])assert.ok(nodes().some(e=>e.className==='pick-card'&&descendants(e).some(d=>d.textContent===label)||e.textContent===label),label);
  await nodes().find(e=>e.textContent==='Edit a draft').listeners.click();
  assert.equal(f.run('studio.screen'),'desk-start');
}
const empty=(total=0)=>({items:[],total});
async function requestOrdering(){
  const f=controlled();
  const board=f.run('load()');assert.equal(f.get('results').attributes['aria-busy'],'true');
  assert.equal(f.get('previous').disabled,true);assert.equal(f.get('next').disabled,true);
  f.run("view='memory'");const memory=f.run('load()');
  assert.equal(f.requests[0].options.signal.aborted,true);
  f.requests[1].resolve(empty());await memory;
  f.requests[0].resolve({items:[{title:'Old blog'}],total:1});await board;
  assert.equal(f.get('heading').textContent,'Team memory');assert.equal(f.get('count').textContent,'0 items');
  assert.equal(f.get('loading').hidden,true);assert.equal(f.get('results').attributes['aria-busy'],'false');
  for(const mode of ['search','stage','page']){
    const g=controlled();const old=g.run('load()');
    if(mode==='search')g.get('query').value='latest search';
    if(mode==='stage')g.get('stage').value='review';
    if(mode==='page')g.run('offset=20');
    const latest=g.run('load()');
    g.requests[1].resolve(empty(40));await latest;
    const count=g.get('count').textContent, page=g.get('page-label').textContent;
    g.requests[0].resolve(empty(5));await old;
    assert.equal(g.get('count').textContent,count);assert.equal(g.get('page-label').textContent,page);
    if(mode==='page')assert.equal(page,'No items on this page');
    if(mode==='search')assert.match(g.requests[1].url,/query=latest\+search/);
    if(mode==='stage')assert.match(g.requests[1].url,/stage=review/);
  }
  // An obsolete failure is silent, even when the transport ignores cancellation.
  const g=controlled();const old=g.run('load()');g.get('query').value='new';const newest=g.run('load()');
  g.requests[1].resolve(empty(2));await newest;
  g.requests[0].reject(new Error('Obsolete failure'));await old;
  assert.equal((g.get('notice').querySelector('.notice-text')||g.get('notice')).textContent,'');assert.equal(g.get('count').textContent,'2 items');
  // Keep the last valid result and restore pagination offset after a current failure.
  const h=controlled();const initial=h.run('load()');h.requests[0].resolve(empty(40));await initial;
  const previous=h.get('results').children[0];h.run('offset=20');const failed=h.run('load()');
  h.requests[1].resolve({__http:503,error:'Current failure'});await assert.rejects(failed,/Current failure/);
  assert.equal(h.get('results').children[0],previous);assert.equal(h.run('offset'),0);
  assert.equal(h.get('next').disabled,false);assert.equal(h.get('loading').hidden,true);
  h.run("view='memory'");const missing=h.run('load()');h.requests[2].reject(new Error('socket hang up'));
  await assert.rejects(missing,/Blog Studio’s page is not answering/);assert.equal(h.get('results').children[0],previous);
  assert.equal(h.get('next').disabled,true);
}
async function searchRecoveryAndHiddenPolling(){
  for(const screen of ['board','library','inbox','memory']){
    const requests=[],f=fixture((url)=>{requests.push(url);return {items:[],total:0};});
    f.set('screen',screen);f.run('view=screen;offset=20');f.get('query').value='missing';
    if(screen==='board')f.get('stage').value='review';
    if(screen==='library')for(const id of ['library-status','library-collection','library-role','library-kind','library-author'])f.get(id).value='selected';
    await f.run('load()');
    assert.equal(f.get('results').children[0].children[0].textContent,'No matching items');
    assert.equal(f.get('page-label').textContent,'No matches');
    const clear=descendants(f.get('results')).find(n=>n.textContent==='Clear search and filters');
    await clear.listeners.click();
    const last=new URL(requests.filter(url=>url.startsWith('/api/'+screen+'?')).at(-1),'http://fixture');
    assert.deepEqual([...last.searchParams], [['query',''],['limit','20'],['offset','0']]);
    assert.equal(f.get('query').focused,true);
    assert.notEqual(f.get('results').children[0].children[0].textContent,'No matching items');
  }
  const reads=[],f=fixture(url=>{reads.push(url);return {items:[],deleted:[]};});f.loadRunner();
  f.run("studio.screen='home';studio.listing=[];studio.deleted=[];document.hidden=true");
  for(let i=0;i<5;i++)await f.run('sPoll()');
  assert.deepEqual(reads,[],'Hidden interval ticks perform no reads');
  f.run('document.hidden=false');await f.run('sVisibilityChanged()');
  assert.deepEqual(reads,['/api/runs'],'Returning to the tab catches up immediately');
  f.run("studio.screen='desk';document.hidden=true;let shared=0;sDeskShare=()=>{shared++}");
  await f.run('sVisibilityChanged()');assert.equal(f.run('shared'),1,'Hiding the desk still shares pending writes');
}
async function curationConflict(){
  let reads=0;const writes=[];
  const f=fixture((url,options)=>{
    if(url.startsWith('/api/source?')){reads++;return {id:'source',location:'local',expected:reads===1?'old-token':'new-token',record:{library:{curation:'active',topics:reads===1?['old']:['new saved'],products:[]},note:'Saved note'},excerpt:'Reference text'};}
    if(url==='/api/curate'){
      writes.push(JSON.parse(options.body));
      return writes.length===1?{__http:409,code:'source-conflict',error:'This reference changed.'}:{receipts:[{label:'Curation',message:'Saved locally.'}]};
    }
    return empty();
  });
  f.set('item',{id:'source',location:'local',title:'Reference'});await f.run('curate(item)');
  const form=descendants(f.get('detail-content')).find(e=>e.tagName==='form');
  const fields=Object.fromEntries(descendants(form).filter(e=>e.name).map(e=>[e.name,e]));
  fields.curation.value='active';fields.topics.value='My proposed topic';fields.products.value='';fields.note.value='My proposed note';
  const save=form.querySelector('[type=submit]');
  await form.listeners.submit({preventDefault(){}});
  assert.equal(writes[0].expected,'old-token');assert.equal(save.disabled,true);
  assert.equal(fields.note.value,'My proposed note');assert.equal(f.get('detail-dialog').open,true);
  assert.equal(f.get('detail-dialog').querySelector('.dialog-notice').textContent,'This reference changed.');
  const conflict=descendants(f.get('detail-content')).find(e=>e.className==='curation-conflict');
  const reload=descendants(conflict).find(e=>e.tagName==='button'&&e.textContent==='Reload and compare');
  await reload.listeners.click();
  assert.equal(writes.length,1);assert.equal(save.disabled,true);assert.equal(fields.topics.value,'My proposed topic');
  assert.ok(descendants(conflict).some(e=>e.textContent.includes('new saved')));
  const keep=descendants(conflict).find(e=>e.tagName==='button'&&e.textContent==='Keep my proposal for resubmission');
  await keep.listeners.click();assert.equal(save.disabled,false);assert.equal(writes.length,1);
  await form.listeners.submit({preventDefault(){}});
  assert.equal(writes.length,2);assert.equal(writes[1].expected,'new-token');
  assert.equal(writes[1].note,'My proposed note');assert.equal(f.get('detail-dialog').open,false);
}
// Issue #564: Blog Studio's page asks only for what it shows. A fresh load reads its
// capabilities and the board once and leaves the hidden editorial screen unbuilt; the lists are
// read every 15 s while nothing works, every 3 s while a blog does, never while the page is
// hidden and once at once on its return; every follow loop waits while hidden and outlives a
// failed read; an unchanged intake is not sent again; a poll keeps the person's focus.
async function frontendRequests564(){
  const settle=async(n=40)=>{for(let i=0;i<n;i++)await new Promise(r=>setImmediate(r));};
  const capabilities={status:'local-only',message:'Local only',actions:{edit:true,memory:false,refresh:false}};
  // 1. A fresh page load: app.js's start and runner.js's sStart, as the page's last lines run them.
  {
    const requests=[],settings={configured:true,defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},features:{}};
    const f=fixture(url=>{requests.push(url);
      if(url==='/api/capabilities')return capabilities;
      if(url==='/api/run-settings')return settings;
      if(url==='/api/runs')return {items:[],deleted:[]};
      if(url==='/api/run-options')return {settings:{defaults:settings.defaults,research_sites:[]},sources:[],profiles:[],styles:[],agents:{codex:true}};
      if(url==='/api/team')return {};
      return {items:[],total:0};});
    f.loadRunner();f.get('editorial-screen').hidden=true;
    await f.run('Promise.all([capabilitiesOnce().then(appStart),sStart()])');await settle();
    assert.equal(f.run('studio.screen'),'home');
    const count=route=>requests.filter(url=>url===route||url.startsWith(route+'?')).length;
    assert.equal(count('/api/capabilities'),1,'one capabilities read serves both starts');
    assert.equal(count('/api/board'),1,'one board read: Home’s');
    assert.equal(count('/api/receipts'),1,'the sharing status, shown on every screen, is still read');
    assert.equal(f.get('results').children.length,0,'the hidden editorial screen is not built');
    await f.run("sLegacy('board')");
    assert.equal(f.get('editorial-screen').hidden,false);assert.equal(count('/api/board'),2,'shown, it reads its own board');
    assert.ok(f.get('results').children.length>0,'and draws it');
    const app=fs.readFileSync('skills/blog-studio/assets/management/app.js','utf8'),runner=fs.readFileSync('skills/blog-studio/assets/management/runner.js','utf8');
    assert.match(app.slice(app.lastIndexOf('\n',app.length-2)),/capabilitiesOnce\(\)\.then\(appStart\)/,'the page starts with the shared read');
    const tail=runner.split('// Keep initialization below this marker')[1];
    assert.match(tail,/\nsPollSchedule\(\);/);assert.doesNotMatch(runner,/setInterval\(sPoll/,'no fixed 3 s interval');
  }
  // 2. The lists' clock.
  {
    const reads=[],timers=[];let rows=[];
    const f=fixture(url=>{reads.push(url);return url==='/api/runs'?{items:rows,deleted:[]}:{items:[],total:0};});f.loadRunner();
    f.set('setTimeout',(fn,wait)=>{timers.push({fn,wait});return timers.length;});f.set('clearTimeout',id=>{if(id&&timers[id-1])timers[id-1].cancelled=true;});
    f.set('now',1000000);f.run('Date.now=()=>now');
    const pending=()=>timers.filter(t=>!t.done&&!t.cancelled);
    const tick=async()=>{const timer=pending()[0];assert.ok(timer,'a read is scheduled');timer.done=true;f.set('now',f.run('now')+timer.wait);await timer.fn();};
    f.run("studio.screen='home';studio.listing=[];studio.deleted=[];studio.pollLast=now;sPollSchedule()");
    const at=[];for(let n=0;n<10;n++){const before=reads.length;await tick();if(reads.length>before)at.push(f.run('now')-1000000);}
    assert.deepEqual(at,[15000,30000],'with nothing working, the lists are read every 15 s');
    rows=[{id:'w',title:'Working blog',status:'working'}];f.run('studio.listing='+JSON.stringify(rows));
    reads.length=0;for(let n=0;n<3;n++)await tick();
    assert.deepEqual(reads,['/api/runs','/api/runs','/api/runs'],'while a blog works, every 3 s');
    f.run('document.hidden=true');reads.length=0;await tick();
    assert.deepEqual(reads,[],'hidden, nothing is read');assert.equal(pending().length,0,'and the clock stops');
    f.run('document.hidden=false');await f.run('sVisibilityChanged()');
    assert.deepEqual(reads,['/api/runs'],'shown again, one read at once');assert.equal(pending().length,1,'and the clock goes again');
    rows=[];f.run('studio.listing=[]');reads.length=0;await tick();
    assert.deepEqual(reads,[],'idle again, 3 s is too soon');
    await f.run("api('run-start',{id:'w'})");reads.length=0;await tick();
    assert.deepEqual(reads,['/api/runs'],'an action that may start work brings the next read within 3 s');
    assert.ok(!f.run('studio.pollFailures'),'no read failed');
  }
  // 3. Every follow loop: nothing while the page is hidden, one read once it is shown, and a
  // failed read asked again after a longer wait, the next answer bringing the usual wait back.
  const loop=async(name,{route,answer,start,base,after=()=>{}})=>{
    const asked=[],timers=[];let fail=0;
    const f=fixture(url=>{if(url.startsWith(route)){asked.push(url);if(fail>0){fail--;throw new Error('socket hang up');}return answer();}return {items:[],total:0};});
    f.loadRunner();f.set('setTimeout',(fn,wait)=>{timers.push({fn,wait});return timers.length;});
    f.run("globalThis.heard=[];document.addEventListener=(type,fn)=>{if(type==='visibilitychange')heard.push(fn);};document.removeEventListener=(type,fn)=>{heard=heard.filter(x=>x!==fn);}");
    await f.run(start);await settle();
    const first=asked.length,next=()=>{const timer=timers.shift();assert.ok(timer,name+': a next read is scheduled');return timer;};
    f.run('document.hidden=true');
    let timer=next();const running=timer.fn();await settle();
    assert.equal(asked.length,first,name+' asks nothing while the page is hidden');
    f.run('document.hidden=false;for(const fn of [...heard])fn()');await running;await settle();
    assert.equal(asked.length,first+1,name+' asks once the page is shown again');
    fail=1;timer=next();assert.equal(timer.wait,base,name+': the usual wait');await timer.fn();await settle();
    assert.equal(asked.length,first+2);
    timer=next();assert.ok(timer.wait>base,name+' asks again after a failed read, later: '+timer.wait);await timer.fn();await settle();
    assert.equal(asked.length,first+3,name+' outlives a failed read');
    after(f,timers);
  };
  await loop('New blog’s angles',{route:'/api/desk-angles?',answer:()=>({operation:'op',busy:true,activity:[]}),base:3000,
    start:"studio.screen='home';studio.deskStart={angleOp:'op'};sDeskAnglesShown(studio.deskStart,{operation:'op',busy:true,activity:[]})",
    after:f=>assert.equal(f.run('studio.deskStart.anglesProblem')||'','','a failed read is not said as the end')});
  await loop('Find where a page gets its text',{route:'/api/published-find-text?',answer:()=>({id:'x',status:'working',busy:true,activity:[]}),base:3000,
    start:"globalThis.find={view:{id:'x',status:'working',busy:true,activity:[]},assistant:'Codex'};sFindText(find,{current:()=>true,found:async()=>{}})",
    after:(f,timers)=>assert.equal(timers[0].wait,3000,'an answer brings the usual wait back')});
  await loop('Repurpose',{route:'/api/tool-job?',answer:()=>({id:'j',status:'working'}),base:3000,
    start:"globalThis.p={job:{id:'j',status:'working'}};studio.screen='desk';studio.desk={finish:{tool:'other',publish:p}};sDeskRepurposeFollow(studio.desk,p)"});
  await loop('GEO report',{route:'/api/geo-report?',answer:()=>({id:'g',status:'working',activity:[]}),base:3000,
    start:"studio.screen='geo-report';studio.geoReport={id:'g',view:{status:'working'}};sGeoWatch(studio.geoReport,studio.turn)"});
  await loop('Voices for every author',{route:'/api/tool-job?',answer:()=>({id:'j',status:'queued'}),base:2000,
    start:"studio.voiceBatch={operation:'o',jobs:[{author:'Ann Example',samples:1,job:{id:'j',status:'queued'}}],failed:[]};sVoicesBatch()"});
  await loop('A background import',{route:'/api/tool-job?',answer:()=>({id:'j',status:'working',label:'Reading',progress:'Reading…'}),base:1000,
    start:"globalThis.done=apiJob({id:'j',status:'working',label:'Reading',progress:'Reading…'});null"});
  // 4. An unchanged intake is not sent again, however often New blog is drawn or touched.
  {
    const t=deskStartFixture();
    t.f.run("globalThis.sent=[];{const intake=sBlogIntake(),ask=intake.request;intake.request=async body=>{sent.push(JSON.parse(JSON.stringify(body)));return ask(body);};}");
    await t.f.run('sDeskBegin()');await settle();
    const saves=()=>JSON.parse(t.f.run('JSON.stringify(sent)')).filter(body=>body.action==='save');
    assert.equal(saves().length,1,'the new form is saved once');
    for(let n=0;n<3;n++){await t.f.run('sDeskStart()');await settle();}
    const form=t.nodes().find(n=>n.tagName==='form');
    for(let n=0;n<3;n++){form.listeners.change();form.listeners.click({target:{closest:()=>true}});await t.tick();await settle();}
    assert.equal(saves().length,1,'drawn again and toggled with nothing changed, nothing is sent');
    await t.f.run("Object.assign(studio.deskStart,{file:{name:'draft.md',size:5,arrayBuffer:async()=>new TextEncoder().encode('Hello').buffer}})");await t.f.run('sDeskKeep(studio.deskStart)');
    for(let n=0;n<3;n++){await t.f.run('sDeskStart()');await settle();}
    assert.deepEqual(saves().slice(1).map(body=>Object.keys(body.patch)),[['fileData']],'a file goes once, and only it');
    t.f.run("studio.deskStart.title='A new title'");await t.f.run('sDeskKeep(studio.deskStart)');
    assert.deepEqual(saves().slice(2).map(body=>body.patch),[{title:'A new title'}],'a change sends only what changed');
  }
  // 5. A desk poll keeps the focus: the band and the aside are left as they are when nothing in
  // them changed, and when one did, the same control in the new one takes the focus.
  {
    const t=deskStartFixture(url=>url.startsWith('/api/desk?')?deskView():null),f=t.f;
    f.run("StudioShell.arc=(state,label)=>{const n=document.createElement('div');n.className='arc';n.textContent=label+' '+state.at;return n;};StudioShell.move=m=>{const n=document.createElement('div');n.className='move-card';const b=document.createElement('button');b.textContent=m.title||'';n.append(b);return n;};StudioShell.pulse=s=>{const n=document.createElement('span');n.textContent=s;return n;}");
    await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
    const bench=f.run('studio.desk.bench'),aside=f.run('studio.desk.aside');
    assert.ok(bench&&bench.parentNode,'the band shows');
    const add=descendants(aside).find(n=>n.textContent==='Add a source');f.set('focused',add);f.run('document.activeElement=focused');
    f.run('sDeskRefresh(studio.desk,studio.desk.view)');
    assert.equal(f.run('studio.desk.aside'),aside,'an unchanged aside is not drawn again');assert.equal(f.run('studio.desk.bench'),bench,'nor the band');
    assert.ok(aside.contains(add)&&aside.parentNode,'the focused button stays where it was');
    const move=descendants(bench).find(n=>n.tagName==='button');f.set('focused',move);f.run('document.activeElement=focused');
    f.run("{const held=studio.desk,before=held.view;held.view={...before,gaps:['A synthetic gap']};sDeskRefresh(held,before);}");
    assert.equal(f.run('studio.desk.bench'),bench,'a change elsewhere leaves the band alone');
    const shown=f.run('studio.desk.aside');assert.notEqual(shown,aside,'a changed aside is drawn again');
    f.set('focused',descendants(shown).find(n=>n.textContent==='Add a source'));f.run('document.activeElement=focused');
    f.run("{const held=studio.desk,before=held.view;held.view={...before,gaps:['A second synthetic gap']};sDeskRefresh(held,before);}");
    const fresh=f.run('studio.desk.aside');assert.notEqual(fresh,shown);
    assert.equal(descendants(fresh).find(n=>n.textContent==='Add a source').focused,true,'and its Add a source takes the focus');
    f.set('focused',move);f.run('document.activeElement=focused');
    f.run("{const held=studio.desk,before=held.view;held.view={...before,finished:{applied:1,left:[]}};sDeskRefresh(held,before);}");
    assert.equal(f.run('studio.desk.bench'),bench,'accepting a fix does not mark the blog published');
    f.run("{const held=studio.desk,before=held.view;held.view={...before,publication:'https://example.org/post'};sDeskRefresh(held,before);}");
    const band=f.run('studio.desk.bench');assert.notEqual(band,bench,'a changed band is drawn again');
    assert.ok(descendants(band).some(n=>n.textContent==='Published'));
    assert.equal(descendants(band).find(n=>n.tagName==='button').focused,true,'its move takes the focus');
  }
  // 6. Review mode draws one set of activity lines: in the check's status box while it runs,
  // on the page once it ends.
  {
    let view=reviewView();
    const t=deskStartFixture(url=>{
      if(url==='/api/desk-create'){view={...reviewView(),working:{id:'c1',kind:'finish-copyedit',status:'queued',busy:true,part:'finishing',action:'copyedit'},jobs:[{id:'c1',kind:'finish-copyedit',status:'queued',busy:true}],first_pass_problem:null};return view;}
      if(url.startsWith('/api/desk?'))return view;
      if(url.startsWith('/api/desk-images'))return {id:'review-blog',images:[]};
      return null;});
    t.f.run(fs.readFileSync('skills/blog-studio/assets/management/activity.js','utf8'));
    await t.replacing("sDeskBegin({have:'draft'})");t.type('desk-manuscript','# A synthetic agentic post\n\nA workflow coordinate agents.');await t.submit();
    assert.equal(t.f.run('studio.desk.mode'),'review');
    const holders=()=>t.nodes().filter(n=>n.className==='activity-holder'),box=()=>t.nodes().find(n=>/(^| )review-status( |$)/.test(n.className));
    assert.equal(holders().length,1,'one set of activity lines while the check runs');assert.ok(box().contains(holders()[0]),'in its status box');
    t.f.run("{const held=studio.desk,before=held.view;held.view={...before,working:null,jobs:[]};sDeskRefresh(held,before);}");
    assert.equal(box(),undefined);assert.equal(holders().length,1,'one set once it ends, on the page');
    t.f.run("{const held=studio.desk,before=held.view;held.view={...before,working:{id:'c2',kind:'finish-copyedit',status:'queued',busy:true,part:'finishing',action:'copyedit'}};sDeskRefresh(held,before);}");
    assert.equal(holders().length,1,'and one again in the status box of the next check');assert.ok(box().contains(holders()[0]));
  }
}
// A question left unanswered (a promise that never settles) would let Node end quietly with
// nothing failed: the check has to reach its end.
let finished=false;
check().then(()=>{finished=true;}).catch(e=>{console.error(e);process.exitCode=1;});
process.on('exit',()=>{if(!finished&&!process.exitCode){console.error('The check stopped before its end: something it awaited never settled.');process.exitCode=1;}});

async function capabilityAndMemory(){
  const f=fixture(()=>({status:'read-only',message:'Read-only Hub access.',actions:{edit:false,memory:false,refresh:true}}));
  await f.run('loadCapabilities()');
  // Each view's primary action sits in the toolbar and follows the access.
  assert.equal(f.get('actions').children.find(e=>e.textContent==='New blog').disabled,true,'New blog follows edit access');
  f.run("view='memory';legacyToolbar()");assert.equal(f.get('actions').children.find(e=>e.textContent==='Add memory').disabled,true);
  f.run("view='library';legacyToolbar()");assert.deepEqual(f.get('actions').children.map(e=>[e.textContent,e.disabled]),[['Add to library',true]]);
  assert.deepEqual(f.get('view-actions').children.map(e=>[e.textContent,e.disabled]),[],'Create voices for every author waits behind the voice switch');
  f.run('globalThis.sVoicesOn=()=>true');f.run("legacyToolbar()");
  assert.deepEqual(f.get('view-actions').children.map(e=>[e.textContent,e.disabled]),[['Create voices for every author',true]],'a secondary action sits under the lede');
  f.run('delete globalThis.sVoicesOn');
  f.run("view='board'");
  assert.equal(f.get('refresh-hub').disabled,false);assert.match(f.get('access-status').textContent,/Read-only/);
  for(const kind of ['note','context','rule','decision','collection','lesson']){
    const editable=['note','context','rule'].includes(kind);
    const m=fixture(()=>({record:{item:'memory',revision:'revision',kind:editable?kind:kind==='decision'?kind:'context',title:kind,scope:{level:'team',key:''}},body:'Saved body',editable,read_only_reason:editable?'':kind+' is read-only',continuation:'Inspect memory fixture'}));
    const submit=new Element('button');submit.type='submit';m.get('memory-form').append(submit);
    m.run('access.actions.memory=true');m.set('item',{item:'memory',revision:'revision'});
    await m.run('editMemory(item)');
    if(editable){assert.equal(m.get('memory-kind').value,kind);assert.equal(m.get('memory-dialog').open,true);}
    else {assert.equal(m.get('detail-dialog').open,true);assert.equal(descendants(m.get('detail-content')).some(e=>e.type==='submit'),false);assert.ok(descendants(m.get('detail-content')).some(e=>e.textContent===kind+' is read-only'));}
  }
}

async function articleDisclosure(){
  const data={title:'Gateway guide',location:'local',expected:'guard',record:{editorial:{},stop_point:'draft'},assets:{},sources:[],history:[],view:{id:'article-id',location:'local',stage:'draft',stop_point:'draft',stop_reached:true,blocker:'',reviews:[{check:'proofread',status:'stale',detail:'Inputs changed.'}],next_action:{label:'Inspect saved draft in chat',command:'Continue blog article-id. Keep the requested stopping point (draft).'},google:null,google_observation:'No saved Google link.',preview:{kind:'draft',text:'A bounded manuscript preview.',truncated:false}}};
  const f=fixture(url=>url.startsWith('/api/finding')?{article:data,finding:{kind:'proofread',status:'stale',action:'Inspect it.',finding:{message:'Saved finding.'}},evidence:[{name:'Specification',quote:'Exact passage.'}],command:'Continue blog article-id. Show finding fixture.'}:data);
  f.set('item',{id:'article-id',location:'local'});await f.run('showBlog(item)');
  const content=f.get('detail-content');
  assert.ok(descendants(content).some(e=>e.textContent==='A bounded manuscript preview.'));
  const details=descendants(content).filter(e=>e.tagName==='details');
  assert.ok(details.some(e=>e.children[0].textContent==='Editorial details'));
  assert.ok(details.some(e=>e.children[0].textContent==='Reviews and freshness'));
  assert.ok(details.every(e=>!e.open));
  const field=descendants(content).find(e=>e.tagName==='textarea'&&e.readOnly);
  assert.match(field.value,/article-id/);
  const copy=descendants(content).find(e=>e.textContent==='Copy request');await copy.listeners.click();
  assert.equal(field.selected,true);assert.equal(field.focused,true);
  f.run('access.actions.edit=false');await f.run('showBlog(item)');
  assert.equal(descendants(content).some(e=>e.type==='submit'),false);
  f.set('item',{id:'article-id',location:'local',key:'fixture'});await f.run('showFinding(item)');
  assert.ok(descendants(content).some(e=>e.textContent==='Saved finding.'));
  assert.ok(descendants(content).some(e=>e.textContent==='Exact passage.'));
  for(const name of ['board','inbox','library','memory']){
    const item={id:'blog',item:'memory',title:'A long title',location:'local',author:'Avery',stage:'draft',owner:'Morgan',kind:'proofread',key:'finding',action:'Inspect',status:'stale',library:{curation:'active'},scope:{level:'team',key:''}};
    f.set('state',{view:name,offset:0});f.set('result',{items:[item],total:1});f.run('render(state,result)');
    const cells=descendants(f.get('results')).filter(e=>e.tagName==='td');
    // A library row is a card on a phone: its title and action go unlabelled, the rest say what they are.
    if(name==='library'){assert.equal(cells.length,5);assert.deepEqual(cells.map(e=>e.attributes['data-label']),['','Author','Role','Status','']);}
    else {assert.equal(cells.length,4);assert.ok(cells.every(e=>e.attributes['data-label']));}
  }
}

async function historicalImport(){
  const preview={preview:'a'.repeat(32),expected:'initial',collection:'Past posts',type:'folder',candidates:26,completed:0,remaining:26,counts:{},excluded:[],posts:Array.from({length:26},(_,i)=>({key:String(i),title:i===0?'A retained <post>':'Post '+i,status:'pending'})),selected:[],failures:[]};
  const writes=[];
  const f=fixture((url,options)=>{
    if(url==='/api/library-preview'&&options.method==='POST'){writes.push([url,JSON.parse(options.body)]);return preview;}
    if(url==='/api/library-import'){writes.push([url,JSON.parse(options.body)]);return {...preview,expected:'next',completed:25,remaining:1,posts:preview.posts.map((p,i)=>({...p,status:i<25?'imported':'pending'})),selected:preview.posts.map(p=>p.key),counts:{imported:25},sharing_message:'Saved locally.'};}
    return empty();
  });
  for(const type of ['folder','archive','feed','export','sitemap','urls','collection']){
    f.get('import-type').value=type;f.run('importFields()');
    assert.equal(f.get('import-folder-field').hidden,type!=='folder');
    assert.equal(f.get('import-export-field').hidden,type!=='export');
    assert.equal(f.get('import-collection-field').hidden,type!=='collection');
    assert.equal(f.get('import-scope-field').hidden,!['archive','feed','sitemap','urls'].includes(type));
  }
  f.get('import-type').value='folder';f.get('import-name').value='Past posts';
  f.get('import-folder').files=[{name:'one.md',webkitRelativePath:'Posts/one.md',size:5,arrayBuffer:async()=>new TextEncoder().encode('text.').buffer}];
  await f.run('previewImport()');
  assert.equal(writes.length,1);assert.equal(writes[0][0],'/api/library-preview');
  assert.equal(writes[0][1].files[0].path,'Posts/one.md');
  assert.equal(Buffer.from(writes[0][1].files[0].content,'base64').toString(),'text.');
  assert.equal(f.get('import-form').hidden,true);
  assert.equal(f.get('import-new').hidden,false);
  assert.equal(f.get('import-save').textContent,'Import selected 0 posts');
  assert.equal(f.get('import-save').disabled,true);
  assert.equal(f.run('importChecks.size'),26);
  f.run("importChecks.get('21').checked=true;importSelectionControls()");
  assert.equal(f.get('import-save').textContent,'Import selected 1 posts');
  f.run('for(const check of importChecks.values())check.checked=true;importSelectionControls()');
  assert.equal(f.get('import-save').textContent,'Import selected 25 posts');
  assert.ok(descendants(f.get('import-preview')).some(e=>e.textContent==='A retained <post>'));
  await f.run('saveImport()');
  assert.equal(writes.length,2);assert.equal(writes[1][1].confirm,true);assert.equal(writes[1][1].expected,'initial');
  assert.deepEqual(writes[1][1].selected,preview.posts.map(p=>p.key));
  assert.equal(f.get('import-save').textContent,'Import selected 1 posts');
  assert.equal(f.run("importChecks.get('0').disabled"),true);
  assert.equal(f.run("importChecks.get('25').checked"),true);
  f.get('import-folder').files=[];await f.run('previewImport()');
  assert.equal(writes.length,2);assert.equal(f.get('import-save').hidden,true);
  f.run('access.actions.edit=false');await f.run('saveImport()');assert.equal(writes.length,2);
}

const text=node=>descendants(node).map(e=>e.textContent).join(' | ');

async function diffOnlyForms(){
  // Editorial form: a stale "ready" blog. Changing only the owner must not carry the stage.
  const writes=[];
  const article=(editorial,view={})=>({title:'Ready blog',location:'local',expected:'guard',record:{editorial,stop_point:'draft'},assets:{},sources:[],history:[],
    view:{stage:'review',decision_stale:true,stop_point:'draft',stop_reached:false,blocker:'Changed after the decision.',reviews:[],next_action:{label:'l',command:'c'},google:null,google_observation:'',preview:{kind:'draft',text:'t',truncated:false},...view}});
  let saved=article({stage:'ready',owner:'Morgan'});
  const f=fixture((url,options)=>{
    if(url==='/api/schedule'){writes.push(JSON.parse(options.body));return {receipts:[]};}
    if(url.startsWith('/api/article'))return saved;
    if(url==='/api/memory'){writes.push(JSON.parse(options.body));return {receipts:[]};}
    if(url.startsWith('/api/memory-detail'))return {record:{item:'memory',revision:'revision',kind:'note',title:'Saved title',scope:{level:'team',key:''}},body:'Saved body',editable:true,truncated:true};
    return empty();
  });
  const open=async()=>{f.set('item',{id:'blog',location:'local'});await f.run('showBlog(item)');
    const form=descendants(f.get('detail-content')).find(e=>e.tagName==='form');
    const named=Object.fromEntries(descendants(form).filter(e=>e.name).map(e=>[e.name,e]));
    const box=descendants(form).find(e=>e.type==='checkbox');
    return {form,named,box,row:box.parent,submit:()=>form.listeners.submit({preventDefault(){}})};};
  let ui=await open();
  assert.equal(ui.named.stage.value,'ready');assert.equal(ui.row.hidden,false);assert.match(ui.row.children[1].textContent,/again for the current saved draft/);
  assert.doesNotMatch(ui.row.children[1].textContent,/Document Library/,'a blog that is not on the desk is not kept');
  // A desk blog with a written draft is said to be kept; an empty draft, never kept, is not.
  saved=article({stage:'ready',owner:'Morgan'},{on_desk:true});ui=await open();
  assert.match(ui.row.children[1].textContent,/It is kept in the Document Library on this computer, for any studio\.$/);
  saved=article({stage:'ready',owner:'Morgan'},{on_desk:true,preview:{kind:'draft',text:'  ',truncated:false}});ui=await open();
  assert.doesNotMatch(ui.row.children[1].textContent,/Document Library/,'an empty draft is not promised');
  saved=article({stage:'ready',owner:'Morgan'});ui=await open();
  ui.named.owner.value='Jordan';await ui.submit();
  assert.deepEqual(writes.pop(),{id:'blog',expected:'guard',owner:'Jordan'});
  // Renewing the stale decision takes the explicit checkbox.
  ui=await open();ui.box.checked=true;await ui.submit();
  assert.deepEqual(writes.pop(),{id:'blog',expected:'guard',stage:'ready',confirm_stage:true});
  // Nothing changed: nothing is posted.
  ui=await open();await ui.submit();assert.equal(writes.length,0);
  assert.equal(f.get('detail-dialog').querySelector('.dialog-notice').textContent,'No changes to save.');
  // No recorded stage: the select follows writing progress and an owner edit does not pin a stage.
  saved=article({},{stage:'idea',decision_stale:false});ui=await open();
  assert.equal(ui.named.stage.value,'');assert.equal(ui.row.hidden,true);
  assert.match(ui.named.stage.children[0].textContent,/Follow writing progress \(now: idea\)/);
  ui.named.owner.value='Morgan';await ui.submit();
  assert.deepEqual(writes.pop(),{id:'blog',expected:'guard',owner:'Morgan'});
  // Choosing ready without the confirmation is refused in the page; with it, the decision is explicit.
  ui=await open();ui.named.stage.value='ready';ui.named.stage.listeners.change();assert.equal(ui.row.hidden,false);
  await ui.submit();assert.equal(writes.length,0);
  assert.match(f.get('detail-dialog').querySelector('.dialog-notice').textContent,/Check the box to record/);
  ui.box.checked=true;await ui.submit();
  assert.deepEqual(writes.pop(),{id:'blog',expected:'guard',stage:'ready',confirm_stage:true});
  // An ordinary stage needs no confirmation.
  ui=await open();ui.named.stage.value='review';ui.named.stage.listeners.change();assert.equal(ui.row.hidden,true);await ui.submit();
  assert.deepEqual(writes.pop(),{id:'blog',expected:'guard',stage:'review'});

  // Curation form: a note-only edit posts the note and nothing else.
  const curations=[];
  const c=fixture((url,options)=>{
    if(url.startsWith('/api/source?'))return {id:'source',location:'local',expected:'token',record:{status:'ready',analysis:{status:'needs-analysis'},library:{curation:'active',topics:[],products:[]},note:'Saved note'},excerpt:'Reference text',limitation:'x'};
    if(url==='/api/curate'){curations.push(JSON.parse(options.body));return {receipts:[]};}
    return empty();
  });
  c.run(fs.readFileSync('skills/blog-studio/assets/management/drafting.js','utf8'));
  c.set('item',{id:'source',location:'local',title:'Reference'});await c.run('curate(item)');
  let form=descendants(c.get('detail-content')).find(e=>e.tagName==='form');
  let fields=Object.fromEntries(descendants(form).filter(e=>e.name).map(e=>[e.name,e]));
  fields.curation.value='active';
  await form.listeners.submit({preventDefault(){}});assert.equal(curations.length,0);
  assert.equal(c.get('detail-dialog').querySelector('.dialog-notice').textContent,'No changes to save.');
  fields.note.value='Reviewed by Morgan.';await form.listeners.submit({preventDefault(){}});
  assert.deepEqual(curations.pop(),{id:'source',location:'local',expected:'token',note:'Reviewed by Morgan.'});
  await c.run('curate(item)');
  form=descendants(c.get('detail-content')).find(e=>e.tagName==='form');
  fields=Object.fromEntries(descendants(form).filter(e=>e.name).map(e=>[e.name,e]));
  // Retiring is asked in place beside Save (Drafting.confirmInPlace), never in a blocking
  // window.confirm(): Keep it active sends nothing; Retire reference sends the decision.
  const asked=()=>descendants(form).find(e=>e.dataset&&e.dataset.key==='confirm-in-place');
  const press=label=>descendants(asked()).find(e=>e.tagName==='button'&&e.textContent===label).listeners.click();
  fields.curation.value='retired';let saving=form.listeners.submit({preventDefault(){}});await new Promise(r=>setImmediate(r));
  assert.match(descendants(asked()).map(e=>e.textContent).join(' '),/Retire this reference from active search\?/);
  assert.equal(descendants(asked()).find(e=>e.textContent==='Retire reference').className,'button button-danger');
  // Save is not disabled while it asks, so Keep it active gives the focus back to a Save
  // that can take it, not to the page behind the dialog.
  const saveButton=descendants(form).find(e=>e.tagName==='button'&&e.textContent==='Save curation');
  assert.equal(saveButton.disabled,false,'Save is disabled only once the answer is yes');
  press('Keep it active');await saving;assert.equal(curations.length,0);assert.equal(asked(),undefined);
  assert.equal(saveButton.disabled,false);assert.equal(saveButton.hidden,false);assert.equal(saveButton.focused,true,'Keep it active gives the focus back to Save');
  saving=form.listeners.submit({preventDefault(){}});await new Promise(r=>setImmediate(r));
  press('Retire reference');await saving;
  assert.deepEqual(curations.pop(),{id:'source',location:'local',expected:'token',curation:'retired',confirmed:true});

  // Memory edit: only the changed field travels; an untouched (possibly truncated) body is never resent.
  const submit=new Element('button');submit.type='submit';f.get('memory-form').append(submit);
  f.run('access.actions.memory=true');f.set('item',{item:'memory',revision:'revision'});await f.run('editMemory(item)');
  assert.equal(f.get('memory-truncated').hidden,false);
  f.set('submit',submit);await f.run('saveMemory(submit)');assert.equal(writes.length,0);
  f.get('memory-name').value='Better title';await f.run('saveMemory(submit)');
  const memory=writes.pop();
  assert.deepEqual({...memory,operation:undefined},{item:'memory',revision:'revision',title:'Better title',operation:undefined});
  assert.equal(submit.disabled,false);
  // A new memory still sends every field.
  f.run('memoryEdit=null');f.get('memory-kind').value='note';f.get('memory-name').value='New';f.get('memory-body').value='Body';f.get('memory-scope').value='team';f.get('memory-key').value='';
  await f.run('saveMemory(submit)');
  assert.deepEqual({...writes.pop(),operation:undefined},{kind:'note',title:'New',body:'Body',scope:'team',scope_key:'',operation:undefined});
}

async function privacyChoiceAndIdentity(){
  const uploads=[];let capability={status:'writable',message:'Hub access verified.',actions:{edit:true,memory:true,refresh:true},workspace:'~/writing/.blog-studio',hub:{repository:'team/hub'},
    analysis:{harness:'codex',label:'Codex',message:'Reference analysis uses your signed-in Codex CLI. Text from readable uploads and imports (up to 24,000 characters per file) is sent through it to its model provider.'}};
  const f=fixture((url,options)=>{
    if(url==='/api/capabilities')return capability;
    if(url==='/api/upload'){uploads.push(JSON.parse(options.body));return {receipts:[]};}
    if(url==='/api/library-import'){uploads.push(JSON.parse(options.body));return {preview:'a'.repeat(32),expected:'next',collection:'Past posts',candidates:1,completed:1,remaining:0,counts:{imported:1},excluded:[],posts:[{key:'k',title:'Post',status:'imported'}],selected:['k'],failures:[]};}
    return empty();
  });
  await f.run('loadCapabilities()');
  assert.match(f.get('analysis-status').textContent,/24,000 characters/);assert.equal(f.get('analysis-status').hidden,false);
  assert.equal(f.get('desk-identity').textContent,'Workspace: ~/writing/.blog-studio · Team Hub: team/hub');
  for(const prefix of ['upload','import']){
    assert.equal(f.get(prefix+'-analyze-field').hidden,false);
    assert.equal(f.get(prefix+'-analyze-label').textContent,'Summarize and tag with Codex');
    assert.match(f.get(prefix+'-analysis-note').textContent,/model provider/);
  }
  const submit=new Element('button');submit.textContent='Upload and save';f.set('submit',submit);
  f.get('upload-file').files=[{name:'one.md',size:5,arrayBuffer:async()=>new TextEncoder().encode('text.').buffer}];
  f.get('upload-analyze').checked=true;await f.run('saveUpload(submit)');
  assert.equal(uploads.pop().analyze,true);assert.equal(submit.textContent,'Upload and save');assert.equal(submit.disabled,false);
  f.get('upload-analyze').checked=false;await f.run('saveUpload(submit)');
  assert.equal(uploads.pop().analyze,false);
  // The same choice travels with an import batch.
  f.run("importState={preview:'"+'a'.repeat(32)+"',expected:'initial',posts:[{key:'k',title:'Post',status:'pending'}]};importChecks=new Map([['k',{checked:true}]])");
  f.get('import-analyze').checked=false;await f.run('saveImport()');
  assert.equal(uploads.pop().analyze,false);
  // Without a configured CLI there is no checkbox and no analyze field: nothing is sent to a model.
  capability={...capability,hub:null,analysis:{harness:null,label:null,message:'Reference analysis is off. No analysis CLI is configured, so document text is not sent to a model.'}};
  await f.run('loadCapabilities()');
  assert.equal(f.get('upload-analyze-field').hidden,true);assert.match(f.get('analysis-status').textContent,/Reference analysis is off/);
  assert.match(f.get('desk-identity').textContent,/No Team Hub selected/);
  await f.run('saveUpload(submit)');assert.equal('analyze' in uploads.pop(),false);
}

async function unreadableBlogsAndBadges(){
  const f=fixture();
  for(const name of ['board','inbox']){
    f.set('state',{view:name,offset:0});
    f.set('result',{items:[],total:0,problems:[{id:'broken-article',location:'local'},{id:'shared-item',location:'hub'}],problem_count:3});
    f.run('render(state,result)');
    assert.match(text(f.get('results')),/3 blogs could not be read and are not listed: broken-article, shared-item \(Team Hub\), and more\. Ask Blog Studio in chat to inspect them\./);
    f.set('result',{items:[],total:0,problems:[{id:'only-one',location:'local'}],problem_count:1});f.run('render(state,result)');
    assert.match(text(f.get('results')),/1 blog could not be read and is not listed: only-one\./);
  }
  f.set('state',{view:'library',offset:0});f.set('result',{items:[],total:0,problems:[{id:'x',location:'local'}]});f.run('render(state,result)');
  assert.doesNotMatch(text(f.get('results')),/could not be read/);
  // Hub-supplied status text is shown as text and never becomes a CSS class.
  assert.equal(f.run("badge('ready').className"),'badge ready');assert.equal(f.run("badge('conflicted').className"),'badge conflicted');
  for(const hostile of ['sidebar','primary close','Needs analysis','not-shared']){
    f.set('value',hostile);assert.equal(f.run('badge(value).className'),'badge');assert.equal(f.run('badge(value).textContent'),hostile);
  }
  assert.equal(f.run("badge('not-run').textContent"),'Not run');assert.equal(f.run('badge(null).className'),'badge');
}

async function busyAnalysis(){
  const gate=deferred();
  const f=fixture(async url=>{
    if(url.startsWith('/api/source?'))return {id:'s',location:'local',expected:'e',record:{status:'ready',analysis:{status:'needs-analysis'},library:{}},excerpt:'text',limitation:'x'};
    if(url==='/api/analyze'){await gate.promise;return {results:[]};}
    return empty();
  });
  f.set('item',{id:'s',location:'local',title:'Reference'});await f.run('curate(item)');
  const analyze=descendants(f.get('detail-content')).find(e=>e.tagName==='button'&&e.textContent==='Analyze reference');
  const running=analyze.listeners.click();await new Promise(resolve=>setTimeout(resolve,5));
  assert.equal(analyze.disabled,true);assert.equal(analyze.attributes['aria-busy'],'true');assert.match(analyze.textContent,/Analyzing/);
  const note=f.get('detail-dialog').querySelector('.dialog-notice');
  assert.equal(note.hidden,false);assert.match(note.textContent,/24,000 characters/);
  gate.resolve();await running;
  assert.equal(analyze.disabled,false);assert.equal(analyze.textContent,'Analyze reference');
}

async function refreshWithNewSelection(){
  const writes=[];
  const f=fixture((url,options)=>{
    if(url==='/api/collections')return {items:[{key:'desk-1',name:'Past posts',type:'folder',refresh_files:true},{key:'site',name:'Site',type:'archive',refresh_files:false}]};
    if(url==='/api/library-preview'&&options.method==='POST'){writes.push(JSON.parse(options.body));return {preview:'b'.repeat(32),expected:'e',collection:'Past posts',saved_collection:true,candidates:0,completed:0,remaining:0,counts:{},excluded:[],posts:[],selected:[],failures:[]};}
    return {available:false};
  });
  f.get('import-type').value='collection';f.get('import-collection').value='desk-1';await f.run('openImport()');
  assert.equal(f.get('import-folder-field').hidden,false);assert.match(f.get('import-folder-help').textContent,/Optional: choose the folder again/);
  f.get('import-folder').files=[];await f.run('previewImport()');
  assert.deepEqual({...writes.pop(),operation:undefined},{collection:'desk-1',operation:undefined});
  f.get('import-folder').files=[{name:'three.md',webkitRelativePath:'Posts/three.md',size:5,arrayBuffer:async()=>new TextEncoder().encode('text.').buffer}];
  await f.run('previewImport()');
  const refreshed=writes.pop();assert.equal(refreshed.collection,'desk-1');assert.equal(refreshed.files[0].path,'Posts/three.md');assert.equal('name' in refreshed,false);
  // A collection that reads a website has nothing to choose.
  f.get('import-collection').value='site';f.run('importFields()');
  assert.equal(f.get('import-folder-field').hidden,true);assert.equal(f.get('import-export-field').hidden,true);
  // A draft collection says when it becomes real.
  f.set('preview',{preview:'c'.repeat(32),expected:'e',collection:'New',saved_collection:false,candidates:0,completed:0,remaining:0,counts:{},excluded:[],posts:[],selected:[],failures:[]});
  f.run('renderImport(preview)');assert.match(text(f.get('import-preview')),/saved, and shared with your Team Hub, when you import its first posts/);
}

async function staleSharedForms(){
  const defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:'Before'},oldBefore={engine:'codex',author:'Before'},freshBefore={engine:'claude',author:'Other studio'};
  let saved=false,reads=0;const requests=[];
  const f=fixture((url,options)=>{
    if(options?.method==='POST'){const data=JSON.parse(options.body);requests.push({url,data});if(!saved)return {__http:400,error:'Shared settings changed in another studio. Reload before saving.'};return {defaults:{...defaults,...data},shared_before:freshBefore,workspace:'/synthetic'};}
    if(url==='/api/run-settings'){reads++;return {defaults:{...defaults,engine:'claude',author:'Other studio'},shared_before:freshBefore,workspace:'/synthetic'};}
    if(url==='/api/run-options')return {settings:{defaults},sources:[],profiles:[],agents:{}};if(url==='/api/team')return {};return empty();
  });
  f.loadRunner();f.set('defaults',defaults);f.set('before',oldBefore);f.run("studio.settings={defaults,shared_before:before,workspace:'/synthetic'};studio.screen='settings';sSettings()");
  const byId=id=>descendants(f.get('studio-page')).find(e=>e.id===id);
  let input=byId('settings-author');input.value='My stale author';input.listeners.input();
  input=byId('settings-tone');input.value='Unsaved local tone';input.listeners.input();
  await f.get('studio-page').children.find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(reads,0,'refusal never silently reloads or retries');assert.equal(requests.length,1);
  let reload=descendants(f.get('studio-page')).find(e=>e.textContent==='Reload shared settings');assert.ok(reload);
  await reload.listeners.click();assert.equal(reads,1);assert.equal(requests.length,1);
  assert.equal(byId('settings-author').value,'Other studio');assert.equal(byId('settings-tone').value,'Unsaved local tone');
  saved=true;await f.get('studio-page').children.find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual(requests[1].data.shared_before,freshBefore);assert.equal(requests[1].data.engine,'claude');assert.equal(requests[1].data.tone,'Unsaved local tone');

  for(const kind of ['brand','team']){
    let current=false;const posted=[];
    const old=kind==='brand'?{repository:'/synthetic/brand',skills:[],shared_before:{repository:'/synthetic/brand'}}:{repository:'/synthetic/team',branch:'main',share:'decision',shared_before:{team:{repository:'/synthetic/team',branch:'main'},share:'decision'}};
    const fresh=kind==='brand'?{...old,repository:'/synthetic/brand-2',shared_before:{repository:'/synthetic/brand-2'}}:{...old,share:'asked',shared_before:{team:{repository:'/synthetic/team',branch:'main'},share:'asked'}};
    const g=fixture((url,options)=>{
      if(options?.method==='POST'){posted.push({url,data:JSON.parse(options.body)});if(!current)return {__http:400,error:'Shared settings changed in another studio. Reload before saving.'};return fresh;}
      if(url==='/api/'+kind){current=true;return fresh;}if(url==='/api/run-settings')return {defaults,workspace:'/synthetic'};if(url==='/api/run-options')return {settings:{defaults},sources:[],profiles:[],agents:{}};return empty();
    });
    g.loadRunner();g.set('shown',old);g.set('defaults',defaults);g.run("studio.settings={defaults,workspace:'/synthetic'};studio.screen='settings';studio."+kind+"=shown;sPage("+(kind==='brand'?'sBrandCard()':'sTeamCard()')+")");
    const fields=()=>descendants(g.get('studio-page'));
    const field=fields().find(e=>e.id===(kind==='brand'?'brand-repository':'team-sharing'));
    await field.parent.parent.listeners.submit({preventDefault(){}});
    assert.equal(posted.length,1);assert.deepEqual(posted[0].data.shared_before,old.shared_before);
    reload=fields().find(e=>e.textContent==='Reload shared settings');await reload.listeners.click();assert.equal(posted.length,1);
    const refreshed=fields().find(e=>e.id===(kind==='brand'?'brand-repository':'team-sharing'));
    assert.equal(refreshed.value,kind==='brand'?'/synthetic/brand-2':'asked');
    await refreshed.parent.parent.listeners.submit({preventDefault(){}});
    assert.equal(posted.length,2);assert.deepEqual(posted[1].data.shared_before,fresh.shared_before);
  }
}

async function sharedSettings(){
  const requests=[],defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:'Before'},before={engine:'codex',author:'Before'};
  const voices=[{id:'mine',name:'Synthetic Author',revision:3},{id:'guest',name:'Guest Writer',revision:1}];
  const f=fixture((url,options)=>{if(options?.method==='POST'){requests.push({url,data:JSON.parse(options.body)});return {defaults,shared_before:before,workspace:'/synthetic',features:{voice:true},voice:null,voices};}if(url==='/api/run-options')return {settings:{defaults},sources:[],profiles:[],agents:{}};if(url==='/api/team')return {};return empty();});
  f.loadRunner();f.set('defaults',defaults);f.set('before',before);f.set('voices',voices);f.run("studio.settings={defaults,shared_before:before,workspace:'/synthetic',features:{voice:true},voice:{profile_id:'mine',revision:3},voices};studio.screen='settings';sSettings()");
  assert.equal(descendants(f.get('studio-page')).filter(e=>e.type==='checkbox'&&!e.id.startsWith('settings-research-')&&e.id!=='settings-voice-tools').length,0,'shared saves have no second consent toggle');
  // The research default: your documents are always read, said in a sentence; two ticks, an
  // older 'none' read as neither. The stored documents value is kept as it was.
  const tick=key=>descendants(f.get('studio-page')).find(e=>e.id==='settings-research-'+key);
  assert.equal(tick('documents'),undefined);
  assert.deepEqual(['sites','web'].map(key=>tick(key).checked),[false,false]);
  assert.ok(descendants(f.get('studio-page')).some(e=>e.textContent==='Research for new blogs from:'));
  tick('sites').checked=true;tick('sites').listeners.change();
  // The default voice: None or a confirmed voice; saved as its exact pin, or null for none.
  const voice=descendants(f.get('studio-page')).find(e=>e.id==='settings-voice');
  assert.deepEqual(voice.children.map(o=>[o.value,o.textContent]),[['','None'],['mine','Synthetic Author'],['guest','Guest Writer']]);
  assert.equal(voice.value,'mine','the saved default is chosen');
  const input=descendants(f.get('studio-page')).find(e=>e.id==='settings-author');input.value='New Author';input.listeners.input();
  await f.get('studio-page').children.find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(requests[0].url,'/api/run-settings');assert.equal(requests[0].data.author,'New Author');
  assert.deepEqual(requests[0].data.shared_before,before);assert.equal('for_all_studios' in requests[0].data,false);
  assert.deepEqual(requests[0].data.voice,{profile_id:'mine',revision:3},'the default voice is saved with its revision');
  assert.deepEqual(requests[0].data.voice_before,{profile_id:'mine',revision:3},'against the voice the form showed');
  assert.deepEqual([requests[0].data.features,requests[0].data.features_before],[{voice:true},{voice:true}],'the voice switch is saved against what the form showed');
  assert.deepEqual(requests[0].data.research,{documents:false,sites:true,web:false},'the research default is saved as three ticks');assert.equal(defaults.research,'none','the shown defaults are not changed by the form');
  f.run("studio.settings={defaults,shared_before:before,workspace:'/synthetic',features:{voice:true},voice:null,voices};sSettings()");
  const none=descendants(f.get('studio-page')).find(e=>e.id==='settings-voice');assert.equal(none.value,'','no default: None');
  none.value='guest';none.listeners.change();
  await f.get('studio-page').children.find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.at(-1).data.voice,{profile_id:'guest',revision:1});
  f.run("studio.settings={defaults,shared_before:before,workspace:'/synthetic',features:{voice:true},voice:{profile_id:'guest',revision:1},voices};sSettings()");
  const back=descendants(f.get('studio-page')).find(e=>e.id==='settings-voice');back.value='';back.listeners.change();
  await f.get('studio-page').children.find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(requests.at(-1).data.voice,null,'None removes the default');
}

// Interview me takes Write as, like a new blog: My voice sends the default's exact pin, a
// chosen voice its profile, no particular voice an empty one.
async function interviewVoice(){
  const requests=[],mine={scope:'personal',profile:'mine',name:'Synthetic Author',revision:2,status:'confirmed'};
  const f=fixture((url,o)=>{const data=o?.body?JSON.parse(o.body):null;requests.push({url,data});
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''}},sources:[],agents:{codex:true},default_voice:mine,profiles:[{id:'mine',name:'Synthetic Author',status:'confirmed'},{id:'guest',name:'Guest Writer',status:'provisional'}],styles:[]};
    if(url==='/api/tool-action'&&data.action==='interview-start')return {id:'interviewed',title:data.title,answers:[],notes:'',question:'What is the main point?',expected:'i1',outline:false,outline_content:''};
    if(url.startsWith('/api/interview?'))return {id:'interviewed',title:'Synthetic interview',answers:[],notes:'',question:'What is the main point?',expected:'i1',outline:false,outline_content:''};
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),byId=id=>sheet().find(e=>e.id===id);
  const fill=()=>{for(const [id,value] of [['interview-title','Synthetic interview'],['interview-audience','Developers'],['interview-goal','Explain a gateway']]){byId(id).value=value;byId(id).listeners.input();}};
  await f.run('sNewInterview()');
  assert.equal(sheet().find(e=>e.tagName==='label'&&e.htmlFor==='interview-voice').textContent,'Write as','the interview asks whose voice');
  assert.deepEqual(byId('interview-voice').children.map(o=>o.textContent),['My voice — Synthetic Author · confirmed','Guest Writer · provisional','No particular voice (use the described tone)','Learn a new voice…']);
  fill();await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  let sent=requests.filter(r=>r.url==='/api/tool-action').at(-1).data;
  assert.equal(sent.action,'interview-start');assert.equal(sent.title,'Synthetic interview');assert.equal(sent.profile,'mine');assert.equal(sent.revision,2,'My voice sends the default’s exact pin');
  f.run('studio.interviewDraft=null');await f.run('sNewInterview()');fill();byId('interview-voice').value='guest';byId('interview-voice').listeners.change();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  sent=requests.filter(r=>r.url==='/api/tool-action').at(-1).data;assert.equal(sent.profile,'guest');assert.equal('revision' in sent,false);
  f.run('studio.interviewDraft=null');await f.run('sNewInterview()');fill();byId('interview-voice').value='';byId('interview-voice').listeners.change();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  sent=requests.filter(r=>r.url==='/api/tool-action').at(-1).data;assert.equal(sent.profile,'','no particular voice sends an empty one');
}

async function brandInputs(){
  const requests=[],defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};
  let found={repository:'/synthetic/brand-repo',runtime:'/synthetic/brand-two',name:'Synthetic Brand',version:'1.0.0',skills:[{runtime:'/synthetic/brand-one',name:'Brand one',version:'1.0.0'},{runtime:'/synthetic/brand-two',name:'Brand two',version:'1.0.0'}],brands:[{brand:'fictional',name:'Fictional identity',variants:['light','dark']}],checked:{tag:'main',version:'1.2.0',commit:'a'.repeat(40)},job:{}};
  const f=fixture((url,options)=>{if(options?.method==='POST'){requests.push({url,data:JSON.parse(options.body)});if(url==='/api/brand-configure'){found={...found,...requests.at(-1).data};return found;}if(url==='/api/brand-install')return {...found,job:{status:'working',message:'Installing…'}};}
    if(url==='/api/brand')return found;if(url==='/api/run-settings')return {defaults,workspace:'/synthetic',configured:true};if(url==='/api/run-options')return {settings:{defaults},brand:found,sources:[],profiles:[],agents:{codex:true}};if(url==='/api/team')return {};if(url==='/api/computer')return {checks:[],brand:found};return empty();});
  f.loadRunner();f.set('brand',found);f.set('defaults',defaults);f.run("studio.brand=brand;studio.settings={defaults,workspace:'/synthetic'};studio.screen='settings';sSettings()");
  const byId=id=>descendants(f.get('studio-page')).find(e=>e.id===id);
  assert.equal(byId('brand-skill').value,'/synthetic/brand-two');
  assert.equal(byId('brand-repository').value,'/synthetic/brand-repo');
  // There is no release to choose: the brand skill is installed and updated from main.
  assert.equal(byId('brand-release'),undefined);
  assert.match(text(f.get('studio-page')),/installed and updated from its main branch/);
  let input=byId('brand-repository');input.value='/synthetic/brand-repo-2';input.listeners.input();
  await input.parent.parent.listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.pop(),{url:'/api/brand-configure',data:{repository:'/synthetic/brand-repo-2'}});
  input=byId('brand-skill');input.value='/synthetic/brand-one';input.listeners.change();
  await input.parent.parent.listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.pop(),{url:'/api/brand-configure',data:{runtime:'/synthetic/brand-one'}});
  const install=descendants(f.get('studio-page')).find(e=>e.tagName==='button'&&e.textContent==='Update the brand skill');
  await install.listeners.click();assert.equal(requests.length,0,'opening the install sheet must run nothing');
  assert.match(text(f.get('sheet')),/Main branch, at revision/);assert.doesNotMatch(text(f.get('sheet')),/[Rr]elease/);assert.match(text(f.get('sheet')),new RegExp('a'.repeat(40)));
  const confirm=descendants(f.get('sheet')).find(e=>e.textContent==='Install it now');await confirm.listeners.click();
  assert.deepEqual(requests.pop(),{url:'/api/brand-install',data:{confirmed:true,repository:found.repository,tag:'main',commit:'a'.repeat(40)}});
}

// Select all: the heading's box ticks the rows on this page; the bar, shown only while
// something is ticked, offers the rest of the page and every item the filters match, through
// the server; ticks stay as the filters change; a blog takes at most fifty.
async function librarySelectAll(){
  const requests=[];const row=n=>({id:'p'+n,title:'Post '+n,author:n%2?'Avery':'Sam',status:'ready',revision:1,purposes:['reference','inspiration'],role:'example',kind_name:null,library:{},analysis:{},historical:false,collection_names:[]});
  const page=Array.from({length:20},(_,n)=>row(n));
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/library?'))return {items:page,total:61,kinds:[]};
    if(url.startsWith('/api/library-matching?'))return {items:Array.from({length:61},(_,n)=>({id:'p'+n,location:n===60?'hub':'local',title:'Post '+n})),total:61,capped:false};
    if(url==='/api/library-selection')return {action:data.action,candidates:[{id:'p0',name:'Post 0',author:'Sam'}],author:null,left_out:[],skipped:[]};
    if(url.startsWith('/api/styles'))return {styles:[],samples:[],candidates:[],pending:[]};
    return {items:[],total:0};});
  f.loadRunner();await f.run("sLegacy('library')");
  const bar=f.get('library-selection'),box=f.get('library-select-page-box');
  assert.equal(bar.hidden,true,'the bar shows only once something is ticked');assert.equal(f.get('library-select-page').hidden,false,'the page’s own select all is always there');
  box.checked=true;f.run("tickLibrary(libraryShown,true)");
  assert.equal(bar.hidden,false);assert.equal(f.get('library-selection-count').textContent,'20 selected');
  assert.equal(f.get('library-select-shown').hidden,true,'every row on the page is ticked');
  assert.equal(descendants(f.get('results')).filter(e=>e.type==='checkbox'&&e.checked).length,20,'the rows show their ticks');
  assert.equal(f.get('library-select-matching').hidden,false);assert.equal(f.get('library-select-matching').textContent,'Select all 61 matching');
  const pick=descendants(f.get('results')).find(e=>e.type==='checkbox');pick.checked=false;pick.listeners.change();
  assert.equal(f.get('library-select-shown').hidden,false);assert.equal(f.get('library-select-shown').textContent,'Select all 20 on this page');
  assert.equal(box.indeterminate,true,'some on this page');
  f.get('library-author').value='Avery';f.get('query').value='launch';f.get('library-role').value='example';await f.run('load()');
  await f.run("selectAllMatching(document.getElementById('library-select-matching'))");
  const asked=requests.filter(r=>r.url.startsWith('/api/library-matching?')).at(-1).url;
  assert.match(asked,/author=Avery/);assert.match(asked,/query=launch/);assert.match(asked,/role=example/);assert.doesNotMatch(asked,/offset|limit/,'every match, not a page');
  assert.equal(f.get('library-selection-count').textContent,'61 selected');assert.equal(f.get('library-select-matching').hidden,true);
  assert.equal(f.get('library-selection-hidden').textContent,'41 of them are not in this view.','the bar says what the filters hide');
  f.get('library-author').value='';await f.run('load()');assert.equal(f.get('library-selection-count').textContent,'61 selected','changing the filters keeps the ticks');
  // Under other filters the matches are not all ticked, however large the selection: the button offers them.
  assert.equal(f.get('library-select-matching').hidden,false,'other filters offer their own matches');
  f.get('library-author').value='Avery';await f.run('load()');assert.equal(f.get('library-select-matching').hidden,true,'back under the same filters, all of them are ticked');
  f.run("librarySelection.delete('local:p59');librarySelectionBar()");assert.equal(f.get('library-select-matching').hidden,false,'untick one match and the button is back');
  f.run("tickLibrary([{id:'p59'}],true)");
  await assert.rejects(f.run("sLibrarySelection('blog',[...librarySelection.values()])"),/up to 50 examples, and 61 are ticked/);
  assert.equal(requests.some(r=>r.url==='/api/library-selection'),false,'nothing is sent for too many examples');
  await f.run("sLibrarySelection('style-learn',[...librarySelection.values()])");
  const sent=requests.find(r=>r.url==='/api/library-selection').data;assert.equal(sent.ids.length,61,'learning takes the whole selection; the server reads twenty');
  assert.deepEqual(sent.ids.filter(e=>typeof e==='object'),[{id:'p60',location:'hub'}],'a Team Hub item keeps its location');
  // A selection holds at most 500: another Select all matching that would pass it is stopped on the page.
  f.run("for(let n=0;n<460;n++)librarySelection.set('local:x'+n,'x'+n);libraryMatched=null;librarySelectionBar()");
  f.get('library-author').value='';await f.run('load()');
  const before=requests.filter(r=>r.url.startsWith('/api/library-matching?')).length;
  await f.run("selectAllMatching(document.getElementById('library-select-matching'))");
  assert.equal(requests.filter(r=>r.url.startsWith('/api/library-matching?')).length,before+1);
  assert.equal(f.run('librarySelection.size'),521,'nothing is added');
  assert.match((f.get('notice').querySelector('.notice-text')||f.get('notice')).textContent,/at most 500/);
  await assert.rejects(f.run("sLibrarySelection('style-learn',[...librarySelection.values()])"),/at most 500 items, and 521 are ticked/);
  f.run("librarySelection.clear();librarySelectionBar()");assert.equal(bar.hidden,true);
}

// Create voices for every author: authors with two readable posts are ticked, others listed
// with the reason; one confirmation queues the batch; the sheet follows each job, and saving a
// reviewed voice comes back to it.
async function voicesForEveryAuthor(){
  const requests=[];let status='queued';
  const authors={authors:[{author:'Avery Quinn',posts:8,readable:8,samples:[],profile:null,ready:true,reason:''},{author:'Sam Rivera',posts:3,readable:3,samples:[],profile:{id:'sam',name:'Sam Rivera',status:'confirmed',revision:2},ready:true,reason:''},{author:'Jordan Lee',posts:1,readable:1,samples:[],profile:null,ready:false,reason:'Only 1 readable post; a voice needs at least 2.'}],unnamed:2,minimum:2};
  const job=(id,author)=>({id,kind:'voice-learn',status,metadata:{name:author,samples:['a','b']},attempts:0,result:status==='ready'?{content:'# '+author,notes:''}:null,applied:null});
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/library-authors')return authors;
    if(url==='/api/library-voices')return {operation:data.operation,jobs:[{author:'Avery Quinn',update:false,profile:null,samples:8,job:job('a'.repeat(32),'Avery Quinn')},{author:'Sam Rivera',update:true,profile:authors.authors[1].profile,samples:3,job:job('b'.repeat(32),'Sam Rivera')}]};
    if(url.startsWith('/api/tool-job?job='))return job(url.slice(-32),url.endsWith('a'.repeat(32))?'Avery Quinn':'Sam Rivera');
    if(url==='/api/tool-action')return {profile:'avery',revision:1,status:'provisional'};
    if(url.startsWith('/api/voices'))return {profiles:[],samples:[],candidates:[],pending:[]};
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),text=()=>sheet().map(e=>e.textContent),find=label=>sheet().find(e=>e.textContent===label),byId=id=>sheet().find(e=>e.id===id);
  await f.run("sLegacy('library')");
  await f.get('view-actions').children.find(e=>e.textContent==='Create voices for every author').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Create voices for every author');
  const ticks=sheet().filter(e=>e.type==='checkbox'&&e.id.startsWith('voices-author-'));
  assert.deepEqual(ticks.map(e=>[e.value,e.checked,e.disabled]),[['Avery Quinn',true,false],['Sam Rivera',true,false],['Jordan Lee',false,true]],'two readable posts make a voice');
  assert.ok(text().some(t=>/1 post · 1 readable · Only 1 readable post; a voice needs at least 2\./.test(t)),'the reason is shown');
  assert.ok(text().includes('Update Sam Rivera’s voice'),'an existing voice is updated, not duplicated');
  assert.ok(text().some(t=>/^2 posts have no author/.test(t)));
  const submit=sheet().find(e=>e.type==='submit');assert.equal(submit.textContent,'Create 1 voice and update 1');
  ticks[1].checked=false;ticks[1].listeners.change();assert.equal(submit.textContent,'Create 1 voice');ticks[1].checked=true;ticks[1].listeners.change();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(requests.some(r=>r.url==='/api/library-voices'),false,'nothing starts without the permission');assert.ok(text().some(t=>/Confirm you have permission/.test(t)));
  byId('voices-permission').checked=true;await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const sent=requests.filter(r=>r.url==='/api/library-voices');assert.equal(sent.length,1,'one confirmation for the batch');
  assert.deepEqual([sent[0].data.authors,sent[0].data.confirmed],[['Avery Quinn','Sam Rivera'],true]);assert.match(sent[0].data.operation,/^[0-9a-f]{32}$/);
  assert.ok(text().includes('Avery Quinn'));assert.ok(text().includes('Waiting to start · 8 posts'));assert.ok(text().includes('Update Sam Rivera’s voice'));
  // Ready jobs are reviewed one by one, and saving one comes back to the batch.
  status='ready';await f.run('sVoicesBatch()');
  assert.ok(text().includes('Ready for your review · 8 posts'));
  await find('Review Avery Quinn’s voice').listeners.click();
  assert.ok(find('Save provisional voice guide'));assert.ok(find('Back to every author'));
  await find('Save provisional voice guide').listeners.click();
  assert.equal(requests.filter(r=>r.url==='/api/tool-action').at(-1).data.action,'job-apply');
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Create voices for every author','saving returns to the batch');
  // An author not queued after the checks is named, beside who was.
  f.run("studio.voiceBatch={operation:'o',jobs:[studio.voiceBatch.jobs[0]],failed:[{author:'Sam Rivera',reason:'The disk is full.'}]}");await f.run('sVoicesBatch()');
  assert.ok(text().includes('Queued: Avery Quinn. Not queued:'),text().join('|'));assert.ok(text().includes('The disk is full.'));
  // Reopening the action shows the batch until another is started.
  f.run('sCloseSheet()');await f.run('sVoicesForAuthors()');assert.ok(find('Start another batch'));
  await find('Start another batch').listeners.click();assert.ok(sheet().some(e=>e.id==='voices-permission'),'a new batch asks again');
  // An author still queued from the earlier batch is not ticked again; it says Queued.
  status='queued';f.run("studio.voiceBatch=null;studio.voicesQueued={jobs:[{author:'Avery Quinn',samples:8,job:{id:'"+'a'.repeat(32)+"',status:'queued'}}]}");
  f.run('sCloseSheet()');await f.run('sVoicesForAuthors()');
  const again=sheet().filter(e=>e.type==='checkbox'&&e.id.startsWith('voices-author-'));
  assert.deepEqual(again.map(e=>[e.value,e.checked,e.disabled]),[['Avery Quinn',false,true],['Sam Rivera',true,false],['Jordan Lee',false,true]]);
  assert.ok(text().some(t=>/Queued: its voice is already being learned/.test(t)));
  assert.equal(sheet().find(e=>e.type==='submit').textContent,'Update 1 voice');
  status='ready';f.run('sCloseSheet()');await f.run('sVoicesForAuthors()');
  assert.equal(sheet().find(e=>e.value==='Avery Quinn').checked,true,'once its learning is ready, it can be ticked again');
}

// Create a voice: every source lands in the same samples list, ticked, for the named author.
// A batch names at most the server's limit: the page ticks that many and says why.
async function voicesBatchLimit(){
  const authors=Array.from({length:3},(_,n)=>({author:'Author '+n,posts:2,readable:2,samples:[],profile:null,ready:true,reason:''}));
  const f=fixture(url=>url==='/api/library-authors'?{authors,unnamed:0,minimum:2,batch_limit:2}:{items:[],total:0});f.loadRunner();
  await f.run('sVoicesForAuthors()');
  const sheet=()=>descendants(f.get('sheet'));
  assert.deepEqual(sheet().filter(e=>e.type==='checkbox'&&e.id.startsWith('voices-author-')).map(e=>e.checked),[true,true,false]);
  assert.ok(sheet().some(e=>/3 authors can have a voice; a batch takes 2, so the first 2 are ticked/.test(e.textContent)));
  const third=sheet().find(e=>e.id==='voices-author-2');third.checked=true;third.listeners.change();
  const submit=sheet().find(e=>e.type==='submit');assert.equal(submit.textContent,'Tick at most 2 authors');assert.equal(submit.disabled,true);
}

async function createVoiceSources(){
  const requests=[];const samples=[{id:'mine',name:'Old post',author:'Avery Quinn'},{id:'other',name:'Not theirs',author:'Sam Rivera'}];
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/voices'))return {profiles:[],samples,candidates:[{id:'lib',name:'Library post',author:'Avery Quinn'},{id:'theirs',name:'Sam’s post',author:'Sam Rivera'}],pending:[]};
    if(url==='/api/upload'){if(data.files)return {files:[{filename:'LinkedIn · Article',source:{id:'li'},state:'ready',chars:9,note:'',purpose:'voice-sample',author:'Avery Quinn'}],receipts:[],state:'saved',next_step:'Every file has text.'};samples.push({id:'up-'+data.filename,name:data.filename,author:data.author});return {source:{id:'up-'+data.filename},state:'ready',chars:20,note:'',receipts:[]};}
    if(url==='/api/tool-action'){samples.push({id:data.source,name:'Library post',author:'Avery Quinn'});return {source:data.source,revision:2,purposes:['reference','voice-sample'],author:'Avery Quinn',changed:true,receipts:[]};}
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),text=()=>sheet().map(e=>e.textContent),find=label=>sheet().find(e=>e.textContent===label),byId=id=>sheet().find(e=>e.id===id);
  const ticked=()=>sheet().filter(e=>e.type==='checkbox'&&e.checked&&e.value).map(e=>e.value);
  await f.run("sRoute('voices')");
  assert.equal(f.get('title').textContent,'Voices and kinds of post');
  await f.get('actions').children.find(e=>e.textContent==='Create a voice').listeners.click();
  byId('learn-voice-name').value='Avery Quinn';byId('learn-voice-name').listeners.input();
  // Posts already in the library, narrowed to this author once the sheet is drawn again.
  await f.run("api('voices').then(found=>sLearnVoice(found))");
  assert.ok(text().includes('Library post'));assert.equal(text().includes('Sam’s post'),false,'another author’s post is not offered');
  assert.ok(text().some(t=>/1 post by another author is not shown/.test(t)));
  assert.equal(text().includes('Not theirs · Sam Rivera'),false,'nor is another author’s sample');
  await find('Use as a sample by Avery Quinn').listeners.click();
  assert.deepEqual(ticked(),['lib']);
  // Uploads: several at once, each this author’s sample.
  const upload=byId('learn-voice-upload');assert.equal(upload.multiple,true);
  upload.files=['one.md','two.md'].map(name=>({name,size:9,arrayBuffer:async()=>new TextEncoder().encode('# A post').buffer}));await upload.listeners.change();
  assert.deepEqual(requests.filter(r=>r.url==='/api/upload').map(r=>[r.data.filename,r.data.author,r.data.purpose]),[['one.md','Avery Quinn','voice-sample'],['two.md','Avery Quinn','voice-sample']]);
  assert.deepEqual(ticked(),['lib','up-one.md','up-two.md']);
  // A LinkedIn export comes back to the same sheet, its article ticked beside the rest.
  await find('Import a LinkedIn export').listeners.click();
  assert.equal(byId('linkedin-author').value,'Avery Quinn','the export is named for the voice being made');
  byId('linkedin-file').files=[{name:'export.zip',size:4,arrayBuffer:async()=>new Uint8Array([80,75,3,4]).buffer}];
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  samples.push({id:'li',name:'LinkedIn · Article',author:'Avery Quinn'});
  await find('Learn Avery Quinn’s voice from these articles').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Create a voice');
  assert.deepEqual(ticked(),['lib','up-one.md','up-two.md','li'],'the export’s article joins what was already ticked');
  // Links to their posts open with the author named.
  f.run('sVoiceLinks=(found,profile)=>{window.linksAuthor=sVoiceLinksHeld(profile).author;}');
  await find('Add links to posts').listeners.click();assert.equal(f.run('window.linksAuthor'),'Avery Quinn');
}

// Search and jump finds each blog the Blogs screen lists, by its name, and opens it as its card
// there does; New blog is offered only while this page may edit.
async function paletteCommands(){
  const app=fs.readFileSync('skills/blog-studio/assets/management/app.js','utf8');
  assert.match(app,/StudioShell\.commands\(blogCommands\)/,'the page hands its blogs to Search and jump');
  const f=fixture();f.loadRunner();
  f.run("window.routed=[];sRoute=(...to)=>{window.routed.push(to);};sInterview=id=>{window.routed.push(['interview',id]);};sDeskBegin=start=>{window.routed.push(['new',start.step]);};sDeskRowWords=()=>'On the desk'");
  f.run("studio.listing=[{id:'launch-notes',title:'Launch notes',flow:'desk',status:'desk'},{id:'gateway-retries',title:'Gateway retries',mode:'draft',status:'waiting-for-approval',next:'draft'}];studio.ordinary=[{id:'older-post',title:'An older post',author:'Avery Quinn'},{id:'talk',title:'A talk',mode:'interview'}]");
  const listed=f.run('blogCommands()');
  assert.deepEqual(JSON.parse(JSON.stringify(listed.map(c=>[c.group,c.title,c.hint||'']))),[['Blogs','Launch notes','On the desk'],['Blogs','Gateway retries','Waiting for your review'],['Blogs','An older post','Avery Quinn'],['Blogs','A talk','Saved draft'],['Start','New blog','']]);
  for(const command of listed)command.run();
  assert.deepEqual(JSON.parse(f.run('JSON.stringify(window.routed)')),[['desk','launch-notes'],['gate','gateway-retries','draft'],['editor','older-post'],['interview','talk'],['new',0]]);
  f.run('access.actions.edit=false');
  assert.equal(f.run('blogCommands()').some(c=>c.title==='New blog'),false,'nothing is offered that this page cannot do');
}

// Every control that moved can still be reached.
async function movedControls(){
  const page=fs.readFileSync('skills/blog-studio/assets/management/index.html','utf8');
  const access=page.slice(page.indexOf('<section id="access-panel"'),page.indexOf('</section>',page.indexOf('<section id="access-panel"')));
  assert.match(access,/id="refresh-hub"/,'Refresh Hub sits with the Hub access line');
  const more=page.slice(page.indexOf('<details id="library-more-filters"'),page.indexOf('</details>'));
  assert.match(more,/id="library-collection"/,'Collection ID is under More filters');
  const head=page.slice(page.indexOf('<section id="editorial-screen"'),page.indexOf('<section id="access-panel"'));
  for(const gone of ['new-blog','upload-open','import-open','library-add-open','memory-open'])assert.doesNotMatch(page,new RegExp('id="'+gone+'"'),gone+' is no longer a page button');
  assert.doesNotMatch(head,/<button/,'the view header holds no buttons');
  const f=fixture(()=>({items:[],total:0,profiles:[],samples:[],candidates:[],pending:[],styles:[],authors:[],unnamed:0}));f.loadRunner();
  for(const [name,primary] of [['board','New blog'],['library','Add to library'],['memory','Add memory'],['inbox',null]]){
    f.run("access.actions.memory=true");await f.run("sLegacy('"+name+"')");
    const actions=f.get('actions').children.map(e=>[e.textContent,e.className]);
    assert.equal(actions.filter(([,cls])=>cls.includes('button-filled')).length,primary?1:0,name+': one primary action');
    if(primary)assert.equal(actions[0][0],primary);
    assert.ok(actions.some(([label])=>label==='Library and team tools'),name+': the other views are a button away');
  }
  await f.run("sLegacy('library')");await f.get('actions').children[0].listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Add to the team library');
  f.get('memory-form').reset=()=>{};{const submit=new Element('button');submit.type='submit';f.get('memory-form').append(submit);}
  f.run('sCloseSheet()');await f.run("sLegacy('memory')");await f.get('actions').children[0].listeners.click();assert.equal(f.get('memory-dialog').open,true,'Add memory');
  f.get('memory-dialog').open=false;
  // Refresh Hub also sits with Team sharing on Status and Settings, when a Hub can be refreshed.
  f.run("access.actions.refresh=true;studio.team={joined:true,repository:'x',branch:'main',share:'decision'}");
  assert.ok(descendants(f.run('sTeamCard()')).some(e=>e.textContent==='Refresh Hub'));
  f.run("access.actions.refresh=false");assert.equal(descendants(f.run('sTeamCard()')).some(e=>e.textContent==='Refresh Hub'),false);
  // Home: what needs you and what is under way come before starting something new.
  f.run("studio.listing=[{id:'w',title:'Working',status:'working',stages:[],complete:false}];studio.ordinary=[];studio.options={};sHome()");
  const titles=descendants(f.get('studio-page')).filter(e=>e.className==='card-title').map(e=>e.textContent);
  assert.ok(titles.indexOf('In progress')<titles.indexOf('What would you like to write?'),titles.join('|'));
  assert.ok(titles.indexOf('What would you like to write?')<titles.indexOf('Set up before you write'));
}

// A name that might be someone's fuller name: the sheet suggests, the person decides. Same
// person is confirmed, then renames that author's posts; Different person stops suggesting.
// Review details edits one post's author, sending only what changed.
async function authorClarify(){
  const requests=[];let state='suggest';
  const dan={author:'Dan',posts:1,readable:1,samples:[],profile:null,ready:false,reason:'Only 1 readable post; a voice needs at least 2.',expected:'v1',suggestions:[{name:'Dan Smith',posts:2,voice:null},{name:'Dan Baskette',posts:0,voice:{id:'db',name:'Dan Baskette',status:'confirmed',revision:1}}]};
  const smith=posts=>({author:'Dan Smith',posts,readable:posts,samples:[],profile:null,ready:true,reason:'',expected:'v2',suggestions:[]});
  const listing=()=>state==='merged'?{authors:[smith(3)],unnamed:0,minimum:2,batch_limit:100}:state==='apart'?{authors:[smith(2),{...dan,suggestions:[]}],unnamed:0,minimum:2,batch_limit:100}:{authors:[smith(2),dan],unnamed:0,minimum:2,batch_limit:100};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/library-authors')return listing();
    if(url==='/api/library-author-same'){state='merged';return listing();}
    if(url==='/api/library-author-different'){state='apart';return listing();}
    if(url.startsWith('/api/source?'))return {id:'d1',location:'local',expected:'e'.repeat(64),record:{author:'Dan',library:{curation:'active',topics:[],products:[]},note:''},excerpt:'Text'};
    if(url==='/api/curate')return {receipts:[{label:'Reference curation',message:'Saved locally.'}]};
    return {items:[],total:0};});
  f.loadRunner();
  const sheet=()=>descendants(f.get('sheet')),text=()=>sheet().map(e=>e.textContent),find=label=>sheet().find(e=>e.textContent===label);
  await f.run('sVoicesForAuthors()');
  assert.ok(text().includes('Might be the same person as Dan Smith (2 posts) or Dan Baskette (a voice).'),text().join('|'));
  assert.equal(sheet().find(e=>e.value==='Dan').disabled,true,'too small to learn alone, still listed');
  assert.ok(find('Same person as Dan Smith')&&find('Same person as Dan Baskette')&&find('Different person'));
  await find('Same person as Dan Smith').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Same person?');
  assert.equal(requests.some(r=>r.url==='/api/library-author-same'),false,'nothing changes before the confirmation');
  assert.ok(text().some(t=>/Name Dan Smith as the author of Dan’s 1 post\?/.test(t)));
  await find('Yes, same person').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/library-author-same').data,{author:'Dan',into:'Dan Smith',expected:'v1'});
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Create voices for every author','the sheet regroups');
  assert.ok(text().some(t=>/^3 posts · 3 readable/.test(t)));assert.equal(sheet().some(e=>e.value==='Dan'),false,'no Dan group remains');
  // Different person, from a fresh list.
  state='suggest';await f.run('sVoicesForAuthors()');
  await find('Different person').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-author-different').map(r=>r.data),[{author:'Dan',others:['Dan Smith','Dan Baskette']}],'one request, saved all at once');
  assert.equal(text().some(t=>/Might be the same person/.test(t)),false,'the suggestion stops');
  // Review details: the author is a field, sent only when it changes.
  f.set('item',{id:'d1',location:'local',title:'d1'});await f.run('curate(item)');
  const form=descendants(f.get('detail-content')).find(e=>e.tagName==='form');
  const author=descendants(form).find(e=>e.name==='author');assert.equal(author.value,'Dan');
  author.value=' Dan Smith ';await form.listeners.submit({preventDefault(){}});
  const sent=requests.filter(r=>r.url==='/api/curate').at(-1).data;
  assert.deepEqual([sent.author,sent.expected,'topics' in sent],['Dan Smith','e'.repeat(64),false]);
}

// Page code nothing calls is gone: the brand notice, the old run renderers, the Writing runs
// view, and each mode's unused description.
function noUnusedPageParts(){
  const f=fixture();f.loadRunner();
  for(const name of ['sBrandNotice','renderRun','renderRuns','sConfirm','sFinished'])assert.equal(f.run('typeof '+name),'undefined',name+' is gone');
  // Only a finished editor's run reaches the gate: no stage of the earlier flow is decided there.
  for(const gone of ['anglesGate','Save ideas for later','Use this outline','Use this draft','Finish this review','Download ideas','Handoff notes'])assert.equal(f.run('String(sGate)').includes(gone),false,gone+' is gone from the gate');
  assert.equal(f.run('views.runs'),undefined,'no Writing runs view');
  assert.ok(f.run('BLOG_MODES.every(entry=>entry.length===2)'),'each mode is its id and label');
}
function pageDefinesEveryElement(){
  // The fixture creates any element on demand, so check the real page defines every id the script asks for.
  const base='skills/blog-studio/assets/management/';
  const script=fs.readFileSync(base+'app.js','utf8')+fs.readFileSync(base+'runner.js','utf8')+fs.readFileSync(base+'desk.js','utf8'),page=fs.readFileSync(base+'index.html','utf8');
  const defined=new Set([...page.matchAll(/id="([^"]+)"/g)].map(m=>m[1]));
  const wanted=new Set([...script.matchAll(/\$\('([a-z0-9-]+)'\)/g)].map(m=>m[1]));
  for(const prefix of ['upload','import'])for(const m of script.matchAll(/\$\(prefix\+'(-[a-z-]+)'\)/g))wanted.add(prefix+m[1]);
  for(const name of ['folder','export','url','links','scope','collection','name'])wanted.add('import-'+name+'-field');
  const created=new Set([...script.matchAll(/\.id='([a-z0-9-]+)'/g)].map(m=>m[1]));
  for(const match of script.matchAll(/s(?:Field|Check)\('([a-z0-9-]+)'/g))created.add(match[1]);
  const missing=[...wanted].filter(id=>!defined.has(id)&&!created.has(id));
  assert.deepEqual(missing,[],'app.js uses ids that index.html does not define');
}

async function guidedRuns(){
  const requests=[];
  const found={id:'synthetic',title:'Synthetic blog',status:'waiting-for-approval',next:'outline',approval:'page',expected:'version-1',enabled:true,directory:'/synthetic/articles/synthetic',content:'# Outline\nSynthetic writing.',seconds:600,engine:'codex',mode:'write',decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'draft',notes:'Assistant judgment, not verification.'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'pending'}]};
  const updated={...found,next:'draft',expected:'version-2',status:'queued',stages:[{...found.stages[0],status:'approved'},found.stages[1]]};
  const shown={id:found.id,title:found.title,name:'OUTLINE.md',stage:'outline',label:'Outline',expected:found.expected,status:'draft',content:found.content,notes:found.stages[0].notes,checks:[{label:'A readable file',passed:true}],previous:null,diff:[]};
  const f=fixture((url,options)=>{requests.push({url,options});if(url==='/api/run-approve')return updated;if(url.startsWith('/api/run?'))return updated;return {items:[],total:0};});
  f.loadRunner();f.set('found',found);f.set('shown',shown);f.run("studio.screen='gate';studio.found=found;sGate(found,shown)");
  const content=f.get('studio-page');
  assert.ok(descendants(content).some(e=>/^h[1-6]$/.test(e.tagName)&&descendants(e).some(n=>n.textContent==='Outline')));
  assert.ok(descendants(content).some(e=>e.textContent==='Checked for you'));
  assert.ok(descendants(content).some(e=>e.textContent==='Worth a look'));
  // The gate only reads a finished editor's run: Ask for changes, and nothing that approves.
  assert.deepEqual(f.get('actions').children.map(e=>e.textContent),['Ask for changes']);
  assert.equal(requests.length,0);
  f.set('found',found);f.run('studio.listing=[found];sHome()');
  assert.equal(f.get('title').textContent,'Home');assert.equal(f.get('needs-count').textContent,'1');
  assert.ok(descendants(content).some(e=>e.textContent==='Needs you'));
  assert.equal(f.get('actions').children[0].className,'button','a review leads, so New blog is a plain button');
  assert.ok(f.get('actions').children.some(e=>e.textContent==='Review Synthetic blog'&&e.className==='button button-filled'));
  const working={...updated,id:'working',title:'Working blog'};f.set('working',working);f.run('studio.listing=[found,working];sHome()');
  const homeGroup=name=>descendants(content).find(e=>e.tagName==='section'&&e.children[0]&&e.children[0].textContent===name);
  assert.ok(descendants(homeGroup('Needs you')).some(e=>e.textContent==='Synthetic blog'));
  assert.ok(!descendants(homeGroup('Needs you')).some(e=>e.textContent==='Working blog'),'work that is not waiting stays out of Needs you');
  assert.ok(descendants(homeGroup('In progress')).some(e=>e.textContent==='Working blog'));
  assert.equal(f.get('needs-count').textContent,'1');
  // Every blog Home lists offers Delete beside the way in, through the same typed-title sheet.
  {
    for(const name of ['Needs you','In progress']){const remove=descendants(homeGroup(name)).find(e=>e.textContent==='Delete');assert.ok(remove,name+' offers Delete');assert.equal(remove.className,'button button-quiet','Delete is never the filled button');}
    f.run("studio.listing=[found,working,{...working,id:'done',title:'Done blog',status:'complete',complete:true}];studio.ordinary=[{id:'plain',title:'A saved draft',mode:'existing'},{id:'shared',title:'Hub only',location:'hub'}];sHome()");
    for(const name of ['Finished drafts','Saved drafts'])assert.ok(descendants(homeGroup(name)).some(e=>e.textContent==='Delete'),name+' offers Delete');
    assert.equal(descendants(homeGroup('Saved drafts')).filter(e=>e.textContent==='Delete').length,1,'a blog with no local copy offers no Delete');
    await descendants(homeGroup('In progress')).find(e=>e.textContent==='Delete').listeners.click();
    const open=descendants(f.get('sheet')),said=open.map(e=>e.textContent);
    for(const words of ['Delete Working blog?','Type the title to confirm','It is kept for 30 days under Recently deleted on the Blogs page, where Restore brings it back.'])assert.ok(said.includes(words),words+': '+said.join('|'));
    assert.equal(open.find(e=>e.textContent==='Delete Working blog').disabled,true,'nothing is deleted until the title is typed');
    f.run('sCloseSheet()');
    f.run("studio.listing=[{...working,team:true,driver:{here:false}}];studio.ordinary=[];sHome()");
    assert.equal(descendants(homeGroup('In progress')).find(e=>e.textContent==='Delete').disabled,true,'a team blog driven elsewhere cannot be deleted from Home');
    f.run('studio.listing=[found];studio.ordinary=[];sHome()');
  }
  f.run('studio.listing=[working];sHome()');
  assert.equal(f.get('actions').children[0].className,'button button-filled','nothing waits, so New blog leads');
  assert.ok(!f.get('actions').children.some(e=>e.textContent==='Review Working blog'));
  assert.equal(f.get('actions').children[0].disabled,false);
  f.run('access.actions.edit=false;sHome()');
  assert.equal(f.get('actions').children[0].disabled,true,'New blog follows edit access');
  f.run('access.actions.edit=true');
  f.run('studio.listing=[found];sHome()');
  f.run('studio.ordinary=[];sBlogs()');assert.equal(f.get('title').textContent,'Blogs','titled like its navigation item');
  assert.deepEqual(f.get('actions').children.map(e=>[e.textContent,e.className]),[['New blog','button button-filled'],['Library and team tools','button button-quiet']],'one primary action, then the other views');
  // Every card on Blogs can delete its blog through the same sheet as the run's last screen.
  {
    const remove=descendants(content).find(e=>e.textContent==='Delete');
    assert.ok(remove,'a Blogs card offers Delete');assert.equal(remove.className,'button button-quiet');
    await remove.listeners.click();
    const open=descendants(f.get('sheet'));
    assert.ok(open.some(e=>e.textContent==='Delete Synthetic blog?'),open.map(e=>e.textContent).join('|'));
    f.run('sCloseSheet()');
    f.run("studio.ordinary=[{id:'plain',title:'A saved draft',author:'Avery',mode:'existing'},{id:'shared',title:'Hub only',location:'hub'}];sBlogs()");
    const removes=descendants(content).filter(e=>e.textContent==='Delete');
    assert.equal(removes.length,2,'saved drafts get Delete, and a blog with no local copy does not');
    await removes[1].listeners.click();
    assert.ok(descendants(f.get('sheet')).some(e=>e.textContent==='Delete A saved draft?'),'a saved draft opens the same sheet');
    f.run('sCloseSheet()');
    f.run("studio.ordinary=[{id:'driven',title:'Driven elsewhere',team:true,driver:{here:false}}];sBlogs()");
    const driven=descendants(content).filter(e=>e.textContent==='Delete');
    assert.equal(driven.length,2);assert.equal(driven[0].disabled,false,'the run driven here can be deleted');
    assert.equal(driven[1].disabled,true,'a team blog driven elsewhere cannot be deleted from here');
    f.run("studio.ordinary=[{id:'plain',title:'A saved draft',author:'Avery',mode:'existing'}];access.actions.edit=false;sBlogs()");
    assert.ok(descendants(content).filter(e=>e.textContent==='Delete').every(e=>e.disabled),'Delete follows edit access');
    f.run('access.actions.edit=true;studio.ordinary=[];sBlogs()');
  }
  assert.ok(descendants(content).some(e=>e.textContent==='Synthetic blog'));
  f.run("studio.computer={checks:[{label:'Codex',status:'action',detail:'Sign-in needed',next_step:'Run codex login'}]};studio.settings={workspace:'/synthetic'};sStatusPage()");
  assert.ok(descendants(content).some(e=>e.textContent==='Run codex login'));
  assert.ok(f.get('actions').children.some(e=>e.textContent==='Check this computer'));
  // Safe Markdown turns no document-supplied HTML or javascript link into active content.
  f.run("sPage(window.StudioMarkdown.render('<script>bad()</script> [bad](javascript:bad()) [good](https://example.com)'))");
  assert.equal(descendants(content).some(e=>e.tagName==='script'),false);
  assert.equal(descendants(content).filter(e=>e.tagName==='a').length,1);
  f.run('sChanges(found, "outline")');const note=descendants(f.get('sheet')).find(e=>e.tagName==='textarea');note.value='Keep my request';
  await f.run('sPoll()');assert.equal(note.value,'Keep my request');
  // A newer server version cannot silently replace the document being read: it is said instead.
  f.run("sCloseSheet();studio.screen='gate';studio.id=found.id;studio.found=found;sGate(found,shown)");
  const visibleDocument=f.get('studio-page').children.at(-1);
  await f.run('sPoll()');
  assert.equal(f.get('studio-page').children.at(-1),visibleDocument);
  assert.equal(f.get('newer-version').hidden,false,'the newer version is said');
  f.set('found',{...updated,complete:true,next:null,stages:updated.stages.map(e=>({...e,status:'approved'}))});
  f.run('sGate(found,{...shown,status:"approved"})');
  assert.ok(f.get('actions').children.some(e=>e.textContent==='Ask for changes'));
  assert.ok(!f.get('actions').children.some(e=>e.textContent==='Approve'));
  // Navigation while a new blog is being made must keep the person's current view.
  const pending=deferred();const g=fixture(url=>url==='/api/desk-create'?pending.promise:{items:[],total:0});g.loadRunner();
  g.run("studio.screen='desk-start';held={kind:'',have:'topic',title:'A fixture',point:'Explain',audience:'',files:[],tone:'',length:'style',searchSites:false,searchWeb:false,operation:'a'.repeat(32)};studio.deskStart=held");
  const creating=g.run('sDeskGo(held)');
  g.run("studio.turn++;studio.screen='blogs'");pending.resolve(deskView({id:'made'}));await creating;
  assert.equal(g.run('studio.screen'),'blogs');
}


async function contextualTools(){
  const calls=[];
  const f=fixture((url,options)=>{
    calls.push([url,options?.body]);
    if(url.startsWith('/api/tools'))return {id:'fixture',title:'Synthetic draft',has_manuscript:true,working:false,google:{document_id:'doc'},history:[{revision:'draft-1.md'}],next_offset:null,jobs:[{id:'a'.repeat(32),kind:'repurpose',status:'ready'}]};
    if(url.startsWith('/api/voices'))return {profiles:[{id:'voice',name:'Synthetic Author',revision:1,status:'provisional'}],samples:[{id:'sample',name:'Authored passage',author:'Synthetic Author'}]};
    if(url.startsWith('/api/voice?'))return {id:'voice',name:'Synthetic Author',revision:1,status:'provisional',guide:'A short synthetic voice guide.',sample_ids:['sample'],expected:'profile-version'};
    if(url.startsWith('/api/tool-history'))return {scope:'Local manuscript only',expected:'restore-version',changes:{changes:[{section:'Opening',before:'Current',after:'Earlier'}],truncated:false}};
    if(url.startsWith('/api/prepublish'))return {findings:[],coverage:'Remote claims not verified.'};
    if(url.startsWith('/api/interview'))return {id:'fixture',title:'Synthetic interview',expected:'interview-version',answers:[{id:'answer',question:'Main point?',answer:'Synthetic answer'}],question:'Example?',outline:false};
    if(url.startsWith('/api/variant?'))return {id:'fixture',name:'launch-copy',content:'Human-edited copy',expected:'copy-version',provenance:{format:'summary',source_sha256:'a'.repeat(64)}};
    if(url.startsWith('/api/variants'))return {id:'fixture',variants:[{name:'launch-copy',content:'Human-edited copy',provenance:{format:'summary',source_sha256:'a'.repeat(64)}}]};
    return {};
  });f.loadRunner();voicesOn(f);
  await f.run("sMoreTools('fixture')");
  const sheet=()=>descendants(f.get('sheet'));
  assert.ok(sheet().some(node=>node.textContent==='Compare Google and local text'));
  assert.ok(sheet().some(node=>node.textContent==='History'));
  assert.ok(sheet().some(node=>node.textContent==='Resume repurpose · ready'));
  assert.equal(calls.some(([url,body])=>body),false);
  await f.run("sVoiceTools('fixture')");assert.ok(sheet().some(node=>node.textContent==='Create a voice'));
  await f.run("sVoiceProfile('voice','fixture')");assert.ok(sheet().some(node=>node.textContent==='Use this revision for this article'));
  assert.ok(sheet().some(node=>node.textContent==='Export voice guide'));
  await f.run("sInterview('fixture')");assert.ok(sheet().some(node=>node.textContent==='Save revised answer'));
  assert.ok(sheet().some(node=>node.textContent==='I have enough — prepare an outline'));
  await f.run("sVariants('fixture')");assert.ok(sheet().some(node=>node.textContent==='Open launch-copy'));
  await f.run("sVariant('fixture','launch-copy')");assert.ok(sheet().some(node=>node.id==='saved-copy-text'&&node.value==='Human-edited copy'));
  assert.ok(sheet().some(node=>node.textContent==='Save this copy locally'));
  f.set('job',{id:'a'.repeat(32),kind:'repurpose',status:'ready',metadata:{article:'fixture',words:150},result:{content:'Prepared copy',notes:'No posting'},source_changed:true});
  await f.run('sToolJob(job)');assert.ok(sheet().some(node=>node.textContent==='Return to current source'));
  assert.equal(sheet().some(node=>node.textContent==='Save named copy'),false);
  // The older Tools path: an SEO meta description is counted in characters and kept with the
  // blog, with no variant name and no word target.
  await f.run("sRepurposeTool('fixture')");const copyFormat=sheet().find(node=>node.id==='copy-format');copyFormat.value='meta';await copyFormat.listeners.change();
  assert.ok(!sheet().some(node=>node.id==='copy-words'),'no word target for a meta description');
  f.set('job',{id:'e'.repeat(32),kind:'repurpose',status:'ready',metadata:{article:'fixture',format:'meta',words:null},result:{content:'A synthetic meta description.',notes:''},source_changed:false});
  await f.run('sToolJob(job)');assert.ok(sheet().some(node=>node.textContent==='Keep with this blog'));
  assert.ok(sheet().some(node=>node.textContent==='29 of 155 characters'));
  assert.ok(!sheet().some(node=>node.id==='variant-name'),'kept with the blog, not a named copy');
  const pending=deferred(),g=fixture(()=>pending.promise);g.loadRunner();
  const read=g.run("sHistoryPreview({id:'fixture'},'draft-1.md')");g.run('sCloseSheet()');pending.resolve({changes:{changes:[]},scope:'Local'});await read;
  assert.equal(g.run('studio.sheet'),null);
  const slow=deferred(),h=fixture(()=>slow.promise);h.loadRunner();const reading=h.run("sPrepublishTool('fixture')");h.run('sCloseSheet()');slow.resolve({findings:[],coverage:'Local'});await reading;assert.equal(h.run('studio.sheet'),null);
}

// Settings keeps the shared-settings link without a review-level writer.
async function whereThisRunStops(){
  const requests=[];const f=fixture((url,options)=>{requests.push({url,options});return {};});f.loadRunner();
  const defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};f.set('defaults',defaults);
  f.run("studio.settings={defaults,workspace:'/synthetic',shared_before:{},review_level:'balanced'};studio.team={};studio.brand=null;studio.screen='settings';sSettings()");
  const nodes=descendants(f.get('studio-page'));
  assert.ok(nodes.some(e=>e.tagName==='a'&&e.textContent==='Change shared settings'));
  assert.ok(!nodes.some(e=>e.textContent==='Where new work stops'));
  assert.ok(!requests.some(r=>r.url==='/api/review-level'));
}

// One name for each thing: the handoff, Record in team repository, the research choice, the
// example role and the kind of post a style is.
async function oneVocabulary(){
  const f=fixture(()=>({}));f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),text=()=>nodes().map(e=>e.textContent);
  const stages=[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'approved'},{stage:'review',label:'Review',path:'derived/blog-review.md',status:'approved'},{stage:'package',label:'Handoff',path:'derived/blog-package.md',status:'pending'}];
  const working={id:'synthetic',title:'Synthetic blog',status:'working',next:'package',approval:'page',expected:'v1',enabled:true,directory:'/synthetic',seconds:600,engine:'codex',mode:'write',review_level:'balanced',decisions:[],brief:{goal:'Explain',audience:'Authors'},notes:{},started_at:new Date().toISOString(),stages};
  f.set('found',working);f.run("studio.screen='run';studio.id=found.id;sRun(found)");
  assert.ok(nodes().some(e=>e.className==='bead-name'&&e.textContent==='Handoff'));
  // A finished team blog this computer drives records it in the team repository.
  f.set('found',{...working,status:'complete',complete:true,next:null,started_at:null,team:true,driver:{here:true},stages:stages.map(row=>({...row,status:'approved'}))});f.run('sRun(found)');
  const labels=f.get('actions').children.map(e=>e.textContent);
  assert.ok(labels.includes('Record in team repository'),labels.join('|'));assert.equal(labels.includes('Publish revision'),false);
  // The research choice in Settings: your documents, your sites and the public web.
  const defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};f.set('defaults',defaults);
  const ticks=['your sites (3)','the public web'],shared=['https://a.example','https://b.example/docs','https://c.example'];f.set('shared',shared);
  f.run("studio.settings={defaults,workspace:'/synthetic',shared_before:{},review_level:'balanced',research_sites:shared};studio.team={};studio.brand=null;studio.screen='settings';sSettings()");
  assert.ok(text().includes('Research for new blogs from:'));assert.ok(text().includes('Your documents are always read. Choose what else research may use.'));assert.ok(!text().includes('your documents'),'documents are a sentence, not a tick');for(const label of ticks)assert.ok(text().includes(label),label+': '+text().join('|'));
  // One example label on the files card.
  f.run("studio.options={settings:{defaults},sources:[],profiles:[],styles:[]};studio.screen='desk-start';sPage(sFilesCard({files:[],role:'material'},sNode('p'),()=>{},()=>{}))");
  assert.ok(text().some(t=>t==='Example of the kind of post'),'one example label: '+text().join('|'));
  for(const old of ['Examples of the kind of post','examples of a kind of writing','Selected sources only','Sources plus public research','Also research the web to fill gaps','Also research the public web','Only what you supply','What you supply and the public web','Off: only what you supply.'])assert.equal(text().some(t=>t.includes(old)),false,old);
}

// The gates say only what they do: what each gate's decision does, and where a change comes back.
async function honestBlogCopy(){
  const requests=[];let changed=null;
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});if(url==='/api/run-changes')return changed;return {};});f.loadRunner();voicesOn(f);
  const nodes=()=>descendants(f.get('studio-page')),text=()=>nodes().map(e=>e.textContent),all=()=>text().join('\n');
  const defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};f.set('defaults',defaults);
  // Each gate's lede says what its decision does.
  const stages=[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'draft'},{stage:'review',label:'Review',path:'derived/blog-review.md',status:'pending'},{stage:'package',label:'Handoff',path:'derived/blog-package.md',status:'pending'}];
  const found={id:'synthetic',title:'Synthetic blog',status:'waiting-for-approval',next:'draft',approval:'page',expected:'v1',enabled:true,directory:'/synthetic',seconds:600,engine:'codex',mode:'write',review_level:'step_by_step',decisions:[],brief:{goal:'Explain',audience:'Authors'},notes:{},stages};
  const shown={id:'synthetic',title:'Synthetic blog',name:'DRAFT.md',stage:'draft',label:'Draft',expected:'v1',status:'draft',content:'# Draft',notes:'',checks:[],previous:null,diff:[]};
  f.set('found',found);f.set('shown',shown);f.run("studio.screen='gate';studio.found=found;sGate(found,shown)");
  assert.ok(all().includes('Read the draft, or ask for changes.'),all());
  f.set('shown',{...shown,stage:'review',name:'blog-review.md',label:'Review'});f.set('found',{...found,next:'review',stages:stages.map(row=>row.stage==='draft'?{...row,status:'approved'}:row.stage==='review'?{...row,status:'draft'}:row)});f.run("sGate(found,shown)");
  assert.ok(all().includes('Read the review. To act on one of its findings, ask for changes to the draft.'),all());
  for(const gone of ['Use it to go on','handoff'])assert.equal(all().includes(gone),false,gone+' names nothing a finished check has');
  for(const old of ['polish the wording','return to the manuscript'])assert.equal(all().includes(old),false,old);
  // Ask for changes says what it does, and the toast where the change comes back.
  f.set('found',found);f.run("sChanges(found,'draft')");
  const sheet=()=>descendants(f.get('sheet')).map(e=>e.textContent);
  assert.ok(sheet().some(t=>t.includes('Ask for changes writes this stage again with your words.')),sheet().join('|'));
  changed={...found,status:'queued',enabled:true,stages:stages.map(row=>row.stage==='draft'?{...row,status:'pending'}:row),ahead:{steps_left:3,next_gate:'draft',next_stop:'Draft'}};
  descendants(f.get('sheet')).find(e=>e.id==='change-request').value='Shorter.';descendants(f.get('sheet')).find(e=>e.id==='change-request').listeners.input();
  await descendants(f.get('sheet')).find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.ok(descendants(f.get('toasts')).some(e=>e.textContent==='Your changes are noted. The next draft comes back for your review.'),descendants(f.get('toasts')).map(e=>e.textContent).join('|'));
  // Under Balanced the review is not a stop: it is written again and the run goes on.
  const balanced={...found,next:'review',review_level:'balanced',stages:stages.map(row=>row.stage==='draft'?{...row,status:'approved'}:row.stage==='review'?{...row,status:'draft'}:row)};
  f.set('found',balanced);f.run("sChanges(found,'review')");
  changed={...balanced,status:'queued',enabled:true,ahead:{steps_left:2,next_gate:'package',next_stop:'Handoff'}};
  descendants(f.get('sheet')).find(e=>e.id==='change-request').value='Name the risk.';descendants(f.get('sheet')).find(e=>e.id==='change-request').listeners.input();
  await descendants(f.get('sheet')).find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.ok(descendants(f.get('toasts')).some(e=>e.textContent==='Your changes are noted. The review is written again and the run goes on to the handoff, where you see it.'),descendants(f.get('toasts')).map(e=>e.textContent).join('|'));
}

// The pattern every studio shares: the run says what it is doing now and for how long, a retry says what it costs, a note reaches the next job
// without stopping, and a phone keeps one decision in the toolbar.
async function sharedPattern(){
  const requests=[];const found={id:'synthetic',title:'Synthetic blog',status:'working',next:'draft',approval:'page',expected:'version-1',enabled:true,directory:'/synthetic/articles/synthetic',seconds:600,engine:'codex',mode:'write',review_level:'balanced',ahead:{steps_left:2,next_gate:'draft',next_stop:'Draft',jobs:2,seconds:180,dollars:null,spent:'3 minutes; the assistant reported no cost'},decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},started_at:new Date(Date.now()-3*60000).toISOString(),notes:{},stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'pending'},{stage:'review',label:'Review',path:'REVIEW.md',status:'pending'}]};
  const f=fixture((url,options)=>{requests.push({url,options,data:options?.body?JSON.parse(options.body):null});if(url==='/api/upload')return f.run('studio.api_upload');return url.startsWith('/api/run?')?found:{...found,noted:'draft'};});f.loadRunner();voicesOn(f);
  const text=()=>descendants(f.get('studio-page')).map(e=>e.textContent);
  const defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};f.set('defaults',defaults);
  // The desk start's sources take every file at once and list each one with its text and role.
  {f.run("studio.options={settings:{defaults,review_level:'balanced'},sources:[],profiles:[],styles:[],agents:{codex:true}};studio.screen='desk-start';held={files:[],role:'material'};draw=()=>sPage(sFilesCard(held,sNode('p'),draw,()=>{}));draw()");
   const nodes=()=>descendants(f.get('studio-page')),byId=id=>nodes().find(e=>e.id===id);
   const picker=byId('files-input');assert.ok(picker,'the files picker');assert.equal(picker.multiple,true);
   assert.ok(byId('files-role'),'and asks what the files are for');assert.ok(byId('files-google'),'and takes a Google Doc');assert.ok(byId('files-link'),'and a link');
   let node=picker,inside=false;while(node){if(node.tagName==='details')inside=true;node=node.parent;}assert.equal(inside,false,'the files card is in plain view, not inside a disclosure');
   f.set('uploadedTwo',{files:[{filename:'messaging.md',source:{id:'m1',name:'messaging'},state:'ready',chars:900,note:''},{filename:'old-post.md',source:{id:'m2',name:'old post'},state:'ready',chars:2100,note:''}],receipts:[],state:'saved',next_step:'Every file has text.'});
   f.run("studio.api_upload=uploadedTwo");
   picker.files=[{name:'messaging.md',size:9,arrayBuffer:async()=>new TextEncoder().encode('Messaging').buffer},{name:'old-post.md',size:8,arrayBuffer:async()=>new TextEncoder().encode('Old post').buffer}];
   await picker.listeners.change();
   const upload=requests.filter(r=>r.url==='/api/upload');assert.equal(upload.length,1,'both files go up in one request');
   assert.deepEqual(upload[0].data.files.map(e=>e.filename),['messaging.md','old-post.md']);assert.equal(upload[0].data.purpose,'material');assert.equal(upload[0].data.keep,false,'nothing goes to the team library before Start');
   const titles=nodes().filter(e=>e.className==='row-title').map(e=>e.textContent);assert.deepEqual(titles,['messaging.md','old-post.md'],'every added file is listed: '+titles.join('|'));
   assert.ok(text().some(t=>/900 characters/.test(t))&&text().some(t=>/2,100 characters/.test(t)),'each with how much text it has');
   assert.ok(byId('files-role-m1')&&byId('files-role-m2'),'each with its role');
   assert.equal(f.run('studio.busy'),false,'the screen is free again after the upload');}
  // Settings no longer ask where to stop: the review level governs that.
  f.run("studio.settings={defaults,workspace:'/synthetic',shared_before:{}};studio.team={};studio.brand=null;sSettings()");
  assert.equal(descendants(f.get('studio-page')).some(e=>e.id==='settings-stop'),false);
  f.set('found',found);
  // Ask for changes says what it draws again, and what that took, before it is sent.
  f.set('found',{...found,status:'waiting-for-approval',stages:[found.stages[0],{...found.stages[1],status:'draft'},found.stages[2]],redo:{outline:{stages:['outline','draft','review'],says:'Drawn again: the outline and every step after it, 3 steps. Last time they took 12 minutes and about $1.40.'},draft:{stages:['draft','review'],says:'Drawn again: the draft and every step after it, 2 steps; this computer has no record of what they cost.'}}});
  f.run("sChanges(found,'draft')");
  {const sheet=()=>descendants(f.get('sheet')).map(e=>e.textContent);
   assert.ok(sheet().includes('Drawn again: the draft and every step after it, 2 steps; this computer has no record of what they cost.'),'the sheet prices the change: '+sheet().join('|'));
   const pick=descendants(f.get('sheet')).find(e=>e.id==='change-stage');pick.value='outline';pick.listeners.change();
   assert.ok(sheet().includes('Drawn again: the outline and every step after it, 3 steps. Last time they took 12 minutes and about $1.40.'),'and follows the stage chosen: '+sheet().join('|'));
   f.run('sCloseSheet()');}
  // Copy Markdown sits beside the download.
  const shown={id:found.id,title:found.title,name:'DRAFT.md',stage:'draft',label:'Draft',expected:found.expected,status:'draft',content:'# Draft',notes:'',checks:[],previous:null,diff:[]};
  f.set('shown',shown);f.run("studio.screen='gate';studio.found=found;sGate({...found,status:'waiting-for-approval'},shown)");
  assert.ok(descendants(f.get('studio-page')).some(e=>e.textContent==='Copy Markdown'));
  // A phone keeps one decision in the toolbar and folds the rest into the menu.
  // The run screen shows a finished editor's run only, with nothing under way to pause.
  f.run("window.matchMedia=query=>({matches:/max-width/.test(query)});studio.screen='run';sRun({...found,status:'complete',complete:true,next:null,enabled:false,error:'',editor_check:'revise',existing:true,team:true,driver:{here:true},stages:found.stages.map(row=>({...row,status:'approved'}))})");
  const actions=f.get('actions').children;
  assert.equal(actions.filter(e=>e.tagName==='button').length,1,'one action stays in the toolbar on a phone');
  assert.equal(actions[0].textContent,'Edit manuscript');
  const menu=actions.find(e=>e.tagName==='details');assert.equal(menu.className,'menu');
  assert.deepEqual(descendants(menu).filter(e=>e.className==='menu-item').map(e=>e.textContent),['Tools','Hand over','Record in team repository']);
  assert.equal(text().some(t=>/^(Pause|Resume|Try again|Stop)$/.test(t)),false,'no control of a step under way');
  f.run('delete window.matchMedia');
}


// Your files on the desk start: every file goes up at once with its role and says what each
// has, a role changes until Start, a Doc is one more file; and a finished revision's gate shows
// its checks, gaps and excerpts.
async function filesJourney(){
  const requests=[];let refuseRole=false;
  const defaults={engine:'codex',seconds:600,research:'supplied-only',tone:'Clear',author:''};
  let uploaded={files:[{filename:'notes.md',source:{id:'s1',name:'notes'},state:'ready',chars:1200,note:''},{filename:'scan.pdf',source:{id:'s2',name:'scan'},state:'pending',chars:0,note:'This computer has no PDF reader (pdftotext), so this PDF needs text.'}],receipts:[],state:'saved',next_step:'1 of 2 files have text.'};
  const found={id:'files',title:'From my files',status:'queued',next:'angles',approval:'page',expected:'a1',enabled:true,directory:'/synthetic',seconds:600,engine:'codex',mode:'from-files',review_level:'balanced',decisions:[],brief:{goal:'A team post',audience:'To be chosen with the angle.'},stages:[{stage:'angles',label:'Angles',path:'derived/blog-angles.md',status:'pending'}],excerpted:[]};
  const f=fixture((url,options)=>{requests.push({url,data:options?.body?JSON.parse(options.body):null});
    if(url==='/api/run-options')return {settings:{defaults,review_level:'balanced'},sources:[],profiles:[{id:'p1',name:'Avery',status:'confirmed'},{id:'p2',name:'Sam',status:'provisional'}],default_voice:{scope:'personal',profile:'p1',name:'Avery',revision:3,status:'confirmed'},agents:{codex:true}};
    if(url==='/api/source-role'&&refuseRole)return {__http:400,error:'A started blog read this file as facts; its role stays.'};
    if(url==='/api/upload')return (JSON.parse(options.body).files||[]).some(e=>e.google)?{files:[{filename:'Messaging Doc',source:{id:'s9',name:'Messaging Doc'},state:'ready',chars:4200,note:'All 3 tabs were read: “Overview”, “Messaging”, “FAQ”. Link one tab to read only that tab.',link:'https://docs.google.com/document/d/abc/edit'}]}:uploaded;
    if(url==='/api/source-role')return {id:JSON.parse(options.body).id,role:JSON.parse(options.body).role};
    if(url.startsWith('/api/run?'))return found;
    if(url.startsWith('/api/run-'))return found;
    return {items:[],total:0};});
  f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),text=()=>nodes().map(e=>e.textContent),byId=id=>nodes().find(e=>e.id===id);
  await f.run("sDeskBegin({have:'topic'})");
  // No mandatory post-type selection before intake.
  // Sources and settings is the third step, after what you have.
  f.run('studio.deskStart.step=0');await f.run('sDeskStart()');
  const picker=byId('files-input');
  assert.equal(picker.type,'file');assert.equal(picker.multiple,true);assert.match(picker.accept,/\.pdf/);
  assert.equal(byId('files-keep').checked,false,'files stay with this blog by default');
  assert.equal(byId('files-keep').parent.children[1].textContent,'Keep in the team library');
  assert.equal(byId('files-keep-hint').textContent,'Ticked ones go to the team library when you start.');
  {const ids=nodes().filter(e=>e.id).map(e=>e.id);assert.ok(ids.indexOf('files-keep')<ids.indexOf('files-input'),'Keep comes before the picker: '+ids.join('|'));}
  assert.equal(byId('files-google-hint').textContent,'Read with this computer’s Google sign-in.');
  // Each upload says what the files are for: facts by default, approved messaging, or an example of the kind of post.
  const role=()=>byId('files-role');
  assert.equal(role().tagName,'select');assert.equal(role().value,'material');
  assert.deepEqual(role().children.map(o=>[o.value,o.textContent]),[['material','Facts (may be quoted)'],['messaging','Approved messaging (the product’s own claims)'],['inspiration','Example of the kind of post']]);
  // Every chosen file goes up in one request, as material, each with its role, kept with this blog.
  picker.files=[{name:'notes.md',size:12,arrayBuffer:async()=>new TextEncoder().encode('Notes words.').buffer},{name:'scan.pdf',size:4,arrayBuffer:async()=>new TextEncoder().encode('%PDF').buffer}];
  await picker.listeners.change();
  const upload=requests.filter(r=>r.url==='/api/upload');
  assert.equal(upload.length,1);
  assert.deepEqual(upload[0].data.files.map(e=>e.filename),['notes.md','scan.pdf']);
  assert.deepEqual(upload[0].data.files.map(e=>e.purpose),['material','material']);
  assert.equal(upload[0].data.purpose,'material');assert.equal(upload[0].data.keep,false,'nothing goes to the library before Start');assert.equal(upload[0].data.analyze,false);
  assert.equal('author' in upload[0].data,false,'no author');assert.equal('kind' in upload[0].data,false,'no kind of post');
  assert.match(upload[0].data.operation,/^[0-9a-f]{32}$/);
  assert.ok(text().some(t=>/^1,200 characters · Just this blog$/.test(t)),'each file shows its extracted size and where it goes: '+text().join('|'));
  assert.ok(text().some(t=>/Needs text/.test(t)),'a file without text says so');
  assert.ok(text().some(t=>/no PDF reader/.test(t)),'and why');
  // A file's role can change until Start: the row's select calls source-role.
  const rowRole=()=>byId('files-role-s1');
  assert.equal(rowRole().value,'material');
  rowRole().value='inspiration';await rowRole().listeners.change();
  assert.deepEqual(requests.find(r=>r.url==='/api/source-role').data,{id:'s1',role:'example'});
  assert.equal(byId('files-role-s1').value,'inspiration','the row keeps the new role');
  byId('files-role-s1').value='messaging';await byId('files-role-s1').listeners.change();
  assert.deepEqual(requests.filter(r=>r.url==='/api/source-role').at(-1).data,{id:'s1',role:'messaging'},'approved messaging is its own role');
  byId('files-role-s1').value='material';await byId('files-role-s1').listeners.change();
  assert.deepEqual(requests.filter(r=>r.url==='/api/source-role').at(-1).data,{id:'s1',role:'facts'});
  assert.equal(f.run('studio.busy'),false,'the screen is free again after a role change');
  // A refused role change goes back to what it was and says why.
  refuseRole=true;byId('files-role-s1').value='inspiration';await byId('files-role-s1').listeners.change();refuseRole=false;
  assert.equal(byId('files-role-s1').value,'material','the row shows the role the file kept');
  assert.ok(text().some(t=>/its role stays/.test(t)),'and says why: '+text().join('|'));
  assert.equal(f.run('studio.busy'),false);
  // Example files go up with inspiration; the select applies to the next upload.
  role().value='inspiration';role().listeners.change();
  byId('files-input').files=[{name:'earlier.md',size:4,arrayBuffer:async()=>new TextEncoder().encode('Post').buffer}];
  await byId('files-input').listeners.change();
  assert.deepEqual(requests.filter(r=>r.url==='/api/upload').at(-1).data.files.map(e=>e.purpose),['inspiration']);
  byId('files-role').value='material';byId('files-role').listeners.change();
  // Ticked, the files added next go to the team library at Start; the upload keeps them here.
  byId('files-keep').checked=true;byId('files-keep').listeners.change();
  const first=uploaded;uploaded={...first,files:[{filename:'kept.md',source:{id:'s7',name:'kept'},state:'ready',chars:5,note:''}]};
  byId('files-input').files=[{name:'kept.md',size:4,arrayBuffer:async()=>new TextEncoder().encode('Kept').buffer}];
  await byId('files-input').listeners.change();
  assert.equal(requests.filter(r=>r.url==='/api/upload').at(-1).data.keep,false);
  assert.equal(f.run("studio.deskStart.files.find(file=>file.id==='s7').kept"),true);
  assert.ok(text().some(t=>/^5 characters · To the team library$/.test(t)),'a ticked file says where it goes: '+text().join('|'));
  // Keep in library: on by default, shown beside the picker and sent with each upload; a kept
  // copy is said on its row, and Only this blog sends none. It never changes team sharing.
  {const choice=byId('files-document-keep');assert.ok(choice,'the Keep in library choice');
   const options=()=>descendants(byId('files-document-keep')).filter(e=>e.tagName==='button');
   assert.deepEqual(options().map(o=>[o.textContent,o.attributes['aria-pressed']]),[['Keep a copy in the Document Library','true'],['Only this blog','false']]);
   assert.ok(descendants(choice).some(e=>/not shared with your team/.test(e.textContent)),'and says it stays local');
   {const ids=nodes().filter(e=>e.id).map(e=>e.id);assert.ok(ids.indexOf('files-document-keep')<ids.indexOf('files-input'),'the choice comes before the picker');}
   assert.equal(upload[0].data.document_library,true,'Keep in library is the default');
   uploaded={...first,files:[{filename:'lib.md',source:{id:'s8',name:'lib'},state:'ready',chars:5,note:'',document_library:{state:'kept',id:'lib-1',revision:1}}]};
   byId('files-input').files=[{name:'lib.md',size:4,arrayBuffer:async()=>new TextEncoder().encode('Kept').buffer}];
   await byId('files-input').listeners.change();
   assert.ok(text().some(t=>/^5 characters · To the team library · Also in the Document Library$/.test(t)),'a kept copy is said: '+text().join('|'));
   await options()[1].listeners.click();
   uploaded={...first,files:[{filename:'own.md',source:{id:'s9',name:'own'},state:'ready',chars:5,note:''}]};
   byId('files-input').files=[{name:'own.md',size:4,arrayBuffer:async()=>new TextEncoder().encode('Own').buffer}];
   await byId('files-input').listeners.change();
   assert.equal(requests.filter(r=>r.url==='/api/upload').at(-1).data.document_library,false,'Only this blog keeps no library copy');
   assert.deepEqual(options().map(o=>o.attributes['aria-pressed']),['false','true'],'the choice stays as set');
   // Taken off again, so the journey below keeps within the 20 files one blog takes.
   f.run("studio.deskStart.files=studio.deskStart.files.filter(file=>!['s8','s9'].includes(file.id))");}
  uploaded=first;
  // Large files go up in several requests, each under the page's request limit.
  const before=requests.filter(r=>r.url==='/api/upload').length,MiB=1024*1024;
  byId('files-input').files=[6,6,5].map((size,n)=>({name:'big'+n+'.md',size:size*MiB,arrayBuffer:async()=>new TextEncoder().encode('Big').buffer}));
  await byId('files-input').listeners.change();
  const parts=requests.filter(r=>r.url==='/api/upload').slice(before);
  assert.deepEqual(parts.map(r=>r.data.files.map(e=>e.filename)),[['big0.md'],['big1.md'],['big2.md']],'each request stays under the 15 MiB limit once encoded');
  assert.equal(new Set(parts.map(r=>r.data.operation)).size,parts.length,'each request has its own operation');
  const picker2=byId('files-input');picker2.files=[{name:'a.md',size:2*MiB,arrayBuffer:async()=>new TextEncoder().encode('a').buffer},{name:'b.md',size:2*MiB,arrayBuffer:async()=>new TextEncoder().encode('b').buffer}];
  await picker2.listeners.change();
  assert.deepEqual(requests.filter(r=>r.url==='/api/upload').at(-1).data.files.map(e=>e.filename),['a.md','b.md'],'small files still go up together');
  // A Google Doc link is one more file: read with this computer's Google sign-in.
  assert.equal(byId('files-google').type,'url');
  const docAdd=()=>byId('files-google-add'),asked=()=>requests.filter(r=>r.url==='/api/upload'&&r.data.files.some(e=>e.google));
  await docAdd().listeners.click();
  assert.equal(asked().length,0,'an empty link sends nothing');
  assert.ok(text().some(t=>/Paste a Google Doc link first/.test(t)),'and says what to do');
  byId('files-google').value='https://docs.google.com/document/d/abc/edit';
  await docAdd().listeners.click();
  assert.equal(asked().length,1);
  assert.deepEqual(asked()[0].data.files,[{google:'https://docs.google.com/document/d/abc/edit',purpose:'material'}],'a Doc has a role too');
  assert.equal(asked()[0].data.purpose,'material');assert.equal(asked()[0].data.keep,false);assert.match(asked()[0].data.operation,/^[0-9a-f]{32}$/);
  assert.ok(text().some(t=>/^Messaging Doc$/.test(t)),'the Doc is listed by its title: '+text().join('|'));
  assert.ok(text().some(t=>/Google Doc · 4,200 characters · All 3 tabs were read: “Overview”, “Messaging”, “FAQ”\. Link one tab/.test(t)),'with how much text it has and which tabs were read: '+text().join('|'));
  assert.equal(docAdd().disabled,false,'and another Doc can be added');
  // A finished revision's draft, read on its gate: its checks, gaps and excerpts.
  const waiting={...found,status:'complete',complete:true,next:null,mode:'revise',editor_check:'revise',existing:true,expected:'a2',stages:[{stage:'draft',label:'Draft',path:'DRAFT.md',status:'approved'},{stage:'review',label:'Review',path:'derived/blog-review.md',status:'approved'}],excerpted:['notes']};
  const shown={id:'files',title:'From my files',name:'DRAFT.md',stage:'draft',label:'Draft',expected:'a2',status:'approved',content:'# Draft\n\nRetries are a budget.',notes:'',checks:[],previous:null,diff:[],bundle:[]};
  f.set('waiting',waiting);f.set('shown',shown);
  f.run("studio.screen='gate';studio.found=waiting;sGate(waiting,shown)");
  const actions=()=>f.get('actions').children.map(e=>e.textContent);
  // Checked for you lists the passages a check found, under the check.
  f.set('copied',{...shown,checks:[{label:'Carried over from an example',passed:false,detail:['42 percent','https://example.invalid/launch']}]});
  f.run("sGate(waiting,copied)");
  const items=nodes().filter(e=>e.className==='check-detail quiet');
  assert.equal(items.length,1,'one detail list for the failing check');
  assert.deepEqual(items[0].children.map(e=>e.textContent),['42 percent','https://example.invalid/launch']);
  // What the author must supply before publishing is its own part of the aside, never in the writing.
  assert.ok(!text().includes('Needs you before publishing'),'no gaps, no heading');
  f.set('gapped',{...shown,gaps:['The confirmed release date.','A launch link.']});
  f.run("sGate(waiting,gapped)");
  const needs=nodes().find(e=>e.tagName==='h2'&&e.textContent==='Needs you before publishing');
  assert.ok(needs,'the gaps have their own heading: '+text().join('|'));
  assert.deepEqual(nodes().find(e=>e.className==='gap-items')?.children.map(e=>e.textContent),['The confirmed release date.','A launch link.']);
  f.run("sGate(waiting,shown)");
  assert.deepEqual(actions(),['Ask for changes'],'a finished run is read; nothing approves');
  assert.ok(text().some(t=>/notes was excerpted|excerpted/.test(t)),'the gate says which files were excerpted: '+text().join('|'));
}
// A real finish: a finished run has a Done
// card, Delete asks for the typed title and says what is running stops, Blogs lists what was
// recently deleted with Restore.
async function finishAndDelete(){
  const requests=[];
  const complete={id:'synthetic',title:'Synthetic blog',status:'complete',complete:true,next:null,approval:'page',expected:'version-3',enabled:false,directory:'/synthetic/articles/synthetic',seconds:600,engine:'codex',mode:'write',review_level:'step_by_step',decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},publication:null,stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'approved'},{stage:'package',label:'Handoff',path:'derived/blog-package.md',status:'approved'}]};
  const deleted=[{id:'synthetic',title:'Synthetic blog',deleted_at:new Date().toISOString(),until:new Date(Date.now()+30*86400000).toISOString()}];
  const f=fixture((url,options)=>{requests.push({url,data:options?.body?JSON.parse(options.body):null});
    if(url.startsWith('/api/run-file'))return {content:'# The draft',name:'DRAFT.md'};
    if(url.startsWith('/api/article'))return {expected:'detail-1',title:'Synthetic blog'};
    if(url==='/api/schedule')return {id:'synthetic',status:'saved'};
    if(url==='/api/blog-delete')return {deleted:true,title:'Synthetic blog',notice:null};
    if(url==='/api/blog-restore')return requests.at(-1).data.id==='desked'?{id:'desked',title:'Desk blog',restored:true,on_desk:true}:{id:'synthetic',restored:true};
    if(url.startsWith('/api/desk?'))return deskView({id:'desked',title:'Desk blog'});
    if(url.startsWith('/api/run?'))return url.includes('id=desked')?{id:'desked',on_desk:true}:{...complete,publication:'https://example.com/post'};
    if(url==='/api/runs')return {items:[],total:0,deleted};
    if(url.startsWith('/api/tools'))return {id:'synthetic',title:'Synthetic blog',has_manuscript:true,working:false,google:null,history:[],next_offset:null,jobs:[]};
    if(url.startsWith('/api/run-'))return complete;
    return {items:[],total:0};});
  f.loadRunner();f.set('found',complete);
  const text=()=>descendants(f.get('studio-page')).map(e=>e.textContent),sheet=()=>descendants(f.get('sheet'));
  // The Done card says whether Finish kept the blog in the team library, or why not.
  for(const [library,words] of [[{id:'kept',revision:1},'Kept in the team library, where the next blog can pick it as an example.'],[{reason:'it could not be saved here.'},'Not kept in the team library: it could not be saved here.']]){f.set('card',{...complete,library});f.run("studio.page=sPage(sDoneCard(card))");assert.ok(text().includes(words),words+': '+text().join('|'));}
  f.set('card',complete);f.run("sPage(sDoneCard(card))");assert.equal(text().some(t=>/team library/.test(t)),false,'nothing said without an outcome');
  // The Done card on a finished run.
  f.run("studio.screen='run';studio.id=found.id;sRun(found)");
  const done=descendants(f.get('studio-page')).find(e=>e.tagName==='section'&&e.children[0]&&e.children[0].textContent==='Done');
  assert.ok(done,'a finished run has a Done card: '+text().join('|'));
  const labels=descendants(done).filter(e=>e.tagName==='button').map(e=>e.textContent);
  for(const label of ['Copy Markdown','Download','Mark as published','Delete this blog'])assert.ok(labels.includes(label),label+' in '+labels.join('|'));
  assert.equal(descendants(done).find(e=>e.textContent==='Delete this blog').className,'button button-danger');
  const url=descendants(done).find(e=>e.id==='published-url');url.value='https://example.com/post';url.listeners.input();
  await descendants(done).find(e=>e.textContent==='Mark as published').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/schedule').data,{id:'synthetic',expected:'detail-1',stage:'published',confirm_stage:true,publication_url:'https://example.com/post'});
  assert.ok(text().some(t=>/Published at/.test(t)),'the card then says where it was published: '+text().join('|'));
  // Delete names the blog, says what is running stops, and waits for the typed title.
  f.run("sDeleteSheet({...found,status:'working'})");
  assert.ok(sheet().some(e=>e.textContent==='Delete Synthetic blog?'));
  assert.ok(sheet().some(e=>/running will stop/.test(e.textContent)),sheet().map(e=>e.textContent).join('|'));
  const confirm=sheet().find(e=>e.textContent==='Delete Synthetic blog');
  assert.equal(confirm.className,'button button-danger');assert.equal(confirm.disabled,true,'nothing is deleted until the title is typed');
  const typed=sheet().find(e=>e.id==='delete-title'),hint=()=>sheet().find(e=>e.id==='delete-title-hint');
  assert.equal(hint().hidden,true,'no hint before anything is typed');
  typed.value='Synthetic';typed.listeners.input();assert.equal(confirm.disabled,true);
  assert.equal(hint().hidden,false,'a partial title says it is not the title yet');assert.equal(hint().textContent,'Not the title yet.');
  typed.value='  synthetic  BLOG ';typed.listeners.input();assert.equal(confirm.disabled,false,'case and spacing do not matter');assert.equal(hint().hidden,true);
  typed.value='“Synthetic” blog';typed.listeners.input();assert.equal(confirm.disabled,true,'added characters still do not match');
  typed.value='Synthetic blog';typed.listeners.input();assert.equal(confirm.disabled,false);
  assert.equal(typed.attributes?.['aria-describedby']??typed.getAttribute?.('aria-describedby'),'delete-title-hint','the input points at its hint');
  await confirm.listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/blog-delete').data,{id:'synthetic',expected:'version-3',title:'Synthetic blog'});
  assert.equal(f.get('sheet').hidden,true);
  assert.equal(f.get('title').textContent,'Blogs','from its own screens, a deleted blog goes to Blogs');
  // Deleted from Home, Home is drawn again without it, and says so.
  f.run("studio.screen='home';studio.listing=[found];sHome();sDeleteSheet(found)");
  {const typedHome=sheet().find(e=>e.id==='delete-title');typedHome.value='Synthetic blog';typedHome.listeners.input();
  await sheet().find(e=>e.textContent==='Delete Synthetic blog').listeners.click();}
  assert.equal(f.get('sheet').hidden,true);assert.equal(f.get('title').textContent,'Home','a blog deleted from Home stays on Home');
  assert.ok(!text().includes('Synthetic blog'),'Home is drawn again without it: '+text().join('|'));
  assert.ok(descendants(f.get('toasts')).some(e=>e.textContent==='Deleted Synthetic blog.'),descendants(f.get('toasts')).map(e=>e.textContent).join('|'));
  // A stored title with curly quotes deletes when typed with plain ones.
  f.run("sDeleteSheet({...found,title:'The \u201cquoted\u201d blog'})");
  const quoted=sheet().find(e=>e.id==='delete-title'),quotedConfirm=sheet().find(e=>e.textContent==='Delete The \u201cquoted\u201d blog');
  assert.equal(quotedConfirm.disabled,true);quoted.value='the "quoted" blog';quoted.listeners.input();assert.equal(quotedConfirm.disabled,false,'plain quotes match curly ones');
  f.run('sCloseSheet()');
  // Tools offers Delete for a saved blog, and not without one.
  await f.run("sMoreTools('synthetic')");assert.ok(sheet().some(e=>e.textContent==='Delete this blog'&&!e.disabled));
  await f.run('sMoreTools()');assert.ok(sheet().some(e=>e.textContent==='Delete this blog'&&e.disabled));
  f.run('sCloseSheet()');
  // Blogs lists what was recently deleted, with Restore.
  await f.run('sReadList()');f.run("studio.screen='blogs';sBlogs()");
  assert.ok(text().some(t=>t==='Recently deleted (1)'),text().join('|'));
  await descendants(f.get('studio-page')).find(e=>e.textContent==='Restore').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/blog-restore').data,{id:'synthetic'});
  assert.ok(descendants(f.get('toasts')).some(n=>n.textContent==='Restored Synthetic blog. It stays stopped until you resume it.'));
  // A desk blog restored opens on the desk, with nothing to resume.
  deleted.splice(0,deleted.length,{id:'desked',title:'Desk blog',deleted_at:new Date().toISOString(),until:new Date(Date.now()+30*86400000).toISOString()});
  f.get('toasts').replaceChildren();
  await f.run('sReadList()');f.run("studio.screen='blogs';sBlogs()");
  await descendants(f.get('studio-page')).find(e=>e.textContent==='Restore').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/blog-restore').at(-1).data,{id:'desked'});
  assert.equal(f.run('studio.screen'),'desk');assert.equal(f.get('title').textContent,'Desk blog');
  assert.ok(descendants(f.get('toasts')).some(n=>n.textContent==='Restored Desk blog.'));
  assert.ok(!descendants(f.get('toasts')).some(n=>/stays stopped/.test(n.textContent)));
  // The run address of a desk blog opens the desk too.
  await f.run("sRoute('blogs')");await f.run("sRoute('run','desked')");
  assert.equal(f.run('studio.screen'),'desk');assert.equal(f.get('title').textContent,'Desk blog');
}

// Published posts from a list of links: the file name suggests the author, the check shows the
// site scope before anything is fetched, mixed sites ask for one, the import continues until
// every link is read, a different byline waits for the person, and learning the voice is next.
async function voiceLinksJourney(){
  const requests=[],links='# synthetic\nhttps://blog.example/team/one/\nhttps://blog.example/team/two/\n';
  const preview={status:'ready',author:'Avery Quinn',links:2,in_library:1,to_fetch:1,duplicates:1,comments:1,upgraded:0,unusable:0,skipped:[],left_out:1,shown_scope:'blog.example/team/',scope:'https://blog.example/team/',site:'blog.example',sites:[],posts:[{url:'https://blog.example/team/one/',status:'in-library',title:'One'},{url:'https://blog.example/team/two/',status:'new',title:null}],expected:'check-1'};
  const mixed={status:'choose-site',author:'Avery Quinn',problem:'These links come from 2 sites.',sites:[{site:'blog.example',shown:'blog.example/team/',links:2},{site:'other.example',shown:'other.example/blog/',links:1}]};
  const result=kept=>({operation:'x',author:'Avery Quinn',links:2,remaining:0,shown_scope:'blog.example/team/',counts:{imported:1,'in-library':1,failed:0,pending:0,mismatch:kept?0:1,no_text:0,samples:kept?2:1},samples:kept?['s1','s2']:['s1'],results:[{url:'https://blog.example/team/one/',status:'in-library',id:'s1',title:'One',byline:['Avery Quinn'],sample:true},{url:'https://blog.example/team/two/',status:'imported',id:'s2',title:'Two',byline:['Jordan Lee'],mismatch:true,sample:kept,kept}],sharing_message:'Saved in this workspace; no Team Hub selected.',next_step:'Next, learn or update the voice from these samples.'});
  let imports=0;
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/voices'))return {profiles:[],samples:[{id:'s1',name:'One',author:'Avery Quinn'},{id:'s2',name:'Two',author:'Avery Quinn'}]};
    if(url.startsWith('/api/styles'))return {styles:[],samples:[{id:'s1',name:'One',author:'Avery Quinn'},{id:'s2',name:'Two',author:'Avery Quinn'}],candidates:[],pending:[]};
    if(url==='/api/voice-links-preview')return data.purpose==='style-sample'?{...preview,author:data.author}:data.site?preview:mixed;
    if(url==='/api/voice-links-import'&&data.purpose==='style-sample')return {...result(true),author:data.author,purpose:'style-sample',results:result(true).results.map(({byline,mismatch,kept,...row})=>row),counts:{...result(true).counts,mismatch:0},next_step:'Next, learn or update a style from these examples.'};
    if(url==='/api/voice-links-import'){imports++;return imports===1?{...result(false),remaining:1,counts:{...result(false).counts,pending:1}}:result(data.keep.length>0);}
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),find=label=>sheet().find(e=>e.textContent===label),byId=id=>sheet().find(e=>e.id===id),has=pattern=>sheet().some(e=>pattern.test(e.textContent));
  await f.run('sVoiceTools()');
  // Links to posts are one of Create a voice's sources.
  await find('Create a voice').listeners.click();assert.equal(f.get('sheet').children[0].children[0].textContent,'Create a voice');
  await find('Add links to posts').listeners.click();
  const input=byId('voice-links-file');assert.equal(input.accept,'.txt,text/plain');
  input.files=[{name:'avery-quinn-blog-links.txt',size:200,text:async()=>links+'https://other.example/blog/three/\n'}];
  await input.listeners.change();
  assert.equal(byId('voice-links-author').value,'Avery Quinn','the file name suggests the author');
  assert.match(byId('voice-links-text').value,/other\.example/);assert.ok(has(/Read avery-quinn-blog-links\.txt/));
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.ok(find('Choose one site'),'mixed sites ask which one to use');
  await find('Use blog.example/team/ (2 links)').listeners.click();
  assert.equal(requests.filter(r=>r.url==='/api/voice-links-preview').at(-1).data.site,'blog.example');
  assert.ok(find('2 posts from blog.example/team/'));assert.ok(has(/^By Avery Quinn$/));
  assert.ok(has(/1 already in your reference library: reused, not fetched again/));
  assert.ok(has(/1 new page is fetched once from blog\.example\/team\//));assert.ok(has(/1 links from other sites are left out/));
  assert.equal(requests.some(r=>r.url==='/api/voice-links-import'),false,'checking imports nothing');
  await find('Import 2 posts').listeners.click();
  const sent=requests.filter(r=>r.url==='/api/voice-links-import');
  assert.equal(sent.length,2,'the import continues until every link is read');
  assert.equal(sent[0].data.operation,sent[1].data.operation);assert.equal(sent[0].data.expected,'check-1');assert.equal(sent[0].data.author,'Avery Quinn');
  assert.ok(find('1 of 2 posts are Avery Quinn’s voice samples'));
  assert.ok(has(/Already in your library · voice sample · byline Avery Quinn/));
  assert.ok(has(/Imported · byline names Jordan Lee, so it is left out/));
  const keep=sheet().find(e=>e.tagName==='input'&&e.type==='checkbox');keep.checked=true;keep.listeners.change();
  await find('Keep the ticked posts as samples').listeners.click();
  const last=requests.filter(r=>r.url==='/api/voice-links-import').at(-1).data;
  assert.deepEqual(last.keep,['https://blog.example/team/two/']);assert.equal(last.operation,sent[0].data.operation);assert.equal(last.retry,false);
  assert.ok(has(/kept as a sample/));assert.ok(has(/Voice learning reads up to twenty samples/));
  await find('Learn Avery Quinn’s voice').listeners.click();
  assert.equal(byId('learn-voice-name').value,'Avery Quinn');
  assert.deepEqual(JSON.parse(f.run('JSON.stringify(studio.voiceLearning.new.samples)')),['s1','s2']);
  assert.equal(sheet().filter(e=>e.tagName==='input'&&e.type==='checkbox'&&e.checked).length,2,'the imported samples are ticked for learning');
  assert.ok(requests.filter(r=>r.url.startsWith('/api/voice-links-')).every(r=>r.data.purpose==='voice-sample'),'voice links say they are voice samples');
  // Examples of a kind of writing: the same flow, named for the kind, with no byline check.
  requests.length=0;
  await f.run("sVoiceLinks({profiles:[],samples:[]},null,null,'style-sample')");
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Add links to examples');
  assert.equal(sheet().find(e=>e.tagName==='label'&&e.htmlFor==='voice-links-author').textContent,'What kind of writing is this?');
  assert.equal(byId('voice-links-author-hint').textContent,'For example, Product announcements.');
  const styleFile=byId('voice-links-file');styleFile.files=[{name:'avery-quinn-blog-links.txt',size:200,text:async()=>links}];await styleFile.listeners.change();
  assert.equal(byId('voice-links-author').value,'','a kind of writing is not named after the file');
  byId('voice-links-author').value='Product announcements';byId('voice-links-author').listeners.input();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(requests.find(r=>r.url==='/api/voice-links-preview').data.purpose,'style-sample');
  assert.equal(has(/names its author/),false,'no byline wording for examples');
  await find('Import 2 posts').listeners.click();
  assert.equal(requests.find(r=>r.url==='/api/voice-links-import').data.purpose,'style-sample');
  assert.equal(sheet().some(e=>/^Keep /.test(e.textContent)),false,'no byline keep for examples');
  await find('Learn a kind of post from these').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'New kind of post');
  assert.equal(byId('learn-style-name').value,'Product announcements');
  assert.deepEqual(sheet().filter(e=>e.type==='checkbox'&&e.checked).map(e=>e.value),['s1','s2'],'the imported examples are ticked');
}

// Add to the library: one sheet for files, links and a Google Doc with role, author and kind; a
// check first, then the add continues until every link is read; each post's own author groups
// the posts by byline, with rename, merge and set author; marking as samples is on by default
// and learning a group's voice still asks for permission.
async function libraryAddJourney(){
  const requests=[];let marked=false,renamed=false,adds=0,polls=0;
  const preview={status:'ready',role:'example',author:'*each',kind:'product-announcement',kind_name:'Product announcement',items:[{key:'post.html',kind:'file',title:'An earlier post',filename:'post.html',state:'ready',chars:1200,note:'',bylines:['Avery Quinn']},{key:'https://blog.example/team/a/',kind:'link',url:'https://blog.example/team/a/',site:'blog.example/team/',state:'new',chars:null,bylines:[],note:''},{key:'https://blog.example/team/b/',kind:'link',url:'https://blog.example/team/b/',site:'blog.example/team/',title:'B',state:'in-library',chars:null,bylines:['Sam Rivera'],note:''}],sites:[{site:'blog.example',scope:'https://blog.example/team/',shown:'blog.example/team/',links:2}],in_library:1,to_fetch:2,duplicates:0,comments:0,upgraded:0,unusable:0,skipped:[],expected:'check-1',next_step:'Check the items.'};
  const item=(id,extra)=>({id,kind:'link',url:'https://blog.example/team/'+id+'/',site:'blog.example/team/',status:'imported',title:id.toUpperCase(),author:null,bylines:[],role:'example',sample:false,revision:1,text:true,...extra});
  const result=()=>{const sam=renamed?'Samantha Rivera':'Sam Rivera',groups=[{author:'Darin Zook',ids:['a','f'],samples:marked?['a','f']:[],learnable:marked?['a','f']:[],count:2},{author:sam,ids:['b'],samples:marked?['b']:[],learnable:marked?['b']:[],count:1}];
    return {operation:'x',state:'saved',role:'example',author:'*each',kind:'product-announcement',kind_name:'Product announcement',items:[{id:'f',kind:'file',filename:'post.html',status:'imported',title:'An earlier post',author:'Darin Zook',bylines:['Darin Zook'],role:'example',sample:marked,revision:1,text:true},item('a',{author:'Darin Zook',sample:marked}),item('b',{author:sam,status:'in-library',sample:marked}),item('co',{bylines:['Avery Quinn','Jordan Lee']})],counts:{imported:3,'in-library':1,failed:0,pending:0,samples:marked?3:0},remaining:0,groups,held:[{id:'co',title:'CO',url:'https://blog.example/team/co/',bylines:['Avery Quinn','Jordan Lee'],reason:'Several bylines: Avery Quinn, Jordan Lee'}],next_step:'Mark the posts as voice samples.',sharing:'local-only',sharing_message:'Saved in this workspace; no Team Hub selected.',receipts:[]};};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/styles'))return {styles:[{id:'product-announcement',name:'Product announcement',kind:'seed',status:'confirmed',revision:1,summary:''},{id:'old',name:'Old',kind:'learned',status:'retired',revision:1,summary:''}],samples:[],candidates:[],pending:[]};
    if(url.startsWith('/api/voices'))return {profiles:[],samples:[{id:'a',name:'A',author:'Darin Zook'},{id:'f',name:'An earlier post',author:'Darin Zook'}],candidates:[],pending:[]};
    if(url==='/api/library-add-preview')return preview;
    // Adding is one request: a background job that fetches every batch itself (import_jobs.py).
    if(url==='/api/library-add'){adds++;return {background:true,job:{id:'f'.repeat(32),kind:'import',route:'library-add',label:'Adding to the library',status:'working',progress:'Adding to the library…',stoppable:true}};}
    if(url.startsWith('/api/tool-job?job=')){polls++;return polls===1?{id:'f'.repeat(32),kind:'import',status:'working',progress:'Added 2 of 4…',stoppable:true}:{id:'f'.repeat(32),kind:'import',status:'ready',result:result()};}
    if(url==='/api/library-add-author'){renamed=true;return result();}
    if(url==='/api/library-add-samples'){marked=true;return result();}
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),find=label=>sheet().find(e=>e.textContent===label),byId=id=>sheet().find(e=>e.id===id),has=pattern=>sheet().some(e=>pattern.test(e.textContent));
  await f.run('sLibraryAdd()');
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Add to the team library');
  const files=byId('library-add-files');assert.equal(files.multiple,true);assert.match(files.accept,/\.pdf/);
  assert.ok(byId('library-add-links')&&byId('library-add-links-file'),'links can be pasted or chosen as a file');assert.ok(byId('library-add-google'),'and a Google Doc link added');
  assert.equal(byId('library-add-who').value,'*each','each post’s own author by default');
  assert.equal(byId('library-add-author'),undefined,'so no name field shows');
  assert.deepEqual(byId('library-add-who').children.map(o=>[o.value,o.textContent]),[['*each','Each post’s own author'],['named','One author'],['','No author']]);
  byId('library-add-who').value='named';await byId('library-add-who').listeners.change();
  assert.ok(byId('library-add-author'),'one typed author remains a choice');
  // The larger sources sit under More ways to add: a whole blog or site, and one file to tag or start a blog.
  assert.ok(find('More ways to add'));
  await find('Import a blog or site').listeners.click();assert.equal(f.get('import-dialog').open,true,'Import old blogs is reached from Add to library');assert.equal(f.get('sheet').hidden,true);
  f.get('import-dialog').open=false;await f.run('sLibraryAdd()');
  await find('Upload one file').listeners.click();assert.equal(f.get('upload-dialog').open,true,'Upload is reached from Add to library');
  f.get('upload-dialog').open=false;await f.run('sLibraryAdd()');
  assert.deepEqual(byId('library-add-kind').children.map(o=>o.textContent),['No particular kind of post','Product announcement (starter)'],'retired kinds are left out');
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.ok(has(/Choose files, paste links/),'nothing chosen is refused on the page');assert.equal(requests.some(r=>r.url==='/api/library-add-preview'),false);
  files.files=[{name:'post.html',size:20,arrayBuffer:async()=>new TextEncoder().encode('<p>By Avery</p>').buffer}];await files.listeners.change();
  assert.ok(has(/1 chosen: post\.html/));
  byId('library-add-links').value='https://blog.example/team/a/\nhttps://blog.example/team/b/';byId('library-add-links').listeners.input();
  const role=sheet().find(e=>e.attributes['aria-label']==='Use these as');await role.children.find(e=>e.textContent==='Example of the kind of post').listeners.click();
  byId('library-add-who').value='*each';await byId('library-add-who').listeners.change();
  assert.equal(byId('library-add-author'),undefined,'each post’s own author needs no name');
  byId('library-add-kind').value='product-announcement';byId('library-add-kind').listeners.change();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const checked=requests.find(r=>r.url==='/api/library-add-preview').data;
  assert.deepEqual(checked.files.map(e=>e.filename),['post.html']);assert.equal(checked.role,'example');assert.equal(checked.author,'*each');assert.equal(checked.kind,'product-announcement');assert.match(checked.links,/team\/b\//);
  assert.ok(find('3 items'));assert.ok(has(/Example of the kind of post · Each post’s own author · Product announcement/));
  assert.ok(has(/1,200 characters · byline Avery Quinn/),'a file shows its size and byline');assert.ok(has(/New · fetched from blog\.example\/team\//));assert.ok(has(/Already in the library · byline Sam Rivera/));
  assert.ok(has(/1 already in the library/));assert.ok(has(/2 new pages are fetched once from blog\.example\/team\//));
  assert.equal(requests.some(r=>r.url==='/api/library-add'),false,'checking adds nothing');
  const progress=[];f.set('setTimeout',fn=>{progress.push(descendants(f.get('sheet')).find(e=>e.tagName==='button'&&/Add|Added/.test(e.textContent))?.textContent);Promise.resolve().then(fn);return 0;});
  await find('Add 3 items').listeners.click();
  const sent=requests.filter(r=>r.url==='/api/library-add');assert.equal(sent.length,1,'one request: the job adds every link, with no loop on the page');
  assert.equal(polls,2,'the page follows the job until it ends');assert.ok(progress.includes('Added 2 of 4…'),'and says how far it is: '+progress.join('|'));
  f.set('setTimeout',()=>0);
  assert.equal(sent[0].data.expected,'check-1');assert.equal(sent[0].data.author,'*each');assert.equal(sent[0].data.kind,'product-announcement');
  assert.ok(find('3 added · 1 already there · 0 failed'));
  assert.ok(find('Darin Zook · 2 posts'));assert.ok(find('Sam Rivera · 1 post'),'posts are grouped by author');
  assert.ok(has(/Several bylines: Avery Quinn, Jordan Lee/),'a co-authored post is held');
  assert.ok(find('Create voices for every author'),'the result offers a voice for every author');
  assert.equal(byId('library-add-mark').checked,true,'marking as samples is on by default');
  assert.equal(find('Learn Darin Zook’s voice'),undefined,'nothing to learn from until the posts are samples');
  const operation=sent[0].data.operation;
  byId('library-add-rename-1').value='Samantha Rivera';byId('library-add-rename-1').listeners.input();await sheet().filter(e=>e.textContent==='Rename')[1].listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-add-author').at(-1).data,{operation,ids:['b'],author:'Samantha Rivera'});
  assert.ok(find('Samantha Rivera · 1 post'),'the group is renamed');
  byId('library-add-merge-1').value='Darin Zook';byId('library-add-merge-1').listeners.change();await sheet().filter(e=>e.textContent==='Merge')[1].listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-add-author').at(-1).data,{operation,ids:['b'],author:'Darin Zook'},'merging gives the group the other author');
  byId('library-add-held-co').value='Casey Park';byId('library-add-held-co').listeners.input();await find('Set author').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-add-author').at(-1).data,{operation,ids:['co'],author:'Casey Park'});
  await find('Mark as samples').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-add-samples').at(-1).data,{operation});
  assert.ok(has(/Added · by Darin Zook · voice sample/));
  await find('Learn Darin Zook’s voice').listeners.click();
  assert.equal(byId('learn-voice-name').value,'Darin Zook');
  assert.deepEqual(sheet().filter(e=>e.type==='checkbox'&&e.value&&e.checked).map(e=>e.value),['a','f'],'the group’s samples are ticked');
  assert.ok(!byId('learn-voice-permission').checked,'learning still asks for permission');
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(requests.some(r=>r.url==='/api/tool-action'),false,'no learning job without the confirmation');
  assert.ok(has(/Confirm sample permissions/));
  // A failed link is fetched again only when asked, with the same operation.
  assert.equal(find('Try the failed links again'),undefined,'no retry without a failure');
  f.run("studio.libraryAdd.result={...studio.libraryAdd.result,counts:{...studio.libraryAdd.result.counts,failed:1},items:[...studio.libraryAdd.result.items,{kind:'link',url:'https://blog.example/team/gone/',status:'failed',reason:'Source returned HTTP 404.'}]};sLibraryAddResult(studio.libraryAdd)");
  assert.ok(has(/Not added: Source returned HTTP 404\./));
  f.set('setTimeout',fn=>{Promise.resolve().then(fn);return 0;});
  await find('Try the failed links again').listeners.click();f.set('setTimeout',()=>0);
  const retried=requests.filter(r=>r.url==='/api/library-add').at(-1).data;
  assert.equal(retried.retry,true);assert.equal(retried.operation,operation,'the same operation');assert.equal(retried.expected,'check-1');
}

// Slow imports and Google calls as background jobs (import_jobs.py): the caller gets what the
// request used to answer, or its refusal with the same status, code and words; the toast says
// what the job is doing, with Stop only where stopping is safe; a stopped job is said as such.
async function importJobs(){
  const requests=[],job=(extra)=>({id:'a'.repeat(32),kind:'import',label:'Reading the Google Doc',status:'working',progress:'Reading the Google Doc…',stoppable:true,...extra});
  let answers=[];
  const f=fixture((url,options)=>{requests.push({url,data:options?.body?JSON.parse(options.body):null});
    if(url==='/api/google-preview'||url==='/api/desk-google-send')return {background:true,job:job(url==='/api/desk-google-send'?{label:'Sending to the Google Doc',progress:'Sending to the Google Doc…',stoppable:false}:{})};
    if(url==='/api/import-stop')return job({status:'cancelled',error:'Stopped. Nothing was changed.',stoppable:false});
    if(url.startsWith('/api/tool-job?'))return answers.shift();
    return {items:[],total:0};});
  f.loadRunner();
  const toasts=()=>descendants(f.get('toasts'));
  let tick=null;f.set('setTimeout',fn=>{tick=fn;return 0;});
  const settle=async()=>{for(let n=0;n<30;n++)await Promise.resolve();};
  const step=async()=>{await settle();const go=tick;tick=null;if(go)go();await settle();};
  // A preview: the toast says what it does, with Stop; the answer is the request's own.
  answers=[job({progress:'Reading the Google Doc…'}),job({status:'ready',result:{status:'preview',title:'A Doc'}})];
  const preview=f.run("api('google-preview',{url:'https://docs.google.com/document/d/x/edit'})");
  await step();
  assert.ok(toasts().some(e=>e.textContent==='Reading the Google Doc…'),'the toast says what it is doing');
  assert.equal(toasts().find(e=>e.tagName==='button'&&e.textContent==='Stop').hidden,false,'Stop is offered');
  await step();
  assert.deepEqual(JSON.parse(JSON.stringify(await preview)),{status:'preview',title:'A Doc'},'the answer is what the request answered');
  assert.equal(toasts().length,0,'the toast goes when it ends');
  // A refusal keeps its status, code and words.
  answers=[job({status:'failed',error:'This blog changed. Reload it.',error_status:409,error_reply:{error:'This blog changed. Reload it.',code:'stale'}})];
  const refused=f.run("api('google-preview',{url:'u'}).then(()=>null,error=>({message:error.message,status:error.status,code:error.code}))");
  await step();
  assert.deepEqual(JSON.parse(JSON.stringify(await refused)),{message:'This blog changed. Reload it.',status:409,code:'stale'});
  // A send has no Stop: it changes the Doc as it goes.
  answers=[job({label:'Sending to the Google Doc',progress:'Sending to the Google Doc…',stoppable:false}),job({status:'ready',result:{status:'verified-pending'}})];
  const sent=f.run("api('desk-google-send',{id:'b',plan:'p',confirmed:true})");
  await step();
  assert.equal(toasts().find(e=>e.tagName==='button'&&e.textContent==='Stop').hidden,true,'no Stop for a send');
  await step();assert.equal((await sent).status,'verified-pending');
  // Over an open sheet the toast rises above the sheet's actions at its foot (the ui-kit's
  // --foot-lift), and the lift goes with the toast.
  f.run("window.innerHeight=800;document.body={style:{props:{},setProperty(k,v){this.props[k]=v;},removeProperty(k){delete this.props[k];}}}");
  const sheetNode=f.get('sheet');sheetNode.hidden=false;
  const footButton=f.run("document.createElement('button')");footButton.getBoundingClientRect=()=>({top:740,bottom:784,height:44});sheetNode.replaceChildren(footButton);
  answers=[job({}),job({status:'ready',result:{status:'preview'}})];
  const lifted=f.run("api('google-preview',{url:'u'})");
  await step();
  assert.equal(f.run("document.body.style.props['--foot-lift']"),'68px','the toast sits above the sheet’s foot');
  await step();await lifted;
  assert.equal(f.run("document.body.style.props['--foot-lift']"),undefined,'and comes down when it goes');
  sheetNode.hidden=true;sheetNode.replaceChildren();
  // Stop: the page asks the server, and the caller hears that it stopped.
  answers=[job({}),job({status:'cancelled',error:'Stopped. Nothing was changed.'})];
  const stopped=f.run("api('google-preview',{url:'u'}).then(()=>null,error=>({message:error.message,stopped:error.stopped}))");
  await step();
  await toasts().find(e=>e.tagName==='button'&&e.textContent==='Stop').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/import-stop').map(r=>r.data),[{job:'a'.repeat(32)}]);
  await step();
  assert.deepEqual(JSON.parse(JSON.stringify(await stopped)),{message:'Stopped. Nothing was changed.',stopped:true});
}

// The Document Library handoff (#514): library=<id>@<revision> opens New blog with that revision
// said in words and taken only at Start; a hidden or unreadable one is said and left out; a kept
// blog offers Continue in another studio only when Marketing Studio gives a link; a folder or a
// Drive folder link goes to files-intake with the header that says the page is on this computer.
async function documentLibraryHandoff(){
  const requests=[];let item={id:'launch-facts',revision:2,title:'Launch facts',state:'readable',hidden:false};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data,headers:options?.headers||{}});
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''}},sources:[],profiles:[],styles:[],agents:{codex:true}};
    if(url==='/api/document-library-document')return item.missing?{__http:400,error:'That document is not in the library.'}:item;
    if(url==='/api/document-library-take')return {files:[{filename:'Launch facts',source:{id:'lib1'},state:'ready',chars:900,role:data.picks[0].role,note:'From the Document Library, revision 2'}],state:'saved',receipts:[]};
    if(url==='/api/desk-create')return {...deskView({id:'created'}),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return deskView({id:'created'});
    if(url==='/api/files-intake')return {files:[{filename:'Plans - Launch.md',source:{id:'fold1'},state:'ready',chars:400,note:''}],state:'saved',receipts:[],said:'2 documents were added from Launch.',next:null,skipped:[]};
    return {items:[],total:0};});
  f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),texts=()=>nodes().map(n=>n.textContent);
  // Each start below is a new one: no unfinished form is left to ask about replacing.
  const fresh=async()=>{f.run('studio.deskStart=null');await f.run('sBlogIntake().discard()');};
  // The link's value is checked as the Document Library names a document.
  assert.deepEqual(JSON.parse(JSON.stringify(f.run("libraryPick('#tok&library=launch-facts@2')"))),{id:'launch-facts',revision:2});
  for(const bad of ['#tok&library=Launch@2','#tok&library=a@0','#tok&library=a@1001','#tok&library=a','#tok&library=../x@1'])assert.deepEqual(JSON.parse(JSON.stringify(f.run('libraryPick('+JSON.stringify(bad)+')'))),{invalid:true},bad);
  assert.equal(f.run("libraryPick('#tok&resume=x')"),null);
  // A readable revision: New blog says where it starts from, and nothing is taken or made yet.
  await f.run("sDeskFromLibrary({id:'launch-facts',revision:2})");
  assert.ok(texts().includes('Starting from: Launch facts, from the Document Library'),texts().join('|').slice(0,400));
  assert.deepEqual(requests.filter(r=>r.url==='/api/document-library-document').map(r=>r.data),[{id:'launch-facts',revision:2}]);
  assert.equal(requests.some(r=>/document-library-take|desk-create/.test(r.url)),false,'nothing is made before Start');
  const role=nodes().find(n=>n.id==='desk-library-start-role');role.value='messaging';role.listeners.change();
  f.run("Object.assign(studio.deskStart,{title:'Launch post',point:'What the launch changes.'})");
  await f.run('sDeskGo(studio.deskStart)');
  const take=requests.findIndex(r=>r.url==='/api/document-library-take'),made=requests.findIndex(r=>r.url==='/api/desk-create');
  assert.ok(take>=0&&made>take,'taken at Start, before the blog is made');
  assert.deepEqual(requests[take].data.picks,[{id:'launch-facts',revision:2,role:'messaging'}]);
  assert.deepEqual(requests[made].data.sources,['lib1'],'the blog starts with it as a source');
  // Hidden, gone or unreadable: said plainly, and New blog opens without it.
  await fresh();item={...item,hidden:true};
  await f.run("sDeskFromLibrary({id:'launch-facts',revision:2})");
  assert.ok(texts().some(t=>/“Launch facts” was removed from the Document Library, so New blog opens without it\./.test(t)));
  assert.equal(nodes().find(n=>/removed from the Document Library/.test(n.textContent||'')&&n.tagName==='p').className,'decision-notice','said at the top, as a notice');
  assert.ok(!f.run('studio.deskStart.libraryStart'));
  // An item that cannot be used never asks to replace an unfinished form: it opens as it is.
  await fresh();await f.run("sDeskBegin({step:0,title:'My unfinished post'})");
  await f.run("Object.assign(studio.deskStart,{title:'My unfinished post'});sDeskKeep(studio.deskStart,false)");
  f.run('studio.deskStart=null');
  await f.run("sDeskFromLibrary({id:'launch-facts',revision:2})");
  assert.ok(!texts().some(t=>/Replace the unfinished blog form/.test(t)),'no replace question for nothing to start from');
  assert.equal(f.run('studio.deskStart.title'),'My unfinished post','the saved form is kept');
  assert.ok(texts().some(t=>/was removed from the Document Library/.test(t)));
  await fresh();item={...item,hidden:false,state:'needs-text'};
  await f.run("sDeskFromLibrary({id:'launch-facts',revision:2})");
  assert.ok(texts().some(t=>/cannot be read in the Document Library/.test(t)));
  await fresh();item={missing:true};
  await f.run("sDeskFromLibrary({id:'launch-facts',revision:2})");
  assert.ok(texts().some(t=>/not in the Document Library on this computer/.test(t)));
  await fresh();
  await f.run('sDeskFromLibrary({invalid:true})');
  assert.ok(texts().some(t=>/could not be read, so New blog opens without it/.test(t)));
  // Continue in another studio: only for a kept blog, and only with Marketing Studio's link.
  const actions=view=>f.run('sDeskShareActions({view:'+JSON.stringify(view)+',id:"created"})').map(n=>n.textContent);
  f.set('StudioShell',{continueLink:({id,revision})=>'http://127.0.0.1:9/#token=k&continue='+id+'@'+revision});
  assert.ok(!actions(deskView()).includes('Continue in another studio'),'not before it is kept');
  const kept=deskView({document_library:{id:'blog-launch',revision:3,title:'Launch post'}});
  assert.ok(actions(kept).includes('Continue in another studio'));
  const link=f.run('sDeskShareActions({view:'+JSON.stringify(kept)+',id:"created"})').find(n=>n.textContent==='Continue in another studio');
  assert.equal(link.href,'http://127.0.0.1:9/#token=k&continue=blog-launch@3');
  assert.ok(f.run('sDeskShareActions({view:'+JSON.stringify({...kept,brief:true})+',id:"created"})').some(n=>n.textContent==='Continue in another studio'),'a kept brief too');
  // Edited after being kept: the copy is said to be older, and Continue names the revision it opens.
  const older=deskView({document_library:{id:'blog-launch',revision:3,title:'Launch post',older:true}});
  assert.equal(f.run('sDeskKeptWords('+JSON.stringify(older)+')'),'Kept in the Document Library · revision 3, older than the draft');
  assert.ok(actions(older).includes('Continue in another studio with revision 3 (older than the draft)'),actions(older).join('|'));
  f.set('StudioShell',{continueLink:()=>null});
  assert.ok(!actions(kept).includes('Continue in another studio'),'not when Blog Studio runs alone');
  assert.equal(f.run('sDeskKeptWords('+JSON.stringify(kept)+')'),'Kept in the Document Library · revision 3');
  // A folder on this computer or a Google Drive folder link: one request, with the local header.
  f.run("studio.team={joined:false};globalThis.handoffDraft={files:[],fileMethod:'files'};document.getElementById('studio-page').replaceChildren(sFilesCard(handoffDraft,document.createElement('p'),()=>{},()=>{}))");
  const folder=nodes().find(n=>n.id==='files-folder');folder.value='/Users/someone/Launch';
  await nodes().find(n=>n.id==='files-folder-add').listeners.click();
  const sent=requests.filter(r=>r.url==='/api/files-intake').at(-1);
  assert.equal(sent.data.folder,'/Users/someone/Launch');assert.equal(sent.data.room,20);assert.equal(sent.headers['X-Blog-Studio-Local'],'1');
  assert.equal('local' in sent.data,false,'the page never says itself that it is local');
  assert.deepEqual(JSON.parse(f.run('JSON.stringify(handoffDraft.files.map(file=>file.filename))')),['Plans - Launch.md']);
  assert.equal(f.run('handoffDraft.problem'),'2 documents were added from Launch.');
  assert.match(nodes().find(n=>n.id==='files-input').accept,/\.xlsx/,'a workbook can be chosen');
  // The picker is a tablist: each tab controls its labelled panel, arrow keys, Home and End move.
  const tablist=nodes().find(n=>n.attributes?.role==='tablist');
  assert.equal(tablist.attributes['aria-labelledby'],'files-tabs-label');
  const tabs=tablist.children.filter(n=>n.attributes?.role==='tab');
  assert.deepEqual(tabs.map(t=>[t.textContent,t.attributes['aria-selected'],t.tabIndex]),[['This computer','false',-1],['Team library','false',-1],['Upload','true',0],['Paste or link','false',-1]]);
  for(const tab of tabs){const panel=nodes().find(n=>n.id===tab.attributes['aria-controls']);assert.equal(panel.attributes.role,'tabpanel');assert.equal(panel.attributes['aria-labelledby'],tab.id);assert.equal(panel.hidden,tab.attributes['aria-selected']!=='true');}
  const key=(tab,name)=>tab.listeners.keydown({key:name,preventDefault(){}});
  key(tabs[2],'ArrowRight');assert.equal(tabs[3].attributes['aria-selected'],'true');assert.equal(tabs[3].focused,true,'focus moves with the choice');
  assert.equal(nodes().find(n=>n.id==='files-panel-other').hidden,false);assert.equal(nodes().find(n=>n.id==='files-panel-files').hidden,true);
  key(tabs[3],'ArrowRight');assert.equal(tabs[0].attributes['aria-selected'],'true','it wraps around');
  key(tabs[0],'End');assert.equal(tabs[3].attributes['aria-selected'],'true');key(tabs[3],'Home');assert.equal(tabs[0].attributes['aria-selected'],'true');
  key(tabs[0],'ArrowLeft');assert.equal(tabs[3].attributes['aria-selected'],'true');
  assert.equal(f.run('handoffDraft.fileMethod'),'other','the choice is kept with the form');
  // Before setup the item is kept for after it, and Home then opens New blog with it.
  f.run("sessionStorage.setItem('blog-studio-library-start',JSON.stringify({id:'launch-facts',revision:2}))");
  assert.deepEqual(JSON.parse(JSON.stringify(f.run('sLibraryWaiting()'))),{id:'launch-facts',revision:2});
  assert.equal(f.run('sLibraryWaiting()'),null,'taken once');
  assert.equal(requests.filter(r=>r.url==='/api/upload').some(r=>r.headers['X-Blog-Studio-Local']),false,'only the folder intake carries it');
}

// Issue 260: Add to the team library sends large sets in groups that each fit a request (the
// page and the phone link take at most 15 MiB), read back as one; one library vocabulary on
// the sources card; Team library rows with one status in words; and Status through the phone
// link saying where commands are run.
async function libraryWordsAndBatches(){
  const requests=[];let previews=0,adds=0;
  const preview=data=>{previews++;return {status:'ready',role:'facts',author:'*each',kind:'',kind_name:'',expected:'check-'+previews,items:data.files.filter(f=>f.filename).map(f=>({key:f.filename,kind:'file',title:f.filename,filename:f.filename,state:'ready',chars:f.content.length,note:'',bylines:['Avery Quinn']})).concat(data.links?[{key:'https://blog.example/a/',kind:'link',url:'https://blog.example/a/',site:'blog.example/',state:'new',chars:null,bylines:[],note:''}]:[]),in_library:0,to_fetch:data.links?1:0,duplicates:0,unusable:0,sites:data.links?[{shown:'blog.example/'}]:[]};};
  const result=data=>{adds++;const ids=data.files.map(f=>f.filename);return {operation:data.operation,state:'saved',role:'facts',author:'*each',kind:'',items:ids.map(id=>({id,kind:'file',filename:id,status:'imported',title:id,author:'Avery Quinn',bylines:['Avery Quinn'],role:'facts',sample:false,revision:1,text:true})),counts:{imported:ids.length,'in-library':0,failed:0,pending:0,samples:0},remaining:0,groups:[{author:'Avery Quinn',ids,samples:[],learnable:[],count:ids.length}],held:[],sharing_message:'',next_step:'Done.'};};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data,size:options?.body?.length||0});
    if(url.startsWith('/api/styles'))return {styles:[],samples:[],candidates:[],pending:[]};
    if(url==='/api/library-add-preview')return preview(data);
    if(url==='/api/library-add')return result(data);
    if(url==='/api/library-add-author')return {...result({files:data.ids.map(id=>({filename:id})),operation:data.operation}),groups:[{author:data.author,ids:data.ids,samples:[],learnable:[],count:data.ids.length}]};
    return {items:[],total:0};});
  f.loadRunner();
  const sheet=()=>descendants(f.get('sheet')),has=pattern=>sheet().some(e=>pattern.test(e.textContent||''));
  // Three files of 6 MiB each, already read as base64: together far over one request.
  f.run("studio.libraryAdd=null;const held=sLibraryAddHeld();held.links='https://blog.example/a/';held.files=['one.md','two.md','three.md'].map(name=>({filename:name,content:'A'.repeat(8*1024*1024)}))");
  await f.run('sLibraryAdd()');
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Add to the team library');
  assert.ok(has(/3 chosen: one\.md, two\.md, three\.md\. They are sent in 3 groups\./),'the sheet says the files go in groups');
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const checks=requests.filter(r=>r.url==='/api/library-add-preview');
  assert.equal(checks.length,3,'each group is checked on its own');
  assert.ok(checks.every(r=>r.size<15*1024*1024),'and every request fits the page and the phone link');
  assert.deepEqual(checks.map(r=>[r.data.files.map(f=>f.filename),!!r.data.links]),[[['one.md'],true],[['two.md'],false],[['three.md'],false]],'the links go with the first group only');
  assert.ok(sheet().some(e=>e.textContent==='4 items'),'read back as one check');
  assert.ok(has(/too large to send together, so they go in 3 groups/));
  await sheet().find(e=>e.textContent==='Add 4 items').listeners.click();
  const sent=requests.filter(r=>r.url==='/api/library-add');
  assert.equal(sent.length,3);assert.ok(sent.every(r=>r.size<15*1024*1024));
  assert.equal(new Set(sent.map(r=>r.data.operation)).size,3,'each group is its own add');
  assert.deepEqual(sent.map(r=>r.data.expected),['check-1','check-2','check-3'],'each against its own check');
  assert.ok(sheet().some(e=>e.textContent==='3 added · 0 already there · 0 failed'),'the result counts every group');
  assert.ok(sheet().some(e=>e.textContent==='Avery Quinn · 3 posts'),'authors are grouped across groups');
  // Renaming an author renames it in each group's own add.
  const rename=sheet().find(e=>e.id==='library-add-rename-0');rename.value='Avery Q. Quinn';rename.listeners.input();
  await sheet().find(e=>e.textContent==='Rename').listeners.click();
  const renamed=requests.filter(r=>r.url==='/api/library-add-author');
  assert.deepEqual(renamed.map(r=>[r.data.operation,r.data.ids]),sent.map(r=>[r.data.operation,[r.data.files[0].filename]]));
  // The sources card: one library vocabulary, and one option marked as chosen.
  f.run("studio.team={joined:false};globalThis.sourcesDraft={files:[]};document.getElementById('studio-page').replaceChildren(sFilesCard(sourcesDraft,document.createElement('p'),()=>{},()=>{},{empty:'No sources yet. Later rewrites will read what you add.'}))");
  const card=descendants(f.get('studio-page'));
  const group=card.find(n=>n.attributes?.role==='tablist');
  // One clear picker: This computer, Team library and Upload as tabs, then pasting, a Doc or a link.
  assert.equal(group.dataset.count,'4');assert.equal(group.children.filter(n=>n.attributes?.['aria-selected']==='true').length,1,'exactly one option is chosen');
  assert.deepEqual(group.children.filter(n=>n.tagName==='button').map(n=>n.textContent),['This computer','Team library','Upload','Paste or link']);
  assert.equal(group.children.find(n=>n.attributes?.['aria-selected']==='true').textContent,'Upload','Upload stays the first choice shown');
  assert.ok(!group.children.some(n=>n.textContent==='Library'),'no bare library');
  assert.ok(card.some(n=>n.textContent==='No sources yet. Later rewrites will read what you add.'),'the desk sheet says desk words');
  // Each tab says in one short line what is there; no long paragraph about both libraries.
  const tabs=card.filter(n=>/\bsource-tab\b/.test(n.className||''));
  assert.equal(tabs.length,4,'one panel per tab');assert.equal(tabs.filter(n=>!n.hidden).length,1,'only the chosen one shows');
  for(const tab of tabs){const line=tab.children[0];assert.match(line.className,/field-hint/);assert.ok(line.textContent.length<=120,'one short line: '+line.textContent);}
  assert.ok(!card.some(n=>/The team library holds posts your team writes from/.test(n.textContent||'')),'the long paragraph is gone');
  // Nothing a person could add before is lost: every way is still there.
  const ids=card.map(n=>n.id);
  for(const id of ['files-input','files-text','files-google','files-google-add','files-link','files-link-add','files-links-file','files-document-library','files-team-library'])assert.ok(ids.includes(id),'still offered: '+id);
  // An older choice (the libraries were one tab; paste, Doc and link three) opens its new tab.
  for(const [was,now] of [['library','This computer'],['paste','Paste or link'],['google','Paste or link'],['link','Paste or link']]){
    f.run("sourcesDraft.fileMethod='"+was+"';document.getElementById('studio-page').replaceChildren(sFilesCard(sourcesDraft,document.createElement('p'),()=>{},()=>{}))");
    const chosen=descendants(f.get('studio-page')).find(n=>n.attributes?.role==='tablist').children.find(n=>n.attributes?.['aria-selected']==='true');
    assert.equal(chosen.textContent,now,was+' opens '+now);
  }
  f.run("sourcesDraft.fileMethod='computer';document.getElementById('studio-page').replaceChildren(sFilesCard(sourcesDraft,document.createElement('p'),()=>{},()=>{}))");
  const shownTab=()=>descendants(f.get('studio-page')).find(n=>/\bsource-tab\b/.test(n.className||'')&&!n.hidden);
  assert.deepEqual(descendants(shownTab()).filter(n=>n.tagName==='button').map(n=>n.textContent),['Choose from the Document Library']);
  assert.match(shownTab().children[0].textContent,/every studio on this computer\. Not shared with your team/);
  f.run("sourcesDraft.fileMethod='team';document.getElementById('studio-page').replaceChildren(sFilesCard(sourcesDraft,document.createElement('p'),()=>{},()=>{}))");
  assert.deepEqual(descendants(shownTab()).filter(n=>n.tagName==='button').map(n=>n.textContent),['Choose from the team library']);
  assert.ok(/On this computer only until you join a Team Hub/.test(shownTab().children[0].textContent),'what team means without a Hub');
  const keep=descendants(f.get('studio-page')).find(n=>n.id==='files-document-keep');
  assert.deepEqual(descendants(keep).filter(n=>n.tagName==='button').map(n=>n.textContent),['Keep a copy in the Document Library','Only this blog']);
  // Team library rows: one status in words, never a raw state.
  assert.equal(f.run("libraryStatus({library:{curation:'ready'},analysis:{status:'needs-analysis'}})"),'Readable · not analyzed yet');
  assert.equal(f.run("libraryStatus({library:{},status:'ready',analysis:{status:'ready'}})"),'Readable · analyzed');
  assert.equal(f.run("libraryStatus({library:{curation:'pending'}})"),'Pending extraction');
  // Status through the phone link: commands are run on the computer running Marketing Studio.
  f.run("studio.computer={checks:[{label:'Codex',detail:'Not signed in. Run gh auth status to check Hub access.',next_step:'Run codex login, then check again.',status:'action'}]};studio.settings={workspace:'/w'};sStatusPage()");
  assert.ok(descendants(f.get('studio-page')).some(n=>n.textContent==='Run codex login, then check again.'),'on this computer, as it was');
  f.run("location.hostname='192.168.1.20';sStatusPage()");
  const said=descendants(f.get('studio-page')).map(n=>n.textContent);
  assert.ok(said.includes('On the computer running Marketing Studio, run codex login, then check again.'));
  assert.ok(said.includes('Not signed in. On the computer running Marketing Studio, run gh auth status to check Hub access.'));
  f.run("location.hostname=''");
}
// The library screen: filters for role, kind of post and author reach the request; rows can be
// ticked; the selection learns a style or a voice (marked as samples first, asking whose when
// nobody is named) or starts a blog from my files with the items ticked as examples.
async function libraryScreen(){
  const requests=[];let askWho=false;
  const rows=[{id:'a',title:'A post',author:'Avery',status:'ready',revision:1,purposes:['reference','inspiration'],role:'example',kind_name:'Product announcement',library:{kind:'product-announcement',origin_kind:'written-here',article:'blog-1'},analysis:{status:'ready'},historical:false,collection_names:[]},{id:'b',title:'B notes',author:'',status:'ready',revision:1,purposes:['reference'],role:'facts',kind_name:null,library:{origin_kind:'upload'},analysis:{},historical:false,collection_names:[]}];
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/library?'))return {items:rows,total:2,kinds:[{id:'product-announcement',name:'Product announcement'},{id:'how-to',name:'How-to'}]};
    if(url==='/api/library-selection'){if(data.action==='voice-learn'&&askWho&&!data.author)return {__http:400,error:'Say whose writing these items are before learning a voice.'};return data.action==='blog'?{action:'blog',files:[{id:'a',filename:'A post',state:'ready',chars:900,role:'inspiration',library:true},{id:'b',filename:'B notes',state:'ready',chars:300,role:'inspiration',library:true}]}:{action:data.action,candidates:[{id:'a',name:'A post',author:'Avery'},{id:'b',name:'B notes',author:''}],author:data.action==='voice-learn'?data.author||'Avery':null,left_out:[],skipped:[{id:'c',name:'Scan',reason:'It has no readable text yet.'}]};}
    if(url==='/api/tool-action')return {id:'j'.repeat(32),kind:data.kind,status:'queued',metadata:{},attempts:0};
    if(url.startsWith('/api/styles'))return {styles:[],samples:[],candidates:[{id:'a',name:'A post',author:'Avery'},{id:'z',name:'Other',author:''}],pending:[]};
    if(url.startsWith('/api/voices'))return {profiles:[],samples:[{id:'a',name:'A post',author:'Avery'},{id:'b',name:'B notes',author:'Avery'}],candidates:[],pending:[]};
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'supplied-only',tone:'Clear',author:''},review_level:'balanced'},sources:[],profiles:[],default_voice:null,agents:{codex:true},styles:[]};
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  f.run("view='library'");await f.run('load()');
  for(const name of ['role','kind','author'])assert.equal(f.get('library-'+name+'-filter').hidden,false,name+' filter shows on the library');
  assert.deepEqual(f.get('library-kind').children.map(o=>o.textContent),['Any kind','Product announcement','How-to'],'the kinds come from the view');
  const results=()=>descendants(f.get('results'));
  const picks=results().filter(e=>e.type==='checkbox');assert.equal(picks.length,2,'each row can be ticked');
  assert.ok(results().some(e=>e.textContent==='Example · Product announcement'),'a row says its role and kind');
  assert.equal(f.get('library-selection').hidden,true);
  picks[0].checked=true;picks[0].listeners.change();picks[1].checked=true;picks[1].listeners.change();
  assert.equal(f.get('library-selection').hidden,false);assert.equal(f.get('library-selection-count').textContent,'2 selected');
  f.get('library-role').value='example';f.get('library-kind').value='product-announcement';f.get('library-author').value='Avery';await f.run('load()');
  const asked=requests.filter(r=>r.url.startsWith('/api/library?')).at(-1).url;
  assert.match(asked,/role=example/);assert.match(asked,/kind=product-announcement/);assert.match(asked,/author=Avery/);
  assert.equal(f.get('library-selection-count').textContent,'2 selected','the selection survives a reload');
  const sheet=()=>descendants(f.get('sheet')),byId=id=>sheet().find(e=>e.id===id);
  await f.run("sLibrarySelection('style-learn',[...librarySelection.values()])");
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-selection').at(-1).data,{action:'style-learn',ids:['a','b']});
  assert.equal(f.get('sheet').children[0].children[0].textContent,'New kind of post');
  assert.deepEqual(sheet().filter(e=>e.type==='checkbox'&&e.checked).map(e=>e.value),['a','b'],'the items are ticked as examples');
  assert.equal(requests.some(r=>r.url==='/api/tool-action'),false,'choosing marks nothing');
  assert.equal(sheet().some(e=>e.attributes?.['aria-label']==='Use A post as an example'),false,'a ticked item is not offered again below');
  assert.ok(sheet().some(e=>e.attributes?.['aria-label']==='Use Other as an example'),'other sources still are');
  assert.ok(sheet().some(e=>e.textContent==='Scan has no readable text yet, so it is skipped.'),'an item without text is named, not a stop');
  byId('learn-style-name').value='Launch posts';byId('learn-style-name').listeners.input();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(requests.some(r=>r.url==='/api/tool-action'),false,'nothing before the permission is ticked');
  byId('learn-style-permission').checked=true;await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const learned=requests.filter(r=>r.url==='/api/tool-action').at(-1).data;
  assert.deepEqual([learned.kind,learned.samples,learned.mark,learned.confirmed],['style-learn',['a','b'],true,true],'confirming the learning marks the chosen items');
  await f.run("sLibrarySelection('voice-learn',[...librarySelection.values()])");
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Create a voice');
  assert.equal(byId('learn-voice-name').value,'Avery','the author comes from the items');
  askWho=true;await f.run("sLibrarySelection('voice-learn',[...librarySelection.values()])");
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Learn a voice from these','without an author the page asks');
  byId('library-voice-author').value='Casey Park';byId('library-voice-author').listeners.input();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-selection').at(-1).data,{action:'voice-learn',ids:['a','b'],author:'Casey Park'});
  assert.equal(byId('learn-voice-name').value,'Casey Park');
  await f.run("sLibrarySelection('blog',[...librarySelection.values()])");
  // A blog from library items starts on the desk's start, with the items as its sources.
  assert.equal(f.run('studio.screen'),'desk-start');
  assert.deepEqual(JSON.parse(f.run('JSON.stringify(studio.deskStart.files.map(file=>[file.id,file.role,file.library]))')),[['a','inspiration',true],['b','inspiration',true]],'the items are the blog’s files, each an example');
  f.run("studio.deskStart.kind='';studio.deskStart.step=0");await f.run('sDeskStart()');
  const nodes=()=>descendants(f.get('studio-page'));
  assert.equal(nodes().find(e=>e.id==='files-role-a').value,'inspiration');
  assert.ok(nodes().some(e=>/900 characters/.test(e.textContent)),'with how much text each has');
  assert.equal(f.run('librarySelection.size'),0,'the selection is used up');
  // A row only the Team Hub holds goes with its location, so the server checks it out first.
  // Without edit access the rows cannot be ticked and nothing can be added.
  f.run("access.actions.edit=false");await f.run("sLegacy('library')");
  assert.equal(f.get('title').textContent,'Team library');assert.equal(f.get('editorial-screen').hidden,false);
  assert.equal(results().filter(e=>e.type==='checkbox').length,0,'no checkboxes without edit access');
  const add=()=>f.get('actions').children.find(e=>e.textContent==='Add to library');
  assert.equal(add().disabled,true,'and no Add to library');
  f.run("access.actions.edit=true");await f.run('load()');assert.equal(add().disabled,false);assert.equal(add().className,'button button-filled','the library’s one primary action');
  // A voice-sample-only item says so, never Facts.
  rows.push({...rows[1],id:'v',title:'Only a sample',role:'voice-sample',purposes:['voice-sample']});await f.run('load()');
  assert.ok(results().some(e=>e.textContent==='Voice sample'),'a voice sample is not listed as facts: '+results().map(e=>e.textContent).join('|'));
  rows.pop();
  rows.push({...rows[0],id:'h',title:'Shared post',location:'hub'});await f.run('load()');
  const shared=results().find(e=>e.attributes?.['aria-label']==='Select Shared post');shared.checked=true;shared.listeners.change();
  // The unfinished form from the blog above is replaced only once that is answered, in place at
  // the top of the saved form (Drafting.confirmInPlace), never in a blocking dialog.
  const starting=f.run("sLibrarySelection('blog',[...librarySelection.values()])");
  let question;for(let n=0;n<50&&!question;n++){await new Promise(r=>setImmediate(r));question=descendants(f.get('studio-page')).find(e=>e.dataset&&e.dataset.key==='confirm-in-place');}
  assert.ok(question,'replacing the unfinished form asks in place');assert.equal(f.get('studio-page').children[0],question,'at the top of the saved form');
  assert.match(descendants(question).map(e=>e.textContent).join(' '),/Replace the unfinished blog form with this new starting point\?/);
  descendants(question).find(e=>e.dataset&&e.dataset.key==='confirm-yes').listeners.click();await starting;
  assert.deepEqual(requests.filter(r=>r.url==='/api/library-selection').at(-1).data.ids,[{id:'h',location:'hub'}]);
}

// From the library on the desk start: a learned kind of post pre-ticks its samples (up to
// eight, newest first) as examples and a starter none; the picker's filters reach the request;
// a picked item keeps its library role for this blog only and goes as `library`, not a source.
async function libraryPicker(){
  const requests=[],defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};
  const sampleIds=Array.from({length:9},(_,n)=>'s'+(n+1));
  const options={settings:{defaults,review_level:'balanced'},sources:sampleIds.map(id=>({id,name:'Sample '+id,status:id==='s9'?'pending':'ready'})).concat([{id:'lib1',name:'Launch notes',status:'ready'}]),profiles:[],default_voice:null,agents:{codex:true},styles:[{id:'product-announcement',name:'Product announcement',kind:'seed',revision:1,status:'confirmed',sample_ids:[]},{id:'field-notes',name:'Field notes',kind:'learned',revision:2,status:'confirmed',sample_ids:sampleIds}]};
  const f=fixture((url,o)=>{const data=o?.body?JSON.parse(o.body):null;requests.push({url,data});
    if(url==='/api/run-options')return options;
    if(url.startsWith('/api/library?'))return {items:[{id:'hub1',title:'Shared notes',author:'Sam',status:'ready',role:'facts',kind_name:null,purposes:['reference'],library:{origin_kind:'upload'},location:'hub'},{id:'lib1',title:'Launch notes',author:'Avery',status:'ready',role:'facts',kind_name:'Product announcement',purposes:['reference'],library:{origin_kind:'upload',kind:'product-announcement'}},{id:'s2',title:'Sample s2',author:'Avery',status:'ready',role:'example',kind_name:'Field notes',purposes:['reference','inspiration','style-sample'],library:{}}],total:2,kinds:[]};
    if(url==='/api/desk-create')return {...deskView({id:'created'}),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return deskView({id:'created'});
    return {items:[],total:0};});
  f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),byId=id=>nodes().find(e=>e.id===id),texts=()=>nodes().map(e=>e.textContent);
  const kind=async name=>{f.run('studio.deskStart.step=1;sDeskStart()');const field=byId('desk-kind');field.value=field.children.find(e=>e.textContent===name).value;field.listeners.change();};
  const submit=()=>nodes().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const files=()=>JSON.parse(f.run('JSON.stringify((studio.deskStart.files||[]).map(file=>[file.id,file.role,!!file.library]))'));
  await f.run("sDeskBegin({have:'topic'})");
  await kind('Field notes');
  assert.deepEqual(files().map(([id])=>id),['s9','s8','s7','s6','s5','s4','s3','s2'],'a learned kind of post pre-ticks its samples: up to eight, newest first');
  assert.ok(files().every(([,role,library])=>role==='inspiration'&&library),'each as an example from the library');
  await kind('Product announcement');assert.deepEqual(files(),[],'a starter pre-ticks nothing');
  await kind('Field notes');assert.equal(files().length,8);
  f.run('studio.deskStart.step=0');await f.run('sDeskStart()');
  assert.ok(texts().some(t=>t==='Sample s8'),'the sources step lists them: '+texts().join('|'));
  assert.ok(texts().some(t=>t==='From the team library'),'as library items');
  assert.ok(texts().some(t=>/needs text, so it is not read/.test(t)),'a sample without text says so');
  assert.equal(byId('files-role-s8').value,'inspiration');
  await nodes().find(e=>e.attributes['aria-label']==='Remove Sample s8').listeners.click();
  assert.equal(files().length,7,'unticking removes it');assert.equal(files().some(([id])=>id==='s8'),false);
  const sheet=()=>descendants(f.get('sheet')),inSheet=id=>sheet().find(e=>e.id===id);
  await nodes().find(e=>e.textContent==='Choose from the team library'&&e.tagName==='button').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'From the team library');
  assert.ok(inSheet('pick-role')&&inSheet('pick-kind')&&inSheet('pick-author')&&inSheet('pick-query'),'role, kind and author filters and a search box');
  assert.deepEqual(inSheet('pick-kind').children.map(o=>o.textContent),['Any kind','Product announcement','Field notes']);
  inSheet('pick-role').value='facts';inSheet('pick-role').listeners.change();inSheet('pick-author').value='Avery';inSheet('pick-author').listeners.input();inSheet('pick-query').value='launch';inSheet('pick-query').listeners.input();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const asked=requests.filter(r=>r.url.startsWith('/api/library?')).at(-1).url;
  assert.match(asked,/role=facts/);assert.match(asked,/author=Avery/);assert.match(asked,/query=launch/);
  assert.equal(inSheet('pick-s2'),undefined,'an item already among the files is not offered again');
  const pick=inSheet('pick-lib1');pick.checked=true;pick.listeners.change();
  assert.ok(sheet().some(e=>e.textContent==='Launch notes')&&sheet().some(e=>/Avery · facts · Product announcement/.test(e.textContent)),'each item shows its title, author, role and kind: '+sheet().map(e=>e.textContent).join('|'));
  const hubPick=inSheet('pick-hub1');hubPick.checked=true;hubPick.listeners.change();
  await sheet().find(e=>e.textContent==='Add 2 to this blog').listeners.click();
  assert.equal(f.get('sheet').hidden,true);
  assert.deepEqual(files().find(([id])=>id==='lib1'),['lib1','material',true],'facts in the library are facts here');
  byId('files-role-lib1').value='inspiration';await byId('files-role-lib1').listeners.change();
  assert.equal(requests.some(r=>r.url==='/api/source-role'),false,'a library item changes its role for this blog only');
  // Start asks for what you have first, on its own step, then starts.
  await submit();assert.equal(f.run('studio.deskStart.step'),0);
  byId('desk-title').value='A synthetic blog';byId('desk-title').listeners.input();byId('desk-point').value='Explain';byId('desk-point').listeners.input();
  await submit();await submit();
  const sent=requests.filter(r=>r.url==='/api/desk-create').at(-1).data;
  assert.deepEqual(sent.library,[...['s7','s6','s5','s4','s3','s2'].map(id=>({id,role:'example'})),{id:'hub1',role:'facts',location:'hub'},{id:'lib1',role:'example'}],'library items with text go with their roles for this blog, a Team Hub one with its location');
  assert.deepEqual(sent.sources,[],'and not as plain sources');assert.equal(sent.style,'field-notes');
}

// The desk start's Length: beside the tone for new writing, the usual length by default, and
// not offered for a draft you bring.
async function deskLength(){
  const t=deskStartFixture();
  await t.replacing("sDeskBegin({have:'topic'})");
  /* Default post type follows the supplied idea. */
  assert.equal(t.byId('desk-length'),undefined,'Length waits for what you have');
  t.type('desk-title','A topic');t.type('desk-point','A point.');await t.submit();
  const select=t.byId('desk-length'),chosen=()=>select.children.find(o=>o.value===select.value)?.textContent;
  assert.equal(t.nodes().find(e=>e.tagName==='label'&&e.htmlFor==='desk-length').textContent,'Length');
  assert.deepEqual(select.children.map(o=>o.textContent),['The usual length','Short (about half)','In depth (about twice)'],'Length names no style or capability that may not apply');
  assert.equal(chosen(),'The usual length');
  assert.equal(t.byId('desk-length-hint').textContent,'For the kind of post, or for a post like this one. In depth gives each main point a worked example or proof point from your material.');
  assert.ok(t.nodes().some(n=>n.textContent==='Writing preferences')&&t.byId('desk-tone'));
  t.f.run("studio.deskStart.have='draft';sDeskStart()");
  assert.equal(t.byId('desk-length'),undefined,'a draft you bring keeps its own length');
  assert.ok(t.nodes().some(n=>n.textContent==='Tone')&&t.byId('desk-tone'),'and keeps the tone');
}

// Voices and kinds of post: one sheet lists both, a style can be read and learned, links open the
// voice-links flow for either purpose, and a LinkedIn export goes up as one entry whose
// articles become the voice samples.
async function voicesAndStyles(){
  const posts=[];
  const kinds={styles:[{id:'product-announcement',name:'Product announcement',summary:'Lead with what is new.',kind:'seed',revision:1,status:'confirmed'}],samples:[{id:'example',name:'Launch post',author:''}],candidates:[{id:'memo',name:'Team memo',author:''}],pending:[]};
  const f=fixture((url,options)=>{
    if(options?.body)posts.push({url,data:JSON.parse(options.body)});
    if(url.startsWith('/api/voices'))return {profiles:[{id:'voice',name:'Synthetic Author',revision:1,status:'provisional'}],samples:[{id:'sample',name:'Authored passage',author:'Synthetic Author'},{id:'article',name:'LinkedIn · A first article',author:'Synthetic Author'}],candidates:[],pending:[]};
    if(url.startsWith('/api/styles'))return kinds;
    if(url.startsWith('/api/style?'))return {...kinds.styles[0],guide:'# Product announcement\n\nLead with what is new.',sample_ids:[],expected:'style-version'};
    if(url==='/api/tool-action'){const data=JSON.parse(options.body);if(data.action==='source-purpose')return {source:data.source,revision:2,purposes:['reference',data.purpose],author:null,changed:true,receipts:[]};return {id:'b'.repeat(32),kind:'style-learn',status:'queued',metadata:{name:'Launch note',samples:['example']},attempts:0};}
    if(url==='/api/upload')return {files:[{filename:'LinkedIn · About',source:{id:'about'},state:'ready',chars:40,note:'',purpose:'author-background',author:'Synthetic Author'},{filename:'LinkedIn · A first article',source:{id:'article'},state:'ready',chars:400,note:'',purpose:'voice-sample',author:'Synthetic Author'}],receipts:[],state:'saved',next_step:'Every file has text.'};
    return {items:[]};
  });f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),text=()=>sheet().map(e=>e.textContent),find=label=>sheet().find(e=>e.textContent===label);
  await f.run('sVoiceTools()');
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Voices and kinds of post');
  for(const label of ['Voices','Kinds of post','Synthetic Author','Create a voice','Write a voice guide','Create voices for every author','New kind of post','Write the guide by hand','Product announcement'])assert.ok(text().includes(label),label+' in '+text().join('|'));
  for(const gone of ['Learn a voice from samples','Import a LinkedIn export','Add links to posts','Upload an authored sample','Learn a style from examples','Add links to examples','Upload an example'])assert.ok(!text().includes(gone),gone+' is now a source inside Create a voice or New kind of post');
  // Create a voice: one sheet, in order: the name, the writing from any source, the samples.
  await find('Create a voice').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Create a voice');
  for(const label of ['1. Whose voice is this?','2. Add their writing','3. Choose up to 20 samples','Add links to posts','Import a LinkedIn export','Upload their posts','Posts already in the library','Build a provisional voice'])assert.ok(text().includes(label),label+' in '+text().join('|'));
  // Links open the merged voice-links flow, for voices and, from New kind of post, for style samples.
  f.run('sVoiceLinks=(found,profile,article,purpose)=>{window.linksOpened=purpose||"voice-sample";}');
  await find('Add links to posts').listeners.click();assert.equal(f.run('window.linksOpened'),'voice-sample');
  await f.run('sVoiceTools()');await find('New kind of post').listeners.click();
  for(const label of ['1. What kind of writing is this?','2. Add examples','3. Choose up to 20 examples','Upload examples','Build a provisional kind of post'])assert.ok(text().includes(label),label+' in '+text().join('|'));
  await find('Add links to examples').listeners.click();assert.equal(f.run('window.linksOpened'),'style-sample');
  await f.run("sStyleDetail('product-announcement')");
  assert.ok(text().includes('Edit this guide'));assert.ok(text().includes('Retire this kind of post'));assert.ok(text().some(t=>/^Starter kind of post/.test(t)));
  // Learning a style needs the permission box, then sends the chosen examples.
  await f.run('sVoiceTools()');await find('New kind of post').listeners.click();
  assert.ok(find('Use as an example'),'a reference can become an example of this kind');
  assert.equal(find('Use as an example').attributes['aria-label'],'Use Team memo as an example');
  await find('Use as an example').listeners.click();
  assert.deepEqual(posts.find(p=>p.url==='/api/tool-action').data,{action:'source-purpose',source:'memo',purpose:'style-sample'});
  posts.length=0;
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(posts.some(p=>p.url==='/api/tool-action'),false,'nothing starts before the permission box is checked');
  const name=sheet().find(e=>e.id==='learn-style-name');name.value='Launch note';name.listeners.input();
  const example=sheet().find(e=>e.value==='example');example.checked=true;example.listeners.change();
  sheet().find(e=>e.id==='learn-style-permission').checked=true;
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const learn=posts.find(p=>p.url==='/api/tool-action').data;
  assert.equal(learn.kind,'style-learn');assert.equal(learn.name,'Launch note');assert.ok(learn.samples.includes('example'));assert.equal(learn.confirmed,true);
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Learn this kind of post');
  f.set('styleJob',{id:'b'.repeat(32),kind:'style-learn',status:'ready',metadata:{name:'Launch note',samples:['example']},result:{content:'# Launch note',notes:''},attempts:0});
  await f.run('sToolJob(styleJob)');
  assert.ok(text().some(t=>/describes a kind of writing, not a person/.test(t)),text().join('|'));
  assert.ok(find('Save provisional guide'));assert.ok(find('Confirm this guide'));assert.equal(sheet().some(e=>e.textContent==='Save outline for review'),false);
  // The LinkedIn export goes up as one entry, says what it shares, and sends the author when given.
  await f.run('sVoiceTools()');await find('Create a voice').listeners.click();await find('Import a LinkedIn export').listeners.click();
  assert.ok(text().includes('The About text and the articles are saved as sources in your reference library. With a Team Hub selected, they are shared with your team like any other source.'));
  const file=sheet().find(e=>e.id==='linkedin-file');file.files=[{name:'export.zip',size:4,arrayBuffer:async()=>new Uint8Array([80,75,3,4]).buffer}];
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  let sent=posts.filter(p=>p.url==='/api/upload').at(-1).data;
  assert.equal(sent.files.length,1);assert.deepEqual(Object.keys(sent.files[0]),['linkedin']);assert.equal(sent.purpose,'voice-sample');assert.equal(sent.analyze,false);
  assert.equal(Object.hasOwn(sent,'author'),false,'no author unless one is given');
  const author=sheet().find(e=>e.id==='linkedin-author');author.value='Synthetic Author';author.listeners.input();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  sent=posts.filter(p=>p.url==='/api/upload').at(-1).data;assert.equal(sent.author,'Synthetic Author');
  assert.ok(text().includes('Learn Synthetic Author’s voice from these articles'),text().join('|'));
  f.run("studio.voiceLearning={new:{name:'An older name',samples:[],background:null,operation:'d'.repeat(32)}}");
  await find('Learn Synthetic Author’s voice from these articles').listeners.click();
  assert.deepEqual(sheet().filter(e=>e.type==='checkbox'&&e.checked).map(e=>e.value),['article'],'the About text is background, not a sample');
  assert.equal(sheet().find(e=>e.id==='learn-voice-name').value,'Synthetic Author','the export’s person names the voice');
  posts.length=0;sheet().find(e=>e.id==='learn-voice-permission').checked=true;
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const job=posts.find(p=>p.url==='/api/tool-action').data;assert.equal(job.kind,'voice-learn');assert.equal(job.background,'about');assert.deepEqual(job.samples,['article']);
}

// The learn-a-voice sheet shows what can be used: other ready sources become samples by their
// author, sources without text are listed but cannot be chosen, and uploads are samples.
async function voiceCandidates(){
  const requests=[];let marked=false;
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/voices'))return {profiles:[],samples:marked?[{id:'talk',name:'Conference talk',author:'Synthetic Author'}]:[],candidates:[{id:'talk',name:'Conference talk',author:'Synthetic Author'},{id:'notes',name:'Untitled notes',author:null}],pending:[{id:'scan',name:'Scanned page',author:''}]};
    if(url==='/api/tool-action'){marked=true;return {source:data.source,revision:2,purposes:['reference','voice-sample'],author:data.author||'Synthetic Author',changed:true,receipts:[]};}
    if(url==='/api/upload')return {source:{id:'upload'},state:'ready',chars:20,note:'',receipts:[]};
    return {items:[]};});
  f.loadRunner();
  const sheet=()=>descendants(f.get('sheet')),text=()=>sheet().map(e=>e.textContent),find=label=>sheet().find(e=>e.textContent===label);
  await f.run('api("voices").then(found=>sLearnVoice(found))');
  assert.equal(text().some(t=>/reference library/.test(t)&&/classif/.test(t)),false,'no hint sends people to a screen that cannot reclassify');
  assert.ok(text().includes('Scanned page · needs text'),text().join('|'));
  assert.equal(sheet().some(e=>e.tagName==='input'&&e.value==='scan'),false,'a source without text cannot be chosen');
  assert.ok(find('Add links to posts'));
  assert.equal(find('Use as a sample by Synthetic Author').attributes['aria-label'],'Use Conference talk as a sample by Synthetic Author');
  const named=sheet().find(e=>e.id==='learn-voice-name');named.value='synthetic author';named.listeners.input();
  await find('Use as a sample by Synthetic Author').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/tool-action').data,{action:'source-purpose',source:'talk',purpose:'voice-sample'});
  assert.deepEqual(sheet().filter(e=>e.type==='checkbox'&&e.checked).map(e=>e.value),['talk'],'the new sample is ticked');
  // A source with no author asks whose writing it is.
  const whose=sheet().find(e=>e.id==='candidate-author-notes');assert.ok(whose,'asks for the author');
  whose.value='Avery Quinn';whose.listeners.input();
  assert.equal(find('Use as a sample by Avery Quinn').attributes['aria-label'],'Use Untitled notes as a sample by Avery Quinn');
  await find('Use as a sample by Avery Quinn').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/tool-action').at(-1).data,{action:'source-purpose',source:'notes',purpose:'voice-sample',author:'Avery Quinn'});
  assert.equal(JSON.parse(f.run('JSON.stringify(studio.voiceLearning.new.samples)')).includes('notes'),false,'another author’s writing is not ticked for this voice');
  // An upload here is a voice sample by the named author, never a plain reference.
  const name=sheet().find(e=>e.id==='learn-voice-name');assert.equal(name.value,'synthetic author');name.value='Synthetic Author';name.listeners.input();
  const upload=sheet().find(e=>e.id==='learn-voice-upload');upload.files=[{name:'post.md',size:20,arrayBuffer:async()=>new TextEncoder().encode('# A post\n\nText.').buffer}];
  await upload.listeners.change();
  const sent=requests.find(r=>r.url==='/api/upload').data;
  assert.equal(sent.purpose,'voice-sample');assert.equal(sent.author,'Synthetic Author');assert.equal('as_blog' in sent,false);assert.equal(sent.analyze,false);
}

// The run says which voice and kind of post it writes with; Change asks once before a voice
// change on a blog with an outline or a draft, and stays on the run.
async function runVoiceChange(){
  const requests=[];let content='',refuse='';
  const found={id:'synthetic',title:'Synthetic blog',status:'waiting-for-approval',next:'draft',approval:'page',expected:'run-1',enabled:false,directory:'/synthetic',seconds:600,engine:'codex',mode:'write',decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},voice_name:'Synthetic Author',voice_mode:'profile',voice_profile:'voice',voice_revision:1,style_name:'Product announcement',notes:{},stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'pending'}]};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/run?'))return found;
    if(url.startsWith('/api/manuscript?'))return {id:'synthetic',title:'Synthetic blog',content,expected:'m1',proposals:[],findings:[],checks:{},working:false};
    if(url.startsWith('/api/voices'))return {profiles:[{id:'voice',name:'Synthetic Author',revision:1,status:'confirmed'},{id:'guest',name:'Guest Writer',revision:2,status:'provisional'},{id:'gone',name:'Retired Writer',revision:1,status:'retired'}],samples:[],candidates:[],pending:[]};
    if(url.startsWith('/api/voice?'))return {id:'guest',name:'Guest Writer',revision:2,status:'provisional',guide:'A guide.',sample_ids:[],expected:'p1'};
    if(url==='/api/tool-action')return refuse?{__http:409,error:refuse}:{id:data.id,voice:{mode:'profile'},status:'voice-selected',receipts:[],run:found};
    return {items:[],total:0};});
  f.loadRunner();voicesOn(f);
  const page=()=>descendants(f.get('studio-page')),sheet=()=>descendants(f.get('sheet')),find=label=>sheet().find(e=>e.textContent===label);
  await f.run("sRoute('run','synthetic','status')");
  assert.ok(page().some(e=>e.textContent==='Voice: Synthetic Author · Kind of post: Product announcement'),page().map(e=>e.textContent).join('|'));
  assert.ok(f.get('actions').children.some(e=>e.textContent==='Tools'));
  await page().find(e=>e.textContent==='Change the voice').listeners.click();
  const select=sheet().find(e=>e.id==='change-voice');
  assert.deepEqual(select.children.map(o=>o.textContent),['Synthetic Author · confirmed','Guest Writer · provisional'],'retired voices are left out');
  assert.equal(select.value,'voice','the current voice is chosen');
  assert.equal(find('Use this voice').disabled,true,'choosing the current voice changes nothing');
  assert.ok(sheet().some(e=>/no particular voice, ask in the conversation/.test(e.textContent||'')),'says where no particular voice is chosen');
  select.value='guest';select.listeners.change();assert.equal(find('Use this voice').disabled,false);
  await find('Use this voice').listeners.click();
  assert.equal(requests.some(r=>r.url==='/api/tool-action'),false,'a blog with an outline asks first');
  assert.ok(sheet().some(e=>e.textContent==='Its reviews will need a new look; nothing is rewritten.'));
  await find('Change to Guest Writer').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/tool-action').data,{action:'voice-apply',id:'synthetic',profile:'guest',expected:'m1',confirmed:true});
  assert.equal(f.run('studio.screen'),'run','the run stays open');assert.equal(f.get('sheet').hidden,true);
  // The same voice at a newer revision than the blog pinned is a change it can take.
  f.set('older',{...found,voice_revision:0});f.run("studio.screen='run';sRun(older)");
  await page().find(e=>e.textContent==='Change the voice').listeners.click();
  assert.equal(sheet().find(e=>e.id==='change-voice').value,'voice');assert.equal(find('Use this voice').disabled,false,'a newer revision of the same voice');
  // A refusal other than the confirmation shows on the sheet's problem line.
  f.set('fresh',{...found,id:'fresh',stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'pending'}]});f.run('sRun(fresh)');
  refuse='This blog changed. Reload before changing its voice.';
  await page().find(e=>e.textContent==='Change the voice').listeners.click();
  await find('Use this voice').listeners.click();
  assert.ok(sheet().some(e=>e.className==='problem'&&e.textContent===refuse),'the refusal reaches the sheet: '+sheet().map(e=>e.textContent).join('|'));
  assert.equal(f.get('sheet').hidden,false,'the sheet stays open');refuse='';
  // A manuscript's own voice is named as that, not as a described tone; a twin name is not the current voice.
  f.set('kept',{...found,voice_name:null,voice_mode:'preserve',voice_profile:null,style_name:null});f.run("studio.screen='run';sRun(kept)");
  assert.ok(page().some(e=>e.textContent==='Voice: the manuscript’s own voice · Kind of post: none'),page().map(e=>e.textContent).join('|'));
  f.set('toned',{...found,voice_name:null,voice_mode:'tone',voice_profile:null});f.run('sRun(toned)');
  assert.ok(page().some(e=>e.textContent==='Voice: none (the described tone) · Kind of post: Product announcement'));
  // From the editor, Use this revision asks first on a blog with a draft, then reopens the
  // editor, even when the blog has a guided run.
  requests.length=0;content='# Draft';found.id='edited';
  f.run("studio.screen='editor';studio.id='edited'");
  await f.run("sVoiceProfile('guest','edited')");
  await find('Use this revision for this article').listeners.click();
  assert.equal(requests.some(r=>r.url==='/api/tool-action'),false,'nothing changes before the confirmation');
  await find('Change to Guest Writer').listeners.click();
  const applied=requests.find(r=>r.url==='/api/tool-action').data;assert.equal(applied.confirmed,true);assert.equal(applied.id,'edited');
  assert.equal(f.run('studio.screen'),'editor','a change made in the editor returns to the editor');
}

// Tools are not hidden: the library sheet opens Tools and Voices and kinds of post directly, and Settings links to them.
// The older voice tools wait behind one switch in Settings → Advanced, off by default: no
// Write as, Default voice, Change the voice, voice learning, Create voices for every author,
// voice-sample uploads or library marks. Kinds of post have their own screen. On, they return.
async function voiceSwitch(){
  const requests=[],defaults={engine:'codex',seconds:600,research:'none',tone:'Clear',author:''};
  const found={id:'synthetic',title:'Synthetic blog',status:'waiting-for-approval',next:'draft',approval:'page',expected:'run-1',enabled:false,directory:'/synthetic',seconds:600,engine:'codex',mode:'write',decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},voice_name:'Synthetic Author',voice_mode:'profile',voice_profile:'voice',voice_revision:1,style_name:'Product announcement',notes:{},stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved'},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'pending'}]};
  let settings={defaults,shared_before:{engine:'codex',author:''},workspace:'/synthetic',voice:{profile_id:'voice',revision:1},voices:[{id:'voice',name:'Synthetic Author',revision:1}],features:{voice:false}};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/run-settings'&&data){settings={...settings,features:data.features||settings.features};return settings;}
    if(url==='/api/run-settings')return settings;
    if(url.startsWith('/api/run?'))return found;
    if(url.startsWith('/api/tools'))return {id:null,has_manuscript:false,jobs:[]};
    if(url.startsWith('/api/voices'))return {profiles:[{id:'voice',name:'Synthetic Author',revision:1,status:'confirmed'}],samples:[],candidates:[],pending:[]};
    if(url.startsWith('/api/styles'))return {styles:[{id:'product-announcement',name:'Product announcement',summary:'Lead with what is new.',kind:'seed',revision:1,status:'confirmed'}],samples:[],candidates:[],pending:[]};
    if(url==='/api/run-options')return {settings,sources:[],profiles:[{id:'voice',name:'Synthetic Author',status:'confirmed'}],agents:{codex:true},default_voice:{scope:'personal',profile:'voice',name:'Synthetic Author',revision:1,status:'confirmed'},styles:[]};
    if(url==='/api/team')return {};
    return {items:[],total:0};});
  f.loadRunner();f.set('settings',settings);f.set('defaults',defaults);f.run('studio.settings=settings');
  const page=()=>descendants(f.get('studio-page')),text=()=>page().map(e=>e.textContent),sheet=()=>descendants(f.get('sheet')).map(e=>e.textContent);
  // The page parts drawn once: the Voices item, Learn a voice from these, the voice-sample roles.
  for(const id of ['upload-purpose','library-role']){const select=f.get(id);for(const value of ['reference','voice-sample','style-sample']){const option=new (f.get(id).constructor)('option');option.value=value;select.append(option);}}
  f.run('sVoiceSwitchShown()');
  assert.equal(f.get('library-learn-voice').hidden,true,'no Learn a voice from these');
  for(const id of ['upload-purpose','library-role'])assert.deepEqual(f.get(id).children.map(o=>o.value),['reference','style-sample'],'no voice-sample choice in '+id);
  // Settings: no Default voice; the switch is under Advanced, closed; saving posts it, and no voice.
  f.run("studio.brand={};studio.team={};studio.screen='settings';sSettings()");
  assert.equal(page().some(e=>e.id==='settings-voice'),false,'no Default voice while off');
  const box=page().find(e=>e.id==='settings-voice-tools');assert.ok(box,'the switch is in Settings');assert.equal(box.checked,false);
  let node=box,inside=null;while(node){if(node.tagName==='details'&&!inside)inside=node;node=node.parent;}
  assert.ok(inside&&descendants(inside).some(e=>e.textContent==='Advanced'),'the switch sits under Advanced');assert.notEqual(inside.open,true,'Advanced is closed');
  assert.ok(text().includes('Kinds of post')&&text().includes('Open kinds of post'),'Settings links to kinds of post');assert.equal(text().includes('Open voices and kinds of post'),false);
  await page().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  let sent=requests.filter(r=>r.url==='/api/run-settings'&&r.data).at(-1).data;
  assert.deepEqual([sent.features,sent.features_before],[{voice:false},{voice:false}]);assert.equal('voice' in sent||'voice_before' in sent,false,'no default voice is posted while off');
  // Interview me: no Write as, and no profile is sent.
  await f.run('sNewInterview()');
  assert.ok(descendants(f.get('sheet')).some(e=>e.id==='interview-title'),'the interview sheet opens');
  assert.equal(descendants(f.get('sheet')).some(e=>e.id==='interview-voice'),false,'no Write as while off');
  assert.equal(f.run("JSON.stringify(sVoicePayload({profile:'voice'}))"),'{}','no profile is sent');
  f.run('sCloseSheet();studio.interviewDraft=null');
  // A run: its voice is said, never changed here.
  await f.run("sRoute('run','synthetic','status')");
  assert.ok(text().some(t=>/^Voice: Synthetic Author/.test(t)),'the run still says its voice');assert.equal(text().includes('Change the voice'),false,'no Change the voice while off');
  // Tools and the kinds of post screen.
  f.run('sTools()');assert.ok(sheet().includes('Kinds of post'));assert.equal(sheet().includes('Voices and kinds of post'),false);
  await f.run('sMoreTools()');assert.ok(sheet().includes('Kinds of post'));assert.equal(sheet().includes('Voices and kinds of post'),false);
  f.run('sCloseSheet()');await f.run("sRoute('settings')");await f.run("sRoute('voices')");
  assert.equal(f.get('title').textContent,'Kinds of post');
  assert.deepEqual(f.get('actions').children.map(e=>e.textContent),['New kind of post']);
  assert.ok(text().includes('Product announcement')&&text().includes('Write the guide by hand'));
  for(const gone of ['Voices','Create a voice','Write a voice guide','Create voices for every author','Every author in the team library'])assert.equal(text().includes(gone),false,gone+' is hidden while off');
  const back=f.get('toolbar-lead').children[0];assert.ok(back,'Kinds of post goes Back');await back.listeners.click();assert.equal(f.run('studio.screen'),'settings');
  assert.equal(f.get('go-settings').attributes['aria-current'],'page');
  // On: Settings saves it, and the tools come back.
  f.run("studio.screen='settings';sSettings()");const on=page().find(e=>e.id==='settings-voice-tools');on.checked=true;on.listeners.change();
  await page().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  sent=requests.filter(r=>r.url==='/api/run-settings'&&r.data).at(-1).data;assert.deepEqual([sent.features,sent.features_before],[{voice:true},{voice:false}]);
  assert.equal(f.run('sVoicesOn()'),true);assert.equal(f.get('library-learn-voice').hidden,false);
  for(const id of ['upload-purpose','library-role'])assert.ok(f.get(id).children.some(o=>o.value==='voice-sample'),'the voice-sample choice is back in '+id);
  f.run("studio.screen='settings';sSettings()");assert.ok(page().some(e=>e.id==='settings-voice'),'Default voice is back');
  await f.run("sRoute('run','synthetic','status')");assert.ok(text().includes('Change the voice'));
  await f.run('sNewInterview()');assert.ok(descendants(f.get('sheet')).some(e=>e.id==='interview-voice'),'Write as is back on Interview me');
}

// Voice guides: a screen from the sidebar, whether or not the older voice tools are on. A
// guide is written by hand, or made from three to twenty samples and then read and edited;
// a saved one is edited or retired.
async function voiceGuides(){
  const requests=[];let job={id:'c'.repeat(32),kind:'voice-guide',status:'queued',metadata:{name:'Release notes',samples:3},result:null};
  const listing={guides:[{id:'avery',name:'Avery',revision:2,status:'provisional',says:'Short direct sentences, with one dry joke per post.'},{id:'plain',name:'Plain',revision:1,status:'confirmed',says:'Plain words.'},{id:'old',name:'Old voice',revision:3,status:'retired',says:'Long sentences.'}],making:[{id:'d'.repeat(32),name:'Launch voice',status:'ready'}]};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/voice-guides')return listing;
    if(url.startsWith('/api/voice?'))return {id:'avery',name:'Avery',revision:2,status:'provisional',guide:'# Avery\n\nShort direct sentences.',sample_ids:['s1'],expected:'p2'};
    if(url.startsWith('/api/tool-job?'))return job;
    if(url==='/api/tool-action'&&data.action==='job-create')return job;
    if(url==='/api/tool-action')return {profile:'new-guide',revision:1,status:'confirmed',receipts:[]};
    return {items:[],total:0};});
  f.loadRunner();f.run("studio.settings={defaults:{},features:{voice:false}}");f.run('setTimeout=(fn)=>{window.later=fn;return 0;}');
  const page=()=>descendants(f.get('studio-page')),text=()=>page().map(e=>e.textContent),sheet=()=>descendants(f.get('sheet')),find=label=>sheet().find(e=>e.textContent===label),byId=id=>sheet().find(e=>e.id===id);
  const type=(id,value)=>{const node=byId(id);node.value=value;node.listeners.input();};
  await f.run("sRoute('guides')");
  assert.equal(f.get('title').textContent,'Voice guides');assert.equal(f.get('go-guides').attributes['aria-current'],'page','Voice guides is a sidebar screen');
  assert.deepEqual(f.get('actions').children.map(e=>[e.textContent,e.className]),[['New voice guide','button button-filled']]);
  for(const said of ['Avery','Short direct sentences, with one dry joke per post.','Provisional','Plain','Plain words.','Launch voice','Ready to read and save.','Retired (1)'])assert.ok(text().includes(said),said+' on the screen: '+text().join('|'));
  assert.equal(text().includes('Learning voices'),false,'the older tools are not offered while off');
  assert.equal(page().find(e=>e.attributes['aria-label']==='Open Avery')?.textContent,'Open');
  // A guide being made that is not wanted (failed, or never saved) asks before discarding from the list.
  const discarding=page().find(e=>e.attributes['aria-label']==='Discard Launch voice').listeners.click();
  await new Promise(r=>setImmediate(r));
  page().find(e=>e.dataset&&e.dataset.key==='confirm-yes').listeners.click();
  await discarding;
  assert.deepEqual(requests.filter(r=>r.url==='/api/tool-action').at(-1).data,{action:'guide-discard',job:'d'.repeat(32)});
  // By hand: a name and the text, saved confirmed with no samples.
  await f.get('actions').children[0].listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'New voice guide');
  for(const step of ['1. Name','2. Write it, or make it from samples','3. Read and edit'])assert.ok(find(step),step);
  type('guide-name','Plain notes');type('guide-text','Plain words. Short paragraphs.');
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.filter(r=>r.url==='/api/tool-action').at(-1).data,{action:'profile-save',name:'Plain notes',guide:'Plain words. Short paragraphs.',status:'confirmed',confirmed:true});
  assert.equal(f.get('sheet').hidden,true,'saved, the sheet closes');
  // From samples: three pasted, Make the guide, then the text arrives to read and edit.
  await f.get('actions').children[0].listeners.click();
  type('guide-name','Release notes');await find('From samples').listeners.click();
  assert.ok(byId('guide-upload'),'samples can be uploaded');assert.equal(find('Save guide').disabled,true,'nothing to save before the guide is made');
  for(const n of [1,2,3])type('guide-sample-'+n,'Sample text '+n+'.');
  await find('Make the guide').listeners.click();
  const made=requests.filter(r=>r.url==='/api/tool-action').at(-1).data;
  assert.equal(made.kind,'voice-guide');assert.equal(made.name,'Release notes');assert.deepEqual(made.samples,[{text:'Sample text 1.'},{text:'Sample text 2.'},{text:'Sample text 3.'}]);
  assert.ok(sheet().some(e=>e.textContent==='Making the guide from your samples…'));
  job={...job,status:'ready',result:{content:'# Release notes\n\nShort and specific.'}};await f.run('window.later()');
  assert.equal(byId('guide-text').value,'# Release notes\n\nShort and specific.','the made guide is there to edit');
  type('guide-text','# Release notes\n\nShort, specific, edited.');assert.equal(find('Save guide').disabled,false);
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.filter(r=>r.url==='/api/tool-action').at(-1).data,{action:'job-apply',job:job.id,name:'Release notes',content:'# Release notes\n\nShort, specific, edited.'});
  // A saved guide: edited and saved, or retired with a confirmation.
  await f.run("sRoute('guides')");await page().find(e=>e.attributes['aria-label']==='Open Avery').listeners.click();
  assert.equal(byId('guide-text').value,'# Avery\n\nShort direct sentences.');assert.ok(sheet().some(e=>/^Provisional/.test(e.textContent)));
  type('guide-text','# Avery\n\nShorter.');await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  assert.deepEqual(requests.filter(r=>r.url==='/api/tool-action').at(-1).data,{action:'profile-save',profile:'avery',expected:'p2',name:'Avery',guide:'# Avery\n\nShorter.',status:'confirmed',confirmed:true});
  await page().find(e=>e.attributes['aria-label']==='Open Avery').listeners.click();
  await find('Retire this guide').listeners.click();assert.equal(f.get('sheet').children[0].children[0].textContent,'Retire Avery?');
  await find('Retire').listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/tool-action').at(-1).data,{action:'profile-retire',profile:'avery',expected:'p2',confirmed:true});
  // With the older tools on, the screen links to them; the guides stay the same.
  f.run("studio.settings.features={voice:true}");await f.run("sRoute('guides')");assert.ok(text().includes('Learning voices')&&text().includes('Open voices and kinds of post'));
}

async function toolsAreNamed(){
  const f=fixture(url=>{if(url.startsWith('/api/tools'))return {id:null,has_manuscript:false,jobs:[]};if(url.startsWith('/api/voices'))return {profiles:[],samples:[],candidates:[],pending:[]};if(url.startsWith('/api/styles'))return {styles:[],samples:[],candidates:[],pending:[]};return {items:[]};});f.loadRunner();voicesOn(f);
  const sheet=()=>descendants(f.get('sheet')),find=label=>sheet().find(e=>e.textContent===label);
  f.run('sTools()');assert.ok(find('Tools'));assert.equal(sheet().some(e=>e.textContent==='More tools'),false);
  await find('Tools').listeners.click();assert.equal(f.get('sheet').children[0].children[0].textContent,'Tools');
  assert.ok(find('Voices and kinds of post'),'the tools sheet opens voices and kinds of post');
  f.run('sTools()');await find('Voices and kinds of post').listeners.click();assert.equal(f.get('sheet').children[0].children[0].textContent,'Voices and kinds of post');
  f.run("sCloseSheet();studio.settings={defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},workspace:'/synthetic'};studio.brand={};studio.team={};sSettings()");
  const link=descendants(f.get('studio-page')).find(e=>e.tagName==='button'&&e.textContent==='Open voices and kinds of post');assert.ok(link,'Settings links to voices and kinds of post');
  await link.listeners.click();
  // Voices and kinds of post is a screen: Create a voice leads its toolbar, New kind of post beside it.
  assert.equal(f.run('studio.screen'),'voices');assert.equal(f.get('title').textContent,'Voices and kinds of post');
  assert.deepEqual(f.get('actions').children.map(e=>[e.textContent,e.className]),[['Create a voice','button button-filled'],['New kind of post','button button-quiet']]);
  const page=descendants(f.get('studio-page')).map(e=>e.textContent);
  for(const label of ['Voices','Every author in the team library','Create voices for every author','Kinds of post','Write a voice guide','Write the guide by hand'])assert.ok(page.includes(label),label+' on the screen');
  assert.equal(page.includes('Create a voice'),false,'the toolbar holds the primary action, not the cards');
}

// First-run setup opens Writing preferences and marks an assistant that is not installed.
async function failureRecovery(){
  const requests=[];
  const f=fixture((url,options)=>{requests.push(url);if(url==='/api/computer')return {checks:[{label:'Codex',status:'action',detail:'Sign-in needed',next_step:'Run codex login'}]};if(url==='/api/run-settings')return {defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},workspace:'/synthetic',shared_before:{}};return {items:[],total:0};});f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page'));
  // First-run setup: Writing preferences open, and an assistant that is not installed marked.
  f.run("studio.options={agents:{codex:false,claude:true}};studio.settings={defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},workspace:'/synthetic',shared_before:{}};studio.team={};studio.brand=null;sSettings(true)");
  const preferences=()=>nodes().find(e=>e.tagName==='details'&&e.children[0]?.textContent==='Writing preferences');
  assert.equal(preferences().open,true,'setup opens Writing preferences');
  assert.ok(descendants(preferences()).some(e=>e.textContent==='Codex: Not installed — see Status.'),descendants(preferences()).map(e=>e.textContent).join('|'));
  assert.equal(descendants(preferences()).some(e=>/Claude Code: Not installed/.test(e.textContent)),false);
  f.run('sSettings(false)');assert.equal(!!preferences().open,false,'Settings keeps it folded');
  // The setup route reads which assistants are installed.
  f.run('studio.options=null');requests.length=0;await f.run("sRoute('setup')");
  assert.ok(requests.includes('/api/run-options'),requests.join('|'));
}

async function phase3ResearchDefaults(){
  const sites=['https://blogs.vmware.com/tanzu','https://docs.example.com'];
  const defaults={engine:'codex',seconds:600,research:{documents:true,sites:false,web:false},tone:'Clear',author:''};
  // Blog Studio's own default: your sites stay off until ticked, even with a shared list.
  const usual=fixture(url=>url==='/api/run-options'?{settings:{defaults,review_level:'balanced',research_sites:sites},sources:[],profiles:[],agents:{codex:true}}:{items:[],total:0});
  usual.loadRunner();usual.set('defaults',defaults);usual.set('sites',sites);
  usual.run("studio.settings={defaults:{...defaults},workspace:'/synthetic',shared_before:{},review_level:'balanced',research_sites:sites};studio.team={};studio.brand=null;studio.screen='settings';sSettings()");
  assert.equal(descendants(usual.get('studio-page')).find(e=>e.id==='settings-research-sites').checked,false,'Settings keeps your sites off by default');
  assert.ok(descendants(usual.get('studio-page')).some(e=>/only pages under them are saved/.test(e.textContent)),'Settings says how your sites are searched');
}

// A step-by-step run's research names the sites that kept pages out, on the run and its gate.
async function researchFromJourney(){
  const sites=['https://blogs.vmware.com/tanzu','https://docs.example.com'],words={empty:'Choose where research may look: your documents, your sites or the public web.',no_documents:'No documents were given, so choose your sites or the public web for research, or add documents.',no_sites:'Choose at least one of your sites, or turn your sites off.'};
  const defaults={engine:'codex',seconds:600,research:{documents:true,sites:true,web:false},tone:'Clear',author:''},requests=[];
  const found={id:'written',title:'A synthetic blog',status:'queued',next:'research-plan',approval:'page',expected:'r1',enabled:true,directory:'/synthetic',seconds:600,engine:'codex',decisions:[],brief:{goal:'Explain',audience:'Authors'},stages:[]};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/run-options')return {settings:{defaults,review_level:'balanced',research_sites:sites,research_words:words},sources:[{id:'s1',name:'Specification',status:'ready',purposes:['reference']}],profiles:[],agents:{codex:true},styles:[]};
    if(url==='/api/research-site'){if(data.site.startsWith('http://'))return {__http:400,error:'"http://intranet.example": research sites use https only.'};return {site:'https://extra.example.org/guide',shown:'extra.example.org/guide'};}
    if(url.startsWith('/api/run?'))return found;
    return {items:[],total:0};});
  f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),byId=id=>nodes().find(e=>e.id===id),text=()=>nodes().map(e=>e.textContent),said=()=>nodes().filter(e=>e.className.split(' ').includes('research-scope')).map(e=>e.textContent);
  // The run and its research gate name the sites that kept pages out.
  const gate={...found,status:'waiting-for-approval',next:'research',research_says:'Research from 1 of your sites (blogs.vmware.com/tanzu).',research:{contract:true,kept:false,rounds:3,refusal:null,outside:'2 pages were outside your sites (blogs.vmware.com/tanzu) and were not saved.'},stages:[{stage:'research',label:'Research findings',path:'derived/blog-research.md',status:'draft'}]};
  f.set('found',gate);f.run('sRun(found)');
  assert.ok(text().includes('Research from 1 of your sites (blogs.vmware.com/tanzu).'),'About this blog says where research looked');
  f.set('shown',{stage:'research',label:'Research findings',content:'# Research',checks:[],bundle:[],notes:'',expected:'r1',research:{brief:'# Brief',check:{said:'Checked.',note:''},gaps:['A synthetic gap.'],sources:{partial:[]},read:'',findings:[],questions:[],report:'',evidence:''}});
  f.run("studio.found=found;studio.shown=shown;sGate(found,shown)");
  assert.ok(text().includes('2 pages were outside your sites (blogs.vmware.com/tanzu) and were not saved.'),text().join('|'));
}

async function phase5BringResearchUpToDate(){
  const calls=[];
  const found={id:'synthetic',title:'Synthetic',status:'waiting-for-approval',next:'research',approval:'page',expected:'v1',enabled:true,mode:'write',review_level:'step_by_step',brief:{},notes:{},research_price:{words:'Asking for changes runs the whole research again.',refresh:'Re-reads the sources and checks the report again: its last try took 48 minutes and $9.80.'},stages:[{stage:'research',label:'Research',path:'derived/blog-research.md',status:'draft'},{stage:'outline',label:'Outline',status:'pending'}]};
  const f=fixture((route,options)=>{calls.push({route,data:options?.body?JSON.parse(options.body):null});return {...found,status:'queued'};});f.loadRunner();
  f.set('found',found);f.run("studio.screen='gate';studio.id=found.id;studio.found=found;sChanges(found,'research')");
  const sheet=()=>descendants(f.get('sheet'));
  const box=sheet().find(e=>e.id==='change-refresh');
  assert.ok(box,'the research sheet offers to bring the evidence up to date');
  assert.equal(box.checked,false,'off unless asked');
  assert.ok(sheet().some(e=>e.textContent==='Bring the evidence up to date'));
  assert.ok(sheet().some(e=>e.textContent===found.research_price.refresh));
  box.checked=true;box.listeners.change();
  await sheet().find(e=>e.tagName==='form').listeners.submit({preventDefault(){}});
  const sent=calls.find(r=>r.route==='/api/run-changes');
  assert.ok(sent,'the change is sent');assert.equal(sent.data.stage,'research');assert.equal(sent.data.refresh,true);
  f.run('sCloseSheet()');
  f.run("sChanges(found,'outline')");
  const field=sheet().find(e=>e.className==='field'&&descendants(e).some(c=>c.id==='change-refresh'));
  assert.equal(field.hidden,true,'only the research is brought up to date');
}

async function phase3ResearchAccount(){
  const f=fixture();f.loadRunner();
  const account={brief:'# Prioritized handoff',report:'# Full report',evidence:'# Evidence',check:{said:'Independent check accepted.',note:'Honest coverage.',unread:[]},gaps:['Unknown range.'],sources:{partial:[{title:'Public page',note:'Pages 1 to 4 only.'}]},read:'3 sources: 2 of yours, 1 public.',questions:[{id:'q',question:'Minimum?',findings:['q--one']}],findings:[{id:'q--one',title:'Capacity condition',summary:'Bounded finding.'}],unplanned:[]};
  const found={id:'synthetic',title:'Synthetic',status:'waiting-for-approval',next:'research',approval:'page',expected:'v1',enabled:true,mode:'write',review_level:'step_by_step',brief:{},notes:{},research_price:{words:'Asking for changes runs the whole research again.'},stages:[{stage:'research',label:'Research',path:'derived/blog-research.md',status:'draft'},{stage:'outline',label:'Outline',status:'pending'}]};
  const shown={id:'synthetic',stage:'research',label:'Research',status:'draft',content:'# Full report',notes:'',expected:'v1',checks:[],bundle:[],previous:null,diff:[],research:account};
  f.set('found',found);f.set('shown',shown);f.run("studio.screen='gate';studio.id=found.id;studio.found=found;sGate(found,shown)");
  const texts=()=>descendants(f.get('studio-page')).map(e=>e.textContent).join(' ');
  for(const words of ['Prioritized handoff','Independent check accepted.','Honest coverage.','Unknown range.','Pages 1 to 4 only.','3 sources: 2 of yours, 1 public.','Your questions','Minimum?','Capacity condition'])assert.ok(texts().includes(words),words+': '+texts());
  assert.equal(texts().includes('No assistant note was submitted'),false);
  assert.ok(texts().includes('Read the research brief, its limits and the independent check, or ask for changes.'));
  assert.equal(texts().includes('ask for changes to the draft'),false);
  f.run("sChanges(found,'research')");
  assert.ok(descendants(f.get('sheet')).some(e=>e.textContent===found.research_price.words));
  const select=descendants(f.get('sheet')).find(e=>e.id==='change-stage');select.value='outline';select.listeners.change();
  assert.equal(descendants(f.get('sheet')).some(e=>e.textContent===found.research_price.words),false);
  f.run('sCloseSheet()');
  for(const [stage,words]of [['research-plan','Read the questions this research answered, or ask for changes.'],['claims-map','Read the claims mapped to your supplied material, or ask for changes.']]){
    f.set('found',{...found,next:stage,stages:[{stage,label:stage,status:'draft'},{stage:'outline',label:'Outline',status:'pending'}]});
    f.set('shown',{...shown,stage,label:stage,research:null});
    f.run('sGate(found,shown)');
    assert.ok(texts().includes(words),stage+' says what can be done with it');
    assert.equal(texts().includes('ask for changes to the draft'),false);
  }
}

function deskView(extra={}){
  return {id:'desk-blog',revision:1,title:'A synthetic title',opening:'An opening paragraph.',sections:[{id:'aaaaaaaa',heading:'First part',brief:'',text:'First text here.'},{id:'bbbbbbbb',heading:'Second part',brief:'',text:'Second text.'},{id:'cccccccc',heading:'Third part',brief:'',text:'Third text.'}],tone:'Plain',gaps:[],markdown:'# A synthetic title\n',jobs:[],working:null,versions:{},run:false,google:null,publication:null,style_name:null,source_names:[],expected:'session-v1',...extra};
}
async function deskJourneys(){
  const requests=[],timers=[];let view=deskView(),refuse=false;
  const f=fixture((url,options)=>{
    const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''}},sources:[],profiles:[],styles:[{id:'how-to',name:'How-to and tutorial',status:'confirmed',kind:'seed'}],agents:{codex:true}};
    if(url==='/api/desk-create')return {...view,first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-save'){if(refuse)return {__http:409,error:'This draft changed since you opened it. Reload to see the latest.'};view={...view,revision:view.revision+1,versions:{[data.part]:1},sections:view.sections.map(s=>s.id===data.part?{...s,text:data.text}:s)};return view;}
    if(url==='/api/desk-note'){view={...view,working:{id:'j1',kind:'desk-section',status:'working',part:data.part,note:data.note}};return view;}
    if(url==='/api/desk-selection'){view={...view,working:{id:'j2',kind:'desk-selection',status:'queued',part:data.part}};return view;}
    if(url==='/api/desk-revise'){view={...view,working:{id:'j3',kind:'desk-revise-all',status:'queued',busy:true,part:'aaaaaaaa',chain:'c1',index:0,total:3}};return view;}
    if(url==='/api/desk-stop'){view={...view,working:null};return view;}
    if(url==='/api/desk-share')return {id:data.id,shared:true};
    if(url.startsWith('/api/desk-versions?'))return {id:'desk-blog',part:'aaaaaaaa',versions:[{at:new Date().toISOString(),source:'rewrite',text:'First old text here.',words:4}]};
    if(url==='/api/desk-restore'){view={...view,revision:view.revision+1,sections:view.sections.map(s=>s.id===data.part?{...s,text:'First old text here.'}:s)};return view;}
    return {items:[],total:0};
  });
  f.loadRunner();f.set('setTimeout',fn=>{timers.push(fn);return timers.length;});f.set('clearTimeout',()=>{});
  const nodes=()=>descendants(f.get('studio-page')),tick=async()=>{for(const fn of timers.splice(0))await fn();};
  const card=part=>nodes().find(n=>n.dataset?.part===part&&!/parts-item/.test(n.className)),inside=(node,test)=>descendants(node).find(test);
  // 1. A pasted draft starts on the desk, with a card for the title, the opening and each section.
  await f.run("sDeskBegin({have:'draft'})");
  assert.equal(f.get('title').textContent,'Polish a draft');
  assert.ok(!nodes().some(n=>n.id==='desk-sites'),'research is for new writing, not a draft brought to edit');
  const paste=nodes().find(n=>n.id==='desk-manuscript');paste.value='# A synthetic title\n\nAn opening paragraph.\n\n## First part\n\nFirst text here.';paste.listeners.input();
  // Left as it is, the draft opens on the full desk (Check spelling and grammar opens Review mode).
  await nodes().find(n=>n.tagName==='button'&&n.textContent==='Leave it as it is').listeners.click();
  await nodes().find(n=>n.tagName==='form').listeners.submit({preventDefault(){}});
  await f.run("sDeskChoose(studio.desk,'full')");
  const created=requests.find(r=>r.url==='/api/desk-create').data;
  assert.match(created.operation,/^[0-9a-f]{32}$/);assert.equal(created.first_pass,'leave');assert.equal(created.style,'');assert.equal(created.tone,'Clear');assert.match(created.manuscript,/## First part/);
  assert.equal(f.run('studio.screen'),'desk');
  assert.equal(nodes().filter(n=>n.className.split(' ').includes('desk-part')).length,5);
  assert.equal(nodes().filter(n=>n.className==='card-title').map(n=>n.textContent).slice(1,-1).join('|'),'Title|Opening|First part|Second part|Third part');
  // 2. Typing saves a second later, against the revision seen and this editing session.
  const text=inside(card('aaaaaaaa'),n=>n.tagName==='textarea');text.value='First text here, edited.';text.listeners.input();
  assert.match(nodes().find(n=>/desk-save-state/.test(n.className)).textContent,/Saving/);
  await tick();
  const saved=requests.find(r=>r.url==='/api/desk-save').data;
  assert.deepEqual([saved.part,saved.seen,saved.text],['aaaaaaaa',1,'First text here, edited.']);assert.match(saved.session,/^[0-9a-f]{32}$/);
  assert.equal(nodes().find(n=>/desk-save-state/.test(n.className)).textContent,'Saved.');
  // 3. A note rewrites the section; its card says it is working until the result lands.
  const note=inside(card('bbbbbbbb'),n=>/desk-note-text/.test(n.className));const rewrite=()=>inside(card('bbbbbbbb'),n=>n.tagName==='button'&&['Rewrite','Write again'].includes(n.textContent));
  assert.equal(rewrite().textContent,'Write again');
  note.value='Add an example.';note.listeners.input();assert.equal(rewrite().textContent,'Rewrite');
  await rewrite().listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/desk-note').data,{id:'desk-blog',seen:2,part:'bbbbbbbb',note:'Add an example.'});
  assert.ok(descendants(card('bbbbbbbb')).some(n=>n.textContent==='Working on this section'));
  assert.ok(descendants(card('bbbbbbbb')).some(n=>n.textContent==='Your note: Add an example.'));
  assert.equal(inside(card('bbbbbbbb'),n=>n.tagName==='textarea').readOnly,true);
  assert.equal(inside(card('aaaaaaaa'),n=>n.tagName==='textarea').readOnly,false);
  assert.match(f.get('above').textContent,/Rewriting “Second part”/);
  view={...view,revision:3,working:null,jobs:[{id:'j1',kind:'desk-section',status:'ready',applied:true,error:''}],sections:view.sections.map(s=>s.id==='bbbbbbbb'?{...s,text:'Second text, for example.'}:s),versions:{aaaaaaaa:1,bbbbbbbb:1}};
  const untouched=card('cccccccc'),typing=card('aaaaaaaa'),rewritten=card('bbbbbbbb');
  await tick();
  // Only the rewritten card is drawn again; the others, and whatever is typed in them, stay.
  assert.equal(card('cccccccc'),untouched);assert.equal(card('aaaaaaaa'),typing);assert.notEqual(card('bbbbbbbb'),rewritten);
  assert.equal(inside(card('bbbbbbbb'),n=>n.tagName==='textarea').value,'Second text, for example.');
  assert.ok(!descendants(card('bbbbbbbb')).some(n=>n.textContent==='Working on this section'));
  // 4. Selecting text shows the bar; Shorten sends the exact passage.
  // A selection with spaces around it is sent without them, with where it starts.
  const first=inside(card('aaaaaaaa'),n=>n.tagName==='textarea');first.selectionStart=0;first.selectionEnd=11;first.listeners.select();
  const bar=nodes().find(n=>/desk-selection/.test(n.className));assert.equal(bar.hidden,false);
  assert.deepEqual(bar.children.map(n=>n.textContent),['Rephrase','Shorten','Expand','Fix','Ask…']);
  await bar.children.find(n=>n.textContent==='Ask…').listeners.click();
  assert.equal(bar.children[0].tagName,'input');
  await bar.children.find(n=>n.textContent==='Cancel').listeners.click();
  first.listeners.select();
  await bar.children.find(n=>n.textContent==='Shorten').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/desk-selection').data,{id:'desk-blog',seen:3,part:'aaaaaaaa',text:'First text',start:0,action:'shorten'});
  await f.run('sDeskRender(studio.desk)');
  await descendants(f.get('actions')).find(n=>n.textContent==='Stop').listeners.click();
  assert.equal(requests.at(-1).url,'/api/desk-stop');
  // 5. History lists the kept versions; Compare marks what changed; Restore posts it.
  const history=inside(card('aaaaaaaa'),n=>n.tagName==='button'&&/^History/.test(n.textContent));assert.equal(history.textContent,'History (1)');
  await history.listeners.click();
  const sheet=()=>descendants(f.get('sheet'));
  assert.ok(sheet().some(n=>n.textContent==='Before a rewrite'));
  await sheet().find(n=>n.textContent==='Compare').listeners.click();
  assert.equal(sheet().find(n=>n.tagName==='del').textContent.trim(),'old');
  assert.ok(sheet().some(n=>n.tagName==='ins'&&/edited/.test(n.textContent)));
  await sheet().find(n=>n.textContent==='Restore').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/desk-restore').data,{id:'desk-blog',seen:3,part:'aaaaaaaa',index:0});
  assert.equal(inside(card('aaaaaaaa'),n=>n.tagName==='textarea').value,'First old text here.');
  // 6. A save refused as outdated says so and offers Reload.
  refuse=true;const third=inside(card('cccccccc'),n=>n.tagName==='textarea');third.value='Changed elsewhere.';third.listeners.input();await tick();
  const state=nodes().find(n=>/desk-save-state/.test(n.className));
  assert.match(descendants(state).map(n=>n.textContent).join(' '),/This draft changed/);
  assert.ok(descendants(state).some(n=>n.textContent==='Reload'));
  refuse=false;await descendants(state).find(n=>n.textContent==='Reload').listeners.click();
  // 7. A note for the whole draft revises it.
  const whole=nodes().find(n=>n.id==='desk-whole-note');whole.value='Tighten throughout.';whole.listeners.input();
  await nodes().find(n=>n.textContent==='Revise the draft').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/desk-revise').data,{id:'desk-blog',seen:view.revision,note:'Tighten throughout.'});
  // Section by section: the one being revised works, and the toolbar says which of how many.
  assert.match(card('aaaaaaaa').className,/desk-working/);assert.doesNotMatch(card('bbbbbbbb').className,/desk-working/);
  assert.equal(f.get('above').textContent,'Revision queued for section 1 of 3');
  // A section that failed is named once the note is done; the others were revised.
  view={...view,working:null,jobs:[{id:'j3',kind:'desk-revise-all',status:'failed',chain:'c1',index:0,total:3,error:'The assistant stopped.'},{id:'j4',kind:'desk-revise-all',status:'ready',chain:'c1',index:1,total:3,applied:true,error:''}],chain:{total:3,revised:2,working:false,problems:[{part:'aaaaaaaa',heading:'First part',error:'The assistant stopped.'}]}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskRender(studio.desk)');
  assert.ok(nodes().some(n=>n.textContent==='Revised 2 of 3 sections for your note. These were not:'));
  assert.ok(nodes().some(n=>n.textContent==='“First part”: The assistant stopped.'));
  // The page-wide poll leaves the desk to its own: it never redraws another screen over it.
  const before=f.get('studio-page').children.length;await f.run('sPoll()');assert.equal(f.get('studio-page').children.length,before);assert.equal(f.get('title').textContent,'A synthetic title');
  // Word comparison: a long text falls back to the two texts side by side.
  assert.equal(f.run("diffWords('a '.repeat(5000),'b')"),null);
  assert.deepEqual(JSON.parse(f.run("JSON.stringify(diffWords('one two three','one 2 three'))")).map(p=>p.op),['same','removed','added','same']);
}
async function deskLeaveShares(){
  const requests=[];const f=fixture((url,options)=>{requests.push({url,options,data:options?.body?JSON.parse(options.body):null});if(url.startsWith('/api/desk?'))return deskView();return {items:[],total:0,settings:{defaults:{}},sources:[]};});
  f.loadRunner();await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  await f.run("sRoute('blogs')");await new Promise(r=>setImmediate(r));
  const share=requests.find(r=>r.url==='/api/desk-share');
  assert.deepEqual(share?.data,{id:'desk-blog'});assert.equal(share.options.keepalive,true);assert.equal(share.options.method,'POST');
}
async function deskReturnAndGoogle(){
  const requests=[],timers=[];let view=deskView();
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/run-options')return {settings:{defaults:{tone:'Clear'}},sources:[],styles:[]};
    if(url==='/api/google-preview')return {status:'already-linked',id:'desk-blog'};
    if(url.startsWith('/api/desk?'))return view;if(url==='/api/desk-save'||url==='/api/desk-share')return view;return {items:[],total:0};});
  f.loadRunner();f.set('setTimeout',fn=>{timers.push(fn);return timers.length;});f.set('clearTimeout',()=>{});
  const nodes=()=>descendants(f.get('studio-page')),card=part=>nodes().find(n=>n.dataset?.part===part&&!/parts-item/.test(n.className));
  // Typing, leaving before it saves, and coming back: the desk shows what the server has.
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  const text=descendants(card('cccccccc')).find(n=>n.tagName==='textarea');text.value='Typed, then left.';text.listeners.input();
  timers.length=0;f.run("studio.desk.pending.cccccccc.timer=0");
  await f.run("studio.screen='blogs';studio.desk.pending={cccccccc:{text:'Typed, then left.'}}");
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  assert.equal(descendants(card('cccccccc')).find(n=>n.tagName==='textarea').value,'Third text.');
  assert.deepEqual(JSON.parse(f.run('JSON.stringify(studio.desk.pending)')),{});
  // A Google Doc already brought in as a desk blog opens that desk.
  await f.run("sRoute('desk-start')");
  /* Post type is optional. */
  await nodes().find(n=>n.textContent==='A draft').listeners.click();
  await nodes().find(n=>n.textContent==='Google Doc').listeners.click();
  const url=nodes().find(n=>n.id==='desk-google');url.value='https://docs.google.com/document/d/abc/edit';url.listeners.input();
  await nodes().find(n=>n.tagName==='form').listeners.submit({preventDefault(){}});
  assert.equal(f.run('studio.screen'),'desk');assert.ok(!requests.some(r=>r.url==='/api/desk-create'));
  // On a phone the sources fold under the draft.
  f.run("window.matchMedia=()=>({matches:true})");await f.run("sDeskRender(studio.desk)");
  assert.ok(nodes().some(n=>n.tagName==='details'&&/desk-aside/.test(n.className)));
}
// Update available on the desk: a source taken from the Document Library names the revision
// it reads and the newer one, and only Use revision N asks for it; nothing is taken otherwise.
async function deskLibraryUpdate(){
  const requests=[];
  const deck={id:'material-1',name:'Launch deck',purposes:['material'],library:{id:'launch-deck-1',revision:1,head:2,update:true}};
  let view=deskView({source_names:[deck,{id:'s2',name:'Notes',purposes:['reference']}]});
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-library-update'){view={...view,revision:2,source_names:[{...deck,library:{...deck.library,revision:2,update:false}},view.source_names[1]]};return view;}
    return {items:[],total:0};});
  f.loadRunner();
  await f.run("sDesk('desk-blog')");
  const nodes=()=>descendants(f.get('studio-page')),says=()=>nodes().map(n=>n.textContent);
  const take=()=>nodes().find(n=>n.tagName==='button'&&n.textContent==='Use revision 2');
  assert.ok(says().includes('From the Document Library · revision 1 · Update available: revision 2'),says().join('|'));
  assert.ok(take(),'Use revision 2 is offered');assert.equal(take().attributes['aria-label'],'Use revision 2 of Launch deck');
  assert.equal(take().disabled,false);
  assert.equal(requests.filter(r=>r.url==='/api/desk-library-update').length,0,'shown, never taken by itself');
  await take().listeners.click();
  assert.deepEqual(requests.filter(r=>r.url==='/api/desk-library-update').map(r=>r.data),[{id:'desk-blog',source:'material-1'}]);
  assert.ok(says().includes('From the Document Library · revision 2'),'the desk reads the newer revision: '+says().join('|'));
  assert.ok(!take(),'and offers nothing more');
  // While a desk job works on the blog, the newer revision waits.
  view={...view,source_names:[deck,view.source_names[1]],working:{id:'j1',kind:'desk-section',status:'working',busy:true,part:'aaaaaaaa'}};
  await f.run("sDesk('desk-blog')");
  assert.equal(take().disabled,true,'refused while a job runs');
}

async function deskOpenFinished(){
  const requests=[];const found={id:'finished',title:'Finished run',stages:[{stage:'draft'}],complete:true,desk_open:true,on_desk:false};
  const f=fixture((url,options)=>{requests.push({url,data:options?.body?JSON.parse(options.body):null});if(url==='/api/desk-open')return deskView({id:'finished',run:true});if(url.startsWith('/api/desk?'))return deskView({id:'finished',run:true});return {items:[]};});
  f.loadRunner();f.set('done',found);f.run("studio.screen='run';studio.id=done.id;sPage(sDoneCard(done))");
  const nodes=()=>descendants(f.get('studio-page'));
  const open=nodes().find(n=>n.textContent==='Open on the desk');assert.ok(open,'a finished run offers Open on the desk');
  await open.listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/desk-open').data,{id:'finished'});
  assert.equal(f.run('studio.screen'),'desk');
  assert.ok(nodes().some(n=>n.textContent==='Open the step-by-step run'));
  f.set('later',{...found,desk_open:false});f.run("studio.screen='run';sPage(sDoneCard(later))");
  assert.ok(!nodes().some(n=>n.textContent==='Open on the desk'));
  // Once on the desk, the run page reads as it ended: Open on the desk and nothing to act on.
  f.set('onDesk',{...found,on_desk:true,status:'on-desk',stages:[{stage:'draft',label:'Draft',status:'approved'}]});f.run("studio.screen='run';sRun(onDesk)");
  const shown=[...nodes(),...descendants(f.get('actions'))].map(n=>n.textContent);
  assert.ok(shown.includes('Open on the desk'));
  for(const label of ['Resume','Try again','Polish or edit the draft','Edit manuscript','Tools','Ask for changes','Continue'])assert.ok(!shown.includes(label),label);
}

// A finished blog reaches Open on the desk from the lists: Home's Finished drafts and Blogs
// open its Done card, even when it was last polished in the manuscript editor, and the editor
// offers it too; a saved blog with no run goes to the desk start with its draft.
// A desk address opened with a fresh key: the first route can start before the last deferred
// script (desk.js) has run. As a browser has it then, readyState is already 'interactive' and
// DOMContentLoaded has not fired. The route waits for DOMContentLoaded, which runner.js listens
// for when it runs, and the desk is drawn, never "sDesk is not defined". A script that failed
// to load is said as that, with Reload, and the route does not hang.
// As a browser has it while desk.js is still on its way: readyState already 'interactive',
// DOMContentLoaded not yet fired, app.js (loaded by `fixture`) watching for it, runner.js and
// drafting.js run, desk.js not (`ran`, the scripts run so far). `hash` is the address's fragment.
const PAGE_SCRIPTS=['markdown.js','runner.js','drafting.js','desk.js'];
function firstRouteFixture(responder,hash,ran=PAGE_SCRIPTS.slice(0,3)){
  const f=fixture(responder||(url=>{
    if(url.startsWith('/api/desk?'))return deskView({id:'fresh'});
    return {items:[],total:0};}),hash);
  f.run("document.readyState='interactive';document.addEventListener=(type,fn)=>{if(type==='DOMContentLoaded')window.scriptsRan=fn;if(type==='error')window.scriptFailed=fn;};S_SCRIPTS=sScriptsWatched(document)");
  for(const name of ran)f.run(fs.readFileSync('skills/blog-studio/assets/management/'+name,'utf8').split('// Keep initialization below this marker')[0]);
  assert.equal(f.run('typeof sDesk'),'undefined','desk.js has not run yet');
  assert.equal(typeof f.run('window.scriptsRan'),'function','app.js listens for DOMContentLoaded when it runs');
  return {f,said:()=>descendants(f.get('studio-page')).map(n=>n.textContent).join('|')+'|'+(f.get('notice').querySelector('.notice-text')||f.get('notice')).textContent};
}
// Every start-up step that calls into a later script waits the same way: runner.js's start with a
// Document Library item (library=) and with an address, and app.js's resume of the desk start.
async function startUpWaitsForScripts(){
  const settings={configured:true,defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},features:{}};
  const answer=url=>{
    if(url==='/api/run-settings')return settings;
    if(url==='/api/capabilities')return {status:'local-only',message:'Local only',actions:{edit:true,memory:false,refresh:false}};
    if(url==='/api/document-library-document')return {title:'Synthetic brief',state:'readable'};
    if(url==='/api/run-options')return {settings:{defaults:settings.defaults,research_sites:[]},sources:[],profiles:[],styles:[],agents:{codex:true}};
    if(url.startsWith('/api/desk?'))return deskView({id:'fresh'});
    return {items:[],total:0};};
  // app.js's own start can come before runner.js has run, as well as before desk.js.
  for(const [hash,screen,name,ran] of [['#fixture&library=synthetic-brief@1','desk-start','sStart with library=',3],
                                       ['#fixture','home','sStart',3],
                                       ['#fixture&resume-intake=1','desk-start','appStart',1]]){
    const {f,said}=firstRouteFixture(answer,hash,PAGE_SCRIPTS.slice(0,ran));
    const going=f.run(name==='appStart'?'appStart()':'sStart()');
    for(let n=0;n<40;n++)await new Promise(r=>setImmediate(r));
    assert.ok(!/is not defined|could not be read|did not load/.test(said()),name+' waits for the page\'s scripts: '+said());
    for(const later of PAGE_SCRIPTS.slice(ran))f.run(fs.readFileSync('skills/blog-studio/assets/management/'+later,'utf8').split('// Keep initialization below this marker')[0]);
    f.run("document.readyState='interactive';window.scriptsRan()");
    await going;
    for(let n=0;n<40;n++)await new Promise(r=>setImmediate(r));
    assert.equal(f.run('studio.screen'),screen,name);
    assert.ok(!/is not defined|could not be read|did not load/.test(said()),name+' then draws its screen: '+said());
  }
}
async function firstRouteWaitsForScripts(){
  const {f,said}=firstRouteFixture();
  const going=f.run("studioNavigate('desk','fresh')");
  for(let n=0;n<20;n++)await Promise.resolve();
  assert.ok(!/could not be read|is not defined|did not load/.test(said()),'the first route waits: '+said());
  f.run(fs.readFileSync('skills/blog-studio/assets/management/desk.js','utf8'));
  f.run("document.readyState='interactive';window.scriptsRan()");
  await going;
  assert.equal(f.run('studio.screen'),'desk');
  assert.ok(!/could not be read|is not defined|did not load/.test(said()),'the desk is drawn: '+said());
  // desk.js never arrives: its script element's error is heard, DOMContentLoaded still fires, and
  // the view says the page did not load.
  const missing=firstRouteFixture();
  const stuck=missing.f.run("studioNavigate('desk','fresh')");
  missing.f.run("window.scriptFailed({target:{tagName:'SCRIPT',src:'/desk.js'}});window.scriptsRan()");
  await stuck;
  assert.match(missing.said(),/Part of this page did not load\|Blog Studio could not load all of its page, so this view cannot be shown\. Reload the page to load it again; your work is kept\.\|Reload the page/);
  assert.ok(!/is not defined/.test(missing.said()));
  // Every script loaded and a name is still not defined: an ordinary error, said as itself.
  const bug=firstRouteFixture();
  const failing=bug.f.run("studioNavigate('desk','fresh')");
  bug.f.run("window.scriptFailed({target:{tagName:'IMG',src:'/x.png'}});window.scriptsRan()");
  await failing;
  assert.match(bug.said(),/This view could not be read\|sDesk is not defined\|Try again/);
  assert.ok(!/did not load/.test(bug.said()));
  // A start-up step that stops the same ways: a library= address whose desk.js did not load.
  const start=firstRouteFixture(url=>url==='/api/run-settings'?{configured:true,defaults:{},features:{}}:url==='/api/capabilities'?{status:'local-only',message:'Local only',actions:{edit:true,memory:false,refresh:false}}:{items:[],total:0},'#fixture&library=synthetic-brief@1');
  const starting=start.f.run('sStart().catch(sStartFailed)');
  start.f.run("window.scriptFailed({target:{tagName:'SCRIPT',src:'/desk.js'}});window.scriptsRan()");
  await starting;for(let n=0;n<20;n++)await new Promise(r=>setImmediate(r));
  assert.match(start.said(),/Part of this page did not load/);
  assert.ok(!/is not defined/.test(start.said()),start.said());
  const plain=firstRouteFixture(url=>url==='/api/run-settings'?{configured:true,defaults:{},features:{}}:url==='/api/capabilities'?{status:'local-only',message:'Local only',actions:{edit:true,memory:false,refresh:false}}:{items:[],total:0},'#fixture&library=synthetic-brief@1');
  const plainly=plain.f.run('sStart().catch(sStartFailed)');
  plain.f.run('window.scriptsRan()');
  await plainly;for(let n=0;n<20;n++)await new Promise(r=>setImmediate(r));
  assert.match(plain.said(),/sDeskFromLibrary is not defined/);
  assert.ok(!/did not load/.test(plain.said()));
}

async function deskOpenFromLists(){
  const requests=[];
  const row={id:'done',title:'Done blog',status:'complete',complete:true,desk_open:true,editor_check:'polish',mode:'write',next:null,approval:'page',stages:[{stage:'draft',label:'Draft',path:'DRAFT.md',status:'approved'}]};
  const run={...row,expected:'v1',enabled:false,seconds:600,engine:'codex',decisions:[],brief:{goal:'G',audience:'A'},directory:'/synthetic',on_desk:false};
  let operation={id:'done',status:'complete',complete:true,desk_open:true,editor_check:'polish',next:null};
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url==='/api/runs')return {items:[row],deleted:[]};
    if(url.startsWith('/api/board'))return {items:[],total:0};
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''}},sources:[],profiles:[],styles:[],agents:{codex:true}};
    if(url==='/api/team')return {};
    if(url.startsWith('/api/run?'))return run;
    if(url.startsWith('/api/manuscript?'))return {id:'done',title:'Done blog',content:'# Done blog\n\nText.\n',expected:'m1',google:null,proposals:[],findings:[],checks:{},working:false,operation,sources:[],baseline:''};
    if(url==='/api/desk-open'||url.startsWith('/api/desk?'))return deskView({id:'done',run:true});
    return {items:[],total:0};});
  f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),actions=()=>descendants(f.get('actions'));
  const openOnDesk=async()=>{const open=nodes().find(n=>n.textContent==='Open on the desk');assert.ok(open,'Open on the desk on the Done card: '+nodes().map(n=>n.textContent).filter(Boolean).join('|'));await open.listeners.click();assert.equal(f.run('studio.screen'),'desk');assert.deepEqual(requests.filter(r=>r.url==='/api/desk-open').at(-1).data,{id:'done'});};
  // Home: Finished drafts → Continue editing → the Done card, not the editor.
  await f.run("sRoute('home')");
  const group=nodes().find(e=>e.tagName==='section'&&e.children[0]?.textContent==='Finished drafts');assert.ok(group,'a Finished drafts group');
  await descendants(group).find(e=>e.textContent==='Continue editing').listeners.click();
  assert.equal(f.run('studio.screen'),'run','a finished blog opens at its run, not the editor');
  await openOnDesk();
  // Blogs: the card's button does the same.
  await f.run("sRoute('blogs')");
  await nodes().find(e=>e.textContent==='Continue editing'&&e.listeners.click).listeners.click();
  assert.equal(f.run('studio.screen'),'run');
  await openOnDesk();
  // The run's address with the editor's check set still shows the Done card.
  await f.run("sRoute('run','done')");assert.equal(f.run('studio.screen'),'run');
  // The manuscript editor offers it for a finished blog...
  await f.run("sRoute('editor','done')");
  const inEditor=actions().find(n=>n.textContent==='Open on the desk');assert.ok(inEditor,'the editor offers Open on the desk');
  await inEditor.listeners.click();assert.equal(f.run('studio.screen'),'desk');
  // ...and, for a saved blog with no run, opens the desk start with its draft.
  operation=null;await f.run("sRoute('editor','done')");
  await actions().find(n=>n.textContent==='Open on the desk').listeners.click();
  assert.equal(f.run('studio.screen'),'desk-start');assert.equal(f.run('studio.deskStart.article'),'done');assert.equal(f.run('studio.deskStart.source'),'saved');
  // An unfinished run's editor offers nothing of the kind.
  operation={id:'done',status:'waiting-for-approval',complete:false,desk_open:false,editor_check:'polish',next:'review'};await f.run("sRoute('editor','done')");
  assert.ok(!actions().some(n=>n.textContent==='Open on the desk'));
}

// Phase 2 of the writing desk: the author and co-author starts, progress, the Outline and
// Add a source. Synthetic content only; the fake server answers as the desk routes do.
function deskStartFixture(answer=()=>null){
  const requests=[],timers=[];
  const f=fixture((url,options)=>{
    const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    const given=answer(url,data);if(given!==null&&given!==undefined)return given;
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},research_sites:['https://docs.example.com']},sources:[],profiles:[],styles:[{id:'how-to',name:'How-to and tutorial',summary:'Prerequisites, numbered steps with checkpoints, a finished state, troubleshooting.',status:'confirmed',kind:'seed'},{id:'old',name:'Retired kind',status:'retired',kind:'learned'}],agents:{codex:true}};
    if(url==='/api/desk-share')return {id:data.id,shared:true};
    return {items:[],total:0};
  });
  f.loadRunner();f.set('setTimeout',fn=>{timers.push(fn);return timers.length;});f.set('clearTimeout',()=>{});
  const nodes=()=>descendants(f.get('studio-page')),tick=async()=>{for(const fn of timers.splice(0))await fn();};
  const sheet=()=>descendants(f.get('sheet')),byId=id=>nodes().find(n=>n.id===id);
  const type=(id,value)=>{const field=byId(id)||sheet().find(n=>n.id===id);field.value=value;field.listeners[field.tagName==='select'?'change':'input']();};
  const submit=()=>nodes().find(n=>n.tagName==='form').listeners.submit({preventDefault(){}});
  const click=async label=>{const found=nodes().find(n=>n.textContent===label&&n.listeners.click)||sheet().find(n=>n.textContent===label&&n.listeners.click)||descendants(f.get('actions')).find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label+' in '+nodes().map(n=>n.textContent).filter(Boolean).join('|'));await found.listeners.click();};
  // A start over an unfinished form asks in place (Drafting.confirmInPlace); `replacing` runs
  // one and answers Replace with the new start where it is asked.
  const replacing=async code=>{const started=f.run(code);let settled=false;started.then(()=>{settled=true;},()=>{settled=true;});
    for(let n=0;n<50&&!settled;n++){await new Promise(r=>setImmediate(r));const asked=nodes().find(e=>e.dataset&&e.dataset.key==='confirm-in-place');if(asked){descendants(asked).find(e=>e.dataset&&e.dataset.key==='confirm-yes').listeners.click();break;}}
    return started;};
  // A part chosen from the list of the blog's parts (StudioShell.parts), as a person clicks it.
  const part=async name=>{const found=nodes().find(n=>/parts-item/.test(n.className)&&n.children.some(c=>c.className==='parts-name'&&c.textContent===name));assert.ok(found,'no part '+name+' in the list');found.listeners.click();for(let n=0;n<10;n++)await new Promise(r=>setImmediate(r));};
  return {f,requests,timers,nodes,tick,sheet,byId,type,submit,click,replacing,part};
}
function startView(extra={}){return deskView({id:'started',sections:[],opening:'',start:{way:'topic',steps:['research','outline','draft'],step:'research',job:'r1',started_at:new Date().toISOString(),ended_at:null,problem:'',open:'draft',minutes:14,phase:'',busy:true,status:'working',doing:'Researching'},working:{id:'r1',kind:'desk-research',status:'working',busy:true,part:'research'},...extra});}
async function deskIntakePersistence(){
  const t=deskStartFixture();await t.f.run('sDeskBegin()');
  await t.f.run(`Object.assign(studio.deskStart,{title:'Kept brief',audience:'Operators',point:'Retain work',step:1,tone:'Plain',files:[{id:'capture',state:'ready'}],sourceDraft:{id:'sources',expected:3},file:{name:'draft.md',size:5,arrayBuffer:async()=>new TextEncoder().encode('Hello').buffer}});sDeskKeep(studio.deskStart,false)`);
  await t.click('Save and close');
  assert.equal(t.f.run('studio.screen'),'home');
  const operation=t.f.run('studio.deskStart.operation');
  t.f.run('studio.deskStart=null;studio.intake=null');await t.f.run('sDeskStart()');
  assert.equal(t.f.run('studio.deskStart.title'),'Kept brief');
  assert.equal(t.f.run('studio.deskStart.step'),1);
  assert.equal(t.f.run('studio.deskStart.operation'),operation);
  assert.equal(t.f.run('studio.deskStart.files[0].id'),'capture');
  assert.equal(t.f.run('studio.deskStart.sourceDraft.id'),'sources');
  assert.equal(await t.f.run('encodeImportFile(studio.deskStart.file)'),btoa('Hello'));
  t.f.run("sBlogIntake().request=async()=>{throw Error('Changed in another tab')};studio.deskStart.title='Local correction'");
  assert.equal(await t.f.run('sDeskKeep(studio.deskStart)'),false);
  assert.equal(t.f.run('studio.deskStart.title'),'Local correction');
  assert.match(t.f.run('sBlogIntake().problem'),/Changed in another tab/);
  assert.equal(t.requests.filter(item=>item.url==='/api/desk-create').length,0);
  await assert.rejects(()=>t.f.run('sDeskGo(studio.deskStart)'),/Changed in another tab/);
  const edited=deskStartFixture();await edited.f.run('sDeskBegin()');await edited.f.run('sDeskKeep(studio.deskStart)');
  edited.f.run("studio.deskStart.title='Later edit';studio.deskStart._dirty=true");await edited.f.run('sDeskConsumed(studio.deskStart,sBlogIntake().revision)');
  assert.equal(edited.f.run('studio.deskStart.title'),'Later edit');
  // Discard draft asks in place beside itself (Drafting.confirmInPlace): Keep the form keeps it.
  const clean=deskStartFixture();await clean.f.run('sDeskBegin()');
  const settle=async()=>{for(let n=0;n<20;n++)await Promise.resolve();};
  const asked=()=>clean.nodes().find(n=>n.dataset&&n.dataset.key==='confirm-in-place');
  const answer=key=>descendants(asked()).find(n=>n.dataset&&n.dataset.key===key).listeners.click();
  let discarding=clean.click('Discard draft');await settle();
  assert.ok(asked(),'Discard draft asks in place');
  assert.match(descendants(asked()).map(n=>n.textContent).join(' '),/Discard this unfinished blog form\?/);
  answer('confirm-keep');await discarding;
  assert.notEqual(clean.f.run('studio.deskStart'),null,'Keep the form keeps it');assert.equal(asked(),undefined);
  discarding=clean.click('Discard draft');await settle();answer('confirm-yes');await discarding;
  assert.equal(clean.f.run('studio.deskStart'),null);assert.equal(clean.f.run('sBlogIntake().saved'),null);
}
// A solution brief: Home's card opens the desk start with nothing to choose but what it is about
// and its sources; no kind of post, length or tone; Start asks for the brief way. On the desk,
// Share offers Make the brief in place of Mark as published, and its sheet lists what to look at
// with both downloads.
async function solutionBriefStart(){
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/desk-create')return {...startView(),brief:true,first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return {...startView(),brief:true};
    return null;
  });
  await t.f.run("sRoute('home')");
  await t.click('Write a solution brief');
  assert.equal(t.f.run('studio.screen'),'desk-start');assert.equal(t.f.run('studio.deskStart.brief'),true);
  assert.equal(t.f.get('title').textContent,'New solution brief');
  for(const gone of ['What do you have?','Need an angle?'])assert.ok(!t.nodes().some(n=>n.textContent===gone),gone+' is not asked for a brief');
  assert.ok(t.byId('files-input'),'the messaging and product documents are added here');
  t.type('desk-title','A synthetic platform');t.type('desk-audience','Platform teams');t.type('desk-point','What the made-up platform does.');
  await t.submit();assert.equal(t.f.run('studio.deskStart.step'),1);
  assert.ok(t.nodes().some(n=>n.textContent==='Brand template'));
  assert.ok(t.nodes().some(n=>/icons from the brand’s icon library/.test(n.textContent)),'the start says where the icons come from');
  for(const id of ['desk-kind','desk-length','desk-tone'])assert.equal(t.byId(id),undefined,id+' is not asked for a brief');
  await t.submit();
  const made=t.requests.find(r=>r.url==='/api/desk-create').data;
  assert.equal(made.way,'brief');assert.equal(made.style,'');assert.equal(made.tone,'');assert.equal(made.length,'style');
  assert.equal(made.point,'What the made-up platform does.');assert.equal(made.audience,'Platform teams');assert.equal(made.geo_review,undefined);
  const actions=t.f.run("sDeskShareActions({view:{brief:true,publication:null},id:'b1',mode:'write'}).map(node=>node.textContent)");
  assert.ok(actions.includes('Make the brief'));assert.ok(!actions.includes('Mark as published'));
  t.f.run("sBriefSheet({pages:5,checks:[{label:'Four or five pages',passed:true,detail:''},{label:'One sidebar on a page',passed:false,detail:'Two overlap on page 3.'}],files:{word:{name:'solution-brief.docx',path:'/synthetic/solution-brief.docx',content:'d29yZA=='},pdf:{name:'solution-brief.pdf',path:'/synthetic/solution-brief.pdf',content:'cGRm'}},warnings:['A made-up warning.']})");
  const said=t.sheet().map(n=>n.textContent);
  assert.ok(said.includes('5 pages. 1 thing to look at before it goes out.'));
  assert.ok(said.includes('Look at: One sidebar on a page Two overlap on page 3.'));assert.ok(said.includes('Passed: Four or five pages'));
  for(const label of ['Download PDF','Download Word file','A made-up warning.'])assert.ok(said.includes(label),label);
}
async function deskTopicStart(){
  let polls=0;
  const angles=[{headline:'Retries that keep work',point:'A retry resumes from the last checkpoint.',audience:'Operators'},{headline:'Why jobs stop',point:'Most stops are timeouts.',audience:'Developers'},{headline:'A checkpoint primer',point:'Checkpoints are cheap.',audience:'Newcomers'}];
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/upload')return {files:[{filename:'notes.md',source:{id:'s1'},state:'ready',chars:120,note:''}]};
    if(url==='/api/desk-angles')return {operation:data.operation,job:'a1',status:'queued',busy:true,angles:[],error:''};
    if(url.startsWith('/api/desk-angles?')){polls++;return {operation:new URLSearchParams(url.split('?')[1]).get('operation'),job:'a1',status:'ready',busy:false,angles,error:''};}
    if(url==='/api/desk-create')return {...startView(),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return startView();
    return null;
  });
  // Home's tasks open the new start with what the person brings already chosen.
  await t.f.run("sRoute('home')");
  await t.nodes().find(n=>n.className==='studio-start-form').listeners.submit({preventDefault(){}});
  assert.equal(t.f.run('studio.screen'),'desk-start');assert.equal(t.f.run('studio.deskStart.have'),'topic');
  assert.equal(t.f.get('title').textContent,'New blog');
  assert.equal(t.f.run('studio.deskStart.step'),0);
  assert.ok(t.byId('files-input'),'one source inventory beside the idea');
  t.type('desk-title','Retries');t.type('desk-audience','Operators');t.type('desk-point','Keep the work.');
  assert.equal(t.byId('files-keep').checked,false);
  assert.equal(t.byId('desk-sites').checked,false);assert.equal(t.byId('desk-web').checked,false);
  const picker=t.byId('files-input');picker.files=[{name:'notes.md',size:20,arrayBuffer:async()=>new TextEncoder().encode('Synthetic notes.').buffer}];await picker.listeners.change();
  assert.equal(t.requests.find(r=>r.url==='/api/upload').data.keep,false,'saved with this blog only');
  assert.ok(t.nodes().some(n=>/· Just this blog$/.test(n.textContent)));
  await t.nodes().find(n=>n.attributes['aria-label']==='Keep in the team library · notes.md').listeners.click();
  assert.ok(t.nodes().some(n=>/· To the team library$/.test(n.textContent)));
  assert.ok(!t.requests.some(r=>r.url==='/api/source-keep'),'nothing reaches the library before Start');
  t.byId('desk-sites').checked=true;t.byId('desk-sites').listeners.change();
  assert.ok(t.nodes().some(n=>n.textContent==='docs.example.com'),'the saved site list');
  t.byId('desk-web').checked=true;t.byId('desk-web').listeners.change();
  await t.submit();assert.equal(t.f.run('studio.deskStart.step'),1);
  t.type('desk-kind','how-to');t.type('desk-length','deep');t.type('desk-tone','Warm');
  assert.equal(t.byId('files-input'),undefined,'preferences never ask for sources again');
  await t.nodes().find(n=>n.attributes['aria-label']==='Go to Idea and sources').listeners.click();
  assert.equal(t.f.run('studio.deskStart.step'),0);
  await t.click('Suggest three angles');
  const asked=t.requests.find(r=>r.url==='/api/desk-angles').data;
  assert.match(asked.operation,/^[0-9a-f]{32}$/);
  assert.deepEqual({...asked,operation:undefined},{operation:undefined,title:'Retries',point:'Keep the work.',audience:'Operators',style:'how-to',tone:'Warm',sources:['s1'],library:[]});
  assert.ok(t.nodes().some(n=>/Finding three angles/.test(n.textContent)),'the page says the angles are coming');
  await t.tick();assert.equal(polls,1);
  const cards=t.nodes().filter(n=>/\bdesk-angle\b/.test(n.className));
  assert.equal(cards.length,3,'three angle cards');
  t.type('desk-angle-1-headline','Why long jobs stop');
  await descendants(cards[1]).find(n=>n.textContent==='Use this angle').listeners.click();
  assert.deepEqual(JSON.parse(t.f.run('JSON.stringify([studio.deskStart.title,studio.deskStart.point,studio.deskStart.audience])')),['Why long jobs stop','Most stops are timeouts.','Developers'],'the picked, edited angle is the brief');
  assert.match(t.nodes().find(n=>/\bdesk-angle\b/.test(n.className)&&descendants(n).some(d=>d.textContent==='Using this angle')).className,/desk-angle-picked/);
  t.type('desk-angle-1-point','Most stops are timeouts, and a retry keeps the work.');
  assert.equal(t.f.run('studio.deskStart.point'),'Most stops are timeouts, and a retry keeps the work.');
  await t.click('Suggest three more');
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-angles').at(-1).data.replaces,asked.operation,'the earlier angles are let go');
  await t.tick();await descendants(t.nodes().filter(n=>/\bdesk-angle\b/.test(n.className))[1]).find(n=>n.textContent==='Use this angle').listeners.click();
  await t.submit();assert.equal(t.f.run('studio.deskStart.step'),1);
  await t.submit();
  assert.ok(!t.requests.some(r=>r.url==='/api/source-keep'),'the server keeps a ticked file once the blog is made, not the page before');
  const made=t.requests.find(r=>r.url==='/api/desk-create').data;
  const latest=t.requests.filter(r=>r.url==='/api/desk-angles').at(-1).data.operation;
  assert.ok(Number.isInteger(made.intake_revision)&&made.intake_revision>0);
  assert.deepEqual({...made,operation:undefined},{intake_revision:made.intake_revision,operation:undefined,style:'how-to',tone:'Warm',sources:['s1'],library:[],keep:['s1'],title:'Why jobs stop',way:'topic',length:'deep',draft_first:true,research_from:{sites:['https://docs.example.com'],web:true},angles:latest,point:'Most stops are timeouts.',audience:'Developers'});
  assert.equal(t.f.run('studio.screen'),'desk');
}
async function deskOutlineStarts(){
  const t=deskStartFixture((url)=>{if(url==='/api/desk-create')return {...startView(),first_pass_problem:null};if(url.startsWith('/api/desk?'))return startView();return null;});
  for(const [way,label] of [['outline','Write from my outline'],['shape','Shape an outline with me first']]){
    await t.replacing("sDeskBegin({have:'outline'})");
    /* Default post type follows the supplied idea. */
    assert.ok(t.nodes().some(n=>n.textContent==='Write from my outline')&&t.nodes().some(n=>n.textContent==='Shape an outline with me first'),'both co-author choices');
    t.type('desk-outline','# A synthetic outline\n\n## One\n\nBrief one.\n\n## Two\n');
    await t.click(label);
    await t.submit();await t.submit();
    const made=t.requests.filter(r=>r.url==='/api/desk-create').at(-1).data;
    assert.equal(made.way,way);assert.equal(made.outline,'# A synthetic outline\n\n## One\n\nBrief one.\n\n## Two\n');assert.equal(made.style,'');assert.equal(made.research_from,undefined,'no research unless ticked');
  }
  // An outline with neither a title nor a # line is stopped on the page.
  await t.replacing("sDeskBegin({have:'outline'})");
  /* Default post type follows the supplied idea. */
  t.type('desk-outline','Some notes.');await t.submit();
  assert.ok(t.nodes().some(n=>n.className==='problem'&&/# title line/.test(n.textContent)));
}
// The other ways in reach the desk start too: an interview's outline, and a saved blog's
// details when it has no step-by-step run.
async function deskOtherWaysIn(){
  const outline='# Synthetic interview\n\n## One\n\nBrief one.\n\n## Two\n';
  const t=deskStartFixture((url)=>{
    if(url.startsWith('/api/interview?'))return {id:'interviewed',title:'Synthetic interview',answers:[],notes:'',question:'Anything else?',expected:'i1',outline:true,outline_content:outline};
    if(url.startsWith('/api/run?'))return {__http:400,error:'This blog has no step-by-step run. Open it from Blogs.'};
    if(url==='/api/desk?id=desk-blog')return deskView();
    if(url.startsWith('/api/desk?'))return {__http:400,error:'This blog is not on the desk.'};
    if(url.startsWith('/api/article?')&&url.includes('id=saved'))return {title:'A saved blog',view:{preview:{kind:'draft',text:'Saved text.',truncated:false}}};
    if(url.startsWith('/api/article?'))return {title:'An empty blog',view:{preview:{kind:null,text:'',truncated:false}}};
    if(url==='/api/desk-create')return {...deskView({id:'saved'}),first_pass_problem:null};
    return null;
  });
  const throughKinds=async()=>{/* Default post type follows the supplied idea. */};
  // An interview's outline: a desk start from the outline, with the interview's title.
  await t.f.run("sInterview('interviewed')");
  await t.click('Review outline and start a draft');
  assert.equal(t.f.run('studio.screen'),'desk-start');
  await throughKinds();
  assert.equal(t.byId('desk-outline').value,outline,'the interview outline is pasted for you');
  assert.equal(t.byId('desk-title').value,'Synthetic interview');
  await t.submit();await t.submit();
  let made=t.requests.filter(r=>r.url==='/api/desk-create').at(-1).data;
  assert.equal(made.way,'outline');assert.equal(made.outline,outline);assert.equal(made.title,'Synthetic interview');
  assert.equal(t.requests.some(r=>r.url==='/api/run-create'),false,'no step-by-step run is started');
  // Open writing run on a blog on the desk opens the desk.
  await t.f.run("openBlogRun('desk-blog')");
  assert.equal(t.f.run('studio.screen'),'desk');assert.equal(t.f.run('studio.id'),'desk-blog');
  // A saved draft comes to the desk start as the draft to bring, in the same blog.
  await t.replacing("openBlogRun('saved')");
  assert.equal(t.f.run('studio.screen'),'desk-start');
  assert.equal(t.byId('desk-saved').checked,true,'the saved draft is chosen');
  assert.equal(t.byId('desk-manuscript'),undefined,'nothing to paste');
  assert.equal(t.nodes().some(n=>n.textContent==='Paste text'),false,'and no other draft offered while it is');
  t.byId('desk-saved').checked=false;t.byId('desk-saved').listeners.change();
  assert.ok(t.byId('desk-manuscript'),'unticked, another draft can be pasted');
  t.byId('desk-saved').checked=true;t.byId('desk-saved').listeners.change();
  await t.submit();
  made=t.requests.filter(r=>r.url==='/api/desk-create').at(-1).data;
  assert.equal(made.article,'saved');assert.equal(made.manuscript,undefined);assert.equal(made.title,'A saved blog');assert.equal(made.first_pass,'leave');
  // Paste text still works from there, and the saved draft is not offered on a fresh start.
  await t.replacing("sDeskBegin({have:'draft'})");
  assert.equal(t.byId('desk-saved'),undefined);
  // A blog with no draft yet starts on the desk with its title.
  await t.replacing("openBlogRun('empty')");
  assert.equal(t.f.run('studio.screen'),'desk-start');assert.equal(t.f.run('studio.deskStart.title'),'An empty blog');assert.equal(t.f.run('studio.deskStart.have'),'topic');
  // The old wizard's address opens a fresh desk start.
  await t.f.run("studioNavigate('new')");
  assert.equal(t.f.run('studio.screen'),'desk-start');assert.equal(t.f.run('studio.deskStart.title'),'An empty blog','New blog resumes the unfinished intake');
  assert.equal(t.f.get('title').textContent,'New blog');
}
// A GEO report for a published post: Home's task, a link read and shown, one press for one
// job, the report as a typeset reading document with changes marked, its downloads, Edit
// this post on the desk, Run again, and a new Google Doc only on a press.
function geoReportView(extra={}){
  return {id:'r'.repeat(32),kind:'geo-report',title:'Retry budgets',url:'https://blog.example.com/post',final_url:'https://blog.example.com/post',read_at:'2026-11-02T10:00:00Z',created_at:'2026-11-02T10:00:00Z',status:'ready',error:'',access:{checks:[{key:'noindex',status:'problem',said:'The page asks not to be indexed, in an X-Robots-Tag header.'},{key:'robots',status:'unknown',said:'Couldn’t check robots.txt.'}],eligibility:'These are eligibility checks: never how it will rank.',site_owner:'Site-level settings belong to the site owner.'},collection_item:null,previous:null,changed:null,desk:null,newer:null,
    works:['It defines a retry budget first.'],recommendations:[{n:1,kind:'change',why:'names the subject',help:'The sentence stands on its own.',where:'in the opening',flag:''},{n:2,kind:'faq',label:'FAQ',why:'answers the questions readers ask next',help:'Answers the questions a reader asks next.',where:'before “Next steps”',flag:'Check the facts: this adds a number the post and its sources do not have.'}],advice:'',
    post:[{type:'title',text:'Retry budgets'},{type:'marked',segments:[{t:'text',v:'A budget caps retries. '},{t:'del',v:'It'},{t:'ins',v:'A retry budget'},{t:'text',v:' keeps a service up.'},{t:'note',n:1}],notes:[{n:1,why:'names the subject'}]},{type:'image',name:'chart.png',alt:''},{type:'addition',n:2,kind:'faq',label:'FAQ',heading:'Frequently asked questions',markdown:'**What is it?**\n\nA cap.',note:'From the post.',flag:'Check the facts.'},{type:'heading',level:2,text:'Next steps'},{type:'text',markdown:'Try one route.'}],
    overlaps:[],questions:['what is a retry budget'],sources_needed:[{part:'opening',claim:'A budget caps retries.',kind:'the product documentation',where:'the opening'}],dropped:0,...extra};
}
// What the assistant is doing and the Activity log (ui-kit/activity.js), on the run page, the
// desk, a GEO report and Status. A running job shows its latest line and Show activity; its
// lines are read only when opened, from the `since`th on; the log is read only when opened.
async function activityViews(){
  const asked=[];
  const worker=(text,count)=>({id:'job1',label:'Writing the draft',started_at:'2026-11-03T10:00:00Z',now:{at:'2026-11-03T10:01:00Z',text},count});
  const f=fixture(url=>{asked.push(url);
    if(url.startsWith('/api/activity?')){const q=new URLSearchParams(url.split('?')[1]);
      if(q.get('job'))return {lines:[{at:'2026-11-03T10:00:30Z',text:'Started on a model'},{at:'2026-11-03T10:01:00Z',text:'Searching the web: retry budgets'}].slice(Number(q.get('since'))),count:2,start:Number(q.get('since')),running:true};
      if(q.get('entry'))return {id:q.get('entry'),lines:[{at:'2026-11-03T09:00:00Z',text:'Handing back its answer'}],dropped:0};
      return {jobs:[{id:'e1',label:'Writing the outline',step:'outline',started_at:'2026-11-03T09:00:00Z',ended_at:'2026-11-03T09:02:00Z',outcome:'finished',words:'Finished',steps:1}],running:[],empty:null,limit:200,lines:200};}
    if(url.startsWith('/api/desk?'))return deskView({activity:[worker('Thinking',1)],working:{id:'j1',kind:'desk-draft',status:'working'}});
    return {items:[],total:0};});
  f.loadRunner();f.run(fs.readFileSync('skills/blog-studio/assets/management/activity.js','utf8'));
  const nodes=()=>descendants(f.get('studio-page')),text=()=>nodes().map(e=>e.textContent).join('|');
  const stages=[{stage:'draft',label:'Draft',path:'DRAFT.md',status:'pending'}];
  const found={id:'synthetic',title:'Synthetic blog',status:'working',next:'draft',approval:'page',expected:'v1',enabled:true,directory:'/synthetic',seconds:600,engine:'claude',mode:'write',review_level:'balanced',decisions:[],brief:{goal:'Explain',audience:'Authors'},notes:{},started_at:new Date().toISOString(),stages,activity:[worker('Thinking',1)]};
  f.set('found',found);f.run("studio.screen='run';studio.id=found.id;sRun(found)");
  assert.match(text(),/Writing the draft/);assert.match(text(),/Thinking/);assert.match(text(),/Show activity \(1 step\)/);
  assert.ok(nodes().some(n=>n.className==='card activity-log'),'the run page has the Activity log');
  // A new line changes only the activity: the page is not drawn again, the job is.
  const before=f.run('studio.signature'),page=nodes().find(n=>n.className==='intro');
  f.set('again',{...found,activity:[worker('Searching the web: retry budgets',2)]});
  assert.equal(f.run('sRunSignature(again)'),before,'a new line alone does not draw the run again');
  f.run("sActivityUpdate($('studio-page'),again.activity,{id:again.id})");
  assert.match(text(),/Searching the web: retry budgets/);assert.match(text(),/Show activity \(2 steps\)/);
  assert.ok(nodes().includes(page),'the rest of the run page stays as it was');
  // Show activity reads the lines it has not had, for this blog, from the first.
  const show=nodes().find(n=>n.tagName==='details'&&n.className==='activity-more');show.open=true;await show.listeners.toggle();
  assert.ok(asked.includes('/api/activity?id=synthetic&job=job1&since=0'),asked.join('|'));
  // The Activity log is read only once opened.
  assert.equal(asked.filter(u=>/^\/api\/activity\?id=synthetic$/.test(u)).length,0);
  const log=nodes().find(n=>n.className==='card activity-log');log.open=true;await log.listeners.toggle();await new Promise(r=>setTimeout(r,0));
  assert.ok(asked.includes('/api/activity?id=synthetic'),asked.join('|'));
  assert.match(text(),/Writing the outline/);
  // A poll that draws the page again keeps the focus on the control the person was on.
  const summary=nodes().find(n=>n.tagName==='summary'&&n.dataset.key===`activity-log ${JSON.stringify({id:'synthetic'})} toggle`);
  assert.ok(summary,'the Activity log can be reached by keyboard');
  f.set('was',summary);f.run('document.activeElement=was;was.isConnected=false;document.body={};sRun(found)');
  const again=nodes().find(n=>n.tagName==='summary'&&n.dataset.key===summary.dataset.key);
  assert.ok(again!==summary&&again.focused,'focus follows the Activity log across a redraw');
  f.run('document.activeElement=undefined');
  // A disclosure opened just before a redraw stays open, though its toggle event comes later.
  const card=()=>nodes().find(n=>n.className==='card activity-log');
  card().open=false;await card().listeners.toggle();card().open=true;   // its toggle not yet heard
  f.run('sRun(found)');
  assert.equal(card().open,true,'the Activity log opened by keyboard stays open across a redraw');
  // The desk shows the job in its column and its Activity log beside the draft.
  await f.run("sDesk('desk-blog')");
  assert.match(text(),/Now: |Thinking/);
  assert.ok(nodes().some(n=>n.className==='card activity-log'),'the desk has the Activity log');
  // A GEO report that is working shows its job, and its own log.
  f.set('report',{id:'r'.repeat(32),kind:'geo-report',title:'Retry budgets',url:'',status:'working',activity:[worker('Thinking',1)],works:[],recommendations:[],questions:[],sources_needed:[]});
  f.run("studio.screen='geo-report';studio.geoReport={id:report.id,view:report};sGeoReportRender(studio.geoReport)");
  assert.match(text(),/Thinking/);
  assert.equal(nodes().filter(n=>n.className==='card activity-log').length,1);
  // Status has the Activity log of work for no blog.
  f.run("studio.settings={workspace:'/synthetic'};studio.listing=[];sStatusPage()");
  assert.ok(nodes().some(n=>n.className==='card activity-log'),'Status has the workspace Activity log');
}
async function geoReportJourney(){
  const created=[];let googleSent=0;
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/published-preview')return {status:'preview',preview:'p'.repeat(32),expected:'e'.repeat(32),title:'Retry budgets',content:'# Retry budgets\n\nA budget caps retries.',url:data.url,summary:{words:4,headings:0,links:0,images:0,images_without_alt:0},access:{checks:[{key:'noindex',status:'ok',said:'No noindex.'}],eligibility:'These are eligibility checks.',site_owner:'The site owner’s.'},collection_item:null};
    if(url==='/api/geo-report-start'){created.push(data);return geoReportView({status:'working',works:undefined,post:undefined});}
    const again={id:'s'.repeat(32),previous:'r'.repeat(32),changed:{same:false,since:'2026-11-02T10:00:00Z',added:['Limits'],removed:[],changed:['the opening'],words:[100,120],taken:1,of:1}};
    if(url.startsWith('/api/geo-report?'))return geoReportView(url.includes('s'.repeat(32))?again:created.length===1&&!t.f.run('studio.geoReady')?{status:'working'}:{});
    if(url.startsWith('/api/geo-report-download?')){const format=new URLSearchParams(url.split('?')[1]).get('format');return {filename:'geo-report-retry-budgets.'+format,content:format==='html'?'<!doctype html>':'# GEO report'};}
    if(url==='/api/geo-report-desk')return {...geoReportView(),desk:'deskcopy'};
    if(url.startsWith('/api/desk?'))return deskView({id:'deskcopy'});
    if(url==='/api/geo-report-again')return geoReportView({id:'s'.repeat(32),previous:'r'.repeat(32),changed:{same:false,since:'2026-11-02T10:00:00Z',added:['Limits'],removed:[],changed:['the opening'],words:[100,120],taken:1,of:1}});
    if(url==='/api/geo-report-google-plan')return {plan:'g'.repeat(32),suggestions:1,comments:1,left:0,url:'https://docs.google.com/document/d/new-doc/edit',desk:'deskcopy'};
    if(url==='/api/geo-report-google-send'){googleSent++;return {status:'verified-pending',url:'https://docs.google.com/document/d/new-doc/edit'};}
    if(url==='/api/geo-reports')return {items:[{id:'r'.repeat(32),kind:'geo-report',title:'Retry budgets',url:'https://blog.example.com/post',read_at:'2026-11-02T10:00:00Z',status:'ready',newer:null}]};
    return null;});
  const downloads=[];t.f.set('URL',{createObjectURL:blob=>{downloads.push(blob);return 'blob:x';},revokeObjectURL:()=>{}});t.f.set('Blob',class{constructor(parts,options){this.parts=parts;this.type=options.type;}});
  // Home offers it; Blogs lists a report as a GEO report, never as a draft.
  await t.f.run("sRoute('home')");
  assert.ok(t.nodes().some(n=>n.className==='pick-card'&&/^Get a GEO report for a published post/.test(n.textContent+(n.children[0]?.textContent||''))||n.textContent==='Get a GEO report for a published post'));
  assert.ok(t.nodes().some(n=>n.className==='card-title'&&n.textContent==='GEO reports'));
  await t.f.run("sRoute('blogs')");
  assert.ok(t.nodes().some(n=>n.className==='tag geo-report-badge'&&n.textContent==='GEO report'));
  // New blog offers it too.
  await t.replacing("sDeskBegin({have:'topic'})");
  assert.ok(t.nodes().some(n=>n.textContent==='Only want recommendations for a published post? Get a GEO report'));
  await t.click('Only want recommendations for a published post? Get a GEO report');
  assert.equal(t.f.run('studio.screen'),'geo-start');
  // A link, read on a press and shown read only; nothing starts until the second press.
  const submit=()=>t.nodes().find(n=>n.tagName==='button'&&n.type==='submit');
  assert.equal(submit().textContent,'Read the page');
  await t.submit();
  assert.ok(t.nodes().some(n=>n.className==='problem'&&n.textContent==='Paste the post’s link first.'));
  t.type('geo-link','https://blog.example.com/post');await t.submit();
  assert.equal(t.requests.filter(r=>r.url==='/api/published-preview').length,1);
  assert.equal(created.length,0,'reading starts no job');
  assert.ok(t.nodes().some(n=>n.attributes?.['aria-label']==='The post as it was read'));
  assert.ok(t.nodes().some(n=>n.className==='card-title'&&n.textContent==='Page access (as read)'));
  assert.equal(submit().textContent,'Get the GEO report');
  await t.submit();
  assert.equal(created.length,1,'one press, one job');assert.deepEqual(created[0].published,{preview:'p'.repeat(32),expected:'e'.repeat(32)});assert.match(created[0].operation,/^[0-9a-f]{32}$/);
  assert.equal(t.f.run('studio.screen'),'geo-report');
  assert.ok(t.nodes().some(n=>String(n.className||'').split(' ').includes('desk-working-note')&&/One job/.test(n.textContent)));
  // Ready: the report is an opaque reading document.
  t.f.run('studio.geoReady=true');await t.tick();
  const paper=t.nodes().find(n=>n.tagName==='article'&&/geo-report-paper/.test(n.className));
  assert.ok(paper,'the report is drawn');assert.match(paper.className,/\bpaper\b/,'opaque paper');
  const inside=descendants(paper);
  for(const heading of ['Summary','The post with changes marked','Questions this post answers','Sources needed','Page access'])assert.ok(inside.some(n=>n.tagName==='h2'&&n.textContent===heading),heading);
  assert.ok(inside.some(n=>n.tagName==='del'&&n.textContent==='It'));assert.ok(inside.some(n=>n.tagName==='ins'&&n.textContent==='A retry budget'));
  assert.ok(inside.some(n=>n.className==='review-num'&&n.textContent==='1'));
  assert.ok(inside.some(n=>n.tagName==='aside'&&/geo-report-addition/.test(n.className)),'an addition shown where it goes');
  assert.ok(inside.some(n=>n.className==='geo-report-image'&&n.textContent==='Image: chart.png — no alt text'));
  assert.ok(!inside.some(n=>/score|grade/i.test(n.textContent||'')),'no score or grade');
  // Downloads, each on a press.
  await t.click('Download HTML');await t.click('Download Markdown');
  assert.deepEqual(downloads.map(blob=>blob.type),['text/html;charset=utf-8','text/markdown;charset=utf-8']);
  // A new Google Doc: checked first, then sent on its own press.
  await t.click('Make a Google Doc with these suggestions');
  assert.equal(googleSent,0,'checking sends nothing');
  assert.ok(t.nodes().some(n=>n.textContent==='1 suggestion and 1 comment are ready to send.'));
  await t.click('Send to the Google Doc');assert.equal(googleSent,1);
  assert.ok(t.nodes().some(n=>/^Sent to the new Google Doc/.test(n.textContent)));
  // Run again reads the page again and says what changed since.
  await t.click('Run again');
  assert.equal(t.f.run('studio.id'),'s'.repeat(32));
  assert.ok(t.nodes().some(n=>/added “Limits”/.test(n.textContent)&&/1 of the 1 changes/.test(n.textContent)));
  // Edit this post on the desk: a desk copy with the recommendations in Finishing.
  await t.click('Edit this post on the desk');
  assert.equal(t.f.run('studio.screen'),'desk');assert.equal(t.f.run('studio.id'),'deskcopy');
  assert.equal(t.f.run('studio.desk.finish?.tool'),'geo','Finishing opens at the GEO review');
}
// A published page built by scripts: the no-text refusal offers the assistant chosen in
// Settings, only on a press; its progress, Stop, failure and success are said in place, and
// a found address is read again by Blog Studio. On the GEO report start, Run again and the
// start form's published link.
async function findTextJourney(){
  const LINK='https://www.example.com/news/speed',NO_TEXT='No article text was found on this page. It may be built by scripts, which Blog Studio never runs.';
  const state={found:false,polls:[],next:'working',again:0};
  const job=(status,extra={})=>({id:'f'.repeat(32),url:LINK,status,busy:['queued','working'].includes(status),assistant:'Codex',outcome:status==='ready'?'found':null,error:'',advice:'',...extra});
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/published-preview'){if(!state.found)return {__http:400,code:'no-text',url:data.url,assistant:'Codex',error:NO_TEXT};return {status:'preview',preview:'p'.repeat(32),expected:'e'.repeat(32),title:'Speed is the problem',content:'# Speed is the problem\n\nSpeed is the problem when quality comes last.',url:data.url,summary:{words:9,headings:0,links:0,images:0,images_without_alt:0},access:null,collection_item:null,read_from:{address:'https://www.example.com/api/getjson',found_by:'Codex'}};}
    if(url==='/api/published-find-text')return job('queued');
    if(url.startsWith('/api/published-find-text?')){state.polls.push(url);if(state.next==='ready')state.found=true;return job(state.next,state.next==='failed'?{error:'The address Codex found is on another host (api.example.net), not the post’s own, so Blog Studio did not read it.',advice:'Paste the post’s text instead.'}:{});}
    if(url==='/api/published-find-text-stop')return job('cancelled');
    if(url==='/api/geo-report-again'){state.again++;if(!state.found)return {__http:400,code:'no-text',url:LINK,assistant:'Codex',error:NO_TEXT};return geoReportView({id:'s'.repeat(32),previous:'r'.repeat(32)});}
    if(url.startsWith('/api/geo-report?'))return geoReportView(url.includes('s'.repeat(32))?{id:'s'.repeat(32)}:{url:LINK,final_url:LINK});
    return null;});
  const asks=()=>t.requests.filter(r=>r.url==='/api/published-find-text');
  const reads=()=>t.requests.filter(r=>r.url==='/api/published-preview').length;
  const box=()=>t.nodes().find(n=>n.className==='find-text');
  const inBox=()=>descendants(box());
  const askFocused=()=>!!inBox().find(n=>n.tagName==='button'&&n.textContent==='Ask Codex to find the post’s text')?.focused;
  // The GEO report start: a page with no text offers the button, named for the assistant.
  await t.f.run('sGeoBegin()');
  t.type('geo-link',LINK);await t.submit();
  assert.ok(box(),'the offer is shown');assert.ok(askFocused(),'focus goes to the offer');
  assert.deepEqual(t.nodes().filter(n=>n.className==='problem'&&n.textContent).map(n=>n.textContent),[NO_TEXT],'the refusal is said once');
  assert.equal(inBox()[0].textContent,NO_TEXT,'first, in the offer');assert.equal(inBox()[0].attributes.role,'alert');
  assert.ok(inBox().some(n=>n.tagName==='button'&&n.textContent==='Ask Codex to find the post’s text'));
  assert.ok(inBox().some(n=>/Codex, your assistant/.test(n.textContent)&&/takes a minute or two/.test(n.textContent)),'it says it uses the assistant and how long');
  assert.ok(inBox().some(n=>/Or paste the post’s text instead\.$/.test(n.textContent)),'the other way, once');
  assert.equal(inBox().filter(n=>/built by scripts/.test(n.textContent)).length,1,'said once');
  assert.equal(asks().length,0,'it never runs by itself');
  // A press asks once; progress is a status line, with Stop, and focus moves to Stop.
  await t.click('Ask Codex to find the post’s text');
  assert.equal(asks().length,1);assert.equal(asks()[0].data.url,LINK);assert.match(asks()[0].data.operation,/^[0-9a-f]{32}$/);
  const line=inBox().find(n=>String(n.className||'').split(' ').includes('desk-working-note'));
  assert.equal(line.textContent,'Codex is looking for where this page gets its text…');assert.equal(line.attributes.role,'status');
  const stop=inBox().find(n=>n.tagName==='button'&&n.textContent==='Stop');assert.ok(stop.focused,'focus follows the work');
  await t.tick();assert.equal(state.polls.length,1,'it is watched');assert.ok(box(),'still working');
  assert.equal(inBox().find(n=>n.tagName==='button'&&n.textContent==='Stop'),stop,'not drawn again while it works, so focus stays on Stop');
  // A failure says why, with the paste advice, and offers to ask again.
  state.next='failed';await t.tick();
  const failed=inBox().find(n=>n.className==='problem');
  assert.equal(failed.textContent,'The address Codex found is on another host (api.example.net), not the post’s own, so Blog Studio did not read it. Paste the post’s text instead.');
  assert.equal(failed.attributes.role,'alert');
  assert.ok(inBox().find(n=>n.tagName==='button'&&n.textContent==='Ask Codex again').focused);
  assert.equal(reads(),1,'a failed search reads nothing again');
  // Stop: cancelled, said quietly, and it can be asked again.
  state.next='working';await t.click('Ask Codex again');assert.equal(asks().length,2);assert.notEqual(asks()[1].data.operation,asks()[0].data.operation,'a new search');
  await t.click('Stop');
  assert.ok(t.requests.some(r=>r.url==='/api/published-find-text-stop'&&r.data.id==='f'.repeat(32)));
  assert.ok(inBox().some(n=>n.textContent==='Stopped. Nothing was kept.'));
  // Success: the page is read again, from the address it found, and shown before anything starts.
  await t.click('Ask Codex again');state.next='ready';await t.tick();
  assert.equal(reads(),2,'read again once found');
  assert.equal(box(),undefined,'the offer goes');
  assert.ok(t.nodes().some(n=>n.attributes?.['aria-label']==='The post as it was read'));
  assert.ok(t.nodes().some(n=>n.className==='quiet'&&n.textContent==='Read from the site’s content address, found by Codex.'));
  assert.equal(t.nodes().find(n=>n.tagName==='button'&&n.type==='submit').textContent,'Get the GEO report');
  // A changed link lets the offer go.
  state.found=false;state.next='working';await t.f.run("sRoute('geo-start')");t.f.run('studio.geoStart.preview=null');
  await t.f.run('sGeoStart()');t.type('geo-link',LINK+'-2');await t.submit();assert.ok(box());
  t.type('geo-link',LINK+'-3');assert.equal(t.f.run('studio.geoStart.find'),null);assert.equal(box().hidden,true);
  // Run again on a report whose page now finds no text: the same offer, then Run again goes ahead.
  await t.f.run("sRoute('geo-report','"+'r'.repeat(32)+"')");
  await t.click('Run again');
  assert.equal(state.again,1);assert.ok(askFocused(),'focus goes to the offer after Run again');
  assert.ok(t.nodes().some(n=>n.className==='card-title'&&n.textContent==='Find the post’s text'));
  assert.ok(t.nodes().some(n=>n.className==='problem'&&n.textContent===NO_TEXT));
  await t.click('Ask Codex to find the post’s text');assert.equal(asks().at(-1).data.url,LINK);
  state.next='ready';await t.tick();
  assert.equal(state.again,2,'Run again goes ahead once the text is found');
  assert.equal(t.f.run('studio.id'),'s'.repeat(32));
  // The start form's published link: the Read the page button and the start button both offer it.
  state.found=false;state.next='working';
  await t.replacing("sDeskBegin({have:'draft'})");await t.click('Link to a published post');
  t.type('desk-link',LINK);await t.click('Read the page');
  assert.ok(t.nodes().some(n=>n.className==='problem'&&n.textContent===NO_TEXT));assert.ok(askFocused(),'focus goes to the offer after Read the page');
  assert.ok(inBox().some(n=>n.tagName==='button'&&n.textContent==='Ask Codex to find the post’s text'));
  t.f.run('studio.deskStart.find=null');await t.f.run('sDeskStart()');assert.equal(box(),undefined);
  await t.submit();
  assert.ok(box(),'Read the page and start offers it too');assert.ok(askFocused(),'and focus goes to it');
  assert.deepEqual(t.nodes().filter(n=>n.className==='problem'&&n.textContent).map(n=>n.textContent),[NO_TEXT]);
  await t.click('Ask Codex to find the post’s text');state.next='ready';await t.tick();
  assert.ok(t.nodes().some(n=>n.attributes?.['aria-label']==='The post as it was read'),'found and shown before starting');
  assert.equal(t.nodes().find(n=>n.tagName==='button'&&n.type==='submit').textContent,'Start');
  assert.ok(!t.requests.some(r=>r.url==='/api/desk-create'),'nothing starts by itself');
  // Someone who may only read sees the offer, but cannot press it.
  state.found=false;await t.replacing("sDeskBegin({have:'draft'})");await t.click('Link to a published post');t.type('desk-link',LINK);await t.click('Read the page');
  t.f.run('access.actions.edit=false');await t.f.run('sDeskStart()');
  assert.equal(inBox().find(n=>n.tagName==='button').disabled,true);
  t.f.run('access.actions.edit=true');
}
// Polishing or reviewing a draft is one screen: the draft, what happens first, and optional
// tone and sources. No kind of post unless the draft is reshaped to one, and no step tabs.
async function deskPolishStart(){
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/desk-create')return {...deskView({id:'polished'}),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return deskView({id:'polished'});
    if(url==='/api/upload')return {files:[{filename:'facts.md',source:{id:'s1'},state:'ready',chars:80,note:''}]};
    if(url==='/api/published-preview'){if(data.url==='https://blog.example.com/locked')return {__http:400,error:'This page asks for a sign-in, so Blog Studio could not read the post. Paste its text or upload it instead.'};return {status:'preview',preview:'p'.repeat(32),expected:'e'.repeat(32),title:'Retry budgets',content:'# Retry budgets\n\nA retry budget caps retries.',url:data.url||'https://blog.example.com/post',summary:{words:5,headings:0,links:0,images:1,images_without_alt:1},access:null,collection_item:data.item?{id:data.item,location:data.location}:null};}
    return null;});
  const creates=()=>t.requests.filter(r=>r.url==='/api/desk-create'),made=()=>creates().at(-1).data;
  const paste=()=>t.type('desk-manuscript','# A synthetic draft\n\n## One\n\nSome text.');
  const first=()=>t.nodes().find(n=>n.attributes?.['aria-label']==='When the desk opens');
  const pressed=()=>first().children.filter(n=>n.tagName==='button'&&n.attributes['aria-pressed']==='true').map(n=>n.textContent);
  const fold=label=>t.nodes().find(n=>n.tagName==='details'&&n.children[0].tagName==='summary'&&n.children[0].children[0].textContent===label);
  const single=()=>{assert.ok(!t.nodes().some(n=>/intake-progress|workflow-steps/.test(n.className||'')),'no step tabs');assert.ok(!t.nodes().some(n=>n.className==='pick-card'),'no kind cards');assert.ok(!t.nodes().some(n=>n.textContent==='What are you writing?'));};
  // Home says it plainly, and Edit a draft lands on the one screen.
  await t.f.run("sRoute('home')");
  assert.ok(t.nodes().some(n=>n.className==='studio-start-hint'&&n.textContent.includes('Google Docs, a file or pasted text')));
  await t.click('Edit a draft');
  assert.equal(t.f.run('studio.screen'),'desk-start');assert.equal(t.f.get('title').textContent,'Polish a draft');
  single();
  assert.equal(t.byId('desk-kind'),undefined,'no kind of post unless reshaping');
  for(const id of ['desk-sites','desk-web','desk-length'])assert.equal(t.byId(id),undefined,id+' is for new writing');
  assert.deepEqual(first().children.filter(n=>n.tagName==='button').map(n=>n.textContent),['Check spelling and grammar','Check facts','Just give feedback','Review for AI search (GEO)','Reshape to fit a kind of post','Leave it as it is']);
  assert.deepEqual(pressed(),['Check spelling and grammar'],'checking spelling and grammar is the default');
  const firstCard=()=>t.nodes().find(n=>n.tagName==='section'&&descendants(n).includes(first()));
  assert.ok(descendants(firstCard()).some(n=>n.tagName==='p'&&n.textContent==='See each fix marked in your text, then accept or reject it. Nothing changes until you accept.'),'the line sits under the choices');
  // The silent Proofread and tighten is gone from this screen: Copy edit replaces it.
  assert.ok(!t.nodes().some(n=>/Proofread and tighten|To approve each fix first/.test(n.textContent)));
  // The first pass works on the opening too, so its card waits with the sections.
  assert.equal(t.f.run("sDeskWorkingIn({working:{kind:'desk-first-pass',part:'sections'}},'opening')"),true);assert.equal(t.f.run("sDeskWorkingIn({working:{kind:'desk-first-pass',part:'sections'}},'title')"),false);
  for(const kind of ['desk-outline','desk-draft'])assert.equal(t.f.run("sDeskWorkingIn({working:{kind:'"+kind+"',part:'sections'}},'opening')"),false,kind+' leaves the opening to type in');
  // A note for a draft with no headings revises the opening, and says so.
  assert.equal(t.f.run("sDeskStatusWords({view:{working:{kind:'desk-revise-all',part:'opening',total:1,index:0}}})"),'Revising the opening…');
  assert.equal(t.f.run("sDeskStatusWords({view:{working:{kind:'desk-revise-all',part:'aaaaaaaa',total:3,index:1}}})"),'Revising section 2 of 3…');
  const said=t.f.run("sDeskProblem({view:{jobs:[{id:'j',chain:'c'}],chain:{working:false,revised:0,total:1,problems:[{part:'opening',heading:'the opening',error:'Bad.'}]}}})");
  assert.deepEqual(descendants(said).filter(n=>['p','li'].includes(n.tagName)).map(n=>n.textContent),['Your note was not applied:','The opening: Bad.']);
  // History says what restoring a version from before a division does.
  assert.equal(t.f.run("deskVersionNote({divided:['a','b']})"),'Restoring this also takes out the 2 sections the first pass added. They can be brought back under Outline in the parts list.');
  assert.equal(t.f.run("deskVersionNote({})"),'');
  // Tone and the fact check's sources are folded and optional; Keep stays unticked.
  assert.equal(!!fold('Tone (optional)').open,false);assert.equal(t.byId('desk-tone').value,'Clear');
  assert.equal(!!fold('Check facts against your sources (optional)').open,false);
  assert.equal(t.byId('files-keep').checked,false);
  // Start with the default: Copy edit, no kind of post, no research and no length.
  paste();await t.submit();
  let sent=made();
  assert.equal(sent.first_pass,'copyedit');assert.equal(sent.style,'');assert.match(sent.manuscript,/## One/);assert.equal(sent.tone,'Clear');
  for(const key of ['way','length','research_from','point'])assert.equal(sent[key],undefined,key);
  assert.deepEqual(sent.sources,[],'no sources needed');
  assert.equal(t.f.run('studio.screen'),'desk');assert.equal(t.f.run('studio.desk.mode'),'review','it lands in Review mode');assert.equal(t.f.run('studio.stage'),'review','kept in the address');
  // An existing manuscript is checked directly. A saved review must not hide its results.
  await t.replacing("sDeskBegin({have:'draft'})");paste();await t.click('Check facts');
  const count=creates().length;await t.submit();assert.equal(creates().length,count);
  const web=t.byId('desk-facts-web');web.checked=true;web.listeners.change();
  await t.submit();assert.equal(made().first_pass,'web-facts');
  assert.equal(t.f.run('studio.desk.finish.tool'),'facts');
  assert.equal(t.f.run('studio.desk.mode'),null);
  assert.equal(t.byId('finish-facts-web').checked,true);
  // Just give feedback: Finishing's feedback is queued as the desk opens; nothing is rewritten.
  await t.replacing("sDeskBegin({have:'draft'})");paste();
  await t.click('Just give feedback');
  assert.ok(t.nodes().some(n=>n.textContent==='Comments on shape, argument, audience and claims appear beside each part. Nothing in the text changes.'));
  await t.submit();
  sent=made();assert.equal(sent.first_pass,'feedback');assert.equal(sent.style,'');assert.equal(t.f.run('studio.desk.mode'),null,'feedback opens the full desk');assert.equal(t.f.run('studio.stage'),null);
  // Review for AI search: the GEO review is queued as the desk opens, and Finishing opens at
  // it; its proposals wait there. Nothing in the text changes.
  await t.replacing("sDeskBegin({have:'draft'})");paste();
  await t.click('Review for AI search (GEO)');
  assert.ok(t.nodes().some(n=>n.textContent===t.f.run('DESK_POLISH_SAYS.geo')));
  assert.match(t.f.run('DESK_POLISH_SAYS.geo'),/clearer answers, consistent names, cited evidence and passages that stand on their own/);
  assert.equal(t.byId('desk-geo-review'),undefined,'the first pass is the GEO review: no second choice');
  await t.submit();
  sent=made();assert.equal(sent.first_pass,'geo');assert.equal(t.f.run('studio.desk.mode'),null,'the full desk');assert.equal(t.f.run('studio.desk.finish?.tool'),'geo','Finishing opens at the GEO review');
  // Link to a published post: read once on a press, shown, then started on a copy.
  await t.replacing("sDeskBegin({have:'draft'})");
  await t.click('Link to a published post');
  await t.click('Review for AI search (GEO)');
  assert.equal(t.nodes().find(n=>n.tagName==='button'&&n.type==='submit').textContent,'Read the page and start');
  const reads=t.requests.filter(r=>r.url==='/api/published-preview').length;
  const startsBefore=creates().length;
  await t.submit();
  assert.ok(t.nodes().some(n=>n.className==='problem'&&n.textContent==='Paste the post’s link first.'));
  t.type('desk-link','https://blog.example.com/locked');await t.click('Read the page');
  assert.ok(t.nodes().some(n=>n.className==='problem'&&/asks for a sign-in/.test(n.textContent)),'a login wall is said plainly');
  assert.equal(creates().length,startsBefore,'nothing starts from a refused read');
  t.type('desk-link','https://blog.example.com/post');await t.click('Read the page');
  assert.equal(t.requests.filter(r=>r.url==='/api/published-preview').length,reads+2);
  assert.equal(creates().length,startsBefore,'reading starts nothing');
  assert.ok(t.nodes().some(n=>n.attributes?.['aria-label']==='The post as it was read'),'the read is shown before starting');
  assert.ok(t.nodes().some(n=>/1 image has no alt text/.test(n.textContent)));
  assert.equal(t.nodes().find(n=>n.tagName==='button'&&n.type==='submit').textContent,'Start');
  await t.submit();
  sent=made();assert.deepEqual(sent.published,{preview:'p'.repeat(32),expected:'e'.repeat(32)});assert.equal(sent.first_pass,'geo');assert.equal(sent.manuscript,undefined);
  // A post from a team collection: its saved text is shown, then a copy starts with the review.
  await t.f.run("reviewForSearch({id:'post-1',location:'local',title:'Old post'})");
  assert.equal(t.f.run('studio.deskStart.first_pass'),'geo');
  for(let i=0;i<10;i++)await new Promise(resolve=>setImmediate(resolve));  // the saved post is read
  assert.ok(t.nodes().some(n=>/A copy of “Old post” from your team library comes to the desk/.test(n.textContent)));
  assert.ok(t.nodes().some(n=>n.attributes?.['aria-label']==='The post as saved in the collection'));
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/published-preview').at(-1).data,{item:'post-1',location:'local'});
  await t.submit();
  sent=made();assert.equal(sent.published.preview,'p'.repeat(32));assert.equal(sent.first_pass,'geo');
  // Reshape reveals the kind of post, the same catalog, and needs one.
  await t.replacing("sDeskBegin({have:'draft'})");paste();
  await t.click('Reshape to fit a kind of post');
  assert.deepEqual(t.byId('desk-kind').children.map(n=>[n.value,n.textContent]),[['','Choose a kind of post'],['how-to','How-to and tutorial']],'retired kinds are not offered');
  const before=creates().length;await t.submit();
  assert.ok(t.nodes().some(n=>n.className==='problem'&&n.textContent==='Choose a kind of post to reshape the draft to.'));
  assert.equal(creates().length,before,'nothing is made without a kind to reshape to');
  t.type('desk-kind','how-to');await t.submit();
  sent=made();assert.equal(sent.first_pass,'reshape');assert.equal(sent.style,'how-to');
  // A kind picked and then let go is not sent; sources from the fold go with the blog.
  await t.replacing("sDeskBegin({have:'draft'})");paste();
  await t.click('Reshape to fit a kind of post');t.type('desk-kind','how-to');
  await t.click('Leave it as it is');
  assert.equal(t.byId('desk-kind'),undefined);
  assert.ok(t.nodes().some(n=>n.textContent==='The draft opens on the desk as it is, for your own edits and notes.'));
  const picker=t.byId('files-input');picker.files=[{name:'facts.md',size:20,arrayBuffer:async()=>new TextEncoder().encode('Synthetic facts.').buffer}];await picker.listeners.change();
  assert.equal(fold('Check facts against your sources (optional)').open,true,'the fold stays open with a source in it');
  await t.submit();
  sent=made();assert.equal(sent.first_pass,'leave');assert.equal(sent.style,'');assert.deepEqual(sent.sources,['s1']);assert.equal(sent.keep,undefined,'kept only if ticked');
  // From the stepped start, choosing A draft switches to the one screen.
  await t.replacing("sDeskBegin({have:'topic'})");
  t.f.run("studio.deskStart.kind='how-to'");
  assert.equal(t.f.run('studio.deskStart.step'),0,'the task comes first');
  await t.click('A draft');
  single();assert.deepEqual(pressed(),['Check spelling and grammar']);
  paste();await t.submit();
  sent=made();assert.equal(sent.first_pass,'copyedit');assert.equal(sent.style,'','the kind chosen earlier is not needed to proofread');
  // And back: something new returns to the steps, with the kind already chosen.
  await t.replacing("sDeskBegin({have:'draft'})");
  await t.click('Writing something new? Start from a topic or an outline');
  assert.ok(t.nodes().some(n=>n.className==='intake-progress intake-guided'));assert.equal(t.f.run('studio.deskStart.have'),'topic');
  // A kind picked to reshape, then let go, is the kind for the new writing.
  await t.replacing("sDeskBegin({have:'draft'})");await t.click('Reshape to fit a kind of post');t.type('desk-kind','how-to');await t.click('Leave it as it is');
  assert.equal(t.f.run('studio.deskStart.style'),'');
  await t.click('Writing something new? Start from a topic or an outline');
  assert.equal(t.f.run('studio.deskStart.style'),'how-to');
}
// Search my sites on the desk start: the shared list prefilled with a tick per site, a site
// added for this blog checked by the server and sent with it only, and none ticked refused.
async function deskResearchSites(){
  const words={no_sites:'Choose at least one of your sites, or turn your sites off.'};
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research:'none',tone:'Clear',author:''},research_sites:['https://blogs.vmware.com/tanzu','https://docs.example.com'],research_words:words},sources:[],profiles:[],styles:[],agents:{codex:true}};
    if(url==='/api/research-site'){if(data.site.startsWith('http://'))return {__http:400,error:'"http://intranet.example": research sites use https only.'};return {site:'https://extra.example.org/guide',shown:'extra.example.org/guide'};}
    if(url==='/api/desk-create')return {...startView(),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return startView();
    return null;});
  const text=()=>t.nodes().map(n=>n.textContent),add=()=>t.byId('desk-research-add');
  await t.replacing("sDeskBegin({have:'topic'})");
  /* Default post type follows the supplied idea. */
  t.type('desk-title','Sites');t.type('desk-point','Read only what is ours.');
  t.byId('desk-sites').checked=true;t.byId('desk-sites').listeners.change();
  assert.deepEqual([0,1].map(at=>t.byId('desk-research-site-'+at).checked),[true,true],'the shared list is prefilled');
  assert.ok(text().includes('blogs.vmware.com/tanzu')&&text().includes('docs.example.com'));
  assert.equal(t.nodes().find(n=>n.className==='quiet site-search').textContent,'Your sites are searched with the assistant’s web search; only pages under them are saved.');
  t.byId('desk-research-site-1').checked=false;t.byId('desk-research-site-1').listeners.change();
  add().value='http://intranet.example';add().listeners.input();
  await t.click('Add the site');
  assert.ok(text().includes('"http://intranet.example": research sites use https only.'),'the server refuses a bad site: '+text().join('|'));
  add().value='extra.example.org/guide/';add().listeners.input();
  await t.click('Add the site');
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/research-site').at(-1).data,{site:'extra.example.org/guide/'});
  assert.equal(t.byId('desk-research-site-2').checked,true,'an added site is ticked');
  assert.ok(text().includes(' · this piece of work only'));
  let prevented=false;add().listeners.keydown({key:'Enter',preventDefault(){prevented=true;}});assert.equal(prevented,true,'Return adds the site');
  assert.equal(t.f.run('studio.deskStart.step'),0,'and never moves on');
  // Your sites with none ticked: the shared sentence, and the start does not go on.
  for(const at of [0,2]){t.byId('desk-research-site-'+at).checked=false;t.byId('desk-research-site-'+at).listeners.change();}
  await t.submit();await t.submit();
  assert.ok(text().includes(words.no_sites),text().join('|'));assert.equal(t.f.run('studio.deskStart.step'),0);
  t.byId('desk-research-site-2').checked=true;t.byId('desk-research-site-2').listeners.change();
  await t.submit();await t.submit();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-create').data.research_from,{sites:['https://extra.example.org/guide'],web:false},'the added site goes with this blog');
  assert.deepEqual(t.requests.filter(r=>r.data).map(r=>r.url),['/api/research-site','/api/research-site','/api/desk-create'],'the shared list is not changed');
}
// The desk start's research ticks begin where Settings' research for new blogs is: your
// sites and the public web as ticked there (your sites only with a shared list), an older
// word as it meant, and the person can change them for one blog.
async function deskResearchDefault(){
  let research={documents:true,sites:true,web:true},sites=['https://docs.example.com'];
  const t=deskStartFixture((url)=>{
    if(url==='/api/run-options')return {settings:{defaults:{engine:'codex',seconds:600,research,tone:'Clear',author:''},research_sites:sites},sources:[],profiles:[],styles:[],agents:{codex:true}};
    if(url==='/api/desk-create')return {...startView(),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return startView();
    return null;});
  const begin=async()=>{t.f.run('studio.options=null');await t.replacing("sDeskBegin({have:'topic'})");/* Default post type follows the supplied idea. */t.type('desk-title','Defaults');t.type('desk-point','Start where Settings says.');};
  const ticks=()=>[t.byId('desk-sites').checked,t.byId('desk-web').checked];
  await begin();
  assert.deepEqual(ticks(),[true,true],'both ticked as in Settings');
  assert.ok(t.nodes().some(n=>n.textContent==='docs.example.com'),'with the shared list open');
  assert.ok(t.byId('desk-research-on'),'research remains optional');
  t.byId('desk-web').checked=false;t.byId('desk-web').listeners.change();
  await t.submit();await t.submit();
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-create').at(-1).data.research_from,{sites:['https://docs.example.com'],web:false},'changed for this blog only');
  // Your documents only: both off, and nothing researched.
  research={documents:true,sites:false,web:false};await begin();
  assert.deepEqual(ticks(),[false,false]);
  // Your sites with no shared list stay off; an older word reads as it meant.
  research={documents:true,sites:true,web:false};sites=[];await begin();
  assert.deepEqual(ticks(),[false,false],'no shared list, no sites to search');
  research='web-allowed';await begin();
  assert.deepEqual(ticks(),[false,true]);
  research='none';await begin();
  assert.deepEqual(ticks(),[false,false]);
}
async function deskCurrentStatus(){
  const review={humanize:null,problem:''},geo_review={status:'waiting',waiting:'draft'};
  let view=startView({review,geo_review});
  const t=deskStartFixture(url=>url.startsWith('/api/desk?')?view:
    url==='/api/desk-retry'?startView({review,start:{...startView().start,research_progress:view.start.research_progress}}):null);
  t.f.enableBand();
  t.f.run(fs.readFileSync('skills/blog-studio/assets/management/research.js','utf8'));
  const status=()=>t.nodes().find(n=>n.classList.contains('move-card'));
  const message=()=>descendants(status()).map(n=>n.textContent).join(' ');
  const check=(title,words,state)=>{
    assert.equal(status().attributes.role,'status');
    assert.equal(status().querySelector('.move-title').textContent,title);
    assert.match(message(),words);
    assert.equal(t.nodes().find(n=>n.className==='workbench-pulse').dataset.state,state);
  };
  await t.f.run("sRoute('desk','started','review')");
  check('Researching',/Outlining starts automatically/,'working');
  view={...view,start:{...view.start,status:'queued',step:'outline',doing:'Outlining'},working:{...view.working,kind:'desk-outline',status:'queued'}};
  await t.tick();
  check('Outline queued',/start automatically/,'still');
  assert.ok(!t.nodes().some(n=>n.textContent==='Reading your sources'));
  view=startView({review,geo_review});
  view={...view,start:{...view.start,problem:'Research stopped.',busy:false},working:null};
  await t.tick();t.f.run('sDeskResized()');
  check('Research stopped',/Nothing is running/,'yours');
  assert.ok(!t.nodes().some(n=>n.className==='geo-pointer-says'));
  const open=async found=>{view=found;t.f.run('studio.desk=null');await t.f.run("sRoute('desk','started','review')");};
  const stopped={...view,start:{...view.start,research_progress:{phase:'check-incomplete',review_coverage:{read:10,total:15,unread:5}}}};
  await open(stopped);
  check('Source check stopped',/10 of 15 sources checked. Nothing is running/,'yours');
  assert.ok(t.nodes().some(n=>n.textContent==='Saved research and check details'));
  await t.click('Retry source check');
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-retry').data,{id:'started'});
  assert.ok(!t.nodes().some(n=>n.textContent==='Independent check incomplete'));
  await open(stopped);
  await t.click('Write draft now');
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-retry').at(-1).data,{id:'started',draft_first:true});
  await open(deskView({id:'started',review,opening:'',sections:[{id:'aaaaaaaa',heading:'One',text:''}]}));
  check('Outline ready',/Write the draft/,'yours');
  const draft=deskView({id:'started',review}),job={id:'f1',kind:'finish-facts',part:'finishing',busy:true};
  await open({...draft,working:{...job,status:'queued'}});
  check('Fact check queued',/start automatically/,'still');
  assert.doesNotMatch(message(),/Working/);
  view={...draft,working:{...job,status:'working'}};await t.tick();
  check('Checking facts against your sources',/You can edit now/,'working');
  view=draft;await t.tick();
  check('Draft ready',/check spelling and grammar/,'yours');
  await open({...draft,jobs:[{id:'c1',kind:'finish-copyedit',error:'Stopped.',busy:false,status:'failed'}]});
  check('Check stopped',/Check again/,'yours');
  await open({...draft,publication:'https://example.org/post'});
  check('Published',/Published/,'still');
}
async function deskProofreadingReadiness(){
  // Even an untouched blog has review preferences in a real desk response.
  const review={humanize:null,problem:''},check='Check spelling and grammar';
  let view=startView({review});
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-save')return view={...view,opening:data.text,revision:view.revision+1};
  });
  const offers=label=>[...t.nodes(),...descendants(t.f.get('actions'))].some(n=>n.textContent===label&&n.listeners.click);
  const reopen=async()=>{t.f.run('studio.desk=null');await t.f.run("sRoute('desk','started','review')");};
  await reopen();
  t.f.run('sDeskResized()');
  assert.ok(t.nodes().some(n=>n.textContent==='Researching')&&!offers(check));
  view={...view,working:null,start:{...view.start,busy:false,problem:'Research stopped.'}};
  await t.tick();t.f.run('sDeskResized()');
  assert.ok(offers('Draft, then check')&&!offers(check),'resizing keeps recovery actions');
  const section={id:'aaaaaaaa',heading:'First',brief:'Discuss the example.',text:'  '};
  view=deskView({id:'started',review,opening:'  ',sections:[section],start:{...view.start,ended_at:new Date().toISOString(),step:null,problem:'',open:'outline'}});
  await reopen();
  assert.ok(offers('Write the draft')&&!offers(check)&&!offers('Review fixes'));
  await t.click('Finishing');
  assert.ok(t.nodes().some(n=>n.textContent==='Headline and opening'));
  assert.ok(!t.nodes().some(n=>['Copy edit','Finish this post'].includes(n.textContent)));
  view=deskView({id:'started',review,opening:'',sections:[]});
  await reopen();
  assert.equal(t.f.run('studio.desk.reading'),'edit');
  assert.ok(!offers(check));
  const editor=t.f.run('studio.desk.cards.opening.deskInput');
  assert.ok(editor);
  t.f.run("DESK_KIT.typed(studio.desk,'opening','First words.')");await t.tick();
  assert.ok(offers('Review fixes'),'saving the first words enables review without a reload');
  assert.equal(t.f.run('studio.desk.cards.opening.deskInput'),editor,'typing keeps the same editor');
  t.f.run("DESK_KIT.typed(studio.desk,'opening','')");await t.tick();
  assert.ok(!offers('Review fixes'));
  view={...view,sections:[{...section,text:'First sentence.'}],working:{id:'f1',kind:'finish-facts',part:'finishing',busy:true,status:'working'}};
  await reopen();
  assert.ok(!offers(check),'no competing check during a background job');
  const refresh=next=>{
    t.f.set('nextView',next);
    t.f.run('{const held=studio.desk,before=held.view;held.view=nextView;sDeskRefresh(held,before);}');
  };
  refresh({...view,working:null});
  assert.ok(offers(check),'section text alone is enough after the job ends');
  const previous=t.nodes().find(n=>n.textContent===check);
  refresh({...view,working:null,sections:[section]});
  assert.ok(!offers(check),'deleting the last words removes the action');
  await previous.listeners.click();
  assert.ok(!t.requests.some(r=>r.url==='/api/desk-review'),'a stale click cannot submit an empty draft');
  refresh({...view,working:null,opening:'Opening only.',sections:[section]});
  assert.ok(offers(check),'opening text alone is enough');
}
async function deskProgress(){
  let view=startView();
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-stop'){view=startView({working:null,start:{...view.start,busy:false,status:'cancelled',problem:'Stopped. Choose Retry to start this step again.'}});return view;}
    if(url==='/api/desk-retry'){view=startView();return view;}
    return null;
  });
  await t.f.run("sRoute('desk','started')");
  const lede=t.nodes().find(n=>n.className==='lede');
  assert.equal(lede.textContent,'Nothing needed from you. The draft opens here when it is ready, in about 14 minutes.');
  assert.ok(t.nodes().some(n=>n.textContent==='Researching'));
  assert.ok(t.nodes().some(n=>n.textContent==='Under way'),'the current step in words');
  assert.equal(t.nodes().filter(n=>/desk-clock/.test(n.className)).length,1,'one clock for the whole start');
  assert.match(t.nodes().find(n=>/desk-clock/.test(n.className)).textContent,/so far, for the whole start/);
  assert.equal(t.f.get('above').textContent,'Writing on its own');
  // Stop, then Retry.
  await t.click('Stop');
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-stop').data,{id:'started',job:'r1'});
  assert.ok(t.nodes().some(n=>n.textContent==='Stopped. Choose Retry to start this step again.'));
  await t.click('Retry');
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-retry').data,{id:'started'});
  // A step past its usual time says so, with the time spent, never a frozen estimate.
  view=startView({start:{...view.start,over:true,minutes_left:1,started_at:new Date(Date.now()-9*60000).toISOString()}});await t.tick();
  assert.equal(t.nodes().find(n=>n.className==='lede').textContent,'Nothing needed from you. Taking longer than usual; still working, 9 minutes so far. The draft opens here when it is ready.');
  // A research phase in words, then the draft opens on its own.
  view=startView({start:{...view.start,phase:'Round 1 of 3, writing the report'}});await t.tick();
  assert.ok(t.nodes().some(n=>n.textContent==='Round 1 of 3, writing the report'));
  view=deskView({id:'started',start:{...view.start,step:null,ended_at:new Date().toISOString(),busy:false}});await t.tick();
  assert.equal(t.nodes().filter(n=>n.className.split(' ').includes('desk-part')).length,5,'the desk opened with its cards');
  assert.ok(descendants(t.f.get('toasts')).some(n=>n.textContent==='The draft is ready. Edit it here.'));
  // Shape ends on the Outline.
  view=deskView({id:'shaped',sections:[{id:'aaaaaaaa',heading:'One',brief:'Brief one.',text:''},{id:'bbbbbbbb',heading:'Two',brief:'',text:''}],opening:'',start:{...view.start,open:'outline',ended_at:new Date().toISOString()}});
  t.f.run('studio.desk=null');await t.f.run("sRoute('desk','shaped')");
  assert.equal(t.f.run('studio.desk.tab'),'outline');assert.ok(t.nodes().some(n=>n.textContent==='Write the draft'));
}
// The parts of a blog down the left of its desk (StudioShell.parts, the shell kit's own): each
// part with its state in a word, the part shown marked, a part chosen shown with a history
// entry, Back to the part before without reading the desk again, a poll that never moves the
// person, Sources brought into view, Finishing's open tools, and a reload at the outline.
async function deskPartsList(){
  let view=deskView({source_names:[{id:'s1',name:'Synthetic notes'}],geo_review:{status:'stale'},finishing:{facts:{items:[{id:'f1',state:'open',part:'aaaaaaaa'}]}},
    working:{id:'j1',kind:'desk-section',status:'working',busy:true,part:'bbbbbbbb',note:''},jobs:[{id:'j1',kind:'desk-section',status:'working',busy:true}]});
  const t=deskStartFixture(url=>url.startsWith('/api/desk?')?view:null),{f}=t;
  f.run("historyLog=[];history.pushState=(_s,_t,url)=>{historyLog.push(url);location.search=url.slice(url.indexOf('?'));};history.replaceState=(_s,_t,url)=>{location.search=url.slice(url.indexOf('?'));}");
  const list=()=>t.nodes().filter(n=>n.className==='parts-group').map(group=>[group.children[0].textContent,descendants(group).filter(n=>n.className==='parts-item').map(item=>{
    const said=item.children.find(c=>c.className==='parts-state');return [item.children[0].textContent,said?said.textContent:'',item.attributes['aria-current']==='true'];})]);
  const reads=()=>t.requests.filter(r=>r.url.startsWith('/api/desk?')).length,address=()=>new URLSearchParams(f.run('location.search'));
  await f.run("sRoute('desk','desk-blog')");
  const nav=t.nodes().find(n=>n.className==='parts');
  assert.equal(nav.tagName,'nav');assert.equal(nav.attributes['aria-label'],'Parts of this draft');assert.equal(nav.dataset.zone,'parts');
  assert.deepEqual(list(),[
    ['Draft',[['Outline','',false],['Title','',false],['Opening','',true],['First part','',false],['Second part','Writing',false],['Third part','',false]]],
    ['Finishing',[['Check facts against sources · 1','Needs you',false],['GEO: retrieval readiness','Out of date',false]]],
    ['Behind it',[['Sources','1 source',false]]]],'every part with its state, the opening shown');
  assert.equal(t.nodes().find(n=>n.className==='parts-item'&&n.dataset.part==='bbbbbbbb').dataset.making,'true','the part being written is the one that moves');
  assert.ok(!t.nodes().some(n=>n.textContent==='Go to section'||n.textContent==='Work on'),'the list replaced Go to section and the Draft and Outline tabs');
  assert.ok(!t.nodes().some(n=>n.textContent==='Outline'&&n.tagName==='button'&&n.className==='button'),'and the Outline button');
  const entries=f.run('historyLog.length');
  // A section chosen: shown, marked, kept in the address with a history entry.
  await t.part('Second part');
  assert.equal(f.run('studio.desk.activePart'),'bbbbbbbb');assert.equal(address().get('part'),'bbbbbbbb');
  assert.equal(f.run('historyLog.length'),entries+1,'one history entry');
  assert.deepEqual(list()[0][1].filter(row=>row[2]).map(row=>row[0]),['Second part']);
  // The outline chosen: the outline, its own entry.
  await t.part('Outline');
  assert.equal(f.run('studio.desk.tab'),'outline');assert.equal(address().get('part'),'outline');
  assert.equal(t.byId('desk-outline-heading-0').value,'First part');
  assert.equal(f.run('historyLog.length'),entries+2);
  assert.deepEqual(list()[0][1].filter(row=>row[2]).map(row=>row[0]),['Outline']);
  // Back: the section before, without reading the desk again.
  const read=reads();
  f.run("location.search=historyLog.at(-2).slice(historyLog.at(-2).indexOf('?'))");
  assert.match(fs.readFileSync('skills/blog-studio/assets/management/runner.js','utf8'),/addEventListener\('popstate',\(\)=>\{[^\n]*sDeskReturnTo\(held\);return;\}/,'Back on the desk stays on the desk');
  await f.run('sDeskReturnTo(studio.desk)');
  assert.equal(f.run('studio.desk.tab'),'draft');assert.equal(f.run('studio.desk.activePart'),'bbbbbbbb');
  assert.equal(reads(),read,'the desk is not read again');assert.equal(f.run('historyLog.length'),entries+2,'Back adds no entry');
  // A poll: the job ended; the list says so, and the person stays where they are.
  view={...view,working:null,jobs:[{id:'j1',kind:'desk-section',status:'ready',applied:true}],revision:2,sections:view.sections.map(s=>s.id==='bbbbbbbb'?{...s,text:'Second text, rewritten.'}:s)};
  await f.run("(async()=>{const held=studio.desk,before=held.view;held.view=await api('desk?id=desk-blog');sDeskRefresh(held,before);})()");
  assert.deepEqual(list()[0][1].map(row=>row[1]),['','','','','',''],'nothing is being written now');
  assert.equal(f.run('studio.desk.activePart'),'bbbbbbbb');assert.equal(address().get('part'),'bbbbbbbb');
  assert.equal(f.run('historyLog.length'),entries+2,'a poll adds no entry');
  // Sources: brought into view beside the draft, its heading focused; the part shown stays.
  await t.part('Sources');
  const sources=t.nodes().find(n=>n.className==='card-title'&&n.textContent==='Sources');
  assert.equal(sources.focused,true);assert.equal(sources.tabIndex,-1);
  assert.equal(f.run('studio.desk.activePart'),'bbbbbbbb');assert.equal(f.run('historyLog.length'),entries+2);
  // A Finishing tool with something open: Finishing, at that tool.
  await t.part('Check facts against sources · 1');
  assert.equal(f.run('studio.desk.finish.tool'),'facts');
  // A reload at the outline opens the outline, marked in the list.
  f.run("studio.desk=null;location.search='?screen=desk&id=desk-blog&view=read&part=outline'");
  await f.run("sDesk('desk-blog')");
  assert.equal(f.run('studio.desk.tab'),'outline');
  assert.deepEqual(list()[0][1].filter(row=>row[2]).map(row=>row[0]),['Outline']);
  // A reload at a section opens the draft there.
  f.run("studio.desk=null;location.search='?screen=desk&id=desk-blog&view=read&part=cccccccc'");
  await f.run("sDesk('desk-blog')");
  assert.equal(f.run('studio.desk.tab'),'draft');assert.equal(f.run('studio.desk.activePart'),'cccccccc');
  assert.deepEqual(list()[0][1].filter(row=>row[2]).map(row=>row[0]),['Third part']);
}
async function deskOutlineTab(){
  let view=deskView({sections:[{id:'aaaaaaaa',heading:'First part',brief:'Say what stops.',text:'First text here.'},{id:'bbbbbbbb',heading:'Second part',brief:'',text:''},{id:'cccccccc',heading:'Third part',brief:'',text:''}]});
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-outline-save'){const known=Object.fromEntries(view.sections.map(s=>[s.id,s]));view={...view,revision:view.revision+1,sections:data.sections.map((row,at)=>({text:'',...(known[row.id]||{}),id:row.id||'dddddddd',heading:row.heading,brief:row.brief}))};return view;}
    if(url==='/api/desk-note'){view={...view,working:{id:'j1',kind:'desk-section',status:'queued',busy:true,part:data.part,note:''}};return view;}
    if(url==='/api/desk-draft'){view={...view,working:{id:'j2',kind:'desk-draft',status:'queued',busy:true,part:'sections'}};return view;}
    if(url==='/api/desk-unremove'){view={...view,revision:view.revision+1,removed:[]};return view;}
    return null;
  });
  await t.f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  await t.part('Outline');
  assert.equal(t.byId('desk-outline-heading-0').value,'First part');assert.equal(t.byId('desk-outline-brief-0').value,'Say what stops.');
  await t.nodes().find(n=>n.attributes['aria-label']==='Move down · First part').listeners.click();
  const moved=t.requests.find(r=>r.url==='/api/desk-outline-save').data;
  assert.deepEqual(moved.sections.map(row=>row.id),['bbbbbbbb','aaaaaaaa','cccccccc'],'reordering keeps the ids');assert.equal(moved.seen,1);
  t.type('desk-outline-brief-0','Explain the retry.');assert.match(t.nodes().find(n=>/desk-save-state/.test(n.className)).textContent,/Saving/);
  await t.tick();
  const briefed=t.requests.filter(r=>r.url==='/api/desk-outline-save').at(-1).data;
  assert.equal(briefed.sections[0].brief,'Explain the retry.');assert.equal(briefed.seen,2);
  await t.click('Add a section');
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-outline-save').at(-1).data.sections.at(-1),{heading:'New section',brief:''});
  // Write this section, from its brief and the sections before it.
  await t.nodes().find(n=>n.textContent==='Write this section'&&n.listeners.click).listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-note').data,{id:'desk-blog',seen:view.revision,part:'bbbbbbbb',note:''});
  view={...view,working:null};t.f.run('studio.desk.view.working=null');await t.f.run('sDeskRender(studio.desk)');
  // Write the draft, confirmed because a section already has text.
  await t.click('Write the draft');
  assert.ok(t.sheet().some(n=>n.textContent==='Write the whole draft?'));
  await t.sheet().find(n=>n.textContent==='Write the draft').listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-draft').data,{id:'desk-blog',seen:view.revision});
  assert.equal(t.f.run('studio.desk.tab'),'draft','the draft tab shows the sections being written');
  assert.ok(t.nodes().filter(n=>/desk-working/.test(n.className)).length>=3);
  // Removing a written section asks first.
  view={...view,working:null};await t.f.run("studio.desk.view.working=null;studio.desk.tab='outline';sDeskRender(studio.desk)");
  const removing=t.nodes().find(n=>n.attributes['aria-label']==='Remove First part');await removing.listeners.click();
  assert.ok(t.sheet().some(n=>n.textContent==='Remove “First part”?'));
  // A removed section is listed under the outline and comes back with its text and History.
  t.f.run('sCloseSheet()');view={...view,removed:[{heading:'An old part',words:12,at:new Date().toISOString()}]};t.f.run('studio.desk.view.removed=[{heading:"An old part",words:12,at:new Date().toISOString()}]');await t.f.run('sDeskRender(studio.desk)');
  assert.ok(t.nodes().some(n=>n.textContent==='Removed sections'));
  await t.nodes().find(n=>n.attributes['aria-label']==='Bring back An old part').listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-unremove').data,{id:'desk-blog',seen:view.revision-1,index:0});
}
// Typing anywhere on the desk while a poll and a job land: the field keeps its focus, its
// caret and its words. A field's value set by the page moves its caret, as a browser does.
function caretOnSet(field){let value=field.value;Object.defineProperty(field,'value',{get:()=>value,set:text=>{value=String(text);field.selectionStart=field.selectionEnd=value.length;},configurable:true});}
function focusFixture(start){
  const requests=[],timers=[];let view=start;
  const f=fixture((url,options)=>{
    const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-save'){view={...view,revision:view.revision+1,versions:{...view.versions,[data.part]:1},...(data.part==='title'||data.part==='opening'?{[data.part]:data.text}:{sections:view.sections.map(s=>s.id===data.part?{...s,text:data.text}:s)})};return view;}
    if(url==='/api/desk-share')return {id:data.id,shared:true};
    if(url.startsWith('/api/desk-images'))return {id:'desk-blog',images:[]};
    if(url==='/api/desk-outline-save'){view={...view,revision:view.revision+1,sections:data.sections.map(row=>({...view.sections.find(s=>s.id===row.id),...row}))};return view;}
    return {items:[],total:0};
  });
  f.loadRunner();f.set('setTimeout',fn=>{timers.push(fn);return timers.length;});f.set('clearTimeout',()=>{});
  const page=()=>descendants(f.get('studio-page'));
  const tick=async()=>{for(let round=0;round<3;round++)for(const fn of timers.splice(0))await fn();};
  return {f,requests,timers,page,tick,get view(){return view;},set view(next){view=next;}};
}
async function deskFocusJourney(){
  const working=(part='cccccccc')=>({working:{id:'j-'+part,kind:'desk-section',status:'working',busy:true,part,note:'More.'},jobs:[{id:'j-'+part,kind:'desk-section',status:'working',busy:true}]});
  const t=focusFixture(deskView({...working(),versions:{}}));
  const {f,page,tick}=t;
  const card=part=>page().find(n=>n.dataset?.part===part&&!/parts-item/.test(n.className));
  const inside=(node,test)=>descendants(node).find(test);
  // A job on the third section lands while the person types elsewhere: it is rewritten.
  const land=()=>{t.view={...t.view,revision:t.view.revision+1,working:null,jobs:[{id:t.view.working?.id||'j',kind:'desk-section',status:'ready',applied:true,busy:false,error:''}],sections:t.view.sections.map(s=>s.id==='cccccccc'?{...s,text:'Third text, rewritten.'}:s),versions:{...t.view.versions,cccccccc:1}};};
  const again=async()=>{t.view={...t.view,...working(),sections:t.view.sections.map(s=>s.id==='cccccccc'?{...s,text:'Third text.'}:s)};f.set('next',t.view);await f.run('studio.desk.view=next;studio.desk.watching=false;sDeskRender(studio.desk);sDeskWatch(studio.desk)');};
  const typeIn=(field,text)=>{caretOnSet(field);f.set('focused',field);f.run('document.activeElement=focused');field.value=text;field.selectionStart=field.selectionEnd=text.length-3;field.listeners.input();};
  const kept=(field,text,name)=>{
    assert.equal(f.run('document.activeElement'),field,name+' keeps focus');
    assert.ok(page().includes(field),name+' is still on the page, not drawn again');
    assert.equal(field.value,text,name+' keeps its words');
    assert.deepEqual([field.selectionStart,field.selectionEnd],[text.length-3,text.length-3],name+' keeps its caret');
  };
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  const fields=[
    ['the title',()=>inside(card('title'),n=>n.tagName==='input')],
    ['the opening',()=>inside(card('opening'),n=>n.tagName==='textarea')],
    ['a section’s text',()=>inside(card('aaaaaaaa'),n=>n.tagName==='textarea'&&/desk-text/.test(n.className))],
    ['a note on another section',()=>inside(card('bbbbbbbb'),n=>/desk-note-text/.test(n.className))],
    ['the whole-draft note',()=>page().find(n=>n.id==='desk-whole-note')],
    ['a note on the section being rewritten',()=>inside(card('cccccccc'),n=>/desk-note-text/.test(n.className))],
  ];
  for(const [name,find] of fields){
    await again();
    const field=find();assert.ok(field,name);const text='Typed in '+name+' here';
    typeIn(field,text);
    land();await tick();
    kept(field,text,name);
    f.run('document.activeElement=null');
  }
  // The section being rewritten shows its new text in place, and every button follows the job.
  const note=inside(card('cccccccc'),n=>/desk-note-text/.test(n.className));
  assert.equal(inside(card('cccccccc'),n=>/desk-text/.test(n.className)).value,'Third text, rewritten.','the rewritten text shows in place');
  assert.equal(inside(card('cccccccc'),n=>/desk-text/.test(n.className)).readOnly,false);
  assert.ok(!descendants(card('cccccccc')).some(n=>n.textContent==='Working on this section'));
  assert.equal(page().find(n=>n.textContent==='Revise the draft').disabled,false,'the whole-draft button follows the job');
  for(const id of ['aaaaaaaa','bbbbbbbb'])assert.equal(inside(card(id),n=>n.tagName==='button'&&['Rewrite','Write again'].includes(n.textContent)).disabled,false,'every Rewrite follows the job');
  // Once the person leaves it, the card is drawn again, with the note typed in it.
  const was=card('cccccccc');await card('cccccccc').listeners.focusout();await tick();
  assert.notEqual(card('cccccccc'),was,'the card is drawn again once focus leaves it');
  assert.equal(inside(card('cccccccc'),n=>/desk-note-text/.test(n.className)).value,note.value,'with the note typed in it');
  // The text field of the section being rewritten, focused while it was read-only: the
  // rewrite shows in it as the job lands, and the next keystroke saves onto the rewrite,
  // never the text from before it.
  await again();
  const own=inside(card('cccccccc'),n=>/desk-text/.test(n.className));assert.equal(own.readOnly,true);
  caretOnSet(own);f.set('focused',own);f.run('document.activeElement=focused');
  land();await tick();
  const shown=inside(card('cccccccc'),n=>/desk-text/.test(n.className));
  assert.equal(shown.value,'Third text, rewritten.','the rewrite shows in the field');assert.equal(shown.readOnly,false);
  shown.value=shown.value+'!';shown.listeners.input();await tick();
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-save').at(-1).data.text,'Third text, rewritten.!','typing goes on from the rewrite');
  assert.equal(f.run('document.activeElement'),shown,'and the field keeps focus');
  f.run('document.activeElement=null');
  // A job that adds a section while the person types in the title, then in a section: the
  // field stays, and the new section is drawn in its place around it.
  for(const [name,find] of [['the title',()=>inside(card('title'),n=>n.tagName==='input')],['a section’s text',()=>inside(card('aaaaaaaa'),n=>/desk-text/.test(n.className))]]){
    await again();
    const field=find();const text='Typed through a new section in '+name;typeIn(field,text);
    land();t.view={...t.view,sections:[...t.view.sections.slice(0,2),{id:'dddddddd',heading:'Added part',brief:'',text:'Added text.'},...t.view.sections.slice(2)]};
    await tick();
    kept(field,text,name+' while a section is added');
    assert.deepEqual(page().filter(n=>/(^| )desk-part( |$)/.test(n.className)).map(n=>n.dataset.part),['title','opening','aaaaaaaa','bbbbbbbb','dddddddd','cccccccc'],'every card in the new order');
    f.run('document.activeElement=null');
    t.view={...t.view,sections:t.view.sections.filter(s=>s.id!=='dddddddd')};
  }
  // A brief on the Outline, saved as it is typed, while a job lands.
  await again();await f.run("studio.desk.tab='outline';sDeskRender(studio.desk)");
  const brief=page().find(n=>n.id==='desk-outline-brief-0');assert.ok(brief,'the first brief');
  typeIn(brief,'What this section must do');await tick();land();await tick();  // Saved first, then the job lands.
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-outline-save').at(-1).data.sections[0].brief,'What this section must do');
  kept(brief,'What this section must do','a brief on the Outline');
  f.run('document.activeElement=null');await f.run("studio.desk.tab='draft';studio.desk.outline=null;sDeskRender(studio.desk)");
  // Finishing’s edit box, while a job lands.
  t.view={...t.view,...working(),finishing:{humanize:finishSet('humanize',[{part:'aaaaaaaa',before:'First text here.',after:'The first text here.',note:'Plainer.'}])}};
  f.set('next',t.view);await f.run("studio.desk.view=next;studio.desk.watching=false;sDeskFinishOpen(studio.desk,'humanize');sDeskWatch(studio.desk)");
  const panel=()=>page().find(n=>/(^| )desk-finish( |$)/.test(n.className));
  await descendants(panel()).find(n=>n.textContent==='Edit'&&n.listeners.click).listeners.click();
  const box=descendants(panel()).find(n=>n.tagName==='textarea');const words='My own first text here';
  typeIn(box,words);land();await tick();
  kept(box,words,'Finishing’s edit box');
  f.run('document.activeElement=null');
  // Review mode’s paragraph editor, while its save, a poll and a job land.
  f.run("studio.desk.finish=null;studio.desk.mode='review'");await again();
  const paragraph=page().find(n=>n.className==='review-text'&&n.parent?.parent?.dataset?.part==='aaaaaaaa');assert.ok(paragraph,'a paragraph to click');
  await paragraph.listeners.click();
  const editor=page().find(n=>/review-editor/.test(n.className));const typed='A paragraph typed in Review mode';
  typeIn(editor,typed);land();await tick();
  assert.ok(t.requests.some(r=>r.url==='/api/desk-save'&&r.data.text===typed),'it saved after the pause');
  kept(editor,typed,'Review mode’s paragraph editor');
  assert.ok(descendants(page().find(n=>n.className==='review-part'&&n.dataset.part==='cccccccc')).some(n=>n.textContent==='Third text, rewritten.'),'the section the job rewrote shows its new text');
  f.run('document.activeElement=null');
}
// Review mode, shaped like a Google Doc's export: ### headings in bold, a bold subtitle, an image
// and a few slips. Synthetic text only.
function reviewView(extra={}){return deskView({id:'review-blog',title:'A synthetic agentic post',opening:'**A synthetic subtitle**\n\nAgentic apps is the new microservices. Each agent focus on one goal.',sections:[{id:'aaaaaaaa',heading:'**Building synthetic workflows**',level:3,brief:'',text:'A workflow coordinate agents.\n\n![][image1]\n\nTiming and context is everything.'},{id:'bbbbbbbb',heading:'**Closing thoughts**',level:3,brief:'',text:'It reads 12 files in 3 seconds.'}],images:[{key:'k1',label:'image1',size:10}],google_suggestions:true,google:{url:'https://docs.google.com/document/d/synthetic/edit'},...extra});}
const REVIEW_FIXES=[
  {part:'opening',before:'Agentic apps is the new microservices.',after:'Agentic apps are the new microservices.',note:'Subject and verb agree.'},
  {part:'opening',before:'Each agent focus on one goal.',after:'Each agent focuses on one goal.',note:'Subject and verb agree.'},
  {part:'aaaaaaaa',before:'A workflow coordinate agents.',after:'A workflow coordinates agents.',note:'Subject and verb agree.'},
  {part:'aaaaaaaa',before:'Timing and context is everything.',after:'Timing and context are everything.',note:'A plural subject.'},
  {part:'bbbbbbbb',before:'It reads 12 files in 3 seconds.',after:'It reads 14 files in 3 seconds.',note:'Wording.',flag:'Check the facts: this changes a number.'},
  {part:'title',before:'A synthetic agentic post',after:'A Synthetic Agentic Post',note:'Title case.'},
];
// Other people's suggestions pending in the Google Doc, in Review mode and on the full desk:
// marked where they sit, decided in Google Docs, never accepted, rejected, counted or
// numbered here; a fix over their words is flagged and left out of Accept all.
// Issue 258: the manuscript in its saved order, whatever its part ids look like, in Read,
// Edit section, Full desk and Review mode, and after a reorder; one way through Polish and
// back to the same place; a first check with one action; focus kept and every outcome said
// after Accept, Reject (with Undo) and Accept all; Humanize's rewrites in Review mode, and a
// rerun that is quiet while they wait; and a phone that shows the title and text first.
async function deskOrderAndOnePath(){
  // Part ids made only of digits: an object keyed by them lists them first, in number order.
  const sections=[{id:'aaaaaaaa',heading:'Why it matters',brief:'',text:'Why text.'},{id:'12345678',heading:'How it works',brief:'',text:'How text.'},{id:'00000001',heading:'What to try next week',brief:'',text:'Try text.'}];
  const fixes=[
    {part:'aaaaaaaa',kind:'spelling',before:'Why text.',after:'Why texts.',note:'One.'},
    {part:'12345678',kind:'grammar',before:'How text.',after:'How texts.',note:'Two.'},
    {part:'00000001',kind:'wording',before:'Try text.',after:'Try texts.',note:'Three.'},
  ];
  let view=deskView({sections,opening:'An opening paragraph.',finishing:{},doc_suggestions:{count:0,marks:[]}}),unskipped=null;
  const setState=(ids,state)=>({...view,finishing:{...view.finishing,copyedit:{...view.finishing.copyedit,items:view.finishing.copyedit.items.map(i=>ids.includes(i.id)?{...i,state}:i)}}});
  const t=focusFixtureWith(()=>view,(url,data)=>{
    if(url==='/api/desk-skip'){view=setState(data.items,'skipped');return view;}
    if(url==='/api/desk-unskip'){unskipped=data;view=setState(data.items,'open');return view;}
    if(url==='/api/desk-apply'){view={...setState(data.items.map(i=>i.id),'applied'),revision:view.revision+1,finished:{applied:data.items.length,left:[]}};return view;}
    return null;
  });
  const {f,page}=t;
  const order=()=>page().filter(n=>/desk-part/.test(n.className||'')&&n.dataset?.part).map(n=>n.dataset.part);
  const want=['title','opening','aaaaaaaa','12345678','00000001'];
  await f.run("sRoute('desk','desk-blog')");
  assert.deepEqual(order(),want,'Read shows the title, the opening, then the sections as saved');
  await f.run("sDeskChoose(studio.desk,'full')");
  assert.deepEqual(order(),want,'so does the full desk');
  await f.run("sDeskChoose(studio.desk,'edit','00000001')");
  assert.deepEqual(order(),['00000001'],'Edit section shows the one part');
  // Reordered elsewhere: the new saved order, in Read and on the full desk.
  const moved=[sections[2],sections[0],sections[1]];
  view={...view,revision:view.revision+1,sections:moved};
  await f.run("(async()=>{const held=studio.desk,before=held.view;held.view=await api('desk?id=desk-blog');held.reading='full';sDeskRefresh(held,before);})()");
  assert.deepEqual(order(),['title','opening','00000001','aaaaaaaa','12345678'],'after a reorder, the new order');
  await f.run("sDeskChoose(studio.desk,'read','12345678')");
  assert.deepEqual(order(),['title','opening','00000001','aaaaaaaa','12345678']);
  // Copy edit from Read, at a section and a scroll, then Back: the same view, section and scroll.
  f.run("window.scrollY=640;window.scrollTo=(x,y)=>{window.scrolledTo=y;}");
  const pressIn=async(nodes,label)=>{const found=nodes.find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label);await found.listeners.click();};
  assert.ok(!page().some(n=>n.textContent==='Review and share'),'one way to Finishing: the toolbar’s');
  assert.ok(!page().some(n=>n.textContent==='Polish'),'one door to Finishing: no second button beside the view');
  await f.run("sDeskFinishOpen(studio.desk,'copyedit')");
  assert.equal(f.run('studio.desk.mode'),'review');
  // A first check: one action, no "again", and words for a check that has not run.
  assert.ok(!descendants(f.get('actions')).some(n=>n.textContent==='Check again'),'no Check again before any check');
  assert.ok(page().some(n=>n.textContent==='Check the draft to see fixes marked in the text. Nothing changes until you accept one.'));
  assert.equal(page().filter(n=>n.textContent==='Check spelling and grammar'&&n.listeners.click).length,1);
  assert.equal(page().filter(n=>/button-filled/.test(n.className||'')).length,1,'one primary action');
  for(const label of ['Copy','Download','Mark as published'])assert.ok(descendants(f.get('actions')).some(n=>n.textContent===label),label+' stays in Review mode');
  assert.deepEqual(page().filter(n=>n.className==='review-part').map(n=>n.dataset.part),['title','opening','00000001','aaaaaaaa','12345678'],'Review mode reads in the same order');
  await descendants(f.get('toolbar-lead'))[0].listeners.click();
  assert.equal(f.run('studio.desk.mode'),null);
  assert.equal(f.run('studio.desk.reading'),'read','Back lands in Read');
  assert.equal(f.run('studio.desk.activePart'),'12345678','at the same section');
  assert.equal(f.run('window.scrolledTo'),640,'with the scroll kept');
  // Three fixes: Reject fix 2 moves focus to fix 3's Accept, says so, and offers Undo.
  view={...view,sections,jobs:[{id:'c1',kind:'finish-copyedit',status:'ready',applied:true,error:''}],finishing:{copyedit:finishSet('copyedit',fixes)}};
  await f.run("(async()=>{studio.desk.view=await api('desk?id=desk-blog');sReviewEnter(studio.desk);sDeskRender(studio.desk);})()");
  assert.ok(descendants(f.get('actions')).some(n=>n.textContent==='Check again'),'Check again once a check has run');
  const button=label=>page().find(n=>n.attributes?.['aria-label']===label);
  await button('Reject fix 2').listeners.click();
  assert.equal(button('Accept fix 3').focused,true,'focus moves to the next fix');
  const toasts=descendants(f.get('toasts')).filter(n=>/\btoast\b/.test(n.className||''));
  const said=toasts.at(-1);assert.ok(said,'Reject is said');
  assert.match(said.textContent,/^Rejected; the text is unchanged\./);
  await descendants(said).find(n=>n.textContent==='Undo').listeners.click();
  assert.deepEqual(unskipped,{id:'desk-blog',job:view.finishing.copyedit.job,items:['p2']},'Undo brings it back');
  assert.ok(button('Reject fix 2'),'fix 2 is open again');
  assert.equal(button('Accept fix 2').focused,true,'with focus on it');
  // Accept all: focus lands on the summary, never on the page.
  const all=page().find(n=>/^Accept all/.test(n.textContent)&&n.listeners.click);await all.listeners.click();
  const done=page().find(n=>n.dataset?.focus==='done');
  assert.ok(done&&done.focused,'focus on the summary once nothing is left');
  // Humanize's rewrites: the chip opens Review mode with them, to accept or reject.
  const human=finishSet('humanize',[{part:'12345678',before:'How text.',after:'Here is how.',note:'Plainer.'}]);
  view={...view,jobs:[],finishing:{humanize:human}};
  await f.run("(async()=>{const held=studio.desk;await sReviewLeave(held);held.view=await api('desk?id=desk-blog');sDeskRender(held);})()");
  // Its rewrites waiting are a part of the list's Finishing group, which Needs you.
  const humanize=page().find(n=>/parts-item/.test(n.className)&&n.children.some(c=>c.className==='parts-name'&&c.textContent==='Humanize · 1'));
  assert.ok(humanize,'Humanize is listed under Finishing');
  assert.equal(humanize.children.find(c=>c.className==='parts-state').textContent,'Needs you');
  humanize.listeners.click();for(let n=0;n<10;n++)await new Promise(r=>setImmediate(r));
  assert.equal(f.run('studio.desk.mode'),'review','Humanize · 1 opens Review mode');
  assert.ok(button('Accept suggestion 1')&&button('Reject suggestion 1'),'with Accept and Reject on the rewrite');
  // In Finishing, waiting rewrites come first; Find sentences again is quiet and under them.
  await f.run("(async()=>{const held=studio.desk;await sReviewLeave(held);await sDeskFinishOpen(held,'humanize');})()");
  const panel=page().filter(n=>n.tagName==='button');
  const again=panel.find(n=>n.textContent==='Find sentences again'),review=panel.find(n=>n.textContent==='Review them in your text');
  assert.ok(again&&review,'both are there');
  assert.ok(!/button-filled/.test(again.className),'the rerun is not the filled button');
  assert.ok(panel.indexOf(review)<panel.indexOf(again),'and sits under the suggestions');
  assert.ok(page().some(n=>n.textContent==='Finding sentences again replaces the open suggestion with a new set.'));
  // A phone: the list's one control, then one fold before the text; no lede or save line above it.
  f.run("window.matchMedia=()=>({matches:true})");
  await f.run("(async()=>{const held=studio.desk;sDeskFinishClose(held);held.reading='read';sDeskRender(held);})()");
  const top=f.get('studio-page').children;
  assert.deepEqual(top.map(n=>n.className),['parts','stack desk-work'],'the list of parts, then the work');
  assert.equal(top[1].dataset.zone,'work');
  const work=top[1].children;
  assert.ok(!work.some(n=>n.className==='lede'),'no lede above the text on a phone');
  const bar=work.find(n=>/desk-compact/.test(n.className||''));assert.ok(bar,'one compact bar');
  assert.equal(work.indexOf(bar),0,'first in the work, under the list’s one control');
  assert.deepEqual(bar.children.map(n=>n.tagName),['details','p'],'View and tools, then the save line');
  assert.equal(bar.children[1].textContent,'','the save line is empty until there is something to say');
  assert.equal(bar.children[1].attributes['aria-live'],'polite');
  assert.ok(descendants(bar.children[0]).some(n=>n.textContent==='Sources'),'Sources is in the fold');
  assert.ok(!descendants(bar.children[0]).some(n=>n.textContent==='Polish'),'Finishing opens from the toolbar only');
  assert.ok(!page().some(n=>n.textContent==='Go to section'),'the list replaced Go to section');
  f.run('delete window.matchMedia');
}
function focusFixtureWith(current,answer){
  const requests=[],timers=[];
  const f=fixture((url,options)=>{
    const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    const given=answer(url,data);if(given!==null&&given!==undefined)return given;
    if(url.startsWith('/api/desk?'))return current();
    if(url==='/api/desk-share')return {id:data.id,shared:true};
    if(url.startsWith('/api/desk-images'))return {id:'desk-blog',images:[]};
    return {items:[],total:0};
  });
  f.loadRunner();f.set('setTimeout',fn=>{timers.push(fn);return timers.length;});f.set('clearTimeout',()=>{});
  const page=()=>descendants(f.get('studio-page'));
  return {f,requests,timers,page};
}
// Issue 259: the Google Doc round trip closed on the page, and its state where people look:
// the toolbar's Google Doc menu, a send with a receipt, Bring accepted changes with its
// refusal said, plain wording for what is sent, the Doc's pending marks explained without
// hovering, and Home counting desk blogs that wait on something.
async function deskGoogleRoundTrip(){
  const at=new Date().toISOString();
  let view=deskView({google:{url:'https://docs.google.com/document/d/linked/edit'},google_suggestions:true,finishing:{},doc_suggestions:{count:0,marks:[]},google_state:{last:{at,suggestions:10,comments:2},waiting:12,unsent:true,brought:null}}),compare=null,took=null;
  const plan={plan:'g'.repeat(32),mode:'auto',count:3,suggestions:2,comments:1,left:0,waiting:0,sent_before:0,proposals:[{id:'d1',kind:'edit',before:'This is where ',after:''},{id:'d2',kind:'edit',before:'.',after:'.\nA new paragraph with a link in it.',context:'Read the setup guide first.'},{id:'d3',kind:'comment',before:'setup guide',reason:'Link changed.'}]};
  const t=focusFixtureWith(()=>view,(url,data)=>{
    if(url==='/api/desk-google-plan')return plan;
    if(url==='/api/desk-google-send'){view={...view,google_state:{...view.google_state,waiting:2,unsent:false,last:{at,suggestions:2,comments:1}}};return {status:'verified-pending'};}
    if(url==='/api/desk-google-compare')return compare;
    if(url==='/api/desk-google-take'){took=data;view={...view,revision:view.revision+1,google_state:{...view.google_state,waiting:0,unsent:false},brought:{parts:['Second part']}};return view;}
    return null;
  });
  const {f,page}=t;const actions=()=>descendants(f.get('actions')),sheet=()=>descendants(f.get('sheet'));
  const press=async(nodes,label)=>{const found=nodes.find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label+' in '+nodes.map(n=>n.textContent).filter(Boolean).join('|'));await found.listeners.click();};
  await f.run("sRoute('desk','desk-blog')");
  assert.equal(f.get('above').textContent,'Doc: 12 waiting · last sent '+f.run("sDeskWhen("+JSON.stringify(at)+")")+' · Unsent desk changes','the desk says what waits in the Doc and what is not sent');
  // Incoming and outgoing are independent: no accepted Google updates does not
  // hide the local edits or the visible outgoing review action.
  compare={changes:[],ready:false,said:'No accepted changes to bring.'};
  await press(actions(),'Bring accepted changes');
  assert.ok(sheet().some(n=>n.textContent===compare.said));
  await press(sheet(),'Close');
  await press(actions(),'Review changes to send');
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-google-send').length,0,'nothing is sent before Send');
  for(const said of ['Removes “This is where”','Adds a paragraph after “Read the setup guide first.”: “A new paragraph with a link in it.”','Comment on “setup guide”: Link changed.'])assert.ok(sheet().some(n=>n.textContent===said),'it lists '+said);
  assert.ok(!sheet().some(n=>/“”|¶/.test(n.textContent||'')),'no arrows at empty quotes and no paragraph marks');
  await press(sheet(),'Send to Google Doc');
  assert.ok(sheet().some(n=>/^Sent 2 suggestions and 1 comment at .+\. When the owner has decided them, choose Bring accepted changes\.$/.test(n.textContent||'')),'the receipt counts, says when and what next');
  assert.equal(f.get('above').textContent,'Doc: 2 waiting · last sent '+f.run("sDeskWhen("+JSON.stringify(at)+")"),'the desk is read again after the send');
  await press(sheet(),'Close');
  // Bring accepted changes: refused while the desk and the Doc both changed a part, and said.
  compare={preview:'p'.repeat(32),changes:[],refused:['Second part'],waiting:0,ready:false,said:'The Doc and the desk both changed “Second part” since they last agreed. Nothing is brought back, so no desk change is lost.'};
  await press(descendants(actions().find(n=>/desk-share-menu/.test(n.className||''))),'Bring accepted changes');
  assert.ok(sheet().some(n=>n.textContent===compare.said),'the refusal is said');
  assert.ok(!sheet().some(n=>/^Bring \d/.test(n.textContent||'')),'with nothing to bring');
  await press(sheet(),'Close');
  // Ready: each part listed with its comparison, then brought, the earlier text in History.
  compare={preview:'p'.repeat(32),changes:[{kind:'changed',part:'bbbbbbbb',name:'Second part',before:'Second text.',after:'Second text, as accepted.'}],refused:[],waiting:0,ready:true,said:null};
  await press(descendants(actions().find(n=>/desk-share-menu/.test(n.className||''))),'Bring accepted changes');
  assert.ok(sheet().some(n=>n.textContent==='Second part')&&sheet().some(n=>n.textContent==='Changed in the Doc'));
  await press(sheet(),'Bring 1 part to the desk');
  assert.deepEqual(took,{id:'desk-blog',preview:'p'.repeat(32),confirmed:true});
  assert.equal(f.get('sheet').hidden,true);
  assert.ok(descendants(f.get('toasts')).some(n=>n.textContent==='Brought 1 part from the Google Doc. The desk’s earlier text is in History.'));
  // Through the phone link a slow Google request is said plainly, never as a raw 504.
  assert.equal(f.run("sDeskSlow({status:504,message:'Gateway Timeout'},'Check again.')"),'Check again.');
  assert.equal(f.run("sDeskSlow({status:400,message:'Refused.'},'Check again.')"),'Refused.');
  // Review mode before any check: the Doc's pending suggestions counted and explained.
  view={...view,doc_suggestions:{count:2,marks:[]}};
  await f.run("(async()=>{studio.desk.view=await api('desk?id=desk-blog');sReviewEnter(studio.desk);sDeskRender(studio.desk);})()");
  assert.ok(page().some(n=>n.textContent==='2 suggestions are pending in the Google Doc. Decide them there; nothing to do here.'),'the count shows before a first check');
  assert.ok(page().some(n=>n.dataset?.doc==='key'&&/waiting in the Google Doc\. Decide it there\./.test(descendants(n).map(c=>c.textContent).join(''))),'with the key, no hover needed');
  // Home: a desk blog with open suggestions needs you, and says what and when.
  f.run("studio.listing=[{id:'b1',title:'Harbour plans',flow:'desk',status:'desk',needs:['Humanize · 4 to review'],touched:new Date().toISOString(),complete:false,stages:[]},{id:'b2',title:'Quiet one',flow:'desk',status:'desk',needs:[],touched:new Date().toISOString(),complete:false,stages:[]}];studio.ordinary=[];studio.options={};sHome()");
  assert.equal(page().find(n=>n.className==='large-title').textContent.replace(/^Good \w+\. /,''),'One thing needs you.');
  const needs=page().find(n=>/card-needs/.test(n.className||''));
  assert.ok(descendants(needs).some(n=>n.textContent==='Harbour plans'),'it names the blog');
  assert.ok(descendants(needs).some(n=>n.textContent==='Humanize · 4 to review · edited just now'),'one status line with its edited time');
  // A Doc-linked one says what waits there and when the desk last sent, as the desk does.
  f.set('sentAt',at);f.run("studio.listing=[{id:'b3',title:'Doc one',flow:'desk',status:'desk',needs:['Doc: 2 waiting'],doc_sent:sentAt,touched:new Date().toISOString(),complete:false,stages:[]}];sHome()");
  assert.ok(page().some(n=>n.textContent==='Doc: 2 waiting · last sent '+f.run('sDeskWhen(sentAt)')+' · edited just now'),'Home names the last send');
  f.run('sBlogs()');
  assert.ok(page().some(n=>n.textContent==='Doc: 2 waiting · last sent '+f.run('sDeskWhen(sentAt)')+' · edited just now'),'and so does Blogs');
  f.run("studio.listing=[{id:'b2',title:'Quiet one',flow:'desk',status:'desk',needs:[],touched:new Date().toISOString(),complete:false,stages:[]}];sBlogs()");
  assert.ok(!page().some(n=>n.textContent==='On the writing desk'),'Blogs says the desk once');
  assert.ok(page().some(n=>n.textContent==='On the desk · edited just now'));
}
async function deskReviewReturnAndSend(){
  let view=reviewView({review:{humanize:null},google_state:{unsent:true,waiting:0},finishing:{copyedit:finishSet('copyedit',[REVIEW_FIXES[1]])}});
  const t=focusFixtureWith(()=>view,()=>null),{f}=t;
  const actions=()=>descendants(f.get('actions'));
  f.run("history.pushState=history.replaceState=(_state,_title,url)=>{location.search=url.slice(url.indexOf('?'));}");
  await f.run("sRoute('desk','review-blog')");
  assert.equal(f.run('studio.desk.mode'),'review','a saved review resumes without session memory');
  assert.equal(f.get('above').textContent,'Unsent desk changes');
  assert.equal(new URLSearchParams(f.run('location.search')).get('stage'),'review');
  assert.equal(t.requests.filter(r=>r.url.startsWith('/api/desk-google-')).length,0,'returning never reads or writes Google');
  await f.run("(async()=>{await sReviewLeave(studio.desk,'full');await sDeskChoose(studio.desk,'edit','aaaaaaaa');})()");
  // Simulate reload with no in-memory review, using the explicit view URL.
  await f.run("studio.desk=null;sDesk('review-blog')");
  assert.equal(f.run('studio.desk.mode'),null);
  assert.equal(f.run('studio.desk.reading'),'edit');
  assert.equal(f.run('studio.desk.activePart'),'aaaaaaaa');
  await actions().find(n=>n.textContent==='Review fixes').listeners.click();
  assert.equal(f.run('studio.desk.mode'),'review','saved review remains accessible from an explicit manuscript view');
  assert.equal(new URLSearchParams(f.run('location.search')).get('part'),'aaaaaaaa','entering review preserves the return section');
  await f.run("(async()=>{studio.desk=null;await sDesk('review-blog');await sReviewLeave(studio.desk);})()");
  assert.equal(f.run('studio.desk.reading'),'edit','Back after reload restores the manuscript view');
  assert.equal(f.run('studio.desk.activePart'),'aaaaaaaa');
  for(const narrow of [false,true]){
    f.set('narrow',narrow);f.run('window.matchMedia=()=>({matches:narrow});sDeskRender(studio.desk)');
    const outgoing=actions().find(n=>n.textContent==='Review changes to send');
    assert.ok(outgoing&&!outgoing.disabled);
    assert.equal(outgoing.parent,f.get('actions'),'outgoing review is outside the overflow menu at both widths');
    assert.ok(actions().some(n=>n.textContent==='Bring accepted changes'),'incoming action remains separate');
  }
  await f.run('sReviewEnter(studio.desk);sDeskRender(studio.desk)');
  view={...view,google_state:{unsent:false,waiting:2}};f.set('next',view);
  f.run('const prior=studio.desk.view;studio.desk.view=next;sDeskReviewRefresh(studio.desk,prior)');
  assert.equal(f.get('above').textContent,'Doc: 2 waiting','review status updates after delivery');
  f.run('access.actions.edit=false;sDeskRender(studio.desk)');
  assert.equal(actions().find(n=>n.textContent==='Review changes to send').disabled,true,'read-only viewers cannot send');
}
async function deskReviewDocSuggestions(){
  const sentence='Timing and context is everything.',lead='A workflow coordinate agents.\n\n![][image1]\n\n';
  // Theirs: "coordinate" for "links" where no fix of ours sits, and "context" under fix 4.
  const doc={count:3,marks:[{id:'theirs-1',kind:'replacement',part:'aaaaaaaa',at:'A workflow '.length,length:'coordinate'.length,inserted:'links',removed:'coordinate'},{id:'theirs-2',kind:'replacement',part:'aaaaaaaa',at:lead.length+sentence.indexOf('context'),length:7,inserted:'setting',removed:'context'}]};
  const fixes=REVIEW_FIXES.filter(fix=>fix.before!=='A workflow coordinate agents.');
  const view={...reviewView(),working:null,jobs:[{id:'c1',kind:'finish-copyedit',status:'ready',applied:true,error:''}],finishing:{copyedit:finishSet('copyedit',fixes)},doc_suggestions:doc};
  const t=deskStartFixture(url=>url.startsWith('/api/desk?')?view:url.startsWith('/api/desk-images')?{id:'review-blog',images:[{key:'k1',uri:'data:image/png;base64,AAAA'}]}:null);
  await t.f.run("sRoute('desk','review-blog','review')");
  const marks=t.nodes().filter(n=>n.className==='doc-suggestion');
  assert.equal(marks.length,1,'a Doc suggestion is marked where no fix of ours sits');
  const mark=marks[0];
  assert.equal(mark.title,'Suggested in the Doc. Decide it in Google Docs.');
  assert.ok(!descendants(mark).some(n=>n.tagName==='button'),'no Accept or Reject on a Doc suggestion');
  assert.ok(!descendants(mark).some(n=>/review-num/.test(n.className)),'nor a number');
  assert.ok(descendants(mark).some(n=>n.tagName==='del'&&n.className==='doc-removed'&&n.textContent==='coordinate'),'their removed words struck through');
  assert.ok(descendants(mark).some(n=>n.tagName==='ins'&&n.className==='doc-inserted'&&n.textContent==='links'),'their inserted words underlined');
  assert.equal(t.nodes().find(n=>n.className==='review-count').textContent,'5 fixes to review','theirs never count with ours');
  assert.ok(t.nodes().some(n=>n.textContent==='Accept all (3)'),'a fix over their words is left out of Accept all, as is the flagged one');
  assert.ok(t.nodes().some(n=>n.textContent==='3 suggestions are pending in the Google Doc. Decide them there; nothing to do here.'));
  assert.ok(t.nodes().some(n=>n.textContent==='1 fix changes words a Doc suggestion also changes, so Accept all leaves it for you.'));
  const flagged=t.nodes().find(n=>/(^| )review-fix( |$)/.test(n.className)&&descendants(n).some(c=>c.textContent==='A plural subject.'));
  assert.ok(descendants(flagged).some(n=>n.textContent==='A Doc suggestion also changes these words; accepting this makes it moot.'),'the fix says so');
  assert.ok(descendants(flagged).some(n=>n.textContent==='Accept'&&n.listeners.click),'and may still be accepted');
  // The full desk lists them too, decided in Google Docs, with nothing to press.
  await descendants(t.f.get('actions')).find(n=>n.textContent==='Edit everything').listeners.click();
  const card=t.nodes().find(n=>/doc-pending-card/.test(n.className));
  assert.ok(card,'a card on the full desk');
  assert.equal(descendants(card).filter(n=>n.className==='doc-suggestion').length,2);
  assert.ok(!descendants(card).some(n=>n.tagName==='button'),'nothing to accept or reject there');
  assert.ok(descendants(card).some(n=>n.textContent==='1 is on words the desk has changed since, so not marked here.'));
}
async function deskReviewMode(){
  let view=reviewView(),sent=0;
  const textOf=(found,part)=>part==='title'||part==='opening'?found[part]:found.sections.find(s=>s.id===part).text;
  const withText=(found,part,text)=>part==='title'||part==='opening'?{...found,[part]:text}:{...found,sections:found.sections.map(s=>s.id===part?{...s,text}:s)};
  const fits=found=>found.finishing?.copyedit?{...found,finishing:{copyedit:{...found.finishing.copyedit,items:found.finishing.copyedit.items.map(item=>({...item,present:textOf(found,item.part).split(item.before).length===2}))}}}:found;
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/desk-create'){view={...reviewView(),working:{id:'c1',kind:'finish-copyedit',status:'queued',busy:true,part:'finishing',action:'copyedit'},jobs:[{id:'c1',kind:'finish-copyedit',status:'queued',busy:true}],first_pass_problem:null};return view;}
    if(url.startsWith('/api/desk?'))return view;
    if(url.startsWith('/api/desk-images'))return {id:'review-blog',images:[{key:'k1',uri:'data:image/png;base64,AAAA'}]};
    if(url==='/api/desk-apply'){let next=view;const items=view.finishing.copyedit.items;for(const {id} of data.items){const item=items.find(i=>i.id===id);next=withText(next,item.part,textOf(next,item.part).replace(item.before,item.after));}view=fits({...next,revision:view.revision+1,finishing:{copyedit:{...view.finishing.copyedit,items:items.map(i=>data.items.some(p=>p.id===i.id)?{...i,state:'applied'}:i)}},finished:{applied:data.items.length,left:[]}});return view;}
    if(url==='/api/desk-skip'){view={...view,finishing:{copyedit:{...view.finishing.copyedit,items:view.finishing.copyedit.items.map(i=>data.items.includes(i.id)?{...i,state:'skipped'}:i)}},finished:{skipped:data.items.length}};return view;}
    if(url==='/api/desk-save'){view=fits({...withText(view,data.part,data.text.trim()),revision:view.revision+1});return view;}
    if(url==='/api/desk-review'){view={...view,working:{id:'c2',kind:'finish-copyedit',status:'queued',busy:true,part:'finishing',action:'copyedit'}};return view;}
    if(url==='/api/desk-stop'){view={...view,working:null};return view;}
    if(url==='/api/desk-google-plan')return {plan:'g'.repeat(32),mode:'auto',count:5,suggestions:3,comments:2,left:0,waiting:1,sent_before:0,target:'https://docs.google.com/document/d/synthetic/edit',proposals:[{id:'desk-1',kind:'edit',before:'is',after:'are',reason:'Wording changed on the writing desk.'},{id:'desk-2',kind:'edit',before:'.',after:'.\nA new paragraph.',reason:'A paragraph added or split on the writing desk.'},{id:'desk-3',kind:'edit',before:'Gone.',after:'',remove:true,reason:'A paragraph removed on the writing desk.'},{id:'desk-4',kind:'comment',before:'setup guide',reason:'Link changed: “setup guide” now points to https://example.com/new.'},{id:'desk-5',kind:'comment',before:'Plans',reason:'Suggested title: “Plans, revised”.'}]};
    if(url==='/api/desk-google-send'){sent++;return {status:'verified-pending'};}
    return null;
  });
  const {f,requests,nodes,tick}=t;
  const last=url=>requests.filter(r=>r.url===url).at(-1)?.data;
  const part=name=>nodes().find(n=>n.className==='review-part'&&n.dataset.part===name);
  const row=id=>nodes().find(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.item===id);
  const mark=id=>nodes().find(n=>/(^| )review-mark( |$)/.test(n.className)&&n.dataset.item===id);
  const press=async(node,label)=>{const found=descendants(node).find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label);await found.listeners.click();};
  const head=()=>nodes().find(n=>n.className==='review-head');
  const words=node=>descendants(node).map(n=>n.textContent).join(' ');
  // 1. Polishing with the default lands in Review mode while Copy edit checks the draft.
  await t.replacing("sDeskBegin({have:'draft'})");t.type('desk-manuscript','# A synthetic agentic post\n\n### **Building synthetic workflows**\n\nA workflow coordinate agents.');await t.submit();
  assert.equal(last('/api/desk-create').first_pass,'copyedit');assert.equal(last('/api/desk-create').humanize,null,'no human-sounding wording unless ticked');
  assert.equal(f.run('studio.desk.mode'),'review');
  assert.equal(f.get('above').textContent,'Spelling and grammar check queued');
  view={...view,working:{...view.working,status:'working'}};await t.tick();
  const checking=nodes().find(n=>n.textContent==='Checking spelling and grammar…');
  assert.ok(checking,'a calm line while it checks');assert.equal(checking.attributes.role,'status');
  assert.ok(descendants(head()).some(n=>n.textContent==='Stop'&&n.listeners.click),'with Stop');
  assert.equal(f.get('above').textContent,'Checking spelling and grammar…');
  // The draft reads as text, section by section, its bold headings shown plainly.
  assert.deepEqual(nodes().filter(n=>n.className==='review-heading').map(n=>n.textContent),['Building synthetic workflows','Closing thoughts']);
  assert.ok(!nodes().some(n=>n.tagName==='textarea'),'no form fields to read through');
  assert.match(nodes().find(n=>/review-paper/.test(n.className)).className,/\bpaper\b/,'an opaque reading surface');
  assert.ok(!nodes().some(n=>/\bglass\b/.test(n.className)),'no material on the page itself');
  assert.ok(descendants(part('opening')).some(n=>n.tagName==='strong'&&n.textContent==='A synthetic subtitle'),'bold reads as bold, without its marks');
  assert.ok(!words(f.get('studio-page')).includes('![][image1]'),'an image reference is not shown as text');
  const thumb=descendants(part('aaaaaaaa')).find(n=>n.tagName==='img'&&/desk-thumb/.test(n.className));
  assert.ok(thumb,'the image shows as a thumbnail where it sits');assert.equal(thumb.src,'data:image/png;base64,AAAA');
  // A poll that changes nothing in the toolbar leaves its buttons as they are.
  const toolbar=descendants(f.get('actions')).find(n=>n.textContent==='Edit everything'),stopping=descendants(head()).find(n=>n.textContent==='Stop');await tick();
  assert.equal(descendants(f.get('actions')).find(n=>n.textContent==='Edit everything'),toolbar,'a poll does not swap a toolbar button');
  assert.equal(descendants(head()).find(n=>n.textContent==='Stop'),stopping,'nor Stop');
  // 2. The fixes land, each marked in its paragraph with its reason, Accept and Reject.
  view={...view,working:null,jobs:[{id:'c1',kind:'finish-copyedit',status:'ready',applied:true,error:''}],finishing:{copyedit:finishSet('copyedit',REVIEW_FIXES)}};
  await tick();
  assert.ok(!nodes().some(n=>n.textContent==='Checking spelling and grammar…'));
  assert.equal(nodes().find(n=>n.className==='review-count').textContent,'6 fixes to review');
  assert.ok(descendants(mark('p1')).some(n=>n.tagName==='del'&&n.className==='review-old'&&n.textContent==='is'),'old words struck through');
  assert.ok(descendants(mark('p1')).some(n=>n.tagName==='ins'&&n.className==='review-new'&&n.textContent==='are'),'new words highlighted');
  assert.ok(words(mark('p1')).includes('Agentic apps'),'unchanged words read as they are');
  assert.equal(descendants(part('title')).filter(n=>/review-mark/.test(n.className)).length,1,'the title has its fix too');
  assert.ok(words(row('p1')).includes('Subject and verb agree.'),'a small reason under the paragraph');
  for(const id of ['p1','p2','p3','p4','p5','p6'])assert.deepEqual(descendants(row(id)).filter(n=>n.tagName==='button').map(n=>n.textContent),['Accept','Reject'],id);
  assert.deepEqual(nodes().filter(n=>n.className==='review-num'&&n.tagName==='sup').map(n=>n.textContent),['1','2','3','4','5','6'],'numbered in reading order');
  assert.match(row('p5').className,/review-flagged/);assert.ok(words(row('p5')).includes('Check the facts: this changes a number.'),'a flagged fix says why');
  assert.ok(head()&&descendants(head()).some(n=>n.textContent==='Accept all (5)'),'Accept all leaves the flagged fix');
  assert.ok(descendants(head()).some(n=>n.textContent==='Reject all'));
  assert.ok(words(head()).includes('1 fix changes a fact, code or the shape of a part'));
  // 3. Accept applies that fix, keeping a version; Reject sets one aside.
  await press(row('p1'),'Accept');
  assert.deepEqual(last('/api/desk-apply'),{id:'review-blog',seen:1,job:view.finishing.copyedit.job,items:[{id:'p1'}]});
  assert.equal(mark('p1'),undefined);assert.ok(words(part('opening')).includes('Agentic apps are the new microservices.'));
  assert.equal(nodes().find(n=>n.className==='review-count').textContent,'5 fixes to review');
  await press(row('p2'),'Reject');
  assert.deepEqual(last('/api/desk-skip'),{id:'review-blog',job:view.finishing.copyedit.job,items:['p2']});
  assert.equal(row('p2'),undefined);assert.ok(words(part('opening')).includes('Each agent focus on one goal.'),'a rejected fix changes nothing');
  // 4. Click a paragraph to edit it; it saves after a pause, and a fix in it that no longer
  // fits drops out while the others stay.
  const paragraph=descendants(part('aaaaaaaa')).find(n=>n.className==='review-text'&&words(n).includes('A workflow'));
  await paragraph.listeners.click();
  const editor=descendants(part('aaaaaaaa')).find(n=>n.tagName==='textarea'&&/review-editor/.test(n.className));
  assert.ok(editor,'an editor in place');assert.equal(editor.value,'A workflow coordinate agents.');assert.equal(editor.focused,true);
  caretOnSet(editor);f.set('focused',editor);f.run('document.activeElement=focused');
  editor.value='A workflow links the agents together.';editor.selectionStart=editor.selectionEnd=10;editor.listeners.input();
  assert.equal(nodes().find(n=>/desk-save-state/.test(n.className)).textContent,'Saving…');
  assert.equal(descendants(part('aaaaaaaa')).find(n=>/review-editing/.test(n.className)).textContent,'Saving…','said under the editor too');
  await tick();
  assert.equal(descendants(part('aaaaaaaa')).find(n=>/review-editing/.test(n.className)).textContent,'Saved. Click outside the box to finish.');
  assert.deepEqual(last('/api/desk-save'),{id:'review-blog',seen:2,part:'aaaaaaaa',text:'A workflow links the agents together.\n\n![][image1]\n\nTiming and context is everything.',session:f.run('studio.desk.session')});
  assert.ok(nodes().includes(editor),'the editor stays while it saves');assert.equal(editor.selectionStart,10,'with its caret');
  editor.value='A workflow links the agents together well.';editor.listeners.input();await tick();
  assert.equal(last('/api/desk-save').text,'A workflow links the agents together well.\n\n![][image1]\n\nTiming and context is everything.','a second save finds the paragraph again');
  f.run('document.activeElement=null');editor.listeners.blur();await tick();
  assert.ok(!nodes().some(n=>/review-editor/.test(n.className)),'leaving the paragraph shows it marked again');
  assert.equal(nodes().find(n=>/desk-save-state/.test(n.className)).textContent,'Saved.');
  assert.equal(mark('p3'),undefined);assert.ok(words(part('aaaaaaaa')).includes('1 fix no longer fits this text, so it was left out.'));
  assert.ok(mark('p4'),'the other fix in that section still fits');
  assert.equal(nodes().find(n=>n.className==='review-count').textContent,'3 fixes to review');
  // 5. Accept all applies every fix that fits and is not flagged, in reading order.
  await press(head(),'Accept all (2)');
  assert.deepEqual(last('/api/desk-apply'),{id:'review-blog',seen:view.revision-1,job:view.finishing.copyedit.job,items:[{job:view.finishing.copyedit.job,id:'p6'},{job:view.finishing.copyedit.job,id:'p4'}],all:true},'one request, each naming its set');
  assert.equal(nodes().find(n=>n.className==='review-count').textContent,'1 fix to review');
  assert.equal(descendants(head()).find(n=>n.textContent==='Accept all (0)').disabled,true,'the flagged fix waits to be checked');
  await press(row('p5'),'Reject');
  // 6. Nothing left: the accepted changes go to the Google Doc, the plan saying how many.
  assert.ok(nodes().some(n=>n.textContent==='Nothing left to review'));
  const hint=nodes().find(n=>n.textContent==='Every fix is reviewed. Click any paragraph to keep editing, or Check again for the latest text.');
  const manuscript=nodes().find(n=>n.className.split(' ').includes('review-paper'));
  assert.ok(hint&&manuscript&&nodes().indexOf(hint)>nodes().indexOf(manuscript),'review guidance follows the manuscript');
  assert.ok(words(head()).includes('Accepted 3 of 6 fixes.'));
  assert.ok(words(head()).includes('Nothing is sent during this check; the next screen shows what will be sent and has the Send button.'),'the preview is distinct from the single send decision');
  assert.equal(descendants(head()).filter(n=>n.tagName==='button'&&/^Send\b/.test(n.textContent)).length,0,'preflight must not look like another send approval');
  await press(head(),'Review changes to send');
  assert.deepEqual(last('/api/desk-google-plan'),{id:'review-blog',mode:'auto'});
  assert.ok(words(head()).includes('3 suggestions and 2 comments go to the Google Doc. Its owner accepts or rejects each suggestion. 1 change waits for the Doc’s owner to decide the earlier suggestion in its paragraph, and goes next time.'),'every change goes: none stays here');
  assert.ok(!/stay here|cannot be suggestions/.test(words(head())));
  for(const said of ['“is” → “are”','Adds a paragraph after “.”: “A new paragraph.”','Removes “Gone.”','Comment on “setup guide”: Link changed: “setup guide” now points to https://example.com/new.','Comment on “Plans”: Suggested title: “Plans, revised”.'])assert.ok(descendants(head()).some(n=>n.textContent===said),'it lists '+said);
  assert.equal(sent,0,'nothing is sent before Send');
  assert.equal(descendants(head()).filter(n=>n.tagName==='button'&&/^Send\b/.test(n.textContent)).length,1,'only the actual delivery action says Send');
  await press(head(),'Send 5 changes');
  assert.equal(sent,1,'one final approval performs one send');
  assert.deepEqual(last('/api/desk-google-send'),{id:'review-blog',plan:'g'.repeat(32),confirmed:true});
  assert.match(words(head()),/Sent 3 suggestions and 2 comments at \d{1,2}:\d\d [AP]M\. When the owner has decided them, choose Bring accepted changes\./);
  assert.ok(!/[“"]\s*[”"]|¶/.test(words(head())),'no arrows at empty quotes and no paragraph marks');
  // 7. Check again reruns Copy edit on the current text.
  await descendants(f.get('actions')).find(n=>n.textContent==='Check again').listeners.click();
  assert.deepEqual(last('/api/desk-review'),{id:'review-blog',seen:view.revision},'Check again sends no strength: the pinned one is reused');
  assert.ok(nodes().some(n=>n.textContent==='Spelling and grammar check queued'));
  await press(head(),'Stop');assert.equal(last('/api/desk-stop').job,'c2');
  // 8. A blog not from a Google Doc offers Copy and Download once nothing is left.
  f.set('next',{...view,google_suggestions:false,google:null,working:null});await f.run('studio.desk.view=next;sDeskRender(studio.desk)');
  assert.deepEqual(descendants(head()).filter(n=>n.tagName==='button').map(n=>n.textContent),['Copy','Download']);
  // 9. The full desk stays reachable, and leads back; its cards name bold headings plainly.
  await descendants(f.get('actions')).find(n=>n.textContent==='Edit everything').listeners.click();
  assert.equal(f.run('studio.desk.mode'),null);assert.ok(nodes().some(n=>n.dataset?.part==='aaaaaaaa'&&/desk-part/.test(n.className)));
  assert.ok(nodes().some(n=>n.className==='card-title'&&n.textContent==='Building synthetic workflows'));
  assert.equal(f.run('studio.stage'),null,'the address says the full desk');
  await descendants(f.get('actions')).find(n=>n.textContent==='Review fixes').listeners.click();
  assert.equal(f.run('studio.desk.mode'),'review');assert.equal(f.run('studio.stage'),'review');
  // Its address keeps Review mode on reload; returning from a list resumes it too.
  await f.run("sRoute('desk','review-blog','review')");assert.ok(nodes().some(n=>/review-paper/.test(n.className)));
  await f.run("sRoute('desk','review-blog')");assert.ok(nodes().some(n=>/review-paper/.test(n.className)));
  await f.run("sRoute('desk','review-blog','review')");
  // 10. On a phone the fixes stack under their paragraph and every button stays in reach.
  f.set('next',{...view,finishing:{copyedit:finishSet('copyedit',[REVIEW_FIXES[1],REVIEW_FIXES[4]])}});
  f.run("window.matchMedia=()=>({matches:true})");await f.run('studio.desk.view=next;sDeskResized()');
  assert.ok(row('p1')&&row('p2'),'turning to a phone draws Review mode again');for(const id of ['p1','p2'])assert.ok(descendants(row(id)).every(n=>n.tagName!=='button'||!n.hidden));
  assert.ok(descendants(f.get('actions')).some(n=>n.tagName==='details'&&/menu/.test(n.className)),'the toolbar folds into its menu');
  f.run("window.matchMedia=()=>({matches:false})");
}
// Review mode with human-sounding suggestions: the polish start's checkbox and strength, Copy
// edit then Humanize chained with Stop, both tools' suggestions mixed in reading order with
// their labels, a wording fix's alternatives, an overlap retired once one is accepted, Accept
// all leaving flagged ones from both, the Show filter, Quick check's list with Fix and
// Dismiss, Check again rerunning both, and the paragraph being edited kept while Humanize lands.
// The server's apply as Review mode sees it (desk_finish.apply): the chosen suggestions land
// in reading order, from either set, each against the text the ones before it left. Every
// other open suggestion the change touched is read by its own change, both read against the
// whole part, as a three-way merge reads two changes to one text: it retires when the change
// replaced any of its words or added words where it adds its own; otherwise its change moves
// onto the new text, keeping its sentence when the change sits among its own changes and else
// shrinking to its own change and context from the new text, its flag read again. Accept all
// leaves out a change that would retire a flagged suggestion or a fix it was not sent (one Show
// hides); a hidden rewrite may give way to a fix. Words are aligned by
// their longest common run.
function reviewApply(view,data){
  const textOf=(found,part)=>part==='title'||part==='opening'?found[part]:found.sections.find(s=>s.id===part).text;
  const withText=(found,part,text)=>part==='title'||part==='opening'?{...found,[part]:text}:{...found,sections:found.sections.map(s=>s.id===part?{...s,text}:s)};
  const word=ch=>/\w/.test(ch||''),once=(text,words)=>!!words&&text.split(words).length===2;
  const whole=(text,at,end)=>[at===0||!(word(text[at-1])&&word(text[at])),end===text.length||!(word(text[end-1])&&word(text[end]))];
  const wholeOnce=(text,words)=>{if(!once(text,words))return false;const at=text.indexOf(words),[x,y]=whole(text,at,at+words.length);return x&&y;};
  const numbers=text=>(text.match(/\d+/g)||[]).sort().join(' ');
  const flagOf=(before,after)=>numbers(before)===numbers(after)?'':'Check the facts: this changes a number.';
  const spans=text=>[...text.matchAll(/\w+|\s+|[^\w\s]/g)].map(m=>[m.index,m.index+m[0].length]);
  const runs=(a,b)=>{const n=a.length,m=b.length,L=Array.from({length:n+1},()=>new Array(m+1).fill(0));for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)L[i][j]=a[i]===b[j]?L[i+1][j+1]+1:Math.max(L[i+1][j],L[i][j+1]);const out=[];let i=0,j=0;while(i<n&&j<m){if(a[i]===b[j]){const top=out.at(-1);if(top&&top[0]+top[2]===i&&top[1]+top[2]===j)top[2]++;else out.push([i,j,1]);i++;j++;}else if(L[i+1][j]>=L[i][j+1])i++;else j++;}return out;};
  const meet=(a,b,c,d)=>a===b&&c===d?a===c:a===b?c<a&&a<d:c===d?a<c&&c<b:a<d&&c<b;
  const edits=(old,now)=>{
    if(old===now)return [];
    const was=old,is=now,a=spans(was),b=spans(is),found=[];
    const at=(s,t,i,j)=>i===j?(i<s.length?[s[i][0],s[i][0]]:[t.length,t.length]):[s[i][0],s[j-1][1]];
    let i=0,j=0;for(const [bi,bj,n] of [...runs(a.map(([x,y])=>was.slice(x,y)),b.map(([x,y])=>is.slice(x,y))),[a.length,b.length,0]]){if(bi>i||bj>j){const [x0,x1]=at(a,was,i,bi),[y0,y1]=at(b,is,j,bj);found.push([x0,x1,y0,y1]);}i=bi+n;j=bj+n;}
    return found;
  };
  const retire=(other,by)=>{other.state='retired';other.reason='Its words were changed by an accepted suggestion.';other.retired_by=by;return 'retired';};
  // One suggestion against one accepted change: 'kept', 'moved' or 'retired'.
  const reconcile=(other,old,now,changed,by)=>{
    const before=other.before,at=old.indexOf(before),end=at+before.length,[w0,w1]=whole(old,at,end);
    const fitsAt=words=>{if(!once(now,words))return false;const k=now.indexOf(words),[x,y]=whole(now,k,k+words.length);return (x||!w0)&&(y||!w1);};
    const wordings=[other.after,...(other.alternatives||[]).map(a=>a.after)];
    const own=wordings.map(w=>{const mine=old.slice(0,at)+w+old.slice(end);return edits(old,mine).map(([a,b,c,d])=>[a,b,mine.slice(c,d)]);});
    const mine=own.flat(),low=Math.min(at,...mine.map(m=>m[0])),high=Math.max(end,...mine.map(m=>m[1]));
    const touching=changed.filter(([a,b])=>meet(a,b,low,high)||(a===b&&(a===low||a===high)));
    if(!touching.length)return fitsAt(before)?'kept':retire(other,by);
    if(touching.some(([a,b])=>mine.some(([c,d])=>meet(a,b,c,d))))return retire(other,by);
    const first=Math.min(...mine.map(m=>m[0])),last=Math.max(...mine.map(m=>m[1]));
    const moved=(p,opens)=>{let shift=0;for(const [a,b,c,d] of changed){if(a<p&&p<b)return null;if(b<p||(b===p&&(a<b||opens)))shift+=(d-c)-(b-a);}return p+shift;};
    const placed=own.map(hunks=>hunks.map(([a,b,t])=>[moved(a,a<b),moved(b,false),t,a,b]));
    if(placed.flat().some(([s,e,,a,b])=>s===null||e===null||now.slice(s,e)!==old.slice(a,b)))return retire(other,by);
    const among=touching.every(([a,b])=>a===b?first<a&&a<last:first<=a&&b<=last);
    const make=(s,e)=>{const win=now.slice(s,e),out=placed.map(hunks=>{let t=win;for(const [a,b,w] of [...hunks].sort((x,y)=>y[0]-x[0]))t=t.slice(0,a-s)+w+t.slice(b-s);if(t.includes('  ')&&!win.includes('  '))t=t.replace(/(?<=\S) {2,}(?=\S)/g,' ');return t;});return out.some(t=>!t.trim())||out.every(t=>t===win)?null:out;};
    let s=null,e=null,texts=null;
    if(among){s=moved(low,true);e=moved(high,false);if(s!==null&&e!==null&&fitsAt(now.slice(s,e)))texts=make(s,e);}
    else{
      const lo=Math.min(...placed.flat().map(p=>p[0])),hi=Math.max(...placed.flat().map(p=>p[1]));
      const ws=spans(now).filter(([x])=>word(now[x])),left=ws.filter(([,y])=>y<=lo).reverse().slice(0,8),right=ws.filter(([x])=>x>=hi).slice(0,8);
      const tries=[];for(let x=0;x<=left.length;x++)for(let y=0;y<=right.length;y++)tries.push([x,y]);
      const edge=(p,opens)=>{let shift=0;for(const [a,b,c,d] of changed){if(a<p&&p<b)return opens?c:d;if(b<p||(b===p&&(a<b||opens)))shift+=(d-c)-(b-a);}return p+shift;};
      const span=[edge(low,true),edge(high,false)],want=[Math.min(1,left.filter(([x])=>x>=span[0]).length),Math.min(1,right.filter(([,y])=>y<=span[1]).length)];
      tries.sort((p,q)=>((p[0]<want[0]||p[1]<want[1])-(q[0]<want[0]||q[1]<want[1]))||(p[0]+p[1]-q[0]-q[1])||(Math.abs(p[0]-p[1])-Math.abs(q[0]-q[1])));
      for(const [x,y] of tries){let a=x?left[x-1][0]:lo,b=y?right[y-1][1]:hi;while(a<lo&&/\s/.test(now[a]))a++;while(b>hi&&/\s/.test(now[b-1]))b--;while(a>0&&/[^\s\w]/.test(now[a-1]))a--;while(b<now.length&&/[^\s\w]/.test(now[b]))b++;const piece=now.slice(a,b);if(!/\w/.test(piece)||!wholeOnce(now,piece))continue;const got=make(a,b);if(got){s=a;e=b;texts=got;break;}}
    }
    if(!texts)return retire(other,by);
    while(s<e&&/\s/.test(now[s])&&texts.every(t=>t[0]===now[s])){s++;texts=texts.map(t=>t.slice(1));}
    while(e>s&&/\s/.test(now[e-1])&&texts.every(t=>t.at(-1)===now[e-1])){e--;texts=texts.map(t=>t.slice(0,-1));}
    other.before=now.slice(s,e);other.after=texts[0];other.flag=flagOf(other.before,other.after)||other.flag||'';
    (other.alternatives||[]).forEach((a,k)=>{a.after=texts[k+1];a.flag=flagOf(other.before,a.after)||a.flag||'';});
    other.carried=[...(other.carried||[]),by];return 'moved';
  };
  const sets=Object.fromEntries(Object.entries(view.finishing).map(([tool,set])=>[tool,{...set,items:set.items.map(item=>({...item,...(item.alternatives?{alternatives:item.alternatives.map(a=>({...a}))}:{})}))}]));
  const tools=Object.keys(sets),setOf=job=>Object.values(sets).find(set=>set.job===job);
  const order=['title','opening',...view.sections.map(s=>s.id)];
  const picks=data.items.map((entry,index)=>{const job=entry.job||data.job;return {entry,job,index,tool:tools.find(tool=>sets[tool].job===job),item:setOf(job).items.find(i=>i.id===entry.id)};});
  const chosen=new Set(picks.map(p=>p.item));
  const where=pick=>textOf(view,pick.item.part).indexOf(pick.item.before);
  picks.sort((a,b)=>order.indexOf(a.item.part)-order.indexOf(b.item.part)||where(a)-where(b)||tools.indexOf(a.tool)-tools.indexOf(b.tool)||a.item.before.length-b.item.before.length||a.index-b.index);
  let next=view,applied=0;const left=[],carried=new Set(),retired=new Set();
  const others=part=>Object.values(sets).flatMap(set=>set.items).filter(o=>o.state==='open'&&o.part===part);
  for(const {entry,job,item} of picks){
    if(item.state!=='open')continue;
    const text=textOf(next,item.part),at=text.indexOf(item.before);
    if(at<0||!once(text,item.before)||(data.all&&item.flag)){left.push(item.id);continue;}
    const after=entry.alternative===undefined?item.after:item.alternatives[entry.alternative].after;
    const now=text.slice(0,at)+after+text.slice(at+item.before.length),changed=edits(text,now),by={job,id:item.id};
    if(data.all&&others(item.part).some(o=>o!==item&&!chosen.has(o)&&(o.flag||sets.copyedit?.items.includes(o))&&once(text,o.before)&&reconcile(JSON.parse(JSON.stringify(o)),text,now,changed,by)==='retired')){left.push(item.id);continue;}
    item.state='applied';applied++;carried.delete(item);
    for(const other of others(item.part)){
      if(!once(text,other.before))continue;
      const said=reconcile(other,text,now,changed,by);
      if(said==='retired'){retired.add(other);carried.delete(other);}else if(said==='moved')carried.add(other);
    }
    next=withText(next,item.part,now);
  }
  const finishing={...view.finishing};for(const tool of tools)finishing[tool]=sets[tool];
  return {...next,revision:view.revision+(applied?1:0),finishing,finished:{applied,left,...(carried.size?{carried:carried.size}:{}),...(retired.size?{retired:retired.size}:{})}};
}
// Review mode with suggestions that meet: a cut beside a word another fix changes keeps that
// word as its context and can still be accepted; two that add the same word at one place never
// both land; and Accept all leaves a rewrite that would retire a flagged fix.
async function deskReviewIndependent(){
  let view={...reviewView({review:{humanize:'light',problem:''}}),opening:'We really leverage AI here. We need two files here.',sections:[{id:'aaaaaaaa',heading:'**Building synthetic workflows**',level:3,brief:'',text:'It reads 12 files in 3 seconds.'}],images:[]};
  view.finishing={
    copyedit:finishSet('copyedit',[
      {part:'opening',kind:'wording',before:'really leverage',after:'leverage',note:'Shorter.'},
      {part:'opening',kind:'wording',before:'leverage',after:'use',note:'Plainer.'},
      {part:'opening',kind:'grammar',before:'two files',after:'the two files',note:'An article.'},
      {part:'aaaaaaaa',kind:'consistency',before:'3 seconds',after:'three seconds',note:'Spell it out.',flag:'Check the facts: this changes a number.'},
    ]),
    humanize:finishSet('humanize',[
      {part:'opening',before:'two files here.',after:'the two files are here.',note:'Rhythm.'},
      {part:'aaaaaaaa',before:'It reads 12 files in 3 seconds.',after:'In 3 seconds it reads 12 files.',note:'Rhythm.'},
    ]),
  };
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url.startsWith('/api/desk-images'))return {id:'review-blog',images:[]};
    if(url.startsWith('/api/desk-proofread?'))return {id:'review-blog',revision:view.revision,more:0,limitations:'',findings:[]};
    if(url==='/api/desk-apply'){view=reviewApply(view,data);return view;}
    return null;
  });
  const {f,nodes}=t;
  const words=node=>descendants(node).map(n=>n.textContent).join(' '),toast=()=>f.get('toasts').children.at(-1).textContent;
  const row=(tool,id)=>nodes().find(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool===tool&&n.dataset.item===id);
  const press=async(node,label)=>{const found=descendants(node).find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label);await found.listeners.click();};
  const head=()=>nodes().find(n=>n.className==='review-head');
  f.set('next',view);await f.run('studio.desk=null;studio.desk={id:"review-blog",view:next,session:"s"};sRoute("desk","review-blog","review")');
  // 1. The cut beside a word another fix changes takes the new word as its context.
  await press(row('copyedit','p2'),'Accept');
  assert.equal(toast(),'Accepted. The earlier text is in History. 1 other suggestion was updated to fit.');
  assert.deepEqual([view.finishing.copyedit.items[0].before,view.finishing.copyedit.items[0].after],['really use','use']);
  assert.ok(words(row('copyedit','p1')).includes('Updated to fit accepted suggestion #2.'));
  await press(row('copyedit','p1'),'Accept');
  assert.ok(view.opening.startsWith('We use AI here.'),'and it can still be accepted');
  // 2. Two that add the same word at one place: the second no longer fits, and says why.
  await press(row('copyedit','p3'),'Accept');
  assert.ok(!view.opening.includes('the the'));assert.equal(view.finishing.humanize.items[0].state,'retired');
  assert.ok(descendants(nodes().find(n=>n.className==='review-part'&&n.dataset.part==='opening')).some(n=>/review-gone/.test(n.className)&&words(n).includes('No longer fits: its words were changed by suggestion #3.')));
  // 3. Accept all leaves a rewrite that would retire the flagged fix still waiting.
  assert.ok(descendants(head()).some(n=>n.textContent==='Accept all (1)'));
  await press(head(),'Accept all (1)');
  assert.equal(toast(),'Nothing was accepted: 1 is left for you to decide.');
  assert.deepEqual([view.finishing.copyedit.items[3].state,view.finishing.humanize.items[1].state],['open','open']);
  assert.equal(view.sections[0].text,'It reads 12 files in 3 seconds.');
}
const HUMAN_COPY=[
  {part:'opening',kind:'spelling',before:'Agentic apps is the new microservices.',after:'Agentic apps are the new microservices.',note:'Subject and verb agree.'},
  {part:'aaaaaaaa',kind:'wording',before:'A workflow coordinate agents.',after:'A workflow coordinates agents.',note:'Plainer.',alternatives:[{after:'A workflow links the agents.',flag:''},{after:'Workflows coordinate 3 agents.',flag:'Check the facts: this changes a number.'}]},
  {part:'bbbbbbbb',kind:'grammar',before:'It reads 12 files in 3 seconds.',after:'It reads 14 files in 3 seconds.',note:'Wording.',flag:'Check the facts: this changes a number.'},
];
const HUMAN_SETS=[
  {part:'opening',before:'Each agent focus on one goal.',after:'Every agent has one job.',note:'Stock phrasing.'},
  {part:'opening',before:'Agentic apps is the new',after:'Agentic apps have become the new',note:'A formula.'},
  {part:'aaaaaaaa',before:'Timing and context is everything.',after:'Timing matters, and so does context.',note:'A cliché.'},
  {part:'bbbbbbbb',before:'It reads 12 files',after:'It reads a dozen files',note:'Generic.',flag:'Check the facts: this changes a number.'},
];
async function deskReviewHumanize(){
  let view=null,job=0;
  const textOf=(found,part)=>part==='title'||part==='opening'?found[part]:found.sections.find(s=>s.id===part).text;
  const withText=(found,part,text)=>part==='title'||part==='opening'?{...found,[part]:text}:{...found,sections:found.sections.map(s=>s.id===part?{...s,text}:s)};
  // As the server reads them: each still fits while its words are in its part once.
  const fit=found=>({...found,finishing:Object.fromEntries(Object.entries(found.finishing||{}).map(([tool,set])=>[tool,{...set,items:set.items.map(item=>({...item,present:textOf(found,item.part).split(item.before).length===2}))}]))});
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/desk-create'){view={...reviewView(),review:{humanize:data.humanize,problem:''},working:{id:'c'+(++job),kind:'finish-copyedit',status:'queued',busy:true,part:'finishing'},jobs:[{id:'c'+job,kind:'finish-copyedit',status:'queued',busy:true}],first_pass_problem:null};return view;}
    if(url.startsWith('/api/desk?'))return view;
    if(url.startsWith('/api/desk-images'))return {id:'review-blog',images:[{key:'k1',uri:'data:image/png;base64,AAAA'}]};
    if(url.startsWith('/api/desk-proofread?'))return {id:'review-blog',revision:view.revision,more:0,limitations:'',findings:[{part:'bbbbbbbb',rule:'banished:delve',label:'“delve” often reads as machine-written.',fix:'Say it without “delve”, in plain words.',target:'delve',sentence:'We delve into it.',start:32,at:35},{part:'opening',rule:'em-dash',label:'A dash (—).',fix:'Replace the dash.',target:'—',sentence:'Each agent focus on one goal.',start:0,at:3}]};
    if(url==='/api/desk-apply'){view=fit(reviewApply(view,data));return view;}
    if(url==='/api/desk-skip'){const tool=Object.keys(view.finishing).find(key=>view.finishing[key].job===data.job);view={...view,finishing:{...view.finishing,[tool]:{...view.finishing[tool],items:view.finishing[tool].items.map(i=>data.items.includes(i.id)?{...i,state:'skipped'}:i)}}};return view;}
    if(url==='/api/desk-save'){view=fit({...withText(view,data.part,data.text.trim()),revision:view.revision+1});return view;}
    if(url==='/api/desk-review'){view={...view,working:{id:'c'+(++job),kind:'finish-copyedit',status:'queued',busy:true,part:'finishing'}};return view;}
    if(url==='/api/desk-stop'){view={...view,working:null};return view;}
    if(url==='/api/desk-selection'){view={...view,working:{id:'s'+(++job),kind:'desk-selection',status:'queued',busy:true,part:data.part}};return view;}
    return null;
  });
  const {f,requests,nodes,tick,byId}=t;
  const last=url=>requests.filter(r=>r.url===url).at(-1)?.data,all=url=>requests.filter(r=>r.url===url).map(r=>r.data);
  const part=name=>nodes().find(n=>n.className==='review-part'&&n.dataset.part===name);
  const row=(tool,id)=>nodes().find(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool===tool&&n.dataset.item===id);
  const mark=(tool,id)=>nodes().find(n=>/(^| )review-mark( |$)/.test(n.className)&&n.dataset.tool===tool&&n.dataset.item===id);
  const press=async(node,label)=>{const found=descendants(node).find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label);await found.listeners.click();};
  const head=()=>nodes().find(n=>n.className==='review-head');
  const words=node=>descendants(node).map(n=>n.textContent).join(' ');
  // 1. The polish start: Check spelling and grammar offers human-sounding wording, with a
  // strength shown once it is ticked, in place.
  await f.run("sDeskBegin({have:'draft'})");
  const box=byId('desk-humanize');assert.ok(box,'a checkbox under Check spelling and grammar');assert.equal(box.checked,false,'off by default');
  assert.ok(nodes().some(n=>n.tagName==='span'&&n.textContent==='Also suggest more human-sounding wording'));
  const strength=()=>nodes().find(n=>n.attributes?.['aria-label']==='Strength').parent;
  assert.equal(strength().hidden,true,'no strength until it is ticked');
  box.checked=true;box.listeners.change();
  assert.equal(byId('desk-humanize'),box,'ticking it keeps the checkbox, and its focus');assert.equal(strength().hidden,false);
  assert.deepEqual(descendants(strength()).filter(n=>n.tagName==='button').map(n=>[n.textContent,n.attributes['aria-pressed']]),[['Light','true'],['Medium','false'],['Strong','false']],'Light by default');
  await descendants(strength()).find(n=>n.textContent==='Medium').listeners.click();
  await descendants(nodes().find(n=>n.attributes?.['aria-label']==='When the desk opens')).find(n=>n.textContent==='Just give feedback').listeners.click();
  assert.equal(byId('desk-humanize'),undefined,'only with Check spelling and grammar');
  await descendants(nodes().find(n=>n.attributes?.['aria-label']==='When the desk opens')).find(n=>n.textContent==='Check spelling and grammar').listeners.click();
  assert.equal(byId('desk-humanize').checked,true,'the choice is kept');
  t.type('desk-manuscript','# A synthetic agentic post\n\nAgentic apps is the new microservices.');await t.submit();
  assert.equal(last('/api/desk-create').first_pass,'copyedit');assert.equal(last('/api/desk-create').humanize,'medium','the strength travels with the start');
  // 2. Copy edit checks first, with Stop.
  assert.equal(f.run('studio.desk.mode'),'review');
  assert.ok(nodes().some(n=>n.textContent==='Spelling and grammar check queued'));assert.ok(descendants(head()).some(n=>n.textContent==='Stop'));
  // 3. Its fixes land while Humanize looks: shown and acted on meanwhile, with Stop for the
  // chain and the line saying what it does now.
  view=fit({...view,working:{id:'h1',kind:'finish-humanize',status:'queued',busy:true,part:'finishing'},jobs:[{id:'c1',kind:'finish-copyedit',status:'ready',applied:true,error:''},{id:'h1',kind:'finish-humanize',status:'queued',busy:true}],finishing:{copyedit:finishSet('copyedit',HUMAN_COPY)}});
  await tick();
  assert.ok(nodes().some(n=>String(n.className||'').split(' ').includes('desk-working-note')&&n.textContent==='Wording check queued'),'the second step said');
  assert.equal(f.get('above').textContent,'Wording check queued');
  await press(head(),'Stop');assert.equal(last('/api/desk-stop').job,'h1','Stop stops the chain');
  view={...view,working:{id:'h1',kind:'finish-humanize',status:'queued',busy:true,part:'finishing'}};f.set('next',view);await f.run('studio.desk.view=next;sDeskReview(studio.desk)');
  assert.ok(mark('copyedit','p1'),'the fixes are marked while Humanize works');
  assert.equal(descendants(row('copyedit','p1')).find(n=>n.textContent==='Accept').disabled,false,'and can be accepted meanwhile');
  assert.equal(nodes().find(n=>n.className==='review-count').textContent,'3 suggestions to review');
  // Typing in a paragraph while Humanize lands: the editor, its words and caret stay.
  const paragraph=descendants(part('aaaaaaaa')).find(n=>n.className==='review-text'&&words(n).includes('Timing'));
  await paragraph.listeners.click();
  let editor=descendants(part('aaaaaaaa')).find(n=>n.tagName==='textarea');caretOnSet(editor);f.set('focused',editor);f.run('document.activeElement=focused');
  editor.value='Timing and context are everything, truly.';editor.selectionStart=editor.selectionEnd=8;
  // 4. Humanize lands: both tools' suggestions together, in reading order, each labelled.
  view=fit({...view,working:null,jobs:[...view.jobs.slice(0,1),{id:'h1',kind:'finish-humanize',status:'ready',applied:true,error:''}],finishing:{...view.finishing,humanize:finishSet('humanize',HUMAN_SETS)}});
  await tick();
  assert.ok(nodes().includes(editor),'the paragraph being edited is kept while the second job lands');assert.equal(editor.value,'Timing and context are everything, truly.');assert.equal(editor.selectionStart,8,'with its caret');assert.equal(editor.focused,true);
  editor.listeners.input();await tick();f.run('document.activeElement=null');editor.listeners.blur();await tick();
  assert.equal(last('/api/desk-save').text.includes('Timing and context are everything, truly.'),true);
  const order=()=>nodes().filter(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool).map(n=>[n.dataset.tool,n.dataset.item,descendants(n).find(c=>/review-kind/.test(c.className)).textContent]);
  // The panel lists overlapping suggestions in reading order, including those without a mark.
  assert.ok(descendants(head()).includes(row('humanize','p2')));
  assert.deepEqual(order(),[['copyedit','p1','Spelling'],['humanize','p2','Sounds human'],['humanize','p1','Sounds human'],['copyedit','p2','Wording'],['copyedit','p3','Grammar'],['humanize','p4','Sounds human']],'by part, then place in it, labelled');
  assert.deepEqual(nodes().filter(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool).map(n=>descendants(n).find(c=>c.className==='review-num').textContent),['1','4','5','2','3','7'],'the fixes keep their numbers, and the later suggestions are numbered after them in reading order');
  assert.deepEqual(nodes().filter(n=>n.className==='review-num'&&n.tagName==='sup').map(n=>n.textContent),['1','5','2','3'],'the overlapping ones are not marked over the others');
  assert.ok(words(part('aaaaaaaa')).includes('1 suggestion no longer fits this text, so it was left out.'),'the edited sentence’s suggestion drops out');
  assert.match(mark('humanize','p1').className,/review-human/,'Humanize marked as its own');
  assert.equal(nodes().find(n=>n.className==='review-count').textContent,'6 suggestions to review','the count covers both');
  // Two that overlap (a fix and a Humanize suggestion at the same words) are listed in
  // the review panel. Accept all leaves the flagged one from each tool.
  assert.ok(descendants(head()).some(n=>n.textContent==='Accept all (4)'));
  assert.ok(words(head()).includes('2 suggestions change a fact, code or the shape of a part, so Accept all leaves them for you to check.'));
  // 5. A wording fix's alternatives: pick one, the text shows it, and Accept applies it.
  const choices=descendants(row('copyedit','p2')).filter(n=>n.tagName==='input'&&n.type==='radio');
  assert.deepEqual(descendants(row('copyedit','p2')).filter(n=>n.className==='check review-choice').map(n=>descendants(n).find(c=>c.tagName==='span').textContent),['A workflow coordinates agents.','A workflow links the agents.','Workflows coordinate 3 agents.']);
  assert.equal(choices[0].checked,true,'the suggested wording first');
  assert.ok(words(row('copyedit','p2')).includes('Check this'),'an alternative that changes a fact is flagged');
  choices[1].checked=true;await choices[1].listeners.change();
  assert.ok(descendants(mark('copyedit','p2')).some(n=>n.tagName==='ins'&&/links the/.test(n.textContent)),'the paragraph shows the one picked');
  const picked=descendants(row('copyedit','p2')).filter(n=>n.tagName==='input')[1];assert.equal(picked.checked,true);assert.equal(picked.focused,true,'focus stays on the choice');
  await press(row('copyedit','p2'),'Accept');
  assert.deepEqual(last('/api/desk-apply'),{id:'review-blog',seen:view.revision-1,job:view.finishing.copyedit.job,items:[{id:'p2',alternative:0}]});
  assert.ok(words(part('aaaaaaaa')).includes('A workflow links the agents.'));
  // 6. Accepting a fix retires the Humanize suggestion that reworded the same words, which
  // would undo it, and says which suggestion changed them.
  assert.ok(row('humanize','p2'),'the overlapping one waits first');assert.equal(mark('humanize','p2'),undefined,'listed in the review panel');
  await press(row('copyedit','p1'),'Accept');
  assert.equal(view.finishing.humanize.items[1].state,'retired');assert.equal(row('humanize','p2'),undefined);
  assert.ok(descendants(part('opening')).some(n=>/review-gone/.test(n.className)&&words(n)==='Sounds human  No longer fits: its words were changed by suggestion #1.'),'it names the fix');
  assert.equal(f.get('toasts').children.at(-1).textContent,'Accepted. The earlier text is in History. 1 suggestion no longer fits: its words were changed.');
  assert.ok(row('humanize','p1'),'the rewrite of the next sentence stays as it was');
  // 7. Show: Sounds human, then Accept all on what is shown, leaving the flagged one.
  const show=nodes().find(n=>n.attributes?.['aria-label']==='Show');assert.ok(show,'a small filter');
  await descendants(show).find(n=>n.textContent==='Sounds human').listeners.click();
  assert.ok(!nodes().some(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool==='copyedit'),'only the human-sounding ones');
  await descendants(nodes().find(n=>n.attributes?.['aria-label']==='Show')).find(n=>n.textContent==='All').listeners.click();
  const applies=all('/api/desk-apply').length;
  await press(head(),'Accept all (1)');
  const human=view.finishing.humanize.job;
  assert.deepEqual(all('/api/desk-apply').slice(applies).map(d=>[d.job,d.items,d.all]),[[human,[{job:human,id:'p1'}],true]],'the flagged fix and Humanize suggestion are left');
  assert.equal(f.get('toasts').children.at(-1).textContent,'Accepted. The earlier text is in History.');
  assert.deepEqual(nodes().filter(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool).map(n=>[n.dataset.tool,n.dataset.item]),[['copyedit','p3'],['humanize','p4']]);
  // 8. Quick check's findings are a short list at the top, each with Fix and Dismiss.
  const quick=nodes().find(n=>/review-quick( |$)/.test(n.className)&&n.tagName==='details');
  assert.ok(quick,'the mechanical findings at the top');assert.ok(requests.some(r=>r.url==='/api/desk-proofread?id=review-blog'));
  const findings=()=>descendants(nodes().find(n=>/review-quick-list/.test(n.className))).filter(n=>n.dataset?.finding);
  assert.equal(findings().length,2);assert.ok(words(findings()[0]).includes('Quick check'));
  assert.ok(descendants(findings()[0]).some(n=>n.tagName==='mark'&&n.textContent==='delve'));
  await press(findings()[1],'Dismiss');assert.equal(findings().length,1,'dismissed here');
  await press(findings()[0],'Fix');
  assert.deepEqual(last('/api/desk-selection'),{id:'review-blog',seen:view.revision,part:'bbbbbbbb',text:'We delve into it.',start:32,action:'fix',instruction:'Say it without “delve”, in plain words.'});
  view={...view,working:null};f.set('next',view);await f.run('studio.desk.view=next;sDeskReview(studio.desk)');
  // 9. Check again reruns both: the server keeps the strength.
  await descendants(f.get('actions')).find(n=>n.textContent==='Check again').listeners.click();
  assert.deepEqual(last('/api/desk-review'),{id:'review-blog',seen:view.revision});
  assert.ok(nodes().some(n=>n.textContent==='Spelling and grammar check queued'));
  assert.ok(!nodes().some(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool),'nothing from the check before while it checks');
  // 10. Before any check, Review mode's own Check spelling and grammar offers the choice too.
  f.set('next',{...view,working:null,finishing:{},review:{humanize:'strong',problem:''}});await f.run('studio.desk.view=next;studio.desk.review.ask=null;sDeskReview(studio.desk)');
  const ask=nodes().find(n=>n.id==='review-humanize');assert.equal(ask.checked,true,'the pinned choice is ticked');
  ask.checked=false;ask.listeners.change();
  await press(head(),'Check spelling and grammar');assert.deepEqual(last('/api/desk-review'),{id:'review-blog',seen:view.revision,humanize:null,voice_guide:null},'turned off');
}
// Review mode's fixes from its review: Accept all sends what is shown and not flagged, from both
// sets in one request, and says what it accepted, carried and retired, each retired one naming
// the suggestion that changed its words; keys carry their set; the Consistency
// label; a choice made while a paragraph is open closes it; Fix, Dismiss, the filter and
// the checkbox keep focus across a redraw; Quick check is read again after a pause or on
// opening, not on every save; and a dismissed finding stays dismissed when text before it moves.
async function deskReviewHumanizeFixes(){
  const sentence='It reads 12 files in 3 seconds.';
  const sets=()=>({
    copyedit:finishSet('copyedit',[
      {part:'opening',kind:'spelling',before:'Each agent focus on one goal.',after:'Each agent focuses on one goal.',note:'Agreement.'},
      {part:'aaaaaaaa',kind:'wording',before:'A workflow coordinate agents.',after:'A workflow coordinates agents.',note:'Plainer.',alternatives:[{after:'A workflow links the agents.',flag:''}]},
      {part:'bbbbbbbb',kind:'consistency',before:sentence,after:'It reads 12 files in 3 seconds (ACME).',note:'One spelling.',flag:'Check the facts: this changes a name.'},
    ]),
    humanize:finishSet('humanize',[
      {part:'bbbbbbbb',before:sentence,after:'In 3 seconds it reads 12 files.',note:'Rhythm.'},
      {part:'aaaaaaaa',before:'Timing and context is everything.',after:'Timing matters, and so does context.',note:'A cliché.'},
      {part:'opening',before:'Each agent focus',after:'Every agent keeps',note:'Plainer.'},
    ]),
  });
  let view=null,shift=0,proofs=0;
  const fresh=()=>{view={...reviewView({review:{humanize:'light',problem:''}}),finishing:sets()};};fresh();
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url.startsWith('/api/desk-images'))return {id:'review-blog',images:[]};
    if(url.startsWith('/api/desk-proofread?')){proofs++;return {id:'review-blog',revision:view.revision,more:0,limitations:'',findings:[
      {part:'opening',rule:'banished:focus',label:'“focus” often reads as machine-written.',fix:'Say it plainly.',target:'focus',sentence:'Each agent focus on one goal.',start:41+shift,at:52+shift},
      {part:'bbbbbbbb',rule:'repeated-word',label:'“seconds” three times.',fix:'Vary it.',target:'seconds',sentence,start:0,at:23},
      {part:'bbbbbbbb',rule:'banished:e',label:'An “e”.',fix:'Drop it.',target:'e',sentence,start:0,at:4},
      {part:'bbbbbbbb',rule:'banished:e',label:'An “e”.',fix:'Drop it.',target:'e',sentence,start:0,at:15},
    ]};}
    if(url==='/api/desk-apply'){view=reviewApply(view,data);return view;}
    if(url==='/api/desk-save'){shift+=5;view={...view,revision:view.revision+1,...(data.part==='opening'?{opening:data.text}:{sections:view.sections.map(s=>s.id===data.part?{...s,text:data.text}:s)})};return view;}
    return null;
  });
  const {f,requests,nodes,tick}=t;
  const all=url=>requests.filter(r=>r.url===url).map(r=>r.data);
  const head=()=>nodes().find(n=>n.className==='review-head');
  const press=async(node,label)=>{const found=descendants(node).find(n=>n.textContent===label&&n.listeners.click);assert.ok(found,'no '+label);await found.listeners.click();return found;};
  const row=(tool,id)=>nodes().find(n=>/(^| )review-fix( |$)/.test(n.className)&&n.dataset.tool===tool&&n.dataset.item===id);
  const focusOn=node=>{f.set('focused',node);f.run('document.activeElement=focused');};
  const show=label=>descendants(nodes().find(n=>n.attributes?.['aria-label']==='Show')).find(n=>n.textContent===label);
  const open=async()=>{f.set('next',view);await f.run('studio.desk=null;studio.desk={id:"review-blog",view:next,session:"s"};sRoute("desk","review-blog","review")');await tick();};
  await open();
  // The Consistency label, and keys that carry their set.
  assert.deepEqual(descendants(row('copyedit','p3')).filter(n=>/review-kind/.test(n.className)).map(n=>n.textContent),['Consistency']);
  const keys=JSON.parse(f.run('JSON.stringify(sReviewState(studio.desk).pending.map(item=>item.key))'));
  assert.ok(keys.includes('copyedit:'+view.finishing.copyedit.job+':p3'),'a key names its set');
  const copy=view.finishing.copyedit.job,human=view.finishing.humanize.job;
  const toast=()=>f.get('toasts').children.at(-1).textContent,words=node=>descendants(node).map(n=>n.textContent).join(' ');
  const gone=part=>descendants(nodes().find(n=>n.className==='review-part'&&n.dataset.part===part)).filter(n=>/review-gone/.test(n.className)).map(n=>descendants(n).map(c=>c.textContent).join(''));
  // 1. Accept all: every suggestion shown that is not flagged, from both sets, in reading order
  // in one request. The fix lands first where two start together, and the rewrite of the word
  // it changed retires; the flagged fix, which adds words after the rewritten ones, waits.
  assert.ok(descendants(head()).some(n=>n.textContent==='Accept all (5)'));
  await press(head(),'Accept all (5)');
  assert.deepEqual(all('/api/desk-apply').map(d=>[d.job,d.items,d.all]),[[copy,[{job:copy,id:'p1'},{job:human,id:'p3'},{job:copy,id:'p2'},{job:human,id:'p2'},{job:human,id:'p1'}],true]],'the flagged fix is never sent');
  assert.equal(toast(),'Accepted 4. The earlier text is in History. 1 other suggestion was updated to fit. 1 suggestion no longer fits: its words were changed.');
  assert.deepEqual(gone('opening'),['Sounds human No longer fits: its words were changed by suggestion #1.'],'it names the suggestion that changed its words');
  assert.deepEqual(gone('bbbbbbbb'),[],'the flagged fix adds its words after the rewritten ones');
  assert.deepEqual([view.finishing.copyedit.items[2].state,view.finishing.copyedit.items[2].before,view.finishing.copyedit.items[2].after],['open','files.','files (ACME).']);
  assert.match(row('copyedit','p3').className,/review-flagged/,'and still waits to be checked');
  // 2. With Sounds human shown, only the rewrites go: a hidden fix is never accepted, and a
  // rewrite that would retire it is left for you.
  fresh();await open();
  focusOn(show('Sounds human'));await show('Sounds human').listeners.click();
  assert.equal(show('Sounds human').focused,true,'the filter keeps focus');
  const before=all('/api/desk-apply').length;await press(head(),'Accept all (3)');
  assert.deepEqual(all('/api/desk-apply').slice(before).map(d=>d.items),[[{job:human,id:'p3'},{job:human,id:'p2'},{job:human,id:'p1'}]],'hidden fixes are never sent');
  assert.equal(toast(),'Accepted 2. The earlier text is in History. 1 other suggestion was updated to fit. 1 is left for you to decide.');
  assert.deepEqual(view.finishing.copyedit.items.map(i=>i.state),['open','open','open'],'no hidden fix retires');
  assert.deepEqual(view.finishing.humanize.items.map(i=>i.state),['applied','applied','open'],'the rewrite over the hidden fix waits');
  await show('All').listeners.click();
  // With Fixes shown, the fixes chosen apply even over a hidden rewrite, which retires only
  // because the fix changed its last word; the flagged fix still waits.
  fresh();await open();await show('Fixes').listeners.click();
  const fixesFrom=all('/api/desk-apply').length;await press(head(),'Accept all (2)');
  assert.deepEqual(all('/api/desk-apply').slice(fixesFrom).map(d=>[d.job,d.items]),[[copy,[{job:copy,id:'p1'},{job:copy,id:'p2'}]]],'the fixes chosen are applied');
  assert.equal(view.finishing.humanize.items[2].state,'retired','the rewrite whose words changed retires');assert.equal(view.finishing.humanize.items[0].state,'open','one whose words survive stays');
  assert.equal(view.finishing.copyedit.items[2].state,'open','the flagged fix waits');
  assert.equal(toast(),'Accepted 2. The earlier text is in History. 1 suggestion no longer fits: its words were changed.');
  await show('All').listeners.click();
  // One Accept: a rewrite whose words the fix left as they were takes the fix in, marked in
  // place, and says which suggestion it fits.
  fresh();await open();
  await press(row('copyedit','p3'),'Accept');
  assert.equal(toast(),'Accepted. The earlier text is in History. 1 other suggestion was updated to fit.');
  assert.deepEqual([view.finishing.humanize.items[0].before,view.finishing.humanize.items[0].after],['It reads 12 files in 3 seconds (ACME).','In 3 seconds it reads 12 files (ACME).'],'the rewrite keeps the fix it added to');
  assert.ok(words(row('humanize','p1')).includes('Updated to fit accepted suggestion #5.'));
  const shrunk=nodes().find(n=>/(^| )review-mark( |$)/.test(n.className)&&n.dataset.tool==='humanize'&&n.dataset.item==='p1');
  assert.ok(shrunk&&words(shrunk).includes('ACME'),'its marks updated in place');
  // One Accept: the rewrite of the word the fix changed says which suggestion changed it,
  // and, opened again, that an accepted suggestion did.
  fresh();await open();
  await press(row('copyedit','p1'),'Accept');
  assert.equal(toast(),'Accepted. The earlier text is in History. 1 suggestion no longer fits: its words were changed.');
  assert.equal(row('humanize','p3'),undefined);assert.deepEqual(gone('opening'),['Sounds human No longer fits: its words were changed by suggestion #1.']);
  assert.ok(row('humanize','p1')&&row('copyedit','p3'),'the others stay, numbered as they were');
  assert.equal(descendants(row('copyedit','p3')).find(n=>n.className==='review-num').textContent,'5');
  await open();
  assert.deepEqual(gone('opening'),['Sounds human No longer fits: its words were changed by an accepted suggestion.']);
  // 3. A choice while another paragraph of the part is open: the paragraph saves and closes
  // instead of being stuck, and the pick shows.
  fresh();await open();
  const timing=descendants(nodes().find(n=>n.className==='review-part'&&n.dataset.part==='aaaaaaaa')).find(n=>n.className==='review-text'&&descendants(n).map(c=>c.textContent).join(' ').includes('Timing'));
  await timing.listeners.click();
  const editor=nodes().find(n=>n.tagName==='textarea');assert.ok(editor);focusOn(editor);
  editor.value='Timing and context are everything here.';editor.listeners.input();
  const pick=descendants(row('copyedit','p2')).filter(n=>n.type==='radio')[1];assert.ok(pick,'the choices of another paragraph stay in reach');
  focusOn(pick);editor.listeners.blur();
  pick.checked=true;await pick.listeners.change();await tick();
  assert.ok(!nodes().some(n=>n.tagName==='textarea'),'the paragraph closes instead of being stuck');
  assert.ok(all('/api/desk-save').some(d=>d.text.includes('Timing and context are everything here.')),'its words saved first');
  assert.ok(descendants(nodes().find(n=>/review-mark/.test(n.className)&&n.dataset.item==='p2'&&n.dataset.tool==='copyedit')).some(n=>n.tagName==='ins'&&/links the/.test(n.textContent)),'and the pick shows');
  // 4. Quick check: Fix and Dismiss keep focus across a redraw; a dismissed finding stays
  // dismissed when the text before it moves; it is read again after a pause or on opening.
  const quick=()=>nodes().find(n=>n.tagName==='details'&&/review-quick/.test(n.className));
  const finding=part=>descendants(quick()).find(n=>n.dataset?.finding&&n.dataset.finding.startsWith(part+'\u0001'));
  assert.equal(proofs>0,true);
  const fix=descendants(finding('opening')).find(n=>n.textContent==='Fix');focusOn(fix);
  await f.run('sReviewHeadShow(studio.desk)');
  assert.equal(descendants(finding('opening')).find(n=>n.textContent==='Fix').focused,true,'Fix keeps focus across a redraw');
  const dismiss=descendants(finding('opening')).find(n=>n.textContent==='Dismiss');focusOn(dismiss);await dismiss.listeners.click();
  assert.equal(finding('opening'),undefined);assert.equal(descendants(finding('bbbbbbbb')).find(n=>n.textContent==='Dismiss').focused,true,'focus moves to the next finding');
  const es=descendants(quick()).filter(n=>n.dataset?.finding&&n.dataset.finding.includes('\u0001banished:e\u0001'));
  assert.equal(es.length,2);assert.notEqual(es[0].dataset.finding,es[1].dataset.finding,'two findings of one word in one sentence each have their own key');
  await descendants(es[0]).find(n=>n.textContent==='Dismiss').listeners.click();
  assert.equal(descendants(quick()).filter(n=>n.dataset?.finding&&n.dataset.finding.includes('\u0001banished:e\u0001')).length,1,'dismissing one leaves the other');
  const seen=proofs;
  await descendants(nodes().find(n=>n.className==='review-part'&&n.dataset.part==='opening')).find(n=>n.className==='review-text'&&descendants(n).map(c=>c.textContent).join(' ').includes('Agentic')).listeners.click();
  const box=nodes().find(n=>n.tagName==='textarea');focusOn(box);box.value=box.value.replace('Agentic','Agentic, synthetic');box.listeners.input();await tick();
  assert.equal(proofs,seen,'a save does not read Quick check again at once');
  await tick();await tick();
  assert.equal(proofs,seen+1,'it is read again after a pause');
  assert.equal(finding('opening'),undefined,'a dismissed finding stays dismissed when the text before it moved');
  quick().open=true;quick().listeners.toggle();await tick();
  // The last finding dismissed: focus goes to the head's first control.
  for(const row of descendants(quick()).filter(n=>n.dataset?.finding).map(n=>n.dataset.finding)){const left=descendants(quick()).find(n=>n.dataset?.finding===row);const button=descendants(left).find(n=>n.textContent==='Dismiss');focusOn(button);await button.listeners.click();}
  assert.equal(quick(),undefined);assert.equal(descendants(head()).find(n=>/^Accept all/.test(n.textContent)).focused,true,'focus goes to the first control left');
  // When Stop disappears, return focus to the visible check button.
  f.set('next',{...view,finishing:{},working:{id:'h9',kind:'finish-humanize',status:'queued',busy:true,part:'finishing'}});await f.run('studio.desk.view=next;studio.desk.review.ask=null;sDeskReview(studio.desk)');
  const stop=descendants(head()).find(n=>n.textContent==='Stop');focusOn(stop);
  f.set('next',{...view,finishing:{},working:null});await f.run('studio.desk.view=next;sDeskReviewRefresh(studio.desk,studio.desk.view)');
  assert.equal(descendants(head()).find(n=>n.dataset?.focus==='check').focused,true,'focus does not fall off the page');
  assert.equal(nodes().find(n=>n.className==='review-count'),undefined);
  // 5. The checkbox in Review mode's first check keeps focus across a redraw.
  f.set('next',{...view,finishing:{}});await f.run('studio.desk.view=next;studio.desk.review.ask=null;sDeskReview(studio.desk)');
  const ask=nodes().find(n=>n.id==='review-humanize');focusOn(ask);await f.run('sReviewHeadShow(studio.desk)');
  assert.equal(nodes().find(n=>n.id==='review-humanize').focused,true,'the checkbox keeps focus');
}
// After a save, sections added, removed or moved elsewhere are drawn, the typed card kept.
async function deskSaveReorder(){
  let view=deskView();
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-save'){view={...view,revision:view.revision+1,title:data.part==='title'?data.text:view.title,sections:[...view.sections].reverse()};return view;}
    if(url.startsWith('/api/desk-images'))return {id:'desk-blog',images:[]};
    return null;
  });
  const {f,nodes,tick}=t;
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  const cards=()=>nodes().filter(n=>/(^| )desk-part( |$)/.test(n.className)).map(n=>n.dataset.part);
  assert.deepEqual(cards(),['title','opening','aaaaaaaa','bbbbbbbb','cccccccc']);
  const title=descendants(nodes().find(n=>/desk-part/.test(n.className)&&n.dataset.part==='title')).find(n=>n.tagName==='input'||n.tagName==='textarea');
  f.set('focused',title);f.run('document.activeElement=focused');title.value='A retitled post';title.listeners.input();await tick();
  assert.deepEqual(cards(),['title','opening','cccccccc','bbbbbbbb','aaaaaaaa'],'a reorder made elsewhere shows after the save');
  assert.ok(nodes().includes(title),'the field typed in stays');assert.equal(title.value,'A retitled post');
}
function finishSet(kind,items,extra={}){return {job:kind+'job'.padEnd(28,'0'),kind:'finish-'+kind,blog:'desk-blog',made_at:'x',dropped:0,...extra,items:items.map((item,index)=>({id:'p'+(index+1),state:'open',present:true,flag:'',note:'',...item}))};}
async function deskFinishing(){
  let view=deskView({source_names:[]}),job=0;
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-finish'){view={...view,working:{id:'f'+(++job),kind:'finish-'+data.tool,status:'queued',busy:true,part:'finishing',action:data.tool}};return view;}
    if(url==='/api/desk-review'){view={...view,working:{id:'f'+(++job),kind:'finish-copyedit',status:'queued',busy:true,part:'finishing',action:'copyedit'}};return view;}
    if(url==='/api/desk-apply'){view={...view,revision:view.revision+1,finished:{applied:data.items.length,left:[]}};return view;}
    if(url==='/api/desk-skip'){const tool=Object.keys(view.finishing).find(key=>view.finishing[key].job===data.job);view={...view,finishing:{...view.finishing,[tool]:{...view.finishing[tool],items:view.finishing[tool].items.map(item=>data.items.includes(item.id)?{...item,state:'skipped'}:item)}},finished:{skipped:data.items.length}};return view;}
    if(url.startsWith('/api/desk-proofread?'))return {id:'desk-blog',revision:view.revision,more:0,limitations:'Mechanical matches only.',findings:[{part:'aaaaaaaa',rule:'banished:here',label:'“here” often reads as machine-written.',fix:'Say it without “here”, in plain words.',target:'here',sentence:'First text here.',start:0,at:11}]};
    if(url==='/api/desk-selection'){view={...view,working:{id:'s1',kind:'desk-selection',status:'queued',busy:true,part:data.part}};return view;}
    if(url.startsWith('/api/prepublish?'))return {findings:[{line:3,code:'unfinished-note',detail:'Resolve the unfinished editorial note or placeholder.'}],coverage:'Local checks only.'};
    if(url==='/api/tool-action')return {id:'r'.repeat(32),kind:'repurpose',status:'ready',metadata:{article:'desk-blog',format:'linkedin'},result:{content:'A short post.',notes:''}};
    if(url==='/api/desk-repurpose'){view={...view,made:{id:'copy-blog',title:data.title}};return view;}
    if(url==='/api/desk-google-plan')return {plan:'g'.repeat(32),mode:'auto',count:2,suggestions:1,comments:1,left:0,sent_before:2,waiting:0,target:'https://docs.google.com/document/d/x/edit',proposals:[{id:'desk-1',kind:'edit',before:'slow',after:'late',reason:'Wording changed on the writing desk.'},{id:'desk-2',kind:'comment',before:'Event logs',reason:'Make “Event logs” bold.'}]};
    if(url==='/api/desk-google-send')return {status:'verified-pending'};
    if(url==='/api/desk-stop'){view={...view,working:null};return view;}
    if(url==='/api/voice-guides')return {guides:[{id:'plain',name:'Plain',revision:1,status:'confirmed',says:'Plain words. Short sentences.'},{id:'old',name:'Old voice',revision:2,status:'retired',says:'Long.'}],making:[]};
    return null;
  });
  const {f,requests,nodes,tick,sheet}=t;
  const panel=()=>nodes().find(n=>/(^| )desk-finish( |$)/.test(n.className));
  const inPanel=label=>descendants(panel()).find(n=>n.textContent===label&&n.listeners.click);
  const item=id=>descendants(panel()).find(n=>n.dataset?.item===id);
  const inItem=(id,label)=>descendants(item(id)).find(n=>n.textContent===label&&n.listeners.click);
  const card=part=>nodes().find(n=>n.dataset?.part===part&&!/parts-item/.test(n.className));
  const last=url=>requests.filter(r=>r.url===url).at(-1)?.data;
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  // 1. Finishing opens beside the draft and lists every tool, Apply a voice among them.
  const opener=descendants(f.get('actions')).find(n=>n.textContent==='Finishing');
  assert.equal(opener.disabled,false);
  await opener.listeners.click();
  assert.ok(panel(),'the panel is open');
  assert.match(nodes().find(n=>/desk-layout/.test(n.className)).className,/desk-finishing/);
  assert.match(descendants(panel()).find(n=>/desk-finish-head/.test(n.className)).className,/\bglass\b/,'transient chrome uses the material');
  const tools=descendants(panel()).filter(n=>n.className==='pick-card').map(n=>n.textContent);
  assert.deepEqual(tools,['Copy edit','Humanize','Quick check','Check facts against sources','GEO: retrieval readiness','FAQ','Key takeaways','Comparison table','Quotes from sources','Definition-style opening','Image alt text','Likely search questions','Headline and opening','Feedback without a rewrite','Apply a voice','Before publishing']);
  assert.ok(!tools.includes('Proofread'),'the mechanical check is Quick check, not Proofread');
  assert.ok(descendants(panel()).some(n=>n.textContent==='Dashes, repetition, source IDs, editorial notes and passages carried over from examples, checked at once with no assistant.'),'Quick check says what it checks');
  assert.equal(descendants(panel()).find(n=>n.textContent==='Apply a voice').disabled,false);
  // 2. Humanize at medium: one job that writes no part, so every card stays editable.
  await inPanel('Humanize').listeners.click();
  await inPanel('Medium').listeners.click();
  await inPanel('Find sentences').listeners.click();
  assert.deepEqual(last('/api/desk-finish'),{id:'desk-blog',seen:1,tool:'humanize',level:'medium'});
  assert.equal(descendants(card('aaaaaaaa')).find(n=>n.tagName==='textarea').readOnly,false);
  assert.ok(descendants(panel()).some(n=>n.textContent==='Finding sentences that read as machine-written…'));
  // The suggestions land; the card being typed in is not redrawn.
  const typing=card('bbbbbbbb');
  view={...view,working:null,jobs:[{id:'f1',kind:'finish-humanize',status:'ready',applied:true,error:''}],finishing:{humanize:finishSet('humanize',[
    {part:'aaaaaaaa',before:'First text here.',after:'The first text here.',note:'Stock wording.'},
    {part:'bbbbbbbb',before:'Second text.',after:'The second text.'},
    {part:'cccccccc',before:'Third text.',after:'Third text, 3 times.',flag:'Check the facts: this changes a number.'},
  ],{level:'medium'})}};
  await tick();
  assert.equal(card('bbbbbbbb'),typing,'cards the suggestions did not change keep focus and caret');
  const first=item('p1');assert.ok(first,'each suggestion is shown');
  assert.deepEqual(descendants(first).filter(n=>n.tagName==='h4').map(n=>n.textContent),['Before','After']);
  assert.ok(descendants(first).some(n=>n.tagName==='del'&&n.textContent==='First'));
  assert.ok(descendants(first).some(n=>n.tagName==='ins'&&n.textContent==='The first'));
  assert.ok(descendants(item('p3')).some(n=>n.textContent==='Check the facts: this changes a number.'),'a changed fact is flagged');
  // Apply all applies every open, unflagged suggestion; the flagged one waits.
  assert.ok(inPanel('Apply all (2)'));
  // 3. Apply, Edit then Apply this, and Skip.
  await inItem('p1','Apply').listeners.click();
  assert.deepEqual(last('/api/desk-apply'),{id:'desk-blog',seen:1,job:view.finishing.humanize.job,items:[{id:'p1'}]});
  view={...view,finishing:{humanize:{...view.finishing.humanize,items:view.finishing.humanize.items.map(i=>i.id==='p1'?{...i,state:'applied'}:i)}}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='Applied. The earlier text is in History.'));
  await inItem('p2','Edit').listeners.click();
  const box=descendants(item('p2')).find(n=>n.tagName==='textarea');assert.equal(box.value,'The second text.');
  box.value='My second text.';box.listeners.input();await t.tick();  // the After side is compared once typing pauses (DIFF_WAIT)
  assert.ok(descendants(item('p2')).some(n=>n.tagName==='ins'&&/My/.test(n.textContent)),'the After side follows the edit');
  // A poll while the person types in the panel leaves it as it is.
  f.set('focused',box);f.run('document.activeElement=focused');const shownPanel=panel();
  f.set('next',{...view,revision:view.revision});await f.run('studio.desk.view={...next,jobs:[{id:"f9",kind:"finish-facts",status:"failed",error:"x"}]};sDeskPanelSync(studio.desk)');
  assert.equal(panel(),shownPanel,'typing in an edited suggestion keeps its caret');
  f.run('document.activeElement=null;studio.desk.view=next');
  await inItem('p2','Apply this').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p2',after:'My second text.'}]);
  await inItem('p3','Skip').listeners.click();
  assert.deepEqual(last('/api/desk-skip'),{id:'desk-blog',job:view.finishing.humanize.job,items:['p3']});
  // Apply all: a fresh set, one flagged.
  view={...view,finishing:{humanize:finishSet('humanize',[{part:'aaaaaaaa',before:'A.',after:'B.'},{part:'bbbbbbbb',before:'C.',after:'D.'},{part:'cccccccc',before:'E.',after:'F 2.',flag:'Check the facts: this changes a number.'}])}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  await inPanel('Apply all (2)').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1'},{id:'p2'}]);
  assert.ok(descendants(panel()).some(n=>n.textContent==='1 flagged suggestion is left for you to check one by one.'));
  // Apply a voice: a voice guide (retired ones left out), then each part before and after;
  // Apply all, some or none; a part where a fact changed waits to be checked.
  await inPanel('All tools').listeners.click();
  await inPanel('Apply a voice').listeners.click();await tick();
  const guide=descendants(panel()).find(n=>n.id==='desk-voice-guide');assert.ok(guide,'a voice guide to choose');
  assert.deepEqual(guide.children.map(o=>[o.value,o.textContent]),[['plain','Plain']],'retired guides are left out');
  assert.ok(descendants(panel()).some(n=>n.textContent==='Plain words. Short sentences.'),'the guide says how it sounds');
  await inPanel('Apply the voice').listeners.click();
  assert.deepEqual(last('/api/desk-finish'),{id:'desk-blog',seen:view.revision,tool:'voice',guide:'plain'});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Rewriting the draft in the voice guide, section by section…'));
  view={...view,working:null,finishing:{...view.finishing,voice:finishSet('voice',[
    {part:'opening',before:'An opening.',after:'An opening, said plainly.',whole:true,note:'Plainer.'},
    {part:'aaaaaaaa',before:'First text here.',after:'First text, plainly.',whole:true},
    {part:'bbbbbbbb',before:'Second text, 2 times.',after:'Second text, 3 times.',whole:true,flag:'Check the facts: this changes a number.'},
  ],{guide_name:'Plain',kept:1})}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  assert.ok(descendants(panel()).some(n=>n.textContent==='In the voice of Plain · 3 parts rewritten · 3 to review · 1 part already reads in this voice.'),descendants(panel()).map(n=>n.textContent).join('|'));
  assert.deepEqual(descendants(item('p2')).filter(n=>n.tagName==='h4').map(n=>n.textContent),['Before','After'],'each section before and after');
  assert.ok(descendants(item('p3')).some(n=>n.textContent==='Check the facts: this changes a number.'),'a section where a fact changed is flagged');
  const seenVoice=view.revision;await inPanel('Apply all (2)').listeners.click();
  assert.deepEqual(last('/api/desk-apply'),{id:'desk-blog',seen:seenVoice,job:view.finishing.voice.job,items:[{id:'p1'},{id:'p2'}]});
  assert.ok(descendants(panel()).some(n=>n.textContent==='1 part that changes a fact, code or the part’s shape is left for you to check one by one.'));
  await inItem('p3','Skip').listeners.click();
  assert.deepEqual(last('/api/desk-skip'),{id:'desk-blog',job:view.finishing.voice.job,items:['p3']});
  // Copy edit opens Review mode, the one place its fixes are reviewed, in the text itself.
  await inPanel('All tools').listeners.click();
  assert.ok(descendants(panel()).some(n=>n.textContent==='Grammar, spelling, punctuation, consistency and wordy sentences, each fix marked in your text to accept or reject. Voice, facts, quotes and links are kept.'));
  await inPanel('Copy edit').listeners.click();
  assert.equal(f.run('studio.desk.mode'),'review');assert.equal(f.run('studio.desk.finish'),null,'the panel steps aside');
  assert.ok(nodes().some(n=>/review-paper/.test(n.className)));
  await nodes().find(n=>n.textContent==='Check spelling and grammar'&&n.listeners.click).listeners.click();
  assert.deepEqual(last('/api/desk-review'),{id:'desk-blog',seen:view.revision,humanize:null,voice_guide:null},'Check spelling and grammar, with no human-sounding wording unless ticked');
  view={...view,working:null};f.set('next',view);
  await f.run('studio.desk.view=next');await descendants(f.get('actions')).find(n=>n.textContent==='Edit everything').listeners.click();
  await descendants(f.get('actions')).find(n=>n.textContent==='Finishing').listeners.click();
  assert.ok(descendants(panel()).some(n=>n.className==='pick-card'&&n.textContent==='Copy edit'));
  // 4. Quick check: at once, no job; Fix rewrites only the sentence.
  await inPanel('Quick check').listeners.click();
  assert.ok(requests.some(r=>r.url==='/api/desk-proofread?id=desk-blog'));
  const says=descendants(panel()).find(n=>/Fix rewrites only the sentence/.test(n.textContent)).textContent;
  assert.ok(says.startsWith('Dashes, repetition, source IDs, editorial notes and passages carried over from examples, checked at once with no assistant.'),says);
  assert.doesNotMatch(says,/voice guide/,'Proofread describes Proofread, not Apply a voice');
assert.ok(descendants(panel()).some(n=>n.tagName==='mark'&&n.textContent==='here'),'the finding is marked in its sentence');
  await inPanel('Fix').listeners.click();
  assert.deepEqual(last('/api/desk-selection'),{id:'desk-blog',seen:view.revision,part:'aaaaaaaa',text:'First text here.',start:0,action:'fix',instruction:'Say it without “here”, in plain words.'});
  view={...view,working:null};f.set('next',view);await f.run('studio.desk.view=next;sDeskRender(studio.desk)');
  // 5. Facts: with no sources the panel offers Add a source; each claim keeps its passage.
  await inPanel('All tools').listeners.click();
  await inPanel('Check facts against sources').listeners.click();
  assert.ok(descendants(panel()).some(n=>n.textContent==='Add a factual source or turn on Find public sources.'));
  view={...view,source_names:[{id:'s1',name:'Notes',purposes:['reference']}],finishing:{...view.finishing,facts:finishSet('facts',[
    {part:'aaaaaaaa',before:'First text here.',verdict:'contradicted',passage:'The text is elsewhere.',source:'Notes'},
    {part:'bbbbbbbb',before:'Second text.',verdict:'not-in-sources',passage:'',after:'A second text.'},
    {part:'cccccccc',before:'Third text.',verdict:'supported',passage:'Third text.',source:'Notes'},
    {part:'cccccccc',before:'Third',verdict:'not-in-sources',passage:'',after:'A third'},
  ])}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='Contradicted'));
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='From Notes: “The text is elsewhere.”'));
  assert.ok(descendants(panel()).some(n=>n.tagName==='summary'&&n.textContent==='Supported (1)'));
  assert.ok(!descendants(panel()).some(n=>/^Apply all/.test(n.textContent)),'each claim is checked on its own, never applied all at once');
  await inItem('p1','Add a source').listeners.click();
  assert.equal(f.get('sheet').children[0].children[0].textContent,'Add a source','Add a source opens the sources sheet');
  f.run('sCloseSheet()');
  await inItem('p1','Fix the wording').listeners.click();
  const wording=descendants(item('p1')).find(n=>n.tagName==='textarea');wording.value='First text, as Notes says.';wording.listeners.input();
  await inItem('p1','Apply this').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1',after:'First text, as Notes says.'}]);
  await inItem('p2','Keep it').listeners.click();
  assert.deepEqual(last('/api/desk-skip').items,['p2']);
  // GEO: an explicit proposal request, previewed before it applies.
  await inPanel('All tools').listeners.click();await inPanel('GEO: retrieval readiness').listeners.click();
  await inPanel('Review retrieval readiness').listeners.click();
  assert.equal(last('/api/desk-finish').tool,'geo');
  view={...view,working:null,finishing:{...view.finishing,geo:finishSet('geo',[
    {part:'aaaaaaaa',before:'First text here.',after:'A direct answer.',note:'Lead with the answer.'},
  ],{summary:'Synthetic retrieval advice.'})}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  assert.deepEqual(descendants(item('p1')).filter(n=>n.tagName==='h4').map(n=>n.textContent),['Before','After']);
  const geoSummary=descendants(panel()).find(n=>n.textContent.includes('Synthetic retrieval advice.'));
  assert.match(geoSummary.textContent,/Synthetic retrieval advice\.$/,'a complete summary sentence has one terminal full stop');
  await inItem('p1','Apply').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1'}]);
  // 6. Headline and opening: alternatives to use.
  await inPanel('All tools').listeners.click();await inPanel('Headline and opening').listeners.click();
  view={...view,finishing:{...view.finishing,headline:finishSet('headline',[{part:'title',before:'A synthetic title',after:'A sharper title',whole:true,group:'title'},{part:'opening',before:'An opening paragraph.',after:'A new opening.',whole:true,group:'opening'}])}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  assert.ok(descendants(panel()).some(n=>n.textContent==='Title alternatives'));
  assert.ok(!inPanel('Apply all (2)'),'alternatives are chosen one at a time');
  await inItem('p1','Use this').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1'}]);
  // 7. Feedback: comments in place, each a section note in one click; nothing applied.
  await inPanel('All tools').listeners.click();await inPanel('Feedback without a rewrite').listeners.click();
  view={...view,finishing:{...view.finishing,feedback:finishSet('feedback',[{part:'bbbbbbbb',quote:'Second text.',aspect:'argument',comment:'Say why this matters.'},{part:'whole',quote:'',aspect:'shape',comment:'The ending trails off.'}],{summary:'A clear start.'})}};
  f.set('next',view);await f.run('studio.desk.view=next;sDeskRender(studio.desk)');
  assert.ok(descendants(panel()).some(n=>n.textContent==='A clear start.'));
  const inCard=descendants(card('bbbbbbbb')).find(n=>n.textContent==='Make it a note'&&n.listeners.click);
  assert.ok(inCard,'the comment is shown in its section card');
  // A note the person typed is kept: the comment is added after it.
  const typed=descendants(card('bbbbbbbb')).find(n=>/desk-note-text/.test(n.className));typed.value='My own note.';typed.listeners.input();
  const posts=requests.length;await inCard.listeners.click();
  assert.equal(descendants(card('bbbbbbbb')).find(n=>/desk-note-text/.test(n.className)).value,'My own note.\n\nSay why this matters. (About: “Second text.”)');
  const whole=nodes().find(n=>n.id==='desk-whole-note');whole.value='Keep it short.';whole.listeners.input();
  assert.equal(requests.length,posts,'a note is not sent until Rewrite');
  await inItem('p2','Make it the whole-draft note').listeners.click();
  assert.equal(nodes().find(n=>n.id==='desk-whole-note').value,'Keep it short.\n\nThe ending trails off.');
  // 8. Before publishing: the check, a repurposed copy as a new blog, and the Google send.
  view={...view,google_suggestions:true,google:{url:'https://docs.google.com/document/d/x/edit'}};f.set('next',view);await f.run('studio.desk.view=next');
  await inPanel('All tools').listeners.click();await inPanel('Before publishing').listeners.click();
  await inPanel('Run the check').listeners.click();
  assert.ok(requests.some(r=>r.url==='/api/prepublish?id=desk-blog'));
  assert.ok(descendants(panel()).some(n=>n.textContent==='Line 3: Resolve the unfinished editorial note or placeholder.'));
  await inPanel('Prepare copy').listeners.click();
  const made=last('/api/tool-action');assert.equal(made.action,'job-create');assert.equal(made.kind,'repurpose');assert.equal(made.id,'desk-blog');assert.equal(made.format,'linkedin');
  assert.equal(descendants(panel()).find(n=>n.id==='desk-copy').value,'A short post.');
  await inPanel('Make it a new blog').listeners.click();
  assert.deepEqual(last('/api/desk-repurpose'),{id:'desk-blog',job:'r'.repeat(32),title:'A synthetic title (LinkedIn feed copy)',content:'A short post.'});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Made “A synthetic title (LinkedIn feed copy)” as a new blog on the desk.'));
  await inPanel('Check what would be sent').listeners.click();
  assert.deepEqual(last('/api/desk-google-plan'),{id:'desk-blog',mode:'auto'});
  assert.ok(descendants(panel()).some(n=>n.textContent==='“slow” → “late”'));
  assert.ok(descendants(panel()).some(n=>n.textContent==='Comment on “Event logs”: Make “Event logs” bold.'));
  assert.equal(f.run("sDeskGoogleSaid({mode:'comments',count:3,suggestions:2,comments:1})"),'3 changes go to the Google Doc as comments: it cannot take suggestions, so its owner makes each change by hand.','comments fallback says comments');
  assert.equal(f.run("sDeskGoogleSaid({count:1,suggestions:1,comments:0,later:2})"),'1 suggestion goes to the Google Doc. Its owner accepts or rejects each suggestion. 2 notes go with the next send (nearby paragraphs already have changes).','a note with no free paragraph goes next time');
  assert.equal(f.run("sDeskKeptLine({kept_images:['image2','image3']}).textContent"),'2 images are large, so they stay in the Google Doc and show here as placeholders.','images kept in the Doc are said once');
  assert.equal(f.run("sDeskKeptLine({kept_images:[]})"),null);
  const thumbs=f.run("sDeskThumbsFor({images:[],missing_images:['image2'],kept_images:['image2']},'![Image kept in the Google Doc][image2]')");
  assert.ok(descendants(thumbs).some(n=>n.textContent==='Image kept in the Google Doc'),'a kept image shows as kept in the Doc, not missing');
  assert.equal(f.run("sDeskGoogleSaid({count:3,suggestions:1,comments:2,doc_overlap:2})"),'1 suggestion and 2 comments go to the Google Doc. Its owner accepts or rejects each suggestion. 2 of these change words a Doc suggestion also changes, so they go as comments; the Doc’s suggestion stays for its owner.','the plan says which change words a Doc suggestion changes');
  assert.ok(descendants(panel()).some(n=>n.textContent==='1 suggestion and 1 comment go to the Google Doc. Its owner accepts or rejects each suggestion. 2 changes were sent before.'));
  assert.ok(descendants(panel()).some(n=>n.textContent==='Every desk change goes to the Google Doc: words and paragraphs as suggestions its owner accepts or rejects, and a link’s address, formatting or an image as a comment. Once the owner has decided them, Bring accepted changes takes the Doc’s text back to the desk.'));
  assert.ok(!descendants(panel()).some(n=>/stay here|stays here|cannot be suggestions|stays? on the desk/.test(n.textContent||'')),'nothing is said to stay on the desk');
  await inPanel('Send to Google Doc').listeners.click();
  assert.deepEqual(last('/api/desk-google-send'),{id:'desk-blog',plan:'g'.repeat(32),confirmed:true});
  assert.ok(descendants(panel()).some(n=>/^Sent 1 suggestion and 1 comment at \d{1,2}:\d\d [AP]M\. When the owner has decided them, choose Bring accepted changes\.$/.test(n.textContent||'')),'the receipt counts what went, says when and what comes next');
  // 9. On a phone the panel is a full-screen sheet over the desk.
  f.run("window.matchMedia=()=>({matches:true})");
  await inPanel('Close').listeners.click();assert.ok(!panel());
  const folded=descendants(f.get('actions')).find(n=>n.textContent==='Finishing');assert.ok(folded,'Finishing is in the phone toolbar menu');
  await folded.listeners.click();
  assert.match(panel().className,/desk-finish-sheet/);
  assert.equal(panel().parent,f.get('studio-page'),'the sheet sits over the page, not in the layout');
  // A sheet opened from the panel is the one on top: the panel steps aside while it is open,
  // and comes back when it closes. On a tablet the drawer does the same.
  for(const [size,media] of [['phone',()=>({matches:true})],['tablet',query=>({matches:/68\.749rem/.test(query)})]]){
    f.set('media',media);f.run('window.matchMedia=media');await f.run('sDeskFinishOpen(studio.desk,"facts")');
    f.set('next',{...view,source_names:[]});await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
    assert.equal(panel().className.includes('desk-finish-sheet'),size==='phone');
    await descendants(panel()).find(n=>n.textContent==='Add a source'&&n.listeners.click).listeners.click();
    assert.equal(f.get('sheet').hidden,false,size+': the sheet is open');
    assert.equal(f.get('main').inert,true,size+': the page behind the sheet waits');
    assert.equal(panel().hidden,true,size+': the panel is not over the sheet');
    f.run('sDeskPanelShow(studio.desk)');assert.equal(panel().hidden,true,size+': a redraw keeps it aside');
    f.run('sCloseSheet()');
    assert.equal(panel().hidden,false,size+': the panel is back when the sheet closes');
    assert.equal(f.get('main').inert,false);
  }
  // Narrowing the window while a sheet is open keeps the sheet on top at once.
  f.run("window.matchMedia=()=>({matches:false})");f.run('sDeskResized()');
  await descendants(panel()).find(n=>n.textContent==='Add a source'&&n.listeners.click).listeners.click();
  assert.equal(panel().hidden,false,'beside the draft, the panel is not in the way');
  f.run("window.matchMedia=()=>({matches:true})");f.run('sDeskResized()');
  assert.equal(panel().hidden,true,'narrowed under an open sheet, the panel steps aside');
  f.run('sCloseSheet()');assert.equal(panel().hidden,false);
  // Turning the screen redraws the desk in its new layout.
  f.run("window.matchMedia=()=>({matches:false})");f.run('sDeskResized()');
  assert.doesNotMatch(panel().className,/desk-finish-sheet/);assert.match(nodes().find(n=>/desk-layout/.test(n.className)).className,/desk-finishing/);
  f.run("window.matchMedia=()=>({matches:true})");f.run('sDeskResized()');assert.match(panel().className,/desk-finish-sheet/);
  // A redraw the person did not ask for waits while a control in the panel has focus.
  const select=descendants(panel()).find(n=>n.tagName==='button');f.set('focused',select);f.run('document.activeElement=focused');
  const kept=panel();f.set('next',{...view,revision:view.revision+5});await f.run('studio.desk.view=next;sDeskPanelSync(studio.desk)');
  assert.equal(panel(),kept,'a focused control keeps its place');assert.equal(f.run('studio.desk.panelStale'),true);
  f.run('document.activeElement=null');await kept.listeners.focusout();for(const fn of t.timers.splice(0))await fn();
  assert.notEqual(panel(),kept,'it redraws once focus leaves the panel');
  f.run("window.matchMedia=undefined");
}
// Images on the desk: a part's text holds only its short references; the images are read
// once, shown as thumbnails under the parts that use them, and written back for Copy and
// Download. No form field, autosave or other request carries their data.
async function deskImages(){
  const requests=[],timers=[],uri='data:image/png;base64,iVBORw0KGgoSYNTHETIC',pasted='data:image/png;base64,iVBORw0KGgoPASTED';
  const opening='An opening.\n\n![][image1]\n\nAfter it.';
  let view=deskView({opening,sections:[{id:'aaaaaaaa',heading:'First part',brief:'',text:'![A chart][image1]\n\nFirst text.'},{id:'bbbbbbbb',heading:'Second part',brief:'',text:'No image here.'},{id:'cccccccc',heading:'Third part',brief:'',text:'Lost.\n\n![][image9]'}],images:[{label:'image1',alt:'',title:'',key:'k1',size:uri.length}],missing_images:['image9'],markdown:'# A synthetic title\n\n'+opening+'\n'});
  const f=fixture((url,options)=>{
    const body=options?.body||'',data=body?JSON.parse(body):null;requests.push({url,body});
    if(url.startsWith('/api/desk-images?'))return {id:'desk-blog',images:[{key:'k1',uri},{key:'k2',uri:pasted}]};
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-save'){
      // The server keeps a pasted image beside the text and answers with its reference.
      const text=data.text.replace('![]('+pasted+')','![][image2]');
      view={...view,revision:view.revision+1,images:text.includes('image2')?[...view.images,{label:'image2',alt:'',title:'',key:'k2',size:pasted.length}]:view.images,sections:view.sections.map(s=>s.id===data.part?{...s,text}:s)};return view;
    }
    if(url==='/api/desk-share')return {id:'desk-blog',shared:false};
    return {items:[],total:0};
  });
  f.loadRunner();f.set('setTimeout',fn=>{timers.push(fn);return timers.length;});f.set('clearTimeout',()=>{});
  const settle=()=>new Promise(r=>setImmediate(r)),tick=async()=>{for(const fn of timers.splice(0))await fn();await settle();};
  const nodes=()=>descendants(f.get('studio-page')),card=part=>nodes().find(n=>n.dataset?.part===part&&!/parts-item/.test(n.className)),thumbs=part=>descendants(card(part)).filter(n=>n.tagName==='img');
  const fields=()=>nodes().filter(n=>['textarea','input'].includes(n.tagName));
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");await settle();
  // The text shows each reference as typed, and no field holds image data.
  assert.equal(descendants(card('opening')).find(n=>n.tagName==='textarea').value,opening);
  assert.ok(fields().length>3&&fields().every(n=>!/data:image/.test(n.value||'')),'no form field holds image data');
  // A thumbnail under each part that refers to an image, with its alt text, read once.
  assert.equal(thumbs('opening').length,1);assert.equal(thumbs('opening')[0].src,uri);assert.equal(thumbs('opening')[0].alt,'Image image1');
  assert.equal(thumbs('aaaaaaaa')[0].alt,'A chart');assert.equal(thumbs('aaaaaaaa')[0].src,uri);
  assert.equal(thumbs('bbbbbbbb').length,0);assert.equal(thumbs('title').length,0);
  // An image the text names but that is kept nowhere is said to be missing, in its place.
  assert.equal(thumbs('cccccccc').length,0);
  assert.ok(descendants(card('cccccccc')).some(n=>n.textContent==='Image missing'));
  assert.ok(descendants(card('cccccccc')).some(n=>n.tagName==='figcaption'&&n.textContent==='image9'));
  assert.equal(requests.filter(r=>r.url.startsWith('/api/desk-images?')).length,1);
  // Typing saves the references only; drawing the desk again reads no image again.
  const text=descendants(card('aaaaaaaa')).find(n=>n.tagName==='textarea');text.value='![A chart][image1]\n\nFirst text, edited.';text.listeners.input();await tick();
  const saved=requests.filter(r=>r.url==='/api/desk-save');assert.equal(saved.length,1);assert.doesNotMatch(saved[0].body,/data:image/);
  await f.run('sDeskRender(studio.desk)');await settle();
  assert.equal(thumbs('aaaaaaaa')[0].src,uri);assert.equal(requests.filter(r=>r.url.startsWith('/api/desk-images?')).length,1);
  // An image pasted as data is shown as its reference once saved, with its thumbnail.
  const second=descendants(card('bbbbbbbb')).find(n=>n.tagName==='textarea');second.value='No image here.\n\n![]('+pasted+')';second.listeners.input();await tick();
  assert.equal(descendants(card('bbbbbbbb')).find(n=>n.tagName==='textarea').value,'No image here.\n\n![][image2]');
  assert.equal(thumbs('bbbbbbbb')[0].src,pasted);
  assert.ok(fields().every(n=>!/data:image/.test(n.value||'')));
  // Copy and Download write the images back at the end of the Markdown.
  const all=()=>[...f.nodes.values()].flatMap(n=>[n,...descendants(n)]);
  f.run('sDownload=async value=>{window.downloaded=value;}');
  await all().find(n=>n.tagName==='button'&&n.textContent==='Download').listeners.click();
  assert.equal(f.run('window.downloaded.content'),view.markdown.replace(/\n$/,'')+'\n\n[image1]: <'+uri+'>\n\n[image2]: <'+pasted+'>\n');
  f.run("navigator={clipboard:{writeText:async value=>{window.copied=value;}}}");
  await all().find(n=>n.tagName==='button'&&n.textContent==='Copy').listeners.click();
  assert.equal(f.run('window.copied'),f.run('window.downloaded.content'));
  // An image whose data cannot be read is left out of Copy and Download, which say so.
  f.set('lost',{label:'image5',alt:'',title:'',key:'k5',size:9});f.run('studio.desk.view={...studio.desk.view,images:[...studio.desk.view.images,lost]}');
  await all().find(n=>n.tagName==='button'&&n.textContent==='Download').listeners.click();
  assert.equal(f.run('window.downloaded.content'),view.markdown.replace(/\n$/,'')+'\n\n[image1]: <'+uri+'>\n\n[image2]: <'+pasted+'>\n');
  assert.ok(descendants(f.get('toasts')).some(e=>e.textContent==='Downloaded without image9, image5: their images could not be read.'),descendants(f.get('toasts')).map(e=>e.textContent).join('|'));
  await all().find(n=>n.tagName==='button'&&n.textContent==='Copy').listeners.click();
  assert.ok(descendants(f.get('toasts')).some(e=>e.textContent==='Markdown copied without image9, image5: their images could not be read.'));
  // Only the paste itself carried image data; every autosave after it carries references.
  assert.ok(requests.filter(r=>/data:image/.test(r.body)).every(r=>r.url==='/api/desk-save'&&r.body.includes(pasted)));
  assert.ok(requests.filter(r=>r.url!=='/api/desk-save').every(r=>!/data:image/.test(r.body)));
}
async function deskAddSource(){
  let view=deskView();
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/upload')return {files:[{filename:'A synthetic page',source:{id:'link1'},state:'ready',chars:900,note:'',link:data.files[0].link}]};
    if(url==='/api/desk-sources'){view={...view,revision:2,source_names:[{id:'s1',name:'Notes',purposes:['reference']}]};return view;}
    return null;
  });
  await t.f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  await t.click('Add a source');
  assert.equal(t.f.get('sheet').children[0].children[0].textContent,'Add a source');
  assert.ok(t.sheet().some(n=>n.id==='files-input'),'files, Google Docs, links and the library, as the start takes them');
  assert.equal(t.sheet().find(n=>n.id==='files-keep').checked,false);
  t.f.run("studio.desk.adding.files.push({id:'s1',filename:'notes.md',state:'ready',role:'material',chars:12,note:'',link:'',kept:true},{id:'lib1',filename:'A post',state:'ready',role:'messaging',library:true,location:'hub',kept:true})");
  t.sheet().find(n=>n.id==='files-link').value='https://docs.example.com/guide';
  await t.click('Add the link');
  const asked=t.requests.find(r=>r.url==='/api/upload').data;
  assert.deepEqual(asked.files,[{link:'https://docs.example.com/guide',purpose:'material'}]);assert.equal(asked.keep,false);assert.equal(asked.purpose,'material');
  assert.ok(t.sheet().some(n=>/^Link · /.test(n.textContent)),'the row says it is a link');
  await t.click('Add to this draft');
  assert.ok(!t.requests.some(r=>r.url==='/api/source-keep'));
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-sources').data,{id:'desk-blog',sources:['s1','link1'],library:[{id:'lib1',role:'messaging',location:'hub'}],keep:['s1']},'only the ticked file is kept, by the server, on Add');
  assert.equal(t.f.get('sheet').hidden,true);
  assert.ok(t.nodes().some(n=>n.textContent==='Notes'),'the sources panel names the new source');
  // On a phone the start still runs in its three steps.
  t.f.run("window.matchMedia=()=>({matches:true})");await t.replacing("sDeskBegin()");
  assert.ok(t.byId('files-input'),'phone starts with the single source inventory');
}
// A desk blog another computer drives: read only, with Take over; nobody driving offers
// Take this blog; our own offers Hand over. Each confirms with the desk's version.
async function deskTakeOver(){
  const requests=[];let view=deskView({team:true,driver:{name:'Ana',here:false,since:'2026-10-20T10:00:00Z'},elsewhere:'Ana has been running this blog from another computer since 20 October. It can be read here. Take it over to change it.'});
  const f=fixture((url,options)=>{const data=options?.body?JSON.parse(options.body):null;requests.push({url,data});
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/team-takeover'||url==='/api/team-take'||url==='/api/team-handover'){view={...view,driver:{name:'Me',here:true},elsewhere:null};return {};}
    return {items:[],total:0};});
  f.loadRunner();
  const nodes=()=>descendants(f.get('studio-page')),actions=()=>descendants(f.get('actions')),sheet=()=>descendants(f.get('sheet'));
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  assert.equal(f.get('above').textContent,'Ana · driving on another computer');
  assert.ok(nodes().some(n=>n.textContent===view.elsewhere),'the desk says why it is read only');
  // Nothing on the desk can be changed before it is taken.
  for(const input of nodes().filter(n=>/desk-text/.test(n.className)))assert.equal(input.readOnly,true);
  assert.equal(nodes().find(n=>n.textContent==='Revise the draft').disabled,true);
  assert.ok(nodes().filter(n=>n.textContent==='Write again').every(n=>n.disabled));
  assert.equal(actions().find(n=>n.textContent==='Mark as published').disabled,true);
  const take=actions().find(n=>n.textContent==='Take over');assert.ok(take,'Take over is offered');
  await take.listeners.click();
  assert.ok(sheet().some(n=>n.textContent==='Take over this blog?'));
  assert.ok(sheet().some(n=>n.textContent==='Cancel'));
  await sheet().find(n=>n.textContent==='Confirm').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/team-takeover').data,{id:'desk-blog',expected:'session-v1',confirmed:true});
  assert.equal(f.run('studio.screen'),'desk');
  // Ours now: editable, with Hand over.
  assert.equal(f.get('above').textContent,'On the desk');
  assert.ok(nodes().filter(n=>/desk-text/.test(n.className)).every(n=>n.readOnly===false));
  assert.ok(actions().some(n=>n.textContent==='Hand over'));
  assert.ok(!nodes().some(n=>/desk-driver/.test(n.className)));
  // Nobody running it.
  view={...view,driver:null,elsewhere:'Nobody is running this blog. Take it to carry on with it from this computer.'};
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  assert.equal(f.get('above').textContent,'Nobody is running this blog');
  await actions().find(n=>n.textContent==='Take this blog').listeners.click();
  await sheet().find(n=>n.textContent==='Confirm').listeners.click();
  assert.deepEqual(requests.find(r=>r.url==='/api/team-take').data,{id:'desk-blog',expected:'session-v1',confirmed:true});
  // A workspace with no team shows none of it.
  view=deskView();await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  assert.ok(!actions().some(n=>['Take over','Take this blog','Hand over'].includes(n.textContent)));
  assert.equal(f.get('above').textContent,'On the desk');
}
// A stopped desk start has the ways on a run has: more time, no research, Status with what
// the assistant said, Retry always, and Delete this start.
async function deskStartRecovery(){
  let view;
  const stopped=extra=>startView({working:null,start:{...startView().start,busy:false,status:'failed',problem:'It stopped.',reason:null,said:null,seconds:600,more:null,...extra}});
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-retry'){view=startView();return view;}
    return null;
  });
  const shown=label=>t.nodes().some(n=>n.textContent===label),retried=()=>t.requests.filter(r=>r.url==='/api/desk-retry').at(-1).data;
  const open=async()=>{t.f.run('studio.desk=null');await t.f.run("sRoute('desk','started')");};
  // Out of time: Try again with more time, with where the limit lives.
  view=stopped({step:'outline',reason:'time-limit',problem:'Codex ran out of the time a step may take.',more:1200});await open();
  assert.ok(shown('Try again with more time'));assert.ok(shown('Retry'));assert.ok(shown('Delete this start'));
  assert.ok(!shown('Continue without research'));assert.ok(!shown('Open Status'));
  assert.ok(t.nodes().some(n=>/Try again with more time doubles it to 20 minutes/.test(n.textContent)));
  await t.click('Try again with more time');
  assert.deepEqual(retried(),{id:'started',seconds:1200});
  // The research step stopped: Continue without research, confirmed in a sheet.
  view=stopped({step:'research',reason:'research'});await open();
  assert.ok(shown('Continue without research'));assert.ok(shown('Retry'));assert.ok(!shown('Try again with more time'));
  await t.click('Continue without research');
  assert.ok(t.sheet().some(n=>n.textContent==='Continue without research?'));
  assert.ok(t.sheet().some(n=>n.textContent==='Cancel'));
  await t.sheet().find(n=>n.textContent==='Continue without research'&&n.listeners.click).listeners.click();
  assert.deepEqual(retried(),{id:'started',skip_research:true});
  // An assistant that failed: Open Status and what it said.
  view=stopped({step:'outline',reason:'cli',said:['error: synthetic line'],problem:'Codex stopped before it answered. Check it under Status.'});await open();
  assert.ok(shown('Open Status'));assert.ok(shown('What the assistant said'));assert.ok(shown('error: synthetic line'));assert.ok(shown('Retry'));
  await t.click('Retry');assert.deepEqual(retried(),{id:'started'});
  // Delete this start opens the delete sheet with the desk's version.
  view=stopped({step:'outline'});await open();
  await t.click('Delete this start');
  assert.ok(t.sheet().some(n=>n.textContent==='Delete A synthetic title?'));
  assert.ok(t.sheet().some(n=>n.textContent==='Cancel'));
}
// A desk blog gets its private Google Doc: Make a Google Doc, confirmed in a sheet, then
// Google Doc ↗ and suggestions from Before publishing. A Doc linked to an older run, brought
// to the desk start, offers Open its run.
async function deskGoogleDoc(){
  let view=deskView();
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/desk?id=desk-blog')return view;
    if(url.startsWith('/api/desk?'))return {__http:400,error:'This blog is not on the desk.'};
    if(url==='/api/desk-google-open'){view={...view,google:{url:'https://docs.google.com/document/d/made/edit'},google_suggestions:true,expected:'session-v2'};return {id:'desk-blog',url:view.google.url,transfer:'t1'};}
    if(url==='/api/google-preview')return {status:'already-linked',id:'older-run'};
    if(url==='/api/desk-create')return {__http:400,error:'This blog has a step-by-step run. Open it there.'};
    if(url.startsWith('/api/run?'))return {id:'older-run',title:'An older run',status:'complete',complete:true,next:null,approval:'page',stages:[],expected:'r1',decisions:[],brief:{goal:'G',audience:'A'}};
    return null;
  });
  const actions=()=>descendants(t.f.get('actions'));
  await t.f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  assert.ok(!actions().some(n=>n.textContent==='Google Doc ↗'));
  const make=actions().find(n=>n.textContent==='Make a Google Doc');assert.ok(make,'Make a Google Doc is on the toolbar');assert.equal(make.disabled,false);
  // Before publishing says it can make one too.
  await t.f.run("sDeskFinishOpen(studio.desk,'publish')");
  const panel=()=>t.nodes().find(n=>/(^| )desk-finish( |$)/.test(n.className));
  assert.ok(descendants(panel()).some(n=>n.textContent==='Make a Google Doc'&&n.listeners.click));
  await make.listeners.click();
  assert.ok(t.sheet().some(n=>n.textContent==='A private Google Doc of this draft is made in your Drive. Later desk changes are sent to it as suggestions.'));
  assert.ok(t.sheet().some(n=>n.textContent==='Cancel'));
  await t.sheet().find(n=>n.textContent==='Make the Doc').listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-google-open').data,{id:'desk-blog',expected:'session-v1',confirmed:true});
  assert.equal(t.f.get('sheet').hidden,true);
  // Outgoing review is visible; Share holds every other way out, the linked Doc among them.
  const menu=actions().find(n=>n.tagName==='details'&&/desk-share-menu/.test(n.className));assert.ok(menu,'the linked Doc opens from Share in the toolbar');
  assert.deepEqual(descendants(menu).filter(n=>/menu-item/.test(n.className)).map(n=>n.textContent),['Copy','Download','Open the Google Doc ↗','Bring accepted changes','Mark as published']);
  assert.deepEqual(actions().filter(n=>/\bbutton-filled\b/.test(n.className)).map(n=>n.textContent),['Finishing'],'one filled action in the toolbar');
  assert.ok(actions().some(n=>n.textContent==='Review changes to send'));
  assert.equal(descendants(menu).find(n=>n.textContent==='Open the Google Doc ↗').href,'https://docs.google.com/document/d/made/edit');
  assert.ok(!actions().some(n=>n.textContent==='Make a Google Doc'));
  await t.f.run("sDeskFinishOpen(studio.desk,'publish')");
  assert.ok(descendants(panel()).some(n=>n.textContent==='Check what would be sent'),'suggestions go to the new Doc');
  // A Doc an older run already links: the desk start offers its run.
  await t.replacing("sDeskBegin({have:'draft'})");
  await t.nodes().find(n=>n.textContent==='Google Doc').listeners.click();
  t.type('desk-google','https://docs.google.com/document/d/older/edit');
  await t.submit();
  assert.ok(t.nodes().some(n=>/step-by-step run/.test(n.textContent)));
  await t.click('Open its run');
  assert.equal(t.f.run('studio.screen'),'run');assert.equal(t.f.run('studio.id'),'older-run');
}
// A Google Doc that is already a blog here reopens on the desk from the polishing start, with
// nothing made again; an answer the page cannot read is said on the start, the link kept.
async function deskStartReopensALinkedDoc(){
  const url='https://docs.google.com/document/d/fixture-doc/edit';
  const linked={status:'already-linked',id:'existing',title:'Existing blog',linked_document:url};
  const preview={status:'preview',preview:'b'.repeat(32),expected:'v1',title:'Synthetic Doc',linked_document:url,content:'Original text.',summary:{structure:{paragraphs:1}}};
  for(const response of [linked,{status:'already-linked'},{status:'unrecognized'},{...preview,summary:undefined},{...preview,summary:{}}]){
    let result=response;
    const t=deskStartFixture((asked)=>{
      if(asked==='/api/google-preview')return result;
      if(asked==='/api/desk?id=existing')return deskView({id:'existing',title:'Existing blog'});
      if(asked.startsWith('/api/desk?'))return {__http:400,error:'This blog is not on the desk.'};
      return null;
    });
    await t.replacing("sDeskBegin({have:'draft',source:'google'})");
    t.type('desk-google',url);
    await t.submit();
    if(response!==linked){
      assert.equal(t.f.run('studio.screen'),'desk-start','an unreadable answer stays on the start');
      assert.ok(t.nodes().some(n=>n.className==='problem'&&n.textContent.includes('The Google Doc preview is incomplete')),'the preview check says what is wrong');
      assert.equal(t.byId('desk-google').value,url,'the link is kept');
      assert.equal(t.nodes().some(n=>n.textContent==='This view could not be read'),false);
      result=linked;await t.submit();
    }
    assert.equal(t.f.run('studio.screen'),'desk','an already linked Doc reopens on the desk');assert.equal(t.f.run('studio.id'),'existing');
    assert.equal(t.requests.some(r=>r.url==='/api/desk-create'),false,'nothing is made again');
    assert.equal(t.requests.some(r=>['/api/google-start','/api/upload'].includes(r.url)),false,'nothing is imported again');
  }
}
async function deskViewOnlyGoogleCopy(){
  const original='https://docs.google.com/document/d/view-only/edit',copy='https://docs.google.com/document/d/review-copy/edit';
  const offered={status:'view-only',access:'view-only',account:'author@example.invalid',can_copy:true,copy:'a'.repeat(64),copy_pending:false};
  const preview={status:'preview',preview:'b'.repeat(32),expected:'v1',title:'Review copy',linked_document:copy,content:'Synthetic copied text.',summary:{structure:{paragraphs:1}}};
  for(const mode of ['success','cancel','restricted','lost-reply','read-fails']){
    let attempts=0;
    const t=deskStartFixture((url,data)=>{
      if(url==='/api/google-preview')return data.url===original?{...offered,can_copy:mode!=='restricted'}:mode==='read-fails'?{__http:400,error:'Synthetic capture failure'}:preview;
      if(url==='/api/google-copy'){
        attempts++;
        if(mode==='lost-reply'&&attempts===1)return {__http:400,error:'Google has not confirmed the copy. Choose Check copy.'};
        return {status:'copied',url:copy,account:offered.account};
      }
      if(url==='/api/google-start')return {id:'desk-blog'};
      if(url==='/api/desk-create'||url.startsWith('/api/desk?'))return deskView({google:{url:copy}});
      return null;
    });
    await t.replacing("sDeskBegin({have:'draft',source:'google'})");t.type('desk-google',original);await t.submit();
    assert.ok(t.sheet().some(n=>n.textContent==='View-only Google Doc'));
    assert.ok(t.sheet().some(n=>n.textContent==='Google account: author@example.invalid'));
    assert.equal(attempts,0,'opening the warning creates nothing');
    assert.equal(t.requests.some(r=>r.url==='/api/desk-create'),false);
    if(mode==='cancel'||mode==='restricted'){
      if(mode==='restricted')assert.equal(t.sheet().some(n=>n.textContent==='Create copy in My Drive'),false);
      const resume=t.nodes().find(n=>n.type==='submit');resume.isConnected=true;
      await t.click('Cancel');assert.ok(resume.focused,'Cancel returns focus to the intake action');
      assert.equal(t.byId('desk-google').value,original);assert.equal(attempts,0);continue;
    }
    await t.click('Create copy in My Drive');
    if(mode==='lost-reply'){
      assert.ok(t.sheet().some(n=>/not confirmed/.test(n.textContent)));
      await t.click('Check copy');
    }
    assert.equal(t.byId('desk-google').value,copy,'the confirmed link survives capture failure');
    assert.equal(t.f.run('sBlogIntake().saved.url'),copy,'a restart keeps the copy link');
    assert.equal(t.requests.some(r=>r.url==='/api/desk-create'),false,'copying never starts an assistant');
    if(mode==='read-fails'){
      assert.ok(t.nodes().some(n=>/review copy is in My Drive/.test(n.textContent)));continue;
    }
    assert.ok(t.nodes().some(n=>n.textContent===preview.content));
    assert.ok(t.nodes().some(n=>n.className.includes('google-preview')&&n.focused),'the copied preview gets focus');
    assert.ok(t.nodes().some(n=>n.tagName==='button'&&n.textContent==='Start'));
    await t.submit();
    assert.equal(t.requests.filter(r=>r.url==='/api/google-start').length,1);
    assert.equal(t.requests.filter(r=>r.url==='/api/desk-create').length,1);
    assert.deepEqual(t.requests.find(r=>r.url==='/api/google-copy').data,{copy:offered.copy,confirmed:true});
  }
}
async function deskStartShowsTheSelectedGoogleTab(){
  const url='https://docs.google.com/document/d/fixture-doc?tab=t.focus';
  const preview={status:'preview',preview:'d'.repeat(32),expected:'v1',title:'Synthetic Doc',linked_document:url,content:'Only the selected blog.',summary:{excluded_approval_blocks:2,structure:{paragraphs:1},selected_tab:{id:'t.focus',title:'Blog draft'}}};
  const made=deskView({opening:preview.content,google:{url},google_suggestions:true});
  const t=deskStartFixture(asked=>asked==='/api/google-preview'?preview:asked==='/api/google-start'?{id:'desk-blog'}:asked==='/api/desk-create'||asked.startsWith('/api/desk?')?made:null);
  await t.replacing("sDeskBegin({have:'draft',source:'google'})");
  t.type('desk-google',url);
  await t.submit();
  assert.equal(t.requests.find(r=>r.url==='/api/google-preview').data.url,url);
  assert.equal(t.f.run('studio.screen'),'desk','one press both imports and starts the selected pass');
  assert.equal(t.requests.filter(r=>r.url==='/api/google-start').length,1);
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-create').length,1);
  assert.equal(t.requests.find(r=>r.url==='/api/desk-create').data.first_pass,'copyedit');
  assert.ok(descendants(t.f.get('toasts')).some(n=>n.textContent==='Opened only the tab “Blog draft”. Leading approval fields stay in the original Google Doc.'));
  assert.equal(t.nodes().some(n=>n.textContent==='This view could not be read'),false);
}
// Failed reads keep the link and can be retried; success imports and starts at once.
async function deskStartReadsAGoogleDocAgainAfterAFailure(){
  const url='https://docs.google.com/document/d/fixture-doc/edit';
  const preview={status:'preview',preview:'c'.repeat(32),expected:'v1',title:'Synthetic Doc',linked_document:url,content:'Original text.',summary:{structure:{paragraphs:1}}};
  const answers=[{__http:400,error:'The Doc holds a drawing this reader cannot take.'},{__http:400,error:'The Doc holds a drawing this reader cannot take.'},preview];
  const made=deskView({opening:preview.content});
  const t=deskStartFixture(asked=>asked==='/api/google-preview'?answers.shift():asked==='/api/google-start'?{id:'desk-blog'}:asked==='/api/desk-create'||asked.startsWith('/api/desk?')?made:null);
  await t.replacing("sDeskBegin({have:'draft',source:'google'})");
  t.type('desk-google',url);
  const problem=()=>t.nodes().find(n=>n.className==='problem'&&n.textContent)?.textContent||'';
  await t.submit();
  assert.ok(problem().includes('The Doc holds a drawing this reader cannot take.'),'the failure is said');
  const reads=()=>t.requests.filter(r=>r.url==='/api/google-preview').length;
  assert.equal(reads(),1);
  await t.submit();
  assert.equal(reads(),2,'Read and polish reads again after a failed capture');
  assert.ok(problem().startsWith('Read again, and still: The Doc holds a drawing'),'a second failure is said as a new answer');
  const button=t.nodes().find(n=>n.tagName==='button'&&n.textContent==='Read and polish');
  assert.ok(button&&!button.disabled,'the button is ready again');
  await t.submit();
  assert.equal(reads(),3);
  assert.equal(problem(),'','a read that works clears the problem');
  assert.equal(t.f.run('studio.screen'),'desk');
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-create').length,1);
}
async function deskGoogleStartIsOneActionAndRetrySafe(){
  const url='https://docs.google.com/document/d/fixture-doc?tab=t.focus';
  const preview={status:'preview',preview:'e'.repeat(32),expected:'v1',title:'Synthetic Doc',linked_document:url,content:'A synthetic draft.',summary:{structure:{paragraphs:1}}};
  const waiting=deferred();let failCreate=true;
  const made=deskView();
  const t=deskStartFixture((asked)=>{
    if(asked==='/api/google-preview')return waiting.promise;
    if(asked==='/api/google-start')return {id:'desk-blog'};
    if(asked==='/api/desk-create'){if(failCreate){failCreate=false;return {__http:400,error:'Synthetic interrupted start'};}return made;}
    if(asked.startsWith('/api/desk?'))return made;
    return null;
  });
  await t.replacing("sDeskBegin({have:'draft',source:'google'})");t.type('desk-google',url);
  const first=t.submit();await t.submit();
  assert.equal(t.requests.filter(r=>r.url==='/api/google-preview').length,1,'rapid submits share one capture');
  assert.equal(t.byId('desk-google').disabled,true,'source and options are frozen while starting');
  waiting.resolve(preview);await first;
  assert.equal(t.f.run('studio.screen'),'desk-start');
  const operation=t.requests.find(r=>r.url==='/api/desk-create').data.operation;
  await t.submit();
  assert.equal(t.requests.filter(r=>r.url==='/api/google-preview').length,1,'retry reuses the captured tab');
  assert.equal(t.f.run('studio.screen'),'desk');
  assert.ok(t.requests.filter(r=>r.url==='/api/desk-create').every(r=>r.data.operation===operation),'retry keeps the same idempotency key');
  assert.ok(t.requests.filter(r=>r.url==='/api/google-start').every(r=>r.data.preview===preview.preview),'local import replays the same capture receipt');
  for(const [first,choice,label] of [['copyedit','Check spelling and grammar','Read and polish'],['feedback','Just give feedback','Read and review'],['reshape','Reshape to fit a kind of post','Read and reshape'],['leave','Leave it as it is','Open Google Doc']]){
    const flow=deskStartFixture(asked=>asked==='/api/google-preview'?preview:asked==='/api/google-start'?{id:'desk-blog'}:asked==='/api/desk-create'||asked.startsWith('/api/desk?')?made:null);
    await flow.f.run("sDeskBegin({have:'draft',source:'google'})");
    await flow.click(choice);if(first==='reshape')flow.type('desk-kind','how-to');
    if(first==='copyedit'){const humanize=flow.byId('desk-humanize');humanize.checked=true;humanize.listeners.change();await flow.click('Strong');}
    flow.type('desk-google',url);
    assert.ok(flow.nodes().some(n=>n.tagName==='button'&&n.textContent===label),'the primary action names the chosen pass');
    await flow.submit();
    const created=flow.requests.find(r=>r.url==='/api/desk-create').data;
    assert.equal(created.first_pass,first);if(first==='copyedit')assert.equal(created.humanize,'strong');
    assert.equal(flow.requests.filter(r=>r.url==='/api/google-start').length,1);
    assert.equal(flow.requests.filter(r=>r.url==='/api/desk-create').length,1);
    assert.equal(flow.f.run('studio.screen'),'desk');
  }
}
// The old Polish, paste and Google Doc intake addresses open the polishing start.
async function oldIntakeAddressesOpenTheDeskStart(){
  for(const [screen,source] of [['polish',undefined],['draft','paste'],['google','google']]){
    const t=deskStartFixture();let address='';
    t.f.set('history',{replaceState:(_,__,to)=>{address=to;},pushState:(_,__,to)=>{address=to;}});
    t.f.set('location',{hash:'',pathname:'/',get search(){return address.slice(address.indexOf('?'));}});
    t.f.run("studio.deskStart={have:'topic',title:'Left over'}");
    await t.f.run(`studioNavigate('${screen}')`);
    assert.equal(t.f.run('studio.screen'),'desk-start',screen+' opens the desk start');
    assert.equal(t.f.run('location.search'),'?screen=desk-start',screen+' says the desk start in the address');
    assert.equal(t.f.run('studio.deskStart.have'),'draft',screen+' opens the polishing screen');
    assert.equal(t.f.run('studio.deskStart.title'),'',screen+' is a fresh start');
    if(source)assert.equal(t.f.run('studio.deskStart.source'),source,screen+' brings the draft its way');
    assert.equal(t.f.get('title').textContent,'Polish a draft');
  }
}
// Mark as published on the desk says the draft is kept in the team library, and the toast
// says whether it was.
async function deskPublishKeeps(){
  let view=deskView(),library={id:'kept',revision:1};
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/schedule'){view={...view,publication:data.publication_url,expected:'session-v2'};return {id:'desk-blog',receipts:[],library,...(library.id?{document_library:{state:'kept',document:'d1',revision:1}}:{})};}
    return null;
  });
  const actions=()=>descendants(t.f.get('actions')),toasts=()=>descendants(t.f.get('toasts')).map(n=>n.textContent);
  for(const [kept,said] of [[{id:'kept',revision:1},'Recorded as published. Nothing was posted anywhere. Its draft is kept in the team library. A copy is in the Document Library on this computer.'],[{reason:'it could not be saved here.'},'Recorded as published. Nothing was posted anywhere. Not kept in the team library: it could not be saved here.']]){
    library=kept;view=deskView();t.f.get('toasts').replaceChildren();
    await t.f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
    await actions().find(n=>n.textContent==='Mark as published').listeners.click();
    assert.ok(t.sheet().some(n=>n.textContent==='Record where this blog was published. The current text is the published one. Its draft is kept in the team library, as a reference and an example of its kind of post, and a copy goes to the Document Library on this computer, for any studio. Marking it again updates both. Without a Team Hub, the team library is on this computer only.'),'both places are named, and what team means without a Hub');
    assert.ok(t.sheet().some(n=>n.textContent==='Cancel'));
    t.type('desk-publication','https://example.com/post');
    await t.sheet().find(n=>n.textContent==='Mark as published'&&n.listeners.click).listeners.click();
    assert.deepEqual(t.requests.filter(r=>r.url==='/api/schedule').at(-1).data,{id:'desk-blog',expected:'session-v1',stage:'published',confirm_stage:true,publication_url:'https://example.com/post'});
    assert.ok(toasts().includes(said),toasts().join('|'));
  }
}
// The paste field takes what the server takes, and a library upload ticked "Then edit it on
// the desk" opens the polishing screen with the file's text, without as_blog.
async function deskPasteAndUpload(){
  const t=deskStartFixture((url,data)=>{
    if(url==='/api/upload')return {source:{id:'s1',status:'ready',name:'Uploaded post'},chars:31,receipts:[]};
    if(url.startsWith('/api/source?'))return {id:'s1',excerpt:'# Uploaded post\n\n## One\n\nFile text.',truncated:false,record:{status:'ready'}};
    if(url==='/api/desk-create')return {...deskView({id:'uploaded',title:'Uploaded post'}),first_pass_problem:null};
    if(url.startsWith('/api/desk?'))return deskView({id:'uploaded',title:'Uploaded post'});
    return null;
  });
  await t.replacing("sDeskBegin({have:'draft'})");
  // Image data in a pasted draft is kept beside its text and not counted, so the field says
  // the text limit the server keeps and leaves room for the images.
  const paste=t.byId('desk-manuscript');assert.equal(paste.maxLength,1000000);
  assert.ok(t.nodes().some(n=>n.textContent==='Up to 200,000 characters of text; images in it are not counted. Its headings start the sections, at whatever level it uses.'));
  // The library's upload, ticked to edit it on the desk.
  const html=fs.readFileSync('skills/blog-studio/assets/management/index.html','utf8');
  assert.match(html,/<input id="upload-blog" type="checkbox">Then edit it on the desk<\/label>/);
  assert.doesNotMatch(html,/Start an editable blog from this file/);
  const submit=new Element('button');submit.textContent='Upload and save';t.f.set('submit',submit);
  t.f.get('upload-file').files=[{name:'post.md',size:31,arrayBuffer:async()=>new TextEncoder().encode('# Uploaded post\n\n## One\n\nFile text.').buffer}];
  t.f.get('upload-title').value='Uploaded post';t.f.get('upload-blog').checked=true;
  await t.replacing('saveUpload(submit)');
  const sent=t.requests.find(r=>r.url==='/api/upload').data;
  assert.equal('as_blog' in sent,false,'the upload no longer makes a manuscript-editor blog');
  assert.equal(t.f.run('studio.screen'),'desk-start');
  assert.equal(t.f.run('studio.deskStart.have'),'draft');assert.equal(t.f.run('studio.deskStart.source'),'upload');
  assert.equal(t.f.get('title').textContent,'Polish a draft');
  assert.ok(t.nodes().some(n=>n.id==='desk-uploaded'&&n.checked===true),'the uploaded file is the draft');
  assert.ok(t.nodes().some(n=>/File text\./.test(n.textContent)),'its text is shown');
  await t.submit();
  const made=t.requests.filter(r=>r.url==='/api/desk-create').at(-1).data;
  assert.equal(made.source,'s1');assert.equal(made.title,'Uploaded post');assert.equal(made.first_pass,'copyedit');assert.equal(made.manuscript,undefined);
  assert.equal(t.f.run('studio.screen'),'desk');
  // Unticked, the upload stays in the library only.
  t.f.run("studio.screen='library'");t.f.get('upload-blog').checked=false;t.requests.length=0;
  await t.replacing('saveUpload(submit)');
  assert.equal(t.f.run('studio.screen'),'library');
  // The library's own sheet says so.
  await t.f.run('sLibraryAdd()');
  assert.ok(descendants(t.f.get('sheet')).some(n=>n.textContent==='Summarize and tag it with your analysis CLI, or edit it on the desk.'));
}
// A topic or an outline: What are you writing?, then What do you have?, then Sources and
// settings with research and Length for what was brought. A draft goes to its one screen.
async function deskStartOrder(){
  const t=deskStartFixture(url=>url==='/api/desk-create'||url.startsWith('/api/desk?')?startView():null);
  await t.f.run('sDeskBegin()');
  // The same guided step row as the other studios' starts: a button for each step.
  const steps=()=>t.nodes().find(n=>n.className==='intake-progress intake-guided').children.map(n=>n.children[0].attributes['aria-label']);
  assert.deepEqual(steps(),['Go to Idea and sources','Go to Writing preferences']);
  assert.ok(t.byId('files-input'));assert.equal(t.byId('desk-kind'),undefined);
  assert.equal(t.byId('desk-point').required,true);
  assert.ok(t.nodes().some(n=>n.textContent==='Next · Writing preferences'));
  assert.ok(t.nodes().some(n=>n.tagName==='summary'&&n.textContent==='Add sources'));
  await t.submit();assert.equal(t.f.run('studio.deskStart.step'),0);
  assert.ok(t.nodes().some(n=>n.textContent==='Add a working title and the point to make, or pick an angle.'));
  t.type('desk-title','A synthetic topic');t.type('desk-point','Retries save work.');
  await t.submit();assert.equal(t.f.run('studio.deskStart.step'),1);
  assert.equal(t.byId('files-input'),undefined);assert.ok(t.byId('desk-length'));
  assert.ok(t.nodes().some(n=>n.textContent==='Write draft'));
  assert.deepEqual(t.byId('desk-kind').children.map(n=>n.value),['','how-to'],'post type is optional and retired kinds are excluded');
  await t.submit();assert.equal(t.requests.find(r=>r.url==='/api/desk-create').data.style,'');
  await t.f.run('sDeskBegin()');await t.click('A draft');assert.equal(t.f.get('title').textContent,'Polish a draft');
  assert.equal(t.byId('desk-research-on'),undefined,'polishing does not ask for research');
}
// One name for each thing, and sentences that say what this page does (piece 1's names).
async function oneNameEach(){
  const read=name=>fs.readFileSync('skills/blog-studio/assets/management/'+name,'utf8');
  const app=read('app.js'),runner=read('runner.js'),desk=read('desk.js'),html=read('index.html');
  // Page messages name the page, never "the desk" for the whole of it.
  for(const said of ['Reopen this page’s link','Blog Studio’s page is not answering. Ask Blog Studio in chat to open it again.','This page does not publish your blog.'])assert.ok(app.includes(said),said);
  for(const old of ['desk helper','current desk link','This desk does not publish'])assert.ok(!app.includes(old),old);
  // The first pass, Tools on older runs, kinds of post and voice guides: one name each.
  assert.ok(desk.includes("['copyedit','Check spelling and grammar']"));assert.ok(!desk.includes('Tighten and correct'));assert.ok(!desk.includes('Proofread and tighten'));
  for(const name of ['History','Headline and opening','Feedback without a rewrite','Check facts against sources','New kind of post','Write the guide by hand','Edit this guide','Export this guide','Learn this kind of post','Learn a kind of post from these','All voices and kinds of post','Retire this voice guide','Pause by closing; resume it from Blogs, with Resume interview.'])assert.ok(runner.includes("'"+name+"'")||runner.includes(name),name);
  for(const old of ['Saved manuscript revisions','Improve a title or opening','Review argument and structure',"'Check facts'",'Create a style','Write a style guide','Edit this style guide','Export style guide','Style name','Profile name','Retire this profile','Voices and styles','voices and styles',"'Learn a style'",'Learn a style from these','resume from this article’s tools',"'Every run'",'New work in every studio'])assert.ok(!runner.includes(old),old);
  assert.ok(html.includes('<option value="style-sample">Style sample: to learn a new kind of post from</option>'));
  assert.ok(!html.includes('Example of a kind of writing (style sample)'));
  // Settings: the default voice says where it is used, and documents are a sentence.
  const f=fixture(()=>({}));f.loadRunner();voicesOn(f);
  const nodes=()=>descendants(f.get('studio-page')),text=()=>nodes().map(e=>e.textContent);
  const defaults={engine:'codex',seconds:600,research:{documents:true,sites:true,web:false},tone:'Clear',author:''};f.set('defaults',defaults);
  f.run("studio.settings={defaults,workspace:'/synthetic',shared_before:{},review_level:'balanced',research_sites:['https://a.example'],voices:[{id:'v1',name:'Avery'}]};studio.team={};studio.brand=null;studio.screen='settings';sSettings()");
  assert.ok(text().some(t=>/^Used for Interview me and for blogs written step by step in chat\. A blog on the writing desk is written with its tone\./.test(t)),text().join('|'));
  assert.ok(text().includes('Your documents are always read. Choose what else research may use.'));
  assert.equal(nodes().find(e=>e.id==='settings-research-documents'),undefined,'no tick for what is always read');
  assert.ok(nodes().find(e=>e.id==='settings-research-sites').checked);
  // Home: a stopped desk start opens; it is not reviewed.
  f.set('stopped',[{id:'stopped',title:'A stopped start',flow:'desk',status:'failed',complete:false,stages:[]}]);
  f.run("studio.listing=stopped;studio.ordinary=[];studio.screen='home';sHome()");
  const actions=descendants(f.get('actions')).map(e=>e.textContent);
  assert.ok(actions.includes('Open A stopped start'),actions.join('|'));assert.ok(!actions.includes('Review A stopped start'));
  // The Sources panel says research was read, with how many sources it drew on.
  f.set('researched',deskView({research:{sources:3}}));f.run("studio.screen='desk';studio.desk={id:'desk-blog',view:researched,session:'s',reading:'full',pending:{}};sDeskRender(studio.desk)");
  assert.ok(text().includes('Research was read for this draft: 3 sources.'),text().join('|'));
  assert.ok(!text().some(t=>/No sources were given/.test(t)));
  // A desk blog's details say it is on the desk, with no requested stop and no chat.
  f.set('result',{location:'local',expected:'e1',record:{editorial:{}},sources:[],assets:{},history:[],view:{stage:'draft',stop_point:'review',stop_reached:false,on_desk:true,blocker:'',reviews:[],preview:{kind:'draft',text:'# A desk blog',truncated:false},next_action:{label:'Review draft in chat',command:'Use Blog Studio.'},google:null,google_observation:''}});
  f.run("articleContent({id:'desk-blog'},result,null)");
  const shown=descendants(f.get('detail-content')).map(e=>e.textContent);
  assert.ok(shown.includes('On the desk'),shown.join('|'));assert.ok(shown.includes('Open on the desk'));
  assert.ok(!shown.some(t=>/Requested stop|Continue in chat|in chat/.test(t)),shown.join('|'));
  assert.ok(!shown.includes('Open writing run'));
}
// A desk start that stopped on another computer: the progress screen says who drives it and
// offers Take over, posting the desk's version; once taken, Retry is on.
// Reader aids and AI search: the GEO additions on request (an FAQ placed and chosen question by
// question, key takeaways, alt text said to be from the post, search questions as advice),
// Include a GEO review on New blog and on the desk, and Run GEO review in Before publishing.
async function deskGeoAdditions(){
  let view=deskView({sections:[...deskView().sections,{id:'dddddddd',heading:'Next steps',brief:'',text:'Try it today.'}],geo_review:{include:false,status:'none'}}),job=0;
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-finish'){view={...view,working:{id:'g'+(++job),kind:'finish-'+data.tool,status:'queued',busy:true,part:'finishing',action:data.tool},geo_review:data.tool==='geo'?{...view.geo_review,status:'working'}:view.geo_review};return view;}
    if(url==='/api/desk-apply'){view={...view,revision:view.revision+1,finished:{applied:1,left:[]}};return view;}
    if(url==='/api/desk-skip'){view={...view,finished:{skipped:1}};return view;}
    if(url==='/api/desk-geo-option'){view={...view,geo_review:{...view.geo_review,include:data.include}};return view;}
    if(url==='/api/desk-create')return {...deskView({id:'made'}),first_pass_problem:null};
    return null;
  });
  const {f,requests,nodes,sheet}=t;
  const panel=()=>nodes().find(n=>/(^| )desk-finish( |$)/.test(n.className));
  const inPanel=label=>descendants(panel()).find(n=>n.textContent===label&&n.listeners.click);
  const byId=id=>descendants(panel()).find(n=>n.id===id);
  const item=id=>descendants(panel()).find(n=>n.dataset?.item===id);
  const last=url=>requests.filter(r=>r.url===url).at(-1)?.data;
  const show=async next=>{view=next;f.set('next',next);await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');};
  f.run("navigator={clipboard:{writeText:async value=>{window.copied=value;}}}");
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  await f.run("sDeskFinishOpen(studio.desk)");
  // 1. The Reader aids and AI search group lists every addition, with this post's GEO choice after them.
  const list=descendants(panel()).filter(n=>n.className==='pick-card'||n.className==='desk-tool-group'||/desk-geo-choice/.test(n.className)).map(n=>n.className==='pick-card'?n.textContent:n.className==='desk-tool-group'?'#'+n.textContent:'[choice]');
  const at=list.indexOf('#Reader aids and AI search');
  assert.deepEqual(list.slice(at,at+10),['#Reader aids and AI search','GEO: retrieval readiness','FAQ','Key takeaways','Comparison table','Quotes from sources','Definition-style opening','Image alt text','Likely search questions','[choice]']);
  const choice=byId('desk-geo-include');assert.equal(choice.checked,false,'off unless chosen');
  assert.match(descendants(panel()).find(n=>n.id==='desk-geo-include-hint').textContent,/one GEO review runs as part of this post’s work.* Turned on, it runs now\.$/);
  assert.equal(f.run("deskGeoDue({due:'ran',include:false})"),'This post’s GEO review has already run, so turning this on runs nothing more.');
  assert.equal(f.run("deskGeoDue({due:'draft',include:true})"),'It runs once the full draft is written.');
  choice.checked=true;choice.listeners.change();for(let i=0;i<10;i++)await new Promise(done=>setImmediate(done));
  assert.deepEqual(last('/api/desk-geo-option'),{id:'desk-blog',include:true});
  assert.equal(f.run('studio.desk.view.geo_review.include'),true);
  // 2. FAQ: 3 to 6 questions, then each one ticked, edited or dropped, placed, and added.
  await inPanel('FAQ').listeners.click();
  await inPanel('4').listeners.click();await inPanel('Write the FAQ').listeners.click();
  assert.deepEqual(last('/api/desk-finish'),{id:'desk-blog',seen:1,tool:'faq',count:4});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Writing questions a reader would ask next…'));
  const questions=[{question:'Why parse once?',answer:'It saves time.'},{question:'What does it read?',answer:'Files.'},{question:'Is it fast?',answer:'Yes, in the post’s test.'}];
  await show({...view,working:null,finishing:{faq:finishSet('faq',[{part:'new',insert:true,heading:'Frequently asked questions',before:'',after:'x',at:'dddddddd',cta:'dddddddd',questions,note:'Each answer comes only from the post and its sources; a question they do not answer was left out.'}],{count:4})}});
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='A new section: “Frequently asked questions”'));
  assert.equal(descendants(panel()).find(n=>n.attributes?.['aria-label']==='Questions').children.find(n=>n.attributes?.['aria-pressed']==='true').textContent,'4','the count the set was made with');
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='All 3 questions go in.'));
  const place=byId('desk-faq-place-p1');
  assert.deepEqual(place.children.map(o=>[o.value,o.textContent]),[['aaaaaaaa','After the opening'],['bbbbbbbb','After “First part”'],['cccccccc','After “Second part”'],['dddddddd','After “Third part”'],['end','At the end, after “Next steps”']]);
  assert.equal(place.value,'dddddddd','before the closing call to action by default');
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='Suggested: before “Next steps”, the closing call to action.'));
  // The preview is what goes in; untick the second, edit the third's answer, move it.
  const tick=byId('desk-faq-p1-1-on');tick.checked=false;tick.listeners.change();
  const answer=byId('desk-faq-p1-2-answer');answer.value='Yes, as the post measures it.';answer.listeners.input();
  place.value='end';place.listeners.change();
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='2 of 3 questions ticked.'));
  const preview=descendants(item('p1')).find(n=>n.className==='desk-section-preview');
  assert.deepEqual(descendants(preview).filter(n=>n.tagName==='strong').map(n=>n.textContent),['Why parse once?','Is it fast?'],'the preview reads as the post will, bold questions with no marks');
  assert.ok(descendants(preview).some(n=>n.textContent==='Yes, as the post measures it.'),'the preview follows each edit');
  assert.ok(!descendants(preview).some(n=>/\*\*/.test(n.textContent)),'no Markdown marks in the preview');
  assert.ok(inPanel('Add all (3)'));
  await inPanel('Add the ticked (2)').listeners.click();
  assert.deepEqual(last('/api/desk-apply'),{id:'desk-blog',seen:1,job:view.finishing.faq.job,items:[{id:'p1',after:'**Why parse once?**\n\nIt saves time.\n\n**Is it fast?**\n\nYes, as the post measures it.',at:'end'}]});
  assert.ok(descendants(f.get('toasts')).some(n=>n.textContent==='Added “Frequently asked questions” as a new section. To take it out, remove it under Outline in the parts list.'));
  assert.ok(descendants(panel()).some(n=>n.focused),'focus stays in Finishing after Add');
  // A post that already has an FAQ: its new form, with no place to pick and nothing added twice.
  await show({...view,finishing:{faq:finishSet('faq',[{part:'bbbbbbbb',whole:true,before:'**Old?**\n\nOld.',after:'**New?**\n\nNew.',questions:[{question:'New?',answer:'New.'}]}])}});
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='This post already has this section, so this proposes its new form rather than a second one.'));
  assert.ok(!byId('desk-faq-place-p1'));
  await inPanel('Use all (1)').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1',after:'**New?**\n\nNew.'}]);
  // The post changed since: out of date, with only Skip.
  await show({...view,finishing:{faq:finishSet('faq',[{part:'new',insert:true,heading:'Frequently asked questions',before:'',after:'stale',at:'end',questions,present:false}])}});
  assert.ok(descendants(item('p1')).some(n=>n.textContent==='The post changed since this was suggested, so it no longer fits. Run it again for the latest.'));
  assert.ok(!inPanel('Add all (3)'));await inPanel('Skip').listeners.click();
  assert.deepEqual(last('/api/desk-skip'),{id:'desk-blog',job:view.finishing.faq.job,items:['p1']});
  // 3. Key takeaways: after the opening by default.
  await inPanel('All tools').listeners.click();await inPanel('Key takeaways').listeners.click();
  await show({...view,finishing:{takeaways:finishSet('takeaways',[{part:'new',insert:true,heading:'Key takeaways',before:'',after:'x',at:'aaaaaaaa',points:[{point:'Parse once.'},{point:'Keep it simple.'}]}])}});
  assert.equal(byId('desk-takeaways-place-p1').value,'aaaaaaaa');
  await inPanel('Add all (2)').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1',after:'- Parse once.\n- Keep it simple.',at:'aaaaaaaa'}]);
  // 4. Alt text says plainly it is from what the post says, and is applied like any proposal.
  await inPanel('All tools').listeners.click();await inPanel('Image alt text').listeners.click();
  assert.ok(descendants(panel()).some(n=>/Blog Studio cannot see the images themselves/.test(n.textContent)));
  await show({...view,finishing:{alt:finishSet('alt',[{part:'aaaaaaaa',before:'![](https://x.test/a.png)',after:'![A chart](https://x.test/a.png)',alt:true,note:'Written from what the post says about this image: its caption, the text around it and its file name. Blog Studio cannot see the image itself, so check this describes it.'}],{unknown:1})}});
  assert.ok(descendants(panel()).some(n=>/1 image the post says nothing about: describe it yourself/.test(n.textContent)));
  assert.ok(descendants(item('p1')).some(n=>/cannot see the image itself/.test(n.textContent)));
  await descendants(item('p1')).find(n=>n.textContent==='Apply').listeners.click();
  assert.deepEqual(last('/api/desk-apply').items,[{id:'p1'}]);
  // 5. Likely search questions: advice listed with Copy, nothing to apply.
  await inPanel('All tools').listeners.click();await inPanel('Likely search questions').listeners.click();
  await show({...view,finishing:{queries:finishSet('queries',[],{queries:['How do parsers read files?','Why parse once?']})}});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Advice for you: these are not added to the post. Use them to check the post answers each one plainly.'));
  assert.ok(!descendants(panel()).some(n=>/^Apply/.test(n.textContent)));
  await inPanel('Copy the questions').listeners.click();assert.equal(f.run('window.copied'),'How do parsers read files?\nWhy parse once?');
  await inPanel('All tools').listeners.click();
  assert.ok(descendants(panel()).some(n=>n.textContent==='2 questions listed.'),'the tool list counts them');
  // 6. Before publishing: the GEO review's state beside the pre-publish check, and Run GEO review.
  await inPanel('Before publishing').listeners.click();
  const cards=descendants(panel()).filter(n=>n.className==='card-title').map(n=>n.textContent);
  assert.deepEqual(cards.slice(0,3),['Pre-publish check','GEO review','Repurpose']);
  assert.ok(descendants(panel()).some(n=>n.textContent==='No GEO review for this post yet.'));
  await inPanel('Run GEO review').listeners.click();
  assert.deepEqual(last('/api/desk-finish'),{id:'desk-blog',seen:view.revision,tool:'geo'});
  assert.equal(f.run('studio.desk.finish.tool'),'geo','it opens the GEO review to follow it');
  await f.run("sDeskFinishTool(studio.desk,'publish')");
  assert.ok(descendants(panel()).some(n=>n.textContent==='Under way: the GEO review is reading the post.'));
  await show({...view,working:null,geo_review:{include:true,status:'waiting',waiting:'draft'}});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Waiting: it runs once the full draft is written.'));
  await show({...view,geo_review:{include:true,status:'not-run',why:'conversation',due:'conversation'}});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Not run yet: this post’s work belongs to the conversation, so its GEO review does not run by itself here. Run GEO review to run it now.'));
  await show({...view,geo_review:{include:true,status:'none',due:'ran'}});
  assert.ok(descendants(panel()).some(n=>n.textContent==='No GEO review on this computer yet. This post’s one review already ran, so it does not run again by itself.'));
  await show({...view,geo_review:{include:true,status:'done',open:2}});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Done: 2 proposals wait in GEO: retrieval readiness.'));
  await show({...view,geo_review:{include:true,status:'stale',open:0}});
  assert.ok(descendants(panel()).some(n=>n.textContent==='Out of date: the post changed since the GEO review ran. Run it again for the latest.'));
  const requested=requests.filter(r=>r.url==='/api/desk-finish').length;
  assert.equal(requested,2,'an out-of-date review only offers to run again');
  await inPanel('Run GEO review again').listeners.click();
  assert.equal(last('/api/desk-finish').tool,'geo');
  // 7. New blog: Include a GEO review, off by default, sent only when ticked.
  await f.run("sDeskBegin({have:'draft'})");
  const box=nodes().find(n=>n.id==='desk-geo-review');assert.equal(box.checked,false);
  t.type('desk-manuscript','# A synthetic draft\n\n## One\n\nSome text.');
  box.checked=true;box.listeners.change();
  await t.click('Leave it as it is');await t.submit();
  assert.equal(requests.filter(r=>r.url==='/api/desk-create').at(-1).data.geo_review,true);
  await f.run("sDeskBegin({have:'draft'})");t.type('desk-manuscript','# Another\n\n## One\n\nText.');
  await t.click('Leave it as it is');await t.submit();
  assert.ok(!('geo_review' in requests.filter(r=>r.url==='/api/desk-create').at(-1).data),'off is not sent');
  await f.run("sDeskBegin({have:'topic'})");f.run('studio.deskStart.step=1');await f.run('sDeskStart()');
  assert.ok(nodes().some(n=>n.id==='desk-geo-review'),'a new start offers it too');
}
// Repurpose's SEO meta description: counted in characters, refused over 155, kept with the
// post (never a new blog), copied, and said to be out of date once the post changes.
async function deskMetaDescription(){
  let view=deskView();const meta='A synthetic description of how the parser reads files.';
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/tool-action')return {id:'m'.repeat(32),kind:'repurpose',status:'ready',metadata:{article:'desk-blog',format:'meta',words:null},result:{content:meta,notes:''}};
    if(url==='/api/desk-meta'){view={...view,meta_description:{text:data.content.trim(),characters:Array.from(data.content.trim()).length,limit:155,saved_at:'x',out_of_date:false}};return view;}
    return null;
  });
  const {f,requests,nodes}=t;
  const panel=()=>nodes().find(n=>/(^| )desk-finish( |$)/.test(n.className));
  const inPanel=label=>descendants(panel()).find(n=>n.textContent===label&&n.listeners.click);
  const byId=id=>descendants(panel()).find(n=>n.id===id);
  const last=url=>requests.filter(r=>r.url===url).at(-1)?.data;
  f.run("navigator={clipboard:{writeText:async value=>{window.copied=value;}}}");
  await f.run("sRoute('desk','desk-blog').then(()=>sDeskChoose(studio.desk,'full'))");
  await f.run("sDeskFinishOpen(studio.desk,'publish')");
  const format=byId('desk-copy-format');
  assert.ok(format.children.some(o=>o.value==='meta'&&o.textContent==='SEO meta description'),'the format is listed');
  format.value='meta';await format.listeners.change();
  assert.equal(f.get('desk-copy-format').focused,true,'focus stays on the format after the card is drawn again');
  assert.ok(!byId('desk-copy-words'),'the word target does not apply');assert.ok(!byId('desk-copy-url'));
  assert.ok(descendants(panel()).some(n=>n.textContent==='One line of up to 155 characters, from the post’s own claims. It is kept with this post.'));
  await inPanel('Write a meta description').listeners.click();
  const made=last('/api/tool-action');assert.equal(made.kind,'repurpose');assert.equal(made.format,'meta');
  assert.equal(byId('desk-meta').value,meta);
  assert.ok(!inPanel('Make it a new blog'),'a meta description never becomes a new blog');
  assert.ok(descendants(panel()).some(n=>n.textContent===Array.from(meta).length+' of 155 characters'));
  // Over the limit: said plainly, and Keep waits until it is short enough.
  const box=byId('desk-meta');box.value='x'.repeat(170);box.listeners.input();
  assert.ok(descendants(panel()).some(n=>n.textContent==='170 characters: 15 over the 155 a meta description takes. Shorten it to keep it.'));
  assert.equal(inPanel('Keep with this post').disabled,true);
  box.value=meta+' ';box.listeners.input();assert.equal(inPanel('Keep with this post').disabled,false);
  await inPanel('Copy').listeners.click();assert.equal(f.run('window.copied'),meta);
  await inPanel('Keep with this post').listeners.click();
  assert.deepEqual(last('/api/desk-meta'),{id:'desk-blog',job:'m'.repeat(32),content:meta+' '});
  assert.ok(descendants(panel()).some(n=>n.textContent===meta),'the kept description is shown with the post');
  assert.ok(descendants(panel()).some(n=>n.textContent===Array.from(meta).length+' of 155 characters · kept with this post'));
  assert.ok(!descendants(panel()).some(n=>/may be out of date/.test(n.textContent)));
  await inPanel('Copy the description').listeners.click();assert.equal(f.run('window.copied'),meta);
  // The post changes afterwards: the description may be out of date.
  f.set('next',{...view,meta_description:{...view.meta_description,out_of_date:true}});await f.run('studio.desk.view=next;sDeskPanelShow(studio.desk)');
  assert.ok(descendants(panel()).some(n=>n.textContent==='The post changed after this description was written, so it may be out of date.'));
}
async function deskStartTakeOver(){
  const elsewhere='Ana has been running this blog from another computer since 20 October. It can be read here. Take it over to change it.';
  const stopped=extra=>startView({working:null,start:{...startView().start,busy:false,status:'failed',problem:'This step stopped. Choose Retry to start it again.',reason:'research',said:null,seconds:600,more:null},...extra});
  let view=stopped({team:true,driver:{name:'Ana',here:false,since:'2026-10-20T10:00:00Z'},elsewhere});
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/team-takeover'||url==='/api/team-take'){view=stopped({team:true,driver:{name:'Me',here:true},elsewhere:null});return {};}
    if(url==='/api/desk-retry'){view=startView({team:true,driver:{name:'Me',here:true},elsewhere:null});return view;}
    return null;
  });
  const actions=()=>descendants(t.f.get('actions')),button=label=>[...t.nodes(),...actions()].find(n=>n.textContent===label&&n.listeners.click);
  await t.f.run("sRoute('desk','started')");
  assert.equal(t.f.get('above').textContent,'Ana · driving on another computer');
  assert.ok(t.nodes().some(n=>n.textContent===elsewhere),'the progress screen says why nothing can be changed');
  for(const label of ['Retry','Continue without research','Delete this start'])assert.equal(button(label).disabled,true,label);
  const take=actions().find(n=>n.textContent==='Take over');assert.ok(take,'Take over is on the progress screen');assert.equal(take.disabled,false);
  await take.listeners.click();
  assert.ok(t.sheet().some(n=>n.textContent==='Take over this blog?'));
  await t.sheet().find(n=>n.textContent==='Confirm').listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/team-takeover').data,{id:'started',expected:'session-v1',confirmed:true});
  assert.equal(t.f.run('studio.screen'),'desk');
  assert.ok(!t.nodes().some(n=>n.textContent===elsewhere));
  assert.ok(actions().some(n=>n.textContent==='Hand over'));
  assert.equal(button('Retry').disabled,false);
  await t.click('Retry');assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-retry').at(-1).data,{id:'started'});
  // Nobody running it: Take this blog, on the progress screen too.
  view=stopped({team:true,driver:null,elsewhere:'Nobody is running this blog. Take it to carry on with it from this computer.'});t.f.run('studio.desk=null');
  await t.f.run("sRoute('desk','started')");
  assert.equal(t.f.get('above').textContent,'Nobody is running this blog');
  await actions().find(n=>n.textContent==='Take this blog').listeners.click();
  await t.sheet().find(n=>n.textContent==='Confirm').listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/team-take').data,{id:'started',expected:'session-v1',confirmed:true});
}

async function unfinishedMigration(){
  const found={id:'synthetic',title:'Synthetic saved blog',status:'paused',next:'draft',approval:'page',expected:'saved-run-v1',enabled:false,directory:'/synthetic/articles/synthetic',content:'',seconds:600,engine:'codex',mode:'write',decisions:[],brief:{goal:'Explain a fixture',audience:'Authors'},stages:[{stage:'outline',label:'Outline',path:'OUTLINE.md',status:'approved',accepted_by:'person',notes:''},{stage:'draft',label:'Draft',path:'DRAFT.md',status:'draft',notes:''},{stage:'review',label:'Review',path:'derived/blog-review.md',status:'pending',notes:''}],complete:false,on_desk:false,team:false};
  const preview={id:'synthetic',eligible:true,expected:'opaque-migration-value',blockers:[],retained:['Original records and real approvals','Source pins and Google baselines'],held:'Unfinished checks remain incomplete. No work is started.',notice:'Your saved flow remains available.'};
  const response=deferred(),cancelled=deskStartFixture(url=>url.startsWith('/api/desk-migration-preview?')?response.promise:null);
  cancelled.f.set('found',found);const pending=cancelled.f.run('sMigrationPreview(found)');
  await cancelled.sheet().find(n=>n.textContent==='Cancel').listeners.click();
  cancelled.f.run("sOpenSheet('Another choice',sNode('p','','Keep this choice open.'))");
  response.resolve(preview);await pending;
  assert.ok(cancelled.sheet().some(n=>n.textContent==='Another choice'),'a cancelled delayed preview cannot replace another sheet');
  let eligible=true,changed=false;
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk-migration-preview?'))return {...preview,eligible,blockers:eligible?[]:['There is no usable manuscript or supported outline yet.']};
    if(url==='/api/desk-migrate'){if(changed)return {__http:409,error:'This blog or its inputs changed. Preview again.'};return {id:data.id,execution:'conversation',draft:{}};}
    if(url.startsWith('/api/desk?'))return deskView({id:'synthetic',execution:'conversation',run:true,unfinished_migration:true});
    if(url.startsWith('/api/desk-images?'))return {id:'synthetic',images:[]};
    return null;
  });
  // The saved run is a saved record now: Open on the desk is its one action, through the preview.
  const record=(outcome,extra={})=>({...extra,id:'synthetic',title:'Synthetic saved blog',status:outcome,sentence:'Saved by the earlier flow.',saved_record:{outcome,why:'Its saved outline or draft can be opened on the writing desk.',files:[],next:null,start:null,retained:[],held:''}});
  t.f.set('found',record('migrates'));t.f.run("studio.screen='run';studio.id='synthetic';sSavedRecord(found)");
  await t.click('Open on the desk');
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-migrate').length,0,'preview starts no migration');
  assert.ok(t.sheet().some(n=>n.textContent==='Original records and real approvals'));
  assert.ok(!t.sheet().some(n=>n.textContent.includes(preview.expected)),'machine token is hidden');
  assert.equal(t.sheet().filter(n=>n.className.split(' ').includes('button-filled')).length,1);
  await t.click('Cancel');assert.equal(t.f.get('sheet').hidden,true);
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-migrate').length,0,'Cancel changes nothing');
  eligible=false;await t.click('Open on the desk');
  assert.ok(t.sheet().some(n=>n.textContent.includes('no usable manuscript')));
  assert.ok(!t.sheet().some(n=>n.textContent==='Open on the desk'&&n.tagName==='button'));
  await t.click('Cancel');eligible=true;changed=true;
  await t.click('Open on the desk');
  await t.sheet().find(n=>n.textContent==='Open on the desk'&&n.tagName==='button').listeners.click();
  assert.ok(t.sheet().some(n=>n.textContent.includes('inputs changed')));
  assert.equal(t.f.run('studio.screen'),'run');
  await t.click('Cancel');changed=false;
  await t.click('Open on the desk');
  await t.sheet().find(n=>n.textContent==='Open on the desk'&&n.tagName==='button').listeners.click();
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-migrate').at(-1).data,{id:'synthetic',expected:preview.expected});
  assert.equal(t.f.run('studio.screen'),'desk');
  assert.equal(t.f.get('sheet').hidden,true);
  t.f.set('migrated',{...found,on_desk:true,unfinished_migration:true,next:null});
  t.f.run('sRunOnDesk(migrated)');
  assert.ok(t.nodes().some(n=>n.textContent.includes('Unfinished steps remain incomplete')));
  assert.ok(!t.nodes().some(n=>n.textContent.includes('It was finished here')));
  assert.ok(!t.nodes().some(n=>n.textContent.includes('its last step stopped')),'a run that never stopped says nothing about a stop');
  t.f.set('migrated',{...found,on_desk:true,unfinished_migration:true,next:null,error:'Synthetic failure.'});
  t.f.run('sRunOnDesk(migrated)');
  assert.ok(t.nodes().some(n=>n.textContent==='Before it was opened on the desk, its last step stopped: Synthetic failure.'),'a saved failure stays in the run’s history');
  // Finished ideas or an outline have no draft, so no finished Open on the desk: their saved
  // record moves them through the previewed migration. A finished blog with a draft keeps its
  // own action, in its Done card.
  const offered=()=>descendants(t.f.get('actions')).some(n=>n.textContent==='Open on the desk');
  t.f.set('ideas',{...found,mode:'ideas',complete:true,desk_open:false,next:null,status:'complete',stages:found.stages.map(row=>({...row,status:'approved'}))});
  t.f.set('ideas',record('migrates',{mode:'ideas',complete:true}));t.f.run('sSavedRecord(ideas)');
  assert.ok(offered(),'finished ideas are offered Open on the desk');
  t.f.set('done',{...found,mode:'write',complete:true,desk_open:true,next:null,status:'complete',stages:found.stages.map(row=>({...row,status:'approved'}))});
  t.f.set('done',record('finished',{...t.f.run('done')}));t.f.run('sSavedRecord(done)');
  assert.ok(!offered(),'a finished blog with a draft keeps its own Open on the desk');
  assert.ok(t.nodes().some(n=>n.tagName==='button'&&n.textContent==='Open on the desk'),'in its Done card');
}

async function savedReadOnlyRecord(){
  const record=(next,start)=>({id:'unreadable',title:'Synthetic saved blog',status:'read-only',sentence:'This blog was saved by the earlier step-by-step flow, and it can be neither continued nor opened on the desk. Its saved files are kept as they are.',saved_record:{why:'Its saved run record cannot be read.',files:['DRAFT.md','OUTLINE.md'],next,start}});
  let shown=record('copy',{title:'Synthetic saved blog',point:'Explain a fixture',audience:'Authors'});
  const t=deskStartFixture(url=>{
    if(url.startsWith('/api/run?'))return shown;
    if(url.startsWith('/api/saved-file?'))return new URLSearchParams(url.split('?')[1]).get('name')==='DRAFT.md'?{id:'unreadable',name:'DRAFT.md',text:'# Saved draft\n\nSaved words.',truncated:false}:{__http:400,error:'Choose a saved file this blog holds.'};
    return null;
  });
  // A gate address for it opens the record too: there is no gate to read.
  await t.f.run("sRoute('gate','unreadable','draft')");
  assert.equal(t.f.run('studio.screen'),'run');
  const actions=descendants(t.f.get('actions'));
  assert.equal(actions.filter(n=>n.tagName==='button'&&n.className.split(' ').includes('button-filled')).length,1,'one main action');
  assert.ok(actions.some(n=>n.textContent==='Start new work from this'));
  assert.ok(t.nodes().some(n=>n.textContent==='Read-only: it is not continued and not opened on the desk'),'the record says it is read-only in words');
  assert.ok(t.nodes().some(n=>n.textContent==='Its saved run record cannot be read.'),'it says why');
  for(const gone of ['Resume','Try again','Continue','Open on the desk','Review Draft'])assert.ok(!t.nodes().concat(actions).some(n=>n.tagName==='button'&&n.textContent===gone),gone+' is not offered');
  await t.click('Read the saved draft');
  assert.ok(t.nodes().some(n=>n.textContent==='Saved words.'),'a saved file is read in place');
  await t.click('Read the saved outline');
  assert.ok(t.nodes().some(n=>n.textContent==='Choose a saved file this blog holds.'),'a file it cannot read is said');
  assert.ok(!t.requests.some(r=>r.data),'the record writes nothing');
  await descendants(t.f.get('actions')).find(n=>n.textContent==='Start new work from this').listeners.click();
  assert.equal(t.f.run('studio.screen'),'desk-start');
  assert.deepEqual(JSON.parse(t.f.run('JSON.stringify([studio.deskStart.title,studio.deskStart.point,studio.deskStart.audience])')),['Synthetic saved blog','Explain a fixture','Authors']);
  assert.ok(!t.requests.some(r=>r.url==='/api/desk-create'),'starting new work makes nothing until the person starts');
  shown={...record('new',null),title:'unreadable',sentence:'This blog’s saved record cannot be read, so it can be neither continued nor opened on the desk. Its saved files are kept as they are.'};
  t.f.run('studio.deskStart=null');await t.f.run("sRoute('run','unreadable')");
  assert.ok(descendants(t.f.get('actions')).some(n=>n.textContent==='Start a new blog'));
  assert.ok(t.nodes().some(n=>n.textContent.startsWith('Its start form cannot be read')));
}

// Every saved blog of the earlier flow is a saved record: one that opens on the desk, one that
// finished, and one that waits, each with one main action and nothing that continues it.
async function savedRecordStates(){
  const files={files:['DRAFT.md'],next:null,start:null};
  const preview={id:'saved',eligible:true,expected:'opaque-migration-value',blockers:[],retained:['Original records and real approvals'],held:'Unfinished checks remain incomplete.',notice:'Nothing was changed.'};
  let shown;
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/run?'))return shown;
    if(url.startsWith('/api/desk-migration-preview?'))return preview;
    if(url==='/api/desk-migrate')return {id:data.id,execution:'conversation',draft:{}};
    if(url.startsWith('/api/desk?'))return deskView({id:'saved',execution:'conversation',run:true,unfinished_migration:true,sections:[],opening:'',kept_notes:'Unstructured saved notes.'});
    if(url.startsWith('/api/desk-images?'))return {id:'saved',images:[]};
    if(url.startsWith('/api/saved-file?'))return {id:'saved',name:'DRAFT.md',text:'Saved words.',truncated:false};
    const task={id:'b'.repeat(32),kind:'repurpose',status:'ready',attempts:1,error:'',metadata:{article:'saved',format:'linkedin',words:150},result:{content:'Synthetic channel copy.',notes:''}};
    if(url.startsWith('/api/tool-job?'))return task;
    if(url==='/api/tool-action'&&data.action==='job-discard')return {...task,status:'cancelled',result:null,discarded_at:'2026-11-26T00:00:00Z'};
    return null;
  });
  const filled=()=>descendants(t.f.get('actions')).concat(t.nodes()).filter(n=>n.tagName==='button'&&n.className.split(' ').includes('button-filled'));
  const nothingContinues=()=>{for(const label of ['Resume','Try again','Continue','Approve','Ask for changes','Continue in the conversation','Run this from here','Continue without research'])assert.ok(!t.nodes().concat(descendants(t.f.get('actions'))).some(n=>n.tagName==='button'&&n.textContent===label),label+' is not offered');};
  const said=words=>assert.ok(t.nodes().some(n=>n.textContent===words),'no '+words);
  // It opens on the desk: Open on the desk previews first, then opens it.
  shown={id:'saved',title:'Synthetic saved blog',status:'migrates',sentence:'Saved by the earlier flow.',saved_record:{...files,outcome:'migrates',why:'Its saved outline or draft can be opened on the writing desk.',retained:preview.retained,held:preview.held}};
  await t.f.run("sRoute('gate','saved','draft')");
  assert.equal(t.f.run('studio.screen'),'run','a gate address opens the record');
  assert.deepEqual(filled().map(n=>n.textContent),['Open on the desk']);
  said('Saved: it continues on the writing desk, not here');said('Original records and real approvals');
  assert.equal(t.nodes().find(n=>n.textContent==='Saved: it continues on the writing desk, not here').parent.attributes.role,'status');
  nothingContinues();
  await t.click('Read the saved draft');said('Saved words.');
  await t.click('Open on the desk');
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-migrate').length,0,'the preview comes first');
  await t.sheet().find(n=>n.textContent==='Open on the desk'&&n.tagName==='button').listeners.click();
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-migrate').at(-1).data,{id:'saved',expected:'opaque-migration-value'});
  assert.equal(t.f.run('studio.screen'),'desk');
  said('Your saved outline notes');said('Unstructured saved notes.');
  // It finished: its Done card holds the finished Open on the desk, the one main action.
  shown={id:'saved',title:'Synthetic saved blog',status:'finished',complete:true,desk_open:true,expected:'run-v1',mode:'write',stages:[{stage:'draft',label:'Draft',status:'approved'}],decisions:[],sentence:'Finished in the earlier flow.',saved_record:{...files,outcome:'finished',why:'This blog already finished.'}};
  t.f.run('studio.desk=null');await t.f.run("sRoute('run','saved')");
  assert.deepEqual(filled().map(n=>n.textContent),['Open on the desk']);
  assert.equal(descendants(t.f.get('actions')).filter(n=>n.tagName==='button').length,0,'its Done card holds the action');
  said('Finished: it is edited on the writing desk from here on');said('Done');
  nothingContinues();
  // A finished team blog keeps Record in team repository, quiet; it is never handed over.
  shown={...shown,team:true,driver:{name:'This computer',here:true}};await t.f.run("sRoute('run','saved')");
  assert.deepEqual(descendants(t.f.get('actions')).filter(n=>n.tagName==='button').map(n=>[n.textContent,n.className.split(' ').includes('button-filled')]),[['Record in team repository',false]]);
  assert.ok(!t.nodes().some(n=>n.textContent==='Hand over'),'a saved blog is never handed over');
  assert.deepEqual(filled().map(n=>n.textContent),['Open on the desk']);
  // Another computer drives it: Take over, which it needs to be opened on the desk here.
  shown={...shown,driver:{name:'Ana',here:false}};await t.f.run("sRoute('run','saved')");
  assert.deepEqual(descendants(t.f.get('actions')).filter(n=>n.tagName==='button').map(n=>n.textContent),['Take over']);
  shown={...shown,driver:{name:'This computer',here:true}};
  // It waits: what clears it is the main action, or new work while nothing here can.
  const waiting=(why,clear,extra={})=>({id:'saved',title:'Synthetic saved blog',status:'wait',expected:'run-v2',team:false,driver:null,sentence:'Waiting.',...extra,saved_record:{...files,outcome:'wait',why,clear,token:clear==='recover'?'bm1.token':null,...(extra.saved||{})}});
  shown=waiting('A step of this blog is under way. Stop it before opening on the desk.','stop');
  await t.f.run("sRoute('run','saved')");
  assert.deepEqual(filled().map(n=>n.textContent),['Stop the step']);
  said('Waiting: it opens on the desk once this is cleared');said('A step of this blog is under way. Stop it before opening on the desk.');
  nothingContinues();
  await t.click('Stop the step');
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/run-stop').at(-1).data,{id:'saved',expected:'run-v2'});
  shown=waiting('Opening this blog on the desk was interrupted.','recover');
  await t.f.run("sRoute('run','saved')");
  await t.click('Finish opening on the desk');
  assert.deepEqual(t.requests.filter(r=>r.url==='/api/desk-migrate').at(-1).data,{id:'saved',expected:'bm1.token'});
  shown=waiting('Another computer drives this blog.','take',{team:true,driver:{name:'Synthetic computer',here:false}});
  await t.f.run("sRoute('run','saved')");
  await t.click('Take over this blog');
  await t.sheet().find(n=>n.textContent==='Confirm').listeners.click();
  assert.deepEqual(t.requests.find(r=>r.url==='/api/team-takeover').data,{id:'saved',expected:'run-v2',confirmed:true});
  // A waiting tool task is named, with the way to where it is finished.
  shown=waiting('A saved job is under way or waiting to land.','job',{saved:{job:{id:'b'.repeat(32),kind:'repurpose',status:'ready'}}});
  await t.f.run("sRoute('run','saved')");
  assert.deepEqual(filled().map(n=>n.textContent),['Open the waiting repurpose task']);
  assert.ok(t.nodes().some(n=>/Its repurpose task is ready, and its result cannot be saved to this blog\. Open it to copy what you want, then discard the result/.test(n.textContent)));
  await t.click('Open the waiting repurpose task');
  assert.ok(t.requests.some(r=>r.url==='/api/tool-job?job='+'b'.repeat(32)),'the task is read from where the blog\u2019s Tools list it');
  // Its result cannot be saved to the saved blog: no save is offered, and Discard, the one way
  // on, says what it lets go of before anything is sent.
  const sheetButtons=()=>t.sheet().filter(n=>n.tagName==='button').map(n=>n.textContent);
  assert.ok(t.sheet().some(n=>/cannot be saved to it\. Copy or download what you want, then discard it/.test(n.textContent)));
  assert.equal(sheetButtons().includes('Save named copy'),false,'a refused save is not offered');
  assert.ok(t.sheet().some(n=>n.textContent==='Discard this result'&&n.className.includes('button-filled')));
  await t.click('Discard this result');
  assert.equal(t.requests.some(r=>r.url==='/api/tool-action'),false,'nothing is discarded before it is confirmed');
  assert.ok(t.sheet().some(n=>/The prepared repurpose text this task made is let go, and nothing is saved from it/.test(n.textContent)));
  assert.ok(t.sheet().some(n=>/This saved blog then opens on the desk or stays read-only/.test(n.textContent)));
  shown={id:'saved',title:'Synthetic saved blog',status:'migrates',sentence:'Saved by the earlier flow.',saved_record:{...files,outcome:'migrates',why:'Its saved outline or draft can be opened on the writing desk.',retained:preview.retained,held:preview.held}};
  await t.click('Discard result');
  assert.deepEqual(t.requests.find(r=>r.url==='/api/tool-action').data,{action:'job-discard',job:'b'.repeat(32)});
  assert.equal(t.f.get('sheet').hidden,true);
  assert.deepEqual(filled().map(n=>n.textContent),['Open on the desk'],'the record is read again: it opens on the desk');
  // Any other ready task, opened from a blog's Tools or a voice, keeps its usual sheet: no Discard.
  for(const task of [{id:'e'.repeat(32),kind:'repurpose',status:'ready',attempts:1,error:'',metadata:{article:'desk-blog',format:'linkedin',words:150},result:{content:'Copy.',notes:''}},{id:'f'.repeat(32),kind:'voice-learn',status:'ready',attempts:1,error:'',metadata:{name:'Avery'},result:{content:'# Voice',notes:''}}]){
    t.f.set('task',task);await t.f.run('sToolJob(task)');
    assert.equal(t.sheet().some(n=>n.tagName==='button'&&/Discard/.test(n.textContent)),false,task.kind+' offers no Discard');
    assert.equal(t.sheet().some(n=>/cannot be saved to it/.test(n.textContent)),false);
    t.f.run('sCloseSheet()');
  }
  shown=waiting('This workspace is connected to an older Team Hub.',null,{saved:{next:'copy',start:{title:'Synthetic saved blog'}}});
  await t.f.run("sRoute('run','saved')");
  assert.deepEqual(filled().map(n=>n.textContent),['Start new work from this']);
  assert.ok(t.nodes().some(n=>n.textContent.startsWith('Nothing on this page clears it')));
  // Lists and Home say each saved record's state in words, and open its record.
  for(const [saved,words] of [['saved','Saved by the earlier flow · Open it to see what becomes of it'],['finished','Finished in the earlier flow'],['unreadable','Saved by the earlier flow · Its records cannot be read']]){
    t.f.set('row',{id:'saved',title:'Synthetic saved blog',status:'saved',saved,complete:saved==='finished',stages:[],error:''});
    assert.equal(t.f.run('sWords(row)'),words);assert.equal(t.f.run('sGoWords(row)'),'Open');assert.equal(t.f.run('sNeeds(row)'),false);
    assert.ok(descendants(t.f.run('sBlogCard(row)')).some(n=>n.tagName==='button'&&n.textContent==='Open'));
  }
  await t.f.run('sReview(row)()');assert.equal(t.f.run('studio.screen'),'run');
}

async function blogReadingAndUnifiedSources(){
  let view=deskView();
  const t=deskStartFixture((url,data)=>{
    if(url.startsWith('/api/desk?'))return view;
    if(url==='/api/desk-save'){view={...view,revision:view.revision+1,sections:view.sections.map(row=>row.id===data.part?{...row,text:data.text}:row)};return view;}
    if(url==='/api/research-sources'&&data.action==='saved')return {items:[{id:'saved-result',revision:'checked-v1',name:'Checked research',purpose:'An earlier synthetic purpose'}]};
    if(url.startsWith('/api/source-preview?'))return {excerpt:'The captured source text.',limitation:'Only the linked tab was captured.',truncated:false};
    if(url==='/api/upload')return {files:[{filename:'Pasted notes.txt',source:{id:'pasted'},state:'ready',chars:40}]};
    return null;
  });
  // The default path exercises reading, not the explicit expert-mode regressions above.
  await t.f.run("sRoute('desk','desk-blog')");
  assert.equal(t.f.run('studio.desk.reading'),'read');
  assert.equal(t.nodes().filter(n=>n.tagName==='textarea').length,0,'reading has no rewrite forms');
  assert.ok(t.nodes().some(n=>n.textContent==='First text here.'),'saved manuscript is readable');
  await t.click('Edit Second part');
  assert.equal(t.nodes().filter(n=>n.dataset.part&&!/parts-item/.test(n.className)).length,1,'only the chosen part is edited');
  const input=t.nodes().find(n=>n.attributes['aria-label']==='Text of Second part');
  input.value='A corrected second part.';input.listeners.input();
  await t.f.run("sDeskChoose(studio.desk,'read')");
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-save').at(-1).data.text,'A corrected second part.');
  assert.ok(t.nodes().some(n=>n.textContent==='A corrected second part.'));
  await t.f.run("sDeskChoose(studio.desk,'edit','aaaaaaaa')");
  await t.f.run('sDeskFinishOpen(studio.desk)');
  assert.ok(t.nodes().some(n=>n.textContent==='Polish the writing'));
  assert.ok(t.nodes().some(n=>n.textContent==='Send and download'));
  await t.f.run('DESK_KIT.finishClose(studio.desk)');
  assert.equal(t.f.run('studio.desk.activePart'),'aaaaaaaa');
  assert.equal(t.nodes().find(n=>n.attributes['aria-label']==='Text of First part').focused,true,'closing tools returns to the edited section');
  // A failed save cannot navigate away or replace the failure with a Saved message.
  t.f.run("const saveApi=api;api=async(route,data)=>{if(route==='desk-save')throw new Error('Synthetic save unavailable');return saveApi(route,data)}");
  const unsaved=t.nodes().find(n=>n.attributes['aria-label']==='Text of First part');unsaved.value='Unsaved words stay here.';unsaved.listeners.input();
  await t.f.run("sDeskChoose(studio.desk,'read')");
  assert.equal(t.f.run('studio.desk.reading'),'edit');
  assert.equal(t.nodes().find(n=>n.attributes['aria-label']==='Text of First part').value,'Unsaved words stay here.');
  assert.ok(t.nodes().some(n=>n.textContent.includes('Synthetic save unavailable')));
  t.f.run('api=saveApi');
  await t.f.run("sDeskChoose(studio.desk,'read')");
  await t.f.run("sDeskToNote(studio.desk,{id:'whole-feedback',part:'title',comment:'Clarify the title.',quote:''})");
  assert.equal(t.f.run('studio.desk.reading'),'full','whole-draft feedback opens its note instead of targeting an absent reading control');
  assert.ok(t.nodes().some(n=>n.tagName==='textarea'&&n.value==='Clarify the title.'));
  await t.f.run("sDeskChoose(studio.desk,'read')");
  await t.f.run("sDeskToNote(studio.desk,{id:'section-feedback',part:'aaaaaaaa',comment:'Give this section an example.',quote:''})");
  assert.equal(t.f.run('studio.desk.reading'),'edit');
  assert.equal(t.f.run('studio.desk.activePart'),'aaaaaaaa');
  assert.equal(t.nodes().filter(n=>n.dataset.part&&!/parts-item/.test(n.className)).length,1);
  assert.ok(t.nodes().some(n=>n.tagName==='textarea'&&n.value==='Give this section an example.'));
  await t.replacing("sDeskBegin({files:[{id:'ref1',filename:'Reference tab',state:'ready',role:'material'}]})");
  assert.equal(t.nodes().filter(n=>n.type==='file'&&n.id==='files-input').length,1);
  await t.nodes().find(n=>n.attributes['aria-label']==='Preview Reference tab').listeners.click();
  assert.ok(t.nodes().some(n=>n.textContent==='The captured source text.'));
  assert.ok(t.nodes().some(n=>n.textContent==='Only the linked tab was captured.'));
  assert.equal(t.requests.filter(r=>r.url==='/api/upload').length,0,'preview reads saved text without recapturing');
  t.f.set('Blob',Blob);t.f.run("studio.deskStart.sourceText='Notes with a literal source value.'");
  await t.click('Add pasted text');
  assert.equal(t.requests.filter(r=>r.url==='/api/upload').length,1);
  assert.equal(t.requests.filter(r=>r.url==='/api/upload')[0].data.analyze,false);
  assert.equal(t.f.run('studio.deskStart.files.length'),2);
  // Saved research is retained as a source in the same inventory, with its pin and
  // explicit purpose recheck, rather than disappearing with the duplicate picker.
  t.f.set('capturedSaved',null);
  t.f.run("studio.deskStart.sourceEditor={value:{sources:[]},source:s=>sNode('li','row',s.name),act:async(action,data)=>{capturedSaved={action,...data};studio.deskStart.sourceEditor.value.sources.push({id:'selected-result',name:'Checked research',status:'ready'});return true}}");
  await t.f.run('sSavedResearchPicker(studio.deskStart,()=>{})');
  await t.sheet().find(n=>n.textContent==='Checked research · An earlier synthetic purpose').listeners.click();
  assert.deepEqual(JSON.parse(t.f.run('JSON.stringify(capturedSaved)')),{action:'capture',kind:'saved',source:'saved-result',revision:'checked-v1'});
  assert.equal(t.f.run('studio.deskStart.researchOn'),true,'a reviewed result is checked for the new purpose');
  t.f.run("sPage(sFilesCard(studio.deskStart,sNode('p'),()=>{},()=>{}))");
  assert.ok(t.nodes().some(n=>n.textContent==='Checked research'),'saved research is in the same visible inventory');
  // Turning off the shared scope overrides inherited legacy settings; defaults cannot
  // silently re-enable public search after the user unticks it.
  t.f.run("studio.deskStart.researchOn=false;studio.deskStart.title='Policy test';studio.deskStart.point='Explain';studio.deskStart.searchWeb=true;studio.deskStart.sourceEditor={value:{sources:[]},choice:()=>({documents:true,sites:[],web:false}),valid:()=>true,spec:()=>({id:'policy',expected:'r1'})}");
  t.f.set('createReply',deskView());t.f.set('capturedPolicyStart',null);t.f.run("const policyStart=studio.deskStart;const originalApi=api;api=async(route,data)=>route==='desk-create'?(capturedPolicyStart=data,createReply):originalApi(route,data)");
  await t.f.run('sDeskGo(studio.deskStart)');
  assert.equal(t.f.run('capturedPolicyStart.research_from'),undefined,'an unticked scope never falls back to old public-web defaults');
  assert.equal(t.f.run('capturedPolicyStart.research_inputs'),undefined);
  t.f.run('policyStart.researchOn=true');await t.f.run('sDeskGo(policyStart)');
  assert.deepEqual(JSON.parse(t.f.run('JSON.stringify(capturedPolicyStart.research_inputs)')),{id:'policy',expected:'r1'});
  assert.equal(t.f.run('capturedPolicyStart.draft_first'),true);
  assert.equal(t.f.run('capturedPolicyStart.one_pass'),true);
  t.f.run("policyStart.researchOrder='first'");await t.f.run('sDeskGo(policyStart)');
  assert.equal(t.f.run('capturedPolicyStart.draft_first'),undefined);
  assert.equal(t.f.run('capturedPolicyStart.one_pass'),undefined);
  assert.equal(t.f.run('capturedPolicyStart.sources.length'),2,'the shared policy uses the existing source inventory once');

}

async function polishVoiceChoice(){
  const made=deskView({id:'voice-blog',review:{humanize:null,voice_guide:{id:'plain',name:'Plain',revision:1}},working:{id:'voice-job',kind:'finish-copyedit',part:'finishing',status:'queued',busy:true}});
  const t=deskStartFixture((url)=>{
    if(url==='/api/voice-guides')return {guides:[{id:'plain',name:'Plain',says:'Plain words.',status:'confirmed'},{id:'retired',name:'Retired',status:'retired'}]};
    if(url==='/api/desk-create'||url.startsWith('/api/desk?'))return made;
    return null;
  });
  await t.replacing("sDeskBegin({have:'draft'})");t.type('desk-manuscript','# Synthetic draft\n\nA paragraph to polish.');
  assert.equal(t.requests.some(r=>r.url==='/api/voice-guides'),false,'disabled voice choice loads no guide');
  const toggle=t.byId('polish-voice');toggle.checked=true;toggle.listeners.change();
  for(let n=0;n<20;n++)await Promise.resolve();
  assert.deepEqual(t.byId('polish-voice-guide').children.map(n=>n.value),['','plain']);
  assert.match(t.byId('desk-manuscript').value,/A paragraph to polish/,'catalog loading preserves the draft');
  await t.submit();assert.equal(t.requests.some(r=>r.url==='/api/desk-create'),false,'a guide must be chosen');
  t.type('polish-voice-guide','plain');await t.submit();
  assert.equal(t.requests.find(r=>r.url==='/api/desk-create').data.voice_guide,'plain');
  assert.ok(t.nodes().some(n=>n.textContent.includes('Voice guide: Plain')));
  assert.equal(t.requests.some(r=>r.url==='/api/desk-finish'),false,'voice uses the polish pass, not another assistant job');
  await t.replacing("sDeskBegin({have:'draft'})");t.type('desk-manuscript','A second synthetic draft.');await t.submit();
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-create').at(-1).data.voice_guide,undefined,'voice is opt-in for each new draft');
}

async function polishVoiceInFirstReviewAndLinkedDoc(){
  const shown=deskView({id:'linked-voice',review:{humanize:null},jobs:[],finishing:{},working:null});
  const t=deskStartFixture(url=>{
    if(url==='/api/voice-guides')return {guides:[{id:'plain',name:'Plain',says:'Plain words.',status:'confirmed'}]};
    if(url==='/api/google-preview')return {status:'already-linked',id:shown.id};
    if(url==='/api/desk-review')return {...shown,review:{humanize:null,voice_guide:{id:'plain',name:'Plain',revision:1}}};
    if(url.startsWith('/api/desk?'))return shown;
    return null;
  });
  await t.replacing("sDeskBegin({have:'draft',source:'google',url:'https://docs.google.com/document/d/synthetic/edit'})");
  t.byId('polish-voice').checked=true;t.byId('polish-voice').listeners.change();
  for(let n=0;n<20;n++)await Promise.resolve();t.type('polish-voice-guide','plain');
  await t.submit();
  assert.equal(t.f.run('studio.screen'),'desk');
  assert.ok(t.nodes().some(n=>n.textContent.includes('Plain. This Doc was already on the desk')));
  assert.equal(t.requests.some(r=>r.url==='/api/desk-review'),false,'reopening a linked Doc never silently starts a second check');
  await t.click('Polish with the selected voice');
  assert.deepEqual(t.requests.find(r=>r.url==='/api/desk-review').data,{id:'linked-voice',seen:shown.revision,humanize:null,voice_guide:'plain'});
  // A draft that enters Review before its first check offers the same voice choice.
  await t.f.run("sRoute('desk','linked-voice','review')");
  assert.ok(t.byId('review-voice'));
  t.byId('review-voice').checked=true;t.byId('review-voice').listeners.change();
  for(let n=0;n<20;n++)await Promise.resolve();t.type('review-voice-guide','plain');
  await t.click('Check spelling and grammar');
  assert.equal(t.requests.filter(r=>r.url==='/api/desk-review').at(-1).data.voice_guide,'plain');
}
