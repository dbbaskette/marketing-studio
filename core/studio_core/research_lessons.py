"""A collection investigator can also draft one lesson. Only Harness Research
accepts evidence. Prose follows that exact packet through independent review."""
import json
import re

from studio_core import research_contract as rc, research_sections as sections

FIELDS = ('explanation', 'example', 'exercise', 'answer')
LIMITS = {'essential': (4, 1, 300), 'standard': (6, 2, 500)}
GUIDANCE = """You are the instructor and researcher for just ONE assigned lesson.
Use the approved outcome, level, minutes, exercise and exclusions. Prefer a maintained
tutorial and primary documentation. Reuse suggested pages where applicable after
capturing them. Stop when the example and explanation have support. No literature
survey or additional sections. A comparison, installation or operational procedure
needs applicability and version boundaries. Use the requested language or US English.
Return schema 2 with sources, facts, gaps and lesson. Each fact has only id, statement,
author (your worker ID), citations (source, exact quote and optional locator). Keep
conflicts or missing evidence in gaps. Do not guess. If there are no supported facts
return lesson: null, facts: [] and explain the gap.
lesson is an object of four short strings: explanation, example, exercise, answer.
Write directly to the learner. Use plain paragraphs, concise lists, Markdown tables
or fenced code where useful. No headings, citation numbers or metadata. Teach one idea,
show a realistic example with an observable result and address a common mistake if useful.
Give a different short exercise and a reasoned answer with a success criterion. Keep
the same example context across lessons. Label simulations. Support every technical
statement with the facts you return. All four parts use this lesson's evidence only.
Do not write a separate report, brief or teaching plan. """


def instruction(task, area):
    depth = task['lesson_mode']
    facts, sources, words = LIMITS[depth]
    ident = area['questions'][0]['id']
    lesson = next(row for row in task['teaching_outline']['sections'] if row['id'] == ident)
    return (GUIDANCE + task['teaching_method'] +
            f' Use at most {facts} facts, {sources} cited source(s) and {words} words of lesson text. '
            'Leave out unsupported detail. Give gaps as an array of strings. '
            + rc.CAPTURED + ' ' + rc.SOURCE_IDS + ' ' + rc.OUTLINED, lesson)


def validate(lesson, depth, facts, gaps=()):
    max_facts, _, words = LIMITS[depth]
    if len(facts) > max_facts:
        raise ValueError(f'Use up to {max_facts} essential facts for this lesson.')
    if not facts and lesson is None and gaps:
        return
    if not facts or not isinstance(lesson, dict) or set(lesson) != set(FIELDS):
        raise ValueError('Include cited facts and lesson with explanation, example, exercise and answer. '
                         'With no facts, use lesson: null and give a specific gap.')
    for key in FIELDS:
        text = lesson[key]
        if (not isinstance(text, str) or not text.strip() or len(text) > 4000
                or re.search(r'(?m)^\s*#|<!--|\x00', text)):
            raise ValueError(f'Give {key} as learner text without headings or comments (1–4000 characters).')
    if sum(len(text.split()) for text in lesson.values()) > words:
        raise ValueError(f'Keep the entire lesson within {words} words.')


def handback(value, depth):
    lesson = value.pop('lesson', None)
    sources, facts = value.get('sources'), value.get('facts')
    if not isinstance(sources, list) or not isinstance(facts, list):
        raise ValueError('Return sources and facts as arrays.')
    if len(sources) > LIMITS[depth][1]:
        raise ValueError(f'Use at most {LIMITS[depth][1]} cited sources for this lesson.')
    validate(lesson, depth, facts, value.get('gaps'))
    return lesson


def location(worker):
    if not re.fullmatch(r'investigator-[0-9a-f]{24}', worker):
        raise ValueError('Unknown lesson author.')
    return '.harness-research/lesson-' + worker + '.json'


def store(case, packet, lesson):
    # Write first. An orphan can never be picked up without an accepted packet.
    payload = {'lesson': lesson, 'facts': packet['facts'], 'area': packet['workstream']}
    rc.write(case, location(packet['investigator']), json.dumps({
        'lesson': lesson, 'digest': sections.fingerprint(payload)}))


def load(case, packet):
    path = rc.inside(case, location(packet['investigator']))
    saved = json.loads(path.read_bytes())
    if not isinstance(saved, dict) or 'lesson' not in saved or 'digest' not in saved:
        raise ValueError('The saved lesson is incomplete.')
    payload = {'lesson': saved['lesson'], 'facts': packet['facts'], 'area': packet['workstream']}
    if saved['digest'] != sections.fingerprint(payload):
        raise ValueError('This lesson changed outside the workspace. Retry the affected lesson.')
    return saved['lesson']


def assemble(case, task, registry, base):
    """Namespace local citations with the helper's actual mappings, in approved order."""
    from studio_core import research_session as session
    plans = {row['id']: row for row in task['teaching_outline']['sections']}
    packets = {row['workstream']: row for row in registry['packets']}
    mappings = {row['workstream']: row['facts'] for row in registry['mappings']}
    findings, lessons = [], []
    for area in session.section_streams(task):
        stream = area['id']
        ident = area['questions'][0]['id']
        title = plans[ident]['title']
        packet = json.loads(rc.inside(case, packets[stream]['file']).read_bytes())
        lesson = load(case, packet)
        facts = packet['facts']
        validate(lesson, task['lesson_mode'], facts, packet['gaps'])
        if lesson:
            refs = [mappings[stream][f['id']] for f in facts]
            summary = {'text': lesson['explanation'], 'kind': 'summary', 'refs': refs}
            findings.append({'id': ident, 'title': title, 'summary': summary, 'support': refs,
                'counter': [], 'conditions': [], 'implications': [],
                'gaps': [{'text': g, 'kind': 'gap', 'refs': []} for g in packet['gaps']]})
            blocks = [{'text': lesson[key], 'kind': 'summary' if index == 0 else 'inference',
                       'refs': [ident]} for index, key in enumerate(FIELDS)]
        else:
            blocks = [{'text': g, 'kind': 'gap', 'refs': []} for g in packet['gaps']]
        lessons.append({'id': ident, 'title': title, 'blocks': blocks})
    result = {**base, 'findings': findings, 'sections': lessons}
    return result, 'lesson-assembly-' + sections.fingerprint(result)[:24]
