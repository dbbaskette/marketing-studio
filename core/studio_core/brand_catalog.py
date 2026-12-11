"""Read installed brand choices on explicit request; never install or update a skill.

A listing is kept for a short while so that a page asking again does not run every brand
skill again. It is used again only within KEPT_FOR seconds of the scan that made it, and
only while every place looked in is the same: the same folders, each resolving to the same
folder with the same modification time and the same modification time of its `scripts`
folder, the same Node.js, and the same brands folder (HARNESS_BRAND_DATA) with the same
modification time. Installing, removing, updating or relinking a brand skill changes one of
these, so it shows at once; anything else shows within KEPT_FOR seconds.
"""
import copy
import os
import re
import shutil
import subprocess
import threading
import time

from studio_core import brand_skills

KEPT_FOR = 15     # seconds a listing is used again while nothing it was read from changed
MOST = 100        # skill folders looked at
NAMED = re.compile(r'[\w.-]+\Z')   # a name its command may have, of any length
_KEPT: dict = {}  # what a listing was read from -> (when, the listing)
_HELD = threading.Lock()
NO_NODE = 'Node.js is needed to list installed brands. You can keep the saved IDs or leave them blank.'
NONE_FOUND = ('No installed brand skill was found. Keep a repository address for installation from a '
              'studio’s settings, or leave the brand blank for now.')
# What a caller that came over Marketing Studio's network bridge (a phone on the private link)
# is told instead of anything naming a folder on this computer.
REMOTE_SKILL = ('An installed brand skill folder other than the one saved in these settings is read '
                'only on the computer Marketing Studio runs on. Look up its brands there, or enter a '
                'brand ID.')
REMOTE_UNASKED = ('Some installed brand skills could not be asked for their brands. See why on the '
                  'computer Marketing Studio runs on, or enter a brand ID.')
REMOTE_UNLISTED = ('The installed brands could not be listed. See why on the computer Marketing '
                   'Studio runs on, or enter a brand ID.')


def _looked_at(roots, env, node):
    """What a listing is read from, as cheaply as it can be read: each folder looked in,
    with the folder it resolves to and the modification times of it and of its `scripts`
    folder, Node.js, and the brands folder with its modification time. Nothing is run."""
    marks = []
    for folder in roots[:MOST]:
        try:
            real = folder.resolve(strict=True)
            made = real.stat().st_mtime_ns
        except (OSError, RuntimeError):
            marks.append((str(folder), None))
            continue
        try:
            scripts = (real / 'scripts').stat().st_mtime_ns
        except OSError:
            scripts = None
        marks.append((str(folder), str(real), made, scripts))
    data = env.get(brand_skills.DATA)
    try:
        data_made = os.stat(data).st_mtime_ns if data else None
    except OSError:
        data_made = None
    return tuple(marks), node, data, data_made


def choices(skill=None, home=None, run=subprocess.run, which=shutil.which):
    selected = skill or os.environ.get('BRAND_SKILL_RUNTIME')
    # A folder saved inside `versions/` is said through `current`; so is each one found. An
    # update keeps only the newest version, and the saved folder may be gone. Every studio
    # looks in the same places (studio_core.brand_skills).
    roots = brand_skills.locations(selected, home=home)
    # The brands the shared settings name (`brand.brands`), not a folder recorded earlier.
    env = brand_skills.environment()
    node = which('node')
    if not node:
        return {'skills': [], 'problem': NO_NODE}
    key = (str(selected), str(home), run, which, _looked_at(roots, env, node))
    now = time.monotonic()
    with _HELD:
        kept = _KEPT.get(key)
        if kept is not None and 0 <= now - kept[0] < KEPT_FOR:
            return copy.deepcopy(kept[1])
    found = _scan(roots, env, node, run)
    with _HELD:
        for old in [old for old, (when, _) in _KEPT.items()
                    if not 0 <= now - when < KEPT_FOR]:
            del _KEPT[old]
        if len(_KEPT) >= 32:
            _KEPT.clear()
        _KEPT[key] = (now, found)
    return copy.deepcopy(found)


def _scan(roots, env, node, run):
    """Ask each brand skill in `roots` for its brands. Each skill is asked once, by the
    folder it resolves to; a script that is not there, or says nothing of brands, gives way
    to the next name, and so does one that fails, with what went wrong kept."""
    def ask(command):
        done = run(command, capture_output=True, text=True, timeout=10, env=env)
        if len(done.stdout) > 1_000_000:
            raise ValueError(brand_skills.UNREADABLE)
        return done.returncode, done.stdout

    found, problems = [], []
    for _, folder in brand_skills.candidates(roots[:MOST], by='real',
                                             wanted=lambda one: (one / 'SKILL.md').is_file()):
        package = brand_skills.package_name(folder, encoding=None)
        for name in brand_skills.script_names(package, folder.name, named=NAMED):
            script = folder / 'scripts' / (name + '.mjs')
            try:
                if not script.is_file() or not brand_skills.mentions_brands(script, encoding=None):
                    continue
                data = brand_skills.ask_brands(ask, node, script)
                brands = data.get('brands') if isinstance(data, dict) else data
                if not isinstance(brands, list):
                    raise ValueError('The brand command did not return a list.')
                valid = []
                for brand in brands[:100]:
                    if not isinstance(brand, dict) or not isinstance(brand.get('brand'), str):
                        raise ValueError('The brand list has an unreadable entry.')
                    variants = brand.get('variants') or []
                    if not isinstance(variants, list) or not all(isinstance(v, str) for v in variants):
                        raise ValueError('The brand list has unreadable variants.')
                    valid.append({'brand': brand['brand'], 'name': str(brand.get('name') or brand['brand']), 'variants': variants})
                found.append({'name': name, 'path': str(folder), 'brands': valid})
                break
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                problems.append(f'{name}: {error}')
    problem = ' '.join(problems) or (None if found else NONE_FOUND)
    return {'skills': found, 'problem': problem}


def unplaced(found: dict) -> dict:
    """`choices` for a caller that came over the network: each skill's name and brands with
    their variants, without the folder it is in, and a problem said without the folders or
    error text it may name on this computer."""
    skills = [{'name': skill.get('name'), 'brands': skill.get('brands') or []}
              for skill in found.get('skills') or [] if isinstance(skill, dict)]
    problem = found.get('problem')
    if problem not in (None, NO_NODE, NONE_FOUND):
        problem = REMOTE_UNASKED
    return {'skills': skills, 'problem': problem}


def listed(skill=None, remote=False, saved=None) -> dict:
    """The installed brands as Shared settings' Brand card asks for them; never raises.
    A caller on this computer gets `choices(skill)` as it is. A caller that came over the
    network bridge is told names only. It may name only the installed skill folder the
    shared settings hold (`saved`), exactly as saved, and that is looked up as the setting;
    any other skill folder is refused unread: choosing one is done on the computer."""
    if remote and skill is not None and (not isinstance(saved, str) or skill != saved):
        return {'skills': [], 'problem': REMOTE_SKILL}
    try:
        found = choices(skill)
    except (ValueError, OSError) as failure:
        if remote:
            return {'skills': [], 'problem': REMOTE_UNLISTED}
        return {'skills': [], 'problem': f'The installed brands could not be listed: {failure}'}
    return unplaced(found) if remote else found
