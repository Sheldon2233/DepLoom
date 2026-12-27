"""Coverable positions with a charged prefix control channel.

The first and the control messages are prefix-free. Each control word
specifies a terminal reader, codebook and nonempty fixed reply width.
Every reader has a null observation. A null first reply is reserved.
"""
from functools import lru_cache
from pathlib import Path
import argparse
from fixtures import FORK
from aggregate import save


@lru_cache(None)
def frontier(total):
    """Enumerate feasible productive first labels per control word.

    An enumeration over the two Kraft budgets. An instruction of c bits consumes
    2^(T-2-c) units on the command channel. A terminal width b leaves
    T-c-b bits per first label using that instruction. A first null
    may share the cheapest instruction. Budgets are in integer units.
    """
    if total<2:raise ValueError('at least two replies required')
    budget=2**total
    side=2**(total-2)
    # For zero-control menus all outcomes use the same terminal code.
    result={(min(2**b-1,2**(total-b)-1),) for b in range(1,total)}
    actions=[]
    for c in range(1,total-1):
        for b in range(1,total-c):
            cost=2**(b+c)
            for n in range(1,min(2**b,2**(total-b-c))):
                actions.append((side>>c,cost,n))
    # Enumerate nondecreasing action IDs, permutation of instructions
    # cannot change capacity. Reserve the cheapest null on completion.
    def go(free,command,groups,cheapest,k):
        if groups and free>=cheapest:
            result.add(tuple(sorted(groups,reverse=True)))
        # A separate instruction serving just a null may be cheaper
        # than existing ones. Check every available command length.
        if groups:
            for c in range(1,total-1):
                if command>=side>>c and free>=2**(1+c):
                    result.add(tuple(sorted(groups,reverse=True)))
                    break
        for ix in range(k,len(actions)):
            control,cost,n=actions[ix]
            if control<=command and free>=cost*n+4:
                go(free-cost*n,command-control,groups+(n,),min(cheapest,cost),ix)
    go(budget,side,(),budget,0)
    return result


def resources(maximum):
    """Minimum unnormalized first-code mass. Include or omit one null."""
    plain=[(0,())];with_null=[(2,((0,0,1),))]
    def descend(groups):
        return tuple((k,c+1,b) for k,c,b in groups)
    for k in range(1,maximum+1):
        b=k.bit_length()
        cost=2**b
        a=(k*cost,((k,0,b),))
        d=((k+1)*cost,((k,0,b),))
        for i in range(1,k):
            x,y=plain[k-i]
            z,g=plain[i]
            if 2*(x+z)<a[0]:a=(2*(x+z),descend(y+g))
        plain.append(a)
        for i in range(k):
            x,y=plain[k-i]
            z,g=with_null[i]
            if 2*(x+z)<d[0]:d=(2*(x+z),descend(y+g))
        with_null.append(d)
    return plain,with_null


def rows(limit=20):
    # Every positive-capacity word costs > k^2 in aggregate.
    from math import isqrt
    plain,full=resources(isqrt(1<<limit)+1)
    for t in range(2,limit+1):
        k=max(n for n,(v,_) in enumerate(full) if v<=2**t)
        v,groups=full[k]
        cases=[tuple(sorted((a for a,c,b in groups if a),reverse=True))]
        if t<=8:
            ans=frontier(t)
            assert max(map(sum,ans))==k
            cases=sorted(q for q in ans if sum(q)==k)
        if t%2==0:assert k==2**(t//2)-1
        assert k*k<v and sum(q for q,c,b in groups)==k
        assert sum(2.**(-c) for q,c,b in groups)<=1
        assert all(q<2**b and c+b<t for q,c,b in groups)
        assert sum(q*2**(c+b) for q,c,b in groups)+min(2**(c+b) for q,c,b in groups)==v
        assert full[k+1][0]>2**t
        desc=' or '.join('+'.join(map(str,q)) for q in cases)
        yield t,2**(t//2)-1,k,desc,v,full[k+1][0]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    a.dest.mkdir(exist_ok=True,parents=True)
    save(a.dest/'kraft.csv','bits independent prefix positions_per_instruction cost next_cost',rows())
