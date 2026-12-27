"""Replay a setup-time limit from the released CPU samples.

This is a counterfactual accounting test. The preview-only motion is ready
before computation, as is a timer interrupt. We first compute the optimal
compressed parallel action. Immediate dispatch is always allowed. If time remains, evaluate the serial tree.
Timings per rotation are added on the same layout, then summarized by the
median over three rotations. No time is deducted twice from a deadline.
"""
from pathlib import Path
import argparse
import numpy as np
from fixtures import FRESH
from aggregate import save
from query import KINDS

def evaluate(p,f,s,q,available):
    # Arrays: menus x 3 rotations x 1200 layouts. Duration p is for
    # fixed selection, duration s also evaluates and certifies the tree.
    first=np.median(p,axis=1)
    both=np.median(p+s,axis=1)
    assert np.all(both>=first)
    rows=[]
    for m,menu in enumerate(KINDS):
        base,serial,now=[z[:,m] for z in (f,q['route'],q['skip'])]
        for limit in available:
            done=first[m]<=limit
            ready=both[m]<=limit
            static=np.where(done,np.maximum(base,now),now)
            choice=np.where(ready,np.maximum(static,serial),static)
            upper=np.maximum(np.maximum(base,now),serial)
            assert np.min(choice-static)>-1e-9 and np.min(upper-choice)>-1.e-9
            rows.append((menu,limit,done.size,int((~done).sum()),int((done&~ready).sum()),
                         int(ready.sum()),static.mean(),choice.mean(),100*(choice-static).mean(),
                         100*(upper-choice).mean(),*np.percentile(both[m],[50,95,99,100])))
    return rows

def main(src,dest):
    i=np.arange(1200)
    with np.load(dest/'clock.npz') as a:time=a['elapsed']
    with np.load(src/'overlap-fresh-2.npz') as d, np.load(src/'regret-fresh-2.npz') as b:
        f=d['concurrent_p'][i,i%21]
        q={k:b[k][i,i%21] for k in ['route','skip']}
    np.savez_compressed(dest/'timed-values.npz',concurrent=f,**q)
    rows=evaluate(time[:,0],f,time[:,1],q,[1,2,5,10,20,40])
    save(dest/'timeout.csv','menu limit_ms layouts preview_only fixed_only ready fixed choice gain_pp '
         'lost_pp p50_ms p95_ms p99_ms max_ms',rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    main(a.src,a.out)
