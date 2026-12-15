# Marketing Studio architecture

One repository contains Marketing Studio and four independently runnable studios.
Each studio retains its native commands, pipeline, tests, skill entry, installer,
and data locations. The suite can install any selection; it also distributes a
self-contained installer archive for each studio.

## Repository boundaries

| Directory | Responsibility |
| --- | --- |
| `marketing_studio/` | Home page, shared setup, launch coordination, and user CLI |
| `studios/blog/` | Blog Studio pipeline and native interfaces |
| `studios/presentation/` | Presentation Studio pipeline and native interfaces |
| `studios/training/` | Training Studio pipeline and native interfaces |
| `studios/infographic/` | Infographic Studio pipeline and native interfaces |
| `core/studio_core/` | Shared settings storage, page-server protections, companion installation, packaging, the desk parts, the Google transport, the document readers, and shared research source intake, execution, recovery and transports |
| `ui-kit/` | Common stylesheet (with the desk's styles), safe Markdown renderer, and the desk's page kit (`drafting.js`) and research component (`research.js`) |
| `pins/companions.json` | Each companion's repository, the `main` branch it is installed from, its oldest accepted version (a floor) and the release the suite was last tested with |
| `installer/` | Suite/subset install orchestration and restoration |

Original histories are imported under the studio directories. Old branches and
tags use product-name namespaces. Commit maps and original tree hashes are in
`docs/migration/`. Unfinished Blog Studio research changes are preserved on
`migration/blog-studio/preserved-working-tree`, separate from main.

## Shared infrastructure

Marketing Studio starts each studio in a fresh Python process. The bridge selects
that studio's packaged `studio_core` before importing even the Python startup
helper. Python caches the first package it imports, so adding the studio's path
later could pair an updated page with older research code. The launcher retains
its own core for the home process and for legacy layouts without a packaged core.

See the [Create training task flow](design/create-training-task-flow.md) for the
current Training Studio execution order and proposed parallel task boundaries,
including dependencies, ownership and links to the implementing modules.

The settings implementation comes from Training Studio's compatible lossless
writer, including its under-lock callable update API. Product facades supply the
product name, exception type, and address validation. They retain independently
patchable module contexts, so importing two products cannot change one another's
configuration. Blog Studio's `studios_config.py` is a thin face over the same shared
settings module: it keeps its validation and legacy migration entry points, and its
own leaf patcher (`patch_json`) is gone. Existing shared settings remain in
`~/.config/studios-config.json`, with the same adjacent lock and merge semantics.

Marketing Studio and Presentation Studio use the shared loopback server directly.
Training Studio inherits its protocol checks and retains its domain-specific reads
and writes. Blog Studio runs on the shared server, handler and reply path too, with
its own page on top: that page keeps Blog Studio's fetch-metadata checks, stronger
CSP, one-at-a-time workspace access, header and body timeouts, content limits and
error sentences. Its protocol is not flattened into the other studios' contract.
Its page server is built with `studio_core.server.for_product`.

The native installers share companion requirement resolution against the floors in
`pins/companions.json`, fetching from each companion's `main`, the file-for-file check
before a companion's own installer runs, and installation functions. Their compatibility bindings preserve native exception
classes and existing injection points. The suite invokes one companion pass for
the selected tools. Installing software remains an explicit installer action.

Code and identical UI files are linked within the checkout. Packaging permits
only the named suite-owned links, traverses their shared targets, and writes
ordinary files into every released archive and installed runtime. Unexpected
links remain refused. No installed studio needs the source checkout, another
studio, or a shared external core installation.

### Code the studios share, and what stays their own

- **Presentation Studio and Training Studio** share their runner modules in
  `core/studio_core/shared_runner/` (including `studio`, `desk_chat` and
  `desk_migration`), the computer check (`computer_check.py`), the per-user data folder
  and registry (`studio_home.py`) and guidance sync (`guidance_sync.py`). Each studio's
  `computer.py`, `home.py` and `sync_guidance.py` is a thin file at its old path that binds
  the shared code to the studio's product name, words and patch points. Their desks share
  one browser script, `core/studio_core/deck_web/desk-base.js`: plain parts under
  `window.StudioDesk`, then the page code both desks had line for line (server calls, slide
  pictures, set-up and agents, versions and asking again), written against the names each
  desk's `app.js` declares, with `PRODUCT` and a few hooks for what differs.
- **Google requests** from Blog Studio, Presentation Studio and Training Studio go through
  `studio_core.google_api`: each studio names the hosts, paths and methods it uses, and
  anything else is refused. Presentation Studio and Training
  Studio refuse redirects. Infographic Studio keeps its fixed transport (`google_api.Client`).
- **Document text.** Every PDF, Word and HTML reader is in `studio_core.source_documents`;
  a Word file whose inner XML declares a DOCTYPE or an entity is refused. Infographic
  Studio reads documents through it with its own 16 MB limit.
- **Every studio's project page** draws the list of the project's parts with one shell
  component, `StudioShell.parts`; see [the UI kit](design/ui-kit.md).
- **Blog Studio** runs on the shared settings module and page server, and its
  `desk_finish.py` is a thin face over eight focused `desk_*.py` modules. Its team sharing
  (`studio_sync/`) and brand handling (`studio_brand/`) run on the shared runner: each
  module there is a short facade that gives the shared code Blog Studio's own values (its
  ignored files, how it reads its workspace, the lock a sync holds, a blog's brand export)
  and its own host modules (`studio_sync/support.py`), since its `hub.py` is the Team Hub
  registry and not the module the shared code calls `hub`.
- Large modules (`research_contract.py`, `research_session.py`, `marketing_studio`'s
  `brand_store.py`, `launcher.py`, `bridge.py` and `page.py`, and the Document Library's
  `store.py`) are thin faces over focused sibling modules, so every name an importer
  uses stays where it was. Home's page keeps its route policy in `home_routes.py` and
  its Library and brand routes in `home_library.py` and `home_brands.py`; the Library's
  `Library` class is put together from mixins in `index.py`, `revisions.py`,
  `browse.py`, `writes.py` and `adopting.py`, and its file helpers live in `disk.py`.

The shared Document Library (`core/studio_core/document_library/`) is generic
storage. It does not import any studio. `context.py` gives every studio page the
same POST routes: `/api/library`, `/api/library-document`, `/api/library-filters`
and `/api/library-matching`. Blog Studio prefixes them with `document-` so they
never meet its team library routes.

The sheet, `deck_web/library.js`, is served beside `lists.js` by every shared page
server and by the phone gateway, and Blog Studio's static map serves it too. It
lives with `studio_core` rather than `ui-kit/`, so packaged studios carry it. Its
styles are in `ui-kit/style.css`.

Projects pin revisions through each studio's own source contract: the shared
supplied documents for Presentation Studio, project-local material for Blog
Studio, and captured `handoff` sources for Infographic Studio (`runner/library.py`,
which hands `context.pin` its own documents adapter).

Add existing work to library (`adopt.py`) is offered only on Marketing Studio's
Library screen. The home passes it the workspace each studio remembers
(`marketing_studio/workspaces.py`), and per-studio adapters read existing work from
those folders without importing the studio: `blog_existing.py` reads Blog Studio's
team library records, `presentation_existing.py` delivered decks,
`training_existing.py` guides and briefs marked ready, and `infographic_existing.py`
approved exports, each with the studio's own library key (`reading.py` holds their
bounded, link-refusing reads). Remove from library is also the Library screen's alone
(`/api/library-hide`): it writes the document's own `document.json` under the
library's lock, and the catalog, Select all matching, Update available and new pins
leave a hidden document out. See [shared setup](shared-setup.md#the-document-library).

Verified Harness Research is the kind `research` (`document_library/research.py`).
A studio calls `keep_research(library, *, studio, project, case, title=None,
author=None)` once its research passes verification. It never raises: it answers
`{'state': 'kept' | 'refused' | 'failed', 'key', ...}`, `refused` for a bundle that does not
pass `research_contract.read_bundle` and `failed` when its files cannot be read or the
library cannot keep it. Its key is `<studio>:<project>:research`, which never meets a
finished-work key (`<studio>:<project>` has no second colon). The item's text is the
bundle's `report.md`, and `snapshot` gives a research item as that report alone (named
`<title>.md`, with no original), so every studio's Add from library pins it as text. The
bundle is kept beside it as `original.zip`: `output.json` and every file its manifest names,
each checked against its manifest hash as it is archived, at most 16 MB zipped
(`LIMITS['research']`, Harness Research's own import limit; every other kind keeps its 8 MB).
Only `Library.research_archive(id, revision)` gives the archive back, checked against its
hash, and `research_bundle(library, id, revision, folder)` writes it into a new folder (in a
parent that is there) or an empty one, writing only output.json and the files its manifest
names and checking the result with `read_bundle` again. Keeping the same title, report and
output.json again adds no revision. Records kept before read as they did; nothing is
migrated, and `retain` and `adopt` refuse the kind (research always carries its bundle).

Continue in another studio starts from a Document Library item. Marketing Studio's Library
shows it in a readable document's preview: one card for each installed studio, so a studio
is one press after Preview, and a studio that cannot open now says why on its card. It sends
`POST /api/open` `{studio, library: {id, revision}}`; the server checks the id against the
library's own format, the revision as a whole number, and that revision as present,
readable and not removed, before the studio starts. It then adds `library=<id>@<revision>`
to the studio link's fragment itself (`launcher.with_library`); nothing else from the
request reaches the link, and `local_link` still accepts only a token fragment from a
studio. The studio page opens its own New sheet from `library=`; nothing is created until
the person confirms. A studio offers the same for its own kept work with
`StudioShell.continueLink({id, revision})`: when Marketing Studio opened it, the home
page's link `<home>/#token=<home key>&continue=<id>@<revision>`, which opens the Library on
that document with the studio cards in view and focused; when it runs alone, null.

For `continueLink` to work, a studio page must either load `shell.js` before any script that
clears the fragment (an earlier `<script defer>`; every studio page does so now), or write
`marketing-studio-return` (`{home, token}`) to sessionStorage itself before clearing it. The
shell reads `home` and `homeToken` from the fragment as it loads and, when both are valid,
keeps them under that key at once, so the link still works after the fragment is cleared or
the page reloads. A page must not remove `marketing-studio-return` from sessionStorage.

Every studio's way back to the Marketing Studio tab that opened it is the shell kit's too,
`StudioShell.suite`: `home(hash, here)` takes `home=` from a fragment when it is this page's
scheme and host on another port, `remembered(here)` the home kept with a valid key under
`marketing-studio-return`, `port(port, here)` the home on the port the server names on
`<body data-suite-port>`, `returnTo(home, hash, here)` the link back with the home's key
(from `homeToken=`, or kept in this tab for the same home), and `back(hash)` whether
Marketing Studio opened the studio in its own tab (`back=tab`). Each studio keeps its own
wiring: which fragment it reads, the order it tries these in, and its own tab-memory keys for
the last home and the same-tab choice.

`studio_core.source_intake.take(given, *, local, accepts, room, spare, taken=(),
name_limit, seconds)` is the one entry point a studio's primary source picker calls with a
folder (a path on this computer or a Google Drive folder link) or one uploaded file
(`{'name', 'data'}`). `local` must be given: a page passes `local=not remote`, and a folder
path on this computer is refused when it is False, so a phone on the local network cannot
read this computer's folders. It answers `{'uploads': {name: bytes}, 'documents',
'skipped', 'said', 'next', 'report'}`: documents of the types the studio takes as files are
passed on as they are, others with text (Google files, PowerPoint files and .xlsx workbooks,
read with `xlsx_sheets`) as Markdown, and `said` tells the person what was added and what was
not. It reads through `source_folders` and `research_sources` in a source draft that never
outlives the call, as Training Studio's `desk_folder.py` does for work started in a
conversation.

## Settings and launch lifecycle

First run reads existing shared choices and opens setup. Continue saves only
changed fields. Finish prepares installed, unconfigured studios through their
native workspace helpers and records `setup.version: 1` in the shared
`studios-config.json`. Independent launches use the same completion record and
setup UI, bundled in `studio_core`; Marketing Studio need not be running or
installed. A partial or invalid file always requires setup. Earlier completed
Marketing Studio setup is promoted on opening it.

A studio launched after setup adopts the shared workspace choice only if it has
none. Standalone setup prepares the current studio; later launches prepare the
others. Every shared write holds the adjacent config lock and preserves unrelated
values. Finishing refuses a conflicting change made while workspace preparation
was in progress. Model and reasoning choices reach every studio's workers.
`render.previews` and `brand.skill` are also shared; absent previews follow the
delivery format after setup (local for PowerPoint, Google Drive for Google output).
Existing private preview and brand-path choices migrate without replacing shared
choices. Content-specific defaults, limits, notifications and update preferences
remain optional native controls.
Preparation starts no assistant job and never moves an existing workspace.

`brand.brands` names the brands repository: every brand the studios use, kept apart
from any team's storage (for example the private `dbbaskette/broadcom-brands`). It is a
Git address or a folder on this computer. Saving a folder on this computer that holds
brands records it for Harness Brand as part of the save (`studio_core.brand_data.saved`);
saving a Git address fetches nothing, and the Brand card says so from
`studio_core.brand_data.status`, which the installed-brands lookup returns as `store`. The
Brand card's Get brands action (`studio_core.brand_data.bring`) clones a Git address into Marketing
Studio's data folder under `brands/`, or fast-forwards that copy, uses a folder as it is,
and records the result in Harness Brand's `harness-brand/data` file, which Harness Brand
and its brand shortcuts read wherever they run. Left empty, Marketing Studio reads the
folder Harness Brand already reads (`studio_core.brand_data.harness_folder`), so every
app uses one brands folder. When Get brands moves Harness Brand to another folder, it
says which folder it read before.

When Marketing Studio opens a studio, it names its own tab and passes its address in
the link's fragment. The studio accepts that address only for the same host on another
port, and shows a "Marketing Studio" item that brings the tab forward. A Marketing
Studio tab without its key asks the person to run `marketing-studio` again.

Local Git is the default. Separate local repositories avoid contention over an
index and HEAD. Remote mode retains each studio's native clone and content-folder
conventions. Native data directories and assistant skill locations are unchanged.

Marketing Studio discovers bundled source studios first when run from a checkout;
`status` names each studio's folder and version and marks Git checkout copies.
A managed suite prefers native installed copies so both launchers run the same
version. Explicit installation paths remain authoritative. Child links stay in
memory and travel through private pipes. Closing Marketing Studio stops only
process groups it started. Each launch writes the studio's standard error to
`logs/<studio>.log` in the Marketing Studio data folder and keeps the launch before
it as `<studio>.previous.log`. A studio that stops or times out before opening is
reported with that log's path and its last 12 lines.

The user CLI offers open, setup, status, doctor, install, update, rollback, and
uninstall. Repeated open/setup commands contact a same-user Unix socket with mode
0600 and reuse the running app. Socket messages are bounded and contain no session
keys. Long custom data paths use a verified private short-path directory. Status
and doctor neither start the app nor contact providers.

`serve` runs the home server without opening a browser. When the first browser or
studio open fails, including on a computer without a screen, the server keeps
running: a terminal is shown the reason with the private link, and a pipe is
given the reason in its JSON line without the session key.

## Installation and updates

The suite installer stages a content-addressed runtime, uses the native installers
for the requested studios, writes the umbrella launcher and `~/.local/bin` command,
and records the managed pointers. It snapshots only known installation metadata,
launchers, and skill links for failure recovery and rollback. Workspace content
and settings are excluded from these writes. Running studios block installation.
A repeated install of identical content retains the previous rollback record.

The installed studios remain usable through their own commands and double-click
launchers. Uninstalling Marketing Studio leaves them in place. Updates use a
newer downloaded suite or subset installer; suite-managed native update buttons
defer to that installer to keep shared dependencies consistent.

New guidance comes from this repository at explicit studio manifest paths. Old
or custom sources retain their existing layout, and old repositories remain
readable after retirement. Archived release downloads continue to work.

## Verification

One root check runs the home/core/installer suite, every native studio suite and
validator, Blog Studio's pinned lint/build checks, native setup and launch checks,
and synthetic Hub journeys. The shared Tart runner owns disposable VM lifecycle
and retains logs. No test uses real team content or starts paid provider work.

## Private release runtimes

Platform bundles add `runtime/`, prepared `companions/`, and `distribution.json` to
the ordinary suite inventory. `pins/runtimes.json` pins runtime downloads and Python
dependency notices by SHA-256; the ordinary bundle manifest also covers their extracted
files. Release preparation runs in a disposable HOME with user npm configuration
excluded and lifecycle scripts disabled. Application code remains standard-library
Python with no frontend build step.

Installation runs each native installer with Python from the retained suite version.
Generated native launchers prepend that version's private Python/Node paths. Prepared
companions are copied to upstream version folders and linked through upstream discovery
paths under their existing install locks. No npm command or companion download is needed
on the user's computer. Workspaces, assistant sign-ins and gcloud remain external.

## Background start and stop

`marketing-studio start` runs `marketing-studio serve` detached, in its own session,
with output appended to `home.log`, and waits until the private control socket
answers. `start`, `stop` and `restart` then use that same-user socket (state,
start, stop, shutdown); a shutdown is answered first, then stopped the way Ctrl-C
does, so the server closes its control socket, network listeners and studios in order.

Each studio child is recorded in the data folder's `run/` folder with its process
and start time, never its link. A stop first lists assistant jobs (codex, claude or
gemini processes under the studio) and refuses unless `--force` is given. A studio
left running by a Marketing Studio that stopped abruptly is stopped at the next
start, unless it has a running job, and by `stop --all`. Only a recorded process
that still runs this data folder's studio bridge is ever signalled.

## Optional local-network access

`marketing-studio serve --lan` (or `start --lan`) adds fixed-destination bridges on one private IPv4
interface. Native servers continue to bind loopback and validate their original
session keys and origins. Each studio keeps its own browser origin, assets, API
routes, and session storage. Marketing Studio returns the bridge's private link
when a phone launches a studio. Bridges validate incoming Host/Origin and session
headers before translating the origin to the fixed loopback destination; they
never accept arbitrary proxy destinations. The listeners are owned by the umbrella
process and close on shutdown. The default CLI mode remains loopback-only.
Network mode is HTTP on a trusted LAN; see [the access boundary](local-network.md).
The bridge adds `X-Marketing-Studio-Via: network` to every request it carries. Marketing
Studio's page and the shared setup page (`studio_core.onboarding`) decide each route for
such a caller (`PHONE`, walked by `tests/test_home_phone.py` and
`tests/test_onboarding_phone.py`) and give it words in place of each folder of this
computer an answer holds (`PHONE_HIDES`, `onboarding.phone_answer`), and the deck studios ask
`studio_core.shared_runner.caller`; a repository address from a phone is judged by one rule,
`studio_core.repository_address.web_repository`. See
[what a phone can change](local-network.md#what-a-phone-can-change) and
[what a phone is shown](local-network.md#what-a-phone-is-shown).

## Shared research contract

Blog Studio, Presentation Studio and Training Studio explicitly integrate the
purpose-led, independently reviewed Harness Research schema-2 bundle. Infographic
Studio imports a finished bundle and never starts research. See [the handoff and compatibility contract](research-synthesis.md).

## Infographic Studio

`studios/infographic/` owns supplied-information capture, located evidence, story
choices, branded one-page composition, scoped image adapters, actual-image review,
revision history, exact approval and local PNG/PDF/SVG/text delivery. Marketing
Studio owns shared settings and launch; the native CLI and page also run independently.
Its native pipeline is Python standard library code with no frontend build or
Research/Slides runtime. Brand add-ons retain their own optional prerequisites.

Captured bytes, generated images, private job intents and exports live in an owned
local workspace outside this repository. Image intent precedes external execution;
uncertain/late/cancelled work cannot silently replace current content or replay.
Immutable exports bind current inputs/scene/checks/approval; export retries do not
regenerate images. Its document intake, Google reads, research imports, studio handoffs
and optional team sharing are described below. See the [native guide](../studios/infographic/README.md).


### Infographic Studio document and team boundaries

Native document intake captures bounded original bytes, readable text, locations and gaps.
Explicit Google reads use a fixed shared Drive/Docs transport with in-memory gcloud tokens;
public reads pin validated global DNS addresses across redirects without proxy bypass.
New Google document delivery converts a private OOXML package through one resumable upload,
bound to a durable request intent and the exact approved local export. Uncertain writes are
reconciled by private application identity, never replayed. Local PDF remains independent.

Schema-2 research imports verify copied helper state and the complete reviewed evidence bundle,
retain the verifying helper revision, and recheck captures on consumption. Selected studio
handoffs snapshot only the chosen visible material. Optional team sharing uses an independent
owned clone, exact inventory/claim/head/destination guards and non-forced Git pushes. Local
workspace ownership and approval never transfer through an import. Prompts and image jobs do
not enter shared inventories; private source/art bytes require explicit selection.

## Shared research ownership

Marketing Studio owns `studio_core.research_sources`, `google_reference`,
`source_documents`, `research_session`, `research_transport` and `research_text`.
The first three capture selected references (`google_reference` reads Google
Slides decks through `pptx_slides`, from a Google Drive PowerPoint export); the controller coordinates bounded
invocations through the pinned Harness Research collection protocol.
`source_folders` lists one folder a person names, on this computer or in Google
Drive, and `research_sources` reads each document found as an ordinary source,
within stated limits and with every skipped document reported (`xlsx_sheets`
reads a Google Sheets export or an .xlsx file, every sheet). Harness
Research owns packets, registries, assembly and review validation. Python does
not implement another evidence merger.

`ui-kit/research.js` owns the source picker, scope, Google tab selection, hidden
worker options and progress rendering. Studios provide authenticated endpoint
adapters and their final authoring actions. Packaging writes the same shared files
into each independently runnable product. Marketing Studio need not be running.
Private source drafts/checkpoints stay in the user's workspace, outside automatic
Git sharing. Existing serial records retain their original execution protocol and
saved companion capability.
