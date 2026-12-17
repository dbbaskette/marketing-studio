"""Bounded saved metadata and direct-resume links do not launch or read content."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlsplit
import marketing_studio
from marketing_studio import work_overview
from studio_core import work_summary


class OverviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        data=mock.patch.object(work_overview.workspaces,'data_root',return_value=self.root/'.private')
        data.start();self.addCleanup(data.stop)
        cache=mock.patch.dict(os.environ, {'XDG_CACHE_HOME': str(self.root/'.private-cache')})
        cache.start();self.addCleanup(cache.stop)
        patch=mock.patch.object(work_overview.workspaces,'remembered',return_value={'root':str(self.root)})
        patch.start();self.addCleanup(patch.stop)

    def test_blog_overview_before_the_first_article_keeps_a_saved_brief(self):
        from studio_core import intake_drafts
        self.assertEqual(work_overview.listing('blog')['state'], 'empty')
        scope = {'kind': 'blog-intake', 'workspace': str(self.root)}
        intake_drafts.dispatch(self.root/'.private', scope, {
            'action': 'save', 'expected': 0, 'patch': {'title': 'Unfinished title', 'step': 1}})
        found = work_overview.cached('blog')
        self.assertEqual(found['state'], 'saved')
        self.assertEqual([item['kind'] for item in found['items']], ['intake'])
        articles = self.root / 'articles'
        self.assertFalse(articles.exists())
        articles.mkdir()
        self.item('articles/first')
        self.assertIn('first', [item['id'] for item in work_overview.cached('blog')['items']])

    def test_blog_overview_does_not_hide_workspace_or_article_folder_errors(self):
        missing = self.root / 'missing'
        self.assertEqual(work_overview.listing('blog', {'root': str(missing)})['state'], 'unavailable')
        with mock.patch.object(work_overview.os, 'access', return_value=False):
            self.assertEqual(work_overview.listing('blog')['state'], 'unavailable')
        articles = self.root / 'articles'
        articles.symlink_to(missing, target_is_directory=True)
        self.assertEqual(work_overview.listing('blog')['state'], 'unavailable')
        articles.unlink()
        articles.touch()
        self.assertEqual(work_overview.listing('blog')['state'], 'unavailable')

    def test_private_intake_summary_is_bounded_and_resumes_without_content_reads(self):
        from studio_core import intake_drafts
        scope={'kind':'blog-intake','workspace':str(self.root)}
        data=self.root/'.private'
        held=intake_drafts.dispatch(data,scope,{'action':'save','expected':0,'patch':{'title':'Unfinished title','step':1,'sourceEntry':{'text':'PRIVATE EXCERPT'},'upload':{'encoded':'x'*1_000_000}}})
        self.item('existing')
        with mock.patch.object(intake_drafts,'read',side_effect=AssertionError('No form content reads')):
            found=work_overview.listing('training')
            row=next(row for row in found['items'] if row.get('kind')=='intake')
            self.assertEqual(row['step'],1)
            self.assertNotIn('PRIVATE EXCERPT',json.dumps(found))
            self.assertNotIn('encoded',json.dumps(found))
            link=work_overview.link('training',row['id'],'http://localhost/#token=synthetic')
            self.assertIn('resume-intake=1',link)
        with self.assertRaises(intake_drafts.Conflict):
            intake_drafts.dispatch(data,scope,{'action':'discard','expected':0})
        self.assertEqual(len(intake_drafts.summaries(data,self.root)),1)
        self.assertEqual(intake_drafts.summaries(data,self.root/'another'),[])
        with mock.patch.object(intake_drafts,'_write_summary',side_effect=OSError('Read-only index')):
            held=intake_drafts.dispatch(data,scope,{'action':'save','expected':held['revision'],'patch':{'title':'Changed title'}})
        self.assertEqual(intake_drafts.summaries(data,self.root),[], 'stale sidecars cannot advertise an older form')
        intake_drafts.dispatch(data,scope,{'action':'discard','expected':held['revision']})
        self.assertFalse(intake_drafts.summaries(data,self.root))
        with self.assertRaises(ValueError):work_overview.check('training',row['id'])

    def item(self, ident, state='needs-you'):
        root=self.root/ident;root.mkdir()
        work_summary.save(root,'Synthetic '+ident,state,'Review the training outline')
        (root/'private-content.txt').write_text('Never read this content for the overview')
        return root

    def test_saved_decisions_progress_and_recent_rows_are_metadata_only(self):
        for ident,state in [('outline','needs-you'),('running','in-progress'),('done','recent')]:self.item(ident,state)
        rows=work_overview.listing('training')['items']
        self.assertEqual({row['state'] for row in rows},{'needs-you','in-progress','recent'})
        self.assertNotIn(str(self.root),json.dumps(rows))
        self.assertNotIn('Never read',json.dumps(rows))
        self.assertEqual({row['id'] for row in rows},{'outline','running','done'})

    def test_assistant_work_and_only_reported_spending_are_summarized(self):
        item = self.item('draft')
        for product, key in [('training', 'attempts'), ('presentation', 'tries')]:
            attempts = [{'assistant': True, 'seconds': 5, 'dollars': 0.23, 'error': 'private'},
                        {'assistant': True, 'seconds': 7}, {'seconds': 90}]
            work_summary.native(product, item, {'steps': {'writing': {key: attempts}}})
            row = work_summary.read(item)
            self.assertEqual(row['assistant_seconds'], 12)
            self.assertEqual(row['reported_dollars'], 0.23)
            self.assertNotIn('private', str(row))
            work_summary.native(product, item, {'steps': {'writing': {key: attempts[1:]}}})
            self.assertNotIn('reported_dollars', work_summary.read(item))

    def test_pending_decisions_precede_newer_recent_work_before_truncation(self):
        self.item('old-decision')
        for number in range(12): self.item(f'recent-{number}', 'recent')
        found=work_overview.listing('training')
        self.assertEqual(len(found['items']),12)
        self.assertEqual(found['items'][0]['id'],'old-decision')
        self.assertEqual(found['pending_omitted'],0)

    def test_index_finds_pending_work_beyond_the_legacy_scan_without_content_reads(self):
        for number in range(150): (self.root/f'legacy-{number}').mkdir()
        self.item('last-decision')
        with mock.patch.object(work_summary,'legacy',return_value=None) as legacy:
            found=work_overview.listing('training')
        self.assertEqual(found['items'][0]['id'],'last-decision')
        self.assertLessEqual(found['folders_read'],100)
        self.assertLessEqual(legacy.call_count,100)
        self.assertEqual(found['coverage'],'indexed-and-bounded-legacy')
        self.assertTrue(found['limited'])

    def test_omitted_pending_count_and_index_state_changes_are_honest(self):
        for number in range(15): self.item(f'decision-{number}')
        found=work_overview.listing('training')
        self.assertEqual(found['pending_omitted'],3)
        work_summary.save(self.root/'decision-0','Done','recent')
        found=work_overview.listing('training')
        self.assertEqual(found['pending_omitted'],2)
        self.assertFalse((work_summary.index_root(self.root)/'needs-you/decision-0.json').exists())

    def test_an_unavailable_index_keeps_reads_bounded_and_does_not_rebuild_it(self):
        for number in range(110): (self.root/f'legacy-{number}').mkdir()
        before=sorted(self.root.iterdir())
        found=work_overview.listing('training')
        self.assertEqual(found['coverage'],'bounded-legacy')
        self.assertTrue(found['limited'])
        self.assertEqual(sorted(self.root.iterdir()),before)

    def test_summary_work_directory_links_are_neither_read_nor_written(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'owned';root.mkdir()
            outside = Path(temporary) / 'outside';outside.mkdir()
            (root / 'work').symlink_to(outside, target_is_directory=True)
            work_summary.save(root, 'Synthetic title')
            self.assertEqual(list(outside.iterdir()), [])
            self.assertIsNone(work_summary.read(root))

    def test_resume_preserves_session_fragment_and_refuses_missing_or_escaping_work(self):
        self.item('outline')
        link=work_overview.link('training','outline','http://127.0.0.1:8000/#token=synthetic&home=local')
        self.assertEqual(parse_qs(urlsplit(link).fragment),{'token':['synthetic'],'home':['local'],'resume':['outline']})
        blog=work_overview.link('training','outline','http://127.0.0.1:8000/#opaque-blog-token&home=local')
        self.assertTrue(urlsplit(blog).fragment.startswith('opaque-blog-token&'))
        with self.assertRaises(ValueError):work_overview.check('unknown','outline')
        for ident in ['../escape','missing']:
            with self.assertRaises(ValueError):work_overview.check('training',ident)

    def test_large_workspace_is_capped_without_reading_whole_tree(self):
        for number in range(5000):(self.root/f'item-{number}').mkdir()
        with mock.patch.object(work_summary,'read',return_value=None) as read:
            shown=work_overview.listing('training')
        self.assertLessEqual(read.call_count,100)
        self.assertLessEqual(shown['folders_read'],100)
        self.assertTrue(shown['limited'])

    def test_missing_metadata_and_symlinks_are_honest_and_read_only(self):
        item=self.item('source');(self.root/'linked').symlink_to(item,target_is_directory=True)
        (item/work_summary.FILE).write_bytes(b'x'*13000)
        before=sorted(self.root.iterdir())
        self.assertEqual(work_overview.listing('training')['items'],[])
        self.assertEqual(sorted(self.root.iterdir()),before)
        with mock.patch.object(work_overview.workspaces,'remembered',return_value=None):
            with mock.patch.object(work_overview.workspaces,'data_root',return_value=self.root):
                (self.root/'workspace.json').write_text('{}')
                self.assertEqual(work_overview.listing('presentation')['state'],'unavailable')

    def test_old_pending_outline_is_projected_without_writes_or_content_walks(self):
        root=self.root/'older';(root/'.training-studio').mkdir(parents=True)
        record={'title':'Old synthetic training','outline_first':{'outline':{'sections':[]}},'training_plan':{'approved':None}}
        (root/'.training-studio/run.json').write_text(json.dumps(record))
        before=sorted(root.rglob('*'))
        row=work_overview.listing('training')['items'][0]
        self.assertEqual(row['action'],'Review the training outline')
        self.assertEqual(sorted(root.rglob('*')),before)
        self.assertFalse((root/work_summary.FILE).exists())


class KeptOverviewTests(unittest.TestCase):
    """The home page's repeated reads reuse a studio's listing until a cheap look says it
    changed, for a bounded time. Counted, never timed."""
    STUDIOS=[{'id':'training','installed':True}]

    # The same disposable workspace and saved work as OverviewTests.
    setUp=OverviewTests.setUp
    item=OverviewTests.item

    def counted(self):
        real=work_overview.listing
        self.made=[]
        def made(identifier,*record):
            self.made.append(identifier)
            return real(identifier,*record)
        patch=mock.patch.object(work_overview,'listing',side_effect=made)
        patch.start();self.addCleanup(patch.stop)

    def test_repeated_home_reads_list_saved_work_once(self):
        self.item('outline');self.counted()
        first=work_overview.snapshot(self.STUDIOS)
        for _ in range(4):self.assertEqual(work_overview.snapshot(self.STUDIOS),first)
        self.assertEqual(self.made,['training'])

    def test_saved_summaries_new_work_and_drafts_show_on_the_next_read(self):
        item=self.item('outline');self.counted()
        work_overview.snapshot(self.STUDIOS)
        work_summary.save(item,'Synthetic outline','recent','Open saved work')   # a studio saved its state
        self.assertEqual(work_overview.snapshot(self.STUDIOS)['training']['items'][0]['state'],'recent')
        self.item('another')                                                       # new saved work
        self.assertEqual(len(work_overview.snapshot(self.STUDIOS)['training']['items']),2)
        self.assertEqual(len(self.made),3)

    def test_a_change_made_through_marketing_studio_reads_fresh(self):
        self.item('outline');self.counted()
        work_overview.snapshot(self.STUDIOS)
        work_overview.snapshot(self.STUDIOS,fresh=True)
        self.assertEqual(len(self.made),2)

    def test_a_kept_listing_is_read_again_once_it_is_old(self):
        self.item('outline');self.counted()
        work_overview.snapshot(self.STUDIOS)
        kept=work_overview._kept['training']
        work_overview._kept['training']=(kept[0],kept[1]-work_overview.FRESH_SECONDS,*kept[2:])
        work_overview.snapshot(self.STUDIOS)
        self.assertEqual(len(self.made),2)

    def test_one_read_reads_the_workspace_record_once_and_a_record_passed_in_is_not_read_again(self):
        # GitHub issue #565: the record was read for the key, and again for the listing.
        self.item('outline')
        asked=work_overview.workspaces.remembered
        expected=work_overview.listing('training')
        asked.reset_mock()
        found=work_overview.snapshot(self.STUDIOS,fresh=True)['training']
        self.assertEqual(asked.call_count,1)
        asked.reset_mock()
        given=work_overview.snapshot(self.STUDIOS,fresh=True,remembered={'training':{'root':str(self.root)}})
        self.assertEqual(asked.call_count,0)
        drop=lambda row:{key:value for key,value in row.items() if key!='seconds'}
        self.assertEqual(drop(found),drop(expected))
        self.assertEqual(drop(given['training']),drop(expected))
        # A studio that remembers no workspace is passed in as None, and is not read again either.
        self.assertEqual(work_overview.listing('training',None)['state'],'empty')
        self.assertEqual(work_overview.freshness('training',None)[4],None)
        self.assertEqual(asked.call_count,0)

    def test_an_older_listing_never_replaces_a_newer_one(self):
        import threading
        self.item('outline')
        release=threading.Event();self.addCleanup(release.set)
        started=threading.Event();answers=iter(['older','newer'])
        def listed(identifier,*record):
            made=next(answers)
            if made=='older':
                started.set()
                release.wait(10)   # a slow home read, begun before the change
            return {'made':made}
        with mock.patch.object(work_overview,'listing',side_effect=listed):
            slow=threading.Thread(target=work_overview.cached,args=('training',),daemon=True)
            slow.start()
            self.assertTrue(started.wait(5))
            # The page's write reads afresh while the slow read is still in hand.
            self.assertEqual(work_overview.cached('training',fresh=True),{'made':'newer'})
            release.set();slow.join(5)
            self.assertEqual(work_overview.cached('training'),{'made':'newer'})
