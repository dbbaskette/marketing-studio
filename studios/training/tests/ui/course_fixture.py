"""Isolated, interactive course with the pinned helper and scripted lesson writers."""
import contextlib
import json
import signal
import sys
import threading
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_outline_integration import OutlineIntegrationTests, RUNTIME
from runner import agents, outline_first, page
from runner_support import URL
from studio_core import preferences, studios_config
import desk


class Fixture(OutlineIntegrationTests):
    BACKGROUND = True

    def scanner(self, tools, job):
        self.assertTrue(tools.save_source(URL)[0])
        value = outline_first.seed('Rolling restarts')
        value.update(overview='Predict what stays available when one instance stops.', gaps=[])
        for section, title, goal, exercise in zip(value['sections'],
                ('Count available instances', 'Predict the next restart'),
                ('Count the instances still serving.', 'Explain how a second restart affects capacity.'),
                ('Draw a before and after diagram.', 'Change the starting count and predict the result.')):
            section.update(title=title, objectives=[goal], minutes=15, exercise=exercise,
                           exclude='Advanced deployment strategies.')
        accepted = tools.submit_artifact('scan', json.dumps(value))
        self.assertTrue(accepted[0], accepted)
        return agents.Outcome(True, seconds=1)

    def _researcher(self, tools, job):
        if 'review_template' in json.loads(self.read_all(tools, 'research-task')):
            if not self.release.wait(45):
                raise TimeoutError('Browser did not release the reviewer.')
        return super()._researcher(tools, job)


def main():
    if not RUNTIME:
        raise RuntimeError('Set STUDIO_TEST_RESEARCH_RUNTIME for the course fixture.')
    case = Fixture()
    case.release = threading.Event()
    server = None
    try:
        with contextlib.redirect_stdout(sys.stderr):
            case.setUp()
            patch = mock.patch('studio_core.model_catalog.Catalog.get',
                               return_value={'agent': 'codex', 'models': [], 'problem': None})
            patch.start()
            case.addCleanup(patch.stop)
            studios_config.update({'local': {'root': str(case.space.root)}})
            preferences.finish(studios_config, lambda _: None)
            case.engine.section_synthesis = case.engine.content_first = True
        server = desk.Desk(page=lambda port: page.RunnerPage(port, case.engine))
        server.start()
        signal.signal(signal.SIGUSR1, lambda *_: case.release.set())
        done = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: done.set())
        print(json.dumps({'url': server.url}), flush=True)
        done.wait()
    finally:
        case.release.set()
        if server:
            server.stop()
        case.doCleanups()


if __name__ == '__main__':
    main()
