from fractions import Fraction
from random import Random

from ..registry.contracts import size
from ..registry.service import Campaign


def population(seed,count,pages,style):
    size(seed,'seed',0,2**31-1)
    size(count,'strip count',2,600)
    size(pages,'page count',1,24)
    if style not in ('reverse','flat'):
        raise ValueError('unknown rehearsal pattern')
    rng = Random(seed)
    ids = [f'strip-{index:04d}' for index in range(count)]
    residual = {key:Fraction(rng.randint(-10,10),3) for key in ids}
    sign = -1 if style=='reverse' else 1
    all_rows = []
    for key,amount in residual.items():
        for channel,factor in (('a',1),('b',sign)):
            all_rows.append({'strip':key,'channel':channel,'take':f'{key}-{channel}','residual':str(factor*amount)})
    rng.shuffle(all_rows)
    tag = f'mill-{seed}'
    packets = [{'campaign':tag,'page':f'capture-{index}','records':all_rows[index::pages]}
               for index in range(min(len(all_rows),pages))]
    plan = Campaign.parse({'campaign':tag,'station':{'line':'gloss','guard':2,'width':80},'cohorts':{'warm':ids}})
    return plan,packets


def mirror(pages):
    return [{**page,'records':list(reversed(page['records']))} for page in reversed(pages)]


def remove(pages,strip,channel):
    survivors = []
    for page in pages:
        rows = [record for record in page['records'] if (record['strip'],record['channel'])!=(strip,channel)]
        if rows:
            survivors.append({**page,'records':rows})
    return survivors


def collision(pages):
    first = pages[0]['records'][0]
    return {**pages[0],'page':'another-page','records':[{**first,'residual':str(Fraction(first['residual'])+1)}]}


def slices(pages,parts):
    size(parts,'page layout size',1,24)
    body = [item for page in pages for item in page['records']]
    return [{**pages[0],'page':f'replay-{slot}','records':body[slot::parts]} for slot in range(min(parts,len(body)))]


def replicas(pages,count):
    size(count,'replica count',1,24)
    records = [row for item in pages for row in item['records']]
    return [{'campaign':pages[0]['campaign'],'page':f'echo-{index}','records':[record]}
            for index,record in enumerate(records[:count])]
