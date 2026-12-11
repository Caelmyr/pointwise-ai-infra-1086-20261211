from fractions import Fraction

from ribbonline.registry.contracts import exact, fields, name, names, round_code, size
from ribbonline.registry.service import Campaign, Station, checksum, compare, description, population_file, scope, station_change, wire
from support import PLAN, StoreTest, fixture


class TestRegistry(StoreTest):
    def test_station_exact_guard_and_boolean_width(self):
        phase = Station.parse({'line':'desk','guard':'3/2','width':15})
        self.assertEqual(phase.guard,Fraction(3,2))
        self.assertEqual(phase.material()['guard'],'3/2')
        with self.assertRaisesRegex(ValueError,'width must'):
            Station.parse({'line':'desk','guard':1,'width':True})

    def test_reject_nonpositive_guard_and_inexact_tokens(self):
        with self.assertRaisesRegex(ValueError,'positive'):
            Station.parse({'line':'desk','guard':0,'width':1})
        for value in (True,0.2,'2e2','1/0','3/02'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError,'invalid exact'):
                exact(value,'score')

    def test_names_and_rounds_have_clear_contracts(self):
        self.assertEqual(names(['x','y'],'key',2),('x','y'))
        self.assertEqual(round_code('a'),'a')
        with self.assertRaisesRegex(ValueError,'exposure must'):
            round_code('first')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            names(['x','x'],'key',3)
        with self.assertRaisesRegex(ValueError,'invalid strip'):
            name('../wide','strip')

    def test_reference_population_cannot_cross_cohorts(self):
        raw = fixture('reference-plan')
        raw['cohorts']['other'] = ['s1','s5']
        with self.assertRaisesRegex(ValueError,'multiple cohorts'):
            Campaign.parse(raw)
        with self.assertRaisesRegex(ValueError,'invalid record fields'):
            fields({'x':1,'k':2},('x',),'record')

    def test_scope_hashes_normalized_reference_object_and_order(self):
        result = scope(PLAN,'gloss')
        self.assertEqual(result['references'],['s1','s2','s3','s4'])
        self.assertEqual(result['campaign_sha256'],description(PLAN)['sha256'])
        self.assertEqual(result['population_sha256'],checksum(result['references']))
        listing = population_file(PLAN)['population']
        self.assertEqual(listing[3],{'order':3,'strip':'s4','cohort':'gloss'})
        with self.assertRaisesRegex(ValueError,'unknown reference cohort'):
            scope(PLAN,'absent')

    def test_plan_comparison_detects_role_and_station_changes(self):
        data = fixture('reference-plan')
        data['cohorts'] = {'gloss':['s2','s3'],'matte':['s4','s5']}
        data['station']['width']=12
        data['station']['guard']='3/2'
        new = self.root/'new.json'
        new.write_bytes(wire(data))
        report = compare(PLAN,new)
        self.assertEqual(report['moved'],[{'strip':'s4','before':'gloss','after':'matte'}])
        self.assertEqual((report['removed'],report['added']),(['s1'],['s5']))
        self.assertFalse(report['same_release_tolerance'])
        self.assertTrue(report['same_line'])
        delta = station_change(PLAN,new)
        self.assertEqual(delta['width_change'],4)
        self.assertEqual(delta['changed']['guard'],{'from':'2','to':'3/2'})

    def test_exact_integer_range_and_ambiguous_wire(self):
        self.assertEqual(size(3,'count',1,3),3)
        with self.assertRaisesRegex(ValueError,'count must'):
            size(4,'count',1,3)
        left,right = {'a':['b','a'],'z':3},{'z':3,'a':['b','a']}
        self.assertEqual(wire(left),wire(right))
        self.assertNotEqual(checksum(left),checksum({'a':['a','b'],'z':3}))

    def test_population_contract_review_attributes_entries_and_departures(self):
        from ribbonline.registry.service import move_check

        old = fixture('reference-plan')
        new = {**old,'cohorts':{'gloss':['s1','s3','s5'],'matte':['s2']}}
        file = self.root/'new.json'
        file.write_bytes(wire(new))
        approved = move_check(PLAN,file)
        self.assertFalse(approved['same_reference_scope'])
        self.assertTrue(approved['same_station'])
        self.assertEqual(approved['moved'],['s2'])
        self.assertEqual(approved['retained_count'],2)
        self.assertEqual(approved['changes'][0]['added'],['s5'])
        self.assertEqual(approved['changes'][0]['removed'],['s2','s4'])
        self.assertEqual(approved['changes'][1]['after_count'],1)
        self.assertTrue(move_check(PLAN,PLAN)['same_reference_scope'])
