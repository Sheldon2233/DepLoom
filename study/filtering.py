"""Carry a joint motion-law and incoming-edge posterior through a route.

Only acquired binary measurements enter the update. The final attempted
epoch supplies one process-probability diagnostic per route, before its
action. See filter-protocol.md. No true process ID enters the controller.
"""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
import numpy as np

from compare import check_csv
from control import TOL
from coupled import W, indices, supported
from credit import load_camera,factors
from fixtures import DATA,records
from forecast import motion
from rounds import Planner, run, legal, sides, attainable, COLS
from route import XY,disturbances,min_gap
from task_stats import compare,merge,fmt

PANELS={'repeat':(7321037,256),'shift':(8491021,256)}
METHODS=('limited','separate','prob055')
START=(1,5)  # tenths of prior mass on persistent motion


def initialize(tenths):
    u,v,idx,dest,pu,pp=motion()
    # With no incoming velocity the first move is a uniform neighbor draw.
    f=1./(len(XY)*np.bincount(u)[u])
    a=tenths/10.
    start=np.stack(((1-a)*f,a*f))
    assert abs(start.sum()-1.)<1e-12
    return start


def predict(post,dt):
    """Current edge to the first edge of the next four-frame window."""
    u,v,idx,dest,pu,pp=motion()
    assert dt in (2,8)
    x=post.copy()
    for j in range(dt-2):
        for i,t in enumerate((pu,pp)):
            x[i]=np.bincount(dest.ravel(),weights=(x[i,:,None]*t).ravel(),minlength=len(u))
    assert abs(x.sum()-1.)<1e-10
    return x


class Filter(Planner):
    def __init__(self,c):
        super().__init__(c)
        self.starts={i:initialize(i).tobytes() for i in START}
        self.source=None
        # Per-camera caches contain probabilities derived from observations,
        # never a realized hidden state or the sensor return of an unread tile.
        self.decisions=lru_cache(4000)(self.opt)
        self.after_obs=lru_cache(3000)(self.transition)
        self.pieces=lru_cache(1500)(self.paths)

    def begin(self,prior,carry):
        self.carry=carry
        self.source=self.starts[prior]

    def paths(self,layers):
        ids=indices(layers[-1])
        for i in range(3):ids=ids[supported(layers[i])[W[i,ids]]]
        first,last,trans=factors()
        cols,inverse=np.unique(last[ids],return_inverse=True)
        return ids,first[ids],trans[:,ids],cols,inverse.ravel()

    def weights(self,layers,source):
        ids,first,trans,cols,inv=self.pieces(layers)
        x=np.frombuffer(source,dtype=np.float64).reshape(2,-1)
        m=x[:,first]*trans
        assert (m>0.).all()
        m/=m.sum()
        return ids,m,cols,inv

    def transition(self,layers,source,dt):
        ids,w,cols,inv=self.weights(layers,source)
        end=np.zeros((2,len(motion()[0])))
        for i in range(2):end[i,cols]=np.bincount(inv,weights=w[i],minlength=len(cols))
        return predict(end,dt).tobytes()

    def update(self,idx,sets,side,h,dt,now):
        if self.carry:self.source=self.after_obs(tuple(sets),self.source,dt)
        return super().update(idx,sets,side,h,dt,now)

    def choose(self,key,n,r,w,b,name):
        sols,self.last=self.decisions(key,n,r,w,bool(b),self.source)
        return sols[name]

    def opt(self,key,n,r,w,credit,source):
        ids,m,cols,inv=self.weights(key[1:],source)
        def marginal(keep):
            return np.stack([np.bincount(inv[keep],weights=row[keep],minlength=len(cols)) for row in m])
        now=legal(key[-1],n,r,40)
        mass=marginal(slice(None))
        belief=float(mass[1].sum())
        def best(post,h,pr):
            value,take=self.branch(n,r,w,post[-1],h,pr,cols)[1]
            return value,(h if take is not None else 0,post,take)
        base,command=best(key[1:],40,mass)
        skip=-1,{None:command}
        sol={k:skip for k in METHODS}
        if not credit or len(now)==len(sides(n,r)):return sol,belief
        value=base
        chance=0.
        for k,branches in self.partition(key)[2]:
            if not any(set(legal(g[-1],n,r,42))-set(now) for _,_,g,_ in branches):continue
            f,_,tile,_=self.cam.live[key[0]][k]
            codes=tile.code[W[f,ids]]
            u=v=0.
            book={}
            for z,count,s,_ in branches:
                pr=marginal(codes==z)
                if set(legal(s[-1],n,r,42))-set(now):u+=float(pr.sum())
                a,book[z]=best(s,42,pr)
                v+=a
            if u>chance+TOL:
                chance=u
                if not now:sol['separate']=k,book
                sol['prob055']=(k,book) if u>=.055 else skip
            if v>value+TOL:
                value=v
                sol['limited']=k,book
        if value<=base+.01+TOL:sol['limited']=skip
        return sol,belief


def block(args):
    split,cam,ph=args
    p=Filter(load_camera(split,cam,ph))
    seed,runs=PANELS[split]
    counts=defaultdict(Counter)
    for ap,m in product(range(2),repeat=2):
        paths,signs=disturbances(cam*4+ap*2+ph,m,seed,runs)
        for arr,sg in zip(paths,signs):
            row=arr.tolist()
            sign=int(sg)
            upper=attainable(row,sign)
            checked=set()
            def check(t,a,h):
                if (t,a,h) in checked:return
                assert min_gap(XY[arr[t:t+9]],a,h)>2
                checked.add((t,a,h))
            for prior in START:
                vals={}
                for carry,k in product((False,True),METHODS):
                    p.begin(prior,carry)
                    name=('carry_' if carry else 'local_')+k
                    v=run(p,row,sign,ap,2,k,check)
                    vals[name]=v
                    assert v[2]<=2 and v[0]<=upper
                    c=counts[ap,m,prior,name]
                    c.update(dict(zip(COLS,v)))
                    c.update(known=upper,breaches=0,runs=1,
                             squared_nano=int(round(1e9*(p.last-m)**2)))
                for k,v in vals.items():
                    c=counts[ap,m,prior,k]
                    for j,u in vals.items():
                        c['win_'+j]+=int(v[0]>u[0])
                        c['loss_'+j]+=int(v[0]<u[0])
    print(split,cam,ph,p.decisions.cache_info(),flush=True)
    for f in (p.decisions,p.after_obs,p.pieces):f.cache_clear()
    return [dict(split=split,camera=cam,phase=ph,approach=ap,persistent=m,
                 prior_tenths=prior,method=k,**c) for (ap,m,prior,k),c in counts.items()]


def summary():
    out=[]
    for split in PANELS:
        g=defaultdict(lambda:defaultdict(Counter))
        seen=set()
        for r in records(DATA/f'filter_{split}.csv'):
            cam,ph,ap,m,p=[int(r[k]) for k in ('camera','phase','approach','persistent','prior_tenths')]
            k=r['method']
            key=(cam,ph,ap,m,p,k)
            assert key not in seen and r['split']==split
            seen.add(key)
            c={q:int(v) for q,v in r.items() if q not in ('camera','phase','approach','persistent','prior_tenths','method','split')}
            assert c['runs']==256 and not c['breaches'] and c['reads']<=2*c['runs']
            for pop in ('both',str(m)):g[p,pop,k][cam].update(c)
        assert len(seen)==96*len(START)*2*len(METHODS)
        for p,m in product(START,('both','0','1')):
            pairs=[('carry_'+k,'local_'+k) for k in METHODS]
            pairs.extend([('carry_limited','carry_separate'),('carry_limited','carry_prob055'),
                          ('local_limited','local_separate'),('local_limited','local_prob055')])
            for a,b in pairs:
                x,y=g[p,m,a],g[p,m,b]
                z=compare(x,y,b)
                def brier(u):return fmt(merge(u)['squared_nano']/(1.e9*z['runs']))
                out.append(dict(split=split,prior_tenths=p,pop=m,method=a,brier=brier(x),
                                ref_brier=brier(y),**z))
                if m=='both':
                    print(split,p,a,b,*[z[f] for f in ('done','ref_done','reads','ref_reads','delta_pp','lo','hi')],brier(x),brier(y))
    return out


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--write',action='store_true')
    a.add_argument('--summary',action='store_true')
    opt=a.parse_args()
    if not opt.summary:
        for split in PANELS:
            tasks=[(split,i,j) for i,j in product(range(12),range(2))]
            with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
                rows=sum(pool.map(block,tasks),[])
            check_csv(DATA/f'filter_{split}.csv',rows,opt.write)
    check_csv(DATA/'filter_pairs.csv',summary(),opt.write)
