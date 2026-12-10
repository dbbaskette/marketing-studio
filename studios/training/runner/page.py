"""The runner's server: the desk's page, with the runner behind it.

What a caller needs to know
---------------------------
    server = page.Studio(engine, port)    # the desk's server, answering for the runner too
    server.url                            # the link, with its key; for a person only
    server.serve()                        # until interrupted; server.stop() ends the engine

- It serves the same page as the desk and keeps every one of its rules: it answers on the
  local machine only, checks the `Host` header, needs the key for every call, and takes a
  change only as a POST with a JSON body from the page's own origin. Those rules live in
  the desk's `Page`; `RunnerPage` adds addresses and never loosens a rule.
- What it adds is the contract in the appendices of the milestone 2, 3, 4 and 5
  specifications: whether the runner is here, set-up, the agents, starting a training, a
  run, an answer to a worker's question, the person's documents, the copies, sharing,
  the decision about what a deck says, a slide's picture, who drives a training, the
  status of every run, publishing, and bringing a training in.
- A training in a shared workspace is run from one computer. List items and `GET /api/run`
  carry `driver`: null when nobody drives it, else {"name", "here", "since"}; `mine`,
  whether this computer may change it (null in a list for a training no run drives);
  `notice`, a sentence saying that it was taken from this computer and that what this
  computer had not shared is kept here, or that the training was changed on two computers
  at once; and `last_shared`, {"at", "by", "says"} for a training someone else drives,
  whose state is `elsewhere`: only what was last shared is known here. A run also carries
  `queue`, {"ahead": n} while it waits its turn; `taken`, {"by", "at", "kept"} for one
  that was taken from this computer, until it is taken back; `kept`, the names git
  keeps under, in this computer's copy, whatever this computer set aside of the
  training; and `clash`, true while it stands changed on two computers. Every address that changes a training someone else drives, or
  nobody does, answers 409 with who has it: a decision, a move of its decisions, a run's
  actions, an answer, its documents, its copies, and what its deck says. A training
  driven elsewhere never counts as needing the person here.
- `GET /api/download?path=&artifact=[&copy=word]` answers authenticated attachment bytes for a registered supported deliverable or the finished index; names are never filesystem paths.
- `GET /api/download?path=&bundle=level&level=` answers one ZIP of every written material
  of a desk training's level (`level` empty for a training with no levels), exactly as
  saved, Ready or a draft, with the index once it is written. Each file inside is named by
  the level and what it is, such as `101-learner-guide.md`. It marks nothing ready and sends
  nothing.
- `POST /api/copies` with `pull: "<artifact>"` explicitly pulls its Google Doc. `choose: ours|theirs` resolves a confirmed conflict only while the local, remote and kept-text revisions still match. It answers the refreshed run and a sentence.
- The run adds `decided` while work continues after a decision and combined-review beads to its saved stage row. New runs use review layout 2; existing runs retain layout 1.
- `GET /api/models?agent=codex` answers what an agent offers to choose from: {"agent",
  "models": [{"name", "label", "family", "about", "levels", "default_level"}], "levels",
  "source", "problem"}. `levels` beside the models are those a model that is not listed may
  be given, and `source` where a list the runner keeps came from. A list that could
  not be made is still answered, with no models and `problem` saying why, so the page can
  say so and still take a name typed in. It is kept a while, and listing holds up nothing
  else the page asks.
- `POST /api/drive` with {"path", "action"} takes a training (`take`), which also takes
  one over, or hands it over (`hand-over`), and answers the run. `POST /api/fetch` brings
  in what teammates shared and sends nothing: {"reached", "received", "notice"}.
- `GET /api/status` answers {"limit", "runs", "elsewhere"}: each run on this computer as
  {"path", "id", "title", "state", "sentence", "driver", "needs", "queue", "spent",
  "notice"}, and each training a teammate drives as the first six of those with
  `last_shared` and `notice`. `limit` is how many trainings work at once.
- `POST /api/publish` with {"path"} answers {"revision", "ready", "shared", "notice"}.
  `GET /api/published` answers {"published": [{"path", "id", "title", "revision", "at",
  "by", "ready", "current"}]}, each training's latest revision; `current` is false when
  the training has changed here since. A training someone else drives is
  not published from here.
- `GET /api/delete?path=` answers what deleting a training would do: {"path", "title",
  "state", "may", "why", "stops", "share", "revisions", "documents", "drive"}, where
  `drive` lists each file it left in Google Drive as {"what", "name", "url"}. `POST
  /api/delete` with {"path", "title"} deletes it, stopping it first, and answers
  {"deleted", "title", "shared", "notice"}. The title must be the training's own. A
  training a conversation made is 404 here: the runner never deletes a folder it does
  not drive.
- `GET /api/setup` and `GET /api/status` carry `upkeep`: what `upkeep.Upkeep.report` says
  of Training Studio and its skills on this computer, or null where the runner does not
  look. `POST /api/companions`, with {}, brings each companion skill that is missing or
  older than its pin, in the background, through the installer's own checked install, and
  answers `upkeep`. It is 409 while a training here is working, while an update is in
  hand, and when there is nothing to bring. The page asks for it only after the person
  said yes in its confirmation.
- `upkeep.versions` has a row each for Training Studio and its companions, with what is
  installed, the newest, the pins and a state. Training Studio is updated from its
  repository's `main`: `POST /api/upgrade` with {"version"}, main's label or commit as
  `upkeep.versions.upgrade` shows it, installs main beside this one, in the background, and
  answers `upkeep`; it is 409 from a checkout, while a training is working, while anything
  else is in hand, and when main is no longer what was shown. Once it is installed, `POST
  /api/restart` with {} stops the runner, which then opens the newer copy on the same port
  with the same key; it is 409 while a training is working. `GET /api/capabilities` says
  the copy it runs from as `install`, which the page waits for. `POST /api/versions` with
  {"dismiss": key} stops Home showing the versions until main moves on. The page asks for
  each only after the person said yes.
- `POST /api/brand` with {"repository"} keeps the brand skill's repository once git can
  read its main branch as this person, and answers the set-up; it is 400, with a sentence,
  when it cannot be read. An empty repository forgets it. A `release` sent by an older page
  is not read. `POST /api/brand/install` with {"commit"} installs the brand skill from main
  at that revision with its own installer, in the background, and answers `upkeep`; it is
  403 for a phone on Marketing Studio's private link (`caller.settings_refused`), and
  409 while a training is working, while anything else is in hand, while a companion waits
  for Update, and when main is no longer at the revision shown in `upkeep.versions.brand`.
- The values every studio shares are kept only in the studios config, so `POST /api/setup`
  and `POST /api/brand` write the ones they change there, and are 409 and 400, with a
  sentence, when one changes while that file cannot be read, or when the form was opened
  before another studio changed that same value: each takes `shared_seen`, the `shared`
  the form was shown, to tell what the person changed. `GET /api/setup` carries
  `shared`, what the file holds that Training Studio can use; `shared_problem`, a sentence
  when it could not be read; `team_moved`, {"repository", "branch", "says"} when it names
  a team repository this computer's workspace is not a copy of; and `shared_notice`, a
  sentence about the values the file already held when this computer's own moved there.
  `POST /api/shared` with {"seen": true} stops it being shown and answers the set-up. See
  `setup` and `studios_config`.
- `POST /api/adopt` with {"path"} copies a training this computer knows, started in a
  conversation, into the workspace, and answers {"path", "id"} of the copy. A folder that is
  the workspace, holds it or lies inside it is refused (409).
- A request the network bridge carried (`X-Marketing-Studio-Via: network`, read through
  `studio_core.shared_runner.caller`) is a phone's: `POST /api/setup` and
  `POST /api/setup/check` are 403 whatever they send, `POST /api/brand` is 403 unless its
  `repository` is a web address on another computer, and `POST /api/adopt` is 403 before
  the folder is read (GitHub issue #539). What it is shown of set-up, the brand and the
  upkeep report names no folder on this computer, the set-up it is shown says `remote`
  (so the page offers it no set-up change), and a brand repository that cannot be read is
  said without git's own words. A caller on this computer is answered as before.
- Every request that passes the rules tells the engine a page is open, which is how the
  runner knows not to notify through the computer instead.
- `POST /api/documents` alone may carry up to DOCUMENT_LIMIT bytes, because it carries a
  document, and only when it is asked with the key. Every other address keeps the desk's
  limit, and every one of the desk's rules still applies to this one.
- `GET /api/slide` answers one slide's picture as `image/png`, and nothing else: of a deck
  the runner rendered, named by `artifact`, or of a `section`'s latest preview while a
  deck is drawn, by `number`. It needs the key like every other read. What it sends is
  never read from an address the request gives: the place is worked out from the
  training, the deck or the section, and the number, and only a PNG found there, inside
  the training's own folder or the folder of the worker drawing that section, is sent.
- `POST /api/outline` records what the person decided about what a deck says, which is the
  runner's own gate, and answers the run.
- `GET /api/deck-draft-ticket` with `path` and `level` draws a deck's wireframe draft into
  its own work folder, once for each version of what it says, and answers {"src"}: the
  address a sandboxed frame opens it at, `/api/deck-draft?ticket=…`, good for that one page
  for two minutes. That address answers the page under its own policy (CSP sandbox,
  default-src 'none'), so the draft can run nothing and reach nothing of the page.
- A run carries `look` while there are looks to show; `GET /api/slide` with the deck's
  `artifact`, `section` "look" and a look's `number` (0 for the sheet of them all) answers
  its picture.
- A run carries `redesign`: each of its decks drawn without a design, as {"level",
  "artifact", "label", "may", "why"}. `POST /api/redesign` with {"path", "level"} draws one
  again from a design, after the person said yes in the page's confirmation, and answers
  the run. It is 409 while the training works, for a deck that has its design already, and
  where this computer cannot make a deck from one, saying why.
- A decision at gate 6 about a deck the slides tool put to the person with its review is
  sent to that tool first, as their answer to its question; a refusal there is 409, and
  the core records nothing.
- `POST /api/asset` with {"path", "level", "asset", "content", "alt", "source",
  "restrictions"?} gives the slides tool a picture the person supplies for an asset of
  their deck's approved design, and answers the run. `content` is the picture in base64;
  like a document, it may be up to DOCUMENT_LIMIT bytes. A deck waiting for it carries on.
- The page's check of this computer gains what a deck needs here. Asking for a new look
  also lets the trainings that were waiting on what was missing carry on, and looks at the
  skills again, putting back a link the installer placed that has gone missing.
- `GET /api/download?path=&artifact=&copy=word` sends a managed deliverable or its Word
  copy as an attachment, with the same authenticated read rules. `README.md` names the index.
- `GET /api/file` also answers for `README.md`, the index at the top of a training this
  computer knows, once it is written. The index is derived and is not one of a training's
  own files, so the desk alone refuses it.
- A refusal is `{"error": "<a sentence for a person>"}`. Something sent in the wrong shape
  is 400, a training this computer does not know is 403, a training no run is driving is
  404, and something that cannot be done as things stand is 409.
- The desk's lists gain `run`, and a training whose run has a question or a problem
  counts as needing the person. One that someone else drives, or nobody does, never
  does: it is `in-progress` here, and keeps `waiting` only so that what was waiting when
  it was last shared can be read. A decision made through the desk's own `decide` is
  committed and wakes that training's run, and what the page is told then says what the
  runner does next, not what an assistant in a conversation would.
- Reading never starts or wakes a run: `GET /api/run` can be asked for as often as the
  page likes.
- Use the current model settings: `GET /api/training-models?path=` answers each kind of
  work whose model or reasoning the current shared settings would change for a stopped
  training, whether it may (`may`, `why`) and what a save is checked against (`expected`).
  `POST /api/training-models` {path, expected} saves it (runner/model_settings.py).
- Change settings (#296): `GET /api/training-settings?path=` answers the training's start
  form filled in with its saved values, what cannot be changed and why, and the `revision` a
  save is checked against. `POST /api/training-settings/sources` {path} answers a source draft
  holding what its research reads now, for the shared source panel. `POST
  /api/training-settings` {path, expected, the form's fields, research_inputs?,
  research_again?, preview?, confirmed?} says what the change does (`preview`), or saves it
  and answers the run, which waits for Continue. It is 409 for an outdated form, while the run
  works, and for a change that discards research and is not `confirmed`.
- `GET /api/activity?path=` is a training's Activity log, `Engine.activity`: each finished
  assistant job, newest first, without its lines, and the jobs running now; `&entry=` one
  finished job's plain lines, and `&job=&since=` one running job's lines from the `since`th
  on, which the page asks for only while that job's Show activity is open.
- A training started on the desk (`flow: 'desk'`) is shown and changed there: `GET
  /api/drafts?path=` answers `drafts.view`, and `POST /api/drafts/ready` {path, name,
  seen}, `/api/drafts/deck-brand-copy` {path, level, skill, seen} (Change brand: a copy of
  the deck rebranded by a rebranding skill, nothing drawn again), `/api/drafts/deck-brand`
  {path, level, brand: {brand, variant}, seen} (the decks drawn again in another brand), `/api/drafts/level-ready` {path, level, seen: {name: hash}, kind?: 'scenario' or
  'yoodli', for those cards alone}, `/api/drafts/reviewed-ready` {path, level, scope:
  'level' or 'training', seen: {name: hash}, kind?, unopened?: [names marked unread]} (Mark reviewed materials ready: only
  what was opened in its current version and is not held; the rest is left and said in
  `left`), `/api/drafts/draft`
  {path, seen: {name: hash}} (Return to draft, and Undo after Mark ready),
  `/api/drafts/update` {path, name}, `/api/drafts/keep` {path, name, reason, seen} and
  `/api/drafts/send` {path, name} each answer it after the change (`level-ready` adds
  `marked` and `stopped`, `reviewed-ready` `marked` and `left`, `draft` adds `returned`, `send` adds `made` and `problems`).
  Each is 409 with `drafts.NOT_ON_DESK` for a saved training, and a desk training is 409
  with `drafts.ON_DESK` at `/api/outline`. A saved
  record is 409 with `engines.SAVED_ONLY` at every route that continued it. A teammate reads the desk with only
  Download on each card, and each change is refused with who runs the training.
- Add a source reads `GET /api/drafts/source-price?path=` before sending
  `POST /api/drafts/source` with {path, files: [{name, content (base64)}]}. It adds the
  documents and requests only a research update; the desk holds what the research reaches.
  The authenticated upload has the same body limit as the start's documents route.
- The shared Document Library (`runner/library.py`): `POST /api/library`,
  `/api/library-document`, `/api/library-filters` and `/api/library-matching` browse it and
  select nothing. `POST /api/documents-library` {path, picks: [{id, revision}]} pins chosen
  revisions as the training's documents and `/api/documents-library-update` {path,
  document} takes a newer one; each answers the run, starts nothing, and is 409 while a job
  runs or where the research reads no documents. `POST /api/documents` (add) and
  `/api/drafts/source` take `keep`: true keeps the upload in the library too, once the
  training took it, and the answer carries `library_kept`. `POST /api/drafts/library-keep`
  {path, name} keeps a Ready guide or brief there again and answers the desk, and
  `/api/documents-library-keep` {path, name} keeps an added document there again. The source
  editor's `/api/research-sources` takes `keep` on a file capture and `library-keep` for one
  source (`library.research_sources`).
- A guide, brief or plan is typed into part by part; scenarios and Yoodli layouts use one
  whole-file part (`opening`). `GET /api/drafts/card?path=&name=` answers
  the card's view (`drafts.card`: the card, its parts with their revision and version
  counts, and the whole desk as `desk`); `POST /api/drafts/save` {path, name, part, seen:
  the revision the form saw, text, session} and `/api/drafts/restore` {path, name, part,
  seen, index} answer it after the change, with `said` when the desk could not accept a
  save it made; `GET /api/drafts/versions?path=&name=&part=` answers the part's History
  with each version's `label` and the words of each kind of change as `sources`. Typing is
  committed together (`Engine.pending_commit`), and `POST /api/drafts/share` {path}, sent
  when the person leaves the desk, commits it and shares it under the team's setting:
  {"committed"}. A person-owned scenario uses `POST /api/drafts/layout` {path, name, seen:
  file digest, note} to request the existing keep-wording layout path; rewrite is refused.
- No training is decided at a gate any more (GitHub issue #547): `/api/gate`, `/api/decide`
  and `/api/approval` are gone with the helper's commands that continued a training a
  conversation made. Such a training is brought in, then opened on the desk or read.
"""
from __future__ import annotations

# ruff: noqa: F821  names bound from studio_core.shared_runner are unseen by a linter;
# test_shared_runner_use checks the bound parts, and the suites call the rest.

import base64
import binascii
import io
import re
import zipfile
from http import HTTPStatus
from urllib.parse import urlencode
from pathlib import Path

import runner  # noqa: F401  puts the core on the import path
import desk
import home
import workspace
from workspace import WorkspaceError
from studio_core import research_sites

from runner import engine as engines
from runner import brand_source, draft_finish, drafts, gitstate, library, pipeline, setup
from studio_core.document_library import LibraryError
from studio_core.document_library import context as library_context

from studio_core import modules, polling
from studio_core.shared_runner import caller
from studio_core.shared_runner import page as _shared
modules.bind(globals(), _shared, _shared.NAMES)

DRAFTS = '/api/drafts'
# The desk's decisions, each under DRAFTS: Mark ready, Mark this level ready, Return to draft
# (and Undo), Update, Keep as it is, and Send to its copies.
DECIDED = tuple(f'{DRAFTS}/{action}' for action in ('ready', 'level-ready', 'reviewed-ready',
                                                     'draft', 'update', 'keep', 'send',
                                                     'update-all', 'stop-updates'))
# Typing into a part, bringing back one of its versions, and committing what was typed.
TYPED = tuple(f'{DRAFTS}/{action}' for action in ('save', 'restore', 'share'))
JOBS = tuple(f'{DRAFTS}/{action}' for action in ('note', 'revise', 'selection', 'stop', 'retry', 'layout', 'write-whole'))
VERSIONS = f'{DRAFTS}/versions'
SETTINGS = '/api/training-settings'   # Change settings (#296): the form, and its save
SETTINGS_SOURCES = f'{SETTINGS}/sources'   # a source draft holding what research reads now
COPY = '/api/training-copy'   # a training's setup, for the start form to make a new one from
MODELS = '/api/training-models'   # Use the current model settings: what changes, and its save
CARD = f'{DRAFTS}/card'   # one card with its parts, as the shared kit reads it
SAVED_FILE = '/api/saved-file'   # one saved file a read-only record lists, read in place
PART_LIMIT = 1_000_000   # bytes: one part of the largest size, as JSON
READS = ('/api/research-note', '/api/updates', '/api/slide-text-draft', '/api/outline-flow', '/api/intake-draft', '/api/capabilities', '/api/setup', '/api/agents', '/api/models', '/api/run', SAVED_FILE,
         '/api/activity', SETTINGS, MODELS,
         '/api/download', '/api/slide', '/api/status', '/api/published', '/api/delete', '/api/deck-draft-ticket',
         DRAFTS, CARD, VERSIONS, f'{DRAFTS}/update-preview', f'{DRAFTS}/slide-versions', f'{DRAFTS}/source-price',
         f'{DRAFTS}/proofread', f'{DRAFTS}/migration-preview', f'{DRAFTS}/doc-preview')
WRITES = ('/api/research-decision', '/api/research-note', '/api/slide-text-draft', '/api/outline-flow', '/api/intake-draft', '/api/training-plan', '/api/research-sources', SETTINGS, SETTINGS_SOURCES, COPY, MODELS, '/api/setup/check', '/api/setup', '/api/trainings', '/api/run', '/api/answer',
          '/api/documents', '/api/copies', '/api/share', '/api/outline', '/api/drive',
          '/api/publish', '/api/adopt', '/api/fetch', '/api/delete', '/api/companions',
          '/api/asset', '/api/upgrade', '/api/restart', '/api/versions', '/api/redesign',
          '/api/brand', '/api/brand/install', '/api/shared', '/api/note',
          '/api/research-site', f'{DRAFTS}/open', f'{DRAFTS}/migrate',
          f'{DRAFTS}/slide-note', f'{DRAFTS}/slide-words', f'{DRAFTS}/slide-speaker-notes', f'{DRAFTS}/slide-words-decide',
          f'{DRAFTS}/finding', f'{DRAFTS}/slide-restore', f'{DRAFTS}/look-samples',
          f'{DRAFTS}/look', f'{DRAFTS}/draw-here', f'{DRAFTS}/deck-brand', f'{DRAFTS}/deck-brand-copy', f'{DRAFTS}/deck-note', f'{DRAFTS}/deck-stop',
          f'{DRAFTS}/slide-selection', f'{DRAFTS}/slide-selection-settle', f'{DRAFTS}/deck-outline', f'{DRAFTS}/deck-outline-price',
          f'{DRAFTS}/source', f'{DRAFTS}/finish', f'{DRAFTS}/apply', f'{DRAFTS}/skip',
          f'{DRAFTS}/doc', *DECIDED, *TYPED, *JOBS)
# The shared Document Library: browsing it reads and selects nothing; Add from library and
# Use revision N change a training's documents; Keep in library keeps a Ready guide or brief.
LIBRARY_ADD = '/api/documents-library'
LIBRARY_UPDATE = '/api/documents-library-update'
LIBRARY_KEEP = f'{DRAFTS}/library-keep'
LIBRARY_UPLOAD = '/api/documents-library-keep'   # Keep in library again, for an added document
WRITES = (*WRITES, *library_context.ROUTES, LIBRARY_ADD, LIBRARY_UPDATE, LIBRARY_KEEP,
          LIBRARY_UPLOAD)
# What may change a saved record, the earlier step-by-step flow's training, or a folder a
# runner made: every other changing route refuses it, at one place (`write`). A route is
# changing unless its body asks only to read ({"action": "read"}). A training a
# conversation made (no run record, outside the workspace) has no changing route of its own
# any more: Bring in is its way to the desk. A folder that holds a runner's run record never
# passes as one.
SAVED_ALLOWED = {
    f'{DRAFTS}/migrate': 'the explicit opening on the desk: apply, or finish an interrupted one',
    f'{DRAFTS}/open': 'the finished Open on the desk',
    '/api/drive': 'Take over, only where it must be taken to open it on the desk',
    '/api/delete': 'Delete, the person’s own confirmed act',
    COPY: 'Start new work from this: reads its setup for the start form',
    '/api/publish': 'Publish a finished training as it stands: a tag, nothing in its folder',
    '/api/adopt': 'Bring in: copies a conversation training; the original is not touched',
}
KINDS = {
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.pdf': 'application/pdf', '.md': 'text/markdown; charset=utf-8',
    '.json': 'application/json; charset=utf-8', '.zip': 'application/zip',
}
# What each material is called inside a level's ZIP, as the desk's tabs name it.
BUNDLED = {'blueprint': 'plan', 'document': 'learner-guide', 'brief': 'brief', 'deck': 'deck',
           'scenario': 'practice', 'yoodli': 'yoodli', 'index': 'index'}
NAMED = re.compile(r'[^A-Za-z0-9._-]+')
DOCUMENTS = '/api/documents'
ASSET = '/api/asset'
DOCUMENT_LIMIT = 12_000_000     # bytes: one document of the largest size, in base64


def bundled(name: str, level: str, suffix: str) -> str:
    """A material's file name inside its level's ZIP: the level, then what it is, such as
    `101-learner-guide.md` or `201-practice-objection.md`."""
    kind, _, ident = workspace.split(name)[0].partition(':')
    words = [level, BUNDLED.get(kind, kind), ident if ident and ident != 'main' else '']
    return NAMED.sub('-', '-'.join(filter(None, words))) + suffix.lower()


def ordinary(root: Path, relative: str) -> Path | None:
    """A material's own file, for a level's ZIP: an ordinary file where the training keeps
    it, inside its folder. A link, even to another file of the training, is left out, so a
    ZIP never carries anything but the materials themselves."""
    file = desk.inside(root, relative)
    placed = root / relative
    return file if placed.is_file() and not placed.is_symlink() else None


def shaped(action, *args):
    """Run something that reads what was sent. Its refusal means the request was wrong."""
    try:
        return action(*args)
    except WorkspaceError as refusal:
        raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(refusal))


def kept(sent: dict) -> bool:
    """The person's Keep in library choice for an upload: yes, or Only this project."""
    keep = sent.get('keep', False)
    if type(keep) is not bool:
        raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Say whether to keep it in the library.')
    return keep


def research_site(sent: dict) -> dict:
    """One site as research keeps it, {'site', 'shown'}, or a sentence naming it."""
    if not isinstance(sent, dict) or set(sent) != {'site'}:
        raise WorkspaceError('Give one site to check.')
    try:
        found = research_sites.site(sent['site'])
    except ValueError as error:
        raise WorkspaceError(str(error)) from None
    return {'site': found, 'shown': research_sites.shown(found)}


def activity_asked(one) -> dict:
    """What a read of the Activity log asks for besides the training: one finished job's
    lines (`entry`), or one running job's lines from the `since`th on (`job`)."""
    def given(name):
        try:
            return one(name)
        except desk.Refusal:
            return None
    since = given('since') or '0'
    if not (since.isascii() and since.isdigit()) or len(since) > 9:
        raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give since as a whole number.')
    return {'entry': given('entry'), 'job': given('job'), 'since': int(since)}


LIBRARY_AWAY = caller.LIBRARY_AWAY
library_shown = caller.library_shown


def described(found: dict) -> dict:
    """The set-up as this caller is shown it (`caller.shown`). Through the network bridge it
    also says `remote`, so the page offers no set-up change a phone would be refused
    (GitHub issue #539); a caller on this computer gets the set-up exactly as before."""
    shown = caller.shown(found)
    return {**shown, 'remote': True} if caller.remote() else shown


class RunnerPage(desk.Page):
    """What the page may ask the runner, on top of what it may ask the desk."""
    reads = (*desk.READS, *READS)
    writes = (*desk.WRITES, *WRITES)
    framed = ('/api/deck-draft',)   # a deck's wireframe draft, opened by its frame

    # Each request is answered knowing whether the network bridge carried it
    # (`studio_core.shared_runner.caller`): a phone may not read this computer's folders.
    def answer(self, target, headers, method='GET', body=None):
        with caller.answering(headers):
            return super().answer(target, headers, method, body)

    # --- reads ---------------------------------------------------------------------------

    def read(self, path: str, one):
        if path == '/api/research-note':
            return self.apply(path, {'path':one('path'), 'id':one('id'), 'action':'read'})

        if path == '/api/updates':
            from studio_core import polling
            return desk.as_json(HTTPStatus.OK, polling.snapshot(self.engine, home.data_root()))

        if path == '/api/slide-text-draft':
            try: level = one('level')
            except desk.Refusal: level = None
            return self.apply(path, {'path': one('path'), 'level': level or None, 'action': 'read'})

        if path == '/api/intake-draft':
            from studio_core import intake_drafts
            try:
                return desk.as_json(HTTPStatus.OK, intake_drafts.dispatch(home.data_root(),
                    gitstate.workspace_identity(self.engine.workspace), {'action':'read'}))
            except ValueError as error:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(error)) from None
        self.engine.seen()
        if path == '/api/outline-flow':
            from runner import outline_first
            return desk.as_json(HTTPStatus.OK, outline_first.adoption(self.engine, one('path')))
        if path == '/api/download':
            def given(name):
                try:
                    return one(name)
                except desk.Refusal:
                    return None
            if (given('bundle') == 'level'):
                return self.download_level(one('path'), given('level') or '')
            if (given('bundle') == 'training'):
                return self.download_training(one('path'))
            if given('bundle') is not None:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give bundle as level or training.')
            return self.download(one('path'), one('artifact'), given('copy'))
        if path == '/api/status':
            # Its trainings are named as on every list; its upkeep report names no folder
            # here to a phone (GitHub issue #539).
            found = self.engine.standing()
            return desk.as_json(HTTPStatus.OK, {**found, 'upkeep': caller.shown(found['upkeep'])})
        if path == '/api/published':
            return desk.as_json(HTTPStatus.OK, {'published': self.engine.published()})
        if path == '/api/capabilities':
            return desk.as_json(HTTPStatus.OK, {'runner': True,
                                                'version': gitstate.installed(),
                                                'install': gitstate.installed_copy()})
        if path == '/api/setup':
            # Through the network bridge, with no folder path (GitHub issue #539).
            return desk.as_json(HTTPStatus.OK, described(setup.describe(self.engine)))
        if path == '/api/agents':
            return desk.as_json(HTTPStatus.OK, {'agents': self.agents()})
        if path == '/api/models':
            return desk.as_json(HTTPStatus.OK, shaped(self.engine.models, one('agent')))
        if path == f'{DRAFTS}/migration-preview':
            from runner import desk_chat
            training = one('path')
            desk.registered(training)
            return desk.as_json(HTTPStatus.OK, desk_chat.migration_preview(self.engine, training))
        if path == '/api/run':
            return desk.as_json(HTTPStatus.OK, self.run(one('path')))
        if path == SAVED_FILE:
            return desk.as_json(HTTPStatus.OK, self.saved_file(one('path'), one('name')))
        if path == SETTINGS:
            training = self.driving(one('path'))
            return desk.as_json(HTTPStatus.OK, self.typed(
                lambda: self.engine.settings_form(training)))
        if path == MODELS:
            from runner import model_settings
            training = self.driving(one('path'))
            return desk.as_json(HTTPStatus.OK, self.typed(
                lambda: model_settings.preview(self.engine, training)))
        if path == '/api/activity':
            return desk.as_json(HTTPStatus.OK, self.engine.activity(
                self.driving(one('path')), **activity_asked(one)))
        if path == '/api/delete':
            return desk.as_json(HTTPStatus.OK, self.engine.leaving(self.driving(one('path'))))
        if path == DRAFTS:
            return desk.as_json(HTTPStatus.OK, drafts.view(self.engine,
                                                           self.on_desk(one('path'))))
        if path == CARD:
            root = self.on_desk(one('path'))
            name = one('name')
            return desk.as_json(HTTPStatus.OK, self.typed(lambda: self.engine.draft_card(
                root, name)))
        if path == f'{DRAFTS}/proofread':
            root = self.on_desk(one('path'))
            try:
                return desk.as_json(HTTPStatus.OK, draft_finish.proofread(
                    self.engine, root, one('name')))
            except (ValueError, WorkspaceError) as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal)) from None
        if path == f'{DRAFTS}/slide-versions':
            root = self.on_desk(one('path'))
            try:
                level = one('level') or None
            except desk.Refusal:
                level = None
            return desk.as_json(HTTPStatus.OK, self.typed(lambda: self.engine.slide_versions(
                root, level, one('slide'))))
        if path == f'{DRAFTS}/source-price':
            root = self.on_desk(one('path'))
            with self.engine.files:
                return desk.as_json(HTTPStatus.OK, drafts.source_price(root, drafts.run_of(root)))
        if path == f'{DRAFTS}/doc-preview':
            root = self.on_desk(one('path'))
            try:
                return desk.as_json(HTTPStatus.OK, self.engine.doc_preview(root, one('name')))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
        if path == f'{DRAFTS}/update-preview':
            root = self.on_desk(one('path'))
            with self.engine.files:
                return desk.as_json(HTTPStatus.OK, drafts.update_preview(root, one('name')))
        if path == VERSIONS:
            root = self.on_desk(one('path'))
            name, part = one('name'), one('part')
            return desk.as_json(HTTPStatus.OK, self.typed(lambda: self.engine.draft_versions(
                root, name, part)))
        if path == '/api/slide':
            return HTTPStatus.OK, PNG, self.slide(one)
        if path == '/api/deck-draft-ticket':
            def given(name):
                try:
                    return one(name)
                except desk.Refusal:
                    return None
            return desk.as_json(HTTPStatus.OK, self.deck_draft(
                {'path': one('path'), 'level': given('level')}))
        if path == '/api/file' and one('artifact') in (pipeline.INDEX, 'reviews/research.md'):
            return desk.as_json(HTTPStatus.OK, self.index(one('path'), one('artifact')))
        return super().read(path, one)

    def download(self, path: str, artifact: str, copy: str | None = None) -> tuple:
        """Send only a managed deliverable, as an attachment under the page's read rules."""
        desk.registered(path)
        if copy is not None and copy != 'word':
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give copy as word.')
        root, level = Path(path), None
        if artifact == pipeline.INDEX and copy is None:
            relative = pipeline.INDEX
        else:
            root, session = desk.artifact_of(path, artifact)
            level = workspace.split(artifact)[1]
            relative = workspace.artifact(root, session, artifact)['file']
            if copy == 'word':
                relative = (session['exports'].get(artifact) or {}).get('file')
                if not relative:
                    raise desk.Refusal(HTTPStatus.NOT_FOUND,
                                       f'There is no Word copy of {desk.named(artifact)} yet.')
        file = desk.inside(root, relative)
        if not file.is_file():
            raise desk.Refusal(HTTPStatus.NOT_FOUND, f'{relative} has not been made yet.')
        name = NAMED.sub('-', '-'.join(filter(None, [root.name, level, Path(relative).name])))
        return (HTTPStatus.OK, KINDS.get(file.suffix.lower(), 'application/octet-stream'),
                file.read_bytes(), {'Content-Disposition': f'attachment; filename="{name}"'})

    def download_level(self, path: str, level: str) -> tuple:
        """Every written material of one level of a desk training, and the index once it is
        written, in one ZIP, each file as it is saved now. Nothing is marked or sent."""
        desk.registered(path)
        root = self.engine.driven(path)
        if root is None or not drafts.on_desk(drafts.run_of(root)):
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'Only a training on the desk is '
                               'downloaded a level at a time.')
        found = drafts.view(self.engine, root)
        if level not in found['levels']:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, f'This training has no level {level}.')
        session = workspace.load(root)
        files = []
        for card in found['cards']:
            if (card['level'] or '') != level or 'download' not in card['actions']:
                continue
            relative = workspace.artifact(root, session, card['name'])['file']
            file = ordinary(root, relative)
            if file is not None:
                files.append((bundled(card['name'], level, Path(relative).suffix), file))
        index = ordinary(root, pipeline.INDEX)
        if index is not None:
            files.append((bundled('index', level, Path(pipeline.INDEX).suffix), index))
        if not files:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'Nothing of this level is written yet.')
        held = io.BytesIO()
        with zipfile.ZipFile(held, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, file in files:
                archive.writestr(name, file.read_bytes())
        name = NAMED.sub('-', '-'.join(filter(None, [root.name, level and 'level-' + level,
                                                      'materials'])) + '.zip')
        return (HTTPStatus.OK, KINDS['.zip'], held.getvalue(),
                {'Content-Disposition': f'attachment; filename="{name}"'})

    def download_training(self, path: str) -> tuple:
        """Every written material across every level of a desk training, and the index once
        written, in one ZIP, each file as it is saved now. Nothing is marked or sent."""
        desk.registered(path)
        root = self.engine.driven(path)
        if root is None or not drafts.on_desk(drafts.run_of(root)):
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'Only a training on the desk is '
                               'downloaded at once.')
        found = drafts.view(self.engine, root)
        session = workspace.load(root)
        files = []
        for card in found['cards']:
            if 'download' not in card['actions']:
                continue
            relative = workspace.artifact(root, session, card['name'])['file']
            file = ordinary(root, relative)
            if file is not None:
                files.append((bundled(card['name'], card['level'] or '', Path(relative).suffix), file))
        index = ordinary(root, pipeline.INDEX)
        if index is not None:
            files.append((bundled('index', '', Path(pipeline.INDEX).suffix), index))
        if not files:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'Nothing of this training is written yet.')
        held = io.BytesIO()
        with zipfile.ZipFile(held, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, file in files:
                archive.writestr(name, file.read_bytes())
        name = NAMED.sub('-', f'{root.name}-materials.zip')
        return (HTTPStatus.OK, KINDS['.zip'], held.getvalue(),
                {'Content-Disposition': f'attachment; filename="{name}"'})

    def index(self, path: str, relative=pipeline.INDEX) -> dict:
        """A training's index, in the shape the desk gives any of its files."""
        desk.registered(path)
        file = desk.inside(Path(path), relative)
        if not file.is_file():
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'The index has not been written yet.'
                               if relative == pipeline.INDEX else 'The research check has not been saved yet.')
        shown = {'artifact': relative, 'file': relative,
                 'size': file.stat().st_size, 'binary': True}
        found = desk.text_of(file)
        if found is None:
            return shown
        return {**shown, 'binary': False, 'text': found[0], 'truncated': found[1]}

    def slide(self, one) -> bytes:
        """One slide's picture. The request names a training this computer knows, a deck
        of it or a section of the deck being drawn, and a number, and nothing else."""
        def given(name: str) -> str | None:
            try:
                return one(name)
            except desk.Refusal:
                return None

        path, artifact, section = one('path'), given('artifact'), given('section')
        if section != 'look' and (artifact is None) == (section is None):
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Name the deck as artifact, or the '
                               'section, and not both.')
        if not one('number').isascii() or not one('number').isdigit():
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give number as a whole number.')
        desk.registered(path)
        if self.engine.driven(path) is None:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'No run is driving this training.')
        try:
            if given('version'):
                return shaped(self.engine.picture, path, int(one('number')), artifact, section, given('version'))
            return shaped(self.engine.picture, path, int(one('number')), artifact, section)
        except OSError:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, engines.NO_PICTURE)

    def computer(self, look: bool) -> dict | None:
        """The desk's look at this computer, with what a deck needs here. A new look is a
        new look at those too, and wakes the trainings that were waiting on them."""
        seen = super().computer(look)
        if seen is None:
            return None
        keep = getattr(self.engine, 'upkeep', None)
        if look and keep is not None:
            keep.again()
        needs = self.engine.look_again() if look else self.engine.deck_needs()
        wanted = self.uses_deck()
        items = [{**item, 'optional': not wanted} for item in needs['items']]
        wrong = [*seen['wrong'], *(item['name'] for item in items
                                   if item['state'] != 'ok' and wanted)]
        return {**seen, 'items': [*seen['items'], *items], 'wrong': wrong,
                'ready': seen['ready'] and not wrong}

    @staticmethod
    def uses_deck() -> bool:
        """Whether any training on this computer wants a deck."""
        for entry in home.trainings():
            try:
                if 'deck' in pipeline.wanted(workspace.load(Path(entry['path']))):
                    return True
            except (WorkspaceError, OSError):
                continue
        return False

    def body_limit(self, target: str, headers) -> int:
        """A document may be sent whole, to its own address, and so may a part typed on the
        desk, by whoever holds the key. Anyone else's request there is held to the desk's
        limit, so it is refused unread."""
        address = target.partition('?')[0]
        if address in ('/api/intake-draft','/api/training-plan','/api/slide-text-draft','/api/outline'):
            try:
                self.check_token(headers)
            except desk.Refusal:
                return super().body_limit(target, headers)
            from studio_core.intake_drafts import LIMIT
            return LIMIT if address == '/api/intake-draft' else 512_000
        if address in ('/api/research-sources', DOCUMENTS, ASSET, f'{DRAFTS}/save', f'{DRAFTS}/source'):
            try:
                self.check_token(headers)
            except desk.Refusal:
                return super().body_limit(target, headers)
            return PART_LIMIT if address == f'{DRAFTS}/save' else DOCUMENT_LIMIT
        return super().body_limit(target, headers)

    def driving(self, path: str) -> str:
        """A training this computer knows, once a run drives it. Any other folder, such as
        one a conversation made, is never the runner's to change."""
        desk.registered(path)
        if self.engine.driven(path) is None:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'No run is driving this training.')
        return path

    def on_desk(self, path: str) -> Path:
        """A desk training's folder, once this computer knows it and a run drives it. A
        saved training is refused: the desk's routes are not its own."""
        desk.registered(path)
        root = self.engine.driven(path)
        if root is None:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'No run is driving this training.')
        if not drafts.on_desk(drafts.run_of(root)):
            raise desk.Refusal(HTTPStatus.CONFLICT, drafts.NOT_ON_DESK)
        return root

    def saved_gate(self, route: str, sent: dict) -> None:
        """Refuse, in one sentence naming the two ways on, any change to a saved record or to
        a folder a runner made that no run drives, except what SAVED_ALLOWED names. Hand over
        is never one of them."""
        if sent.get('action') == 'read' or not isinstance(sent.get('path'), str):
            return
        if route in SAVED_ALLOWED and not (route == '/api/drive' and sent.get('action') != 'take'):
            if route in ('/api/drive', '/api/publish'):
                self.saved_standing(route, sent['path'])
            return
        folder = Path(sent['path'])
        root = self.engine.driven(folder)
        if root is None:
            try:
                runner_made = (folder / engines.RECORD).exists() or (folder / engines.RECORD).is_symlink()
            except (OSError, ValueError):
                runner_made = False
            if runner_made:
                raise desk.Refusal(HTTPStatus.CONFLICT, engines.SAVED_ONLY)
            return
        if self.engine.saved_kind(root) is not None:
            raise desk.Refusal(HTTPStatus.CONFLICT, engines.SAVED_ONLY)

    def saved_standing(self, route: str, path: str) -> None:
        """The two allowed routes that depend on what a saved record holds: Take over only
        where it would open on the desk once taken, and publish only a finished one."""
        from runner import desk_migration
        root = self.engine.driven(Path(path))
        kind = self.engine.saved_kind(root) if root is not None else None
        if kind is None or kind == 'opening':
            return
        found = None if kind == 'unread' else desk_migration.outcome(self.engine, root)
        nature = (found or {}).get('outcome', 'read-only')
        if route == '/api/drive' and nature == 'read-only':
            raise desk.Refusal(HTTPStatus.CONFLICT, engines.NOTHING_TO_TAKE)
        if route == '/api/publish' and nature != 'finished':
            raise desk.Refusal(HTTPStatus.CONFLICT, engines.SAVED_ONLY)

    def not_saved(self, path: str) -> None:
        """Refuse, in one sentence naming the two ways on, any route that continued a
        training the earlier step-by-step flow saved: it no longer continues."""
        root = self.engine.driven(path)
        if root is not None and self.engine.saved_kind(root) is not None:
            raise desk.Refusal(HTTPStatus.CONFLICT, engines.SAVED_ONLY)

    def not_on_desk(self, path: str) -> None:
        """Refuse a review screen's route for a desk training, which has none: it is
        changed on the desk. Any other training is answered as it always was."""
        root = self.engine.driven(path)
        if root is not None and drafts.on_desk(drafts.run_of(root)):
            raise desk.Refusal(HTTPStatus.CONFLICT, drafts.ON_DESK)

    def drafted(self, path: str, sent: dict) -> dict:
        """One of the desk's decisions, as the person made it on a card, answered with the
        desk's view: Mark ready {name, seen}, Mark this level ready {level, seen: {name:
        hash}}, which adds `marked` and `stopped`, Return to draft (and Undo) {seen: {name:
        hash}}, which adds `returned`, Update {name}, Keep as it is {name,
        reason, seen}, and Send to its copies {name}, which adds `made` and `problems`."""
        root = self.on_desk(desk.text(sent, 'path'))
        name = None if path in (f'{DRAFTS}/level-ready', f'{DRAFTS}/reviewed-ready',
                                f'{DRAFTS}/draft',
                                f'{DRAFTS}/update-all', f'{DRAFTS}/stop-updates') \
            else desk.text(sent, 'name')
        added = {}
        try:
            if path == f'{DRAFTS}/ready':
                self.engine.mark_ready(root, name, desk.text(sent, 'seen', False))
            elif path == f'{DRAFTS}/level-ready':
                level, seen, kind = sent.get('level'), sent.get('seen'), sent.get('kind')
                if level is not None and not isinstance(level, str) \
                        or kind not in (None, 'scenario', 'yoodli') \
                        or seen is not None and not isinstance(seen, dict):
                    raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give the level as text and '
                                       'what was shown of each card by its name.')
                added = self.engine.mark_level_ready(root, level or None, seen or {}, kind)
            elif path == f'{DRAFTS}/reviewed-ready':
                level, seen, kind = sent.get('level'), sent.get('seen'), sent.get('kind')
                scope = sent.get('scope', 'level')
                unopened = sent.get('unopened', [])
                if level is not None and not isinstance(level, str) \
                        or kind not in (None, 'scenario', 'yoodli') \
                        or scope not in ('level', 'training') \
                        or not isinstance(unopened, list) \
                        or not all(isinstance(name, str) for name in unopened) \
                        or not isinstance(seen, dict) or not all(
                            isinstance(key, str) and isinstance(value, str)
                            for key, value in seen.items()):
                    raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give the level as text, '
                                       'the scope as level or training, and the version '
                                       'you opened of each material by its name.')
                added = self.engine.mark_reviewed_ready(root, level or None, seen, kind,
                                                        every=scope == 'training',
                                                        unopened=unopened)
            elif path == f'{DRAFTS}/draft':
                seen = sent.get('seen')
                if not isinstance(seen, dict):
                    raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give what was shown of each '
                                       'material to return to draft by its name.')
                added = self.engine.return_to_draft(root, seen)
            elif path == f'{DRAFTS}/update':
                self.engine.update(root, name)
            elif path == f'{DRAFTS}/update-all':
                self.engine.update_all(root, desk.text(sent, 'level', False) or None)
            elif path == f'{DRAFTS}/stop-updates':
                self.engine.stop_updates(root, desk.text(sent, 'chain'))
            elif path == f'{DRAFTS}/keep':
                self.engine.keep(root, name, desk.text(sent, 'reason', False),
                                 desk.text(sent, 'seen', False))
            else:
                added = self.engine.send_copy(root, name)
        except WorkspaceError as refusal:
            raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
        return {**drafts.view(self.engine, root), **added}

    def part(self, path: str, sent: dict) -> dict:
        """Typing on the desk: save {name, part, seen: the revision the form saw, text,
        session} and restore {name, part, seen, index}, each answered with the card's new
        view, and share {}, which commits what was typed and answers {'committed'}."""
        root = self.on_desk(desk.text(sent, 'path'))
        if path == f'{DRAFTS}/share':
            return self.typed(lambda: self.engine.draft_share(root))
        name, part = desk.text(sent, 'name'), desk.text(sent, 'part')
        if path == f'{DRAFTS}/restore':
            return self.typed(lambda: self.engine.draft_restore(
                root, name, part, sent.get('seen'), sent.get('index')))
        text = sent.get('text')
        if not isinstance(text, str):
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give text as text.')
        return self.typed(lambda: self.engine.draft_save(
            root, name, part, sent.get('seen'), text, desk.text(sent, 'session', False)))

    @staticmethod
    def typed(action):
        """A desk change to one part, or a read of one: its refusal says why, as the
        desk's decisions do."""
        try:
            return action()
        except WorkspaceError as refusal:
            raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))

    def saved_file(self, path: str, name: str) -> dict:
        """One of the saved files a read-only record lists, read in place: only a name the
        record lists, only inside the training's folder, and only as text. Writes nothing."""
        desk.registered(path)
        root = self.engine.driven(path)
        if root is None and self.engine.conversation_unread(path):
            root = Path(path)   # a conversation's training whose record cannot be read (#547)
        elif root is None:
            return super().saved_file(path, name)   # a conversation's, readable (#547)
        # Asked of the two small records and the one file only, never the whole folder.
        elif self.engine.saved_kind(root) is None:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'This training is not a saved record.')
        if name not in self.engine._saved_files(root):
            raise desk.Refusal(HTTPStatus.FORBIDDEN, 'That is not one of its saved files.')
        try:
            found = desk.text_of(desk.inside(root, name))
        except OSError:
            # Removed or changed between being listed and being read.
            raise desk.Refusal(HTTPStatus.NOT_FOUND, f'{name} can no longer be read. '
                               'Open the training again.') from None
        if found is None:
            raise desk.Refusal(HTTPStatus.CONFLICT, f'{name} is not text, so it is not shown here.')
        return {'name': name, 'text': found[0], 'truncated': found[1]}

    def run(self, path: str) -> dict:
        """One training's run, for a training this computer knows."""
        desk.registered(path)
        found = self.engine.view(path)
        if found is None:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'No run is driving this training.')
        return found

    # --- the desk's lists ----------------------------------------------------------------

    def trainings(self) -> list[dict]:
        return [self.listed(item) for item in super().trainings()]

    def detail(self, path: str) -> dict:
        return self.listed(super().detail(path), opened=True)

    def listed(self, item: dict, opened: bool = False) -> dict:
        """`with_run`, for one training of a list: no single training, whatever its records
        hold, takes the list down. One that cannot be read is listed as its own row, with
        the runner's refusal as its sentence."""
        try:
            if 'error' in item and self.engine.conversation_unread(item['path']):
                return self.with_unread(item)
            if 'error' in item and workspace.made_in_conversation(Path(item['path'])):
                return self.with_unread_file(item, opened)
            if item.get('saved') == 'conversation' and 'error' not in item:
                return self.with_conversation(self.with_run(item))
            return self.with_run(item)
        except desk.Refusal:
            raise
        except Exception as failure:  # noqa: BLE001  one record never ends the list
            said = str(failure) if isinstance(failure, WorkspaceError) \
                else f'Its records cannot be read: {type(failure).__name__}.'
            item.update(run={'state': 'failed', 'sentence': said}, state='needs-you',
                        sentence=said, waiting=None)
            return item

    def with_unread(self, item: dict) -> dict:
        """A training a conversation made, outside the workspace, whose record cannot be
        read: it can be neither brought in nor opened on the desk, so it is a read-only
        record, said plainly, with its files to read in place and one way on, a new training
        (GitHub issue #547). Only its two small records and file names are looked at."""
        root = Path(item['path'])
        where = self.engine.where(root)
        item.update(error=engines.CONVERSATION_UNREAD_BRIEF, sentence=engines.CONVERSATION_UNREAD,
                    saved_record={'outcome': 'read-only', 'why': engines.CONVERSATION_UNREAD_WHY,
                                  'refusal': None, 'next': 'new',
                                  'outside': where == 'outside', 'where': where,
                                  'files': self.engine._saved_files(root), 'waits': [],
                                  'retained': [], 'targets': []})
        return item

    @staticmethod
    def saved_artifacts(path) -> dict:
        """Each artifact of a saved training and its status, read from its files; none when its
        record cannot be read, which then says nothing was saved."""
        root = Path(path)
        try:
            return workspace.statuses(root, workspace.load(root))
        except (WorkspaceError, OSError, ValueError):
            return {}

    def with_unread_file(self, item: dict, opened: bool) -> dict:
        """A training a conversation made whose session record reads but one of its files or
        folders does not, so the helper's own reading of it failed: Bring in would fail on
        that file, so it is said as Bring in says it (`Engine.bring_refusal`), a read-only
        record with a new training as its way on. Any other failure stays as it was said."""
        refusal = self.engine.bring_refusal(item['path'])
        if not refusal:
            return item
        item.pop('error', None)
        item.update(state='saved', saved='conversation', waiting=None,
                    sentence=engines.CONVERSATION_KEPT if opened else desk.CONVERSATION_BRIEF)
        if opened:
            where = self.engine.where(item['path'])
            item['saved_record'] = {**desk.conversation_record(Path(item['path'])),
                                    'outcome': 'read-only', 'why': refusal, 'next': 'new',
                                    'elsewhere': None, 'where': where,
                                    'outside': where == 'outside'}
            if caller.remote():
                item['saved_record'].update(next=None, elsewhere=engines.KEPT_ON_COMPUTER)
        return item

    def with_conversation(self, item: dict) -> dict:
        """A training a conversation made, as the runner says it (GitHub issue #547): its one
        action is Bring it in only where Bring in would take it, decided by the same checks
        (`Engine.bring_refusal`). Where it would not, it is a read-only record where it is,
        saying why, with a new training as its way on. On a phone nothing of this computer's
        folders is read, and nothing is offered that would be refused: it says that bringing
        a training in is done on the computer."""
        record = item.get('saved_record')
        if record is None:   # a list's row: its sentence and stages are the helper's own
            return item
        where = self.engine.where(item['path'])
        record.update(where=where, outside=where == 'outside')
        refusal = self.engine.bring_refusal(item['path'])
        if refusal:
            item['sentence'] = engines.CONVERSATION_KEPT
            record.update(outcome='read-only', why=refusal, next='new', elsewhere=None)
        # On a phone nothing is offered that is done on the computer: one Bring in would
        # take says that bringing it in is done there; one it would not says why, and that
        # anything more is done there too.
        if caller.remote():
            record.update(next=None, elsewhere=engines.KEPT_ON_COMPUTER if refusal
                          else engines.BRING_ON_COMPUTER)
        return item

    def with_run(self, item: dict) -> dict:
        """Add a training's run to what the desk says about it. A run with a question or
        a problem makes the training one that needs the person."""
        found = self.engine.brief(item['path'])
        item['run'] = found and {'state': found['state'], 'sentence': found['sentence']}
        if found and found.get('saved'):
            # Saved by the earlier flow, or its run record cannot be read: said from its two
            # small records; whether it opens on the desk is said when it is opened.
            item['run']['saved'] = found['saved']
            item.update(driver=found['driver'], mine=found['mine'], notice=None,
                        last_shared=None, state='saved', sentence=found['sentence'],
                        waiting=None)
            # Nothing of it is waiting for the person or being worked on: a stage it was at
            # says what it saved, waiting for a review that no longer happens here, or that
            # it was not started.
            item['stages'] = desk.kept_stages(item.get('stages'),
                                              self.saved_artifacts(item['path']))
            return item
        if found and (found.get('flow') == 'desk' or found['state'] == 'done'):
            item['run'].update(flow=found.get('flow'),
                               can_open_desk=found.get('can_open_desk', False))
        # Worked on in conversation: Home says In conversation, never that it waits for the
        # person or that its index is in progress; nothing runs here.
        conversation = bool(found and found.get('execution') == 'conversation')
        if conversation:
            item['run']['execution'] = 'conversation'
        if found and found.get('can_migrate_desk') and not found.get('flow') and found['state'] != 'done':
            item['run']['can_migrate_desk'] = True
        item['driver'] = found and found['driver']
        item['mine'] = None if found is None else found['mine']
        item['notice'] = found and found['notice']
        item['last_shared'] = found and found['last_shared']
        if found is None or 'error' in item:
            return item
        item['stages'] = self.engine.review_beads(item['path'], item['stages'])
        if conversation:
            item['stages'] = [{**stage, 'state': 'not-started',
                               'words': desk.STAGE_STATES['not-started']}
                              if stage.get('state') == 'current' else stage
                              for stage in item['stages'] or ()]
        # A worker in hand is activity too, from the moment it began.
        if found.get('busy_since') and item.get('activity_at'):
            item['activity_at'] = max(item['activity_at'], found['busy_since'])
        session = workspace.load(Path(item['path']))
        # On the desk a material the desk accepted is a draft until the person marks it
        # ready.
        # Computed once here and handed on to `with_standing`, which says the same files.
        snapshot = None
        if workspace.on_desk(session):
            plain = workspace.statuses(Path(item['path']), session)
            snapshot = (session, plain,
                        workspace.person_statuses(Path(item['path']), session, known=plain))
        person = snapshot[2] if snapshot else {}
        for file in (item.get('view') or {}).get('files') or ():
            accepted = (session['artifacts'].get(file['artifact']) or {}).get('approved') or {}
            if file['status'] == 'approved' and person.get(file['artifact']) == 'draft':
                file.update(status='draft', words=drafts.DRAFT_WORDS)
            elif file['status'] == 'approved' and accepted.get('by') == 'review-policy':
                file['words'] = 'Continued automatically'
        if not found['mine']:   # it waits for whoever drives it, not for the person here
            if item.get('state') == 'needs-you' or (item.get('state') == 'in-progress'
                                                    and found['state'] != 'done'):
                # What was waiting when it was last shared is kept, to be read.
                item.update(state='in-progress', sentence=found['sentence'])
        elif found['needs'] and item.get('state') != 'needs-you':
            item.update(state='needs-you', sentence=found['sentence'],
                        waiting={'artifact': None, 'label': None,
                                 'question': found['question'], 'recorded': False})
        elif item.get('state') == 'in-progress' and found['state'] != 'done':
            item['sentence'] = found['sentence']
        if found['mine'] and found.get('flow') == drafts.FLOW:
            self.with_standing(item, snapshot=snapshot)
        return item

    def with_standing(self, item: dict, *, snapshot=None) -> None:
        """Say a desk training as its desk does, from the one reading of its materials:
        Home, Trainings and Status then agree with the desk on what needs the person, what
        is still to write and what is waiting for Mark ready."""
        try:
            told = drafts.standing(self.engine, Path(item['path']), snapshot=snapshot)
        except (WorkspaceError, OSError):
            return   # what the list already says is kept
        if told is None:
            return
        counts = told['counts']
        # While the topics wait for approval, that is the one thing asked: nothing is the
        # person's to mark ready before it, the plan's own draft among them.
        topics = (told['next'] or {}).get('kind') == 'plan'
        item.update(standing=told, state=told['state'], sentence=told['sentence'],
                    ready=told['phase'] == 'ready',
                    # Still to make counted unapproved drafts too; these are told apart.
                    to_make=counts['to_write'], to_write=counts['to_write'],
                    to_review=0 if topics else counts['drafts'], attention=counts['attention'],
                    stages=drafts.stage_row(item.get('stages') or [], told))
        if told['state'] == 'needs-you' and not isinstance(item.get('waiting'), dict):
            item['waiting'] = {'artifact': None, 'label': None, 'question': None,
                               'recorded': False}
        elif told['state'] != 'needs-you':
            item['waiting'] = None

    # --- writes --------------------------------------------------------------------------

    def write(self, path: str, sent: dict):
        """Every POST the page answers. Once it has run, even when it failed partway, the
        next poll walks the workspace again instead of reusing the last walk, so the
        change shows at once in every open tab. A read sent as a POST changes nothing. A
        saved record is refused here, before any route, unless SAVED_ALLOWED names it."""
        # A phone through the network bridge sets nothing up here, and gives the brand
        # skill's repository only as a web address on another computer (GitHub issue #539,
        # the owner's ruling: refuse folders, allow addresses). It does not start a brand
        # skill install or upgrade either (GitHub issue #552). It is refused before anything
        # is read; a caller on this computer is answered as before.
        refused = caller.settings_refused(path, sent)
        if refused:
            raise desk.Refusal(HTTPStatus.FORBIDDEN, refused)
        self.saved_gate(path, sent)
        try:
            return self.apply(path, sent)
        finally:
            if sent.get('action') != 'read':
                polling.invalidate(self.engine)

    def apply(self, path: str, sent: dict):
        if path == '/api/research-decision':
            from runner import research_decision
            return desk.as_json(HTTPStatus.OK, research_decision.dispatch(self.engine, sent.get('path'), sent))

        if path == '/api/research-note':
            from studio_core import intake_drafts, research_notes
            try:
                if not isinstance(sent.get('path'), str): raise ValueError('Choose saved work for this note.')
                root = self.engine.driven(sent['path'])
                if root is None: raise ValueError('Choose saved work in this workspace.')
                values = {key:value for key,value in sent.items() if key not in ('path','id')}
                return desk.as_json(HTTPStatus.OK, research_notes.dispatch(home.data_root(), root, sent.get('id'), values))
            except intake_drafts.Conflict:
                raise desk.Refusal(HTTPStatus.CONFLICT, 'This queued note changed in another tab. Copy your text before reloading. Evidence is unchanged.') from None
            except ValueError as failure:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(failure)) from None

        if path == '/api/slide-text-draft':
            from studio_core import intake_drafts
            try:
                if not isinstance(sent.get('path'), str):
                    raise ValueError('Choose a saved project for these corrections.')
                root = self.engine.driven(sent['path'])
                if root is None: raise ValueError('Choose saved work in this workspace.')
                level = sent.get('level')
                if level is not None and (not isinstance(level, str) or len(level) > 80):
                    raise ValueError('Choose a level from this review.')
                scope = {'workspace': gitstate.workspace_identity(self.engine.workspace),
                         'project': str(root), 'level': level or None}
                values = {key: value for key, value in sent.items() if key not in ('path', 'level')}
                return desk.as_json(HTTPStatus.OK, intake_drafts.slide_review(home.data_root(), scope, values))
            except intake_drafts.Conflict as failure:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(failure)) from None
            except ValueError as failure:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(failure)) from None

        if path == '/api/intake-draft':
            from studio_core import intake_drafts
            try:
                value = intake_drafts.dispatch(home.data_root(),
                    gitstate.workspace_identity(self.engine.workspace), sent)
                return desk.as_json(HTTPStatus.OK, value)
            except intake_drafts.Conflict as error:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(error)) from None
            except ValueError as error:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(error)) from None
        if path in library_context.ROUTES:
            try:
                return desk.as_json(HTTPStatus.OK, library_shown(
                    library_context.answer(path, sent, 'training')))
            except ValueError as error:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(error)) from None
        if path == '/api/research-sources':
            from studio_core.research_sources import Sources
            # A phone through the network bridge may not read this computer's folders.
            refused = caller.folder_refused(sent)
            if refused:
                raise desk.Refusal(HTTPStatus.FORBIDDEN, refused)
            try:
                # With Training Studio's Keep in library for a file it captures.
                return desk.as_json(HTTPStatus.OK, library.research_sources(
                    Sources(self.engine.space().root / '.research-sources'), sent))
            except ValueError as error:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(error)) from None
        self.engine.seen()
        if path in (SETTINGS, SETTINGS_SOURCES):
            return desk.as_json(HTTPStatus.OK, self.settings(path, sent))
        if path == COPY:
            training = self.driving(desk.text(sent, 'path'))
            return desk.as_json(HTTPStatus.OK, self.typed(
                lambda: self.engine.copy_setup(training)))
        if path == MODELS:
            from runner import model_settings
            training = self.driving(desk.text(sent, 'path'))
            if not isinstance(sent.get('expected'), str):
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Send what the preview showed.')
            return desk.as_json(HTTPStatus.OK, self.typed(
                lambda: model_settings.save(self.engine, training, sent)))
        if path == '/api/drive':
            return desk.as_json(HTTPStatus.OK, self.drive(sent))
        if path == '/api/publish':
            return desk.as_json(HTTPStatus.OK, self.engine.publish(self.known(sent)))
        if path == '/api/adopt':
            return desk.as_json(HTTPStatus.OK, self.adopt(sent))
        if path == '/api/fetch':
            return desk.as_json(HTTPStatus.OK, self.engine.fetch())
        if path == '/api/companions':
            return desk.as_json(HTTPStatus.OK, {'upkeep': caller.shown(self.update())})
        if path == '/api/upgrade':
            version = desk.text(sent, 'version')
            return desk.as_json(HTTPStatus.OK, {'upkeep': caller.shown(self.keeper().upgrade(
                self.working(), version))})
        if path == '/api/restart':
            return desk.as_json(HTTPStatus.OK, {'upkeep': caller.shown(self.keeper().restart(
                self.working()))})
        if path == '/api/versions':
            return desk.as_json(HTTPStatus.OK, {'upkeep': caller.shown(self.keeper().dismiss(
                desk.text(sent, 'dismiss')))})
        if path == '/api/brand':
            try:
                return desk.as_json(HTTPStatus.OK,
                                    described(setup.save_brand(self.engine, sent)))
            except brand_source.Unreadable as refusal:
                # Git's own reason can name hosts and ports: kept from a phone (#539).
                raise desk.Refusal(HTTPStatus.BAD_REQUEST,
                                   caller.unread_said(str(refusal))) from None
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(refusal)) from None
        if path == '/api/research-site':
            # A site added on the start form for one training only: checked here, the one
            # check every studio uses, and saved nowhere. The shared list is changed in
            # Shared settings.
            return desk.as_json(HTTPStatus.OK, shaped(research_site, sent))
        if path == '/api/shared':
            if sent.get('seen') is not True:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Send {"seen": true} once the '
                                   'notice about the shared values has been read.')
            setup.notice_read()
            return desk.as_json(HTTPStatus.OK, described(setup.describe(self.engine)))
        if path == '/api/brand/install':
            commit = desk.text(sent, 'commit')
            return desk.as_json(HTTPStatus.OK, {'upkeep': caller.shown(
                self.keeper().install_brand(self.working(), commit))})
        if path == '/api/delete':
            title = desk.text(sent, 'title')
            return desk.as_json(HTTPStatus.OK, self.engine.delete(
                self.driving(desk.text(sent, 'path')), title))
        if path == '/api/setup/check':
            return desk.as_json(HTTPStatus.OK, shaped(setup.check, sent))
        if path == '/api/setup':
            return desk.as_json(HTTPStatus.OK, described(
                setup.apply(self.engine, shaped(setup.read, sent))))
        if path == '/api/trainings':
            # The source editor's draft, and the Document Library's revisions chosen beside it.
            reference, picks = sent.get('research_inputs'), sent.get('library')
            form = shaped(pipeline.check_form, {k: v for k, v in sent.items()
                                                if k not in ('research_inputs', 'library')},
                          self.engine.brands())
            # A malformed pick is the request's fault, refused before anything is read; one
            # well formed that cannot be used (removed, unknown) is the engine's 409.
            if picks is not None:
                try:
                    library_context.picks(picks)
                except LibraryError as refusal:
                    raise desk.Refusal(HTTPStatus.BAD_REQUEST, str(refusal)) from None
            return desk.as_json(HTTPStatus.OK, self.engine.start(form, research_inputs=reference,
                                                                 library=picks))
        if path == '/api/run':
            return desk.as_json(HTTPStatus.OK, self.act(sent))
        if path == '/api/answer':
            return desk.as_json(HTTPStatus.OK, self.answered(sent))
        if path == '/api/note':
            path = desk.text(sent, 'path')
            self.not_saved(path)
            self.run(path)
            return desk.as_json(HTTPStatus.OK, self.engine.note(
                path, desk.text(sent, 'text'), desk.text(sent, 'expected')))
        if path == DOCUMENTS:
            return desk.as_json(HTTPStatus.OK, self.supplied(sent))
        if path in (LIBRARY_ADD, LIBRARY_UPDATE, LIBRARY_UPLOAD):
            self.not_saved(desk.text(sent, 'path'))
        if path in (LIBRARY_ADD, LIBRARY_UPDATE):
            training = self.known(sent)
            if path == LIBRARY_ADD:
                return desk.as_json(HTTPStatus.OK, self.engine.library_add(training, sent.get('picks')))
            return desk.as_json(HTTPStatus.OK, self.engine.library_update(
                training, desk.text(sent, 'document')))
        if path == LIBRARY_UPLOAD:
            training = self.known(sent)
            return desk.as_json(HTTPStatus.OK, {**self.engine.view(training), 'library_kept':
                                                library.upload_again(self.engine, training,
                                                                     desk.text(sent, 'name'))})
        if path == LIBRARY_KEEP:
            root = self.on_desk(desk.text(sent, 'path'))
            self.typed(lambda: self.engine.library_keep(root, desk.text(sent, 'name')))
            return desk.as_json(HTTPStatus.OK, drafts.view(self.engine, root))
        if path == '/api/copies':
            return desk.as_json(HTTPStatus.OK, self.copied(sent))
        if path == '/api/share':
            return desk.as_json(HTTPStatus.OK, self.engine.share())
        if path == ASSET:
            return desk.as_json(HTTPStatus.OK, self.asset(sent))
        if path == f'{DRAFTS}/doc':
            # One explicit Google Doc of one version of one guide or brief.
            root = self.on_desk(desk.text(sent, 'path'))
            again, fresh = sent.get('again', False), sent.get('fresh', False)
            if not isinstance(again, bool) or not isinstance(fresh, bool):
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Say yes or no to making it anyway '
                                   'and to making a new Doc.')
            try:
                done = self.engine.deliver_doc(root, desk.text(sent, 'name'),
                                               desk.text(sent, 'seen'), again, fresh)
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **done})
        if path == f'{DRAFTS}/source':
            root = self.on_desk(desk.text(sent, 'path'))
            files = sent.get('files')
            if not isinstance(files, list) or not files:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Add at least one document first.')
            decoded = []
            for file in files:
                if not isinstance(file, dict):
                    raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give each document a name and content.')
                name, content = desk.text(file, 'name'), desk.text(file, 'content')
                try:
                    data = base64.b64decode(content, validate=True)
                except (binascii.Error, ValueError):
                    raise desk.Refusal(HTTPStatus.BAD_REQUEST,
                                       'That document did not arrive whole. Add it again.')
                decoded.append({'name': name, 'data': data})
            keep = kept(sent)
            self.typed(lambda: self.engine.add_source(root, decoded))
            # Kept in the Document Library too, when the person chose to: after the training
            # took them, and never in place of that.
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **(
                {'library_kept': [library.upload(file['name'], file['data']) for file in decoded]}
                if keep else {})})
        if path in (f'{DRAFTS}/finish', f'{DRAFTS}/apply', f'{DRAFTS}/skip'):
            root = self.on_desk(desk.text(sent, 'path'))
            name = desk.text(sent, 'name')
            try:
                if path.endswith('/finish'):
                    result = draft_finish.finish(self.engine, root, name,
                        desk.text(sent, 'tool'), sent.get('seen'), sent.get('level'))
                elif path.endswith('/apply'):
                    result = draft_finish.apply(self.engine, root, name,
                        desk.text(sent, 'job'), sent.get('items'), sent.get('seen'))
                else:
                    result = draft_finish.skip(self.engine, root, name,
                        desk.text(sent, 'job'), sent.get('items', sent.get('ids')))
            except (ValueError, WorkspaceError) as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal)) from None
            return desk.as_json(HTTPStatus.OK, result)
        if path == f'{DRAFTS}/migrate':
            from runner import desk_chat
            training = desk.text(sent, 'path')
            desk.registered(training)
            try:
                desk_chat.migrate(self.engine, training, desk.text(sent, 'expected'))
                return desk.as_json(HTTPStatus.OK, self.engine.view(training))
            except (WorkspaceError, ValueError, KeyError) as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal)) from None
        if path == f'{DRAFTS}/open':
            training = desk.text(sent, 'path')
            desk.registered(training)
            try:
                return desk.as_json(HTTPStatus.OK, self.engine.open_on_desk(training))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
        if path in (f'{DRAFTS}/slide-restore', f'{DRAFTS}/look-samples',
                    f'{DRAFTS}/look', f'{DRAFTS}/draw-here', f'{DRAFTS}/deck-brand', f'{DRAFTS}/deck-brand-copy'):
            root = self.on_desk(desk.text(sent, 'path'))
            level = desk.text(sent, 'level', False) or None
            if type(sent.get('redraw', False)) is not bool:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give redraw as true or false.')
            try:
                if path.endswith('/slide-restore'):
                    result = self.engine.slide_restore(root, level, desk.text(sent, 'slide'),
                        desk.text(sent, 'stamp'), desk.text(sent, 'seen'), redraw=sent.get('redraw', False))
                elif path.endswith('/look-samples'):
                    result = {'look': self.engine.look_samples(root, level)}
                elif path.endswith('/deck-brand-copy'):
                    result = self.engine.deck_rebrand_copy(root, level, desk.text(sent, 'skill'),
                                                           desk.text(sent, 'seen'))
                elif path.endswith('/deck-brand'):
                    result = self.engine.deck_rebrand(root, level, sent.get('brand'),
                                                      desk.text(sent, 'seen'))
                elif path.endswith('/draw-here'):
                    result = self.engine.draw_here(root, level, desk.text(sent, 'seen'))
                else:
                    result = self.engine.look_apply(root, level, desk.text(sent, 'choice'),
                                                    desk.text(sent, 'seen'), desk.text(sent, 'words', False))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **result})
        if path in (f'{DRAFTS}/deck-outline', f'{DRAFTS}/deck-outline-price'):
            root = self.on_desk(desk.text(sent, 'path'))
            try:
                result = self.engine.deck_outline(root, desk.text(sent, 'level', False) or None,
                    sent.get('slides'), desk.text(sent, 'seen'), price=path.endswith('-price'))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **result})
        if path == f'{DRAFTS}/slide-selection-settle':
            root = self.on_desk(desk.text(sent, 'path'))
            try:
                result = self.engine.slide_selection_settle(root, desk.text(sent, 'job'), desk.text(sent, 'action'))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, result)
        if path == f'{DRAFTS}/slide-selection':
            root = self.on_desk(desk.text(sent, 'path'))
            try:
                result = self.engine.slide_selection(root, desk.text(sent, 'level', False) or None,
                    desk.text(sent, 'slide'), desk.text(sent, 'field'), desk.text(sent, 'action'),
                    sent.get('start'), desk.text(sent, 'passage'), desk.text(sent, 'text', False),
                    desk.text(sent, 'seen'), desk.text(sent, 'instruction', False) or '')
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, result)
        if path in (f'{DRAFTS}/deck-note', f'{DRAFTS}/deck-stop'):
            root = self.on_desk(desk.text(sent, 'path'))
            level = desk.text(sent, 'level', False) or None
            try:
                result = self.engine.deck_note_stop(root, level) if path.endswith('/deck-stop') else self.engine.deck_note(
                    root, level, desk.text(sent, 'note'), desk.text(sent, 'seen'))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, result)
        if path == f'{DRAFTS}/finding':
            root = self.on_desk(desk.text(sent, 'path'))
            level = desk.text(sent, 'level', False) or None
            ids = sent.get('ids')
            if ids is None and isinstance(sent.get('finding'), str):
                ids = [sent['finding']]
            if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Choose the suggestions to change.')
            try:
                result = self.engine.deck_finding(root, level, desk.text(sent, 'seen'),
                                                  desk.text(sent, 'job'),
                                                  desk.text(sent, 'action'), ids)
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **result})
        if path in (f'{DRAFTS}/slide-words', f'{DRAFTS}/slide-speaker-notes'):
            root = self.on_desk(desk.text(sent, 'path'))
            level = desk.text(sent, 'level', False) or None
            try:
                if path.endswith('slide-words'):
                    result = self.engine.slide_words(root, level, desk.text(sent, 'slide'),
                        desk.text(sent, 'field'), desk.text(sent, 'text', False), desk.text(sent, 'seen'),
                        _redraw=sent.get('redraw') is True,
                        _finishing=sent.get('finishing'),
                        _source='finishing' if sent.get('finishing') else 'save')
                else:
                    result = self.engine.slide_speaker_notes(root, level, desk.text(sent, 'slide'),
                        desk.text(sent, 'text', False), desk.text(sent, 'seen'))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **result})
        if path == f'{DRAFTS}/slide-words-decide':
            root = self.on_desk(desk.text(sent, 'path'))
            try:
                result = self.engine.slide_words_decide(root, desk.text(sent, 'proposal'),
                    desk.text(sent, 'decision'), desk.text(sent, 'seen', False),
                    question=desk.text(sent, 'question', False), revision=desk.text(sent, 'revision', False),
                    response=desk.text(sent, 'response', False), redraw=sent.get('redraw') is True)
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, {**drafts.view(self.engine, root), **result})
        if path == f'{DRAFTS}/slide-note':
            root = self.on_desk(desk.text(sent, 'path'))
            level = desk.text(sent, 'level', False)
            try:
                self.engine.slide_note(root, level or None, desk.text(sent, 'slide'),
                                       desk.text(sent, 'note'), desk.text(sent, 'seen'))
            except WorkspaceError as refusal:
                raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))
            return desk.as_json(HTTPStatus.OK, drafts.view(self.engine, root))
        if path in DECIDED:
            return desk.as_json(HTTPStatus.OK, self.drafted(path, sent))
        if path in JOBS:
            root = self.known(sent)
            action = path.rsplit('/', 1)[-1]
            if action in ('stop', 'retry'):
                method = self.engine.stop_draft if action == 'stop' else self.engine.retry_draft
                reply = method(root, desk.text(sent, 'job'))
            else:
                note = desk.text(sent, 'note', False) or desk.text(sent, 'instruction', False)
                kind = ('write-whole' if action == 'write-whole' else 'layout' if action == 'layout' else 'selection' if action == 'selection' else 'revise-all' if action == 'revise'
                        else 'section' if note else 'write-again')
                reply = self.engine.draft_begin(root, kind, desk.text(sent, 'name'),
                    part=desk.text(sent, 'part', False), seen=sent.get('seen'), note=note,
                    action=desk.text(sent, 'action', False),
                    passage=desk.text(sent, 'passage', False) or desk.text(sent, 'text', False),
                    start=sent.get('start'))
            return desk.as_json(HTTPStatus.OK, reply)
        if path in TYPED:
            return desk.as_json(HTTPStatus.OK, self.part(path, sent))
        if path == '/api/outline-flow':
            from runner import outline_first
            return desk.as_json(HTTPStatus.OK, outline_first.adoption(self.engine,
                desk.text(sent, 'path'), desk.text(sent, 'expected')))
        if path == '/api/training-plan':
            from runner import training_plan
            return desk.as_json(HTTPStatus.OK, training_plan.decide(
                self.engine, desk.text(sent, 'path'), desk.text(sent, 'expected'),
                desk.text(sent, 'decision'), desk.text(sent, 'note', False), sent.get('levels'), sent.get('outline')))
        if path == '/api/outline':
            return desk.as_json(HTTPStatus.OK, self.outline(sent))
        if path == '/api/redesign':
            return desk.as_json(HTTPStatus.OK, self.redesign(sent))
        return super().write(path, sent)

    def update(self) -> dict:
        """Bring the companion skills that are missing or older, unless a training here is
        working: a step in hand keeps using the skill it started with."""
        return self.keeper().update(self.working())

    def keeper(self):
        """What looks after the skills here, or a refusal where nothing does."""
        keep = getattr(self.engine, 'upkeep', None)
        if keep is None:
            raise desk.Refusal(HTTPStatus.CONFLICT, 'This runner does not look after the '
                               'skills on this computer. Run the installer to update them.')
        return keep

    def working(self) -> bool:
        """Whether any training on this computer is working now."""
        return any((self.engine.brief(root) or {}).get('state') == 'working'
                   for root in self.engine.trainings())

    def known(self, sent: dict) -> str:
        """The training a change names, once this computer knows it and a run drives it."""
        path = desk.text(sent, 'path')
        self.run(path)
        return path

    def settings(self, path: str, sent: dict) -> dict:
        """Change settings: a source draft of what research reads now, or what a change of
        the form does (`preview`: true), or its save, checked against `expected`."""
        training = self.driving(desk.text(sent, 'path'))
        if path == SETTINGS_SOURCES:
            return self.typed(lambda: self.engine.settings_sources(training))
        if not isinstance(sent.get('preview', False), bool) or not isinstance(
                sent.get('confirmed', False), bool) or not isinstance(
                sent.get('research_again', False), bool):
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Send preview, confirmed and '
                               'research_again as true or false.')
        if not isinstance(sent.get('expected'), str):
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Send the revision the form was read at.')
        return self.typed(lambda: self.engine.change_settings(
            training, sent, preview=sent.get('preview', False)))

    def drive(self, sent: dict) -> dict:
        """Take a training, which takes over one someone else drives, or hand it over."""
        action = desk.text(sent, 'action')
        if action not in engines.DRIVING:
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'A training can be asked to: '
                               + ', '.join(engines.DRIVING) + '.')
        return self.engine.drive(self.known(sent), action)

    def adopt(self, sent: dict) -> dict:
        """Bring a training this computer knows, started in a conversation, into the
        workspace. The copy is the one to work on; the folder it came from is left as it
        was."""
        path = desk.text(sent, 'path')
        # A phone is refused before anything about the folder is read or compared (#539).
        refused = caller.bring_refused(path)
        if refused:
            raise desk.Refusal(HTTPStatus.FORBIDDEN, refused)
        desk.registered(path)
        return self.engine.bring(path)

    def outline(self, sent: dict) -> dict:
        """Record what the person decided about what a deck says: approve it, or say
        what should change. It is theirs alone to decide, and decided here."""
        self.not_saved(desk.text(sent, 'path'))
        if not (self.run(desk.text(sent, 'path')).get('outline') or {}).get('content_first'):
            self.not_on_desk(desk.text(sent, 'path'))
        path, decision = desk.text(sent, 'path'), desk.text(sent, 'decision')
        level, note = desk.text(sent, 'level', False), desk.text(sent, 'note', False)
        if decision not in engines.DECIDING:
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'What a deck says can be decided '
                               'as: ' + ', '.join(engines.DECIDING) + '.')
        if decision == 'revise' and not (note or '').strip():
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Say what should change.')
        self.run(path)
        from studio_core import intake_drafts
        scope = {'workspace': gitstate.workspace_identity(self.engine.workspace),
                 'project': str(self.engine.driven(path)), 'level': level or None}
        try:
            with intake_drafts.slide_decision(home.data_root(), scope, sent):
                return self.engine.outline(path, level or None, decision, note,
                                           desk.text(sent, 'seen', False),
                                           desk.text(sent, 'design', False), sent.get('edited'))
        except intake_drafts.Conflict as failure:
            raise desk.Refusal(HTTPStatus.CONFLICT, str(failure)) from None

    def deck_draft(self, sent: dict) -> dict:
        """Draw a deck's wireframe draft, and give the page the address its frame opens it
        at: with a ticket for that one page, since a frame cannot send the key. It is read
        with the key, as a picture is: drawing it changes nothing of the training."""
        path, level = sent['path'], sent.get('level')
        desk.registered(path)
        root = self.engine.driven(path)
        if root is None:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'No run is driving this training.')
        page = shaped(self.engine.deck_draft, path, level or None)
        ticket = self.ticket('/api/deck-draft', (str(root), str(page)))
        return {'src': '/api/deck-draft?' + urlencode({'ticket': ticket})}

    def read_framed(self, path: str, scope) -> tuple:
        """A deck's wireframe draft, for its frame: only a page the runner drew in that
        deck's own work folder, sandboxed by its own policy."""
        root, page = scope
        try:
            return desk.framed_html(self.engine.draft_page(root, page))
        except OSError:
            raise desk.Refusal(HTTPStatus.NOT_FOUND, 'That draft is not here any more. Show '
                                                     'it again from the page.')

    def redesign(self, sent: dict) -> dict:
        """Draw a deck that was drawn without a design again from one, as the person asked,
        after they said yes in the page's confirmation. It is theirs alone to ask for."""
        path, level = desk.text(sent, 'path'), desk.text(sent, 'level', False)
        self.run(path)
        try:
            return self.engine.redesign(path, level or None)
        except WorkspaceError as refusal:
            raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))

    def asset(self, sent: dict) -> dict:
        """A picture the person supplies for their deck: it is theirs alone to give."""
        path, asset = desk.text(sent, 'path'), desk.text(sent, 'asset')
        alt, source = desk.text(sent, 'alt'), desk.text(sent, 'source')
        level = desk.text(sent, 'level', False)
        restrictions = desk.text(sent, 'restrictions', False)
        content = sent.get('content')
        if not isinstance(content, str) or not content:
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give the picture as text.')
        if not alt.strip() or not source.strip():
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Say what the picture shows and where '
                               'it came from.')
        try:
            data = base64.b64decode(content, validate=True)
        except (binascii.Error, ValueError):
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'That picture did not arrive whole. '
                               'Add it again.')
        self.run(path)
        try:
            return self.engine.supply_asset(path, level or None, asset, data, alt, source,
                                            restrictions or None)
        except WorkspaceError as refusal:
            raise desk.Refusal(HTTPStatus.CONFLICT, str(refusal))

    def act(self, sent: dict) -> dict:
        path, action = desk.text(sent, 'path'), desk.text(sent, 'action')
        if action not in engines.ACTIONS:
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'A run can be asked to: '
                               + ', '.join(engines.ACTIONS) + '.')
        self.not_saved(path)
        self.run(path)
        return self.engine.act(path, action)

    def answered(self, sent: dict) -> dict:
        path, ident = desk.text(sent, 'path'), desk.text(sent, 'id')
        answer = desk.text(sent, 'answer')
        if not answer.strip():
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Write an answer first.')
        self.not_saved(path)
        self.run(path)
        return self.engine.answer(path, ident, answer)

    def supplied(self, sent: dict) -> dict:
        """Add one of the person's documents, remove one, or hear that they are all added."""
        path, action = desk.text(sent, 'path'), desk.text(sent, 'action')
        if action not in engines.SUPPLYING:
            raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'A document can be: '
                               + ', '.join(engines.SUPPLYING) + '.')
        name, data = desk.text(sent, 'name', action not in ('done', 'update')), None
        if action == 'add':
            content = sent.get('content')
            if not isinstance(content, str) or not content:
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Give content as text.')
            try:
                data = base64.b64decode(content, validate=True)
            except (binascii.Error, ValueError):
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'That document did not arrive '
                                   'whole. Add it again.')
        keep = kept(sent) if action == 'add' else False
        self.not_saved(path)
        self.run(path)
        found = self.engine.supply(path, action, name, data, **({'impact': sent.get('impact')} if sent.get('impact') is not None else {}))
        # Kept in the Document Library too, when the person chose to, once the training took it.
        return {**found, 'library_kept': library.upload(name, data)} if keep else found

    def copied(self, sent: dict) -> dict:
        path = desk.text(sent, 'path')
        self.not_saved(path)
        self.run(path)
        if 'pull' in sent:
            artifact = desk.text(sent, 'pull')
            desk.artifact_of(path, artifact)
            choose = sent.get('choose')
            if choose not in (None, 'ours', 'theirs'):
                raise desk.Refusal(HTTPStatus.BAD_REQUEST, 'Choose the Doc’s version or this version.')
            return self.engine.pull_copy(path, artifact, choose)
        action = sent.get('action')
        if action == 'check':
            return self.engine.check_copies(path)
        if action == 'remake':
            artifact = desk.text(sent, 'artifact')
            desk.artifact_of(path, artifact)
            return self.engine.remake_copy(path, artifact)
        if action is not None:
            raise desk.Refusal(HTTPStatus.BAD_REQUEST,
                               'Ask to check the copies, make a Doc again, or make them '
                               'again.')
        return self.engine.copies_again(path)


modules.bind(globals(), _shared, methods={'RunnerPage': _shared.METHODS['RunnerPage']})


class Studio(desk.Desk):
    """The runner's server: the desk's, with a page that also answers for the runner."""


modules.bind(globals(), _shared, methods={'Studio': _shared.METHODS['Studio']})
