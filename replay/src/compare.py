"""First-tile choices under a common read cap. All lengths in mm, times in ms.

The scope of DIRECT used here is the one-step, disjoint-label case of
Chen et al., AAAI 2015, pp. 3514–3515. Each complete two-path feasibility
profile is one label. Graph coloring gives one EC² instance. A model over
possible trajectories gives the priors, not the recorded samples of a run.
See ../README.md for definitions, conditions and independent checks.
"""
import csv
from collections import Counter, defaultdict
from math import fsum, log2
from pathlib import Path
import numpy as np
from physics import OUT, write
import geometry as g
import pilot as pl
import horizon as hz
import check_query as ck
from controls import plan

# Fixed before testing. Groups 0–63 are replayed first for cross-checks.
SETS = (('A',0,32),('B',32,64),('C',64,192))
METHODS = ('gate_rim','window','silhouette_coverage','path_time','t60','direct','ig','gbs','best_expected','direct_free')
TIME = np.arange(40,81)
def outcome_codes(jobs,states):
    """Predict a tile response per model state, then group entire vectors."""
    codes={}
    for k,b,rays in jobs:
        if k==2: continue
        x,s=np.asarray(rays).T
        pred=x*x+(states[:,k,None]-s)**2<=g.RADIUS**2
        ids=np.unique(np.packbits(pred,axis=1),axis=0,return_inverse=True)[1].ravel()
        codes[(g.S[k],b,len(rays))]=ids
    return codes

def group_classes(group,cut):
    d=np.full((int(group.max())+1,2),hz.SENTINEL,dtype=np.int32)
    np.minimum.at(d,group,cut)
    return d[group]

def test_costs(outcome,labels,d):
    """Smaller is better for all four integer or entropy objectives."""
    y=np.unique(outcome,return_inverse=True)[1].ravel()
    nc=int(labels.max())+1
    counts=np.bincount(y*nc+labels,minlength=(int(y.max())+1)*nc).reshape(-1,nc)
    size=counts.sum(axis=1)
    # Unnormalized expected uncut weight. n<=17,925, so n**3 fits int64.
    residual=int((size*(size**2-(counts**2).sum(axis=1))).sum())
    # IG, GBS and one-step expected utility references. Trajectories have
    # equal mass, so factors constant across tiles are omitted.
    entropy=fsum(int(x)*log2(int(x)) for x in size if x>0)
    gbs=int(size @ size)
    upper=-int(group_classes(y,d).sum())
    return dict(direct=residual,ig=entropy,gbs=gbs,best_expected=upper)

def predict(jobs,now,ask):
    """Derive the prior from the speed limit, not sampled history observations."""
    # Enumerate possible states with a bounded velocity on the discrete rail.
    y=np.arange(int(g.Y.min()),int(g.Y.max())+1)
    y0,y1=np.where(abs(y[:,None]-y[None,:])<=int(g.SPEED*40))
    delta=np.arange(-int(40*g.SPEED),int(40*g.SPEED)+1)
    yy=np.column_stack((np.repeat(y0,len(delta)),np.repeat(y1,len(delta)),
                        (y1[:,None]+delta).ravel()))
    yy=yy[(yy[:,2]>=0)&(yy[:,2]<len(y))]
    assert len(yy)==17925 and np.array_equal(g.Y,y)
    current=now[yy[:,2]]
    code=outcome_codes(jobs,y[yy])
    cut=hz.CUT[yy[:,2]]
    # Complete *hypothetical* patterns induce the target decision labels.
    # Terminal clocks encode both path decisions at every integer dispatch time.
    all_obs=np.column_stack([current,*code.values()])
    pattern=np.unique(all_obs,axis=0,return_inverse=True)[1].ravel()
    full=group_classes(pattern,cut)
    choices=defaultdict(dict)
    detail=[]
    for a in np.unique(now):
        a=int(a)
        idx=np.flatnonzero(current==a)
        ylab=np.unique(full[idx],axis=0,return_inverse=True)[1].ravel()
        eligible=ask[a]!='skip'
        options={}
        # One read costs one tile. Break ties by recency, number of rays, ID.
        for (t,b,n),ys in code.items():
            options[(-t,n,b)]=test_costs(ys[idx],ylab,cut[idx])
        for alg in ('direct','ig','gbs','best_expected'):
            addr='skip'
            if eligible or (alg=='direct' and ylab.max()>0):
                key=min(options,key=lambda k:(options[k][alg],*k))
                addr=key[2]+'@'+str(-key[0])
            if alg=='direct':choices['direct_free'][a]=addr if ylab.max()>0 else 'skip'
            choices[alg][a]=addr if eligible else 'skip'
        if eligible:
            for (u,n,b),scores in options.items():
                detail.append(dict(view=a,states=len(idx),profiles=int(ylab.max())+1,
                    tile=b+'@'+str(-u),uncut=scores['direct'],
                    direct=choices['direct'][a],proposed=ask[a]))
    return choices,detail

def get_plans(j):
    jobs=pl.tile_list(j,g.THIN)
    now,rule=plan(jobs)
    more,detail=predict(jobs,now,rule['window'])
    rule.update(more)
    return jobs,now,{k:rule[k] for k in METHODS},detail

def count_at(d):
    return np.bincount(d.ravel()-40,minlength=42)[::-1].cumsum()[::-1][1:]

def evaluate(j,group,item):
    jobs,now,proposals,detail=item
    # The actual archived outcomes are accessed for the first time here.
    initial=pl.worst_case(now[ck.NOW])
    answers={m:ck.after_one(jobs,(now,proposals[m])) for m in METHODS}
    ref=ck.oracle(jobs,now)
    prior=count_at(initial)
    total=count_at(ref)-prior
    assert (total>=0).all() and total.sum()==(ref-initial).sum()
    rows=[]; curve=[]
    for m,(d,addr) in answers.items():
        take=addr!='skip'
        if m not in ('t60','direct_free'):
            assert np.array_equal(take,answers['window'][1]!='skip')
            assert (answers['best_expected'][0]-initial).sum()>=(d-initial).sum()
        assert (d<=ref).all() and (d>=initial).all()
        gain=count_at(d)-prior
        assert gain.sum()==(d-initial).sum()
        rows.append(dict(batch=group,mask=j,method=m,reads=int(take.sum()),
                    cases=len(initial),eligible=int(total.sum()),recovered=int(gain.sum()),
                    complete=int((d==ref).all(axis=1).sum()),
                    disagreement=int((ref-d).sum()),over_full=int((d>ref).sum())))
        curve.append((m,gain,total,int(take.sum())))
    return rows,curve

def main():
    summary=[]; logs=[]; timings=[]; scores=[]
    for name,start,end in SETS:
        # Freeze every choice for the set before accessing any history return.
        plans=[get_plans(i) for i in range(start,end)]
        grouped=defaultdict(list)
        for j,item in enumerate(plans,start):
            scores.extend(dict(batch=name,mask=j,**r)for r in item[3])
            table,curves=evaluate(j,name,item)
            logs.extend(table)
            for m,g,t,reads in curves:grouped[m].append((g,t,reads))
        for m,records in grouped.items():
            gain,total,reads=map(sum,zip(*records))
            for ms,rest,all_ in zip(TIME,gain,total):
                timings.append(dict(batch=name,method=m,time_ms=ms,recovered=rest,eligible=all_))
            sub=[x for x in logs if x['batch']==name and x['method']==m]
            summary.append(dict(batch=name,method=m,masks=len(sub),cases=sum(z['cases'] for z in sub),
                    reads=reads,eligible=total.sum(),recovered=gain.sum(),
                    percent=round(100*gain.sum()/total.sum(),6),complete=sum(z['complete'] for z in sub)))
            print(name,m,int(reads),int(gain.sum()),int(total.sum()),round(100*gain.sum()/total.sum(),3),flush=True)
        if start<64:
            source='one_tile_controls.csv' if start==0 else 'additional_masks.csv'
            with (OUT/source).open(encoding='utf-8')as f:
                by={(int(z['mask']),z['rule']):z for z in csv.DictReader(f)}
            for z in logs:
                if z['batch']!=name:continue
                old=by.get((z['mask'],z['method']))
                if old:
                    for key,other in [('reads','reads'),('eligible','resolvable'),('recovered','resolved'),('complete','matched_all')]:
                        assert z[key]==int(old[other])
    write(OUT/'matched_by_mask.csv',logs)
    write(OUT/'matched_by_time.csv',timings)
    write(OUT/'matched_totals.csv',summary)
    write(OUT/'direct_first_step.csv',scores)
if __name__=='__main__':main()
