from fractions import Fraction

from .spatial import certify
from .summary import crossings, histogram, medians, moments


def readouts(snapshot,cohort):
    threshold = snapshot.campaign.station.guard
    rows = {}
    for channel,samples in snapshot.channels(cohort).items():
        values = [item.residual for item in samples.values()]
        rows[channel] = {**moments(values),**medians(values),'crossings':crossings(values,threshold),
                         'distribution':histogram(values)}
    return {'cohort':cohort,'campaign':snapshot.campaign.campaign,'exposures':rows}


def compare(left,right,cohort):
    summaries = [readouts(item,cohort)['exposures'] for item in (left,right)]
    detail = {}
    for code in summaries[0]:
        source,destination = [item[code] for item in summaries]
        detail[code] = {'equal_distribution':source['distribution']==destination['distribution'],
                        'counts':[source['count'],destination['count']],
                        'centers':[source['center'],destination['center']],
                        'energy':[source['energy'],destination['energy']]}
    return {'cohort':cohort,'identical_readouts':summaries[0]==summaries[1],'channels':detail}


def support(snapshot,cohort):
    side = snapshot.channels(cohort)
    paired = sorted(side['a'].keys()&side['b'].keys())
    partial = {channel:sorted(samples.keys()-set(paired)) for channel,samples in side.items()}
    unseen = sorted(set(snapshot.members(cohort))-side['a'].keys()-side['b'].keys())
    return {'cohort':cohort,'paired':paired,'one_exposure':partial,'unseen':unseen,'source':snapshot.source(cohort)}


def audit(snapshot,cohort):
    layout = support(snapshot,cohort)
    audits = readouts(snapshot,cohort)['exposures']
    status = bool(layout['paired']) and not layout['unseen'] and not any(layout['one_exposure'].values())
    energy_a = audits['a']['energy']
    energy_b = audits['b']['energy']
    same_energy = energy_a is not None and energy_b is not None and Fraction(energy_a)==Fraction(energy_b)
    return {'campaign':snapshot.campaign.campaign,'line':snapshot.campaign.station.line,
            'cohort':cohort,'complete':status,'readouts':audits,'support':layout,
            'double_eligible':status and audits['a']['center']==audits['b']['center'] and same_energy,
            'evidence_sha256':layout['source']}


def exceptions(snapshot,cohort):
    subjects = snapshot.members(cohort)
    threshold = snapshot.campaign.station.guard
    channels = snapshot.channels(cohort)
    records = []
    for key in subjects:
        evidence = {slot:lane[key].residual for slot,lane in channels.items() if key in lane}
        if not evidence or len(evidence)==1 or any(abs(value)>threshold for value in evidence.values()):
            records.append({'strip':key,'absent':sorted(set(channels)-evidence.keys()),
                            'outside':[slot for slot,value in evidence.items() if abs(value)>threshold],
                            'observed':{slot:str(value) for slot,value in evidence.items()}})
    return {'cohort':cohort,'guard':str(threshold),'exceptions':records}


def tolerance_ledger(snapshot,cohort):
    views = snapshot.channels(cohort)
    tolerance = snapshot.campaign.station.guard
    rows = []
    for key in snapshot.members(cohort):
        check = {}
        for round_id in views:
            item = views[round_id].get(key)
            if item is None:
                check[round_id] = None
                continue
            room = tolerance-abs(item.residual)
            check[round_id] = {'source':item.take,'headroom':str(room),'inside':room>=0}
        rows.append({'strip':key,'exposures':check})
    return {'cohort':cohort,'guard':str(tolerance),'rows':rows}


def cohort_matrix(snapshot):
    results = []
    for cohort in snapshot.campaign.cohorts:
        details = audit(snapshot,cohort)
        coverage = details['support']
        results.append({'cohort':cohort,'ready':details['complete'],'pairs':len(coverage['paired']),
                        'a_only':len(coverage['one_exposure']['a']),'b_only':len(coverage['one_exposure']['b']),
                        'unseen':len(coverage['unseen']),'legacy_eligible':details['double_eligible'],
                        'source':details['evidence_sha256']})
    return {'campaign':snapshot.campaign.campaign,'cohorts':results}


def drift_table(snapshot,cohort):
    from .summary import class_for

    channels = snapshot.channels(cohort)
    guard = snapshot.campaign.station.guard
    order = ('below','inside','above')
    grid = {first:{second:0 for second in order} for first in order}
    scope = support(snapshot,cohort)
    for strip in scope['paired']:
        left,right = (class_for(channels[key][strip].residual,guard) for key in ('a','b'))
        grid[left][right]+=1
    rows = {key:sum(counts.values()) for key,counts in grid.items()}
    columns = {key:sum(grid[first][key] for first in order) for key in order}
    agreements = sum(grid[key][key] for key in order)
    changed = len(scope['paired'])-agreements
    return {'cohort':cohort,'guard':str(guard),'paired':len(scope['paired']),'transitions':grid,
            'rows':rows,'columns':columns,'same':agreements,'changed':changed,
            'one_exposure':scope['one_exposure'],'unseen':scope['unseen']}


def channel_cdf(snapshot,cohort):
    from .summary import empirical_cdf

    channels = snapshot.channels(cohort)
    cutoff = snapshot.campaign.station.guard
    levels = (-cutoff,Fraction(),cutoff)
    reports = {}
    for channel,values in channels.items():
        eligible = [item.residual for item in values.values()]
        reports[channel] = empirical_cdf(eligible,levels)
    return {'cohort':cohort,'line':snapshot.campaign.station.line,'by_channel':reports}
