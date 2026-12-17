# Training Studio Core Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Training Studio skill: a Python helper that tracks one training's artifacts, approvals, exports and readiness in the directory the harness is launched in, and the guidance that takes a topic through research, a blueprint, a learner guide, a brief, a deck and practice scenarios.

**Architecture:** One directory is one training. A standard-library Python CLI keeps a session record, content-addressed history and computed status (`workspace.py`) and runs format checks and a readiness report (`checks.py`). The pipeline is guidance: a router `SKILL.md` that loads one reference per stage. Research is delegated to `harness-research` and decks to `harness-slides`; the helper never calls them or the network.

**Tech Stack:** Python 3.11+ standard library (`argparse`, `hashlib`, `json`, `os`, `pathlib`, `re`, `unittest`). Markdown guidance. No third-party packages.

**Spec:** [docs/superpowers/specs/2026-10-12-training-studio-core-pipeline-design.md](../specs/2026-10-12-training-studio-core-pipeline-design.md), revision 2. Section numbers below refer to it.

---

## How this plan is organised

This is revision 2. It follows an external review of revision 1: four increments in place of seventeen tasks, contracts in place of embedded code, and a state-transition matrix whose rows are tests.

- **Contracts first.** Part A fixes the interfaces, formats and algorithms. Code appears only where it settles a contract.
- **Tests before code, by increment.** Within an increment, write the tests for a contract, then the code. Run the targeted tests named at each milestone. Run the whole suite once at the end of increment 4.
- **Revision 1 is reusable.** Commit `1b5fc03` holds a complete, tested implementation of the previous design inside the old plan (101 tests passing). Recover it with `git show 1b5fc03:docs/superpowers/plans/2026-10-12-training-studio-core-pipeline.md`. The parts marked "carry over" below can be lifted from it; everything else is new or changed.
- **No training content in this repository.** Tests use temporary directories. Live acceptance uses directories outside it.
- **Commit at each milestone.** If the host's sandbox refuses a git write, rerun it through the host's permission flow.

## Part A: Contracts

### A1. Files

| File | Responsibility |
| --- | --- |
| `skills/training-studio/scripts/workspace.py` | Session record, artifact map, inputs, saves, history, status, approval, exports, skip, checkpoint, pin, lock |
| `skills/training-studio/scripts/checks.py` | Pure functions: blueprint lint; brief, scenario and Yoodli checks; coverage; readiness |
| `skills/training-studio/scripts/training.py` | Command line: parsing, dispatch, structured errors, the `check` aggregation |
| `skills/training-studio/scripts/validate_package.py` | Required files exist; guidance links resolve; disclosure budgets and the one-hop rule hold; `--measure` prints the table (A9) |
| `skills/training-studio/assets/profiles/yoodli.json` | Yoodli types, fields, prerequisites and limits, with provenance |
| `skills/training-studio/assets/examples/` | `blueprint.md`, `document.md`, `competitive-brief.md`, `product-brief.md`, `scenario.md`, `yoodli.md` |
| `skills/training-studio/SKILL.md`, `agents/openai.yaml`, `references/**` | Guidance (A8) |
| `tests/helpers.py` | Import path, temporary training directory, builders, sample data |
| `tests/test_workspace.py` | The state-transition matrix (A7) |
| `tests/test_checks.py` | Format checks against the examples (A5) |
| `tests/test_cli.py` | The CLI in a subprocess, including readiness |
| `tests/test_package.py` | The package validator |
| `tests/test_disclosure.py` | Each loading set in A9 fits its budget |
| `docs/progressive-disclosure.md` | The measured table of files and loading sets |

### A2. Artifacts, stages and inputs

Stages: `intake`, `research-plan`, `research`, `blueprint`, `document`, `brief`, `deck`, `scenario`, `package`, `done`. Skippable: `document`, `brief`, `deck`, `scenario`.

| Artifact | File | Stage | Inputs |
| --- | --- | --- | --- |
| `intake` | `intake.md` | intake | none |
| `research-plan` | `.training-studio/research-plan.json` | research-plan | `intake` |
| `research` | `.harness-research/research-report.md` | research | `research-plan` |
| `blueprint` | `blueprint.md` | blueprint | `intake`, `research` |
| `document` | `document.md` | document | `blueprint` |
| `brief` | `competitive-brief.md` or `product-brief.md`, by `settings.brief_kind` | brief | `blueprint`, `research`, `setting:brief_kind` |
| `deck` | `deck-link.md` when `settings.deck_target` is `google`, else `deck.pptx` | deck | `blueprint`, `document` (or `research` when document is skipped), `setting:deck_target`, `setting:brand` |
| `scenario:<id>` | `scenario.md` for `main`, else `scenarios/<id>.md` | scenario | none |
| `yoodli:<id>` | `yoodli/<id>.md` | scenario | `blueprint`, `brief`, `scenario:<id>`, `profile` |

**Levels.** `session['levels']` is empty for a plain training, or a sorted list drawn from `101`, `201`, `301`, `401`. In a levelled training every artifact from `blueprint` down exists once per level:

- its name is the base name with `@<level>`, as in `blueprint@301`, `scenario:main@301`, `yoodli:main@301`;
- its file is the base file inside the level's folder, as in `301/blueprint.md`, `301/scenarios/exec-cost.md`, `301/yoodli/exec-cost.md`;
- its inputs are the same-level artifacts. No artifact of one level is an input to another level.

`intake`, `research-plan` and `research` are never qualified. Artifact names are listed shared first, then level by level in ascending order, each level in the order of the table above. A plain training cannot become levelled; levels can be added to or removed from a levelled one. Saving a blueprint updates `session['sizing'][<level or "">]`.

`inputs(root, session, name)` returns one dictionary: each upstream artifact name mapped to the SHA-256 of its file (or `None` if missing), each `setting:<key>` mapped to its value, and `profile` mapped to the SHA-256 of `assets/profiles/yoodli.json`. This dictionary is what `built_from` and `approved.inputs` store.

The `research` input is the exception: it is a fingerprint of the whole bundle, the SHA-256 of the three hashes of the live report, the record `.harness-research/research.json` and the approved copy `research-report.md`. A change to any of the three therefore makes everything built from research stale (rows 7 to 9 of A7).

Two module-level paths in `workspace.py` are resolved from the script's own location: `SKILL_DIR`, the package the helper runs from, and `PROFILE`, the Yoodli profile inside it. Tests point them at temporary copies to exercise rows 15 and 37 of A7.

Scenario discovery, computed on every read, inside each level's folder (or the training directory for a plain training): `scenario.md` is `main`; `scenarios/<id>.md` where `<id>` matches `^[a-z0-9][a-z0-9-]{0,63}$`. Both `scenario.md` and `scenarios/main.md` present is a refusal. Other files under `scenarios/` are reported as ignored, and so is a top-level `scenario.md` or `scenarios/` in a levelled training. Artifact names are the fixed ones plus `scenario:<id>` and `yoodli:<id>` for every ID that is discovered or already recorded in the session, so a removed scenario stays visible.

`yoodli` is an optional stage: off unless `init --yoodli` or `skip yoodli --clear` turns it on, and its artifacts are listed only while it is on. Skip rule: while `yoodli` is on, `brief` and `scenario` cannot be skipped; `yoodli` can be turned on only when both are wanted.

### A3. Status and approval

```python
def _status(root, session, name, known):
    spec = artifact(root, session, name)
    if spec['stage'] in SKIPPABLE and spec['stage'] not in session['settings']['stages']:
        return 'skipped'
    if spec['stage'] in session['unavailable']:
        return 'unavailable'
    current = sha256_file(root / spec['file'])
    if current is None:
        return 'not-started'
    entry = session['artifacts'].get(name)
    if entry is None:
        return 'draft'
    if any(known[upstream] == 'stale' for upstream in spec['upstream']):
        return 'stale'
    if entry['built_from'] != inputs(root, session, name):
        return 'stale'
    approved = entry.get('approved')
    if (approved and approved['sha256'] == current
            and approved['inputs'] == entry['built_from']
            and (name != 'research' or research_intact(root, session))):
        return 'approved'
    return 'draft'
```

`research_intact` is true when the record `.harness-research/research.json` and the copy `research-report.md` both hash to what `session['research']` recorded at approval.

`save(root, name, source=None, built=False, coverage=None)`:

- `source` given: refuse for `research`; validate every input exists; snapshot the on-disk file to history; replace it atomically; record with inputs re-pinned.
- `built=True`: record the on-disk file with inputs re-pinned.
- neither: record the on-disk file and keep `built_from` (pin it only if there is no record yet).
- `coverage` (deck only): validate that every key is an objective in the blueprint and every value is a list of positive integers; store `{deck_sha256, blueprint_sha256, at, objectives}`.
- Saving the blueprint updates `modules` and `size`.

`approve(root, name, accept_stale=None)`:

1. Refuse if the artifact is skipped or unavailable, or its file is missing.
2. Refuse if any upstream artifact is neither approved nor skipped.
3. Record the on-disk content as a hand edit (history snapshot, new hash, inputs kept).
4. If `built_from` differs from the current inputs: refuse without a reason; with one, append `{at, artifact, decision: 'accepted-stale', from, to, reason}` to `decisions` and re-pin.
5. Set `approved = {sha256, inputs, at}`.
6. For `research`: require the record's `schema == 1` and `owner == 'harness-research'` (otherwise findings are `None` with a warning); store `session['research'] = {report_sha256, record_sha256, run}`; copy the report to `research-report.md`; store the findings index; warn about pending questions.

`export(root, name, file=None, unavailable=None)` applies to `document`, `brief` and `yoodli:<id>`. The default file is the source path with `.docx`. It stores `{file, source_sha256, sha256, at}` or `{unavailable: reason, at}`. Export state is `current`, `outdated` (the source hash or the export's own hash no longer matches), `missing` (no record, or the file is gone) or `unavailable`.

### A4. Command line

All commands print JSON. A refusal, malformed JSON, a missing or unreadable file and a permission error all print `{"error": "..."}` and exit 2. `--dir PATH` before the command selects another directory.

| Command | Flags |
| --- | --- |
| `init` | `--title T` (required), `--levels 101,301` (omit for a plain training), `--brief-kind product\|competitive` (default `product`), `--deck-target pptx\|google`, `--brand B`, `--approval chat\|page` (default `chat`) |
| `status` | none. Output adds `scenarios` (`found`, `ignored`) and each artifact's `export` state |
| `save ARTIFACT` | `--from FILE` or `--built` (mutually exclusive), `--coverage FILE` |
| `approve ARTIFACT` | `--accept-stale REASON` |
| `export ARTIFACT` | `--file PATH` or `--unavailable REASON` |
| `skip STAGE` | `--reason R`, `--unavailable`, `--clear` |
| `checkpoint` | `--stage`, `--level`, `--next`, `--question` or `--no-question`, `--gate ARTIFACT`, `--approval chat\|page`, `--deck-target`, `--brand`, `--brief-kind`, `--levels` or `--add-level` (levelled trainings only). It returns `review`, the review file of the artifact at the gate |
| `pin SKILL` | `--task`, `--runtime`, `--run`, `--level` (one `harness-slides` task per level) |
| `check` | `--complete`, `--all`. Exit 1 if any check failed; with `--complete`, exit 1 unless ready. Lists only the checks that did not pass unless `--all` is given |

`check` output:

```json
{
  "checks_passed": false,
  "ready": false,
  "blocking": ["document is draft", "document.coverage failed", "No scenario file found"],
  "limitations": ["deck unavailable: harness-slides is not installed"],
  "passed": 4,
  "checks": [{"check": "document.coverage", "status": "failed", "basis": "declared",
              "problems": ["O2 is not covered by any section."]}],
  "practice": {"exercised": ["O2", "O3"], "not_exercised": ["O1"]},
  "warnings": []
}
```

`status` returns one status per artifact as a flat map, the stages marked unavailable as `unavailable_stages`, and a `research` summary once research is approved: its approval time, run and the count of findings by status. Neither command returns the session record or its event log. `approve` also returns `failing_checks`, the checks failing at that moment.

A decision moves the training on. When `approve`, `accept` or `skip` finishes the step the training is at, or a later one, the training moves to the next step that still has work: the shared stages, every level's blueprint together, then each level's own stages, lowest level first, then the package. Skipped, unavailable and finished steps are passed over. `stage`, `level` and `next_step` are set, and the decision returns `said`, what was decided, beside `next_step`. A step with more to approve stays, and `next_step` names what is left. Approving an earlier artifact again moves nothing. `--levels` never drops a level with work in it; `--add-level` adds one, and a training past its blueprints goes back to the blueprint stage for it.

Readiness (spec 6.7):

- Every artifact of a wanted stage must be `approved`; otherwise `blocking` gets `<artifact> is <status>`.
- A wanted scenario stage with no scenario file is blocking.
- A failed check is blocking. A check that could not run is blocking, unless it belongs to a skipped or unavailable stage.
- A pending question is blocking.
- An artifact approved with `--accept-stale` is a limitation, with its reason.
- An `outdated` export is blocking. When the scenario stage is wanted, the brief's export must be `current`; if it is `unavailable`, that is a limitation reading "Yoodli handoff incomplete: no brief export"; if `missing`, it is blocking.
- Skipped and unavailable stages, and other `missing` or `unavailable` exports, are limitations.
- `ready` is true when `blocking` is empty.

### A5. Formats and checks

Every format has an example under `assets/examples/`. The example is the template the guidance links to and the fixture the tests read.

**Blueprint.** As revision 1, with three changes. In a levelled training the `## Frame` section has a line `Level: 301`, which must match the level of the folder; a mismatch or a missing line fails `blueprint.structure`. When two levels state the same objective, ignoring case and spacing, `check` adds a warning naming both. The assessment line is `- O1: Check: <question> | Observe: <what practice should show>`. The section `## Practice plan` replaces `## Interactive plan`; each line is `- <scenario-id>: <mode>. Objectives: O2, O3. <note>`, and the section is optional. Checks: `blueprint.structure`, `blueprint.objectives`, `blueprint.key-points`, `blueprint.citations`. In a levelled training every check name carries its level, as in `blueprint.structure@301` and `yoodli:main.fields@301`. A practice-plan line with an unknown mode or objective fails `blueprint.structure`. Carry over the parser and lint from revision 1 and drop the per-module mode requirement.

**Research plan.** `research-plan.items`: the plan is a JSON object with `purpose` `planning`, a known `scope`, no `input_files`, and 1 to 30 items, each with a unique lowercase ID and question text.

**Document.** As revision 1. The check is renamed `document.coverage` and its result carries `"basis": "declared"`.

**Brief.** Title `# Competitive brief: <title>` or `# Product brief: <title>`. Numbered sections, in order:

| # | Competitive | Product | Evidence section |
| --- | --- | --- | --- |
| 1 | Executive summary | Executive summary | no |
| 2 | Comparison | What it is and where it fits | yes |
| 3 | Differentiators | Capabilities | yes |
| 4 | Limitations | Limitations | yes |
| 5 | Qualification questions | Qualification questions | yes |
| 6 | Objections and responses | Objections and responses | yes |
| 7 | Unknowns | Unknowns | no |
| 8 | Sources | Sources | no |

An evidence section names its findings in `<!-- findings: licensing migration-effort -->` under its heading.

- `brief.sections`: every section for the kind is present, in order, and not empty.
- `brief.findings`: every evidence section names at least one finding; each exists in the findings index and is `supported`, except that section 6 may also name `contradicted` findings. `unavailable` when there is no findings index.

**Scenario.** Title `# Scenario: <name>`. Required sections: `## Situation`, `## Learner role`, `## AI role`, `## Opening`, `## Success criteria`. Optional: `## Mode`, `## Concerns and pushback`, `## Questions`, `## Constraints`, `## Session settings`. Success criteria are list items, numbered by their order from 1.

- `scenario:<id>.sections`: required sections present and not empty; at least one success criterion; `Mode`, if present, is one of the four modes.

**Yoodli scenario.** First line after the title: `<!-- scenario: <id> -->`. Headings and fenced `text` blocks as revision 1: `## Roleplay name`, `## Type`, `## Description`, `## Context`, `## Personas` with `### Persona N` and `#### Name`, `Role`, `Demeanor`, `Background`, `Behaviors`, `## Objections`, `## Goals` with `### Goal N` and `#### Name`, `Type`, `Explanation`, `Achieved`, `Missed`, then `## AI assets`, `## Knowledge-based goal source`, `## Settings`. Under each `### Goal N`, outside the blocks: `<!-- criterion: 2 -->` (required, one or more numbers) and `<!-- assesses: O3 -->` (optional).

- `yoodli:<id>.fields`: required fields present; every persona has all five fields; the type equals `profile.mode_types[mode]` for the scenario's mode; goal types are in the profile; no duplicate heading path; no unterminated fence.
- `yoodli:<id>.limits`: every limited field is within its limit, and every count the file states is the real one. The result carries `counts`.
- `yoodli:<id>.mapping`: every success criterion number in the scenario file appears in some goal's `criterion` comment; no goal names a criterion out of range; every `assesses` objective exists in the blueprint.

**Coverage and practice.**

- `deck.coverage`: `unavailable` unless a review is recorded and its `deck_sha256` and `blueprint_sha256` match the current files; then failed for any objective with no slides. Carries `"basis": "reviewed"`.
- `practice` (not a check): the objectives named by `assesses` comments across all Yoodli scenarios, and those not named. A `handle` objective that no scenario exercises adds a warning.

### A6. Yoodli profile

```json
{
  "schema": 1,
  "profile": "yoodli",
  "types": ["Custom", "Tutor", "Pitch", "Objection Handling", "Questionnaire", "Interview"],
  "mode_types": {"roleplay": "Objection Handling", "pitch": "Pitch", "tutor": "Tutor", "questionnaire": "Questionnaire"},
  "persona_fields": ["Name", "Role", "Demeanor", "Background", "Behaviors"],
  "persona_required_types": ["Objection Handling", "Pitch"],
  "goal_types": ["Binary", "Rated", "Compound", "Knowledge-Based", "Screenshare"],
  "prerequisites": [
    "Builder: a role that can create roleplays in the organisation",
    "Roleplay Agent: organisation access and the Conversational Roleplay feature"
  ],
  "roleplay_agent": {
    "creates_custom_goals": false,
    "files_max": 5,
    "urls_max": 1,
    "source": "https://support.yoodli.ai/en/articles/15960287-create-roleplays-with-roleplay-agent"
  },
  "limits": {
    "context_chars": {"value": 10000, "source": "https://support.yoodli.ai/en/articles/9048809-yoodli-release-notes", "retrieved": "2026-10-12", "verified": null}
  }
}
```

`limits` has an entry of the same shape (`value`, `source`, `retrieved`, `verified`) for `personas_max`, `goal_explanation_chars`, `goal_achieved_chars` and `goal_missed_chars`, with the sources in Appendix A of the spec. `verified` is the date a limit was confirmed in the live builder, `null` until then. The check functions take the profile as an argument, so tests pass both a profile with every limit verified and one with none. The "provisional" warning appears when any limit used is unverified.

Before writing the profile, re-read the Roleplay Agent and AI Assets pages cited in the review and record only what they state.

### A7. State-transition matrix

Each row is one test in `tests/test_workspace.py` or, where it names `check`, `tests/test_cli.py`. Rows that name the page are in `tests/test_desk.py`. "Approved chain" means intake, research-plan, research, blueprint and document built and approved in order.

| # | Given | When | Then |
| --- | --- | --- | --- |
| 1 | Approved chain | `blueprint.md` edited by hand | blueprint `draft`; document `stale` |
| 2 | Row 1, then blueprint approved | `save document --built`, bytes unchanged | document `draft`, not `approved` |
| 3 | Row 1, then blueprint approved | plain `save document` | document still `stale` |
| 4 | Row 1, then blueprint approved | `approve document` | refused |
| 5 | Row 1, then blueprint approved | `approve document --accept-stale R` | `approved`; decision holds old inputs, new inputs and R |
| 6 | Approved chain | intake edited and approved; `approve research-plan --accept-stale R` | plan `approved`; research `approved`; blueprint `stale` |
| 7 | Research approved | `research-report.md` edited | research `draft`; blueprint `stale` |
| 8 | Research approved | `.harness-research/research.json` changed | research `draft` |
| 9 | Research approved | live report changed | research `draft`; blueprint `stale` |
| 10 | Research record with `schema` 2 or another `owner` | `approve research` | findings `None`; warning returned |
| 11 | Deck approved | brand changed | deck `stale`; document and brief unchanged |
| 12 | Deck approved as `deck.pptx` | deck target set to `google` | deck `not-started` |
| 13 | Brief approved as product | brief kind set to `competitive` | brief `not-started` |
| 14 | `yoodli:main` approved | `scenario.md` edited | `scenario:main` `draft`; `yoodli:main` `stale`; document and brief unchanged |
| 15 | Two Yoodli scenarios approved | the profile file changes | both `stale`; nothing else changes |
| 16 | No scenario files | `scenarios/exec-cost.md` created | `scenario:exec-cost` `draft` and `yoodli:exec-cost` `not-started` are listed |
| 17 | `yoodli:exec-cost` approved | its scenario file deleted | scenario `not-started`; Yoodli `stale`; both still listed |
| 18 | `scenario.md` and `scenarios/main.md` both exist | `status` | refused as ambiguous |
| 19 | `scenarios/Draft Notes.md` and `notes.md` exist | `status` | the first is listed as ignored; neither is an artifact |
| 20 | Deck saved with coverage | deck replaced | `deck.coverage` `unavailable` |
| 21 | Deck saved with coverage | blueprint changed | `deck.coverage` `unavailable` |
| 22 | Coverage file names an unknown objective, or slide 0 | `save deck --coverage` | refused; nothing recorded |
| 23 | Document export recorded | `document.md` edited | export `outdated` |
| 24 | Export recorded | export file deleted | export `missing` |
| 25 | Brief export recorded unavailable, scenario wanted | `check` | limitation "Yoodli handoff incomplete"; not blocking |
| 26 | Blueprint with M1 and M2 saved | blueprint saved with M1 only | `modules` is `['m1']`; `size` is `lesson` |
| 27 | Document approved | `document.md` deleted | document `not-started`; `ready` false |
| 28 | Everything approved, stage `done` | an approved file edited | `ready` false |
| 29 | Yoodli on | `skip brief` or `skip scenario` | refused |
| 30 | Yoodli and brief skipped | `skip yoodli --clear` | refused until brief is restored |
| 31 | Deck marked unavailable, everything else approved | `check --complete` | `ready` true; deck listed under limitations |
| 32 | Blueprint only | `check` | `checks_passed` true; `ready` false; blocking names the missing artifacts |
| 33 | Lock held by a live process | any command that changes state | refused; record unchanged |
| 34 | Lock left by a process that no longer exists | a command that changes state | succeeds |
| 35 | `session.json` is not JSON, or lacks a required key | any command | `{"error": …}`, exit 2; file unchanged |
| 36 | A managed file is a symbolic link | `save` | refused |
| 37 | The directory is, or contains, the skill package the helper runs from | `init` | refused |
| 38 | A deliverable's name is already taken | `init` | refused, naming the files |
| 39 | Upstream is `draft` | `approve` | refused, naming the upstream artifact |
| 40 | Hand edit after a save | `approve` | edit recorded; `approved`; history holds both versions |
| 41 | A hand edit that was never saved | `save --from` | history holds the hand edit and the new version |
| 42 | Levels 101 and 301, both approved through the document | `301/blueprint.md` edited | `blueprint@301` `draft`; `document@301` `stale`; every 101 artifact unchanged |
| 43 | Levels 101, approved through the document | `checkpoint --levels 101,301` | the 301 artifacts are listed as `not-started`; every 101 artifact unchanged |
| 44 | Levels 101 and 301 approved through the brief | the research bundle changes and research is approved again; then `approve blueprint@101 --accept-stale R` and `approve brief@101 --accept-stale R` | `document@101` is `approved` again with no approval of its own; every 301 artifact below research is still `stale` |
| 45 | A plain training | `checkpoint --levels 101` or `--add-level 101` | refused |
| 46 | Any directory | `init --levels 101,501` | refused, naming the valid levels |
| 47 | Level 101 with `101/scenario.md` and `101/scenarios/exec-cost.md`, and a top-level `scenario.md` | `status` | `scenario:main@101` and `scenario:exec-cost@101` are listed; the top-level file is reported as ignored |
| 48 | Levels 101 and 301; 101 complete, 301 not started | `check --complete` | `ready` false; blocking names the 301 artifacts |
| 49 | Levels 101 and 301 whose blueprints state the same objective | `check` | a warning names both levels; no check fails |
| 50 | `301/blueprint.md` whose frame says `Level: 201` | `check` | `blueprint.structure@301` fails |
| 51 | Everything approved | `checkpoint --question Q` | `ready` false until `--no-question` |
| 52 | A stale artifact approved with `--accept-stale R` | `check` | limitations name the artifact and R |
| 53 | A research plan with 31 items, a bad ID, empty text or `input_files` | `check` | `research-plan.items` fails |
| 54 | `deck.pptx` that is not a PowerPoint file | `save deck` | refused; nothing recorded |
| 55 | Levels 101 and 201 | `pin harness-slides --level` for each | two pins, one per level |
| 56 | A Yoodli file stating "12 of 10,000 characters" for a 666-character field | `check` | the limits check fails |
| 57 | A levelled training with a top-level `scenarios/x.md` | `check` | a warning names the file |
| 58 | A new training | `init` without `--yoodli` | no Yoodli stage and no Yoodli artifacts |
| 59 | Yoodli off, a scenario file present | `skip yoodli --clear` | `yoodli:<id>` is listed as `not-started` |
| 60 | Yoodli off | `skip brief` while scenarios are wanted | allowed; scenario files do not need the brief |
| 61 | Yoodli off; everything else approved | `check --complete` | `ready` true; no Yoodli limitation; practice taken from the practice plan |
| 62 | Row 61 | `skip yoodli --clear` | `ready` false until each Yoodli scenario is built and approved |
| 63 | A stale document | its text is replaced from a file as an edit (a Google Docs pull) | history keeps the old version; the document is still `stale` |
| 64 | A training started with no copies asked for | everything approved | `exports` and `google_docs` are empty; `ready` true with no limitation |
| 65 | Copies do not include `word` | `export document` | refused, naming `checkpoint --copies`; nothing recorded |
| 66 | Yoodli on, no copies asked for | `status` | `exports` lists the brief and each Yoodli file, not the document |
| 67 | Copies include `google`; document and brief approved, no Doc made | `check --complete` | `ready` true; limitation "is not in a Google Doc" for each |
| 68 | Copies include `google`; document pushed | `document.md` changed and approved | `google_docs` says `outdated`; `check` blocks until it is pushed again |
| 69 | Document approved, no copies | `checkpoint --copies word`, then `--copies` alone | export `missing`, then not listed; no artifact changes status |
| 70 | Yoodli on, copies are `google` only | `status`; `export brief` | `exports` is empty; the export is refused |
| 71 | Row 70; everything approved, no Doc made | `check --complete` | blocked: the brief is not in a Google Doc and is the file to upload; the document is a limitation |
| 72 | Row 71 | the document and brief are pushed | `ready` true, no limitation, no `.docx` anywhere |
| 73 | Research saved, not approved | `status` | `research` gives the run and the counts from the live record, `approved_at` null; the same again once approved research changes |
| 74 | A new training, or a record written before approval could move | `init` without `--approval`; `status` | `approval` is `chat`; `gate` null; `requests` empty |
| 75 | Approval `chat` | `checkpoint --approval page` | `approval` is `page`; the event says who moved it |
| 76 | Approval `page` | `checkpoint --approval chat` from the command line; the same from the page | refused, naming the page; then `chat` |
| 77 | Approval `page`, a draft | `approve A`, with or without `--accept-stale` | refused, saying it is decided on the page and how the user opens it; nothing approved, no review written |
| 78 | Approval `page` | `approve intake` | approved, `by: chat` |
| 79 | Approval `page` | `skip S --reason R`; `skip S --clear` on a stage left out | refused; stages unchanged |
| 80 | Approval `page` | `skip S --unavailable --reason R`; `skip S --clear` on a stage still wanted | allowed: a report, not a decision |
| 81 | Approval `page` | a `revise` or `rebuild` recorded as made in chat | refused; no request |
| 82 | A draft at its gate | a decision with `by: page`; one from the command line | `by` is on the approval and in the event log: `page`, or `chat` |
| 83 | A stale artifact, its inputs approved | decision `accept` without a reason; with one | refused; `approved`, the reason and `by` kept |
| 84 | A draft | decision `revise` without a note; with one | refused; nothing approved, `requests` gains `{artifact, kind, note, at}` |
| 85 | A draft | decision `rebuild`, with or without a note | nothing approved; a request is opened |
| 86 | An open request | plain `save`, or an edit pulled from elsewhere; `save --built` or `--from` | still open; closed |
| 87 | An open request | the artifact is approved | closed |
| 88 | A question pending and a gate recorded | any decision | `pending_question` and `gate` cleared; `said` says what was decided, with a long note shortened; `next_step` is the same, unless the training moved on (row 99) |
| 89 | A draft at its gate | any decision, on the page or in chat | a dated entry in `reviews/<artifact>.md`, the note quoted; the file is made if missing and never written through a link |
| 90 | A draft at its gate on the page | decision `skip` with a reason | the artifact's stage is skipped for every level; without a reason, refused |
| 91 | A stage left out | decision `restore` on the page | the stage is wanted again |
| 92 | The page showed one version; the file then changed | `approve` or `accept` naming the version seen | refused; nothing approved |
| 93 | A draft | `checkpoint --gate A`; `checkpoint --no-question` | `status` reports `gate` A; then null |
| 94 | Any | `checkpoint --gate` naming something that is not an artifact | refused; nothing recorded |
| 95 | Everything approved | a change or a rebuild is asked for | `check --complete` is blocked until the request closes |
| 96 | Approval `page`, a draft at its gate | the page approves it | `approve` from the command line was refused; `status` shows `approved`, the gate and question cleared, `by: page` |
| 97 | Approval `chat` | any decision sent from the page | refused until approval is moved to the page |
| 98 | A question recorded and no gate | the page lists the training | the first artifact in pipeline order that is a draft or stale is at the gate; a recorded gate wins; with neither, nothing waits |
| 99 | A draft at the stage the training is at, or a later one | `approve` or `accept`, finishing its stage | the training moves to the next stage with work in it, passing over skipped, unavailable and finished ones; `next_step` says what to do there; `said` says what was decided |
| 100 | Two scenario files at the scenario stage | one approved | `stage` unchanged; `next_step` names the one still to approve |
| 101 | Levels 101 and 301 | each blueprint approved, then each of 101's stages, then 301's | the training stays at `blueprint` until both are approved, then moves through 101, then 301, then to `package` |
| 102 | The training at the brief | the document approved again after an edit | `stage` unchanged; `next_step` says what was decided and what comes next |
| 103 | The training at the deck | `skip deck`; then `skip deck --clear`; a request or another stage skipped | moves on to the scenarios; the rest move nothing |
| 104 | Row 99, or row 101 after the blueprints | the old guidance's `checkpoint --no-question --stage <next> --next "<step>"` | `status` unchanged |
| 105 | Level 101 with a file in `101/` | `checkpoint --levels 301` | refused, naming the file, `--add-level` and how to drop the level; record unchanged |
| 106 | Level 101 and 301, no file in `301/` | `checkpoint --levels 101,201` | levels are 101 and 201 |
| 107 | Levels 101 and 301 | `checkpoint --add-level 201` at research; `--add-level 401` at the package; `--levels` with `--add-level` | levels added, nothing else changes at research; at the package, the training goes back to `blueprint` at 401; refused |
| 108 | An artifact at the gate | `checkpoint --gate A` | returns `review`, its review file; null with no gate |
| 109 | Word copies wanted, pandoc on the path | `export A`; then the source is edited and `export A` again | pandoc is run with `--sandbox` into a scratch folder; the `.docx` is written beside the source and recorded; export `current` each time |
| 110 | Word copies wanted | `export A` with no pandoc, a pandoc that fails or never finishes, or one without `--sandbox` and a source that names a picture | export `unavailable`, with a plain reason; no `.docx` left behind. A `.docx` made another way is recorded instead, unless it is the copy already recorded against an older source |
| 111 | The home folder; a folder holding `skills/training-studio/SKILL.md`, or inside one | `init` | refused, each in words of its own; no record written |
| 112 | A stale artifact; a missing reason; an upstream not approved | `approve A`; `approve A --accept-stale` or `skip S` with no `--reason`; `approve A` | refused, naming what changed and `--accept-stale --reason`, then `--reason`, then the artifact to approve first. On the page the same refusals name no flag |
| 113 | No shared setup, or only partially saved choices | Launch Training Studio independently | Complete shared setup is shown; no provider job starts |
| 114 | Shared setup completed in any studio | Launch Training Studio | Existing workspace retained or shared location adopted; normal home opens without another setup |
| 115 | Companion at its minimum; a newer stable release is cached for its repository and meets its `>=` requirement | Check available versions, then explicitly update | Check offers the newer target without installing; update resolves and records its exact commit and checksum. Newer installed versions are preserved. Covered by `RequirementTests.test_newer_allowed_release_is_offered_without_installing_or_fetching` in `test_runner_upkeep.py` and the suite's `test_companion_versions.py`. |
| 116 | Shared Quick, Main and Complex model profiles | Start training, research, repair a deck, then change shared defaults | New work saves resolved profiles; research and ordinary review use Main, dedicated repair uses Complex, explicit work overrides remain single model, and settings changes leave the saved run unchanged. Covered by `ModelProfileTests` in `test_runner_engine.py`, `RepairTests.test_repair_uses_complex_but_independent_review_keeps_main`, and suite `test_model_profiles.py`. |
| 117 | Shared review level saved on new browser runs; legacy runs have none | Research, generate all levels, review direction, request changes, resume, review final materials | Balanced groups all levels at two revision-bound reviews; Automatic draft retains final review only; Step by step and legacy keep existing gates. Automatic acceptance preserves input checks and records review-policy provenance. Changed inputs reject old combined decisions. Covered by `test_review_levels.py` and suite `test_review_policy.py`. |

| 118 | New schema-2 research or explicit conversation import; original runs retain schema 1 | Investigate, independently review, approve research, consume stable finding IDs, then alter a capture | The purpose-led bundle must be complete with matching digest and file hashes. Drafts block authoring; changed evidence invalidates approval and downstream inputs. Stop preserves the draft without recording a failure. Covered by `test_synthesis_integration.py` and suite `test_research_contract.py`. |
| 120 | Contract research from supplied documents only | Start with up to 8 questions or none | Write the plan from the form with no planning job and no search words. Balanced and Automatic approve under the saved policy; Step by step waits at the plan. Public web still runs the plan worker. Covered by test_row_120 and FormPlanPolicyTests. |

| 121 | Approved file, its Doc edited elsewhere | Bring the Doc’s changes in | File holds the Doc’s text, not approved; downstream out of date. Covered by `PullTests.test_row_121_a_doc_edited_elsewhere_is_brought_in`. |
| 122 | File and Doc both changed | Bring in, then choose | Both kept until chosen; theirs saved as an edit or ours pushed with force; later changes refuse the old choice. Covered by `PullTests.test_row_122_both_changed_keeps_both`. |

| 123 | Grouped run with no review layout, direction approved | Survey after upgrade | Direction stays approved and old grouping is retained; briefs are not queued twice. Covered by `test_row_123_a_run_past_its_direction_review_keeps_it`. |

| 124 | Grouped run preparing or building a level | Offer Finish this level | Hidden during shared preparation; offered during building, with the final combined review visible and waiting for all levels. Covered by `test_row_124_finish_level_waits_for_building` and `test_combined_reviews_have_beads`. |
| 125 | Work continuing after a page decision | Reach the next person stop | Keep decision feedback during work, then retire it in the existing stop commit without adding audit noise or leaving files uncommitted. Covered by `test_row_125_reaching_the_next_stop_keeps_the_existing_audit_commit`. |
| 126 | A new training with a deck; one saved before its deck's delivery was asked | Start it from the form or `init`, then `checkpoint --delivery` before and after the first outline | Asked once: a talk (`live`) by default, or read on its own (`reading`); an older training reads as `reading` and keeps it; the brand is exported and the looks drawn for that delivery, and the outline check holds to it; a change after the first outline is refused. Covered by `DeliveryRowTests.test_row_126_delivery` and `test_row_126_delivery_is_chosen_once`. |
| 127 | A new deck; a slides tool with a design session | Start without and with "Walk through each slide's design" on the form; open a training saved before it | Off by default: the deck is approved on its outline and its look, with no design session, and needs only what a deck without one needs. On: the design session runs as before and needs its capabilities. An older training reads as off; a deck already written keeps what it was written with; a redesign the person asks for still draws from a design. Covered by `WalkthroughRowTests.test_row_127_walkthrough` and `WalkthroughTests` in `test_runner_deck.py`. |
| 128 | Synthesis research at its stop, decided on the page | Ask for changes with **Bring the evidence up to date** | The research request records `refresh`, with "Bring the evidence up to date." when no words were given; the research runs again with Harness Research's refresh section and new captures; any other artifact refuses it. Covered by `RefreshRequestTests.test_row_128_a_research_request_may_bring_the_evidence_up_to_date` and `test_bringing_the_research_up_to_date_reaches_the_author`. |
| 129 | A new training; your sites shared in the studios config, or none; a run saved before the choice | Start it from the form with Research from: your documents, your sites and/or the public web, a site ticked off or added for this training; change the shared list after the start | A new form has the public web on and your sites off. Nothing that applies is refused ("Choose where research may look: …") and nothing is made; a site added on the form is checked by the runner (`/api/research-site`) and saved nowhere; a site that is not a public https base address is refused naming it. The run pins `research_from` with the exact sites; the shared list is read and never written, and a later change to it leaves the run as it was. Documents wait for the person's documents as before. An older run's `supplied-only`, `public-web` or `both` reads as documents, the public web, or both; intake brought in from a conversation is read without regard to case, and sites it cannot read are refused, never widened to the web. The plan and research task name the allowed sites; Harness Research's `source_mode` is `mixed` for documents and sites, `public` for sites alone. Covered by `test_row_129_*` in `test_runner_research_sites.py`. |
| 130 | Research running with your sites on and the public web off | A worker saves a page outside the sites, through a redirect off them, on a lookalike host or a neighbouring path | Refused before anything is fetched, naming the sites (and where a redirect led); every hop is checked and sent without its fragment; pages under a site are saved; with the public web on too, any public page is; private addresses stay refused. The research stop says how many pages were outside the sites, naming them. Covered by `test_row_130_*` in `test_runner_research_sites.py` and `test_row_130_the_research_stop_names_the_sites_a_refused_page_was_outside` in `test_desk.py`. |
| 131 | Approved file, unchanged here, its Doc edited elsewhere | Look for changes in Google Docs | The copy shows Changed in Google Docs and offers Bring the Doc’s changes in; nothing else changes until it is brought in (row 121). Covered by `CheckTests.test_row_131_a_doc_edited_elsewhere_is_found_when_asked`. |
| 132 | Research planned or done, research reads documents | Add a document | Kept and listed as not read yet; research, approvals and readiness unchanged. Covered by `test_row_132_a_document_added_after_the_plan_is_kept_and_not_read`. |
| 133 | A document added after the research | Update the research | The research request records refresh and the added names; research and everything made from it are out of date and made again under the run's level (row 128). Covered by `test_row_133_updating_the_research_reads_the_added_documents`. |
| 134 | Review the finished materials, Balanced | Ask for changes to a learner guide | The first drafts approval stays; the guide and what is written from it are written again and come back to this review; a deck drawn again is accepted on its outline by the policy and stops at its own gate first. Covered by `test_row_134_a_final_change_keeps_the_first_drafts_approval`. |
| 135 | A copy whose Doc Google cannot find | Make a new Google Doc | The old link is removed and a new Doc is made from the file as it stands; the copy is made. Covered by `test_row_135_a_missing_doc_is_made_again`. |
| 136 | A conversation training brought in, its plan not started, documents in sources/ | Bring it in | Documents are marked all added with their count; research does not wait for them again. Covered by `test_row_136_a_brought_in_training_with_documents_does_not_wait_for_them`. |
| 137 | A new training; this computer's Harness Research has no synthesis, or cannot be read | Start it from the form | Refused with "Research needs Harness Research 1.0 or newer on this computer, and the one here cannot do it. Update Harness Research, then start again." Nothing is made: no folder, record, remembered training or commit, and the shared studios config is not written. A training brought in from a conversation is not a start and is not refused. Covered by `test_row_137_a_training_is_not_started_without_synthesis`. |
| 138 | A new training from the desk start | Start, with documents added before it | Run schema 4, `flow: 'desk'` in the run and the session, no `review_policy` or `review_layout` in either, and the shared studios config is not written even with the form's default chip; intake approved by the page; nothing is researched until the documents are all added; the start promises no stops. Covered by `DeskStartTests.test_row_138_a_desk_start_saves_no_review_level` and `test_a_desk_start_writes_no_shared_level`. |
| 139 | A desk run at any gate, outline or look | The engine reaches it | Continued with `by: 'desk'`, an event `continued-on-the-desk` and a receipt in `review_events` (`level: None`); no stop, no `review:*` step and no grave finding holding it; a deck's look is the brand's default, its receipt saying "You chose the brand's default look at the start: {name}."; `person_statuses` reads a plan or material so accepted as `draft`. A saved run keeps its gates and review screens at every level. Covered by `DeskWorkspaceTests.test_row_139_a_desk_acceptance_is_not_the_person_s`, `DeskRunTests.test_row_139_a_desk_training_reaches_its_end_with_no_stop`, `test_a_desk_deck_is_continued_in_the_default_look` and `DeskStartTests.test_saved_runs_keep_their_gates`. |
| 140 | A desk run with no Harness Research synthesis | Start it from the desk | Refused with row 137's sentence, the one refusal of every start: "Research needs Harness Research 1.0 or newer on this computer, and the one here cannot do it. Update Harness Research, then start again." Nothing is made: no folder, record, remembered training or commit. Covered by `DeskStartTests.test_row_140_a_desk_start_needs_synthesis`. |
| 141 | A part of a desk training's guide, brief or plan (Ready or a draft), with something built from the material | Typed into on the desk, against the revision the form saw | Saved into the material's file with `workspace.save(edit=True, via='save')` and the page's session on the event; what it was built from is unchanged; it is accepted on the desk again, so a Ready material reads `draft` in `person_statuses`; what is built from it is held. A form that saw an older revision of that part is refused with "This draft changed since you opened it. Reload to see the latest.", and Sources with "Sources is kept from the findings cited. Change the references in the text instead."; neither saves anything. Saves are not committed one by one: they are committed together as "edit <label> on the desk", at most once a minute while typing, and always first, in a commit of their own, before a job, a Mark ready, an Update, a Keep as it is, a Send or a Pause/Resume/Stop/Try again, and when the person leaves the desk (`/api/drafts/share`, which then shares under the team's share setting). A desk training whose index is written still has no driver, and the computer that drove it there may still change it on the desk; a teammate is refused with who ran it. A lone edit is committed after a minute and on close, even during another step, without committing unfinished worker output. Recovery preserves the original History, input pins, approval and save metadata, including the global order and duplicate occurrences of interleaved saves. Takeover sets aside unshared typing before ending local work. A finished desk saved before ownership was recorded needs an explicit Take over; no computer identity is inferred from an author name. Covered by `DeskTypingTests.test_row_141_a_typed_save_keeps_the_inputs_and_holds_what_is_below`, `test_typed_saves_are_committed_together`, `test_typing_is_committed_at_most_once_a_minute`, `test_edits_are_committed_before_a_job` and `test_a_locked_part_cannot_be_typed_in`, `test_recovery_keeps_each_edit_s_history_and_identity`, `test_interleaved_saves_keep_the_global_audit_order_across_flush_and_restart` and `test_typing_flushes_during_a_step_keep_half_made_output_out_of_commits` in `test_drafts.py`, and `DeskTeamTests.test_a_finished_desk_training_is_still_its_person_s`, `test_takeover_sets_aside_uncommitted_typing_with_its_history`, `test_takeover_during_a_step_keeps_typing_and_discards_only_worker_output`, `test_takeover_after_interleaved_saves_keeps_the_entire_audit` and `test_a_pr1_finished_training_requires_an_explicit_claim_and_keeps_local_edits` in `test_runner_page.py`. |
| 142 | A guide or brief on the desk; a section note, Write again, selection or whole-material note | Queue a change while no other desk change is active | The training runs one worker at a time after the start's current step. Each section is checked inside the whole material; Sources is never rewritten by a worker and only supplied reference numbers may be cited. A result lands only on unchanged part text, including selection edits; typing during the job is committed first and preserved. A landed edit saves through the desk with `via='rewrite'`, `revise-all` or `selection`, keeps the old text in History, records fact guards and names dropped references. A dropped reference may land while its unused Sources diagnostic still blocks readiness. Whole notes run sections in order; Stop lets the current section finish and leaves remaining sections unchanged. A second job is refused. Covered by `DraftJobTests.test_row_142_a_section_note_changes_only_its_section`, `test_a_result_for_a_changed_part_is_set_aside`, `test_a_selection_replaces_only_the_passage`, `test_a_cited_finding_joins_sources`, `test_the_whole_guide_note_goes_in_order_and_stops` and `test_one_desk_job_at_a_time_and_retry_route` in `test_draft_jobs.py`. |
| 143 | A part of a desk training's guide, brief or plan, with earlier versions in its History | Restore one | Its text is saved into the material's file through the same path as a save, the save event saying `via: 'restore'`; the text it replaced is then the newest version, labelled "Restored". History is read from the training's history files and save events, with no second store. Covered by `DeskHistoryTests.test_row_143_a_restore_is_a_version` and `test_the_desk_keeps_its_versions_in_the_history_files` in `test_drafts_history.py`. |
| 144 | A desk run with a deck; the guide typed into and accepted on the desk | The run carries on | The deck is held (`drafts.held` is `{'deck@101'}`): its steps, gates and copies are left out of the survey, so nothing of it is written or drawn again and no problem is raised; its card says "Built from an earlier guide." and a card whose own input is held says "Waiting for the plan to be updated or kept.". A saved run's deck is put back through its steps, as before. Covered by `DeskHoldTests.test_row_144_a_guide_edit_holds_the_deck`, `test_a_card_below_a_held_one_waits` and `test_saved_runs_still_remake`. |
| 145 | A held material on a desk run | Update, from the page | `run['drafts']['updates'][name]` records `{at, by: 'page', scope}` in a commit "update <label> from <what>"; the material is made again whole through its own steps and nothing else is; the update closes in the commit that lands it, and nothing is held. Refused with "This is up to date." for a name not held, with "A change is already being made to this training. Wait for it, or stop it." while an update or desk job is under way, while an input of its own is held ("Update or keep the level 101 blueprint first."), for a material no step of its own makes again (a scenario the person wrote, the research plan, the research: "{Label} is not made again by the studio. Keep it as it is, or change it yourself.", which can still be kept), for a scope before scoped updates exist, and on a saved run with the desk's refusal. Covered by `DeskHoldTests.test_row_145_update_remakes_only_what_was_held`, `test_an_update_waits_for_the_one_under_way`, `test_what_the_studio_does_not_make_again_is_only_kept`, `test_an_update_names_no_scope_yet`, `test_a_card_below_a_held_one_waits` and `test_saved_runs_still_remake`. |
| 146 | A held material | Keep as it is, with or without a reason | Inputs set to the current ones; `kept-as-is` decision; Ready stays Ready, and a material accepted on the desk is accepted there again, moving the stage on; readiness lists it as a limitation; refused while an input is held, with "This is up to date." for a material not out of date, and in a plain sentence for one with nothing to keep. From the page it commits "keep <label> as it is", nothing is held and no step of it runs. Covered by `DeskWorkspaceTests.test_row_146_keep_as_it_is_takes_the_new_inputs`, `test_keep_as_it_is_refuses_what_is_up_to_date`, `test_keep_as_it_is_says_plainly_there_is_nothing_to_keep`, `test_keeping_on_the_desk_moves_the_stage_on` and `DeskHoldTests.test_row_146_keep_as_it_is_from_the_page`. |
| 147 | A draft material on a desk run, nothing held, no grave finding | Mark ready with the hash it was shown / a changed hash | `workspace.decide(…, 'approve', by='page', seen=…)`: approved `by: 'page'`, `person_statuses` reads it `approved`, and a commit "mark <label> ready"; refused with "{Label} has changed since it was opened. Read the new version before deciding." when the hash differs, with nothing committed. A held material is refused with "{Label} is built from an earlier {what}. Update it or keep it as it is first." (a held material is never Ready, and readiness waits for it); a saved run refuses it with the desk's sentence. An edit afterwards is a draft again. On the desk a copy follows Mark ready, not the desk's acceptance (`drafts.copied`: Ready, or sent with Send to a Google Doc, which makes a draft's Doc at once). Covered by `DeskReadyTests.test_row_147_mark_ready_is_the_person_s_approval`, `test_a_held_material_is_not_marked_ready`, `test_mark_ready_is_the_desk_s_alone`, `DeskCopyTests.test_copies_follow_mark_ready_on_the_desk` and `MakingTests.test_on_the_desk_a_copy_follows_mark_ready_or_a_send`. |
| 148 | A level with several cards on the desk | Mark this level ready | Each card not Ready is marked in `drafts.ORDER` (blueprint, guide, brief, deck, scenarios, Yoodli layouts), each its own decide with its `seen`; it stops at the first that cannot be and names why (a deck whose review has an unanswered question for the person, or an undelivered local draft: "Settle what needs you on {label} before marking it ready."; a finding its review left, however grave, holds nothing, row 212; a changed version: the core's sentence), returning `{'marked', 'stopped'}`, in one commit "mark level <level> ready". Covered by `DeskReadyTests.test_row_148_a_level_is_marked_ready_in_order` and `test_a_level_stops_at_a_material_that_changed_since_it_was_opened`. |
| 149 | A desk run whose materials were accepted on the desk | Survey, until every material is Ready | `package` is not due (left out of the survey) while any material is only the desk's draft, so no index is written and `assess.run_checks` (read from `person_statuses`) is not ready; once the last is marked ready, the index is written with no stop and the training is finished. A saved run writes its index as before. Covered by `DeskReadyTests.test_row_149_the_index_is_written_once_everything_is_ready`, `test_the_desk_s_acceptance_never_lets_the_package_run`, `test_saved_runs_still_write_their_index` and `DeskRunTests.test_row_139_a_desk_training_reaches_its_end_with_no_stop`. |
| 150 | A Training Studio desk run after research | Add documents after reading the price, then Update the research | Add the documents, widen public-web research to include them, and request a research refresh. Mark new or changed findings; each level’s plan and brief, and decks without guides, are held without remaking them. Active work or an unreadable document refuses the batch before research; existing documents stay and corrected filenames may be retried. Saved flows keep their existing document action. Covered by `SourceTests.test_row_150_a_source_added_after_research_updates_it`, `test_a_deck_without_a_guide_is_held_without_being_drawn`, the other `test_drafts_sources.py` tests, and `TrainingDeskScreenTests.test_add_a_source_says_its_price_first`. |
| 156 | A guide or brief with a Google Doc changed in Google, on the desk or saved before it | Bring the Doc's changes in, or choose the Doc's version when both changed | Saved as an edit as before (what it was built from unchanged), the save event saying `via: 'google'`; History's newest version is the text before it, labelled "Before Google's text"; the both-changed choice is as before. Covered by `SavedTrainingTests.test_row_156_a_google_pull_lands_as_a_version` in `test_drafts_history.py`. |
| 157 | A finished saved training, with nothing waiting | Open on the desk | The run and session gain `flow: 'desk'`; the original review policy and layout are recorded with the opening time. Page approvals and policy approvals covered by a matching page-approved final review stay Ready; other policy approvals become drafts. Scenarios have no practice inputs. Reopening writes nothing, and a waiting run is refused. Covered by `OpenSavedTrainingTests.test_row_157_a_finished_training_opens_on_the_desk_as_it_was`, `test_policy_approval_without_final_review_is_a_draft`, `test_a_training_still_waiting_cannot_be_opened`, `test_opening_twice_writes_nothing_more` and `test_an_opened_training_s_scenarios_are_not_held` in `test_drafts.py`. |
| 158 | A desk run; a scenario's practice plan line changed | Survey | That scenario held with "The plan for this practice changed"; a saved run's scenario is never held. Covered by `PracticePlanTests.test_row_158_a_desk_scenario_knows_its_practice_plan`, `test_a_saved_training_s_scenario_has_no_inputs` and `DeskHoldTests.test_row_158_the_practice_plan_holds_its_scenario`. |
| 159 | A desk training, and a saved one | The page asks a review route of the desk training (`/api/decide`, `/api/review`, `/api/outline`, `/api/look`, `GET /api/gate`), or a desk route of the saved one (`GET /api/drafts`, `/api/drafts/ready`, `level-ready`, `update`, `keep`, `send`) | 409 with "This training is on the desk. Change it there." and "This training is not on the desk. Use its own screen, or open it on the desk once it is finished." respectively; nothing is decided, written or committed, and each still answers its own routes. A desk training's research takes no document once its documents are all added (409 with the research's settled sentence); a saved one still keeps it unread (row 132). Covered by `DeskPageTests.test_row_159_desk_and_review_routes_refuse_each_other` and `test_a_desk_training_takes_no_document_after_its_research`. |
| 161 | A desk run's step | Fails three times / runs out of time three times | No gate: the run stops on the problem with its action (`retry`, or `more-time`), the session's gate unchanged, and what came before it still continued on the desk. Running out of money stops a desk run as it stops any run. Covered by `DeskRunTests.test_row_161_a_failed_step_on_the_desk_is_a_problem_not_a_gate`. |
| 162 | A desk run whose guide or brief cites a `[n]` that is not in Sources, or lists a Sources entry nothing cites; and a saved run with the same text | Check readiness, or mark everything ready | On the desk `document.citations@<level>` or `brief.citations@<level>` fails: the training is not ready and no index is written, and the desk's needs line names it in plain words ("The level 101 learner guide's references need fixing."). The saved run has no citations outcome and its readiness is unchanged. Covered by `DeskCitationTests.test_row_162_a_desk_training_s_references_hold_back_its_readiness` and `test_row_162_a_saved_training_with_the_same_text_is_unaffected`. |
| 163 | A desk change is queued and selected by the runner | Stop it before the runner starts the worker | The change remains stopped and no worker or rewrite save starts. Covered by `DraftJobTests.test_row_163_stop_after_queue_selection_prevents_worker_start`. |
| 164 | A person-owned scenario on a Training Studio desk | Ask to lay it out in the person's words | A layout job uses the existing scenario worker's person-owned branch, preserving the wording instruction and whole-file revision guard. Rewrite remains refused. Covered by `DraftJobTests.test_row_164_own_scenario_layout_uses_existing_words_path`. |
| 165 | A guide on the Training Studio desk | Write the whole guide again | One existing document worker rewrites the whole guide, guarded by the whole-file basis, saving via rewrite with History retained. This is separate from a whole note's sequential section jobs. Covered by `DraftJobTests.test_row_165_write_whole_guide_uses_one_document_job`. |
| 166 | A drawn deck on the Training Studio desk | Send a note on one slide, or Apply a review finding | Only its section is redrawn, with the other slides frozen; the deck is rendered and the changed slides reviewed, with findings kept as priced review notes and no automatic pass of fixes of its own (that follows only the first review, row 212). The deck is Draft. Skip records that a finding was read; no finding holds Mark ready. An outdated form and a note on a section being drawn are refused. Covered by `SlideNoteTests.test_row_166_a_slide_note_redraws_its_section_only`, `test_review_finding_apply_makes_a_priced_note`, `test_a_grave_finding_left_after_the_fixes_is_a_note_and_never_blocks_ready`, `test_a_note_makes_a_ready_deck_a_draft_and_refuses_an_old_form`, `test_a_note_on_a_section_being_drawn_waits`, and `test_a_note_arriving_after_survey_is_handed_in_before_it_is_done` in `test_drafts_deck.py`. |
| 167 | A drawn deck on the Training Studio desk | Edit a slide's words | The outline and drawing change together when they pass the outline and section checks; the deck is rendered and saved without a worker, and returns to Draft. Words that do not fit save nothing. Words pinned by an approved design first require the separate explicit approval in row 169; no design approval is invented. Rendering or save failure keeps the previous deck, and concurrent changes are preserved. Covered by `SlideWordsTests.test_row_167_words_that_fit_are_patched_with_no_worker` and `test_words_that_do_not_fit_save_nothing`, and the design, failure and concurrent-edit tests in `JudgedSlideWordsTests`. |
| 168 | A drawn deck on the Training Studio desk | Edit speaker notes | The outline and drawing keep the same notes, and the deck is rendered and saved without a worker. Covered by `SlideWordsTests.test_row_168_speaker_notes_need_no_worker`. |
| 169 | A drawn deck whose approved design binds the edited words | Propose changed words, then answer the displayed design question | The proposal leaves all training files unchanged. Only a separate answer to the current Harness Slides question approves the changed design. Words that fit are patched and saved without a worker, using a new durable project made active with the deck save. Cancel, changed inputs, failed fit or failed render preserve the previous deck and project. Legacy projects stay at their original location; assets, later outline approvals and teammates without local drawings use the shared recorded project. Cover subtitles update approved focal copy through the same explicit question. Title edits derive copy from the edited outline so title fallbacks stay current and independent focal statements and subtitles remain unchanged; covered by `ApprovedWordsTests.test_row_169_title_fallback_then_first_subtitle_uses_current_approved_copy` and its content/subtitle cases. Covered by `ApprovedWordsTests.test_row_169_bound_title_requires_an_explicit_current_design_answer`, its cancellation/failure/concurrency tests, `ApprovedWordsPageTests`, `ApprovedWordsAssetTests`, and `PublicationTests`. |
| 170 | A deck on the Training Studio desk built from an earlier guide or plan | Update from its changed input | Only slides serving changed guide sections or changed objectives are worded again, and unchanged slides are copied in full; only affected sections are drawn when their approved design and drawing inputs remain unchanged. Changes to inputs before or during the outline job refresh its scope and discard an outdated result; the scope remains available until the deck is saved, including on retries after a drawing failure. Added or removed objectives require the whole outline. If no slide serves the changed guide sections, offer Keep as it is. Covered by `GuideUpdateTests.test_row_170_update_from_the_guide_rewords_only_the_slides_that_serve_it`, the glossary, objective and frozen-slide tests, and the desk preview test. |
| 171 | A drawn deck on the Training Studio desk | Try another look, then explicitly use a sampled look | Samples leave the chosen look and saved deck untouched; applying a current choice redraws every section and leaves a Draft. Covered by `SlideHistoryLookTests.test_row_171_another_look_redraws_the_whole_deck`. |
| 172 | A slide on the Training Studio desk | Save words or restore History | Prior words are shared under deck/versions; the drawing and picture remain local under work/deck/versions. Restore uses the kept drawing or the word chain without a worker, and becomes History itself. Safe IDs accepted by earlier desk versions retain History and speaker-note editing, covered by `DeckOutlineTests.test_row_172_saved_legacy_slide_ids_keep_history_and_notes`. Changed approved wording requires the exact current design question and a separate explicit person response before publication. Covered by `SlideHistoryLookTests.test_row_172_a_slide_keeps_its_words_and_drawing_as_versions` and `ApprovedHistoryTests`. |
| 173 | Requested slide words do not fit the existing drawing | Explicitly choose Redraw after the refusal | Publish the requested outline words and any explicitly approved design together, then redraw only the affected section. No redraw starts merely from a fit refusal; failure or cancellation of design approval leaves the active deck untouched. Covered by `SlideRestoreContinuationTests.test_row_173_explicit_redraw_installs_the_requested_words_before_the_composer`. |
| 174 | A slide's words on the Training Studio desk | Select a passage and choose Rephrase, Shorten, Expand, Fix, or Ask | Only that exact passage changes, concurrent edits are preserved, and History says Selection. Approval, cancellation and discard retire the pending selection result; a queued selection prevents conflicting Outline changes. Bound wording presents the actual design question and waits for a separate person response. Covered by `SlideSelectionTests` and `ApprovedReviewFixTests.test_selection_waits_for_the_actual_design_answer`, `DeckReviewLifecycleTests`, and `SelectionSettlementRoutesTests`. |
| 175 | A drawn deck on the Training Studio desk | Revise with a whole-deck note; Stop while a section is running | Progress counts sections. Stop cancels the active composer and waits for termination; only completed sections stay, waiting sections do not run, and a later explicit redraw still works. Covered by `SlideReviewFixTests.test_whole_deck_note_finishes_every_section` and `test_whole_deck_note_draws_all_sections_and_stop_keeps_the_rest`, plus `DeckActiveStopTests` with disposable subprocesses. |
| 176 | The Training Studio desk's Outline | Add slides with objectives and speaker notes, edit titles, move or remove slides, read the price, then Save | The preview identifies changed sections before saving; unchanged sections stay drawn. New IDs follow Harness Slides' 5–41-character outline rule, including generated collision suffixes; saved IDs remain readable. Objective coverage is validated, earlier slides enter History, and design-bound outlines await an explicit design answer. Covered by `DeckOutlineTests`, `ApprovedReviewFixTests.test_outline_waits_for_design_approval_before_saving`, and `TrainingDeskScreenTests.test_outline_prices_edits_and_preserves_them_when_saving_fails`, `DeckReviewConflictTests`, and `DeckReviewLifecycleTests.test_added_slide_waits_for_design_approval_and_keeps_existing_sections`. |
| 177 | Held materials on the Training Studio desk | Update everything below for one level, or Update every level from Sources | One priced chain runs in material order within each level, including materials newly held when an earlier update lands. Nothing starts before the explicit action; deck updates retain their slide scope and design approval rules. A failed update retains the chain for Retry. Covered by `UpdateChainTests.test_row_177_update_every_level_runs_level_by_level`, the single-level, scoped-deck and retry tests, and the bulk-update page journeys. |
| 178 | A Training Studio desk update chain is queued or working | Stop updates | Drop updates not yet started and leave those materials held. A worker already under way may finish; its landing does not enqueue further updates. Stop and worker admission share the files lock. Saved runs and teammate ownership retain their existing rules. Covered by `UpdateChainTests.test_row_178_stop_leaves_the_rest_held`, the worker and admission-race tests, and authenticated desk/teammate route tests. |
| 179 | A Training Studio desk deck change is queued, drawing, or paused between sections | Add a source | Refuse before writing documents or starting research until the deck change finishes or is stopped; completed and stopped changes allow the source. Covered by `SourceTests.test_row_179_a_paused_deck_change_refuses_a_source_until_finished` and `test_row_179_queued_deck_changes_refuse_before_worker_registration`. |
| 180 | A Training Studio desk research refresh is requested but not yet settled | Request a deck change | Refuse before committing edits, changing a deck, or starting a worker; Stop and cancellation remain available. Once research settles, normal held-material rules apply. Covered by `SourceTests.test_row_180_pending_source_refresh_refuses_deck_changes_before_writes` and the deck-first row 179 tests. |
| 181 | A Training Studio desk research refresh is pending, including after a failed attempt | Update a deck or update everything below | Refuse before committing pending edits or starting an update chain; after successful retry, ordinary held-material updates and Stop work. Covered by `SourceTests.test_row_181_research_refresh_blocks_deck_and_bulk_updates_until_retry`. |
| 182 | A saved training with a later document is opened on the Training Studio desk, with a deck change waiting or drawing | Update the research | Refuse before recording the research request until the deck change finishes or stops. Saved trainings not opened on the desk retain their existing admission. Covered by `SourceTests.test_row_182_opened_saved_training_blocks_research_during_deck_notes` and `test_row_182_saved_research_update_keeps_its_original_admission`. |
| 183 | A Training Studio desk has a queued deck update, bulk update, or desk job | Add a source or update the research | Both refuse before recording or starting research, including before worker registration; completion or Stop allows a later research request. Saved-flow admission is unchanged. Covered by the three `SourceTests.test_row_183_*` journeys. |
| 184 | A Finishing proposal on the Training Studio desk | Apply, Edit or Skip | Checks create local proposals without starting jobs. Apply on a proofread finding requests a protected sentence fix; a successful landing or edited proposal keeps a version with `via=finishing`. A changed part refuses Apply, skipped items remain unchanged, and other findings open editable notes without rewriting. Covered by `FinishingTests.test_row_184_applying_a_proposal_keeps_a_version` and the changed-part, pending-fix, edit and note tests. Retry preserves and validates the open proofread proposal; queued or working retries block Skip, stopped retries permit it, changed or missing proposals refuse, and a successful retry settles with Finishing History. Covered by `FinishingTests.test_row_184_retried_proofread_blocks_skip_and_keeps_finishing_history` and the retry refusal, cancellation, failed-worker and Unicode-position tests. |
| 185 | A generated Finishing suggestion on the Training Studio desk | Apply | Five explicit, estimated review jobs create proposals only; Apply checks their part basis and keeps Finishing History. Fit the learner’s time also proposes slide-word edits through the existing fit and design-question approval flow; a waiting approval leaves the proposal open. Covered by `FinishingJobTests.test_row_185_fit_time_offers_deck_words_and_apply_keeps_slide_history`, design approval, citation guard and changed-part tests. `FinishingRemovalTests` covers blank-replacement cuts at the recorded position, preserved History and Sources, and refusal of changed parts or broken structure/references. |
| 186 | Explicit conversation start | Create finite requested scope | Normal desk run/session, conversation execution, no assistant/readiness/jobs/copies; outline-only has no broader material selections. `ConversationTests.test_row_186_outline_only_no_worker_or_readiness`. |
| 187 | Unchanged conversation material | Checked initial or part save | Native checks/save, History and input basis retained; new/changed material Draft and dependents held. Google-target edits keep a validated local PowerPoint draft, retain link/baseline/earlier approval and block Ready until explicit successful delivery; malformed/missing drafts refuse safely. `ConversationTests.test_row_187_checked_absent_plan_then_part_history` and the absent-material journey. |
| 188 | Changed inputs, active worker or another driver | Submit or take | Refused without overwriting canonical state; two-process writes serialize, recovery leaves conversation work alone. `ConversationTests.test_row_188_changed_inputs_and_worker_refuse_without_writes`, `ConversationGuardTests` and `ConversationTeamTests`. |
| 189 | Drawing-bound word proposal | Missing/wrong or actual current design answer | Actual token/question/revision/seen/response checked by the native word-decision path; wrong question and concurrent external proposal changes refuse, accepted answer preserves History and starts no job. `ConversationDesignTests.test_row_189_actual_design_answer_and_no_worker_or_ready`. |
| 190 | Unfinished saved training | Preview Open on the desk or Cancel | Pure bounded preview lists exact retained material targets, incomplete work, blockers and runtime requirement; no changes. Covered by MigrationTests.test_row_190_preview_cancel_is_pure_and_bounded and MigrationPageTests. |
| 191 | Current explicit preview | Apply migration | Immutable receipt and paired effective session/run preserve original bytes, practice inputs, History, real decisions and Google baselines; conversation part scope, no work/Ready/delivery. Covered by MigrationTests.test_row_191_original_pair_and_practice_history_survive_edit and pending Google/explicit Ready checks. |
| 192 | Preview inputs, worker or teammate changes | Apply old token | Refuse under existing shared process lock; effective-only changes invalidate later contexts too. Covered by MigrationTests.test_row_192_preview_changes_refuse_without_writes and MigrationTeamTests. |
| 193 | Paired write failure or already applied preview | Repeat explicit migration | Recover exact committed metadata or roll back uncommitted receipt/pair/floor/index exactly, including staged deletion; retain the journal when index restoration cannot be verified; half pairs fail closed. Covered by MigrationTests.test_row_193_rollback_between_session_and_run_then_repeat, staged-marker deletion and verification-failure tests, and real process exit/simultaneous-apply checks. |
| 194 | A desk training whose run wrote every draft and whose deck keeps a major review finding after its one pass of fixes (row 212) | Open Home, Trainings, Status or the desk | Every screen reads the one `drafts.standing`: Needs you / Drafts to mark ready, the deck a draft with its review note and nothing needing attention, the next action naming the level and material, drafts still to write counted apart from drafts to mark ready and attention, no stage done until Ready and no index begun. Reading starts no job and commits nothing. Covered by `StandingTests.test_row_194_every_screen_agrees_on_a_finished_job_whose_deck_keeps_review_notes` and `TeamScreenTests`/`TrainingDeskScreenTests` page journeys. |
| 195 | The same desk training | Mark one material ready, or open another level, material or slide | Only that material's state and its level's counts change; navigation records nothing. Covered by `StandingTests.test_row_195_marking_one_material_ready_changes_only_its_own_standing`. |
| 196 | A desk deck whose slide text waits for approval | Open the desk or any list | The deck reads Needs your text approval with Review slide text; materials not yet written while the run waits read Not written yet, never Writing. Covered by `StandingTests.test_row_196_a_deck_waiting_for_its_slide_text_says_so_and_nothing_writes`. |
| 197 | A desk training made with local copies only, a written guide or brief | Make a Google Doc with the version shown | One new Doc of exactly that version, a receipt with its link and a commit; no Ready, no job, the file and `settings.copies` unchanged, so a later Ready sends nothing. A training started with Google Docs keeps Send. Covered by `DocDeliveryTests.test_row_197_a_local_training_makes_one_doc_of_the_version_shown` and `TrainingDeskScreenTests.test_row_197_a_local_guide_gets_one_google_doc_of_the_version_shown`. |
| 198 | That material changed since its Doc was made | Update the Google Doc | Refused for an older version; the shown version updates the same linked Doc; a Doc changed in Google is never written over and is marked changed in a commit of its own; Bring the Doc’s changes in, or Make a new Google Doc (unlinks, creates, never touches the edited Doc), is the way on. A definite refusal leaves the run record unchanged. Covered by `DocDeliveryTests.test_row_198_a_changed_version_updates_the_same_doc_only_when_asked`, the two `test_a_doc_changed_in_google_*` tests and `TrainingDeskScreenTests.test_a_doc_changed_in_google_offers_its_changes_or_a_new_doc`. |
| 199 | Google may have made the Doc without answering | Try again | Refused until the person chooses Make the Doc anyway; a refused sign-in is not uncertain and may be retried. Covered by `DocDeliveryTests.test_row_199_an_uncertain_answer_never_makes_a_second_doc_unasked` and the sign-in test. |
| 200 | A Training Studio desk level with drafts, some not opened on the desk | Mark this level ready | Nothing is sent until a sheet confirms: it lists each draft it marks as Opened (in the version shown), then what it leaves and why (Not opened yet or Changed since you opened it, each with Open; held, needs a decision, still being written), names the guides and briefs the Document Library keeps, and ends with its submit and Cancel. Cancel or Escape changes nothing and returns focus to the button. By default only versions opened as they are now are sent, through row 244's batch; one unticked choice in the sheet, Also mark the N I have not opened (naming them), sends the versions now on their cards of those drafts too, naming them as `unopened` so the commit and the decision say "N materials (M not opened)", and held materials, ones that need a decision and ones still being written are never sent, ticked or not. With nothing to mark the sheet offers no submit. Covered also by `test_an_unticked_choice_also_marks_what_was_not_opened_and_never_a_held_one`. With every material Ready there is no Mark this level ready and no request. The runner's `level-ready` route keeps its earlier meaning (it stops at the first material it cannot mark). Covered by `ReadyTests.test_row_200_marking_a_level_marks_only_the_versions_named`, `test_row_200_a_material_whose_version_was_not_named_is_not_marked`, `ReadyJourneyTests.test_row_200_the_sheet_names_each_material_and_cancel_changes_nothing`, and `TrainingDeskScreenTests.test_a_complete_level_offers_no_mark_ready_and_sends_nothing` and `test_a_level_with_one_draft_left_names_only_it_in_the_sheet`. |
| 201 | Materials just marked ready on the desk, versions unchanged | Undo on the Mark ready toast | `POST /api/drafts/draft` with the versions marked puts back each material's earlier approval exactly (the desk's acceptance, or none) and its person status; the library keeps every revision, the card says it keeps revision N until marked ready again, and marking the same words ready again adds no revision. One commit; no job, no copy, nothing held. Covered by `ReadyTests.test_row_201_undo_restores_the_earlier_states_exactly` and `ReadyJourneyTests.test_row_201_confirm_then_undo_restores_everything_and_keeps_the_library` (at phone width, the focus on Undo). |
| 202 | A Ready material on the desk | Return to draft on its card | Bound to the version shown: another version, or a material that is not Ready, is refused with nothing written or committed. The material becomes a draft (its pre-Ready approval where the version is the one Mark ready approved, else the desk's acceptance, so nothing built from it is held), its review file records the decision, the library revision stays and is said, and Mark ready returns. Refused in a conversation. Covered by `ReadyTests.test_row_202_return_to_draft_is_bound_to_the_version_shown`, `test_return_to_draft_without_the_mark_it_undoes_stays_accepted_on_the_desk`, and `ReadyJourneyTests.test_row_202_return_to_draft_on_a_card_says_what_the_library_keeps`. |
| 203 | A Ready guide kept in the Document Library | Edit it, then mark it ready again | Edit mode says before any typing that saving returns it to Draft and that the library keeps revision N; the first save makes it a draft, says so in a toast and redraws the card with the typing kept. Marked ready again, changed words are revision N+1 and revision N stays. Covered by `ReadyTests.test_row_203_an_edit_to_a_ready_guide_keeps_the_library_wording_true` and `ReadyJourneyTests.test_row_203_editing_a_ready_guide_warns_first_and_says_it_is_a_draft_after`. |
| 204 | Desk trainings waiting for their topics review | Open Home or Trainings | Each says only the topics decision, with no drafts to write or mark ready counted; with several waiting, the toolbar's review names the training it opens. Covered by `TopicsTests.test_row_204_home_reports_only_the_topics_decision` and `TopicsJourneyTests.test_row_204_home_names_the_training_and_says_only_the_topics_decision`. |
| 205 | New training with documents chosen from the Document Library beside the sources editor | Start | Each chosen revision is read and checked before anything is made (an unreadable or unknown one makes nothing); pinned as the training's own document, never uploaded again or added to the library; research reads it from the start and nothing waits for documents. The same form sent again is the same training. Covered by `StartLibraryTests.test_row_205_a_library_document_is_pinned_at_start_and_read_by_research` and `test_row_205_a_pick_that_cannot_be_read_or_without_sources_makes_nothing`, and `tests/ui/desk_paths.cjs`. |
| 206 | A desk training researched from the public web, after its research | Add from library (Add a source sheet) | Research reads documents from now on (`research_from.documents`, `widened_at`); the pinned document waits in `documents.later`, unread, until Update the research; no job, no upload, no new library entry. A saved training that reads no documents is still refused. Covered by `DeskTests.test_row_206_a_public_web_desk_training_takes_a_library_document_unread_until_updated`, `test_a_saved_training_that_reads_no_documents_is_not_widened`, and `tests/ui/desk_paths.cjs`. |
| 207 | A training made in conversation | Open its desk, Home, Trainings or Status | The desk view carries `execution: conversation`: only Mark ready and downloads, no Edit, Finishing, Google Doc, Mark this level ready or Stop; every list says In conversation, never Waiting for you, and its index is not in progress. A save sent anyway is refused with the reason, which the desk says. Covered by `ConversationPathsTests.test_row_207_*` and `TrainingDeskScreenTests.test_254_a_conversation_desk_offers_only_reading_downloads_and_mark_ready`. |
| 208 | A desk training with every material Ready and its index written | Publish on the desk | The desk offers Open the index and Publish; Publish makes the next numbered revision and tag, pushed to the team repository; nothing else changes. Covered by `DeskPublishTests.test_row_208_a_finished_desk_training_is_published_from_its_desk` and `TrainingDeskScreenTests.test_254_a_finished_desk_training_offers_publish_and_its_index`. |
| 209 | A new desk training with a deck | Start, with **Approve the slide text before the deck is drawn** ticked (the default) or not | Ticked, the run pins the slide-text approval and waits as row 196 says; unticked, the deck is drawn from its words with the desk's receipt and no stop. A value that is not true or false is refused. Covered by `ContentFirstTests.test_slide_text_is_approved_first_unless_the_form_turns_that_off`. |
| 210 | Any Training Studio assistant job | Run it | It is given no time limit and runs until it ends or the person stops it; only the Quick scan keeps its own. A saved stop for time still offers more time, and the next try has no limit. Covered by `LimitTests.test_a_step_is_given_no_time_limit_and_no_spending_limit`. |
| 211 | A new desk training whose independent check leaves flags | The research step reaches them | An assistant decides every flag and the research is published as automatically decided, with each reason, and the run carries on; no decision handed back includes every flag with a warning. With **Decide flagged research myself**, or in a saved training, the run waits for the creator as before. Covered by `AutomaticDecisionTests`. |
| 212 | A desk deck drawn and reviewed for the first time from a start | The review is kept | One pass of fixes, without asking: each slide with a finding about how it is drawn, of any severity, is queued to be drawn again; each finding about what a slide says that asks nothing has its words corrected by one more job of the review step, in place, and its slide drawn again; the review then looks at those slides once, and nothing is fixed a second time. What is left is kept as review notes: the deck is Draft, `needs` is empty and Mark ready is not held. A later review of the same start queues nothing. Covered by `FixPassTests` and `DesignedFixPassTests` in `test_deck_one_fix_pass.py`. |
| 213 | A desk deck whose review has a finding that asks the person something | The deck is kept | The finding is not fixed automatically. Every such finding is put as one question, numbered when several, once for each start; the run waits, the deck's card is `needs` and Mark ready is refused with "Settle what needs you on {label} before marking it ready." until it is answered; the answer is kept with the deck. Covered by `FixPassTests.test_only_a_question_from_the_review_waits_on_the_person` and `test_several_questions_are_put_as_one_numbered_question`. |
| 214 | What a desk deck says, just written by the assistant | The `deck-outline` step is surveyed | Its check is due: the step is not done, the text is not shown, and the next job checks and corrects it once; then it is put to the person, or drawn from when slide text approval is off. Checked text, text the person asked to have revised and text of a training begun before this are not checked. A check that fails on its last try keeps the text as written and stops nothing. Covered by `TextCheckTests` in `test_deck_one_fix_pass.py`. |
| 215 | A drawn deck on the Training Studio desk, with another brand on this computer | Change brand, then Redraw in this brand | The training's brand setting changes for every level; each drawn deck's update is asked for at once, so nothing is held for a second decision. The brand is exported afresh, what the deck says is kept as approved and not written again, every section is drawn and reviewed again, and the deck is left a Draft. The same brand, or one this computer does not have, is refused with nothing written. Covered by `DeckRebrandTests`. |
| 216 | A Training Studio desk level with two or more practice scenarios or Yoodli layouts waiting | Mark all ready beside the picker | `POST /api/drafts/level-ready` with `kind` marks only that kind's cards, each in the version shown, after the same confirmation sheet; other materials stay as they are. Covered by `ReadyTogetherTests` and `ReadyTogetherJourneyTests`. |
| 217 | A drawn deck on the Training Studio desk, with a rebranding skill on this computer | Change brand, then Make a rebranded copy | The deck's file or Google Slides link is handed to the skill's own command, aside from the run; a PowerPoint deck is imported to Google Slides first. The deck's status, approval, saved version and the training's brand do not change, nothing is committed, and no worker starts. The deck card shows the copy being made, then its link, or why it failed. An unknown skill, a stale version, or a copy already under way is refused. Covered by `DeckRebrandCopyTests` and `RebrandSkillTests`. |
| 218 | A training whose research has more than fifty readable documents | Research starts | Before any research area is investigated the documents are divided into groups of at most fifty, in a fixed order, and one reading job per group (`research:read-1-group-NN`, a few at a time) notes what each document covers and which research areas it bears on. Each area's investigator is then offered only the documents ranked highest for it, fifty at most, and told how many sources it may cite so the independent check reads fifty at most too. Documents that bear on no area are recorded as read and not passed on. Fifty documents or fewer are researched exactly as before. A run with more entries than the installed Harness Research takes is refused before anything is registered. Status, approvals and saved versions do not change. Covered by `tests/test_research_reading.py` and, in `tests/test_research_session.py`, `test_more_than_fifty_documents_are_read_in_groups_and_no_agent_is_given_more` and `test_more_than_the_installed_helper_takes_is_said_before_anything_is_registered`. |
| 219 | Research reading documents in groups, one group fails or the run is stopped | Try again | Notes are saved per document as each group finishes, outside any one research case. The retry reads only the documents that have no note for the current research areas; an unchanged document is never read twice, a changed or added one is read alone, and changed research areas are ranked again. No investigation starts until every group has been read. Covered by `test_a_failed_group_keeps_the_others_and_a_retry_reads_only_it` and `test_notes_are_kept_per_document_so_a_retry_or_an_added_source_reads_only_what_is_new`. |
| 220 | A desk training whose run is not working | Change settings, Materials: tick or untick the learner guide, reference brief, practice scenarios or Yoodli scenarios, then Save | The session's stages gain or lose each one through the same skip and restore the start uses (Yoodli leaves before the brief and scenarios it is built from, and returns after them). A material with a file written stays, and practice scenarios stay as chosen once a blueprint is written; both are refused with the reason. The research task names the wanted materials, so unaccepted research starts again with its plan kept, and an accepted report is kept. Nothing starts until Continue. Covered by `MaterialTests` and `SheetTests`. |
| 221 | A training whose research has registered nothing with Harness Research yet (no topic asset, no current case), started on an older helper than the one installed | Research starts (Try again or Continue) | The run's saved research contract, collection capability and synthesis-reuse pin move to the installed stable release before anything is registered, so it gets that helper's limits. A run with saved research, an installed helper that is the same, older or a pre-release, and a run without the collection protocol are left exactly as they were. Covered by `tests/test_research_helper_move.py`. |
| 222 | A section job whose preview was refused (the draft cannot be drawn, or cannot be rendered) and that ends without handing anything in | The job ends | The refusal is kept in the job's state as why its last hand-back was refused, without counting as a hand-in, and a preview that renders clears it. The failed try's reason is then what the checks refused, not that nothing was handed back. Covered by `tests/test_runner_deck.py` (`SectionToolTests`). |
| 223 | A step whose last two tries were refused by the checks in the same words, with tries left | The second try fails | The training stops there, saying it failed twice for the same reason and was not tried again, with Try again as its action. A try that ran out of time, a try that failed in other words, and a research question are counted as before (three tries). Covered by `tests/test_runner_deck.py` (`test_a_section_refused_twice_in_the_same_words_is_not_tried_a_third_time`). |
| 224 | The look step, where the brand refuses its sample slide in the same words with a renderer and without one | The looks are drawn | The training stops at the look step, saying the brand could not draw a sample slide and why; no look is noted or picked, and no section is started. Try again draws the looks again. Looks that fail only for want of a renderer are noted and offered the brand's default as before. Covered by `tests/test_runner_deck.py` (`LookTests`). |
| 225 | A new desk training with slide text review on and the design walkthrough ticked | The training starts | The run carries the slide-text-first marker, so what the deck says waits for the person's approval before anything is drawn; written with its design, its words are changed by asking for changes, not edited in place. Covered by `tests/test_slide_text_workflow.py` (`WalkthroughTextTests`). |
| 226 | A desk training stopped at a deck step, whether a try failed or the runner stopped it itself (a brand that changed under the deck) | Review the slide text, offered when the stop is after the outline gate and the outline file exists | The desk's approval of what the deck says is withdrawn, the run takes the slide-text-first marker, the step's tries start afresh and the stop is cleared: the outline waits for the person, and drawing starts only on their approval. Covered by `tests/test_recovery.py`. |
| 227 | A desk training stopped at a deck step, failed or stopped by the runner | Finish without the deck | The deck stage is skipped with the set-aside reason, everything written for it is kept, the stop is cleared and the run carries on with the rest. The view says the deck is set aside. Covered by `tests/test_recovery.py`. |
| 228 | A desk training whose deck was set aside after a stop | Bring the deck back | The deck stage is restored, its steps' tries start afresh and the run carries on from what the deck kept. A deck left out any other way, a training not on the desk and a stop that is not a deck's are refused with nothing changed. Covered by `tests/test_recovery.py`. |
| 229 | A deck whose approved design names a chart nobody supplied a picture of | The deck's assets are checked before its sections are drawn | The deck does not wait: the chart is left unrecorded, shown as drawn, and its section's composer is told to draw it as a chart node from the numbers the deck has. A screenshot or supplied picture still waits for the person. A deck already waiting only for such a chart carries on with Try again. Covered by `tests/test_runner_deck.py`. |
| 230 | A deck waiting for a supplied picture or screenshot | The person presses Carry on without it (`act` with `without`) | Each picture the design asks them for that is not recorded is noted in `deck/without.json` with its `ref`, the wait is cleared and the deck carries on; nothing is approved again. The picture shows as left out, its section's composer is told to draw the slide without it, and a picture supplied later is still recorded. A later design that names another picture under the same ID asks again. Refused when the deck is not waiting for a picture. Covered by `tests/test_runner_deck.py`. |
| 231 | A deck whose approved design names a `supplied` picture on a cover, section or closing slide of its outline | The deck's assets are checked before its sections are drawn | The deck does not wait: that slide is drawn in the brand's own layout by the slides tool, the picture is shown as coming with the brand and is not asked for. A supplied picture or screenshot on a content slide still waits. Covered by `tests/test_runner_deck.py`. |
| 232 | A blueprint with a key point marked `[stated]`: a claim the person's own intake makes that no finding supports or contradicts | The blueprint, the learner guide or the deck outline is checked | The blueprint passes with no finding cited for that point and without it under Open gaps. The learner guide must name it in a coverage comment like any taught point. The deck keeps it even where an open gap mentions it. A point marked `[unsupported]` is still left out everywhere. Covered by `tests/test_checks.py` and `tests/test_runner_deck.py`. |
| 233 | A training whose provisional outline the person approved before research | Its blueprint is drafted or drafted again | The writer is given that outline as the input `approved outline`: its sections in order, with the objectives the person kept and the questions they asked. Its sections are the modules and its objectives the objectives, and it wins over the intake where they differ. A training with no such outline gets no such input. Nothing about approval or staleness changes. Covered by `tests/test_runner_pipeline.py`. |
| 234 | A blueprint whose frame says `Format: session` | The deck's handoff is written | Its required elements ask for a question for the room in each module, and its teaching note says the session has no learner exercises. A frame that says `Format: workshop`, or names no format, keeps the check for understanding and the practice and debrief wording. Covered by `tests/test_runner_deck.py`. |
| 235 | A training whose quick scan found, among the person's documents, their own outline, agenda or run of show for this training, and named it in `plan_source` | The scan is kept, research starts, or the blueprint is drafted or drafted again | The scan may return as many sections as that document has parts that teach, up to eight, whatever the first draft's bound. The run record keeps which document it is under `outline_first.plan`, beside the outline and not in it; a later scan replaces or removes it. Research is told that document is the plan and not evidence to weigh. The blueprint's writer is given the whole document as the input `person outline`, to build and fill in. A scan that names a document it was not given is refused; one that names none, and a plan document that can no longer be read, give no such input. Nothing about approval or staleness changes. Covered by `tests/test_outline_first.py` and `tests/test_runner_pipeline.py`. |
| 236 | Research whose flags an assistant or the creator decided, with items included with a warning | A writer of the blueprint, the learner guide, the brief, the deck or a scenario is handed the research | The handoff opens with Training Studio's own reading of research for writers, in place of the shared instruction to preserve warnings: facts are stated plainly in the organization's voice, a correction narrows the fact, the newer and more specific document settles a disagreement, and nothing about verification reaches a learner. The banner over the research brief is taken off, and the notes of the items included with a warning are listed once each as notes to the writer. The research bundle itself, its report and its evidence page are unchanged. Covered by `tests/test_runner_engine.py`. |
| 237 | A training started from the form with a file uploaded, or a link given, under **What should it teach?** as the person's own outline (`outline_source`, the ID of one of the start's sources) | The start is checked, the training is made, or its quick scan runs | The start is refused when that ID is not one of the sources it reads. Otherwise the run record keeps the source under `outline_first.plan` with `by: person`, before the scan. The scan reads it first and at greater length, is told it is the plan, and may return as many sections as it has parts that teach; whatever document the scan names, the person's choice stays. With nothing typed, the topic names the outline. A form that names no outline starts as before, and the scan may still find one among the documents (row 235). Covered by `tests/test_outline_first.py` and `tests/test_runner_pipeline.py`. |
| 238 | Any training | `pin harness-research` or `pin harness-slides`, with or without `--runtime` | The pin records the companion's task, and its run when given, and nothing about where the companion is installed: `--runtime` is taken without complaint and not kept. `status` shows the task and run. Covered by `test_row_238_a_pin_records_the_task_to_resume_and_never_a_runtime` and `test_settings_skips_pins_and_checkpoints_round_trip`. |
| 239 | A training saved by an older version, whose pins hold a `runtime` folder that no longer exists | `status`, `checkpoint`, `pin` again, or a migration preview | It loads, shows its status and carries on. The saved `runtime` stays in the record as it was and is never shown, used or checked; a pin with no `runtime` is as supported as one with it. Covered by `test_row_239_a_runtime_an_older_version_saved_is_kept_and_never_shown_or_used` and `MigrationTests.test_a_companion_task_pin_needs_no_runtime_and_an_old_one_is_not_read`. |
| 240 | A training in progress whose guidance pin cannot be read, names no commit, or names a commit that is not on `main` | `guidance start` or `resume` | Never refused: it carries on with the newest usable guidance, the pin is saved again to that, and one `notice` says the saved instructions could not be used. A pin of the older shape, with a folder and file digests, resumes on its commit unchanged even when the folder is gone. New pins hold the commit, the version started on and the time, and no path. Covered by `tests/test_sync.py` (`BroughtPinTests`, `PinTests`). |
| 241 | A training in progress whose saved guidance needs a newer Training Studio than the one installed | `guidance start` or `resume` | The one refusal: "This training's instructions need Training Studio X or later; Y is installed. Update Training Studio to continue it." The pin is left as it was and no other guidance is put in its place; new trainings still take the newest guidance this version can follow. The version a pin says it started on is shown and never compared. Covered by `BroughtPinTests.test_saved_instructions_that_need_a_newer_studio_are_refused_with_the_update_sentence`. |
| 242 | A training whose research, or a research refresh, was started on one Harness Research version, with research kept (a case, accepted areas, section drafts, a passed review) | Harness Research is updated, its old version folder removed, and research is continued, revised or refreshed | It goes on with the installed version through its stable `current` address, never refused. The run record and the training's session move to the installed helper's contract and capability, keeping once, as `research_execution.earlier`, what they held before. The case keeps its name, accepted areas and section drafts are kept, an unchanged review is kept, and the refresh preview is not made broad, because every identity names the helper's protocol or the contract's schema only. A case, section key, review context or global identity an older Marketing Studio kept with the helper's digest is recognised as the same and keyed anew. Approval and staleness do not change. Covered by `tests/test_research_helper_move.py` (`MoveTests`, `StableIdentityTests`), `tests/test_research_contract.py` (`InstalledVersionTests`) and `test_synthesis_integration.test_unfinished_research_continues_with_the_installed_helper_after_an_update`. |
| 243 | A training with a deck whose job, brand contract or brand guidance was saved while Harness Slides or Harness Brand was in a version folder | Either companion is updated and the old folder removed; the deck is resumed, or a job given the old folder runs | Every path is said through the companion's `current` link: a saved one inside `versions/` is re-derived silently. The slides guidance kept with a deck holds no runtime; each resume's own is used, and its `notice` is shown in the activity log. A brand contract an older Harness Brand exported still holds, and its check's `notice` is shown; the deck is neither stopped nor made stale. Covered by `test_runner_slides.FindingTheRuntimeTests.test_the_stable_address_is_used_so_an_update_keeps_working`, `tests/test_packaging_links.py` and `tests/test_deck_direction.py`. |
| 244 | A Training Studio desk training with drafts at one or more levels, some opened in the version they are now, some not, some held or still being written | Mark this level ready (or Every level, or Mark all N ready for scenarios or Yoodli layouts), confirmed in its sheet: `POST /api/drafts/reviewed-ready` {path, level, scope: level or training, seen, kind?} | Each draft named in `seen` with its current version is marked ready as Mark ready marks it, in `drafts.ORDER` level by level, in one commit and one decision, and guides and briefs are kept in the Document Library. Nothing else changes: a draft not named is left `unopened`, a held one `held` whatever was seen, one not yet written or being updated `writing`, and one the core refuses (a version changed since, a deck that needs the person) `refused` with its sentence; each comes back in `left` as {name, why, said}. With nothing marked there is no commit. A level the training does not have, no level in a training with levels, a saved training and a conversation are refused; a body with another scope, kind or a `seen` that is not text by name is 400 with nothing changed. Covered by `tests/test_desk_batch_ready.py` (`BatchReadyTests`, `BatchEndpointTests`) and `TrainingDeskScreenTests.test_mark_this_level_ready_marks_only_what_was_opened_and_says_what_was_left` and `test_every_level_is_one_choice_in_the_same_sheet`. |
| 245 | A training whose research report step keeps a research bundle that passed verification (the independent check, or the creator's own decision) | The step ends | The bundle is kept in the Document Library as research under the training's own key (`<training key>:research`) with `keep_research`, outside the training's lock; how it went ({state, document, revision} or {state, problem}) is noted in `sources/research-library.json`, which is never shared (another computer has its own library) and is not committed, and the desk's Sources says it. A bundle that does not pass is refused and said; keeping it never raises, stops or delays the research, and the same research kept again adds no revision. Nothing is committed. Nothing about approval, staleness or readiness changes. Covered by `tests/test_library_handoff.py` (`ResearchKeptTests`). |
| 246 | Desk work a conversation owns, its research submitted and accepted there, its materials submitted and marked Ready, its deck drawn there (PowerPoint), copies optional (GitHub issue #554) | `studio desk handoff` | The run record takes the session's imported research contract (`{schema: 2, imported: true}`, a bundle format, never a runtime); execution moves to the runner, which does not research on its own while that research stays current; once a change makes it stale (an added document, an update to the research), the runner pins the installed Harness Research in its place and researches again, never checking the imported bundle as that version's. A round drawn in the conversation is reviewed for coverage by the runner and kept again, whatever coverage its entry holds and after a restart part-way, the requested copies are made, and the index is written once every material is Ready; `check --complete` then passes. Without accepted research, or with a Google Slides deck drawn in the conversation (an undelivered local draft; a local-draft marker on a PowerPoint training is not refused), handoff refuses with nothing changed. A Google Slides training handed on before its deck is drawn has the deck drawn and put into Google Slides by the runner. `GuidanceWalkTests` and `HandoffFinishesTests` in `tests/test_guidance_walk.py`. |
| 247 | A training a conversation made, in its own folder, that Bring in refuses (GitHub issue #554) | Open it; Start new work from this | Its record offers Start new work from this when its session record and intake can be read, else Start a new training; the start form is filled from that intake, and its folder is only read. A copy Bring in made of such a training says it was made in a conversation, not saved by the earlier step-by-step flow. `CannotBeBroughtInTests` and `EveryStateTests` in `tests/test_conversation_states.py`. |
| 248 | New guide from the native page (#585) | Approve outline, then the checked guide | Internal plan follows the approved lessons. A single visible approval finishes the guide. Stale versions fail. See test_guide_is_the_only_deliverable_and_one_approval_finishes. |
| 249 | Guide with selected deck or extra level | Request work against the current approval | Separate receipts for the next level, text and design. Replays and obsolete requests fail. See test_next_level_is_opt_in_and_requires_the_previous_guide and test_guide_then_text_then_design_need_separate_receipts. |
| 250 | Approved guide only | Add a deck through settings and continue | The guide survives. Wait for a slide text request. See test_deck_can_be_requested_after_a_completed_guide in tests/test_outline_integration.py. |
| 251 | Design stopped on a new guide | Return to slide text and approve unchanged words | Wait for a new design request. See test_guide_then_text_then_design_need_separate_receipts in tests/test_outline_integration.py. |
| 252 | New single-level Essential or Standard guide | Approve the outline | Each lesson combines research and writing. A passing independent review allows local plan and guide assembly. The guide stays a draft. See test_row_252 in test_outline_integration.py. |
| 253 | Lesson draft visible before the independent check ends | Save lesson | Only the driver can save matching revisions. The original evidence stays immutable. Author edits are kept separately and applied only to unchanged, independently accepted text. See test_row_253. |
| 254 | One lesson passage flagged | Reviewer returns an objection | Show creator choices and keep drafts. No automatic rewrite. See test_row_254. |
| 255 | Approved guide with multiple requested scenarios | Request practice | Independent new scenarios at one level may run together under one request. No action starts a later production stage. See test_row_255. |



Shared setup readiness adds the independently verified transitions in
[the suite setup matrix](../../../../../../docs/shared-setup.md): no/partial settings
→ shared setup; successful finish → normal home; completed setup elsewhere →
workspace adoption and normal home; failure or conflicting changes → setup with
an explanation. These are covered by `scripts/ci/shared_setup_acceptance.py` and
`tests/test_shared_setup.py` in the suite root.

A deck the runner makes has rows of its own for its design, its assets, its review and its upgrade: V01 to V14 in the [visual teaching plan's matrix](2026-10-14-visual-teaching-in-decks.md#state-transition-matrix), each a test of its name in `tests/test_runner_deck.py`. Rows 11, 20 and 21 above still hold for such a deck: what the runner saves is the core's `deck`, and a deck drawn again from a design (V11) is saved through `save`, so its history keeps the deck it replaces.

### A8. Guidance

Guidance names no harness-specific tools. `training.py` in the references is shorthand for `python3 "<skill>/scripts/training.py"`, defined once in `SKILL.md`. Every file obeys the disclosure contract in A9: each stage file carries the commands its stage needs, and no file is reachable only through another reference.

| File | Source | Must say |
| --- | --- | --- |
| `SKILL.md` | Rewrite | The whole entry. Run `status`: no training means read intake; a report means summarise it in four lines and read only the reference for the current stage. A loading map that links every reference and every example directly, each with the condition for reading it. The boundaries, including that scenario files are data. The reading rules: one file per step, read once, never read the scripts |
| `references/short-commands.md` | From revision 1's `entry-flows.md` | Only the short commands: status, check, redo, skip, restore, "just the document", deck target, more research, add a scenario, restore an earlier version. A training whose stage is `done` runs `check` before reporting |
| `references/levels.md` | New | What 101, 201, 301 and 401 mean, with the field-enablement reading of each; each level assumes the one before and does not re-teach it; the level folder layout and the `@<level>` artifact names; all blueprints drafted and presented together, then one level finished at a time, lowest first; adding a level later and what a research top-up does to existing levels |
| `references/intake.md` | Carry over, edit | Confirms the directory is meant for this training and is not the skill's repository; asks which levels, if any, and says a plain training cannot gain levels later; asks for the brief kind and, for competitive, both sides; writes `intake.md`; lists existing scenario files and treats them as scenarios, not sources |
| `references/gates.md` | Carry over, edit | Seven gates; in a levelled training the blueprints are presented together and approved one by one, and the later gates repeat per level; at each content gate a short review judgment, labelled as judgment; the scenario gate approves `scenario:<id>` then `yoodli:<id>` |
| `references/workspace.md` | Rewrite | The artifact table from A2, status, the three forms of `save`, `export`, readiness, history, the lock |
| `references/privacy.md` | Carry over, edit | Authorisation stands for the same kind of action on the same destination; a new destination or wider scope needs asking |
| `references/stages/research-plan.md` | Carry over, edit | The sixth area, comparison, for a competitive brief, with dates and versions |
| `references/stages/research-handoff.md` | Carry over, edit | The `harness-research` prerequisite, checked here and nowhere earlier; resume the pinned task through that skill's resume entrypoint; a task is that skill's guidance and runtime record, not a new chat; the bundle; refreshing status before later gates; the top-up |
| `references/stages/blueprint.md` | Carry over, edit | `Observe:` in the assessment plan; the practice plan |
| `references/stages/document.md` | Carry over, edit | Declared coverage; `export document` |
| `references/stages/brief.md` | New | Both kinds and their sections; `findings` comments; weaknesses stated plainly; Unknowns never empty; dated sources; `export brief` |
| `references/stages/deck-handoff.md` | Carry over, edit | The `harness-slides` prerequisite, checked here; coverage bound to the deck and blueprint; re-review after any change |
| `references/stages/scenario.md` | New | Discovery; drafting when none exists; never overwriting a user's file; copying in a named file; conflicts explained; building the Yoodli output; the gate. Names the mode file and profile reference to read, which `SKILL.md` also links |
| `references/stages/package.md` | Carry over, edit | `check --complete`; files ready to upload from export state; limitations; coverage labelled by basis |
| `references/modes/*.md` | Carry over, edit | How to draft a scenario and its goals in each mode |
| `references/profiles/yoodli.md` | Rewrite | Field mapping from a scenario; goal comments; counts from `check`; Builder as the baseline; what the Roleplay Agent cannot do; prerequisites; the brief's export as the knowledge file; limits provisional until verified |

### A9. Disclosure contract

Spec 9.1. Budgets are estimated tokens: `(characters + 3) // 4`.

| Item | Budget |
| --- | --- |
| The `description` in `SKILL.md` frontmatter | 100 |
| `SKILL.md` | 1,000 |
| Any file under `references/` | 1,000 |
| Any file under `assets/examples/` | 1,200 |

`validate_package.py` defines the loading sets once, as `LOADING_SETS`, and `tests/test_disclosure.py` reads them from there:

| Set | Files | Budget |
| --- | --- | --- |
| `short-command` | `SKILL.md`, `references/short-commands.md` | 2,000 |
| `start` | `SKILL.md`, `references/intake.md` | 2,000 |
| `stage:<name>`, one per stage reference | `SKILL.md`, `references/stages/<name>.md`, `references/gates.md`, and that stage's example where it has one | 3,500 |
| `levelled-blueprint` | `SKILL.md`, `references/stages/blueprint.md`, `references/levels.md`, `references/gates.md`, `assets/examples/blueprint.md` | 4,000 |
| `scenario:<mode>`, one per mode | `SKILL.md`, `references/stages/scenario.md`, `references/modes/<mode>.md`, `references/profiles/yoodli.md`, `references/gates.md`, `assets/examples/scenario.md`, `assets/examples/yoodli.md` | 6,000 |

Structural rules the validator enforces:

- Every file under `references/` and `assets/examples/` is linked from `SKILL.md` itself.
- A reference links to a guidance or example file only if `SKILL.md` links to it too.
- No file exceeds its budget.

`validate_package.py --measure` prints each file's estimate, each loading set's total against its budget, and the library total.

Measured on the revision 1 prototype, for calibration: `SKILL.md` 639, the largest reference 923, the largest example 927, the heaviest set 5,620, the library 13,642. Entry then took two files and 1,289.

## Part B: Increments

### Increment 1: State contracts

**Files:** `tests/helpers.py`, `tests/test_workspace.py`, `skills/training-studio/scripts/workspace.py`

- [x] **Step 1: Test setup.** Write `tests/helpers.py`: the import path, `TrainingCase` with a temporary directory at `self.root`, `write`, `build(*names)` (write and `save --built`), `approved(*names)` (build then approve), a sample `harness-research` record and its findings index, and a stand-in profile file path. Carry over from revision 1 and rename `brief` to `intake`.
- [x] **Step 2: Record, lock and structured errors.** Write tests for rows 33 to 38 of A7, then `init`, `load` with structural validation, `store`, atomic write and the lock.
- [x] **Step 3: Artifact map, levels, discovery and inputs.** Write tests for rows 16 to 19, 26, 43 and 45 to 47, then `artifact`, `artifact_names`, `scenarios` and `inputs`, including the `@<level>` names and the research fingerprint.
- [x] **Step 4: Saves and history.** Write tests for rows 22, 40 and 41, then `snapshot`, `record` and `save`, including deck coverage validation.
- [x] **Step 5: Status.** Write tests for rows 1, 3, 11 to 15, 17 and 42, then `statuses` and `status` exactly as A3.
- [x] **Step 6: Approval.** Write tests for rows 2, 4 to 10, 39 and 44, then `approve` and `research_intact`.
- [x] **Step 7: Exports, skip, checkpoint, pin.** Write tests for rows 23, 24, 29 and 30, then `export`, `export_states`, `skip`, `checkpoint` and `pin`.

**Milestone.** Run `python3 -m unittest discover -s tests -p 'test_workspace.py' -v`. Every row of A7 that does not mention `check` passes. Then commit:

```bash
git add tests skills/training-studio/scripts/workspace.py
git commit -m "Add the workspace helper with lineage-bound approval"
```

### Increment 2: Formats and checks

**Files:** `skills/training-studio/assets/**`, `skills/training-studio/scripts/checks.py`, `tests/test_checks.py`

- [x] **Step 1: Examples.** Write the six example files for one coherent lesson. Use a competitive topic for `competitive-brief.md` and a single product for `product-brief.md`. Mark each as illustrative and unresearched. Carry over `blueprint.md` and `document.md` from revision 1 with the A5 changes.
- [x] **Step 2: Profile.** Re-read the two Yoodli pages named in A6, then write `assets/profiles/yoodli.json`.
- [x] **Step 3: Blueprint and document.** Carry over the revision 1 tests and code for the blueprint lint and document coverage. Apply the A5 changes and add tests for a practice-plan line with an unknown mode and with an unknown objective.
- [x] **Step 4: Brief.** Write tests, then `check_brief(text, kind, findings)`: both examples pass; a missing section, sections out of order, an empty Unknowns, an evidence section with no findings, an unknown finding, an unsupported finding, a `contradicted` finding allowed only in section 6, and `unavailable` with no findings index.
- [x] **Step 5: Scenario.** Write tests, then `parse_scenario(text)` and `check_scenario(text, label)`: the example passes; each required section missing; no success criteria; an unknown mode; mode defaults to `roleplay`.
- [x] **Step 6: Yoodli scenario.** Write tests, then `fenced_fields`, `check_yoodli(text, profile, scenario, objectives, label)`: the example passes with real counts; a persona with only a name; a duplicate heading; an unterminated fence; a type that does not match the mode; a criterion not carried; a criterion out of range; an unknown objective; each limit exceeded; the provisional warning present with an unverified profile and absent with a verified one.
- [x] **Step 7: Deck coverage and practice.** Write tests, then `deck_coverage` with its hash binding and `practice(blueprint, yoodli_texts)`, including the warning for an unexercised `handle` objective.

**Milestone.** Run `python3 -m unittest discover -s tests -p 'test_checks.py' -v`. All pass, and every example passes its own check. Then commit:

```bash
git add tests skills/training-studio/assets skills/training-studio/scripts/checks.py
git commit -m "Add format checks for the blueprint, brief, scenario and Yoodli output"
```

### Increment 3: Command line, readiness and guidance

**Files:** `skills/training-studio/scripts/training.py`, `skills/training-studio/scripts/validate_package.py`, `tests/test_cli.py`, `tests/test_package.py`, `tests/test_disclosure.py`, `docs/progressive-disclosure.md`, `skills/training-studio/SKILL.md`, `skills/training-studio/agents/openai.yaml`, `skills/training-studio/references/**`

- [x] **Step 1: Command line.** Write subprocess tests for each command in A4, the structured-error contract (row 35) and a two-module course fixture taken from intake to `ready`. Then write `training.py`. Carry over the argument parser from revision 1 and extend it.
- [x] **Step 2: Readiness.** Write tests for rows 20, 21, 25, 27, 28, 31, 32 and 48 to 50, then `readiness(...)` in `checks.py` and the `check` aggregation, exactly as A4.
- [x] **Step 3: Disclosure checks first.** Write `tests/test_disclosure.py` and the validator tests for A9: an oversized file, a reference not linked from `SKILL.md`, a reference linking to a file `SKILL.md` does not, and each loading set within budget. Then add `LOADING_SETS`, the budgets, the one-hop rule and `--measure` to `validate_package.py`. Carry over the rest of the validator and its tests from revision 1 and update the list of required files to A1 and A8.
- [x] **Step 4: Guidance.** Write every file in A8. For each "carry over" file, start from the revision 1 text and apply the listed changes. Keep each file to one stage or one concern, and run the validator after each file so a budget overrun is caught while the file is fresh. When a file is over budget, cut it; do not raise the budget.

**Milestone.** Run `python3 -m unittest discover -s tests -v` and `python3 skills/training-studio/scripts/validate_package.py`. All pass and the validator prints `ok`. Run it again with `--measure` and save the table as `docs/progressive-disclosure.md`. Compare the command table in `references/workspace.md` with `training.py --help`. Then commit:

```bash
git add tests skills/training-studio docs/progressive-disclosure.md
git commit -m "Add the command line, readiness report and guidance"
```

### Increment 4: Packaging and acceptance

**Files:** `README.md`, `AGENTS.md`, `docs/acceptance.md`

- [x] **Step 1: README and working agreements.** Write `README.md` with requirements, the link command for each supported harness (`~/.claude/skills/` for Claude Code, `~/.agents/skills/` for Codex), usage, and the layout of a training directory. Write `AGENTS.md`: no training content here, proportional verification, no dependencies, a format lives in four places, harness-neutral guidance, one file for Yoodli limits, research and decks are delegated.
- [x] **Step 2: Full automated verification.** Run `python3 -m unittest discover -s tests -v` and the validator. Confirm `git status` shows no caches or training bookkeeping. Commit.
- [ ] **Step 3: Install.** Ask the user to run the link command for the harness they will use, then confirm the linked validator prints `ok`.
- [ ] **Step 4: Live acceptance, with the user.** In directories outside this repository, on the harness the user intends to use: one lesson through all seven gates on a small public topic; a hand edit after the document gate; an interruption and resume at a pending gate; a scenario file the user writes themselves; a second training asked for as "just the document"; and one run with supplied documents only. Record each outcome in `docs/acceptance.md`, including refusals and failed checks. On the resume, also record which guidance files the assistant read, and compare them with the `stage:<name>` loading set in A9.
- [ ] **Step 5: Yoodli.** The user builds one roleplay in Yoodli's Builder from a `yoodli/<id>.md` and reports, field by field, whether the name matched and the value was accepted. Record it. Set `verified` on each limit that was confirmed and correct any that differed, changing the profile, its guidance and the example together.
- [ ] **Step 6: Record and commit.** List problems found and follow-ups in `docs/acceptance.md`, run the suite, and commit.

Steps 3 to 5 need the user and their accounts. Do not simulate them.

**Guidance dry run (done).** Before live acceptance, an independent agent followed the skill end to end with only the guidance, using stand-ins for research and the deck. Its 18 findings led to rows 51 to 57 of A7 and to the guidance changes listed in Appendix C of the spec. It does not replace steps 3 to 5.

## Spec coverage

| Spec section | Where |
| --- | --- |
| 4 Pipeline and rules | A2, A3, A8 |
| 5.1 Intake | A4 `init`, A8 `intake.md` |
| 5.2 Research plan | A8 `research-plan.md` |
| 5.3 Research handoff and bundle | A3 `approve`, A7 rows 7 to 10, A8 `research-handoff.md` |
| 6.1 Layout, start and resume | A7 rows 37 and 38, A8 `SKILL.md` and `intake.md` |
| 6.2 Session record | Increment 1 step 2 |
| 6.3 Artifacts, inputs, discovery, levels | A2, A7 rows 11 to 19 and 42 to 47 |
| 7.5 Levels | A2, A5, A7 rows 42 to 50, A8 `levels.md` |
| 6.4 Status and approval | A3, A7 rows 1 to 6, 39, 40 |
| 6.5 Exports | A3 `export`, A7 rows 23 to 25 and 64 to 72 |
| 6.6 History | A7 rows 40 and 41 |
| 6.7 Helper and readiness | A4, A7 rows 27, 28, 31, 32 |
| 6.8 Robustness | A7 rows 33 to 36 |
| 7 Blueprint | A5, Increment 2 step 3 |
| 8.1 Document | A5 |
| 8.2 Brief | A5, Increment 2 step 4, A8 `brief.md` |
| 8.3 Deck | A3 `save`, A5, A7 rows 20 to 22 |
| 8.4 Scenarios | A2, A5, A8 `scenario.md` |
| 8.5 Yoodli scenario | A5, A6, A8 `profiles/yoodli.md` |
| 8.6 Package | A4, A8 `package.md` |
| 9 Skill package | A1, A8, Increment 3 steps 3 and 4 |
| 9.1 Progressive disclosure | A4 compact output, A8, A9, Increment 3 step 3, Increment 4 step 4 |
| 10 Failure handling | A4, A7, A8 |
| 11 Testing and acceptance | A7, Increments 1 to 4 |

### Shared research execution extension (2026-10-29)

Marketing Studio owns the common source intake, UI and collection controller;
Training Studio owns its training context and post-research authoring. See the
suite shared-research specification and state matrix.

| Transition | Expected state | Tests |
| --- | --- | --- |
| Start with a complete 1.1 helper | Versioned collection execution; bounded investigators, synthesis, independent review | `test_parallel_research.ParallelNativeTests.test_default_new_run_is_versioned_parallel_and_publishes_reviewed_bundle` |
| Resume a saved serial run | Retained helper and original serial protocol | `test_parallel_research.ParallelNativeTests.test_saved_serial_run_does_not_acquire_parallel_protocol` |
| Unknown collection protocol | Refuse resume before provider dispatch | `test_parallel_research.ParallelNativeTests.test_missing_or_unknown_parallel_protocol_refuses_resume` |
| Source selection/revision changes | Capture remains private; stale start refused | Suite `test_research_sources.SourceTests` |
| Peer fails / fact or prose needs correction | Keep accepted peers; recollect only located factual areas; prose reuses evidence | Suite `test_research_session.SessionTests` |
| Process terminal observation missing | Preserve packets and block blind retries | Suite `test_research_session.SessionTests.test_unconfirmed_terminal_invocation_blocks_generation_restart` |
