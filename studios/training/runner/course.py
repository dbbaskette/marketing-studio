"""Training Studio's course policy. Opt in at creation, never migrate an active run."""
import re
from urllib.parse import urlsplit

from studio_core import research_sites

DEPTHS = ('auto', 'essential', 'standard', 'deep')
METHODS = {
    'introduction': 'Start from a familiar object. Explain the idea, demonstrate it, then let the learner try it. Avoid architecture surveys, product comparisons and administration unless requested.',
    'procedure': 'Demonstrate the task, show how to recognize success, then let the learner repeat it with a variation and recover from a common error.',
    'comparison': 'Use a shared situation, compare like with like and practice explaining one defensible trade-off.',
    'requirements': 'Explain what the requirement means, show evidence that satisfies it and practice spotting a near miss.'}


def plan(form):
    topic = form['topic'].casefold()
    if re.search(r'\b(vs|versus|compar\w*|trade-offs?|alternatives)\b', topic):
        method, depth = 'comparison', 'deep'
    elif re.search(r'\b(slsa|compliance|regulat\w*|audit|certification|requirements)\b', topic):
        method, depth = 'requirements', 'standard'
    elif re.search(r'\b(install\w*|configur\w*|deploy\w*|migrat\w*|recover\w*|troubleshoot\w*|how to)\b', topic):
        method, depth = 'procedure', 'standard'
    else:
        method = 'introduction'
        depth = 'essential' if (not form['levels'] or form['levels'] == ['101']) else 'standard'
    requested = form['research_depth']
    chosen = depth if requested == 'auto' else requested
    if len(form['levels']) > 1:
        chosen = 'deep'
        reason = 'Each level needs a distinct teaching plan.'
    elif requested == 'auto':
        reason = {'essential': 'One focused example per lesson for a first encounter.',
                  'standard': 'Check the conditions and limits of each example.',
                  'deep': 'Compare evidence across alternatives and check the trade-offs.'}[chosen]
    else:
        reason = 'You selected this depth.'
    return dict(requested=requested, depth=chosen, method=method, reason=reason)


def policy(record):
    return (record.get('outline_first') or {}).get('course') or {}


def fast(record):
    return policy(record).get('depth') in ('essential', 'standard')


def discovery(record):
    from runner import pipeline
    return 2 if policy(record) and research_sites.fetches(pipeline.research_of(record)) else 0


def suggestions(sources):
    out = []
    for source in sources:
        if source.get('offered'):
            continue
        url = source.get('url') or ''
        try:
            parts = urlsplit(url)
            if parts.scheme not in ('https', 'http') or not parts.hostname or parts.username or parts.password:
                continue
            if parts.query or parts.fragment:
                continue
            out.append({'title': str(source.get('title') or parts.hostname)[:120], 'url': url})
        except ValueError:
            continue
    return out[:2]


def instructions(record):
    policy_ = policy(record)
    depth = policy_['depth']
    guidance = METHODS[policy_['method']]
    if depth != 'deep':
        guidance += (' Aim for 2–4 short lessons. One outcome and one focused source question per lesson '
                     'unless the creator requires more. Each lesson should be teachable from '
                     + ('one primary source.' if depth == 'essential' else 'one or two sources.'))
    guidance += (' When a change of state teaches the lesson, show it in the worked example '
                 'as a Markdown table with headers Item | Before | After and 1–6 plain-text rows '
                 'of short labels (80 characters per cell at most). Give the cause in the prose. '
                 'Only use supported changes or clearly labeled simulations. Skip it otherwise.')
    return guidance


def researcher(task, record):
    if fast(record):
        hints = (record['outline_first'].get('scan') or {}).get('suggestions', [])
        task.update(lesson_mode=policy(record)['depth'], teaching_method=instructions(record),
                    source_suggestions=suggestions(hints) if discovery(record) else [])


def line(value):
    return ' '.join(value.split())


def build(session, outline, bundle, intake, level, edits):
    """Derive both artifacts only from published sections, never from progress previews."""
    from runner import practice_intent
    from studio_core import research_lessons, research_paths
    sections = {row['id']: row for row in bundle['sections']}
    findings = {row['id']: row for row in bundle['findings']}
    facts = {row['id']: row for row in bundle['facts']}
    sources = {row['id']: row for row in bundle['sources']}
    ids, assessment, references, modules, body, practice, answers, gaps = {}, {}, [], [], [], [], [], []
    for n, row in enumerate(outline['sections'], 1):
        ident = row['id']
        blocks = sections.get(ident, {}).get('blocks', [])
        # A creator exclusion can remove a finding or replace a block with a gap.
        # Use the existing scoped author in that case. Never restore an earlier draft.
        if (ident not in findings or len(blocks) != 4 or
                any(b['kind'] == 'gap' or b['refs'] != [ident] for b in blocks)):
            return None
        lesson = {key: block['text'] for key, block in zip(research_lessons.FIELDS, blocks)}
        finding = findings[ident]
        citations = [c['source'] for ref in finding['support'] for c in facts[ref]['citations']]
        if not citations:
            return None
        labels = []
        for key in dict.fromkeys(citations):
            item = sources[key]
            origin = research_paths.shown_origin(item['origin'])
            labels.append(line(item.get('title') or key) + ' — ' + origin)
        references.append(f'{n}. Finding `{ident}`: ' + ' · '.join(dict.fromkeys(labels)))
        gaps.extend(line(g['text']) for g in finding.get('gaps', []))
        objectives = []
        for goal in row['objectives']:
            code = ids.setdefault(line(goal), f'O{len(ids)+1}')
            objectives.append(code)
            assessment[code] = f"- {code}: Check: {line(lesson['exercise'])} | Observe: {line(lesson['answer'])}"
        title = line(row['title'])
        point = f'K{n}.1'
        modules.extend([f"## M{n} — {title} ({row.get('minutes', 10)} min)",
            'Objectives: ' + ', '.join(objectives),
            f"- {point}: {line(lesson['explanation'])} [R:{ident}]",
            'Example: ' + line(lesson['example']),
            'Ask: ' + line(lesson['exercise']) + ' Listen for: ' + line(lesson['answer']), ''])
        if ident in edits:
            change = edits[ident]
            if change['original'] == lesson and (bundle.get('review') or {}).get('accepted') and not bundle.get('creator_review'):
                lesson = change['words']
        body.extend(['## ' + title, '<!-- covers: ' + ' '.join([*objectives, point]) + ' -->',
                     lesson['explanation'] + f' [{n}]', '### Worked example', lesson['example'],
                     '### Try it\n\n' + lesson['exercise']])
        practice.append(f"{n}. {line(lesson['exercise'])}")
        answers.append(f"{n}. {line(lesson['answer'])}")
    title = line(session['title'])
    audience = line(intake.get('audience') or bundle['audience'])
    duration = line(intake.get('time_limit') or '') or str(sum(s.get('minutes', 10) for s in outline['sections'])) + ' minutes'
    plan = ['# Blueprint: ' + title, '', '## Frame', 'Audience: ' + audience, 'Time: ' + duration,
            'Format: session', 'Task: ' + line(outline['overview'])]
    if level:
        plan.append('Level: ' + level)
    plan.extend(['', '## Sizing', duration, '', '## Objectives',
                 *(f'### {code} — {text} [apply]' for text, code in ids.items()), '', *modules,
                 '## Assessment plan', *assessment.values()])
    if 'scenario' in session['settings']['stages']:
        rows = practice_intent.of(session)['scenarios'] or [{'id': 'main', 'description': outline['overview']}]
        plan.extend(['', '## Practice plan'])
        for item in rows:
            plan.append(f"- {item['id']}: tutor. Objectives: {', '.join(ids.values())}. {line(item['description'])}")
    plan.extend(['', '## Open gaps', *('- ' + gap for gap in gaps)])
    guide = ['# ' + title, '**For:** ' + audience, '**Time:** ' + duration, line(outline['overview']), *body,
             '## Check your understanding', '\n'.join(practice), '## Answer key', '\n'.join(answers), '## Sources', '\n'.join(references)]
    return '\n'.join(plan).strip() + '\n', '\n\n'.join(guide) + '\n'


def assemble(root, found, record, step):
    import tempfile
    from pathlib import Path
    import workspace
    from runner import pipeline, worker_tools
    level = workspace.split(step.artifact)[1]
    session = found.session
    if (pipeline._text(root, session, step.artifact) is not None or len(session['levels']) > 1
            or record.get('pending_note') or found.own):
        return False
    bundle = workspace.research_record(root)
    if not bundle or bundle.get('schema') != 2:
        return False
    outline = record['outline_first']['outline']
    edits = {}
    if record.get('lesson_edits'):
        progress = record['research_execution'].get('progress') or {}
        from runner import outline_first
        lessons = outline_first.lesson_index(record)
        rows = previews(record, complete=True)
        for stream in progress.get('streams', []):
            row = rows.get(stream['id'])
            if row and row['saved']:
                edits[lessons[stream['id']]['id']] = dict(original=stream['evidence']['lesson'], words=row['words'])
    pair = build(session, outline, bundle, pipeline.answers(root), level, edits)
    if not pair:
        return False
    blueprint, guide = pair
    issues, checks, warnings, text = worker_tools.check_blueprint(blueprint,
        {'level': level, 'findings': session.get('findings'), 'lessons': outline['sections']})
    if issues:
        return False
    if step.stage == 'document':
        if pipeline._text(root, session, workspace.qualify('blueprint', level)) != text:
            return False
        issues, checks, warnings, text = worker_tools.check_document(guide, {'blueprint': text})
        if issues:
            return False
        if record.get('lesson_edits'):
            warnings.append('Review author changes against the guide. Independent checks cover the original lessons only.')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'material.md'
        path.write_text(text, encoding='utf-8')
        draft = dict(path=path, text=text, checks=checks, warnings=warnings)
        pipeline.keep_draft(root, step, {'artifacts': {step.stage: draft}, 'review': None}, None, found)
    return True


def previews(record, *, complete=False):
    """Offer edits against one accepted packet, without changing any evidence."""
    from runner import outline_first
    from studio_core import review_policy
    progress = (record.get('research_execution') or {}).get('progress') or {}
    if not fast(record) or (progress.get('phase') not in ('investigate', 'synthesize', 'review')
                            and not (complete and progress.get('phase') == 'complete')):
        return {}
    lessons = outline_first.lesson_index(record)
    result = {}
    for area in progress.get('streams', []):
        stream = area['id']
        evidence = area.get('evidence') or {}
        original = evidence.get('lesson')
        if stream not in lessons or area.get('status') != 'kept' or not original:
            continue
        ident = lessons[stream]['id']
        basis = review_policy.fingerprint([record['training_plan']['approved']['signature'], evidence])
        edit = record.get('lesson_edits', {}).get(ident, {})
        saved = edit.get('basis') == basis
        words = edit['words'] if saved else original
        result[stream] = dict(basis=basis, expected=review_policy.fingerprint([basis, words]),
                              words=words, saved=saved)
    return result


def save(engine, path, stream, expected, words):
    from runner import outline_first
    from studio_core import research_lessons
    import workspace
    with engine.files:
        root, record = engine._on_desk(path)
        current = previews(record).get(stream)
        if not current or expected != current['expected'] or record.get('problem'):
            raise workspace.WorkspaceError('The lesson changed or checking finished. Copy your changes to the current guide.')
        try:
            research_lessons.validate(words, policy(record)['depth'], [True])
        except ValueError as error:
            raise workspace.WorkspaceError(str(error)) from None
        if any(re.search(r'\[(?:R:|\d+\])', word) for word in words.values()):
            raise workspace.WorkspaceError('Leave citation numbers to the guide.')
        ident = outline_first.lesson_index(record)[stream]['id']
        record.setdefault('lesson_edits', {})[ident] = dict(basis=current['basis'], words=words)
        engine._store(root, record)
        engine._commit(root, 'save author changes to a lesson in progress')
        return previews(record)[stream]
