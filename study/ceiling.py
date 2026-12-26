"""Offline feasibility diagnostic for the fixed-order, 80 ms retry task.

The optimizer knows the entire realized disk path. Every branch must still
earn clearance from its own observations. The minimum read count over all
feasible schedules bounds any online policy using the same verifier.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product

from belief import adj, BITS, CLEAR
from bridge import timely
from compare import check_csv
from credit import load_camera
from fixtures import records
from forecast import Forecast
from joint import SPLITS
from route import CUT, DATA, disturbances

INF=99
CAPS=(0,1,2,4,8,12)


def evidence(c,key,row,t):
    """Distinct actual responses. Keep a paid duplicate of a free support:
    its 42 ms start may expose different surfaces on the next visit.
    """
    yield 0,key[1:]
    seen=set()
    for f,_,tile,sp in c.live[key[0]]:
        layers=list(key[1:])
        layers[f]&=sp[int(tile.code[row[t+f-3]])]
        for i in range(f,0,-1):layers[i-1]&=adj(layers[i])
        for i in range(f,3):layers[i+1]&=adj(layers[i])
        post=tuple(layers)
        if post in seen:continue
        seen.add(post)
        assert all(g&BITS[y] for g,y in zip(post,row[t-3:t+1]))
        yield 1,post


def minimum(p,row,sign,initial,voluntary=True,n0=4,w0=8):
    """Solve the finite DAG. Each edge spends a visit or a retry slot."""
    c=p.cam
    @lru_cache(None)
    def possible(n,w):
        # A true-position scheduler can wait until any later planned start.
        # Its earliest legal schedule on the same grid dominates for success.
        t=3+8*(n0-n)+2*(w0-w)
        while n:
            side=sign^((n0-n)%2)
            while CUT[row[t],side]<=40:
                if not w:return False
                w-=1
                t+=2
            t+=8
            n-=1
        return True

    @lru_cache(None)
    def visit(key,n,w):
        if not n:return 0
        if not possible(n,w):return INF
        t=3+8*(n0-n)+2*(w0-w)
        side=sign^((n0-n)%2)
        clear=not key[-1]&~CLEAR[side,40]
        best=INF
        for paid,post in evidence(c,key,row,t):
            if paid>=best:break
            if clear and not voluntary and paid:break
            h=40+2*paid
            if not post[-1]&~CLEAR[side,h]:
                assert h<CUT[row[t],side]
                if n==1:return paid
                child=p.update(key[0],post,side,h,8,int(c.sig[row[t+8]]))
                best=min(best,paid+visit(child,n-1,w))
            if best==0:return 0
            if w and (voluntary or not clear):
                if paid and (post==key[1:] or not voluntary and not post[-1]&~CLEAR[side,h]):
                    continue
                child=p.update(key[0],post,side,0,2,int(c.sig[row[t+2]]))
                best=min(best,paid+visit(child,n,w-1))
        return best

    try:
        return visit(initial,n0,w0)
    finally:
        visit.cache_clear()
        possible.cache_clear()


def block(arg):
    split,i,ph=arg
    c=load_camera('shift' if split=='newviews' else 'repeat',i,ph)
    p=Forecast(c)
    seed,runs=SPLITS[split]
    rows=[]
    for ap,m in product(range(2),range(2)):
        paths,signs=disturbances(i*4+ap*2+ph,m,seed,runs)
        r=Counter(runs=runs,known=0)
        for arr,sg in zip(paths,signs):
            row=arr.tolist()
            sign=int(sg)
            if len(timely(row,sign))<4:continue
            r['known']+=1
            key=p.start(c.initial[ap],int(c.sig[row[3]]))
            cost=minimum(p,row,sign,key)
            strict=minimum(p,row,sign,key,False)
            assert cost<=strict
            for k in CAPS:
                r['free_'+str(k)]+=int(cost<=k)
                r['forced_'+str(k)]+=int(strict<=k)
        rows.append(dict(split=split,camera=i,phase=ph,approach=ap,persistent=m,**r))
    print(split,i,ph,flush=True)
    return rows


def check(rows):
    def index(r):
        return tuple(str(r[k]) for k in ('split','camera','phase','approach','persistent'))
    table={index(r):r for r in rows}
    assert len(table)==len(rows)==192
    for split in ('newpaths','newviews'):
        for r in records(DATA/f'fixed_{split}.csv'):
            u=table[index(r)]
            assert int(r['runs'])==int(u['runs']) and int(r['known'])==int(u['known'])
            cap='0' if r['method']=='hold' else r['cap']
            assert int(r['done'])<=int(u['free_'+cap])<=int(u['known'])
            if r['method'] in ('hold','greedy','weighted','conserve'):
                assert int(r['done'])<=int(u['forced_'+cap])
        total=Counter()
        for r in rows:
            if r['split']!=split:continue
            total.update({k:int(v) for k,v in r.items() if k!='split'})
            for a,b in zip(CAPS,CAPS[1:]):
                assert int(r['forced_'+str(a)])<=int(r['forced_'+str(b)])<=int(r['free_'+str(b)])
                assert int(r['free_'+str(a)])<=int(r['free_'+str(b)])<=int(r['known'])
        print(split,total['runs'],total['known'],[(k,total['forced_'+str(k)],
              total['free_'+str(k)]) for k in CAPS])


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--write',action='store_true')
    a.add_argument('--summary',action='store_true')
    opt=a.parse_args()
    path=DATA/'ceiling.csv'
    if opt.summary:
        rows=list(records(path))
    else:
        args=product(('newpaths','newviews'),range(12),range(2))
        with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
            rows=sum(pool.map(block,args),[])
        check_csv(path,rows,opt.write)
    check(rows)
