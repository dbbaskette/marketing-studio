"""Bounded provisional scope shared by the two desk studios; never accepted evidence."""
import hashlib
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

SCHEMA = 1
SECONDS, INPUT_CHARS = 270, 48_000


def budget(value=None):
    value = {} if value is None else value
    # Scans saved before spending limits were removed carry `dollars`; it is ignored.
    if not isinstance(value, dict) or set(value) - {'seconds', 'dollars', 'input_chars'}:
        raise ValueError('Use seconds and input_chars for the scan budget.')
    result = {}
    for key, default in (('seconds', SECONDS), ('input_chars', INPUT_CHARS)):
        number = value.get(key, default)
        if type(number) not in (int, float) or not math.isfinite(number) or number <= 0:
            raise ValueError('Scan budgets need finite positive numbers.')
        if type(number) is not int:
            raise ValueError('Scan seconds and input characters need whole numbers.')
        result[key] = min(default, number)
    return result


@lru_cache(maxsize=256)
def _digest(path, identity):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def digest(path):
    if not path.exists():
        return None
    stat = path.stat()
    return _digest(str(path), (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))


def sample(offered, limit=INPUT_CHARS, *, plan_chars=0):
    """Split the bounded excerpt budget fairly. A designated plan is first.

    IDs are local to the scan. Only the host maps them back to the supplied files.
    Coverage records what was offered, independently of what the worker claims.
    """
    remaining = max(0, min(limit, INPUT_CHARS))
    inputs = offered[:40]
    texts = [str(source.get('text') or '').strip() for source in inputs]
    sizes = [0] * len(inputs)
    order = sorted(range(len(inputs)), key=lambda i: len(texts[i]))
    if plan_chars and inputs:
        sizes[0] = min(plan_chars, len(texts[0]), remaining)
        remaining -= sizes[0]
        order.remove(0)
    # Settle short documents first so unused shares go to longer ones.
    for left, index in enumerate(order, 1):
        share, extra = divmod(remaining, len(order) + 1 - left)
        sizes[index] = min(len(texts[index]), 12_000, share + bool(extra))
        remaining -= sizes[index]

    titles = [str(source.get('title') or source.get('file') or '').strip()[:300] or 'Source'
              for source in offered]
    counts = Counter(titles)
    pieces, coverage = [], []
    for index, title in enumerate(titles):
        key = f'S{index + 1}'
        name = (f'[{key}] ' + title)[:300] if counts[title] > 1 else title
        state = 'Skipped (40-source limit)'
        if index < len(inputs):
            full, size = texts[index], sizes[index]
            snippet = full[:size]
            if size >= 400 and size < len(full) and not (plan_chars and index == 0):
                # Keep the opening and sample the interior and end, marking omissions.
                part = (size - 6) // 4
                middle = max(size - 6 - 2 * part, (len(full) - part) // 2)
                snippet = '\n…\n'.join((full[:size - 6 - 2 * part],
                                      full[middle:middle + part], full[-part:]))
            pieces.append({'id': key, 'source': name, 'excerpt': snippet, 'partial': size < len(full)})
            state = ('Empty' if not full else 'Skipped (scan limit)' if not size else
                     'Excerpt only' if size < len(full) else 'Full text')
        coverage.append({'source': name, 'status': state})
    return pieces, coverage


def excerpts(offered, limit=INPUT_CHARS):
    """Keep the names and snippets contract for callers without a coverage view."""
    pieces, _ = sample(offered, limit)
    return [piece['source'] for piece in pieces], [
        {k: piece[k] for k in ('source', 'excerpt', 'partial')} for piece in pieces]


def research_scope(about, sections, field):
    """Bound helper metadata; complete approved scope is a separate host-task field."""
    intro = about.encode('utf-16-le', 'surrogatepass')[:2000].decode('utf-16-le', 'ignore')
    titles = '; '.join(section['title'] for section in sections)
    return intro + '\nApproved sections: ' + titles + '\nUse ' + field + ' for the complete approved scope.'


def text(value, name, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f'{name} needs text of {limit} characters or fewer.')
    return value.strip()


def lines(value, name, most, limit, least=0):
    if not isinstance(value, list) or not least <= len(value) <= most:
        raise ValueError(f'{name} needs {least} to {most} entries.')
    return [text(item, name, limit) for item in value]


def checked(value, minimum=1):
    if not isinstance(value, dict) or set(value) != {'schema', 'overview', 'key_terms', 'coverage', 'gaps', 'sections', 'personal_questions'} or type(value['schema']) is not int or value['schema'] != SCHEMA:
        raise ValueError('Use the complete provisional outline format, schema 1.')
    found = {'schema': SCHEMA, 'overview': text(value['overview'], 'Overview', 2000),
             'key_terms': lines(value['key_terms'], 'Key terms', 20, 120),
             'gaps': lines(value['gaps'], 'Gaps', 20, 600),
             'personal_questions': lines(value['personal_questions'], 'Your questions', 8, 300)}
    coverage = value['coverage']
    if not isinstance(coverage, list) or len(coverage) > 1000:
        raise ValueError('Describe at most 1,000 source coverage entries.')
    found['coverage'] = []
    for item in coverage:
        if not isinstance(item, dict) or set(item) != {'source', 'covers'}:
            raise ValueError('Each coverage entry names source and covers.')
        found['coverage'].append({'source': text(item['source'], 'Source', 300),
                                  'covers': text(item['covers'], 'Coverage', 800)})
    sections = value['sections']
    if not isinstance(sections, list) or not minimum <= len(sections) <= 8:
        raise ValueError(f'Keep {minimum} to 8 sections in the outline.')
    found['sections'], seen = [], set()
    for item in sections:
        if not isinstance(item, dict) or set(item) != {'id', 'title', 'objectives', 'questions'}:
            raise ValueError('Each section needs id, title, objectives and questions.')
        ident = item['id']
        if not isinstance(ident, str) or not re.fullmatch(r'section-[a-z0-9][a-z0-9-]{0,60}', ident) or ident in seen:
            raise ValueError('Give each section its own section- ID.')
        seen.add(ident)
        found['sections'].append({'id': ident, 'title': text(item['title'], 'Section title', 160),
            'objectives': lines(item['objectives'], 'Learning objectives', 6, 500, 1),
            'questions': lines(item['questions'], 'Research questions', 3, 400, 1)})
    return found
