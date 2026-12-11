from dataclasses import dataclass
from fractions import Fraction
import re

from ..registry.contracts import exact, fields, name, size
from ..registry.service import Station, checksum


DIGEST = re.compile(r'[0-9a-f]{64}')
MODES = ('single','double')


def fingerprint(value,field):
    if not isinstance(value,str) or not DIGEST.fullmatch(value):
        raise ValueError(f'invalid {field} digest')
    return value


@dataclass(frozen=True,slots=True)
class Card:
    code: str
    campaign: str
    cohort: str
    station: Station
    policy: str
    support: int
    source: str
    scope: tuple | None = None
    precision: Fraction | None = None
    route: str | None = None

    @classmethod
    def parse(cls,raw):
        base = ('code','campaign','cohort','station','policy','support','source')
        spatial = isinstance(raw,dict) and 'route' in raw
        fields(raw,base+('scope','precision','route') if spatial else base,'release card')
        policy = raw['policy']
        if policy not in MODES:
            raise ValueError('release policy must be single or double')
        station = Station.parse(raw['station'])
        authorization = cls.authorization(raw,station.width) if spatial else (None,None,None)
        return cls(name(raw['code'],'card code'),name(raw['campaign'],'campaign'),name(raw['cohort'],'cohort'),
                   station,policy,size(raw['support'],'support',1,2000),
                   fingerprint(raw['source'],'reference evidence'),*authorization)

    @staticmethod
    def authorization(raw,width):
        scope = raw['scope']
        if not isinstance(scope,list) or len(scope)!=2:
            raise ValueError('invalid spatial authority')
        left,right = (size(pos,'authority endpoint',0,width) for pos in scope)
        precision = exact(raw['precision'],'placement precision')
        route = raw['route']
        if left>=right or not 0<precision<=1 or route not in ('unmodified','outside','corrected'):
            raise ValueError('invalid spatial authority')
        if (route=='corrected' and (precision!=exact('1/2','precision') or (left,right)!=(0,width))) or (route!='corrected' and precision!=1):
            raise ValueError('precision or scope disagrees with the shaping process')
        return (left,right),precision,route

    def material(self):
        body = {'code':self.code,'campaign':self.campaign,'cohort':self.cohort,'station':self.station.material(),
                'policy':self.policy,'support':self.support,'source':self.source}
        if self.scope is not None:
            body.update(scope=list(self.scope),precision=str(self.precision),route=self.route)
        return body

    def summary(self):
        result = {'code':self.code,'line':self.station.line,'policy':self.policy,'guard':str(self.station.guard),
                'reference_population':self.support,'source':self.source}
        if self.scope is not None:
            result.update(scope=list(self.scope),precision=str(self.precision),route=self.route)
        return result


def seal(card):
    content = card.material()
    return {'card':content,'digest':checksum(content)}


def unseal(raw):
    fields(raw,('card','digest'),'sealed release card')
    card = Card.parse(raw['card'])
    if fingerprint(raw['digest'],'release card')!=checksum(card.material()):
        raise ValueError('release card digest mismatch')
    return card
