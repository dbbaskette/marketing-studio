"""The parts of the runner's `engine` both deck studios share. A studio binds them into
its own module with `studio_core.modules.bind`; they read that module's names.

These are the methods of `Engine` that are the same in both studios: an agent's readiness
and models, the brand skill, a run's thread, fetching and sharing the workspace, and the
work done in the background while the runner serves. Every method that differs, and every
value that names the product or its items, stays in each studio. `FETCH_EVERY` and `TICK`
live here because `serving` takes them as its defaults.
"""
from __future__ import annotations

# ruff: noqa: F821  these definitions read the names of the studio module they are
# bound into; each studio's test_shared_runner_use checks every one resolves there.

FETCH_EVERY = 180       # seconds between fetches while the runner serves
TICK = 15               # seconds between looks at whether to notify


def _takes_found(make) -> bool:
    """Whether `make`, the brand skill's maker, takes the skills a look listed (`found=`):
    the runner's own Brand does; a stand-in may not, and is then asked as before."""
    try:
        return 'found' in inspect.signature(make).parameters
    except (TypeError, ValueError):
        return False



class Engine:
    """The shared methods of the studio's Engine."""

    @property
    def workspace(self) -> gitstate.Workspace | None:
        return gitstate.current()


    def adapter(self, name: str):
        found = self.adapters.get(name)
        if found is None:
            raise WorkspaceError(f'This runner has no agent called {name}.')
        return found() if isinstance(found, type) else found


    def ready(self, name: str, fresh: bool = False) -> agents.Readiness:
        """Whether an agent can be used now. A look is reused for a minute."""
        seen = self._ready.get(name)
        if fresh or seen is None or time.monotonic() - seen[0] >= READY_FOR:
            seen = self._ready[name] = (time.monotonic(), self.adapter(name).ready())
        return seen[1]


    def models(self, name: str) -> dict:
        """What an agent offers to choose from: {'agent', 'models', 'levels', 'source',
        'problem'}, as `agents` describes. A list is kept for MODELS_FOR seconds, and one
        that could not be made, with the sentence that says why, for MODELS_MISSED. Each
        agent is asked by one caller at a time, and nothing else waits for it."""
        adapter = self.adapter(name)
        with self._lock:
            listing = self._listing.setdefault(name, threading.Lock())
        with listing:
            seen = self._models.get(name)
            if seen is not None and time.monotonic() - seen[0] < (
                    MODELS_FOR if seen[1]['problem'] is None else MODELS_MISSED):
                return seen[1]
            try:
                if not hasattr(adapter, 'models'):
                    raise WorkspaceError(f'{adapter.title} cannot list its models.')
                found = {'agent': name, **adapter.models(), 'problem': None}
            except WorkspaceError as failure:
                found = {'agent': name, 'models': [], 'levels': [], 'source': None,
                         'problem': str(failure)}
            self._models[name] = (time.monotonic(), found)
            return found


    def _run(self, root: Path) -> _Run:
        with self._lock:
            return self._runs.setdefault(str(root), _Run())


    def _ours_again(self, root: Path, run: _Run) -> None:
        """An item is this computer's: forget that it was ever taken from it."""
        run.gone = False
        run.stop.clear()
        self._clash.pop(root.name, None)
        taken = team.kept('taken')
        if taken.pop(str(root), None) is not None:
            team.keep('taken', taken)


    def _forget(self, root: Path, space: gitstate.Workspace) -> None:
        """A claim that lost: nothing was in it to keep, and the refusal says who won."""
        taken = team.kept('taken')
        lost = taken.pop(str(root), None)
        if lost is not None:
            gitstate.forget(space, lost.get('kept'))
            self._as_of.pop(('kept', str(root)), None)
            team.keep('taken', taken)


    def copy_setup(self, path) -> dict:
        """An item's setup and material, for the start form to make a new one from."""
        from runner import copy_setup
        return copy_setup.of(self, path)


    def resume(self, wait: bool = True) -> None:
        """Pick every item up where its record says it is. First, in each item this
        computer drove, the studio's `_tidy` deals with what a step left half-made when the
        runner last ended in the middle of it. Then the workspace is fetched, and an item
        someone else now drives, or nobody does, is left as it is; the others carry on.
        With `wait` false the fetch and what follows it happen in the background, so a page
        can be answered meanwhile."""
        ours = self._tidy()
        if wait or not self.background:
            self._pick_up(ours)
            return
        space = self.workspace
        self._checking = space is not None and space.address is not None
        threading.Thread(target=self._pick_up, args=(ours,), daemon=True,
                         name='resuming').start()


    def _pick_up(self, ours: list[Path]) -> None:
        """Fetch, then wake each of `ours` that is still this computer's. Nothing that
        goes wrong stops the rest: it is said on this computer's items instead."""
        try:
            self.fetch()
        except (WorkspaceError, OSError):
            pass    # what is here is still picked up
        except Exception as failure:  # the runner keeps serving, and says so
            self._stalled = STALLED.format(failure=failure)
        finally:
            self._checking = False
        try:
            self.adopt()
        except Exception as failure:
            self._stalled = STALLED.format(failure=failure)
        for root in ours:
            try:
                if self.mine(root):
                    self.wake(root)
            except (WorkspaceError, OSError):
                continue
            except Exception as failure:
                self._stalled = STALLED.format(failure=failure)


    def _drive(self, root: Path, run: _Run) -> None:
        while True:
            self._work(root, run)
            with self._lock:
                if run.again and not self._closing:
                    run.again = False
                    continue
                run.thread = None
                return


    def brought_by(self, version: str | None) -> str | None:
        """The brand skill's name when its own installer brings this very version of the
        slides tool, else None: an installer that pins an older one keeps it here."""
        seen = self._look()
        if not version or not seen['brand']['found'] or seen.get('brings') != version:
            return None
        return seen['brand']['name']


    def _skill(self, listed: list | None = None):
        """The brand skill to use: the one the person named at set-up, else the first
        that is found. `listed` is what `brand_skill.found()` listed just now: the skill is
        then taken from it, with no folder scanned or question asked again."""
        named = settings.load().brand_skill
        if listed is not None and _takes_found(self.brand):
            return self.brand(runtime=named, found=listed) if named \
                else self.brand(found=listed)
        return self.brand(runtime=named) if named else self.brand()


    def brand_skills(self) -> list[dict]:
        """Every brand skill found on this computer, as {'name', 'path', 'chosen'}, read
        from `brand.found()` with the rest of a look at this computer, and reused with it.
        `path` is where the skill is, which names it at set-up."""
        named = settings.load().brand_skill
        return [{'name': str(entry.get('name') or entry['runtime']),
                 'path': str(entry['runtime']),
                 'chosen': str(entry['runtime']) == named if named else number == 0}
                for number, entry in enumerate(self._look()['skills'])]


    def brands(self) -> list[dict] | None:
        """The brands the brand skill on this computer has, or None with no brand skill."""
        brand = self._look()['brand']
        return list(brand['brands']) if brand['found'] else None


    def saved(self) -> None:
        """The person saved new settings: a run waiting its turn reads the new limit now, and
        this computer is looked at again for what they changed about an item."""
        self._slots.renew()
        self.deck_needs(fresh=True)


    @staticmethod
    def _note_view(record: dict) -> dict:
        """The note waiting for the next step, those that went with a step, and the version
        a page sends back with the next one."""
        return {'pending': record.get('pending_note') or None,
                'used': list(record.get('notes_used') or []),
                'expected': str(int(record.get('note_version') or 0))}


    def fetch(self) -> dict:
        """Bring in what teammates have shared, and send nothing. An item this computer
        drives is never changed by it. Says whether the shared repository was reached,
        how many commits came in, and why not when it could not be done."""
        space = self.workspace
        if space is None or space.address is None:
            return {'reached': None, 'received': 0, 'notice': None}
        report = self._step(space, push=False)
        self.adopt()
        return {'reached': bool(report.get('reached')), 'received': report.get('received', 0),
                'notice': report.get('notice')}


    def share_soon(self) -> None:
        """Share without making anyone wait for it."""
        space = self.workspace
        if space is None or space.address is None:
            return
        if defer_share(self):
            return
        if not self.background:
            self.share()
            return
        with self._lock:
            if self._sharing is not None and self._sharing.is_alive():
                self._share_again = True
                return
            self._sharing = threading.Thread(target=self._share_on, daemon=True,
                                             name='sharing')
            self._sharing.start()


    def _share_on(self) -> None:
        while True:
            try:
                self.share()
            except Exception as failure:  # sharing never ends the runner
                self._unshared = f'The work could not be shared ({failure}). It is kept on ' \
                                 'this computer.'
            with self._lock:
                if self._share_again and not self._closing:
                    self._share_again = False
                    continue
                self._sharing = None
                return


    def shared(self) -> dict:
        """Whether everything committed here has been shared, as far as can be told without
        asking the remote, and why the last try at sharing did not share it."""
        space = self.workspace
        if space is None or space.address is None:
            return {'shared': False, 'notice': None}
        refs, seen = _refs(space.repo, space.branch), self._ahead
        if refs is not None and seen is not None and seen[0] == refs:
            waiting = seen[1]
        else:
            waiting = hub.ahead(space.repo, f'refs/remotes/origin/{space.branch}')
            self._ahead = None if refs is None else (refs, waiting)
        return {'shared': not waiting, 'notice': self._unshared if waiting else None}


    def _queue(self, run: _Run) -> dict | None:
        """For an item waiting its turn: how many are ahead of it."""
        ahead = self._slots.ahead(run) if run.queued else None
        return None if ahead is None else {'ahead': ahead}


    def _since_fetch(self, what: str, root: Path, read):
        """Something read from the repository that only changes when it is fetched or
        pushed, read once for each time that happens."""
        kept = self._as_of.get((what, str(root)))
        if kept is None or kept[0] != self._fetched:
            kept = self._as_of[(what, str(root))] = (self._fetched, read())
        return kept[1]


    def _set_aside(self, root: Path) -> list[str]:
        """The names git keeps what this computer set aside of an item under."""
        space = self.workspace
        if space is None or space.address is None:
            return []
        return list(self._since_fetch('kept', root, lambda: gitstate.kept(space, root)))


    def _workers(self, run: _Run) -> list[dict]:
        """The workers running now, each with its latest line and the lines it said so far."""
        with self._lock:
            live = list(run.workers.items())
        return activity_log.live(live)


    def went_wrong(self) -> dict | None:
        """What last went wrong in the work the runner does by itself while it serves, as
        {'at', 'says'}, until that work next goes right. None when nothing has."""
        kept = list(self._background.values())
        return max(kept, key=lambda found: found['at']) if kept else None


    def seen(self) -> None:
        """A page asked something, so one is open."""
        self._asked = time.monotonic()


    def page_open(self) -> bool:
        """Whether a page is open, as far as the runner can tell: one asked recently."""
        return self._asked is not None and time.monotonic() - self._asked < PAGE_OPEN


    def serving(self, every: float = FETCH_EVERY, tick: float = TICK) -> None:
        """While the runner serves: fetch the workspace every few minutes, and look every
        few seconds at whether to notify. `close` ends it."""
        with self._lock:
            if self._serving is not None and self._serving.is_alive():
                return
            self._serving = threading.Thread(target=self._serve, args=(every, tick),
                                             daemon=True, name='in-step')
            self._serving.start()


    def _kept(self, job: str, action) -> bool:
        """Do one piece of the work done in the background. What goes wrong never ends the
        runner, and the next look tries again; it is kept for the Status screen until the
        same work goes right. False when it went wrong."""
        try:
            action()
        except Exception as failure:  # neither ever ends the runner; the next look tries again
            said = str(failure).strip().rstrip('.') or type(failure).__name__
            self._background[job] = {'at': home.now(), 'says': BACKGROUND[job].format(said=said)}
            return False
        self._background.pop(job, None)
        return True


    @staticmethod
    def _ended(run: _Run) -> bool:
        """Wait until nothing of a run is in hand: no thread, no step and no slot. False
        when something has not ended in STOP_WAIT seconds."""
        deadline = time.monotonic() + STOP_WAIT
        while True:
            thread = run.thread
            alive = (thread is not None and thread.is_alive()
                     and thread is not threading.current_thread())
            if not alive and not run.busy:
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)


NAMES = ('FETCH_EVERY', 'TICK', '_takes_found')
METHODS = {'Engine': ('workspace', 'adapter', 'ready', 'models', '_run', '_ours_again', '_forget',
                      'copy_setup', 'resume', '_pick_up', '_drive',
                      'brought_by', '_skill', 'brand_skills', 'brands', 'saved',
                      '_note_view', 'fetch', 'share_soon', '_share_on',
                      'shared', '_queue', '_since_fetch', '_set_aside',
                      '_workers', 'went_wrong', 'seen', 'page_open', 'serving',
                      '_kept', '_ended')}
