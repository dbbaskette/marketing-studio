"""Whether this computer has what the work of a studio that builds slides needs, kept once
for those studios.

It asks each tool for its version, asks one for its sign-in, and opens a connection to each
assistant's service to see that this network lets it through; the service of an assistant
that is not installed is not tried. It runs only the commands
listed here and never starts an agent. Nothing a command prints about a sign-in is repeated.

Each studio's scripts/computer.py is a facade: it calls `for_product` with its full product
name, the companion skills it looks for with why each matters (`SKILLS`), and what to say
when pandoc is not found (`PANDOC_FIX`), and puts the module made from this file in its own
place, so `computer` is the one module object every caller and every test patch sees.
"""
from __future__ import annotations

import re
import ssl
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from studio_core import reachability
from studio_core.modules import fresh_module

TIMEOUT = 8  # seconds any one command or connection may take
COMMANDS = {
    'claude': ('claude', '--version'),
    'codex': ('codex', '--version'),
    'codex-sign-in': ('codex', 'login', 'status'),
    'node': ('node', '--version'),
    'gcloud': ('gcloud', '--version'),
    # Read from this computer's own gcloud settings: no network.
    'gcloud-account': ('gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                       '--format=value(account)'),
    'pandoc': ('pandoc', '--version'),
}
SERVICE = {'claude': 'api.anthropic.com', 'codex': 'chatgpt.com', 'codex-key': 'api.openai.com'}
# The services tried for each assistant, and only for one that is installed. One that is not
# found is reported as missing whatever its service would have said, so nothing is opened for
# it: on a network that lets nothing through, each connection waits TIMEOUT seconds. (Its
# other commands need no such care: a command that is not there fails at once.)
REACHED = {'claude': ('claude',), 'codex': ('codex', 'codex-key')}
SKILL_FOLDERS = {'Claude Code': ('.claude', 'skills'), 'Codex': ('.agents', 'skills')}
NODE_NEEDED = 22
VERSION = re.compile(r'\d+(?:\.\d+)+')


def run(command: tuple) -> dict:
    """Run one of the listed commands. Says whether it was found, whether it succeeded, and
    what it printed."""
    if command not in COMMANDS.values():
        raise ValueError(f'{command!r} is not a command the readiness check runs.')
    try:
        done = subprocess.run(list(command), capture_output=True, text=True, timeout=TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return {'found': False, 'ok': False, 'output': ''}
    except (OSError, subprocess.TimeoutExpired) as failure:
        return {'found': True, 'ok': False, 'output': type(failure).__name__}
    return {'found': True, 'ok': done.returncode == 0,
            'output': (done.stdout or done.stderr).strip()}


def reach(host: str) -> str | None:
    """Open a TLS connection to a service and close it. None if it opened, else why not.

    Nothing is sent: the handshake alone shows whether this network lets the service through,
    and whether something on the way is answering in its place. It goes through this
    computer's proxy when it has one, and the whole look keeps to TIMEOUT seconds
    (studio_core.reachability.failure).
    """
    failure = reachability.failure(host, TIMEOUT)
    if failure is None:
        return None
    if isinstance(failure, ssl.SSLCertVerificationError):
        return ('something on this network answers in its place, so the connection cannot '
                'be trusted')
    if isinstance(failure, TimeoutError):
        return 'it did not answer in time'
    return f'the connection failed ({type(failure).__name__})'


def version(output: str) -> str:
    found = VERSION.search(output)
    return found.group(0) if found else ''


def fact(label: str, state: str, detail: str = '') -> dict:
    """One thing found out. `state` is ok, problem or unknown."""
    return {'label': label, 'state': state, 'detail': detail}


def assistant(ident: str, name: str, ran: dict, signed_in: dict | None, unreachable,
              host: str, sign_in: str) -> dict:
    """An assistant: installed, signed in where that can be asked, and reachable."""
    if not ran['found']:
        return item(ident, name, 'missing', [fact('Installed', 'problem', 'not found')],
                    f'Install {name}, then {sign_in}.')
    facts = [fact('Installed', 'ok' if ran['ok'] else 'problem', version(ran['output']))]
    fixes = [] if ran['ok'] else [f'{name} is installed but did not answer; reinstall it.']
    if signed_in is None:
        facts.append(fact('Signed in', 'unknown',
                          'cannot be asked without starting it; it says so itself when used'))
    elif signed_in['ok'] and 'not logged in' not in signed_in['output'].lower():
        facts.append(fact('Signed in', 'ok'))
    else:
        facts.append(fact('Signed in', 'problem', 'not signed in'))
        fixes.append(f'To sign in, {sign_in}.')
    if unreachable is None:
        facts.append(fact('Reachable from this network', 'ok', host))
    else:
        facts.append(fact('Reachable from this network', 'problem', f'{host}: {unreachable}'))
        fixes.append(f'This network does not let this computer reach {name}. Try another '
                     'network, or ask whoever runs this one.')
    return item(ident, name, 'problem' if fixes else 'ok', facts, ' '.join(fixes))


def item(ident: str, name: str, state: str, facts: list, fix: str = '',
         optional: bool = False) -> dict:
    """One line of the report. `state` is ok, missing or problem; `fix` is how to put it right."""
    return {'id': ident, 'name': name, 'state': state, 'facts': facts, 'fix': fix,
            'optional': optional}


def tool(ident: str, name: str, ran: dict, fix: str, optional: bool = False) -> dict:
    if ran['found'] and ran['ok']:
        return item(ident, name, 'ok', [fact('Installed', 'ok', version(ran['output']))],
                    optional=optional)
    found = 'did not answer' if ran['found'] else 'not found'
    return item(ident, name, 'problem' if ran['found'] else 'missing',
                [fact('Installed', 'problem', found)], fix, optional)


GOOGLE_SIGN_IN = ('Not signed in. In a terminal, run `gcloud auth login '
                  '--enable-gdrive-access`, then check this computer again.')


def google_cli(ran: dict, account: dict, fix: str, optional: bool) -> dict:
    """The Google Cloud CLI: installed, and the account it is signed in with, as this
    computer's own gcloud settings say. Nothing is asked of Google."""
    found = tool('gcloud', 'Google Cloud CLI', ran, fix, optional)
    if found['state'] != 'ok':
        return found
    named = (account.get('output') or '').splitlines() if account.get('ok') else []
    if named and named[0].strip():
        found['facts'].append(fact('Signed in', 'ok', named[0].strip()))
        return found
    found['facts'].append(fact('Signed in', 'problem', 'not signed in'))
    return {**found, 'state': 'problem', 'fix': GOOGLE_SIGN_IN}


def skill(name: str, why: str, home: Path) -> dict:
    places = [harness for harness, parts in SKILL_FOLDERS.items()
              if home.joinpath(*parts, name).exists()]
    if places:
        return item(name, name, 'ok', [fact('Installed', 'ok', 'for ' + ' and '.join(places))])
    return item(name, name, 'missing', [fact('Installed', 'problem', 'not found')],
                f'{why} The {PRODUCT} README says where to get it.')


def check(home: Path | None = None, google: bool = False) -> dict:
    """Look at this computer now. `google` says work here keeps something in Google."""
    home = home or Path.home()
    with ThreadPoolExecutor(max_workers=8) as pool:
        ran = {key: pool.submit(run, command) for key, command in COMMANDS.items()}
        # Each assistant's services are tried as soon as it has answered, beside the rest.
        answered, reached = {ran[key]: key for key in REACHED}, {}
        for done in as_completed(answered):
            if done.result()['found']:
                reached.update({name: pool.submit(reach, SERVICE[name])
                                for name in REACHED[answered[done]]})
        ran = {key: pending.result() for key, pending in ran.items()}
        reached = {key: pending.result() for key, pending in reached.items()}
    codex_in = ran['codex-sign-in'] if ran['codex']['found'] else None
    # Codex talks to a different service when it is signed in with a key.
    keyed = bool(codex_in and codex_in['ok'] and 'api key' in codex_in['output'].lower())
    codex_host = 'codex-key' if keyed else 'codex'
    node = ran['node']
    major = version(node['output']).split('.')[0]
    if node['found'] and node['ok'] and (not major.isdigit() or int(major) < NODE_NEEDED):
        node = {**node, 'ok': False}
    items = [
        assistant('claude', 'Claude Code', ran['claude'], None, reached.get('claude'),
                  SERVICE['claude'], 'run `claude` in a terminal and follow its sign-in'),
        assistant('codex', 'Codex', ran['codex'], codex_in, reached.get(codex_host),
                  SERVICE[codex_host], 'run `codex login` in a terminal'),
        tool('node', 'Node', node, f'Install Node {NODE_NEEDED} or newer. The research and '
             'slide skills run on it.'),
        *(skill(name, why, home) for name, why in SKILLS.items()),
        google_cli(ran['gcloud'], ran['gcloud-account'],
                   'Install the Google Cloud CLI, then run `gcloud auth login '
                   '--enable-gdrive-access`. It is used only for Google Docs and Google '
                   'Slides.', optional=not google),
        tool('pandoc', 'pandoc', ran['pandoc'],
             PANDOC_FIX,
             optional=True),
    ]
    usable = [entry['name'] for entry in items[:2] if entry['state'] == 'ok']
    wrong = [entry['name'] for entry in items[2:]
             if entry['state'] != 'ok' and not entry['optional']]
    if not usable:
        wrong.insert(0, 'an assistant')
    return {'checked_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'ready': not wrong, 'assistants': usable, 'wrong': wrong, 'items': items}


def for_product(name, product, skills, pandoc_fix):
    """This check as the module `name` for `product`, which is `sys.modules[name]`: `skills`
    maps each companion skill looked for to why it matters, in the order they are shown, and
    `pandoc_fix` is what to say when pandoc is not found."""
    return fresh_module(__file__, name, {'PRODUCT': product, 'SKILLS': dict(skills),
                                         'PANDOC_FIX': pandoc_fix})
