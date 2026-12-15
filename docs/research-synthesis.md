# Shared synthesis research

New browser runs use Harness Research's synthesis contract when the installed
helper supports it. Blog Studio, Presentation Studio and Training Studio share
`studio_core.research_contract`; they keep their own source permissions, worker
confinement, model profiles, stop controls and review levels.

Harness Research is installed and updated from its repository's `main`, checked file
for file, with **1.3.1** the oldest accepted (`>=1.3.1`); Harness Slides likewise, with
0.19.0 the oldest. Nothing is locked to a release or a tag. Installing/updating companions
remains an explicit action. Merely opening a studio never downloads or replaces tools.
Every run uses the installed helper; existing runs never change research formats on
resume.

## Training Studio creator decisions

Training Studio's collection workflow now runs one independent check per explicit
attempt. A valid draft with semantic flags or unread sources can return to the
creator instead of running three automatic corrections. **Choose flagged content**
shows the actual passage, source links and the checker's note. Every flag requires
**Include with warning** or **Exclude**. A whole-draft assessment can be acknowledged
or rejected; rejecting it requires a correction or a narrower scope.

Exclusion follows dependencies from sources to facts, findings and report/brief/
comparison passages. Included uncertainty stays marked in the authoring handoff.
Saving decisions starts no model job, and Continue retains the normal material
review gates. If a checker times out before
returning verdicts, the creator can explicitly include the whole draft as
unverified; every claim and dependent passage retains that warning. Another
correction/check is an explicit alternative. Final-author
feedback survives another section being rewritten.

The helper's independent verdict and original bundle remain unchanged. Training
Studio publishes a separate deterministic consumer bundle with owner
`training-studio-creator-research`, status `creator-approved`, and `creator.json`
containing the base dossier, exact decisions and input identity. Consumer validation
checks its file hashes and reproduces the decision-qualified output. This status
is never represented as a successful independent review. Stale forms, active jobs,
changed sources, invalid artifacts and ownership conflicts cannot be approved by
this path. Existing independent-only import/migration paths may require a fully
accepted helper bundle; this creator handoff is for the native Training Studio run.

The diagram and state transitions are linked from
[Create training](design/create-training-task-flow.md) and the
[implementation plan](archive/superpowers/plans/2026-11-05-training-creator-review.md).
Other studios and older non-collection execution retain their existing correction
policy described below.

## Handoff and execution

New researched Presentation Studio desks first run one bounded Quick scan and wait for
an editable slide-story approval. Only retained sections/questions enter the collection
plan; the complete approved story also reaches the slide-text author. Saving a title or
question starts no model job. Ready scripts and selected edits retain direct routes.
The scan uses bounded supplied excerpts, zero external searches and at most 270 seconds
(4.5 minutes), with no spending cap, and never supplies accepted evidence. Partial/fallback
stories survive stop/timeout without escalation. Schema-5 records preserve this order;
older records keep their saved flow. The existing whole-dossier independent check and
subsequent slide-text approval still apply.

The studio passes its actual task as ordinary-language `purpose`, separately from
`audience`, `scope` and `source_mode`. Presentation research prioritizes messages
and visual explanation, blog research the argument and objections, and training
research the concept sequence, misconceptions and grounded examples. Planning
questions are investigation aids, not a required report outline or answer quota.

The confined author invocation reads the helper's investigation and synthesis
guidance, its own stage references; the studio-handoff guidance is the studio's to read.
It is told that the studio's tools saved every capture, and to cite each by the path they
gave. Its dossier includes an authored brief, typed findings,
supporting facts, counterfacts, conditions and gaps. The parent validates captured
source identities and permissions, then asks the helper to save it. Another
invocation independently checks the exact digest's evidence, findings, report and
brief. The author runs on the saved Combining choice and the check on Checking; the
investigators of parallel research run on Research (docs/shared-setup.md). Neither can approve a studio gate
or publish content. A rejected review allows two bounded correction cycles;
unresolved work stays a saved draft and blocks downstream authoring.

The check attests that it read every source, and the original of each supplied
source that has one. Its tools serve both: `read_source(source_id, original=true)`
and `search_source(..., original=true)` read the original, text as it is and a PDF
or Word file as the text read from that file at the time, after a line with its size and
SHA-256; `list_inputs` names each original beside its source. An original is only
claimed when it is another document than its capture: a PDF, a Word file or a web
page. A text or Markdown document, such as a Google Doc's Markdown export, is its
own capture, so the check is asked for nothing more. The studio decides which
sources have an original; one a previous draft named and the studio no longer
offers is dropped.

When a review's only objections rest on sources whose original the check says it
could not read (every unsupported verdict rests only on such sources, and the
assessment asks for no revision), no correction by the author can change its answer.
Only a source with an `original_file` counts: one whose capture is the document is the
check's to read. The contract then asks the studio, through `Workflow.run`'s
`readable` callback (`dry_read` for the studios), whether its own tools can serve
that original. When they can, the check failed, not the studio: the next round goes
ahead, and if the rounds run out the usual grouped refusal applies. When they cannot,
the contract stops before the next author round with `CheckCouldNotFinish` (a
`ReviewRefused` with a `cause` naming each source and the studio's answer), and that
round is not counted. The studios stop at the research step saying it is a studio
problem, not a research problem, and refuse Try again in the same words while the dry
read still fails. A refusal after the last round counts
its objections by cause ("12 facts the check calls narrow (…), 3 findings
unsupported (…), coverage needs revision (…)"), lists each one under its group in
the studio's research review, and says what the try's research jobs took in time
and money. `ReviewRefused(objections, rounds)`, `objections(case)` and the
`objections` and `rounds` of the error `native` raises are unchanged; `groups`,
`cause` and `spent` are added beside them.

Blog Studio first discovers at most eight public URLs when public research was
allowed. The parent fetches actual bounded source bytes through the existing
public-address-pinned HTTPS reader. Search snippets and generated source text
are never registered as evidence. Supplied-only runs never search or fetch.
Presentation Studio and Training Studio retain their existing confined source
capture tools, including selected original document pins.

## Live research progress

All four studios use `StudioResearch.progress` from the shared UI kit. Its compact
robot counter counts invocations observed by the host, including investigation,
synthesis and independent review. Harness Research owns collection evidence and
workstream identity; the host observes invocation starts and terminal outcomes.
Configured worker capacity and completed packets are not live agent counts. The
counter expands with native keyboard-accessible details to show each active role.
It introduces no library or provider request.

The heading names the current stage and its position out of three. Each stage
has a visible complete, working-now or still-to-do label; the active stage has
an accent fill as well as `aria-current`. The activity sentence says what is
happening, followed by what remains. Collected evidence collapses during synthesis
and review, so completed source cards do not imply the whole research is done.

The progress callback adds `agents: {count, unconfirmed, active}`. Active entries
carry an ID, phase, optional workstream and observed status. Start/end callbacks
publish new snapshots without waiting for an entire research area to finish.
An unconfirmed termination makes `count` null; legacy snapshots without this field
show an unavailable count. Neither case claims zero workers. Host execution
records stay in the existing private, ignored case directory.

### The units doing the work

The snapshot (schema 1; fields are only ever added) also says which unit of work is slow
and which work is already safe. Each is read from what the run already holds: the host's
record of its own attempts and what Harness Research's `review-units` commands answer. No
evidence, preview or review text is added, and no request is made for it.

- `streams[]` and `combining[]` rows carry `attempts`, `seconds` (the latest attempt: how
  long it took, or has taken so far) and, while one works, `started_at`, so the page times
  it from its start.
- `final_brief: {status, attempts, seconds, started_at?}`: the final brief as its own entry
  (waiting, working, kept, failed or stopped), apart from the section drafts. Present only
  when sections are combined.
- `review_units[]: {id, kind: content|final, label, status, attempts, seconds,
  started_at?}`: each review unit of a check in units, in plan order. `label` is the
  question of the area it checks, or "the whole research" for the final unit. `kept`
  means it will not be reviewed again, whether accepted in this check or kept from an
  earlier one. A check by one reviewer has no `review_units`.
- `counts: {gather|combine|check: {working, waiting, kept, failed, stopped, total}}`, for
  each stage with units. `working` is observed (the host's live jobs of that stage), never
  the configured limit, and `null` while a job's end is unconfirmed.
- `again: true` on a section draft, the final brief or a review unit that was done and will
  be done again: a correction round rewrites the drafts it names and the final brief, and
  which parts of the check hold is not known until the corrected dossier is planned, so until
  then none is kept. After an incomplete check, the parts a retry reviews again say so too.
  "Kept" is said and counted only of work that will not be done again as things stand.
- What a stop does, in every studio (Training Studio, Presentation Studio, Infographic
  Studio and Blog Studio): every stop keeps the evidence already accepted (#557). A stop
  during the independent check stops only the parts of the check at work; the collection,
  the section drafts, the final brief and every part already checked are kept, and going on
  checks only what is left, then the whole research. A stop while evidence is gathered, a
  section is combined or the final brief is written pauses the Harness Research collection
  (`collection pause`), which keeps its accepted evidence and its registry, so the section
  drafts and final brief written from them are kept too; going on resumes it and gathers,
  writes and checks only what is unfinished. An answer that arrives after the stop is finished, never accepted: its area is
  gathered again. A stop that reaches a job before the run does (a studio's own Stop ending
  the job) leaves the collection as it was, and what it accepted is kept too. A pause keeps
  what it has. Only a selected original that changed stops the collection: going on starts
  its next generation, which gathers the evidence again and writes the drafts again, so
  nothing gathered or written from it is called kept, and no correction is under way any
  more. A collection stopped by an earlier Marketing Studio's Stop starts its next
  generation the same way when research goes on, and so does a saved collection that was
  asked something other than this run asks (its areas, questions or task fields).
- A stop is shown as `stopped` (never `paused`), with `ended_in.how: stopped` and no
  `regathers`; `regathers: true` is said only when going on gathers the evidence again.
- `ended_in: {part: final-brief|review-unit|whole-check|research, how: failed|timed-out|stopped|paused|invalidated,
  label?, kept?, total?, regathers?, said, next}` when the run ended early. `next` is what the
  card says to do next, from the same ending (`research_transport.next_words`). It is computed once, after every
  peer has ended (`research_run.Run.ended`), by `research_transport.ended_words`, and the same
  string becomes the message of the error the run raises, so a studio's stop text, its
  problem, `describe()` and the card say one sentence. A job that ends while its peers work
  names its part and counts nothing (`job_words`). No sentence names a button: it says what
  is done again when research goes on.

The shared card lists each stage's units one line each (name, state in words, tries, time),
with what works now and what failed shown and the rest in a collapsed list; the final brief
and the whole-research check are their own lines. The running stage says its counts in
words; a stopped run says what it kept. A snapshot saved before these fields draws as it
did. `tests/test_research_unit_progress.py` and `tests/research_page_check.js` cover it.

| Transition | Screen behavior | Regression coverage |
| --- | --- | --- |
| Investigation starts/ends | Live robot count follows observed invocations; current stage has accent fill and `aria-current` | `SessionTests.test_live_agents_follow_actual_invocations_in_every_phase`, shared component checks |
| Evidence collected → synthesis → independent review | Kept evidence remains visible; each active writer/reviewer counts as one | Shared session tests |
| Review requests evidence corrections | Next correction round identifies affected areas and exposes reviewer reasons; unaffected packets remain kept | `SessionTests.test_fact_correction_recollects_only_affected_area` |
| Review requests prose corrections only | Recombine and recheck; never show a new investigation | `SessionTests.test_prose_correction_does_not_recollect_evidence` |
| Terminal observation unavailable | Show an unknown count and confirmation wording; keep capacity occupied | `SessionTests.test_unconfirmed_terminal_invocation_blocks_generation_restart` |
| Stop requested → termination confirmed | Retain the final activity callback for the same run; show stopping until the count reaches zero, without adopting incomplete research | `ParallelNativeTests.test_stop_keeps_terminal_agent_observation_without_accepting_research` |
| Research completes | Count is zero; Training Studio hands off to its next view, Infographic Studio offers the checked research | Session tests |
| Training Studio starts building materials | Current work is the heading; next plan approval or available draft count replaces a moving ETA | Training Studio desk/page tests |

Correction rounds retain the existing three-round bound, independent review and
source policy. A “Why another round?” disclosure shows the saved review reasons
as text. Live work and saved evidence are not restarted by this UI update.
Training Studio's live progress keeps the compatibility `minutes` field null;
it does not recalculate historical completion estimates while polling. Explicit
operation cost estimates and clearly labeled elapsed time retain their existing behavior.

Training Studio topic changes are scoped to the selected levels. Automatic scope
uses explicitly named levels in the request; an unqualified request or “all/both
levels” retains the existing whole-plan behavior. The review provides an explicit
level selector for broader or narrower changes. Unselected blueprints keep their
bytes and checks, and research is retained. Invalid or stale scope changes nothing.
`PlanTests.test_a_named_101_change_keeps_201_bytes_and_does_not_repeat_research`
covers one revision job with the level 201 file unchanged.
Readiness controls are offered only once every selected material in that level
has an available, reviewable draft. Writing, missing or held materials keep both
the level-wide and individual readiness controls out of the building view.
Other levels may continue building independently.

## Saved files and compatibility

The helper's resumable case lives in `.studio-research/`. The consumer handoff is
`research/output.json`, `report.md`, `brief.md`, `evidence.md`, `facts.json` and the
pinned source captures. Artifact paths resolve relative to the manifest directory.
Native source folders retain their local-only sharing rules. Blog Studio's Team Hub
shares only the validated bundle's known output files and immutable captures as
part of its selected article, preserving cross-clone handoffs. Restoring
or moving a complete case must preserve them. Missing captures block verification
rather than silently counting as checked research on another computer.

The consumer checks owner `harness-research-synthesis`, schema 2, matching digest,
complete review state and every artifact hash. It also requires every source
snapshot in the manifest. Hashes establish saved integrity, not live website
currency or truth. Qualifications remain available to downstream authors.

Training Studio indexes schema-2 finding IDs directly for blueprint and brief
citation checks; it does not manufacture a legacy question record. Its traditional
`research-report.md` is still the approved readable copy. Presentation Studio
passes the authored brief and evidence relationships into outline authoring.
Blog Studio supplies the same brief and typed evidence to later writing jobs.

Earlier synthesis-driven browser runs use run schema 3, so older studio runtimes
refuse them rather than resuming through a legacy research adapter. A missing
research contract is rejected. Existing manual and queued research continues
through its old adapter. A run records the Harness Research version it started with.
When Harness Research is updated before the run finishes, the run continues and is
verified on the installed helper through its stable `current` address (see the end of
this page); nothing asks for an earlier version to be restored. Fresh
conversation workflows can explicitly import a complete synthesis case:

- Training Studio: `studio desk submit` with kind `research` and the case, then the
  person marks the research Ready on the desk. The helper's `training.py
  research-import` no longer imports anything: it says this desk way instead (since
  Marketing Studio 4.22.0).
- Blog Studio: `studio.py research import --id ID --case CASE`, then read the
  returned report and brief. This respects the blog's saved source policy.
- Presentation Studio: use the shared helper's `research_contract.py --case CASE
  --project DECK` to preserve the case and copy its reviewed bundle; record the
  completed research steps in the conversation's `run.json` as usual.

Imports preserve the actual review state and source captures. They refuse legacy
research conversion and do not grant approval or publication authority.

## What writers are told, comparisons and refresh

Every writer that receives reviewed research is told what it is, once, in
`research_contract.HANDOFF`: read its brief first, use the facts and findings to check
what is written, and never put an ID, digest or verdict in the words a reader reads.
`research_contract.purpose` builds each studio's purpose line; when the goal compares
options (compare, versus, vs, alternatives, choose between, which is better, or two named
options joined by "or"), it asks for a comparison with one criterion per row, saying where
something is unknown rather than absent. A word list can be wrong both ways, and then
costs one sentence.

A request to bring the research up to date sets `task['refresh']`, never a dossier field.
The author is then also handed the "Refresh selected evidence" section of Harness
Research's `synthesis-reuse.md` and asked to re-read each source, save new captures with
the date it read them, and update what changed. The review that follows is the whole
review, as Harness Research requires.

## Research stops and source boundaries

A complete bundle is shown as its authored brief first, the independent check's acceptance
and note, the gaps the findings and prose name (once each), partial-source limitations and
the number of supplied and public sources. Planning questions list their answering findings;
findings outside those questions appear under Also found. The full report and evidence stay
folded below. Version hashes remain internal to integrity and approval checks.

Planning questions have stable IDs. Harness Research is asked to name a finding after its
question, with `--` before the finding suffix, keeping the whole ID within 64 characters.
An exact question ID also matches; the longest match wins. A prefix without `--` does not.
One investigation answers at most eight planning questions together. Saved legacy queues
keep their separate brief and thirty-question limit.

A research-change request says before sending that it reruns the complete investigation
from the saved report, for up to three writing/checking rounds. It names the last try's
recorded time and money and the saved downstream work that will be made again. Missing
cost is described as unrecorded. Leaving findings out at Presentation Studio's Balanced
direction review instead redrafts the outline and looks without researching again; the
bundle stays intact and the saved selection controls what the outline may use.

Presentation Studio document research defaults to supplied documents only; public research
requires the explicit documents-and-web choice. Scratch research uses the public web.
Training Studio keeps its saved source scope. Supplied-only synthesis runs in both deck
studios write a plan from the form's optional questions (up to eight, 300 characters each),
or one question about the goal, without a planning assistant job. Step by step still reviews
that plan; Training Studio Balanced and Automatic accept it under the saved policy.
An explicit request to revise that plan uses the planning assistant with the current
questions and your request, keeping the supplied-only boundary and eight-question limit.

Blog Studio's step-by-step supplied-only runs use a claims map instead of synthesis research: one
worker lists the claims and exact passages in selected facts/material. Whitespace and line
breaks may differ; words may not. One correction is allowed, within the stage's time limit.
The map is handed to later stages without judging the author's claims. Balanced and
Automatic continue; Step by step reviews it. From-files supplied-only runs already read
the files at every stage and add no claims-map stage. Older saved pipelines remain intact.

A missing, changed or draft bundle never becomes an accepted account. The saved report
remains readable; unresolved research still blocks downstream jobs. An unread original
belongs to the blocked-research view: Harness Research cannot accept such a check.

Blog Studio claims maps read only ready factual references and material. Examples of a kind
of post and voice-only samples supply no claims; a new run without eligible material skips
the map. Changing a file’s role updates the start form’s predicted stops.

## Shared source picker and bounded collection

All four studios use Marketing Studio's shared source and progress component.
Add multiple public/Google links, PDF/DOCX/text/Markdown/HTML files, pasted text,
or a previously reviewed local report. Capture and preview read only those
selected sources. They never start an assistant, change Google documents, share
files or generate artwork. Supported files are limited to 8 MB apiece. Native
Google capture uses the existing account/defaults and retains only the chosen
content. A tab-specific Doc URL selects that tab; a full reference URL visibly
includes all tabs until the selection is narrowed. Missing tabs never fall back
to the whole document. Unsupported objects are disclosed as capture limitations.

A Google Slides link is read through Google Drive: the deck is exported as
PowerPoint, within Marketing Studio's own 40 MB transfer cap, and its text is read slide by slide, in presentation order, from titles, text
boxes, tables, groups and speaker notes. The Google Slides API is not used, so a
gcloud sign-in without a quota project reads decks as it reads Docs. Each slide's
identity is its position and a digest of its text (`slide-3-1a2b3c4d5e6f`), which
stays the same while the deck is unchanged. Google Drive exports at most 10 MB,
so upload a very large or image-heavy deck as a PDF instead. Choosing slides reads the deck again,
and a chosen slide that has moved or changed is refused, never swapped for another.
A source saved before this change still opens from its stored capture. Changing its
slide choice maps the earlier Google Slides API identities by position only when
the deck is still at the Google Drive version it was read at; otherwise the panel
says so and keeps the earlier capture; removing the source and adding its link
again includes all slides to choose from. When Google refuses a read, the panel names the cause: an
API not enabled for the sign-in's project, a sign-in missing Drive access (with
the `gcloud auth login … --enable-gdrive-access --force --no-activate` command),
a file this account cannot open, or a deck too large for Drive to export.

“Search for additional external sources” starts unchecked. Approved sites remain
an optional stricter search boundary, including paths and redirects. A selected
URL is a reference, not permission to explore its links. Keep unreadable rows by
retrying, or explicitly remove/exclude them before starting. Source revisions and
bytes are checked again at start; unrelated ready sources survive a failed read.

New supported research runs use up to three investigators (one or two can be
chosen under Research options), then synthesis and a distinct independent review.
Every invocation has a host-issued identity. The installed helper validates its
capture receipts and investigation packet, then assembles the evidence registry.
Checked areas survive a peer failure; prose correction reuses the registry and
located fact correction retries the affected area. An unchanged complete request
can resume without another assistant request. Changed sources, task permissions
or ownership cannot adopt an old or late response. A missing terminal observation
blocks a blind retry; a process cancellation request is never called confirmation.

Each selected or public source is registered in the topic asset as the text that
investigators are given: one space between words, no trailing spaces and at most
one blank line, as the studios' worker tools tidy what an assistant reads. The copy
a kept investigation holds therefore matches the asset inventory that Harness
Research's dossier check compares it with (#295). Registration runs again on every
start, so Try again corrects a capture that an earlier version registered untidied;
kept investigations are reused, and synthesis and review run again. Research whose
kept investigations already hold the untidied text, as earlier Blog Studio and
Infographic Studio runs do, keeps that registration so its evidence stays valid.

Each investigator, and each serial research author, is handed `source_outline`
beside its task (#303): every source it is given, numbered s1, s2 … as the studios'
tools number them, with the fields the studio knows filled in (`id`, `file`, the
exact `origin`, `permission` and the offered `title`), the full field list, and
`fill_in`, which says of every other field whether it is required, required only
under a condition (`context_note` when `context` is partial) or optional, its
allowed values, and what it means: `publisher` as the source shows it, `context`
full or partial, and `source_date` only when the source states one, never guessed.
`research_contract.source_outline` reads the fields, required list, choices and
conditions from the installed helper's `references/synthesis.schema.json`, so the
outline follows the helper version the run uses. The studio sets
`original_file` itself. A source saved during the job is built the same way from
what saving it returned.

A refused hand-back lists everything to correct at once, as one short bulleted list
with the correction guidance said once at its end. `check_json` runs every studio
check (the job's captures, citation IDs, source metadata) and then
`packet_problems`, the studio's equivalents of the helper's common evidence rules,
which the helper itself stops at the first of: each source's required and
conditional fields, its choices and the helper's text bounds (4,000 characters,
counted as JavaScript counts them; 10,000 for a statement, 30,000 for a quote); fact
and source IDs, repeats and collisions; each fact's statement, author and
citations; unknown fact and citation fields in an evidence packet; and each quote,
which must appear exactly in the capture text the helper will read. A quote that
differs only in spacing or quotation-mark style is shown as the capture has it.
These checks refuse nothing the helper accepts: the real helper the tests run is checked
against each rule in `tests/test_research_packet_problems.py`. When they find
nothing, the helper runs on the whole submission as before and still decides; when
they find something in an evidence packet, the helper runs on the part with nothing
found (flawed sources and the facts that rely on them set aside), so a problem only
it knows, such as an over-long gap, is listed too. A serial research author's
dossier is saved by the helper only once the studio checks pass, because its
findings and sections refer to the facts. Training Studio and Presentation Studio
(worker tools) and Blog Studio and Infographic Studio (`research_text.Transport`)
share these checks.

The synthesis job and the independent review are treated the same way. The
synthesizer, and a serial research author, is handed `synthesis_outline`: what each
part it returns takes (findings, sections, brief, optional comparisons), the shape
of a finding, a section, a statement and a comparison with their required fields,
choices and minimum counts, all read by `research_contract.synthesis_outline` from the
helper's schema, and the rules Harness Research enforces beyond it (which IDs each
`refs` may name, gap blocks, distinct IDs, one cell per comparison subject, text
bounds). A refused synthesis lists every problem at once: `compose_shape` names every
missing part, and `synthesis_problems` holds the helper's `synthesis save` rules for
findings, sections, brief and comparisons, so the helper, which stops at the first,
runs only once these pass, and still decides. The independent review is handed
`review_outline` (its fields from the helper's schema) beside its `review_template`, and
is now checked inside its own job: `review_problems` holds every rule of the helper's
review check except the reviewer's identity and stale evidence, which the studio
controls, so a review left with a pending verdict, an empty note, a missing item or a
changed hash is corrected by the reviewer instead of failing the research after the
job. `tests/test_research_synthesis_problems.py` checks each of these rules against the
real helper the tests run, in both directions.

Progress distinguishes elapsed time from observed active time and total assistant
time. Overlapping assistants do not multiply wall time, and missing cost remains
unknown. No worker is given a spending cap. The optional
Infographic Studio text research adapter has a 450-second per-call
limit and a 45-minute whole-request ceiling; it never invokes image tools.

Blog Studio proofreading and direct manuscript editing, existing presentation
editing, and supplied-only infographic planning remain outside research. Choosing
a previously reviewed report as reference preserves its purpose, evidence and
qualifications; research for another task is checked again. Explicit reviewed-case
handoffs support both legacy `research/` outputs and new topic-root outputs without
rewriting their reviewed bytes. Google/provider live acceptance is separate from
the synthetic suite and is not implied by its results.

New collection runs explicitly version their execution: Training Studio schema 5,
Presentation Studio schema 4, Blog Studio's saved runner schema 4 / desk-start
schema 2, and Infographic Studio's private research request schema 1. None of
these changes a saved serial run on resume. Source-backed Training Studio and
Presentation Studio starts save a private receipt before dispatch, so retrying
the same form after a lost reply reopens the existing item.


## Training Studio outline-first scope

New Training Studio runner desks pin an outline-first flow. One Quick scan uses at most
48,000 characters of supplied excerpts, zero external searches and 270 seconds (4.5
minutes), with no spending cap. Its structured output is provisional, never accepted evidence.
Timeout/stop preserves an editable outline or an explicitly incomplete starting outline.

The person saves or approves local section/objective/question edits against the exact
intake and source basis. Only approval writes the research plan, with one item per retained
section; additional typed questions stay visible and are included with the first retained
section. Older saved collection grouping caps concurrent areas at three and keeps the saved
round limits. New section flows follow the incremental protocol below. Independent
review still checks the complete dossier under the installed helper's contract (Harness
Research 1.3.1 or newer).
Teaching-plan/material workers receive the approved scope with the checked research.

Old records retain their flow. Explicit adoption is limited to supported stopped runner
desks before any report or teaching plan; it preserves the private unfinished case as
history and starts no work until Resume training. Presentation Studio now offers the
corresponding editable story gate. Section drafts remain distinct from independently
checked final evidence, as described below.


## Incremental native research and refresh

New outline-first Training Studio schema 8 and Presentation Studio schema 6 keep
one investigator workstream per approved section, with at most three active jobs.
A bounded Quick scan is provisional and makes no external searches. Local outline
editing and approval precede detailed work. Older saved schemas retain their
original grouping, decisions and runtime pins; focused conversation contracts
keep their existing paths.

Section combining reads only the relevant registered evidence, deduplicating
identical claims with the same quotation/source context. Distinct claims,
qualifications and contradictory evidence remain distinct. Completed contributions
are durable **drafts**, not per-section semantic-review receipts. A short final
author uses completed contributions for the introduction, comparisons and brief;
the supported independent whole-dossier review still gates use. A timeout keeps
completed peers. More time changes only that contribution's allowance.

Before a refresh, the native page previews added/changed source inputs, research
sections, potentially dependent outputs and remaining final checks. Added sources
can target the sections and cross-section dependencies the person selects.
Changed/removed originals, permissions, audience/global context or an unmeasured
public-source refresh require broader invalidation. Stale scope refuses before
model work or moving the active pointer. Unchanged validated packets are imported
through the supported collection protocol with their original authors, source
hashes and provenance. Only changed evidence updates dependent materials; wording
and notes edits retain their existing local paths.

Resting preview polls reuse a small metadata-keyed cache for up to 30 seconds;
confirmation always hashes actual bytes again. No capture bytes are read for this
preview before a research case exists or while workers are active. The cache
never carries approval or bypasses stale-input refusal.

Harness Research 1.1.1 makes `synthesis save --reuse-unchanged --context FILE`
explicitly idempotent only with matching dossier, evidence/original snapshots,
scope, protocol, guidance/runtime and review-independence identities. Ordinary
saves remain revision-based. Its internal state schema 3 is refused by older
runtimes; the portable output remains schema 2. A changed or missing immutable input
cannot retain a review.

Every run uses the installed Harness Research through its stable `current` address,
whichever version it started on; an update that removes the version folder it started
from changes nothing for it. The identities the studios keep (a case's name, the
section and final keys, the unchanged-save context and the global research identity)
name the helper's protocol and the contract's schema only, never its version or a digest
of its files, so an update never makes finished research, its sections or its review run
again. Identities an older Marketing Studio kept, digests and all, are recognised as the
same research and keyed anew as they are met. Harness Research 1.3.1 is the oldest
installed and it is installed from `main`.

## The independent check in review units

Harness Research 1.6.0 can plan the independent check of a saved dossier as review units
(`references/review-units-capability.json`, protocol `harness-review-units-v1`). A case
started on a Harness Research that offers them keeps `research_execution.review` (schema 1,
the protocol, state schema 4, output schema 2 and a plan of at most eight content units),
and its check is done in units for as long as the case lives; `research_session.protocol`
and the collection protocol are unchanged. A case without that entry, every case started
before, and every case on an older Harness Research, keeps the single review, whatever is
installed later. A case with the entry that finds a Harness Research without units is
refused with a plain sentence asking for Harness Research to be updated; it is never checked
the old way. Only the collection adapter (`research_run.Run.check`, through
`research_units.Check`) knows units; the serial adapter keeps the single review.

A check in units saves the dossier as before, then runs `review-units plan` and reviews every
unit not kept: content units at most three at a time and never more than the run's limit,
each a fresh job named `research:review-<round>-<unit>` with its own reviewer label and
invocation, given its assignment, `review-synthesis.md`, `review-unit.md` and only the
captures and originals of the sources it owns or is given. Its answer is checked in the job
against the unit's template (`research_checks.unit_problems`, in the native job check and in
`research_text.Transport`), then accepted; a unit that fails, is refused or is stopped is
confirmed ended with that outcome and does not stop its peers. The final unit, which reads
the whole dossier and owns the assessment, runs once every content unit holds. The
assembled review is written to the case's `review.json`, so objections, groups, unreadable
originals, an incomplete check and the corrections each area needs read it as they read a
single review. A retry reviews only the units not kept; a correction round plans again and
reviews only the units whose basis changed, with the final unit. A check that stops stops
its units through Harness Research and leaves the collection as it was, so a later run goes
on with the same dossier and every accepted unit; a check left incomplete by an unread
original reviews that unit and the final again. In the JSON adapter, reviewers read the
saved capture in `text`. Only sources with a separate original require reading
`original_text` as well. Reading a partial capture attests to access alone. Reviewers
still need to flag claims the available text cannot support.

Review-unit jobs count as their round's
review in time and cost. A case handed on carries its plan record and receipts, so it still
verifies. While units run, each active reviewer appears in the progress under its unit as
its section (the final unit as `final-check`, apart from the final brief's author), and
each unit has its own line (`review_units`, see "The units doing the work").

A supplied document that Harness Research 1.6.0 takes in has the origin `supplied:<name>`;
earlier cases keep the absolute path of the folder copy they were taken from. Wherever a
studio shows or hands a writer an origin, a supplied document is said to be one
(`research_paths.shown_origin`), never shown as a folder of the computer; origins are still
compared exactly as Harness Research records them.

Harness Slides 0.17.0 similarly offers opt-in `--review-context` draft inspection
reuse. Changed slides and immediate neighbors need inspection; brand, fonts,
layout, order, renderer and review-question changes expand invalidation. A
separate `--finalize` consistency receipt binds the exact final whole-deck
revision, with creative assessment where applicable. Presentation Studio's
existing `reusable_review` already applies the corresponding native pixel,
dependency and question checks and retains whole-deck inspection. Neither layer
carries the person's approval. Harness Slides 0.19.0 is the oldest the studios take,
installed from `main`; new raw companion flags require the advertised capability.


## Readable evidence before the investigator barrier

Marketing Studio projects already accepted Harness Research packets into bounded,
read-only progress. Statements, quotations, source permissions/context and limitations
become readable while peers continue; no preview author or extra provider call is
introduced. The UI explicitly calls this an unreviewed evidence draft. Scope/source
basis, request digest, generation and attempt identify the view. A retried stream
loses its old preview; cancellation, pause or invalidation removes current evidence.
Restored accepted packets must match the current registration and immutable hash.

This display does not feed approval or delivery. The registered collection still
assembles through the helper, and the complete report still passes independent
verification. First accepted finding, first saved section and checked final report
have separate timing fields. The
[scripted measurement](https://github.com/dbbaskette/marketing-studio/blob/main/docs/archive/early-evidence-measurement.md)
records 1.041 / 2.638 / 3.179 seconds and ten unchanged worker calls in one synthetic
run; it is not a live-model latency estimate.
