"""Copy a training's setup into the start form, to change and start as a new training.

What a caller needs to know
---------------------------
    copy_setup.of(engine, path)   # the form's values, and a source draft holding its documents

- The answer is {'title', 'values', 'flags_review', 'slide_text_review', 'sources', 'left'}.
  `values` are what Change settings shows (`settings_change.values`). `sources` is a new
  source draft, as the start form's editor takes one: what the training's research read
  (links, files, pasted text and where it may search), then every readable document added
  to it since, from the copy the training kept. `left` says, in sentences, what could not
  be brought.
- The training copied is only read. It may be working, finished or run by someone else, or
  be one a conversation made in a folder of its own, which keeps no run record: its start
  form is then its session record and intake.
  Nothing is started and nothing of it changes: the new training is made by Start, as any
  other, and researches again from the first.
- A document pinned from the Document Library is brought as the revision the training kept,
  as a file. It is no longer tied to the library.
- Documents are kept only on the computer they were added on. Where they are not here,
  `sources` holds none of them and `left` says so.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile

import workspace
from workspace import WorkspaceError

import runner  # noqa: F401  puts the core on the import path
from runner import drafts, pipeline, settings_change
from studio_core import research_sites, research_sources

TITLE = '{title} copy'
SOURCES_LEFT = ('What its research read could not be copied ({why}). Add the documents '
                'again in step 2.')
DOCUMENT_LEFT = '“{name}” could not be copied ({why}). Add it again in step 2.'
FULL = ('A training takes at most {most} files and pasted texts, so {count} of its documents '
        'were not copied.')
UNREAD_FORM = 'This training’s start form cannot be read. Start a new training instead.'
SAVED_LOOKS = ('Where its research looked could not be read from its saved record. Choose it '
               'again in step 2.')
CONVERSATION_LOOKS = ('Where its research looked could not be read from its intake. Choose it '
                      'again in step 2.')


def _store(engine) -> research_sources.Sources:
    return research_sources.Sources(engine.space().root / '.research-sources')


def _documents(engine, root: Path, store, made: dict, left: list[str]) -> dict:
    """Add each readable document the training kept to the draft, as a file. One that cannot
    be read here is said in `left` and leaves the draft as it was."""
    kinds = research_sources.TYPES
    held = sum(source.get('kind') not in research_sources.LINKS for source in made['sources'])
    kept = [entry for entry in engine.documents.listed(root) if entry['readable']]
    room = max(0, research_sources.MOST - held)
    if len(kept) > room:
        left.append(FULL.format(most=research_sources.MOST, count=len(kept) - room))
    for entry in kept[:room]:
        name = entry['name']
        try:
            if Path(name).suffix.lower() not in kinds:
                raise ValueError('its type is not one the start form takes')
            raw = (root / entry['original']).read_bytes()
            before = {source['id'] for source in made['sources']}
            made = store.mutate(made['id'], made['revision'], 'capture', kind='file', name=name,
                                content=base64.b64encode(raw).decode('ascii'))
            new = next(source for source in made['sources'] if source['id'] not in before)
            if new['status'] != 'ready':
                made = store.mutate(made['id'], made['revision'], 'remove', source=new['id'])
                raise ValueError((new.get('problem') or 'it could not be read').rstrip('.'))
        except (OSError, ValueError) as failure:
            why = failure.strerror if isinstance(failure, OSError) and failure.strerror \
                else str(failure)
            left.append(DOCUMENT_LEFT.format(name=name, why=why))
    return made


def _saved_start(shown: dict, root: Path, left: list[str]) -> tuple[dict, dict]:
    """The start form of a read-only record (`Engine.saved_record`) whose start form can be
    read: its session record and intake as they were saved, and of its run record only what
    the start form asked (its research questions and where research looked). Only reads."""
    import json
    if shown['saved_record']['next'] != 'copy':
        raise WorkspaceError(UNREAD_FORM)
    session = json.loads((root / workspace.STATE_DIR / 'session.json').read_bytes())
    raw = json.loads((root / workspace.STATE_DIR / 'run.json').read_bytes())
    record = {}
    questions = raw.get('research_questions')
    if isinstance(questions, list) and all(isinstance(item, str) for item in questions):
        record['research_questions'] = questions
    try:
        if raw.get('research_from') is not None or raw.get('documents') is not None:
            pipeline.research_of(raw)
            record.update({key: raw[key] for key in ('research_from', 'documents') if key in raw})
    except (TypeError, ValueError, KeyError, AttributeError):
        left.append(SAVED_LOOKS)
    return record, session


def _conversation_start(root: Path, left: list[str]) -> tuple[dict, dict]:
    """The start form of a training a conversation made, which keeps no run record: its
    session record and intake, and where its intake says research looked (as Bring in reads
    it, `Engine._brought`). Only reads (GitHub issue #554)."""
    from runner import desk_migration
    if not desk_migration.conversation_start_form(root):
        raise WorkspaceError(UNREAD_FORM)
    session = workspace.load(root)
    try:
        return {'research_from': pipeline.intake_research(
            pipeline.answers(root).get('source scope'))}, session
    except (WorkspaceError, TypeError, ValueError, KeyError, AttributeError):
        left.append(CONVERSATION_LOOKS)
        return {}, session


def _links(folder: str, names: list[str]) -> list[str]:
    """The names in `folder` that are links: `_read_copy` leaves them out."""
    return [name for name in names if (Path(folder) / name).is_symlink()]


@contextmanager
def _read_copy(root: Path):
    """A disposable copy of a conversation's session record and its documents, for reading
    them: listing documents may note what it worked out, and that is noted in the copy, never
    in the conversation's own folder. A link among the documents is left out of the copy, so
    nothing it points to is read."""
    with tempfile.TemporaryDirectory(prefix='training-copy-setup-') as temporary:
        copy = Path(temporary) / root.name
        (copy / workspace.STATE_DIR).mkdir(parents=True)
        shutil.copyfile(root / workspace.STATE_DIR / 'session.json',
                        copy / workspace.STATE_DIR / 'session.json', follow_symlinks=False)
        supplied = root / 'sources' / 'supplied'
        if supplied.is_dir() and not supplied.is_symlink() and not supplied.parent.is_symlink():
            shutil.copytree(supplied, copy / 'sources' / 'supplied', symlinks=True,
                            ignore=_links)
        yield copy


def of(engine, path) -> dict:
    """What the start form is filled in with to make a training like this one."""
    root = engine.driven(path)
    if root is None:
        # A training a conversation made: its folder is only read.
        root = Path(path)
        if not workspace.made_in_conversation(root):
            raise WorkspaceError('No run is driving this training.')
        left = []
        record, session = _conversation_start(root, left)
        values = settings_change.values(root, session, record)
        with _read_copy(root) as copy:
            return _filled(engine, copy, session, record, values, left)
    left = []
    with engine.files:
        try:
            record = engine._load(root)
            session = workspace.load(root)
        except WorkspaceError:
            shown = engine.saved_record(root)
            if shown is None:
                raise
            record, session = _saved_start(shown, root, left)
        values = settings_change.values(root, session, record)
    return _filled(engine, root, session, record, values, left)


def _filled(engine, root: Path, session: dict, record: dict, values: dict,
            left: list[str]) -> dict:
    from studio_core import studios_config
    shared, _ = studios_config.read()
    store = _store(engine)
    looks = pipeline.research_of(record)
    sites = research_sites.defaults(shared)
    try:
        made = store.from_inputs(root, record.get('research_inputs'), looks, sites=sites)
    except (OSError, ValueError, KeyError) as failure:
        # Its captures may be on another computer. Where research may search is still copied.
        left.append(SOURCES_LEFT.format(why=str(failure).rstrip('.') or type(failure).__name__))
        made = store.from_inputs(root, None, looks, sites=sites)
    made = _documents(engine, root, store, made, left)
    return {'title': TITLE.format(title=session['title']), 'values': values,
            # A training made before these were asked takes the start form's own choices.
            'flags_review': drafts.on_desk(record) and record.get('research_flags') != 'assistant',
            'slide_text_review': not drafts.on_desk(record) or bool(record.get('deck_content')),
            'sources': made, 'left': left}
