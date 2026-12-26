"""Robot timing comparison. The simulated plant reveals one current view
and one tile at most. Independent path and clearance checks live here.
"""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from time import perf_counter
import numpy as np
from belief import Camera, CLEAR, BITS, REST, APP, EXC, FULL, adj
from forecast import Forecast
from joint import mask_signature, SPLITS, NEW_CAMS
from route import CUT,XY,DATA,disturbances,min_gap
from compare import check_csv

RULES=('reset','hold','greedy','weighted','threshold','reserve','route','conserve','price')
KEYS=('done','visits','reads','misses','attempts','probe','skipped','ms')


def effort(p,row,sign,approach,cap,name,check,describe=False):
    c=p.cam
    at=3
    n,b=4,cap
    key=p.start(c.initial[approach],int(c.sig[row[at]]))
    slack,attempts,misses,probes,skips=16,0,0,0,0
    details=[]
    while n and slack>=0:
        assert 48-(at-3)==8*n+slack
        side=sign^(n%2)
        attempts+=1
        # A fresh query knows the current view plus historical masks only.
        if name=='reset':key=p.start(key[0],int(c.sig[row[at]]))
        i=key[0]
        assert all(g&BITS[y] for g,y in zip(key[1:],row[at-3:at+1]))
        j,answers=p.decide(key,side,n,slack,b,name)
        cnt=b
        z=None
        if j>=0:
            assert b
            t,strip,tile,_=c.live[i][j]
            z=int(tile.code[row[at+t-3]])
            b-=1
            probes+=int(not any(k[0] for k in answers.values()))
        elif b and key[-1]&~CLEAR[side,40] and key[-1]&CLEAR[side,p.h]:
            skips+=int(p.decide(key,side,n,slack,b,'greedy')[0]>=0)
        h,sets=answers[z]
        assert all(g&BITS[y] for g,y in zip(sets,row[at-3:at+1]))
        if describe:
            details.append((at-3,n,slack,cnt,side,j,z,h,key[-1].bit_count(),sets[-1].bit_count()))
        if h:
            assert h==(p.h if j>=0 else 40) and not sets[-1]&~CLEAR[side,h] and h<CUT[row[at],side]
            check(at,side,h)
            dt=8
            n-=1
        else:
            dt=p.fail if j>=0 else p.step
            misses+=int(j>=0)
            slack-=dt
        at+=dt
        if n and slack>=0:
            key=p.update(i,sets,side,h,dt,int(c.sig[row[at]]))
    if describe:return details
    return (int(n==0),4-n,cap-b,misses,attempts,probes,skips,1920 if n else 40*(at-3))


def reference(c,row,sign,ap,step,check,stream):
    # Privileged benchmark and stream. The exogenous walk does not depend
    # on the robot's earlier visits. Earliest starts dominate for full state.
    truth=[]
    for full in (True,False):
        live=FULL
        pos=list(APP[ap])+[REST]
        observed=0
        n=4
        slack=16
        while n and slack>=0:
            i=len(pos)-1
            side=sign^(n%2)
            if full:
                live=BITS[row[i]]
            else:
                while observed<len(pos):
                    if observed:live=adj(live)
                    live&=stream[pos[observed]][row[observed]]
                    observed+=1
                assert live&BITS[row[i]]
            if live&~CLEAR[side,40]:
                pos.extend([REST]*step)
                slack-=step
            else:
                if not full:check(i,side,40)
                pos.extend(EXC[side,0])
                n-=1
        truth.append(int(n==0))
    return *truth,observed


def block(args):
    split,cam,phase,clocks,caps,rules=args
    with np.load(DATA/('newviews.npz' if split=='newviews' else 'route.npz'),allow_pickle=False) as f:
        c=Camera(f['masks'][cam,phase],f['images'][phase])
    start=perf_counter()
    stream=[tuple(mask_signature(c,m)) for m in c.views]
    counts=defaultdict(Counter)
    seed,runs=SPLITS[split]
    shared={}
    for clock in clocks:
        p=Forecast(c,clock)
        p.tail=shared.setdefault(p.step,p.tail)
        p.menu=shared.setdefault('menu',p.menu)
        p.next=shared.setdefault('next',p.next)
        for ap,m in product(range(2),range(2)):
            paths,signs=disturbances(cam*4+ap*2+phase,m,seed,runs)
            for ix,(a,s) in enumerate(zip(paths,signs)):
                row=a.tolist()
                sign=int(s)
                verified=set()
                def check(t,side,h):
                    if (t,side,h) not in verified:
                        gap=min_gap(XY[a[t:t+9]],side,h)
                        if gap<=2:raise ValueError((cam,ap,phase,m,ix,t,side,h,gap))
                        verified.add((t,side,h))
                known,online,frames=reference(c,row,sign,ap,p.step,check,stream)
                assert online<=known
                for cap in caps:
                    test={rule:effort(p,row,sign,ap,cap,rule,check) for rule in rules}
                    for name,v in test.items():
                        assert v[0]<=known and v[2]<=cap
                        r=counts[clock,ap,m,cap,name]
                        r.update(dict(zip(KEYS,v)))
                        r.update(runs=1,known=known,stream=online,frames=frames,breaches=0)
                        for u in ('greedy','weighted','reset','hold','threshold','reserve','route','conserve'):
                            if u in test:
                                r['win_'+u]+=int(v[0]>test[u][0])
                                r['loss_'+u]+=int(v[0]<test[u][0])
                        r['win_stream']+=int(v[0]>online)
                        r['loss_stream']+=int(v[0]<online)
        print(split,cam,phase,clock,'time',round(perf_counter()-start,1),
              'tails',len(p.tail.cache),'choices',len(p.fast),flush=True)
    return [dict(split=split,camera=cam,phase=phase,clock=cl,approach=ap,persistent=m,cap=b,
                 method=k,**r) for (cl,ap,m,b,k),r in counts.items()]


def report(rows):
    groups=defaultdict(Counter)
    for r in rows:
        key=r['clock'],int(r['persistent']),int(r['cap']),r['method']
        groups[key].update({k:int(v) for k,v in r.items() if k in
                           (*KEYS,'known','stream','win_greedy','loss_greedy','runs')})
    for key,x in groups.items():
        print(*key,*[x[c] for c in ('done','reads','win_greedy','loss_greedy','probe',
                                   'skipped','stream','known','runs')])


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--write',action='store_true')
    a.add_argument('--mode',nargs='+',choices=['fixed','clock'],default=['fixed','clock'])
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--split',nargs='+',choices=list(SPLITS),default=['dev'])
    opts=a.parse_args()
    for split in opts.split:
        for clocks,caps,tag in [(('fixed',),(1,2,4,8,12),'fixed'),
                                (('serial','parallel'),(2,20),'clock')]:
            if tag not in opts.mode:continue
            args=[(split,i,j,clocks,caps,RULES) for i,j in product(range(12),range(2))]
            if opts.jobs==1:
                result=list(map(block,args))
            else:
                with ProcessPoolExecutor(max_workers=opts.jobs) as pool:
                    result=list(pool.map(block,args))
            rows=sum(result,[])
            check_csv(DATA/f'{tag}_{split}.csv',rows,opts.write)
            report(rows)
