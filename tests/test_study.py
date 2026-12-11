from fractions import Fraction
from unittest import TestCase

from ribbonline.study.service import audit, cohort_matrix, compare, exceptions, readouts, support, tolerance_ledger
from ribbonline.study.summary import histogram, medians, moments
from support import source


class TestStudy(TestCase):
    def test_summary_keeps_empty_channel_undefined(self):
        view = readouts(source('reference-a'),'gloss')['exposures']['b']
        self.assertIsNone(view['center'])
        self.assertIsNone(view['energy'])
        self.assertIsNone(view['median'])
        self.assertEqual(view['distribution'],[])
        self.assertEqual(view['crossings'],{'below':0,'inside':0,'above':0})

    def test_fractional_moments_keep_equivalent_scale(self):
        values = [Fraction(-1,3),Fraction(2,3)]
        value = moments(values)
        self.assertEqual(value['center'],'1/6')
        self.assertEqual(value['energy'],'5/18')
        self.assertEqual(medians(values),{'median':'1/6','radius':'2/3'})
        self.assertEqual(histogram([*values,values[0]]),[{'residual':'-1/3','count':2},{'residual':'2/3','count':1}])

    def test_exposure_panels_equal_when_pair_evidence_changes(self):
        changed = source('reference-a','reference-still')
        neutral = source()
        older = readouts(neutral,'gloss')
        self.assertEqual(readouts(changed,'gloss'),older)
        self.assertEqual(older['exposures']['a']['energy'],'5')
        self.assertEqual(older['exposures']['b']['crossings'],{'below':1,'inside':2,'above':1})
        self.assertTrue(compare(neutral,changed,'gloss')['identical_readouts'])
        self.assertNotEqual(neutral.source('gloss'),changed.source('gloss'))

    def test_requested_partial_evidence_marks_only_actual_support(self):
        staged = source('reference-a','reference-tail')
        report = support(staged,'gloss')
        self.assertEqual(report['paired'],['s4'])
        self.assertEqual(report['one_exposure'],{'a':['s1','s2','s3'],'b':[]})
        self.assertEqual(report['unseen'],[])
        self.assertFalse(audit(staged,'gloss')['double_eligible'])
        self.assertFalse(audit(staged,'gloss')['complete'])

    def test_exception_list_names_missing_and_outside_channels(self):
        partial = source('reference-a','reference-tail')
        result = {row['strip']:row for row in exceptions(partial,'gloss')['exceptions']}
        self.assertEqual(result['s1']['absent'],['b'])
        self.assertEqual(result['s1']['outside'],['a'])
        self.assertEqual(result['s3']['outside'],[])
        self.assertEqual(result['s4']['outside'],['a','b'])

    def test_tolerances_show_source_when_at_or_past_threshold(self):
        view = tolerance_ledger(source('reference-a'),'gloss')
        self.assertEqual(view['guard'],'2')
        first,second = view['rows'][:2]
        self.assertEqual(first['exposures']['a'],{'inside':False,'headroom':'-1','source':'take-a-1'})
        self.assertIsNone(first['exposures']['b'])
        self.assertTrue(second['exposures']['a']['inside'])
        self.assertEqual(second['exposures']['a']['headroom'],'1')

    def test_cohort_summary_matches_real_evidence_count(self):
        staged = source('reference-tail')
        expect = cohort_matrix(staged)['cohorts'][0]
        self.assertEqual((expect['pairs'],expect['b_only'],expect['unseen']),(0,1,3))
        self.assertFalse(expect['ready'])
        self.assertEqual(expect['source'],staged.source('gloss'))
        self.assertTrue(cohort_matrix(source())['cohorts'][0]['ready'])

    def test_crossing_rows_and_columns_allow_independent_scope_check(self):
        from ribbonline.study.service import drift_table

        complete = drift_table(source(),'gloss')
        self.assertEqual(complete['rows'],{'below':1,'inside':2,'above':1})
        self.assertEqual(complete['columns'],complete['rows'])
        self.assertEqual(complete['transitions']['below']['above'],1)
        self.assertEqual(complete['transitions']['above']['below'],1)
        self.assertEqual(complete['same'],2)
        self.assertEqual(complete['changed'],2)
        one = drift_table(source('reference-b'),'gloss')
        self.assertEqual(one['same'],0)
        self.assertEqual(one['changed'],0)
        self.assertEqual(one['one_exposure']['b'],['s1','s2','s3','s4'])

    def test_empirical_cdf_has_exact_boundary_and_unknown_empty_support(self):
        from ribbonline.study.service import channel_cdf

        values = channel_cdf(source('reference-a'),'gloss')['by_channel']
        self.assertEqual([row['level'] for row in values['a']],['-2','0','2'])
        self.assertEqual([row['count_through'] for row in values['a']],[1,2,3])
        self.assertEqual([row['share'] for row in values['a']],['1/4','1/2','3/4'])
        self.assertTrue(all(row['share'] is None and row['eligible']==0 for row in values['b']))
