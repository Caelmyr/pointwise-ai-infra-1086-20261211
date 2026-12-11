from dataclasses import dataclass
from fractions import Fraction

from .contracts import exact, fields, name, names, size


@dataclass(frozen=True,slots=True)
class Station:
    line: str
    guard: Fraction
    width: int

    @classmethod
    def parse(cls,raw):
        fields(raw,('line','guard','width'),'physical work cell')
        limit = exact(raw['guard'],'release tolerance')
        if limit<=0:
            raise ValueError('release tolerance must be positive')
        return cls(name(raw['line'],'line'),limit,size(raw['width'],'width',1,100000))

    def material(self):
        return {'line':self.line,'guard':str(self.guard),'width':self.width}


@dataclass(frozen=True,slots=True)
class Campaign:
    campaign: str
    station: Station
    cohorts: dict

    @classmethod
    def parse(cls,raw):
        fields(raw,('campaign','station','cohorts'),'reference campaign')
        cohorts = raw['cohorts']
        if not isinstance(cohorts,dict) or not 1<=len(cohorts)<=32:
            raise ValueError('reference campaign needs 1 to 32 cohorts')
        parsed = {name(key,'cohort'):names(value,'reference strip',2000) for key,value in sorted(cohorts.items())}
        if sum(map(len,parsed.values()))!=len({token for items in parsed.values() for token in items}):
            raise ValueError('a reference strip cannot belong to multiple cohorts')
        return cls(name(raw['campaign'],'campaign'),Station.parse(raw['station']),parsed)

    def material(self):
        return {'campaign':self.campaign,'station':self.station.material(),
                'cohorts':{key:list(value) for key,value in self.cohorts.items()}}

    def population(self):
        if not self.cohorts:
            return ()
        return tuple(strip for cohort in self.cohorts.values() for strip in cohort)

    def owners(self):
        return {strip:cohort for cohort,items in self.cohorts.items() for strip in items}
