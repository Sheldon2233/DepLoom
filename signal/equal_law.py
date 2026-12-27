"""Reoptimize the first site, second site and stop set while preserving
the conditional law of spending. At each visited (preview, time, credit)
state the comparator has the same probability of one vs two reads. It can
mix serial protocols and parallel endpoints before observing any reply.
"""
from pathlib import Path
from argparse import ArgumentParser
import numpy as np
from wallet import read, subset, LIMITS, KINDS, H
from project import integrate
from summarize import ci
from aggregate import save
from replicate import indices


def hull(first,second,rows):
    """Concave upper boundary. Parallel one- and two-reader sets are endpoints."""
    chain=[(0.,first)]
    for x,y in sorted([(e,p) for p,e in rows if 0<e<1]+[(1.,second)]):
        if y < (1-x)*first+x*second and x<1:
            continue
        if x==chain[-1][0]:
            if y<=chain[-1][1]:
                continue
            chain.pop()
        while len(chain)>=2:
            a,b=chain[-2];c,d=chain[-1]
            if (d-b)*(x-c) > (y-d)*(c-a):
                break
            chain.pop()
        chain.append((x,y))
    return np.array(chain).T


def counterfactual(px,n,fixed,nt,flex):
    # Each frontier point has an exact fixed-address substitute. Interpolation
    # uses only the two surrounding vertices. Variables p and e are public.
    out=flex[:,:,:3].copy()
    for i in np.flatnonzero(nt):
        a=flex[i,:nt[i]]
        f=fixed[i,:n[i],:2]
        x,y=hull(px[i,1],px[i,2],f)
        assert np.all(np.diff(x)>0)
        z=np.interp(a[:,1],x,y)
        assert (z>=a[:,2]-1.e-9).all()
        out[i,:nt[i],2]=z
    return out


def run(src,exe,dest,menu,replica=False):
    index=indices() if replica else None
    tag=KINDS.index(menu)
    data=src/'holdout' if replica else src
    px,_,n,fixed=subset(read(data,'fresh',tag,1),index)
    q,_,nt,flex=subset(read(data,'fresh',tag,2),index)
    assert np.array_equal(px,q)
    alt=counterfactual(px,n,fixed,nt,flex)
    tab=np.load(src/f'wallet-{menu}-route.npy')[0]
    u=integrate(exe,px,nt,alt,tab)
    rows=[];stats=[];blocks={}
    with np.load(dest/f'integrated-{menu}.npz') as data:
        for cap in LIMITS:
            a=u[:,cap]
            v=data[f'route_{cap}']
            # Check the value and every expected spending field against
            # the original active policy. The read-count laws coincide.
            assert np.max(abs(a[:,[0,2,3,4]]-v[:,[0,2,3,4]])) < 1.e-8
            matched=a[:,1];fixed=data[f'stop_{cap}'][:,0]
            assert np.all(matched>=v[:,1]-1.e-8)
            assert np.all(matched<=v[:,0]+1.e-8)
            assert np.all(matched<=data[f'future_stop_{cap}'][:,0]+1.e-8)
            blocks['substitute_'+str(cap)]=matched
            for label,z in [('law',v[:,0]-matched),('refit',matched-v[:,1]),
                            ('spending',fixed-matched)]:
                d=100*z/H
                rows.append((menu,cap,label,matched.mean()/H,d.mean()))
                stats.append(d)
    intervals=ci(stats,np.zeros(200,int))
    np.savez_compressed(dest/f'law-{menu}.npz',**blocks)
    save(dest/f'law-{menu}.csv','menu cap comparison substitute expected_pp low high',
         [(*r,*z) for r,z in zip(rows,intervals,strict=True)])
    print('checked conditional spending',menu,flush=True)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for k in ('exe','src','dest'):
        p.add_argument(k,type=Path)
    p.add_argument('--menu',choices=KINDS)
    p.add_argument('--replica',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    for name in KINDS:
        if not a.menu or name==a.menu:
            run(a.src,a.exe,a.dest,name,a.replica)
