from math import ceil
from statistics import median
from time import perf_counter_ns

from ..intake.service import collect, inventory
from ..registry.contracts import size
from ..study.service import audit, support
from .cases import collision, mirror, population, remove, slices


def distribution(values):
    series = sorted(values)
    if not series:
        raise ValueError('expected at least one timing')
    return {'min_ns':series[0],'p50_ns':int(median(series)),'p95_ns':series[ceil(len(series)*.95)-1],'top_ns':series[-1]}


def benchmark(seed,count,pages,repeat):
    size(repeat,'repeat',1,30)
    contract,packets = population(seed,count,pages,'reverse')
    parsed,reported = [],[]
    for run in range(repeat):
        delivery = mirror(packets) if run%2 else packets
        start = perf_counter_ns()
        snapshot = collect(contract,delivery)
        sealed = perf_counter_ns()
        studied = audit(snapshot,'warm')
        done = perf_counter_ns()
        parsed.append(sealed-start)
        reported.append(done-sealed)
    stats = {'records':len(snapshot.exposures),'pages':len(snapshot.pages),'paired':len(studied['support']['paired']),
            'repeat':repeat,'source':studied['evidence_sha256'],'intake':distribution(parsed),'study':distribution(reported)}
    return {**stats,'summary':timings_report(stats)}


def violations(seed,count,pages):
    plan,packets = population(seed,count,pages,'reverse')
    original = collect(plan,packets)
    reordered = collect(plan,[*mirror(packets),packets[0]])
    key = plan.population()[0]
    gap = collect(plan,remove(packets,key,'b'))
    error = None
    try:
        collect(plan,[*packets,collision(packets)])
    except ValueError as failure:
        error = str(failure)
    return {'source_stable':reordered.source('warm')==original.source('warm'),
            'page_count_stable':len(reordered.pages)==len(original.pages),'rejected':error,
            'missing_b':support(gap,'warm')['one_exposure']['a'],'eligible_incomplete':audit(gap,'warm')['double_eligible']}


def grid(seed,count,pages):
    plan,baseline = population(seed,count,pages,'reverse')
    original = collect(plan,baseline)
    source = original.source('warm')
    layouts = []
    for n in range(1,pages+1):
        route = collect(plan,slices(baseline,n))
        report = inventory(route)['cohorts'][0]
        layouts.append({'pages':len(route.pages),'same_population':report['expected_per_channel']==count,
                        'support':report['paired'],'same_source':report['sha256']==source})
    return {'campaign':plan.campaign,'source':source,'layouts':layouts}


def exposure_replay(seed,count,pages):
    from ..study.service import compare

    first,reverse_pages = population(seed,count,pages,'reverse')
    second,flat_pages = population(seed,count,pages,'flat')
    reverse = collect(first,reverse_pages)
    steady = collect(second,flat_pages)
    output = compare(reverse,steady,'warm')
    output['plans_match'] = first.material()==second.material()
    output['sources'] = [reverse.source('warm'),steady.source('warm')]
    output['copies'] = [len(reverse.exposures),len(steady.exposures)]
    return output


def missing_grid(seed,count,pages):
    plan,packets = population(seed,count,pages,'reverse')
    targets = plan.population()[:min(8,count)]
    rows = []
    for item in targets:
        subset = remove(packets,item,'b')
        collected = collect(plan,subset)
        view = support(collected,'warm')
        rows.append({'removed':item,'one_capture':view['one_exposure']['a'],'pairs':len(view['paired']),
                     'same_members':len(collected.members('warm'))==count})
    return {'campaign':plan.campaign,'rows':rows}


def replica_grid(seed,count,pages):
    from ..intake.service import shared_pages
    from .cases import replicas

    campaign,delivery = population(seed,count,pages,'reverse')
    original = collect(campaign,delivery)
    frozen = original.source('warm')
    rows = []
    for copies in (1,min(2*count,4),min(2*count,8)):
        duplicate = replicas(delivery,copies)
        noisy = collect(campaign,[*duplicate,*mirror(delivery)])
        result = shared_pages(noisy,'warm')
        rows.append({'added_pages':len(duplicate),'digest_unchanged':noisy.source('warm')==frozen,
                     'distinct_replicas':result['distinct_replicas'],'credited_exposures':len(noisy.exposures)})
    return {'source':frozen,'exposures':len(original.exposures),'runs':rows}


def timings_report(data):
    phases = ('intake','study')
    medians = {phase:data[phase]['p50_ns'] for phase in phases}
    combined = sum(medians.values())
    weakest = max(phases,key=medians.__getitem__)
    return {'p50_combined_ns':combined,'slowest_phase':weakest,
            'p95_bound_ns':sum(data[phase]['p95_ns'] for phase in phases)}
