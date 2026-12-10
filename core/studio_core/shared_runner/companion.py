"""A companion skill's command line on this computer, and the one way the runner runs a
command it may have to end.

What a caller needs to know
---------------------------
    VARIABLE, SCRIPT = 'HARNESS_SLIDES_RUNTIME', Path('scripts') / 'harness-slides.mjs'
    places = companion.locations(VARIABLE, 'harness-slides', 'Harness Slides')
    runtime = companion.find_runtime(places, SCRIPT, VARIABLE, 'harness-slides',
                                     'a deck cannot be made')
    code, out, err = companion.run_command(command, cwd, 300, 'The slides tool')
    code, out, err = companion.ask(command, cwd, 'The slides tool')   # a quick question
    with companion.stopping(run.stop):
        ...                                   # every command run here ends on Stop
    code, late = companion.supervise(command, cwd, env, stdin, seconds, errors, each, stop)

- `locations` lists where a companion may be installed: the folder its variable names,
  when that is set, and nothing else; otherwise the folder its own installer uses and each
  assistant's skills folder. With no name, every folder in the places a brand skill is
  installed is listed (studio_core.brand_skills, which adds the Codex skills folder), which
  is how a brand skill, whose name is not known, is looked for. `home` stands in for the
  person's home folder.
- `find_runtime` is the first of those places that holds the script, with links followed
  so that one version is used throughout. It refuses in a sentence when there is none.
- `run_command` runs a command once and returns (exit code, standard output, standard
  error) as text. A command that takes longer than its seconds, cannot be started, or
  prints more than OUTPUT bytes is a WorkspaceError whose sentence begins with `said`; of
  its standard error the last COMPLAINT bytes are kept. Within `stopping(stop)`, a command
  still running when `stop` is set is ended and Stopped is raised. Stopped is not a
  WorkspaceError: a step ended on purpose has nothing to say to a person.
- `ask` is `run_command` for a quick, read-only question a companion answers at once, such
  as its version, what it can do or its usage: one process, no watcher (see `supervise`),
  and QUICK seconds to answer, after which it is ended with everything it started. Use it
  only for a question that writes nothing and outlives no request; a job that can run long
  or be stopped by the person goes through `run_command`, which keeps the watcher.
- `stopping` holds for the thread it is entered in. A thread started inside it, such as
  one of a pool, needs `contextvars.copy_context().run` to carry it.
- `supervise` is what both an agent and a companion command run under. The command gets a
  process group of its own, and the whole group is killed as soon as the command ends,
  when time runs out, when `stop` is set or when the caller fails. So nothing it started
  is left running, and a process it left behind cannot keep the caller reading. A small
  watcher leads the group from before the command starts, and kills it if the caller is
  itself killed, however soon. That is how a preview the worker tools' server started
  inside an agent ends when that agent is stopped. A process
  that started a session of its own is out of reach, so reading stops GRACE seconds after
  the rest has been ended. The command is always waited for. Where there are no process
  groups, only the command itself is ended. With `watch` False there is no watcher: the
  command leads a process group of its own, which is killed in all the cases above except
  the caller being killed. That is for `ask` alone, whose commands end by themselves within
  QUICK seconds.
"""
from __future__ import annotations

import contextlib
import contextvars
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from studio_core.modules import host_module

# The studio's modules: those it passed in MODULES, else imported by name (see shared_runner).
WorkspaceError = host_module(globals(), 'workspace').WorkspaceError

# The studio's values, passed in by `for_product`. A plain import, made only to reach
# `for_product`, has stand-ins.
PRODUCT = globals().get('PRODUCT', 'the studio')

SHARED = (('Library', 'Application Support'), ('.local', 'share'))  # an installer's folder
SKILLS = (('.claude', 'skills'), ('.agents', 'skills'), ('.cursor', 'skills'))
GROUPS = hasattr(os, 'killpg')   # elsewhere only the command itself can be ended
TICK = 0.05     # seconds before the first look at whether a command should be ended
SLOWEST = 0.2   # seconds between looks at one that has run a while: how long a Stop may wait
GRACE = 2       # seconds to read what is left once a command has been ended
QUICK = 30      # seconds a quick, read-only question (`ask`) has to answer
OUTPUT = 32_000_000     # bytes a command run by `run_command` may print before it is ended
COMPLAINT = 4_000_000   # bytes of its standard error that are kept: the end of it
PIECE = 65_536          # bytes of one printed line read at a time, so a line of any length is counted
# The watcher leads the process group a command joins. It kills its own group when the
# pipe from the caller closes, which happens only when the caller is killed: a caller that
# ends a command itself kills the group first.
WATCHER = ('import os, signal, sys\n'
           'sys.stdin.buffer.read()\n'
           'os.killpg(0, signal.SIGKILL)\n')
STOP: contextvars.ContextVar[threading.Event | None] = contextvars.ContextVar(
    'stop', default=None)


class Stopped(Exception):
    """A command was ended because the run it was part of was stopped."""


# --- where a companion is --------------------------------------------------------------

def locations(variable: str, name: str | None = None, title: str | None = None,
              home: Path | None = None) -> list[Path]:
    """Every folder that may be an installed companion. The folder `variable` names, when
    set, is the only place looked. `title` is the name its installer gives its folder on a
    Mac. With no name, every folder in each place is listed."""
    override = os.environ.get(variable)
    if override:
        return [Path(override).expanduser()]
    if name is None:
        # A brand skill, whose name is not known: looked for where every studio looks.
        from studio_core import brand_skills
        return brand_skills.installed(home)

    def inside(folder: Path, named: str | None) -> list[Path]:
        if named:
            return [folder / named]
        try:
            return sorted(folder.iterdir())
        except OSError:
            return []

    user = home or Path.home()
    return [place / 'current' for parts, named in zip(SHARED, (title, name))
            for place in inside(user.joinpath(*parts), named)] \
        + [place for parts in SKILLS for place in inside(user.joinpath(*parts), name)]


def find_runtime(places: list[Path], script: Path, variable: str, name: str,
                 unable: str) -> Path:
    """The first place that holds `script`, said by its stable address: the `current` link
    its installer keeps, never the version folder behind it, which the next update removes.
    A run or a job that spans an update goes on with the new version. Refuses when there is
    none; `unable` says what cannot be done then."""
    from studio_core.packaging import stable_place
    for place in places:
        if (place / script).is_file():
            return stable_place(place)
    if os.environ.get(variable):
        raise WorkspaceError(f'{variable} names {os.environ[variable]}, which does not hold '
                             f'{name}. Point it at the installed skill, or unset it.')
    raise WorkspaceError(f'The {name} skill is not installed on this computer, so {unable}. '
                         'Install it, then try again.')


# --- running a command -----------------------------------------------------------------

@contextlib.contextmanager
def stopping(stop: threading.Event | None):
    """Within this, a command `run_command` runs ends when `stop` is set."""
    token = STOP.set(stop)
    try:
        yield
    finally:
        STOP.reset(token)


def _text(data: bytes) -> str:
    """Output as text, with its line endings made plain as text mode would."""
    return data.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\r', '\n')


def run_command(command: list[str], cwd: Path | None, seconds: float,
                said: str, env: dict | None = None, watch: bool = True
                ) -> tuple[int, str, str]:
    """Run a command line once: (exit code, standard output, standard error). `env` is
    the whole environment it is given; None is this process's own. `watch` False is for
    `ask` alone."""
    stop, printed, size = STOP.get(), [], [0]

    def keep(piece: bytes) -> None:
        # Raised in the reader, which ends the command and everything it started.
        size[0] += len(piece)
        if size[0] > OUTPUT:
            raise WorkspaceError(f'{said} printed more than {OUTPUT / 1_000_000:g} MB, so it '
                                 'was ended and nothing it printed was kept.')
        printed.append(piece)

    with tempfile.TemporaryFile() as errors:
        try:
            code, late = supervise(command, cwd, env, '', seconds, errors, keep, stop,
                                   watch=watch, piece=PIECE)
        except OSError as failure:
            raise WorkspaceError(f'{said} could not be started ({failure}).')
        # A command says what went wrong last, so the end of a long complaint is what is kept.
        errors.seek(max(0, errors.seek(0, os.SEEK_END) - COMPLAINT))
        complaint = errors.read(COMPLAINT)
    if stop is not None and stop.is_set():
        raise Stopped(f'{said} was stopped before it finished.')
    if late:
        raise WorkspaceError(f'{said} did not answer in {seconds:g} seconds.')
    return code, _text(b''.join(printed)), _text(complaint)


def ask(command: list[str], cwd: Path | None, said: str, env: dict | None = None,
        seconds: float = QUICK) -> tuple[int, str, str]:
    """A quick, read-only question to a companion, run as `run_command` runs a command
    but as one process, with no watcher, and `seconds` to answer."""
    return run_command(command, cwd, seconds, said, env, watch=False)


def _watcher() -> subprocess.Popen | None:
    """Start a watcher at the head of a process group of its own, outside the caller's
    group so that killing that group does not kill it too. The command joins its group,
    so the group is known before the command runs. None when it cannot be started."""
    try:
        return subprocess.Popen([sys.executable, '-I', '-S', '-c', WATCHER],
                                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, process_group=0)
    except (OSError, ValueError):
        return None


def _dismiss(watcher: subprocess.Popen | None) -> None:
    """End a watcher that is no longer needed, without waiting for it to have started."""
    if watcher is not None:
        watcher.kill()
        watcher.wait()
        with contextlib.suppress(OSError):
            watcher.stdin.close()


def _pauses():
    """Seconds to wait before each look at a running command: TICK at first, so a quick
    command costs no more than it did, then twice as long each time up to SLOWEST. A
    command that closes its output as it ends, or whose reader fails, is seen at once
    whatever the wait. Stop, the time limit and a command that ended while something it
    started still holds its output wait for the next look."""
    pause = TICK
    while True:
        yield pause
        pause = min(pause * 2, SLOWEST)


def supervise(command: list[str], cwd: Path | None, env: dict | None, stdin: str,
              seconds: float, errors, each, stop: threading.Event | None = None,
              watch: bool = True, piece: int | None = None) -> tuple[int, bool]:
    """Run a command to its end or to its time limit, passing each line it prints to
    `each` as bytes. Returns its exit code and whether it was stopped for taking too long.
    `errors` is a file, or the path of one, that standard error is written to. With
    `seconds` None there is no time limit: the command runs until it ends or is stopped.
    `watch` False starts no watcher, for a quick question that ends by itself (`ask`).
    `piece`, when given, is the most bytes handed to `each` at once: a longer line comes in
    pieces, so a caller that counts what is printed never holds a line of any length.

    The whole process group is killed once the command ends, when time runs out, when
    `stop` is set or when the caller fails; see the module docstring.
    """
    if isinstance(errors, (str, os.PathLike)):
        with open(errors, 'wb') as complaints:
            return supervise(command, cwd, env, stdin, seconds, complaints, each, stop,
                             watch, piece)
    watcher = _watcher() if GROUPS and watch else None
    grouped = ({'process_group': watcher.pid} if watcher is not None
               else {'start_new_session': GROUPS})
    try:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=errors, **grouped)
    except BaseException:
        _dismiss(watcher)
        raise
    group = watcher.pid if watcher is not None else process.pid
    over, failed = threading.Event(), []

    def kill() -> None:
        try:
            if GROUPS:
                os.killpg(group, signal.SIGKILL)
            else:
                process.kill()
        except (ProcessLookupError, PermissionError):
            pass

    def feed() -> None:
        for step in (lambda: process.stdin.write(stdin.encode('utf-8')), process.stdin.close):
            try:
                step()
            except OSError:
                pass  # it stopped reading; how it ended says why

    def read() -> None:
        try:
            lines = process.stdout if piece is None \
                else iter(lambda: process.stdout.readline(piece), b'')
            for line in lines:
                if over.is_set():
                    break
                each(line)
        except BaseException as failure:  # the caller's own failure, raised again below
            failed.append(failure)
        finally:
            process.stdout.close()

    writer = threading.Thread(target=feed, daemon=True)
    reader = threading.Thread(target=read, daemon=True)
    writer.start()
    reader.start()
    limit, late = (None if seconds is None else time.monotonic() + seconds), False
    pauses = _pauses()
    try:
        while process.poll() is None and not failed:
            if stop is not None and stop.is_set():
                break
            left = None if limit is None else limit - time.monotonic()
            if left is not None and left <= 0:
                late = True
                break
            pause = next(pauses) if left is None else min(next(pauses), left)
            if reader.is_alive():
                reader.join(pause)      # over at once when it has read the last, or failed
            elif not failed:
                with contextlib.suppress(subprocess.TimeoutExpired):
                    process.wait(pause)
    finally:
        kill()
        reader.join(GRACE)   # a process that left the group may still hold the output
        over.set()
        writer.join(GRACE)
        _dismiss(watcher)
        process.wait()
    if failed:
        raise failed[0]
    return process.returncode, late


def for_product(name, product, **values):
    """This module for one studio, as `sys.modules[name]`. See shared_runner."""
    from studio_core.modules import fresh_module
    return fresh_module(__file__, name, {'PRODUCT': product, **values})
