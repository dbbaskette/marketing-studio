#!/usr/bin/env python3
"""Portable Blog Studio artifacts. Standard library; no model/network access."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

PURPOSES = (
    'manuscript',
    'outline',
    'reference',
    'inspiration',
    'voice-sample',
    'style-sample',
    'author-background',
    'material',  # Uploaded for one blog's run; not a library reference unless kept.
    'messaging',  # With reference or material: the product's own approved claims.
)
MODES = (
    'existing',
    'first-draft',
    'outline-only',
    'from-outline',
    'interview',
    'discover',
    'from-files',
)
CHECKS = ('polish', 'proofread', 'factual-support', 'shape', 'humanization', 'geo')
SOURCE_CHECKS = ('factual-support', 'geo')
SHARED_README = b'# Shared Blog Studio material\n\nreferences/ holds selected sources; voices/ holds author profiles; styles/ holds kinds of writing; memory/ holds rules and context.\n'
# What earlier launches wrote, still recognized as Blog Studio's own file.
PREVIOUS_SHARED_READMES = (
    b'# Shared Blog Studio material\n\nreferences/ holds selected sources; voices/ holds author profiles; memory/ holds rules and context.\n',
)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identifier(value):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', value):
        raise ValueError('ID must contain lowercase letters, digits, and hyphens (max 80).')
    return value


# Blog Studio's own switches, saved with this computer's writing defaults. `voice` shows
# the older voice tools (learning voices, Write as, default voice); voice guides do not
# depend on it.
FEATURES = {'voice': False}
VOICES_OFF = 'Voices are switched off in Blog Studio settings.'


def features(root):
    """The switches as saved in .blog-run-settings.json; a missing or damaged one is off."""
    found = dict(FEATURES)
    try:
        saved = read_json(inside(root, '.blog-run-settings.json'))
    except (OSError, ValueError):
        return found
    values = saved.get('features') if isinstance(saved, dict) else None
    if isinstance(values, dict):
        for key in FEATURES:
            if type(values.get(key)) is bool:
                found[key] = values[key]
    return found


def voices_on(root):
    return features(root)['voice']


def require_voices(root):
    """Refuse an older voice tool while the switch is off."""
    if not voices_on(root):
        raise ValueError(VOICES_OFF)


def new_id(name):
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60] or 'item'
    return slug + '-' + uuid.uuid4().hex[:8]


def inside(root, *parts):
    # Team work is plain blogs/<id>; reusable references and voices live beside it.
    if (
        parts
        and parts[0] in ('articles', 'sources', 'profiles', 'styles')
        and (root / 'hub.json').is_file()
    ):
        marker = read_json(root / 'hub.json')
        if marker.get('tool') == 'blog-studio':
            mapped = {
                'articles': (),
                'sources': ('.shared', 'references'),
                'profiles': ('.shared', 'voices'),
                'styles': ('.shared', 'styles'),
            }
            parts = (*mapped[parts[0]], *parts[1:])
    path = root.joinpath(*parts)
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError('Path escapes workspace.')
    return path


def atomic(path, data):
    from team_workspace import guard_path

    guard_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temp.write_bytes(data)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def write_json(path, value):
    atomic(path, (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode())
    path = Path(path)
    if (
        path.name == 'session.json'
        and path.parent.parent.name == 'articles'
        and isinstance(value, dict)
    ):
        try:
            from studio_core import work_summary

            stage = (value.get('editorial') or {}).get('stage') or value.get('stage')
            work_summary.save(
                path.parent,
                value.get('title'),
                'recent' if stage in ('ready', 'published') else 'in-progress',
                'Open editorial work'
                if stage in ('ready', 'published')
                else 'Continue the saved blog',
            )
        except (OSError, ImportError):
            pass


def read_json(path):
    from local_reads import read

    return json.loads(read(path).decode('utf-8'))


def read_text(path):
    return Path(path).read_text(encoding='utf-8')


def material(root, *parts):
    """Where one blog's uploaded files live: on this computer only, outside the shared
    reference folders, under the upload area every team workspace already ignores."""
    return inside(root, '.uploads', 'material', *parts)


MATERIAL_STAYS = (
    'This file was uploaded for one blog and stays on this computer; it is not shared or '
    'used as a reference. Upload it again with Keep in my references to share it.'
)


def is_material(root, directory=None, record=None):
    """Decided by the source itself: its record's purposes, or where its folder lives."""
    if record is not None and 'material' in record.get('purposes', []):
        return True
    if directory is not None:
        return Path(directory).resolve().is_relative_to(material(root).resolve())
    return False


def item(root, kind, value):
    directory = inside(root, kind, identifier(value))
    metadata = directory / ('session.json' if kind == 'articles' else 'record.json')
    if not metadata.is_file() and kind == 'sources':
        local = material(root, identifier(value))
        if (local / 'record.json').is_file():
            directory, metadata = local, local / 'record.json'
    if not metadata.is_file():
        raise ValueError(f'Unknown {kind} ID: {value}')
    record = read_json(metadata)
    if kind == 'articles':
        # Only unfinished Blog Studio migration has a separate live desk session.
        # Its original guided session remains immutable at its original path.
        from desk_migration import metadata as migrated_metadata

        migrated = migrated_metadata(directory)
        if migrated is not None:
            record = migrated['session']
    return directory, record


def metadata_path(directory, kind):
    return directory / ('session.json' if kind == 'articles' else 'record.json')


def not_a_blog(entry):
    """True for a folder among the blogs that holds no blog record and only what is kept on
    this computer (hidden entries), such as the raw Google copy a blog that was set aside
    leaves behind. Nothing can be read from it, so it links no Google Doc. The check of
    which blogs use a source still counts it, as it counts any blog it cannot read."""
    try:
        return (
            entry.is_dir()
            and not entry.is_symlink()
            and not (entry / 'session.json').exists()
            and all(child.name.startswith('.') for child in entry.iterdir())
        )
    except OSError:
        return False


def article_records(root, excluding=()):
    """Live records for reference/ownership guards; an unknown blog is never unreferenced."""
    from studio_core.blog_migration import session_supported

    folder = inside(root, 'articles')
    try:
        if folder.is_symlink():
            raise ValueError('linked article folder')
        for entry in sorted(folder.iterdir()) if folder.exists() else []:
            if entry.name.startswith('.') or entry.name in excluding:
                continue
            if not entry.is_dir() and not entry.is_symlink():
                continue
            if entry.is_symlink() or (entry / 'session.json').is_symlink():
                raise ValueError('linked article record')
            directory, record = item(root, 'articles', entry.name)
            if not session_supported(record, entry.name) or not isinstance(
                record.get('material', []), list
            ):
                raise ValueError('unsupported article record')
            for source in [
                *record.get('material', []),
                *(pin['source_id'] for pin in record['sources']),
            ]:
                identifier(source)
            yield directory, record
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise ValueError(
            'A saved blog’s live record is unreadable or unsupported. Restore it before '
            'changing source roles, moving files, deleting their blog, or writing linked Google Docs.'
        ) from error


def record_bytes(directory, kind):
    """One version boundary: ordinary raw records, or a validated live desk session."""
    if kind == 'articles':
        from desk_migration import metadata as migrated_metadata

        migrated = migrated_metadata(directory)
        if migrated is not None:
            return json.dumps(
                migrated['session'], sort_keys=True, ensure_ascii=False, separators=(',', ':')
            ).encode()
    return metadata_path(directory, kind).read_bytes()


def persist(directory, kind, record):
    record['updated_at'] = now()
    if kind == 'articles':
        from desk_migration import META, metadata as migrated_metadata

        migrated = migrated_metadata(directory)
        if migrated is not None:
            migrated['session'] = record
            write_json(directory / 'desk' / META, migrated)
            return
    write_json(metadata_path(directory, kind), record)


# Whether this thread of work holds the studio lock, for writers that require it.
_HELD = ContextVar('blog_studio_lock_held', default=False)


def lock_held():
    return _HELD.get()


class WorkspaceBusy(ValueError):
    """The workspace lock stayed busy for the bounded wait. A command says the sentence; the
    page answers it as its own busy reply (management.failure), since a background import may
    hold the lock while the page's other requests come in."""


@contextmanager
def _locked(root):
    """Serialize commands that change the workspace.

    The lock is held on a persistent file and released by the operating system
    when its holder exits, however that happens, so a killed command cannot
    leave the workspace locked. A second command waits a short, bounded time
    for the first to finish before reporting that the workspace is busy.
    """
    from hub_store import acquire_lock, release_lock

    fd = acquire_lock(inside(root, '.studio.lock'))
    if fd is None:
        raise WorkspaceBusy(
            'Workspace is busy: another Blog Studio command is still running after a short wait. '
            'Retry shortly; the lock clears by itself when that command ends, so do not delete '
            '.studio.lock.'
        )
    held = _HELD.set(True)
    try:
        yield
    finally:
        _HELD.reset(held)
        release_lock(fd)


@contextmanager
def locked(root):
    from team_workspace import space
    from studio_sync.support import locked as team_locked

    found = space(root)
    from hub_store import tree_read_scope

    with tree_read_scope():
        if found:
            with team_locked(found.repo / '.git/blog-studio.lock'), _locked(root):
                yield
        else:
            with _locked(root):
                yield


def initialize(root):
    from team_workspace import space
    from studio_sync.support import locked as team_locked

    found = space(root)
    if found:
        with team_locked(found.repo / '.git/blog-studio.lock'):
            return _initialize(root)
    return _initialize(root)


def _initialize(root):
    package = Path(__file__).resolve().parents[1]
    if root == package or root.is_relative_to(package):
        raise ValueError('Save author/article data outside the installed skill folder.')
    root.mkdir(parents=True, exist_ok=True)
    manifest = inside(root, 'studio.json')
    if not manifest.exists():
        write_json(manifest, {'schema_version': 1, 'created_at': now()})
    elif read_json(manifest).get('schema_version') != 1:
        raise ValueError('Unsupported workspace version.')
    for kind in ('profiles', 'sources', 'articles', 'styles'):
        inside(root, kind).mkdir(parents=True, exist_ok=True)
    if (root / 'hub.json').is_file() and read_json(root / 'hub.json').get('tool') == 'blog-studio':
        shared_readme = inside(root, '.shared', 'README.md')
        if not shared_readme.exists():
            atomic(
                shared_readme,
                SHARED_README,
            )
        from team_workspace import keep_setup

        keep_setup(root)
    return {'root': str(root), 'schema_version': 1}


def snapshot_profile(directory, record):
    rev = inside(directory, 'revisions', str(record['revision']))
    rev.mkdir(parents=True, exist_ok=True)
    write_json(rev / 'record.json', record)
    for name in ('VOICE.md', 'BACKGROUND.md', 'rules.json'):
        p = inside(directory, name)
        if p.exists():
            atomic(rev / name, p.read_bytes())


def voice_pin(root, profile_id, revision=None):
    directory, record = item(root, 'profiles', profile_id)
    if revision is None and record['status'] == 'retired':
        raise ValueError('This voice profile is retired. Choose an active profile for new work.')
    version = revision or record['revision']
    version_dir = inside(directory, 'revisions', str(version))
    if not (version_dir / 'record.json').is_file():
        raise ValueError('Unknown profile revision.')
    return {'profile_id': profile_id, 'revision': version}


def voice_handoff(root, profile_id, revision=None):
    """The pinned revision of a voice profile as a brand takes an author's voice: {id,
    revision, guide, status}, from that revision's record and guide."""
    pinned = voice_pin(root, profile_id, revision)
    directory, _ = item(root, 'profiles', profile_id)
    saved = inside(directory, 'revisions', str(pinned['revision']))
    record = read_json(saved / 'record.json')
    guide = saved / 'VOICE.md'
    return {
        'id': profile_id,
        'revision': pinned['revision'],
        'guide': guide.read_text(encoding='utf-8') if guide.is_file() else '',
        'status': record.get('status'),
    }


def style_pin(root, style_id, revision=None):
    import styles

    return styles.pin(root, style_id, revision)


def style_check(root, style_id, revision=None):
    import styles

    return styles.check(root, style_id, revision)


def style_command(root, args):
    import styles

    return styles.command(root, args)


def sample_choices(root, purpose):
    """Library sources that could become samples for a voice or style sheet. Reads only.

    `candidates` are ready sources without the purpose; `pending` are sources still
    waiting for text, whatever their purpose. A file uploaded for one blog is not listed."""
    candidates, pending = [], []
    for file in sorted(inside(root, 'sources').glob('*/record.json')):
        try:
            record = read_json(file)
        except (ValueError, OSError):
            continue
        purposes = record.get('purposes', [])
        if 'material' in purposes:
            continue
        row = {key: record.get(key) for key in ('id', 'name', 'author')}
        content = file.parent / 'content.md'
        if (
            record.get('status') != 'ready'
            or not content.is_file()
            or not read_text(content).strip()
        ):
            pending.append(row)
        elif purpose not in purposes:
            candidates.append(row)
    return {'candidates': candidates, 'pending': pending}


def validate_samples(root, values):
    for value in values:
        _, source = item(root, 'sources', value)
        if 'voice-sample' not in source['purposes']:
            raise ValueError(
                'Profile samples must be classified as authored voice-sample material.'
            )
        if source['status'] != 'ready':
            raise ValueError('Profile samples must have readable content.')


def profile_command(root, args):
    if args.action == 'create':
        value = identifier(args.id) if args.id else new_id(args.name)
        directory = inside(root, 'profiles', value)
        if directory.exists():
            raise ValueError('Profile already exists; use save to create a revision.')
        validate_samples(root, args.sample)
        record = {
            'id': value,
            'name': args.name,
            'revision': 1,
            'status': args.status,
            'sample_ids': args.sample,
            'created_at': now(),
        }
        guide = read_text(args.guide_file) if args.guide_file else ''
        if args.status == 'confirmed' and not guide.strip():
            raise ValueError('A confirmed profile needs a readable voice guide.')
        background = read_text(args.background_file) if args.background_file else ''
        rules = read_json(Path(args.rules_file)) if args.rules_file else {}
        validate_rules(rules)
        directory.mkdir()
        atomic(directory / 'VOICE.md', guide.encode())
        atomic(directory / 'BACKGROUND.md', background.encode())
        write_json(directory / 'rules.json', rules)
        persist(directory, 'profiles', record)
        snapshot_profile(directory, record)
        return record
    directory, record = item(root, 'profiles', args.id)
    if args.action == 'show':
        revision = args.revision or record['revision']
        saved = inside(directory, 'revisions', str(revision))
        if not (saved / 'record.json').exists():
            raise ValueError('Unknown profile revision.')
        return {
            **read_json(saved / 'record.json'),
            'guide': str(saved / 'VOICE.md'),
            'background': str(saved / 'BACKGROUND.md'),
            'rules': str(saved / 'rules.json'),
        }
    if args.action == 'retire':
        if args.confirmed is not True or args.expected_revision != record['revision']:
            raise ValueError('Confirm the current profile revision before retiring it.')
        if record['status'] != 'retired':
            record.update(status='retired', revision=record['revision'] + 1)
            persist(directory, 'profiles', record)
            snapshot_profile(directory, record)
        return record
    guide = read_text(args.guide_file)
    if not guide.strip():
        raise ValueError('Voice guide cannot be empty.')
    samples = args.sample if args.sample is not None else record['sample_ids']
    validate_samples(root, samples)
    rules = (
        read_json(Path(args.rules_file)) if args.rules_file else read_json(directory / 'rules.json')
    )
    validate_rules(rules)
    record['revision'] += 1
    if getattr(args, 'name', None):
        record['name'] = args.name
    record['sample_ids'] = samples
    record['status'] = args.status or record['status']
    atomic(directory / 'VOICE.md', guide.encode())
    if args.background_file:
        atomic(directory / 'BACKGROUND.md', read_text(args.background_file).encode())
    write_json(directory / 'rules.json', rules)
    persist(directory, 'profiles', record)
    snapshot_profile(directory, record)
    return record


def validate_rules(rules):
    if not isinstance(rules, dict):
        raise ValueError('Rules must be a JSON object.')
    for name in ('banished_words', 'banished_phrases'):
        if name in rules and (
            not isinstance(rules[name], list) or not all(isinstance(x, str) for x in rules[name])
        ):
            raise ValueError(f'{name} must be a list of strings.')
    for name in ('no_em_dashes', 'no_ascii_double_hyphen'):
        if name in rules and not isinstance(rules[name], bool):
            raise ValueError(f'{name} must be true or false.')


def shared_workspace(root):
    """True when this workspace saves to a Team Hub."""
    return inside(root, '.team-hub.json').exists()


def sharing_limits(text, original, original_name):
    """Size-limit findings for a source, before anything is written.

    Returns (text_problem, original_note). The extracted text is the evidence a
    shared blog depends on, so text over the limit is a problem. An oversized
    original is only a note: it stays on this computer while the text is shared.
    """
    from hub_store import size_problem

    text_problem = (
        size_problem('Its extracted text (content.md)', text.encode(), 'text') if text else None
    )
    original_note = (
        size_problem('Its original file ' + original_name, original) if original else None
    )
    return text_problem, original_note


def lone_messaging(purposes, outcome):
    """Approved messaging marks a library reference or one blog's file. On its own it would
    be saved and never read, so it is refused in a plain sentence."""
    if 'messaging' in (purposes or []) and not {'reference', 'material'} & set(purposes):
        raise ValueError(
            'Approved messaging is a role for a source, not a source on its own. Use '
            '--purpose reference --purpose messaging for the library, or --purpose material '
            "--purpose messaging for one blog's file. " + outcome
        )


def source_command(root, args):
    if args.action == 'add':
        lone_messaging(args.purpose, 'Nothing was saved.')
        original = Path(args.file).read_bytes() if args.file else None
        text = getattr(args, 'content', None)
        if text is None:
            text = read_text(args.text_file) if args.text_file else None
        extraction = None
        if text is None and args.file and Path(args.file).suffix.lower() in ('.md', '.txt'):
            text = original.decode('utf-8')
        if text is None and args.file and Path(args.file).suffix.lower() in ('.html', '.htm'):
            from performance import extract

            extraction, _ = extract(root, original, Path(args.file).suffix)
            text = extraction['text']
        status = args.status or ('ready' if text and text.strip() else 'pending')
        if status == 'ready' and not (text and text.strip()):
            raise ValueError(
                'Ready source needs nonempty extracted text; use pending/unavailable otherwise.'
            )
        local_only = 'material' in args.purpose  # With inspiration too: an example file.
        text_problem, original_note = (
            (None, None)
            if local_only
            else sharing_limits(text, original, Path(args.file).name if args.file else '')
        )
        if text_problem and shared_workspace(root):
            raise ValueError(
                "'"
                + args.name
                + "' is too large to share with the selected Team Hub. "
                + text_problem
                + ' Nothing was saved. Add a shorter excerpt with --text-file, or split the source.'
            )
        # Material gets an opaque id, so no file name reaches a blog's record or the Hub.
        value = 'material-' + uuid.uuid4().hex[:16] if local_only else new_id(args.name)
        if local_only:
            inside(root, '.uploads').mkdir(mode=0o700, exist_ok=True)
        directory = material(root, value) if local_only else inside(root, 'sources', value)
        directory.mkdir(parents=local_only)
        extension = Path(args.file).suffix.lower() if args.file else ''
        original_path = 'original' + extension if original is not None else None
        if original is not None:
            atomic(directory / original_path, original)
        if text is not None:
            atomic(directory / 'content.md', text.encode())
        record = {
            'id': value,
            'name': args.name,
            'origin': args.origin or (str(Path(args.file).resolve()) if args.file else ''),
            'original_filename': Path(args.file).name if args.file else None,
            'original_path': original_path,
            'original_sha256': digest(original) if original is not None else None,
            'content_sha256': digest(text.encode()) if text is not None else None,
            'purposes': args.purpose,
            'author': args.author,
            'status': status,
            'note': args.note,
            'revision': 1,
            'created_at': now(),
            'retrieved_at': now() if text else None,
        }
        if extraction:
            record['extraction'] = {k: v for k, v in extraction.items() if k != 'text'}
        # The team library's fields, when the caller gave any: a kind of post and an origin.
        library = getattr(args, 'library', None)
        if library:
            record['library'] = dict(library)
        persist(
            directory, 'sources', record
        )  # Recoverable intake before a potentially slow CLI call.
        from source_curator import enrich

        enrich(root, record, text)
        persist(directory, 'sources', record)
        notes = [note for note in (text_problem, original_note) if note]
        if notes:
            # Local-only detail for this response; not part of the saved record.
            return {
                **record,
                'sharing_limits': notes
                + [
                    'A Team Hub shares the extracted text; a file over the limit stays on this computer.'
                ],
            }
        return record
    directory, record = item(root, 'sources', args.id)
    if args.action == 'show':
        return {
            **record,
            'content_path': str(inside(directory, 'content.md'))
            if (directory / 'content.md').exists()
            else None,
            'original_file': str(inside(directory, record['original_path']))
            if record['original_path']
            else None,
        }
    if args.text_file:
        text = read_text(args.text_file)
    else:
        text = read_text(directory / 'content.md') if (directory / 'content.md').exists() else None
    status = args.status or record['status']
    if status == 'ready' and not (text and text.strip()):
        raise ValueError('Ready source needs extracted text.')
    if args.text_file and shared_workspace(root):
        text_problem, _ = sharing_limits(text, None, '')
        if text_problem:
            raise ValueError(
                "'"
                + record['name']
                + "' would be too large to share with the selected Team Hub. "
                + text_problem
                + ' Nothing was changed. Supply a shorter excerpt with --text-file.'
            )
    history = inside(directory, 'revisions', str(record['revision']))
    history.mkdir(parents=True, exist_ok=True)
    write_json(history / 'record.json', record)
    if (directory / 'content.md').exists():
        atomic(history / 'content.md', (directory / 'content.md').read_bytes())
    if args.text_file:
        atomic(directory / 'content.md', text.encode())
        record['content_sha256'] = digest(text.encode())
        record['retrieved_at'] = now()
    record['revision'] += 1
    record['status'] = status
    if record.get('analysis', {}).get('sha256') != record.get('content_sha256') and record.get(
        'analysis'
    ):
        record['analysis']['status'] = 'needs-analysis'
    if args.note is not None:
        record['note'] = args.note
    persist(directory, 'sources', record)
    from source_curator import enrich

    enrich(root, record, text)
    persist(directory, 'sources', record)
    return record


def artifact_fingerprint(directory, filename):
    p = inside(directory, filename)
    from local_reads import read

    return digest(read(p)) if p.exists() else None


def evidence_state(root, record):
    evidence = []
    for attached in record['sources']:
        if 'reference' not in attached['purposes']:
            continue
        directory, source = item(root, 'sources', attached['source_id'])
        from local_reads import read

        path = inside(directory, 'content.md')
        content = read(path) if path.is_file() else None
        evidence.append(
            {
                'id': source['id'],
                'revision': source['revision'],
                'status': source['status'],
                'hash': digest(content) if content is not None else None,
                'origin': source['origin'],
                'readable': bool(content and content.decode('utf-8').strip()),
            }
        )
    return evidence


def fingerprints(root, directory, record, evidence=None):
    evidence = evidence_state(root, record) if evidence is None else evidence
    return {
        'draft': artifact_fingerprint(directory, 'DRAFT.md'),
        'voice': record['voice'],
        'evidence': digest(json.dumps(evidence, sort_keys=True).encode()),
        'guidance': (record.get('guidance') or {}).get('revision'),
        'memory': digest(json.dumps(record['memory'], sort_keys=True).encode())
        if record.get('memory')
        else None,
        'hub_context': digest(
            json.dumps(record['hub_context']['selected'], sort_keys=True).encode()
        )
        if record.get('hub_context')
        else None,
    }


def ready_evidence(root, record):
    for entry in evidence_state(root, record):
        if entry['status'] == 'ready' and entry['readable']:
            return True
    return False


def freshness(root, directory, record):
    evidence = evidence_state(root, record)
    current = fingerprints(root, directory, record, evidence)
    reviews = {}
    for check in CHECKS:
        saved = record['reviews'].get(check)
        if saved is None:
            reviews[check] = {'status': 'not-run'}
            continue
        shown = dict(saved)
        keys = (
            ('draft', 'voice', 'guidance', 'hub_context', 'memory', 'evidence')
            if check in SOURCE_CHECKS
            else ('draft', 'voice', 'guidance', 'hub_context', 'memory')
        )
        if any(saved['inputs'].get(key) != current[key] for key in keys):
            shown['status'] = 'stale'
            shown['previous_status'] = saved['status']
        research_current = False
        if check == 'factual-support' and saved.get('result', {}).get('research_digest'):
            from studio_core import research_contract

            try:
                _, manifest = research_contract.read_bundle(directory / 'research')
                research_current = manifest['digest'] == saved['result']['research_digest']
            except (ValueError, OSError):
                pass
            if not research_current:
                shown['status'] = 'stale'
                shown['detail'] = 'The reviewed research changed or is unavailable.'
        if (
            check == 'factual-support'
            and not research_current
            and not any(e['status'] == 'ready' and e['readable'] for e in evidence)
        ):
            shown['status'] = 'unavailable'
            shown['detail'] = 'No readable factual references are selected.'
        reviews[check] = shown
    return reviews


def save_artifact(directory, kind, body, record, label='save'):
    previous = None
    target = inside(directory, kind.upper() + '.md')
    if target.exists():
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '-' + uuid.uuid4().hex[:8]
        previous = kind + '-' + stamp + '.md'
        atomic(inside(directory, 'history', previous), target.read_bytes())
    atomic(target, body.encode())
    if target.read_bytes() != body.encode():
        raise OSError(
            'Saved artifact readback did not match; inspect the retained file before continuing.'
        )
    record['stage'] = (
        'draft' if kind == 'draft' else 'outline' if kind == 'outline' else record['stage']
    )
    record['artifact_hashes'][kind] = digest(body.encode())
    record.setdefault('artifact_events', []).append(
        {
            'kind': kind,
            'before': previous,
            'after_sha256': record['artifact_hashes'][kind],
            'label': label[:200],
            'at': now(),
        }
    )
    record['artifact_events'] = record['artifact_events'][-100:]
    return {'path': str(target), 'sha256': record['artifact_hashes'][kind], 'reopened': True}


def checked_author(value):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 200:
        raise ValueError('Use an author name between 1 and 200 characters.')
    return value.strip()


def installed_guidance():
    """The guidance every article is written with is the installed skill version. What an
    article records of it is only the version its completed reviews were judged under: it
    selects no scripts or instructions, and a different installed version stops nothing."""
    from hub_store import VERSION

    return {'revision': VERSION, 'source': 'installed'}


def article_record(root, args, value):
    """Build new-article metadata without publishing a partially initialized article."""
    from writing_defaults import for_create

    default_voice = for_create(root, args)
    if default_voice:
        voice = {'mode': 'profile', **default_voice}
    elif args.profile:
        voice = {'mode': 'profile', **voice_pin(root, args.profile)}
    else:
        voice = {'mode': args.voice or 'preserve', 'tone': args.tone or ''}
    if voice['mode'] == 'profile' and args.tone:
        voice['tone'] = args.tone  # A nudge on top of the voice, not a replacement for it.
    stops = {
        'existing': 'review',
        'first-draft': 'draft',
        'outline-only': 'outline',
        'from-outline': 'draft',
        'interview': 'outline',
        'discover': 'brief',
    }
    record = {
        'id': value,
        'title': args.title,
        'mode': args.mode,
        'stage': 'intake',
        'author': checked_author(args.author) if args.author else '',
        'stop_point': args.stop or stops[args.mode],
        'research_policy': args.research,
        'voice': voice,
        'sources': [],
        'reviews': {},
        'artifact_hashes': {},
        'next_step': 'Gather missing material and relevant context.',
        'pending_question': None,
        'created_at': now(),
        'guidance': installed_guidance(),
    }
    record['writing_preferences'] = {
        key: getattr(args, key)
        for key in ('audience', 'blog_type', 'review_folder')
        if getattr(args, key, None) is not None
    }
    return record


def article_command(root, args):
    import saved_gate

    # A blog saved by the earlier flow is written only when it finished (saved_gate).
    saved_gate.command(root, args)
    if args.action == 'create':
        value = identifier(args.id) if args.id else new_id(args.title)
        directory = inside(root, 'articles', value)
        if directory.exists():
            raise ValueError('Article already exists.')
        record = article_record(root, args, value)
        directory.mkdir()
        persist(directory, 'articles', record)
        write_json(inside(root, '.active-article.json'), {'id': value})
        return record
    directory, record = item(root, 'articles', args.id)
    if args.action == 'show':
        sources = []
        for attached in record['sources']:
            source_directory, source = item(root, 'sources', attached['source_id'])
            sources.append(
                {
                    **attached,
                    'name': source['name'],
                    'status': source['status'],
                    'current_revision': source['revision'],
                    'changed_since_attach': source['revision'] != attached['revision'],
                    'content_path': str(inside(source_directory, 'content.md'))
                    if (source_directory / 'content.md').exists()
                    else None,
                }
            )
        return {
            **record,
            'directory': str(directory),
            'selected_sources': sources,
            'reviews': freshness(root, directory, record),
        }
    if args.action == 'restore':
        from author_workflow import restore

        return restore(root, args)
    if args.action in ('remember', 'forget', 'detach-context'):
        from experience import change_context

        change_context(record, args)
    elif args.action == 'rename':
        if not args.title.strip() or len(args.title.strip()) > 500:
            raise ValueError('Use a blog title between 1 and 500 characters.')
        record['title'] = args.title.strip()
    elif args.action == 'research-policy':
        record['research_policy'] = args.policy
        record.pop('research_from', None)  # The guided run reads the policy now.
    elif args.action == 'author':
        record['author'] = checked_author(args.name)
    elif args.action == 'attach':
        source_directory, source = item(root, 'sources', args.source)
        material_source = is_material(root, source_directory, source)
        if material_source != ('material' in (args.purpose or source['purposes'])) or (
            material_source and args.purpose and list(args.purpose) != ['material']
        ):
            raise ValueError(
                'A file uploaded for one blog is attached only as material, and only such a '
                'file can be. Nothing was changed.'
            )
        content = inside(source_directory, 'content.md')
        if shared_workspace(root) and content.is_file():
            text_problem, _ = sharing_limits(read_text(content), None, '')
            if text_problem:
                raise ValueError(
                    "Source '"
                    + source['name']
                    + "' cannot be attached to a shared blog. "
                    + text_problem
                    + ' Nothing was changed. Replace its text with a shorter excerpt first '
                    + '(source update --id '
                    + args.source
                    + ' --text-file …).'
                )
        roles = args.purpose or source['purposes']
        lone_messaging(roles, 'Nothing was changed.')
        entry = {'source_id': args.source, 'purposes': roles, 'revision': source['revision']}
        record['sources'] = [s for s in record['sources'] if s['source_id'] != args.source] + [
            entry
        ]
    elif args.action == 'save':
        body = read_text(args.file)
        if not body.strip():
            raise ValueError('Cannot save an empty artifact.')
        if args.kind == 'draft' and record['stop_point'] in ('outline', 'brief'):
            raise ValueError(
                'This task stops before drafting. Update its stop point only when the author requests a draft.'
            )
        if (
            args.kind == 'draft'
            and 'original' not in record['artifact_hashes']
            and record['mode'] == 'existing'
        ):
            raise ValueError('Save the imported original before saving an edited draft.')
        if args.kind == 'original' and (directory / 'ORIGINAL.md').exists():
            raise ValueError('Imported original is immutable; revisions belong in DRAFT.md.')
        import desk

        if args.kind == 'draft' and desk.on_desk(directory):
            # A blog on the desk takes a chat edit as a new version of each part it changed,
            # so the next desk save keeps it rather than writing over it.
            desk.reimport(root, args.id, body, 'chat', record)
            target = inside(directory, 'DRAFT.md')
            saved_artifact = {
                'path': str(target),
                'sha256': record['artifact_hashes']['draft'],
                'reopened': True,
                'on_desk': True,
            }
        else:
            saved_artifact = save_artifact(directory, args.kind, body, record, label=args.label)
    elif args.action == 'progress':
        record['stage'] = args.stage
        record['next_step'] = args.next_step
        record['pending_question'] = args.pending_question
        if args.stop:
            record['stop_point'] = args.stop
    elif args.action == 'context':
        from hub_workspace import active

        adapter = active(root)
        if adapter is None:
            raise ValueError('Select a Team Hub before attaching shared context.')
        context = read_json(Path(args.file))
        if (
            context.get('hub') != adapter.hub.id
            or context.get('conflicts')
            or context.get('truncated')
        ):
            raise ValueError(
                'Choose context from this hub and resolve applicable rule conflicts first.'
            )
        graph = adapter.hub.graph()
        selected = []
        for reference in context.get('selected', []):
            shared = graph['revisions'].get(reference.get('revision'))
            if (
                not shared
                or shared['item'] != reference.get('item')
                or shared['kind'] not in ('rule', 'context')
            ):
                raise ValueError('A selected shared context revision is unavailable.')
            selected.append({'item': shared['item'], 'revision': shared['revision']})
        record['hub_context'] = {
            'hub': adapter.hub.id,
            'revision': context['revision'],
            'selected': selected,
        }
    elif args.action == 'guidance':
        # Older pins (a commit plus task/runtime fields) stay readable; they move to history on adoption.
        selected = installed_guidance()
        previous = record.get('guidance')
        if previous and previous.get('revision') != selected['revision']:
            if not args.adopt:
                # Not a block on the article: it runs the installed version whatever it
                # records. Only the record, which its completed reviews are tied to, is kept.
                raise ValueError(
                    'This article already runs the installed Blog Studio '
                    + selected['revision']
                    + '; its completed reviews were judged under guidance '
                    + str(previous.get('revision'))
                    + ', and nothing needs changing. Use --adopt only when the author asks to '
                    're-judge it under the installed version; reviews become stale.'
                )
            record.setdefault('guidance_history', []).append(previous)
        if not previous or previous.get('revision') != selected['revision']:
            record['guidance'] = selected
    elif args.action == 'note':
        target = inside(directory, 'INTERVIEW.md' if args.kind == 'interview' else 'DECISIONS.md')
        old = target.read_text(encoding='utf-8') if target.exists() else ''
        atomic(target, (old + '\n\n' + args.text.strip()).strip().encode() + b'\n')
    elif args.action == 'voice':
        if args.profile:
            record['voice'] = {'mode': 'profile', **voice_pin(root, args.profile, args.revision)}
            if args.tone:
                record['voice']['tone'] = args.tone  # A nudge on top of the voice.
        else:
            record['voice'] = {'mode': args.voice, 'tone': args.tone or ''}
    elif args.action == 'review':
        data = read_json(Path(args.file)) if args.file else {}
        if not isinstance(data, dict):
            raise ValueError('Review result must be a JSON object.')
        if args.status == 'current' and not artifact_fingerprint(directory, 'DRAFT.md'):
            raise ValueError('A current review requires a saved manuscript.')
        if args.status == 'current' and (not isinstance(data.get('findings'), list)):
            raise ValueError(
                'Current review needs a findings list and actual completed-check evidence.'
            )
        status = args.status
        if args.check == 'factual-support' and not ready_evidence(root, record):
            status = 'unavailable'
            data = {'findings': [], 'detail': 'No readable factual references are selected.'}
        if args.check in record['reviews']:
            previous = record['reviews'][args.check]
            write_json(
                inside(
                    directory, 'history', 'review-' + args.check + '-' + uuid.uuid4().hex + '.json'
                ),
                previous,
            )
        record['reviews'][args.check] = {
            'status': status,
            'result': data,
            'inputs': fingerprints(root, directory, record),
            'checked_at': now(),
        }
    elif args.action == 'derive':
        body = read_text(args.file)
        name = identifier(args.name)
        target = inside(directory, 'derived', name + '.md')
        if target.exists():
            atomic(
                inside(directory, 'history', 'derived-' + name + '-' + uuid.uuid4().hex + '.md'),
                target.read_bytes(),
            )
        atomic(target, body.encode())
    persist(directory, 'articles', record)
    return {
        **record,
        'directory': str(directory),
        'reviews': freshness(root, directory, record),
        **({'saved_artifact': saved_artifact} if args.action == 'save' else {}),
    }


def parser():
    from command_outcomes import Parser

    p = Parser(description=__doc__)
    p.add_argument(
        '--compact',
        action='store_true',
        help='Print a bounded outcome envelope instead of the compatible full JSON result',
    )
    p.add_argument('--root', required=True, help='Absolute path to an author-chosen data workspace')
    groups = p.add_subparsers(dest='group', required=True)
    from blog_runner import add_parser as run_parser

    run_parser(groups)
    from desk_chat import add_parser as desk_parser

    desk_parser(groups)
    inventory = groups.add_parser('saved-work', help='inventory local saved-work dependencies')
    inventory.add_argument('--folder', action='append', default=[])
    groups.add_parser('init')
    listing = groups.add_parser('list')
    listing.add_argument('kind', choices=('profiles', 'sources', 'articles', 'styles'))
    from blog_library import add_parser as library_parser

    library_parser(groups)
    manage = groups.add_parser('manage')
    manage.add_argument('--port', type=int, default=0)
    manage.add_argument('--open', action='store_true')
    manage.add_argument('--harness', choices=('codex', 'claude'))
    from deep_research import add_parser as research_parser

    research_parser(groups)
    from editorial import add_parser as editorial_parser

    editorial_parser(groups)
    from experience import add_parser as experience_parser

    experience_parser(groups)
    from team_workspace import add_parser as team_parser

    team_parser(groups)
    from performance import add_parser as performance_parser

    performance_parser(groups)
    from author_workflow import add_parser as author_parser

    author_parser(groups)
    from prepublish import add_parser as prepublish_parser

    prepublish_parser(groups)
    from planning import add_parser as planning_parser

    planning_parser(groups)
    profiles = groups.add_parser('profile').add_subparsers(dest='action', required=True)
    create = profiles.add_parser('create')
    create.add_argument('--name', required=True)
    create.add_argument('--id')
    create.add_argument('--guide-file')
    create.add_argument('--background-file')
    create.add_argument('--rules-file')
    create.add_argument('--status', choices=('provisional', 'confirmed'), default='provisional')
    create.add_argument('--sample', action='append', default=[])
    save = profiles.add_parser('save')
    save.add_argument('--id', required=True)
    save.add_argument('--name')
    save.add_argument('--guide-file', required=True)
    save.add_argument('--background-file')
    save.add_argument('--rules-file')
    save.add_argument('--status', choices=('provisional', 'confirmed'))
    save.add_argument('--sample', action='append')
    show = profiles.add_parser('show')
    show.add_argument('--id', required=True)
    show.add_argument('--revision', type=int)
    retire = profiles.add_parser(
        'retire', help='Retire a current voice profile; keep existing pinned revisions'
    )
    retire.add_argument('--id', required=True)
    retire.add_argument('--expected-revision', required=True, type=int)
    retire.add_argument('--confirmed', action='store_true', required=True)
    style_group = groups.add_parser('style').add_subparsers(dest='action', required=True)
    create = style_group.add_parser('create')
    create.add_argument('--name', required=True)
    create.add_argument('--id')
    create.add_argument('--guide-file')
    create.add_argument('--status', choices=('provisional', 'confirmed'), default='provisional')
    create.add_argument('--sample', action='append', default=[])
    save = style_group.add_parser('save')
    save.add_argument('--id', required=True)
    save.add_argument('--name')
    save.add_argument('--guide-file', required=True)
    save.add_argument('--status', choices=('provisional', 'confirmed'))
    save.add_argument('--sample', action='append')
    show = style_group.add_parser('show')
    show.add_argument('--id', required=True)
    show.add_argument('--revision', type=int)
    retire = style_group.add_parser('retire')
    retire.add_argument('--id', required=True)
    retire.add_argument('--expected-revision', required=True, type=int)
    retire.add_argument('--confirmed', action='store_true', required=True)
    sources = groups.add_parser('source').add_subparsers(dest='action', required=True)
    add = sources.add_parser('add')
    add.add_argument('--name', required=True)
    add.add_argument('--file')
    add.add_argument('--text-file')
    add.add_argument('--origin')
    add.add_argument('--purpose', action='append', choices=PURPOSES, required=True)
    add.add_argument('--author', default='')
    add.add_argument('--note', default='')
    add.add_argument('--status', choices=('ready', 'pending', 'unavailable'))
    show = sources.add_parser('show')
    show.add_argument('--id', required=True)
    update = sources.add_parser('update')
    update.add_argument('--id', required=True)
    update.add_argument('--text-file')
    update.add_argument('--status', choices=('ready', 'pending', 'unavailable'))
    update.add_argument('--note')
    articles = groups.add_parser('article').add_subparsers(dest='action', required=True)
    create = articles.add_parser('create')
    create.add_argument('--title', required=True)
    create.add_argument('--id')
    create.add_argument('--mode', choices=MODES, required=True)
    create.add_argument('--profile')
    create.add_argument('--author')
    create.add_argument('--voice', choices=('preserve', 'tone'))
    create.add_argument('--tone')
    create.add_argument('--audience')
    create.add_argument('--blog-type')
    create.add_argument('--review-folder')
    create.add_argument(
        '--research', choices=('supplied-only', 'web-allowed', 'unspecified'), default='unspecified'
    )
    create.add_argument('--stop', choices=('draft', 'outline', 'review', 'brief'))
    show = articles.add_parser('show')
    show.add_argument('--id', required=True)
    rename = articles.add_parser('rename')
    rename.add_argument('--id', required=True)
    rename.add_argument('--title', required=True)
    policy = articles.add_parser('research-policy')
    policy.add_argument('--id', required=True)
    policy.add_argument('--policy', choices=('supplied-only', 'web-allowed'), required=True)
    author = articles.add_parser('author')
    author.add_argument('--id', required=True)
    author.add_argument('--name', required=True)
    for operation in ('remember', 'forget'):
        memory = articles.add_parser(operation)
        memory.add_argument('--id', required=True)
        memory.add_argument('--key', required=True)
        if operation == 'remember':
            memory.add_argument('--file', required=True)
    detach = articles.add_parser('detach-context')
    detach.add_argument('--id', required=True)
    detach.add_argument('--item', required=True)
    attach = articles.add_parser('attach')
    attach.add_argument('--id', required=True)
    attach.add_argument('--source', required=True)
    attach.add_argument('--purpose', action='append', choices=PURPOSES)
    save = articles.add_parser('save')
    save.add_argument('--id', required=True)
    save.add_argument('--kind', choices=('brief', 'original', 'draft', 'outline'), required=True)
    save.add_argument('--file', required=True)
    save.add_argument(
        '--label', default='save', help='Operation name, such as proofread, for recovery'
    )
    restore = articles.add_parser('restore')
    restore.add_argument('--id', required=True)
    restore.add_argument('--kind', choices=('draft', 'outline'), default='draft')
    restore.add_argument('--revision', required=True)
    restore.add_argument('--expected')
    restore.add_argument('--apply', action='store_true')
    progress = articles.add_parser('progress')
    progress.add_argument('--id', required=True)
    progress.add_argument(
        '--stage',
        choices=('intake', 'interview', 'brief', 'outline', 'draft', 'review', 'complete'),
        required=True,
    )
    progress.add_argument('--next-step', required=True)
    progress.add_argument('--pending-question')
    progress.add_argument('--stop', choices=('draft', 'outline', 'review', 'brief'))
    context = articles.add_parser('context')
    context.add_argument('--id', required=True)
    context.add_argument('--file', required=True)
    guidance = articles.add_parser(
        'guidance', help='Record the installed guidance version for an article'
    )
    guidance.add_argument('--id', required=True)
    guidance.add_argument(
        '--adopt',
        action='store_true',
        help='Author-requested: replace a different recorded version; reviews become stale',
    )
    note = articles.add_parser('note')
    note.add_argument('--id', required=True)
    note.add_argument('--kind', choices=('interview', 'decision'), required=True)
    note.add_argument('--text', required=True)
    voice = articles.add_parser('voice')
    voice.add_argument('--id', required=True)
    voice.add_argument('--profile')
    voice.add_argument('--revision', type=int)
    voice.add_argument('--voice', choices=('preserve', 'tone'), default='preserve')
    voice.add_argument('--tone')
    review = articles.add_parser('review')
    review.add_argument('--id', required=True)
    review.add_argument('--check', choices=CHECKS, required=True)
    review.add_argument('--status', choices=('current', 'unavailable', 'failed'), required=True)
    review.add_argument('--file')
    derive = articles.add_parser('derive')
    derive.add_argument('--id', required=True)
    derive.add_argument('--name', required=True)
    derive.add_argument('--file', required=True)
    from google_workflow import add_parser

    add_parser(groups)
    return p


def main():
    p = parser()
    args, unknown = p.parse_known_args()
    # `run create` takes no options any more: whatever it is given, it says where new work
    # starts (below). Every other command refuses what it does not know, as before.
    if unknown and not (args.group == 'run' and getattr(args, 'action', None) == 'create'):
        p.error('unrecognized arguments: ' + ' '.join(unknown))
    root = Path(args.root).expanduser()
    if not root.is_absolute():
        p.error('--root must be absolute')
    # Inventory must preserve links for its read-only exclusion checks.
    root = root.absolute() if args.group == 'saved-work' else root.resolve()
    from hub_store import HubError

    try:
        import saved_gate

        # Every subcommand: a blog saved by the earlier flow is changed only as saved_gate
        # allows, before anything is fetched or written.
        saved_gate.command(root, args)
        if args.group == 'saved-work':
            from saved_work import scan

            print(json.dumps(scan(root, args.folder), indent=2))
            return 0
        if args.group == 'team':
            from team_workspace import command

            result = command(root, args)
            if args.compact:
                from command_outcomes import compact

                result = compact(result, args)
            print(json.dumps(result, indent=2))
            return 0
        if args.group == 'run' and args.action == 'create':
            raise ValueError(
                'New Blog Studio work starts with studio.py --root PATH desk create --input FILE. Saved run operations remain available.'
            )
        from team_workspace import before, saved, space

        team_mutation = args.group in (
            'article',
            'profile',
            'style',
            'source',
            'run',
            'google',
            'library',
            'research',
            'editorial',
        ) and args.action not in (
            'show',
            'status',
            'list',
            'collections',
            'find',
            'read',
            'board',
            'inbox',
            'assets',
            'compare',
            'capabilities',
        )
        if args.group == 'google' and args.action == 'pull' and not args.accept:
            team_mutation = False
        if team_mutation:
            before(
                root,
                getattr(args, 'id', None)
                if args.group in ('article', 'run', 'editorial', 'research', 'google')
                else None,
            )
        if args.group == 'manage':
            from management import main as manage

            return manage(root, args.port, args.open, args.harness)
        if args.group == 'desk':
            from desk_chat import command

            result = command(root, args)
        elif args.group == 'run':
            from blog_runner import command

            result = command(root, args)
        elif args.group == 'library' and args.action in ('collections', 'find', 'read'):
            from blog_library import command

            result = command(root, args)
        elif args.group == 'google' and args.action == 'pull':
            from google_workflow import command

            with locked(root):
                result = command(root, args)
                if args.accept:
                    from management import share

                    _, record = item(root, 'articles', args.id)
                    result['hub_sync'] = share(root, 'article', record).get('hub_sync')
        elif args.group == 'plan':
            from planning import report

            result = report(root, args.topic)
        elif args.group == 'prepublish':
            from prepublish import report

            result = report(root, args.id, args.title_limit)
        elif args.group in ('resume', 'passages', 'check', 'cache'):
            from performance import command

            result = command(root, args)
        elif args.group in ('home', 'context', 'readiness'):
            from experience import command

            result = command(root, args)
        elif args.group in ('status', 'route', 'changes') or (
            args.group == 'defaults' and args.action == 'show'
        ):
            from author_workflow import command

            result = command(root, args)
        elif args.group == 'editorial' and args.action in ('board', 'inbox', 'assets'):
            from editorial import command

            result = command(root, args)
        elif args.group == 'research' and args.action == 'status':
            from deep_research import command

            result = command(root, args)
        elif args.group == 'init':
            result = initialize(root)
        elif args.group == 'list':
            # A pure read: it does not take the exclusive workspace lock.
            if not (root / 'studio.json').is_file():
                raise ValueError('Initialize this workspace first.')
            result = []
            if args.kind == 'styles':
                # Starters not yet copied into this workspace are listed too, and nothing is written.
                import styles

                result = styles.catalog(root)['styles']
            else:
                for folder in sorted(inside(root, args.kind).iterdir()):
                    if folder.is_dir():
                        _, record = item(root, args.kind, folder.name)
                        result.append(record)
        else:
            if not (root / 'studio.json').is_file():
                raise ValueError('Initialize this workspace first.')
            with locked(root):
                if args.group in ('select', 'defaults'):
                    from author_workflow import command

                    result = command(root, args)
                elif args.group == 'library':
                    from blog_library import command

                    result = command(root, args)
                elif args.group == 'research':
                    from deep_research import command

                    result = command(root, args)
                elif args.group == 'editorial':
                    from editorial import command

                    result = command(root, args)
                elif args.group == 'profile':
                    result = profile_command(root, args)
                elif args.group == 'style':
                    result = style_command(root, args)
                elif args.group == 'source':
                    result = source_command(root, args)
                elif args.group == 'google':
                    from google_workflow import command

                    result = command(root, args)
                else:
                    result = article_command(root, args)
                mutation_group = (
                    'article'
                    if args.group in ('editorial', 'research')
                    else 'source'
                    if args.group == 'library' and args.action == 'curate'
                    else args.group
                )
                if args.group == 'google':
                    mutation_group = (
                        'source'
                        if args.action == 'source'
                        else 'article'
                        if args.action not in ('compare', 'capabilities', 'status')
                        else None
                    )
                # One blog's uploaded files stay on this computer: never offered to the Hub.
                local_material = mutation_group == 'source' and 'material' in (
                    result.get('purposes') or []
                )
                if (
                    mutation_group in ('profile', 'source', 'article')
                    and args.action != 'show'
                    and not (args.action == 'restore' and not args.apply)
                    and not local_material
                ):
                    from hub_workspace import active
                    from hub_store import HubError

                    try:
                        adapter = active(root)
                        if adapter:
                            result['hub_sync'] = adapter.publish_mutation(mutation_group, result)
                    except OSError as exc:
                        result['hub_sync'] = {
                            'status': 'local-saved-not-shared',
                            'error': 'Hub filesystem access failed (' + type(exc).__name__ + ').',
                            'next_step': 'Local work is saved. Check sandbox/filesystem access to the selected Hub clone, then retry Hub sync; do not repeat the local operation.',
                        }
                    except HubError as exc:
                        result['hub_sync'] = {
                            'status': 'local-saved-not-shared',
                            'error': str(exc),
                            'next_step': 'Retry the selected workspace import after resolving the hub issue.',
                        }
        if team_mutation and space(root):
            ident = (
                result.get('id')
                if isinstance(result, dict)
                and args.group in ('article', 'run', 'editorial', 'research', 'google')
                else None
            )
            result['team_sync'] = saved(root, ident)
        if args.compact:
            from command_outcomes import compact

            print(json.dumps(compact(result, args), ensure_ascii=False))
        elif getattr(args, 'format', None) == 'markdown' and 'card' in result:
            print(result['card'])
        else:
            print(json.dumps(result, indent=2, ensure_ascii=False))
    except (HubError, OSError, ValueError, KeyError, TypeError) as exc:
        if args.compact:
            from command_outcomes import failure

            print(json.dumps(failure(str(exc))))
        else:
            print(f'Blog Studio: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
