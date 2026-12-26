"""Transport the original per-ray score to the v1.3 stopping rule.

Fresh scores match the released selector. A memory-matched variant carries
earlier evidence through the same verifier. The two-round adaptation sums
coverage over eligible directions and acts in preference order.
"""
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from time import perf_counter
import argparse
import numpy as np

from belief import Camera, CLEAR, BITS, adj, mask
from forecast import Forecast
from rounds import legal, sides, run
from dispatch import effort
from credit import load_camera
from joint import SPLITS
from route import DATA, XY, disturbances, min_gap
from compare import check_csv
from fixtures import records

FIXED=('ray','ray_gate','reset','memory_ray','memory_gate','greedy','weighted','conserve')
FLEX=('adapted_ray','weighted','limited','screen')


class Rays(Forecast):
    def __init__(self,c):
        super().__init__(c)
        self.cache={}
        self.columns={}
        self.decision={}
        self.other=None

    def scores(self,key,r,num):
        tag=key,r,num%2
        if tag in self.cache:return self.cache[tag]
        i,*s=key
        action=sides(num,r)
        winner=-1
        best=0
        for k,(t,j,tile,sp) in enumerate(self.cam.live[i]):
            uid=id(tile)
            if uid not in self.columns:
                self.columns[uid]=[(mask(v),mask(~v)) for v in tile.bits.T]
            good=[0,0]
            for col in self.columns[uid]:
                for g in col:
                    y=g&s[t]
                    if not y:continue
                    for a in range(t+1,4):
                        y=adj(y)&s[a]
                    for side in action:
                        if not y&~CLEAR[side,42]:good[side]|=y
            score=sum(g.bit_count() for g in good)
            if score>best:winner,best=k,score
        self.cache[tag]=winner
        return winner

    def select(self,key,n,r,b,name):
        # n=1 fixes the direction. For two rounds the true count sets parity.
        now=legal(key[-1],n,r,40)
        if not b or now:
            return -1,{None:(40 if now else 0,key[1:],now[0] if now else None)}
        tag=key,n%2,r,name
        if tag in self.decision:return self.decision[tag]
        ray=self.scores(key,r,n) if name not in ('reset','greedy','weighted') else -1
        if name in ('ray_gate','memory_gate') and ray<0:
            out=-1,{None:(0,key[1:],None)}
        elif name in ('ray','memory_ray','adapted_ray'):
            if ray<0:out=-1,{None:(0,key[1:],None)}
            else:
                plan={}
                i,*sets=key
                t,j,tile,sp=self.cam.live[i][ray]
                for z,g in enumerate(sp):
                    s=sets.copy()
                    s[t]&=g
                    if not s[t]:continue
                    for a in range(t,0,-1):s[a-1]&=adj(s[a])
                    for a in range(t,3):s[a+1]&=adj(s[a])
                    ok=legal(s[-1],n,r,42)
                    plan[z]=42 if ok else 0,tuple(s),ok[0] if ok else None
                out=ray,plan
        else:
            best=0.
            out=-1,{None:(0,key[1:],None)}
            for k,bs in self.partition(key)[2]:
                plan={}
                val=0.
                for z,count,post,p in bs:
                    ok=legal(post[-1],n,r,42)
                    if ok:val+=float(p.sum()) if name=='weighted' else count
                    plan[z]=42 if ok else 0,post,ok[0] if ok else None
                if val>best+1e-11:
                    out=k,plan
                    best=val
        self.decision[tag]=out
        return out

    def decide(self,key,side,n,w,b,rule):
        if rule=='conserve':return super().decide(key,side,n,w,b,rule)
        if rule in ('ray','ray_gate','reset'):
            # The current signature identifies its original group.
            v=(key[-1]&-key[-1]).bit_length()-1
            key=self.start(key[0],int(self.cam.sig[v]))
        k,plan=self.select(key,1,side,b,rule)
        return k,{z:(h,s) for z,(h,s,a) in plan.items()}

    def choose(self,key,n,r,w,b,name):
        if name=='adapted_ray':
            return self.select(key,n,r,b,name)
        return self.other.choose(key,n,r,w,b,name)


def block(args):
    from policy import Controller
    split,cam,ph=args
    p=Rays(load_camera('shift' if split=='newviews' else 'repeat',cam,ph))
    p.other=Controller(p.cam)
    seed,runs=SPLITS[split]
    ct=defaultdict(Counter)
    for ap,m in product(range(2),range(2)):
        a,s=disturbances(cam*4+ap*2+ph,m,seed,runs)
        for arr,sgn in zip(a,s):
            row=arr.tolist()
            sign=int(sgn)
            checked=set()
            def check(t,side,h):
                if (t,side,h) not in checked:
                    assert min_gap(XY[arr[t:t+9]],side,h)>2
                    checked.add((t,side,h))
            def add(task,b,vals):
                for k,v in vals.items():
                    z=ct[task,ap,m,b,k]
                    z.update(runs=1,done=v[0],visits=v[1],reads=v[2],breaches=0)
                    assert v[2]<=b
                    for ref,u in vals.items():
                        z['win_'+ref]+=int(v[0]>u[0])
                        z['loss_'+ref]+=int(v[0]<u[0])
            for b in (2,12):
                add('fixed',b,{k:effort(p,row,sign,ap,b,k,check) for k in FIXED})
            add('pair',2,{k:run(p,row,sign,ap,2,k,check) for k in FLEX})
    print(*args,'ray scoring verified',flush=True)
    return [dict(split=split,camera=cam,phase=ph,clock=task,approach=ap,persistent=m,cap=b,method=k,**r)
            for (task,ap,m,b,k),r in ct.items()]


def summary():
    from task_stats import compare,merge
    results=[]
    for split in SPLITS:
        g=defaultdict(lambda:defaultdict(Counter))
        def key(z):
            return tuple(z[k] for k in ['clock','cap','camera','phase','approach','persistent','method'])
        old={key(r):r for task in ('pair','fixed') for r in records(DATA/f'{task}_{split}.csv')}
        seen=set()
        for r in records(DATA/f'rays_{split}.csv'):
            assert key(r) not in seen
            seen.add(key(r))
            cl,b,cam,ph,ap,m,k=key(r)
            assert r['split']==split and not int(r['breaches']) and int(r['runs'])==SPLITS[split][1]
            if key(r) in old:
                assert all(r[f]==old[key(r)][f] for f in ('runs','done','visits','reads')),key(r)
            for pop in (m,'both'):
                z=g[cl,int(b),pop,k][int(cam)]
                z.update({i:int(v) for i,v in r.items() if i not in ('split','camera','phase','approach','clock','persistent','method','cap')})
        assert len(seen)==96*(2*len(FIXED)+len(FLEX))
        if split=='dev':
            for name,tag in [('ray','per_ray'),('ray_gate','matched'),('reset','mean')]:
                for r in records(DATA/'route.csv'):
                    if r['method']!=tag or r['tau_ms']!='2':continue
                    z=g['fixed',12,r['persistent'],name][int(r['camera'])]
                    assert z['done']==int(r['complete']),(name,z['done'],r['complete'])
        for m in ('both','0','1'):
            for task,cap,names,ref in [('fixed',b,FIXED,k) for b in (2,12)
                  for k in ('ray','memory_ray')]+[('pair',2,FLEX,'adapted_ray')]:
                for name in names:
                    if name==ref:continue
                    a=g[task,cap,m,name]
                    b=g[task,cap,m,ref]
                    assert merge(a)['runs']==SPLITS[split][1]*48*(2 if m=='both' else 1)
                    # compare expects an optional common upper reference
                    res=compare(a,b,ref)
                    results.append(dict(split=split,clock=task,cap=cap,pop=m,method=name,**res))
    return results


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--write',action='store_true')
    a.add_argument('--summary',action='store_true')
    opt=a.parse_args()
    if not opt.summary:
        for split in SPLITS:
            tasks=[(split,i,j) for i,j in product(range(12),range(2))]
            if opt.jobs==1:result=list(map(block,tasks))
            else:
                with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
                    result=list(pool.map(block,tasks))
            check_csv(DATA/f'rays_{split}.csv',sum(result,[]),opt.write)
    rows=summary()
    check_csv(DATA/'ray_pairs.csv',rows,opt.write)
    for r in rows:
        if r['pop']=='both' and r['method'] in ('conserve','limited'):
            print(*[r[k] for k in ('split','clock','cap','method','reference','wins','losses','delta_pp','lo','hi')])
