"""Validated story proposals: preserve requirements before any image work."""
from __future__ import annotations

from copy import deepcopy

from . import evidence, visuals
from .contracts import Invalid
from .validation import KINDS, records, require, text, validate_project


def needs_space(story):
    # Keep the single-page planning budget, but let sectioned stories reach the fit choices.
    words = [story['headline'], story['takeaway']]
    for block in story['blocks']:
        words.extend((block['title'], block['text']))
        words.extend(visuals.validate(block))
    return len(' '.join(words).split()) > 250


def verify(project: dict, proposals: list[dict]) -> list[dict]:
    stories = records(proposals, 'Stories')
    require(1 <= len(stories) <= (1 if project['brief']['direction'] == 'direct' else 3),
            'Directed work needs one faithful story; other modes offer one to three useful alternatives.')
    requirements = {item['id'] for item in project['brief']['must_show']}
    facts = {fact['id']: fact for fact in project['facts']}
    signatures = set()
    for story in stories.values():
        require(all(text(story.get(k)) for k in ('headline', 'takeaway', 'rationale')),
                'Explain the story, takeaway and choice of visual form.')
        blocks = records(story.get('blocks'), 'Story blocks')
        require(1 <= len(blocks) <= 5, 'Use one to five primary blocks; prioritize required material before building.')
        require(isinstance(story.get('qualifications'), list) and all(text(q) for q in story['qualifications']),
                'Record source qualifications, including unresolved factual gaps.')
        covered, visual_signature, words = set(), [], [story['headline'], story['takeaway']]
        for block in blocks.values():
            require(text(block.get('title')) and text(block.get('text')), 'Give every story block a title and content.')
            require(block.get('kind') in KINDS, 'Choose a supported visual explanation.')
            require(isinstance(block.get('fact_ids'), list) and bool(block['fact_ids'])
                    and all(isinstance(key, str) and key in facts for key in block['fact_ids']), 'Each story block needs captured evidence.')
            require(isinstance(block.get('required_ids'), list) and all(isinstance(key, str) and key in requirements for key in block['required_ids']),
                    'Map required content to existing requirement IDs.')
            require(type(block.get('illustration')) is bool and text(block.get('illustration_role'), empty=True),
                    'Say whether artwork helps and describe its explanatory role.')
            if block['illustration']:
                require(bool(block['illustration_role'].strip()), 'Describe what the illustration should explain.')
            used = [facts[key] for key in block['fact_ids']]
            if evidence.quantitative(block, used):
                evidence.comparable(used)
                require(block['kind'] == 'numbers' or all(f['value'] >= 0 for f in used),
                        'Signed measurements need number callouts rather than proportional bars or parts.')
            if block['kind'] == 'timeline':
                require(all(text(facts[key].get('period')) for key in block['fact_ids']),
                        'A timeline needs supplied dates or periods, not invented chronology.')
            covered.update(block['required_ids'])
            words.extend((block['title'], block['text']))
            words.extend(visuals.validate(block))
            visual_signature.append((block['kind'], tuple(block['fact_ids']), block['text']))
        omissions = story.get('omissions', [])
        require(isinstance(omissions, list) and all(isinstance(key, str) for key in omissions), 'List omitted requirement IDs explicitly.')
        require(set(omissions) == requirements - covered, 'List every omitted required idea before building.')
        if project['brief']['direction'] == 'hybrid':
            require(not omissions, 'Hybrid suggestions must retain the required ideas; ask the user to prioritize first.')
        combined = '\n'.join(words)
        require(all(exact in combined for exact in project['brief']['locked_words']),
                'Preserve every locked phrase exactly in the proposed story.')
        require(not any(excluded.casefold() in combined.casefold() for excluded in project['brief']['exclusions']),
                'The story contains content the brief excludes.')
        require(len(combined.split()) <= 250 * len(blocks),
                'Shorten the story or split the content into smaller sections before building.')
        signature = tuple(visual_signature)
        require(signature not in signatures, 'Offer a different explanation or structure, not a palette-only alternative.')
        signatures.add(signature)
    candidate = deepcopy(project)
    candidate.update(stories=proposals, selected_story=None, scene=None, image_briefs=[],
                     attempts=[], checks=[], approval=None)
    validate_project(candidate)
    return deepcopy(proposals)


def usable_proposals(project: dict, proposals: list[dict], *, rejected=None) -> list[dict]:
    """Keep useful generated alternatives when another fails native validation.

    Manual authoring remains strict. Every accepted proposal passes the complete
    checks, including requirements and uniqueness, without another assistant call.
    """
    records(proposals, 'Stories')
    require(1 <= len(proposals) <= (1 if project['brief']['direction'] == 'direct' else 3),
            'Directed work needs one faithful story; other modes offer one to three useful alternatives.')
    accepted, problems = [], []
    for proposal in proposals:
        try:
            proposal = generated_scope_notes(project, proposal)
            if rejected:
                for block in records(proposal.get('blocks'), 'Story blocks').values():
                    refs = block.get('fact_ids')
                    if isinstance(refs, list):
                        for key in refs:
                            if isinstance(key, str) and key in rejected:
                                raise Invalid(f'{str(block.get("title") or "Story")[:100]} — {rejected[key]}')
            verified = verify(project, accepted + [proposal])
        except Invalid as failure:
            problems.append(str(failure))
        else:
            accepted = verified
    require(bool(accepted), problems[0] if problems else 'No usable story was proposed.')
    return accepted


def generated_scope_notes(project, proposal):
    """Optional source exclusions are notes, never missing must-show requirements."""
    result = deepcopy(proposal)
    omissions = result.get('omissions', [])
    require(isinstance(omissions, list) and all(text(key) for key in omissions),
            'List omitted requirement IDs explicitly.')
    requirements = {item['id'] for item in project['brief']['must_show']}
    notes = list(dict.fromkeys(key for key in omissions if key not in requirements))
    if notes:
        qualifications = result.get('qualifications')
        require(isinstance(qualifications, list) and all(text(note) for note in qualifications),
                'Record source qualifications, including unresolved factual gaps.')
        result['qualifications'] = list(dict.fromkeys([*qualifications,
            *('Not included in this story: ' + note.replace('_', ' ').replace('-', ' ') for note in notes)]))
        result['omissions'] = [key for key in omissions if key in requirements]
    return result


def adopt(store, ident: str, proposals: list[dict], *, expected_revision: int, remade=True) -> dict:
    """Adopt a whole new set of stories. As the native stories action it makes the stories
    again (stale.py (b)); the conversation's desk operation passes remade=False."""
    with store.locked():
        project = store.read(ident)
        store.expect(project, expected_revision)
        return store.change_locked(project, {'stories': verify(project, proposals)},
                                   remade=('stories',) if remade else ())


def edit_copy(store, ident, story_id, copy, *, expected_revision):
    """Only the selected story's words may change before composition."""
    with store.locked():
        project = store.read(ident)
        store.expect(project, expected_revision)
        require(project['scene'] is None and story_id and project['selected_story'] == story_id,
                'Choose a story before editing its copy. On a built page, use the page editor.')
        proposals = deepcopy(project['stories'])
        story = next(one for one in proposals if one['id'] == story_id)
        require(isinstance(copy, dict) and set(copy) == {'headline', 'takeaway', 'blocks'}
                and isinstance(copy['blocks'], dict)
                and set(copy['blocks']) == {b['id'] for b in story['blocks']},
                'Keep every block of the selected story.')
        for key in ('headline', 'takeaway'):
            story[key] = copy[key]
        for block in story['blocks']:
            changes = copy['blocks'][block['id']]
            require(isinstance(changes, dict) and set(changes) == {'title', 'text'},
                    'Edit only the title and wording of each block.')
            block.update(changes)
        return store.change_locked(project, {'stories': verify(project, proposals), 'selected_story': story_id})


def select(store, ident: str, story_id: str, *, expected_revision: int) -> dict:
    with store.locked():
        project = store.read(ident)
        store.expect(project, expected_revision)
        story = next((s for s in project['stories'] if s['id'] == story_id), None)
        require(story is not None, 'Choose an existing proposed story.')
        require(not story.get('omissions'), 'Resolve required omissions or explicitly change the brief before building.')
        return store.change_locked(project, {'selected_story': story_id})
