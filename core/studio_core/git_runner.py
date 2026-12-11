"""How a studio runs git for its hub or shared workspace: without prompting, and without
reaching a repository above the one it works in.

Training Studio's and Presentation Studio's `hub` and Blog Studio's `studio_sync.support`
each run git this way, and each keeps its own timeout, refusals, words and Git options:
they pass them here. Each keeps its own `run`, `own_ssh` and `git`, so the rest of that
studio, and its tests, find them where they always were.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# A caller's own git variables would point git at another repository or index.
INHERITED = ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_OBJECT_DIRECTORY',
             'GIT_COMMON_DIR')
REMOTE = ('clone', 'fetch', 'push', 'ls-remote')   # the commands that reach a remote
BATCH_SSH = 'ssh -o BatchMode=yes'


def subcommand(args: tuple[str, ...]) -> str | None:
    """The git command in a list of arguments, after any `-c name=value` before it."""
    at = 0
    while at < len(args) and args[at] == '-c':
        at += 2
    return args[at] if at < len(args) else None


def run(repo: Path, args: tuple[str, ...], *, timeout: float, own_ssh, missing,
        input: str | None = None, index: Path | None = None, options: tuple[str, ...] = (),
        quiet_status: bool = True) -> subprocess.CompletedProcess:
    """Run `git *options *args` in `repo` without prompting.

    git has no terminal to ask on: it runs in a session of its own, and ssh is told not
    to ask for a passphrase or about a host key, unless `own_ssh(repo, env)` says the user
    chose their own ssh command. `input` is what git reads, when it reads anything. A
    command that cannot start or does not finish in `timeout` seconds comes back as a
    failed one (124), so a slow remote is handled like an unreachable one; when git is not
    installed at all, `missing()` is raised. `index` is the index file git uses in place
    of the repository's own; with `quiet_status`, git status takes no optional lock.
    """
    env = {key: value for key, value in os.environ.items() if key not in INHERITED}
    env.update(GIT_TERMINAL_PROMPT='0', GIT_EDITOR='true',
               GIT_CEILING_DIRECTORIES=str(repo.parent))
    if quiet_status and subcommand(args) == 'status':
        # Polling must not refresh the shared index while a writer stages a checkpoint.
        # Git still takes every mandatory lock for write commands.
        env['GIT_OPTIONAL_LOCKS'] = '0'
    if index is not None:
        env['GIT_INDEX_FILE'] = str(index.resolve())
    if subcommand(args) in REMOTE and not own_ssh(repo, env):
        env['GIT_SSH_COMMAND'] = BATCH_SSH
    try:
        done = subprocess.run(['git', *options, *args], cwd=repo, env=env, capture_output=True,
                              stdin=subprocess.DEVNULL if input is None else None,
                              input=input, encoding='utf-8', errors='replace',
                              timeout=timeout, start_new_session=True)
        done.studio_git = shutil.which('git')
        done.studio_cwd = str(repo)
        return done
    except subprocess.TimeoutExpired:
        problem = f'git {subcommand(args)} did not finish in {timeout:g} seconds'
    except OSError as failure:
        if shutil.which('git') is None:
            raise missing() from failure
        problem = str(failure)
    return subprocess.CompletedProcess(args, 124, '', f'fatal: {problem}')


def reason(done: subprocess.CompletedProcess, studio: str) -> str:
    """Why git failed, in its own words and the remote's: one line, with no full stop.
    A failure that said nothing is explained for `studio` (git_diagnostics)."""
    lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
    said = ' '.join(line[8:] for line in lines if line.startswith('remote: '))
    for prefix in ('fatal: ', '! ', 'error: ', ''):
        for line in lines:
            if line.startswith(prefix) and not line.startswith('remote: '):
                return (line[len(prefix):] + (f': {said}' if said else '')).rstrip('.')
    if said:
        return said.rstrip('.')
    from studio_core.git_diagnostics import silent_failure
    arguments = list(done.args) if not isinstance(done.args, str) else []
    if arguments and Path(arguments[0]).name == 'git':
        arguments = arguments[1:]
    return silent_failure(done, subcommand(tuple(arguments)), studio)
