"""One rule at a time for the two-round task, without the ablation suite.

Instantiate a Controller(camera) per calibrated setup. At each decision pass
the observed support window, visits left, tie preference, available 80 ms waits
and remaining credits to choose(). Read just the indicated strip if k>=0, then
index the response table with its complete measured pattern. See cases.py.
"""
from itertools import product
from time import perf_counter_ns as clock
from collections import Counter
import argparse
import gc
import numpy as np

from forecast import Forecast
from rounds import PairTail, legal, Planner, run
from control import TOL
from joint import SPLITS
from route import DATA, disturbances
from credit import load_camera
from compare import check_csv

NAMES=('limited','screen','blind','weighted')


class Controller(Forecast):
    """Reference implementation without access to simulator or actual past."""
    def __init__(self,cam):
        super().__init__(cam)
        self.keep_velocity=True
        self.tail=PairTail(cam,2)

    def utility(self,sets,h,n,r,w,pr,edges):
        x=sets[-1]
        top=-1.
        move=0,sets,None
        for a in (*legal(x,n,r,h),None):
            v=self.tail.gain(x,n,r if a is None else a,w*2,2 if a is None else 0)
            score=float((pr*v[:,edges]).sum())
            if score>top+TOL:
                top=score
                move=(h if a is not None else 0,sets,a)
        return top,move

    def choose(self,key,n,r,w,b,name):
        if name not in NAMES:raise KeyError(name)
        prior,edges,opts=self.partition(key)
        now=legal(key[-1],n,r,40)
        initial=key[1:]
        if name=='weighted':
            basic=(-1,{None:(40 if now else 0,initial,now[0] if now else None)})
            if not b or now:return basic
        else:
            base,move=self.utility(initial,40,n,r,w,prior,edges)
            basic=(-1,{None:move})
            if not b or name=='blind' or base>=.99-TOL:return basic
        if n==1 and now:return basic
        # An address must be capable of opening a previously closed side.
        active=[]
        for j,bs in opts:
            chance=0.
            for z,k,post,pr in bs:
                if any(a not in now for a in legal(post[-1],n,r,42)):chance+=float(pr.sum())
            if chance>TOL:active.append((chance,j,bs))
        if not active:return basic
        if name in ('screen','weighted'):
            best=active[0]
            for item in active[1:]:
                if item[0]>best[0]+TOL:best=item
            active=[best]
        if name=='weighted':
            _,j,bs=active[0]
            plan={}
            for z,k,post,pr in bs:
                a=legal(post[-1],n,r,42)
                plan[z]=(42 if a else 0,post,a[0] if a else None)
            return j,plan
        winner=basic
        best=base
        for _,j,bs in active:
            book={}
            value=0.
            for z,k,post,pr in bs:
                u,book[z]=self.utility(post,42,n,r,w,pr,edges)
                value+=u
            if value>best+TOL:
                best=value
                winner=j,book
        return winner if best>base+.01+TOL else basic


class Checked(Planner):
    """Cross-check an independent choice at every decision of four policies."""
    def __init__(self,c):
        super().__init__(c)
        self.direct=Controller(c)
        self.direct.tail=self.tail
        self.direct.menu=self.menu
        self.audit={}
        self.queries=Counter()
        self.unique=Counter()

    def choose(self,key,n,r,w,b,name):
        self.queries[name]+=1
        tag=key,n,r,w,b>0,name
        if tag not in self.audit:
            self.unique[name]+=1
            result=self.direct.choose(key,n,r,w,b,name)
            ref=super().choose(key,n,r,w,b,name)
            assert result==ref,(key,n,r,w,b,name,result[0],ref[0])
            self.audit[tag]=result
        return self.audit[tag]


def audit(split,cam,phase):
    p=Checked(load_camera('shift' if split=='newviews' else 'repeat',cam,phase))
    seed,runs=SPLITS[split]
    results=[]
    for ap,m in product(range(2),range(2)):
        paths,signs=disturbances(cam*4+ap*2+phase,m,seed,runs)
        for arr,sgn in zip(paths,signs):
            for name in NAMES:
                run(p,arr.tolist(),int(sgn),ap,2,name,lambda *args:None)
    for name in NAMES:
        results.append(dict(split=split,cam=cam,phase=phase,method=name,epochs=p.queries[name],
                            evaluated=p.unique[name],mismatch=0))
    return results


def benchmark():
    """Same dev input windows for every selector. Exclude observed responses.

    Take every distinct nonterminal support in locked policy traces over all
    24 camera/phase setups. Recompute choices with the response partition
    and future values cached, bypassing any cache of selected actions.
    """
    summary=[]
    for cam,ph in product(range(12),range(2)):
        start=clock()
        p=Controller(load_camera('repeat',cam,ph))
        requests={}
        for ap,m in product(range(2),range(2)):
            paths,signs=disturbances(cam*4+ap*2+ph,m)
            for row,sgn in zip(paths,signs):
                t,n,r,w,b=3,4,int(sgn),8,2
                c=p.cam
                key=p.start(c.initial[ap],int(c.sig[row[t]]))
                while n and w>=0:
                    args=key,n,r,w,b
                    if args not in requests:
                        requests[args]=p.choose(*args,'limited')
                    j,plan=requests[args]
                    z=None
                    if j>=0:
                        f,strip,tile,_=c.live[key[0]][j]
                        z=int(tile.code[row[t+f-3]])
                        b-=1
                    h,sets,a=plan[z]
                    dt=8 if h else 2
                    if h:n-=1;r=1-a
                    else:w-=1
                    t+=dt
                    if n and w>=0:key=p.update(key[0],sets,a,h,dt,int(c.sig[row[t]]))
        setup=clock()-start
        # Same order of states in each repetition. Rotate the method order.
        test=[q for q,v in requests.items() if v[0]>=0]
        nbytes=sum(x.nbytes for x in p.tail.cache.values())
        print(cam,ph,len(test),'reads',len(requests),'decisions',flush=True)
        if not test:continue
        times={name:[] for name in NAMES}
        for args in test:
            for name in NAMES:p.choose(*args,name)
        for turn in range(4):
            for name in NAMES[turn:]+NAMES[:turn]:
                for args in test:
                    start=clock()
                    v=p.choose(*args,name)
                    t=clock()-start
                    if name=='limited':assert v==requests[args]
                    times[name].append(t)
        for name in NAMES:
            t=np.asarray(times[name]).reshape(4,len(test))
            for j,seq in enumerate(t.T):
                summary.append(dict(cam=cam,phase=ph,state=j,method=name,setup_ns=setup,
                                    unique=len(requests),cache_bytes=nbytes,
                                    **{f'run{k}_ns':int(v) for k,v in enumerate(seq)}))
        del p
        gc.collect()
    return summary


def report():
    from fixtures import records
    rows=list(records(DATA/'decision_time.csv'))
    groups=set()
    for name in NAMES:
        batch=[r for r in rows if r['method']==name]
        ids={(r['cam'],r['phase'],r['state']) for r in batch}
        assert len(ids)==len(batch)>0
        if groups:assert ids==groups
        groups=ids
        x=np.asarray([[int(r[f'run{k}_ns']) for k in range(4)] for r in batch])
        assert np.min(x)>0
        v=np.median(x,axis=1)/1.e6
        print(name,len(v),'windows, median, p95 ms',np.quantile(v,[.5,.95]))
    print('Largest cached tail arrays (MiB)',max(int(r['cache_bytes']) for r in rows)/2**20)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--save',action='store_true',help='Replace machine-specific timing samples')
    a.add_argument('--audit',action='store_true')
    a.add_argument('--write',action='store_true')
    opt=a.parse_args()
    if opt.audit:
        results=[]
        for i,j in product(range(12),range(2)):
            results.extend(audit('dev',i,j))
            print(i,j,'ok',flush=True)
        check_csv(DATA/'decision_audit.csv',results,opt.write)
        print('Cross-checked',sum(z['epochs'] for z in results),'issued decisions')
    if opt.save:check_csv(DATA/'decision_time.csv',benchmark(),True)
    if opt.save or not opt.audit:report()
