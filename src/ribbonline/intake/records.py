from dataclasses import dataclass
from fractions import Fraction

from ..registry.contracts import exact, fields, name, round_code
from ..registry.service import checksum


@dataclass(frozen=True,slots=True)
class Exposure:
    strip: str
    channel: str
    take: str
    residual: Fraction

    @classmethod
    def decode(cls,raw):
        fields(raw,('strip','channel','take','residual'),'reference exposure')
        return cls(name(raw['strip'],'strip'),round_code(raw['channel']),
                   name(raw['take'],'capture identity'),exact(raw['residual'],'exposure residual'))

    def material(self):
        return {'strip':self.strip,'channel':self.channel,'take':self.take,'residual':str(self.residual)}


@dataclass(frozen=True,slots=True)
class Capture:
    campaign: str
    page: str
    records: tuple

    @classmethod
    def decode(cls,raw):
        fields(raw,('campaign','page','records'),'capture page')
        if not isinstance(raw['records'],list) or not 1<=len(raw['records'])<=8000:
            raise ValueError('capture page needs 1 to 8000 exposures')
        lines = tuple(sorted((Exposure.decode(row) for row in raw['records']),
                             key=lambda item:(item.strip,item.channel,item.take,item.residual)))
        return cls(name(raw['campaign'],'campaign'),name(raw['page'],'page'),lines)

    def digest(self):
        return checksum([item.material() for item in self.records])
