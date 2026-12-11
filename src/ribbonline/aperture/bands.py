from ..registry.contracts import size


def interval(raw,width):
    if not isinstance(raw,list) or len(raw)!=2:
        raise ValueError('span requires a start and an end')
    left,right = [size(item,'span endpoint',0,width) for item in raw]
    if left>=right:
        raise ValueError('span must be nonempty and increasing')
    return left,right


def bands(raw,width):
    if not isinstance(raw,list) or len(raw)>4096:
        raise ValueError('invalid exposure spans')
    return normalize(interval(span,width) for span in raw)


def normalize(parts):
    result = []
    for left,right in sorted(parts):
        if result and left<=result[-1][1]:
            start,end = result.pop()
            result.append((start,max(end,right)))
        else:
            result.append((left,right))
    return tuple(result)


def gaps(target,coverage):
    start,end = target
    lost = []
    for left,right in coverage:
        if right<=start:
            continue
        if left>=end:
            break
        if left>start:
            lost.append((start,left))
        start = max(start,right)
    if start<end:
        lost.append((start,end))
    return lost


def material(parts):
    return [list(row) for row in parts]


def widths(parts):
    return sum(right-left for left,right in parts)


def partition(target,spans_by_channel):
    low,high = target
    events = {low:{},high:{}}
    for channel,ranges in spans_by_channel.items():
        for start,end in ranges:
            left,right = max(low,start),min(high,end)
            if left>=right:
                continue
            events.setdefault(left,{})[channel] = True
            events.setdefault(right,{})[channel] = False
    active = set()
    boundaries = sorted(events)
    view = []
    for start,end in zip(boundaries,boundaries[1:]):
        for channel,opens in events[start].items():
            if opens:
                active.add(channel)
            else:
                active.discard(channel)
        view.append({'span':[start,end],'channels':sorted(active)})
    return view
