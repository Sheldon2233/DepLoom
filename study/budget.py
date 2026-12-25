"""Counterfactual service time for one, two and all planar tiles.

One known motion, service can start at 40 ms. A whole-tile transaction
costs tau ms. Keys, geometry and policies are resident. The archive is also
tested as a single batched transaction. No CPU measurement enters this
exercise. Every selector knows tau, none knows an unread observation.
"""
from itertools import combinations
from collections import Counter
import argparse
import numpy as np
from fixtures import plane, DATA
from compare import check_csv
from envelope import plan

TAU = np.array([0,1,2,3,4,5,6,8,10,12,16,20,24,32,40])
NAMES = ('one','pair','early','greedy','adaptive','serial','packed')


def group(codes, deadlines):
    """Number of compatible histories released under each policy, per cost.

    Full information at time 40 is the common denominator. The second
    address of an adaptive policy depends only on the first observed code.
    """
    m,n = codes.shape
    assert m>=2 and deadlines.min()==40 and deadlines.max()<=81
    # Each code is local to one address. Count its compatible paths and
    # first failure. Read only when a positive recovery is possible.
    lengths = codes.max(axis=1)+1
    weight, best, first = [],[],[]
    for a,k in zip(codes,lengths):
        w = np.bincount(a,minlength=k)
        d = np.full(k,81)
        np.minimum.at(d,a,deadlines)
        weight.append(w[:,None])
        best.append(np.zeros((k,len(TAU)),dtype=np.int64))
        first.append(w[:,None]*(d[:,None]>40+TAU))
    one = np.maximum.reduce([a.sum(axis=0) for a in first])
    pair = np.zeros_like(one)
    early = np.zeros_like(one)
    early_reads = np.zeros_like(one)
    first_pick = np.argmax(np.stack([x.sum(axis=0) for x in first]),axis=0)
    greedy = np.zeros_like(one)
    greedy_reads = np.zeros_like(one)
    for i,j in combinations(range(m),2):
        # Tuple (z_i,z_j) identifies every possible pair outcome.
        key = codes[i]*lengths[j]+codes[j]
        w = np.bincount(key)
        d = np.full(len(w),81)
        np.minimum.at(d,key,deadlines)
        live = np.flatnonzero(w)
        gains = w[live,None]*(d[live,None]>40+2*TAU)
        pair = np.maximum(pair,gains.sum(axis=0))
        for a,code in ((i,live//lengths[j]),(j,live%lengths[j])):
            conditional = np.zeros_like(best[a])
            np.add.at(conditional,code,gains)
            np.maximum(best[a],conditional,out=best[a])
            # Precommit both addresses, but reveal the second only if the
            # first fails and this fixed continuation can help that outcome.
            x=first[a]
            value=np.maximum(x,conditional).sum(axis=0)
            fee=np.where(value>0,n+((conditional>x)*weight[a]).sum(axis=0),0)
            take=(value>early)|((value==early)&(fee<early_reads))
            early[take]=value[take]
            early_reads[take]=fee[take]
    # Release immediately on a sufficient first read. Otherwise select
    # the best continuation for that code, or stop with no further read.
    adaptive = np.zeros_like(one)
    adaptive_reads = np.zeros_like(one)
    for j,(w,x,y) in enumerate(zip(weight,first,best)):
        gain = np.maximum(x,y).sum(axis=0)
        reads = np.where(gain>0,n+((y>x)*w).sum(axis=0),0)
        # The myopic rule skips if no single tile can certify a release.
        take = (first_pick==j)&(one>0)
        greedy[take]=gain[take]
        greedy_reads[take]=reads[take]
        improve = (gain>adaptive) | ((gain==adaptive)&(reads<adaptive_reads))
        adaptive[improve] = gain[improve]
        adaptive_reads[improve] = reads[improve]
    _,labels = np.unique(codes.T,axis=0,return_inverse=True)
    labels = labels.ravel()
    d = np.full(labels.max()+1,81)
    np.minimum.at(d,labels,deadlines)
    post = d[labels,None]
    serial = (post>40+m*TAU).sum(axis=0)
    packed = (post>40+TAU).sum(axis=0)
    assert np.all(one<=greedy) and np.all(greedy<=adaptive)
    assert np.all(one<=early) and np.all(pair<=early) and np.all(early<=adaptive) and np.all(adaptive<=packed)
    assert np.all(serial<=packed) and serial[0]==packed[0]
    assert np.all(one[0]<=pair[0]) and np.all(adaptive_reads<=2*n)
    result = dict(one=one,pair=pair,early=early,greedy=greedy,early_tiles=early_reads,
                  greedy_tiles=greedy_reads,adaptive=adaptive,serial=serial,packed=packed,
                  adaptive_tiles=adaptive_reads)
    for key,k in (('one',1),('pair',2),('serial',m),('packed',m)):
        result[key+'_tiles'] = (result[key]>0)*(n*k)
    return result


def check_oracle(codes,cut):
    """Independent, literal decision tree on small arrays."""
    def parts(ids,a):
        return [ids[codes[a,ids]==o] for o in np.unique(codes[a,ids])]
    js = list(range(len(codes)))
    ids = np.arange(len(cut))
    result = group(codes,cut)
    for i,t in enumerate(TAU):
        def value(rows,k):
            return len(rows) if cut[rows].min()>40+k*t else 0
        def second(rows,j):
            return sum(value(p,2) for p in parts(rows,j))
        best = [0,0,0,0]
        myopic=[]
        for a in js:
            bins = parts(ids,a)
            best[0] = max(best[0],sum(value(p,1) for p in bins))
            best[1] = max(best[1],max(sum(second(p,b) for p in bins) for b in js if b!=a))
            best[2]=max(best[2],max(sum(max(value(p,1),second(p,b)) for p in bins) for b in js if b!=a))
            follow=sum(max([value(p,1)]+[second(p,b) for b in js if a!=b]) for p in bins)
            best[3]=max(best[3],follow)
            myopic.append((sum(value(p,1) for p in bins),follow))
        assert best==[result[name][i] for name in ('one','pair','early','adaptive')]
        v=next(t for t in myopic if t[0]==best[0])
        assert result['greedy'][i]==(v[1] if v[0] else 0)


def run(write=False):
    rng = np.random.default_rng(4307)
    for _ in range(12):
        check_oracle(rng.integers(0,4,(4,24)),np.r_[40,rng.integers(40,82,23)])
    totals = [Counter() for _ in TAU]
    cache = {}
    for s in plane():
        s.tiles=tuple(sorted(s.tiles,key=lambda q:q.order()))
        key = (s.now.tobytes(),tuple((q.frame,q.code.tobytes()) for q in s.tiles))
        if key not in cache:
            table = [Counter(opportunities=2*len(s.sessions)) for _ in TAU]
            labels = s.now[s.sessions[:,-1]]
            for label in np.unique(s.now):
                ids = s.now==label
                walks = s.sessions[labels==label]
                for i in range(2):
                    cut = s.cut[walks[:,-1],i]
                    if cut.min()>40:
                        for c in table:
                            c['current'] += len(cut)
                    elif cut.max()>40:
                        codes = np.stack([q.code[walks[:,q.frame]] for q in s.tiles])
                        res = group(codes,cut)
                        # At zero service cost, this is a one-request instance
                        # of the main solver. Compare every current signature.
                        a = plan(s.graph,s.tiles,ids,(s.cut[:,[i]]>40).astype(int))
                        assert a.totals.max()==res['one'][0]
                        for b,c in enumerate(table):
                            for name,val in res.items():
                                c[name] += int(val[b])
            cache[key] = table
        for dest,source in zip(totals,cache[key]):
            dest.update(source)
    rows = []
    den = totals[0]['packed']
    print('Unique observation models:',len(cache),'eligible at 40 ms:',den)
    for t,c in zip(TAU,totals):
        print(int(t),*[round(100*c[x]/den,3) for x in NAMES])
        rows.append(dict(tau_ms=int(t),eligible_40=den,**c))
    check_csv(DATA/'budget.csv',rows,write)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    run(parser.parse_args().write)
