"""Continuous-centre sensitivity for a fixed choice of one archived tile.

Run from replay after compare.py. The proposals and replay trajectories are
unchanged. Only the position uncertainty set used for verification changes.
Sampling the possible dispatch delays and the swept path at 1 ms is unchanged.
The latest-first rule chooses a positive-score tile by recency, then ray count
and tile name. It is a controlled ordering ablation, not a reproduction
of a navigation or mapping system. Each mask is the unit of resampling.
"""
from collections import defaultdict
from pathlib import Path
from math import sqrt, ceil
import argparse
import csv
import numpy as np
import geometry as g
import pilot as pl
import horizon as hz
import check_query as ck
from choose_tile import select
import compare as cm
from physics import OUT, write

LO, HI = map(float, g.Y[[0,-1]])
R = sqrt(g.RADIUS ** 2 - g.THIN[0] ** 2)
EPS = 1e-9
METHODS = ('path_time','gate_rim','latest','direct','window','silhouette_coverage','best_expected')
assert g.S == (-80,-40,0) and g.THIN == (45.25,)
assert g.V == g.SPEED*40 and g.BUFFER == 1 and g.DISTANCE==81
assert min(np.hypot(g.OFFSET-g.HOLD[:,0],0))>g.DISTANCE+g.BUFFER


def hazard(sweep):
    """Closed blocking interval at exposure, expanded later by speed * h."""
    dx = abs(g.OFFSET - sweep[:,0])
    valid = dx <= g.DISTANCE+g.BUFFER
    y = sweep[valid,1]
    r = np.sqrt((g.DISTANCE+g.BUFFER)**2-dx[valid]**2)+g.SPEED*g.TICKS[valid]
    # A common point makes the union one interval.
    assert (y-r).max() <= (y+r).min()
    return float((y-r).min()),float((y+r).max())


DANGER = tuple(hazard(sweep) for sweep in g.LIFT)


def cut(cells):
    assert cells
    # The infimum on the open cells equals the minimum on their closures.
    out=[]
    for left,right in DANGER:
        distance=min(max(0.,a-right,left-b) for a,b in cells)
        out.append(min(81,max(40,ceil(distance/g.SPEED-1.e-10))))
    return tuple(out)


def membership(samples):
    """Partition a frame by its exact response transitions. Include hit endpoints."""
    s=np.asarray(samples, dtype=float)
    e=sorted(set([LO,HI]+[z for a in s for z in (a-R,a+R) if LO<z<HI]))
    m=np.array([(u+v)/2 for u,v in zip(e,e[1:])])
    def codes(y):
        ok=np.abs(np.asarray(y)[:,None]-s[None,:]) <= R+1.e-12
        return [row.tobytes() for row in np.packbits(ok,axis=1)]
    keys=codes(g.Y)
    ids={k:i for i,k in enumerate(dict.fromkeys(keys))}
    groups=defaultdict(list)
    # A ray at an internal endpoint changes one bit only (2R irrational).
    # Therefore no isolated response cell is missed at a breakpoint.
    for j,k in enumerate(codes(m)):
        if k not in ids:continue
        a,b=e[j:j+2]
        lc,rc=(x==k for x in codes((a,b)))
        groups[ids[k]].append((a,b,lc,rc))
    assert len(ids)==len(groups)
    for y,k in zip(g.Y,keys):
        assert any(a<=y<=b for a,b,lc,rc in groups[ids[k]])
    return np.asarray([ids[k] for k in keys],dtype=np.int64),groups


def propagate(a,b,d):
    """Dilate the first union by d and intersect with the next observation."""
    out=[]
    for u,v,c1,c2 in a:
        u,v=u-d,v+d
        for p,q,c3,c4 in b:
            lo=max(u,p)
            hi=min(v,q)
            if hi<lo-EPS:continue
            lc=(lo>u+EPS or c1) and (lo>p+EPS or c3)
            rc=(hi<v-EPS or c2) and (hi<q-EPS or c4)
            if hi>lo+EPS or (lc and rc):out.append((lo,hi,lc,rc))
    assert out
    return out


def frame(jobs,k,tile=None):
    return membership([s for j,b,rs in jobs if j==k and (tile is None or tile==b) for _,s in rs])


def infer(chain):
    size=len(g.Y)+1
    sig=np.zeros(len(ck.NOW),dtype=np.int64)
    for k,(lab,_) in chain:
        sig=sig*size+lab[pl.WALKS[:,k]]
    _,sub,ids=np.unique(sig,return_index=True,return_inverse=True)
    table=[]
    for trip in pl.WALKS[sub]:
        prev=None
        for k,(lab,groups) in chain:
            B=groups[lab[trip[k]]]
            prev=B if prev is None else propagate(prev,B,(k-last)*g.V)
            last=k
        table.append(cut([(a,b)for a,b,_,_ in prev]))
    return np.asarray(table,dtype=np.int16)[ids.ravel()]


def schedule(j):
    jobs,now,rules,_=cm.get_plans(j)
    opts=ck.masks(ck.metadata(jobs))
    recent={}
    for view in np.unique(now):
        _,ranked=select(np.flatnonzero(now==view),hz.CUT,opts,(40,80))
        ok=[c for c in ranked if c.coverage>0]
        recent[view]=ck.addr(min(ok,key=lambda c:(-c.header.time_ms,len(c.header.rays),c.header.tile)) if ok else None)
        assert (recent[view]=='skip')==(rules['window'][view]=='skip')
    rules['latest']=recent
    return j,jobs,now,rules


def evaluate(frozen,original):
    j,jobs,now,rules=frozen
    frames=[(k,frame(jobs,k)) for k in range(3)]
    assert np.array_equal(now,frames[2][1][0])
    base=infer(frames[2:])
    full=infer(frames)
    prior=pl.worst_case(now[ck.NOW])
    oracle=ck.oracle(jobs,now)
    assert (base<=prior).all() and (full<=oracle).all() and (base<=full).all()
    single={'skip':base}
    rays={'skip':0}
    grid={'skip':prior}
    for k,b,r in jobs:
        if k==2:continue
        name=f'{b}@{g.S[k]}'
        rays[name]=len(r)
        single[name]=infer([(k,frame(jobs,k,b)),frames[2]])
        grid[name]=pl.worst_case(pl.join(now[ck.NOW],pl.signatures((k,b,r))))
        assert (single[name]<=grid[name]).all()
        assert (base<=single[name]).all() and (single[name]<=full).all()
    for m in METHODS:
        group=rules[m]
        picked=np.asarray([group[v]for v in range(int(now.max())+1)])[now[ck.NOW]]
        reads=int((picked!='skip').sum())
        samples=sum(rays[a]*int((a==picked).sum()) for a in rays)
        continuous=np.empty_like(base)
        discrete=np.empty_like(prior)
        for a in np.unique(picked):
            mask=picked==a
            continuous[mask]=single[a][mask]
            discrete[mask]=grid[a][mask]
        if m!='latest':
            before=original[j,m]
            assert (reads,int((oracle-prior).sum()),int((discrete-prior).sum()))==before
        for mode,c,x,f in [('grid',prior,discrete,oracle),('interval',base,continuous,full)]:
            yield dict(mask=j,mode=mode,rule=m,cases=len(pl.WALKS),reads=reads,rays=samples,
                       eligible=int((f-c).sum()),recovered=int((x-c).sum()),
                       eligible60=int(((c<=60)&(f>60)).sum()),recovered60=int(((c<=60)&(x>60)).sum()),
                       eligible_if_no_read=int((f-c)[picked=='skip'].sum()),
                       moves_lost_to_recheck=int((discrete-continuous).sum()) if mode=='interval' else 0)


def summarize(records):
    rng=np.random.default_rng(20261222)
    units=rng.integers(0,128,(20000,128))
    for mode in ('grid','interval'):
        by={m:[r for r in records if r['mode']==mode and r['rule']==m] for m in METHODS}
        for m in METHODS:
            assert len(by[m])==128
            sums={k:sum(r[k] for r in by[m]) for k in list(by[m][0])[3:]}
            diff=np.asarray([a['recovered']-b['recovered']for a,b in zip(by['window'],by[m])])
            den=np.asarray([r['eligible']for r in by[m]])
            assert all(a['mask']==b['mask'] and a['eligible']==b['eligible'] and a['reads']==b['reads']
                       for a,b in zip(by['window'],by[m]))
            lo,hi=np.quantile(100*diff[units].sum(1)/den[units].sum(1),[.025,.975])
            yield dict(mode=mode,rule=m,**sums,
                       percent=round(100*sums['recovered']/sums['eligible'],6),
                       percent60=round(100*sums['recovered60']/sums['eligible60'],6),
                       ray_minus_rule_pp=round(100*diff.sum()/den.sum(),6),
                       low=round(lo,6),high=round(hi,6),
                       higher=int((diff>0).sum()),tied=int((diff==0).sum()),lower=int((diff<0).sum()))


def main(directory):
    assert np.array_equal(np.asarray([cut([(y,y)])for y in g.Y]),hz.CUT)
    with (OUT/'matched_by_mask.csv').open(encoding='utf-8-sig') as fp:
        original={(int(r['mask']),r['method']):tuple(int(r[t]) for t in ('reads','eligible','recovered'))
                  for r in csv.DictReader(fp)}
    replay=[schedule(i)for i in range(64,192)]
    records=[r for plan in replay for r in evaluate(plan,original)]
    totals=list(summarize(records))
    directory.mkdir(parents=True,exist_ok=True)
    write(directory/'interval_by_mask.csv',records)
    write(directory/'interval_totals.csv',totals)
    for row in totals:
        print(*(row[k]for k in ('mode','rule','eligible','recovered','percent','ray_minus_rule_pp','low','high')))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=OUT)
    main(parser.parse_args().out)
