from unittest import TestCase

from ribbonline.aperture.bands import bands, gaps, interval, normalize
from ribbonline.aperture.service import Strip, contact_sheet, coverage_ledger, evidence, per_exposure_check
from support import fixture


class TestAperture(TestCase):
    def test_half_open_adjacent_spans_join_exactly(self):
        proof = bands([[4,6],[2,4],[3,5],[1,2]],8)
        self.assertEqual(proof,((1,6),))
        self.assertEqual(gaps((2,6),proof),[])
        self.assertEqual(gaps((0,8),proof),[(0,1),(6,8)])
        self.assertEqual(normalize([]),())

    def test_invalid_spans_and_boolean_endpoint_are_rejected(self):
        for raw in ([2,2],[4,1],[0,9],[True,5],[1],None):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                interval(raw,8)
        with self.assertRaisesRegex(ValueError,'invalid exposure spans'):
            bands('all',8)

    def test_strip_has_distinct_capture_ids_and_exact_residual(self):
        fixed = fixture('plain')['item']
        parsed = Strip.parse(fixed,8)
        self.assertEqual(parsed.material()['exposures']['a']['residual'],'1/3')
        self.assertEqual(parsed.material()['exposures']['a']['spans'],[[1,6]])
        fixed['exposures']['b']['source']=fixed['exposures']['a']['source']
        with self.assertRaisesRegex(ValueError,'cannot stand for both exposures'):
            Strip.parse(fixed,8)

    def test_union_and_each_exposure_show_different_geometric_facts(self):
        strip = Strip.parse(fixture('edge')['item'],8)
        ledger = coverage_ledger(strip)
        self.assertEqual(ledger['observed_union'],[[2,6]])
        self.assertEqual(ledger['union_missing'],[])
        self.assertEqual(ledger['channels']['a']['missing'],[[5,6]])
        self.assertEqual(ledger['channels']['b']['missing'],[[2,3]])
        self.assertEqual(evidence(strip)['required'],[2,6])

    def test_each_exposure_must_cover_the_full_required_window_on_its_own(self):
        strip = Strip.parse(fixture('edge')['item'],8)
        # The union covers [2,6], but neither view alone covers the whole window.
        self.assertEqual(per_exposure_check(strip,('a','b')),{'a':[(5,6)],'b':[(2,3)]})
        complete = Strip.parse(fixture('fresh')['item'],8)
        self.assertEqual(per_exposure_check(complete,('a',)),{})
        single_view = Strip.parse(fixture('spatial-edge')['item'],9)
        self.assertEqual(per_exposure_check(single_view,('a','b')),
                         {'a':[(5,6)],'b':[(2,3)]})

    def test_contact_sheet_reports_one_and_two_eye_lengths(self):
        edge = Strip.parse(fixture('edge')['item'],8)
        report = contact_sheet(edge)
        self.assertEqual(report['regions'],[{'span':[2,3],'channels':['a']},{'span':[3,5],'channels':['a','b']},
                                           {'span':[5,6],'channels':['b']}])
        self.assertEqual((report['seen_by_zero'],report['seen_by_one'],report['seen_by_two']),(0,2,2))

    def test_contact_sheet_preserves_holes_at_outer_boundaries(self):
        strip = fixture('edge')['item']
        strip['required']=[0,8]
        report = contact_sheet(Strip.parse(strip,8))
        self.assertEqual(report['regions'][0],{'span':[0,2],'channels':[]})
        self.assertEqual(report['regions'][-1],{'span':[6,8],'channels':[]})
        self.assertEqual((report['seen_by_zero'],report['seen_by_one'],report['seen_by_two']),(4,2,2))

    def test_empty_exposure_maps_and_bad_channel_are_distinguished(self):
        raw = fixture('fresh')['item']
        raw['exposures']={}
        report = contact_sheet(Strip.parse(raw,8))
        self.assertEqual(report['regions'],[{'span':[2,6],'channels':[]}])
        self.assertEqual(report['seen_by_zero'],4)
        raw['exposures']={'x':fixture('fresh')['item']['exposures']['a']}
        with self.assertRaisesRegex(ValueError,'exposure must be a or b'):
            Strip.parse(raw,8)

    def test_coverage_diff_tracks_restored_and_lost_pixels_by_capture(self):
        from ribbonline.aperture.service import compare_windows, preview_single

        old = fixture('edge')['item']
        new = fixture('edge')['item']
        new['exposures']['a']['spans']=[[2,6]]
        new['exposures']['a']['source']='rescan-a'
        new['exposures'].pop('b')
        first,second = Strip.parse(old,8),Strip.parse(new,8)
        report = compare_windows(first,second)
        self.assertEqual(report['coverage_changes'],[{'span':[3,5],'expired':['b'],'entered':[]},
                                                    {'span':[5,6],'expired':['b'],'entered':['a']}])
        self.assertEqual(report['capture_changes']['a'],{'from':'edge-a','to':'rescan-a'})
        self.assertEqual(report['capture_changes']['b'],{'from':'edge-b','to':None})
        self.assertFalse(preview_single(first)['supported'])
        self.assertTrue(preview_single(second)['supported'])
        new['required']=[1,5]
        with self.assertRaisesRegex(ValueError,'required physical band'):
            compare_windows(first,Strip.parse(new,8))
