"""Cross-check reported results across independently generated data files.

This is a fast audit of the saved tables. Run reproduce.py to redo the
deterministic experiments that produced them. Use a standard Python build
with assertions enabled.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from statistics import median
from fixtures import DATA, records
from summary import summaries, episodes


def rows(name):
    return list(records(DATA/(name+'.csv')))


def one(name, **filters):
    found=[r for r in rows(name) if all(r[k]==str(v) for k,v in filters.items())]
    assert len(found)==1, (name,filters)
    return found[0]


def total(name, *keys, **filters):
    return [sum(int(r[k]) for r in rows(name) if all(r[f]==str(v) for f,v in filters.items())) for k in keys]


def check_profiles():
    data={k:sum(v,Counter()) for k,v in summaries().items()}
    whole=sum(data.values(),Counter())
    assert (whole['groups'],whole['addresses'])==(9830,65487)
    for name,x in data.items():
        assert total('direct','eligible','mean','ec2',scene=name)==[x[k] for k in ['eligible','mean','ec2']]
        g=one('gaps',scene=name)
        missed=sum(int(g[k]) for k in ('requires_combination','shared_request_choice','hidden_history','ranking_and_gate'))
        assert missed==x['eligible']-x['per_ray']
        assert int(g['rank_only'])+int(g['gate_only'])==int(g['ranking_and_gate'])
        st=one('stability',scene=name)
        assert int(st['universal_groups'])==x['zero_loss'] and int(st['groups'])==x['active']
        print(name,'of',x['eligible'],'recoverable waits, per ray / matched gate / mean:',
              ' / '.join(f"{100*x[k]/x['eligible']:.2f}%" for k in ('per_ray','mean_on_ray_gate','mean')))
    p=data['plane']
    s=one('registration',model='nominal',error_mm=0)
    base=int(s['allowed'])-p['mean']
    excess=int(s['clear'])-base
    assert int(s['reads'])==p['mean_reads'] and p['mean_reads']-p['per_ray_reads']==85533
    assert (base,excess,p['eligible'],p['mean'])==(194984958,42713538,18431921,15870540)
    print('Planar excess waits:',excess,'full archive / per ray / mean:',
          ' / '.join(f'{100*p[k]/excess:.2f}%' for k in ('eligible','per_ray','mean')))
    assert total('direct','overlap_groups','overlap_eligible','overlap_direct','overlap_mean',
                 scene='plane')==[112,176157,161333,168394]
    ch=rows('challenges')
    assert len(ch)==whole['active']-whole['zero_loss']
    for r in ch:
        gap=int(r['winner_total'])-int(r['challenger_total'])
        loss=int(r['challenger_gain'])-int(r['winner_gain'])
        assert gap>=0 and loss>0
        assert Fraction(gap,gap+int(r['mass'])*loss)==Fraction(int(r['numerator']),int(r['denominator']))
    for r in rows('registration'):
        assert abs(float(r['correct'])+float(r['wrong'])-float(r['allowed']))<.001
        if r['model']=='interval':
            assert float(r['wrong'])==0 and float(r['unknown'])==0
    bits=rows('bit_errors')
    assert sum(int(t['candidates']) for t in bits)==65487
    for name,stats in data.items():
        counts=total('bit_errors','mean0','ray0','reads0','best1','mean1','hedge_guarantee',scene=name)
        assert counts[:3]==[stats[k] for k in ('mean','per_ray','mean_reads')]
        assert counts[3]==counts[5] and counts[3]>=counts[4]
    print('Profile comparisons, mixture thresholds, bit errors and registration checks passed.')


def check_trials():
    split=total('trees','outcomes','solved','first_ok','dominated','no_suffix')
    assert split[0]==sum(split[1:])
    r=one('budget',tau_ms=2)
    assert total('trees','releases','reads')==[int(r['adaptive']),int(r['adaptive_tiles'])]
    for r in rows('budget'):
        assert int(r['adaptive'])>=max(int(r[k]) for k in ('one','greedy','pair','early'))
        assert int(r['early'])>=int(r['pair'])
    e={k:sum(v,Counter()) for k,v in episodes().items()}
    assert all(a['episodes']==36864 and a['breaches']==0 for a in e.values())
    assert e['mean']['released']-e['per_ray']['released']==108
    for motion,p in [('uniform',0),('persistent',1)]:
        parts=[r for r in rows('route_totals') if r['motion']==motion and r['tau_ms']=='2']
        for trial in parts:
            keys=['runs','complete','reads','tiles','incursions']
            assert total('route',*keys,persistent=p,tau_ms=2,method=trial['method'])==[int(trial[k]) for k in keys]
        out={r['method']:int(r['complete']) for r in parts}
        assert out['mean']-out['per_ray']==[0,7][p]
        print(motion,'per ray / mean / capped at two / stream:',
              *(out[k] for k in ('per_ray','mean','adaptive','stream')))
    print('Decision tree, release and task checks passed.')


def check_time():
    for name,n in [('timing',11),('speed',9),('storage',11),('online',11)]:
        records=rows(name)
        for r in records:
            assert abs(median(float(r[f'batch{j}_us']) for j in range(n))-float(r['median_us']))<1e-6
        print(name,len(records),'median measurements checked')
    online=rows('online')
    for medium in ('bands','bits','raw'):
        values={k:[r for r in online if r['storage']==medium and r['rule']==k]
                for k in ('all','ray','mean','index','regret')}
        assert all(len(a)==184 for a in values.values())
        for rule,data in values.items():
            assert [(v['camera'],v['index']) for v in data]==[(v['camera'],v['index']) for v in values['all']]
            assert sum(int(v['end_'+a])-int(v['base_'+a]) for v in data for a in 'ab')==dict(
                all=1123,ray=851,mean=999,index=999,regret=999)[rule]
        for a,b in zip(values['mean'],values['all']):
            assert (float(a['median_us'])<float(b['median_us']))==(medium=='bands')
    bands=defaultdict(list)
    for r in rows('storage'):
        bands[r['storage']].append(float(r['median_us']))
    assert len(bands)==9 and all(len(v)==184 for v in bands.values())
    assert [round(median(bands[k]),2) for k in ('bands_one','bands_all')]==[303.25,2521.15]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use Python without -O for verification')
    check_profiles()
    check_trials()
    check_time()
