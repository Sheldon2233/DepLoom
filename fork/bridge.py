"""Transfer check on the v1.3 two-round kinematic benchmark.

The total route allowance stays at two. Fixed and adaptive schedules can
spend both in one epoch, paying 42 or 44 ms before motion. At an epoch all
use the same v1.3 no-more-paid-reads approximation for later decisions.
Replan using remaining credits. Compare on the *old*, unfiltered paths.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'study'))
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import csv
import numpy as np
from collections import Counter,defaultdict
from time import perf_counter
from credit import load_camera
from rounds import Planner, attainable, legal, sides
from control import TOL
from route import XY, CUT, disturbances, min_gap
from joint import SPLITS
from belief import CLEAR, BITS

FEE=.01
NAMES=('limited','single','fixed','adaptive','open','greedy')
COLS=('done','reads','doubles','already','silent','visits','bits','time')


class Twice(Planner):
    def __init__(self,c):
        super().__init__(c)
        self.pre={}
        self.choice={}
        self.cache={}
        self.switches=0

    def terminal(self,key,n,r,w,k):
        tag=key,n,r,w,k
        if tag not in self.cache:
            total,pos,_=self.partition(key)
            h=40+2*k
            v,a=self.branch(n,r,w,key[-1],h,total,pos)[1]
            self.cache[tag]=(v-FEE*k,(-1,(h if a is not None else 0,key[1:],a)))
        return self.cache[tag]

    def options(self,key):
        if key not in self.pre:
            _,_,opts=self.partition(key)
            self.pre[key]=tuple((i,tuple((z,float(m.sum()),(key[0],*post))
                               for z,_,post,m in vals)) for i,vals in opts)
        return self.pre[key]

    def continuation(self,key,n,r,w):
        stop=self.terminal(key,n,r,w,1)
        best=stop
        out={}
        if stop[0]>=1-2*FEE-TOL:
            return best,out
        for j,bs in self.options(key):
            res=0.
            plan={}
            for z,p,post in bs:
                v,plan[z]=self.terminal(post,n,r,w,2)
                res+=p*v
            if res>stop[0]+TOL:
                out[j]=res,(j,plan)
                if res>best[0]+TOL:best=out[j]
        return best,out

    def tree(self,key,n,r,w,b):
        tag=key,n,r,w,b
        if tag in self.choice:return self.choice[tag]
        stop=self.terminal(key,n,r,w,0)
        ans={m:stop for m in NAMES}
        if b and stop[0]<1-FEE-TOL:
            now=set(legal(key[-1],n,r,40))
            for i,bs in self.options(key):
                single=adapt=0.
                op=False
                p1,p2={},{}
                other=[]
                js=set()
                for z,p,post in bs:
                    v,p1[z]=self.terminal(post,n,r,w,1)
                    op|=bool(set(legal(post[-1],n,r,42))-now)
                    single+=p*v
                    if b>1:
                        (u,p2[z]),opts=self.continuation(post,n,r,w)
                        adapt+=p*u
                        js.update(opts)
                        other.append((z,p,v,opts))
                if single>ans['single'][0]+TOL:
                    ans['single']=single,(i,p1)
                    if b>1:ans['greedy']=adapt,(i,p2)
                if op and single>ans['limited'][0]+TOL:
                    ans['limited']=single,(i,p1)
                if b==1:continue
                if adapt>ans['adaptive'][0]+TOL:ans['adaptive']=adapt,(i,p2)
                if op and adapt>ans['open'][0]+TOL:ans['open']=adapt,(i,p2)
                if single>ans['fixed'][0]+TOL:ans['fixed']=single,(i,p1)
                for j in sorted(js):
                    assert j!=i
                    score=sum(p*opts.get(j,(v,))[0] for z,p,v,opts in other)
                    if score>ans['fixed'][0]+TOL:
                        seq={z:opts[j][1] if j in opts else p1[z] for z,p,v,opts in other}
                        ans['fixed']=score,(i,seq)
            if b==1:
                ans['fixed']=ans['adaptive']=ans['greedy']=ans['single']
                ans['open']=ans['limited']
        assert ans['adaptive'][0]+1.e-9>=ans['fixed'][0]
        self.switches+=int(ans['adaptive'][0]>ans['fixed'][0]+1.e-9)
        self.choice[tag]={m:y[1] for m,y in ans.items()}
        return self.choice[tag]


def play(p,row,sign,ap,name,check):
    c=p.cam
    n,r,w,b=4,sign,8,2
    t=3
    key=p.start(c.initial[ap],int(c.sig[row[3]]))
    double=already=silent=bits=0
    while n and w>=0:
        node=p.tree(key,n,r,w,b)[name]
        now=set(legal(key[-1],n,r,40))
        already+=int(node[0]>=0 and bool(now))
        j=0
        while node[0]>=0:
            i,subs=node
            assert b>0
            if j==0:
                opening=any(set(legal(x[-1],n,r,42))-now for a,vals in p.options(key)
                            if a==i for _,_,x in vals)
                silent+=int(not opening)
            f,_,tile,_=c.live[key[0]][i]
            bits+=tile.bits.shape[1]
            node=subs[int(tile.code[row[t+f-3]])]
            b-=1
            j+=1
        double+=int(j==2)
        h,post,a=node[1]
        assert all(s&BITS[x] for s,x in zip(post,row[t-3:t+1]))
        if h:
            assert a in sides(n,r) and h==40+2*j and not post[-1]&~CLEAR[a,h]
            assert h<CUT[row[t],a]
            check(t,a,h)
            n-=1
            r=1-a
            dt=8
        else:
            assert a is None
            w-=1
            dt=2
        t+=dt
        if n and w>=0:key=p.update(key[0],post,a,h,dt,int(c.sig[row[t]]))
    return int(n==0),2-b,double,already,silent,4-n,bits,1920 if n else (t-3)*40


def block(params):
    split,camera,phase=params
    start=perf_counter()
    p=Twice(load_camera('shift' if split=='newviews' else 'repeat',camera,phase))
    seed,num=SPLITS[split]
    sums=defaultdict(Counter)
    for ap,m in product(range(2),repeat=2):
        rows,signs=disturbances(camera*4+ap*2+phase,m,seed,num)
        for arr,sign in zip(rows,signs):
            row=arr.tolist()
            sign=int(sign)
            checked=set()
            def check(t,a,h):
                if (t,a,h) not in checked:
                    assert min_gap(XY[arr[t:t+9]],a,h)>2
                    checked.add((t,a,h))
            upper=attainable(row,sign)
            vals={z:play(p,row,sign,ap,z,check) for z in NAMES}
            for name,y in vals.items():
                assert y[0]<=upper
                c=sums[ap,m,name]
                c.update(dict(zip(COLS,y)),runs=1)
                for z,w in vals.items():
                    c['win_'+z]+=int(y[0]>w[0])
                    c['loss_'+z]+=int(y[0]<w[0])
    print(split,camera,phase,round(perf_counter()-start,1),'states',len(p.choice),
          'strict',p.switches,'tail',len(p.tail.cache),flush=True)
    return [dict(split=split,camera=camera,phase=phase,approach=ap,persistent=m,
                 method=name,**c) for (ap,m,name),c in sums.items()]


def run(dest,jobs,split):
    tasks=list(product([split],range(12),range(2)))
    with ProcessPoolExecutor(jobs) as pool:
        rows=[r for group in pool.map(block,tasks) for r in group]
    with Path(dest).open('w',encoding='ascii',newline='') as f:
        out=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


if __name__=='__main__':
    run(sys.argv[1],int(sys.argv[2]),sys.argv[3])
