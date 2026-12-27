"""Keep the reported symbol supports, change the generating probabilities.

Resample the archived model via bounded density ratios for a shared
offset drift. Exact support ensures that all selected maneuvers remain
admissible. Weighted means here are ordinary, unnormalized importance
estimates. Layout intervals preserve all re-used velocity settings.
"""
import argparse
import numpy as np
from pathlib import Path
from fixtures import N, samples, FRESH, RATES, track
from aggregate import save
from query import KINDS
from summarize import ci


def test(src,output):
    # Sample from the original independent uniform offsets. Under the new
    # law draw a shared, unobserved sign Z and bias each offset toward
    # the same side: p(x|Z) = (1 + Z*c*x/B) / n. The unconditional marginal
    # and the commanded motion bound remain unchanged.
    initial=np.array([t[:,0] for _,t,_,_ in samples('fresh')]).reshape(1200,N,5)
    lim=np.asarray(FRESH)[:,2].reshape(-1,1,1)//2-16
    v=initial/lim
    assert np.max(abs(v))<=1
    runs={}
    for r in RATES:
        with np.load(src/f'open-fresh-{r}-12.npz') as f:
            for key in ('force21','force12','fixforce','free21','free12','fix21'):
                runs.setdefault(key,[]).append(f[key+'_win'])
    perf={k:np.stack(d,1).mean(1) for k,d in runs.items()}
    rows=[];inputs=[]
    for c in (0.,.5,.9):
        w=((1+c*v).prod(-1)+(1-c*v).prod(-1))/2
        ess=w.sum()**2/(w*w).sum()
        for i,m in enumerate(KINDS):
            for x,y in [('force21','force12'),('force21','fixforce'),('free21','free12'),('free21','fix21')]:
                delta=(perf[x][:,:,i]-perf[y][:,:,i])*100
                dp=w*delta
                inputs.append(dp.mean(1))
                rows.append([c,m,x,y,w.size,w.mean(),w.max(),ess,dp.mean(),dp.mean()/w.mean()])
    for row,vals in zip(rows,ci(inputs,np.array(FRESH)[:,1]),strict=True):row.extend(vals)
    save(output/'dependence.csv','drift menu x y histories mean_weight max_weight ess observed_pp '
         'normalized_pp low high',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('output',type=Path)
    x=p.parse_args()
    test(x.src,x.output)
