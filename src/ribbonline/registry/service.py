import json
from hashlib import sha256
from pathlib import Path

from .session import Campaign, Station


def wire(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')


def checksum(value):
    return sha256(wire(value)).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def description(file):
    campaign = Campaign.parse(read(file))
    return {'campaign':campaign.campaign,'station':campaign.station.material(),'strips':len(campaign.population()),
            'cohorts':{key:len(items) for key,items in campaign.cohorts.items()},'sha256':checksum(campaign.material())}


def compare(first,second):
    start,end = [Campaign.parse(read(path)) for path in (first,second)]
    old,new = start.owners(),end.owners()
    both = set(old)&set(new)
    changed = [{'strip':key,'before':old[key],'after':new[key]} for key in sorted(both) if old[key]!=new[key]]
    return {'campaigns':[start.campaign,end.campaign],'same_line':start.station.line==end.station.line,
            'same_release_tolerance':start.station.guard==end.station.guard,'moved':changed,
            'removed':sorted(old.keys()-new.keys()),'added':sorted(new.keys()-old.keys())}


def population_file(file):
    campaign = Campaign.parse(read(file))
    all_strips = campaign.population()
    groups = campaign.owners()
    membership = [{'order':index,'strip':key,'cohort':groups[key]} for index,key in enumerate(all_strips)]
    return {'campaign':campaign.campaign,'line':campaign.station.line,'population':membership}


def scope(file,cohort):
    from .contracts import name

    campaign = Campaign.parse(read(file))
    if name(cohort,'cohort') not in campaign.cohorts:
        raise ValueError('unknown reference cohort')
    body = campaign.material()
    subjects = body['cohorts'][cohort]
    return {'cohort':cohort,'station':body['station'],'references':subjects,'population_sha256':checksum(subjects),
            'campaign_sha256':checksum(body)}


def station_change(first,second):
    left,right = [Campaign.parse(read(path)).station for path in (first,second)]
    x,y = left.material(),right.material()
    return {'line_match':left.line==right.line,'width_change':right.width-left.width,
            'changed':{key:{'from':x[key],'to':y[key]} for key in x if x[key]!=y[key]}}


def move_check(first,second):
    previous,current = [Campaign.parse(read(file)) for file in (first,second)]
    fixed,proposed = previous.owners(),current.owners()
    incoming,outgoing = {},{}
    for key in fixed.keys()|proposed.keys():
        begin,end = fixed.get(key),proposed.get(key)
        if begin==end:
            continue
        if begin is not None:
            outgoing.setdefault(begin,[]).append(key)
        if end is not None:
            incoming.setdefault(end,[]).append(key)
    changes = []
    retained = [strip for strip in fixed if strip in proposed and fixed[strip]==proposed[strip]]
    moved = sorted(key for key in fixed.keys()&proposed.keys() if fixed[key]!=proposed[key])
    for cohort in sorted(previous.cohorts.keys()|current.cohorts.keys()):
        added = sorted(incoming.get(cohort,[]))
        removed = sorted(outgoing.get(cohort,[]))
        changes.append({'cohort':cohort,'added':added,'removed':removed,'changed':bool(added or removed),
                        'before_count':len(previous.cohorts.get(cohort,())),
                        'after_count':len(current.cohorts.get(cohort,()))})
    return {'campaigns':[previous.campaign,current.campaign],'same_station':previous.station==current.station,
            'changes':changes,'retained_count':len(retained),'moved':moved,'same_reference_scope':all(not item['changed'] for item in changes)}
