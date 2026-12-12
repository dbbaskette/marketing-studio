"""Saved scheduling policy for readable output before optional deck work.

This only orders existing steps. Their input checks, approvals, time limits,
and the single material worker remain owned by the existing pipeline and engine.
"""
from runner import drafts, outline_first

GUIDE = {'schema': 2, 'order': 'guide-first'}
PIN = {'schema': 1, 'order': 'readable-first'}


def enabled(record):
    value = record.get('material_flow')
    return (isinstance(value, dict) and type(value.get('schema')) is int
            and value in (PIN, GUIDE) and drafts.on_desk(record) and outline_first.enabled(record))


def order(listed, session, record):
    """Prioritize each level's readable output, preserving order within each group.

    Earlier plans still precede later plans, and selected briefs precede practice.
    Explicit updates retain the existing scoped update chain and hold behavior.
    Records without this pin retain their original order.
    """
    if not enabled(record) or drafts.updates(record):
        return listed
    levels = session['levels'] or [None]

    def priority(step):
        import workspace
        if step.stage in ('intake', 'research-plan', 'research'):
            return (0, 0)
        if step.stage == 'package':
            return (4, 0)
        level = workspace.split(step.artifact)[1] if step.artifact else None
        at = levels.index(level) if level in levels else len(levels)
        group = (1 if step.stage in ('blueprint', 'document', 'brief')
                 else 2 if step.stage in ('scenario', 'yoodli') else 3)
        return (group, at)

    return tuple(sorted(listed, key=priority))


def guide_first(record):
    return record.get('material_flow') == GUIDE and enabled(record)


def checkpoint(root, session, record, state, first, decks):
    """Stop before scheduling optional work. A receipt covers only this level and input revision."""
    if not first or not guide_first(record):
        return None
    import workspace
    from runner import pipeline
    from studio_core import review_policy

    level = workspace.split(first.artifact)[1] if first.artifact else None
    levels = session['levels'] or [None]
    base = pipeline.bare(first.id)
    stage = first.stage
    if stage in ('intake', 'research-plan', 'research', 'package') or not first.artifact:
        return None
    name = workspace.qualify('document', level)
    if stage == 'blueprint' and level == levels[0]:
        return None
    if stage == 'document':
        return None
    guide = workspace.qualify('document', levels[levels.index(level)-1]) if stage == 'blueprint' else name
    if workspace.person_statuses(root, session, known=state).get(guide) != 'approved':
        return {'id': 'guide', 'label': 'Review the learner guide', 'target': guide}

    if stage == 'deck':
        if base == 'gate:deck-outline':
            return None
        kind, label = ('slides', 'Write slide text') if base in (
            'deck-handoff', 'deck-brand', 'deck-outline') else ('design', 'Design deck')
    elif stage == 'blueprint':
        kind, label = 'level', 'Draft level ' + str(level)
    elif stage in ('brief', 'scenario', 'yoodli'):
        kind = stage
        label = {'brief': 'Write reference brief', 'scenario': 'Write practice scenarios',
                 'yoodli': 'Prepare Yoodli scenarios'}[stage]
    else:
        return None

    key = workspace.qualify(kind, level)
    basis = {'action': key, 'guide': session['artifacts'][guide]['approved']['sha256'],
             'scope': record['training_plan']['approved']['signature']}
    if stage == 'deck':
        basis['deck'] = workspace.inputs(root, session, first.artifact)
        if kind == 'design':
            mine = decks[level]
            basis['text'] = (mine.kept.get('approved') or {}).get('sha256')
            if not basis['text'] or 'gate:deck-outline' not in mine.done:
                raise workspace.WorkspaceError('Review the current slide text before starting design.')
    if stage in ('scenario', 'yoodli'):
        basis['scenarios'] = session['settings'].get('scenario_plan')
    digest = review_policy.fingerprint(basis)
    if record.get('production', {}).get(key, {}).get('basis') == digest:
        return None
    target = name if stage == 'blueprint' else first.artifact
    return {'id': key, 'label': label, 'target': target, 'expected': digest}


def request(engine, path, action, expected):
    """Commit before waking the existing driver. A stale or repeated click cannot enqueue work."""
    import home
    import workspace
    with engine.files:
        root, record = engine._on_desk(path, decided=True)
        run = engine._run(root)
        if engine._resting(record) or run.busy or run.workers or run.queued or drafts.busy(record):
            raise workspace.WorkspaceError('Wait for work to finish or resume the training first.')
        found = engine._survey(root, record)
        gate = found.production
        if not gate or not gate.get('expected') or gate['id'] != action or gate['expected'] != expected:
            raise workspace.WorkspaceError('The next step changed. Review the current version.')
        record.setdefault('production', {})[action] = {'basis': expected, 'at': home.now(), 'by': 'page'}
        engine._store(root, record)
        engine._commit(root, gate['label'])
    engine.carry_on(root)
    return engine.view(root)
