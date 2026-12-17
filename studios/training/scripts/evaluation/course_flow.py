"""Measure runner overhead and invocation counts with synthetic, offline authors.

Run with STUDIO_TEST_RESEARCH_RUNTIME set to a disposable Harness Research source.
Topics test routing only. No content, credentials, real workspace or provider is used.
"""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))
from test_outline_integration import OutlineIntegrationTests, RUNTIME, training_plan
from runner_support import BLUEPRINT

TOPICS = ('Postgres basics', 'Continuous Security', 'SLSA Level 3',
          'Tanzu Postgres vs self-supported PostgreSQL')


def measure(topic, depth):
    case = OutlineIntegrationTests()
    try:
        case.setUp()
        case.engine.section_synthesis = case.engine.content_first = True
        # Give the legacy authors the same three approved titles, objectives and citations.
        def blueprint(tools, job):
            scope = json.loads(case.read_all(tools, 'approved-teaching-outline'))
            lines = [BLUEPRINT.split('## Objectives')[0], '## Objectives']
            for n, row in enumerate(scope['sections'], 1):
                lines.append(f"### O{n} — {row['objectives'][0]} [apply]")
            for n, row in enumerate(scope['sections'], 1):
                lines.extend([f"## M{n} — {row['title']} (10 min)", f"Objectives: O{n}",
                              f"- K{n}.1: More than one instance keeps capacity. [R:{row['id']}]",
                              'Example: Two instances.'])
            lines.append('## Assessment plan')
            lines.extend(f'- O{n}: Check: Count instances. | Observe: State the count.' for n in range(1,4))
            case.material(tools, 'blueprint', '\n'.join(lines))

        def document(tools, job):
            case.material(tools, 'document', '# Synthetic guide\n\n<!-- covers: O1 O2 O3 K1.1 K2.1 K3.1 -->\n\n' +
                          'More than one instance keeps capacity.')

        case.workers.queued.update(blueprint=[blueprint], document=[document])
        started = time.monotonic()
        root = case.begin_outline(guide_first=True, topic=topic, time_limit='30 minutes',
                                  **({'research_depth': depth} if depth else {}))
        plan = case.view(root)['training_plan']
        outline = time.monotonic()
        after = training_plan.decide(case.engine, root, plan['expected'], 'approve', outline=plan['outline'])
        case.assertFalse(after['problem'], after['problem'])
        case.assertTrue((root/'document.md').is_file())
        jobs = case.workers.jobs
        progress = after['research_progress']
        return dict(topic=topic, depth=plan['course'].get('depth', 'previous'), jobs=len(jobs),
                    outline_ms=round(1000*(outline-started)), guide_ms=round(1000*(time.monotonic()-started)),
                    first_lesson_seconds=progress.get('first_lesson_seconds'),
                    job_prompt_chars=sum(len(job.task)+len(job.guidance) for _,job,_ in jobs),
                    phases=case.phases)
    finally:
        case.doCleanups()


if __name__ == '__main__':
    if not RUNTIME:
        raise SystemExit('Prepare STUDIO_TEST_RESEARCH_RUNTIME first.')
    for topic in TOPICS:
        for depth in (None, 'auto'):
            print(json.dumps(measure(topic, depth)), flush=True)
