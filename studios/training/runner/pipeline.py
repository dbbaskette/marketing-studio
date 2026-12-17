"""The pipelines the runner walks: a training from the form to its index, and research.

What a caller needs to know
---------------------------
    form = pipeline.check_form(sent, brands)     # what the page's form may say
    root = pipeline.create(space, form)          # a training, through the core's own init
    found = pipeline.survey(root, run, ...)      # where it is, worked out from its files
    found.next                                   # the one thing to do now
    work = pipeline.work(root, found, step, ...) # what a worker is told and given
    pipeline.keep_draft(root, step, handed, ...) # save a checked draft through the core
    found.decks[level]                           # where one level's deck stands

- TRAINING and RESEARCH are the pipelines as data: each step is code the runner runs, a
  job for an agent, or something a person decides. `steps(levels, ...)` lays a training's
  out in order. Intake and research are done once. Every level's blueprint is drafted
  before the first is put to the person. Everything after that is done for one level at a
  time, lowest first: the guide, the brief, the slide deck, each practice scenario, each
  Yoodli scenario. The index is written last, once.
- `survey` remembers nothing. It reads the core's record, the requests a person made, the
  research record and the training's files, and says which steps are done. The next step
  is the first that is not. `run` is the training's run record, which holds what the files
  cannot say: which research run the approved plan was handed to, which questions a
  person's request has researched again, how each try at a step went, which scenario files
  the runner drafted, which copies it has tried to make, whether the person has said
  their documents are all added, and what was decided about what each deck says. `copies`
  is what `copies.wanted` returned, `supplied` what `documents.listed` returned, and
  `deck` what the engine saw of this computer; all three are read, never called, here.
- A stage the person left out, or that could not be made, has no steps. Something made
  from a version of its inputs that has since changed is made again, and comes back to
  its gate: a blueprint, a guide, a brief or a Yoodli scenario. Nothing is ever accepted
  as it is here. On the desk it is held instead (`drafts.held`): its steps are left out
  until the person updates it or keeps it as it is, and an update made is closed in the
  run passed in, which the caller stores. On the desk the index is not due until every
  material is Ready (`drafts.ready`), and a copy is made only of what is Ready or was sent
  to its copies (`drafts.copied`).
- A practice scenario is drafted only when the blueprint's practice plan names it and it
  has no file. A file the person wrote is taken in as it is. Only a request from them has
  a worker lay it out, in their own words.
- A deck has steps of its own, in DECK_STEPS: the handoff, the brand, what the deck says
  and the runner's own gate for that, the start, the sections drawn side by side, the
  whole deck, the review, drawing again what the review found, the deck saved through the
  core, and the core's gate 6. `Deck` says which are done. What a deck says is kept in its
  own folder, `deck/`, with what its gate shows; the person's decision about it is in the
  run record. Everything a deck is built with stays on this computer under `work/deck/`,
  which the workspace never shares, with `state.json` there saying what was built from
  what. A deck that is saved and current has nothing left to do before its gate, wherever
  it was built, unless the person asked for it to be drawn again from a design: then it is
  made again, and what it was is kept under `deck/history/` and in the run record.
- `begun` says whether any deck of a training has begun, which a computer whose slides
  tool lacks what a new deck needs does not hold up.
- A section is drawn again only for a major or critical finding about how it is drawn,
  and at most `deck.REPAIRS` times. A finding about what a slide says is kept for the
  person, at gate 6, where asking for changes leads back to what the deck says.
- On the desk a deck checks and fixes itself instead, each once: what it says is checked
  and corrected by a second job of `deck-outline` before anyone is shown it (`Deck.checking`);
  after the first review every slide with a finding about how it is drawn is drawn again,
  and the words the review faulted are corrected by a second job of `deck-review`
  (`Deck.rewording`), then the review looks again. What is left is kept as notes, and only
  a question a finding asks the person makes the deck wait.
- On a computer that cannot make a deck, or for a training with no brand chosen, the deck
  has one step, last: the training stops with `next.kind` `'deck'` when the deck is all
  that is left, `Survey.missing` says why, and the index is written once the deck is
  approved in a conversation, or left out.
- A training is made in `page` approval mode, so nothing here can approve a draft. The
  two exceptions are the person's own choices, typed into the form: intake, which the core
  lets anyone record, and leaving the deck out when the form says no deck.
- Sentences a person will read never say "artifact", "stale" or "lineage".
"""
from __future__ import annotations

import json
from studio_core import brand_guidance, deck_direction, deck_flow, review_policy, research_contract
from studio_core import research_sites
import re
import shutil
from dataclasses import dataclass, field, replace
from pathlib import Path

import runner  # noqa: F401  puts the core on the import path
import checks
import home
import sync_guidance
import workspace
from workspace import WorkspaceError

from runner import briefs, deck, drafts, gitstate, settings, practice_intent
from runner import slides as slides_tool

ATTEMPTS = 3            # tries at one step: the first, and two more with the reason added
QUESTIONS = 3           # questions the workers on one step may put to the person
PLAN = workspace.SHARED['research-plan'][0]
REPORT = workspace.SHARED['research'][0]
INDEX = 'README.md'
# Written on a computer when its person says their documents are all added. Like the
# documents it sits beside, it is never shared, so each computer is told for itself.
ADDED = 'sources/.all-added'
MADE = ('draft', 'stale', 'approved')
CURRENT = ('draft', 'approved')     # made from what its inputs are now
UNRESOLVED = ('insufficient', 'unavailable')
SCOPE = 'public-web'
SCOPES = ('public-web', 'supplied-only', 'both')
SOURCES = {'public-web': 'Public web', 'supplied-only': 'Your documents only',
           'both': 'The public web and your documents'}
# Where research may look when nothing says otherwise: the public web, as before the choice.
WEB_ONLY = {'documents': False, 'sites': [], 'web': True}
SITES_LINE = 'Sites: '      # in intake.md, under Source scope: the sites research keeps to
NO_DECK = 'No deck was chosen when this training was started.'
NOT_CHOSEN = 'Not selected in the new training form.'   # a material the start left out
DECK_LEFT = ('Everything but the slide deck is made. A deck cannot be made on this computer '
             'yet: {why} Put that right and check this computer again, or leave the deck out.')
DECK_AGAIN = ('Everything but the slide deck is settled. The deck is not approved as it '
              'stands, and one cannot be made on this computer yet: {why} Put that right '
              'and check this computer again, or leave the deck out.')
MISSING_ANSWERS = ('The answers this training was started from are missing, so it cannot go '
                   'on. Start a new training in its place, or delete this one.')
NOT_LOOKED = 'Nobody has looked at what this computer has for making one.'
NO_BRAND = ('No brand was chosen for the deck when this training was started, and a deck is '
            'always made with one.')
# Where a deck's files are, from its training's folder or its level's.
HANDOFF = 'deck-handoff.md'
OUTLINE = 'deck/outline.json'       # what the deck says
DESIGN = 'deck/design.json'         # how each slide is drawn, as proposed with what it says
DESIGNS = 'deck'                    # where the slides tool keeps its record of the design
APPROVED_DESIGN = Path('given') / 'design.json'   # in a start: the plan the tool approved
ASSETS = 'deck/.harness-slides/assets.json'   # the tool's record of the deck's pictures and icons
SUPPLIED = ('supplied', 'screenshot', 'chart')   # the assets a person gives, on the page
# A chart nobody supplied a picture of is drawn by its section's composer, as a chart, from
# the numbers the deck already has. The deck never waits for one.
COMPOSED = ('chart',)
# The pictures a person said their deck goes without, {asset ID: its `ref`}. Each slide is
# drawn without its picture, and the deck stops waiting for it.
WITHOUT = 'deck/without.json'
JUDGED = 'design'   # a start whose deck the slides tool reviews against its approved design
SHOWS = 'deck/review.json'          # what its gate shows of the deck that was saved
HISTORY = 'deck/history'            # what a deck was, kept when it is drawn again from a design
WORK = 'work/deck'                  # what it is built with: never shared
TOOL_OUTLINE = 'tool-outline.json'  # in a start: the outline as the slides tool started from it
SHEET = 'sheet.png'                 # beside a deck's look samples: every look on one sheet
DRAFTS = 'drafts'                   # in a deck's work folder: its wireframe draft pages
DRAFT_LIMIT = 4_000_000             # bytes of a draft page the page is ever shown
OLDER_BRAND = ('This brand skill is too old to offer looks to choose from, so the deck is '
               "drawn in the brand's default direction, or in the slides tool's own where the "
               'brand gives none.')
THROUGH_DRIVE = ('The looks were rendered through Google Drive, the way this computer renders '
                 'every preview: it has no local renderer.')
NO_COMMENT = 'Picked {name} on the page, with no comment.'
NO_ENTRY = ("This brand skill is not the entry to slide building yet, so the deck's workers "
            "read the installed slides tool's own guidance.")
BRAND_WORKER = deck_flow.BRAND_WORKER   # what the brand asks be handed to every composer
BRAND_DESIGN = deck_flow.BRAND_OWN[0]    # the brand's DESIGN.md, for a brand that gives none
AUTOMATIC_LOOK = "Automatic draft: the brand's default look, {name}, was used."
DEFAULT_LOOK = 'default'   # a choice on the page: carry on in the brand's default look
AGAIN_LOOK = 'again'       # a choice on the page: draw the looks again
BUILT = f'{WORK}/state.json'        # what this computer has built, and from what
SHOTS = f'{WORK}/preview'           # the pictures of the last preview of the whole deck
DRAWN = f'{WORK}/sections'          # the pictures of each section's last preview
ABOUT = 'about.json'                # beside pictures: which deck they are of
SEES = ('Your review of what {it} says', 'Waiting for your review of what {it} says')
SECTION = re.compile(r'^section-[1-9]\d{0,2}$')
# What of the slides tool's own guidance each worker of a deck is handed, by the names
# `slides.reading()` gives. A composer also gets the example of each relation it draws.
# The same for every studio: studio_core.deck_flow says what each worker of a deck reads.
DRAFTING = deck_flow.OUTLINE_READING
DESIGNING = deck_flow.DESIGN_READING    # the outline's writer, when it proposes a design too
COMPOSING = deck_flow.COMPOSER_READING
# What a deck's reviewer reads beside "the review": the slides tool's review guidance and the
# brand's review checklist, each when the deck's reading has it.
REVIEW_READING = ('review guidance', brand_guidance.REVIEW_CHECKLIST)
OUTLINE_CHECKED = (
    'The slides tool checked its shape and its own limits.',
    'Every content slide names the objectives it serves, and every objective is served by '
    'some slide.',
    'No slide shows more words than the budget, counting its title, its points, its caveat '
    'and its source together.',
    'The cover carries a title and one subtitle line, and no more.',
    "Nothing the blueprint lists under its open gaps is on a slide in the blueprint's own "
    'words.')
DESIGN_CHECKED = ('The slides tool took the design: every slide has a claim, a visual with '
                  'its purpose, an alternative it was weighed against and a decision about '
                  'its asset, and its copy keeps the wording it must.')
UNCHANGED = ('The design is the same as the one you asked to change, so the slides tool still '
             'waits for those changes. Ask for them again.')
RETURNED = ('This comes back to you because the slides were drawn and reviewed against the '
            'design you approved, and the review found what only a change here can put right: '
            'what a slide says, or the visual concept it was approved with. Ask for changes '
            'and say what should change, or approve it as it stands to have the deck drawn on, '
            'with these listed when it comes to you.')
IN_OTHER_WORDS = ('The blueprint lists open gaps. Whether a slide teaches one of them in '
                  'other words is for you to read.')
DECLARED = ('Coverage is declared: each section says in a comment what it teaches, and the '
            'check reads only those comments. Whether the prose teaches it is for you to '
            'read.')
PROVISIONAL = ("Yoodli's limits are provisional: they come from its public help pages and "
               'have not all been confirmed in its live builder.')
LIMITS = {'title': 120, 'topic': 2000, 'audience': 2000, 'purpose': 500, 'time_limit': 200}
BRAND = 200             # characters in a brand's name or a variant's
HEADINGS = ('Topic', 'Levels', 'Brief', 'Audience', 'Purpose', 'Source scope', 'Time limit')
GATE = ('Your review of {it}', 'Waiting for your review of {it}')
COPIES = ('Make the copies of {it}', 'Making the copies of {it}')

SYNTHESIS = ('Investigate the sources and write the report, then check it independently',
             'Investigating the sources and checking the research')

# The training pipeline: stage, step, kind, and what the step does in the words a list
# shows and the words a sentence uses. {it} is what the step is about.
TRAINING = (
    ('intake', 'intake', 'code', 'Record your answers', 'Recording your answers'),
    ('research-plan', 'documents', 'gate', 'Add your documents',
     'Waiting for your documents'),
    ('research-plan', 'research-plan', 'agent', 'Draft {it}', 'Drafting {it}'),
    ('research-plan', 'gate:research-plan', 'gate', *GATE),
    ('research', 'research-start', 'code', 'Hand the approved questions to research',
     'Handing the approved questions to research'),
    ('research', 'research', 'agent', 'Research each question', 'Researching the questions'),
    # A run with the research contract does the research as one authored report and one
    # independent check of it, not as a question at a time: `steps` says so in its place.
    ('research', 'research-report', 'code', 'Write {it}', 'Writing {it}'),
    ('research', 'gate:research', 'gate', *GATE),
    ('blueprint', 'blueprint', 'agent', 'Draft {it}', 'Drafting {it}'),
    ('blueprint', 'gate:blueprint', 'gate', *GATE),
    ('document', 'document', 'agent', 'Write {it}', 'Writing {it}'),
    ('document', 'gate:document', 'gate', *GATE),
    ('document', 'copies:document', 'code', *COPIES),
    ('brief', 'brief', 'agent', 'Write {it}', 'Writing {it}'),
    ('brief', 'gate:brief', 'gate', *GATE),
    ('brief', 'copies:brief', 'code', *COPIES),
    ('deck', 'deck-handoff', 'code', 'Write the handoff for {it}',
     'Writing the handoff for {it}'),
    ('deck', 'deck-brand', 'code', 'Export the brand for {it}', 'Exporting the brand for {it}'),
    ('deck', 'deck-outline', 'agent', 'Write what {it} says', 'Writing what {it} says'),
    ('deck', 'gate:deck-outline', 'gate', *SEES),
    ('deck', 'deck-look', 'code', "Draw {it} in each of the brand's looks",
     "Drawing {it} in each of the brand's looks"),
    ('deck', 'gate:deck-look', 'gate', 'Your choice of a look for {it}',
     'Waiting for your choice of a look for {it}'),
    ('deck', 'deck-start', 'code', 'Split {it} into sections', 'Splitting {it} into sections'),
    ('deck', 'deck-sections', 'agent', 'Draw the sections of {it}',
     'Drawing the sections of {it}'),
    ('deck', 'deck-whole', 'code', 'Put {it} together and render it',
     'Putting {it} together and rendering it'),
    ('deck', 'deck-review', 'agent', 'Review {it}, slide by slide',
     'Reviewing {it}, slide by slide'),
    ('deck', 'deck-repair', 'agent', 'Draw again what the review of {it} found',
     'Drawing again what the review of {it} found'),
    ('deck', 'deck-save', 'code', 'Keep {it}, with the audit of its brand',
     'Keeping {it}, with the audit of its brand'),
    ('deck', 'gate:deck', 'gate', *GATE),
    ('scenario', 'scenario', 'agent', 'Draft {it}', 'Drafting {it}'),
    ('scenario', 'gate:scenario', 'gate', *GATE),
    ('yoodli', 'yoodli', 'agent', 'Lay out {it}', 'Laying out {it}'),
    ('yoodli', 'gate:yoodli', 'gate', *GATE),
    ('yoodli', 'copies:yoodli', 'code', *COPIES),
    # The one step a deck has on a computer that cannot make one.
    ('deck', 'deck', 'gate', 'The slide deck, made in a conversation or left out',
     'Finishing everything but the slide deck'),
    ('package', 'package', 'code', 'Write the index', 'Writing the index'),
)
# How the rows are laid out: once for the training, once for each level, and within a level
# once for each practice scenario.
# What the desk says while what a deck says checks itself, and while the one automatic pass
# of fixes after its review is drawn.
CHECK_DUE, CHECKED_TEXT, CHECK_LEFT = 'due', 'done', 'left'
FIX_DUE, FIX_DONE, FIX_LEFT = 'due', 'done', 'left'
UNCHECKED = ('The check of this slide text did not finish, so it is shown as it was written. '
             'Read it with that in mind.')
CHECKING = ('Check the slide text of {it} and correct it',
            'Checking the slide text of {it}')
FIXING = ('Fix what the review of {it} found', 'Fixing what the review of {it} found')
RECHECKING = ('Check the fixes to {it}', 'Checking the fixes to {it}')
EACH_LEVEL = ('document', 'brief', 'deck', 'scenario', 'yoodli')
EACH_SCENARIO = ('scenario', 'yoodli')
LAST = ('deck', 'package')
DECK_STEPS = tuple(row[1] for row in TRAINING if row[0] == 'deck' and row[1] != 'deck')
SIDE_BY_SIDE = ('deck-sections', 'deck-repair')     # one worker for each section
STAGES = tuple(stage for stage in workspace.SKIPPABLE if stage not in workspace.OPTIONAL)
MATERIALS = ('document', 'brief', 'scenario')
# A scenario the person wrote: taken in as it is, and laid out only when they ask.
OWN = ('Take in {it}, as you wrote it', 'Taking in {it}, as you wrote it')
LAID = ('Lay out {it}, in your own words', 'Laying out {it}, in your own words')
# The research pipeline: the steps above that make it up, and what each one runs.
RESEARCH = (
    ('research-start', 'harness-research plan, with the approved plan'),
    ('research', 'one worker for each question, and harness-research record for each '
                 'finding, one at a time'),
    ('research-report', 'harness-research status, then the report saved through the core'),
)
RESEARCHED = ('research-plan', *(name for name, _ in RESEARCH))
ARTIFACTS = {'research-plan': 'research-plan', 'gate:research-plan': 'research-plan',
             'research-report': 'research', 'gate:research': 'research',
             'blueprint': 'blueprint', 'gate:blueprint': 'blueprint',
             'document': 'document', 'gate:document': 'document',
             'copies:document': 'document', 'brief': 'brief', 'gate:brief': 'brief',
             'copies:brief': 'brief', 'scenario': 'scenario', 'gate:scenario': 'scenario',
             'yoodli': 'yoodli', 'gate:yoodli': 'yoodli', 'copies:yoodli': 'yoodli',
             **{step: 'deck' for step in DECK_STEPS}}
# What each check looks at, for the review a gate shows. Keyed by the kind of file and the
# last part of the check's name.
CHECKED = {
    ('research-plan', 'items'): 'The questions are in the form research takes, each with '
                                'an ID of its own.',
    ('blueprint', 'structure'): 'The headings, the IDs and the practice plan are in the '
                                'shape a blueprint needs.',
    ('blueprint', 'objectives'): 'Every objective is in a module and has an assessment '
                                 'entry.',
    ('blueprint', 'key-points'): 'Every key point cites a finding, is your own statement or is '
                                 'marked unsupported, '
                                 'and every module has an example.',
    ('blueprint', 'citations'): 'Every finding cited exists and has the verdict its use '
                                'needs.',
    ('document', 'coverage'): 'Every objective and every supported key point is named in a '
                              'coverage comment, and no unsupported one is.',
    ('brief', 'sections'): 'The title and the eight numbered sections are there, in order, '
                           'and none is empty.',
    ('brief', 'findings'): 'Each evidence section names findings that exist and have the '
                           'verdict it needs.',
    ('scenario', 'sections'): 'The title, the sections a scenario needs, the list of '
                              'success criteria and the mode.',
    ('yoodli', 'fields'): 'Every field Yoodli needs is there, with a type, personas and '
                          'goals that fit.',
    ('yoodli', 'limits'): "Each field is within Yoodli's limit and states its real length.",
    ('yoodli', 'mapping'): 'Every success criterion is carried by a goal, and every '
                           'objective a goal names is in the blueprint.',
}


@dataclass(frozen=True)
class Step:
    """One step of a training."""
    id: str
    kind: str                     # 'code', 'agent' or 'gate'
    label: str                    # what it does: "Draft the research plan"
    doing: str                    # the same as it happens: "Drafting the research plan"
    stage: str                    # the core's stage it belongs to
    artifact: str | None = None   # what it makes or puts to the person, by the core's name


@dataclass(frozen=True)
class Next:
    """The one thing to do now."""
    kind: str                         # 'agent', 'code', 'gate', 'wait', 'documents', 'deck',
    #                                   'outline', 'done' or 'stuck'
    step: Step | None = None
    request: dict | None = None       # what the person asked for, when the step answers it
    questions: tuple[str, ...] = ()   # research: the questions to work on now. A deck: the
    #                                   sections to draw now
    why: str = ''                     # 'stuck': what is wrong, in a sentence


@dataclass(frozen=True)
class Research:
    """Where the research stands, read from its record."""
    handed: bool                  # harness-research holds the approved plan
    run: str | None               # the research run findings are recorded in
    questions: dict               # question ID to the question, in the plan's order
    queries: dict                 # question ID to its public search words, or None
    verdicts: dict                # question ID to its verdict, or 'pending'
    todo: tuple[str, ...]         # the questions to work on now
    saved: bool                   # the report on disk is the one the core recorded

    @property
    def unread(self) -> list[str]:
        return [ident for ident, verdict in self.verdicts.items() if verdict == 'pending']

    @property
    def unresolved(self) -> list[str]:
        return [ident for ident, verdict in self.verdicts.items() if verdict in UNRESOLVED]


@dataclass(frozen=True)
class Deck:
    """Where one level's deck stands, read from its files and the run record."""
    level: str | None
    name: str                     # the core's name for it: deck, or deck@301
    done: frozenset               # which of DECK_STEPS are done
    kept: dict                    # the run record's part: its outline, and what was decided
    built: dict                   # what this computer has built of it, and from what
    outline: dict | None          # what it says, as it lies in its folder
    waiting: bool = False         # what it says is put to the person, who has not decided
    todo: tuple[str, ...] = ()    # the sections still to draw
    again: tuple[str, ...] = ()   # the sections a review sent back, still to draw again
    rounds: tuple = ()            # each whole deck built from this start, with its review
    checking: bool = False        # what it says is written, and its own check is still due
    rewording: bool = False       # its review is kept, and the words it faulted are still to fix

    @property
    def start(self) -> dict:
        return self.built.get('start') or {}

    @property
    def designed(self) -> bool | None:
        """Whether what this deck says is written with its design: chosen when it is first
        written, and kept. None until then."""
        drafted = self.kept.get('outline')
        return None if not drafted else bool(drafted.get('design'))

    @property
    def last(self) -> dict | None:
        return self.rounds[-1] if self.rounds else None


@dataclass(frozen=True)
class Survey:
    """Where a training is, worked out from its files."""
    session: dict
    state: dict                   # every file's status, as the core computes it
    steps: tuple[Step, ...]
    done: frozenset
    next: Next
    research: Research
    asked: dict                   # open requests, by what each is about
    practice: dict = field(default_factory=dict)   # each level's scenarios, by ID
    own: frozenset = frozenset()  # the scenarios a person wrote, by the core's name
    copies: tuple = ()            # every copy the training asks for, as `copies.wanted` gave
    scope: str = SCOPE            # where its research may look
    decks: dict = field(default_factory=dict)      # each level's deck, when one is made here
    missing: tuple[str, ...] = ()   # why a deck that is wanted cannot be made here
    # Where its research may look, as the run pinned it: {'documents', 'sites', 'web'}.
    research_from: dict = field(default_factory=lambda: dict(WEB_ONLY))
    # On the desk, the Yoodli layouts not written yet that wait for their brief's copy
    # (`handoff_waits`).
    waits: frozenset = frozenset()
    production: dict | None = None


# --- the form ----------------------------------------------------------------------------

def _words(sent: dict, name: str, needed: bool) -> str | None:
    value = sent.get(name)
    if value is None or (isinstance(value, str) and not value.strip()):
        if needed:
            raise WorkspaceError(f'A training needs {_a(name)}.')
        return None
    if not isinstance(value, str) or len(value) > LIMITS[name]:
        raise WorkspaceError(f'Give the {name.replace("_", " ")} as text of at most '
                             f'{LIMITS[name]:,} characters.')
    return value.strip()


def _a(name: str) -> str:
    return ('an ' if name[0] in 'aeiou' else 'a ') + name.replace('_', ' ')


def _listed(sent: dict, name: str) -> list[str]:
    value = sent.get(name)
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise WorkspaceError(f'Give {name} as a list.')
    return value


def _brand(sent: dict, brands, wanted: bool) -> str | None:
    """The brand and variant chosen for the deck, as the training's settings keep them.
    `brands` is what the brand skill on this computer has, or None when there is none."""
    chosen = sent.get('brand')
    if chosen is None:
        if wanted and brands:
            raise WorkspaceError('Choose a brand for the deck, or choose no deck. A deck is '
                                 'always made with a brand.')
        return None
    names = [chosen.get('brand'), chosen.get('variant') or ''] \
        if isinstance(chosen, dict) else []
    if not names or not names[0] or not all(
            isinstance(name, str) and len(name) <= BRAND and '/' not in name
            and name == name.strip() for name in names):
        raise WorkspaceError('Give the brand as its name and its variant, both from the '
                             'choices offered.')
    known = {entry.get('brand'): entry.get('variants') or () for entry in brands or ()}
    if brands is not None and (names[0] not in known or names[1] not in (
            known[names[0]] or ('',))):
        raise WorkspaceError('The brand is one of: ' + '; '.join(
            f"{brand} ({', '.join(variants)})" for brand, variants in known.items()) + '.')
    return '/'.join(names)


DELIVERED = {'live': 'It is presented in a session: set `delivery` to "live".',
             'reading': 'It is read on its own: set `delivery` to "reading".'}


def walkthrough_of(session: dict) -> bool:
    """Whether a training's new decks walk through each slide's design before they are
    built, as the person asked on the form. Off unless asked."""
    return (session.get('settings') or {}).get('walkthrough') is True


def delivery_of(session: dict) -> str:
    """How a training's deck is used: 'live', presented in a session, or 'reading', read
    on its own. A training saved before this was asked keeps 'reading'."""
    found = (session.get('settings') or {}).get('delivery')
    return found if found in workspace.DELIVERIES else deck.DELIVERY


def brand_of(session: dict) -> tuple[str, str | None] | None:
    """The brand and variant a training's deck is made with, or None when none was chosen
    from a brand skill's own. A brand that has no variants has None for its variant."""
    kept = session['settings'].get('brand')
    brand, _, variant = kept.rpartition('/') if isinstance(kept, str) else ('', '', '')
    return (brand, variant or None) if brand else None


def research_questions(sent) -> list[str]:
    given = sent.get('research_questions') or []
    if isinstance(given, str):
        given = given.splitlines()
    if not isinstance(given, list) or not all(isinstance(line, str) for line in given):
        raise WorkspaceError('Write the research questions one a line.')
    lines = [' '.join(line.split()) for line in given if line.strip()]
    if len(lines) > 8:
        raise WorkspaceError('Ask research at most 8 questions.')
    if any(len(line) > 300 for line in lines):
        raise WorkspaceError('Keep each research question to 300 characters.')
    return lines


def research_from(sent: dict) -> dict:
    """Where the form says research may look: {'documents', 'sites', 'web'}, with the exact
    sites, which the run pins. A form that sends only the older `source_scope` is read in
    the new shape. Documents are always a choice here: they are added after the start."""
    if sent.get('research_from') is not None:
        try:
            return research_sites.choice(sent['research_from'])
        except ValueError as error:
            raise WorkspaceError(str(error)) from None
    scope = sent.get('source_scope') or SCOPE
    workspace.check_choice(scope, SCOPES, 'The source scope')
    return research_sites.effective(research_sites.legacy(scope), scope != SCOPE)


def scope_of(chosen: dict) -> str:
    """The older words for a choice, which the rest of the runner still reads: documents
    alone are 'supplied-only', documents and pages 'both', pages alone 'public-web'."""
    if chosen.get('documents'):
        return 'both' if research_sites.fetches(chosen) else 'supplied-only'
    return SCOPE


def research_of(run: dict | None) -> dict:
    """Where a training's research may look, as its run record pinned it. A record saved
    before the choice was asked reads its older scope: the public web alone, documents
    alone, or both."""
    kept = (run or {}).get('research_from')
    if isinstance(kept, dict):
        return research_sites.effective(kept)
    given = (run or {}).get('documents')
    scope = (given or {}).get('scope') or SCOPE
    return research_sites.effective(research_sites.legacy(scope), bool(given))


def sources_words(chosen: dict) -> str:
    """Where research may look, as intake.md says it under Source scope. Without sites it
    is one of the older three; with them, what is chosen and then the sites on a line."""
    if not chosen.get('sites'):
        return SOURCES[scope_of(chosen)]
    said = [words for words, on in (('your documents', chosen.get('documents')),
                                    ('your sites', True),
                                    ('the public web', chosen.get('web'))) if on]
    line = ', '.join(said[:-1]) + ' and ' + said[-1] if len(said) > 1 else said[0]
    return (line[0].upper() + line[1:] + '\n' + SITES_LINE
            + ', '.join(research_sites.shown(site) for site in chosen['sites']))


def intake_research(said: str | None) -> dict:
    """The choice intake.md's Source scope says, read back for a training brought in from
    a conversation, without regard to case. Intake that says nothing, or names neither
    documents, sites nor the web, is the public web, as it always was. Intake that names
    sites or documents is never widened to the web for want of reading it: a site that
    cannot be used, or sites named with none listed, is refused with a sentence."""
    said = (said or '').strip()
    named = next((name for name, label in SOURCES.items() if label.lower() == said.lower()),
                 None)
    if named is not None:
        return research_sites.effective(research_sites.legacy(named), named != SCOPE)
    lines = said.splitlines()
    first = lines[0].lower() if lines else ''
    listed = [line.strip()[len(SITES_LINE):] for line in lines[1:]
              if line.strip().lower().startswith(SITES_LINE.lower())]
    documents = 'document' in first or first == 'both'
    sites = 'sites' in first or bool(listed)
    web = 'web' in first or 'internet' in first or first == 'both'
    if not (documents or sites or web):
        return dict(WEB_ONLY)
    fix = ' Correct Source scope in intake.md and bring the training in again.'
    given = [site.strip() for site in ', '.join(listed).split(',') if site.strip()]
    if sites and not given:
        raise WorkspaceError('Source scope in intake.md names your sites but names no site '
                             f'on a line "{SITES_LINE.strip()} host/path".' + fix)
    try:
        return research_sites.choice({'documents': documents, 'web': web,
                                      'sites': research_sites.sites(given)})
    except ValueError as error:
        raise WorkspaceError(str(error) + fix) from None


def research_words(run: dict | None) -> str:
    """Where a training's research looks, as a sentence for the page: your documents only
    once they have been added, so documents alone with none added say there is no research."""
    looks = research_of(run)
    given = (run or {}).get('documents') or {}
    if given.get('done') and not given.get('count'):
        looks = research_sites.effective(looks, False)
    if not (looks['documents'] or looks['sites'] or looks['web']):
        return 'No research: no documents were added.'
    return 'Research ' + research_sites.summary(looks) + '.'


def check_form(sent: dict, brands=None, *, conversation=False) -> dict:
    """The form's answers, once each makes sense. Refuses with a sentence for a person.
    `brands` is what `brand.brands()` returned on this computer, or None with no brand
    skill here: a brand is a choice among those."""
    form = {name: _words(sent, name, name in ('title', 'topic', 'audience', 'purpose'))
            for name in LIMITS}
    form['research_questions'] = research_questions(sent)
    if 'scenario_plan' in sent:
        form['scenario_plan'] = practice_intent.check(sent['scenario_plan'])
    form['levels'] = workspace.check_levels(_listed(sent, 'levels'))
    form['copies'] = workspace.check_copies(_listed(sent, 'copies'))
    form['brief_kind'] = sent.get('brief_kind') or 'product'
    workspace.check_choice(form['brief_kind'], workspace.BRIEF_KINDS, 'The brief kind')
    form['deck_target'] = sent.get('deck_target')
    workspace.check_choice(form['deck_target'], workspace.DECK_TARGETS, 'The deck target')
    form['brand'] = _brand(sent, brands, form['deck_target'] is not None)
    form['delivery'] = sent.get('delivery') or 'live'
    if form['delivery'] not in workspace.DELIVERIES:
        raise WorkspaceError(workspace.NO_DELIVERY)
    form['walkthrough'] = sent.get('walkthrough', False)
    if form['walkthrough'] not in (True, False):
        raise WorkspaceError('Say whether to walk through each slide\'s design with true or '
                             'false.')
    form['slide_text_review'] = sent.get('slide_text_review', True)
    if form['slide_text_review'] not in (True, False):
        raise WorkspaceError('Say whether to approve the slide text before the deck is drawn '
                             'with true or false.')
    form['flags_review'] = sent.get('flags_review', False)
    if form['flags_review'] not in (True, False):
        raise WorkspaceError('Say whether to decide flagged research yourself with true or false.')
    # The source the person uploaded as their own outline for the training, by its ID among
    # the start's sources. The start checks that it is one of them.
    if sent.get('outline_source') is not None:
        form['outline_source'] = sent['outline_source']
        if not (isinstance(form['outline_source'], str)
                and re.fullmatch(r'[A-Za-z0-9_-]{1,80}', form['outline_source'])):
            raise WorkspaceError('Upload the outline again: it was not one of this form\'s '
                                 'sources.')
    form['research_from'] = research_from(sent)
    form['source_scope'] = scope_of(form['research_from'])
    if not isinstance(sent.get('yoodli', False), bool):
        raise WorkspaceError('Say whether Yoodli scenarios are wanted with true or false.')
    form['yoodli'] = sent.get('yoodli', False)
    materials = _listed(sent, 'materials') if 'materials' in sent else list(MATERIALS)
    if any(stage not in MATERIALS for stage in materials):
        raise WorkspaceError('Choose materials from the learner guide, reference brief and '
                             'practice scenarios.')
    form['materials'] = [stage for stage in MATERIALS if stage in materials]
    if not materials and form['deck_target'] is None and not conversation:
        raise WorkspaceError('Choose at least one material to make, or a slide deck.')
    if form['yoodli'] and not {'brief', 'scenario'} <= set(materials):
        raise WorkspaceError('Yoodli needs a reference brief and practice scenarios. '
                             'Select both, or turn Yoodli off.')
    form['agent'] = None if sent.get('agent') is None else settings.check_agent(sent['agent'])
    form['model'] = settings.check_model(sent.get('model'))
    form['effort'] = settings.check_effort(sent.get('effort'), form['agent'], form['model'])
    if {'review_level', 'review_seen', 'review_default'} & sent.keys():
        raise WorkspaceError('New desk work does not accept review preferences. Remove those fields.')
    # New runner starts require desk flow. Saved fixtures and readers retain omitted flow.
    if sent.get('guide_first') is True:
        if 'document' not in form['materials'] or not form['slide_text_review'] or form['walkthrough']:
            raise WorkspaceError('Guide-first work needs a guide and separate slide text approval before design.')
        form['guide_first'] = True
        if 'research_depth' in sent:
            from runner import course
            if sent['research_depth'] not in course.DEPTHS:
                raise WorkspaceError('Choose Auto, Essential, Standard or Deep research.')
            form['research_depth'] = sent['research_depth']
    if sent.get('flow') is not None:
        if sent['flow'] not in workspace.FLOWS:
            raise WorkspaceError(workspace.NO_FLOW)
        form['flow'] = sent['flow']
    return form


def intake_text(form: dict) -> str:
    """The form's answers as intake.md: the headings intake has, and nothing else."""
    answers = {
        'Topic': form['topic'],
        'Levels': ', '.join(form['levels']) or 'None',
        'Brief': form['brief_kind'],
        'Audience': form['audience'],
        'Purpose': form['purpose'],
        'Source scope': sources_words(form.get('research_from') or research_sites.effective(
            research_sites.legacy(form['source_scope']), form['source_scope'] != SCOPE)),
        'Time limit': form['time_limit'] or 'None given',
    }
    return '\n'.join(f'## {heading}\n\n{answers[heading]}\n' for heading in HEADINGS)


def answers(root: Path) -> dict:
    """What intake.md says under each of its headings, keyed by the heading in lower case."""
    try:
        text = (root / 'intake.md').read_text(encoding='utf-8')
    except OSError:
        return {}
    found, heading = {}, None
    for line in text.splitlines():
        if line.startswith('## '):
            heading = line[3:].strip().lower()
            found[heading] = []
        elif heading is not None:
            found[heading].append(line)
    return {heading: '\n'.join(lines).strip() for heading, lines in found.items()}


def create(space: gitstate.Workspace, form: dict) -> Path:
    """Start a training in the workspace from the form: the core's own init, in `page`
    approval mode, with intake written from the answers and approved as the person's own.
    A form that says no deck leaves the deck stage out, through the core, as their choice."""
    ident = workspace.slugify(form['title'])
    root = space.training(ident)
    if root.exists():
        raise WorkspaceError(f'This workspace already has a training in {space.folder}/'
                             f'{ident}. Give this one a different title.')
    root.mkdir(parents=True)
    try:
        workspace.init(root, form['title'], form['levels'], form['brief_kind'],
                       form['deck_target'], form['brand'], form['yoodli'], form['copies'],
                       delivery=form.get('delivery') or 'live',
                       walkthrough=bool(form.get('walkthrough')),
                       approval='page', flow=form.get('flow'))
        if form.get('guide_first'):
            with workspace.locked(root):
                session = workspace.load(root)
                session['guide_first'] = True
                workspace.store(root, session)
        if 'scenario_plan' in form:
            with workspace.locked(root):
                session = workspace.load(root)
                session['settings']['scenario_plan'] = form['scenario_plan']
                workspace.store(root, session)
        sync_guidance.adopt(root)
        if form['deck_target'] is None:
            workspace.skip(root, 'deck', reason=NO_DECK, by='page')
        for stage in MATERIALS:
            if stage not in form.get('materials', MATERIALS):
                workspace.skip(root, stage, reason=NOT_CHOSEN,
                               by='page')
        workspace.write_atomic(root / 'intake.md', intake_text(form).encode('utf-8'))
        workspace.save(root, 'intake', built=True)
        workspace.approve(root, 'intake', by='page')
        workspace.checkpoint(root, stage='research-plan',
                             next_step='Draft the research plan')
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)  # a training is made whole or not at all
        raise
    home.remember(root, form['title'], form['levels'])
    return root


# --- the steps ---------------------------------------------------------------------------

def _step(stage: str, ident: str, kind: str, label: str, doing: str,
          level: str | None = None, scenario: str | None = None) -> Step:
    base = ARTIFACTS.get(ident)
    if scenario is not None:
        base, ident = f'{base}:{scenario}', f'{ident}:{scenario}'
    artifact = None if base is None else workspace.qualify(base, level)
    it = workspace.label(artifact) if artifact else ''
    return Step(workspace.qualify(ident, level), kind, label.format(it=it),
                doing.format(it=it), stage, artifact)


def steps(levels, stages=STAGES, practice=None, copies=(), documents: bool = False,
          own=(), laid=(), deck: bool = False, synthesis: bool = False) -> tuple[Step, ...]:
    """Every step of a training, in the order it is walked.

    `stages` are the stages it wants, of those a person may leave out. `practice` gives
    each level's scenario IDs, once a blueprint or a file names them. `copies` names what
    a copy is kept of, and `documents` says the person supplies documents. `own` are the
    scenarios a person wrote, and `laid` those of them they have asked to have laid out.
    `deck` says a deck can be made here: it then has its steps in each level, after the
    brief, and otherwise one step, last. `synthesis` says the research is one authored
    report and one independent check of it, and names the research step so.
    """
    listed, practice = [], practice or {}

    def lay(row: tuple, level: str | None = None) -> None:
        stage, ident = row[0], row[1]
        if ident == 'research' and synthesis:
            row = (stage, ident, row[2], *SYNTHESIS)
        for scenario in practice.get(level, ()) if stage in EACH_SCENARIO else [None]:
            step = _step(*row, level, scenario)
            if ident.startswith('copies:') and step.artifact not in copies:
                continue
            if ident == 'scenario' and step.artifact in (*own, *laid):
                words = LAID if step.artifact in laid else OWN
                step = _step(stage, ident, 'agent' if step.artifact in laid else 'code',
                             *words, level, scenario)
            listed.append(step)

    for row in TRAINING:
        # Row by row, so every level's blueprint is drafted before the first gate 3.
        if row[0] in (*EACH_LEVEL, *LAST) or (row[1] == 'documents' and not documents):
            continue
        for level in (levels or [None]) if row[0] == 'blueprint' else [None]:
            lay(row, level)
    for level in levels or [None]:
        for row in TRAINING:
            if row[0] in EACH_LEVEL and row[0] in stages and (
                    row[1] in DECK_STEPS and deck or row[0] != 'deck'):
                lay(row, level)
    for row in TRAINING:
        if row[0] == 'package' or (row[1] == 'deck' and 'deck' in stages and not deck):
            lay(row)
    return tuple(listed)


def bare(ident: str) -> str:
    """A step's ID without its level: `deck-start@301` is `deck-start`."""
    return ident.partition('@')[0]


def place(root: Path, level: str | None, relative: str) -> Path:
    """One of a deck's files, in its training's folder or its level's."""
    return root / f'{workspace.prefix(level)}{relative}'


def gate_for(artifact: str) -> Step:
    """The gate that puts one file to the person."""
    stage = workspace.split(artifact)[0].partition(':')[0]
    it = workspace.label(artifact)
    return Step(f'gate:{artifact}', 'gate', GATE[0].format(it=it), GATE[1].format(it=it),
                stage, artifact)


def wanted(session: dict) -> list[str]:
    """The stages a training wants and can have, of those a person may leave out."""
    return [stage for stage in session['settings']['stages']
            if stage not in session['unavailable']]


def planned(text: str | None, ident: str) -> str | None:
    """What a blueprint's practice plan says of one scenario: its line, without the ID."""
    section = None
    for line in (text or '').splitlines():
        if line.startswith('## '):
            section = line[3:].strip().lower()
        elif section == 'practice plan' and line.startswith(f'- {ident}:'):
            return line.partition(':')[2].strip()
    return None


def practice(root: Path, session: dict) -> dict:
    """Each level's practice scenarios, in the order they are worked on: those its
    blueprint's practice plan names, with the mode and the objectives it gives each, then
    any other scenario file the person has. Keyed by level, or None for a plain training;
    empty when scenarios are not wanted."""
    if 'scenario' not in wanted(session):
        return {}
    found, listed = workspace.scenarios(root, session)['found'], {}
    for level in session['levels'] or [None]:
        text = _read(root / workspace.artifact(
            root, session, workspace.qualify('blueprint', level))['file'])
        named = {entry['id']: {'mode': entry['mode'], 'objectives': entry['objectives'],
                               'plan': planned(text, entry['id'])}
                 for entry in checks.parse_blueprint(text or '')['practice']}
        for name in found:
            base, its = workspace.split(name)
            if its == level:
                named.setdefault(base.partition(':')[2],
                                 {'mode': None, 'objectives': [], 'plan': None})
        listed[level] = named
    return listed


# --- where a training is -----------------------------------------------------------------

def tries(run: dict | None, step: str) -> dict:
    """What the run record holds for one step: its tries, and how many have failed in a
    row since the last one that worked or the last fresh start."""
    kept = ((run or {}).get('steps') or {}).get(step)
    return kept if isinstance(kept, dict) else {'failed': 0, 'attempts': []}


def spent(run: dict | None, step: str) -> bool:
    """True when a step has failed as often as it may."""
    return tries(run, step).get('failed', 0) >= ATTEMPTS


def _named(ident: str, note: str | None) -> bool:
    """True when a person's note names a research question by its ID."""
    return bool(note) and re.search(
        rf'(?<![a-z0-9-]){re.escape(ident)}(?![a-z0-9-])', note.lower()) is not None


def _open(verdicts: dict, note: str | None) -> list[str]:
    """The questions a person's note names, and those with no settled answer."""
    return [ident for ident, verdict in verdicts.items()
            if _named(ident, note) or verdict in ('pending', *UNRESOLVED)]


def again(root: Path, run: dict | None, request: dict) -> list[str]:
    """The questions a request about the research has researched again: those its note
    names and those with no settled answer, or every question when there are neither.
    Worked out once, when the request is made, and kept in the run record."""
    found = research(root, workspace.load(root), run, None)
    return _open(found.verdicts, request.get('note')) or list(found.questions)


def research(root: Path, session: dict, run: dict | None, request: dict | None) -> Research:
    """Where the research stands. Nothing is run: the record is read as it lies."""
    if (run or {}).get('research_contract'):
        handover = (run or {}).get('research') or {}
        handed = handover.get('plan') == workspace.sha256_file(root / PLAN)
        try:
            from runner import research_decision
            creator = research_decision.current(root, run or {})
            facts, manifest = research_contract.read_bundle(root / 'research' if creator else research_contract.output_root(root / research_contract.CASE))
            current = handed and handover.get('reviewed') and handover.get('reviewed_request') == (request or {}).get('at')
        except (OSError, ValueError):
            manifest, current = {}, False
        entry = session['artifacts'].get('research') or {}
        saved = bool(entry.get('sha256')) and entry['sha256'] == workspace.sha256_file(root / REPORT)
        return Research(handed, manifest.get('digest'), {'synthesis': 'Purpose-led investigation'},
                        {}, {'synthesis': 'supported' if current else 'pending'},
                        () if current else ('synthesis',), saved)
    plan = home.read_json(root / PLAN, None)
    record = workspace.research_record(root)
    items = [item for item in (plan.get('items') if isinstance(plan, dict) else None) or []
             if isinstance(item, dict) and isinstance(item.get('id'), str)]
    questions = {item['id']: str(item.get('question') or '') for item in items}
    queries = {item['id']: item.get('public_query') for item in items}
    handed_to = (run or {}).get('research') or {}
    handed = bool(record and record.get('run') and record['run'] == handed_to.get('run')
                  and handed_to.get('plan') == workspace.sha256_file(root / PLAN))
    index = workspace.findings_index(record) if handed else {}
    verdicts = {ident: index.get(ident, 'pending') for ident in questions}
    asked = handed_to.get('again') or {}
    if not handed:
        todo = []
    elif request is None:
        todo = [ident for ident in questions if verdicts[ident] == 'pending']
    elif asked.get('at') == request.get('at'):
        todo = [ident for ident in questions if ident in asked.get('left', [])]
    else:
        todo = _open(verdicts, request.get('note'))
    entry = session['artifacts'].get('research') or {}
    saved = (bool(entry.get('sha256'))
             and entry['sha256'] == workspace.sha256_file(root / REPORT))
    return Research(handed, record.get('run') if handed else None, questions, queries,
                    verdicts, tuple(ident for ident in todo
                                    if not spent(run, f'research:{ident}')), saved)


@dataclass(frozen=True)
class _Seen:
    """What says whether a step is done: the files, the records and what a person asked."""
    root: Path
    session: dict
    state: dict
    asked: dict
    research: Research
    own: frozenset          # the scenarios a person wrote
    copies: dict            # each file a copy is kept of, with its copies
    tried: dict             # each of those, with the approved version copies were tried for
    supplied: bool          # the person's documents are all added, and here if needed
    decks: dict = field(default_factory=dict)   # each level's deck, when one is made here
    # On the desk, what a copy is made of now (`drafts.copied`); None: whatever is approved.
    copyable: frozenset | None = None


def _taken_in(seen: _Seen, name: str) -> bool:
    """True when a scenario a person wrote is recorded as it now is, and nothing is asked
    of it."""
    entry = seen.session['artifacts'].get(name) or {}
    file = seen.root / workspace.artifact(seen.root, seen.session, name)['file']
    return (name not in seen.asked and bool(entry.get('sha256'))
            and entry['sha256'] == workspace.sha256_file(file))


def _copied(seen: _Seen, name: str) -> bool:
    """True when every copy of an approved file is made, or was tried for this version: a
    copy that cannot be made never holds a training up."""
    approved = (seen.session['artifacts'].get(name) or {}).get('approved') or {}
    return (all(entry['state'] == 'made' for entry in seen.copies.get(name, ()))
            or seen.tried.get(name) == approved.get('sha256'))


def _done(step: Step, seen: _Seen) -> bool:
    state, asked, found = seen.state, seen.asked, seen.research
    if step.id == 'intake':
        return state['intake'] == 'approved'
    if step.id == 'documents':
        return seen.supplied
    if step.id == 'deck':
        return all(state.get(workspace.qualify('deck', level)) == 'approved'
                   for level in seen.session['levels'] or [None])
    if step.id == 'package':
        return seen.session['stage'] == 'done' and (seen.root / INDEX).is_file()
    if step.stage == 'deck':
        return bare(step.id) in seen.decks[workspace.split(step.artifact)[1]].done
    made = state.get(step.artifact, 'not-started')
    if step.kind == 'gate':
        return made == 'approved'
    if step.id.startswith('copies:'):
        # On the desk a draft has no copy to make until it is Ready or sent to its copies.
        waits = seen.copyable is not None and step.artifact not in seen.copyable
        return made == 'approved' and (waits or _copied(seen, step.artifact))
    if step.stage == 'research':
        if state['research'] == 'approved' and 'research' not in asked:
            return True
        if step.id == 'research-start':
            return found.handed
        if step.id == 'research':
            return found.handed and not found.todo
        return found.handed and found.saved and 'research' not in asked
    if step.artifact in seen.own:
        return _taken_in(seen, step.artifact)
    # The questions are made from the person's own answers, so questions those answers
    # have dated are put to the person. Everything later is made again.
    kept = MADE if step.id == 'research-plan' else CURRENT
    return made in kept and step.artifact not in asked


def _supplied(root: Path, given: dict | None, supplied, needed: bool) -> bool:
    """True when the person has said their documents are all added, and they are on this
    computer if research still has to read them. Documents are never shared, so a training
    opened on another computer has none until they are added, and said to be all, there.
    Verified captures confirmed on Start satisfy the same intake boundary."""
    if not given:
        return True
    if needed and any(entry.get('research_input_missing') for entry in supplied):
        return False
    confirmed = (root / ADDED).is_file() or any(entry.get('research_input') for entry in supplied)
    here = confirmed and any(entry.get('readable') for entry in supplied)
    return bool(given.get('done')) and (not given.get('count') or here or not needed)


def handoff_text(root: Path, session: dict, level: str | None) -> str:
    """deck-handoff.md for one deck, as the record says it now."""
    scenarios = None
    if 'scenario' in wanted(session):
        scenarios = [scenario_title(root, session, name)
                     for name in sorted(practice_names(root, session, level))]
    return deck.handoff(
        session['title'], level,
        _text(root, session, workspace.qualify('blueprint', level)) or '', answers(root),
        session['settings']['deck_target'], brand_of(session), 'document' in wanted(session),
        scenarios, delivery_of(session), documents=_has_documents(root))


def _has_documents(root: Path) -> bool:
    """Whether the person supplied documents of their own for this training, as its run
    record says: the ones research was given, and the deck's writer is offered."""
    record = home.read_json(root / drafts.RECORD, {})
    return bool(isinstance(record, dict) and record.get('documents'))


def scenario_title(root: Path, session: dict, name: str) -> str:
    """A practice scenario as a slide may name it: the title its file gives, else its ID
    in words. `operating-model` is "Operating model": never the slug itself."""
    text = _text(root, session, name) if name in workspace.artifact_names(root, session) \
        else None
    heading = next((line[2:].strip() for line in (text or '').splitlines()
                    if line.startswith('# ') and line[2:].strip()), None)
    if heading:
        return re.sub(r'^(?:Practice scenario|Scenario)\s*[:\-–]\s*', '', heading) or heading
    ident = workspace.split(name)[0].partition(':')[2]
    words = ident.replace('-', ' ').replace('_', ' ').strip()
    return words[:1].upper() + words[1:]


def practice_names(root: Path, session: dict, level: str | None) -> list[str]:
    """The practice scenarios one level has or plans, by the core's name."""
    return [workspace.qualify(f'scenario:{ident}', level)
            for ident in practice(root, session).get(level) or ()]


def made_from(root: Path, session: dict, name: str) -> dict:
    """What a deck says is written from: the blueprint, and the guide or the research."""
    return {key: value for key, value in workspace.inputs(root, session, name).items()
            if not key.startswith('setting:')}


def read_built(root: Path, level: str | None) -> dict:
    """What this computer has built of one deck, and from what. Nothing, on a computer
    that built none of it."""
    built = home.read_json(place(root, level, BUILT), {})
    return built if isinstance(built, dict) else {}


def write_built(root: Path, level: str | None, built: dict) -> None:
    home.write_json(place(root, level, BUILT), built)


def design_project(root: Path, level: str | None, approved: dict | None = None) -> Path:
    """The active tool project; older decks keep their original deck/ location."""
    if approved is None:
        kept = ((drafts.run_of(root) or {}).get('deck') or {}).get(level or '') or {}
        approved = (kept.get('approved') or {}).get('design')
        if approved is None:
            approved = (read_built(root, level).get('start') or {}).get('design') or {}
    project = approved.get('project')
    if project is None:
        return place(root, level, DESIGNS)
    if not isinstance(project, str) or not re.fullmatch(r'deck/design-edits/[a-f0-9]{24}', project):
        raise WorkspaceError('The saved design project cannot be opened safely.')
    selected = place(root, level, project)
    if not selected.resolve().is_relative_to(root.resolve()):
        raise WorkspaceError('The saved design project cannot be opened safely.')
    return selected


def recorded(root: Path, level: str | None) -> dict:
    """The deck's asset manifest, as the slides tool keeps it beside the design: {asset ID:
    entry}. Empty when it records nothing. It is read, and only the tool writes it."""
    found = home.read_json(design_project(root, level) / '.harness-slides' / 'assets.json', {})
    listed = found.get('assets') if isinstance(found, dict) else None
    return {entry['assetId']: entry for entry in listed or ()
            if isinstance(entry, dict) and isinstance(entry.get('assetId'), str)} \
        if isinstance(listed, list) else {}


def without(root: Path, level: str | None) -> dict:
    """The pictures a person left out of a deck: {asset ID: the `ref` it had then}."""
    found = home.read_json(place(root, level, WITHOUT), {})
    return {asset: ref for asset, ref in found.items() if isinstance(ref, str)} \
        if isinstance(found, dict) else {}


def leads(root: Path, level: str | None) -> set:
    """The IDs of a deck's cover, section and closing slides, as its outline has them. Each
    is drawn in the brand's own layout, from the brand's template."""
    outline = home.read_json(place(root, level, OUTLINE), {})
    return {slide.get('id') for slide in deck.slides_of(outline)
            if slide.get('kind') in deck.LEADS}


def branded(candidate: dict, lead: set) -> bool:
    """Whether a picture the design calls supplied is the brand's own layout: one named on
    a cover, section or closing slide, which the slides tool draws from the brand's
    template. The person is never asked for it."""
    return candidate['kind'] == 'supplied' and candidate['slide'] in lead


def left_out(candidate: dict, left: dict) -> bool:
    """Whether the person said the deck goes without this picture, as the design names it
    now: a design approved since that names another picture by the same ID asks again."""
    return candidate['kind'] in SUPPLIED and left.get(candidate['asset']) == candidate['ref']


def leave_out(root: Path, level: str | None) -> list[str]:
    """Note that the deck goes without every picture its design asks a person for that is
    not recorded. Returns their asset IDs."""
    known, design = recorded(root, level), home.read_json(place(root, level, DESIGN), {})
    left, lead = without(root, level), leads(root, level)
    new = {candidate['asset']: candidate['ref'] for candidate in deck.candidates(design)
           if candidate['kind'] in SUPPLIED and candidate['kind'] not in COMPOSED
           and candidate['asset'] not in known and not left_out(candidate, left)
           and not branded(candidate, lead)}
    if new:
        home.write_json(place(root, level, WITHOUT), {**left, **new})
    return sorted(new)


def assets_now(root: Path, level: str | None, known: dict | None = None) -> dict:
    """What each recorded asset of a deck is now, as {asset ID: fingerprint}: a picture's
    file hash, None when its file is gone; an icon's library ID with the hash of its entry.
    A section and a whole deck are made from these, and are made again when one changes."""
    project = design_project(root, level).resolve()
    found = {}
    for ident, entry in (recorded(root, level) if known is None else known).items():
        if entry.get('kind') == 'icon':
            found[ident] = f"{entry.get('ref')}:{entry.get('sha256')}"
            continue
        file = (project / str(entry.get('path'))).resolve()
        found[ident] = workspace.sha256_file(file) if project in file.parents else None
    return found


def outline_of(root: Path, level: str | None) -> dict | None:
    """What a deck says, as it lies in its folder, or None when it cannot be read."""
    try:
        outline = json.loads(place(root, level, OUTLINE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return outline if isinstance(outline, dict) else None


def shots(root: Path, level: str | None, of: str | None = None) -> list[dict]:
    """The slides whose pictures of the whole deck are on this computer. With `of`, only
    when they are pictures of that rendered deck."""
    folder = place(root, level, SHOTS)
    about = home.read_json(folder / ABOUT, None)
    if not isinstance(about, dict) or (of is not None and about.get('deck') != of):
        return []
    return [slide for slide in about.get('slides') or ()
            if (folder / f"{slide.get('number')}.png").is_file()]


def stands(root: Path, session: dict, state: dict, asked: dict, run: dict,
           level: str | None) -> Deck:
    """Where one level's deck stands. Nothing is run: its files, the core's record and the
    run record are read as they lie."""
    name = workspace.qualify('deck', level)
    kept = dict(((run.get('deck') or {}).get(level or '') or {}))
    built, outline = read_built(root, level), outline_of(root, level)
    brand, start = built.get('brand') or {}, built.get('start') or {}
    work, said = place(root, level, WORK), workspace.sha256_file(place(root, level, OUTLINE))
    # How each slide is drawn counts only for a deck whose outline was written with it.
    drawn_as = workspace.sha256_file(place(root, level, DESIGN)) \
        if ((kept.get('outline') or {}).get('design')) else None
    entry = session['artifacts'].get(name) or {}
    file = root / workspace.artifact(root, session, name)['file']
    rounds = tuple(made for made in built.get('rounds') or ()
                   if made.get('start') == start.get('folder'))
    # A deck whose tool keeps its assets is made from what each asset is now.
    now = assets_now(root, level) if start.get('assets') is not None else {}

    def holds(made: dict | None) -> bool:
        return all(now.get(ident) == fingerprint
                   for ident, fingerprint in ((made or {}).get('assets') or {}).items())

    asked_of = kept.get('waiting') or {}
    waiting = bool(said) and asked_of.get('sha256') == said \
        and (asked_of.get('design') or {}).get('sha256') == drawn_as
    # A deck drawn again from a design is made again, whatever was saved before.
    pending_notes = [note for note in kept.get('notes') or ()
                     if note.get('status') in ('waiting', 'drawing')] if drafts.on_desk(run) else []
    section_hashes = {ident: made.get('sha256') for ident, made in
                      (built.get('sections') or {}).items()
                      if made.get('start') == start.get('folder')}
    changed_sections = (drafts.on_desk(run) and bool(rounds)
                        and (rounds[-1].get('made_from') != section_hashes or any(
                            entry.get('round', 0) >= len(rounds)
                            for entry in (built.get('sections') or {}).values())))
    saved_round = (not drafts.on_desk(run) or not rounds
                   or (kept.get('saved') or {}).get('round') == rounds[-1].get('folder'))
    # A round drawn in a conversation is kept there without a review. Once the runner has
    # the training, it reviews that round for coverage and keeps it again (issue #554):
    # until the runner has kept the round after its own review, whatever coverage the
    # deck's entry holds, and whenever the runner stopped part-way.
    conversation_round = bool(rounds) and rounds[-1].get('drawn_in') == 'conversation'
    unreviewed = (drafts.on_desk(run) and not drafts.in_conversation(run) and conversation_round
                  and not (kept.get('saved') or {}).get('reviewed_by_runner'))
    if not unreviewed and not (drafts.on_desk(run) and kept.get('redrawing')) and not pending_notes and not changed_sections and saved_round and state.get(name) in CURRENT and name not in asked and entry.get('sha256') \
            and not kept.get('redesign') and entry['sha256'] == workspace.sha256_file(file) \
            and (not rounds or holds(rounds[-1]) and (kept.get('saved') or {}).get('deck')
                 == rounds[-1].get('deck')):
        # Saved and current: nothing is left before its gate, wherever it was built.
        done = set(DECK_STEPS[:-1]) | ({DECK_STEPS[-1]} if state[name] == 'approved' else set())
        return Deck(level, name, frozenset(done), kept, built, outline, rounds=rounds)
    done, drafted, request = set(), kept.get('outline') or {}, asked.get(name)
    checking = False
    if _read(place(root, level, HANDOFF)) == handoff_text(root, session, level):
        done.add('deck-handoff')
    if brand.get('sha256') and not brand.get('changed') \
            and (brand.get('brand'), brand.get('variant')) == brand_of(session) \
            and workspace.sha256_file(work / str(brand.get('contract'))) == brand['sha256']:
        done.add('deck-brand')
    # A deck written with its design binds both files: what it says and how it is drawn.
    if said and drafted.get('sha256') == said and drafted.get('design') == drawn_as \
            and not kept.get('asked') and drafted.get('from') == made_from(root, session, name) \
            and (request is None or drafted.get('answers') == request.get('at')):
        # On the desk what the deck says is checked once by a second worker before anyone
        # is shown it: until then the step is not done, whatever restarts in between.
        checking = drafts.on_desk(run) and drafted.get('check') == CHECK_DUE
        if not checking:
            done.add('deck-outline')
    approved = kept.get('approved') or {}
    if said and approved.get('sha256') == said \
            and (approved.get('design') or {}).get('sha256') == drawn_as:
        done.add('gate:deck-outline')
    # The look: chosen by the person, or drawn here and waiting for them, for what the deck
    # says now. A brand too old to offer looks has nothing to choose. A start made before
    # looks were offered keeps the look it was drawn in.
    chosen = looked(kept, said)
    shown = built.get('look') or {}
    drawn_here = bool(said) and shown.get('outline') == said \
        and shown.get('brand') == brand.get('sha256') \
        and (bool(shown.get('unavailable') or shown.get('failed'))
             or (work / str(shown.get('folder'))).is_dir())
    earlier = bool(said) and start.get('outline') == said and 'look' not in start
    if chosen or drawn_here or earlier:
        done.add('deck-look')
    if chosen or earlier or drawn_here and shown.get('unavailable'):
        done.add('gate:deck-look')
    # A start drawn from its approved design gives its sections that design to draw from.
    if not (drafts.on_desk(run) and kept.get('draw_all')) and start.get('outline') == said and start.get('brand') == brand.get('sha256') \
            and (earlier or start.get('look') == (chosen or {}).get('id')) \
            and start.get('design') == approved.get('design') \
            and (start.get('design') or {}).get('sha256') == drawn_as \
            and (work / str(start.get('folder')) / 'parts.json').is_file() \
            and (not start.get('design')
                 or (work / str(start.get('folder')) / APPROVED_DESIGN).is_file()):
        done.add('deck-start')
    sections = [section['id'] for section in start.get('sections') or ()]
    drawn = {ident: made for ident, made in (built.get('sections') or {}).items()
             if made.get('start') == start.get('folder')
             and (work / str(made.get('file'))).is_file() and holds(made)}
    first = tuple(ident for ident in sections if ident not in drawn)
    last = rounds[-1] if rounds else None
    wanting = deck.to_repair((last.get('review') or {}).get('findings'), start['sections']) \
        if not drafts.on_desk(run) and last and last.get('review') and len(rounds) <= deck.REPAIRS else []
    again = tuple(ident for ident in wanting
                  if ident in drawn and drawn[ident].get('round', 0) < len(rounds))
    again = tuple(dict.fromkeys([*again, *(note.get('section') for note in pending_notes
                                            if note.get('section') in drawn)]))
    if start and not first:
        done.add('deck-sections')
    if not again:
        done.add('deck-repair')
    current = {ident: drawn[ident].get('sha256') for ident in sections if ident in drawn}
    whole = bool(last) and not first and (bool(again) or not changed_sections and last.get('made_from') == current) \
        and bool(shots(root, level, last.get('deck'))) and holds(last) and intact(work, last)
    if whole:
        done.add('deck-whole')
    # After the first review on the desk, the words it faulted are corrected by a second job
    # of the same step: until that is settled the review is not done, whatever restarts.
    fix = kept.get('fix_pass') or {}
    rewording = drafts.on_desk(run) and bool(start) and fix.get('start') == start.get('folder') \
        and (fix.get('words') or {}).get('state') == FIX_DUE
    if whole and last.get('review') and not rewording \
            and not (unreviewed and not last.get('reviewed_by_runner')):
        done.add('deck-review')
    return Deck(level, name, frozenset(done), kept, built, outline, waiting, first, again,
                rounds, checking, rewording and whole and bool(last.get('review')))


def intact(work: Path, made: dict | None) -> bool:
    """Whether a whole deck the slides tool reviewed against its design still is what was
    reviewed: not found out of date when it was to be kept, and its deck the file the review
    rendered. Any other round is taken as it is."""
    if not (made or {}).get('judged'):
        return True
    return not made.get('stale') \
        and workspace.sha256_file(Path(work) / str(made.get('file'))) == made.get('deck')


def returned(mine: Deck) -> dict | None:
    """Why what a deck says was taken back to the person after its slides were drawn and
    reviewed, while that still waits for them: the run record's last return, of this start,
    with nothing approved since."""
    kept = mine.kept
    last = (kept.get('returns') or [None])[-1]
    return last if last and not kept.get('approved') \
        and last.get('start') == mine.start.get('folder') else None


def begun(session: dict, run: dict | None) -> bool:
    """Whether any deck of a training has begun: what one says has been written here, or
    the core holds one. Such a training carries on with what its decks began with."""
    if any(isinstance(kept, dict) and kept.get('outline')
           for kept in ((run or {}).get('deck') or {}).values()):
        return True
    return any(workspace.split(name)[0] == 'deck' for name in session.get('artifacts') or {})


def cannot(session: dict, seen: dict | None) -> tuple[str, ...]:
    """Why a deck that is wanted cannot be made here, in sentences, or nothing when it can
    or none is wanted. `seen` is what the engine saw of this computer: what it lacks, and
    the brands its brand skill has."""
    if 'deck' not in wanted(session):
        return ()
    if seen is None:
        return (NOT_LOOKED,)
    missing, chosen = list(seen.get('missing') or ()), brand_of(session)
    if missing:
        return tuple(missing)
    if chosen is None:
        return (NO_BRAND,)
    if not any(entry.get('brand') == chosen[0]
               and chosen[1] in (entry.get('variants') or (None,))
               for entry in seen.get('brands') or ()):
        return (f'The brand this training names, {chosen[0]}'
                + (f' in its variant {chosen[1]}' if chosen[1] else '')
                + ', is not one the brand skill on this computer has.',)
    return ()


def survey(root: Path, run: dict | None = None, copies=(), supplied=(),
           deck_here: dict | None = None) -> Survey:
    """Where a training is and the one thing to do now, from its files and its run record.
    `copies` is what `copies.wanted` returned, and `supplied` what `documents.listed` did.
    `deck_here` is what the engine saw of this computer for making a deck: {'missing',
    'brands'}. Left out, a deck is taken to be something this computer cannot make."""
    session, run = workspace.load(root), run or {}
    state = workspace.statuses(root, session)
    asked = {str(request.get('artifact')): request for request in session['requests']}
    found = research(root, session, run, asked.get('research'))
    named, given = practice(root, session), run.get('documents')
    drafted = set(run.get('drafted') or ())
    own = frozenset(name for name in workspace.scenarios(root, session)['found']
                    if name not in drafted) if named else frozenset()
    kept: dict[str, list] = {}
    for entry in copies:
        kept.setdefault(entry['artifact'], []).append(entry)
    missing = cannot(session, deck_here)
    drawn = 'deck' in wanted(session) and not missing
    listed = steps(session['levels'], wanted(session), named, kept, bool(given),
                   own - asked.keys(), own & asked.keys(), drawn,
                   bool(run.get('research_contract')))
    from runner import material_flow
    listed = material_flow.order(listed, session, run)
    # On the desk, what a change reaches is held, not remade: its steps, gates and copies are
    # left out until the person updates it or keeps it as it is. An update made closes here.
    if drafts.on_desk(run):
        drafts.close_updates(root, session, run, state)
        holding = drafts.held(root, session, run, state)
        # New trainings plan all levels first. An explicitly requested desk update
        # instead finishes each level, including holds discovered when its plan lands.
        chain = (run.get('drafts') or {}).get('update_chain') or {}
        pending = [name for name, entry in drafts.updates(run).items()
                   if entry.get('chain') == chain.get('id')]
        if pending:
            level = next(at for at in session['levels'] or [None]
                         if any(workspace.split(name)[1] == at for name in pending))
            holding |= frozenset(name for name in pending if workspace.split(name)[1] != level)
        listed = tuple(step for step in listed if step.artifact not in holding)
    decks = {level: stands(root, session, state, asked, run, level)
             for level in session['levels'] or [None]} if drawn else {}
    seen = _Seen(root, session, state, asked, found, own, kept,
                 (run.get('copies') or {}).get('tried') or {}, True, decks,
                 drafts.copied(root, session, run) if drafts.on_desk(run) else None)
    needed = any(not _done(step, seen) for step in listed if step.id in RESEARCHED)
    seen = replace(seen, supplied=_supplied(root, given, supplied, needed))
    done = frozenset(step.id for step in listed if _done(step, seen))
    # On the desk the index is not due until every material is Ready: what the desk accepted
    # on its way through is not. Then it is written with no stop.
    if drafts.on_desk(run) and not (all(step.id in done for step in listed
                                         if step.id != 'package') and drafts.ready(root)):
        listed = tuple(step for step in listed if step.id != 'package')
    # A desk run has no review screens, even one opened on the desk with its saved level.
    if review_policy.level(run) != 'step_by_step' and not drafts.on_desk(run):
        from runner import reviews
        listed, done = reviews.group(root, session, run, listed, done)
    from runner import training_plan
    if drafts.on_desk(run):
        listed, done = training_plan.group(root, session, run, listed, done)
    waits = handoff_waits(listed, done, seen.copyable, state)
    first = next((step for step in listed if step.id not in done
                  and step.artifact not in waits), None)
    production = material_flow.checkpoint(root, session, run, state, first, decks)
    if production:
        stop = Step('production:' + production['id'], 'review', production['label'],
                    production['label'], first.stage, first.artifact)
        at = listed.index(first)
        listed = (*listed[:at], stop, *listed[at:])
        first = stop
    return Survey(session, state, listed, done,
                  _next(first, session, state, asked, found, decks,
                        drafts.updates(run) if drafts.on_desk(run) else None), found, asked, named,
                  own, tuple(copies), (given or {}).get('scope') or SCOPE, decks, missing,
                  research_of(run), waits, production=production)


def handoff_waits(listed, done, copyable, state=None) -> frozenset[str]:
    """On the desk, the Yoodli layouts still to write whose level's brief has no copy to
    name yet: the person has neither marked that brief Ready nor sent it to its copies, and
    the desk makes no copy of a draft by itself. A layout names the copy of the brief to
    upload, so it is written once that brief's copies are made, or found not to be makeable,
    as it was after the brief's approval in the earlier flow (GitHub issue #549). Its gate
    and copies wait with it. Elsewhere, for a layout already written, and where the brief is
    left out or cannot be made (so no copy of it ever will be), nothing waits."""
    if copyable is None:
        return frozenset()

    def brief(step):
        return workspace.qualify('brief', workspace.split(step.artifact)[1])
    return frozenset(
        step.artifact for step in listed
        if step.kind == 'agent' and step.stage == 'yoodli' and step.id not in done
        and brief(step) not in copyable
        and (state or {}).get(brief(step)) not in ('skipped', 'unavailable'))


def _next(first: Step | None, session: dict, state: dict, asked: dict,
          found: Research, decks: dict | None = None, updates: dict | None = None) -> Next:
    if first is None:
        return Next('done')
    if first.kind == 'review':
        return Next('review', first)
    if first.id.startswith('review-sample'):
        return Next('code', first)
    if first.stage == 'deck' and bare(first.id) == 'gate:deck-look':
        return Next('look', first)
    if first.stage == 'deck' and first.id != 'deck' and bare(first.id) != DECK_STEPS[-1]:
        mine = decks[workspace.split(first.artifact)[1]]
        if first.kind == 'gate':  # the runner's own gate: the core has none for it
            return Next('outline' if mine.waiting else 'gate', first)
        pending = (updates or {}).get(first.artifact)
        scoped = None
        if pending and bare(first.id) == 'deck-outline':
            scoped = pending.get('deck_request') or {
                'kind': 'revise', 'note': drafts.DECK_UPDATE, 'slides': [],
                'inputs': None, 'at': pending.get('at')}
        request = mine.kept.get('asked') or scoped or asked.get(first.artifact)
        it = workspace.label(first.artifact)
        if bare(first.id) == 'deck-outline' and mine.checking:
            first = replace(first, label=CHECKING[0].format(it=it),
                            doing=CHECKING[1].format(it=it))
        elif bare(first.id) == 'deck-review' and mine.rewording \
                or bare(first.id) == 'deck-repair' and fixing(mine):
            first = replace(first, label=FIXING[0].format(it=it),
                            doing=FIXING[1].format(it=it))
        elif bare(first.id) == 'deck-review' and len(mine.rounds) == 2 \
                and fixed(mine):
            # The review after the one pass of fixes looks again at what it flagged.
            first = replace(first, label=RECHECKING[0].format(it=it),
                            doing=RECHECKING[1].format(it=it))
        return Next(first.kind, first, request, {
            'deck-sections': mine.todo, 'deck-repair': mine.again}.get(bare(first.id), ()))
    if first.id == 'intake':
        if state['intake'] == 'not-started':
            return Next('stuck', first, why=MISSING_ANSWERS)
        first = gate_for('intake')  # someone changed the answers: they are put to the person
    if first.id in ('documents', 'deck'):
        return Next(first.id, first)  # a person's to do; the core has no gate for either
    if first.kind == 'gate':
        waiting = session.get('gate') == first.artifact and session.get('pending_question')
        return Next('wait' if waiting else 'gate', first)
    request = asked.get('research' if first.stage == 'research' else first.artifact)
    if first.kind == 'code':
        return Next('code', first, request)
    return Next('agent', first, request, found.todo if first.id == 'research' else ())


def deck_says(found: Survey) -> str:
    """What to say when the deck is all that is left and cannot be made here: what is
    missing, and what the person can do."""
    begun = any(found.state.get(workspace.qualify('deck', level), 'not-started')
                != 'not-started' for level in found.session['levels'] or [None])
    return (DECK_AGAIN if begun else DECK_LEFT).format(
        why=' '.join(found.missing or (NOT_LOOKED,)))


def subject(step: Step) -> str:
    """What a gate puts to the person, to read in the middle of a sentence."""
    it = workspace.label(step.artifact)
    return f'what {it} says' if bare(step.id) == 'gate:deck-outline' else it


def unmade(found: Survey) -> list[dict]:
    """The copies of approved files that are not made, or are behind their files. A copy
    of something not approved yet is not one: there is nothing to make it from."""
    return [entry for entry in found.copies if entry['state'] != 'made'
            and found.state.get(entry['artifact']) == 'approved']


def copies_say(found: Survey) -> str:
    """What to say of the copies that keep a training from being ready, or nothing."""
    for level in found.session['levels'] or [None]:
        brief = workspace.qualify('brief', level)
        if 'yoodli' in wanted(found.session) and found.state.get(brief) == 'approved' \
                and upload(found.copies, brief)[0] is None:
            return (' Yoodli needs a copy of the brief to upload, and none is made. Try the '
                    'copies again.')
    return ' A copy this training asked for is not made. Try the copies again.' \
        if unmade(found) else ''


def finished_says(report: dict, found: Survey | None = None) -> str:
    """What to say of a training whose index is written. `report` is what `index.readiness`
    returned. One that is not ready because of a copy says so, and what to do."""
    def things(count: int, verb: bool = False) -> str:
        words = f'{count} thing{"" if count == 1 else "s"}'
        return words + ((' is' if count == 1 else ' are') if verb else '')

    if not report['ready']:
        return ('Everything is made, but this training is not ready yet: '
                f"{things(len(report['blocking']), verb=True)} in the way."
                + (copies_say(found) if found else ''))
    if not report['limitations']:
        return 'This training is finished. Nothing is left out or limited.'
    return (f"This training is finished, with {things(len(report['limitations']))} left "
            'out or limited.')


# --- what a worker is told ---------------------------------------------------------------

@dataclass(frozen=True)
class Work:
    """One job for a worker: what it is told, and what its tools are set up with."""
    guidance: str
    task: str
    profile: str
    prepared: dict      # what worker_tools.prepare takes
    name: str = ''      # the name a draft is handed back under


def _about(root: Path, session: dict) -> str:
    """What the training is about, who it is for and what it is for."""
    said = answers(root)
    levels = session['levels']
    lines = [f"Topic: {said.get('topic') or session['title']}",
             f"Audience: {said.get('audience') or 'not given'}",
             f"Purpose: {said.get('purpose') or 'not given'}",
             'Levels: ' + (', '.join(levels) if levels else 'none; this is one training'),
             'Kind of brief: ' + ('competitive; the topic names the two sides compared'
                                  if session['settings']['brief_kind'] == 'competitive'
                                  else 'product'),
             f"Time limit: {said.get('time limit') or 'none given'}"]
    if session.get('guide_first') and 'brief' not in wanted(session):
        lines = [line for line in lines if not line.startswith('Kind of brief:')]
    names = {'document': 'learner guide', 'brief': 'reference brief', 'deck': 'slide deck',
             'scenario': 'practice scenarios', 'yoodli': 'Yoodli scenarios'}
    lines.append('Selected materials: ' + ', '.join(names[stage]
                 for stage in session['settings']['stages'] if stage in names))
    return '\n'.join(lines)


def _again(request: dict | None, earlier: str | None, error: str | None,
           answered: list[dict], thing: str, dated: bool = False, update: bool = False) -> str:
    """The part of a task that says why this job is being done again. `dated` says what
    the earlier draft was made from has changed since."""
    parts = []
    if update:
        parts.append(drafts.UPDATE_RULE)
    elif request and request.get('kind') == 'redesign':
        parts.append(REDESIGNED)
    elif request and request.get('kind') == 'revise':
        parts.append(f'You are revising an earlier draft. What the person asked for:\n\n'
                     f"{request.get('note') or ''}")
    elif request:
        note = f" They added:\n\n{request['note']}" if request.get('note') else ''
        parts.append(f'The person asked for {thing} to be made again from the start.{note}')
    elif dated and earlier:
        parts.append(f'What {thing} was made from has changed since the earlier draft, and '
                     'the person approved the change, so it is being made again. Keep what '
                     'still fits what your inputs say now, and change what does not.')
    if (request or dated or update) and earlier:
        parts.append(f'The earlier draft:\n\n{earlier}')
    if answered:
        asked = '\n\n'.join(f"Question: {item['question']}\nAnswer: {item['answer']}"
                            for item in answered)
        parts.append('A worker on this job asked the person before. Do not ask these '
                     f'again:\n\n{asked}')
    if error:
        parts.append(f'An earlier try at this job did not work: {error}\nTake care not to '
                     'end the same way.')
    return ''.join(f'\n\n{part}' for part in parts)


REDESIGNED = ('The person approved what this deck says before decks were drawn from a design, '
              'and has asked for it to be drawn again from one. The earlier draft below is '
              'what they approved. Keep its words where they still serve, shorten them only '
              'where a drawing now carries the meaning, moving the explanation into the '
              'notes, and propose how each slide is drawn.')


def _can_ask(answered: list[dict]) -> bool:
    return len(answered) < QUESTIONS


def _questions(text: str) -> str:
    """A research plan as its questions, one a line, or the text when it cannot be read."""
    try:
        return '\n'.join(f"- {item['id']}: {item['question']}"
                         for item in json.loads(text)['items'])
    except (ValueError, KeyError, TypeError):
        return text


def _titles(sources) -> str:
    return '\n'.join(f"- {source.get('title') or source.get('id')}" for source in sources)


def plan_work(root: Path, found: Survey, request: dict | None, error: str | None,
              answered: list[dict], sources=None, synthesis=False, asked=()) -> Work:
    """The job of drafting the research questions. `sources` is what `documents.sources`
    returned, for a training researched from documents the person supplied: the worker is
    told what they are, by title, and the plan it hands back lists them."""
    name, listed = 'research-plan', list((sources or ((), ()))[0])
    earlier = _read(root / PLAN)
    chosen = found.research_from
    if found.scope == 'supplied-only':
        allowed = ('only the documents the person supplied. Ask what these can answer, and '
                   f'give no question any search words:\n{_titles(listed)}')
    elif chosen.get('sites'):
        # Pages only from under the person's sites, unless the public web is chosen too.
        # Search words hold no slash, so a site: filter names the site's host alone.
        host = research_sites.shown(chosen['sites'][0]).partition('/')[0]
        allowed = (research_sites.scope_text(chosen) + ' Give each question search words '
                   'with a site: filter for the host of the listed site most likely to answer '
                   f'it, such as site:{host}.'
                   + (f' These documents the person supplied may be used too:\n{_titles(listed)}'
                      if listed else ''))
    elif listed:
        allowed = ('the public web, and these documents the person supplied. Ask what the '
                   f'documents can answer as well as what the web can:\n{_titles(listed)}')
    else:
        allowed = 'the public web.'
    task = ('Draft the research questions for this training.\n\n'
            f'{_about(root, found.session)}\n'
            f'Sources that may be used: {allowed}\n\n'
            f'Hand the questions back with submit_artifact under the name "{name}".'
            + _again(request, _questions(earlier) if earlier else None, error, answered,
                     'the questions'))
    if asked and not request:
        task += ('\n\nThe person asked these questions. Keep each in the plan, in their words:\n'
                 + '\n'.join('- ' + q for q in asked))
    scope = ('supplied-only' if found.scope == 'supplied-only'
             else research_sites.plan_scope(chosen))
    prepared = {'inputs': {'intake': _read(root / 'intake.md') or ''},
                'artifacts': {name: {'kind': 'research-plan', 'scope': scope,
                                     'sources': listed}},
                'ask': _can_ask(answered)}
    if synthesis:
        from runner import worker_tools
        prepared['artifacts'][name]['most'] = worker_tools.PLAN_MOST
    return Work(briefs.guidance('research-plan' if synthesis else 'research-plan-queue'), task, 'write', prepared, name)


FROM_FORM = 'Research plan: written from your form'


def plan_from_form(root: Path, found: Survey, asked) -> str:
    goal = answers(root).get('purpose') or found.session['title']
    asked = asked or [f'What do the supplied documents say that serves this goal: {goal}?']
    from runner import documents, worker_tools
    plan = dict(topic=answers(root).get('topic') or found.session['title'], purpose='planning',
                scope='supplied-only', sources=documents.sources(root)[0],
                items=[dict(id=f'question-{n}', question=text, public_query=None, claim=None)
                       for n, text in enumerate(asked, 1)])
    checked = worker_tools.check_research_plan(plan, most=worker_tools.PLAN_MOST)
    if checked['problems']:
        raise WorkspaceError(checked['problems'][0])
    return json.dumps(plan, indent=2, ensure_ascii=False) + '\n'


def question_work(root: Path, found: Survey, ident: str, request: dict | None,
                  error: str | None, sources=None) -> Work:
    """The job of researching one question. The documents the person supplied are offered
    to it before it starts. One that works from those alone has no web search and cannot
    fetch a page."""
    offered, only = list((sources or ((), ()))[1]), found.scope == 'supplied-only'
    query = found.research.queries.get(ident)
    sites = found.research_from.get('sites')
    task = ('Research this question for a training.\n\n'
            f'Question ID: {ident}\n'
            f'Question: {found.research.questions[ident]}\n'
            + (f'Search words to start from: {query}\n' if query else '')
            + ('Work only from the documents the person supplied, which are saved for you '
               'already.\n' if only else 'The documents the person supplied are saved for '
               'you already. Read them as well as the '
               + ('pages you save.\n' if sites else 'web.\n') if offered else '')
            # Where pages may come from, with the sites named, so the worker keeps to them.
            + (research_sites.scope_text(found.research_from) + '\n' if sites and not only
               else '')
            + f'\nThe training:\n{_about(root, found.session)}'
            + _again(None, None, error, [], 'the research'))
    if request and request.get('note'):
        task += ('\n\nThe person looked at the research and asked for this, which may or '
                 f"may not be about your question:\n\n{request['note']}")
    return Work(briefs.guidance('research-question'), task, 'write' if only else 'research',
                {'finding': ident, 'fetch': not only, 'ask': False, 'sources': offered})


def research_ids(root: Path) -> list[str]:
    """The identifiers the training's research defines: its findings, facts and sources, or
    its questions, which a slide may not show."""
    record = workspace.research_record(root) or {}
    found = [entry.get('id') for key in ('findings', 'facts', 'sources', 'items')
             for entry in record.get(key) or () if isinstance(entry, dict)]
    return sorted({str(ident) for ident in found if ident})


# Every downstream author receives the same evidence policy with the research.
RESEARCH_USE = (
    "Separate documented behavior, local configuration and hypothetical exercise assumptions. "
    "Use the sources that apply to the version, environment and audience in the brief. "
    "Keep conditions that change the learner's action with the claim. If applicability is "
    "unknown, teach the check or conditional decision, put setup details in instructor "
    "preflight, or omit the dependent claim. Do not resolve disagreement by date alone. "
    "Teach supplied positioning as positioning. A roadmap date is not released behavior. "
    "Respect decisions to exclude evidence. For claims included with warnings, keep the "
    "qualification wherever it affects a decision. Keep review bookkeeping and IDs in "
    "author notes, citations and provenance.")


def _research_brief(root: Path, record: dict) -> str:
    """The research brief as a writer is handed it. The banner over it tells every reader to
    preserve the check's warnings; here they are given as notes to the writer instead."""
    kept = [line for line in (root / 'research/brief.md').read_text().split('\n')
            if not line.startswith('> ')]
    text = re.sub(r'\n{3,}', '\n\n', '\n'.join(kept)).strip()
    review = record.get('creator_review') or {}
    notes = []
    for key, choice in (review.get('choices') or {}).items():
        note = ' '.join(str((review.get('notes') or {}).get(key) or '').split())
        if choice == 'include' and note and note not in [said for _, said in notes]:
            notes.append((key, note))
    if notes:
        text += ('\n\n## The check\'s notes on this research\n\nWritten to the researcher. '
                 'For each material warning, teach its condition, put it in instructor preflight, or omit the dependent claim. Record which in your review.\n\n'
                 + '\n'.join(f'- {key}: {note}' for key, note in notes))
    return text


def findings_text(root: Path) -> str:
    """The research as a worker reads it: each question's ID, verdict, summary and quotes."""
    record = workspace.research_record(root) or {'items': [], 'results': {}}
    if record.get('schema') == 2:
        heading = ('# Research with flags decided by an assistant\n\n'
                   if (record.get('creator_review') or {}).get('by') == 'assistant' else
                   '# Creator-approved research\n\n' if record.get('creator_review')
                   else '# Reviewed research handoff\n\n')
        return (heading + RESEARCH_USE + '\n\n' + _research_brief(root, record) + '\n\n'
                + json.dumps({'digest': record['digest'], 'findings': record['findings'],
                              'facts': record['facts'], 'sources': record['sources']}))
    lines = ['# Research findings', '',
             'Cite a finding by its ID. Only a supported finding can back a key point.', '']
    for item in record['items']:
        result = record['results'].get(item.get('id')) or {}
        lines += [f"## {item.get('id')}", '', f"Question: {item.get('question')}",
                  f"Verdict: {result.get('status', 'pending: it was not researched')}"]
        if result:
            lines += [f"Summary: {result.get('summary', '')}",
                      f"Limits: {result.get('limits', 'none')}"]
        for passage in result.get('evidence') or []:
            quote = ' '.join(str(passage.get('quote', '')).split())
            lines.append(f"Quoted from {passage.get('title')} ({research_contract.shown_origin(passage.get('origin'))}): "
                         f'"{quote}"')
        lines.append('')
    return '\n'.join(lines)


def approved_outline(root: Path) -> str | None:
    """The outline the person approved before research, as a blueprint's writer reads it:
    its sections in order with the objectives they kept. None for a training that had no
    such outline."""
    record = home.read_json(root / drafts.RECORD, {})
    outline = (record.get('outline_first') or {}).get('outline') \
        if isinstance(record, dict) else None
    if not isinstance(outline, dict) or not outline.get('sections'):
        return None
    lines = ['# The outline the person approved before research', '',
             'They read it, changed what they wanted and approved it. Its sections are the '
             'modules, in this order, and its objectives are the objectives. An objective '
             'listed under several sections is one objective that those modules all serve.', '',
             outline.get('overview') or '', '']
    for section in outline['sections']:
        lines += [f"## {section['title']} ({section['id']})", '']
        lines += [f'- {objective}' for objective in section['objectives']]
        for field, label in [('minutes', 'Minutes'), ('exclude', 'Leave out'), ('exercise', 'Learner task')]:
            if field in section:
                lines.append(f'{label}: {section[field]}')
        lines.append('')
    if outline.get('personal_questions'):
        lines += ['## What the person asked to have answered', '']
        lines += [f'- {question}' for question in outline['personal_questions']]
        lines.append('')
    return '\n'.join(lines)


def _text(root: Path, session: dict, name: str) -> str | None:
    """The text of one of a training's files, by the core's name for it."""
    return _read(root / workspace.artifact(root, session, name)['file'])


def _inputs(inputs: dict) -> str:
    """A job's inputs, named as a task names them."""
    names = [f'"{name}"' for name in inputs]
    return ', '.join(names[:-1]) + (' and ' if len(names) > 1 else '') + names[-1]


def person_outline(root: Path) -> str | None:
    """The person's own outline for this training, when the scan found one among their
    documents: the whole document, as the plan a blueprint builds. None when there is none
    or it can no longer be read."""
    record = home.read_json(root / drafts.RECORD, {})
    plan = (record.get('outline_first') or {}).get('plan') if isinstance(record, dict) else None
    try:
        text = research_contract.inside(root, str(plan['file'])).read_text(encoding='utf-8')
    except (KeyError, TypeError, OSError, ValueError):
        return None
    if not text.strip():
        return None
    return ('# The person\'s own outline for this training\n\n'
            f"From their document \"{plan.get('source')}\". It is their plan for the session, "
            'not a source to weigh: build it and fill it in.\n\n' + text[:60000])


DOCUMENTS = ("The person's own documents are saved for you as well: `list_inputs` names each "
             'one, `search_source` finds a word, a name or a figure in one, and `read_source` '
             'reads around it. They hold the exact figures, names, lists and examples behind '
             'the findings. Go to them for the specifics.\n')


SPECIFICS = ('A key point gives the number, the name, the price or the date its document '
             'gives, never a summary of it. Before you write a module, search their documents '
             'for its figures, named examples, comparisons and proof points, and put them in '
             'its key points and its `Example`. Where a finding covers the fact, cite the '
             'finding and take the exact figure from the document. A specific fact one of '
             'their own documents states, that no finding covers and none contradicts '
             'outright, is `[stated]`. Say in your notes which document each came from, and '
             'which you took where two of them disagree.\n')


def _documents(sources) -> list:
    """The person's documents as a writer is offered them: the readable ones research was
    given, to look a figure, a name or an example up in. Empty when there are none."""
    return list((sources or ((), ()))[1])


def blueprint_work(root: Path, found: Survey, step: Step, request: dict | None,
                   error: str | None, answered: list[dict], sources=None) -> Work:
    """The job of drafting one blueprint. The documents the person supplied are offered to
    it, as they are to research, so a key point can carry the figure its document gives."""
    session, name = found.session, 'blueprint'
    level = workspace.split(step.artifact)[1]
    own = sorted(workspace.split(scenario)[0].partition(':')[2]
                 for scenario in workspace.scenarios(root, session)['found']
                 if workspace.split(scenario)[1] == level)
    if 'scenario' not in session['settings']['stages']:
        practice = 'Practice scenarios are not wanted: leave the practice plan out.'
    elif own:
        practice = ('The person already has these practice scenarios: ' + ', '.join(own)
                    + '. List them in the practice plan.')
    else:
        practice = 'Practice scenarios are wanted: plan them.'
    inputs = {'intake': _read(root / 'intake.md') or '',
              'research findings': findings_text(root)}
    intent = practice_intent.descriptions(session) if 'scenario' in wanted(session) else None
    scenario_ids = None
    if intent:
        inputs['creator scenario descriptions'] = intent
        scenario_ids = sorted(set(own) | {row['id'] for row in practice_intent.of(session)['scenarios']})
        practice += (' Use exactly these scenario IDs: ' + ', '.join(scenario_ids)
                     + '. Cover every creator description once at this level; keep existing scenarios. '
                       'Fill in the details yourself. Do not add unrelated scenarios.')
    approved = approved_outline(root)
    if approved:
        inputs['approved outline'] = approved
    planned = person_outline(root)
    if planned:
        inputs['person outline'] = planned
    earlier = _earlier(root, session, level)
    if earlier:
        inputs['earlier levels'] = earlier
    offered = _documents(sources)
    task = (f'Draft {workspace.label(step.artifact)} for this training.\n\n'
            f'{_about(root, session)}\n'
            + (f'This blueprint is for level {level}.\n' if level else '')
            + f'{practice}\n\n'
            f'Your inputs are {_inputs(inputs)}.\n'
            + (('Use the supplied documents to check a specific example only when it serves the '
                'approved task. Include an exact figure, date or name only if changing it would '
                'change the learner’s choice. Rely on checked findings for factual claims.\n'
                if session.get('guide_first') else DOCUMENTS + SPECIFICS) if offered else '')
            + f'Hand the blueprint back with submit_artifact under the name "{name}".'
            + _again(request, _text(root, session, step.artifact), error, answered,
                     'the blueprint', found.state.get(step.artifact) == 'stale'))
    prepared = {'inputs': inputs,
                'artifacts': {name: {'kind': 'blueprint', 'level': level,
                                     'findings': session.get('findings'),
                                     **({'scenario_ids': scenario_ids} if scenario_ids is not None else {})}},
                'ask': _can_ask(answered), **({'sources': offered} if offered else {})}
    return Work(briefs.guidance('blueprint', level=level), task, 'write', prepared, name)


def _earlier(root: Path, session: dict, level: str | None) -> str | None:
    """What the levels below this one cover, for a guide that must not teach it again."""
    lines = []
    for earlier in session['levels'][:session['levels'].index(level)] if level else ():
        parsed = checks.parse_blueprint(
            _text(root, session, workspace.qualify('blueprint', earlier)) or '')
        lines += [f'## Level {earlier}', '', 'Assume the reader can already:', '']
        lines += [f"- {objective['text']}" for objective in parsed['objectives'].values()]
        lines.append('')
    return '\n'.join(lines) if lines else None


def _named_by(inputs: dict, naming: str | None) -> bool:
    """Give a writer the brand's rules for how the organisation and its products are
    named, when a brand is chosen. Says whether it did."""
    if naming:
        inputs['naming rules'] = naming
    return bool(naming)


def _update_inputs(root, session, name, inputs, update):
    if not update:
        return {}, None, False
    from runner import draft_jobs
    change = drafts.plan_change(root, session, name)
    plan_changed = bool(change['before']) and change['before'] != change['after']
    if plan_changed:
        inputs['plan change'] = 'Before:\n' + change['before'] + '\nAfter:\n' + change['after']
    spec = workspace.artifact(root, session, name)
    changed_inputs = list(dict.fromkeys([*drafts.input_of(root, session, name),
        *drafts._changed(root, session, name, spec['extras'])]))
    inputs['changed inputs'] = ', '.join(
        f'the {drafts.what(key)}' if key.startswith('setting:') else workspace.label(key)
        for key in changed_inputs)
    file = root / workspace.artifact(root, session, name)['file']
    material = file.read_text(encoding='utf-8')
    codec = drafts.codec_of(name)
    draft = codec.split(material)
    changed = drafts.scoped_update(root, session, name, change, draft)
    untouched = ({section['heading']: section['text'] for section in draft['sections']
                  if section['id'] not in changed} if changed is not None else {})
    covers = [cover for section in draft['sections'] for cover in section.get('covers', ())]
    findings = [item for section in draft['sections'] for item in section.get('findings', ())]
    if changed is None:
        research = workspace.research_record(root) or {}
        items = research.get('findings') if research.get('schema') == 2 else research.get('items')
        findings.extend(items.keys() if isinstance(items, dict) else
                        (item['id'] for item in (items or ()) if item.get('id')))
    section = {'covers': covers, 'findings': findings, 'text': material}
    handed, _ = draft_jobs.references(root, session, draft, section, change['after'])
    inputs['supplied references'] = json.dumps(handed)
    return untouched, {'material': material, 'references': handed,
                       'names': draft_jobs.intake_names(root)}, plan_changed


def _case_inputs(inputs):
    case = checks.teaching_plan.sections(inputs['blueprint']).get('Shared case')
    if case:
        inputs['Shared case for all materials'] = '\n'.join(case)


def document_work(root: Path, found: Survey, step: Step, request: dict | None,
                  error: str | None, answered: list[dict], naming: str | None = None, update=False) -> Work:
    """The job of writing one learner guide, from its level's blueprint and the research."""
    session, name = found.session, 'document'
    level = workspace.split(step.artifact)[1]
    blueprint = _text(root, session, workspace.qualify('blueprint', level)) or ''
    inputs = {'intake': _read(root / 'intake.md') or '', 'blueprint': blueprint,
              'research findings': findings_text(root)}
    _case_inputs(inputs)
    earlier = _earlier(root, session, level)
    if earlier:
        inputs['earlier levels'] = earlier
    untouched, update_check, plan_changed = _update_inputs(root, session, step.artifact, inputs, update)
    named = _named_by(inputs, naming)
    task = (f'Write {workspace.label(step.artifact)} for this training.\n\n'
            f'{_about(root, session)}\n'
            + (f'This guide is for level {level}.\n' if level else '')
            + f'\nYour inputs are {_inputs(inputs)}.\n'
            f'Hand the guide back with submit_artifact under the name "{name}".'
            + _again(request, _text(root, session, step.artifact), error, answered,
                     'the guide', found.state.get(step.artifact) == 'stale' or update, plan_changed))
    prepared = {'inputs': inputs,
                'artifacts': {name: {'kind': 'document', 'blueprint': blueprint,
                                     **({'untouched': untouched, 'update_check': update_check} if update else {})}},
                'ask': _can_ask(answered)}
    return Work(briefs.guidance('document', level=level, naming=named), task, 'write',
                prepared, name)


def brief_work(root: Path, found: Survey, step: Step, request: dict | None,
               error: str | None, answered: list[dict], naming: str | None = None, update=False) -> Work:
    """The job of writing one brief, of the kind the training asks for."""
    session, name = found.session, 'brief'
    level, kind = workspace.split(step.artifact)[1], session['settings']['brief_kind']
    inputs = {'intake': _read(root / 'intake.md') or '',
              'blueprint': _text(root, session, workspace.qualify('blueprint', level)) or '',
              'research findings': findings_text(root)}
    untouched, update_check, plan_changed = _update_inputs(root, session, step.artifact, inputs, update)
    named = _named_by(inputs, naming)
    task = (f'Write {workspace.label(step.artifact)} for this training. It is a {kind} '
            f'brief.\n\n{_about(root, session)}\n'
            + (f'This brief is for level {level}.\n' if level else '')
            + f'\nYour inputs are {_inputs(inputs)}.\n'
            f'Hand the brief back with submit_artifact under the name "{name}".'
            + _again(request, _text(root, session, step.artifact), error, answered,
                     'the brief', found.state.get(step.artifact) == 'stale' or update, plan_changed))
    prepared = {'inputs': inputs,
                'artifacts': {name: {'kind': 'brief', 'brief_kind': kind,
                                     'findings': session.get('findings'),
                                     **({'untouched': untouched, 'update_check': update_check} if update else {})}},
                'ask': _can_ask(answered)}
    return Work(briefs.guidance('brief', level=level, kind=kind, naming=named), task,
                'write', prepared, name)


def _mode(mode: str | None) -> str:
    """A practice mode there is a reference for: the default when none is stated."""
    return mode if mode in checks.MODES else checks.MODES[0]


def scenario_work(root: Path, found: Survey, step: Step, request: dict | None,
                  error: str | None, answered: list[dict], naming: str | None = None) -> Work:
    """The job of drafting one practice scenario the blueprint's practice plan names, or of
    laying out one the person wrote, in their own words, because they asked for that."""
    session, name = found.session, 'scenario'
    base, level = workspace.split(step.artifact)
    ident = base.partition(':')[2]
    named = (found.practice.get(level) or {}).get(ident) or {}
    earlier = _text(root, session, step.artifact)
    own = step.artifact in found.own and earlier is not None
    mode = _mode(checks.parse_scenario(earlier)['mode'] if own else named.get('mode'))
    inputs = {'intake': _read(root / 'intake.md') or '',
              'blueprint': _text(root, session, workspace.qualify('blueprint', level)) or ''}
    brief = (_text(root, session, workspace.qualify('brief', level))
             if 'brief' in wanted(session) else None)
    _case_inputs(inputs)
    if brief:
        inputs['brief'] = brief
    intent = practice_intent.descriptions(session, ident)
    if intent and not own:
        inputs['creator scenario description'] = intent
    inputs['mode reference'] = briefs.mode(mode)
    ruled = _named_by(inputs, naming)
    about = (f'{_about(root, session)}\n'
             + (f'This scenario is for level {level}.\n' if level else '')
             + f'Scenario ID: {ident}\nMode: {mode}\n'
             + (f"The practice plan says of it: {named['plan']}\n" if named.get('plan')
                else '')
             + ('' if brief else 'This training has no brief. Keep product facts to what '
                'the blueprint\'s key points say.\n')
             + f'\nYour inputs are {_inputs(inputs)}.\n'
             f'Hand the scenario back with submit_artifact under the name "{name}".')
    if own:
        asked = (request or {}).get('note')
        task = ('Lay out a practice scenario the person wrote themselves. They asked for '
                'it to be laid out under the headings a scenario needs. Keep their wording, '
                'as your guidance says under "When the scenario is the person\'s own".\n\n'
                + about + (f'\n\nWhat they asked for:\n\n{asked}' if asked else '')
                + f'\n\nTheir scenario, as they wrote it:\n\n{earlier}'
                + _again(None, None, error, answered, 'the scenario'))
    else:
        task = (f'Draft {workspace.label(step.artifact)} for this training.\n\n' + about
                + _again(request, earlier, error, answered, 'the scenario'))
    prepared = {'inputs': inputs,
                'artifacts': {name: {'kind': 'scenario', 'label': base,
                                     'mode': named.get('mode')}},
                'ask': _can_ask(answered)}
    return Work(briefs.guidance('scenario', naming=ruled), task, 'write', prepared, name)


def yoodli_facts(profile: dict) -> str:
    """The Yoodli profile as a worker reads it. Every fact about Yoodli a worker may state
    comes from here, so that they all come from the one file that records them."""
    limits, agent = profile.get('limits') or {}, profile.get('roleplay_agent') or {}
    assets = profile.get('ai_assets') or {}

    def limit(key: str) -> str:
        return f"{(limits.get(key) or {}).get('value', 0):,}"

    lines = ['# Yoodli field data', '',
             'Types: ' + ', '.join(profile.get('types') or ()) + '.',
             'The type for each mode: ' + '; '.join(
                 f'{mode} is {kind}' for mode, kind in (profile.get('mode_types') or {}).items())
             + '.',
             'Persona fields: ' + ', '.join(profile.get('persona_fields') or ()) + '.',
             'Types that need a persona: '
             + ', '.join(profile.get('persona_required_types') or ()) + '.',
             'Goal types: ' + ', '.join(profile.get('goal_types') or ()) + '.',
             '', '## Limits', '',
             f"- Context: {limit('context_chars')} characters",
             f"- Personas: {limit('personas_max')}",
             f"- A goal's Explanation: {limit('goal_explanation_chars')} characters",
             f"- A goal's Achieved: {limit('goal_achieved_chars')} characters",
             f"- A goal's Missed: {limit('goal_missed_chars')} characters"]
    if any((entry or {}).get('verified') is None for entry in limits.values()):
        lines += ['', 'These limits and the field names are provisional. They come from '
                  "Yoodli's public help pages and have not all been confirmed in its live "
                  'builder.']
    lines += ['', '## The agent that drafts a roleplay', '',
              f"- It takes up to {agent.get('files_max')} files and {agent.get('urls_max')} "
              'public address.',
              '- It drafts: ' + ', '.join(agent.get('drafts') or ()) + '.',
              '- It ' + ('can' if agent.get('creates_custom_goals') else 'cannot')
              + ' create new custom goals.',
              '- It ' + ('can edit existing roleplays.' if agent.get('edits_existing_roleplays')
                         else 'creates new roleplays only.'),
              '', '## What each part needs', '']
    lines += [f"- {entry.get('for')}: {entry.get('needs')}."
              for entry in profile.get('prerequisites') or ()]
    lines += ['', '## The knowledge file', '',
              '- Strict mode ' + ('uses more' if assets.get('strict_mode_uses_more_capacity')
                                  else 'does not use more') + " of the roleplay's capacity.",
              '- A PDF ' + ('can' if assets.get('pdf_can_be_shown_to_user') else 'cannot')
              + ' also be shown to the learner.',
              '- These cannot be shown to the learner: '
              + ', '.join(assets.get('show_to_user_disabled_for') or ()) + '.', '']
    return '\n'.join(lines)


def upload(copies, brief: str) -> tuple[dict | None, str | None]:
    """The copy of a brief there is to give Yoodli: its Google Doc when one is made, else
    its Word file. With neither, why not, when a reason was kept."""
    own = [entry for entry in copies if entry['artifact'] == brief]
    made = sorted((entry for entry in own if entry['state'] == 'made'),
                  key=lambda entry: entry['kind'] != 'google')
    if made:
        return made[0], None
    return None, next((entry['problem'] for entry in own if entry.get('problem')), None)


def _objectives(parsed: dict, named: dict) -> str:
    lines = ['# The objectives', '']
    lines += [f"- {ident}: {objective['text']} [{objective['level']}]"
              for ident, objective in parsed['objectives'].items()]
    if named.get('objectives'):
        lines += ['', 'The practice plan gives this scenario: '
                  + ', '.join(named['objectives']) + '.']
    return '\n'.join(lines) + '\n'


def yoodli_work(root: Path, found: Survey, step: Step, request: dict | None,
                error: str | None, answered: list[dict]) -> Work:
    """The job of laying one approved scenario out in Yoodli's fields."""
    session, name = found.session, 'yoodli'
    base, level = workspace.split(step.artifact)
    ident = base.partition(':')[2]
    scenario = _text(root, session, workspace.qualify(f'scenario:{ident}', level)) or ''
    parsed = checks.parse_blueprint(
        _text(root, session, workspace.qualify('blueprint', level)) or '')
    profile = home.read_json(workspace.profile_for(root), None)
    mode = _mode(checks.parse_scenario(scenario)['mode'])
    inputs = {'scenario': scenario,
              'brief': _text(root, session, workspace.qualify('brief', level)) or '',
              'objectives': _objectives(parsed, (found.practice.get(level) or {})
                                        .get(ident) or {}),
              'Yoodli field data': yoodli_facts(profile if isinstance(profile, dict) else {}),
              'mode reference': briefs.mode(mode)}
    intent = practice_intent.descriptions(session, ident)
    if intent:
        inputs['creator scenario description'] = intent + '\nThe approved scenario is authoritative. Keep its scope and facts when laying out Yoodli fields.\n'
    copy, why = upload(found.copies, workspace.qualify('brief', level))
    if copy is None:
        ready = ('No copy of the brief is ready to upload'
                 + (f': {why}' if why else '.') + ' Name no file under AI assets.')
    elif copy['kind'] == 'google':
        ready = ("The copy of the brief to upload is its Google Doc, downloaded from Google "
                 'as a PDF.')
    else:
        ready = f"The copy of the brief to upload is its Word file, {copy['link']}."
    task = (f'Lay {workspace.label(step.artifact.replace("yoodli:", "scenario:", 1))} out '
            f'for Yoodli.\n\n{_about(root, session)}\n'
            + (f'This scenario is for level {level}.\n' if level else '')
            + f'Scenario ID: {ident}\nMode: {mode}\n{ready}\n'
            f'\nYour inputs are {_inputs(inputs)}.\n'
            f'Hand the layout back with submit_artifact under the name "{name}".'
            + _again(request, _text(root, session, step.artifact), error, answered,
                     'the layout', found.state.get(step.artifact) == 'stale'))
    prepared = {'inputs': inputs,
                'artifacts': {name: {'kind': 'yoodli', 'label': base, 'profile': profile,
                                     'scenario': scenario,
                                     'objectives': sorted(parsed['objectives'])}},
                'ask': _can_ask(answered)}
    return Work(briefs.guidance('yoodli'), task, 'write', prepared, name)


# --- what a deck's workers are told ------------------------------------------------------

def _told(root: Path, mine: Deck, name: str) -> str:
    """Something the brand step read for a deck's workers, by its file's name."""
    brand = mine.built.get('brand') or {}
    return _read(place(root, mine.level, WORK) / str(brand.get('told')) / name) or ''


def reading_file(name: str) -> str:
    """Where one piece of the slides tool's guidance is kept, beside what else the brand
    step read for a deck's workers."""
    return 'reading/' + re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') + '.txt'


def _brand_for_workers(root: Path, mine: Deck) -> tuple[str, ...]:
    """What of the brand's own a deck's composers and its design's writer are handed: the
    worker guidance its slides entry asks be forwarded unchanged, else its DESIGN.md."""
    return deck_flow.for_workers(bool(_told(root, mine, reading_file(BRAND_WORKER)).strip()))


def _read_also(root: Path, mine: Deck, inputs: dict, names) -> None:
    """Add the pieces of the slides tool's guidance a worker needs to its inputs, in the
    order given. One the installed tool does not have is left out."""
    for name in names:
        text = _told(root, mine, reading_file(name))
        if text.strip() and name not in inputs:
            inputs[name] = text


def contract(root: Path, mine: Deck) -> Path:
    """Where a deck's exported brand contract is, on this computer."""
    return place(root, mine.level, WORK) / str((mine.built.get('brand') or {})
                                               .get('contract'))


def look_of(root: Path, mine: Deck) -> dict:
    """What a deck is drawn in: the look the person chose for it, with its direction and
    house style, else the direction its brand gives, else nothing, and the deck has the
    fallback."""
    chosen = looked(mine.kept, workspace.sha256_file(place(root, mine.level, OUTLINE)))
    if chosen and chosen.get('direction'):
        return {'direction': chosen['direction'], 'house': list(chosen.get('house') or ()),
                'layouts': dict(chosen.get('layouts') or {})}
    default = deck_direction.default_look(contract(root, mine))
    if default:
        return {key: default[key] for key in ('direction', 'house', 'layouts')}
    given = deck_direction.of_file(contract(root, mine))
    return {'direction': given} if given else {}


def looked(kept: dict, said: str | None) -> dict | None:
    """The look the person chose for a deck, for what it says now, or None."""
    chosen = (kept.get('look') or {}).get('chosen') if isinstance(kept, dict) else None
    return chosen if isinstance(chosen, dict) and said and chosen.get('outline') == said \
        else None


def look_view(root: Path, found: Survey, level: str | None) -> dict | None:
    """What the page shows of a deck's looks: each look the brand drew, with its picture's
    number and what it is for, the brand's default, whether there is a sheet of them all,
    how they were rendered, and the one chosen. None while there are none to show."""
    mine = (found.decks or {}).get(level)
    if mine is None:
        return None
    shown = mine.built.get('look') or {}
    said = workspace.sha256_file(place(root, level, OUTLINE))
    chosen = looked(mine.kept, said)
    if shown.get('outline') != said or not (shown.get('looks') or shown.get('failed')):
        return None
    waiting = found.next.kind == 'look' and workspace.split(found.next.step.artifact)[1] \
        == level
    notes = [deck_flow.LOOK_FAILED.format(why=shown['failed'])] if shown.get('failed') \
        else [shown['says']] if shown.get('says') else []
    return {'level': level, 'artifact': mine.name, 'waiting': waiting,
            'failed': bool(shown.get('failed')),
            'default': shown.get('default'), 'sheet': bool(shown.get('sheet')),
            'looks': [{key: look.get(key) for key in ('id', 'name', 'useWhen', 'number')}
                      for look in shown.get('looks') or ()],
            'notes': notes,
            'chosen': ({key: chosen.get(key) for key in ('id', 'name', 'words', 'by', 'shown')}
                       if chosen else None)}


def look_picture(root: Path, level: str | None, number: int) -> Path:
    """Where one look's picture is, by its number, or the sheet of them all for 0."""
    shown = read_built(root, level).get('look') or {}
    folder = place(root, level, WORK) / str(shown.get('folder'))
    return folder / (SHEET if number == 0 else f'{number}.png')


def naming_rules(root: Path, mine: Deck) -> str | None:
    """How the brand names the organisation and its products, from a deck's own export."""
    return _read(place(root, mine.level, WORK) / str((mine.built.get('brand') or {})
                                                     .get('voice')))


def outline_work(root: Path, found: Survey, step: Step, request: dict | None,
                 error: str | None, answered: list[dict], designed: bool = False,
                 icons: bool = False, sources=None) -> Work:
    """The job of writing what one deck says: its outline, from the handoff, the
    blueprint, the guide and the research findings, with the person's own documents offered
    for the figures and names behind them. When `designed`, the worker proposes how each
    slide is drawn as well, and hands both in together; with `icons`, it names each icon by
    its ID in the brand's library, which it may search."""
    session, name = found.session, 'outline'
    level = workspace.split(step.artifact)[1]
    mine = found.decks[level]
    blueprint = _text(root, session, workspace.qualify('blueprint', level)) or ''
    inputs = {'handoff': _read(place(root, level, HANDOFF)) or '',
              'outline contract': _told(root, mine, 'outline-contract.txt')}
    _read_also(root, mine, inputs, [*DRAFTING, *(DESIGNING if designed else ()),
                                    *_brand_for_workers(root, mine)])
    inputs['blueprint'] = blueprint
    _case_inputs(inputs)
    guide = (_text(root, session, workspace.qualify('document', level))
             if 'document' in wanted(session) else None)
    if guide:
        inputs['learner guide'] = guide
    inputs['research findings'] = findings_text(root)
    _named_by(inputs, naming_rules(root, mine))
    said = [finding for finding in ((mine.last or {}).get('review') or {}).get('findings')
            or () if finding['about'] in deck.JUDGED[1:]] if request else []
    # Taken back after a review against the design: what was found there, as it was found.
    back = returned(mine) if request else None
    said += [finding for finding in (back or {}).get('findings') or ()
             if (finding.get('slide'), finding.get('note'))
             not in {(seen['slide'], seen['note']) for seen in said}]
    taught = any(finding.get('about') == deck.JUDGED[2] for finding in said)
    earlier = _read(place(root, level, OUTLINE))
    if earlier and designed and _read(place(root, level, DESIGN)):
        earlier = ('The outline:\n\n' + earlier.rstrip('\n') + '\n\nThe proposal made from '
                   'it and its design:\n\n' + _read(place(root, level, DESIGN)))
    offered = _documents(sources)
    dated = bool(earlier) and (mine.kept.get('outline') or {}).get('from') != made_from(
        root, session, step.artifact)
    task = (f'Write what {workspace.label(step.artifact)} says: its outline'
            + (', and how each slide is drawn: its design' if designed else '') + '.\n\n'
            f'{_about(root, session)}\n'
            + (f'This deck is for level {level}.\n' if level else '')
            + DELIVERED[delivery_of(session)] + '\n'
            + f'\nYour inputs are {_inputs(inputs)}.\n'
            + (DOCUMENTS if offered else '')
            + ('Hand the outline in with its design, together, with submit_outline.'
               if designed else 'Hand the outline in with submit_outline.')
            + _again(request, earlier, error, answered, 'the outline', dated)
            + ('\n\nWhen the slides were drawn, a review found these things about what '
               + ('they say, or how they were approved to teach. Put right the ones the '
                  "person's request covers, in the outline or in the design:\n\n" if taught else
                  'they say. Put right the ones the person\'s request covers:\n\n')
               + '\n'.join(f"- {finding['slide']}: {finding['note']}" for finding in said)
               if said else ''))
    frozen, previous = {}, None
    if request and 'slides' in request and earlier:
        previous = json.loads(_read(place(root, level, OUTLINE)))
        selected = set(request['slides'])
        frozen = {slide['id']: slide for slide in deck.slides_of(previous)
                  if slide.get('id') not in selected}
        inputs['slides to word again'] = '\n'.join(request['slides'])
    prepared = {'inputs': inputs,
                'artifacts': {name: {'kind': 'outline', 'brand': str(contract(root, mine)),
                                     'blueprint': blueprint, 'design': designed,
                                     'delivery': delivery_of(session),
                                     'known': research_ids(root),
                                     **({'frozen': frozen, 'previous': previous} if previous else {}),
                                     **({'icons': True} if designed and icons else {})}},
                'ask': _can_ask(answered), **({'sources': offered} if offered else {})}
    return Work(briefs.guidance('deck-outline', design=designed, icons=designed and icons),
                task, 'write', prepared, name)


def fixed(mine: Deck) -> bool:
    """Whether the one automatic pass of fixes put anything right in what a deck was drawn
    from now: a slide drawn again, or its words corrected."""
    fix = mine.kept.get('fix_pass') or {}
    return fix.get('start') == mine.start.get('folder') and bool(
        fix.get('slides') or (fix.get('words') or {}).get('slides'))


def fixing(mine: Deck) -> bool:
    """Whether the sections a deck draws again now are the one automatic pass of fixes its
    review queued, not a change the person asked for."""
    return any(note.get('by') == 'review' and note.get('status') in ('waiting', 'drawing')
               for note in mine.kept.get('notes') or ())


CHECK_TASK = (
    'Check the slide text of {it} before anyone is shown it, and correct it yourself. '
    'Another worker wrote it from the same inputs you have; it is below as the earlier '
    'draft. Read every slide against the blueprint, the learner guide and the research '
    'findings it was written from, and against these questions:\n\n{questions}\n\n'
    'Correct what you find, once: a wrong or unsupported fact, wording that disagrees with '
    'the blueprint or the guide, a typo, text that is too long for its slide, a slide that '
    'does not serve its objective. Keep the source and scope of [stated] claims explicit. Keep every slide ID, the order and whatever is already '
    'right exactly as it is. Then hand in the whole corrected text'
    '{designed} with submit_outline, even when you changed nothing. List no findings: the '
    'person is shown only the corrected text.\n\n'
    'Do not ask the person about anything you can look up in your inputs or put right '
    'yourself. Ask only for what is theirs to decide: what they intend, a fact your inputs '
    'do not hold, or a choice between options that are each valid.')
TEXT_QUESTIONS = (
    'Is every fact, figure and name on the slide in the blueprint, the guide, the findings or '
    "the person's own documents, and stated the way they state it?",
    'Does each slide make one point, and does its title say that point?',
    'Does the text fit its slide: within the word budget, with no sentence that could be shorter?',
    'Is the wording consistent from slide to slide: the same name for the same thing?',
    'Is the spelling and grammar right?',
    'Does every objective have a slide that teaches it, and every content slide an objective?',
    'Rehearse each task in slide order from the visible evidence, speaker notes and supplied '
    'materials. Can a learner commit before the first reveal and cite the observation that '
    'supports the action? Remove author-facing questions and answer leaks.',
    'Can an instructor actually show or run every promised demo? Locate the supplied prop '
    'or include a labeled simulated transcript on the slide and the expected output in notes. '
    'For a hands-on lab, walk through prerequisites, commands, expected output and recovery.',
    'Allow time to read, attempt, hear reasoning and debrief. Explain why a plausible '
    'alternative fails and what changed evidence would change the answer. Shorten the '
    'teaching or task if response and feedback cannot fit the allotted minutes.')


def outline_check_work(root: Path, found: Survey, step: Step, error: str | None,
                       answered: list[dict], designed: bool = False,
                       icons: bool = False, sources=None) -> Work:
    """The job of checking what one deck says, by a second worker, once: it reads the text
    against what it was written from and hands in the corrected text in its place."""
    made = outline_work(root, found, step, None, None, [], designed, icons, sources)
    level = workspace.split(step.artifact)[1]
    earlier = _read(place(root, level, OUTLINE)) or ''
    if designed and _read(place(root, level, DESIGN)):
        earlier = ('The outline:\n\n' + earlier.rstrip('\n') + '\n\nThe proposal made from '
                   'it and its design:\n\n' + _read(place(root, level, DESIGN)))
    task = (CHECK_TASK.format(
        it=workspace.label(step.artifact),
        questions='\n'.join(f'{number}. {question}' for number, question
                            in enumerate(TEXT_QUESTIONS, start=1)),
        designed=' and its design, together,' if designed else '')
        + f"\n\nYour inputs are {_inputs(made.prepared['inputs'])}."
        + ('\n' + DOCUMENTS.rstrip('\n') if made.prepared.get('sources') else '')
        + f'\n\nThe earlier draft:\n\n{earlier}'
        + _again(None, None, error, answered, 'the slide text'))
    return replace(made, task=task, prepared={**made.prepared, 'ask': _can_ask(answered)})


REWORD_TASK = (
    'Correct the slide text of {it} where its review found it wrong. The slides were drawn '
    'and reviewed, and your input "what the review found" lists what the review found wrong '
    'with what some slides say. The slide text as it stands is below as the earlier draft.'
    '\n\nCorrect each thing yourself, once, where the correction is one you can make or look '
    'up in your inputs: a typo, text too long for its slide, wording that disagrees with the '
    'blueprint, the learner guide or the research findings, a fact stated otherwise than its '
    'source states it. Where putting a slide right would take the person, because it turns '
    'on what they intend, on a fact your inputs do not hold, or on a choice between options '
    'that are each valid, leave that slide exactly as it is: it is kept as a note for them.'
    '\n\nChange only the slides named there, and copy every other slide exactly. Keep every '
    'slide ID, its kind and the order, and add or remove no slide. Hand in the whole slide '
    'text with submit_outline, even when you changed nothing. Nobody answers questions in '
    'this job.')


def reword_work(root: Path, found: Survey, step: Step, findings: list[dict],
                error: str | None) -> Work:
    """The job of correcting what a drawn deck says where its review found it wrong, by a
    worker that is given only the words: the slides `findings` name may change, and every
    other slide is copied. How each changed slide is drawn follows from its words, in the
    engine."""
    made = outline_work(root, found, step, None, None, [], False)
    level = workspace.split(step.artifact)[1]
    earlier = _read(place(root, level, OUTLINE)) or ''
    previous = json.loads(earlier)
    named = {finding['slide'] for finding in findings}
    frozen = {slide['id']: slide for slide in deck.slides_of(previous)
              if slide.get('id') not in named}
    inputs = {**made.prepared['inputs'], 'what the review found': '\n'.join(
        f"- {finding['slide']} (slide {finding.get('number')}): {finding.get('note') or ''}"
        + (f" Suggested: {finding['fix']}" if finding.get('fix') else '')
        for finding in findings)}
    spec = {**made.prepared['artifacts'][made.name], 'design': False, 'frozen': frozen,
            'previous': previous}
    spec.pop('icons', None)
    task = (REWORD_TASK.format(it=workspace.label(step.artifact))
            + f'\n\nYour inputs are {_inputs(inputs)}.'
            + f'\n\nThe earlier draft:\n\n{earlier}'
            + _again(None, None, error, [], 'the slide text'))
    return replace(made, guidance=briefs.guidance('deck-outline', design=False, icons=False),
                   task=task, prepared={**made.prepared, 'inputs': inputs, 'ask': False,
                                        'artifacts': {made.name: spec}})


def numbered(ident: str | None) -> int:
    """A section's number, from its ID: `section-2` is 2."""
    if not isinstance(ident, str) or not SECTION.match(ident):
        raise WorkspaceError('A section is named section-1, section-2 and so on.')
    return int(ident.rpartition('-')[2])


def section_work(root: Path, found: Survey, step: Step, section: str, error: str | None,
                 how: dict) -> Work:
    """The job of drawing one section of a deck, or of drawing it again after a review.
    `how` is how its previews are taken, as `worker_tools.render` takes it."""
    level = workspace.split(step.artifact)[1]
    mine, name = found.decks[level], 'section'
    work, start = place(root, level, WORK), mine.start
    folder, number = work / start['folder'], numbered(section)
    whole = home.read_json(folder / 'given' / 'outline.json', {})
    # A deck drawn from its approved design is built against it, a section at a time.
    design = home.read_json(folder / APPROVED_DESIGN, None) if start.get('design') else None
    bound = {'design': str(design_project(root, level, start.get('design'))), 'section': True} \
        if design is not None else {}
    ids = next(listed['slides'] for listed in start['sections'] if listed['id'] == section)
    # A deck whose tool keeps its assets: what its composer may list, and may ask the tool
    # for, which is generated art for its own slides drawn as generated art.
    if design is not None and start.get('assets') is not None:
        bound['assets'] = {
            'project': bound['design'], **({'icons': start['icons']} if start.get('icons')
                                           else {}),
            'generated': {candidate['asset']: candidate['slide']
                          for candidate in deck.candidates(design)
                          if candidate['kind'] == 'generated' and candidate['slide'] in ids
                          and _family(design, candidate['slide']) == 'generated-art'}}
    inputs = {'brief': _read(folder / 'given' / f'{section}.md') or '',
              'composition contract': _told(root, mine, 'compose-contract.txt')}
    relations = [slide.get('relation') for slide in deck.slides_of(whole)
                 if slide.get('id') in ids and isinstance(slide.get('relation'), str)]
    _read_also(root, mine, inputs, [*_brand_for_workers(root, mine), *COMPOSING, *(
        slides_tool.example(relation) for relation in sorted(set(relations)))])
    again, look = section in mine.again, []
    task = (f'Draw section {number} of {workspace.label(step.artifact)}: the slides in your '
            f'input "brief".\n\nYour inputs are {_inputs(inputs)}.\n'
            'Hand the section in with submit_section.')
    notes = [note for note in mine.kept.get('notes') or ()
             if note.get('section') == section and note.get('status') in ('waiting', 'drawing')]
    frozen = {}
    if notes:
        drawn = (mine.built.get('sections') or {}).get(section) or {}
        earlier = _read(work / str(drawn.get('file'))) or ''
        old = json.loads(earlier)
        changed = {note['slide'] for note in notes}
        frozen = {slide['id']: slide for slide in old.get('slides') or ()
                  if slide.get('id') not in changed}
        inputs['your earlier section'] = earlier
        if all(note.get('by') == 'review' for note in notes):
            # The one automatic pass of fixes after the review: nobody asked for these.
            inputs['what the review found'] = '\n'.join(
                f"{note['slide']}: {note['note']}" for note in notes)
            task = (f'Draw section {number} again. It was drawn, rendered and reviewed, and '
                    'the review found the things in "what the review found" wrong on the '
                    'slides it names. Put each right, and look at each slide again before '
                    'you hand it in. Keep the approved words of a slide, unless what is said '
                    'of it gives its updated words: then use exactly those. Copy every other '
                    'slide in your section exactly, including its drawing.')
        else:
            inputs['what the person asked'] = '\n'.join(
                f"{note['slide']}: {note['note']}" for note in notes)
            task = (f'Draw section {number} again. The person asked for the changes in '
                    '"what the person asked", on the slides it names. Copy every other slide '
                    'in your section exactly, including its drawing.')
    elif again:
        drawn = (mine.built.get('sections') or {}).get(section) or {}
        slides = [slide for slide in mine.last['slides'] if slide['id'] in ids]
        inputs['what the review found'] = deck.told(mine.last['review']['findings'], slides,
                                                    deck.round_questions(mine.last))
        inputs['your earlier section'] = _read(work / str(drawn.get('file'))) or ''
        look = [{**{key: slide[key] for key in ('number', 'id', 'title')},
                 'image': str(place(root, level, SHOTS) / f"{slide['number']}.png")}
                for slide in slides]
        task = (f'Draw section {number} of {workspace.label(step.artifact)} again. It was '
                'drawn, rendered and reviewed, and the review found things wrong with how '
                'some of its slides are drawn. Your input "what the review found" lists '
                'them, "your earlier section" is what was drawn, and look_at_slide shows '
                'each slide as the reviewer saw it. Put right what was found and leave '
                f'alone what works.\n\nYour inputs are {_inputs(inputs)}.\n'
                'Hand the section in with submit_section.')
    task += _again(None, None, error, [], 'the section')
    # Drawn again after a review against the design: what drawing cannot put right is named.
    beyond = again and not notes and design is not None and start.get('review') == JUDGED
    prepared = {'inputs': inputs, 'ask': False, 'look': look,
                'artifacts': {name: {'kind': 'section', 'brand': str(contract(root, mine)),
                                     **deck.fixed(whole, ids, number, design),
                                     'previews': deck.PREVIEWS, **how, **bound,
                                     **({'frozen': frozen} if notes else {}),
                                     **({'outline': str(folder / TOOL_OUTLINE)}
                                        if (folder / TOOL_OUTLINE).is_file() else {}),
                                     **({'beyond': True} if beyond else {})}}}
    return Work(briefs.guidance('deck-section', repair=again, design=design is not None,
                                assets='assets' in bound, beyond=beyond), task, 'write',
                prepared, name)


def _family(design, ident: str) -> str | None:
    """The approved visual family of one slide of a design."""
    slide = next((slide for slide in deck.slides_of(design) if slide.get('id') == ident), {})
    visual = (slide.get('intent') or {}).get('visual') if isinstance(slide.get('intent'),
                                                                       dict) else None
    return visual.get('family') if isinstance(visual, dict) else None


def review_work(root: Path, found: Survey, step: Step, error: str | None) -> Work:
    """The job of reviewing a whole deck as it was rendered, by a worker that drew none
    of it. After a round of drawing again it is also told what was found before."""
    session = found.session
    level = workspace.split(step.artifact)[1]
    mine = found.decks[level]
    work, last = place(root, level, WORK), mine.last
    parsed = checks.parse_blueprint(
        _text(root, session, workspace.qualify('blueprint', level)) or '')
    objectives = {ident: objective['text'] for ident, objective in parsed['objectives'].items()}
    earlier = (mine.rounds[-2].get('review') or {}).get('findings') \
        if len(mine.rounds) > 1 else None
    scope = last.get('review_slides')
    packet = home.read_json(work / last['preview'] / 'critic.json', {})
    if not last.get('judged') and packet.get('schema') == 2:
        # The current critic verifies the whole render. Old rounds do not retain
        # reusable per-slide inspections, so inspect the full inventory rather
        # than inventing passing answers for peers outside a repair's scope.
        scope = None
    if last.get('judged') and len(mine.rounds) > 1 and not (
            (mine.rounds[-2].get('review') or {}).get('judgements')):
        scope = None  # Older reviews did not keep their per-criterion answers.
    slides = [{**{key: slide[key] for key in ('number', 'id', 'title')},
               'image': str(place(root, level, SHOTS) / f"{slide['number']}.png")}
              for slide in last['slides'] if not scope or slide['id'] in scope]
    inputs = {'Assessment map': '\n'.join(checks.teaching_plan.alignment_table(parsed))}
    if delivery_of(session) == 'reading' and last.get('file'):
        from studio_core import pptx_slides
        inputs['Reader view of the export'] = pptx_slides.reader_review(work / last['file'])
    if last.get('judged'):
        return _judging_work(root, step, mine, slides, objectives, earlier, error, inputs)
    task = (f'Review {workspace.label(step.artifact)} as it was rendered: '
            f'{len(slides)} slides. Your input "the review" has the questions, the slides '
            'and the objectives. Hand in what you find with submit_assessment, then say '
            'which slides address each objective and which assess it with submit_coverage. Read the assessment map and any reader view of the export.'
            + _again(None, None, error, [], 'the review'))
    questions = deck.round_questions(last)
    prepared = {'inputs': {**inputs, 'the review': deck.asked(objectives, slides, earlier,
                                                    last.get('screens'), questions,
                                                    last.get('audit_warnings'))},
                'ask': False,
                'review': {'preview': str(work / last['preview']), 'deck': last['deck'],
                           'slides': slides, 'objectives': list(objectives),
                           'questions': list(questions),
                           'recorded': str(work / last['folder'] / 'assessment.json')}}
    _read_also(root, mine, prepared['inputs'], REVIEW_READING)
    return Work(briefs.guidance('deck-review'), task, 'write', prepared)


def _judging_work(root: Path, step: Step, mine: Deck, slides: list[dict], objectives: dict,
                  earlier, error: str | None, inputs: dict) -> Work:
    """The job of reviewing a whole deck against its approved design: the slides tool's own
    assessment, answered by a worker that drew none of it."""
    work, last = place(root, mine.level, WORK), mine.last
    all_packets = home.read_json(work / last['folder'] / 'packets.json', [])
    ids = {slide['id'] for slide in slides}
    packets = [packet for packet in all_packets if packet.get('slide', {}).get('slide') in ids]
    previous = ((mine.rounds[-2].get('review') or {}).get('judgements') or []) \
        if len(mine.rounds) > 1 and len(packets) < len(all_packets) else []
    task = (f'Review {workspace.label(step.artifact)} as it was rendered, against the design '
            f'the person approved: {len(slides)} slides. Your input "the review" has the '
            'criteria, each slide with what you may cite and what the slides tool points at, '
            'and the objectives. Hand in your judgement of every criterion of every slide with '
            'submit_judgements, then say which slides address each objective with '
            'submit_coverage, including assessed slides. Read the assessment map and any reader view of the export.' + _again(None, None, error, [], 'the review'))
    prepared = {'inputs': {**inputs, 'the review': deck.judging(objectives, slides, packets, earlier,
                                                      last.get('screens'))},
                'ask': False,
                'review': {'preview': str(work / last['preview']), 'deck': last['deck'],
                           'slides': slides, 'objectives': list(objectives),
                           'recorded': str(work / last['folder'] / 'assessment.json'),
                           'judged': {'output': str(work / last['preview']),
                                      'revision': last['judged']['revision'],
                                      'binding': last['judged']['binding'],
                                      'packets': packets,
                                      **({'keep_judgements': True}
                                         if workspace.on_desk(workspace.load(root)) else {}),
                                      **({'all_packets': all_packets, 'previous': previous,
                                          'all_slides': last['slides']} if previous else {})}}}
    _read_also(root, mine, prepared['inputs'], REVIEW_READING)
    return Work(briefs.guidance('deck-review', design=True), task, 'write', prepared)


WORKS = {'blueprint': blueprint_work, 'document': document_work, 'brief': brief_work,
         'scenario': scenario_work, 'yoodli': yoodli_work}
NAMED = ('document', 'brief', 'scenario')   # the writers a brand's naming rules are given to


def work(root: Path, found: Survey, step: Step, request: dict | None, error: str | None,
         answered: list[dict], sources=None, naming: str | None = None,
         designed: bool = False, icons: bool = False, synthesis=False, asked=(), update=False) -> Work:
    """The job a drafting step gives a worker. `sources` is what `documents.sources`
    returned: the research questions are drafted from it, and the writers of a blueprint
    and of what a deck says are offered the same documents to look specifics up in. `naming` is how the
    training's brand names the organisation and its products, which the writers of the
    guide, the brief and the scenarios are given. `designed` says the writer of what a deck
    says proposes its design too, and `icons` that it names each icon by its library ID."""
    if step.id == 'research-plan':
        return plan_work(root, found, request, error, answered, sources, synthesis=synthesis, asked=asked)
    if bare(step.id) == 'deck-outline':
        return outline_work(root, found, step, request, error, answered, designed, icons,
                            sources)
    if bare(step.id) == 'deck-review':
        return review_work(root, found, step, error)
    kind = workspace.split(step.artifact)[0].partition(':')[0]
    if kind in ('document', 'brief'):
        return WORKS[kind](root, found, step, request, error, answered, naming, update)
    if kind in NAMED:
        return WORKS[kind](root, found, step, request, error, answered, naming)
    if kind == 'blueprint':
        return blueprint_work(root, found, step, request, error, answered, sources)
    return WORKS[kind](root, found, step, request, error, answered)


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding='utf-8')
    except OSError:
        return None


# --- what is kept ------------------------------------------------------------------------

REFUSED = 'What it handed back did not pass the checks: '


def same_cause(attempts) -> bool:
    """Whether a step's last two tries were refused by the checks in the same words. A
    third try at the same thing would be refused the same way."""
    last = [one.get('error') for one in list(attempts or ())[-2:]
            if isinstance(one, dict) and one.get('outcome') == 'failed']
    return (len(last) == 2 and last[0] == last[1] and isinstance(last[0], str)
            and last[0].startswith(REFUSED))


def why_not(handed: dict, said: str) -> str:
    """Why a job that ended handed back nothing that was kept, in a sentence."""
    refused = [problem for found in handed['problems'].values() for problem in found]
    if refused:
        return (REFUSED + ' '.join(refused[:3])
                + (' And more.' if len(refused) > 3 else ''))
    return said or 'It ended without handing anything back.'


def _kind(artifact: str) -> str:
    """The kind of file an artifact is: `scenario:main@101` is a scenario."""
    return workspace.split(artifact)[0].partition(':')[0]


def _checked(artifact: str, outcomes: list[dict]) -> list[str]:
    """What the checks on a file found, for its review: how many passed and what each one
    looks at, then each that could not run or did not pass."""
    passed = [outcome for outcome in outcomes if outcome['status'] == 'passed']
    lines = [f'Checked for you: {len(passed)} check{"" if len(passed) == 1 else "s"} passed.']
    looked = [CHECKED.get((_kind(artifact), outcome['check'].partition('@')[0]
                           .rpartition('.')[2])) for outcome in passed]
    lines += [f'- {words}' for words in looked if words]
    lines += [f"Could not be checked ({outcome['check']}): {outcome['problems'][0]}"
              for outcome in outcomes if outcome['status'] == 'unavailable']
    for outcome in outcomes:
        if outcome['status'] == 'failed':
            lines.append(f"Did not pass ({outcome['check']}):")
            lines += [f'- {problem}' for problem in outcome['problems']]
    return lines


WHOSE = {
    'runner': 'The runner drafted this file, from the practice plan and the brief. It is '
              'yours to change from here.',
    'you': 'This is your own file, put to you as you wrote it. The runner changed nothing '
           'in it.',
    'laid': 'This is your own file, laid out under the headings a scenario needs because '
            'you asked for that. The wording is meant to be yours: read it against what '
            'you wrote.',
}


def _scenario_note(text: str, whose: str) -> list[str]:
    """What gate 7 shows of a scenario: whose file it is, its mode and its criteria."""
    parsed = checks.parse_scenario(text)
    return [WHOSE[whose],
            f"Mode: {parsed['mode']}. Success criteria: {len(parsed['criteria'])}."]


def _handoff(copies, brief: str) -> str:
    """Whether a brief has a copy to give Yoodli, and what to do when it has none."""
    copy, why = upload(copies, brief)
    if copy is None:
        return ('The Yoodli handoff is incomplete: the brief has no copy to upload yet'
                + (f' ({why})' if why else '') + '. Try the copies again from this '
                "training's page, or save the brief as a PDF or a Word file yourself and "
                'upload that.')
    what = 'its Google Doc' if copy['kind'] == 'google' else 'its Word file'
    return f"The brief has a copy to upload: {what}, {copy['link']}."


def _yoodli_note(root: Path, session: dict, artifact: str, draft: dict, copies) -> list[str]:
    """What gate 8 shows of a Yoodli scenario: which goal carries each success criterion,
    each count against its limit, and whether the brief has a copy to upload."""
    level = workspace.split(artifact)[1]
    scenario = checks.parse_scenario(
        _text(root, session, artifact.replace('yoodli:', 'scenario:', 1)) or '')
    fields, _ = checks.fenced_fields(draft['text'])
    goals = checks.goal_comments(draft['text'])

    def named(goal: str) -> str:
        name = fields.get(('Goals', goal, 'Name'), '').strip()
        return f'{goal} ({name})' if name else goal

    lines = ['', 'Which goal carries each success criterion:']
    for number, criterion in enumerate(scenario['criteria'], start=1):
        carried = [named(goal) for goal, said in goals.items() if number in said['criteria']]
        lines.append(f'- {number}. {criterion} Carried by: '
                     + (', '.join(carried) or 'no goal') + '.')
    profile = home.read_json(workspace.profile_for(root), None) or {}
    limits = {key: (entry or {}).get('value')
              for key, entry in (profile.get('limits') or {}).items()}
    within = next((outcome for outcome in draft['checks']
                   if outcome['check'].partition('@')[0].endswith('.limits')), {})
    counts = within.get('counts') or {}

    def against(count, key: str) -> str:
        limit = limits.get(key)
        return f'{count:,} of {limit:,}' if isinstance(limit, int) else f'{count:,}'

    personas = len({path[1] for path in fields if len(path) == 3 and path[0] == 'Personas'})
    lines += ['', "Counts against Yoodli's limits, in characters:",
              f"- Context: {against(counts.get('Context', 0), 'context_chars')}"]
    for goal in goals:
        sizes = [f"{field.lower()} {against(counts.get(f'{goal} {field}', 0), key)}"
                 for field, key in checks.YOODLI_GOAL_LIMITS]
        lines.append(f'- {goal}: ' + ', '.join(sizes))
    lines.append(f"- Personas: {against(personas, 'personas_max')}, counted in personas")
    if within.get('provisional'):
        lines.append(PROVISIONAL)
    lines += ['', _handoff(copies, workspace.qualify('brief', level))]
    return lines


def _practice_note(text: str, session: dict) -> list[str]:
    """What approving a blueprint commits the person to: each practice scenario it plans
    comes back for a decision, and again once it is laid out for Yoodli."""
    stages = wanted(session)
    if 'scenario' not in stages:
        return []
    planned = [entry['id'] for entry in checks.parse_blueprint(text)['practice']]
    if not planned:
        return ['It plans no practice scenario. A training that wants practice is not ready '
                'without one: ask for changes if it should have some.']
    if review_policy.level(session) != 'step_by_step':
        return [f'It plans {len(planned)} practice scenarios. They are included in the combined final review.']
    count, twice = len(planned), 'yoodli' in stages
    named = ', '.join(planned)
    asks = count * (2 if twice else 1)
    return [f"It plans {count} practice scenario{'' if count == 1 else 's'}: {named}. Each "
            'comes to you for review' + (', and again once it is laid out for Yoodli' if twice
                                         else '')
            + f": {asks} more decision{'' if asks == 1 else 's'} for this blueprint. To have "
            'fewer, ask for changes here.']


def keep_draft(root: Path, step: Step, handed: dict, request: dict | None,
               found: Survey | None = None, update: bool = False, unprovided=()) -> None:
    """Save a draft the checks let through, with a review for the gate: what was checked,
    what that gate shows in particular, and the worker's own notes on the draft, labelled
    as its judgment. `found` is the training as it stood before the job."""
    draft = next(iter(handed['artifacts'].values()))
    kind, session = _kind(step.artifact), workspace.load(root)
    dated = found is not None and found.state.get(step.artifact) == 'stale'
    workspace.save(root, step.artifact, source=draft['path'], via='update' if update else None, unprovided=unprovided)
    lines = _checked(step.artifact, draft['checks'])
    lines += [f'Worth a look: {warning}' for warning in draft['warnings']]
    if kind == 'document':
        lines.append(DECLARED)
    elif kind == 'blueprint':
        lines += _practice_note(draft['text'], session)
        lines += ['', 'Planned assessment', *checks.teaching_plan.alignment_table(
            checks.parse_blueprint(draft['text']))]
    elif kind == 'scenario':
        lines += _scenario_note(draft['text'], 'laid' if found is not None
                                and step.artifact in found.own else 'runner')
    elif kind == 'yoodli':
        lines += _yoodli_note(root, session, step.artifact, draft,
                              found.copies if found else ())
    if request:
        asked = 'a new draft' if request.get('kind') == 'rebuild' else 'changes'
        lines.append(f'This version was made because you asked for {asked}'
                     + (f": {workspace.shortened(request['note'])}" if request.get('note')
                        else '.'))
    elif dated:
        lines.append('This version was made because what the earlier one was made from '
                     'changed, and you approved the change.')
    if handed['review'] and kind == 'brief':
        lines += ['', 'Where the worker thinks the brief is weakest, with its other notes. '
                  'They are its judgment, not a check:', '', handed['review'].strip()]
    elif handed['review']:
        lines += ['', 'The worker\'s own notes on its draft. They are its judgment, not a '
                  'check:', '', handed['review'].strip()]
    elif kind == 'brief':
        lines += ['', 'The worker left no notes, so nothing here says where the brief is '
                  'weakest. Read its Limitations and its Unknowns with that in mind.']
    else:
        lines += ['', 'The worker left no notes on its draft.']
    workspace.append_review(root, step.artifact, f'Ready for your review, {workspace.now()}',
                            '\n'.join(lines))


def keep_own(root: Path, step: Step, found: Survey) -> None:
    """Take in a scenario the person wrote: record it through the core as it is, changing
    nothing in it, with a review for the gate that says what the shape check found."""
    workspace.save(root, step.artifact)
    session = workspace.load(root)
    text = _text(root, session, step.artifact) or ''
    base, level = workspace.split(step.artifact)
    outcome = checks.check_scenario(text, base)
    lines = _scenario_note(text, 'you') + _checked(step.artifact, [outcome])
    if outcome['status'] == 'failed':
        lines.append('Ask for changes, and a worker will lay your own wording out under '
                     'the headings a scenario needs. It asks you for anything that is '
                     'missing; it makes nothing up.')
    named = (found.practice.get(level) or {}).get(base.partition(':')[2]) or {}
    stated = checks.parse_scenario(text)['mode']
    if named.get('mode') and named['mode'] != stated:
        lines.append(f"Worth a look: the practice plan lists this scenario as "
                     f"{named['mode']}; your file says {stated}. Your file decides.")
    workspace.append_review(root, step.artifact, f'Ready for your review, {workspace.now()}',
                            '\n'.join(lines))


def keep_sources(root: Path, handed: dict) -> None:
    """Copy the sources a finding quotes into the training's own sources folder, where
    harness-research reads them. They stay on this computer: the workspace ignores them."""
    quoted = {passage['file'] for passage in handed['finding'].get('evidence') or []}
    for source in handed['sources']:
        if source['file'] not in quoted:
            continue
        for name, path in ((source['file'], source['path']),
                           (source.get('original'), source.get('original_path'))):
            target = workspace.managed(root, name) if name else None
            if target is None or path is None or target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)


def keep_report(root: Path, found: Research, reasons: dict) -> None:
    """Save the research report through the core, with a review for the gate: how many
    questions are supported, which are not settled, and which were not researched."""
    workspace.save(root, 'research', built=True)
    verdicts = found.verdicts
    count = {verdict: list(verdicts.values()).count(verdict)
             for verdict in set(verdicts.values())}
    total = len(verdicts)
    lines = [f"{count.get('supported', 0)} of {total} question{'' if total == 1 else 's'} "
             'have an answer the sources support.']
    if count.get('contradicted'):
        lines.append(f"{count['contradicted']} more state a claim that the sources "
                     'contradict.')
    if found.unresolved:
        lines += ['', f'Not settled ({len(found.unresolved)}):']
        lines += [f'- {ident}: {found.questions[ident]} ({verdicts[ident]})'
                  for ident in found.unresolved]
    if found.unread:
        lines += ['', f'Not researched ({len(found.unread)}):']
        lines += [f'- {ident}: {found.questions[ident]} '
                  f"({reasons.get(ident) or 'no reason was kept'})"
                  for ident in found.unread]
    if not found.unresolved and not found.unread:
        lines.append('Every question was researched and settled.')
    lines += ['', 'Each finding quotes its sources word for word, and each quote was found '
              'in the saved page before it was kept. Whether the sources are right is for '
              'you to judge.']
    workspace.append_review(root, 'research', f'Ready for your review, {workspace.now()}',
                            '\n'.join(lines))


# --- a deck: what is kept, and what its gates show ---------------------------------------


def keep_outline(root: Path, found: Survey, level: str | None, handed: dict,
                 request: dict | None, designed: bool = False) -> dict:
    """Keep what a deck says in the deck's own folder, as the checks let it through, and
    when it was `designed`, the design proposal made with it beside it. Returns what the run
    record holds of it: its hash, the proposal's, what it was written from, what was
    checked, the worker's own notes, and the request it answers. Nothing is approved here:
    the outline's gate is the person's, on the page."""
    draft = next(iter(handed['artifacts'].values()))
    target, name = place(root, level, OUTLINE), workspace.qualify('deck', level)
    text, design = draft['text'], None
    if designed:    # handed in as {'outline', 'design'}: the proposal is kept beside it
        given = json.loads(text)
        text = json.dumps(given['outline'], indent=2, ensure_ascii=False) + '\n'
        design = place(root, level, DESIGN)
        workspace.write_atomic(design, (json.dumps(given['design'], indent=2,
                                                   ensure_ascii=False) + '\n').encode('utf-8'))
    workspace.write_atomic(target, text.encode('utf-8'))
    about_deck = found.asked.get(name)
    return {'sha256': workspace.sha256_file(target), 'from': made_from(root, found.session, name),
            'design': workspace.sha256_file(design) if design else None,
            'checks': draft['checks'], 'warnings': draft['warnings'],
            'notes': (handed['review'] or '').strip() or None,
            'answers': about_deck.get('at') if about_deck else None,
            'because': ({'kind': request.get('kind'), 'note': request.get('note')}
                        if request else None), 'at': workspace.now()}


def outline_view(root: Path, found: Survey, level: str | None) -> dict | None:
    """What the page shows of what one deck says: its slides in order, what was checked,
    what is worth a look, and the worker's own notes."""
    mine = found.decks.get(level)
    if mine is None or mine.outline is None:
        return None
    drafted = mine.kept.get('outline') or {}
    current = drafted.get('sha256') == workspace.sha256_file(place(root, level, OUTLINE))
    ran = drafted.get('checks') or () if current else ()
    worth = list(drafted.get('warnings') or ()) if current else [
        'This is not the version the checks were run on.']
    worth += [f"Did not pass ({outcome['check']}): {problem}" for outcome in ran
              if outcome['status'] != 'passed' for problem in outcome['problems']]
    if current and drafted.get('check') == CHECK_LEFT:
        worth.insert(0, UNCHECKED)
    back = returned(mine)
    if back:   # first, since it is why this is put to the person again
        worth[:0] = [RETURNED] + [
            f"Slide {finding.get('number')}, {finding.get('severity')}, about "
            f"{deck.ABOUT_WORDS.get(finding.get('about'), 'how it is drawn')}"
            + (', said by whoever drew it again' if finding.get('by') == 'composer' else '')
            + f": {finding.get('note')}" for finding in back.get('findings') or ()]
    blueprint = _text(root, found.session, workspace.qualify('blueprint', level)) or ''
    if checks.parse_blueprint(blueprint)['open_gaps'].strip():
        worth.append(IN_OTHER_WORDS)
    because = drafted.get('because') if current else None
    if because:
        asked = 'a new draft' if because.get('kind') == 'rebuild' else 'changes'
        worth.append(f'This version was written because you asked for {asked}'
                     + (f": {workspace.shortened(because['note'])}" if because.get('note')
                        else '.'))
    design = home.read_json(place(root, level, DESIGN), None) if mine.designed else None
    design = design if isinstance(design, dict) else None
    worth += deck.unresolved(design) if design else []
    asked = ((mine.kept.get('waiting') or {}).get('design') or {}) if mine.waiting else {}
    question = asked.get('question') or {}
    if asked and not question and not asked.get('allowed'):
        # The tool still waits for the changes asked for: this design is the one sent back.
        worth.append(UNCHANGED)
        question = {'slides': [slide.get('id') for slide in deck.slides_of(design)]}
    if current and drafted.get('notes'):
        worth.append("The worker's own notes, which are its judgment and not a check: "
                     + drafted['notes'])
    passed = bool(ran) and all(outcome['status'] == 'passed' for outcome in ran)
    return {'level': level, 'waiting': mine.waiting,
            'slides': deck.shown(mine.outline, design),
            'sha256': workspace.sha256_file(place(root, level, OUTLINE)),
            'checked': (list(OUTLINE_CHECKED) + ([DESIGN_CHECKED] if design else [])
                        if passed else []),
            'worth': worth, 'note': (because or {}).get('note'),
            'design': None if design is None else {
                'revision': asked.get('revision'), 'asked': list(question.get('slides') or ())}}


def deck_view(root: Path, found: Survey, level: str | None, live: dict | None = None,
              failed=()) -> dict | None:
    """What the page shows of a deck being drawn: each section with how it stands, how
    many previews it has taken and the slides its latest preview shows; how many pictures
    there are of the whole deck; and what a deck of this size has cost before. `live` maps
    each section a worker is drawing now to {'previews', 'slides'}.

    A section's `slides` are numbered within that section's own preview, from 1, which is
    what `picture_of` takes with the section: where a slide falls in the deck is not known
    until the sections are merged. `titles` gives each of those slides its title, in the
    same order.

    `assets` lists, for a deck whose slides tool keeps them, each asset its approved design
    uses: {'asset', 'slide', 'kind', 'ref', 'concept', 'state', 'alt', 'supply'}, where
    `state` is 'recorded', 'missing' (its file is gone), 'changed' (its file is not what was
    recorded), 'conflict' (recorded as another kind) or 'wanted' (not recorded yet), and
    `supply` says the person gives it. Any other deck has no `assets`."""
    mine = found.decks.get(level)
    if mine is None:
        return None
    sections, started = [], 'deck-start' in mine.done
    named = {slide.get('id'): slide.get('title') for slide in deck.slides_of(mine.outline)}
    for listed in (mine.start.get('sections') or ()) if started else ():
        ident, now = listed['id'], (live or {}).get(listed['id'])
        made = (mine.built.get('sections') or {}).get(ident) or {}
        if made.get('start') != mine.start.get('folder'):
            made = {}
        waits = ident in mine.todo or ident in mine.again or not made
        state = ('working' if now is not None else 'failed' if ident in failed else
                 'to-do' if waits else 'done')
        shown = now or {'previews': made.get('previews', 0),
                        'slides': list(made.get('pictures') or ())}
        ids = list(listed.get('slides') or ())
        sections.append({'id': ident, 'state': state, 'previews': shown['previews'],
                         'slides': list(shown['slides']),
                         'titles': [str(named.get(ids[number - 1]) or '')
                                    if type(number) is int and 0 < number <= len(ids) else ''
                                    for number in shown['slides']]})
    slides = len(deck.slides_of(mine.outline))
    return {'level': level, 'sections': sections,
            'pictures': len(shots(root, level, mine.last['deck'])) if mine.last else 0,
            'before': deck.before(slides) if slides else None,
            **({'assets': assets_view(root, level)} if mine.built.get('assets') else {})}


def assets_view(root: Path, level: str | None) -> list[dict]:
    """Each asset a deck's approved design uses, and how it stands in the slides tool's
    manifest of the deck, read from the files as they lie."""
    known, design = recorded(root, level), home.read_json(place(root, level, DESIGN), {})
    now, listed, left = assets_now(root, level, known), [], without(root, level)
    lead = leads(root, level)
    for candidate in deck.candidates(design):
        entry = known.get(candidate['asset'])
        state = ('drawn' if entry is None and candidate['kind'] in COMPOSED
                 else 'brand' if entry is None and branded(candidate, lead)
                 else 'left' if entry is None and left_out(candidate, left)
                 else 'wanted' if entry is None else 'conflict' if entry.get('kind')
                 != candidate['kind'] else 'recorded' if entry.get('kind') == 'icon'
                 else 'missing' if now.get(candidate['asset']) is None
                 else 'changed' if now[candidate['asset']] != entry.get('sha256')
                 else 'recorded')
        listed.append({**{key: candidate[key] for key in ('asset', 'slide', 'kind', 'ref',
                                                          'concept')},
                       'state': state, 'alt': (entry or {}).get('alt'),
                       'supply': candidate['kind'] in SUPPLIED
                       and state not in ('drawn', 'brand')})
    return listed


def picture_of(root: Path, level: str | None, number, section: str | None = None) -> Path:
    """Where the runner keeps one slide's picture: of the whole deck as it was last
    previewed, or of one section's latest preview. The place is worked out from the level,
    the section's ID and the slide's number, and from nothing else."""
    if type(number) is not int or not 1 <= number <= 999:
        raise WorkspaceError('Slides are numbered from 1.')
    if section is not None and not SECTION.match(section):
        raise WorkspaceError('A section is named section-1, section-2 and so on.')
    folder = place(root, level, SHOTS) if section is None else place(root, level, DRAWN) / section
    return folder / f'{number}.png'


def audited(audit: dict | None, why: str | None = None) -> dict:
    """The brand's own audit of a deck, as its gate shows it: the status, each kind of
    warning once with how often it was given, and anything the audit holds against it."""
    if not isinstance(audit, dict):
        return {'status': 'blocked', 'warnings': [], 'blockers': [why] if why else []}
    counted: dict[str, dict] = {}
    for warning in audit.get('warnings') or ():
        warning = warning if isinstance(warning, dict) else {'code': 'note', 'says': warning}
        entry = counted.setdefault(str(warning.get('code')), {
            'code': str(warning.get('code')), 'count': 0, 'says': str(warning.get('says'))})
        entry['count'] += 1
    blockers = [str(blocker.get('says') if isinstance(blocker, dict) else blocker)
                for blocker in audit.get('blockers') or ()]
    return {'status': 'blocked' if blockers else 'warnings' if counted else 'ok',
            'warnings': list(counted.values()), 'blockers': blockers}


def deck_shows(root: Path, session: dict, mine: Deck, audit: dict, cited: dict | None) -> dict:
    """What gate 6 shows of a deck beside its slides: what the review still finds, the
    brand's audit, and for each objective the slides the reviewer found it on and the
    slides that cite it."""
    last = mine.last
    review = last['review'] or {}
    parsed = checks.parse_blueprint(
        _text(root, session, workspace.qualify('blueprint', mine.level)) or '')
    chosen = looked(mine.kept, workspace.sha256_file(place(root, mine.level, OUTLINE))) or {}
    return {'rendered': last['deck'], 'round': len(mine.rounds),
            **({'review_pending': True, 'unreviewed': 'This deck has not had a review. Read its slides before marking it ready.'} if not last['review'] else {}),
            **({'unreviewed': deck_flow.UNREVIEWED} if chosen.get('shown') == 'unrendered'
               else {}),
            'slides': [{key: slide[key] for key in ('number', 'id', 'title')}
                       for slide in last['slides']],
            'findings': [{key: finding.get(key) for key in (
                'slide', 'number', 'severity', 'about', 'note', 'fix',
                *(('category', 'criterion') if 'criterion' in finding else ()))}
                for finding in deck.ordered(review.get('findings') or [])],
            # Reviewed against the design: the slides drawn as text by decision, and whether
            # the review accepted each so.
            **({'direct': [{key: entry.get(key) for key in ('slide', 'number', 'accepted')}
                           for entry in review.get('direct') or ()]}
               if last.get('judged') else {}),
            'audit': audit,
            'coverage': [{'objective': ident, 'says': objective['text'],
                          **({'assessed': review['assessed'].get(ident, [])}
                             if 'assessed' in review else {}),
                          'reviewed': list((review.get('coverage') or {}).get(ident) or ()),
                          'cited': sorted(number for number in (cited or {}).get(ident) or ()
                                          if type(number) is int)}
                         for ident, objective in parsed['objectives'].items()]}


def deck_note(shows: dict, request: dict | None, dated: bool) -> list[str]:
    """What gate 6 says of a deck: the audit, what the review still finds with the gravest
    first, the coverage as reviewed, and why this version was made. A deck is never called
    clear while a major finding remains."""
    audit, findings = shows['audit'], shows['findings']
    lines = [shows['unreviewed'], ''] if shows.get('unreviewed') else []
    for finding in findings:
        if finding.get('severity') == 'critical':
            lines.append(f"Resolve before teaching slide {finding['number']}: {finding['note']}"
                         + (f" Suggested fix: {finding['fix']}" if finding.get('fix') else ''))
    lines += ['Checked for you:',
             "- The brand's own audit "
             + {'ok': 'raised nothing.', 'warnings': 'passed it, with warnings.'}.get(
                 audit['status'], 'holds something against it.')
             + (f" It gave {sum(entry['count'] for entry in audit['warnings'])} warning"
                f"{'' if sum(entry['count'] for entry in audit['warnings']) == 1 else 's'}."
                if audit['warnings'] else '')]
    lines += [f"  - {entry['code']}, {entry['count']} time{'' if entry['count'] == 1 else 's'}"
              f": {entry['says']}" for entry in audit['warnings']]
    lines += [f'  - The audit holds this against the deck: {blocker}'
              for blocker in audit['blockers']]
    if shows.get('review_pending'):
        lines += ['', 'Citations are checked; coverage has not been reviewed.']
        return lines
    lines += ['', deck.remains(findings)]
    left = deck.grave(findings)
    remaining = [finding for finding in left if finding['severity'] != 'critical']
    if remaining:
        lines += ['', 'What the review still finds, in the reviewer\'s words:']
        lines += [f"- Slide {finding['number']}, {finding['severity']}, "
                  + (f"{deck.CATEGORIES.get(finding['category'], 'found').lower()}, "
                     if finding.get('category') else '')
                  + f"about {deck.ABOUT_WORDS.get(finding['about'], 'how it is drawn')}"
                  f": {finding['note']}" for finding in remaining]
    if any(finding['about'] == deck.ABOUT[1] for finding in left) \
            and not any(finding['about'] == deck.JUDGED[2] for finding in left):
        lines += ['', 'A finding about what a slide says is yours to settle. Ask for '
                  'changes here, and what the deck says is written again and comes back '
                  'to you before anything is drawn.']
    elif any(finding['about'] in deck.JUDGED[1:] for finding in left):
        lines += ['', 'A finding about what a slide says, or about the visual concept it was '
                  'approved with, is yours to settle. Ask for changes here, and what the deck '
                  'says and how each slide is drawn are written again and come back to you '
                  'before anything is drawn.']
    accepted = [entry for entry in shows.get('direct') or () if entry.get('accepted')]
    if accepted:
        lines += ['', 'Drawn as text by decision, and accepted so by the review: '
                  + ', '.join(f"slide {entry['number']}" for entry in accepted) + '.']
    drawn_again = shows['round'] - 1
    if drawn_again:
        lines += ['', f"The slides were drawn again {drawn_again} time"
                  f"{'' if drawn_again == 1 else 's'} after a review, which is "
                  + ('as often as they may be.' if drawn_again >= deck.REPAIRS else
                     'as often as the review asked.')]
    lines += ['', 'Coverage, as the reviewer read it off the slides. It is a judgment, not '
              'a check:']
    lines += [f"- {entry['objective']}: " + ('slide' + ('' if len(entry['reviewed']) == 1
                                                         else 's') + ' '
              + ', '.join(map(str, entry['reviewed'])) if entry['reviewed']
              else 'not found on any slide') for entry in shows['coverage']]
    if shows['coverage'] and all('assessed' not in entry for entry in shows['coverage']):
        lines.append('Learner attempts were not recorded in this review.')
    for entry in shows['coverage']:
        if 'assessed' in entry:
            where = ', '.join(str(n) for n in entry['assessed'])
            lines.append(f"- {entry['objective']} performance: " +
                         (f"learner attempt on slide(s) {where}." if where else
                          "no slide asks learners to perform this objective."))
    lines += ['', 'This is the deck the pictures on the page show. Approving it approves '
              'exactly those slides.']
    if request:
        asked = 'a new deck' if request.get('kind') == 'rebuild' else 'changes'
        lines.append(f'This version was made because you asked for {asked}'
                     + (f": {workspace.shortened(request['note'])}" if request.get('note')
                        else '.'))
    elif dated:
        lines.append('This version was made because what the earlier one was made from '
                     'changed, and you approved the change.')
    return lines


def keep_deck(root: Path, found: Survey, mine: Deck, source: Path | None, link: str | None,
              shows: dict) -> dict:
    """Save a deck through the core with its reviewed coverage: the PowerPoint file that
    was previewed, or the link to the Google Slides made from it. What its gate shows is
    kept beside what it says, tied to the file the core recorded. Returns the core's entry."""
    name, session = mine.name, found.session
    pending = workspace.pending_local_deck(root, session, name)
    if link is not None and pending:
        # Only an actual delivery result reaches this path. Preserve a usable local
        # draft if any subsequent file/save step fails; no transport runs here.
        from runner import deck_edit
        with deck_edit.PreparedEdit(root) as prepared:
            staged = workspace.load(prepared.root)
            previous = staged['pending_local_decks'].pop(name)
            staged.setdefault('local_deck_history', []).append({'name': name, **previous})
            workspace.store(prepared.root, staged)
            _keep_deck(prepared.root, replace(found, session=staged), mine, source, link, shows)
            prepared.publish()
        return workspace.load(root)['artifacts'][name]
    return _keep_deck(root, found, mine, source, link, shows)


def _keep_deck(root, found, mine, source, link, shows):
    name, session = mine.name, found.session
    coverage = None if shows.get('review_pending') else {entry['objective']: entry['reviewed'] for entry in shows['coverage']}
    if coverage and all('assessed' in row for row in shows['coverage']):
        coverage = {'objectives': coverage, 'assessed': {
            row['objective']: row['assessed'] for row in shows['coverage']}}
    request, dated = found.asked.get(name), found.state.get(name) == 'stale'
    if link is not None:
        file = workspace.managed(root, workspace.artifact(root, session, name)['file'])
        workspace.write_atomic(file, link.encode('utf-8'))
        entry = workspace.save(root, name, built=True, coverage=coverage)
    else:
        entry = workspace.save(root, name, source=source, coverage=coverage)
    home.write_json(place(root, mine.level, SHOWS), {**shows, 'deck': entry['sha256']})
    workspace.append_review(root, name, f'Ready for your review, {workspace.now()}',
                            '\n'.join(deck_note(shows, request, dated)))
    return entry


def holding(root: Path, found: 'Survey', step: Step) -> list[str]:
    """What keeps a gate for the person whatever the saved review level, a sentence each:
    for what a deck says, the grave findings a review of its slides sent back to it; for a
    deck, the grave findings its review still has and its audit's blockers. Nothing for
    any other gate."""
    if step.stage != 'deck' or not step.artifact:   # the deck made in a conversation has none
        return []
    level = workspace.split(step.artifact)[1]
    mine = (found.decks or {}).get(level)
    if bare(step.id) == 'gate:deck-outline':
        return review_policy.held((returned(mine) or {}).get('findings')) if mine else []
    if bare(step.id) != 'gate:deck':
        return []
    shown = deck_gate(root, found.session, step.artifact)
    return review_policy.held((shown.get('review') or {}).get('findings'),
                              (shown.get('audit') or {}).get('blockers'))


def deck_gate(root: Path, session: dict, name: str) -> dict:
    """What gate 6 adds for a deck the runner made: the slides whose pictures are on this
    computer, what the review still finds, the brand's audit and the coverage. For a deck
    it did not make, or one that has changed since, there is nothing to add."""
    level = workspace.split(name)[1]
    shows = home.read_json(place(root, level, SHOWS), None)
    file = root / workspace.artifact(root, session, name)['file']
    if not isinstance(shows, dict) or shows.get('deck') != workspace.sha256_file(file):
        return {'slides': [], 'review': None, 'audit': None, 'coverage': []}
    here = {slide['number'] for slide in shots(root, level, shows.get('rendered'))}
    return {'slides': [slide for slide in shows['slides'] if slide['number'] in here],
            'review': {'round': shows['round'], 'findings': shows['findings'],
                       **({'direct': shows['direct']} if 'direct' in shows else {})},
            'audit': shows['audit'], 'coverage': shows['coverage']}
