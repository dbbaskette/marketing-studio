"""Disposable real-page fixture. All authors, research, slides and settings are synthetic."""
import contextlib
import json
import signal
import sys
import threading
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_runner_deck import PageCase
from runner import page
import desk

def main():
    if '--settings' in sys.argv:
        from test_settings_change import SettingsCase
        case = SettingsCase()
    else:
        case = PageCase()
    server = None
    try:
        with contextlib.redirect_stdout(sys.stderr):
            case.setUp()
            catalog = mock.patch('studio_core.model_catalog.Catalog.get', return_value={'agent':'codex','models':[],'problem':None})
            catalog.start(); case.addCleanup(catalog.stop)
            from studio_core import preferences, studios_config
            studios_config.update({'local': {'root': str(case.space.root)}})
            preferences.finish(studios_config, lambda _: None)
            # --desk: straight to the desk, with no teaching plan to check first.
            case.engine.plan_first = '--desk' not in sys.argv
            workspace_mode = '--workspace' in sys.argv
            case.engine.content_first = workspace_mode
            if '--new' in sys.argv:
                from runner import agents, outline_first
                case.engine.outline_first = case.engine.parallel_research = True
                pin = {'schema': 1, 'protocol': 'harness-collection-v1', 'workers': 3,
                       'capability': {'protocol': 'harness-collection-v1'}}
                execution = mock.patch('runner.engine.research_parallel.execution', return_value=pin)
                execution.start()
                case.addCleanup(execution.stop)

                def scanner(tools, job):
                    case.assertFalse(tools.job['fetch'])
                    outline = outline_first.seed('Synthetic subject')
                    case.assertTrue(tools.submit_artifact('scan', json.dumps(outline))[0])
                    return agents.Outcome(True, cost=0, seconds=1)

                case.workers.then('scan', scanner)
            if '--library' in sys.argv:
                # One synthetic document in the disposable Document Library, to pin.
                from studio_core import document_library
                from runner import documents as real_documents
                case.engine.documents = real_documents
                document_library.opened(create=True).add_upload(
                    'capacity-notes.md', b'# Capacity notes\n\nCapacity holds only when more '
                    b'than one instance is running.\n')
            if workspace_mode:
                from test_runner_deck import MAJOR
                case.workers.found = [[MAJOR]]
            if '--stopped-deck' in sys.argv:
                # A deck that stops at its sections, to see the ways on from a stop.
                from runner_support import fails
                case.engine.content_first = True
                case.workers.then('section', *[fails()] * 12)
            # --conversation: a training a conversation keeps outside the workspace, at its
            # blueprint, as stored (GitHub issue #547): its saved record, to bring in.
            # --unreadable-conversation: one whose record cannot be read: a read-only record.
            # --kept-conversation: the same blueprint kept inside the workspace's repository,
            # which Bring in refuses: a read-only record saying why, with a new training.
            import saved_fixtures
            stored = ('conversation-unreadable-session' if '--unreadable-conversation'
                      in sys.argv else 'conversation-blueprint-gate'
                      if '--conversation' in sys.argv or '--kept-conversation' in sys.argv
                      else None)
            if '--kept-conversation' in sys.argv:
                root = saved_fixtures.place(stored, case.space.repo / 'notes' / 'kept-here')
            else:
                root = None
            root = root or saved_fixtures.conversation(case, stored) if stored else case.begin(flow='desk', slide_text_review=False) if '--stopped-deck' in sys.argv else case.supplied(**({'materials': ['document', 'brief', 'scenario'], 'yoodli': True} if '--practice' in sys.argv else {})) if '--settings' in sys.argv else case.space.root if '--new' in sys.argv else case.begin(flow='desk', **({} if workspace_mode else {'deck_target': None, 'brand': None}),
                **({'levels':['101','201']} if '--two-levels' in sys.argv else {}),
                **({'yoodli': True} if '--yoodli' in sys.argv else {}))
        server = desk.Desk(page=lambda port: page.RunnerPage(port, case.engine))
        server.start()
        print(json.dumps({'url': server.url, 'path': str(root)}), flush=True)
        done = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: done.set())
        signal.signal(signal.SIGINT, lambda *_: done.set())
        done.wait()
    finally:
        if server: server.stop()
        case.doCleanups()

if __name__ == '__main__': main()
