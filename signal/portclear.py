"""Evaluate all simultaneous three-site choices at the 52 ms release."""
import argparse
from pathlib import Path
import numpy as np
from clearance import histories,distances,RATES,save,KINDS


def audit(panel,src,dest,cache):
    hist=histories(panel)
    rows=[]
    for r in RATES:
        with np.load(src/f'triple-{panel}-{r}.npz') as pack:
            y=pack['triple_y'].reshape(-1,len(KINDS))
        assert len(y)==len(hist) and np.array_equal(y,y.astype(int))
        trips=np.stack([y,np.full_like(y,52),np.broadcast_to(np.arange(len(y))[:,None],y.shape)],axis=-1)
        tasks,idx=np.unique(trips.astype(int).reshape(-1,3),axis=0,return_inverse=True)
        for g in (0,200):
            m,c=distances(tasks,hist,cache if not g else cache/'200',r)
            assert np.isfinite(m).all()
            groups=[('distinct',m,c)]
            groups.extend((label,m[s],None) for label,s in zip(KINDS,idx.reshape(y.shape).T))
            for label,z,checks in groups:
                rows.append((panel,r*10,g,label,len(z),checks,z.min(),(z<=30).sum(),(z<=28).sum()))
            print(panel,r,g,len(tasks),c,m.min(),flush=True)
    dest.mkdir(parents=True,exist_ok=True)
    save(dest/f'ports-separation-{panel}.csv',
         'panel speed_mm_s static_g paths n grid_checks min_mm below_reserve below_diameter',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['original','fresh'])
    for k in ('source','out','cache'):p.add_argument(k,type=Path)
    a=p.parse_args()
    audit(a.panel,a.source,a.out,a.cache)
