# Changelog

Unreleased (4.25.0): a stop while evidence is gathered, a section is combined or the final brief is written keeps the evidence already accepted and the drafts already written; going on does only what was left, and only a selected original that changed during research starts it over ([#557](https://github.com/dbbaskette/marketing-studio/issues/557)). from a phone on the private link ([#552](https://github.com/dbbaskette/marketing-studio/issues/552)), the brand skill is not installed or upgraded: `/api/brand/install` is refused with "Install or upgrade the brand skill on this computer itself: from a phone, neither is started.", and the sheet says where it is done and offers only **Cancel**. Where the team repository moved, a phone is told "Joining it is done on the computer that runs Presentation Studio." in place of **Join it**. A Presentation Studio that is not set up yet shows a phone no set-up form: it says to set it up on the computer, and goes on to Home by itself once that is done. Kept on purpose: a deck's folder path is still its id in the lists and pages, on a phone too. The studio's own **Upgrade**, **Update the skills** and **Restart** are answered as before. On the computer nothing changes.

Unreleased (4.24.0): research started on Harness Research 1.6.0 or newer has its independent check done in parts, up to three reviewers at a time, then the whole research; a part that fails or is stopped is checked again alone ([#378](https://github.com/dbbaskette/marketing-studio/issues/378)). Research already started, and research on an older Harness Research, keeps the single check. The research card lists each unit of work with its state, tries and time ([#379](https://github.com/dbbaskette/marketing-studio/issues/379)); a failure, timeout or stop names where it happened and what is kept, and a part of the check or the final brief out of time offers more time. A stop before the check now says that going on gathers the evidence again, which it always did ([#557](https://github.com/dbbaskette/marketing-studio/issues/557)). A supplied document is shown as a supplied document, never as a folder of the computer ([#550](https://github.com/dbbaskette/marketing-studio/issues/550)).

Unreleased (4.23.0): no change in what Presentation Studio does. The shared runner it uses now takes a studio's own modules as values and names no product, so `runner/gitstate.py` names the other lock a sync in a shared repository holds (`blog-studio.lock`), which the shared code used to name itself ([#543](https://github.com/dbbaskette/marketing-studio/issues/543)).

Unreleased (4.22.0): no change of Presentation Studio's own. The shared stylesheet it serves no longer has the `.gate-pair` rules, which only Training Studio's removed gate screen used and no Presentation Studio screen draws.

Unreleased (4.21.0): in a team workspace, a deck this computer delivered is taken back and then changed, or opened, on the desk in one step, without **Take it over** first; a teammate's deck is still refused ([#549](https://github.com/dbbaskette/marketing-studio/issues/549)). Small defects ([#544](https://github.com/dbbaskette/marketing-studio/issues/544)): a deck's missing research bundle, or a file of it that cannot be read, is said in a sentence in the Open on the desk preview, never as a system error with a folder path. A deck not yet on the desk (its slide story, slide text, look and drawing screens) lists its parts down the left: Slide story, Research, Slide text or Outline, Look where the deck has one to pick, and Slides, saying what is made and what is still to come. **Copy as new** of a deck upgraded to Redesign brings the deck it is redesigned from, with every selected change. **Bring in** refuses a folder that is, holds or lies inside the workspace, also when typed in another letter case, and set-up refuses a deck's folder or a folder inside the workspace in use. Start-up's tidy-up of saved decks walks each deck's work and sources as the running-step check does, into at most 2,000 folders. The bundle builder needs its brand repository named. The saved-record guard keeps answering 409, as Training Studio's does, pinned by a test. From a phone on the private link ([#539](https://github.com/dbbaskette/marketing-studio/issues/539), the owner's ruling: refuse folders, allow addresses): set-up and its checks are refused with a sentence to do them on the computer; the brand skill's repository is taken only as an https or ssh address of another computer, and one that cannot be read is said without git's reason; Settings, the brand and the skills' upkeep report name no folder of this computer, not even inside a sentence such as the one saying a skill link is broken; **Bring in** is refused before any folder is read. Settings says "The set-up is changed on the computer that runs Presentation Studio." in place of **Change the set-up**. On the computer nothing changes.

Unreleased (4.20.0): the earlier step-by-step flow continues no saved deck. Each one opens as a saved record, listed under **Saved by the earlier flow**, which checks the deck when it opens. A deck with a drafted outline (or, at Selected changes, its inventory) offers **Open on the desk**: a preview, then Apply; a pause, stop, failure or worker's unanswered question is kept in History and its step stays unfinished. Decks saved with parallel research now open on the desk once their outline is drafted, with their research kept byte for byte. A delivered deck keeps its finished **Open on the desk**, its delivery to read and download, and Publish. A deck that waits says for what: an opening on the desk that was interrupted (**Finish opening on the desk**), a step running in this Presentation Studio, another computer running it (**Take it over**), shared files not yet committed, or something else in the workspace. A deck stopped before its outline, or one whose record, sources, research or original deck cannot be read here, is read-only: its files can be read in place and **Start new work from this** brings its start form and material, not its research. Removed with the flow: review levels (Balanced, Automatic draft), gate decisions on saved decks, the note for the next step, the storyboard, the first-draft check, slide pictures at the outline stop (`/api/picture`, `/api/picture-remove`) and the old run and gate screens. One guard refuses any other change to a saved deck; Hand over is never offered on one. Starting Presentation Studio recovers a stopped step in a saved deck as before without continuing it, and removes the step markers and lock files left in a saved deck or in any deck whose record cannot be read. The shared check for running steps now knows every record Presentation Studio writes, so a desk deck started with research no longer stops sharing, migration previews or conversation edits for its workspace, and a record it cannot understand is named by its folder ([#541](https://github.com/dbbaskette/marketing-studio/issues/541), [#542](https://github.com/dbbaskette/marketing-studio/issues/542)).

Unreleased: a Selected changes deck can become a Redesign, keep content deck without starting again. Its desk says what Selected changes locks and why (speaker notes, redrawing a slide or the deck, earlier versions of a slide) and offers **Upgrade to Redesign, keep content**, asked in place and refused, with the reason beside it, while it cannot be done (a change under way, a stopped deck, a note or an edit still waiting). Upgrading spends nothing: the deck as it is now, with every change made so far, is kept as the redesign's own input, and the deck waits on a new step that says what the redesign does and how long its steps have taken on this computer before you press **Start the redesign**, which is offered on the computer that upgraded it. The redesign reads that deck, so every selected change is kept, and its Before pictures show the deck as it was when it began. A revision already delivered stays delivered with its receipt, listed while the deck is redrawn; the redesign is the next revision. A deck started at Redesign, keep content is unchanged.

Unreleased: companion checks catch broken installs, and research helpers stop. A Harness Research or Harness Slides folder whose `package.json` is missing or broken is now offered again rather than left alone, and a prerelease such as 1.3.1-alpha.1 no longer meets a 1.3.1 floor. The check after a companion's installer runs accepts its `SKILL.md` with other line endings or trailing spaces, and still fails on different or missing words. The oldest Harness Slides a deck takes is read from the companion pins, not written again in the runner. Research looks for Harness Research in `~/.cursor/skills` too, and the check of a research packet registers all its sources in one helper call. A helper command that research runs itself is ended, with what it started, when the research is stopped.

Unreleased (4.19.0): a deck's parts are listed down the left of its desk: its outline and its sections, each with its state or its count of slides, from the list every studio shares; a deck not yet on the desk has no list. A deck paused in the step-by-step flow now opens on the desk once its step has ended, and one whose saved record the runner cannot use opens as a read-only record that says why and lists its files. Google requests go through the studios' one shared Google transport, which refuses redirects and any destination Presentation Studio does not use. Known limit ([#541](https://github.com/dbbaskette/marketing-studio/issues/541)): one deck record the shared running-step check refuses, such as a desk deck started with research, stops sharing, migration previews and conversation edits for its whole workspace (lifted in 4.20.0) ([#532](https://github.com/dbbaskette/marketing-studio/issues/532), [#519](https://github.com/dbbaskette/marketing-studio/issues/519)).

Unreleased: Presentation Studio updates itself from `main`, not from release tags. Once a day it compares the commit it was installed from with where `main` is in its repository, and **Upgrade** installs `main` when they differ; no tag is read or waited for. The version is only a label: "A newer Presentation Studio is available (4.15.0 → 4.16.0)", or `main`'s commit when the version did not change. The installer keeps the commit each version came from, and a copy installed before this, whose commit is not known, is offered `main` once. Everything else stays as it was: the trusted repository, the check of what is fetched (now also that `main` is still at the commit you were shown), no hooks, the refusal while a deck works, the install beside the running one, one version kept behind `current`, rollback and offline installs. After **Restart**, the page waits for the copy it installed, so it comes back even when the version is the same. The brand skill's release setting is gone from Settings: the brand skill is installed and updated from its repository's `main`. A release saved by an older version still loads and is not read.

Unreleased: nothing is pinned to one installed version any more, and old version folders can be deleted. Presentation Studio, Harness Research, Harness Slides and Harness Brand are each reached through their stable `current` link: an update keeps one version, and a deck, a job or a setting saved before it goes on with the new one. Research started on an earlier Harness Research continues on the installed one, never asking to restore the old version, and its kept areas, section drafts and passed review stay kept. A deck's slide guidance is resumed with the runtime each resume names, and a notice that it started on another version is shown in the activity log; a brand contract an older Harness Brand exported still holds, with its notice shown. A brand chosen in Settings that named a removed version folder is found again by itself. Harness Research and Harness Slides are installed and updated from their `main` branch, with 1.3.1 and 0.19.0 the oldest accepted, and **Update the skills** offers `main` again once it moves. The brand skill is installed from its repository's `main`: there is no release to choose.

Unreleased: the Document Library keeps a file of any type. **Keep in library** now works for every upload, PowerPoint (.pptx) and Excel (.xlsx) files included, whose text the library reads so they can be chosen with **Add from library**. A file the library has no reader for, such as a picture or an older .ppt, is kept as it is and marked **Kept as a file**: it is listed with its name, type and size, can be downloaded and removed, and is not offered as a source. Libraries made before open unchanged.

Unreleased: a deck is drawn to be looked at. Whoever draws a section is told that a title over rows of sentences is not a slide: a slide shows its relation, has one large element, uses its space and, where the brand uses icons, leads each thing it names with one. What a deck says is written so that it can be drawn, and the review counts an undrawn slide, things named with no icon and a slide with nothing large to look at as findings.

Unreleased: a whole folder can be added as sources. Where a new deck's research sources are chosen, **Add a folder** takes a folder path on this computer or a Google Drive folder link and adds every document in it and its subfolders: PDF, Word, PowerPoint, Excel, text, Markdown and HTML files, and Google Docs, Google Slides and Google Sheets (every sheet). The page says how many were added and lists each one skipped with the reason. One add takes up to 200 documents, and a request now holds up to 400 files and pasted texts (was 40). PowerPoint (.pptx) and Excel (.xlsx) files can also be uploaded; the Document Library does not keep those two types and says so.

Unreleased: a deck follows the brief you give it. An agenda, key messages or goals you write are kept in your order and your words, and what you state about your subject is the position the deck takes: where research found no source for it, the slide keeps it and the notes ask you to confirm. Slides say what is true and what to do, not how a claim is known or that it should be verified, and the text check takes such hedging out. A deck that argues for something makes the argument in your organization's voice.

Unreleased: **Copy as new**, on Home and on the Decks list. Beside a deck's Open is a way to start another like it: the start form opens filled in with what it started from (the idea's notes, the uploaded or pasted document, the deck to improve or its Google link), its audience, goal, length, brand, look and research choices, with its research sources already added. Change anything, such as the goal, then Start: it is made again as a new deck, and the one copied is only read. Material that is not on this computer is named, to choose again.

Unreleased: installing or updating a companion skill brings its newest release. Once you agree, Harness Research and Harness Slides are looked up in their own repositories and installed at their newest stable release, checked file for file, instead of the version this Presentation Studio was pinned to. The pinned version is still what is installed when the newest cannot be looked up.

Unreleased: a research run that has kept nothing moves to the installed Harness Research. A training or deck is tied to the helper version it started with, so one started before an update kept that version's limits (200 entries) even after a newer helper was installed. While research has registered nothing yet, the run now moves to the installed stable release and takes what it takes; a run with saved research stays with the helper that wrote it.

Unreleased: one research run reads up to 1,000 links, or 2,000 files and pasted texts, with Harness Research 1.2.0 (was 100 and 200). Sources are registered a hundred at a time, so a long list starts quickly. An older installed Harness Research still takes 200 entries and says so when research starts.

Unreleased: research reads many documents in groups. With more than fifty readable sources, the documents are divided into groups of at most fifty and one reader per group notes what each covers and which research areas it bears on; each area's investigator is then given the fifty that bear on it most, never more. Every document is read by some agent, the research screen shows how far the reading has got, and a retry reads only the groups that did not finish. Fifty sources or fewer are researched as before.

Unreleased: links can be added from a file. Where a new deck's research sources are chosen, **Add links from a file** takes a text, Markdown, CSV or saved web page file and adds every https link in it as a source, each once. The page says how many were added, which were already there and which could not be read. Links are not counted against the 40 files and pasted texts a request takes, so a file adds as many as it holds.

Unreleased: a deck checks itself, and asks you only what is yours to decide.
- **The slide text checks itself.** After the assistant drafts the slide text, a second assistant checks it against your brief and sources and corrects it, once, before you read it. You are shown only the corrected text, with no list of findings. A rewrite after **Ask for changes** is checked once more; text already checked is never checked again, and a check that does not finish shows the text as it was written.
- **One review, one pass of fixes.** Once every slide is drawn, the deck is reviewed for text and layout by itself, before it reaches the desk, and what the review finds is put right in one pass without asking: slides with a drawing finding, of any severity, are drawn again, and wording the assistant can correct or look up (a typo, too many words, a mismatch with the brief or the sources) is corrected and its slide drawn again. The reviewer then looks at what it flagged. There is no second pass. **Review the deck** in Finishing asks again after a change, and works the same way.
- **What is left is notes.** Whatever the pass did not settle is kept under **Review the deck** as review notes, folded away, each still with **Apply** and **Skip**. Notes are **Worth a look**, never **Waiting for you**, and never keep a deck from **Deliver**.
- **Questions are for what is yours.** The assistant that corrects the wording may ask about intent, a fact that is in no source, or a choice between valid options, as one numbered question. It does not ask about anything it can look up or fix. Only an open question makes the deck wait.
- **No time limit on assistant work.** A step is no longer ended for how long it takes: ending it discarded what it had done. The step time is gone from set-up and Settings; a saved value is kept and ignored. Only the Quick scan keeps its own limit, because it falls back on an outline. **Stop** is yours, on the deck.
- **The page says what is happening.** "Checking the slide text.", "Fixing what the review found: drawing 2 sections again.", "Checking the fixes." **Your move** has the button for the move it names, **Deliver** says why when it cannot be pressed, the start uses the brand's default look unless you choose to pick one, and a working deck is read every 2.5 seconds, not every second.

Unreleased: Fable 5.2 is in the Claude Code model list, and **Fable, always the newest** now means it.

Unreleased: the assistant has 50% more time before a step is stopped. A step may take up to 22.5 minutes, not 15, the Quick scan 4.5 minutes, not 3, and the final brief of sectioned research 7.5 minutes, not 5. A limit you already saved in Settings, under Limits, keeps its value.

Unreleased: spending limits are removed. The project spending amount in Settings, under Limits, and the **Spending behavior** choice are gone, and work no longer stops or warns for what it cost. What the assistant reports is still shown as information, and saved decks open and carry on as before.

Unreleased: on the slide desk **Slides** and **Outline** sit at the start of their row, next to the slides; **Previous** and **Next** share one row above the navigator; and the Sources panel is wide enough for its file field.

Unreleased: a deck's page leads with the Brief, Plan, Make, Ship arc and **Your move**. Slide text is reviewed in the middle of the screen with the assistant's rail beside it; the slide desk keeps its side panel and shows the arc in a band above.

Unreleased: **Search and jump** (Cmd or Ctrl+K) and a Light, Dark or Auto appearance sit at the foot of the sidebar.

Unreleased: New deck's three steps each say what was chosen and open when pressed, as Training Studio's do, and the third step's heading matches its name. A deck now needs Harness Slides 0.17.0 or newer.

## Unreleased — 4.15.0

The roadmap across the top of a desk is drawn as a route: tinted as far as the work has come, with numbered marks, a line under each phase saying what it is, and a line that moves while the assistant works. Page scripts and styles are compressed and reused instead of downloaded on every open. On Marketing Studio's home a deck that waits for its look says so.

Completed research sections expose saved read-only prose before final checking. Previews name their revision and assigned sources and remain ineligible for delivery. Queued concerns save privately across reloads without changing evidence or starting work; apply actual changes through the existing explicit refresh/impact flow. Timing separates the first readable section from the checked result.

## Unreleased — 4.14.1

Idle desks check a compact change signal before reading content again. Active work keeps its existing cadence; focus and reconnect catch up immediately. Incomplete metadata checks fall back to full reads, and connection failures back off.

## Unreleased — 4.14.0

Slide-text review shows one slide at a time with a compact picker and collapsed speaker notes. Corrections, feedback and selection save privately across reloads without starting work. Earlier corrections remain available when the outline changes; approval uses only the exact validated current text.

## Unreleased — 4.13.0

New work warns and continues at its project spending amount by default. Shared settings can choose Stop and ask; saved work has an explicit, stale-safe spending choice. Old tasks keep hard-stop behavior and Carry on. Warning mode supplies a $5 budget per job, keeps smaller Quick-scan budgets and time limits, records crossings once in Activity and shows them on the desk and home. Dollar enforcement and reporting depend on the assistant. Policy saves start no work or new research.

## Unreleased — 4.12.1

Saved work publishes compact metadata for Marketing Studio’s Needs you, In progress and Recent work overview. Direct resume opens the saved editing/decision context. Metadata browsing starts no studio or provider work.

## Unreleased — 4.12.0

New section workflows preview affected research before refresh. Added sources can target selected sections; changed or removed inputs require wider invalidation. Retained investigator packets and drafts are revalidated, and assembled research still needs a fresh independent check. Wording, notes-only edits and existing section updates keep their direct routes.

## Unreleased — 4.11.0

New outline-first work keeps section contributions across retries, combines at most three at once, and gives only a timed-out contribution more time. A short final author reads the contributions; the supported independent whole-report check still gates use. Existing saved flows retain their schemas and helper versions.

Releases are published from `VERSION`. Each entry says what changes for people
making decks first, then what changes for maintainers.

## Unreleased

- New researched desk decks use one bounded saved Quick-profile scan and an editable
  slide story before research. Save without model work; approve exact retained sections,
  messages and questions before independently checked research and slide-text drafting.
  Stop/timeout keeps a usable provisional story without escalation. Existing scripts,
  selected edits and saved older flows keep their direct routes. New records use schema 5,
  refused by older runtimes. Slide-text, look and delivery decisions remain explicit.
- Share provisional-scope validation and excerpt limits with Training Studio. Research
  source permissions and the pinned companion protocol remain unchanged.

- **New deck saves your place in three real pages.** Source, Audience, and Research and
  review keep answers and source pins through Back, Next, reload and Save and close.
  Only Start begins work. Explicit discard clears the private form and keeps captured
  sources. Creation sheets have an opaque, centered form and a visible action footer.
  The desk brings the selected slide forward, folds optional status details, and puts
  secondary phone actions under More.

- **Editing keeps your place.** Slide status refreshes and autosave preserve keyboard focus
  and the caret, and composition input finishes before a deferred refresh. Library choices
  keep their confirmation in reach on a phone. The Activity log distinguishes the first
  saved result, recorded assistant/check time, queue time and time waiting for you.

- **Choose a model and reasoning level for each kind of work.** Settings now offer six
  kinds instead of Quick, Main and Complex: Quick, Research, Combining, Checking, Writing
  and Fixing. Classifying, extracting and the outline stay on Quick, research runs on
  Research and Combining, the deck review on Checking, slides and ordinary repairs on
  Writing, and escalated repairs on Fixing. Settings saved before keep their choices; until
  you save the new kinds, Research, Combining and Checking start from Main's model at
  medium reasoning. Decks already started keep the models they began with.

- **Research assistants get their evidence accepted sooner (#303).** Each research
  assistant is now told, up front, every field each source needs: the source's ID, file,
  exact origin and permission are filled in for it, and it is told what to add (who
  published the source, whether its capture is full or partial, and its date only when
  the source states one). When it hands back evidence with problems, it is told all of
  them in one short list instead of one at a time, so research takes fewer assistant
  turns. The assistant that combines the evidence is told the exact shape of the report
  and brief it returns, and the independent check is told what each part of its review
  takes; each is told everything to correct at once too, and the check now corrects its
  review inside its own job instead of the research failing afterwards. What is accepted
  is unchanged: nothing Harness Research refuses is accepted.
  Maintainers: `source_outline` (from `research_contract.source_outline`, read from the
  pinned helper's schema) is in each investigator's and serial author's research-task
  input, with `synthesis_outline` for the synthesis and serial author and
  `review_outline` for the review, and the job's text says to build from them. The worker tools'
  research-json check (`research_contract.check_json`) gathers every studio check and
  `packet_problems` (evidence) or `compose_shape` and `synthesis_problems` (synthesis)
  before the pinned helper, which runs as before when they find nothing; a review job's
  artifact now carries its `review_template`, and `review_problems` checks it in the job.
  See `docs/research-synthesis.md`.

- **See what the assistant is doing, and what it did (#294).** Each assistant job
  working now shows its name, when it started and its latest action as "Now: …", and
  **Show activity** opens everything it has done so far, newest first, with times; the
  research panel shows the same while it collects evidence, combines findings and
  checks sources. A deck's **Activity log**, on its screen and on the desk, lists each
  finished job newest first with how it ended (finished, failed, stopped, out of time
  or a limit) and its lines, whether the deck is still working, finished or stopped. A
  deck with none says "No activity recorded yet." Only the plain lines are kept: never
  the brief, sources or the assistant's raw events.
  Maintainers: `studio_core.activity_log` keeps a running job's lines with their times
  (200 a job) and appends each ended job to the deck's `work/activity-log.jsonl` (the
  latest 200 jobs, never committed) under the files lock, after the job, and a log that
  cannot be written never changes how the job ends. `run.workers[]` now carries `now` and
  `count` in place of `lines`, so a poll stays small: `GET /api/activity?path=` reads the
  log's headers, `&entry=` one finished job's lines and `&job=&since=` one running job's
  lines from the `since`th on, which the page asks for only while its Show activity is open.
  `ui-kit/activity.js` draws the lines and the log for every studio, keeping focus, what is
  open and the list's scroll as the page redraws. The event readers moved from
  `shared_runner.agents` to `studio_core.agent_events`. Jobs after research that finished
  in parallel show in Assistant jobs now again, not in the "Research is ready" panel.

- **A Google Slides link in the shared source panel now reads (#292).**
  Decks were read through the Google Slides API, which a gcloud sign-in cannot call
  without a quota project, so pasting a deck's link failed with "lacks access" even
  when Google Drive could open it. Now the deck is exported through Google Drive as
  PowerPoint and its titles, text, tables, groups and speaker notes are read slide by
  slide, in presentation order. Slide choices, the 1–200 slide limit and the
  "changed while being read" refusal stay as they were. A source saved earlier still
  opens from its stored capture; changing its slide choice matches the earlier slides
  only while the deck is unchanged, and otherwise says so and keeps the earlier
  capture. When Google refuses, the message says why: an API not enabled for the
  sign-in's project, a sign-in missing Drive access (with the command to fix it), a
  file this account cannot open, or a deck larger than the 10 MB Google Drive
  exports, which is better uploaded as a PDF.
  Maintainers: `studio_core.pptx_slides` reads the export with `zipfile` and expat
  (size-capped parts, no DTDs or entities); `google_reference.capture` takes
  `previous` and `slide_choice` resolves `slide-<n>-<digest>`, `slide-<n>` and
  earlier identities; `google_api.Client.export_presentation` replaces
  `presentation`, `slides.googleapis.com` is no longer an allowed destination, and
  `refusal` reads a 403's `error.status`, `errors[].reason` and `details[].reason`.
  A failed slide or tab re-choice in `research_sources` now keeps the ready capture.

- **Research from a source with extra spaces finishes (#295).** When a source's
  text had double or trailing spaces or several blank lines, as Google Slides decks
  often do, research stopped after synthesis with "harness-research refused: Source …
  capture differs from the accepted asset inventory". The source was registered with
  Harness Research as it came, while the assistant read and quoted a tidied copy. Now
  the tidied text is registered, so the two match. A deck that stopped this way
  recovers with **Try again**: its checked investigations are kept, and only
  synthesis and the independent review run again. Sources that were already tidy are
  registered unchanged.
  Maintainers: `research_session.Workflow.asset` registers and offers
  `capture_text(text, kept)`, which is `shared_runner.worker_tools.tidy(text)` unless
  that source's own kept copies (`kept_copies`, at
  `sources/collection/<area>/<attempt>/<capture file>`) hold only the untidied text.
  Registration runs on every start, and Harness Research's `asset source` re-hashes
  `capture_sha256`; intake, the input fingerprint, the research basis and capture
  file names still come from the text as it came.

## 4.9.0 — 2026-11-03

- **Released with Marketing Studio 4.6.0.** Installs pin Harness Research 1.1.0 and
  Harness Slides 0.16.0; the brand skill needs 0.14.0 or newer. Presentation Studio
  4.9.0; guidance needs runtime 4.9.0. This changelog was started on 2026-10-30, so it
  lists the changes since then; the desk and the other changes since Presentation
  Studio 4.5.0 are summarised in Marketing Studio's
  [release notes](../../docs/release-notes.md).

- **Every delivery keeps its receipt, and the desk keeps your focus and your edits.**
  The **Delivered** card lists every revision with its format and time, and opens
  each one: **Open in Google Slides**, or **Download revision N** while that
  PowerPoint file is still kept beside the deck. A Google delivery no longer takes
  the last PowerPoint file away. **Send to Google Slides** asks first, in a sheet
  that says what goes and as which revision, on the desk and on a gated deck's
  screen alike; both list every revision. The card also says whether the
  Document Library kept the deck, from which deck revision, and that the library
  counts its own revisions. Home and Decks say where a deck went in words, with
  its link as a button. **Add from library** never offers the deck's own
  delivery. **Keep in library** now keeps pasted text too. After **Skip**,
  **Apply**, **Deliver** and **Add the pasted text** the focus lands beside what
  changed, and each Apply and Skip is named for its proposal. Finishing keeps
  the slide at its width on a desktop and opens as a sheet on a phone, its
  heading focused and Tab kept inside it; Escape closes it. Toasts sit over the
  sidebar's foot on a desktop and over the bar of screens on a phone, clear of
  the page's controls. Opening **Brand check** no longer turns
  warnings into things that wait for you. A change on the Outline tab that is
  not saved is listed before you deliver, said on its slide, kept when the
  outline is read again, and **Deliver** waits until you save or discard it.
  The Outline tab has its own sentence and names **Move up**, **Move down** and
  **Remove** on each row.

  For maintainers: run['revisions'] entries record `sha256`;
  `deliver.receipt_file` and `deliver.receipts` read them, `/api/download` takes
  `revision`, and `deliver.record`/`again` leave `deck.pptx` in place.
  `deliver_again` keeps the deck in the library as `_deliver` does. The desk view
  adds `receipts` and `own_library`, and `desk_library` refuses the deck's own
  document. `/api/desk-source` takes `library` with pasted text. #257.

- **The slide text and the look pause say what they ask, and drop nothing.**
  **Approve text & design deck** is the toolbar's filled action. A change typed
  in **Changes to slide text** is never lost: Approve asks whether to send it
  first or approve without it. Each slide's title, points and speaker notes can
  be corrected in place and approved with no assistant job, and **What the
  research found** is folded above the text. The looks are a proper radio group,
  with the brand's default chosen until you pick another. Home, Decks, the toast
  and the header say the same stage: "Waiting for you to approve the slide
  text.", "Waiting for you to pick the look.", "Ready to deliver." and
  Delivered. A deck shows one waiting toast at a time, and none once it is
  decided. The Home badge counts decks only, as the greeting does.

  For maintainers: `Drafting.slideContent` (shared) takes `edits`, `onEdit` and
  `toolbar`, and its node has `decide`; `DeckPanels.lookPicker` (shared) has a
  roving tabindex and `preselect`. The engine's `_waiting_words` gives a desk
  deck's waiting sentence. #256.

- **A library document beside your document stays a supporting source.** When
  a deck from a document has documents chosen from the library, the outline is
  written from your document alone. The library documents go to it under their
  own label, as supporting sources, and the classification lists only your
  document. A library choice that is missing or was removed from the library is
  refused before anything is made. New deck takes at most 40 documents from the
  library; at 40, **Add from library** waits and says why.

  For maintainers: `outline._document_texts` reads `intake.theirs`, and
  `_supporting_texts` adds the pins as "Supporting source: …" inputs. The
  engine's `_show_classify` lists `intake.theirs`. `studio_core.document_library.context`
  gains `picks` (the shape alone) and `snapshots` (each pick read and checked),
  and `pin` uses them. The engine reads every pick before `decks.create`, and
  `/api/decks` answers 400 for a malformed pick. `research.js` takes an optional
  `libraryFull` adapter hook. Part of #255.

- **Research choices are checkboxes that say what will happen.** **Research
  first** is now a checkbox, as other independent choices on a form are, and a
  screen reader announces it as one. Under **Search for additional external
  sources**, the line now says what research will read as the box stands:
  "Only your sources are used. Tick to also search the web." when it is not
  ticked, and that the public web, or only your approved sites, is searched too
  when it is. It no longer reads as a second, contradicting option.

  For maintainers: `settingsStep` draws Research first with `StudioLists.tick`
  (`research-first`). `ui-kit/research.js` takes an optional `policyHint(state)`
  adapter hook for that line; studios that do not pass it keep the shared
  summary. Closes the Presentation Studio row of `docs/design/form-choice-audit.md`
  for Research first. Part of #255.

- **One name for each kind of deck, and for its brand.** Home's **Start a
  deck**, a deck's header and the Decks filter now say **From an idea**, **From
  a document** and **From an existing deck**, the names New deck asks with (An
  idea, A document, An existing deck). "Start from scratch", "From scratch" and
  "Redesign an existing deck" are gone; an existing deck covers every level,
  not only a redesign. The look and the look pause name the brand as New deck
  does, for example "Made in Example Co (light)", not by its ID.

  For maintainers: `ROUTES` in `app.js` holds the one name per route, and
  `routeWords` and the Decks filter read it. `madeIn(brand, variant, fallback)`
  names a brand from Set-up's brand list and falls back to the runner's
  `made_in`; the deck is drawn again when Set-up's brands arrive after it.
  Part of #255.

- **The start's sources match the desk's Sources card.** With **Research
  first**, **Your sources** on New deck now offers **Add from library**, and a
  file chosen there offers **Keep in library** (the default) or **Only this
  project**, as the desk does. A library document chosen at the start is
  copied into the deck as a source when it starts, and counts as research's
  own material, so no other source is needed. On the desk, the Sources card
  lists every source research and the words jobs read: the sources given at
  the start say "given at the start, for research", and the card's count
  matches the Research card's. The words jobs and speaker notes now read those
  sources too. A library document beside a deck's own document is never taken
  for it, or classified as it.

  For maintainers: `/api/decks` takes `library` ([{id, revision}]) with a
  researched deck from an idea or a document. It is pinned with `context.pin`
  before the deck runs, all or none, and is part of the start's receipt.
  `/api/research-sources` goes through `runner/source_keep.py`, which takes
  `keep` with a file capture and `library-keep`, as Training Studio's does. It
  uses `desk_actions.library_upload`, so the start and the desk keep one
  library document for one file. The desk view's `sources` adds
  `research_input` entries from `research_sources.document_entries`.
  `intake.document_taken` and `classify_work` skip library pins.
  `ui-kit/research.js` takes two optional adapter hooks, `library` (an Add
  from library button) and `extra` (a node under the list); other studios are
  unchanged. Part of #255.

- **The New deck heading hides what scrolls under it.** The sheet's sticky
  heading was slightly see-through, left a gap above it, and was drawn under
  choices such as **Pick it when the samples are drawn**, so text showed
  through it at every width. It is now opaque in light and dark, reaches the
  sheet's top and sides, and sits above those choices. Every sheet with a
  heading, in Blog Studio and Training Studio too, gets the same fix.

  For maintainers: `ui-kit/style.css` adds `.sheet > .sheet-heading:first-child`
  (negative `top` and margins equal to the sheet's padding, `z-index: 2` over
  `.seg-option`, and the sheet fill over `--paper`). The `.sheet-heading` rule
  itself is unchanged. Part of #255.

- **Start a deck with Research first again.** With **Research first** on,
  **Start** did nothing, for a deck from an idea or from a document, with
  sources or without. It now starts the deck, and its research runs. With no
  readable sources and no additional external search, the sheet says "Add
  readable sources or allow additional external search before starting." under
  the sources and puts the focus in the box for links.

  For maintainers: the start sheet checked research in a problem line that only
  the old research chooser drew. The shared source editor now has it beneath
  it. `page_harness.js` loads `research.js` when a plan says `research: true`,
  as the real page always does. It also finds boxes inside their labels, has
  `replaceWith`, and its snapshots say `focusKey`. Part of #255.

- **A delivered deck's PDF in the Document Library.** After delivery, the
  library keeps the deck's PDF beside its slide Markdown. The PDF is the one
  Harness Slides already rendered of the delivered deck, and drew its slide
  pictures from, when the deck was last previewed. It is kept, and the Sources
  card says **PDF saved**, only when it still matches the deck delivered.
  Nothing is rendered, uploaded or installed for it. Otherwise the card says
  **PDF needs export** and why: the deck was delivered on another computer, the
  deck is your own at **Selected changes**, or the PDF changed. **Keep in
  library again** uses this computer's files only. It uploads nothing to Google
  and runs no slides tool or assistant.

  For maintainers: `deliver.json` records `deck_sha256`, and each whole-deck
  round records `pdf`, the hash of the preview's `deck.pdf`.
  `library_keep.rendered_pdf` checks both against the last round, the
  preview's `preview.json` and its `deck.pptx`. `Library.retain` takes
  `pdf={'state': 'saved', 'data': ...}` and keeps it as `content.pdf`. The
  slides stand-in's render is now a PDF of its deck, with `%%EOF`. Closes #237.

- **Keep in library or Only this project, for a file added on the desk.** The
  Sources card's **Keep the file** choice comes before the file picker.
  **Keep in library** is the default and also saves the file in the Document
  Library on this computer, for any studio to use. **Only this project** keeps
  it with the deck only. The deck's own copy is the same either way, and
  neither choice shares anything. If the library can't keep the file, the card
  says so and the deck keeps the source. Pasted text stays with the deck.

  For maintainers: `/api/desk-source` takes `library` (true or false) with a
  file, and the answer's `library_upload` is `{state: 'kept', id, revision}` or
  `{state: 'failed', problem}`. Presentation Studio's part of #238.

- **Start a deck from its source and goal, and see its stops before Start.**
  New deck now asks what the deck starts from, with the brief, the document or
  the deck itself, then the audience and goal, then research and settings. The
  brand, variant, output and assistant start as your defaults under **Brand,
  output and assistant**. **What happens after Start** lists, from your
  choices, research when asked for, **Approve the slide text** wherever slide
  text is drafted, the look to pick or the brand's default, then reviewing the
  deck and delivering. The "stops once" promise is gone from the sheet and from
  Home. Changing the kind of deck keeps everything typed and chosen, research
  and where it may look included, and each kind keeps its own file. Saved decks
  keep their decisions and run nothing again. A document's research sources
  still say the document is included, and the document picker still takes PDF
  files.

  For maintainers: the start-form code in `deck-desk.js` (`start`,
  `sourceStep`, `goalStep`, `settingsStep`, `roadmap`) builds the list from the
  route, level, research, reading and look; `chooseRoute` in `app.js` no longer
  resets research and keeps each kind's file and link.

- **Review and change one slide at a time on the desk.** The Slides tab is a
  workbench instead of one long form. A navigator lists every slide with its
  picture, number, title and what it needs, and reaches any slide at once on a
  desktop or a phone. The slide chosen shows its picture first, then what the
  brand check and the review found on it, each once, with a proposed fix to
  apply (priced first) or skip, then its words, speaker notes and note; its
  caveat and source are folded. A short summary says what blocks delivery, what
  waits for you (including slides a stopped whole-deck note did not redraw) and
  what is only worth a look, each linked to its slide, and what Deliver will
  use. The whole-deck note is a folded, secondary action that says it redraws
  every section. The slide chosen and words not yet saved stay through the
  Outline tab, Finishing, History, Deliver and a reload. A synthetic eight-slide
  deck at 390px went from about 11,350px to about 2,650px tall. Approval,
  delivery, revision binding and every redraw's scope and price are unchanged.

  For maintainers: the workbench is drawn in `deck-desk.js` (`slideParts`,
  `summaryPart`, `navigatorPart`, `slideCard`, `foundOn`, `marksOf`) from the
  desk view alone; the slide chosen is kept per deck and in `history.state`
  (`deskSlide`, `deskNumber`). No route or server gate changed.
