from unittest import TestCase

from ribbonline.intake.service import collect
from ribbonline.rehearsal.cases import mirror, population, remove, slices
from ribbonline.rehearsal.service import benchmark, distribution, exposure_replay, grid, missing_grid, violations


class TestRehearsal(TestCase):
    def test_seed_controls_values_and_layout_without_global_state(self):
        first,pages = population(9,12,5,'reverse')
        self.assertEqual((first,pages),population(9,12,5,'reverse'))
        self.assertNotEqual(pages,population(10,12,5,'reverse')[1])
        self.assertEqual(len(collect(first,pages).exposures),24)

    def test_mirror_and_repartition_leave_same_evidence_digest(self):
        plan,pack = population(45,14,3,'reverse')
        source = collect(plan,pack).source('warm')
        for slots in (1,3,7):
            with self.subTest(slots=slots):
                reshaped = collect(plan,slices(mirror(pack),slots))
                self.assertEqual(reshaped.source('warm'),source)
                self.assertEqual(len(reshaped.pages),slots)

    def test_removing_b_does_not_remove_a_or_change_membership(self):
        plan,pack = population(8,6,4,'reverse')
        sample = plan.population()[0]
        odd = collect(plan,remove(pack,sample,'b'))
        self.assertIn((sample,'a'),odd.exposures)
        self.assertNotIn((sample,'b'),odd.exposures)
        self.assertEqual(odd.members('warm'),plan.population())
        self.assertEqual(len(odd.exposures),11)

    def test_real_fault_replay_reports_conflict_and_incomplete_state(self):
        result = violations(4,8,6)
        self.assertTrue(result['source_stable'])
        self.assertTrue(result['page_count_stable'])
        self.assertEqual(result['rejected'],'conflicting reference exposure')
        self.assertEqual(result['missing_b'],['strip-0000'])
        self.assertFalse(result['eligible_incomplete'])

    def test_benchmark_measures_two_phases_and_sample_counts(self):
        observed = benchmark(10,20,4,3)
        self.assertEqual((observed['records'],observed['paired'],observed['pages']),(40,20,4))
        for kind in ('intake','study'):
            phase = observed[kind]
            self.assertGreater(phase['min_ns'],0)
            self.assertLessEqual(phase['min_ns'],phase['p50_ns'])
            self.assertLessEqual(phase['p50_ns'],phase['p95_ns'])
            self.assertLessEqual(phase['p95_ns'],phase['top_ns'])
        self.assertEqual(distribution([19,11,13]),{'min_ns':11,'p50_ns':13,'p95_ns':19,'top_ns':19})
        with self.assertRaisesRegex(ValueError,'least one timing'):
            distribution([])

    def test_all_layouts_preserve_shared_population_and_correct_support(self):
        data = grid(16,9,6)
        self.assertEqual([row['pages'] for row in data['layouts']],list(range(1,7)))
        self.assertTrue(all(row['same_population'] and row['same_source'] for row in data['layouts']))
        self.assertEqual({row['support'] for row in data['layouts']},{9})

    def test_rehearsal_exchanges_residual_pairs_without_changing_first_take(self):
        both = exposure_replay(56,9,3)
        self.assertTrue(both['plans_match'])
        self.assertTrue(both['channels']['a']['equal_distribution'])
        self.assertEqual(both['copies'],[18,18])
        self.assertNotEqual(*both['sources'])

    def test_missing_grid_tracks_gaps_one_at_a_time(self):
        report = missing_grid(48,6,4)
        self.assertEqual(len(report['rows']),6)
        self.assertTrue(all(row['same_members'] and row['pairs']==5 for row in report['rows']))
        self.assertEqual([row['removed'] for row in report['rows']],[row['one_capture'][0] for row in report['rows']])

    def test_multiple_optical_page_replicas_do_not_create_more_shots(self):
        from ribbonline.rehearsal.service import replica_grid

        result = replica_grid(19,12,3)
        self.assertEqual(result['exposures'],24)
        self.assertEqual([row['distinct_replicas'] for row in result['runs']],[1,4,8])
        for row in result['runs']:
            self.assertEqual(row['distinct_replicas'],row['added_pages'])
            self.assertEqual(row['credited_exposures'],24)
            self.assertTrue(row['digest_unchanged'])

    def test_timing_summary_keeps_native_units_for_combining_phases(self):
        from ribbonline.rehearsal.service import timings_report

        result = timings_report({'intake':{'p50_ns':97,'p95_ns':142},'study':{'p50_ns':44,'p95_ns':110}})
        self.assertEqual(result['p50_combined_ns'],141)
        self.assertEqual(result['p95_bound_ns'],252)
        self.assertEqual(result['slowest_phase'],'intake')
