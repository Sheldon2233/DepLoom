"""Exhaustive small examples. The motion tests are rectangular predicates."""
from itertools import product
from functools import cache
import csv
from pathlib import Path
import argparse
from fractions import Fraction


def partitions(x,k):
    """Unlabelled nonempty cells, including noncontiguous ones."""
    if not x:
        yield ()
        return
    for old in partitions(x[1:],k):
        if len(old)<k:yield ((x[0],),*old)
        for i,cell in enumerate(old):
            yield (*old[:i],cell+(x[0],),*old[i+1:])


def solve(domain,actions,first,last,lock=False,rewards=None):
    """Maximize success under a uniform product measure, two calls.
    Each successful action is a tuple of sets of accepted local states.
    The fallback always exists and earns zero. Either query order is legal.
    """
    m=len(domain)
    def pass_count(cases):
        return len(cases)*max([0]+[(rewards[i] if rewards else 1)
             for i,route in enumerate(actions) if all(all(a in allowed for a in xs)
             for xs,allowed in zip(zip(*cases),route))])
    success=0
    for i in range(m):
        @cache
        def evaluate(cell,j):
            def good(other):
                sets=list(domain);sets[i]=cell;sets[j]=other
                return pass_count(list(product(*sets)))
            return max(sum(good(b) for b in groups) for groups in partitions(domain[j],last))
        for root in partitions(domain[i],first):
            if lock:
                possible=max(sum(evaluate(c,j) for c in root) for j in range(m) if j!=i)
            else:
                possible=sum(max(evaluate(c,j) for j in range(m) if j!=i) for c in root)
            success=max(success,possible)
    return Fraction(success,len(list(product(*domain))))


def tracks_formula(n,k):
    # A cell of width c loses c(c-1)/2 entries above the diagonal.
    k=min(n,k)
    w,r=divmod(n,k)
    return Fraction(n*(n+1)-k*w*(w-1)-2*r*w,2*n*n)


def cases():
    # Left and right readiness are independent fair bits. The center is
    # uniform on left, neither, right. Either certified shortcut succeeds.
    bit=(0,1);tri=(0,1,2)
    branch=(bit,tri,bit)
    routes=[((1,),(0,),bit),(bit,(2,),(1,))]
    for locked in (True,False):
        for a,b in [(2,2),(2,3),(2,4),(3,2),(4,2),(4,4)]:
            s=solve(branch,routes,a,b,locked)
            assert s==(Fraction(1,6) if locked or a==2 else Fraction(1,3))
            yield 'shared',int(locked),a,b,s.numerator,s.denominator
    # Three tracks r=0,1,2. The two endpoints require x<=r and r<=y.
    # The same fixed pair and its reversal are available to both codes.
    tracks=[(tuple(range(k+1)),tuple(range(k,3))) for k in tri]
    for a,b in [(2,2),(2,3),(2,4),(3,2),(4,2),(4,4)]:
        s=solve((tri,tri),tracks,a,b,True)
        assert s==(Fraction(5,9) if a==2 else Fraction(2,3))
        assert s==tracks_formula(3,a)
        yield 'tracks',1,a,b,s.numerator,s.denominator
    # Reverse the advantage. The center always picks a side, but the
    # final neighbor distinguishes blocked, slow and fast crossings.
    graded=[((1,2),(0,),tri),((2,),(0,),tri),(tri,(1,),(0,1)),(tri,(1,),(0,))]
    for a,b in [(2,2),(2,3),(2,4),(3,2),(4,2),(4,4)]:
        s=solve((tri,bit,tri),graded,a,b,False,[Fraction(1,2),1,Fraction(1,2),1])
        assert s==(Fraction(1,3) if b==2 else Fraction(1,2))
        yield 'graded',0,a,b,s.numerator,s.denominator
    for n in (2,4,5):
        x=tuple(range(n))
        options=[(x[:k+1],x[k:]) for k in x]
        for a in (2,3,4):
            for b in (2,4):
                s=solve((x,x),options,a,b,True)
                assert s==tracks_formula(n,a)
                yield 'tracks'+str(n),1,a,b,s.numerator,s.denominator


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    out=p.parse_args().dest
    with (out/'witness.csv').open('w',encoding='ascii',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['example','fixed','first_symbols','last_symbols','numerator','denominator'])
        w.writerows(cases())
