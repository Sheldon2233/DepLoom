"""Price an optional final query when the current visit can already proceed.

This is a separate experiment on two new panels. The branch predictor uses
the current local mixture all the way to the end of a hypothetical read.
It maximizes over a common address within each future observation, never
over the hidden disk location or motion mode. See credit-protocol.md.
"""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
from time import perf_counter
import argparse
import numpy as np

from belief import Camera, CLEAR, reach, BITS, adj, mask
from control import TOL
from coupled import W, indices, supported
from forecast import motion
from rounds import Planner, attainable, run, COLS, legal
from route import CUT, XY, DATA, disturbances, min_gap
from compare import check_csv

CREDIT={'repeat':(2753011,512),'shift':(3610003,512)}
METHODS=('weighted','blind','separate','limited','screen','save_all','save_one')
FEE=.01


@lru_cache(None)
def factors():
    """Conditional last two transitions, indexed by four-frame walk."""
    u,v,idx,dest,pu,pp=motion()
    a,b,c=(idx[W[k],W[k+1]] for k in range(3))
    likelihood=[]
    for law in (pu,pp):
        tr=lambda i,j:np.sum(np.where(dest[i]==j[:,None],law[i],0.),axis=1)
        likelihood.append(tr(a,b)*tr(b,c))
    return a,c,np.array(likelihood)


def forward(prior,pos):
    """Predict an eight-frame excursion. Preserve velocity across its return."""
    u,v,idx,dest,pu,pp=motion()
    a,c,f=factors()
    prob=[]
    for m,law in enumerate((pu,pp)):
        d=np.zeros(len(u))
        d[pos]=prior[m]
        for j in range(6):
            d=np.bincount(dest.ravel(),weights=(law*d[:,None]).ravel(),minlength=len(u))
        prob.append(f[m]*d[a])
    prob=np.array(prob)
    assert abs(prob.sum()-1)<1e-10
    return prob


class Reserve(Planner):
    def __init__(self,c):
        super().__init__(c)
        self.saving={}
        self.prediction={}
        self.novel={}

    def option(self,key,take,w):
        """Gain from allowing a read at the next free frame after take.

        The last visit has one required side. If dispatch is available
        for free it already attains value 1. A blocked future decision may
        buy just one tile, including its effect on a subsequent wait.
        """
        tag=key,take,w
        if tag in self.saving:return self.saving[tag]
        i=key[0]
        x=key[-1]
        r=1-take
        if key not in self.prediction:
            prior,pos,_=self.partition(key)
            self.prediction[key]=forward(prior,pos)
        dist=self.prediction[key]
        edge=factors()[1]
        gain=0.
        for now,y in self.cam.possible(reach(x,8)):
            clear=CLEAR[r,40]
            if not y&~clear or not y&CLEAR[r,42]:continue
            projected=self.update(i,key[1:],take,40,8,now)
            assert projected[-1]==y
            ids=indices(y)
            ids=ids[supported(reach(x,5))[W[0,ids]]]
            assert len(ids)>0
            p=dist[:,ids]
            assert np.min(p)>0.
            edges=edge[ids]
            mass=float(p.sum())
            stay=self.tail.gain(y,1,r,w*2,2)[:,edges]
            best=0.
            for k,branches in self.partition(projected)[2]:
                if not any(not s[-1]&~CLEAR[r,42] for z,num,s,m in branches):continue
                t,strip,tile,_=self.cam.live[projected[0]][k]
                codes=tile.code[W[t,ids]]
                delta=0.
                for z,num,s,m in branches:
                    kept=codes==z
                    assert int(kept.sum())==num
                    g=s[-1]
                    wait=2 if g&~CLEAR[r,42] else 0
                    value=self.tail.gain(g,1,r,2*w,wait)[:,edges[kept]]
                    delta+=float((p[:,kept]*(value-stay[:,kept])).sum())
                best=max(best,delta-FEE*mass)
            gain+=best
        assert -TOL<=gain<=1+TOL
        self.saving[tag]=gain
        return gain

    def choose(self,key,n,r,w,b,name):
        if name not in ('save_all','save_one'):
            return super().choose(key,n,r,w,b,name)
        old='limited' if name=='save_all' else 'screen'
        result=super().choose(key,n,r,w,b,old)
        if n!=2 or b!=1 or result[0]<0:return result
        tag=key,n,r,w,old
        if tag in self.novel:return self.novel[tag]
        free=self.score(key,n,r,w)['blind']
        take=free[1][None][2]
        if take is None:return result
        prior,pos,options=self.partition(key)
        skip=self.details[key,n,r,w][0]
        branches=next(bs for k,bs in options if k==result[0])
        read=sum(self.branch(n,r,w,s[-1],42,p,pos)[1][0] for z,num,s,p in branches)
        assert read>skip+FEE-1.e-10
        option=self.option(key,take,w)
        assert skip+option<=1+1.e-9
        prefer=read<=skip+option+FEE+TOL
        self.novel[tag]=free if prefer else result
        return self.novel[tag]


def load_camera(split,cam,ph):
    with np.load(DATA/('newviews.npz' if split=='shift' else 'route.npz'),allow_pickle=False) as f:
        return Camera(f['masks'][cam,ph],f['images'][ph])


def block(args):
    split,cam,ph=args
    start=perf_counter()
    p=Reserve(load_camera(split,cam,ph))
    totals=defaultdict(Counter)
    seed,runs=CREDIT[split]
    for ap,m in product(range(2),range(2)):
        a,s=disturbances(cam*4+ap*2+ph,m,seed,runs)
        for ix,(arr,sign) in enumerate(zip(a,s)):
            row=arr.tolist()
            sign=int(sign)
            checked=set()
            def check(t,side,h):
                if (t,side,h) in checked:return
                gap=min_gap(XY[arr[t:t+9]],side,h)
                if gap<=2:raise ValueError((split,cam,ph,ap,m,ix,t,side,h,gap))
                checked.add((t,side,h))
            oracle=attainable(row,sign)
            vals={k:run(p,row,sign,ap,2,k,check) for k in METHODS}
            for k,v in vals.items():
                assert v[0]<=oracle and v[2]<=2
                c=totals[ap,m,k]
                c.update(dict(zip(COLS,v)))
                c.update(runs=1,known=oracle,breaches=0,changes=0)
                for j,u in vals.items():
                    c['win_'+j]+=int(v[0]>u[0])
                    c['loss_'+j]+=int(v[0]<u[0])
                if k in ('save_all','save_one'):
                    ref='limited' if k=='save_all' else 'screen'
                    def actions(name):
                        return [r[:10] for r in run(p,row,sign,ap,2,name,check,True)]
                    diff=actions(ref)!=actions(k)
                    if not diff:assert vals[ref]==v
                    c['changes']+=int(diff)
    print(*args,'seconds',round(perf_counter()-start,1),'forecasts',len(p.saving),flush=True)
    return [dict(split=split,camera=cam,phase=ph,approach=ap,persistent=m,cap=2,method=k,**r)
            for (ap,m,k),r in totals.items()]


def summary():
    from fixtures import records
    from task_stats import compare,merge
    rows=[]
    for split in CREDIT:
        g=defaultdict(lambda:defaultdict(Counter))
        seen=set()
        for r in records(DATA/f'credit_{split}.csv'):
            k=r['method']
            ap,m,ph,cam=[int(r[t]) for t in ('approach','persistent','phase','camera')]
            tag=k,cam,ap,ph,m
            assert tag not in seen and r['split']==split and r['cap']=='2'
            seen.add(tag)
            v={i:int(j) for i,j in r.items() if i not in ('approach','persistent','phase','camera','method','split','cap')}
            assert v['runs']==CREDIT[split][1] and not v['breaches']
            assert v['done']<=v['known'] and v['reads']<=2*v['runs']
            for model in ('both',str(m)):g[model,k][cam].update(v)
        assert seen==set(product(METHODS,range(12),range(2),range(2),range(2)))
        for m in ('both','0','1'):
            for k,j in [('save_all','limited'),('save_one','screen'),('limited','weighted'),
                        ('limited','separate'),('limited','blind'),('limited','screen')]:
                t=g[m,k]
                result=compare(t,g[m,j],j)
                changes=merge(t)['changes'] if k.startswith('save') else ''
                if changes!='':assert changes>=result['wins']+result['losses']
                rows.append(dict(split=split,pop=m,method=k,changes=changes,**result))
    return rows


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--write',action='store_true')
    a.add_argument('--summary',action='store_true')
    opt=a.parse_args()
    if not opt.summary:
        for split in CREDIT:
            tasks=[(split,i,j) for i,j in product(range(12),range(2))]
            if opt.jobs==1:result=list(map(block,tasks))
            else:
                with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
                    result=list(pool.map(block,tasks))
            check_csv(DATA/f'credit_{split}.csv',sum(result,[]),opt.write)
    rows=summary()
    check_csv(DATA/'credit_pairs.csv',rows,opt.write)
    for r in rows:
        if r['pop']=='both':
            print(*[r[k] for k in ('split','method','reference','changes','wins','losses','delta_pp','lo','hi')])
