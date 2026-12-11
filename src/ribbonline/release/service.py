from fractions import Fraction

from ..study.service import audit
from .cards import Card, seal, unseal
from .store import Cards


def publish(archive,code,snapshot,cohort,policy):
    report = audit(snapshot,cohort)
    if policy=='single' and report['readouts']['a']['count']!=len(snapshot.members(cohort)):
        raise ValueError('single adoption needs full first exposure evidence')
    if policy=='double' and not report['double_eligible']:
        raise ValueError('double exposure has no certified reference basis')
    item = Card.parse({'code':code,'campaign':snapshot.campaign.campaign,'cohort':cohort,
                       'station':snapshot.campaign.station.material(),'policy':policy,'support':len(snapshot.members(cohort)),
                       'source':snapshot.source(cohort)})
    return archive.put(seal(item))


def compare(archive,first,second):
    left,right = [unseal(archive.get(code)) for code in (first,second)]
    return {'codes':[left.code,right.code],'same_station':left.station==right.station,'same_cohort':left.cohort==right.cohort,
            'same_source':left.source==right.source,'supports':[left.support,right.support],
            'policies':[left.policy,right.policy],'campaigns':[left.campaign,right.campaign]}


def by_cohort(archive):
    sections = {}
    for row in archive.summaries()['cards']:
        envelope = archive.get(row['code'])
        item = unseal(envelope)
        key = (item.station.line,item.campaign,item.cohort)
        sections.setdefault(key,[]).append({'code':item.code,'policy':item.policy,'digest':envelope['digest'],
                                           'source':item.source,'population':item.support})
    return {'references':[{'line':key[0],'campaign':key[1],'cohort':key[2],'cards':rows,
                           'sources':sorted({row['source'] for row in rows})} for key,rows in sorted(sections.items())]}


def verified_export(archive,keys):
    from ..registry.contracts import name
    from ..registry.service import checksum

    accepted = [name(code,'card code') for code in keys]
    if len(set(accepted))!=len(accepted):
        raise ValueError('duplicate card in export manifest')
    packages = [archive.get(code) for code in sorted(accepted)]
    manifest = [{'code':wrap['card']['code'],'sha256':wrap['digest']} for wrap in packages]
    return {'manifest':manifest,'sha256':checksum(manifest),'packages':packages}


def select_for(archive,line,reference):
    from ..registry.contracts import name

    name(line,'line')
    name(reference,'cohort')
    cards = []
    for row in archive.summaries()['cards']:
        if row['line']!=line:
            continue
        envelope = archive.get(row['code'])
        material = envelope['card']
        if material['cohort']!=reference:
            continue
        cards.append({**row,'campaign':material['campaign'],'digest':envelope['digest']})
    policies = sorted({row['policy'] for row in cards})
    counts = {mode:sum(row['policy']==mode for row in cards) for mode in policies}
    return {'line':line,'cohort':reference,'cards':cards,'policies':policies,'policy_counts':counts,
            'sources':sorted({row['source'] for row in cards})}


def publish_spatial(archive,code,track,route='unmodified'):
    from ..study.service import certify

    check = certify(track)
    if not check['complete']:
        raise ValueError('track cannot be authorized by the reference reader')
    station = track['station']
    width = station.width
    if route not in ('unmodified','outside','corrected'):
        raise ValueError('spatial route must be unmodified, outside or corrected')
    if route=='unmodified':
        if not check['authorized']:
            raise ValueError('track cannot be authorized by the reference reader')
        scope,precision,proven = (0,width),Fraction(1),'unmodified'
    elif route=='corrected':
        if not check['stripe']['corrected']['within_guard']:
            raise ValueError('half-correction still crosses the station guard')
        scope,precision,proven = (0,width),Fraction(1,2),'corrected'
    else:
        if not check['stripe']['clean_edges']:
            raise ValueError('no proven clean edge lies outside the danger stripe')
        edge = max(check['stripe']['clean_edges'],key=lambda row:(row['width'],-row['span'][0]))
        scope,precision,proven = tuple(edge['span']),Fraction(1),'outside'
    card = Card.parse({'code':code,'campaign':track['track'],'cohort':'across','station':station.material(),
                       'policy':'double','support':len(track['values']),'source':track['source'],
                       'scope':list(scope),'precision':str(precision),'route':proven})
    return archive.put(seal(card))
