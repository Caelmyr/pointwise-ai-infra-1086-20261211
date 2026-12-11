from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import os

from ribbonline.gate.service import Gate
from ribbonline.intake.service import from_files
from ribbonline.registry.service import read
from ribbonline.release.service import Cards, publish


EXAMPLES = Path(__file__).resolve().parents[1]/'examples'
PLAN = EXAMPLES/'reference-plan.json'


def fixture(key):
    return read(EXAMPLES/(key+'.json'))


def source(*pages):
    return from_files(PLAN,[EXAMPLES/(key+'.json') for key in pages or ('reference-a','reference-b')])


class StoreTest(TestCase):
    def setUp(self):
        tmpfs = Path('/dev/shm')
        directory = TemporaryDirectory(dir=tmpfs if tmpfs.is_dir() and os.access(tmpfs,os.W_OK|os.X_OK) else None)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.file = self.root/'work.sqlite'
        self.gate = Gate(self.file)
        self.cards = Cards(self.root/'local-cards')

    def install(self,policy='single',shift='training'):
        material = publish(self.cards,'card-'+policy,source(),'gloss',policy)
        self.gate.install(shift,material)
        return material
