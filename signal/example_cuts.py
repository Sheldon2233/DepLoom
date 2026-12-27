"""Enumerate all first cells for the non-threshold example, in exact arithmetic."""
from fractions import Fraction as F
from itertools import product
from functools import lru_cache
from pathlib import Path
import argparse
import csv

PROBS=((F(1,2),F(1,2)),(F(1,10),F(2,10),F(7,10)),(F(1,20),F(19,20)))
SETS=tuple(frozenset(range(len(x))) for x in PROBS)
# Sites left to right are Y, X, Z. The one-sided reward 1/2 can come
# from a gap whose other endpoint is already known clear.
U,V,W=SETS
ACTIONS=((U,V,W,F(0)),({1},{0,1},W,F(1)),(U,{1,2},W,F(1,2)),(U,V,{1},F(13,20)))


def codes(i,n,ordered=False):
    # Enumerate arbitrary label assignments, up to permutation.
    for f in product(range(n),repeat=len(SETS[i])):
        if f[0] or any(f[x]>max(f[:x])+1 for x in range(1,len(f))):continue
        if ordered and list(f)!=sorted(f):continue
        yield tuple(frozenset(a for a,b in enumerate(f) if b==k) for k in range(max(f)+1))


@lru_cache(None)
def mass(i,a):
    return sum(PROBS[i][k] for k in a)


@lru_cache(None)
def leaf(i,a,j,b):
    cell=list(SETS)
    cell[i]=a;cell[j]=b
    gain=max(x[-1] for x in ACTIONS if all(h<=s for h,s in zip(cell,x[:3])))
    return mass(i,a)*mass(j,b)*gain


def result():
    for ordered in (False,True):
        for i in range(3):
            def branch(a):
                return max(sum(leaf(i,a,j,b) for b in tail)
                    for j in range(3) if j!=i for tail in codes(j,2))
            score=max(sum(branch(a) for a in first) for first in codes(i,2,ordered))
            yield ('threshold' if ordered else 'route','YXZ'[i],score)
    for i in range(3):
        score=max(sum(leaf(i,a,j,b) for a in first for b in tail)
            for first in codes(i,4) for j in range(3) if j!=i for tail in codes(j,2))
        yield 'fixed','YXZ'[i],score


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    a.dest.mkdir(parents=True,exist_ok=True)
    with (a.dest/'example-cuts.csv').open('w',newline='',encoding='ascii') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['scheme','first','numerator','denominator','value'])
        for scheme,site,score in result():
            out.writerow([scheme,site,score.numerator,score.denominator,float(score)])
            print(scheme,site,score,float(score))
