from collections import Counter
from fractions import Fraction


def moments(values):
    if not values:
        return {'count':0,'center':None,'energy':None,'lowest':None,'highest':None}
    count = len(values)
    return {'count':count,'center':str(sum(values,Fraction())/count),
            'energy':str(sum((value*value for value in values),Fraction())/count),
            'lowest':str(min(values)),'highest':str(max(values))}


def crossings(values,tolerance):
    return {'below':sum(value < -tolerance for value in values),
            'inside':sum(abs(value)<=tolerance for value in values),
            'above':sum(value > tolerance for value in values)}


def histogram(values):
    distribution = Counter(values)
    return [{'residual':str(key),'count':count} for key,count in sorted(distribution.items())]


def medians(values):
    ordered = sorted(values)
    count = len(ordered)
    if not count:
        return {'median':None,'radius':None}
    lower,upper = ordered[(count-1)//2],ordered[count//2]
    return {'median':str((lower+upper)/2),'radius':str(max(abs(ordered[0]),abs(ordered[-1])))}


def class_for(amount,tolerance):
    if amount < -tolerance:
        return 'below'
    if amount > tolerance:
        return 'above'
    return 'inside'


def empirical_cdf(values,cutoffs):
    recorded = sorted(values)
    count = len(recorded)
    row = 0
    report = []
    for level in sorted(set(cutoffs)):
        while row<count and recorded[row]<=level:
            row+=1
        rate = str(Fraction(row,count)) if count else None
        report.append({'level':str(level),'count_through':row,'eligible':count,'share':rate})
    return report
