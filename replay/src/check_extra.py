"""Plot inputs and cross-checks. See ../README.md for scope and seeds."""
import csv
from collections import Counter
import numpy as np
from physics import OUT, write
from compare import test_costs, METHODS

def rows(name):
    with (OUT/(name+'.csv')).open(encoding='utf-8')as f:
        return list(csv.DictReader(f))

def direct_delta():
    # Verify the reduced expression against literal weighted edge cutting.
    rng=np.random.default_rng(703413)
    for step in range(120):
        n=3+step%19
        cls=rng.integers(0,1+step%6,n)
        outcomes=rng.integers(0,1+step%5,n)
        edges=[(a,b) for a in range(n) for b in range(a) if cls[a]!=cls[b]]
        remaining=sum(1 for i in range(n) for a,b in edges
                      if outcomes[a]==outcomes[i]==outcomes[b])
        reduced=test_costs(outcomes,cls,np.ones((n,2),int))['direct']
        assert reduced==2*remaining

def check():
    direct_delta()
    total=rows('matched_totals')
    results=rows('matched_by_mask')
    curve=rows('matched_by_time')
    assert len(total)==3*len(METHODS) and len(curve)==41*len(total)
    assert len(results)==192*len(METHODS)
    for z in total:
        sel=lambda row:(z['batch'],z['method'])==(row['batch'],row['method'])
        sub=list(filter(sel,results))
        data=list(filter(sel,curve))
        assert len(sub)==int(z['masks']) and len(data)==41
        for key in ['eligible','recovered']:
            assert sum(int(j[key]) for j in data)==int(z[key])==sum(int(j[key]) for j in sub)
        assert sum(int(j['reads']) for j in sub)==int(z['reads'])
        assert all(int(j['eligible'])==int(j['recovered'])+int(j['disagreement'])
                   and int(j['over_full'])==0 for j in sub)
    # Keep A, B and the new set C separate. Bootstrap the paired masks, never
    # treat the different paths or times of the same trajectory as independent.
    contrasts=[]
    for batch in 'ABC':
        sub=[z for z in results if z['batch']==batch]
        def seq(k,m):
            return np.array([int(z[k])for z in sub if z['method']==m])
        y=seq('recovered','window')
        denom=seq('eligible','window')
        assert (denom>0).all()
        mask=seq('mask','window')
        rng=np.random.default_rng(20261222)
        idx=rng.integers(0,len(y),(20000,len(y)))
        ds=denom[idx].sum(axis=1)
        for m in METHODS:
            assert np.array_equal(mask,seq('mask',m))
            assert np.array_equal(denom,seq('eligible',m))
            if m=='window':continue
            delta=y-seq('recovered',m)
            lo,hi=np.percentile(100*delta[idx].sum(axis=1)/ds,[2.5,97.5])
            contrasts.append(dict(batch=batch,reference=m,
                masks=len(y),eligible=denom.sum(),net=delta.sum(),
                difference_pp=round(100*delta.sum()/denom.sum(),6),
                higher=(delta>0).sum(),tie=(delta==0).sum(),lower=(delta<0).sum(),
                lower_pp=round(lo,6),upper_pp=round(hi,6),
                delta_in_reads=seq('reads','window').sum()-seq('reads',m).sum()))
        if batch=='C':
            d=y-seq('recovered','direct')
            write(OUT/'differences_C.csv',[dict(mask=a,recovered_ours=b,recovered_direct=b-c,
                   eligible=n,difference_pp=round(100*c/n,8)) for a,b,c,n in zip(mask,y,d,denom)])
    write(OUT/'paired_replay.csv',contrasts)
    print('120 weighted-edge checks, all totals and paired differences verified.')
    for row in contrasts:
        if row['batch']=='C' and row['reference']in ('gate_rim','direct','silhouette_coverage'): print(row)
if __name__=='__main__':check()
