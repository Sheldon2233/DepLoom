"""A one-cell registration error in the dense history. The current preview
is unchanged. Recompute the posterior and the entire policy for each law.
"""
import argparse
from functools import lru_cache
from pathlib import Path
import numpy as np
from fixtures import samples, table, track, FRESH, N, RATES
from scene import encode
from allocation import run, KINDS
from summarize import ci
from aggregate import save


@lru_cache(None)
def noisy(p,s,h):
    a=table(p,s,h)
    offsets=track(p)
    assert len(offsets)==a.nold
    # Integer mass scale: uniform past, then a uniform allowed step to
    # the preview, independently perturb the old registration by one bin
    # with probabilities .1 to each side. Clip reports at track ends.
    mass={}
    for i,xi in enumerate(offsets):
        b=np.flatnonzero(abs(offsets-xi)<=2)
        for j in b:
            q=a.current[j]
            for dx,count in ((-1,1),(0,8),(1,1)):
                z=min(len(offsets)-1,max(0,i+dx))
                cell=mass.setdefault(q,{}).setdefault(z,[10**6,-10**6,0])
                cell[0]=min(cell[0],int(offsets[j]));cell[1]=max(cell[1],int(offsets[j]))
                cell[2]+=count*(6//len(b))
    data={}
    for q,weights in mass.items():
        ids=sorted(weights)
        spans=[tuple(weights[z]) for z in ids]
        assert all(x[0]<=y[0] and x[1]<=y[1] for x,y in zip(spans,spans[1:]))
        assert sum(r[2] for r in spans)==10*sum(a.mass[k] for k in a.by_now[q])
        data[q]=tuple(spans),{k:z for z,k in enumerate(ids)}
    return a.current,data


def observations(limit):
    rows=[]
    for row,tr,phase,grid in samples('fresh'):
        b,i=row[:2]
        if b>=limit:break
        _,_,p,s,u=grid
        rng=np.random.default_rng([634971,b,i])
        noise=rng.choice([-1,0,1],5,p=[.1,.8,.1])
        info=[];realized=[]
        for g,((old,now),h) in enumerate(zip(tr[:,:2],phase)):
            current,d=noisy(p,s,h)
            past=(old+p//2-16)//2;present=(now+p//2-16)//2
            z=min(len(current)-1,max(0,past+noise[g]))
            spans,ix=d[current[present]]
            lo,hi=row[9][g][:2]
            assert (min(t[0] for t in spans),max(t[1] for t in spans))==(lo,hi)
            assert spans[ix[z]][0]<=now<=spans[ix[z]][1]
            info.append((lo,hi,spans))
            realized.append(ix[z])
        change=(*row[:9],info,row[10],realized)
        rows.append(encode(change).split(' ',12))
    assert len(rows)==limit*N
    return rows


def report(src,out):
    rows=[];inputs=[]
    for field in ('bits','noisy'):
        d={}
        for r in RATES:
            with np.load(src/f'{field}-fresh-{r}-12.npz') as data:
                for k in data.files:
                    if k.endswith(('_p','_win','_er')):d.setdefault(k,[]).append(data[k])
        d={k:np.stack(v,axis=1) for k,v in d.items()}
        for i,m in enumerate(KINDS):
            for x,y in [('m21','m12'),('b21','b12'),('b21','f21'),('b21','equal'),('brr','b21')]:
                a,b=[d[t+'_p'][:,:,:,i] for t in (x,y)]
                u,v=[d[t+'_win'][:,:,:,i] for t in (x,y)]
                rows.append([field,m,x,y,a.size,a.mean(),b.mean(),100*(a-b).mean(),
                             100*(u-v).mean(),int((u>v).sum()),int((u<v).sum())])
                inputs.append(100*(a-b).mean((1,2)))
    for row,z in zip(rows,ci(inputs,np.array(FRESH)[:,1]),strict=True):row.extend(z)
    save(out/'sensor.csv','law menu x y n x_prob y_prob expected_pp observed_pp wins losses low high',rows)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('dest',type=Path)
    a.add_argument('exe',type=Path)
    a.add_argument('report',type=Path)
    a.add_argument('--limit',type=int,default=1200)
    a.add_argument('--only-report',action='store_true')
    x=a.parse_args()
    if not x.only_report:
        run('fresh',x.dest,x.exe,x.limit,radius=30.5,records=observations(x.limit),tag='noisy')
    if x.limit==1200:report(x.dest,x.report)
