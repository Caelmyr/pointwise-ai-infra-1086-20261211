from concurrent.futures import ThreadPoolExecutor

from ribbonline.gate.service import Gate
from ribbonline.release.service import publish
from support import StoreTest, fixture, source


class TestGate(StoreTest):
    def test_single_adoption_releases_plain_production_after_reopen(self):
        envelope = self.install()
        receipt = self.gate.run(fixture('fresh'))
        self.assertEqual((receipt['status'],receipt['residual']),('release','1'))
        self.assertEqual(receipt['card_sha256'],envelope['digest'])
        outside = Gate(self.file)
        self.assertEqual(outside.entry('training','fresh'),receipt)
        self.assertEqual(outside.lanes('training')['through'],[{'strip':'fresh','ticket':receipt['ticket']}])
        self.assertEqual(outside.inspect('training')['policy'],'single')

    def test_shift_will_not_adopt_second_policy(self):
        one = self.install()
        two = publish(self.cards,'later',source(),'gloss','double')
        self.assertEqual(self.gate.install('training',one)['digest'],one['digest'])
        with self.assertRaisesRegex(ValueError,'only one adopted card'):
            self.gate.install('training',two)
        self.assertEqual(self.gate.inspect('training')['digest'],one['digest'])

    def test_threshold_distinguished_from_coverage_and_rescan_not_allowed(self):
        self.install()
        rejected = self.gate.run(fixture('flare'))
        self.assertEqual(rejected['status'],'threshold')
        self.assertEqual(rejected['residual'],'3')
        self.assertIsNone(rejected['ticket'])
        changed = fixture('flare')
        changed['item']['exposures']['a']['source']='new-a'
        changed['item']['exposures']['a']['residual']=1
        with self.assertRaisesRegex(ValueError,'only an open optical'):
            self.gate.run(changed,rescan=True)
        self.assertEqual(self.gate.lanes('training')['retained'],[rejected])

    def test_missing_second_can_rescan_with_original_window_and_read_old_state(self):
        self.install('double')
        orig = fixture('fresh')
        held = self.gate.run(orig)
        self.assertEqual(held['missing_rounds'],['b'])
        self.assertEqual(self.gate.lanes('training')['repeat'],[held])
        arrived = fixture('fresh')
        arrived['item']['exposures']['b']={'source':'fresh-b','residual':1,'spans':[[2,6]]}
        with self.assertRaisesRegex(ValueError,'requires the rescan route'):
            self.gate.run(arrived)
        actual = Gate(self.file).run(arrived,rescan=True)
        self.assertEqual(actual['status'],'release')
        self.assertEqual(self.gate.run(orig),held)
        self.assertEqual(self.gate.history('training','fresh')['entries'],[held,actual])
        self.assertEqual(self.gate.lanes('training')['repeat'],[])
        self.assertEqual(self.gate.tally('training')['counts'],{'release':1})

    def test_retry_will_not_reduce_required_window_or_relabel_existing_capture(self):
        self.install('double')
        fresh = fixture('fresh')
        self.gate.run(fresh)
        rebound = fixture('fresh')
        rebound['item']['required']=[3,5]
        with self.assertRaisesRegex(ValueError,'changed the required physical window'):
            self.gate.run(rebound,rescan=True)
        recoded = fixture('fresh')
        recoded['item']['exposures']['a']['residual']=0
        with self.assertRaisesRegex(ValueError,'new optical capture identity'):
            self.gate.run(recoded,rescan=True)
        self.assertEqual(len(self.gate.history('training','fresh')['entries']),1)

    def test_concurrent_replays_only_generate_one_ticket(self):
        self.install()
        def try_once(_):
            return Gate(self.file).run(fixture('fresh'))
        with ThreadPoolExecutor(max_workers=4) as tasks:
            replies = list(tasks.map(try_once,range(6)))
        self.assertEqual(replies,[replies[0]]*6)
        self.assertEqual(len(self.gate.lanes('training')['through']),1)
        self.assertEqual(self.gate.tally('training')['reviews'],1)

    def test_wrong_line_is_never_a_release_and_no_phantom_tickets(self):
        self.install()
        data = fixture('fresh')
        data['line']='elsewhere'
        with self.assertRaisesRegex(ValueError,'line does not match'):
            self.gate.run(data)
        self.assertEqual(self.gate.lanes('training')['through'],[])
        self.assertEqual(self.gate.tally('training')['counts'],{})
        with self.assertRaisesRegex(ValueError,'unknown conveyor item'):
            self.gate.entry('training','fresh')
