"""Sensitivity of bowl recovery to a matched number of rays within each mask.

For every mask, retain m rays from each indexed nonempty historical tile,
where m is the smallest original tile size for that mask. Consecutive
equal-width index bins supply one deterministic midpoint each. Keep current
observations intact. The complete reference uses all thinned tiles.
"""
import csv
import numpy as np
import geometry as g
import pilot as pl
import check_query as ck
from compare import predict,plan
from physics import OUT, write

KEEP=('gate_rim','window','direct','silhouette_coverage')

def trim(j):
    jobs=pl.tile_list(j,g.THIN)
    m=min(len(rays)for k,b,rays in jobs if k<2)
    new=[]
    for k,b,rays in jobs:
        if k<2:
            ind=[((2*i+1)*len(rays))//(2*m)for i in range(m)]
            assert len(set(ind))==m and ind[-1]<len(rays)
            rays=tuple(rays[i]for i in ind)
        new.append((k,b,rays))
    return m,tuple(new)

def estimate(j):
    size,jobs=trim(j)
    now,choices=plan(jobs)
    option,_=predict(jobs,now,choices['window'])
    choices.update(option)
    return j,size,jobs,now,{m:choices[m]for m in (*KEEP,'direct_free')}

def main():
    # Determine addresses under the new sampling rule before any replay.
    runs=[estimate(j)for j in range(64,192)]
    with (OUT/'matched_by_mask.csv').open(encoding='utf-8')as f:
        orig={int(r['mask']):int(r['eligible'])for r in csv.DictReader(f)
              if r['batch']=='C' and r['method']=='window'}
    result=[]
    for mask,size,jobs,now,plans in runs:
        full=ck.oracle(jobs,now)
        base=pl.worst_case(now[ck.NOW])
        denom=int((full-base).sum())
        assert 0<=denom<=orig[mask]
        assert plans['direct']==plans['direct_free'],mask
        answers={m:ck.after_one(jobs,(now,plans[m]))for m in KEEP}
        active=answers['window'][1]!='skip'
        for method,(after,picked)in answers.items():
            assert (base<=after).all() and (after<=full).all()
            assert np.array_equal(active,picked!='skip'),(mask,method)
            reads=int(active.sum())
            result.append(dict(mask=mask,method=method,per_tile=size,reads=reads,
                sampled_rays=reads*size,eligible=denom,original_eligible=orig[mask],
                recovered=int((after-base).sum())))
    write(OUT/'equal_rays_by_mask.csv',result)
    rng=np.random.default_rng(20261222)
    draws=rng.integers(0,128,(20000,128))
    def values(m,k):
        return np.asarray([r[k]for r in result if r['method']==m],dtype=np.int64)
    y=values('window','recovered')
    den=values('window','eligible')
    bound=100.0/den[draws].sum(axis=1)
    totals=[]
    for method in KEEP:
        numer=values(method,'recovered')
        d=y-numer
        lo,hi=np.percentile(bound*d[draws].sum(axis=1),[2.5,97.5])
        totals.append(dict(method=method,reads=values(method,'reads').sum(),
             sampled_rays=values(method,'sampled_rays').sum(),
             original_eligible=values(method,'original_eligible').sum(),
             eligible=den.sum(),recovered=numer.sum(),
             percent=round(float(100*numer.sum()/den.sum()),6),
             ours_minus_pp=round(float(100*d.sum()/den.sum()),6),
             lower_pp=round(float(lo),6),upper_pp=round(float(hi),6),
             higher=(d>0).sum(),tie=(d==0).sum(),lower=(d<0).sum()))
        print(method,totals[-1]['percent'],totals[-1]['ours_minus_pp'],totals[-1]['lower_pp'],totals[-1]['upper_pp'])
    write(OUT/'equal_rays_totals.csv',totals)
if __name__=='__main__':main()
