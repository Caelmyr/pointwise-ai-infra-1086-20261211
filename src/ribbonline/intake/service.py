from dataclasses import dataclass

from ..registry.contracts import ROUNDS, name
from ..registry.service import Campaign, checksum, read
from .records import Capture
from .track import load_track


@dataclass(frozen=True,slots=True)
class Snapshot:
    campaign: Campaign
    exposures: dict
    attribution: dict
    pages: dict

    def source(self,cohort):
        strips = self.members(cohort)
        eligible = [sample.material() for key,sample in sorted(self.exposures.items()) if key[0] in strips]
        return checksum({'campaign':self.campaign.campaign,'station':self.campaign.station.material(),'cohort':cohort,
                         'members':list(strips),'exposures':eligible})

    def members(self,cohort):
        if name(cohort,'cohort') not in self.campaign.cohorts:
            raise ValueError('unknown reference cohort')
        return self.campaign.cohorts[cohort]

    def channels(self,cohort):
        return {channel:{strip:self.exposures[strip,channel] for strip in self.members(cohort)
                         if (strip,channel) in self.exposures} for channel in ROUNDS}


def collect(campaign,raw_pages):
    pages = {}
    for raw in raw_pages:
        page = Capture.decode(raw)
        if page.campaign!=campaign.campaign:
            raise ValueError('page belongs to another campaign')
        if pages.setdefault(page.page,page)!=page:
            raise ValueError('capture page changed during retry')
    known = set(campaign.population())
    readings,proofs,takes = {},{},{}
    for page in sorted(pages.values(),key=lambda item:item.page):
        for item in page.records:
            if item.strip not in known:
                raise ValueError('exposure is outside registered reference strips')
            key = (item.strip,item.channel)
            if takes.setdefault(item.take,key)!=key:
                raise ValueError('capture identity was reused for another reference exposure')
            if readings.setdefault(key,item)!=item:
                raise ValueError('conflicting reference exposure')
            proofs.setdefault(key,set()).add(page.page)
    return Snapshot(campaign,readings,proofs,pages)


def from_files(plan,captures):
    return collect(Campaign.parse(read(plan)),[read(path) for path in captures])


def inventory(snapshot):
    rows = []
    for cohort in snapshot.campaign.cohorts:
        view = snapshot.channels(cohort)
        rows.append({'cohort':cohort,'expected_per_channel':len(snapshot.members(cohort)),
                     'a':len(view['a']),'b':len(view['b']),'paired':len(view['a'].keys()&view['b'].keys()),
                     'missing':{slot:[item for item in snapshot.members(cohort) if item not in view[slot]] for slot in ROUNDS},
                     'sha256':snapshot.source(cohort)})
    return {'campaign':snapshot.campaign.campaign,'pages':len(snapshot.pages),'cohorts':rows}


def trace(snapshot,strip):
    if name(strip,'strip') not in snapshot.campaign.owners():
        raise ValueError('unknown reference strip')
    sources = []
    for channel in ROUNDS:
        key = (strip,channel)
        if key in snapshot.exposures:
            sources.append({**snapshot.exposures[key].material(),'pages':sorted(snapshot.attribution[key])})
    return {'strip':strip,'cohort':snapshot.campaign.owners()[strip],'evidence':sources}


def page_report(snapshot):
    result = []
    for key,page in sorted(snapshot.pages.items()):
        identities = {(item.strip,item.channel) for item in page.records}
        result.append({'page':key,'records':len(page.records),'unique_exposures':len(identities),
                       'cross_page_replicas':sum(len(snapshot.attribution[token])>1 for token in identities),
                       'sha256':page.digest()})
    return {'campaign':snapshot.campaign.campaign,'pages':result}


def absent_capture_plan(snapshot,cohort):
    observed = snapshot.channels(cohort)
    schedule = {slot:[] for slot in ROUNDS}
    for priority,strip in enumerate(snapshot.members(cohort)):
        for slot in ROUNDS:
            if strip in observed[slot]:
                continue
            other = 'b' if slot=='a' else 'a'
            first = observed[other].get(strip)
            schedule[slot].append({'strip':strip,'position':priority,'other_take':first.take if first else None})
    return {'campaign':snapshot.campaign.campaign,'cohort':cohort,'open_exposures':schedule,
            'counts':{slot:len(items) for slot,items in schedule.items()}}


def evidence_diff(left,right,cohort):
    before = left.channels(cohort)
    after = right.channels(cohort)
    facts = {}
    for slot in ROUNDS:
        x,y = before[slot],after[slot]
        entered = sorted(y.keys()-x.keys())
        exited = sorted(x.keys()-y.keys())
        replaced = [{'strip':key,'before':x[key].material(),'after':y[key].material()}
                    for key in sorted(x.keys()&y.keys()) if x[key]!=y[key]]
        facts[slot] = {'entered':entered,'exited':exited,'replaced':replaced}
    return {'cohort':cohort,'sources':[left.source(cohort),right.source(cohort)],'change':facts}


def shared_pages(snapshot,cohort):
    targets = set(snapshot.members(cohort))
    repeats = []
    copies = 0
    for key,pages in sorted(snapshot.attribution.items()):
        if key[0] not in targets or len(pages)<2:
            continue
        item = snapshot.exposures[key]
        extra = len(pages)-1
        copies+=extra
        repeats.append({'strip':item.strip,'channel':item.channel,'take':item.take,'original_and_copies':sorted(pages)})
    return {'campaign':snapshot.campaign.campaign,'cohort':cohort,'distinct_replicas':len(repeats),
            'additional_pages':copies,'replicas':repeats}
