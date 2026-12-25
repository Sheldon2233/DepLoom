"""One-read comparisons under the same known camera masks and displacement bounds.

No old data are inspected until a complete set of choices has been frozen.
The preselection rules are deliberately simple controls, not implementations
of a named planner. See README for the definitions of the counting units.
"""
import numpy as np
import geometry as g
import horizon as hz
import pilot as p
from physics import OUT, write
from choose_tile import select
from collections import defaultdict
import check_query as check
from silhouette import projected, choose

def rim(support,ys):
    """Count projected edge samples that could change with position.
    A ray counts if either outcome is possible across the candidate set and
    at least one return would exclude a current position. No path is supplied.
    """
    candidates=[]
    for h,s in support:
        subset=s[ys]
        eligible=np.any((subset.any(axis=0) & ~subset.all(axis=0)),axis=-1)
        count=int(eligible.sum())
        if count:
            candidates.append((-count,-h.time_ms,len(h.rays),h.tile))
    if not candidates:return 'skip'
    _,neg_time,_,name=min(candidates)
    return f"{name}@{-neg_time}"

def plan(jobs):
    now=check.frame_groups(jobs)
    headers=check.metadata(jobs)
    support=check.masks(headers)
    joint=projected(headers,g.Y,g.RADIUS,g.SPEED)
    choices=defaultdict(dict)
    for k in np.unique(now):
        ys=np.flatnonzero(now==k)
        choices['rim'][k]=rim(support,ys)
        basic,_=select(ys,hz.CUT,support,(40,80),by_position=False)
        choices['path_time'][k]=check.addr(basic)
        # Two matched-read controls. Restrict the rim rule to paths in
        # question, then to the same list of motion-relevant addresses.
        choices['gate_rim'][k]=choices['rim'][k] if basic else 'skip'
        _,ranked=select(ys,hz.CUT,support,(40,80))
        feasible={z.header for z in ranked if z.coverage>0}
        choices['gate_only'][k]=rim([(h,a)for h,a in support if h in feasible],ys)
        for rule in ('joint','coverage'):
            dec,_=choose(ys,hz.CUT,joint,(40,80),rule)
            choices['silhouette_'+rule][k]=check.addr(dec)
        for label,win in [('t40',(40,40)),('t60',(60,60)),('t80',(80,80)),('window',(40,80))]:
            winner,_=select(ys,hz.CUT,support,win)
            choices[label][k]=check.addr(winner)
    return now,choices

def run(start,filename):
    sets=[p.tile_list(k,g.THIN)for k in range(start,start+32)]
    plans=[plan(jobs)for jobs in sets]
    records=[]
    for j,(jobs,(now,choices)) in enumerate(zip(sets,plans)):
        current=p.worst_case(now[check.NOW])
        outputs={rule:check.after_one(jobs,(now,a)) for rule,a in choices.items()}
        full=check.oracle(jobs,now)
        assert np.array_equal(outputs['window'][1]=='skip',outputs['gate_only'][1]=='skip')
        assert np.array_equal(outputs['window'][1]=='skip',outputs['gate_rim'][1]=='skip')
        assert (current<=full).all()
        for rule,(picked,ids) in outputs.items():
            assert (current<=picked).all() and (picked<=full).all()
            records.append(dict(mask=start+j,rule=rule,walks=len(current),reads=int((ids!='skip').sum()),
                       resolvable=int((full-current).sum()),resolved=int((picked-current).sum()),
                       missed=int((full-picked).sum()),matched_all=int((full==picked).all(axis=1).sum()),
                       cases_with_gain=int((full!=current).any(axis=1).sum()),
                       gained_any=int((picked!=current).any(axis=1).sum()),
                       resolved60=int(((current<=60)&(picked>60)).sum()),
                       resolvable60=int(((current<=60)&(full>60)).sum()),
                       over_full=int((picked>full).sum())))
    write(OUT/filename,records)
    for key in choices:
        agg={field:sum(int(v[field])for v in records if v['rule']==key)for field in list(records[0])[2:]}
        print(key,*(agg[tag] for tag in ['reads','resolvable','resolved','matched_all','gained_any','resolved60']))
if __name__=='__main__':
    print('rule reads resolvable resolved matched_all gained_any resolved60')
    run(0,'one_tile_controls.csv')
    run(32,'additional_masks.csv')
