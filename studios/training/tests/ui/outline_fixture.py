"""Native outline review with a disposable workspace and scripted authors only."""
import contextlib
import json
from pathlib import Path
import signal
import sys
import threading
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_outline_integration import OutlineIntegrationTests
from runner import agents, page
import desk


def main():
    if '--preview' in sys.argv:
        from test_section_research import SectionResearchTests
        case = SectionResearchTests()
    else:
        case = OutlineIntegrationTests()
    web = None
    try:
        with contextlib.redirect_stdout(sys.stderr):
            case.setUp()
            patcher=mock.patch('studio_core.model_catalog.Catalog.get',return_value={'agent':'codex','models':[],'problem':None})
            patcher.start();case.addCleanup(patcher.stop)
            from studio_core import preferences,studios_config
            studios_config.update({'local':{'root':str(case.space.root)}})
            preferences.finish(studios_config,lambda _:None)
            case.engine.content_first = True
            if '--timeout' in sys.argv:
                case.workers.queued['scan']=[lambda tools,job:agents.Outcome(False,'timeout','Synthetic scan time cap',seconds=180,cost=0.03)]
            if '--preview' in sys.argv:
                case.fail_one = True
                root = case.start(guide_first=True, materials=['document'])
                plan = case.view(root)['training_plan']
                from runner import training_plan
                training_plan.decide(case.engine, root, plan['expected'], 'approve', outline=plan['outline'])
            elif '--slides' in sys.argv:
                from runner_support import Slides, Brand, CHOSEN
                from runner import settings
                from dataclasses import replace
                case.slides, case.brand = Slides(), Brand()
                settings.save(replace(settings.load(), previews='drive'))
                root=case.guided(deck_target='pptx', brand=CHOSEN)
            elif '--adopt' in sys.argv:
                case.engine.outline_first=False
                with mock.patch.object(case.engine,'wake'):
                    root=case.begin_outline()
                case.engine.act(root,'stop')
            else:
                root=case.guided() if '--guide' in sys.argv else case.begin_outline(guide_first='--guided' in sys.argv, research_questions=['Which failure modes remain?'])
        web=desk.Desk(page=lambda port:page.RunnerPage(port,case.engine));web.start()
        print(json.dumps({'url':web.url,'path':str(root)}),flush=True)
        done=threading.Event()
        signal.signal(signal.SIGTERM,lambda *_:done.set());signal.signal(signal.SIGINT,lambda *_:done.set())
        done.wait()
    finally:
        if web:web.stop()
        case.doCleanups()


if __name__=='__main__':main()
