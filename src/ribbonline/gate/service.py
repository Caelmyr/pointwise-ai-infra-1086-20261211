from fractions import Fraction

from ..aperture.service import Strip, per_exposure_check
from ..registry.contracts import fields, name
from ..registry.service import checksum
from ..release.service import unseal
from .journal import Journal


def decide(card,strip,screen=per_exposure_check):
    if card.scope is not None:
        if not card.scope[0]<=strip.target[0]<strip.target[1]<=card.scope[1]:
            return {'status':'scope','missing_rounds':[],'missing_bands':[],'residual':None}
        if card.precision<strip.precision:
            return {'status':'precision','missing_rounds':[],'missing_bands':[],'residual':None}
    rounds = ('a',) if card.policy=='single' else ('a','b')
    missed = [key for key in rounds if key not in strip.exposures]
    if missed:
        return {'status':'repeat','missing_rounds':missed,'missing_bands':[],'residual':None}
    gaps = screen(strip,rounds)
    if gaps:
        bands = [{'round':slot,'missing':[list(row) for row in lost]} for slot,lost in sorted(gaps.items())]
        return {'status':'coverage','missing_rounds':[],'missing_bands':bands,'residual':None}
    residual = sum((strip.exposures[code].residual for code in rounds),Fraction())/len(rounds)
    return {'status':'release' if abs(residual)<=card.station.guard else 'threshold',
            'missing_rounds':[],'missing_bands':[],'residual':str(residual)}


class Gate:
    def __init__(self,path):
        self.journal = Journal(path)

    def install(self,shift,envelope):
        name(shift,'shift')
        card = unseal(envelope)
        with self.journal.transact(True) as db:
            self.journal.install(db,shift,envelope)
        return {'shift':shift,'digest':envelope['digest'],**card.summary()}

    def inspect(self,shift):
        name(shift,'shift')
        with self.journal.transact() as db:
            data = self.journal.adopted(db,shift)
        return {'shift':shift,'digest':data['digest'],**unseal(data).summary()}

    def run(self,request,screen=per_exposure_check,*,rescan=False):
        fields(request,('shift','line','item'),'conveyor submission')
        shift = name(request['shift'],'shift')
        line = name(request['line'],'line')
        with self.journal.transact(True) as db:
            envelope = self.journal.adopted(db,shift)
            card = unseal(envelope)
            if line!=card.station.line:
                raise ValueError('production line does not match the release card')
            item = Strip.parse(request['item'],card.station.width)
            stamp = checksum(item.material())
            observed = self.journal.get(db,shift,item.key)
            if observed and observed[0]==stamp:
                return observed[1]
            historical = self.journal.by_stamp(db,shift,item.key,stamp) if observed else None
            if historical is not None:
                return historical
            if rescan:
                if not observed or observed[1]['status'] not in ('repeat','coverage'):
                    raise ValueError('only an open optical evidence hold can be rescanned')
                before = observed[1]
                if list(item.target)!=before['required']:
                    raise ValueError('rescan changed the required physical window')
                origin = {key:view.source for key,view in item.exposures.items()}
                if origin==before['capture_ids']:
                    raise ValueError('rescan requires a new optical capture identity')
            elif observed:
                raise ValueError('changed evidence requires the rescan route')
            choice = decide(card,item,screen)
            identity = checksum([line,shift,item.key,envelope['digest'],stamp])
            row = {'shift':shift,'strip':item.key,'line':line,'policy':card.policy,'card_sha256':envelope['digest'],
                   'capture_sha256':stamp,'required':list(item.target),'evidence_rounds':sorted(item.exposures),
                   'capture_ids':{key:view.source for key,view in item.exposures.items()},
                   'ticket':'pass-'+identity[:24] if choice['status']=='release' else None,**choice}
            if card.scope is not None:
                row.update(authorized=list(card.scope),precision=str(card.precision),required_precision=str(item.precision),route=card.route)
            self.journal.commit(db,shift,item.key,stamp,row,observed)
        return row

    def lanes(self,shift):
        name(shift,'shift')
        with self.journal.transact() as db:
            self.journal.adopted(db,shift)
            tickets = self.journal.tickets(db,shift)
            decisions = self.journal.decisions(db,shift)
        return {'shift':shift,'through':tickets,'repeat':[row for row in decisions if row['status']=='repeat'],
                'retained':[row for row in decisions if row['status'] in ('coverage','threshold','scope','precision')]}

    def entry(self,shift,strip):
        name(shift,'shift')
        name(strip,'strip')
        with self.journal.transact() as db:
            self.journal.adopted(db,shift)
            row = self.journal.get(db,shift,strip)
        if row is None:
            raise ValueError('unknown conveyor item')
        return row[1]

    def tally(self,shift):
        from collections import Counter

        name(shift,'shift')
        with self.journal.transact() as db:
            card = self.journal.adopted(db,shift)
            entries = self.journal.decisions(db,shift)
            through = self.journal.tickets(db,shift)
        totals = Counter(row['status'] for row in entries)
        released = {row['strip']:row['ticket'] for row in entries if row['status']=='release'}
        if released!={row['strip']:row['ticket'] for row in through}:
            raise ValueError('conveyor tickets do not reconcile with decision ledger')
        return {'shift':shift,'card_sha256':card['digest'],'counts':dict(sorted(totals.items())),'reviews':len(entries)}

    def history(self,shift,strip):
        name(shift,'shift')
        name(strip,'strip')
        with self.journal.transact() as db:
            self.journal.adopted(db,shift)
            review = self.journal.history(db,shift,strip)
        return {'shift':shift,'strip':strip,'entries':review}
