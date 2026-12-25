"""Aggregate follow-up controls, resampling whole camera or mask blocks.

All confidence summaries here are design sensitivities. The same finite
scene is reused at every viewpoint. No population inference is intended.
"""
from collections import Counter, defaultdict
import argparse
import numpy as np
from fixtures import records,DATA
from compare import check_csv
from summary import paired


def controls():
    seed=np.random.default_rng(717472)
    output=[]
    for name in ('bowl1','bowl2','cartons','plane'):
        data=[r for r in records(DATA/'direct.csv') if r['scene']==name]
        for tag in ('','either_','overlap_'):
            if name=='cartons' and tag:
                continue
            for b in ('direct','ec2'):
                samples=[[int(r[tag+k]) for r in data] for k in ('mean',b,'eligible')]
                output.append(dict(fixture=name,analysis=tag.strip('_') or 'profile',method='mean',
                              reference=b,**paired(*samples,seed)))
    return output


def routes():
    rng=np.random.default_rng(88410)
    table=[]
    tests=[]
    data=list(records(DATA/'route.csv'))
    for persistent in (0,1):
        for tau in (0,2,4):
            group=defaultdict(list)
            for r in data:
                if (int(r['persistent']),int(r['tau_ms']))!=(persistent,tau):
                    continue
                assert int(r['camera'])==len(group[r['method']])
                group[r['method']].append(Counter({k:int(v) for k,v in r.items() if
                  k not in ('persistent','tau_ms','method','camera')}))
            label='persistent' if persistent else 'uniform'
            for method,rows in group.items():
                total=Counter({k:sum(row[k] for row in rows) for k in rows[0]})
                assert len(rows)==12 and total['runs']==3072 and total['incursions']==0
                assert total['complete']-sum(r['complete'] for r in group['per_ray'])==total['extra']-total['missed']
                table.append(dict(motion=label,tau_ms=tau,method=method,**total))
            for a,b in [('mean','per_ray'),('matched','per_ray'),('adaptive','per_ray'),
                        ('mean','ec2'),('mean','direct'),('mean','now'),('mean','stream'),
                        ('mean','serial'),('mean','packed'),('mean','matched'),
                        ('adaptive','early'),('adaptive','greedy'),('adaptive','mean')]:
                v=paired([r['complete'] for r in group[a]],[r['complete'] for r in group[b]],
                         [r['runs'] for r in group[b]],rng)
                tests.append(dict(fixture=label,analysis=str(tau)+'ms',method=a,reference=b,**v))
    return table,tests


def registration():
    results=[]
    for tag in ('nominal','three','interval'):
        data=[r for r in records(DATA/'intervals.csv') if r['model']==tag]
        for e in (-2,-1,0,1,2,'uniform'):
            den=Counter()
            for r in data:
                a,b=float(r['lo']),float(r['hi'])
                if e!='uniform' and not a<=e<=b:
                    continue
                weight=(b-a)/4 if e=='uniform' else 1
                den.update({k:weight*int(r[k]) for k in ['histories','allowed','correct','wrong','clear','unknown','reads']})
            assert abs(den['histories']-6123456)<1.e-6
            results.append(dict(model=tag,error_mm=e,
               **{k:round(v,4) for k,v in den.items()},
               wrong_pct=round(100*den['wrong']/den['allowed'],6),
               correct_pct=round(100*den['correct']/den['clear'],6)))
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    rows,tests=routes()
    checks=controls()+tests
    check_csv(DATA/'route_totals.csv',rows,args.write)
    check_csv(DATA/'comparisons.csv',checks,args.write)
    check_csv(DATA/'registration.csv',registration(),args.write)
    for r in checks:
        if r['analysis']=='2ms' and r['reference']=='per_ray' or r['fixture']=='plane' and r['reference']=='direct':
            print(r['fixture'],r['analysis'],r['method'],r['reference'],r['delta_pp'],r['q025'],r['q975'])
    print('Checked alternative objectives, route outcomes and registration errors.')
