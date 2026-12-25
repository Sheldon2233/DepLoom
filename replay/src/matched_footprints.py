"""Post hoc diagnostic. Match pairs by exact path/time footprint and ray count.

A footprint comprises the path/time pairs decidable from some hypothetical
single return. Equal aggregate counts need not imply equal footprints.
Each unordered pair is used once in an observation group. Reuse of histories
across pairs is explicit. Cluster any uncertainty summaries by camera mask.
Actual tile returns enter only during the subsequent replay.
"""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import argparse,csv
import numpy as np
import geometry as g
import horizon as hz
import pilot as pl
import check_query as ck
from ray_budget import trim
from choose_tile import select
from physics import OUT,write

def schedule(j,sampling):
    jobs=pl.tile_list(j,g.THIN) if sampling=='original' else trim(j)[1]
    now=ck.frame_groups(jobs)
    hd=ck.metadata(jobs)
    sup=ck.masks(hd)
    plans=[]
    for view in np.unique(now):
        ys=np.flatnonzero(now==view)
        _,ranked=select(ys,hz.CUT,sup,(40,80))
        opts=[]
        for c in ranked:
            if not c.coverage:continue
            footprint=frozenset((a,h)for a,_,_,_,lo,hi in c.witnesses for h in range(lo,hi+1))
            opts.append((c,footprint))
        if not opts:continue
        max_size=max(len(b) for a,b in opts)
        for (a,b),(c,d) in combinations(opts,2):
            assert a.coverage>=c.coverage
            if b!=d or a.coverage==c.coverage:continue
            same_rays=len(a.header.rays)==len(c.header.rays)
            same_lag=a.header.time_ms==c.header.time_ms
            plans.append((view,a,c,tuple(sorted(b)),int(len(b)==max_size),int(same_rays),int(same_lag)))
    return sampling,j,jobs,now,plans


def replay(frozen):
    sampling,j,jobs,now,plans=frozen
    ref=ck.oracle(jobs,now)
    base=pl.worst_case(now[ck.NOW])
    signals={f"{b}@{g.S[k]}":pl.signatures((k,b,r)) for k,b,r in jobs if k<2}
    cache={}
    def answers(view,ids,z):
        key=view,ck.addr(z)
        if key not in cache:
            cache[key]=pl.worst_case(signals[key[1]][ids],hz.CUT[ck.NOW[ids]])
        return cache[key]
    for view,a,c,ft,top,ray,lag in plans:
        ids=np.flatnonzero(now[ck.NOW]==view)
        x=answers(view,ids,a)
        z=answers(view,ids,c)
        f=ref[ids];y=base[ids]
        assert (f>=x).all() and (f>=z).all() and (x>=y).all() and (z>=y).all()
        # Compare only the common path and time pairs, then the entire window.
        paths,times=map(np.asarray,zip(*ft))
        def gain(v):
            return int(((v[:,paths]>times)&(y[:,paths]<=times)).sum())
        extra=dict(eligible=gain(f),higher=gain(x),lower=gain(z),
                   all_eligible=int((f-y).sum()),all_higher=int((x-y).sum()),all_lower=int((z-y).sum()))
        assert extra['eligible']>0
        yield dict(sampling=sampling,mask=j,view=int(view),top=top,equal_rays=ray,equal_lag=lag,
              paths_times=len(ft),histories=len(ids),high_tile=ck.addr(a),low_tile=ck.addr(c),
              high_score=a.coverage,low_score=c.coverage,high_rays=len(a.header.rays),low_rays=len(c.header.rays),**extra)


def summary(records):
    for s in ('original','equalized'):
        for cond in ('exact','equal_rays','equal_rays_lag','equal_rays_top'):
            rows=[r for r in records if r['sampling']==s and
                  (cond=='exact' or (r['equal_rays'] and (cond=='equal_rays'
                  or (cond=='equal_rays_lag' and r['equal_lag']) or (cond=='equal_rays_top' and r['top']))))]
            if not rows:continue
            t={field:sum(r[field] for r in rows)for field in
               ('eligible','higher','lower','all_eligible','all_higher','all_lower')}
            # Pair counts, with ties in realized recovery explicitly retained.
            diff=np.array([r['higher']-r['lower'] for r in rows])
            totals=np.zeros((128,3),dtype=np.int64)
            for r in rows:totals[r['mask']-64]+=[r['higher'],r['lower'],r['eligible']]
            units=totals[totals[:,2]>0];dd=units[:,0]-units[:,1]
            yield dict(sampling=s,condition=cond,masks=len(units),views=len(set((r['mask'],r['view'])for r in rows)),
                 pairs=len(rows),wins=int((diff>0).sum()),ties=int((diff==0).sum()),losses=int((diff<0).sum()),
                 masks_higher=int((dd>0).sum()),masks_tied=int((dd==0).sum()),masks_lower=int((dd<0).sum()),
                 **t,pct_high=round(100*t['higher']/t['eligible'],5),pct_low=round(100*t['lower']/t['eligible'],5))


def main(directory):
    frozen=[schedule(j,s) for s in ('original','equalized') for j in range(64,192)]
    records=[r for f in frozen for r in replay(f)]
    totals=list(summary(records))
    directory.mkdir(exist_ok=True,parents=True)
    write(directory/'footprint_pairs.csv',records)
    write(directory/'footprint_summary.csv',totals)
    print(','.join(totals[0]))
    for r in totals:print(','.join(map(str,r.values())))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=OUT)
    main(parser.parse_args().out)
