from ribbonline.release.service import Cards, by_cohort, compare, publish, unseal, verified_export
from support import StoreTest, source


class TestRelease(StoreTest):
    def test_first_exposure_must_be_complete_to_publish_single_card(self):
        incomplete = source('reference-tail')
        with self.assertRaisesRegex(ValueError,'needs full first exposure'):
            publish(self.cards,'new',incomplete,'gloss','single')
        self.assertEqual(self.cards.summaries(),{'cards':[]})
        self.assertEqual(publish(self.cards,'new',source('reference-a'),'gloss','single')['card']['support'],4)

    def test_unfinished_pair_support_cannot_be_published_double(self):
        staged = source('reference-a','reference-tail')
        with self.assertRaisesRegex(ValueError,'no certified reference basis'):
            publish(self.cards,'trial',staged,'gloss','double')
        receipt = publish(self.cards,'trial',source(),'gloss','double')
        self.assertEqual(receipt['card']['support'],4)
        self.assertEqual(receipt['card']['source'],source().source('gloss'))
        self.assertEqual(receipt['card']['station']['guard'],'2')

    def test_changed_card_rejected_before_install_and_archive(self):
        record = publish(self.cards,'signed',source(),'gloss','single')
        record['card']['support']=3
        with self.assertRaisesRegex(ValueError,'digest mismatch'):
            self.cards.put(record)
        self.assertEqual(unseal(self.cards.get('signed')).support,4)
        with self.assertRaisesRegex(ValueError,'digest mismatch'):
            self.gate.install('training',record)

    def test_rebinding_card_keeps_old_card_available_after_restart(self):
        single = publish(self.cards,'bound',source(),'gloss','single')
        self.assertEqual(self.cards.put(single),single)
        with self.assertRaisesRegex(ValueError,'already bound'):
            publish(self.cards,'bound',source(),'gloss','double')
        self.assertEqual(Cards(self.cards.root).get('bound'),single)

    def test_standalone_archive_receives_verified_portable_card(self):
        outside = Cards(self.root/'out')
        archived = publish(self.cards,'loaded',source(),'gloss','double')
        self.assertEqual(outside.summaries(),{'cards':[]})
        outside.put(archived)
        self.assertEqual(outside.get('loaded'),archived)
        self.assertEqual(outside.summaries()['cards'][0]['policy'],'double')
        self.assertEqual(outside.summaries()['cards'][0]['source'],archived['card']['source'])

    def test_comparison_and_cohort_index_reports_same_reference(self):
        first = publish(self.cards,'one',source(),'gloss','single')
        second = publish(self.cards,'two',source(),'gloss','double')
        facts = compare(self.cards,'two','one')
        self.assertEqual(facts['policies'],['double','single'])
        self.assertEqual(facts['supports'],[4,4])
        self.assertTrue(facts['same_source'])
        grouping = by_cohort(self.cards)['references'][0]
        self.assertEqual([row['digest'] for row in grouping['cards']],[first['digest'],second['digest']])
        self.assertEqual(grouping['sources'],[first['card']['source']])

    def test_portable_export_manifest_has_stable_sorted_labels(self):
        publish(self.cards,'second',source(),'gloss','single')
        publish(self.cards,'first',source(),'gloss','double')
        one = verified_export(self.cards,['second','first'])
        self.assertEqual(one,verified_export(self.cards,['first','second']))
        self.assertEqual([row['code'] for row in one['manifest']],['first','second'])
        self.assertEqual([item['digest'] for item in one['packages']],[row['sha256'] for row in one['manifest']])
        with self.assertRaisesRegex(ValueError,'duplicate card'):
            verified_export(self.cards,['first','first'])

    def test_cards_filter_uses_actual_line_and_reference_scope(self):
        from ribbonline.release.service import select_for

        first = publish(self.cards,'chosen',source(),'gloss','single')
        second = publish(self.cards,'other',source(),'gloss','double')
        eligible = select_for(self.cards,'silver','gloss')
        self.assertEqual(eligible['policies'],['double','single'])
        self.assertEqual(eligible['policy_counts'],{'double':1,'single':1})
        self.assertEqual([row['digest'] for row in eligible['cards']],[first['digest'],second['digest']])
        self.assertEqual(select_for(self.cards,'missing','gloss')['cards'],[])
        self.assertEqual(select_for(self.cards,'silver','matte')['policies'],[])
