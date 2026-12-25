"""Stability of the deterministic mean winner under prior contamination.

Keep the feasible support, return model and verifier fixed. Find the
smallest mixing weight at which another tile can tie and subsequently beat
the nominal winner. The competing distribution can concentrate on one path.
"""
from collections import Counter,defaultdict
from fractions import Fraction
import argparse
import numpy as np

from fixtures import bowl,cartons,plane,DATA
from envelope import plan
from compare import check_csv

BIG = np.iinfo(np.int64).max


def challenges(graph,current,p):
    """Worst advantage for each rival against the fixed winner, in two passes.

    Propagate the smallest winner payoff on a prefix or suffix through the
    opponent's vertex. Intersect with ordinary reachability on the other
    side. No pairing of distinct vertices within an exposure is allowed.
    """
    winner=p.choice['mean']
    if winner<0:
        return np.zeros(len(p.tiles),np.int64)
    def gains(j):
        q = p.tiles[j]
        d = p.deadlines[j][q.code].astype(np.int64)
        return (d-p.base).sum(axis=1)
    pivot = p.tiles[winner].frame
    cost = gains(winner)
    lower = [None]*len(graph.sizes)
    # Compatible suffix existence, then suffix minimum through the pivot.
    right = np.where(current,0,BIG)
    for t in reversed(range(len(graph.edges))):
        a,b = graph.edges[t]
        x=np.full(graph.sizes[t],BIG)
        np.minimum.at(x,a,right[b])
        if t==pivot:
            x=np.where(x<BIG,cost,BIG)
        lower[t]=x
        right=x
    lower[pivot]=np.where(graph.prefix[pivot]>0,lower[pivot],BIG)
    left=lower[pivot]
    for t in range(pivot+1,len(graph.edges)):
        a,b = graph.edges[t-1]
        x=np.full(graph.sizes[t],BIG)
        np.minimum.at(x,b,left[a])
        lower[t]=np.where(lower[t]<BIG,x,BIG)
        left=lower[t]
    out=[]
    for j,q in enumerate(p.tiles):
        low=lower[q.frame]
        live=(graph.prefix[q.frame]>0)&(low<BIG)
        out.append(int((gains(j)[live]-low[live]).max()))
    return np.array(out,dtype=np.int64)


def radius(p,delta):
    winner = p.choice['mean']
    if winner<0:
        return Fraction(1),-1
    def threshold(j):
        gap=int(p.totals[winner])-int(p.totals[j])
        return Fraction(gap,gap+p.mass*int(delta[j]))
    return min(((threshold(j),j) for j in range(len(p.tiles)) if delta[j]>0),
               default=(Fraction(1),-1))


def stats(s):
    count=Counter()
    example=[]
    labels=s.now[s.sessions[:,-1]]
    for label in np.unique(s.now):
        current=s.now==label
        if (s.cut[current]==s.cut[current][0]).all():
            continue
        p=plan(s.graph,s.tiles,current,s.cut)
        win=p.choice['mean']
        if win<0:
            continue
        # Recompute the payoff matrix directly from complete walks, including
        # the minimum terminal deadline for each pattern on the enumerated set.
        walks=s.sessions[labels==label]
        cut=s.cut[walks[:,-1]]
        all_pay=[]
        for q in p.tiles:
            code=q.code[walks[:,q.frame]]
            d=np.full((q.patterns,cut.shape[1]),81)
            np.minimum.at(d,code,cut)
            all_pay.append((d[code]-cut.min(axis=0)).sum(axis=1))
        pay=np.stack(all_pay)
        delta=challenges(s.graph,current,p)
        advantage=pay-pay[win]
        if not np.array_equal(advantage.max(axis=1),delta):
            raise AssertionError('Pairwise witness differs')
        r,j=radius(p,delta)
        if (r==1)!=(p.loss[win]==0):
            raise AssertionError('Universal choice test failed')
        count.update(groups=1,mass=p.mass,candidates=len(p.tiles))
        categories=[('universal',r==1),('tie',r==0),('below_1pct',r<Fraction(1,100)),
                    ('below_5pct',r<Fraction(1,20)),('below_10pct',r<Fraction(1,10)),
                    ('below_25pct',r<Fraction(1,4)),('below_50pct',r<Fraction(1,2))]
        for name,flag in categories:
            count[name+'_groups']+=int(flag)
            count[name+'_mass']+=p.mass*int(flag)
        if j>=0:
            history=int(advantage[j].argmax())
            # Check a tie exactly at the fraction, with all other rivals weakly
            # below the winner at all possible contamination points.
            a,b=r.numerator,r.denominator
            score=(b-a)*(p.totals-p.totals[win])+a*p.mass*delta
            if score.max()!=0 or score[j]!=0:
                raise AssertionError('Boundary failure')
            def name(k):
                return str(p.tiles[k].frame)+'/'+p.tiles[k].name
            example.append(dict(scene=s.family,config=s.config,label=int(label),mass=p.mass,
                   winner=name(win),challenger=name(j),winner_total=int(p.totals[win]),
                   challenger_total=int(p.totals[j]),winner_gain=int(pay[win,history]),
                   challenger_gain=int(pay[j,history]),numerator=a,denominator=b,
                   witness_state_ids=' '.join(str(k) for k in walks[history])))
    return count,example


def run(write):
    totals=defaultdict(Counter)
    witnesses=[]
    for fn in (bowl,cartons,plane):
        for s in fn():
            t,w=stats(s)
            totals[s.family].update(t)
            witnesses.extend(w)
    for case,t in totals.items():
        print(case,dict(t),flush=True)
    rows=[dict(scene=s,**t) for s,t in totals.items()]
    check_csv(DATA/'stability.csv',rows,write)
    check_csv(DATA/'challenges.csv',witnesses,write)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    run(parser.parse_args().write)
