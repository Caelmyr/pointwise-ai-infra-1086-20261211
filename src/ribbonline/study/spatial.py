from collections import Counter
from fractions import Fraction

from .summary import histogram, moments


def stripe_cap(track):
    # Narrow-stripe optical effect: a judgement may span at most this physical width.
    return min(3,track['station'].width)


def stripe_windows(track,cap):
    """All half-open stripe windows no wider than cap, split at missing cells."""
    runs = []
    current = []
    previous = None
    for pos in sorted(track['values']):
        amount = track['values'][pos][1]
        if previous is not None and pos!=previous+1:
            runs.append(current)
            current = []
        current.append((pos,amount))
        previous = pos
    if current:
        runs.append(current)
    candidates = []
    for run in runs:
        for start in range(len(run)):
            total = Fraction()
            for offset in range(min(cap,len(run)-start)):
                total += run[start+offset][1]
                left = run[start][0]
                right = run[start+offset][0]+1
                candidates.append({'span':[left,right],'width':right-left,'total':total})
    return runs,candidates


def _rank(window):
    total = window['total']
    return (abs(total),total,window['width'],-window['span'][0])


def worst_window(track,cap):
    return max(stripe_windows(track,cap)[1],key=_rank)


def _material(window,guard):
    total = window['total']
    return {'span':window['span'],'width':window['width'],'total':str(total),
            'magnitude':str(abs(total)),'within_guard':abs(total)<=guard}


def clean_edges(track,danger,guard,cap):
    """Proven contiguous edge segments outside the danger stripe."""
    width = track['station'].width
    values = track['values']
    edges = []
    for left,right in ((0,danger[0]),(danger[1],width)):
        if left>=right or any(pos not in values for pos in range(left,right)):
            continue
        segment = {'values':{pos:values[pos] for pos in range(left,right)}}
        worst = worst_window(segment,cap)
        if abs(worst['total'])<=guard:
            edges.append({'span':[left,right],'width':right-left,
                          'worst_total':str(worst['total']),'within_guard':True})
    return edges


def summarize(track):
    positions = set(track['values'])
    width = track['station'].width
    ordered = [piece[1] for piece in (track['values'][pos] for pos in sorted(positions))]
    longest_expected_stripe = stripe_cap(track)
    consecutive = Counter((track['values'][pos][1],track['values'][pos+1][1])
                          for pos in positions if pos+1 in positions)
    pairs = [{'from':str(first),'to':str(last),'count':count}
             for (first,last),count in sorted(consecutive.items())]
    return {'track':track['track'],'width':width,'pages':track['pages'],'complete':len(positions)==width,
            'gaps':[pos for pos in range(width) if pos not in positions],'source':track['source'],
            'max_stripe_width':longest_expected_stripe,'ordinary':{**moments(ordered),'distribution':histogram(ordered),'adjacent_pairs':pairs,
                        'endpoints':[str(track['values'][pos][1]) if pos in positions else None for pos in (0,width-1)]}}


def certify(track):
    report = summarize(track)
    guard = track['station'].guard
    cap = report['max_stripe_width']
    runs,bounded = stripe_windows(track,cap)
    worst = max(bounded,key=_rank)
    free = max(stripe_windows(track,len(track['values']))[1],key=_rank)
    halved = {'values':{pos:(sample,amount/2) for pos,(sample,amount) in track['values'].items()}}
    corrected = max(stripe_windows(halved,cap)[1],key=_rank)
    stripe = {'max_stripe_width':cap,'guard':str(guard),
              'runs':[[run[0][0],run[-1][0]+1] for run in runs],
              'worst':_material(worst,guard),'unbounded':_material(free,guard),
              'clean_edges':clean_edges(track,worst['span'],guard,cap),
              'corrected':{'worst':_material(corrected,guard),'within_guard':abs(corrected['total'])<=guard}}
    return {**report,'stripe':stripe,'authorized':report['complete'] and abs(worst['total'])<=guard,
            'guard':str(guard),'physical_support':sorted(track['values'])}
