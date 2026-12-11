from unittest import TestCase

from ribbonline.intake.service import absent_capture_plan, collect, evidence_diff, inventory, page_report, trace
from ribbonline.registry.service import Campaign
from support import fixture, source


class TestIntake(TestCase):
    def setUp(self):
        self.plan = Campaign.parse(fixture('reference-plan'))
        self.a = fixture('reference-a')
        self.b = fixture('reference-b')

    def test_reordered_page_and_retransmit_keep_source_stable(self):
        origin = collect(self.plan,[self.a,self.b])
        rerun = collect(self.plan,[{**self.b,'records':self.b['records'][::-1]},self.a,self.b])
        self.assertEqual(origin.source('gloss'),rerun.source('gloss'))
        self.assertEqual(len(rerun.pages),2)
        self.assertEqual(inventory(rerun)['cohorts'][0]['paired'],4)
        self.assertEqual(rerun.exposures,origin.exposures)

    def test_same_page_identity_cannot_accept_changed_capture(self):
        changed = {**self.a,'records':[self.a['records'][0]]}
        with self.assertRaisesRegex(ValueError,'changed during retry'):
            collect(self.plan,[self.a,changed,self.b])
        self.assertEqual(len(collect(self.plan,[self.a,self.b]).pages),2)

    def test_same_exposure_across_pages_preserves_both_proofs(self):
        data = source('reference-a','reference-tail','reference-b')
        rows = trace(data,'s4')['evidence']
        self.assertEqual(rows[1]['pages'],['ref-reverse','tail'])
        self.assertEqual(len(data.exposures),8)
        captures = {record['page']:record for record in page_report(data)['pages']}
        self.assertEqual(captures['tail']['unique_exposures'],1)
        self.assertEqual(captures['tail']['cross_page_replicas'],1)

    def test_unrelated_row_cannot_fill_missing_partner(self):
        state = source('reference-a','reference-tail')
        report = inventory(state)['cohorts'][0]
        self.assertEqual(report['paired'],1)
        self.assertEqual(report['missing'],{'a':[],'b':['s1','s2','s3']})
        schedule = absent_capture_plan(state,'gloss')
        self.assertEqual(schedule['counts'],{'a':0,'b':3})
        self.assertEqual(schedule['open_exposures']['b'][1],{'strip':'s2','position':1,'other_take':'take-a-2'})

    def test_conflict_does_not_pick_latest_arrival(self):
        rival = {**self.a,'page':'dupe','records':[{**self.a['records'][0],'residual':6}]}
        with self.assertRaisesRegex(ValueError,'conflicting reference'):
            collect(self.plan,[self.a,self.b,rival])
        with self.assertRaisesRegex(ValueError,'conflicting reference'):
            collect(self.plan,[rival,self.b,self.a])

    def test_take_cannot_be_reused_for_another_physical_strip(self):
        altered = {**self.b,'records':[{**self.b['records'][0],'take':self.a['records'][1]['take']}]}
        with self.assertRaisesRegex(ValueError,'capture identity was reused'):
            collect(self.plan,[self.a,altered])
        with self.assertRaisesRegex(ValueError,'outside registered'):
            collect(self.plan,[{**self.a,'records':[{**self.a['records'][0],'strip':'alien'}]}])

    def test_evidence_change_distinguishes_missing_and_replaced_identifiers(self):
        before = source('reference-a','reference-tail')
        after = source('reference-a','reference-still')
        result = evidence_diff(before,after,'gloss')
        self.assertEqual(result['change']['a'],{'entered':[],'exited':[],'replaced':[]})
        delta = result['change']['b']
        self.assertEqual(delta['entered'],['s1','s2','s3'])
        self.assertEqual(delta['exited'],[])
        self.assertEqual(delta['replaced'][0]['before']['residual'],'-3')
        self.assertEqual(delta['replaced'][0]['after']['residual'],'3')
        self.assertNotEqual(*result['sources'])

    def test_shared_pages_count_replicated_evidence_without_increasing_pairs(self):
        from ribbonline.intake.service import shared_pages

        replay = source('reference-a','reference-b','reference-tail','reference-tail')
        actual = shared_pages(replay,'gloss')
        self.assertEqual(actual['additional_pages'],1)
        self.assertEqual(actual['distinct_replicas'],1)
        self.assertEqual(actual['replicas'],[{'strip':'s4','channel':'b','take':'take-b-4',
                                             'original_and_copies':['ref-reverse','tail']}])
        self.assertEqual(inventory(replay)['cohorts'][0]['paired'],4)
        self.assertEqual(replay.source('gloss'),source().source('gloss'))
