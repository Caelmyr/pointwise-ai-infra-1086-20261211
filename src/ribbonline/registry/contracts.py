from fractions import Fraction
import re


NAME = re.compile(r'[a-z][a-z0-9-]{0,39}')
EXACT = re.compile(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?')
ROUNDS = ('a','b')


def name(value,label):
    if not isinstance(value,str) or not NAME.fullmatch(value):
        raise ValueError(f'invalid {label}')
    return value


def exact(value,label):
    if type(value) is int:
        return Fraction(value)
    if not isinstance(value,str) or len(value)>100 or not EXACT.fullmatch(value):
        raise ValueError(f'invalid exact {label}')
    return Fraction(value)


def fields(data,keys,label):
    if not isinstance(data,dict) or data.keys()!=set(keys):
        raise ValueError(f'invalid {label} fields')
    return data


def size(value,label,lower,upper):
    if type(value) is not int or not lower<=value<=upper:
        raise ValueError(f'{label} must be from {lower} through {upper}')
    return value


def names(raw,label,maximum):
    if not isinstance(raw,list) or not 1<=len(raw)<=maximum:
        raise ValueError(f'invalid {label} list')
    result = [name(item,label) for item in raw]
    if len(set(result))!=len(result):
        raise ValueError(f'duplicate {label}')
    return tuple(result)


def round_code(value):
    if value not in ROUNDS:
        raise ValueError('exposure must be a or b')
    return value
