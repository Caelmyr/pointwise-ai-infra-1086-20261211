from pathlib import Path
from tempfile import NamedTemporaryFile
import os

from ..registry.contracts import name
from ..registry.service import read, wire
from .cards import seal, unseal


class Cards:
    def __init__(self,root):
        self.root = Path(root)

    def location(self,code):
        return self.root/(name(code,'card code')+'.json')

    def put(self,envelope):
        card = unseal(envelope)
        dest = self.location(card.code)
        body = wire(seal(card))
        self.root.mkdir(parents=True,exist_ok=True)
        filename = None
        try:
            with NamedTemporaryFile(dir=self.root,prefix='seal-',delete=False) as pending:
                filename = Path(pending.name)
                pending.write(body)
                pending.flush()
                os.fsync(pending.fileno())
            try:
                os.link(filename,dest)
            except FileExistsError:
                if dest.read_bytes()!=body:
                    raise ValueError('card code is already bound to another release card') from None
        finally:
            if filename is not None:
                filename.unlink(missing_ok=True)
        return seal(card)

    def get(self,code):
        try:
            data = read(self.location(code))
        except FileNotFoundError:
            raise ValueError('unknown release card') from None
        if unseal(data).code!=code:
            raise ValueError('card label disagrees with stored card')
        return data

    def summaries(self):
        codes = sorted(item.stem for item in self.root.glob('*.json'))
        return {'cards':[unseal(self.get(code)).summary() for code in codes]}
