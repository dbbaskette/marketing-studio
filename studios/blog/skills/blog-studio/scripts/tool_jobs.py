"""Bounded contextual jobs on Blog Studio's existing single-worker scheduler."""

import json
import re

import studio

KINDS = {
    'voice-learn',
    'voice-audition',
    'voice-guide',  # A voice guide made from a few samples (article_tools).
    'style-learn',
    'repurpose',
    'interview-question',
    'interview-outline',
    # The writing desk (desk_jobs.py): a section note, the whole draft, a selection, a first
    # pass; and a start's angles (before a blog exists), research, outline and draft.
    'desk-section',
    'desk-revise-all',
    'desk-selection',
    'desk-first-pass',
    'desk-angles',
    'desk-research',
    'desk-outline',
    'desk-draft',
    # Finishing on the desk: proposals to preview, then apply, edit or skip.
    'finish-copyedit',
    'finish-humanize',
    'finish-facts',
    'finish-headline',
    'finish-feedback',
    'finish-voice',
    'finish-geo',
    'finish-faq',
    'finish-table',
    'finish-quotes',
    'finish-takeaways',
    'finish-alt',
    'finish-queries',
    'finish-opener',
    # A GEO report for a published post (geo_report.py): recommendations only, no blog.
    'geo-report',
    # Where a published page built by scripts gets its text (content_address.py): a recipe
    # the assistant finds, read and checked by Blog Studio itself. No blog.
    'find-text',
}
DESK = (
    'desk-section',
    'desk-revise-all',
    'desk-selection',
    'desk-first-pass',
    'desk-angles',
    'desk-research',
    'desk-outline',
    'desk-draft',
    'finish-copyedit',
    'finish-humanize',
    'finish-facts',
    'finish-headline',
    'finish-feedback',
    'finish-voice',
    'finish-geo',
    'finish-faq',
    'finish-table',
    'finish-quotes',
    'finish-takeaways',
    'finish-alt',
    'finish-queries',
    'finish-opener',
)


def path(root, ident):
    if not isinstance(ident, str) or not re.fullmatch(r'[a-f0-9]{32}', ident):
        raise ValueError('Choose a saved tool operation.')
    return studio.inside(root, '.blog-runs', 'tools', ident + '.json')


def read(root, ident):
    target = path(root, ident)
    if not target.is_file() or target.is_symlink():
        raise ValueError('This tool operation is unavailable.')
    return studio.read_json(target)


def write(root, value):
    target = path(root, value['id'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.parent.chmod(0o700)
    studio.write_json(target, value)
    target.chmod(0o600)


def create(root, ident, kind, payload, guidance, basis, metadata, seconds=None):
    """Queue one job. `seconds` lowers the assistant's time for a short job below the time
    a writing step may take (Settings)."""
    if kind not in KINDS:
        raise ValueError('Choose a supported tool task.')
    target = path(root, ident)
    request = {'kind': kind, 'payload': payload, 'basis': basis, 'metadata': metadata}
    fingerprint = studio.digest(json.dumps(request, sort_keys=True).encode())
    if target.exists():
        saved = read(root, ident)
        if saved['fingerprint'] != fingerprint:
            raise ValueError('This operation belongs to another request. Start a new task.')
        return public(saved)
    if len(json.dumps(payload)) > 1_000_000:
        raise ValueError('Use smaller selected excerpts for this task.')
    from blog_runner import settings
    from studio_core import model_profiles

    defaults = settings(root)['defaults']
    import studios_config

    shared, problem = studios_config.read()
    if problem:
        raise ValueError(problem)
    assistant = shared.get('assistant') or {}
    same_agent = assistant.get('agent') == defaults['engine']
    saved = {
        'id': ident,
        **request,
        'fingerprint': fingerprint,
        'guidance': guidance,
        'status': 'queued',
        'created_at': studio.now(),
        'attempts': 0,
        'engine': defaults['engine'],
        'seconds': min(defaults['seconds'], seconds) if seconds else defaults['seconds'],
        'model_profiles': model_profiles.snapshot(
            shared,
            defaults['engine'],
            assistant.get('model') if same_agent else None,
            assistant.get('effort') if same_agent else None,
        ),
        'result': None,
        'error': '',
    }
    write(root, saved)
    return public(saved)


def public(value):
    result = value.get('result')
    return {
        key: value.get(key)
        for key in (
            'id',
            'kind',
            'status',
            'created_at',
            'started_at',
            'finished_at',
            'attempts',
            'error',
            'metadata',
            'model_selection',
            'applied',
            'saved_content',
            'discarded_at',
        )
    } | {
        'result': result,
        'words': len(re.findall(r"\b[\w]+(?:['’-][\w]+)*\b", (result or {}).get('content', ''))),
        'characters': len((result or {}).get('content', '')),
    }


def control(root, ident, action, engine):
    saved = read(root, ident)
    if saved['metadata'].get('article'):
        from team_workspace import guard

        guard(root, saved['metadata']['article'])
    if action == 'cancel':
        if saved['status'] in ('queued', 'working'):
            saved['status'] = 'cancelled'
            write(root, saved)
            if engine.current == 'tool:' + ident:
                engine.stop.set()
    elif action == 'retry':
        if saved['kind'] in DESK:
            raise ValueError('Run it again from the desk, where the draft it changes is shown.')
        if (
            saved['status'] not in ('failed', 'cancelled')
            or saved['attempts'] >= 3
            or saved.get('discarded_at')
        ):
            raise ValueError(
                'This task cannot be retried. Start a new task after reviewing its inputs.'
            )
        saved.update(status='queued', error='')
        write(root, saved)
        engine.wake.set()
    else:
        raise ValueError('Choose cancel or retry.')
    return public(saved)


NOT_DISCARDED = 'Only a ready result that was not saved can be discarded.'
# The tool tasks that can sit ready on a saved blog and be applied to it (job-apply): the
# only ones a discard lets go of. Every other kind, an import among them, is refused.
DISCARDABLE = ('repurpose', 'interview-question', 'interview-outline')
NOT_DISCARDABLE = 'This kind of task cannot be discarded here.'
NOT_WAITED_ON = (
    'Only a ready task that a saved blog of the earlier flow waits on can be discarded. '
    'Save or keep this one where it is.'
)


def discard(root, ident):
    """Let go of a ready task's result that was never saved, as the person asked on the
    page: the task ends as cancelled, with no result and when it was discarded, and it is
    not tried again. A blog of the earlier flow whose ready task waited on the person (its
    result cannot be saved to it) then opens on the desk or is read-only as what it holds
    decides. Only this computer's record of the task changes."""
    saved = read(root, ident)
    if saved.get('kind') not in DISCARDABLE:
        raise ValueError(NOT_DISCARDABLE)
    if saved['metadata'].get('article'):
        from team_workspace import guard

        guard(root, saved['metadata']['article'])
    if saved['status'] != 'ready' or saved.get('applied'):
        raise ValueError(NOT_DISCARDED)
    import saved_gate

    article = saved['metadata'].get('article')
    # Only for a saved blog of the earlier flow that waits on this ready task; every other
    # blog's task is saved or left as it always was.
    if not (
        isinstance(article, str)
        and saved_gate.state(root, article) == 'unfinished'
        and saved_gate.waits_on_ready_task(root, article, ident)
    ):
        raise ValueError(NOT_WAITED_ON)
    saved.update(status='cancelled', result=None, error='', discarded_at=studio.now())
    write(root, saved)
    return public(saved)


def _conversation_start(root, job):
    meta = job.get('metadata') or {}
    if meta.get('article'):
        import desk_migration

        if desk_migration.pending(root, meta['article']):
            return True
        # A damaged migration must never fall back to an older queued job.
        directory = studio.inside(root, 'articles', studio.identifier(meta['article']))
        desk_migration.metadata(directory)
    if not (meta.get('desk') or {}).get('start') or not meta.get('article'):
        return False
    import desk_jobs

    return desk_jobs.conversation_owned(root, meta['article'])


def recover(root):
    # An import job (import_jobs) is saved here too, never queued, so the worker below never
    # picks one up; one still working when Blog Studio stopped is said to be interrupted.
    folder = studio.inside(root, '.blog-runs', 'tools')
    for target in folder.glob('*.json'):
        try:
            value = read(root, target.stem)
            if value.get('kind') == 'import':
                import import_jobs

                # Its own words (nothing of an import's request is kept), under its own lock,
                # and never for one a thread here still runs.
                import_jobs.interrupted(root, value['id'])
                continue
            if _conversation_start(root, value):
                continue
            if value['status'] == 'working':
                value.update(
                    status='failed',
                    error='This task was interrupted. Your inputs are kept; retry when ready.',
                )
                write(root, value)
                if value['kind'] in DESK:
                    import desk_jobs

                    desk_jobs.interrupted(root, value)  # A check's next step still goes ahead.
        except (ValueError, OSError, KeyError):
            continue
    import import_jobs

    import_jobs.prune(root)  # Finished imports go KEEP seconds after they ended.


def once(engine):
    root = engine.root
    folder = studio.inside(root, '.blog-runs', 'tools')
    with studio.locked(root):
        values = []
        for target in folder.glob('*.json'):
            try:
                saved = read(root, target.stem)
                if saved['status'] == 'queued' and not _conversation_start(root, saved):
                    values.append(saved)
            except (ValueError, OSError, KeyError):
                continue
        if not values or engine.closed.is_set():
            return
        saved = min(values, key=lambda value: value['created_at'])
        ident = saved['id']
        if saved['kind'] in DESK and saved['metadata'].get('article'):
            import team_workspace

            try:
                team_workspace.guard(root, saved['metadata'].get('article'))
            except ValueError as error:
                # A blog can have a different driver or no driver at all.
                saved.update(
                    status='cancelled',
                    error=('This step did not run. ' + str(error))[:1000],
                    finished_at=studio.now(),
                )
                write(root, saved)
                return
        from studio_core import model_profiles

        try:
            choice = model_profiles.route(saved, 'Blog Studio', 'draft', purpose=saved['kind'])
        except (ValueError, KeyError, TypeError) as error:
            saved.update(status='failed', error=str(error)[:1000], attempts=saved['attempts'] + 1)
            write(root, saved)
            # A job that could not start ends as one that failed: its desk hook still runs.
            unstarted = _ended(root, saved) or ''
        else:
            unstarted = None
            saved.update(
                status='working',
                started_at=studio.now(),
                attempts=saved['attempts'] + 1,
                model_selection=choice,
            )
            write(root, saved)
            engine.current = 'tool:' + ident
            engine.stop.clear()
    if unstarted is not None:
        _share(root, unstarted)
        return
    import blog_activity

    # Each assistant call this job makes is shown and logged as one of its blog's jobs (a
    # GEO report's, or the workspace's when it has neither).
    try:
        subject = blog_activity.of_job(saved)
    except ValueError:
        subject = blog_activity.WORKSPACE
    watching = blog_activity.within(
        getattr(engine, 'activity', None) or blog_activity.Running(root),
        subject,
        blog_activity.KINDS.get(saved['kind'], 'Working'),
        saved['kind'],
        # The page asks by the job's id, or for angles by the start's operation.
        owner=((saved['metadata'].get('desk') or {}).get('operation') or ident)
        if saved['kind'] == 'desk-angles'
        else ident,
    )
    watching.__enter__()
    try:
        if saved['kind'] == 'desk-research':
            import desk_jobs

            # Research before a desk start's writing: a plan, then research, as runs do.
            result = desk_jobs.research_run(engine, saved)
        elif saved['kind'] == 'finish-facts' and saved['metadata']['desk'].get('check_scope'):
            import desk_claims

            result = desk_claims.run(engine, saved, choice)
        elif saved['kind'] == 'find-text':
            import content_address

            # The page and its scripts are read, the assistant asked and its address read
            # and checked, all with no lock held.
            result = content_address.run(engine, saved)
        else:
            result = engine.worker(
                saved['engine'],
                saved['payload'],
                saved['guidance'],
                seconds=None,  # a writing or finishing job is never ended for time
                web=False,
                stop=engine.stop,
                model_selection=choice,
            )
        if (
            saved['kind'] in DESK
            and isinstance(result, dict)
            and isinstance(result.get('content'), str)
            and len(result['content']) > 200_000
        ):
            raise ValueError(
                'The rewrite came back longer than 200,000 characters, more than one part of '
                'a draft holds. Nothing was changed; run it again with a narrower note.'
            )
        if (
            not isinstance(result, dict)
            or not isinstance(result.get('content'), str)
            or not result['content'].strip()
            or len(result['content']) > 200_000
            or not isinstance(result.get('notes', ''), str)
            or len(result.get('notes', '')) > 10_000
        ):
            raise ValueError('The tool returned an unreadable result. Retry or adjust the inputs.')
        with studio.locked(root):
            current = _working(root, ident)
            if current is None or engine.stop.is_set():
                return
            current.update(status='ready', result=result, finished_at=studio.now())
            write(root, current)
            shared = _ended(root, current)
            running = getattr(engine, 'activity', None)
            if running is not None:
                running.checkpoint(subject, 'output-saved', saved['kind'])
                running.checkpoint(subject, 'ready', saved['kind'])
        _share(root, shared)
    except Exception as error:
        shared = None
        with studio.locked(root):
            current = _working(root, ident)
            if current is not None:
                current.update(status='failed', error=str(error)[:1000], finished_at=studio.now())
                # Why it stopped, as the worker said it ('cli' or 'time-limit'), and the last
                # lines the assistant printed, kept with the job on this computer only.
                reason = getattr(error, 'reason', None)
                if reason in ('cli', 'time-limit'):
                    current['reason'] = reason
                    said = getattr(error, 'said', None)
                    if reason == 'cli' and said:
                        current['said'] = [str(line)[:500] for line in list(said)[-20:]]
                write(root, current)
                shared = _ended(root, current)
        _share(root, shared)
    finally:
        watching.__exit__(None, None, None)
        engine.current = None


def _ended(root, job):
    """A desk job settles into its draft as soon as it ends, under the lock already held,
    and a GEO report's job into its report."""
    if job['kind'] == 'geo-report':
        import geo_report

        return geo_report.ended(root, job)
    if job['kind'] == 'find-text':
        import content_address

        return content_address.ended(root, job)
    if job['kind'] not in DESK:
        return None
    import desk_jobs

    return desk_jobs.ended(root, job)


def _share(root, ident):
    if ident:
        import desk_jobs

        desk_jobs.share(root, ident)


def _working(root, ident):
    """The job as saved, while it is still working; None once it was cancelled, finished or
    removed meanwhile, as when its blog was deleted."""
    try:
        current = read(root, ident)
    except (ValueError, OSError):
        return None
    return current if current.get('status') == 'working' else None


def listing(root, article=None):
    folder = studio.inside(root, '.blog-runs', 'tools')
    values = []
    for target in folder.glob('*.json'):
        try:
            value = read(root, target.stem)
            if value['kind'] in ('desk-angles', 'find-text', 'import'):
                # Work for a blog not yet made belongs to the page that asked, and an import
                # (import_jobs) to the page that is following it.
                continue
            if value['metadata'].get('article') == article:
                values.append(
                    {key: value.get(key) for key in ('id', 'kind', 'status', 'created_at')}
                )
        except (OSError, ValueError, KeyError):
            continue
    return sorted(values, key=lambda value: value['created_at'], reverse=True)[:20]
