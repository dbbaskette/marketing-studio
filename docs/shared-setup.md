# Shared studio setup

Marketing Studio, Blog Studio, Presentation Studio, Training Studio and Infographic
Studio read the same settings file and use the same setup page. Completion means choices were
saved and the requested workspace preparation succeeded, not that provider sign-in
or every optional tool is available.

| Starting state | Action | Result | Verification |
| --- | --- | --- | --- |
| No settings or partial settings | Open any independent studio | Complete shared setup form; no provider job starts | `shared_setup_acceptance.journey` |
| Standalone setup open | Finish | Current studio opens its normal home; shared completion recorded | `shared_setup_acceptance.journey` |
| Setup complete in another studio | Open an unconfigured studio later | Shared workspace adopted, normal home opens | `shared_setup_acceptance.journey` |
| Completed global setup, older private defaults | Launch/migrate | Shared choices, including automatic defaults, win; private copies removed | `SharedSetupTests.test_native_runners_consume_live_shared_model_brand_and_preview_choices`, `ConfigTests.test_completed_shared_setup_keeps_empty_defaults_over_legacy_private_choices` |
| Existing workspace, new global root | Open again | Existing workspace retained | `SharedSetupTests.test_launch_adopts_local_defaults_once_and_preserves_existing_workspaces` |
| Invalid config or failed preparation | Finish | Error; no completion marker written | `SharedSetupTests.test_failed_workspace_setup_does_not_mark_global_setup_complete` |
| Another studio changes a setup choice during preparation | Finish | Ask to review settings again | `SharedSetupTests.test_concurrent_change_during_finish_requires_another_review` |
| Marketing Studio setup complete | Independently open any studio | Normal native home, shared model and preview defaults | `native_launch_acceptance.py`, `SharedSetupTests.test_native_runners_consume_live_shared_model_brand_and_preview_choices` |

Shared choices: person, assistant/model/reasoning, local work root or team
repository/branch/sharing, brand repository/identity/variant/installed skill,
delivery format, slide preview method, and research sites. Work already created retains its own
choices. Native workspace migration never moves existing content.

When no assistant is saved, setup uses the one Marketing Studio was installed for
(`target` in its `installation.json`). Without a single target it uses an installed
assistant, preferring Codex as the installer does, and otherwise Claude Code. The
setup snapshot offers this choice as `assistant_default`; finishing setup saves it.
`marketing-studio doctor` reports a problem when neither assistant is installed or
when the saved or default assistant is missing.

The **Brand** card is filled in one pass. **Brands folder or repository** comes first:
a folder on this computer, a Git address, or empty for the folder Harness Brand already
reads. The installed brands are looked up when the card is shown and again after each
save, with no separate find step; **Default brand** and **Default variant** offer them
as you type, and still accept an ID typed by hand. Default brand chooses a brand offered
by the installed brand skill; default variant chooses one of that brand's variants
(blank is the brand's first). These are starting choices for Blog Studio, Presentation
Studio, Training Studio and Infographic Studio, not a requirement for every project.
Existing work keeps its saved brand. Save is the card's one action:

- A brands folder on this computer that holds brands is read by Harness Brand from that
  save on (recorded as `harness-brand data --set` would). A folder with no brands yet is
  saved as it is, and Brands can make the first brand in it.
- A Git address is saved, and nothing is fetched. The card then says the brands have not
  been fetched yet and offers **Get brands**, which copies them to this computer and shows
  its progress; once copied it offers **Update brands**.

The brand skill repository supplies the runtime; saving its address does not install or
update the skill. Installation remains an explicit action in a studio's settings.
**Brand skill overrides**, a disclosure that stays closed unless one is set, holds
**Brand skill Git repository** and **Installed skill folder**, separate and optional.
A repository address does not require an installed folder. Leave the folder blank for
automatic discovery, or use it to select an existing installation. Choosing a default
brand keeps the folder in agreement with it: empty when the skill the studios find by
themselves offers the brand, else the folder of the skill that does; when two installed
skills offer the same brand, **From brand skill** asks which. When the lookup cannot be
made, the card says why, a brand ID can still be typed, and a saved Git address still
offers **Get brands**. Through the network bridge (a phone on the private link) the card
is told each brand skill and its brands by name, never a folder on this computer; a skill
folder other than the saved one is refused unread, and **Get brands** answers without the
brands folder. From a phone, **Installed skill folder** and **Workspace folder** are not
changed, and a repository is changed only to an https or ssh address of another computer:
see [what a phone can change](local-network.md#what-a-phone-can-change). A phone is not
shown these folders either: each folder field, and a repository saved as a folder, reads
"Set on the computer", and leaving it so changes nothing
([what a phone is shown](local-network.md#what-a-phone-is-shown)).
The brand skill is installed and updated from its repository's `main`, so there is no
release to choose and Shared settings has no release field. A `brand.release` an older
version saved is not read or shown, is left in the file as it is, and one sent by a form
an older version drew is dropped without a refusal.

Optional studio controls retain built-in defaults: writing tone, time
limits, parallel work, notifications and update checks. Research scope, author
voice, deck audience, training levels and similar content choices are selected
when starting work. Provider sign-in and installation remain explicit actions;
computer checks explain what is missing.

Run `scripts/ci/shared_setup_acceptance.py` for fresh independent-launch journeys
with disposable homes, synthetic Git identities and background provider/update
actions disabled. It is included in the full suite's acceptance gate.

### Harness Brand and the four brands

The runtime and brand data are separate repositories. For the Broadcom family,
use [Harness Brand](https://github.com/dbbaskette/harness-brand-skill) as the brand
skill and [broadcom-brands](https://github.com/dbbaskette/broadcom-brands) as the
**Brands repository**.

In **Shared settings → Brand**, set **Brands folder or repository** to
`https://github.com/dbbaskette/broadcom-brands` and save, then choose **Get brands**;
the installed brands are offered in Default brand once they are copied. Under **Brand
skill overrides**, the Harness Brand folder and its **Brand skill Git repository**
(`https://github.com/dbbaskette/harness-brand-skill`) are needed only when the studios do
not find it by themselves. Installing or updating the runtime remains a separate
explicit action if it is not already available.

| Brand | ID | Variants |
| --- | --- | --- |
| Broadcom | `broadcom` | Light |
| Tanzu | `tanzu` | Light |
| TrueSource by Broadcom | `truesource` | Light |
| VMware by Broadcom | `vmware` | Light, Dark |

If TrueSource is missing, check the installed skill folder as well as the data
repository. A folder still pointing to the older Tanzu Brand runtime can return
its older catalog. Refreshing the catalog does not change a training's saved brand.

## What a studio card says before it opens

Click or tap an installed studio’s card to open it. With a keyboard, focus the
studio name and press Enter or Space. Choose **⋯** for its version, setup details
and workspace connection. Press Escape to close those details.

When setup is complete, the card shows drafts, items to review or saved work.
A **+** means there may be more. If recent work is unavailable on Home, open
the studio to see its saved work.

| Card | What to do |
| --- | --- |
| **Ready to start** | Open the studio to begin a project. |
| **Needs setup** | Choose **Finish shared setup** or **Check this computer**. |
| **Not checked** | Review shared settings or open the new private link if Marketing Studio restarted. |
| **Not installed** | Choose **Install** to see installation instructions. |

Open **This computer** to check Git identity, Node.js and optional tools.
Each studio checks assistant sign-in and Google access when a task needs them.
Viewing Home and checking this computer never start assistant jobs, sign in,
install studios or prepare workspaces.

## Models by kind of work

### Quick scan speed

**Shared settings → Assistant → Quick scan speed** shows the effective Quick model
and reasoning, including when it inherits a deliberative shared choice. Select
**Low**, **Medium** or **High** reasoning and choose **Use this Quick choice**, or
open **Choose Quick model** for the full model controls. The shortcut keeps the
selected model ID and enables task routing. Review the other task choices before
**Save settings**; saving starts no work. If Quick uses the assistant's default,
choose an explicit or shared model before applying a reasoning override.
The main panel keeps the current choice and controls together; **How this choice
works** expands the explanation of routing and existing work.

The editable-outline target is 60 seconds, separate from the scan's 270-second (4.5
minute) limit; the scan has no spending cap ([cost is reported, never
limited](#cost-is-reported-never-limited)). These are workflow targets and limits, not
measured provider promises.
A lower reasoning choice does not guarantee a faster response. An incomplete scan
can still leave a starting outline to refine before approving deeper research.
New work pins its resolved choices; existing work changes only through its explicit
model-settings action. Source permissions and final independent checks stay intact.

### Full task routing

In **Shared settings → Advanced → Models and reasoning**, choose
**One model** or **By task**. By task gives each kind of work its own model and
reasoning level, in every studio. Each kind can use the shared model above (at the
shared reasoning or a reasoning level of its own), use the assistant's default without
model or reasoning flags, or use a model and reasoning level chosen from dropdowns.
**Enter a model ID…** supports custom or unlisted IDs. Saved IDs remain selectable
when a catalog changes or cannot load. Codex choices come from its read-only CLI model
list. Claude Code uses the studios’ existing bundled model reference, with its source
and date shown; that list does not establish availability in your account. **Refresh
models** retries a failed listing without changing saved settings or starting a
provider job. A failed listing says why when the reason is known, such as Codex not
being found or not finishing; the CLI's own output is not shown.
Changing assistants requires reviewing the kinds of work before saving them.

| Kind | What runs on it |
| --- | --- |
| Quick | Classification and extraction in Presentation Studio, Blog Studio's source classification, Presentation Studio's outline, and Training Studio's scan that drafts a training outline |
| Research | Research planning, searching and reading: research questions and investigators, Blog Studio's research rounds, its claims map, and finding where a page gets its text |
| Combining | Turning findings into the research report and brief (Harness Research's author and the parallel synthesis) |
| Checking | Independent checks and reviews: the research check, draft, deck and slide reviews, and Blog Studio's fact check, feedback, GEO review and GEO report |
| Writing | Outlines, teaching blueprints, guides, briefs, scenarios, drafts, slides, desk edits and finishing passes, and anything not named here |
| Fixing | Repairs after a check keeps failing: Training Studio's deck repairs, Presentation Studio's escalated repairs, and returning a Blog Studio review to its draft |

Compilation, rendering, exporting and other deterministic steps do not start model
jobs. Retries keep the same kind. Routing uses structured pipeline steps, never words
in your prompt or another model call (`model_profiles.kind_of`). A model that fails is
not replaced with another model.

**Settings saved before the kinds of work** name Quick, Main and Complex. They are
read, never rewritten: until a kind is saved, Quick keeps its choice, Writing takes
Main's, Fixing takes Complex's, and Research, Combining and Checking take Main's
model at **medium** reasoning, so research and checks run faster without changing
anything you chose. The page says which kinds are new; saving keeps them. Main and
Complex stay in the file for studios not yet updated.

New blogs, presentations and trainings save resolved choices, as routing policy 3, in
their run record. Later shared edits affect new work. Work saved under policies 1 and 2
keeps its Quick, Main and Complex choices and routes exactly as it did. An explicit
work-level assistant/model/reasoning choice that differs from the shared choice uses
that single model for the work. Older records retain their single-model behavior. Job
records name the kind and distinguish requested choices from actual model/effort;
actual values remain unknown when the CLI does not report them.

**Use the current model settings.** A stopped or waiting Training Studio training
offers this on its stop card and in the desk toolbar. It lists each kind whose model or
reasoning would change, before and after, and changes nothing until it is saved. Only
the jobs still to run use the new choices: finished work is kept, a running job is never
changed, and what stopped the training stays with its own action. The training keeps
its own assistant and starting model, and the save is committed as "use the current
model settings: …".

The choices live in the existing `studios-config.json`, under `models`, with schema 1,
mode `single` or `by_task`, assistant binding `agent`, and `profiles.quick`,
`profiles.research`, `profiles.combining`, `profiles.checking`, `profiles.writing`
and `profiles.fixing` (and the older `profiles.main` and `profiles.complex`). Each
contains `selection` (`inherit`, `provider_default`, or `explicit`), and optional
`model` and `effort`. Every studio reads this same file; nested saves use its adjacent
lock, preserve unrelated settings, and reject conflicting stale edits.

## Research sites

Research in every studio may look in your documents, your sites and/or the public
web. Your sites are a list of base URLs kept under `research.sites` in the studios
config, edited on Shared settings' **Advanced → Research sites** part (not in first-run setup):

```json
"research": {"sites": ["https://blogs.vmware.com/tanzu", "https://docs.example.com"]}
```

Each site is https only, a public host and an optional path, with no query, fragment,
credentials or custom port; private, loopback and local names are refused. The list
is deduplicated, holds at most 50 and is shown as `host/path`. Saves go through the
adjacent lock, keep unrelated settings, and refuse a form that read an older list.
Each studio's start form starts from this list, may untick sites or add one for that
piece of work only, and the run pins the list it used. With your sites on and the
public web off, every page a research job saves must be under a listed site (exact
host, path at a segment boundary, every redirect checked); see
[the design](archive/superpowers/specs/2026-10-23-research-sites-design.md) and
`core/studio_core/research_sites.py`.

## The Document Library

To reuse approved artwork, choose **Infographics** and open **Preview**. **Compare
revisions** shows a second version without changing your selection. Choose **Use
revision** to switch the download and the source offered to a new project. Existing
projects keep their own copies. **Download PNG** gives you the artwork itself.
**Continue in another studio** uses the selected revision’s text as a source.

The preview caches two images in this tab. It never redraws the picture or calls
an assistant. Older entries may only have text and a PDF. Use **Add existing work**
with the approved export still in its workspace to keep the PNG in a new revision.

One local library holds documents for every studio. The code is in
`core/studio_core/document_library/`, and the design is in
[the spec](archive/superpowers/specs/2026-10-29-document-library-design.md) and
[the plan](archive/superpowers/plans/2026-10-29-document-library-plan.md).

**Where it is.** `library.root` in the studios config names its folder. Until the
first explicit use, the folder is `library/` under `local.root` (normally
`~/Studios/library`), and nothing is written. Explicit uses are an upload on
Marketing Studio's **Library** screen or one kept with **Keep in library**, a finished
or published blog, a delivered deck, an infographic's approved files, or a Training
Studio guide or brief marked ready. On the first one, the resolved folder is saved through the config's adjacent
lock, with unrelated values and formatting kept. If another studio saved a
location first, that one is used. A later change to `local.root` never moves the
library. Browsing, or opening any studio, makes nothing and sets up no workspace.
`STUDIOS_LIBRARY` names a library for one process, as `STUDIOS_CONFIG` names the
config file. Tests use it, and it is never saved.

**What it keeps.** Each document has a stable ID and immutable revisions under
`documents/<id>/revisions/<n>/`:

- `revision.json` holds the type, origin, studio, project and revision,
  representations with their SHA-256 hashes, and conversion state and gaps.
- `content.md` holds the readable Markdown.
- An upload also keeps `original.<ending>`, its bytes as they were sent.
- An approved infographic can also include its verified `content.png`, up to 32 MB.
- Finished work with a saved PDF also keeps `content.pdf`, the PDF its studio checked.

Each revision is written whole into a hidden folder and then renamed into place.
Every write holds `.library.lock` (an interprocess `flock`). The catalog in
`.state/catalog.json` is rebuilt from the records whenever it is stale or damaged.
Each studio's browsing filters are kept in `.state/filters.json`; they are filters
only, never a selection. A deck's folder is a slug of its title, so a delivered deck's
key adds a random part made once for that deck. Two workspaces with decks of the same
title, or a deck deleted and made again, are separate documents. A blog's ID already
ends in a random part, so `blog:<id>` is unique. A saved library folder that is gone,
such as on a drive that is not connected, is reported and not made again.

**The Library screen.** Marketing Studio's **Library** lists documents first, with
**Add documents** as the toolbar's one filled action and **Add existing work** beside
the lede. **Add existing work** stays a plain button with a one-line hint until
something has been added from a studio's workspace, then becomes quiet. Both open a
sheet; Close and Escape return to the button that opened it. On a phone only the
search shows, with a **Filters** button that opens Type, From, Origin, Status and
Author and counts those set, remembered filters included. Every studio's **Add from
library** sheet has the same Filters button. Each row has one action, **Preview**,
which opens the document just below its row. The preview holds every download
(Markdown, the original, a saved PDF and approved PNG artwork) and, on the Library screen only, **Remove
from library**. **Close preview** returns focus to that row's Preview.

**Add documents, file by file.** Each chosen file is added on its own and reported
by name: **Added**, **Already there** or **Not added**, with why (larger than 8 MB;
empty; a name with a folder in it or a leading dot). A file of any type is added. One
refusal stops nothing. A file keeps its operation ID while the page is open, and what was added
leaves the selection, so **Add to library** again tries only what was refused. The
same file uploaded again (its name, bytes, title and studio) is the document already
kept, even from another page. The page always asks the library, so a file removed
since is shown again. When that document's kept files changed or went missing ("Upload
it again"), uploading the file keeps a whole new revision of the same document instead.

**Remove from library.** It hides a document: `documents/<id>/document.json` says
so, written atomically under the library's lock. A hidden document is left out of
browsing, of every studio's **Add from library**, of **Select all matching** and of
**Update available**, and a new pin of it is refused. Nothing is deleted: every
revision stays, projects that pinned it keep their copy and keep working, and no
studio workspace is read or changed. The Library screen's **Show hidden** lists it
again with **Restore to library**. Uploading the same file again restores it too.
Finishing, delivering or adding existing work again keeps it hidden until it is
restored.

**A file of any type is kept.** The bytes of every upload are kept as they were sent.
Text, Markdown, HTML, Word (.docx), PowerPoint (.pptx), Excel (.xlsx) and PDF files
also have their text read into Markdown, so they can be chosen as sources. Any other
file (a picture, an archive, an older .doc or .ppt, a Keynote file) is marked **Kept
as a file**: it is listed with its name, type and size, downloaded and removed like
any other, and cannot be chosen in **Add from library**, since it has no text.
Nothing in a kept file is opened, run or rendered, and an original only ever leaves
the library as a download: a type the library reads under its own media type, any
other as `application/octet-stream`. Records stay schema 1: a library made before
opens unchanged, and its search index is rebuilt once to show each file's type and
size.

Every file is checked against its hash before it is previewed, downloaded or
pinned, and a link, a missing file or a changed file is refused. Some files can't
be added as context until their text is supplied: an image-only PDF is marked
**Needs text**, and a file of a readable type whose text could not be read is marked
**Cannot be read**. Nothing is read with OCR, a model or the network.

| Content | Kept |
| --- | --- |
| Upload | Original bytes, plus Markdown when its text can be read |
| Finished or published blog | Its Markdown, under `blog:<blog id>` |
| Delivered deck | Slide-ordered outline Markdown, under a key made once per deck (`presentation:<folder>-<random>`, kept in its local `sources/library.json`). Also `content.pdf`, the PDF Harness Slides rendered of the delivered deck in its last whole-deck preview, kept only when it still matches. **PDF saved** then. Otherwise the PDF is recorded as **needs export**, with why. |
| A file added on the Presentation Studio desk with **Keep in library** | Kept as an upload from Presentation Studio, beside the deck's own copy in `sources/supplied/`. **Only this project** keeps the deck's copy only. |
| Approved infographic | The approved export's accessible text (`page.txt`) as Markdown and its verified PNG and PDF, under `infographic:<workspace owner>-<infographic id>`. Only the approved, visually checked current revision is kept. |
| Training guide or brief marked ready | Its Markdown as learners read it, without coverage notes, under `training:<folder>-<id>.<material>`, where the ID is made from the folder and the run's recorded start, so a lost `sources/library.json` finds the same documents again. Marking ready in a conversation keeps it too. Decks are not kept until Training Studio can export a PDF. |
| Training Studio upload kept with **Keep in library** | As any upload, from Training Studio, from the documents card, **Add a source**, or the New training sheet's source editor once it read the file. The same file sent again is the same document |

**Choosing context.** **Add from library** pins chosen revisions into one project,
after checking every one of them first:

- **Presentation Studio** copies each revision into the deck's `sources/supplied/`
  as an ordinary supplied document, with `library` naming the ID, revision and
  Markdown hash. The deck's research, outline and words jobs read it within the
  existing 40-document and 8 MB limits.
- **Blog Studio** makes each revision a file uploaded for that blog (material) with
  the chosen role. An example stays an example. These files never enter the team
  library or the Team Hub.
- **Infographic Studio** captures each revision as a `handoff` source through the
  same capture boundary as selected studio material, with `provenance.library`
  naming the ID, revision and hashes. The Markdown is the source text and an
  upload's original is kept beside it. All chosen documents land in one new
  revision of the infographic. As with any source change, the facts, story and page
  built from the earlier sources are cleared, and nothing is approved. Team sharing
  sends a source only when it is chosen in Share.
- **Training Studio** copies each revision into the training's `sources/supplied/`
  as one of its documents, read only by its research. While the training waits for
  its documents, a pinned one is read with the rest. After the research is planned it
  is listed under `documents.later` and read only by **Update the research**, which is
  priced first. A training whose research does not read documents refuses it: pinning
  never widens where research looks.

A project keeps its copy if the library changes or is gone. A newer revision is
shown as available and is taken only on request. Removing a source removes the
project's copy, never the library document. Choosing context starts no research,
grants no web access and sends nothing to an assistant.

**State changes**

| Action or condition | Result |
| --- | --- |
| Add | Every revision is checked. All are pinned, or none |
| Add a document already pinned | Refused; Update instead |
| Remove | The project's copy is removed; the library document is unchanged |
| A newer library revision | The project shows Update available; nothing changes until the person takes it |
| Library changed, unavailable or deleted | The project keeps reading its pinned copy |
| Removed from library (hidden) | The project keeps reading its pinned copy; Update available is not offered (Infographic Studio says it was removed), and adding it again is refused until it is restored |
| Unreadable, changed or missing revision | Refused with why, and nothing changes |
| Finish, publish or deliver again with the same text | Same document and revision, and no new revision |
| A library save fails after delivery | Recorded in the deck's local `sources/library.json`. **Keep in library again** retries from `deliver.json` and this computer's files, with no upload, no render and no job. |
| A delivered deck's PDF is missing, changed or of another deck | Its Markdown is kept and the PDF stays **needs export**, with why. **PDF saved** is never shown |
| **Keep in library** fails for a file added on the Presentation Studio desk | The deck keeps the source, and the card says the library did not keep it |
| A library save fails after an infographic's approved files are prepared | The approval and files stand. Recorded in the infographic's `jobs/library.json`; **Keep in library again** retries from the saved export, with no render and no provider |
| An infographic changes after approval | Its earlier approved files are not kept again; approve the current revision first |
| A job is running on the deck (the chain draws, or a desk job runs) | Add from library and Use revision N are refused until it ends; the job keeps the sources it started with |
| Work is running on an infographic (a page action, an image request pending or uncertain, or research) | Add from library and Use revision N are refused until it ends |
| An infographic has facts, a story, a page or an approval | Add from library, Use revision N and every other source change say what will be cleared and ask first |
| An infographic's own approved export, in its Add from library | Shown as unavailable ("This infographic") and refused by the server: its page cannot be a source for its own facts |
| A chosen revision has extraction gaps (Infographic Studio) | Refused until the person confirms using only its readable text; the gaps stay on the source |
| A step is being worked on in a training (a worker, or a desk change under way) | Add from library and Use revision N are refused until it ends |
| A Training Studio guide or brief's library save fails after Mark ready | It stays Ready. The failure is recorded in the training's local `sources/library.json`, and **Keep in library again** retries with no job. Its owner is offered the retry in a conversation too; a teammate only reads the state |
| A Training Studio guide or brief returned to draft (an edit, **Undo** or **Return to draft**) | The library keeps the revision it has; nothing is removed. The card says the library keeps revision N until it is marked ready again, and marking the same words ready again adds no revision |
| A Training Studio upload's library save fails | The training keeps its document; **Keep in library again** keeps it from the training's own copy |
| An upload kept with **Keep in library** that the library refuses | The project keeps its document, and the page says the library did not keep it |
| Use selected is still landing | The sheet's Cancel, Close and Escape wait |
| A newer revision, in Blog Studio | The desk source says Update available; **Use revision N** gives the blog's file a new source revision and the blog pins it. Refused while a desk job runs |

**Keep in library at upload.** Blog Studio's file picker offers **Keep in library**
(the default) or **Only this blog**. Keep in library sends `document_library: true`
with the upload. Once every file is saved, each file sent from this computer is also
kept with `add_upload` (studio `blog`, an operation ID derived from the upload's), and
the file's row says `kept` or `failed` with why. The file's own record and sharing are
unchanged. Links, Google Docs and LinkedIn exports are not kept. Its operation ID comes
from the file's name, bytes and title, as Presentation Studio's and Training Studio's do,
so the same file uploaded again is kept once. The team library page's Upload dialog and
voice or style sample uploads deliberately offer no Keep in library: they feed the team
library and voice learning, not one project's sources.

**Add existing work to library.** `document_library/adopt.py` previews and confirms an
import from the workspace each studio remembers (`marketing_studio/workspaces.py`).
The Library screen calls `/api/library-existing` for the preview and
`/api/library-adopt` with the preview's `signature` to confirm. The preview writes
nothing and does not make the library. The confirm scans again and refuses, adding
nothing, unless what it would add still matches the signature. Each item is kept with
`Library.adopt`, found again by its key, so adding again adds nothing and a changed
title, text, original or saved PDF adds a revision. A failure is reported per item; the
rest are added. No folder other than a remembered workspace is read, no studio is
started, and no workspace file is written, moved or regenerated. Every adapter reads
the studio's own files without importing the studio, offers only finished work, and uses
the studio's own library key, so finishing, delivering or marking the same work ready
later in the studio reuses the document it was added as.

A PDF is added only when the adapter checked it against the exact revision it came
from; otherwise the item is added as Markdown and the preview says why. Work the
library already keeps with a PDF is shown as already there, never added again without
it.

Blog Studio's legacy adapter, `document_library/blog_existing.py`, reads only team
library records on this computer: `sources/<id>/` in a plain writing folder, or
`.shared/references/<id>/` in a team workspace. Every read is bounded, refuses links
and checks the record's hashes.

| Blog Studio record | Library document |
| --- | --- |
| Finished or published blog (`origin_kind` written-here) | Blog, Created here, under `blog:<blog id>`: the key Finish and publish already use |
| Imported post | Blog, Imported, under `blog:reference.<source id>` |
| Upload, link, Google Doc, voice or style sample, other reference | Uploaded document, with its origin, under `blog:reference.<source id>` |
| One blog's own file (material), a Team Hub snapshot, a copy taken from the library | Left out |
| Text or original that does not match its record, a link, no text and no file | Left out, and said in the preview |
| Retired in the team library, or a record of a shape Blog Studio does not save | Left out, and said in the preview; one odd record never stops the rest |
| A file Keep in library already kept at upload (same original bytes) | Already in the library; not added again |
| An item only the Team Hub holds | Not read; the preview says so |

Each revision records `native`: the source ID and revision, purposes and role, kind of
post, author and, for a finished blog, the blog's voice and style pins. An original
file is kept when it is a supported type of at most 8 MB that matches its hash; a
record with no readable text is kept as **Needs text**.

| Studio and what is offered | Library document and key | Saved files |
| --- | --- | --- |
| Presentation Studio (`presentation_existing.py`): a delivered deck (`deliver.json`) in `<workspace>/<deck>/` | Presentation, Created here: the slide Markdown (`outline.md`), under the key in the deck's `sources/library.json`, or the one Deliver makes from the deck's folder and `run.json`'s `created` | The `deck.pdf` Harness Slides rendered of exactly the delivered deck, checked as Deliver checks it (`deck_sha256`, the last build round, `preview.json`, its `deck.pptx` and the PDF's recorded hash). Otherwise none, with why: drawn again, delivered elsewhere, Selected changes, or changed |
| Training Studio (`training_existing.py`): a learner guide or brief the person marked ready, while the file is that version and nothing it was built from changed | Training material, Created here: the text as learners read it (no coverage notes), under `training:<folder>-<part>.<material>`: the key in `sources/library.json`, or the one Mark ready makes from the training's folder and its run's start | None: Training Studio keeps no PDF of a guide or brief |
| Infographic Studio (`infographic_existing.py`): the approved, visually reviewed export of the current revision, with its sources intact | Infographic, Created here: the export's `page.txt`, under `infographic:<owner[:12]>-<id>` | The PDF and PNG are checked separately against the export manifest. Only matching files are kept. |

Left out of every studio: drafts and unfinished work (counted in the preview), and
anything whose records the studio itself could not open, each said. A deck with no
recorded key and no `created`, or a training worked on only in a conversation, is left
out and said: Keep in library in the studio keeps it. So is one whose
`sources/library.json` is there but linked, too large or damaged: the studio may still
read a key from it, so no key is made up. Each revision records `native`: the studio's
own ID for the work, its delivery, material or export, and its revision. Why an item has
no PDF is said in the preview and kept as the PDF's own reason, never as an extraction
gap, so the document has the same gaps as the one the studio's own Keep in library makes.

Presentation Studio's Deliver makes a deck's key the same way when `sources/library.json`
has none, so a deck added here and delivered again later is one library document.

## Where new work stops (retired)

The shared **Where new work stops** setting was retired in Marketing Studio 4.6.0. New
work starts on the desk, with no stop level to choose; a studio's own decisions remain,
such as approving a deck's slide text before design where a training asks for that. Saved runs keep the review level
they recorded. See [saved-work compatibility](saved-work-compatibility.md).

### Everyday choices, Advanced, and who owns a value

First-run setup asks only four everyday choices, in three steps: you and your
assistant, your workspace, and brand and delivery. Shared settings shows one section
at a time. Desktop section buttons group the five **Everyday** sections (Assistant,
Workspace, Brand, Delivery, Document graphics) and **Advanced** (Models, Research
sites, Installations). **Document graphics** is only in Shared settings: who draws the
pictures a document needs, such as an infographic's artwork (follow your assistant,
Gemini or Codex), the Gemini picture model, and a Gemini API key kept in a private
file beside the settings file, never in it and never shared with your team. On a phone, use the **Settings section** selector. Changing sections
keeps unsaved values; an invalid field or conflicting edit opens its section before
taking focus. **About shared and project settings** expands the ownership explanation.
A new person can make the four everyday choices, save, and return to Studios without
opening an install control.
A studio can open one listed part directly with `view=settings&part=<part id>` in the
link's fragment, as Infographic Studio's Team library does for `workspace-part`. Any
other value is ignored, and first-run setup keeps its steps.

First-run setup is one column: the toolbar, any notice and the form share their edges.
A value a step cannot use, such as a shared repository with no address, is shown at its
field, which is marked invalid and takes focus. Each step that continues is remembered in
that browser tab, so a reload resumes at the step the person left. The last step is
resumed only when the configuration holds a workspace.

### Problems, conflicts and long actions

A problem notice belongs to the screen that raised it. It clears when the person moves
to another screen or the action next succeeds, and its **Dismiss** button clears it by
hand. The notice is announced once.

Saving checks every value the form changes against the configuration the form was shown.
When another Marketing Studio tab, or a studio, saved a different value for the same
setting meanwhile, nothing is written. The notice names the setting, for example "“Your
name” was changed in another tab or studio while this page was open, so nothing was
saved", and offers **Load newer settings**. That reads the configuration again and keeps
the person's edits to every value nobody else changed. Each value both changed shows the
saved value and the person's own, with **Use the saved value**, and Save stays pending.
The next save sends the newer values as what it was shown, so it is checked again under
the lock. Unrelated values in the file are never touched. The refusal also carries the
conflicting fields, as dotted paths such as `person.name`, under `conflict.fields`.

**Save settings** and **Check computer** stay focusable while they work. Each is marked
`aria-disabled`, says "Saving…" or "Checking…", and ignores another press. Focus stays
on the button, or moves to the results heading when the check was started from another
screen.

Selecting an Advanced section opens its controls. A value set in place of the
automatic one is tagged **Override** (models by task or a chosen model, an
installation folder you set). Model lists are read only when Models
and reasoning is opened, so opening the page asks no assistant anything.

Each part is tagged with who owns it. **Shared** values are saved once for every studio
on this computer and new work starts with them. **Project** choices are made for one
blog, presentation or training in its studio and kept with that work. Presentation
Studio's and Training Studio's Settings say the same on their Shared settings card,
with **Change shared settings** leading to this page.

After setup, the save state and **Save settings** stay in view at the foot of the
window: **All changes saved**, **Unsaved changes** while the form differs from what it
was shown, **Saving…**, then **Saved at** a time. Leaving for another view keeps typed
changes on the page and says they are not saved yet; reloading or closing the tab asks
first. A refused save, such as a form outdated by another studio's change, keeps the
typed changes and stays **Unsaved changes**. A save sends only the leaves that changed,
so overrides and values this page does not show are kept as they are. A group nobody
changed sends nothing, so a default the form fills in for a value the config lacks (a
branch, when to share, the delivery format, model routing) is never written unasked.
While the save bar shows, toasts sit above it.

### One save, and Blog Studio's own setup

Shared settings is one form: **Studio installations** is its last part, and **Save
settings** writes the shared choices and then any installation folder that changed. When
the folders are refused after the shared choices were saved, the page says so: "Your shared
settings were saved. The installation folders were not: …". Each setup step is named once,
in the numbered list. Blog Studio's own first run asks only what Blog Studio uses: no
review level, delivery format or slide previews, and their saved values are left as they
are.

### Where a run stops (retired)

The start forms' stops cards, **Use this for new work in every studio** and each studio's
**Where new work stops** in Settings were retired with the shared setting in Marketing
Studio 4.6.0. New work starts on the desk; saved runs keep their recorded review level.
See [saved-work compatibility](saved-work-compatibility.md).

Once a run has started, one line under its stages says how many steps are left, where
it next stops for you under its own level, and what it has spent so far, in dollars
only when every job reported them ("the assistant reported no cost" otherwise). Every
**Ask for changes** sheet says what is drawn again and what those steps took the last
time they ran, or that this computer has no record of what they cost.

Automatic continuation is recorded as policy acceptance, never as your personal
approval. Source scope, validation, visual review, bounded repairs, questions,
time limits and blocking failures still apply. Publishing and sharing controls
remain explicit. Existing runs and adopted work retain their earlier review flow;
changing settings affects new work only. Conversations without a saved runner
policy continue to use their existing guidance.


## Appearance

**Light**, **Dark** or **Auto** at the foot of every sidebar sets how every studio page
looks. It is one shared setting (`appearance` in the studios config), so a choice made in
one studio is how the others open; Auto follows this computer. Search and jump (Cmd or
Ctrl+K) offers the same three. Where a page cannot save it, the choice holds for that
page and the line under the switch says so.

## Cost is reported, never limited

No studio stops, pauses or warns because of what work cost. Spending limits, project
spending amounts and the **Spending behavior** choice were removed: the studios run on
assistant subscriptions, where a dollar cap only caused stops nobody needed. Where an
assistant reports a cost, Status and the run line still show it as information, and an
unreported cost stays unknown, never a made-up zero. Time limits, the number of tries and
how many pieces of work run at once still apply, and an assistant account that reaches its
own usage or rate limit still stops the step until it resets.

An older studios-config file may still hold a `spending` group, and older saved work may
still record a spending choice or amount. They are ignored when read and left as they are;
nothing rewrites a file to remove them.

## Brands

Marketing Studio's **Brands** screen uses only **Brand → Brands folder or repository**.
A local folder is used where configured; a remote address uses the copy obtained by
**Get brands**. Opening Brands never clones, pulls, installs a skill or starts an assistant.
The team workspace repository is independent. Brands authoring runs on the computer;
phone access does not expose its files or write actions.

**New brand** or **Update** opens a local working copy. Add source files, up to 40 MB
each, then **Extract** to read design tokens, measure PowerPoint templates and draw
available previews. A PDF brand book, alone or inside a ZIP archive, is given to the
assistant as text (read with pdftotext, within the same limits as other sources); one
that cannot be read, because pdftotext is not installed or the PDF has no text layer,
is named to the assistant with that reason. At most 30 PDFs, for at most five minutes in
all, are read for one request, and Stop ends the reading before the next file. A PDF whose
text is more than the shared extraction keeps (8 MB) is named as too long to read whole, an
encrypted or unreadable member of a ZIP archive is named with why, and the rest is read. Libraries accept SVG, JSON or ZIP sources and show a contact
sheet. Extraction uses Harness Brand. **Ask your assistant** is a separate explicit
request to propose judgement files using the shared Writing model. Review each part,
accept it or save your own edit; unchanged parts on an update remain visible. Pending
edits and focus survive background status updates. **Stop** or **Discard** changes no
saved brand.

The list reads metadata and says **Checked when saved**. **Save** validates and seals
the pack, then commits only the selected brand/library and, on a new repository, the
standard text-handling attributes. Unrelated staged files stay staged. A stale brand,
pre-existing uncommitted edits, symlinks or special files are refused. If the commit
fails, the prior brand is restored and the working copy remains available to retry.

Remote saves remain local until you press **Push N saved commits** beside the disclosed
repository, branch and brand names. A changed commit, branch or destination requires
a fresh preview and yes. Commits containing unrelated files or mixing brands are
refused for review with Git. Push never forces. A non-fast-forward refusal preserves
the local commit. Local-folder repositories have no automatic push action.

**Document templates**, under a brand's name in the list, shows the brand's Word
document templates as Harness Brand's `documents --brand B --json` lists them: what each
is for, its paper size and its notes (fonts it needs, what is placeholder, whether it is
official). Harness Brand is asked only when the person opens them, and the answer is kept
for 15 seconds while the brand's `brand.json` is unchanged. **Download** is served by the
page server for exactly the files Harness Brand listed for that brand, and only from
inside that brand's pack folder. A brand with none says so in one line; a template
Harness Brand lists without describing it is left out on its own, and the row says so.

**Rebrand a Google file** makes a branded copy of an existing Google Slides deck or
Google Doc with Harness Brand's `rebrand run`. Paste the file's link (only a
`docs.google.com/presentation/d/` or `docs.google.com/document/d/` address is taken, and
it reaches Harness Brand as one argument, rebuilt from the file's id) and choose a brand.
**Check and rebrand** asks `rebrand status` first: a brand that is not set up for
rebranding is refused in Harness Brand's words, with what to do. Before anything runs the
screen says that a new copy is made in your Google Drive, the original is not changed,
this computer's Google sign-in is used, and, only when **Ask your assistant to review the
pages** is ticked (it is off unless ticked), the pages and their text are sent to the
assistant's provider. **Make the copy** starts a background job, one at a time, with its
progress and **Stop**; it survives a page reload. The result gives the copy's link,
Harness Brand's report and its verdict in its own words. Without the review the copy is
awaiting your visual check, never accepted. Closing Marketing Studio ends a running
rebrand; a run an abruptly ended Marketing Studio left going is ended when Brands is next
opened (only when its process still names this run's folder), and a run that finished by
itself meanwhile is read for its result. The job's record and run folder are kept in
Marketing Studio's data folder under `brand-rebrand/`.

Home refreshes saved-work summaries on its normal status poll and when you return to
the tab. Unchanged resume controls retain focus. A connection failure keeps the last
saved rows with an explicit stale-state notice. Pending decisions are selected before
active and recent work. Native saves maintain a compact per-state metadata index in the private local cache;
Home never creates or rebuilds it while reading. At most 100 candidates are read per
studio. Older work without an index has bounded scan coverage; the page discloses
omissions and directs you to the studio for all work. Known omitted pending decisions
are counted separately from possible work outside the bounded scan.
