"""Two rounds with one visit to each side in a round.

The 40 ms camera period, 80 ms wait and 320 ms slot stay fixed. Both sides
are eligible at the beginning of each round, with the original sign used
only for breaking ties. All choices are functions of the observed state.
"""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
from time import perf_counter
import numpy as np
from forecast import Tail, Forecast
from belief import Camera, CLEAR, BITS, members
from control import TOL
from joint import SPLITS
from route import CUT, XY, DATA, disturbances, min_gap
from compare import check_csv


def sides(n,preferred):
    return (preferred,) if n%2 else (preferred,1-preferred)


def legal(x,n,preferred,h):
    return tuple(r for r in sides(n,preferred) if not x&~CLEAR[r,h])


@lru_cache(None)
def margin(x,r):
    return min(CUT[k,r] for k in members(x))


def first(x,n,r,h,urgent=False):
    feasible=legal(x,n,r,h)
    if not feasible:return None
    if urgent:return min(feasible,key=lambda a:margin(x,a))
    return feasible[0]


class PairTail(Tail):
    def target(self,g,n,side):
        return first(g,n,side,40)


class ShortTail(PairTail):
    """Use the real remaining count for precedence and stop two visits ahead."""
    def __init__(self,camera,minimum):
        super().__init__(camera,2)
        self.minimum=minimum

    def unroll(self,x,n,side,w,steps):
        if n==self.minimum:return self.ones
        return super().unroll(x,n,side,w,steps)


def short_return(p,x,n,r,w,take):
    return p.limited[n].gain(x,n,take,w)


def short_wait(p,x,n,r,w):
    return p.limited[n].gain(x,n,r,w,2)


class Planner(Forecast):
    def __init__(self,c):
        super().__init__(c)
        self.tail=PairTail(c,2)
        self.scores={}
        self.keep_velocity=True
        # A short forecast ends after at most two more visits with the
        # same wait allowance. At an odd count the first target is fixed.
        self.limited={n:ShortTail(c,n-2) for n in (3,4)}
        self.values={}
        self.details={}

    def branch(self,n,r,w,x,h,mass,pos,limit=False):
        """Branch scores include the probability of this response."""
        allowed=legal(x,n,r,h)
        # Parity must carry the real target constraint. For n=3 and
        # depth 2, the following visit is a choice between both sides.
        # The simulator counts 80 ms waits. The tail counts 40 ms frames.
        w=2*w
        tail=self.tail
        def value(take):
            if limit and n>2:
                if take is not None:
                    return short_return(self,x,n,r,w,take)[:,pos]
                return short_wait(self,x,n,r,w)[:,pos]
            return tail.gain(x,n,r if take is None else take,w,2 if take is None else 0)[:,pos]
        wait=float((mass*value(None)).sum())
        values={a:float((mass*value(a)).sum()) for a in allowed}
        # Break a value tie by taking a feasible release, then by target order.
        best=None
        for a in values:
            if best is None or values[a]>values[best]+TOL:best=a
        act=values[best] if allowed else wait
        return (act,best),((wait,None) if wait>act+TOL else (act,best))

    def score(self,key,n,r,w):
        tag=key,n,r,w
        if tag in self.scores:return self.scores[tag]
        total,pos,opts=self.partition(key)
        x=key[-1]
        immediate=first(x,n,r,40)
        def action(h,sets,a):
            return (h if a is not None else 0,sets,a)
        base=[(v,(-1,{None:action(40,key[1:],a)}))
              for v,a in self.branch(n,r,w,x,40,total,pos)]
        sh=self.branch(n,r,w,x,40,total,pos,True)[1] if n>2 else (base[1][0],base[1][1][1][None][2])
        short_skip=(-1,{None:action(40,key[1:],sh[1])})
        def simple(urgent):
            a=first(x,n,r,40,urgent)
            return -1,{None:action(40,key[1:],a)}
        quick=[simple(False),simple(True)]
        sol={'hold':quick[0],'blind':base[1][1],'greedy':quick[0],'weighted':quick[0],
             'urgent':quick[1],'order':base[0][1],'work':base[0][1],
             'joint':base[1][1],'select':base[1][1],'gate':base[0][1],
             'separate':base[1][1],'unlock':base[1][1],'filter':base[1][1]}
        sol.update(short=short_skip,short_skip=short_skip,screen=base[1][1],
                   cheap=base[1][1],local=base[1][1],tight=base[1][1],limited=base[1][1])
        best={'greedy':0,'weighted':0.,'work':base[0][0],'joint':base[1][0],
              'select':base[1][0],'gate':base[0][0],'unlock':0.,'filter':base[1][0]}
        best.update(short=sh[0],tight=base[1][0])
        best.update(two=sh[0])
        sol['two']=short_skip
        best['pend']=base[1][0]
        sol['pend']=base[1][1]
        unblocked=set(legal(x,n,r,40))
        choice=None
        for k,branches in opts:
            unlock=0.
            short=0.
            shortbook={}
            qty=0
            probability=0.
            values=[0.,0.]
            book=[{},{}]
            reactive=[{},{}]
            for z,count,sets,p in branches:
                y=sets[-1]
                new=set(legal(y,n,r,self.h))-unblocked
                if new:unlock+=float(p.sum())
                local=first(y,n,r,self.h)
                if local is not None:
                    qty+=count
                    probability+=float(p.sum())
                reactive[0][z]=action(self.h,sets,local)
                reactive[1][z]=action(self.h,sets,first(y,n,r,self.h,True))
                for j,(u,a) in enumerate(self.branch(n,r,w,y,self.h,p,pos)):
                    values[j]+=u
                    book[j][z]=action(self.h,sets,a)
                if n>2:
                    s,d=self.branch(n,r,w,y,self.h,p,pos,True)[1]
                    short+=s
                    shortbook[z]=action(self.h,sets,d)
            if n<=2:short,shortbook=values[1],book[1]
            if unlock>TOL and short>best['two']+TOL:
                sol['two']=(k,shortbook)
                best['two']=short
            if qty and immediate is None and values[1]>best['pend']+TOL:
                sol['pend']=(k,book[1])
                best['pend']=values[1]
            if short>best['short']+TOL:
                sol['short']=(k,shortbook)
                best['short']=short
            if unlock>TOL and values[1]>best['tight']+TOL:
                sol['tight']=(k,book[1])
                best['tight']=values[1]
            if immediate is None and qty:
                if qty>best['greedy']:
                    best['greedy']=qty
                    sol['greedy']=(k,reactive[0])
                if probability>best['weighted']+TOL:
                    best['weighted']=probability
                    sol['weighted']=(k,reactive[0])
                    sol['urgent']=(k,reactive[1])
                    sol['order']=(k,book[0])
                    sol['separate']=(k,book[1])
                    choice=(k,values[0],book[0])
                if values[0]>best['work']+TOL:
                    best['work']=values[0]
                    sol['work']=(k,book[0])
            if unlock>best['unlock']+TOL:
                best['unlock']=unlock
                sol['unlock']=(k,book[1])
                sol['screen']=(k,book[1]) if values[1]>base[1][0]+.01+TOL else base[1][1]
                sol['cheap']=(k,book[1]) if unlock>=.1 else base[1][1]
                sol['local']=(k,book[1]) if unlock>=.05 else base[1][1]
                sol['filter']=(k,book[1]) if values[1]>base[1][0]+TOL else base[1][1]
            if values[1]>best['joint']+TOL:
                best['joint']=values[1]
                sol['joint']=(k,book[1])
            if qty and immediate is None and values[1]>best['select']+TOL:
                best['select']=values[1]
                sol['select']=(k,book[1])
        if choice and choice[1]>base[0][0]+TOL:
            sol['gate']=(choice[0],choice[2])
        if best['short']<=sh[0]+.01+TOL:sol['short']=short_skip
        sol['limited']=sol['tight'] if best['tight']>base[1][0]+.01+TOL else base[1][1]
        if best['two']<=sh[0]+.01+TOL:sol['two']=short_skip
        if best['pend']<=base[1][0]+.01+TOL:sol['pend']=base[1][1]
        self.details[tag]=(base[1][0],best['tight'],best['unlock'])
        self.values[tag]=(base[1][0],best["joint"])
        self.scores[tag]=sol
        return sol

    def choose(self,key,n,r,w,b,name):
        sol=self.score(key,n,r,w)
        if not b:
            if name in ('short','two'):return sol['short_skip']
            if name in ('pend','screen','cheap','local','tight','limited'):return sol['blind']
            if name in ('joint','select','blind','separate','unlock','filter','cost','adaptive','frugal'):return sol['blind']
            if name in ('work','gate','order'):return sol['order'] if sol['order'][0]<0 else sol['hold']
            if name=='urgent' and sol['urgent'][0]<0:return sol['urgent']
            return sol['hold']
        if name in ('cost','adaptive','frugal'):
            # Price per read in units of task completion probability.
            # adaptive scales with the number of remaining visits per credit.
            v0,v1=self.values[key,n,r,w]
            price={'cost':.01,'frugal':.001,'adaptive':.01*n/b}[name]
            return sol['joint'] if v1-v0>price+TOL else sol['blind']
        return sol[name]


def attainable(row,sign):
    """Exact upper envelope for fixed-duration visits and the same release test."""
    @lru_cache(None)
    def done(n,r,w):
        if n==0:return True
        if w<0:return False
        t=3+48-8*n-2*w
        for a in sides(n,r):
            if 40<CUT[row[t],a] and done(n-1,1-a,w):return True
        return done(n,r,w-1)
    return int(done(4,sign,8))


def run(p,row,sign,ap,cap,name,check,trace=False):
    c=p.cam
    paid_delay=p.h
    t=3
    n,r,w,b=4,sign,8,cap
    key=p.start(c.initial[ap],int(c.sig[row[3]]))
    actions=[]
    tries=failed=probe=wait_clear=swaps=divert=bits=opens=0
    log=[]
    while n and w>=0:
        assert t==3+48-8*n-2*w
        trials=legal(key[-1],n,r,40)
        assert all(g&BITS[y] for g,y in zip(key[1:],row[t-3:t+1]))
        i=key[0]
        k,book=p.choose(key,n,r,w,b,name)
        z=None
        tries+=1
        if k>=0:
            assert b
            f,j,tile,_=c.live[i][k]
            bits+=tile.bits.shape[1]
            z=int(tile.code[row[t+f-3]])
            b-=1
            probe+=int(not any(rec[0] for rec in book.values()))
            divert+=int(bool(trials))
        h,post,a=book[z]
        opens+=int(k>=0 and bool(set(legal(post[-1],n,r,paid_delay))-set(trials)))
        assert all(g&BITS[y] for g,y in zip(post,row[t-3:t+1]))
        if trace:log.append((t-3,n,r,w,b+int(k>=0),trials,k,z,h,a,key[-1].bit_count(),post[-1].bit_count(),p.details[key,n,r,w]))
        if h:
            assert a in sides(n,r) and h==(paid_delay if k>=0 else 40)
            assert not post[-1]&~CLEAR[a,h] and h<CUT[row[t],a]
            swaps+=int(a!=r)
            check(t,a,h)
            actions.append(a)
            r=1-a
            n-=1
            dt=8
        else:
            assert a is None
            wait_clear+=int(bool(legal(post[-1],n,r,paid_delay if k>=0 else 40)))
            failed+=int(k>=0)
            dt=2
            w-=1
        t+=dt
        if n and w>=0:key=p.update(i,post,a,h,dt,int(c.sig[row[t]]))
    assert all(actions[q-1]!=actions[q] for q in range(1,len(actions),2))
    if trace:return log
    return int(n==0),4-n,cap-b,tries,failed,probe,wait_clear,swaps,divert,bits,opens,1920 if n else (t-3)*40

METHODS=('hold','blind','greedy','weighted','urgent','order','gate','work','select','separate','unlock','filter',
         'local','cheap','screen','tight','limited','pend','two','short','frugal','cost','adaptive','joint')
COLS=('done','visits','reads','attempts','misses','probe','wait_clear','swaps','read_clear','visible_bits','opened','ms')


def block(task):
    split,cam,phase=task
    with np.load(DATA/('newviews.npz' if split=='newviews' else 'route.npz'),allow_pickle=False) as f:
        c=Camera(f['masks'][cam,phase],f['images'][phase])
    p=Planner(c)
    start=perf_counter()
    totals=defaultdict(Counter)
    seed,runs=SPLITS[split]
    for ap,m in product(range(2),range(2)):
        paths,signs=disturbances(cam*4+ap*2+phase,m,seed,runs)
        for ix,(a,sgn) in enumerate(zip(paths,signs)):
            row=a.tolist()
            sign=int(sgn)
            checked=set()
            def check(t,side,h):
                if (t,side,h) not in checked:
                    gap=min_gap(XY[a[t:t+9]],side,h)
                    if gap<=2:raise ValueError((task,ap,m,ix,t,side,h,gap))
                    checked.add((t,side,h))
            upper=attainable(row,sign)
            for cap in (2,12):
                vals={name:run(p,row,sign,ap,cap,name,check) for name in METHODS}
                for name,v in vals.items():
                    assert v[0]<=upper and v[2]<=cap
                    count=totals[ap,m,cap,name]
                    count.update(dict(zip(COLS,v)))
                    count.update(runs=1,known=upper,breaches=0)
                    for k,u in vals.items():
                        if k not in ('weighted','urgent','order','blind','separate','unlock','screen',
                                     'cost','two','pend','joint','limited','local','cheap','tight'):continue
                        count['win_'+k]+=int(v[0]>u[0])
                        count['loss_'+k]+=int(v[0]<u[0])
    print(*task,'seconds',round(perf_counter()-start,1),'scores',len(p.scores),
          'tails',len(p.tail.cache),flush=True)
    return [dict(split=split,camera=cam,phase=phase,clock='pair',approach=ap,persistent=m,
                 cap=b,method=k,**r) for (ap,m,b,k),r in totals.items()]


def report(rows):
    groups=defaultdict(Counter)
    for r in rows:
        key=int(r['persistent']),int(r['cap']),r['method']
        groups[key].update({k:int(v) for k,v in r.items() if k in
                         (*COLS,'runs','known','win_weighted','loss_weighted')})
    for key,x in groups.items():
        print(*key,*[x[c] for c in ('done','reads','win_weighted','loss_weighted','probe',
                               'wait_clear','swaps','read_clear','known','runs')])


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--write',action='store_true')
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--split',nargs='+',choices=list(SPLITS),default=['dev'])
    opts=a.parse_args()
    for split in opts.split:
        tasks=[(split,i,j) for i,j in product(range(12),range(2))]
        if opts.jobs==1:
            result=list(map(block,tasks))
        else:
            with ProcessPoolExecutor(max_workers=opts.jobs) as pool:
                result=list(pool.map(block,tasks))
        rows=sum(result,[])
        check_csv(DATA/f'pair_{split}.csv',rows,opts.write)
        report(rows)
