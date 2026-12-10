"""What sharing a workspace with teammates needs: who drives an item, the computer's own
notifications, what the workspace has published, and an item's folder brought in.

What a caller needs to know
---------------------------
    team.computer()                          # this computer's identifier, made once
    team.claim(space)                        # the driver this person on this computer is
    team.driver(space, record)               # {'name', 'here', 'since'} or None
    team.ours(space, record)                 # may this computer change the item?
    team.elsewhere(space, record)            # why not, in a sentence; None when it may

    notifier = team.Notifier()               # the computer's own notifications
    notifier.can()                           # (True, None) or (False, a sentence)
    notifier.send('Rolling restarts')        # its title, and that it needs a decision

    team.publish(space, ident, title, ready, by)   # the next revision, as a tag; never moved
    team.published(space)                    # each item's latest revision
    team.revisions(space, ident)             # how many of one item's there are
    team.taken(folder)                       # who took an item from this computer
    team.fetch_tags(space); team.send_tags(space)  # with the shared repository

    team.unacceptable(folder)                # why a folder cannot be brought in, or None
    team.overlaps(folder, root)              # 'inside', 'holds' or None, folder by folder
    team.copy_in(folder, target)             # the copy; the folder itself is only read

- A driver is kept in an item's run record as {'name', 'computer', 'since'}: the git
  identity, this computer's identifier and when. The identifier is random, made once, and
  kept in the per-user data folder as `computer.json`. It says nothing about the person
  or the computer.
- A workspace that is a folder on one computer has no drivers: `driver` is None and `ours`
  is true for every item there. In a shared workspace an item is ours only while
  its record names this computer. One that names nobody is nobody's until it is taken.
- Notifications go through a command that can be replaced: the variable the studio passes
  in as NOTIFY names a program that is given the title and the sentence as two arguments.
  Without it, macOS's own `osascript` is used, or `notify-send` where that is installed.
  What is said is handed over as arguments, never written into a script. Where there is
  none, `can` says so.
- A published revision is an annotated tag on the commit where the workspace stood:
  `<folder>/<id>/<mark><number>`, under the studio's own tool folder first when
  TAG_UNDER_TOOL is true, with REVISION_MARK before the number (`<folder>/<id>/r3`, or
  `<tool>/<folder>/<id>/3`). Its message says what the page lists. A tag is never made
  twice, never moved and never pushed with force.
- Bringing a folder in reads it and never writes to it. A symbolic link, a repository of
  its own below the top, or a file larger than LARGEST is refused, because the workspace
  would not take it. The top folder's own `.git`, lock files and the guidance caches are
  not copied.
- `overlaps(folder, root)` compares folders, not spellings (only the folders' own identity
  is read, never what they hold): 'inside'
  when the folder is `root` or lies inside it, 'holds' when `root` lies inside the folder,
  None when they are apart. A studio refuses to bring in a folder that overlaps its
  workspace, and `copy_in` refuses a target inside the folder copied (or the folder
  itself), which would copy the folder into itself until its names grew too long.
"""
from __future__ import annotations

import json
import os
import platform
import re
import secrets
import shlex
import shutil
import subprocess
from pathlib import Path

from studio_core.modules import host_module

# The studio's modules: those it passed in MODULES, else imported by name (see shared_runner).
home = host_module(globals(), 'home')
hub = host_module(globals(), 'hub')
workspace = host_module(globals(), 'workspace')
WorkspaceError = workspace.WorkspaceError

gitstate = host_module(globals(), 'gitstate', fellow=True)

# The studio's values, passed in by `for_product`. A plain import, made only to reach
# `for_product`, has stand-ins.
PRODUCT = globals().get('PRODUCT', 'the studio')
ITEM = globals().get('ITEM', 'item')
NOTIFY = globals().get('NOTIFY', 'STUDIO_NOTIFY')
TAG_UNDER_TOOL = globals().get('TAG_UNDER_TOOL', False)
REVISION_MARK = globals().get('REVISION_MARK', '')

SCHEMA = 1
REPLACED = NOTIFY
APP = PRODUCT
SAYS = '"{title}" needs a decision.'
NO_WAY = ('This computer has no way to show a notification that the runner knows of. The '
          'page still notifies through the browser while it is open.')
LARGEST = 50_000_000    # bytes in one file a workspace takes
SCRIPT = ('on run argv', 'display notification (item 2 of argv) with title (item 1 of argv)',
          'end run')
SKIPPED = ('.git',)     # at the top of a folder brought in
NOBODY = (f'Nobody is running this {ITEM}. Take it to carry on with it from this '
          'computer.')


# --- this computer -----------------------------------------------------------------------

# The identifier last read from each data folder's `computer.json`: {its path: (the file's
# (st_mtime_ns, st_ctime_ns, st_size, st_ino), the identifier)}. Every item a page lists asks
# whose it is, so the file is read once and then only looked at: one stat() while it is as it
# was, and a file anything has written, replaced or removed is read again at once.
_COMPUTERS: dict = {}


def computer() -> str:
    """This computer's identifier: random, made once, and kept in the per-user data
    folder. It holds no personal data."""
    path = home.data_root() / 'computer.json'
    try:
        # Looked at before it is read: a file written in between is read again next time.
        seen = os.stat(path)
        mark = (seen.st_mtime_ns, seen.st_ctime_ns, seen.st_size, seen.st_ino)
    except OSError:
        mark = None
    held = _COMPUTERS.get(str(path))
    if mark is not None and held is not None and held[0] == mark:
        return held[1]
    kept = home.read_json(path, None)
    if isinstance(kept, dict) and kept.get('schema') == SCHEMA \
            and re.fullmatch(r'[0-9a-f]{16}', str(kept.get('id'))):
        if mark is not None:
            if len(_COMPUTERS) > 16:    # a process has one data folder; tests have many
                _COMPUTERS.clear()
            _COMPUTERS[str(path)] = (mark, kept['id'])
        return kept['id']
    made = secrets.token_hex(8)
    home.write_json(path, {'schema': SCHEMA, 'id': made})
    return made


def kept(name: str) -> dict:
    """Something this computer remembers for the team, by the name of its file."""
    found = home.read_json(home.data_root() / f'{name}.json', None)
    return found if isinstance(found, dict) else {}


def keep(name: str, value: dict) -> None:
    home.write_json(home.data_root() / f'{name}.json', value)


def taken(root: Path) -> dict | None:
    """Who took an item this computer used to drive, as the page is told: {'by', 'at',
    'kept'}, where `kept` is the ref that keeps what this computer never shared, or None.
    None for an item nobody took from it."""
    lost = kept('taken').get(str(root))
    if not isinstance(lost, dict) or not lost.get('name'):
        return None
    return {'by': lost['name'], 'at': lost.get('at'), 'kept': lost.get('kept')}


# --- one driver for each item --------------------------------------------------------

def claim(space: gitstate.Workspace) -> dict | None:
    """The driver this person on this computer would be. None where there are no drivers."""
    if space.address is None:
        return None
    return {'name': gitstate.identity(space.repo), 'computer': computer(),
            'since': home.now()}


def _named(record: dict | None) -> dict | None:
    found = (record or {}).get('driver')
    if isinstance(found, dict) and isinstance(found.get('computer'), str):
        return found
    return None


def driver(space: gitstate.Workspace | None, record: dict | None) -> dict | None:
    """Who drives an item, as the page is told: {'name', 'here', 'since'}. None for a
    item nobody drives, and for every item in a workspace with no remote."""
    found = _named(record)
    if space is None or space.address is None or found is None:
        return None
    return {'name': str(found.get('name') or 'Someone'),
            'here': found['computer'] == computer(), 'since': found.get('since')}


def ours(space: gitstate.Workspace | None, record: dict | None) -> bool:
    """True when this computer may change an item: always where there are no drivers,
    else only while its record names this computer."""
    if space is None or space.address is None:
        return True
    found = _named(record)
    return found is not None and found['computer'] == computer()


def day(stamp) -> str:
    """A time as a person reads it in a sentence."""
    text = str(stamp or '')
    return f'{text[:10]} at {text[11:16]} UTC' if len(text) >= 16 else 'an unknown time'


def elsewhere(space: gitstate.Workspace | None, record: dict | None) -> str | None:
    """Why this computer may not change an item, in a sentence. None when it may."""
    if ours(space, record):
        return None
    found = driver(space, record)
    if found is None:
        return NOBODY
    return (f"{found['name']} has been running this {ITEM} from another computer since "
            f"{day(found['since'])}. It can be read here. Take it over to change it.")


# --- the computer's own notifications ----------------------------------------------------

class Notifier:
    """Tells the person something through the computer's own notifications."""

    def __init__(self, command=None, which=shutil.which, run=subprocess.run,
                 system=platform.system, environ=None):
        self.given, self.which, self.run, self.system = command, which, run, system
        self.environ = os.environ if environ is None else environ

    def command(self) -> list[str] | None:
        """The command the title and the sentence are added to, or None when this
        computer has none."""
        if self.given:
            return list(self.given)
        replaced = (self.environ.get(REPLACED) or '').strip()
        if replaced:
            return shlex.split(replaced)
        if self.system() == 'Darwin' and self.which('osascript'):
            script = [part for line in SCRIPT for part in ('-e', line)]
            return ['osascript', *script, '--']
        if self.which('notify-send'):
            return ['notify-send', '--']
        return None

    def can(self) -> tuple[bool, str | None]:
        return (True, None) if self.command() else (False, NO_WAY)

    def send(self, title: str) -> bool:
        """Say that an item needs a decision: its title and nothing else of it. False
        when it could not be said."""
        command = self.command()
        if command is None:
            return False
        try:
            done = self.run([*command, APP, SAYS.format(title=title)], capture_output=True,
                            stdin=subprocess.DEVNULL, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return False
        return getattr(done, 'returncode', 1) == 0


# --- publishing inside the workspace -----------------------------------------------------

def _prefix(space: gitstate.Workspace) -> str:
    return f'{gitstate.TOOL}/{space.folder}' if TAG_UNDER_TOOL else space.folder


def _tags(space: gitstate.Workspace) -> list[dict]:
    """Every published revision this copy knows, as its tag says."""
    done = hub.run(space.repo, 'for-each-ref', '--format=%(refname:short)%1f%(contents)%1e',
                   f'refs/tags/{_prefix(space)}/')
    listed = []
    for entry in done.stdout.split('\x1e') if done.returncode == 0 else ():
        name, _, said = entry.strip('\n').partition('\x1f')
        parts = name.split('/')
        try:
            about = json.loads(said.strip().rpartition('\n\n')[2])
            revision = (int(parts[-1][len(REVISION_MARK):])
                        if parts[-1].startswith(REVISION_MARK) else 0)
        except ValueError:
            continue
        at = 1 + TAG_UNDER_TOOL   # where the id is, after the tool folder when there is one
        if not isinstance(about, dict) or len(parts) != 2 + at or about.get('id') != parts[at] \
                or revision < 1:
            continue
        listed.append({'tag': name, 'id': parts[at], 'title': str(about.get('title') or ''),
                       'revision': revision, 'at': about.get('at'), 'by': about.get('by'),
                       'ready': about.get('ready') is True})
    return listed


def published(space: gitstate.Workspace) -> list[dict]:
    """Each item's latest published revision, newest first: {'path', 'id', 'title',
    'revision', 'at', 'by', 'ready', 'current'}. `current` is false when the item's
    folder here has changed since that revision."""
    latest: dict[str, dict] = {}
    for entry in _tags(space):
        if entry['revision'] > latest.get(entry['id'], {'revision': 0})['revision']:
            latest[entry['id']] = entry
    same = _unchanged(space, list(latest.values()))
    return sorted(({'path': str(space.item(entry['id'])),
                    **{key: entry[key] for key in ('id', 'title', 'revision', 'at', 'by',
                                                   'ready')},
                    'current': entry['tag'] in same}
                   for entry in latest.values()),
                  key=lambda entry: str(entry['at']), reverse=True)


def revisions(space: gitstate.Workspace, ident: str) -> int:
    """How many revisions of one item this copy knows were published."""
    return sum(entry['id'] == ident for entry in _tags(space))


def _unchanged(space: gitstate.Workspace, entries: list[dict]) -> set[str]:
    """The tags whose item's folder is the same at the tag and at HEAD. One git
    command for them all: a folder is the same where git names the same tree for it."""
    if not entries:
        return set()
    asked = ''.join(f"refs/tags/{entry['tag']}:{space.folder}/{entry['id']}\n"
                    f"HEAD:{space.folder}/{entry['id']}\n" for entry in entries)
    done = hub.run(space.repo, 'cat-file', '--batch-check', input=asked)
    found = done.stdout.splitlines() if done.returncode == 0 else []
    if len(found) != 2 * len(entries):
        return set()
    return {entry['tag'] for entry, tagged, now in zip(entries, found[::2], found[1::2])
            if tagged == now}   # a missing one is named as it was asked, so never matches


def fetch_tags(space: gitstate.Workspace) -> bool:
    """Bring in the revisions teammates published. One this copy already has is never
    replaced. False when the shared repository could not be asked."""
    if space.address is None:
        return False
    spec = f'refs/tags/{_prefix(space)}/*'
    with gitstate.ASKING:
        return hub.passes(space.repo, 'fetch', '--quiet', '--no-tags', 'origin',
                          f'{spec}:{spec}')


def send_tags(space: gitstate.Workspace, only: str | None = None) -> str | None:
    """Push published revisions, never with force. Why the shared repository did not take
    them, or None when it did."""
    if space.address is None:
        return 'this workspace has no shared repository'
    spec = f'refs/tags/{only}' if only else f'refs/tags/{_prefix(space)}/*'
    with gitstate.ASKING:
        sent = hub.run(space.repo, 'push', '--quiet', 'origin', f'{spec}:{spec}')
    return None if sent.returncode == 0 else hub.reason(sent)


def publish(space: gitstate.Workspace, ident: str, title: str, ready: bool,
            by: str) -> dict:
    """Mark where the workspace stands as the next revision of one item, and push the
    mark when there is somewhere to push it. Returns {'revision', 'tag', 'shared', 'why'}.

    The number is one more than the highest this copy and the shared repository have.
    When someone else published that number in the same moment, theirs stands and this
    one takes the next. A revision that exists is never moved.
    """
    repo, reached = space.repo, fetch_tags(space)
    for _ in range(hub.ATTEMPTS):
        taken = [entry['revision'] for entry in _tags(space) if entry['id'] == ident]
        revision = max(taken, default=0) + 1
        name = f'{_prefix(space)}/{ident}/{REVISION_MARK}{revision}'
        about = {'id': ident, 'title': title, 'revision': revision, 'ready': bool(ready),
                 'at': home.now(), 'by': by}
        hub.git(repo, 'tag', '--annotate', '-m', f'Publish {title}, revision {revision}',
                '-m', json.dumps(about, sort_keys=True), name, 'HEAD')
        why = send_tags(space, name)
        if why is None or space.address is None or not reached:
            return {'revision': revision, 'tag': name, 'shared': why is None, 'why': why}
        hub.git(repo, 'tag', '--delete', name)  # never shared, so nothing is moved
        fetch_tags(space)
        if not any(entry['revision'] == revision and entry['id'] == ident
                   for entry in _tags(space)):
            break  # it was not the number: the shared repository refused for its own reason
    raise WorkspaceError(f'The shared repository did not take the revision ({why}). Nothing '
                         'was published. Check that you may push to it, then try again.')


# --- bringing an item in --------------------------------------------------------------

def _left_out(top: Path, path: Path) -> bool:
    """True for what is never copied: the top folder's own repository, lock files, and the
    guidance caches the two harness skills keep."""
    parts = path.relative_to(top).parts
    return (parts[0] in SKIPPED or path.name.endswith('.lock')
            or parts[-2:] == (workspace.STATE_DIR, 'lock')
            or (len(parts) >= 2 and parts[-1] == 'guidance'
                and parts[-2] in ('.harness-research', '.harness-slides')))


def _walk(top: Path):
    """Every path under a folder that would be copied, without following a link."""
    pending = [top]
    while pending:
        for path in sorted(pending.pop().iterdir()):
            if _left_out(top, path):
                continue
            yield path
            if path.is_dir() and not path.is_symlink():
                pending.append(path)


def unacceptable(top: Path) -> str | None:
    """Why a folder cannot be copied into a workspace, in a sentence, or None when it
    can. The folder is only read."""
    for path in _walk(top):
        name = path.relative_to(top).as_posix()
        if path.is_symlink():
            return f'{name} is a symbolic link, which a workspace does not take.'
        if path.is_dir() and path.name == '.git':
            return (f'{path.parent.relative_to(top).as_posix()} holds a repository of its '
                    'own, which a workspace does not take.')
        if path.is_file() and path.stat().st_size > LARGEST:
            return (f'{name} is larger than {LARGEST // 1_000_000} MB, which a workspace '
                    'does not take.')
        if not path.is_dir() and not path.is_file():
            return f'{name} is not a plain file, so a workspace does not take it.'
    return None


def _same(one: Path, other: Path) -> bool:
    """Whether two paths name one folder: by the folder itself (device and inode) where
    both exist, so letter case on a disk that ignores it, and a link, make no difference;
    by the resolved path where either does not exist yet."""
    try:
        return os.path.samefile(one, other)
    except (OSError, ValueError):
        return os.path.normcase(str(one)) == os.path.normcase(str(other))


def overlaps(folder, root) -> str | None:
    """'inside' when `folder` is `root` or lies inside it, 'holds' when `root` lies inside
    `folder`, else None. Folders are compared as folders, not as spellings (`_same`): a path
    in another letter case on a disk that ignores case is the same folder. A path that
    cannot be resolved counts as inside."""
    try:
        there, here = Path(folder).resolve(), Path(root).resolve()
    except (OSError, RuntimeError, ValueError):
        return 'inside'
    if any(_same(one, here) for one in (there, *there.parents)):
        return 'inside'
    return 'holds' if any(_same(one, there) for one in here.parents) else None


INTO_ITSELF = 'A folder cannot be copied into itself.'


def copy_in(top: Path, target: Path) -> None:
    """Copy a folder into place whole, or leave nothing. The folder is only read. A target
    that is the folder or lies inside it is refused before anything is copied."""
    if overlaps(target, top) == 'inside':
        raise WorkspaceError(INTO_ITSELF)
    def ignore(folder: str, names: list[str]) -> list[str]:
        return [name for name in names if _left_out(top, Path(folder) / name)]

    pending = target.with_name(f'.bringing-{secrets.token_hex(4)}')
    try:
        shutil.copytree(top, pending, ignore=ignore)
        pending.replace(target)
    finally:
        shutil.rmtree(pending, ignore_errors=True)


def for_product(name, product, **values):
    """This module for one studio, as `sys.modules[name]`. See shared_runner."""
    from studio_core.modules import fresh_module
    return fresh_module(__file__, name, {'PRODUCT': product, **values})
