"""Summaries of counts, within-scene paired comparisons and design sensitivity."""
from collections import Counter,defaultdict
import argparse
import numpy as np
from compare import check_csv
from fixtures import DATA,records


def summaries():
    blocks=defaultdict(list)
    for src in ('bowl','cartons','plane'):
        for row in records(DATA/(src+'_blocks.csv')):
            blocks[row['scene']].append(Counter({k:int(x) for k,x in row.items() if k not in ('scene','block')}))
    return blocks


def episodes():
    rows=defaultdict(list)
    for row in records(DATA/'episodes.csv'):
        rows[row['method']].append(Counter({k:int(x) for k,x in row.items() if k not in ('method','camera')}))
    return rows


def paired(a, b, denominator, rng):
    u=np.asarray(a,dtype=np.int64)-np.asarray(b,dtype=np.int64)
    d=np.asarray(denominator,dtype=np.int64)
    idx=rng.integers(len(d),size=(20000,len(d)))
    den=d[idx].sum(axis=1)
    values=100*u[idx].sum(axis=1)[den>0]/den[den>0]
    lo,hi=np.percentile(values,[2.5,97.5])
    jack=100*(u.sum()-u)/(d.sum()-d)
    return dict(blocks=len(a),wins=int((u>0).sum()),ties=int((u==0).sum()),losses=int((u<0).sum()),
                gain=int(u.sum()),denominator=int(d.sum()),delta_pp=round(100*u.sum()/d.sum(),6),
                q025=round(lo,6),q975=round(hi,6),loo_low=round(jack.min(),6),loo_high=round(jack.max(),6))


def compare(rows):
    rng=np.random.default_rng(320045)
    tests=[]
    for scene,blocks in rows.items():
        for a,b in [('mean','per_ray'),('mean','joint'),('mean','ec2'),('mean_on_ray_gate','per_ray'),
                    ('joint','per_ray'),('balanced','mean'),('known_path','mean'),('known_both','known_path')]:
            tests.append(dict(scene=scene,method=a,reference=b,**paired(
                [r[a] for r in blocks],[r[b] for r in blocks],[r['eligible'] for r in blocks],rng)))
    series=episodes()
    for a,b in [('mean','per_ray'),('matched','per_ray'),('mean','joint'),('mean','ec2'),
                ('balanced','mean'),('memory_mean','memory_ray'),('memory_mean','remember'),
                ('memory_mean','stream'),('memory_mean','mean')]:
        if a in series:
            tests.append(dict(scene='episodes',method=a,reference=b,**paired(
                [r['released'] for r in series[a]],[r['released'] for r in series[b]],
                [r['episodes'] for r in series[a]],rng)))
    return tests


def identification(data):
    rows=[]
    for scene,blocks in data.items():
        s=sum(blocks,Counter())
        v=['eligible','request_oracle','history_oracle','mean','per_ray']
        assert all(s[k]>=s[h] for k,h in zip(v,v[1:]))
        res=dict(scene=scene,**{k:s[k] for k in v},
            requires_combination=s['eligible']-s['request_oracle'],
            shared_request_choice=s['request_oracle']-s['history_oracle'],
            hidden_history=s['history_oracle']-s['mean'],
            ranking_and_gate=s['mean']-s['per_ray'],
            gate_only=s['mean']-s['mean_on_ray_gate'],
            rank_only=s['mean_on_ray_gate']-s['per_ray'],
            direction_known=s['known_path'],direction_time_known=s['known_both'])
        rows.append(res)
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    opt=parser.parse_args()
    data=summaries()
    stats=compare(data)
    for s in stats:
        if s['scene'] in ('plane','episodes') or s['method']=='mean' and s['reference']=='per_ray':
            print(s['scene'],s['method'],s['reference'],*(round(s[k],3) for k in (
                'delta_pp','q025','q975','loo_low','loo_high','wins','ties','losses')))
    check_csv(DATA/'paired.csv',stats,opt.write)
    check_csv(DATA/'gaps.csv',identification(data),opt.write)


if __name__=='__main__':
    main()
