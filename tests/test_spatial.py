from ribbonline.__main__ import arguments, dispatch
from ribbonline.gate.service import Gate
from ribbonline.intake.service import load_track
from ribbonline.registry.service import wire
from ribbonline.release.cards import Card, seal
from ribbonline.study.service import certify
from support import EXAMPLES, StoreTest, fixture


PLAN = EXAMPLES/'track-plan.json'


class TestSpatial(StoreTest):
    def call(self,*args):
        material = ['--work',str(self.root),*map(str,args)]
        return dispatch(arguments().parse_args(material))

    def test_disjoint_fragments_and_duplicate_optical_sample_keep_same_source(self):
        head,tail = [EXAMPLES/(key+'.json') for key in ('track-head','track-tail')]
        original = load_track(PLAN,[EXAMPLES/'track-risk.json'])
        rebuilt = load_track(PLAN,[tail,head,tail])
        self.assertEqual(original['source'],rebuilt['source'])
        self.assertEqual(rebuilt['pages'],2)
        self.assertEqual(sorted(rebuilt['values']),list(range(9)))
        self.assertTrue(certify(rebuilt)['complete'])
        self.assertFalse(certify(load_track(PLAN,[tail]))['complete'])

    def test_duplicate_sample_with_conflicting_physical_cell_refuses_transaction(self):
        raw = fixture('track-tail')
        raw['page']='another'
        raw['cells'][0]['sample']='risk-3'
        path = self.root/'other.json'
        path.write_bytes(wire(raw))
        with self.assertRaisesRegex(ValueError,'track sample reused'):
            load_track(PLAN,[EXAMPLES/'track-head.json',path])
        raw['cells'][0]['sample']='risk-5'
        raw['cells'][0]['residual']=100
        path.write_bytes(wire(raw))
        with self.assertRaisesRegex(ValueError,'conflicting track cell'):
            load_track(PLAN,[EXAMPLES/'track-tail.json',path])

    def test_spatial_card_and_receiver_keep_precision_and_distinct_business_dispositions(self):
        original = self.call('track-publish','legacy',PLAN,EXAMPLES/'track-quiet.json')['card']
        cards = {
            'outside':seal(Card.parse({**original,'code':'outside','scope':[5,9],'route':'outside'})),
            'corrected':seal(Card.parse({**original,'code':'corrected','precision':'1/2','route':'corrected'})),
        }
        gate = Gate(self.file)
        for mode,card in cards.items():
            gate.install(mode,card)
        seen = {}
        for mode in cards:
            seen[mode] = []
            for order in ('precision','span'):
                request = fixture(order)
                request['shift']=mode
                seen[mode].append(gate.run(request)['status'])
        self.assertEqual(seen,{'outside':['release','scope'],'corrected':['precision','release']})
        self.assertEqual(gate.inspect('outside')['scope'],[5,9])
        self.assertEqual([row['strip'] for row in gate.lanes('corrected')['through']],['span'])

    def test_card_rejects_wide_precision_promise_and_readonly_track_needs_full_input(self):
        original = self.call('track-publish','plain',PLAN,EXAMPLES/'track-quiet.json')['card']
        with self.assertRaisesRegex(ValueError,'disagrees with the shaping process'):
            Card.parse({**original,'scope':[0,9],'precision':'1','route':'corrected'})
        with self.assertRaisesRegex(ValueError,'cannot be authorized'):
            self.call('track-publish','partial',PLAN,EXAMPLES/'track-tail.json')
