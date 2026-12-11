from ribbonline.__main__ import arguments, dispatch
from ribbonline.aperture.service import Strip, per_exposure_check
from ribbonline.gate.service import Gate
from ribbonline.intake.service import load_track
from ribbonline.release.cards import Card, seal
from ribbonline.registry.service import wire
from ribbonline.study.service import certify
from support import EXAMPLES, StoreTest, fixture


PLAN = EXAMPLES/'track-plan.json'
RISK = EXAMPLES/'track-risk.json'
QUIET = EXAMPLES/'track-quiet.json'
HEAD = EXAMPLES/'track-head.json'
TAIL = EXAMPLES/'track-tail.json'


class TestStripeRegression(StoreTest):
    def call(self,*args):
        return dispatch(arguments().parse_args(['--work',str(self.root),*map(str,args)]))

    def test_narrow_stripe_diagnosis_separates_risk_from_quiet(self):
        risk = certify(load_track(PLAN,[RISK]))
        quiet = certify(load_track(PLAN,[QUIET]))
        self.assertFalse(risk['authorized'])
        self.assertTrue(quiet['authorized'])
        # Without the width cap both tracks share the same largest run: seven over [0,5).
        self.assertEqual(risk['stripe']['unbounded'],quiet['stripe']['unbounded'])
        self.assertEqual(risk['stripe']['unbounded']['span'],[0,5])
        self.assertEqual(risk['stripe']['unbounded']['total'],'7')
        # Under the narrow-stripe cap the risk run accumulates six over half-open [0,3).
        self.assertEqual(risk['stripe']['worst']['span'],[0,3])
        self.assertEqual(risk['stripe']['worst']['total'],'6')
        self.assertEqual(risk['stripe']['worst']['within_guard'],False)
        self.assertEqual(risk['stripe']['guard'],'4')
        # The quiet track never crosses guard four inside a three-cell stripe.
        self.assertEqual(quiet['stripe']['worst']['total'],'4')
        self.assertEqual(quiet['stripe']['worst']['span'],[0,2])
        self.assertTrue(quiet['stripe']['worst']['within_guard'])
        # Halving every residual pulls the danger stripe back inside the guard.
        self.assertEqual(risk['stripe']['corrected']['worst']['total'],'3')
        self.assertTrue(risk['stripe']['corrected']['within_guard'])
        # The only proven clean edge is the suffix outside the danger band.
        self.assertEqual(risk['stripe']['clean_edges'],
                         [{'span':[3,9],'width':6,'worst_total':'-3','within_guard':True}])

    def test_fragments_retakes_and_gaps_keep_one_fact_and_break_runs(self):
        full = load_track(PLAN,[RISK])
        rebuilt = load_track(PLAN,[TAIL,HEAD,TAIL])
        self.assertEqual(full['source'],rebuilt['source'])
        self.assertEqual(certify(rebuilt)['stripe']['worst'],certify(full)['stripe']['worst'])
        gap_page = fixture('track-tail')
        gap_page['page']='hole'
        gap_page['cells']=[row for row in gap_page['cells'] if row['cell']!=7]
        hole = self.root/'hole.json'
        hole.write_bytes(wire(gap_page))
        partial = certify(load_track(PLAN,[HEAD,hole]))
        self.assertFalse(partial['complete'])
        self.assertEqual(partial['gaps'],[7])
        self.assertEqual(partial['stripe']['runs'],[[0,7],[8,9]])
        with self.assertRaisesRegex(ValueError,'cannot be authorized'):
            self.call('track-publish','refused',PLAN,HEAD,hole)

    def test_risk_track_publishes_only_edge_or_corrected_authority(self):
        with self.assertRaisesRegex(ValueError,'cannot be authorized'):
            self.call('track-publish','full',PLAN,RISK)
        edge = self.call('track-publish','edge','--route','outside',PLAN,RISK)['card']
        self.assertEqual((edge['route'],edge['scope'],edge['precision']),('outside',[3,9],'1'))
        corrected = self.call('track-publish','half','--route','corrected',PLAN,RISK)['card']
        self.assertEqual((corrected['route'],corrected['scope'],corrected['precision']),
                         ('corrected',[0,9],'1/2'))
        quiet = self.call('track-publish','plain',PLAN,QUIET)['card']
        self.assertEqual((quiet['route'],quiet['scope'],quiet['precision']),('unmodified',[0,9],'1'))

    def test_each_adopted_exposure_must_cover_the_whole_required_window(self):
        corrected = self.call('track-publish','half','--route','corrected',PLAN,RISK)['card']
        gate = Gate(self.file)
        gate.install('training',seal(Card.parse(corrected)))
        split = fixture('spatial-edge')
        held = gate.run(split)
        self.assertEqual(held['status'],'coverage')
        self.assertEqual(held['missing_bands'],
                         [{'round':'a','missing':[[5,6]]},{'round':'b','missing':[[2,3]]}])
        # The two views together do cover the window, yet that union cannot release it.
        self.assertEqual(per_exposure_check(Strip.parse(split['item'],9),('a','b')),
                         {'a':[(5,6)],'b':[(2,3)]})
        rescanned = fixture('spatial-edge-rescan')
        ticket = gate.run(rescanned,rescan=True)
        self.assertEqual(ticket['status'],'release')
        self.assertIsNotNone(ticket['ticket'])
        # Replaying the old evidence reads the historical hold and never revokes the pass.
        self.assertEqual(gate.run(split)['status'],'coverage')
        self.assertEqual([row['status'] for row in gate.history('training','spatial-edge')['entries']],
                         ['coverage','release'])
        self.assertEqual(gate.lanes('training')['through'][0]['strip'],'spatial-edge')

    def test_outside_card_binds_span_and_precision_tickets_at_the_conveyor(self):
        edge = self.call('track-publish','edge','--route','outside',PLAN,RISK)['card']
        gate = Gate(self.file)
        gate.install('training',seal(Card.parse(edge)))
        self.assertEqual(gate.run(fixture('span'))['status'],'scope')
        self.assertEqual(gate.run(fixture('precision'))['status'],'release')
