# Infographic Studio conversation and CLI contract

The same validators power the browser and native commands. Application code is
Python 3.11+ with the standard library. Commands print JSON, exit 2 on a refused
request and preserve saved work. Use the current revision from `show`/`inspect`;
never assume it stays unchanged after another tab or assistant action.

## Start with supplied information

```sh
python3 runner/studio.py status
python3 runner/studio.py computer
python3 runner/studio.py setup --workspace /absolute/empty/infographic-workspace
python3 runner/studio.py create 'Restart one instance' --direction direct --preset digital
python3 runner/studio.py source PROJECT_ID --file /absolute/notes.txt --expected-revision 0
python3 runner/studio.py inspect PROJECT_ID
```

Paths above are examples; choose an explicit content folder outside this application.
`serve --open` uses the same saved workspace. `status` does not initialize anything.
Text, Markdown and CSV are UTF-8; URLs remain references. Source bytes and normalized
text are immutable, hash-identified local files. Browser upload is limited to 1 MB;
native source capture allows 16 MB. CSV is never automatically typed:

```sh
python3 runner/studio.py csv-preview --file /absolute/table.csv
python3 runner/studio.py source PROJECT_ID --file /absolute/table.csv \
  --selection /absolute/confirmed-selection.json --expected-revision REVISION
```

Selection JSON is exactly `{"confirmed":true,"sha256":"PREVIEW_HASH","rows":[1,2],
"columns":[{"name":"Count","type":"number","unit":"requests"}]}`. Row numbers
refer to data rows after the header. Types are `text`, `number` or ISO `date`.
Choose exact rows/columns with the user; don't infer types, units or missing values.

`edit-brief ID --file brief.json --expected-revision N` edits the complete existing
brief. Preserve its fields; change title, audience, purpose, must_show `[{id,text}]`,
locked_words, exclusions, direction or preset explicitly. A change to the title alone is a
rename that clears nothing: the story, page, checks, visual review and approval move to
the new revision, and `approval.carried` names the revision the person approved. Its
earlier approved files keep the old title and stay unchanged; `export ID --expected-revision REV`
prepares files with the new title on this computer. After a rename, export; don't run
`check` first: no rendered page matches the renamed revision yet, so the checks would come
back incomplete and the approval would be cleared. Any other change keeps the story, page
and artwork built from the earlier brief and marks each out of date in `stale`
(`{"stories": {"because": "brief", "revision": N}, ...}`; captured facts stay current),
and clears the approval, so tell the person and ask before saving when they exist. Each
out-of-date part is then updated (`suggest --fresh` for facts and stories,
`refresh-page` lays the page out again locally, `art-direct` writes new art direction) or
kept as it is (`keep-stale` with `{"part"}`, only when the person chooses it). A mark is
cleared only explicitly (runner/stale.py): by Keep as it is; by making the whole part again
(a new set of facts or stories, from Find the story or the native `facts`/`stories` actions;
the page laid out again by `refresh-page`, `layout` or `visual-layout`; new artwork made
after the mark and placed on the page); or when nothing of the part is left. Revising one
story, choosing a story, a new art direction, editing a text element, placing the same image
again, restoring a revision and every desk operation from this conversation leave it. Approve,
export and Google delivery are refused, naming what is out of date, until no part is. A
replaced or removed source drops only the facts that quote it, named with why under
`stale.facts.dropped`, and the stories and page built on those facts; every other fact is
kept and marked. Earlier revisions remain.

Page sizes come from one table (`contracts.PRESETS`, served to the page by `/api/status`
as `sizes`): `a4`, `letter`, `digital` (1080 × 1350) and `poster` (1200 × 2160) are portrait; `widescreen`
(1920 × 1080, 16:9) and `social` (1200 × 628) are landscape and laid out across the page.
A social card suits one or two short blocks at the brand's smallest readable type; the page
says so where the size is chosen, and a longer story is refused as too dense.

## Desk operations for this conversation

The checked way to save work written here (`runner/desk_chat.py`), as Presentation Studio's
desk works: `desk show ID` reads the desk and lists `targets` (`facts`, `stories`,
`story:<id>`, `art-direction`), what is `stale` and the newest conversation `submissions`.
`desk context ID --target TARGET` answers the exact `inputs`, the native `instructions`,
what to `return` and an `expected_basis`. `desk submit ID --file submit.json` takes
`{"kind", "target", "expected_basis", "payload"}` (kinds `facts`, `stories`, `story` and
`art-direction`); payloads are `{"facts": [...]}`, `{"stories": [...]}`, `{"story": {...}}`
keeping its id, or `{"direction": {...}}`. Only the person keeps out-of-date work as it is,
on the page; the conversation never clears that mark. The same native checks
as the actions below apply, and a save lands only on the inputs its context named: any
change since is refused (read context again). Saving never approves, chooses a story,
builds, renders, delivers or starts an assistant, research or image provider, and it is
refused while the page's own work runs (it takes the same one-at-a-time slot). The page answers the same at `GET /api/desk-show`,
`POST /api/desk-context` and `POST /api/desk-submit`.

Long page actions (`suggest`, `build`, `art-direct`, `image-start`, `inspect-images`,
`revise-story`, `revise-art`, `repair`, `refresh-page`, `approve`, `review`, `export`,
`google-deliver`) answer the page at once and run in the background, one at a time per
infographic, with progress; a restart shows interrupted work and what to do next. Stop is
offered only where stopping leaves nothing half-done: approval with its files, a review with
its checks, preparing approved files and a Google delivery finish once started (a delivery
reports what was sent; reconcile checks it read-only). Once Stop is asked nothing more of
that work is saved. The CLI runs them in its own process as before.

## Author directly in this conversation

`facts ID --file facts.json --expected-revision N` accepts an array such as:

```json
[{"id":"f1","statement":"One instance restarts while others serve.",
  "value":"One instance restarts while others serve.","unit":"","status":"supplied",
  "evidence":[{"source_id":"CAPTURED_ID","start":0,"end":46,
               "quote":"One instance restarts while others serve."}]}]
```

Offsets above are illustrative: calculate exact Python Unicode character positions
in the captured normalized text; do not copy guessed offsets. Numeric facts retain
literal `value`, explicit `unit`, `period`, `denominator`, `conditions`, `uncertainty`
and located evidence. Unknown context is an empty string. Derived values use
`calculation:{operator,operands}` with `sum`, `difference`, `ratio` or `percent_change`;
all operand IDs, units and exact arithmetic are checked. Supplied-only facts have
`status:"supplied"`. Missing numeric context blocks misleading charts.

`stories ID --file stories.json --expected-revision N` accepts one directed or
one to three suggested/hybrid stories. Each has `id`, `headline`, `takeaway`,
`rationale`, `qualifications:[]`, `omissions:[]` and one to five `blocks`:

```json
{"id":"b1","kind":"concept","title":"One at a time",
 "text":"The other instances continue serving.","fact_ids":["f1"],
 "required_ids":[],"illustration":true,
 "illustration_role":"Show one restarting instance beside two serving instances."}
```

Kinds are `comparison`, `process`, `timeline`, `numbers`, `parts`, `concept`.
Comparison and parts blocks can describe ideas or components without measurements:
set `quantitative:false` for these unscaled explanations. Set it to `true` for
numeric comparisons or measured proportions; units, periods, denominators and
conditions must then be comparable. Number callouts always need numeric values.
Older blocks without the flag keep their numeric chart behavior when they refer
to numeric facts, and descriptive-only comparisons/components stay qualitative.
Mixed numeric/text facts need an explicit qualitative choice; they never silently
become chart data. No conversion invents a count, percentage or measurement.
Preserve user-required ideas and exact wording. Hybrid cannot omit requirements.
The browser's `suggest` asks a confined assistant to author the same two arrays;
a conversation authors them directly, avoiding a nested planning job.
`--automatic` selects the first valid recommendation; it never approves a page.
An unsuccessful native planning response is saved privately, bound to the same
source, brief and project revision. Repeating `suggest` revalidates that response
locally; use `suggest ID --fresh --expected-revision N` only when you intend a new
assistant request. The action JSON equivalent is `"fresh": true`.
**Use saved plan** sends `"saved_only": true` and can never start an assistant
request. If the same check already failed, Story shows the reason and offers
source review or an explicit new request. Descriptive blocks can keep a uniquely
quoted small count in words as text when it matches the proposed number and
unit. Charts and calculations still require literal numeric evidence. Manual `facts`
and `stories` adoption remains strict: it requires literal values, exact captured
locations or reproducible calculations rather than generated-field normalization.

## Compose and edit

```sh
python3 runner/studio.py select ID --story-id STORY --expected-revision N
python3 runner/studio.py brand ID --file /absolute/shared-brand-contract.json --expected-revision N
python3 runner/studio.py layout ID --arrangement stack --expected-revision N
python3 runner/studio.py preview ID --expected-revision N
```

Brand input is the selected installed brand's shared schema-1 contract with explicit
font family and hexadecimal canvas/text/heading colors, not a slide template.
The browser can pin the shared Marketing Studio selection explicitly. Missing fonts
block output. No font, brand or companion is automatically installed.

`build ID --request-id UNIQUE_ID --expected-revision N` performs explicit layout,
renderer preflight, precise art direction and selected-provider generation when the
story calls for artwork. Read `computer` and disclose the account usage first.

Use `--preset poster` for a tall page. This is the default in the new project form. The CLI keeps A4 when no preset is supplied. Use `--art-mode technical` for illustrated, editable systems and processes, or `--art-mode data` for exact native charts. Neither sends an image request. A saved page can be reflowed locally with `visual-layout` and `"poster":true` after confirming the layout change with its creator. This creates a new draft from the saved story and retains the earlier revision in History.

The desk prefers **Editable with illustration** for eligible explainers with short labels. **Editorial poster** includes the lettering in the image. Use `--art-mode editorial` for that full-page image, including the copy and source names. On the CLI, omitting the option uses editorial for eligible illustrated proposals and keeps local proposals local. Explicit `--art-mode story` follows the proposal. The editorial poster requires human comparison with the transcript and `review --copy-checked` before approval.
Use `--art-mode diagram` to skip generation, or `--art-mode illustrated` to request a
focal image for a qualitative block. The action JSON field is `art_mode`. With a saved
layout, omit the flag. A local refresh retains the layout’s illustration choice and
reuses available artwork. Document graphics selects the image provider independently of the writing
assistant. The `computer` command names the effective provider, the Gemini model
when configured, and which account or key an image action will use.

`edit-text ID --element-id ELEMENT --text 'Replacement' --expected-revision N` changes
one named editable label and preserves every other element. It refuses unreadable
fit and changed locked wording. `revise-story` takes `--story-id`, optional `--block-id`
and `--instruction`; a named-block revision refuses any outside-scope change.

`revise-art ID --change 'Exact correction' --preserve 'What stays' --request-id UNIQUE
--expected-revision N` sends the original owned image as a reference. Text/chart
marks remain compositor-owned. The advanced `action` endpoint also accepts
`image-brief` with self-contained direction and optional `edit:{asset_id,change,preserve}`,
`image-start` with provider/brief_id/request_id/operation/parent, `compose-image`
with asset_id, and `art-direct`. Read `runner/image_brief.py` only when authoring a
precise image brief directly: include style, reading_order, acceptance and objects
with id/region_id/count/description/relationships/preserve. Never use inaccessible
file paths or generic decorative prompts.

## Review, approve, export and recover

An editable layout includes pictograms, connected process
stages, component maps, comparisons and source-exact numeric marks. New story
blocks describe `visual:{nodes,links}`. Each concise node has `id`, `label`,
`caption`, a supported `icon` and captured `fact_ids`; each link names `from`,
`to`, a short `label` and the facts supporting that relationship. Numeric charts
can use `visual:null`. Keep paragraph summaries short; the diagram carries the
explanation. Existing proposals without visual metadata remain readable.

For an existing text layout, `visual-layout ID --expected-revision N` rebuilds and
previews a native diagram draft locally, without another assistant or image call.
The page offers **Rebuild visual layout**. Sources and earlier revisions are kept;
required illustration regions still need their planned artwork before approval.

```sh
python3 runner/studio.py inspect-images ID --expected-revision N
python3 runner/studio.py check ID --expected-revision N
python3 runner/studio.py review ID --export-id EXPORT \
  --observation 'Inspected the actual page at intended size and verified the relationships.' \
  --expected-revision N
python3 runner/studio.py check ID --expected-revision N
python3 runner/studio.py approve ID --expected-revision N
python3 runner/studio.py export ID --expected-revision N
```

Image inspection stages actual composed PNG and original artwork; it returns
located observations and corrections, never approval. If multimodal capability is
unavailable, the user can inspect the actual page and record a manual review.
Checks require current coverage, facts, actual font/layout/asset measurements,
visual review and brand/accessibility. Only explicit user approval authorizes the
`approve` action; assistant tool success is not authorization. Final exports bind
that exact approved revision. `export --draft` is explicitly labeled unapproved.

The page combines local steps the person has already authorized. In action JSON,
`review` and `inspect-images` accept `then_check: true` to run the checks against the
review just recorded; `approve` accepts `then_export: true` to prepare the approved
files locally straight after. A refused check keeps the review; a failed preparation
keeps the approval and reports `problem`, and `export` retries it. Neither combined
step starts an assistant, image provider or Google write.

After the approved files are prepared (`approve` with `then_export`, or `export`), their
accessible text and PDF are kept in the shared Document Library as an Infographic,
read from the saved files against their hashes. The `approve` result's `library` says
how that went, and `inspect ID` reports it under `library.kept`. A failure never undoes
the approval or the files. `library-keep ID --export-id EXPORT --expected-revision N`
retries it from the saved files alone; it is refused unless that export is the
approved, visually checked current revision, and it never renders, uploads or starts a
provider.

For a crowded page, use the read-only `fit-story` action with the current ID and expected revision.
Show any proposed caption cuts before using `build --art-mode shorten` on that revision.
To keep all the text, offer `build --art-mode multipage` for stories with at least two sections.
Both produce editable local drafts and preserve the chosen story. If one section still cannot fit,
edit it or select a larger page size. Review every page before approval.

Exports are immutable PNG, PDF, SVG and accessible text. Multipage PDFs keep section breaks
across two to five pages. PNG and SVG are continuous. Google Docs delivery requires one page.
The entire editorial poster stays raster. In native layouts, text and chart marks remain editable. Font
licenses/availability affect portability; no font binaries are exported. Export
retry reads the existing verified delivery and never regenerates an image.

`history ID` lists immutable versions. `restore ID --revision OLD --sha256 HASH
--expected-revision CURRENT` creates a new revision without restoring approval.
`action ID --file action.json` provides the full checked API. JSON always contains
`action`, `expected_revision` and only that action's fields (see `runner/api.py`).
A `compare` action takes `before` and `after` revision numbers. It answers in words
(`changes`, each `what`/`before`/`after`; `same` and `since` when nothing visible changed)
and keeps the differing saved fields under `advanced`.

`expected_revision` is always the saved revision. When you tell the person a number, use
the page revision instead: `inspect` reports `page_revision` for the project, each
delivery, Google delivery, history entry and kept Document Library entry (whose own
`revision`, like every studio's, stays the saved revision), and `approval_words`. A restore
always starts a page revision of its own. Checks, reviews and
approvals save revisions of their own but leave the page as it was, so they keep the page
revision the person reviewed.

`inspect ID` reports pending/unknown image intents even if later content edits
invalidated the visible attempt array. It never resubmits. Cancel with
`image-cancel ID --request-id REQUEST --expected-revision N`; local adoption is
revoked, while remote cancellation and charges can remain unknown. A repeated
request identity cannot spend again. A new explicit attempt needs a new identity.

When completed Codex artwork is found for the exact recorded worker thread,
`inspect` offers local recovery. Use **Recover saved artwork** on the page or
`image-recover ID --request-id REQUEST --expected-revision N`. This collects,
composes and previews already saved output; it never executes an image worker.
The original result receipt remains immutable, with a separate recovery receipt.
Cancelled, incomplete, linked, invalid or stale output cannot replace current work.
New image intents instruct the worker to make one request, without self-directed
variants or corrective generations.
`repair ID --request-id UNIQUE --expected-revision N` applies a specific recorded
art correction or a layout alternative, within a shared two-attempt automatic
repair budget. Smaller/manual revisions remain possible afterward.


## Follow-up sources and delivery

Local previews never start providers:

```sh
python3 runner/studio.py source-preview --file /absolute/material.docx
python3 runner/studio.py remote-preview --kind google-doc --url https://docs.google.com/document/d/ID/edit
python3 runner/studio.py remote-preview --kind url --url https://public.example.com/page
python3 runner/studio.py source-import ID --capture-id PREVIEW --expected-revision REV
python3 runner/studio.py source-show ID --source-id SOURCE
python3 runner/studio.py handoff-inventory --root /absolute/blogs --studio blog
python3 runner/studio.py handoff-preview --root /absolute/blogs --studio blog --file ITEM/DRAFT.md --expected-sha256 HASH
python3 runner/studio.py library-browse --query capacity --kind blog
python3 runner/studio.py library ID --file picks.json --expected-revision REV
python3 runner/studio.py library-update ID --document LIBRARY_ID --revision N --expected-revision REV
python3 runner/studio.py research-task ID --source-mode selected
python3 runner/studio.py research-preview ID --case /absolute/reviewed-case --source-mode selected
```

When a preview names extraction gaps, inspect them before adding
`--acknowledge-warnings` to `source-import`. Use `--replace-id SOURCE` for an explicit
refresh. The raw and normalized capture, locations and origin revision are immutable;
adding or replacing a source keeps the facts, story, page and artwork built from the
earlier sources, marks them out of date and clears the approval, so tell the person and ask
first when they exist. Google Docs and Slides links use the existing default Google sign-in. `--account` is optional for a deliberate override; import and delivery do not ask for email. Shared Marketing Studio output selects the initial delivery choice. Google tab/slide selection uses repeated
`--tab TAB_ID`, or `--tab slide-2` for the second slide of a deck; leaving it empty includes all tabs or slides. Pasted links do not trigger a fetch.
Google Slides decks are read through Google Drive as a PowerPoint export (titles, text,
tables, groups and speaker notes, in presentation order), never through the Google
Slides API. Google Slides API slide IDs (`#slide=id.…`) are no longer accepted as a
choice: name slides by number instead. When Google refuses a read, the message names
the cause: a service not enabled for the sign-in's project, a sign-in missing Drive
access, a file this account cannot open, or a deck larger than Drive exports (10 MB).

`library-browse` lists the shared Document Library and chooses nothing. `library` takes
a JSON list of `{"id", "revision"}` from it: every revision is checked (present, readable,
matching its hashes) before the infographic changes, then all are captured as `handoff`
sources in one new revision, or none are. The source keeps the library's readable
Markdown and an upload's original bytes, with `provenance.library` naming the ID,
revision and hashes, so the infographic keeps working if the library changes. Like any
source change it keeps the facts, story, page and artwork built from earlier sources,
marks them out of date and clears the approval, so tell the person before adding to work
that has them. A revision with extraction gaps
is refused until the person has reviewed them and you add `--acknowledge-warnings`; the
gaps stay with the source. A document already chosen is refused, and so is this
infographic's own kept export (`inspect ID` names it as `library.own`): its approved
page cannot be a source for its own facts. `inspect ID` lists
`library.sources` with each one's newest revision on this computer and a `state`
(`current`, `update`, `unreadable`, `not-here` when it was added on another computer,
`no-library`). `library-update` takes exactly `--revision N`, only when it is newer than
the pinned one and only when asked. Both are refused while a
page action, an image request (pending or uncertain) or research is running. Neither
starts research, grants web access, changes research settings or sends text to an
assistant.

After current checks, visual review, user approval and final local export:

```sh
python3 runner/studio.py google-deliver ID --expected-revision REV --export-id EXPORT --request-id UNIQUE_REQUEST
```

Use optional `--folder FOLDER_ID` for a checked explicit destination. Creates a new Doc;
no source write or permission change. PDF remains the exact local render. The Doc has a
page image with alt text, editable text and source notes; Google conversion fidelity is
checked in Docs. A repeated request never blindly resends. Use the original saved values
plus `--reconcile` after uncertainty, including after a local edit; result stays historical.

`team --operation status|connect|sync` reads the local copy or explicitly connects/fetches.
`action ID --file JSON` supports `team-preview` with `export_id`, `include_editable`,
`source_ids`, `asset_ids`; it returns exact files, `inventory_digest`, `expected_head`,
`expected_connection`, `expected_claim`. `team-share` adds those returned values and
`confirm_private: true` for private content. Use the current expected project revision.
Never infer permission to share sources/artwork from importing them. Prompts/job records
are excluded. Native defaults store `team_email`; the name comes from shared settings.

`team --operation claim|take|retry --file JSON` accepts the explicit action fields:
claim/take use `id`, `expected_head`, `expected_claim`; handover adds `new_owner` to claim;
retry uses `expected_commit`. A foreign driver is read-only for sharing until explicit
claim takeover. Local draft edits remain local. A claimed editable import keeps missing
unselected inputs honest, strips approval/checks/jobs and preserves any existing local copy.
