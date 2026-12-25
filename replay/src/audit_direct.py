"""Check every one-step DIRECT score against the independent replay oracle.

No formulas in compare.py are imported. Split the actual archived returns
by current view and tile. Count the opposite-profile partners for each
hypothesis, using the independent all-tile replay for profile labels. This
audit runs after measurement and has no role in address selection.
"""
from collections import Counter,defaultdict
import csv
import numpy as np
from physics import OUT, write
from choose_tile import select
import horizon as hz
import geometry as g
import pilot as pl
import check_query as ck

def verify_edges():
    audit=defaultdict(dict)
    with (OUT/'direct_first_step.csv').open(encoding='utf-8')as f:
        for row in csv.DictReader(f):
            group=audit[(int(row['mask']),int(row['view']))]
            assert row['tile'] not in group
            group[row['tile']]=row
    scored=[]
    nquery=nviews=noptions=0
    for j in range(192):
        jobs=pl.tile_list(j,g.THIN)
        now,our=ck.schedule(jobs)
        current=now[ck.NOW]
        ref=ck.oracle(jobs,now)
        prior=pl.worst_case(current)
        geometry=ck.masks(ck.metadata(jobs))
        signals={(g.S[k],b,len(r)):pl.signatures((k,b,r)) for k,b,r in jobs if k<2}
        for view in np.unique(now):
            ids=np.flatnonzero(current==view)
            record=audit.pop((j,int(view)),{})
            codes=ref[ids].astype(np.int64)
            labels=codes[:,0]*1000+codes[:,1]
            nclass=len(set(labels))
            assert bool(record)==(our[int(view)]!='skip')==(nclass>1), (j,view,nclass)
            if not record:continue
            assert len(record)==len(signals)
            nquery+=len(ids)
            nviews+=1
            tests=[]
            _,rank=select(np.flatnonzero(now==view),hz.CUT,geometry,(40,80))
            weights={ck.addr(z):z.coverage for z in rank}
            for (t,b,k),signal in signals.items():
                by_answer=defaultdict(Counter)
                for answer,label in zip(signal[ids],labels):
                    by_answer[int(answer)][int(label)]+=1
                uncut=0
                for counts in by_answer.values():
                    size=sum(counts.values())
                    pairs=sum(f*(size-f) for f in counts.values())
                    uncut+=size*pairs
                addr=f'{b}@{t}'
                reported=record[addr]
                assert (len(ids),nclass,uncut)==tuple(int(reported[x]) for x in ('states','profiles','uncut'))
                assert reported['proposed']==our[int(view)]
                tests.append((uncut,-t,k,b,addr))
                # Post-selection diagnostic: replay every address independently.
                after=pl.worst_case(signal[ids],hz.CUT[ck.NOW[ids]])
                gains=(after-prior[ids]).sum(axis=1)
                assert (gains>=0).all() and (after<=ref[ids]).all()
                scored.append(dict(batch=reported['batch'],mask=j,view=int(view),
                    trajectories=len(ids),tile=addr,rays=k,coverage=weights[addr],
                    uncut=uncut,ours=int(addr==reported['proposed']),
                    direct=int(addr==reported['direct']),
                    eligible=int((ref[ids]-prior[ids]).sum()),
                    trajectories_with_gain=int((gains>0).sum()),
                    recovered=int(gains.sum())))
                noptions+=1
            pick=min(tests)[-1]
            assert all(item['direct']==pick for item in record.values())
    assert not audit
    with (OUT/'matched_by_mask.csv').open(encoding='utf-8')as inp:
        for r in csv.DictReader(inp):
            if r['method'] not in ('window','direct'):continue
            key='ours' if r['method']=='window' else 'direct'
            data=[x for x in scored if x['mask']==int(r['mask']) and x[key]]
            assert sum(d['trajectories'] for d in data)==int(r['reads'])
            for z in ('recovered','eligible'):
                assert sum(d[z] for d in data)==int(r[z])
    write(OUT/'candidate_by_view.csv',scored)
    print('Views, scored tiles, replayed reads:',nviews,noptions,nquery)
    print('All 192 masks verified. Nonconstant labels and read triggers coincide.')
if __name__=='__main__': verify_edges()
