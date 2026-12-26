"""Contrast order planning with and without access to the archive.

Resample whole cameras for differences of paired differences. Use capped
duration for every route, including misses at the full horizon.
"""
import argparse
import numpy as np
from fixtures import DATA
from task_stats import bounds, fmt, groups
from compare import check_csv

FORMULAS={
    'plan_no_reads':{'blind':1,'hold':-1},
    'read_immediate':{'weighted':1,'hold':-1},
    'read_planned':{'limited':1,'blind':-1},
    'read_separate':{'separate':1,'blind':-1},
    'planned_minus_immediate':{'limited':1,'weighted':-1},
    'interaction':{'limited':1,'blind':-1,'weighted':-1,'hold':1},
    'separate_interaction':{'separate':1,'blind':-1,'weighted':-1,'hold':1},
    'order':{'order':1,'weighted':-1},
    'wait':{'separate':1,'order':-1},
    'gate':{'limited':1,'separate':-1},
    'wait_and_gate':{'limited':1,'order':-1}
}


def effects():
    rows=[]
    for split in ('newpaths','newviews'):
        g=groups('pair',split)
        for b in (2,12):
            for m in ('both','0','1'):
                counts={name:g['pair',b,m,name] for name in ('hold','blind','limited','weighted','separate','order')}
                runs=sum(r['runs'] for r in counts['limited'].values())
                d={}
                for key,coeff in FORMULAS.items():
                    def total(f):
                        return np.array([sum(v*counts[k][i][f] for k,v in coeff.items()) for i in range(12)])
                    z=total('done')
                    d[key]=z
                    lo,hi=bounds(z,100/runs)
                    rows.append(dict(split=split,cap=b,pop=m,contrast=key,runs=runs,delta=int(z.sum()),
                                     delta_pp=fmt(100*z.sum()/runs),lo=fmt(lo),hi=fmt(hi),
                                     positive=int((z>0).sum()),negative=int((z<0).sum()),
                                     reads=int(total('reads').sum()),bits=int(total('visible_bits').sum()),
                                     visits=int(total('visits').sum()),
                                     delta_ms=fmt(total('ms').sum()/runs)))
                np.testing.assert_array_equal(d['planned_minus_immediate'],d['order']+d['wait']+d['gate'])
                np.testing.assert_array_equal(d['planned_minus_immediate'],d['plan_no_reads']+d['interaction'])
                np.testing.assert_array_equal(d['interaction'],d['gate']+d['separate_interaction'])
    return rows


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--write',action='store_true')
    opt=a.parse_args()
    rows=effects()
    check_csv(DATA/'contributions.csv',rows,opt.write)
    for row in rows:
        if row['cap']==2 and row['pop']=='both':
            print(*[row[f] for f in ('split','contrast','delta','delta_pp','lo','hi','delta_ms')])
