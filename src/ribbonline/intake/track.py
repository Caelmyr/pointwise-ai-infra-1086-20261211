from ..registry.contracts import exact, fields, name, size
from ..registry.service import Station, checksum, read


def load_track(plan_file,pages):
    raw = read(plan_file)
    fields(raw,('track','station'),'track contract')
    track = name(raw['track'],'track')
    station = Station.parse(raw['station'])
    values,owners,retakes,material = {},{},{},{}
    for file in pages:
        page = read(file)
        fields(page,('track','page','cells'),'track page')
        if page['track']!=track:
            raise ValueError('foreign track page')
        label = name(page['page'],'track page')
        if not isinstance(page['cells'],list) or not page['cells']:
            raise ValueError('track page needs at least one cell')
        observed = []
        for row in page['cells']:
            fields(row,('cell','sample','residual'),'track cell')
            index = size(row['cell'],'physical cell',0,station.width-1)
            capture = name(row['sample'],'physical sample')
            value = exact(row['residual'],'track residual')
            if retakes.setdefault(capture,index)!=index:
                raise ValueError('track sample reused for another physical cell')
            if values.setdefault(index,(capture,value))!=(capture,value):
                raise ValueError('conflicting track cell evidence')
            owners.setdefault(index,set()).add(label)
            observed.append((index,capture,value))
        canonical = tuple(sorted(observed))
        if material.setdefault(label,canonical)!=canonical:
            raise ValueError('track page changed during retry')
    identity = [[pos,capture,str(value)] for pos,(capture,value) in sorted(values.items())]
    return {'track':track,'station':station,'values':values,'owners':owners,'pages':len(material),
            'source':checksum([track,station.material(),identity])}
