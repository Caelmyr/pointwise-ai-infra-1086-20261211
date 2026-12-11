from dataclasses import dataclass
from fractions import Fraction

from ..registry.contracts import exact, fields, name, round_code
from .bands import bands, gaps, interval, material, normalize


@dataclass(frozen=True,slots=True)
class View:
    source: str
    residual: Fraction
    spans: tuple

    @classmethod
    def parse(cls,raw,width):
        fields(raw,('source','residual','spans'),'production exposure')
        return cls(name(raw['source'],'optical capture'),exact(raw['residual'],'production residual'),bands(raw['spans'],width))

    def material(self):
        return {'source':self.source,'residual':str(self.residual),'spans':material(self.spans)}


@dataclass(frozen=True,slots=True)
class Strip:
    key: str
    target: tuple
    exposures: dict
    precision: Fraction = Fraction(1)
    explicit_precision: bool = False

    @classmethod
    def parse(cls,raw,width):
        extended = isinstance(raw,dict) and 'precision' in raw
        names = ('strip','required','exposures')
        fields(raw,(*names,'precision') if extended else names,'production strip')
        precision = exact(raw.get('precision',1),'required precision')
        if not 0<precision<=1:
            raise ValueError('required precision outside the allowed range')
        if not isinstance(raw['exposures'],dict):
            raise ValueError('production exposures must be keyed by capture round')
        views = {round_code(key):View.parse(item,width) for key,item in sorted(raw['exposures'].items())}
        if len({view.source for view in views.values()})!=len(views):
            raise ValueError('one optical capture cannot stand for both exposures')
        return cls(name(raw['strip'],'production strip'),interval(raw['required'],width),views,precision,extended)

    def material(self):
        body = {'strip':self.key,'required':list(self.target),'exposures':{key:view.material() for key,view in self.exposures.items()}}
        if self.explicit_precision:
            body['precision'] = str(self.precision)
        return body


def evidence(strip):
    return {'strip':strip.key,'required':list(strip.target),'exposures':{
        key:{**view.material(),'missing':material(gaps(strip.target,view.spans))} for key,view in strip.exposures.items()}}


def union_check(strip,selected):
    coverage = normalize(span for slot in selected for span in strip.exposures[slot].spans)
    return gaps(strip.target,coverage)


def per_exposure_check(strip,selected):
    missing = {}
    for slot in selected:
        lost = gaps(strip.target,strip.exposures[slot].spans)
        if lost:
            missing[slot] = lost
    return missing


def coverage_ledger(strip):
    channels = evidence(strip)['exposures']
    union = normalize(span for view in strip.exposures.values() for span in view.spans)
    return {'strip':strip.key,'window':list(strip.target),'channels':channels,'observed_union':material(union),
            'union_missing':material(gaps(strip.target,union))}


def contact_sheet(strip):
    from .bands import partition, widths

    regions = partition(strip.target,{key:item.spans for key,item in strip.exposures.items()})
    summary = {}
    for region in regions:
        count = len(region['channels'])
        summary[count] = summary.get(count,0)+widths([region['span']])
    return {'strip':strip.key,'required':list(strip.target),'regions':regions,
            'seen_by_zero':summary.get(0,0),'seen_by_one':summary.get(1,0),'seen_by_two':summary.get(2,0)}


def compare_windows(first,second):
    if first.key!=second.key or first.target!=second.target:
        raise ValueError('compare windows only for the same strip and required physical band')
    before = contact_sheet(first)['regions']
    after = contact_sheet(second)['regions']
    cutpoints = {point for view in (before,after) for region in view for point in region['span']}
    ordered = sorted(cutpoints)
    changes = []
    left = right = 0
    for start,end in zip(ordered,ordered[1:]):
        while before[left]['span'][1]<=start:
            left+=1
        while after[right]['span'][1]<=start:
            right+=1
        old,new = before[left]['channels'],after[right]['channels']
        if old==new:
            continue
        changes.append({'span':[start,end],'expired':sorted(set(old)-set(new)),
                        'entered':sorted(set(new)-set(old))})
    captures = {}
    for slot in sorted(first.exposures.keys()|second.exposures.keys()):
        x,y = first.exposures.get(slot),second.exposures.get(slot)
        old = x.source if x else None
        new = y.source if y else None
        if old!=new:
            captures[slot] = {'from':old,'to':new}
    return {'strip':first.key,'required':list(first.target),'coverage_changes':changes,'capture_changes':captures}


def preview_single(strip):
    visits = evidence(strip)['exposures']
    if 'a' not in visits:
        return {'strip':strip.key,'supported':False,'reason':'first capture missing','missing':[]}
    missing = visits['a']['missing']
    return {'strip':strip.key,'supported':not missing,'reason':'first capture complete' if not missing else 'first capture incomplete',
            'missing':missing,'source':visits['a']['source']}
