"""Where a brand skill may be installed, and the brands folder its commands are told: one
answer for Marketing Studio, Blog Studio, Presentation Studio, Training Studio and
Infographic Studio.

What a caller needs to know
---------------------------
    brand_skills.locations()                  # every folder that may be a brand skill
    brand_skills.locations(chosen, home=...)  # a chosen folder, which is the only place
    brand_skills.installed(home)              # every usual place, with no override
    brand_skills.setting('skill')             # a `brand` shared setting, or None
    brand_skills.brands_folder()              # the folder `brand.brands` names, when there
    brand_skills.environment(env)             # env with HARNESS_BRAND_DATA told
    brand_skills.candidates(places)           # (place, folder) per skill folder, once each
    brand_skills.companion(folder, *hints)    # its command that lists brands, or None
    brand_skills.ask_brands(ask, node, script)  # what `<script> brands --json` printed

- A folder the caller chose (the `brand.skill` shared setting, or one a person picked) is
  the only place looked, said through its installer's `current` link when it was saved
  inside a `versions/` folder. Else BRAND_SKILL_RUNTIME, when set, is the only place.
  Else every folder in each place a brand skill is installed: the installers' own folders
  (`~/Library/Application Support/*/current`, `~/.local/share/*/current`), then the
  Claude Code, `~/.agents`, Codex and Cursor skills folders, each in name order.
- Nothing here runs a skill or installs anything; a caller asks each folder it is given.
- `setting` reads the shared studios-config file through studio_core.studios_config and
  never writes it. A file that cannot be read is no setting.
- `brands_folder` is where `brand.brands` keeps the brands (studio_core.brand_data.place),
  when that folder is there; None when the setting is blank, unreadable or not fetched yet.
- `environment` copies `env` (this process's environment when None) and names that folder
  in HARNESS_BRAND_DATA, so a brand skill reads the brands the shared settings name, not a
  folder recorded earlier. With no such folder, `env` is kept as it is.
- `candidates` says each place that leads somewhere through its `current` link
  (packaging.stable_place), once: two places are the same skill when they say the same
  stable folder (`by='stable'`) or resolve to the same folder (`by='real'`). A place `wanted`
  turns down is not counted as seen.
- A skill's companion command is the script in its `scripts` folder named for it: by its
  package.json's `name`, its folder's name, then any `hints`, each name tried once.
  `companion` returns the first such script that is there and is read, when its first 200 KB
  mention brands; one that does not ends the look (None). With `refuse_unreadable`, a folder
  this program may not look into is no skill (None). `package_name`, `script_names` and
  `mentions_brands` are its parts, for a caller that tries each name in turn.
- `ask_brands` runs nothing itself: `ask(argv)` runs the command the caller's own way, with
  its own time limit and output cap, and returns its exit code and output first. A command
  that failed raises ValueError (UNREADABLE), and so does output that is not JSON.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

VARIABLE = 'BRAND_SKILL_RUNTIME'
DATA = 'HARNESS_BRAND_DATA'
# Each holds a folder per installed skill, kept by the skill's own installer as `<name>/current`.
MANAGED = (('Library', 'Application Support'), ('.local', 'share'))
# The skills folder of each assistant a brand skill may be installed for.
ASSISTANTS = (('.claude', 'skills'), ('.agents', 'skills'), ('.codex', 'skills'),
              ('.cursor', 'skills'))
NAMED = re.compile(r'^[\w.-]{1,80}$')   # a name a companion command may have
MENTIONS = 200_000                        # characters of a command read for 'brands'
UNREADABLE = 'The brand command did not return a readable list.'


def _inside(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir())
    except OSError:
        return []


def installed(home: Path | None = None) -> list[Path]:
    """Every folder that may be an installed brand skill, in the usual places only. `home`
    stands in for the person's home folder."""
    user = Path(home) if home is not None else Path.home()
    return [place / 'current' for parts in MANAGED for place in _inside(user.joinpath(*parts))] \
        + [place for parts in ASSISTANTS for place in _inside(user.joinpath(*parts))]


def locations(chosen=None, home: Path | None = None) -> list[Path]:
    """Every folder that may be the brand skill in use: the chosen folder alone, else the
    one BRAND_SKILL_RUNTIME names alone, else every usual place (`installed`)."""
    from studio_core.packaging import stable_address
    if chosen:
        return [stable_address(Path(chosen).expanduser(), saved=True)]
    named = os.environ.get(VARIABLE)
    if named:
        return [Path(named).expanduser()]
    return installed(home)


def setting(name: str):
    """A value of the shared `brand` settings, as text, or None when it is not set or the
    file cannot be read."""
    from studio_core import studios_config
    try:
        values, problem = studios_config.read()
    except (OSError, ValueError):
        return None
    brand = values.get('brand') if not problem and isinstance(values, dict) else None
    value = brand.get(name) if isinstance(brand, dict) else None
    return value.strip() if isinstance(value, str) and value.strip() else None


def brands_folder(address=None) -> Path | None:
    """The folder `brand.brands` (or `address`) keeps the brands in, when it is there."""
    from studio_core import brand_data
    address = address if address is not None else setting('brands')
    if not isinstance(address, str) or not address.strip():
        return None
    try:
        folder = brand_data.place(address.strip())
    except ValueError:
        return None
    return folder if folder.is_dir() else None


def environment(env=None, address=None) -> dict:
    """`env`, or this process's environment, with HARNESS_BRAND_DATA naming the brands
    folder the shared settings name. Left as it is when they name none that is there."""
    told = dict(os.environ if env is None else env)
    folder = brands_folder(address)
    if folder is not None:
        told[DATA] = str(folder)
    return told


# --- finding a brand skill's command ---------------------------------------------------

def hints(place: Path) -> list[str]:
    """The names a skill found at `place` may give its command besides its own: the names
    of the place and of its parent, other than `current`; else 'brand'."""
    return [name for name in (place.name, place.parent.name) if name != 'current'] or ['brand']


def candidates(places, by: str = 'stable', wanted=None):
    """(place, folder) for each of `places` that leads somewhere, `folder` being the place
    said through its `current` link (packaging.stable_place), and each skill once: by the
    stable folder (`by='stable'`) or the folder it resolves to (`by='real'`). A place
    `wanted(folder)` turns down is skipped and not counted as seen. Lazy: nothing past the
    place asked for is looked at."""
    from studio_core.packaging import stable_place
    if by not in ('stable', 'real'):
        raise ValueError(f'{by!r} is not a way to tell two brand skills apart.')
    seen = set()
    for place in places:
        try:
            real = place.resolve(strict=True)
        except (OSError, RuntimeError):
            continue   # a link that leads nowhere
        folder = stable_place(place)
        same = folder if by == 'stable' else real
        if same in seen or (wanted is not None and not wanted(folder)):
            continue
        seen.add(same)
        yield place, folder


def package_name(folder: Path, encoding: str | None = 'utf-8', refuse_unreadable=False):
    """The `name` the folder's package.json gives, or None when it gives none or cannot be
    read. With `refuse_unreadable`, one this program may not read raises PermissionError."""
    try:
        return json.loads((folder / 'package.json').read_text(encoding=encoding)).get('name')
    except PermissionError:
        if refuse_unreadable:
            raise
        return None
    except (OSError, ValueError, AttributeError):
        return None


def script_names(*names, named: re.Pattern = NAMED) -> list[str]:
    """`names` in their order, each once, keeping only text `named` matches."""
    return [name for name in dict.fromkeys(names)
            if isinstance(name, str) and named.match(name)]


def mentions_brands(script: Path, encoding: str | None = 'utf-8') -> bool:
    """Whether the first MENTIONS characters of `script` mention brands. Raises OSError when
    it cannot be read."""
    with open(script, encoding=encoding, errors='replace') as stream:
        return 'brands' in stream.read(MENTIONS)


def companion(folder: Path, *hints: str, refuse_unreadable: bool = False) -> Path | None:
    """The command that comes with the skill in `folder`: the script in its `scripts`
    folder named for it (`script_names` of its package's name, its folder's and `hints`).
    The first such script that can be read is the answer when it mentions brands, and None
    when it does not. None when the folder holds no SKILL.md; with `refuse_unreadable`, also
    when this program may not look into it. Nothing is run."""
    try:
        if not (folder / 'SKILL.md').is_file():
            return None
        package = package_name(folder, refuse_unreadable=refuse_unreadable)
    except PermissionError:
        if refuse_unreadable:
            return None   # a folder this program may not look into is no skill of its own
        package = None
    except OSError:
        package = None
    for name in script_names(package, folder.name, *hints):
        script = folder / 'scripts' / f'{name}.mjs'
        try:
            return script if mentions_brands(script) else None
        except OSError:
            continue
    return None


def ask_brands(ask, node: str, script: Path):
    """What `<node> <script> brands --json` printed, read as JSON. `ask(argv)` runs it the
    caller's own way and returns its exit code and output first. A command that failed
    raises ValueError (UNREADABLE), as does output that is not JSON; `ask`'s own failures
    are its own."""
    code, out = ask([node, str(script), 'brands', '--json'])[:2]
    if code:
        raise ValueError(UNREADABLE)
    return json.loads(out)
