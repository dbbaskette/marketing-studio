"""Parts: the pack's judgement files as the page shows them, edited, accepted and
compared with the current pack, and the page's view of a working copy.
marketing_studio.brand_store re-exports every name here."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import stat
import time
from pathlib import Path

from .errors import WorkspaceError

from .brand_files import files_in, library_summary, no_links, put, read_json, same
from .brand_tasks import guess_variant
from .brand_terms import JUDGEMENT, LIBRARIES, MEDIA, PARTS, SEALS, SEEN
from .brand_work import LIVE, TASKS, _read, _record, folder_of, idle, inside, keep, record


def _store():
    """marketing_studio.brand_store, read when called. Callers and tests replace names on it
    (LOCK, git, walk, write_json and others), and a call made here reaches what they put there."""
    from . import brand_store
    return brand_store


def judgement(layouts) -> dict:
    """The layouts' judgement fields, by variant and layout id, with each layout's name."""
    shown = {}
    for variant, measured in ((layouts or {}).get('variants') or {}).items():
        shown[variant] = {}
        for layout in measured.get('layouts') or []:
            if isinstance(layout, dict) and isinstance(layout.get('id'), str):
                shown[variant][layout['id']] = {'name': layout.get('name'),
                                                **{k: layout[k] for k in JUDGEMENT if k in layout}}
    return shown


def part_content(pack: Path, part: str):
    """A part as the page shows it and the person edits it: text, or None when absent."""
    file = pack / PARTS[part][0]
    if not file.is_file():
        return None
    if part == 'guide':
        return file.read_text(encoding='utf-8')
    value = read_json(file)
    if value is None:
        return file.read_text(encoding='utf-8', errors='replace')
    if part == 'roles' and isinstance(value, dict):
        value = {k: v for k, v in value.items() if k not in SEALS}
    if part == 'layouts':
        value = judgement(value)
    return json.dumps(value, indent=2, ensure_ascii=False)


def digest(text) -> str | None:
    return None if text is None else hashlib.sha256(text.encode('utf-8')).hexdigest()


# Each part as the page shows it, with its SHA-256, by the part's file:
# {(file, part): (the file's mark, the content, its digest)}. A part is read and hashed
# again unless its file's mark is the same: what it is (a link is never followed), its
# inode, size, and modification and change times. Every change to the file changes one of
# them, whoever makes it, unless it falls in the same tick of the clock as the state that
# was read; so a part is kept only when its file had already been as it was for SETTLED
# seconds, longer than any file system's tick. Save decides by these digests.
SETTLED = 2.0
_PARTS: dict = {}


def _now() -> int:
    return time.time_ns()


def _seen(path):
    """A file or folder, not followed when it is a link, as a look that opens nothing tells
    one state of it from another; None when it is not there."""
    try:
        found = os.lstat(path)
    except OSError:
        return None
    return found.st_mode, found.st_ino, found.st_size, found.st_mtime_ns, found.st_ctime_ns


def _part(folder: Path, part: str, hashed: bool = True) -> tuple:
    """part_content(folder, part), and its digest when `hashed`: read and hashed again only
    when the part's file is not as it was when it was last read."""
    file = folder / PARTS[part][0]
    slot, mark = (str(file), part), _seen(file)
    held = _PARTS.get(slot)
    if held is not None and held[0] == mark and (held[2] is not None or not hashed):
        return held[1], held[2]
    content = part_content(folder, part)
    digest = _store().digest(content) if hashed and content is not None else None
    if content is not None and mark is not None and stat.S_ISREG(mark[0]) and _seen(file) == mark \
            and _now() - mark[4] >= SETTLED * 1_000_000_000:
        if len(_PARTS) >= 64:
            _PARTS.clear()
        _PARTS[slot] = (mark, content, digest)
    else:
        _PARTS.pop(slot, None)
    return content, digest


def parts(work: dict) -> list[dict]:
    if work['kind'] != 'brand':
        return []
    pack = inside(work) / 'pack'
    current = folder_of(work['key']) / 'current'
    shown = []
    for part, (file, title) in PARTS.items():
        content, hashed = _part(pack, part)
        if content is None:
            continue
        kept = work['parts'].get(part) or {}
        before = _part(current, part, hashed=False)[0] if work['update'] else None
        if kept.get('accepted') == hashed:
            status = 'accepted'
        elif work['update'] and same(part, content, before):
            status = 'unchanged'
        else:
            status = 'review'
        shown.append({'id': part, 'file': file, 'title': title, 'state': status,
                      'by': kept.get('by') or ('current pack' if work['update'] else 'draft'),
                      'quotes': kept.get('quotes') or [], 'note': kept.get('note'),
                      'content': content, 'current': before if work['update'] else None})
    return shown


def apply_part(work: dict, part: str, value, by: str, quotes=(), pack=None) -> None:
    """Write one judgement file from a value the person or the assistant gave, into the
    working pack or the copy of it `pack` names."""
    if part not in PARTS:
        raise WorkspaceError('Choose a part of the pack from this page.')
    pack = Path(pack) if pack is not None else inside(work) / 'pack'
    file = pack / PARTS[part][0]
    if part == 'guide':
        if not isinstance(value, str) or not value.strip() or len(value) > 400_000:
            raise WorkspaceError('guide.md must be Markdown text, under the headings the format names.')
        put(file, (value.rstrip() + '\n').encode('utf-8'))
    elif part == 'layouts':
        if not isinstance(value, dict):
            raise WorkspaceError('Give the layouts as {variant: {layout id: {fields}}}.')
        layouts = read_json(file, {}) or {}
        variants = layouts.get('variants') or {}
        for variant, given in value.items():
            if variant not in variants or not isinstance(given, dict):
                raise WorkspaceError(f'layouts.json has no variant {variant}.')
            by_id = {layout.get('id'): layout for layout in variants[variant].get('layouts') or []}
            by_name = {layout.get('name'): layout for layout in variants[variant].get('layouts') or []}
            for named, fields in given.items():
                layout = by_id.get(named) or by_name.get(named)
                if layout is None or not isinstance(fields, dict):
                    raise WorkspaceError(f'{variant} has no layout {named}.')
                for field in JUDGEMENT:
                    if field in fields and fields[field] is not None:
                        layout[field] = fields[field]
                    else:
                        layout.pop(field, None)
        _store().write_json(file, layouts)
    else:
        if not isinstance(value, dict):
            raise WorkspaceError(f'{PARTS[part][0]} must be one JSON object.')
        if part == 'roles':
            value = {k: v for k, v in value.items() if k not in SEALS}
            value['schema'], value['id'] = 1, work['id']
        _store().write_json(file, value)
    kept = work['parts'].setdefault(part, {})
    kept.update(by=by, quotes=[q for q in quotes if isinstance(q, dict)][:200], note=None,
                accepted=None)


def parse_part(part: str, text):
    if not isinstance(text, str):
        raise WorkspaceError('Give the part as text.')
    if part == 'guide':
        return text
    try:
        return json.loads(text)
    except ValueError as failure:
        raise WorkspaceError(f'That is not JSON the pack can keep ({failure}). Correct it and save '
                             'again.') from failure


def edit(key: str, part: str, text) -> dict:
    """The person's own version of a part, accepted as it is."""
    with _store().LOCK:
        work = record(key)
        idle(key)
        apply_part(work, part, parse_part(part, text), 'you')
        work['parts'][part]['accepted'] = _store().digest(part_content(inside(work) / 'pack', part))
        return keep(work)


def accept(key: str, part: str) -> dict:
    with _store().LOCK:
        work = record(key)
        idle(key)
        if part not in PARTS or part_content(inside(work) / 'pack', part) is None:
            raise WorkspaceError('Choose a part of the pack from this page.')
        work['parts'].setdefault(part, {})['accepted'] = _store().digest(part_content(inside(work) / 'pack', part))
        return keep(work)



# What view() shows of a working copy straight from its record (work.json).
RECORDED = ('key', 'kind', 'id', 'name', 'update', 'libraryKind', 'task', 'extracted', 'notes',
            'clashes', 'checked')
# The view of a working copy whose task is running, for the page's polls (one every second
# and a half until the task ends): {key: (the task's LIVE entry, the mark of every file and
# folder that view read or listed, the view)}. A poll is answered from it, with the record
# and the task's lines read again, while that same task is still running and every one of
# those marks is the same; nothing is walked, read or hashed for it, and LOCK is held only
# to read the record. Marketing Studio changes no file of a working copy while its task runs
# except as the task itself, and what the task puts in place, or a person changes by hand,
# changes a mark. Anything else walks the working copy and reads it whole, as before: the
# first view of a running task, one after any such change, and every view once the task
# has ended.
_SHOWN: dict = {}


def _places(key: str) -> list[Path]:
    """Every file and folder view() reads that is known from the working copy's key."""
    base = folder_of(key)
    kind, _, ident = key.partition('-')
    here = inside({'key': key, 'kind': kind, 'id': ident})
    pack, current = here / 'pack', base / 'current'
    files = dict.fromkeys(('tokens.json', *(file for file, _ in PARTS.values())))
    return [base / 'brands', here, here / 'sources', here / 'library.zip', here / 'contact-sheet.svg',
            pack, *(pack / file for file in files), current, *(current / file for file in files),
            base / 'brands' / LIBRARIES]


def _listed(key: str, walked) -> list[Path]:
    """Every file and folder view() lists: the sources, and the icon libraries beside the pack."""
    base = folder_of(key)
    kind, _, ident = key.partition('-')
    sources = inside({'key': key, 'kind': kind, 'id': ident}) / 'sources'
    found = {}
    for path, _ in walked:
        if sources in path.parents:
            found[path] = None
            found.update((parent, None) for parent in path.parents if sources in parent.parents)
    for library in (base / 'brands' / LIBRARIES).glob('*'):
        found[library] = found[library / 'library.zip'] = None
    return list(found)


def _marks(paths) -> list[tuple]:
    return [(path, _seen(path)) for path in paths]


def _polled(key):
    """view(key) for a poll while the task it last showed is still running and nothing it
    read or listed has changed; None when the working copy is to be walked and read."""
    held = _SHOWN.get(key) if isinstance(key, str) else None
    if held is None:
        return None
    live, marks, shown = held
    with _store().LOCK:
        alive = TASKS.get(key)
        if LIVE.get(key) is not live or not (alive and alive[0].is_alive()):
            _SHOWN.pop(key, None)   # that task ended, or its working copy was discarded
            return None
        try:
            work = _read(key)       # the record as it is now, with the task's newest lines
        except WorkspaceError:
            return None
    task = work.get('task')
    if not isinstance(task, dict) or task.get('state') != 'running' \
            or any(_seen(path) != mark for path, mark in marks):
        return None
    return {**copy.deepcopy(shown), **{name: work.get(name) for name in RECORDED}}


def _remember(key: str, live, early: list, listed: list, shown: dict) -> None:
    """Keep a view just made for the polls of the task `live` that was running before it
    was made, when that task still runs and nothing the view read changed while it was
    made (`early` is the marks of `_places(key)` taken before the working copy was walked)."""
    for other in [other for other, held in list(_SHOWN.items()) if LIVE.get(other) is not held[0]]:
        _SHOWN.pop(other, None)
    task, alive = shown.get('task'), TASKS.get(key)
    if live is None or LIVE.get(key) is not live or not (alive and alive[0].is_alive()) \
            or not isinstance(task, dict) or task.get('state') != 'running':
        return
    if _marks(path for path, _ in early) != early:
        return
    _SHOWN[key] = (live, early + _marks(listed), copy.deepcopy(shown))


def view(key: str) -> dict:
    """What the page shows of a working copy: its files walked once, and each part read
    and hashed once. A poll while its task runs is answered from the view before it, while
    nothing that view read or listed has changed (`_SHOWN`)."""
    shown = _polled(key)
    if shown is not None:
        return shown
    # Before the walk: a change made while the view is put together is then seen.
    live = LIVE.get(key) if isinstance(key, str) else None
    early = _marks(_places(key))
    shown, walked = _view(key)
    _remember(key, live, early, _listed(key, walked), shown)
    return shown


def _view(key: str) -> tuple[dict, list]:
    """view(key) from the working copy as it is, and the walk of it that was made."""
    work, walked = _record(key)
    here = inside(work)
    shown = {k: work.get(k) for k in RECORDED}
    sources = files_in(here / 'sources', walked)
    shown['sources'] = sources
    if work['kind'] == 'library':
        sheet = here / 'contact-sheet.svg'
        shown['library'] = {**library_summary(here / 'library.zip'),
                            'sheet': 'contact-sheet.svg' if sheet.is_file() else None} \
            if (here / 'library.zip').is_file() else None
        shown['ready'] = save_ready(work)
        return shown, walked
    pack = here / 'pack'
    tokens = read_json(pack / 'tokens.json', {}) or {}
    shown['tokens'] = {
        'colors': [{k: c.get(k) for k in ('name', 'light', 'dark', 'usage')}
                   for c in tokens.get('colors') or [] if isinstance(c, dict)],
        'styles': [{k: s.get(k) for k in ('name', 'group', 'fontSize', 'lineHeight', 'fontWeight')}
                   for s in (tokens.get('type') or {}).get('styles') or [] if isinstance(s, dict)],
        'families': (tokens.get('type') or {}).get('families') or {}} if tokens else None
    layouts = read_json(pack / 'layouts.json', {}) or {}
    shown['layouts'] = {variant: [{'id': l.get('id'), 'name': l.get('name'), 'used': l.get('used'),
                                   'preview': f"pack/{l['preview']}" if l.get('preview') else None,
                                   'relationship': l.get('relationship')}
                                  for l in measured.get('layouts') or [] if isinstance(l, dict)]
                        for variant, measured in (layouts.get('variants') or {}).items()}
    brand = read_json(pack / 'brand.json', {}) or {}
    shown['roles'] = roles(brand, tokens)
    shown['parts'] = parts(work)
    shown['choices'] = {
        'exports': [s['name'] for s in sources if '/' not in s['name']
                    and s['name'].lower().endswith(('.zip', 'tokens.json'))],
        'templates': [{'source': s['name'], 'variant': guess_variant(s['name'])}
                      for s in sources if s['name'].lower().endswith('.pptx')],
        'libraries': sorted(path.name for path in (folder_of(key) / 'brands' / LIBRARIES).glob('*')
                            if (path / 'library.zip').is_file())}
    shown['ready'] = save_ready(work, shown['parts'])
    return shown, walked


def roles(brand: dict, tokens: dict) -> dict:
    """Each variant's colour roles with the colour each one names, for swatches."""
    colours = {c.get('name'): c for c in tokens.get('colors') or [] if isinstance(c, dict)}
    shown = {}
    for variant, values in (brand.get('variants') or {}).items():
        if not isinstance(values, dict):
            continue
        theme = values.get('theme') if values.get('theme') in ('light', 'dark') else 'light'
        shown[variant] = []
        for role, colour in (values.get('colors') or {}).items():
            found = colours.get(colour) or {}
            value = (found.get('dark') or found.get('light')) if theme == 'dark' else found.get('light')
            shown[variant].append({'role': role, 'color': colour,
                                   'value': value if isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value) else None})
    return shown


def save_ready(work: dict, shown_parts: list[dict] | None = None) -> str | None:
    """Why Save cannot run yet, or None. `shown_parts` is parts(work) when the caller has
    just read them."""
    task = work.get('task') or {}
    if task.get('state') == 'running':
        return 'Wait for what is running to finish.'
    if work.get('clashes'):
        return 'Choose which file to keep for each source whose name was taken.'
    if not work.get('extracted') and (work['kind'] == 'library' or not work['update']):
        return 'Extract first.'
    if work['kind'] == 'brand':
        waiting = [p['title'] for p in (parts(work) if shown_parts is None else shown_parts)
                   if p['state'] == 'review']
        if waiting:
            return 'Accept or edit each part first: ' + ', '.join(waiting) + '.'
    return None


def file(key: str, path) -> tuple[str, bytes]:
    """A picture in the working copy, for the page: a preview or the contact sheet."""
    work = record(key)
    here = inside(work)
    if not isinstance(path, str) or not path.lower().endswith(SEEN):
        raise WorkspaceError('Only previews and contact sheets are shown.')
    found = no_links(here / path).resolve()
    if here.resolve() not in found.parents or not found.is_file():
        raise WorkspaceError('That picture is not in this working copy.')
    if found.stat().st_size > 10_000_000:
        raise WorkspaceError('This preview is too large to show.')
    return MEDIA[found.suffix.lower()], found.read_bytes()
