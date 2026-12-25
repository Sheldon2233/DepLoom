"""Post hoc same-side control with nine lateral offsets.
An observation class consists of the current depth signature, camera, approach,
sampling offset and direction. All hypothetical histories have equal mass.
"""
from pathlib import Path
import numpy as np
import argparse,csv
from collections import Counter
import station as st
import crossing as ex
from choose_tile import select
WIDTHS=np.arange(10,43,4)
METHODS=('coverage','fixed26','fallback','shared_ray','shared_opt','ray','direct','direct60','opt60','full')
def minimum(key,series):
    res=np.full(key.max()+1,len(ex.Y),int)
    np.minimum.at(res,key,series)
    return res[key]
def direct(pred,label):
    bins=int(label.max())+1
    r=[]
    for v in pred:
        tab=np.bincount(v*bins+label,minlength=(v.max()+1)*bins).reshape(-1,bins)
        n=tab.sum(axis=1)
        r.append(-int(np.sum(n*(n**2-np.sum(tab**2,axis=1)))))
    return np.argmax(r)
def geom():
    original = st.STEP.copy()
    cuts = []
    try:
        for w in WIDTHS:
            st.STEP[1] = float(w)
            cuts.append(ex.deadlines()[:,0])
    finally:
        st.STEP[:] = original
    return np.array(cuts)


def solve(visible,obs,cuts,info,stats,choices):
    y=ex.WALKS[:,2]-90
    grid=ex.points(8)
    heads=sorted((h for h in ex.build_headers(visible,info['side'],8)if h.time_ms<0),key=ex.rank_address)
    model={h:ex.support(h)for h in heads}
    predicted=tuple((h,m[0])for h,m in model.items())
    # Evaluate all possible outcomes for the uniform prior. A recorded row
    # is never used as an input to the selection calls below.
    current=ex.indices(obs[y+8][:,visible[2]]) if visible[2].any()else y*0
    before=minimum(current,y)
    joint=current.copy()
    codes=[];after=[]
    for h in heads:
        ti=ex.LAGS.index(h.time_ms)
        columns=np.searchsorted(grid,np.asarray(h.rays)[:,1])
        bits=obs[ex.WALKS[:,ti]-82][:,columns]
        code=ex.indices(bits)
        key=ex.paircode(current,code)
        codes.append(code)
        after.append(minimum(key,y))
        joint=np.unique(ex.paircode(joint,code),return_inverse=True)[1].ravel()
    full=minimum(joint,y)
    matched=0
    if not heads:return
    after=np.array(after)
    assert np.all((after>=before)&(after<=full)&(full<=y))
    assert np.all(np.diff(cuts,axis=1)>=0)
    high=cuts>60
    for group in np.unique(current):
        ix=np.flatnonzero(current==group)
        ys=np.unique(y[ix])
        if high[:,ys[0]].all()or not high[:,ys[-1]].any():continue
        eligible=(~high[:,ys[:1]]) & high[:,full[ix]]
        den=eligible.sum(axis=1)
        # Gains are computed for every possible member of this *current*
        # observation class. They give an upper reference for a known prior.
        counts=(high[:,after[:,ix]] & (~high[:,ys[0]])[:,None,None]).sum(axis=2)
        assert (counts<=den[:,None]).all()
        rim=ex.rim_scores(ys,model)
        cv=heads.index(ex.choose_one(rim))
        rays=[];scores=[]
        for cut in cuts:
            item,opts=select(ys,cut[:,None],predicted,(40,80))
            gain={r.header:r.coverage for r in opts}
            scores.append([gain.get(h,0)for h in heads])
            rays.append(heads.index(item.header) if item else -1)
        shared_ray=int(np.argmax(np.sum(scores,axis=0))) if np.max(scores) else -1
        base=rays[4]
        shared_opt=int(np.argmax(counts.sum(axis=0)))
        variant={r for i,r in enumerate(rays)if r>=0 and den[i]>0}
        different=len(variant)>1
        no_read=any(r<0 and den[i]>0 for i,r in enumerate(rays))
        if not den.any():continue
        record=dict(**info,y_min=ys[0]+90,y_max=ys[-1]+90,positions=len(ys),histories=len(ix),
                addresses=len(variant),switch=int(different),with_skip=int(no_read),total_eligible=den.sum())
        matched+=int(den.sum())
        pred=[a[ix]for a in codes]
        for i,w in enumerate(WIDTHS):
            if not den[i]:continue
            labels=cuts[i,full[ix]].astype(int)-40
            order={'coverage':cv,'fixed26':base,'fallback':base if base>=0 else cv,
                    'shared_ray':shared_ray,'shared_opt':shared_opt,'ray':rays[i],
                    'direct':direct(pred,labels),'direct60':direct(pred,(labels>20).astype(int)),
                    'opt60':int(np.argmax(counts[i]))}
            row=dict(**record,width=w,eligible=den[i])
            def get(j):return int(counts[i,j]) if j>=0 else 0
            r=stats[int(w)]
            r['eligible']+=int(den[i])
            r['groups']+=1
            r['full']+=int(den[i])
            if different:
                r['switch_eligible']+=int(den[i])
                r['switch_ray']+=get(rays[i])
                r['switch_shared_ray']+=get(shared_ray)
                r['switch_shared_opt']+=get(shared_opt)
            for key,idx in order.items():
                row[key]=ex.address(heads[idx])if idx>=0 else 'skip'
                row['n_'+key]=get(idx)
                r[key]+=get(idx)
            for key in ('fixed26','shared_ray','shared_opt','direct','coverage'):
                j=order[key]
                if rays[i]>=0 and j>=0:
                    r['both_read_'+key]+=int(den[i])
                    r['both_read_net_'+key]+=get(rays[i])-get(j)
                    if rays[i]!=j:r['different_address_'+key]+=int(den[i])
            choices.append(row)
    assert matched==int(((~high[:,before])&high[:,full]).sum())
def run(dest):
    dest.mkdir(exist_ok=True,parents=True)
    cuts=geom()
    stats={int(w):Counter()for w in WIDTHS}
    choices=[]
    for phase in range(8):
        ex.PHASE=phase
        for c,cam in enumerate(ex.CAMERAS):
            obs=ex.record_tops(8)
            for a in ex.APPROACH:
                vis=ex.exposure(cam,a,8)
                for v,s,bits in zip(vis,'LR',obs):
                    solve(v,bits,cuts,dict(phase=phase,camera=c,approach=a,side=s),stats,choices)
        print('phase',phase,'groups',len(choices),flush=True)
    ex.PHASE=None
    keys=list(dict.fromkeys(k for r in stats.values()for k in r))
    rows=[dict(width=w,**{k:r[k]for k in keys})for w,r in stats.items()]
    total={k:sum(v[k]for v in rows)for k in keys}
    ex.write(dest/'step_changes.csv',choices)
    ex.write(dest/'step_counts.csv',rows+[dict(width='all',**total)])
    print(total)
    for k in METHODS:
        print(k,round(100*total[k]/total['eligible'],4))
    with (dest/'pooled.csv').open(encoding='utf-8-sig')as f:
        for row in csv.DictReader(f):
            if row['pitch']!='8':continue
            name='opt60'if row['method']=='expected' else row['method']
            if name in METHODS:
                assert stats[26]['eligible']==int(row['eligible'])
                assert stats[26][name]==int(row['restored']),(row,stats[26][name])
if __name__ == '__main__':
    run(ex.OUT)
