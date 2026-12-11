import argparse
from pathlib import Path
import sqlite3
import sys

from .registry.service import read, wire


FILES = {'plan':('file',),'plan-diff':('first','second'),'population':('file',),'scope':('file','cohort'),'station-diff':('first','second'),'population-diff':('first','second'),
         'evidence-diff':('plan','cohort','first','second'),'review':('file',),
         'rescan':('file',),'receipt-history':('shift','strip'),'install':('shift','code'),'import':('file',),'export':('code',),'card-diff':('first','second'),
         'through':('shift',),'shift':('shift',),'receipt':('shift','strip'),'inspect-strip':('code','file'),
         'coverage-diff':('code','first','second'),'single-preview':('code','file'),'card-scope':('line','cohort'),
         'contact-sheet':('code','file'),'tally':('shift',),'grouped-cards':(),
         'cards':(),'serve':(),'demo':()}
SCANS = {'intake':(),'pages':(),'trace':('strip',),'readouts':('cohort',),'support':('cohort',),
         'audit':('cohort',),'exceptions':('cohort',),'tolerances':('cohort',),'cohorts':(),
         'capture-plan':('cohort',),'replicas':('cohort',),'transitions':('cohort',),'cdf':('cohort',),'publish':('code','policy','cohort')}


def arguments():
    root = argparse.ArgumentParser(description='RibbonLine reference exposure and conveyor decision workbench')
    root.add_argument('--work',type=Path,default=Path('.ribbonline'))
    commands = root.add_subparsers(dest='verb',required=True)
    for name,positions in FILES.items():
        parser = commands.add_parser(name)
        for field in positions:
            parser.add_argument(field)
        if name=='serve':
            parser.add_argument('--host',default='127.0.0.1')
            parser.add_argument('--port',type=int,default=8080)
        if name=='demo':
            parser.add_argument('--examples',type=Path,default=Path('examples'))
    commands.add_parser('export-many').add_argument('codes',nargs='+')
    for name,positions in SCANS.items():
        parser = commands.add_parser(name)
        for field in positions:
            parser.add_argument(field)
        parser.add_argument('plan',type=Path)
        parser.add_argument('captures',type=Path,nargs='+')
    for name in ('track-audit','track-publish'):
        parser = commands.add_parser(name)
        if name=='track-publish':
            parser.add_argument('code')
            parser.add_argument('--route',choices=('unmodified','outside','corrected'),default='unmodified')
        parser.add_argument('plan',type=Path)
        parser.add_argument('captures',type=Path,nargs='+')
    for name in ('bench','fault-replay','layout-grid','exposure-replay','missing-grid','replica-grid'):
        parser = commands.add_parser(name)
        parser.add_argument('--seed',type=int,default=27)
        parser.add_argument('--strips',type=int,default=32)
        parser.add_argument('--pages',type=int,default=4)
        if name=='bench':
            parser.add_argument('--repeat',type=int,default=3)
    return root


def examine(args,snapshot):
    from .intake import service as captures
    from .study import service as study

    operation = {'intake':lambda:captures.inventory(snapshot),'pages':lambda:captures.page_report(snapshot),
                 'trace':lambda:captures.trace(snapshot,args.strip),'readouts':lambda:study.readouts(snapshot,args.cohort),
                 'support':lambda:study.support(snapshot,args.cohort),'audit':lambda:study.audit(snapshot,args.cohort),
                 'exceptions':lambda:study.exceptions(snapshot,args.cohort),
                 'tolerances':lambda:study.tolerance_ledger(snapshot,args.cohort),'cohorts':lambda:study.cohort_matrix(snapshot),
                 'capture-plan':lambda:captures.absent_capture_plan(snapshot,args.cohort),
                 'replicas':lambda:captures.shared_pages(snapshot,args.cohort),
                 'transitions':lambda:study.drift_table(snapshot,args.cohort),'cdf':lambda:study.channel_cdf(snapshot,args.cohort)}
    return operation[args.verb]()


def demo(archive,gate,examples):
    from .intake.service import from_files
    from .release.service import publish

    snapshot = from_files(examples/'reference-plan.json',[examples/'reference-a.json'])
    adopted = publish(archive,'training-card',snapshot,'gloss','single')
    gate.install('training',adopted)
    result = gate.run(read(examples/'fresh.json'))
    return {'adopted':adopted,'entry':result,'through':gate.lanes('training')['through']}


def dispatch(args):
    cmd = args.verb
    if cmd in ('track-audit','track-publish'):
        from .intake.service import load_track
        from .release.service import Cards, publish_spatial
        from .study.service import certify

        track = load_track(args.plan,args.captures)
        if cmd=='track-audit':
            return certify(track)
        return publish_spatial(Cards(args.work/'cards'),args.code,track,args.route)
    if cmd in SCANS and cmd!='publish':
        from .intake.service import from_files

        return examine(args,from_files(args.plan,args.captures))
    if cmd in ('plan','plan-diff','population','scope','station-diff','population-diff'):
        from .registry import service

        if cmd=='plan-diff':
            return service.compare(args.first,args.second)
        if cmd=='population-diff':
            return service.move_check(args.first,args.second)
        if cmd=='station-diff':
            return service.station_change(args.first,args.second)
        if cmd=='scope':
            return service.scope(args.file,args.cohort)
        return service.description(args.file) if cmd=='plan' else service.population_file(args.file)
    if cmd in ('bench','fault-replay','layout-grid','exposure-replay','missing-grid','replica-grid'):
        from .rehearsal import service

        sample = (args.seed,args.strips,args.pages)
        if cmd=='bench':
            return service.benchmark(*sample,args.repeat)
        action = {'fault-replay':service.violations,'layout-grid':service.grid,
                  'exposure-replay':service.exposure_replay,'missing-grid':service.missing_grid,'replica-grid':service.replica_grid}
        return action[cmd](*sample)
    if cmd=='evidence-diff':
        from .intake.service import evidence_diff, from_files

        left,right = [from_files(args.plan,[path]) for path in (args.first,args.second)]
        return evidence_diff(left,right,args.cohort)
    from .aperture import service as optics
    from .gate.service import Gate
    from .intake.service import from_files
    from .release.service import Cards, by_cohort, compare, publish, select_for, unseal, verified_export

    archive = Cards(args.work/'cards')
    gate = Gate(args.work/'conveyor.sqlite')
    def strip(file):
        width = unseal(archive.get(args.code)).station.width
        return optics.Strip.parse(read(file)['item'],width)

    operations = {
        'publish':lambda:publish(archive,args.code,from_files(args.plan,args.captures),args.cohort,args.policy),
        'import':lambda:archive.put(read(args.file)),'export':lambda:archive.get(args.code),'cards':archive.summaries,
        'export-many':lambda:verified_export(archive,args.codes),'card-diff':lambda:compare(archive,args.first,args.second),'grouped-cards':lambda:by_cohort(archive),
        'contact-sheet':lambda:optics.contact_sheet(strip(args.file)),
        'coverage-diff':lambda:optics.compare_windows(strip(args.first),strip(args.second)),
        'single-preview':lambda:optics.preview_single(strip(args.file)),
        'card-scope':lambda:select_for(archive,args.line,args.cohort),
        'tally':lambda:gate.tally(args.shift),
        'inspect-strip':lambda:optics.coverage_ledger(strip(args.file)),
        'install':lambda:gate.install(args.shift,archive.get(args.code)),'review':lambda:gate.run(read(args.file)),
        'rescan':lambda:gate.run(read(args.file),rescan=True),'receipt-history':lambda:gate.history(args.shift,args.strip),
        'through':lambda:gate.lanes(args.shift),'shift':lambda:gate.inspect(args.shift),
        'receipt':lambda:gate.entry(args.shift,args.strip),'demo':lambda:demo(archive,gate,args.examples),
    }
    if cmd=='serve':
        from .httpd import serve

        serve(archive,gate,args.host,args.port)
        return None
    return operations[cmd]()


def main():
    options = arguments().parse_args()
    try:
        result = dispatch(options)
        if result is not None:
            sys.stdout.buffer.write(wire(result)+b'\n')
    except (ValueError,OSError,sqlite3.Error) as failure:
        print(str(failure),file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
