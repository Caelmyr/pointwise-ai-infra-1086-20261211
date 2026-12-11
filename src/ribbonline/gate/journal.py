from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from ..registry.service import wire


SCHEMA = '''
CREATE TABLE IF NOT EXISTS shifts(id TEXT PRIMARY KEY, card BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS decisions(shift TEXT, item TEXT, stamp TEXT, result BLOB NOT NULL, PRIMARY KEY(shift,item));
CREATE TABLE IF NOT EXISTS prior_reviews(shift TEXT, item TEXT, stamp TEXT, result BLOB NOT NULL, PRIMARY KEY(shift,item,stamp));
CREATE TABLE IF NOT EXISTS passes(shift TEXT, item TEXT, ticket TEXT UNIQUE, PRIMARY KEY(shift,item));
'''


class Journal:
    def __init__(self,file):
        self.file = Path(file)

    @contextmanager
    def transact(self,write=False):
        self.file.parent.mkdir(parents=True,exist_ok=True)
        db = sqlite3.connect(self.file,timeout=3)
        try:
            if db.execute('PRAGMA user_version').fetchone()[0]==0:
                db.executescript(f'BEGIN IMMEDIATE;\n{SCHEMA}\nPRAGMA user_version=1;\nCOMMIT;')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def install(self,db,shift,card):
        content = wire(card)
        db.execute('INSERT OR IGNORE INTO shifts VALUES (?,?)',(shift,content))
        if db.execute('SELECT card FROM shifts WHERE id=?',(shift,)).fetchone()[0]!=content:
            raise ValueError('a shift can use only one adopted card')

    def adopted(self,db,shift):
        row = db.execute('SELECT card FROM shifts WHERE id=?',(shift,)).fetchone()
        if row is None:
            raise ValueError('unknown production shift')
        return json.loads(row[0])

    def get(self,db,shift,item):
        value = db.execute('SELECT stamp,result FROM decisions WHERE shift=? AND item=?',(shift,item)).fetchone()
        return (value[0],json.loads(value[1])) if value else None

    def commit(self,db,shift,item,stamp,result,previous=None):
        if previous is not None:
            db.execute('INSERT INTO prior_reviews VALUES (?,?,?,?)',(shift,item,previous[0],wire(previous[1])))
            db.execute('UPDATE decisions SET stamp=?,result=? WHERE shift=? AND item=?',(stamp,wire(result),shift,item))
        else:
            db.execute('INSERT INTO decisions VALUES (?,?,?,?)',(shift,item,stamp,wire(result)))
        ticket = result['ticket']
        if ticket is not None:
            db.execute('INSERT INTO passes VALUES (?,?,?)',(shift,item,ticket))

    def tickets(self,db,shift):
        return [{'strip':item,'ticket':ticket} for item,ticket in db.execute(
            'SELECT item,ticket FROM passes WHERE shift=? ORDER BY item',(shift,))]

    def decisions(self,db,shift):
        return [json.loads(raw) for raw, in db.execute('SELECT result FROM decisions WHERE shift=? ORDER BY item',(shift,))]

    def by_stamp(self,db,shift,item,stamp):
        row = db.execute('SELECT result FROM prior_reviews WHERE shift=? AND item=? AND stamp=?',(shift,item,stamp)).fetchone()
        return json.loads(row[0]) if row else None

    def history(self,db,shift,item):
        older = [json.loads(row[0]) for row in db.execute(
            'SELECT result FROM prior_reviews WHERE shift=? AND item=? ORDER BY rowid',(shift,item))]
        current = self.get(db,shift,item)
        return older+[current[1]] if current else older
