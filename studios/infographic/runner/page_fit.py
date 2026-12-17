"""Local, revision-bound alternatives for a crowded infographic. Never rewrite the source story."""
from copy import deepcopy
from itertools import combinations

from . import evidence, stories, technical, visual_scene
from .contracts import Invalid, PRESETS, digest, require_current
from .validation import require, validate_project


class SectionTooLong(Invalid):
    """Splitting cannot fit even a single section on its own page."""


def selected(project):
    if not project['scene'] or set(project.get('stale', {})) - {'page', 'artwork'}:
        require_current(project, 'Fitting the story')
    story = next((s for s in project['stories'] if s['id'] == project['selected_story']), None)
    require(story and not story.get('omissions') and project['brand'],
            'Choose a complete story and a brand before fitting the page.')
    return story


def _layout(project, story, *, compact=False, start=0):
    # Use the native evidence-linked layout. No new proposal, image or source request.
    return technical.plan({**project, 'stories': [story], 'selected_story': story['id']},
                          compact=compact, start=start)


def shorter(project):
    """Try spacing first. Show every omitted caption before committing a shorter layout."""
    original = selected(project)
    trial = deepcopy(original)
    removed = []
    # Shorten optional diagram captions longest first, preserving required phrases,
    # every label, block, qualification, relationship, fact reference and measurement.
    facts = {f['id']: f for f in project['facts']}
    captions = []
    for block in trial['blocks']:
        if block['required_ids'] or block['kind'] == 'timeline' or evidence.quantitative(
                block, [facts[key] for key in block['fact_ids']]):
            continue
        for node in (block.get('visual') or {}).get('nodes', []):
            caption = node.get('caption')
            if caption and not evidence.NUMBERS.search(caption) and not any(
                    word in caption for word in project['brief']['locked_words']):
                captions.append((block, node))
    captions.sort(key=lambda pair: len(pair[1]['caption']), reverse=True)
    for pair in [None, *captions]:
        if pair:
            block, node = pair
            removed.append({'section': block['title'], 'label': node['label'], 'caption': node['caption']})
            node['caption'] = ''
        try:
            stories.verify(project, [trial])
            result = _layout(project, trial, compact=True)
        except Invalid:
            continue
        if project['scene']:
            previous = project['scene'].get('omitted_captions', [])
            require(all(c in previous for c in removed),
                    'The new layout needs additional cuts. Edit the story before updating the page.')
        result.update(art_mode='shorten', omitted_captions=removed)
        return result
    raise Invalid('This story still needs more room. Edit the copy or choose a larger page size.')


def _pages(project):
    story = selected(project)
    blocks = story['blocks']
    require(2 <= len(blocks) <= 5, 'Add a second section or edit this one to fit the page.')
    # A story has at most five sections. Prefer fewer pages, then balanced groups.
    cache = {}
    for count in range(2, len(blocks) + 1):
        choices = [(0, *cuts, len(blocks)) for cuts in combinations(range(1, len(blocks)), count - 1)]
        for stops in sorted(choices, key=lambda s: sum((b - a)**2 for a, b in zip(s, s[1:]))):
            pages = []
            for start, end in zip(stops, stops[1:]):
                key = (start, end)
                if key not in cache:
                    part = {**story, 'blocks': blocks[start:end]}
                    cache[key] = None
                    for compact in (False, True):
                        try:
                            cache[key] = _layout(project, part, compact=compact, start=start)
                            break
                        except Invalid:
                            continue
                if not cache[key]:
                    break
                pages.append(cache[key])
            if len(pages) == count:
                return pages
    raise SectionTooLong('An individual section needs more room. Edit its text or choose a larger page size.')


def multiple(project):
    """Stack independently composed pages in one editable scene for review and approval."""
    pages = _pages(project)
    height = PRESETS[project['brief']['preset']]['height']
    elements, order = [], []
    for index, page in enumerate(pages):
        ids = {e['id']: visual_scene.element_id(f"p{index+1}_{e['id']}") for e in page['elements']}
        for element in page['elements']:
            placed = deepcopy(element)
            placed.update(id=ids[element['id']], local_id=element['id'], page=index+1)
            if 'endpoints' in placed:
                placed['endpoints'] = [ids[key] for key in placed['endpoints']]
                if 'verb_id' in placed:
                    placed['verb_id'] = ids[placed['verb_id']]
            placed['bounds'][1] += height * index
            for point in placed.get('points', []):
                point[1] += height * index
            elements.append(placed)
        order.extend(ids[key] for key in page['reading_order'])
    scene = {**pages[0], 'art_mode': 'multipage', 'page_count': len(pages),
             'height': height * len(pages), 'elements': elements, 'reading_order': order,
             'id': 'scene_' + digest([p['id'] for p in pages])[:20]}
    validate_project({**project, 'scene': scene, 'image_briefs': [], 'attempts': [], 'checks': [], 'approval': None})
    return scene
