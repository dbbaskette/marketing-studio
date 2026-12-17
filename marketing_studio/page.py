"""The home API: shared settings, first-run setup, inventory, launch, and the Document
Library screen (browsing, preview, download, upload, Add existing work to library, and
Remove from library or Restore; it selects nothing for a project).

`Home` is made of parts: the Document Library screen (home_library.py) and the Brands
section (home_brands.py). The routes and what a phone may do with each are in
home_routes.py, and every name given here before is still given here."""
import json
import threading
import shutil
import time
from contextlib import contextmanager, nullcontext

from studio_core import preferences as shared_preferences
from studio_core import brand_data, graphics, onboarding, runtime
from studio_core.model_catalog import Catalog
from studio_core.document_library import context as library_context

from . import catalog, server, shared, state, validation, workspaces, work_overview
from .errors import WorkspaceError
from .home_brands import BrandRoutes
from .home_library import LibraryRoutes
from .home_routes import (BRAND_ROUTES, CONNECTED_HIDES, FOLDER, FOUND, HIDDEN, KEPT,  # noqa: F401
                          PHONE, PHONE_HIDES, PREPARED_HIDES, REMOTE_BRANDS, REMOTE_PATHS, SET,
                          SNAPSHOT_HIDES)
from .launcher import library_item, with_library
from .network import VIA_HEADER


CHANGED_WHILE_PREPARING = ('The settings changed while the studios were being prepared, so that '
                           'result was not kept. Review the settings shown now and save again.')


@contextmanager
def released(lock):
    """Let others take `lock` while a slow step runs, then take it back."""
    lock.release()
    try:
        yield
    finally:
        lock.acquire()


class Home(LibraryRoutes, BrandRoutes, server.Page):
    reads = ('/api/home', '/api/home-status', '/api/computer', '/api/models')
    writes = ('/api/shared', '/api/setup', '/api/open', '/api/connect', '/api/computer', '/api/paths', '/api/models', '/api/graphics', '/api/brands', '/api/brands-repository', '/api/research-site',
              *library_context.ROUTES, '/api/library-upload', '/api/library-download',
              '/api/library-existing', '/api/library-adopt', '/api/library-hide',
              *(f'/api/brand-{name}' for name in BRAND_ROUTES))
    BRAND_UPLOAD = '/api/brand-source'
    BRAND_UPLOAD_LIMIT = 56_000_000
    UPLOAD = '/api/library-upload'
    EXISTING = ('/api/library-existing', '/api/library-adopt')
    HIDE = '/api/library-hide'
    UPLOAD_LIMIT = 12_000_000   # bytes: a document of up to 8 MB, in base64, with its name

    def __init__(self, port, launcher):
        super().__init__(port)
        self.launcher = launcher
        self.models = Catalog()
        self.changes = threading.RLock()
        self.finishing = threading.Lock()   # one Finish setup at a time; see write
        # Each request is answered on its own thread: whether this one came over the bridge.
        self.caller = threading.local()
        # Upgrade a completed pre-shared setup on opening Marketing Studio.
        values, problem = shared.read()
        if state.read().get('done') and not problem and 'setup' not in values:
            try:
                shared_preferences.finish(shared, lambda _: None)
            except ValueError:
                pass

    @staticmethod
    def configured(values):
        return shared_preferences.ready(values)

    def uses_google(self):
        return shared.read()[0].get('output') == 'google'

    @staticmethod
    def storage(values):
        """The shared choices that say where every studio's work lives."""
        return {'team': {key: (values.get('team') or {}).get(key) for key in ('repository', 'branch')},
                'local': (values.get('local') or {}).get('root'), 'share': values.get('share')}

    @staticmethod
    def readiness(row, problem, done, agent, found=None):
        """What a launch card can honestly say before the studio opens, and how to recover.

        Only local launch prerequisites are looked at: shared setup, the chosen assistant's
        command and Git on PATH. Nothing is run, signed in to, installed or started; account
        sign-in and task tools are each studio's to check when a task needs them. `found`
        is a callable giving (the assistant's command, Git), looked up once per snapshot."""
        if not row['installed']:
            return {'state': 'off', 'label': 'Not installed',
                    'detail': 'Install it yourself to open it here. Marketing Studio never installs or updates studios.',
                    'action': None}
        if problem:
            return {'state': 'none', 'label': 'Not checked',
                    'detail': 'The shared settings file could not be read, so what this studio needs was not checked.',
                    'action': {'view': 'settings', 'label': 'Review shared settings'}}
        if not done:
            return {'state': 'review', 'label': 'Needs setup',
                    'detail': 'Finish shared setup once for all studios.',
                    'action': {'view': 'settings', 'label': 'Finish shared setup'}}
        command, git = found() if found else (runtime.assistant_command(agent), shutil.which('git'))
        missing = [name for name, there in ((runtime.ASSISTANTS.get(agent, 'The assistant'), command),
                                            ('Git', git)) if not there]
        if missing:
            return {'state': 'review', 'label': 'Needs setup',
                    'detail': f"{' and '.join(missing)} {'was' if len(missing) == 1 else 'were'} not found on this computer.",
                    'action': {'view': 'computer', 'label': 'Check this computer'}}
        return {'state': 'done', 'label': 'Can open',
                'detail': f'Setup, {runtime.ASSISTANTS.get(agent, "the assistant")} and Git found. '
                          'Sign-in is checked when a task needs it.',
                'action': None}

    def snapshot(self, fresh=False, *, status_only=False):
        """Everything the home page shows. Each computer lookup is made once per snapshot;
        `fresh` reads saved work again rather than reusing a recent look."""
        preferences = state.read()
        values, problem = shared.read()
        studios = catalog.describe(preferences.get('paths', {}), self.launcher.running)
        done = not problem and self.configured(values)
        default = runtime.assistant_default(state.data_root())
        agent = (values.get('assistant') or {}).get('agent') or default
        looked = []

        def found():
            if not looked:
                looked.append((runtime.assistant_command(agent), shutil.which('git')))
            return looked[0]
        # Read from each studio's own records: never started, never guessed from a folder's
        # name. Each record is read once, for the studio's card and for its saved work.
        known = {row['id']: workspaces.remembered(row['id']) for row in studios if row['installed']}
        for row in studios:
            row['readiness'] = self.readiness(row, problem, done, agent, found)
            row['workspace'] = (workspaces.connection(row['id'], values, known[row['id']])
                                if done and row['installed'] else None)
        status = {'studios': studios, 'computer': self.computer(False),
                  'work_overview': work_overview.snapshot(studios, fresh=fresh, remembered=known)}
        if status_only:
            return status
        return {**status,
                'shared': shared_preferences.without_retired(values), 'shared_problem': problem, 'setup': {**preferences, 'done': done},
                # Each kind of work as the form fills it in, with the kinds not yet saved.
                'models_shown': None if problem else shared_preferences.model_profiles.shown(values),
                'efforts': validation.EFFORTS,
                # Whether a Gemini key is here and where from; never the key.
                'graphics': graphics.snapshot(values, default),
                'assistant_default': default,
                # The private link is this computer's to show; the phone already holds it.
                'network': self.launcher.network.snapshot(private=not getattr(self.caller, 'remote', False))
                if self.launcher.network else None}

    def computer(self, look, fresh=False):
        """The last look at this computer. `look` takes a new one unless one was just taken;
        with `fresh`, the person asked for it, so one is taken however recent the last is,
        unless another began after this request did, which is as new as was asked for."""
        if not (look and fresh):
            return super().computer(look)
        asked = time.monotonic()
        with self._looking:
            seen = self._looked
            if not seen or seen[0] < asked:
                seen = self._looked = (time.monotonic(), server.computer.check(google=self.uses_google()))
        return seen[1]

    def read(self, path, one):
        if path == '/api/models':
            try:
                return server.as_json(200, self.models.get(one('agent')))
            except ValueError as error:
                raise WorkspaceError(str(error)) from error
        if path == '/api/computer':
            # The last look as it is kept: nothing is read or changed, so no lock is waited for.
            return server.as_json(200, {'computer': self.computer(False)})
        with self.changes:
            if path == '/api/home-status':
                return server.as_json(200, self.snapshot(status_only=True))
            return server.as_json(200, self.snapshot())

    def answer(self, target, headers, method='GET', body=None):
        """A request, remembering whether the network bridge carried it. Only the bridge adds
        its header, and a loopback caller that sends it only gets the network's answers: the
        studio's bridge link, and the home snapshot without the private link."""
        self.caller.remote = headers.get(VIA_HEADER) == 'network'
        try:
            reply = super().answer(target, headers, method, body)
            if self.caller.remote and len(reply) == 3 and reply[1] == server.JSON:
                # A phone's answer: each problem or failure sentence naming a folder here said
                # plainly, and a placeholder for each folder the route's answer holds.
                return server.as_json(reply[0], onboarding.phone_answer(
                    json.loads(reply[2]), PHONE_HIDES.get(target.partition('?')[0])))
            return reply
        except server.Refusal:
            raise
        except Exception as failure:
            # A phone is never told a folder on this computer, which a failure's text can
            # name: a refusal that names none is said as it is, anything else plainly.
            if not self.caller.remote or (isinstance(failure, ValueError)
                                          and onboarding.said_to_phone(str(failure)) == str(failure)):
                raise
            raise WorkspaceError(onboarding.REMOTE_FAILED) from None
        finally:
            self.caller.remote = False

    def body_limit(self, target, headers):
        if target.partition('?')[0] == self.UPLOAD:
            return self.UPLOAD_LIMIT
        if target.partition('?')[0] == self.BRAND_UPLOAD:
            return self.BRAND_UPLOAD_LIMIT
        return super().body_limit(target, headers)


    def write(self, path, sent):
        if path.startswith('/api/brand-'):
            return self.brands(path, sent)
        if path in library_context.ROUTES or path in (self.UPLOAD, self.HIDE, '/api/library-download',
                                                      *self.EXISTING):
            return server.as_json(200, self.library(path, sent))
        if path.removeprefix('/api/') in onboarding.SETTINGS_ROUTES:
            # Answered as a studio's setup page answers them (onboarding.settings_answer), with
            # this page's refusal. The shared settings are read through `shared`, as elsewhere here.
            return server.as_json(200, onboarding.settings_answer(
                path.removeprefix('/api/'), sent, read=shared.read, models=self.models,
                remote=getattr(self.caller, 'remote', False), refusal=WorkspaceError))
        if path == '/api/computer':
            # Check computer, pressed by the person: looked at now, not answered from the last look.
            return server.as_json(200, {'computer': self.computer(True, fresh=True)})
        # Opening or connecting a studio can take a minute or more. The settings are read under
        # the lock; the launch itself is not, so Home, a phone and every other button keep
        # answering meanwhile. The launcher has its own lock for the studios it starts.
        if path == '/api/open':
            with self.changes:
                preferences = state.read()
                values, problem = shared.read()
                if not self.configured(values):
                    raise WorkspaceError('Finish shared setup before opening a studio.')
                if problem:
                    raise WorkspaceError(problem)
                # This computer keeps the loopback link; only a phone is given a studio's bridge.
                remote = getattr(self.caller, 'remote', False)
                resume, item = sent.get('resume'), sent.get('library')
                if resume is not None and item is not None:
                    raise WorkspaceError('Open saved work or a library document, not both.')
                if resume is not None:
                    try: work_overview.check(sent.get('studio'), resume)
                    except (ValueError, KeyError) as error: raise WorkspaceError(str(error)) from None
                # Continue in another studio: a Document Library item, checked before the
                # studio starts. Only its checked id and revision reach the link.
                if item is not None:
                    if sent.get('studio') not in catalog.STUDIOS:
                        raise WorkspaceError('Choose one of the studios shown on the home page.')
                    item = library_item(item)
            link = self.launcher.open(sent.get('studio'), preferences, values, remote=remote)
            if resume is not None: link = work_overview.link(sent.get('studio'), resume, link)
            if item is not None: link = with_library(link, *item)
            return server.as_json(200, {'link': link})
        if path == '/api/connect':
            with self.changes:
                preferences = state.read()
                values, problem = shared.read()
                if problem:
                    raise WorkspaceError(problem)
                if not self.configured(values):
                    raise WorkspaceError('Finish shared setup before connecting a studio.')
            result = self.launcher.connect(sent.get('studio'), preferences, values)
            with self.changes:
                return server.as_json(200, {**self.snapshot(fresh=True), 'connected': result})
        # Preparing studios runs each one's bridge in turn and can take minutes. The settings
        # it needs are read under the lock, the lock is let go while it runs, so Home and
        # This computer keep answering, and on taking it back the outcome is kept only when
        # the settings it was made for still stand. Finishing setup also waits for any other
        # finish in hand (taken before `changes`, never while holding it), so the same
        # request sent twice reads what the first one saved and succeeds again.
        finishing = self.finishing if path == '/api/setup' else nullcontext()
        extra = {}   # what a save did beside the settings, for the page to say
        with finishing, self.changes:
            if path == '/api/shared':
                before = shared.read()[0]
                remote = getattr(self.caller, 'remote', False)
                changes, seen = sent.get('changes'), sent.get('seen')
                if remote:
                    # The placeholder a phone was shown for a folder setting is no change.
                    changes, seen = onboarding.from_phone(changes, before), onboarding.from_phone(seen, before)
                try:
                    # A phone cannot change a setting holding a folder on this computer,
                    # checked under the settings file's lock; the others it sends, and a
                    # repository web address, save as from the computer.
                    shared_preferences.save(onboarding.for_phone(shared) if remote else shared, changes, seen)
                except shared_preferences.Conflict as failure:
                    # Nothing was written. The page names the field and offers the newer values.
                    refused = WorkspaceError(str(failure))
                    refused.details = {'conflict': {'fields': failure.fields}}
                    raise refused from failure
                except ValueError as failure:
                    raise WorkspaceError(str(failure)) from failure
                values, problem = shared.read()
                # A brands folder on this computer is read by Harness Brand from this save on.
                brands_saved = None if problem else brand_data.saved(before, values)
                if brands_saved is not None:
                    extra['brands_saved'] = brands_saved
                kept = state.read()
                if kept.get('done') and not problem and self.configured(values) \
                        and self.storage(values) != self.storage(before):
                    # The storage changed after setup: studios without a workspace get one
                    # there now, and the cards say which ones keep a different workspace.
                    outcome = {}
                    with released(self.changes):
                        try:
                            outcome['prepared'] = self.launcher.prepare(kept, values)
                        except WorkspaceError as failure:
                            outcome['prepare_problem'] = str(failure)
                    now, problem = shared.read()
                    if problem or self.storage(now) != self.storage(values) \
                            or state.read().get('paths', {}) != kept.get('paths', {}):
                        # A newer save is shown instead, and prepares for itself.
                        outcome = {'prepare_problem': CHANGED_WHILE_PREPARING}
                    return server.as_json(200, {**self.snapshot(fresh=True), **outcome, **extra})
            elif path == '/api/setup':
                if type(sent.get('done')) is not bool:
                    raise WorkspaceError('Choose whether setup is complete.')
                kept, outcome = state.read(), {}

                def prepare(values):
                    if sent.get('prepare') is not True:
                        return
                    with released(self.changes):
                        report = self.launcher.prepare(kept, values)
                    # Only what the prepare was made from counts: the installations here,
                    # and the shared storage, which finish's own guard checks. The same
                    # request sent twice succeeds twice. Raised before setup is marked
                    # complete, so nothing is recorded.
                    if state.read().get('paths', {}) != kept.get('paths', {}):
                        raise WorkspaceError(CHANGED_WHILE_PREPARING)
                    outcome['prepared'] = report
                try:
                    if sent['done']:
                        # Shared settings changed meanwhile are refused by its own guard.
                        shared_preferences.finish(shared, prepare)
                    else:
                        shared.update({'setup': {'version': 0}})
                except ValueError as failure:
                    raise WorkspaceError(str(failure)) from failure
                # Read again: the lock may have been let go while studios were prepared.
                state.save({**state.read(), 'done': sent['done']})
                return server.as_json(200, {**self.snapshot(fresh=True), **outcome})
            elif path == '/api/paths':
                paths = sent.get('paths')
                if not isinstance(paths, dict) or set(paths) - catalog.STUDIOS.keys():
                    raise WorkspaceError('Choose studio installation folders from this page.')
                # A phone cannot set or look up an installation folder; the folders exactly as
                # they are saved pass (one never saved is empty, as the page shows it), so
                # the rest of the form is not refused with them. So does the placeholder a
                # phone was shown for a saved one, which is all it has to send back.
                held = state.read().get('paths', {})
                if getattr(self.caller, 'remote', False):
                    if any(value != held.get(identifier, '') and not (value == SET and held.get(identifier))
                           for identifier, value in paths.items()):
                        raise WorkspaceError(REMOTE_PATHS)
                    # Exactly what is saved: nothing is looked up or written, not even an
                    # empty entry for a studio never saved.
                    return server.as_json(200, {**self.snapshot(fresh=True), **extra})
                for identifier, value in paths.items():
                    if not isinstance(value, str) or len(value) > 4000:
                        raise WorkspaceError('Give a studio installation folder as text.')
                    if value and catalog.locate(identifier, {identifier: value}) is None:
                        raise WorkspaceError('That folder does not contain the studio launcher.')
                kept = state.read()
                state.save({**kept, 'paths': {**kept.get('paths', {}), **paths}})
            return server.as_json(200, {**self.snapshot(fresh=True), **extra})
