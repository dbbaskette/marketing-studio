"""Policy and evidence invariants for the short course path."""
from runner_support import FORM, StudioCase
from runner import course, pipeline
from studio_core import research_lessons
from workspace import WorkspaceError


class CourseTests(StudioCase):
    def test_topic_defaults_and_overrides(self):
        form = {**FORM, 'research_depth': 'auto', 'levels': ['101']}
        for topic, depth, method in (
                ('Postgres basics','essential','introduction'),
                ('Continuous Security','essential','introduction'),
                ('SLSA Level 3','standard','requirements'),
                ('Install Postgres','standard','procedure'),
                ('Tanzu Postgres vs self-supported PostgreSQL','deep','comparison')):
            with self.subTest(topic=topic):
                p = course.plan(dict(form, topic=topic))
                self.assertEqual((p['depth'], p['method']), (depth, method))
                self.assertEqual(course.plan(dict(form, topic=topic, research_depth='standard'))['depth'], 'standard')
        self.assertEqual(course.plan(dict(form, levels=['101','201']))['depth'], 'deep')
        with self.assertRaises(WorkspaceError):
            pipeline.check_form(dict(form, guide_first=True, research_depth='bogus', materials=['document']))

    def test_suggestions_have_no_local_paths_credentials_or_query_strings(self):
        safe = 'https://example.org/start'
        urls = ['file:///private/notes','https://example.org/?key=foo','https://me@example.org/',
                'https://example.org/#private','javascript:alert(1)',safe]
        self.assertEqual(course.suggestions([dict(url=url) for url in urls]),
                         [{'url':safe, 'title':'example.org'}])

    def test_handback_and_packet_integrity(self):
        lesson = {key:'Synthetic text' for key in research_lessons.FIELDS}
        value = dict(lesson=lesson, facts=[{'id':'a'}], sources=[{}], gaps=[])
        for broken in (dict(value, sources=[{},{}]), dict(value, facts=[{}]*5),
                       dict(value, lesson=dict(lesson, answer=' ')),
                       dict(value, lesson=dict(lesson, example='## Impostor')),
                       dict(value, lesson=dict(lesson, answer='x ' * 301))):
            with self.assertRaises(ValueError):
                research_lessons.handback(broken, 'essential')
        self.assertIsNone(research_lessons.handback(dict(lesson=None, facts=[], sources=[], gaps=['Unavailable']), 'essential'))
        self.assertEqual(research_lessons.handback(value, 'essential'), lesson)
        self.assertNotIn('lesson', value)
        packet = dict(investigator='investigator-' + '1'*24, facts=value['facts'], workstream='one')
        research_lessons.store(self.base, packet, lesson)
        self.assertEqual(research_lessons.load(self.base, packet), lesson)
        with self.assertRaises(ValueError):
            research_lessons.load(self.base, dict(packet, workstream='two'))
