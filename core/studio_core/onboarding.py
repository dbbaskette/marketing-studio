"""The same shared setup page inside any independently launched studio.

The host retains its token, loopback and origin protections. No content, provider
jobs, installers or update actions are exposed by this page.
"""
import json
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from studio_core import graphics, preferences, brand_catalog, brand_data, repository_address, research_sites, runtime
from studio_core.model_catalog import Catalog
from studio_core.server import for_product
from studio_core.studios_config import for_product as config_for

WEB = Path(__file__).resolve().parent / 'setup_web'
ASSETS = {'/onboarding/': ('index.html', 'text/html; charset=utf-8'),
          '/onboarding/app.js': ('app.js', 'text/javascript; charset=utf-8'),
          '/onboarding/home.css': ('home.css', 'text/css; charset=utf-8'),
          '/onboarding/style.css': ('style.css', 'text/css; charset=utf-8')}

# A phone on Marketing Studio's private link (GitHub issue #539). The network bridge adds this
# header, with the value `network`, to every request it carries, and a network caller can
# neither send nor strip it. Read here, not through the deck studios' shared runner, because
# every studio serves this page, Blog Studio and Infographic Studio included.
VIA_HEADER = 'X-Marketing-Studio-Via'
# The shared settings that hold a folder on this computer: the folders, always; the
# repositories when not given as a web address of another computer (repository_address).
FOLDERS = (('local', 'root'), ('brand', 'skill'))
REPOSITORIES = (('brand', 'brands'), ('brand', 'repository'), ('team', 'repository'))
# Said to a phone in place of a failure whose text may name a folder on this computer.
REMOTE_FAILED = 'That could not be done here. See why on the computer the studios run on.'


# What a phone is given in place of a folder on the computer the studios run on (GitHub issue
# #552, the owner's decision: a phone is no longer shown this computer's folder paths). The
# settings form's fields say SET_THERE, a folder a card or a report names says FOLDER_THERE,
# and a sentence that names one says FOLDER_SAID. None of them names a folder.
SET_THERE = 'Set on the computer'
FOLDER_THERE = 'a folder on the computer'
FOLDER_SAID = ('The details name a folder on the computer the studios run on, so they are '
               'shown only there.')

# What a phone may do with each route of this page, decided route by route; a route added
# without a decision here fails tests/test_onboarding_phone.py.
HIDDEN = ' The saved folders PHONE_HIDES names are not shown.'
PHONE = {
    '/onboarding/api/home': 'Allowed: the saved settings, as the page shows them; nothing is looked up.' + HIDDEN,
    '/onboarding/api/models': 'Allowed: an assistant’s models, read or looked up again; no folder.',
    '/onboarding/api/shared': 'Allowed, except a change to a setting holding a folder (for_phone).' + HIDDEN,
    '/onboarding/api/setup': 'Allowed: finishes setup with the saved settings; it takes no folder.' + HIDDEN,
    '/onboarding/api/graphics': 'Allowed: models listed; a key is refused (graphics.act).',
    '/onboarding/api/brands': 'Names and states only; a skill folder is refused unread.',
    '/onboarding/api/brands-repository': 'Allowed: the saved setting is got, answered without folders.',
    '/onboarding/api/research-site': 'Allowed: a web address is checked; no folder.',
}
# The shared settings that hold a folder, by where they are in an answer filled from them.
SHARED_FOLDERS = {f'shared.{group}.{key}': SET_THERE for group, key in (*FOLDERS, *REPOSITORIES)}
# Where each route's answer holds a folder on this computer, and what a phone is given in its
# place (phone_answer): here, the shared settings the page is filled from. A phone is shown
# none of them (GitHub issue #552); tests/test_onboarding_phone.py walks every route and keeps
# this list complete and true. A repository given as an https or ssh address of another
# computer is no folder, and stays shown.
PHONE_HIDES = {route: SHARED_FOLDERS
               for route in ('/onboarding/api/home', '/onboarding/api/shared', '/onboarding/api/setup')}


def shown_at(path, patterns) -> bool:
    """Whether an answer's field, written as in PHONE_HIDES ('a.b[].c'), is one `patterns`
    name; a `*` part stands for any one key, such as a studio's."""
    parts = path.split('.')
    return any(len(parts) == len(wanted) and all(want in ('*', part) for want, part in zip(wanted, parts))
               for wanted in (pattern.split('.') for pattern in patterns))


def said_to_phone(text) -> str:
    """A problem or failure sentence as a phone is told it: as it is, unless it names a folder
    on this computer, when it says only that the reason can be seen on the computer."""
    return REMOTE_FAILED if brand_data.names_a_folder(text) else text


# The fields an answer says a problem, failure or state in: `error`, `problem`, `said` and the
# like, and any `..._problem` or `..._error`, at any depth. A document's own text is not one.
SENTENCES = frozenset(('error', 'problem', 'said', 'reason', 'notice', 'note', 'warning', 'detail',
                       'summary', 'message', 'failure'))


def _sentence(key) -> bool:
    key = key.removesuffix('[]').lower()
    return key in SENTENCES or key.endswith(('_problem', '_error', '_notice', '_failure'))


def elsewhere(address) -> bool:
    """Whether a saved value is a repository address of another computer, which names no
    folder here and so stays shown to a phone: one a phone may give
    (repository_address.web_repository), or the same over http."""
    if not isinstance(address, str):
        return False
    return repository_address.web_repository(address) or (
        address[:7].lower() == 'http://' and repository_address.web_repository('https://' + address[7:]))


def _folder(value, key) -> bool:
    """Whether the text at a place PHONE_HIDES names is the folder itself, not a sentence
    about it: anything but an address of another computer in a field that is no sentence; in
    one that is (`detail`), text that starts as a folder and does not go on as a sentence."""
    text = value.strip()
    if not text or elsewhere(text):
        return False
    if not _sentence(key):
        return True
    return text[0] in '/~' and not (text.endswith('.') and ' ' in text)


def _hidden(value, hides, at=''):
    """Every folder itself that phone_answer will put a placeholder for, as it is written."""
    if isinstance(value, dict):
        return set().union(*(_hidden(part, hides, f'{at}.{key}' if at else key) for key, part in value.items()))
    if isinstance(value, list):
        return set().union(*(_hidden(part, hides, at + '[]') for part in value))
    held = isinstance(value, str) and shown_at(at, hides) and _folder(value, at.rpartition('.')[2])
    return {value.strip()} if held else set()


def _told(value, hides, folders, at=''):
    if isinstance(value, dict):
        return {key: _told(part, hides, folders, f'{at}.{key}' if at else key) for key, part in value.items()}
    if isinstance(value, list):
        return [_told(part, hides, folders, at + '[]') for part in value]
    if not isinstance(value, str):
        return value
    key = at.rpartition('.')[2]
    words = next((said for pattern, said in hides.items() if shown_at(at, (pattern,))), None)
    if words is None:
        return said_to_phone(value) if _sentence(key) else value
    if _folder(value, key):
        return words
    if _sentence(key) and (brand_data.names_a_folder(value) or any(folder in value for folder in folders)):
        return FOLDER_SAID
    return value


def phone_answer(value, hides=None):
    """An answer as a phone is given it, with no folder of this computer in it (GitHub issues
    #539 and #552). `hides` is the route's PHONE_HIDES: where its answer holds a folder, and
    the words a phone is given in its place, so the answer keeps its shape and the page still
    draws. A sentence at one of those places that names a folder, or repeats one hidden
    elsewhere in the same answer, is said as FOLDER_SAID. Every other problem or failure
    sentence, wherever it is (`shared_problem`, `prepare_problem`, a `problem`, `error` or
    `detail` at any depth), goes through said_to_phone. An address of another computer is
    left as it is (elsewhere)."""
    hides = hides or {}
    return _told(value, hides, _hidden(value, hides))


def from_phone(sent, held):
    """Shared settings a phone sent back, a save's `changes` or the `seen` beside them, as the
    settings file would write them: a setting the phone was shown only as SET_THERE, sent back
    so, stands for the value held, which it never saw. So the fields a phone did not touch
    are no change, the rest of its form saves, and an outdated form is still refused: a
    setting someone has since changed to an address the phone would be shown no longer
    matches the placeholder."""
    if not isinstance(sent, dict):
        return sent
    out = dict(sent)
    for group, key in (*FOLDERS, *REPOSITORIES):
        part, kept = sent.get(group), _leaf(held, group, key)
        if isinstance(part, dict) and part.get(key) == SET_THERE and _set(kept) and not elsewhere(kept):
            out[group] = {**out[group], key: kept}
    return out


def skill_from_phone(skill, saved):
    """The installed skill folder a phone asks about: SET_THERE, which is all it was shown of
    the saved one, stands for the saved one."""
    return saved if skill == SET_THERE and _set(saved) else skill


def carried(headers) -> bool:
    """Whether these request headers say the network bridge carried the request."""
    try:
        values = headers.get_all(VIA_HEADER) or []
    except AttributeError:
        values = [headers.get(VIA_HEADER)] if headers and headers.get(VIA_HEADER) else []
    return any(str(value).strip().lower() == 'network' for value in values)


def _leaf(values, group, key):
    """A setting exactly as it is written: an absent one reads as null, as a save writes it."""
    part = values.get(group) if isinstance(values, dict) else None
    return part.get(key) if isinstance(part, dict) else None


def _set(value) -> bool:
    return value not in (None, '')


def folders_refused(changes, held):
    """For a caller that came over the network: the sentence refusing a shared settings save
    that would change a setting holding a folder on this computer, or None. `held` is what the
    settings file holds, read under its lock (for_phone). A setting passes when the save would
    write exactly the value held, character for character, so the other settings of the same
    form can be saved; the save's own check of an outdated form still decides the rest. A
    folder setting cannot be changed at all, emptied included. A repository can be changed to
    a web address of another computer (repository_address.web_repository), or emptied when it
    held one; any other value, a folder or an address of this computer, is refused."""
    if not isinstance(changes, dict):
        return None
    folders, addresses = [], []
    for group, key in (*FOLDERS, *REPOSITORIES):
        part = changes.get(group)
        if not isinstance(part, dict) or key not in part:
            continue
        wanted, before = _leaf(changes, group, key), _leaf(held, group, key)
        if wanted == before:
            continue
        named = f'“{preferences.label((group, key))}”'
        if (group, key) in FOLDERS:
            if _set(wanted) or _set(before):
                folders.append(named)
        elif _set(wanted) and not repository_address.web_repository(wanted):
            addresses.append(named)        # a folder, or an address of this computer
        elif not _set(wanted) and _set(before) and not repository_address.web_repository(before):
            addresses.append(named)        # emptying one that holds such a value
    if not folders and not addresses:
        return None
    said = []
    if folders:
        said.append(f'{_listed(folders)} {"names a folder" if len(folders) == 1 else "name folders"} on '
                    'the computer the studios run on, so '
                    f'{"it is" if len(folders) == 1 else "they are"} changed only on that computer.')
    if addresses:
        said.append(f'From the private network link, {_listed(addresses)} '
                    f'{"takes" if len(addresses) == 1 else "take"} only an https or ssh address of '
                    'another computer; a folder, or an address of the computer the studios run on, '
                    'is set only on that computer.')
    one = len(folders) + len(addresses) == 1
    said.append(f'Put {"it" if one else "them"} back as {"it was" if one else "they were"} to save '
                'your other changes here.')
    return ' '.join(said)


def _listed(names):
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


class for_phone:
    """The shared settings `config` as a caller over the network may save them: each save is
    checked by folders_refused against what the file holds under its lock, after the save's
    own check (so an outdated form is refused as from the computer) and before anything is
    written, so nothing that changes a folder setting is written in between."""

    def __init__(self, config):
        self.config = config

    def read(self):
        return self.config.read()

    def update(self, changes, guard=None):
        def checked(held):
            # The save's own checks first, an outdated form's refusal with its fields
            # included, exactly as from the computer; then the folder settings, still
            # before anything is written.
            if guard is not None:
                guard(held)
            refused = folders_refused(changes, held)
            if refused:
                raise preferences.WorkspaceError(refused)
        return self.config.update(changes, guard=checked)


# The settings routes a studio's setup page (/onboarding/api/<name>) and Marketing Studio Home
# (/api/<name>) answer alike. Each only looks something up: nothing is saved, and no lock is
# held for one.
SETTINGS_ROUTES = ('research-site', 'brands-repository', 'brands', 'graphics', 'models')
BRAND_SKILL_FOLDER = 'Choose an absolute installed brand skill folder, or leave it blank.'


@contextmanager
def _said_as(refusal):
    """A ValueError from what is inside said as `refusal`, the page's own refusal; one that
    already is one, and every ValueError when `refusal` is ValueError, goes on as it is."""
    try:
        yield
    except ValueError as error:
        if isinstance(error, refusal):
            raise
        raise refusal(str(error)) from error


def settings_answer(name, sent, *, read, models, remote, refusal=ValueError) -> dict:
    """The answer to the settings route `name` (SETTINGS_ROUTES), sent `sent`. `read` reads
    the shared settings as (values, problem); `models` is the page's model Catalog; `remote`
    says the network bridge carried the request. A refusal of the route's own, and a failure
    of the check, the fetch, the graphics or the models it asks for, is raised as `refusal`;
    a failure of the brand lookups goes on as it is."""
    if name == 'research-site':
        # One site checked as a save would check it; nothing is saved.
        with _said_as(refusal):
            return {'site': research_sites.site(sent.get('site'))}
    if name == 'brands-repository':
        # Only the saved setting is fetched, so a form never fetches an address it did not save.
        values, problem = read()
        if problem:
            raise refusal(problem)
        with _said_as(refusal):
            # A phone is told what was got, without the folders on this computer.
            return brand_data.got((values.get('brand') or {}).get('brands'), remote=remote)
    if name == 'brands':
        skill = sent.get('skill')
        # A phone's skill folder is refused unread by the lookup below, whatever it says.
        if not remote and skill is not None and (not isinstance(skill, str) or len(skill) > 2000
                                                 or not Path(skill).expanduser().is_absolute()):
            raise refusal(BRAND_SKILL_FOLDER)
        # The installed brands, and what the saved brands folder holds: the Brand card in
        # Shared settings asks for both when it is shown and after a save. A failure of
        # either lookup leaves the other standing. A phone, through the network bridge, is
        # told names, states and counts, not this computer's folders.
        values, problem = read()
        brand = {} if problem else (values.get('brand') or {})
        store = brand_data.lookup(brand.get('brands'), remote=remote)
        # A phone may look up the saved installed skill folder, exactly as saved or as the
        # placeholder it was shown for it.
        if remote:
            skill = skill_from_phone(skill, brand.get('skill'))
        return {**brand_catalog.listed(skill, remote=remote, saved=brand.get('skill')), 'store': store}
    if name == 'graphics':
        # A key is taken only on the computer itself (graphics.act).
        with _said_as(refusal):
            return graphics.act(sent, remote=remote)
    if name == 'models':
        with _said_as(refusal):
            return models.get(sent.get('agent'), refresh=True)
    raise refusal('That is not one of the settings routes.')


def config(product):
    return config_for(__name__ + '.' + product.replace(' ', '_'), product, ValueError,
                      preferences.repository, strict_groups=True)


class Controller:
    def __init__(self, port, token, product, header, prepare, store=None, after=None):
        self.store = store or config(product)
        self.prepare = prepare
        self.after = after or (lambda: None)
        self.product = product
        self.models = Catalog()
        self.lock = threading.RLock()
        protocol = for_product(__name__ + '.http.' + product.replace(' ', '_'), product,
                               header, WEB, ASSETS, None, ValueError)
        owner = self

        class Page(protocol.Page):
            reads = ('/onboarding/api/home', '/onboarding/api/models')
            writes = ('/onboarding/api/shared', '/onboarding/api/setup', '/onboarding/api/models', '/onboarding/api/graphics', '/onboarding/api/brands', '/onboarding/api/brands-repository', '/onboarding/api/research-site')

            def read(self, path, one):
                if path.endswith('/models'):
                    return protocol.as_json(200, owner.models.get(one('agent')))
                return protocol.as_json(200, owner.snapshot())

            def write(self, path, sent):
                remote = owner.remote()
                name = path.rpartition('/')[2]
                if name in SETTINGS_ROUTES:
                    # Answered as Marketing Studio Home answers them; a refusal is a ValueError.
                    return protocol.as_json(200, settings_answer(name, sent, read=owner.store.read,
                                                                 models=owner.models, remote=remote))
                with owner.lock:
                    if path.endswith('/shared'):
                        before = owner.store.read()[0]
                        changes, seen = sent.get('changes'), sent.get('seen')
                        if remote:
                            # The placeholder a phone was shown for a folder is no change.
                            changes, seen = from_phone(changes, before), from_phone(seen, before)
                        # A phone's save is checked for folder settings under the file's lock.
                        preferences.save(for_phone(owner.store) if remote else owner.store,
                                         changes, seen)
                        after, problem = owner.store.read()
                        # A brands folder on this computer is read by Harness Brand from this save on.
                        done = None if problem else brand_data.saved(before, after)
                        if done is not None:
                            return protocol.as_json(200, {**owner.snapshot(), 'brands_saved': done})
                    else:
                        if sent.get('done') is not True:
                            raise ValueError('Finish shared setup before opening the studio.')
                        preferences.finish(owner.store, owner.prepare)
                        owner.after()
                    return protocol.as_json(200, owner.snapshot())

        self.page = Page(port)
        self.page.token = token
        self.protocol = protocol
        # Each request is answered on its own thread: whether this one came over the bridge.
        self.caller = threading.local()

    def remote(self) -> bool:
        """True while this thread answers a request the network bridge carried."""
        return bool(getattr(self.caller, 'remote', False))

    def snapshot(self):
        values, problem = self.store.read()
        return {'shared': preferences.without_retired(values), 'shared_problem': problem,
                'setup': {'done': not problem and preferences.ready(values)},
                # Each kind of work as the form fills it in, with the kinds not yet saved.
                'models_shown': None if problem else preferences.model_profiles.shown(values),
                'studios': [], 'efforts': preferences.EFFORTS,
                'graphics': graphics.snapshot({} if problem else values, runtime.assistant_default()),
                'assistant_default': runtime.assistant_default()}

    def accepts(self, target):
        path = urlsplit(target).path
        if path.startswith('/onboarding/'):
            return True
        if path not in ('/', '/index.html'):
            return False    # a studio's own request: the shared settings are not read for it
        values, problem = self.store.read()
        return problem or not preferences.ready(values)

    def answer(self, target, headers, method='GET', body=None):
        if urlsplit(target).path in ('/', '/index.html'):
            target = '/onboarding/'
        self.caller.remote = carried(headers)
        try:
            # A script or a style sheet comes back with its caching headers as a fourth part.
            reply = self.page.answer(target, headers, method, body)
            status, kind, data = reply[:3]
            if kind == 'text/html; charset=utf-8':
                html = data.decode().replace('Marketing Studio', self.product)
                html = html.replace('X-Marketing-Studio-Token', self.protocol.TOKEN_HEADER)
                html = html.replace('data-standalone="false"', 'data-standalone="true"')
                for name in ('app.js', 'home.css', 'style.css'):
                    html = html.replace('"/' + name + '"', '"/onboarding/' + name + '"')
                data = html.encode()
            elif self.remote() and kind == self.protocol.JSON:
                # A phone's answer: each sentence naming a folder here said plainly, and a
                # placeholder for each saved folder the route's answer holds.
                path = urlsplit(target).path
                status, kind, data = self.protocol.as_json(
                    status, phone_answer(json.loads(data), PHONE_HIDES.get(path)))
            return (status, kind, data, *reply[3:])
        except self.protocol.Refusal as failure:
            return self.protocol.as_json(failure.status, {'error': str(failure)})
        except preferences.Conflict as failure:
            return self.protocol.as_json(409, {'error': str(failure), 'conflict': {'fields': failure.fields}})
        except ValueError as failure:
            said = str(failure)
            if self.remote():
                said = said_to_phone(said)   # a phone is never told a folder on this computer
            return self.protocol.as_json(409, {'error': said})
        except Exception:
            # Any other failure, such as a folder that cannot be read or written, names what
            # it failed on: a phone is told only that it failed and where to see why.
            if not self.remote():
                raise
            return self.protocol.as_json(409, {'error': REMOTE_FAILED})
        finally:
            self.caller.remote = False


def attach(desk, product, header, prepare, store, after=None):
    """Attach to a real native desk; CLI test doubles need no HTTP adapter."""
    if not hasattr(desk, 'answer'):
        return None
    controller = Controller(desk.port, desk.token, product, header, prepare, store, after=after)
    native = desk.answer

    def answer(target, headers, method='GET', body=None):
        if controller.accepts(target):
            return controller.answer(target, headers, method, body)
        return native(target, headers, method, body)
    desk.answer = answer
    return controller
