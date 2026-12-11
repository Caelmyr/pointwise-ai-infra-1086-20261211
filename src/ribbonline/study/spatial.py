from collections import Counter
from fractions import Fraction

from .summary import histogram, moments


def summarize(track):
    values = {pos:piece[1] for pos,piece in track['values'].items()}
    width = track['station'].width
    ordered = [values[pos] for pos in sorted(values)]
    longest_expected_stripe = min(3,width)
    consecutive = Counter((values[pos],values[pos+1]) for pos in values if pos+1 in values)
    pairs = [{'from':str(first),'to':str(last),'count':count} for (first,last),count in sorted(consecutive.items())]
    return {'track':track['track'],'width':width,'pages':track['pages'],'complete':len(values)==width,
            'gaps':[pos for pos in range(width) if pos not in values],'source':track['source'],
            'max_stripe_width':longest_expected_stripe,'ordinary':{**moments(ordered),'distribution':histogram(ordered),'adjacent_pairs':pairs,
                        'endpoints':[str(values[pos]) if pos in values else None for pos in (0,width-1)]}}


def certify(track):
    report = summarize(track)
    values = track['values'].values()
    guard = track['station'].guard
    # Keep the existing reader's per-frame release criterion on this entry point.
    locally_safe = all(abs(amount)<=guard for _,amount in values)
    return {**report,'authorized':report['complete'] and locally_safe,'guard':str(guard),
            'physical_support':sorted(track['values'])}
