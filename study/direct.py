"""First DIRECT test under two fully specified decision-region encodings.

Chen et al., AAAI 2015, The Noisy-OR Construction and Eq. (3). All regions
within a problem are normalized separately. Denominators are constant across
the candidate tests, so compare arbitrary precision integer residuals.
"""
from collections import Counter,defaultdict
from itertools import combinations
from math import prod
import argparse
import numpy as np
from compare import check_csv, relabel
from envelope import minimum,plan
from fixtures import DATA,bowl,cartons,plane


def contingency(code,label,k):
    return np.bincount(code*k+label,minlength=(int(code.max())+1)*k).reshape(-1,k)


def edges(row):
    return (sum(row)**2-sum(c*c for c in row))//2


def objective(table,regions=None):
    """For disjoint labels all constituent graphs are identical.

    For overlaps, 'regions' is one bit mask per membership class. Collapse
    all classes containing region i into one, keep every other class distinct.
    Rows are possible test outcomes, entries count hypotheses.
    """
    total=0
    for row in table.tolist():
        weight=sum(row)
        if weight<2:
            continue
        base=edges(row)
        if regions is None:
            # In a disjoint partition even the i-th class stands alone.
            remainder=base**len(row)
        else:
            def one(i):
                return base-edges([n for n,r in zip(row,regions) if i&r])
            remainder=prod(one(i) for i in (1,2,4) if any(r&i for r in regions))
        total+=weight*remainder
    return total


def verify():
    # Count distinct surviving edges directly on small nonuniform bins.
    rng=np.random.default_rng(641)
    for memberships in ([1,2,3,4],[1,3,4],[2,3,4],[1,2,4],[1,2],[1,2,4,8]):
        for trial in range(30):
            cls=np.r_[np.arange(len(memberships)),rng.integers(len(memberships),size=12)]
            outcome=rng.integers(4,size=len(cls))
            disjoint=3 not in memberships
            loss=0
            for z in np.unique(outcome):
                ids=np.flatnonzero(outcome==z)
                remain=1
                for i in (1,2,4,8):
                    if not any(x&i for x in memberships):
                        continue
                    def diff(a,b):
                        x,y=memberships[cls[a]],memberships[cls[b]]
                        return x!=y and not (x&i and y&i)
                    remain*=sum(diff(a,b) for a,b in combinations(ids,2))
                loss+=len(ids)*remain
            assert objective(contingency(outcome,cls,len(memberships)),None if disjoint else memberships)==loss


def analyze(s):
    data=Counter()
    tiles=tuple(sorted(s.tiles,key=lambda q:q.order()))
    labels=s.now[s.sessions[:,-1]]
    for z in np.unique(s.now):
        current=s.now==z
        state=s.cut[current]
        if not tiles or (state.min(axis=0)==state.max(axis=0)).all():
            continue
        walks=s.sessions[labels==z]
        end=s.cut[walks[:,-1]]
        base=end.min(axis=0)
        codes=[q.code[walks[:,q.frame]] for q in tiles]
        def after(key):
            d=minimum(end,key,int(key.max())+1)
            return d[key]
        full=after(relabel(np.stack(codes,axis=1)))
        responses=np.stack([after(key) for key in codes])
        gain=(responses-base).sum(axis=(1,2))
        label=relabel(full)
        k=int(label.max())+1
        data['eligible']+=int((full-base).sum())
        data['mean']+=int(gain.max())
        if k>=2:
            tables=[contingency(x,label,k) for x in codes]
            ec=min(range(len(tiles)),key=lambda j:sum(sum(row)*edges(row) for row in tables[j].tolist()))
            d=min(range(len(tiles)),key=lambda j:objective(tables[j]))
            data.update(profile_groups=1,classes=k,profile_reads=len(walks),
                        profile_different=int(ec!=d),ec2=int(gain[ec]),direct=int(gain[d]))
        if state.shape[1]!=2 or base.max()>60:
            continue
        # Either direction is acceptable at h=60. The wait decision region
        # consists of histories on which neither direction can be certified
        # after all archived observations. It is disjoint from both motions.
        membership=(full[:,0]>60).astype(int)+2*(full[:,1]>60)
        membership[membership==0]=4
        regions,label=np.unique(membership,return_inverse=True)
        label=label.ravel()
        eligible=int((membership!=4).sum())
        if eligible==0:
            continue
        assert len(regions)>1
        gains=(responses.max(axis=2)>60).sum(axis=1)
        tables=[contingency(x,label,len(regions)) for x in codes]
        direct=min(range(len(tiles)),key=lambda j:objective(tables[j],regions.tolist()))
        ec=min(range(len(tiles)),key=lambda j:sum(sum(row)*edges(row) for row in tables[j].tolist()))
        # A planner can choose the maximum *after* seeing the whole tile.
        # Charge one point per history only when a common direction exists.
        p=plan(s.graph,tiles,current,(s.cut>60).astype(int))
        for j,q in enumerate(tiles):
            post=p.deadlines[j][codes[j]]
            np.testing.assert_array_equal((post>0).any(axis=1),responses[j].max(axis=1)>60)
        shared=p.choice['mean']
        for prefix in ('either_', 'overlap_' if 3 in regions else 'exclusive_'):
            data[prefix+'groups']+=1
            data[prefix+'eligible']+=eligible
            data[prefix+'direct']+=int(gains[direct])
            data[prefix+'ec2']+=int(gains[ec])
            data[prefix+'mean']+=int(gains.max())
            data[prefix+'count_both']+=int(gains[shared]) if shared>=0 else 0
            data[prefix+'strict_gain']+=int(gains.max()>gains[direct])
            data[prefix+'different']+=int(direct!=ec)
            data[prefix+'both_members']+=int((membership==3).sum())
            data[prefix+'reads']+=len(walks)
    return data


def run(write):
    verify()
    agg=defaultdict(Counter)
    from summary import summaries
    reference=summaries()
    for fn in (bowl,cartons,plane):
        for s in fn():
            agg[s.family,s.block].update(analyze(s))
    rows=[]
    for scene,books in reference.items():
        results=sum([v for (k,b),v in agg.items() if k==scene],Counter())
        truth=sum(books,Counter())
        for key in ('eligible','ec2','mean'):
            assert results[key]==truth[key],(scene,key,results[key],truth[key])
        assert results['profile_reads']==truth['ec2_reads']
        print(scene,dict(results),flush=True)
        for (k,b),v in agg.items():
            if k==scene:
                rows.append(dict(scene=k,block=b,**v))
    check_csv(DATA/'direct.csv',rows,write)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    run(parser.parse_args().write)
