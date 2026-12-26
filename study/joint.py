"""Paired, deadline-limited four-visit rollouts. See joint-protocol.md."""
import argparse
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from time import perf_counter
import numpy as np

from belief import Camera, adj, members, CLEAR, REST, EXC, APP, BITS, FULL, DATA
from control import Continuations
from coupled import Matched
from bridge import timely
from compare import check_csv
from fixtures import records
from route import XY, CUT, min_gap, disturbances

NEW_CAMS=list(product([-90,-50,-10],[-55,55],[355,415]))
SPLITS={'dev':(190241,64),'newpaths':(912713,512),'newviews':(1320917,512)}
CAPS=(0,1,2,4,8,12)
RULES=('reset','retain','reserve','greedy','joint','weighted','coupled')
# A 320 ms slot commits to a visit. Once all eight waits are spent,
# a further wait ends the task. A read costing no transfer time still counts.


def geometry_check(write=False):
    from route_masks import generate
    result=generate(NEW_CAMS)
    dest=DATA/'newviews.npz'
    if write:np.savez_compressed(dest,**result)
    with np.load(dest,allow_pickle=False) as f:
        for k,v in result.items():np.testing.assert_array_equal(v,f[k])


class Rollout:
    def __init__(self,planner):
        self.dp=planner
        self.link=Matched(planner)
        self.cam=planner.cam
        self.h=40+planner.tau
        self.selected={}
        self.immediate={}
        self.apriori={}
        self.map={}
        self.future={}
        self.cleared={}
        self.stream=[tuple(mask_signature(self.cam,m)) for m in self.cam.views]
        self.starts=[[ (idx,*self.cam.start(j)) for j in range(len(self.cam.groups))]
                     for idx in self.cam.initial]

    def advance(self,i,side,h,p,y,now):
        key=i,side,h,p,y,now
        if key in self.future:return self.future[key]
        c=self.cam
        m=c.after[side,h] if h else c.after_wait[i]
        a,b,x=c.future(p,y,h)
        x &= c.groups[now]
        assert x
        k=(m,*c.condition(a,b,x))
        self.future[key]=k
        return k

    def greedy(self,key,side):
        """One-read objective at the known time with complete retained support."""
        tag=key,side
        if tag in self.immediate:return self.immediate[tag]
        _,a,b,x=key
        clear=CLEAR[side,40]
        basic=(-1,{None:(40 if not x&~clear else 0,adj(b)&adj(x),x)})
        best=basic
        score=0
        if x&~clear and x&CLEAR[side,self.h]:
            limit=CLEAR[side,self.h]
            for k,branches in self.cam.options(key):
                value=sum(n for z,n,p,y in branches if not y&~limit)
                if value>score:
                    score=value
                    best=(k,{z:(0 if y&~limit else self.h,p,y) for z,n,p,y in branches})
        self.immediate[tag]=basic,best
        return basic,best

    def choose(self,key,side,n,w,b,rule):
        basic,quick=self.greedy(key,side)
        if rule in ('coupled','weighted'):
            return self.link.decide(key,side,n,w,min(b,n+w),rule)
        if rule=='joint':
            sig=(key,side,n,w,min(b,n+w))
            if sig not in self.selected:self.selected[sig]=self.dp.decide(*sig)
            return self.selected[sig]
        if not b or rule=='retain':return basic
        if rule=='reserve' and b<n and w>0:return basic
        return quick

    def effort(self,row,sign,ap,rule,cap,check,describe=False):
        """Only the last frame's signature or the one selected code is observed."""
        c=self.cam
        w,n,b=8,4,cap
        at=3
        first=int(c.sig[row[at]])
        key=self.starts[ap][first]
        attempts=reads=failed=probe=defer=postpone=save=0
        events=[]
        while n and w>=0:
            i,a,d,x=key
            side=sign ^ (n%2)
            assert x & BITS[row[at]] and a & BITS[row[at-3]] and d & BITS[row[at-2]]
            if rule=='reset':
                key=(i,*c.start(int(c.sig[row[at]])))
                i,a,d,x=key
            attempts+=1
            j,choices=self.choose(key,side,n,w,b,rule)
            skip,fast=self.greedy(key,side)
            if j<0:
                code=None
                if b and fast[0]>=0:save+=1
            else:
                assert b
                b-=1
                reads+=1
                t,strip,tile,_=c.live[i][j]
                code=int(tile.code[row[at+t-3]])
                probe+=int(not any(v[0] for v in choices.values()))
            h,p,y=choices[code]
            assert p & BITS[row[at-1]] and y & BITS[row[at]]
            if describe:
                events.append((at-3,n,w,b+int(j>=0),side,x.bit_count(),j,code,
                               y.bit_count(),h,fast[0],list(choices)))
            if h:
                assert (h in (40+(self.h-40)*(j>=0),60,80)
                        and not y&~CLEAR[side,h] and h<CUT[row[at],side])
                postpone+=int(h>self.h)
                check(at,side,h)
                n-=1
                at+=8
            else:
                defer+=int(not y&~CLEAR[side,self.h if j>=0 else 40])
                failed+=int(j>=0)
                w-=1
                at+=2
            if n and w>=0:
                key=self.advance(i,side,h,p,y,int(c.sig[row[at]]))
        assert reads<=cap and at-3<=48
        if describe:return events
        return (int(n==0),4-n,reads,attempts,failed,probe,defer,postpone,save,
                (at-3)*40 if not n else 1920)

    def continuous(self,row,sign,ap,check):
        live=FULL
        poses=list(APP[ap])+[REST]
        observed=at=0
        n,w=4,8
        while n and w>=0:
            while observed<len(poses):
                if observed:live=adj(live)
                live &= self.stream[poses[observed]][row[observed]]
                observed+=1
            assert live&BITS[row[at+3]]
            side=sign^(n%2)
            if live&~CLEAR[side,40]:
                poses.extend((REST,REST))
                at+=2
                w-=1
            else:
                check(at+3,side,40)
                poses.extend(EXC[side,0])
                n-=1
                at+=8
        return int(n==0),observed


def mask_signature(c,m):
    from fixtures import signature
    from belief import mask
    sig=signature(c.image[:,m])
    group=[mask(sig==j) for j in range(int(sig.max())+1)]
    return [group[j] for j in sig]


FIELDS=('complete','visits','reads','attempts','failed','probe','defer','postpone','save','capped_ms')


def settings(mode):
    if mode=='primary':
        caps=CAPS
        rules=RULES
    else:
        caps=(2,12)
        rules=('reset','greedy','joint','weighted','coupled')
    return [(b,k) for b in caps for k in rules]


def run_block(args):
    split,cam,phase,tau,mode=args
    with np.load(DATA/('newviews.npz' if split=='newviews' else 'route.npz'),allow_pickle=False) as f:
        camera=Camera(f['masks'][cam,phase],f['images'][phase])
    start=perf_counter()
    dp=Continuations(camera,tau,mode=='flex').solve()
    pol=Rollout(dp)
    setup=perf_counter()-start
    keys=settings(mode)
    counts=defaultdict(Counter)
    seed,runs=SPLITS[split]
    for ap,motion in product(range(2),range(2)):
        index=cam*4+ap*2+phase
        paths,signs=disturbances(index,motion,seed,runs)
        for which,(arr,sgn) in enumerate(zip(paths,signs)):
            row=arr.tolist()
            sign=int(sgn)
            checks={}
            def check(at,side,h):
                tag=(at,side,h)
                if tag not in checks:
                    gap=min_gap(XY[arr[at:at+9]],side,h)
                    if gap<=2:raise AssertionError((cam,ap,phase,motion,which,tag,gap))
                    checks[tag]=gap
            bound=int(len(timely(row,sign))==4)
            stream,frames=pol.continuous(row,sign,ap,check)
            trial={(b,name):pol.effort(row,sign,ap,name,b,check) for b,name in keys}
            for (b,name),v in trial.items():
                assert v[0]<=bound and stream<=bound
                c=counts[ap,motion,b,name]
                c.update(dict(zip(FIELDS,v)))
                c.update(runs=1,oracle=bound,stream=stream,frames=frames,breaches=0)
                for other in (n for n in ('greedy','reset','reserve','retain','weighted','joint') if (b,n) in trial):
                    x=trial[b,other][0]
                    c['win_'+other]+=int(v[0]>x)
                    c['loss_'+other]+=int(v[0]<x)
                c['win_stream']+=int(v[0]>stream)
                c['loss_stream']+=int(v[0]<stream)
    print(' '.join(map(str,args)),'states',len(dp.keys),'build',round(setup,2),
          'total',round(perf_counter()-start,2),flush=True)
    return [dict(split=split,camera=cam,phase=phase,approach=ap,persistent=m,
                 tau_ms=tau,mode=mode,cap=b,method=k,**t)
            for (ap,m,b,k),t in counts.items()]

def report(rows):
    g=defaultdict(Counter)
    for r in rows:
        g[int(r['persistent']),int(r['cap']),r['method']].update(
            {k:int(v) for k,v in r.items() if k in FIELDS or k in
             ('win_greedy','loss_greedy','stream','oracle','runs')})
    print('persistent cap method finished visits reads win loss vs greedy, failed probe defer delay skip stream known')
    for k,x in g.items():
        print(*k,*[x[f] for f in ('complete','visits','reads','win_greedy','loss_greedy','failed',
              'probe','defer','postpone','save','stream','oracle')])


def execute(args):
    if args.geometry or 'geometry' in args.mode:geometry_check(args.write)
    for split in args.split:
        for mode,tau in (('primary',2),('flex',2),('cost',0),('cost',4)):
            if mode not in args.mode:continue
            work=[(split,c,p,tau,mode) for c in range(12) for p in (0,1)]
            if args.jobs==1:
                result=[run_block(x) for x in work]
            else:
                with ProcessPoolExecutor(max_workers=args.jobs) as ex:
                    result=list(ex.map(run_block,work))
            rows=sum(result,[])
            check_csv(DATA/f'joint_{split}_{mode}{tau}.csv',rows,args.write)
            report(rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--geometry',action='store_true')
    parser.add_argument('--jobs',type=int,default=1)
    parser.add_argument('--split',nargs='+',choices=list(SPLITS),default=['dev'])
    parser.add_argument('--mode',nargs='+',choices=['primary','flex','cost','geometry'],default=['primary'])
    execute(parser.parse_args())
