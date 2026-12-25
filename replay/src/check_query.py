"""Select from headers first. After freezing each address, replay one and all tiles.

Run with Python as described in ../README.md. This check uses 32 masks,
17,925 walks and a subset of 324 walks compatible with the example.
"""
from collections import Counter
import numpy as np
import geometry as g
import horizon as hz
import pilot as p
from physics import OUT, write
from choose_tile import Header, predicted_support, select

GRID=(int(g.Y.min()),int(g.Y.max()))
DISPATCH=(hz.LO,hz.HI)
ALL=p.WALKS
NOW=ALL[:,-1]
FIG=np.flatnonzero((g.Y >= 18)&(g.Y<=21))
WINDOW=np.arange(40,81)

def metadata(jobs):
    return tuple(Header(g.S[k],b,r) for k,b,r in jobs if k<2)

def masks(headers):
    return predicted_support(headers,g.Y,g.RADIUS,g.SPEED,GRID)

def addr(c):
    return 'skip' if c is None else f"{c.header.tile}@{c.header.time_ms}"

def frame_groups(jobs):
    # Only the current exposure can supply any measurement at this stage.
    rows=[j for j in jobs if j[0]==2]
    keys=[g.render(rows,(0,0,int(y))) for y in g.Y]
    ids = {v:i for i,v in enumerate(dict.fromkeys(keys))}
    return np.asarray([ids[v] for v in keys])

def schedule(jobs):
    current=frame_groups(jobs)
    support=masks(metadata(jobs))
    plan={}
    for group in np.unique(current):
        ys=np.flatnonzero(current==group)
        chosen,_=select(ys,hz.CUT,support,DISPATCH)
        plan[int(group)]=addr(chosen)
    return current,plan

def inspect_rays(hd,ys):
    """Independent check of each single-ray argument in the selection example, without a past measurement.

    Enumerate the integer prior positions allowed by the speed bound at each
    lag, including candidate coordinates at which the camera has no sample.
    A useful return keeps at least one admissible centre and excludes every
    position that would block the left step at 60 ms. The reference below
    deliberately uses a direct point-in-disk test, separate from the selector.
    """
    states=[int(g.Y[i]) for i in ys]
    blocks={int(g.Y[i]) for i in ys if hz.CUT[i,0]<=60}
    assert states==[18,19,20,21] and blocks=={18}
    rows=[]
    for time_ms in (-40,-80):
        delta=int(-time_ms*g.SPEED)
        def can_observe(s,y):
            return {int(g.THIN[0]**2+(s-prior)**2<=g.RADIUS**2)
                    for prior in range(y-delta,y+delta+1)}
        allowed={0:[],1:[]}
        live={(ray[1]):h.tile for h in hd if h.time_ms==time_ms for ray in h.rays}
        for s in range(-160,160):
            for bit in (0,1):
                keep=[y for y in states if bit in can_observe(s,y)]
                if not keep or not blocks.isdisjoint(keep):continue
                allowed[bit].append(s)
                rows.append(dict(exposure_ms=time_ms,coordinate_mm=s,possible_return=bit,
                      centers_retained=' '.join(map(str,keep)),on_grid=int(s in g.PIXELS),
                      indexed_tile=live.get(s,'')))
        assert allowed==({0:[14,15,16],1:[31,32,33]} if time_ms==-40 else
                         {0:[18],1:[35,36,37]})
    assert [(r['exposure_ms'],r['coordinate_mm'],r['indexed_tile']) for r in rows
            if r['indexed_tile']]==[(-40,14,'B')]
    write(OUT/'query_coordinates.csv',rows)

def before():
    jobs=p.tile_list(2,g.THIN)
    current=frame_groups(jobs)
    ys=np.flatnonzero(current==current[FIG[0]])
    assert np.array_equal(ys,FIG)
    hd=metadata(jobs)
    inspect_rays(hd,ys)
    s=masks(hd)
    decision,options=select(ys,hz.CUT,s,DISPATCH)
    assert (addr(decision),decision.witnesses)==('B@-40',((0,45.25,14,0,57,66),))
    assert sum(c.coverage>0 for c in options)==1 and len(options)==6
    assert decision.coverage==30
    assert all(addr(select(ys,hz.CUT,s,(h,h))[0])==('B@-40' if 57<=h<=66 else 'skip')for h in WINDOW)
    assert addr(select(ys,hz.CUT,s[::-1],DISPATCH)[0])=='B@-40'
    rows=[]
    for c in sorted(options,key=lambda t:(t.header.time_ms,t.header.tile)):
        rows.append(dict(ms=c.header.time_ms,tile=c.header.tile,rays=' '.join(str(s)for x,s in c.header.rays),
                         qualifying_ray='14' if c.witnesses else '',return_to_exclude_18='background' if c.witnesses else '',
                         position_path_times=c.coverage,selected=int(c==decision)))
    write(OUT/'before_read.csv',rows)
    # No output of this function is derived from historical measurements.
    hidden=tuple(Header(h.time_ms,h.tile,tuple((x,s) for x,s in h.rays
                       if (h.time_ms,s)!=(-40,14)))for h in hd)
    assert select(ys,hz.CUT,masks(hidden),DISPATCH)[0] is None
    older=tuple(Header(h.time_ms,h.tile,h.rays+(((45.25,18),) if (h.time_ms,h.tile)==(-80,'B')else ())) for h in hidden)
    change=select(ys,hz.CUT,masks(older),DISPATCH)[0]
    assert (addr(change),change.witnesses)==('B@-80',((0,45.25,18,0,57,66),))
    # Retile with the same visible rays and move B's right edge from 24 to 12.
    other=[]
    for k in (-80,-40):
        allr=[r for h in hd if h.time_ms==k for r in h.rays]
        for b,l,r in [('A',-160,-24),('B',-24,12),('C',12,160)]:
            rays=tuple(v for v in allr if l<=v[1]<r)
            if rays: other.append(Header(k,b,rays))
    moved=select(ys,hz.CUT,masks(other),DISPATCH)[0]
    assert addr(moved)=='C@-40'
    versions=[('indexed',decision),('mask_14',select(ys,hz.CUT,masks(hidden),DISPATCH)[0]),
              ('mask_14_restore_older_18',change),('shift_B_C_boundary_to_12',moved)]
    write(OUT/'query_interventions.csv',
          [dict(change=key,choice=addr(v),ray_mm=v.witnesses[0][2] if v else '',
                count=v.coverage if v else 0) for key,v in versions])
    print('Before any history read: B@-40, s=14. Hide ray: skip. Restore old ray: B@-80. Retile: C@-40.')

def after_one(jobs, schedule, ids=None):
    """For each identical present view, read at most its preselected tile."""
    current,plan=schedule
    if ids is None:ids=np.arange(len(NOW))
    by_id=current[NOW[ids]]
    picked=np.array([plan[int(i)]for i in by_id])
    catalog={f"{b}@{g.S[k]}":(k,b,r) for k,b,r in jobs if k<2}
    new=np.zeros_like(by_id,dtype=np.int64)
    for name in sorted(set(picked)):
        if name=='skip':continue
        job=catalog[name]
        subset=np.flatnonzero(picked==name)
        # Only gather one chosen address for the cases that request it.
        prev=ALL[ids[subset],job[0]]
        x,s=np.asarray(job[2]).T
        samples=x*x+(s-g.Y[prev,None])**2<=g.RADIUS**2
        new[subset]=np.unique(np.packbits(samples,axis=1),axis=0,return_inverse=True)[1].ravel()
    keys=p.join(by_id,new)
    return p.worst_case(keys,hz.CUT[NOW[ids]]),picked

def oracle(jobs,current):
    # Offline reference, evaluated separately only after all choices are frozen.
    label=current[NOW]
    for job in jobs:
        if job[0]!=2:label=p.join(label,p.signatures(job))
    return p.worst_case(label)

def evaluate():
    before()
    sets=[p.tile_list(j,g.THIN)for j in range(32)]
    plans=[schedule(jobs)for jobs in sets]
    same=[j for j in sets[2] if j[0]==2]
    mixed=[[j for j in jobs if j[0]<2]+same for jobs in sets]
    fixed=[schedule(jobs) for jobs in mixed]
    fg=np.flatnonzero(np.isin(NOW, FIG))
    assert len(fg)==324
    rows=[]
    for i,(jobs,plan) in enumerate(zip(mixed,fixed)):
        chosen,b=after_one(jobs,plan,fg)
        unfiltered=oracle(jobs,plan[0])[fg]
        assert np.all(chosen<=unfiltered)
        assert len(set(b))==1
        diffs=int(np.abs(chosen-unfiltered).sum())
        rows.append(dict(past_mask=i,now_mask=2,choice=b[0],cases=len(fg),
                   left60=int((chosen[:,0]>60).sum()),all60=int((unfiltered[:,0]>60).sum()),
                   mismatched_path_times=diffs))
        if i==2:
            assert diffs==0 and b[0]=='B@-40' and rows[-1]['left60']==54
            assert (chosen[:,1]==40).all() and chosen.size*len(WINDOW)==26568
            print('Selection example: 324 histories x 2 paths x 41 times, 0 mismatches. At 60 ms 54 left and 270 hold.')
    write(OUT/'query_masks_fixed_current.csv',rows)
    assert sum(r["mismatched_path_times"]for r in rows)==0
    print('Keeping only present mask 2 and its reading fixed:',Counter(r['choice']for r in rows),
          'misses',sum(r['mismatched_path_times']for r in rows))
    rows=[]
    for i,(jobs,(now,plan)) in enumerate(zip(sets,plans)):
        baseline=p.worst_case(now[NOW])
        proposed,b=after_one(jobs,(now,plan))
        recent='B@-40' if any(j[:2]==(1,'B') for j in jobs)else 'skip'
        fixed_recent,u=after_one(jobs,(now,{k:recent for k in plan}))
        all_old=oracle(jobs,now)
        for opt in (proposed, fixed_recent):
            assert (baseline<=opt).all() and (opt<=all_old).all()
        # Clipped integer deadlines. The difference counts missed yes/no checks.
        gains=int((all_old-baseline).sum())
        rows.append(dict(mask=i,groups=len(plan),walks=len(ALL),calls=int((b!='skip').sum()),
             recent_calls=int((u!='skip').sum()),restorable=gains,restored=int((proposed-baseline).sum()),
             recent_restored=int((fixed_recent-baseline).sum()),missed=int((all_old-proposed).sum()),
             false_releases=int((proposed>all_old).sum()),all_match=int(np.all(proposed==all_old,axis=1).sum())))
    write(OUT/'query_single_column.csv',rows)
    print('Single-column, all states and masks:',{k:sum(r[k]for r in rows)for k in list(rows[0])[1:]})

if __name__=='__main__':
    evaluate()
