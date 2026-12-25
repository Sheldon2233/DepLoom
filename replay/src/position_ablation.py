"""Post hoc mechanism check for the main mask batch, with and without equal ray counts.

The two rules use the same present view, dispatch window, historical index,
read gate and tie order. One counts paths x times and the other counts
positions x paths x times. No record of a past measurement is available
when computing the two rankings. Evaluate every top tie after ranking to
separate the effect of a fixed tie order from the scoring unit itself.
"""
from collections import defaultdict
from fractions import Fraction
import csv
import numpy as np
import geometry as g
import horizon as hz
import pilot as pl
import check_query as ck
from choose_tile import select
from physics import OUT, write
from ray_budget import trim

def schedule(mask, sampling):
    jobs=pl.tile_list(mask,g.THIN) if sampling=='original' else trim(mask)[1]
    now=ck.frame_groups(jobs)
    support=ck.masks(ck.metadata(jobs))
    plans={}
    for view in np.unique(now):
        ys=np.flatnonzero(now==view)
        a,ra=select(ys,hz.CUT,support,(40,80),by_position=False)
        b,rb=select(ys,hz.CUT,support,(40,80),by_position=True)
        assert (a is None)==(b is None)
        if a is None:
            continue
        tops=tuple(ck.addr(k)for k in ra if k.coverage==a.coverage)
        plans[int(view)]=(ys,ck.addr(a),ck.addr(b),tops,
             {ck.addr(k):k.coverage for k in ra},{ck.addr(k):k.coverage for k in rb})
    return mask,sampling,jobs,now,plans

def replay(frozen):
    mask,sampling,jobs,now,plans=frozen
    base=pl.worst_case(now[ck.NOW])
    ref=ck.oracle(jobs,now)
    signals={f"{name}@{g.S[k]}":pl.signatures((k,name,rays)) for k,name,rays in jobs if k<2}
    rays={f"{name}@{g.S[k]}":len(rays) for k,name,rays in jobs if k<2}
    assert (base<=ref).all()
    assert not set(now[ck.NOW[(ref!=base).any(axis=1)]])-set(plans)
    for view,(ys,a,b,tops,coa,cob) in plans.items():
        ids=np.flatnonzero(now[ck.NOW]==view)
        gain={}
        for tile in set(tops)|{b}:
            after=pl.worst_case(signals[tile][ids],hz.CUT[ck.NOW[ids]])
            assert (base[ids]<=after).all() and (after<=ref[ids]).all()
            gain[tile]=int((after-base[ids]).sum())
        category=('unique' if len(tops)==1 else 'tie')+('_shared' if b in tops else '_reordered')
        yield dict(sampling=sampling,mask=mask,view=view,y_min=int(g.Y[ys].min()),y_max=int(g.Y[ys].max()),
              positions=len(ys),trajectories=len(ids),eligible=int((ref[ids]-base[ids]).sum()),category=category,
              path_tile=a,position_tile=b,path_rays=rays[a],position_rays=rays[b],
              path_score_a=coa[a],path_score_b=coa[b],position_score_a=cob[a],position_score_b=cob[b],
              path_ties=len(tops),path_top_tiles='|'.join(tops),top_recoveries='|'.join(str(gain[z]) for z in tops),
              path_recovered=gain[a],position_recovered=gain[b],net=gain[b]-gain[a],
              uniform_tie_expected=str(Fraction(sum(gain[t]for t in tops),len(tops))),
              hindsight_best_tie=max(gain[t]for t in tops))

def summarize(sampling,rows):
    cats=['all','unique','tie','top_changed','tie_shared','tie_reordered','unique_shared','unique_reordered']
    for cat in cats:
        sample=[r for r in rows if cat=='all' or r['category'].split('_')[0]==cat or
                cat==r['category'] or (cat=='top_changed' and r['category'].endswith('reordered'))]
        if not sample:continue
        def tot(k):return sum(row[k]for row in sample)
        den=tot('eligible')
        ep=sum(Fraction(r['uniform_tie_expected']) for r in sample)
        def pct(x):return round(float(x)*100/den,6) if den else ''
        yield dict(sampling=sampling,group=cat,views=len(sample),different=sum(r['path_tile']!=r['position_tile'] for r in sample),
            wins=sum(r['net']>0 for r in sample),draws=sum(r['net']==0 for r in sample),losses=sum(r['net']<0 for r in sample),
            reads=tot('trajectories'),eligible=den,path_recovered=tot('path_recovered'),position_recovered=tot('position_recovered'),
            net=tot('net'),path_percent=pct(tot('path_recovered')),position_percent=pct(tot('position_recovered')),
            difference_pp=pct(tot('net')),uniform_tie_percent=pct(ep),hindsight_best_tie_percent=pct(tot('hindsight_best_tie')),
            path_rays=sum(r['trajectories']*r['path_rays']for r in sample),
            position_rays=sum(r['trajectories']*r['position_rays']for r in sample))

def main(directory=OUT):
    allrows=[];summary=[]
    for kind,reference in [('original','matched_totals.csv'),('equal_rays','equal_rays_totals.csv')]:
        frozen=[schedule(m,kind) for m in range(64,192)]
        rows=[r for batch in frozen for r in replay(batch)]
        stats=list(summarize(kind,rows))
        total=stats[0]
        with (OUT/reference).open(encoding='utf-8-sig')as f:
            prior={row['method']:row for row in csv.DictReader(f)if row.get('batch','C')=='C'}
        for key in ('reads','eligible'):
            assert total[key]==int(prior['window'][key])
        assert total['position_recovered']==int(prior['window']['recovered'])
        if kind=='original':
            assert total['path_recovered']==int(prior['path_time']['recovered'])
            with (OUT/'candidate_by_view.csv').open(encoding='utf-8-sig')as f:
                audit={(int(r['mask']),int(r['view']),r['tile']):r for r in csv.DictReader(f) if r['batch']=='C'}
            for r in rows:
                for name in ('path','position'):
                    check=audit[r['mask'],r['view'],r[name+'_tile']]
                    assert int(check['recovered'])==r[name+'_recovered']
        else:
            assert total['path_rays']==total['position_rays']==int(prior['window']['sampled_rays'])
        print(kind,total)
        allrows.extend(rows);summary.extend(stats)
    write(directory/'position_by_view.csv',allrows)
    write(directory/'position_totals.csv',summary)

if __name__=='__main__':main()
