"""Fixed follow-up on the next 128 occlusion masks (192..319).

Use the same motion family and hypotheses as the main mask batch. No retuning.
The primary outcome counts pairs with higher, tied and lower recovery
for strictly broader coverage. Compare matched ray counts with exactly
equal sets of path/time pairs. Include ties in the denominator.
Secondary outcomes use matched-exposure pairs and per-mask aggregates,
then a check of overall recovery for six fixed one-tile selectors.
This is additional mask validation on an existing geometry, not new hardware.
"""
import argparse
from pathlib import Path
import numpy as np
import compare as cm
import matched_footprints as mf
import check_query as ck
from physics import OUT,write
import pilot as pl

MASKS=range(192,320)
RULES=('window','path_time','gate_rim','direct_free','silhouette_coverage','best_expected')
def main(directory):
    directory.mkdir(exist_ok=True,parents=True)
    allpairs=[mf.schedule(j,'original') for j in MASKS]
    strategies=[cm.get_plans(j) for j in MASKS]
    pairs=[r for z in allpairs for r in mf.replay(z) if r['equal_rays']]
    counts=[]
    for label in ['equal_rays','equal_rays_lag']:
        sample=[r for r in pairs if label=='equal_rays' or r['equal_lag']]
        diff=np.array([r['higher']-r['lower']for r in sample])
        by={m:sum(r['higher']-r['lower']for r in sample if r['mask']==m)
            for m in set(r['mask']for r in sample)}
        masks=np.asarray(list(by.values()))
        counts.append(dict(condition=label,masks=len(by),pairs=len(diff),wins=int((diff>0).sum()),
           ties=int((diff==0).sum()),losses=int((diff<0).sum()),masks_higher=int((masks>0).sum()),
           masks_tied=int((masks==0).sum()),masks_lower=int((masks<0).sum())))
    detail=[]
    for j,(jobs,now,rules,_) in zip(MASKS,strategies):
        base=pl.worst_case(now[ck.NOW])
        all_tiles=ck.oracle(jobs,now)
        gate=np.array([rules['window'][i]!='skip'for i in now[ck.NOW]])
        total=int((all_tiles-base).sum())
        for method in RULES:
            d,a=ck.after_one(jobs,(now,rules[method]))
            take=(a!='skip')
            assert (d>=base).all() and (d<=all_tiles).all()
            detail.append(dict(mask=j,rule=method,requests=len(a),reads=int(take.sum()),read_differences=int((gate!=take).sum()),
                             eligible=total,recovered=int((d-base).sum())))
    results=[]
    for method in RULES:
        val={key:sum(r[key]for r in detail if r['rule']==method)for key in list(detail[0])[2:]}
        results.append(dict(rule=method,**val,percent=round(100*val['recovered']/val['eligible'],6)))
    idx=np.random.default_rng(20261222).integers(0,len(MASKS),(20000,len(MASKS)))
    def vector(rule,field):
        return np.array([r[field]for r in detail if r['rule']==rule],dtype=np.int64)
    for z in results:
        m=z['rule']
        d=vector('window','recovered')-vector(m,'recovered')
        den=vector(m,'eligible')
        assert (den==vector('window','eligible')).all()
        lo,hi=np.quantile(100*d[idx].sum(1)/den[idx].sum(1),[.025,.975])
        z.update(higher=int((d>0).sum()),tied=int((d==0).sum()),lower=int((d<0).sum()),
                 difference_pp=round(100*d.sum()/den.sum(),6),lo=round(lo,6),hi=round(hi,6))
    for f,rows in [('pairs',pairs),('summary',counts),('mask',detail),('recovery',results)]:
        write(directory/f'extra_{f}.csv',rows)
    for r in counts+results:print(r)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=OUT)
    main(ap.parse_args().out)
