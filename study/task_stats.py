"""Aggregate paired completions and resample whole cameras for v1.3.

Use the same bootstrap multiplicities for every comparison. No resampling
of individual decisions. The two paths panels have distinct seeds.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import argparse
import numpy as np

from compare import check_csv
from fixtures import DATA, records
from joint import SPLITS, RULES as DP, settings
from rounds import METHODS
from dispatch import RULES

FAMILIES=('fixed','clock','pair','primary2')
PANELS=tuple(SPLITS)
KEYS=('split','camera','phase','approach','persistent','cap','method','tau_ms','mode','clock')
ALIAS={'complete':'done','failed':'misses','oracle':'known','capped_ms':'ms'}
KEEP=('runs','done','visits','reads','attempts','misses','ms','known','breaches')
OPTIONAL=('stream','frames','wait_clear','swaps','read_clear','opened','visible_bits','probe',
          'skipped','defer','postpone','save')
SEED=316482
B=20000


def path(family,panel):
    s=f'{family}_{panel}' if family in ('fixed','clock','pair') else f'joint_{panel}_{family}'
    return DATA/(s+'.csv')


def groups(family,panel):
    """Validate the full design and paired changes, return camera-level sums."""
    panels=defaultdict(lambda:defaultdict(Counter))
    seen=set()
    if family=='pair':options=[('pair',b,k) for b,k in product((2,12),METHODS)]
    elif family=='fixed':options=[('fixed',b,k) for b,k in product((1,2,4,8,12),RULES)]
    elif family=='clock':options=list(product(('serial','parallel'),(2,20),RULES))
    else:options=[(family,b,k) for b,k in settings(family[:-1])]
    expected=set(product(range(12),range(2),range(2),range(2),options))
    for r in records(path(family,panel)):
        assert r['split']==panel
        m,cam,a,j,b=map(int,[r[k] for k in ('persistent','camera','approach','phase','cap')])
        k=r['method']
        key=r.get('clock',family),b,k
        uid=cam,a,j,m,key
        assert uid in expected and uid not in seen,uid
        seen.add(uid)
        z={ALIAS.get(f,f):int(v) for f,v in r.items() if f not in KEYS}
        count=z['runs']
        assert count==SPLITS[panel][1]
        assert z['breaches']==0 and 0<=z['done']<=z['known']<=count
        assert 4*z['done']<=z['visits']<=3*count+z['done']
        assert 0<=z['reads']<=min(b*count,z['attempts']) and z['misses']<=z['reads']
        assert 1920*count-640*z['done']<=z['ms']<=1920*count
        if family=='pair':
            assert z['opened']<=z['reads'] and z['read_clear']<=z['reads']
            assert z['reads']<=z['visible_bits']<=16*z['reads']
            if k in ('blind','hold') or b==0:assert not z['reads']
            if k in ('separate','pend','weighted','greedy'):assert not z['read_clear']
        elif family=='fixed':
            assert z['stream']<=z['known']
        for model in ('both',str(m)):panels[key[0],b,model,k][cam].update(z)
    assert seen==expected
    for (clock,cap,m,k),cams in panels.items():
        assert sorted(cams)==list(range(12))
        for cam,c in cams.items():
            for key in c:
                if not key.startswith('win_'):continue
                name=key[4:]
                if name=='stream':n=c['stream']
                elif (clock,cap,m,name) in panels:
                    n=panels[clock,cap,m,name][cam]['done']
                    assert c['known']==panels[clock,cap,m,name][cam]['known']
                else:continue
                assert c[key]-c['loss_'+name]==c['done']-n,(clock,cap,m,k,cam,name)
                assert c[key]<=min(c['done'],c['runs']-n)
                assert c['loss_'+name]<=min(n,c['runs']-c['done'])
    return panels


def merge(cams):
    z=Counter()
    for v in cams.values():z.update(v)
    return z


@lru_cache(None)
def resample():
    idx=np.random.default_rng(SEED).integers(12,size=(B,12))
    return np.stack([(idx==i).sum(1) for i in range(12)],axis=1)


def bounds(d,units):
    """Percentile camera-block ranges. Each camera has the same trial count."""
    x=np.array(d,dtype=np.int64)
    assert x.shape==(12,)
    lo,hi=np.quantile(resample()@x,[.025,.975])
    return (float(lo)*units,float(hi)*units)


def fmt(f):
    return f'{f:.6f}'


def compare(cams,refs,other):
    a,b=merge(cams),merge(refs)
    runs=a['runs']
    assert b['runs']==runs and a['known']==b['known']
    dv=[cams[i]['done']-refs[i]['done'] for i in range(12)]
    dr=[cams[i]['reads']-refs[i]['reads'] for i in range(12)]
    assert sum(dv)==a['win_'+other]-a['loss_'+other]
    low,high=bounds(dv,100/runs)
    lread,hread=bounds(dr,1/runs)
    lob=min((sum(dv)-i)*1200/(11*runs) for i in dv)
    hib=max((sum(dv)-i)*1200/(11*runs) for i in dv)
    return dict(reference=other,runs=runs,done=a['done'],ref_done=b['done'],wins=a['win_'+other],
                losses=a['loss_'+other],delta_pp=fmt(100*sum(dv)/runs),lo=fmt(low),hi=fmt(high),
                positive=sum(i>0 for i in dv),negative=sum(i<0 for i in dv),
                loo_min=fmt(lob),loo_max=fmt(hib),reads=a['reads'],ref_reads=b['reads'],
                change_per_route=fmt(sum(dr)/runs),read_lo=fmt(lread),read_hi=fmt(hread))

def aggregate(panels=PANELS,include_dp=True):
    totals=[]
    contrasts=[]
    for panel in panels:
        fixed={}
        for family in (*FAMILIES,*(('flex2','cost0','cost4') if panel=='dev' else ())):
            if not include_dp and family not in ('clock','fixed','pair'):continue
            g=groups(family,panel)
            if family=='fixed':fixed=g
            for (clock,cap,m,k),cams in sorted(g.items()):
                z=merge(cams)
                common=dict(split=panel,clock=clock,cap=cap,pop=m,method=k)
                totals.append(dict(**common,**{name:z[name] for name in KEEP},
                                   **{name:z[name] if name in z else '' for name in OPTIONAL},
                                   rate=fmt(100*z['done']/z['runs']),reads_per_route=fmt(z['reads']/z['runs'])))
                if family=='primary2' and cap and k in ('reset','retain','greedy','weighted','reserve'):
                    old=merge(fixed['fixed',cap,m,'hold' if k=='retain' else k])
                    assert all(z[l]==old[l] for l in KEEP),(panel,cap,m,k,[(l,z[l],old[l]) for l in KEEP if z[l]!=old[l]])
                if family=='pair':
                    names=('limited','screen','two','joint')
                    others=('weighted','urgent','blind','order','separate','unlock','tight',
                            'pend','screen','two','cost','joint','local','cheap','limited')
                elif family in ('fixed','clock'):
                    names=('conserve','greedy','route','price')
                    others=('reset','hold','greedy','weighted','threshold','reserve','route','conserve')
                else:
                    names=('coupled','joint')
                    others=('reset','retain','greedy','weighted','joint','reserve')
                if k not in names:continue
                for ref in others:
                    if ref!=k and (clock,cap,m,ref) in g:
                        contrasts.append(dict(**common,**compare(cams,g[clock,cap,m,ref],ref)))
    return totals,contrasts


def audit_history():
    x=Counter()
    for r in records(DATA/'bridge.csv'):
        if int(r['persistent']):x.update({k:int(v) for k,v in r.items()})
    assert [x[f] for f in ('epochs','at_rest','packed_success','per_ray_success',
                           'matched_success','mean_success')]==[37718,8006,611,448,441,493]
    for m in ('0','1'):
        d=Counter()
        for r in records(DATA/'divergence.csv'):
            if r['persistent']==m and r['a']=='mean' and r['b']=='per_ray':
                d.update({k:int(v) for k,v in r.items() if k not in ('a','b')})
        assert d['n']==d['same_schedule']+d['first_advance']+d['second_advance']==3072
        assert d['first_win']+d['second_win']-d['first_lose']-d['second_lose']==(7 if m=='1' else 0)
        assert d['same_schedule']==(3002 if m=='1' else 3033)
        for side in ('first','second'):
            assert d[side+'_advance']==sum(d[side+'_'+i] for i in ('win','lose','both_done','both_fail'))


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--write',action='store_true')
    o=a.parse_args()
    audit_history()
    totals,pairs=aggregate()
    for tag,rows in [('task_totals',totals),('task_pairs',pairs)]:
        check_csv(DATA/(tag+'.csv'),rows,o.write)
        print(tag,len(rows))
    print('split / method / comparator / wins / losses / pp [low, high] / reads / ref reads')
    for z in pairs:
        if z['cap']==2 and z['pop']=='both' and ((z['method']=='limited' and z['reference'] in
            ('weighted','blind','pend','separate','screen','unlock','two')) or (
            z['method']=='conserve' and z['clock']=='fixed' and z['reference'] in ('reset','greedy','weighted'))):
            print(*[z[k] for k in ('split','method','reference','wins','losses','delta_pp','lo','hi','reads','ref_reads')])


if __name__=='__main__':main()
