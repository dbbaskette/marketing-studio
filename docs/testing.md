# Testing

The record of the first implementation's checks is in
[Initial implementation verification](archive/verification.md); this guide is the current one.

Infographic Studio has its own disposable native suite, also included in the root
check and the four-studio setup/launch/distribution matrix. From the repository root:

```sh
python3 -m unittest discover -s studios/infographic/tests -v
```

The optional renderer tests require an explicit `INFOGRAPHIC_STUDIO_TEST_RENDERER`
path to an installed headless Chromium executable. They use disposable profiles
and synthetic graphics and never start assistant or image-provider jobs. The
[rendering decision](../studios/infographic/docs/rendering-decision.md) describes
the graphics smoke command and visual inspection of its real PNG/PDF/SVG outputs.
Provider command/capability tests use stand-ins; they do not attest live account
access, generation, editing, or visual inspection.

`bash scripts/ci/check.sh` is the suite verification entry point. It runs Python
and JavaScript syntax checks, Marketing Studio's tests, every studio's native
suite and package validator, standalone setup/launch acceptance, a synthetic
Blog Studio Hub journey, and shared-studios acceptance. Blog Studio's pinned
lint tools are installed from its `requirements-dev.txt` in a disposable tools
virtual environment. Logs are retained per outcome. Acceptance Git fixtures run in local disposable
storage; they are copied to the results mount after commands finish. The shared
mount is used for records, not as an active Git working directory.

Tests cover settings merges and locking, stale forms, HTTP access controls,
native workspace contracts, private CLI reuse, deterministic full/subset
archives, source-independent installs, repeat installs, the one version an update
keeps (no launcher, link or record names a version folder; a link or leftover beside
the versions is removed without being followed; a folder that cannot be removed is
reported), rollback's refusal once the earlier version is gone, failed-install
restoration with the old version still whole, active-work refusal, and content
retention. Shell bootstrap tests
replace package managers and assistants with disposable fixtures; they never
install packages or access an account on the development computer.

On the configured macOS development machine, `scripts/ci/tart-macos.sh` reuses
the shared `macos-test-suite` runner and a stopped base. Inspect with `--dry-run`
first. The guest copies source to disposable storage and records environment
versions and logs. PASS is written only after all checks succeed. The runner
stops and deletes its own clone. Do not stop another project's VM for a slot.

`python3 scripts/ci/native_acceptance.py` verifies the bundled studio checkouts.
It isolates HOME, Git configuration, shared settings, and native data folders.
It prepares all four workspaces and checks that later defaults cannot move
existing work. `native_launch_acceptance.py` runs real native HTTP servers with
test-only replacements disabling background provider and update actions. It
checks page serving, process reuse, and shutdown of owned processes.
`shared_setup_acceptance.py` starts with each independent studio in turn, finishes
the common setup over HTTP, verifies the native home and settings, then opens all
four independently without Marketing Studio. Root regression tests exercise
preview conflicts, shared completion, late workspace adoption, and the browser
transition from setup at the native root to its home page.

All tests use synthetic content and disposable local repositories. No live
assistant job, signed-in provider, private team repository, or real user settings
are needed. Signed-in provider and multi-user acceptance remain separate from
these offline checks.

## Looking at a screen in a browser

Keep the fast DOM tests in the module suites. Before releasing desk layout or refresh
changes, also run `node tests/work_first_browser.cjs` from the repository root. Use Node
with Playwright available to `require` (set `NODE_PATH` to an external test installation's
`node_modules` if needed) and its installed Chromium or set `CHROMIUM` to a local executable.
Set `PYTHON` to a supported Python executable if needed. No browser tools ship with the app.

The script opens disposable loopback servers, blocks external browser traffic and reports
the top of each working area in CSS pixels. It checks seven desktop through phone sizes,
two narrow layouts equivalent to 200% zoom, reduced motion, theme contrast, keyboard
and dialog focus, save and reopen, one redraw for five selected fixes, and a minute of
simulated progress updates. It also injects a displaced manuscript and a reset selection
to exercise the assertions. To isolate a failure, pass one or more case names after the
script name (`training`, `slides`, `presentation`, `blog`, `info`, `editor`, `home`, `stopped`,
`completed`, `savedPlan`, `crowded`, `shorten`). The two fit cases render synthetic drafts.
Set `INFOGRAPHIC_FIXTURE_FONT` to an installed font if Arial is unavailable.
Use `INFOGRAPHIC_STUDIO_TEST_RENDERER` to select a separate Chromium executable for rendering.

Each of these serves a real page over synthetic settings, a synthetic workspace and
stand-in assistants, in a temporary folder, and prints its private address. None starts a
provider job or reads this computer's studio settings:

| Screen | Start it with |
| --- | --- |
| Marketing Studio home and the Document Library | `python3 tests/library_visual_server.py` |
| Brands | `python3 tests/brands_fixture.py` |
| Training Studio, a training being written | `python3 tests/training_progress_fixture.py` |
| Training Studio, research progress in units of work: the check in parts with one working, the final brief being written, a part that failed, a stopped check, a correction round gathering again, a snapshot saved before units | `python3 tests/training_progress_fixture.py --research check`, `brief`, `failed`, `stopped`, `correction` or `legacy` |
| Training Studio, an empty workspace and a synthetic outline scan with no web access | `python3 studios/training/tests/ui/training_plan_fixture.py --new` |
| Training Studio, drafts to review | `python3 studios/training/tests/ui/training_plan_fixture.py --desk` |
| Training Studio, drafts to review with Yoodli scenarios, whose layouts wait for the brief to be marked ready | `python3 studios/training/tests/ui/training_plan_fixture.py --desk --yoodli` |
| Training Studio, a deck that stopped | `python3 studios/training/tests/ui/training_plan_fixture.py --desk --stopped-deck` |
| Training Studio, a training made in a conversation, as a saved record: one kept outside the workspace at its blueprint, to bring in; one whose record cannot be read; the same blueprint kept inside the workspace's repository, which Bring in refuses | `python3 studios/training/tests/ui/training_plan_fixture.py --desk --conversation`, `--desk --unreadable-conversation` or `--desk --kept-conversation` |
| A deck's slides, in either deck studio | `python3 tests/slide_review_fixture.py training --rendered` or `presentation` |
| Presentation Studio, an empty workspace | `python3 studios/presentation/tests/ui/intake_fixture.py` |
| Presentation Studio, a deck the earlier flow saved, as a saved record: one that opens on the desk, one with a worker's question kept for History, one whose record cannot be read, one delivered, one with nothing made | `python3 studios/presentation/tests/ui/intake_fixture.py --saved`, `--saved-question`, `--saved-read-only`, `--saved-delivered` or `--saved-nothing` |
| Presentation Studio, saved decks that wait: an interrupted opening beside another deck, decks a stopped step left marked and then recovered at start-up, a desk deck starting a step 20 seconds after the page is served, a deck another person runs and this one takes over | `python3 studios/presentation/tests/ui/intake_fixture.py --saved-interrupted`, `--saved-restarted`, `--saved-desk-working` or `--saved-taken` |
| Presentation Studio, a Selected changes deck on the desk, to upgrade to Redesign, keep content and start its priced step with stand-in jobs | `python3 studios/presentation/tests/ui/intake_fixture.py --selected`, or `--selected-again` after one deck has been upgraded and redrawn, so the priced step says how long it took |
| Blog Studio, a draft on the desk | `python3 tests/blog_browsing_fixture.py` |
| Blog Studio, blogs the earlier flow saved, as saved records: each kind (opens on the desk, finished, a waiting tool task whose ready result can be discarded, read-only), an older Team Hub workspace, a team workspace with an unreadable identity, a finished blog in a team repository | `python3 studios/blog/tests/ui/saved_fixture.py`, or with `conditions`, `team` or `team-finished` |
| Infographic Studio | `python3 studios/infographic/tests/ui/fixture_server.py --renderer <headless renderer>` |

The Training Studio conversation fixtures place trees stored under
`studios/training/tests/fixtures/saved/conversation/`; the trees under
`studios/training/tests/fixtures/saved/flow/`, which tests place in place of the helper's
retired commands, are stored beside them. Both are history: the helper commands, the
capture script and the recording switch that made them are gone, so they cannot be
captured or recorded again. A test that asks for a tree that was never stored fails and
says to reach that state from a stored tree or with desk work.

`studios/training/tests/ui/outline_fixture.py` and
`studios/presentation/tests/ui/story_fixture.py` also need `STUDIO_TEST_RESEARCH_RUNTIME`.
The home fixture stops when the process that started it ends, so run it in the foreground.
Look at each changed screen at desktop and phone width, in light and dark. This is one
person's look, not a regression check: it does not repeat itself, so a rule that must keep
holding belongs in a module suite.

To see a screen as a phone on the private link sees it, open it at phone width with the
page's requests carrying the header `X-Marketing-Studio-Via: network`, which is all that
tells a studio the network bridge carried a request; no fixture flag sets it. The
module suites set the header themselves (`PhoneSettingsTests` and `PhoneRouteWalkTests` in
each deck studio's `test_runner_page.py`, `tests/test_home_phone.py`,
`tests/test_onboarding_phone.py`).

For a setup-only repair after a full native suite run, use
`bash scripts/ci/tart-macos.sh --guest scripts/ci/guest-shared-setup.sh`.
This uses the same disposable runner and also repeats the native acceptance and
synthetic Hub/CLI journeys; it leaves the default full gate unchanged.

## Self-contained release bundles

The [local Presentation Studio packaging guide](local-presentation-bundle.md)
describes the extended Apple Silicon bundle and its regeneration command.
`tests/test_presentation_bundle.py` covers deterministic archives, executable
permissions, checksum failures, preservation of earlier builds, source/output
boundaries, dependency locks and disposable build environments.
`tests/test_bundle_sources.py` checks local configuration, tracked working-file
snapshots, Git refs, omitted private files and source integrity using disposable
Git repositories and identities.

`tests/test_distribution.py` checks runtime archive boundaries, checksums, ordinary
file materialization, platform selection, offline companion installation, refusal of
unrelated skills, restoration after a failed pointer switch, the one version kept of
each bundled companion (and none removed from a newer one installed independently),
and that a companion installer's answer is read whether it names its version folder
or only its `current` link. `tests/test_packaging_links.py` holds the shared rule for
a `versions/` folder. Bootstrap tests use fake tools and never provision the host.

Build a platform download before testing it. The acceptance script unpacks it into a
disposable HOME, excludes system Python/Node/npm from its launch path, prohibits package
managers and provider jobs, installs the suite, deletes the unpacked download, opens
all native command help, checks both companion versions, and builds a synthetic PPTX
using the bundled production dependencies. It uses no real project or user settings.

```sh
python3 scripts/build_bundles.py --platform macos-arm64
python3 scripts/ci/bundle_acceptance.py dist/marketing-studio-4.1.0-macos-arm64.zip
bash scripts/ci/tart-macos.sh --guest scripts/ci/guest-bundles.sh --dry-run
bash scripts/ci/tart-macos.sh --guest scripts/ci/guest-bundles.sh
```

The `bundles` guest runs the complete suite and the real platform acceptance check
inside the shared disposable macOS runner. Its logs retain the ZIP SHA-256, platform,
runtime versions and source state. Native checks on other platforms are separate;
a successful macOS ARM64 check does not verify Linux or Intel builds. Cross-platform
archive assembly alone is not sufficient evidence for publication.

## Presentation Studio live previews

`test_build_progress.py` exercises incremental event-log reads before process completion,
partial rendering, reconnects, revision and attempt ownership, cancellation after a
workspace is removed, and fallback for older companions. Engine and page tests keep
progress images behind the existing authenticated picture API and leave approval at
the final build gate. The UI uses the existing responsive slide pager.

For a change isolated to Presentation Studio, run
`bash scripts/ci/tart-macos.sh --guest scripts/ci/guest-presentation-progress.sh`.
This runs the complete Presentation Studio suite and validator, suite/subset package
checks, and the final platform bundle acceptance. Reuse the unchanged Blog Studio and
Training Studio evidence from the full suite run.

## Phone and LAN access

`tests/test_network.py` checks the opt-in LAN bridge against loopback-only disposable
HTTP servers: authorization, origin and Host validation, duplicate/framing headers,
request limits, fixed destinations, shutdown, key rotation, and private-link redaction.
It reads each studio's own `body_limit` (and Blog Studio's `MAX_BODY`) and requires the
bridge's limit for every address to match, sends a 5 MB source, a 500 KB section and a
10 MB picture through a loopback bridge, and checks that the computer is given loopback
studio links while a network caller is given the bridge. Every test there uses a
disposable data root, so `serve`'s orphan cleanup never sees a real session's studios.
`tests/test_qr_code.py` reads the home page's QR code back with a separate decoder.
`native_launch_acceptance.py` exercises each real native page and authenticated
listing API through the bridge, refusing unauthenticated reads and reusing child
processes. No real user state or provider jobs are involved. Blog Studio's client
checks also omit the secure-context-only UUID API to exercise LAN-safe operation IDs.
See [local-network access](local-network.md) for the user-facing connection boundary.

## Companion version requirements

`test_companion_versions.py` installs companions from the `main` branch of disposable
local Git repositories, whatever tags they have. It checks the floor (a `main` older than
it is refused with an update sentence), file-for-file checks, unsafe links, hooks never
placed or run, a fetched copy that changed, an update once `main` moves and none while it
has not, an exact bundle record, explicit consent and skipped resolution. Native installer
and upkeep suites verify the shared bindings and UI update eligibility. Tests never fetch
public repositories or install real skills.

For review-level fixes after the full suite, use
`bash scripts/ci/tart-macos.sh --guest scripts/ci/guest-review-levels.sh`.
This repeats shared policy checks, Blog Studio's actual UI behavior checks,
both affected native suites, and all synthetic launch and Hub/CLI journeys.
Reuse full Marketing Studio and Blog Studio Python evidence only while those
implementations are unchanged.

## Synthesis research integration

For a launcher update, run the installed subset test in `test_suite.py`. It
checks which Python files each studio bridge loads after the download is removed.
The saved web capture retry in `test_research_units.py` starts with 10 of 15
sources checked and verifies that the remaining review and final assessment
can finish without collecting evidence or writing sections again.

`test_research_contract.py` runs against Harness Research's `main`, checked as an install checks it, with
synthetic dossiers and independent scripted invocations. Native integration suites
cover research handoff, new versus legacy selection, source hashes, revision
requests, the browser worker path, stable Training Studio citations and controlled
Blog Studio bundle sharing. They never run a provider. `STUDIO_TEST_RESEARCH_RUNTIME`
selects disposable source; the guest prepares it with checksum verification.

After unchanged root suite evidence, `bash scripts/ci/tart-macos.sh --guest
scripts/ci/guest-research.sh` runs contract and companion checks, all three full
studio suites and synthetic setup, launch and Hub/CLI acceptance journeys.

For late Stop/contract fixes after passing root, Blog Studio and Presentation
Studio suites, `--guest scripts/ci/guest-research-finish.sh` repeats the affected
shared and Presentation Studio integration checks, the full Training Studio suite
and all CLI acceptance journeys.

## Infographic Studio first release

The shared full check includes its native offline suite. Set
`INFOGRAPHIC_STUDIO_TEST_RENDERER` to an explicitly installed headless renderer to
include actual font/decode/geometry and all six-form/three-preset export checks.
The dedicated `guest-infographic.sh` Tart entry executes the full relevant suite and
prepared source-independent native package acceptance. Read [the acceptance matrix](../studios/infographic/docs/acceptance.md)
for the precise distinction between offline functionality, real rendering, live
provider validation and owner illustration-quality acceptance.

## Responsiveness regression coverage

The Week 1 audit changes use the existing Activity log and its disposable tests.
`test_activity_log` distinguishes a saved intermediate result from overlapping model
calls, counts same-second results once, and leaves unknown timings unestimated.
It also checks first usable results, retry timing, privacy and cache accounting.
`test_scan_coverage` checks long, empty and duplicate inputs and the source limit.
`test_bootstrap` simulates Node 20, 22 and 24 for each studio without installing tools.
Presentation Studio’s `WordsTests` includes first-edit/autosave focus preservation;
its DOM harness models focus loss when a connected subtree is moved. See
[the companion compatibility check](archive/research-responsiveness-contracts.md).

## Training outcomes

Use the [paired teaching benchmark](../studios/training/docs/teaching-benchmark.md) for a blinded comparison of technical workshops and CLI labs, followed by a separately scored learner transfer exercise.

### Training Studio creation and review

Run `bash scripts/ci/tart-macos.sh --guest scripts/ci/guest-training-ui.sh` from
the repository root for the full Training Studio suite and shared UI checks.
The repository mount keeps shared files available to the studio. With Playwright
available, run `node tests/studio_start_browser.cjs` for the live forms, including
level changes, validation inside collapsed Yoodli settings and saving an outline.
The Training Studio fixture uses a synthetic scan and never starts a provider.
