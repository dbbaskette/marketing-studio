"""Blog Studio's host modules for the shared runner (core/studio_core/shared_runner).

The shared team-sync and brand code names a studio's `home`, `workspace`, `hub` and
`sync_guidance` modules. Blog Studio passes this one module for all four, because its own
`hub` is the Team Hub registry and it has no `runner` package:

    home            data_root, read_json, write_json, now
    workspace       WorkspaceError, SKILL_DIR, STATE_DIR
    hub             the non-interactive Git primitives: run, git, passes, names, apart,
                    ahead, reason, GitError, ATTEMPTS, COPY_AS_IS, ADDRESS_WITH_SECRET,
                    name_from
    sync_guidance   runtime_version, RUNTIME, as_tuple, SyncError

Its Git settings are Blog Studio's own: hooks are off and `protocol.ext.allow=never` for
every git command, git is given TIMEOUT seconds, and an address carrying any sign-in part
is refused. It also holds what Blog Studio passes to the shared workspace code in place
of the shared ways (`place`, `keep_share`, `sync_lock`), and Blog Studio's lock helpers
(`locked`, `Held`).
"""

from __future__ import annotations
import os
import json
import re
import subprocess
import threading
from pathlib import Path
from contextlib import contextmanager, nullcontext

from studio_core import git_runner


class WorkspaceError(ValueError):
    """A workspace operation was refused without replacing author work."""


class SyncError(ValueError):
    pass


SKILL_DIR = Path(__file__).resolve().parents[2]
RUNTIME = SKILL_DIR  # the skill folder this copy runs from
STATE_DIR = '.blog-studio'
INHERITED = git_runner.INHERITED
COPY_AS_IS = (
    '-c',
    'core.autocrlf=false',
    '-c',
    'core.symlinks=false',
    '-c',
    'core.hooksPath=/dev/null',
)
REMOTE = git_runner.REMOTE
BATCH_SSH = git_runner.BATCH_SSH
# Every git command Blog Studio runs: no hooks, and no ext:: transport.
OWN_OPTIONS = ('-c', 'core.hooksPath=/dev/null', '-c', 'protocol.ext.allow=never')
ATTEMPTS = 3
TIMEOUT = 30
ADDRESS_WITH_SECRET = re.compile(r'^https?://[^/]*@|^[a-z][a-z0-9+.-]*://[^/@]*:[^/@]*@', re.I)


def data_root():
    return Path(
        os.environ.get('BLOG_STUDIO_DATA', Path.home() / '.local/share/blog-studio')
    ).expanduser()


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def write_json(path, value):
    import studio

    studio.write_json(Path(path), value)


def now():
    import studio

    return studio.now()


def runtime_version():
    return (SKILL_DIR / 'VERSION').read_text().strip()


def as_tuple(value):
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)*', value):
        raise SyncError('Invalid runtime version.')
    return tuple(map(int, value.split('.')))


def slugify(value):
    return re.sub('[^a-z0-9]+', '-', value.lower()).strip('-')[:64] or 'workspace'


_LOCKS = {}
_STUDIO_LOCKS = {}
_DEPTH = threading.local()


@contextmanager
def locked(path):
    from hub_store import acquire_lock, release_lock, lock_wait_seconds

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    key = str(path.resolve())
    shared = nullcontext()
    if path.name == 'blog-studio.lock' and path.parent.name == '.git':
        # Existing callers may already hold this repository lock when syncing.
        # Always establish shared -> Blog repository -> workspace order here.
        from studio_core.process_lock import ProcessRLock

        shared = _STUDIO_LOCKS.setdefault(
            key,
            ProcessRLock(
                lambda: path.parent / 'studios-write.lock',
                timeout=lock_wait_seconds(),
                refusal=WorkspaceError,
            ),
        )
    with shared:
        lock = _LOCKS.setdefault(key, threading.RLock())
        if not lock.acquire(timeout=30):
            raise WorkspaceError('Another workspace operation is running. Retry shortly.')
        depths = getattr(_DEPTH, 'values', {})
        _DEPTH.values = depths
        fd = None
        try:
            if not depths.get(key):
                fd = acquire_lock(path)
                if fd is None:
                    raise WorkspaceError('Another workspace operation is running. Retry shortly.')
            depths[key] = depths.get(key, 0) + 1
            yield
        finally:
            depths[key] = max(0, depths.get(key, 1) - 1)
            if fd is not None:
                release_lock(fd)
            lock.release()


class Held:
    """A reusable file-lock context for upstream sync's separate read/replay phases."""

    def __init__(self, path):
        self.path = path
        self.local = threading.local()

    def __enter__(self):
        context = locked(self.path)
        result = context.__enter__()
        stack = getattr(self.local, 'stack', [])
        stack.append(context)
        self.local.stack = stack
        return result

    def __exit__(self, *args):
        return self.local.stack.pop().__exit__(*args)


def sync_lock(workspace):
    """The lock a sync holds by default: Blog Studio's own repository lock, which takes the
    shared settings lock first. A caller that already holds it in this thread is let in."""
    return Held(workspace.repo / '.git/blog-studio.lock')


def place(kept, marker):
    """How Blog Studio reads its remembered workspace: the branch and the repository from
    the folder's hub.json, after the older local settings are moved into the shared ones,
    and when to share from the shared settings. None when the folder has no hub.json."""
    import studios_config

    root = Path(kept['repo']) / kept['folder']
    studios_config.migrate(root)
    described = marker(root.parent, root.name)
    if not described:
        return None
    shared, _ = studios_config.read()
    share = shared.get('share') if shared.get('share') in ('decision', 'asked') else 'decision'
    return described['branch'], described.get('repository'), share


def keep_share(when):
    """How Blog Studio writes when to share: into the shared settings, every time asked."""
    import studios_config

    studios_config.update({'share': when})


class GitError(WorkspaceError):
    """git failed; the message is the line of its output that says why."""


subcommand = git_runner.subcommand


def run(
    repo: Path, *args: str, input: str | None = None, timeout: float = TIMEOUT
) -> subprocess.CompletedProcess:
    """Run git in `repo` without prompting, and without reaching a repository above it
    (git_runner.run), with Blog Studio's OWN_OPTIONS. A command that cannot start or does
    not finish in `timeout` seconds comes back as a failed one, so a slow remote is
    handled like an unreachable one."""
    return git_runner.run(
        repo,
        args,
        input=input,
        timeout=timeout,
        own_ssh=own_ssh,
        missing=_no_git,
        options=OWN_OPTIONS,
        quiet_status=False,
    )


def _no_git() -> WorkspaceError:
    return WorkspaceError(
        'A workspace needs git, which is not installed. Install it and try again.'
    )


def own_ssh(repo: Path, env: dict) -> bool:
    """True when the user chose how git runs ssh, which is then left as they chose."""
    if env.get('GIT_SSH_COMMAND') or env.get('GIT_SSH'):
        return True
    return bool(run(repo, 'config', '--get', 'core.sshCommand').stdout.strip())


def reason(done: subprocess.CompletedProcess) -> str:
    """Why git failed, in its own words and the remote's: one line, with no full stop."""
    return git_runner.reason(done, 'blog')


def git(repo: Path, *args: str) -> str:
    done = run(repo, *args)
    if done.returncode != 0:
        raise GitError(reason(done))
    return done.stdout.strip()


def passes(repo: Path, *args: str) -> bool:
    return run(repo, *args).returncode == 0


def names(output: str) -> list[str]:
    """Paths from git output that was asked for with -z."""
    return [path for path in output.split('\0') if path]


def apart(repo: Path, tracking: str) -> tuple[int, int] | None:
    """Commits only the local copy has and commits only the remote has, as of the last
    fetch. None while the remote has no such branch."""
    done = run(repo, 'rev-list', '--left-right', '--count', f'HEAD...{tracking}')
    return tuple(map(int, done.stdout.split())) if done.returncode == 0 else None


def ahead(repo: Path, tracking: str) -> int:
    """How many local commits the remote did not have when it was last reached."""
    counts = apart(repo, tracking)
    if counts is None:
        done = run(repo, 'rev-list', '--count', 'HEAD')
        return int(done.stdout) if done.returncode == 0 else 0
    return counts[0]


def name_from(url: str) -> str:
    stem = re.split(r'[/:]', url.rstrip('/'))[-1].removesuffix('.git')
    # The fallback names a clone's folder on disk, so it stays what it has always been: a
    # different word would clone an already joined workspace again on a rejoin.
    return slugify(stem) if re.search(r'[a-z0-9]', stem.lower()) else 'hub'
