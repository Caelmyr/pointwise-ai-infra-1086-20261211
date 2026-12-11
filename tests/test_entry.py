import json
import os
import subprocess
import sys

from ribbonline.__main__ import arguments, dispatch
from ribbonline.httpd import response
from ribbonline.registry.service import wire
from support import EXAMPLES, PLAN, StoreTest, fixture


class TestEntry(StoreTest):
    def invoke(self,*tokens,work=None):
        args = ['--work',str(work or self.root),*map(str,tokens)]
        return dispatch(arguments().parse_args(args))

    def test_fresh_cli_process_demo_reads_real_durable_pass(self):
        project = EXAMPLES.parent
        env = {**os.environ,'PYTHONPATH':str(project/'src'),'PYTHONDONTWRITEBYTECODE':'1'}
        cmd = [sys.executable,'-m','ribbonline','--work',str(self.root),'demo']
        complete = subprocess.run(cmd,cwd=project,env=env,capture_output=True,check=True,text=True)
        stored = json.loads(complete.stdout)
        self.assertEqual(stored,self.invoke('demo'))
        self.assertEqual(stored['entry'],self.invoke('receipt','training','fresh'))
        self.assertEqual(stored['through'][0]['ticket'],stored['entry']['ticket'])

    def test_diagnosis_routes_report_known_reference_support(self):
        files = [PLAN,EXAMPLES/'reference-a.json',EXAMPLES/'reference-tail.json']
        self.assertEqual(self.invoke('scope',PLAN,'gloss')['references'],['s1','s2','s3','s4'])
        self.assertEqual(self.invoke('capture-plan','gloss',*files)['counts']['b'],3)
        self.assertEqual(self.invoke('readouts','gloss',*files)['exposures']['a']['energy'],'5')
        self.assertEqual(self.invoke('support','gloss',*files)['paired'],['s4'])
        self.assertFalse(self.invoke('audit','gloss',*files)['complete'])
        self.assertEqual(self.invoke('cohorts',*files)['cohorts'][0]['a_only'],3)

    def test_foreign_work_directory_can_adopt_correct_portable_card(self):
        packet = self.invoke('publish','outer','single','gloss',PLAN,EXAMPLES/'reference-a.json')
        path = self.root/'card.json'
        path.write_bytes(wire(self.invoke('export','outer')))
        installed = self.root/'remote'
        self.assertEqual(self.invoke('cards',work=installed)['cards'],[])
        self.assertEqual(self.invoke('import',path,work=installed),packet)
        self.assertEqual(self.invoke('install','training','outer',work=installed)['line'],'silver')
        fresh = self.invoke('review',EXAMPLES/'fresh.json',work=installed)
        self.assertEqual(fresh['policy'],'single')
        self.assertEqual(self.invoke('through','training',work=installed)['through'][0]['ticket'],fresh['ticket'])
        self.assertEqual(self.invoke('tally','training',work=installed)['counts'],{'release':1})

    def test_dashboard_reads_the_same_status_and_unique_receipt(self):
        material = self.install()
        passed = self.gate.run(fixture('fresh'))
        routes = {'/healthz':('ribbonline','ready'),'/shift?shift=training':('digest',material['digest']),
                  '/receipt?shift=training&strip=fresh':('ticket',passed['ticket']),
                  '/through?shift=training':('through',[{'strip':'fresh','ticket':passed['ticket']}])}
        for url,(field,value) in routes.items():
            with self.subTest(url=url):
                status,body = response(self.cards,self.gate,url)
                self.assertEqual(status,200)
                self.assertEqual(body[field],value)
        self.assertEqual(response(self.cards,self.gate,'/through?shift=training&shift=other')[0],400)
        self.assertEqual(response(self.cards,self.gate,'/void')[0],404)

    def test_contact_report_accepts_portable_card_while_diagnostic_remains_separate(self):
        self.invoke('publish','one','single','gloss',PLAN,EXAMPLES/'reference-a.json')
        ledger = self.invoke('contact-sheet','one',EXAMPLES/'edge.json')
        self.assertEqual(ledger['seen_by_two'],2)
        self.assertEqual(ledger['seen_by_one'],2)
        digest = self.invoke('export-many','one')
        self.assertEqual(digest['manifest'][0]['code'],'one')
        by_cohort = self.invoke('grouped-cards')['references']
        self.assertEqual(by_cohort[0]['cohort'],'gloss')
        self.assertEqual(by_cohort[0]['line'],'silver')

    def test_rescan_bridge_uses_latest_capture_and_preserves_historical_view(self):
        self.invoke('publish','stable','double','gloss',PLAN,EXAMPLES/'reference-a.json',EXAMPLES/'reference-b.json')
        self.invoke('install','training','stable')
        held = self.invoke('review',EXAMPLES/'fresh.json')
        self.assertEqual(held['status'],'repeat')
        updated = fixture('fresh')
        updated['item']['exposures']['b']={'source':'next-b','residual':'3/2','spans':[[2,6]]}
        item = self.root/'updated.json'
        item.write_bytes(wire(updated))
        release = self.invoke('rescan',item)
        self.assertEqual(release['residual'],'5/4')
        self.assertEqual(release['status'],'release')
        self.assertEqual(self.invoke('receipt-history','training','fresh')['entries'],[held,release])
        self.assertEqual(self.invoke('single-preview','stable',item)['source'],'fresh-a')
        compare = self.invoke('coverage-diff','stable',EXAMPLES/'fresh.json',item)
        self.assertEqual(compare['coverage_changes'],[{'span':[2,6],'expired':[],'entered':['b']}])
