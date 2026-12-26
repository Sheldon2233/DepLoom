"""Verify the tables using NumPy. Optional --resample repeats headline intervals."""
import argparse,csv
from functools import lru_cache
from pathlib import Path
import numpy as np
from scene import DATA

if not __debug__:raise RuntimeError('Run without -O to enable the checks')

@lru_cache(None)
def read(name):
    with (root/(name+'.csv')).open(encoding='ascii') as f:return list(csv.DictReader(f))

def find(name,**kw):
    return [r for r in read(name) if all(r[t]==str(v) for t,v in kw.items())]

def row(name,**kw):
    rows=find(name,**kw)
    assert len(rows)==1,(name,kw,len(rows))
    return rows[0]

def close(a,b,tol=2e-6):
    if not abs(float(a)-float(b))<=tol:raise AssertionError((a,b))

def sums(seq,key):return sum(int(float(u[key])) for u in seq)

def opportunities():
    cells=read('opportunity-cells')
    assert len(cells)==12 and sums(cells,'n')==75600
    base=row('opportunity',group='all')
    assert int(base['n'])==75600
    for c in cells:
        z=row('opportunity',group=c['cell'])
        assert int(z['n'])==int(c['n'])
    for col in ('adaptive','fixed','free','neighbor','gate','always_adapt','always_fixed','sides'):
        a=sum(int(c['n'])*float(row('opportunity',group=c['cell'])[col]) for c in cells)
        close(a/75600,row('retimed/confirm',job='planar',policy=col,speed_mm_s=0)['p'])
    for r in read('opportunity-gaps'):
        z=row('opportunity',group=r['group'])
        close(100*(float(z[r['policy']])-float(z[r['reference']])),r['gain_pp'])
        if r['wins']:
            close(100*(int(r['wins'])-int(r['losses']))/int(r['n']),r['realized_pp'])
        if r['group'] in ('risk_outside_no_opener','at_risk-outside-some','at_risk') and r['policy'] in ('local','adaptive','always_adapt') and r['reference'] in ('fixed','always_fixed'):
            audit_boot('opportunity','.'.join(r[k] for k in ('group','policy','reference')),r)
    z=row('opportunity',group='risk_outside_no_opener')
    assert int(z['n'])==27590 and int(z['starts'])==17403
    close(z['adaptive'],z['neighbor'])
    close(z['gate'],z['free'])
    close(row('opportunity',group='at_risk')['share'],.5693858293)
    for k in ('at_risk','late','certain','no_opener'):
        g=row('opportunity',group=k)
        assert int(g['n'])=={'at_risk':40723,'late':19952,'certain':14925,'no_opener':53174}[k]
    print('Alternative availability, single openings and all twelve cells checked.')

def curve():
    total=0
    for item in read('curve'):
        n=int(item['n'])
        f,a,hi,all_hi=map(float,[item[k] for k in ('f','a','local_bound','curve_bound')])
        total+=n
        assert 0<=int(item['strict'])<=int(item['nondegenerate'])<=n
        assert f<=a+1e-8 and a<=hi+1e-8 and hi<=all_hi+1e-8 and all_hi<=1+1e-8
        assert float(item['max_scaled_gap'])<=.50000001
    assert len(read('curve'))==42
    with np.load(root/'curve.npz') as t:
        for tag,speed in [('arm-10',10),('arm-20',20),('arm-40',40)]:
            x=t[tag]
            assert x.shape==(25200,7)
            b=x[:,0]
            for offset,mode in [(1,'stop'),(4,'forced')]:
                f,a,h=x[:,offset:offset+3].T
                z=row('curve',panel=tag,mode=mode)
                assert np.all((a>=f-1e-8)&(f>=b-1e-8)&(a<=h+1e-8)&(h<=1+1e-8))
                assert np.all((h-f)*(1-b)<=2*(f-b)*(1-f)+1e-8)
                for name,v in [('b',b),('a',a),('f',f),('local_bound',h)]:close(z[name],v.mean())
                if mode=='stop':
                    for pol,v in [('adaptive',a),('fixed',f)]:
                        ref=row('retimed/confirm',job='planar',speed_mm_s=speed,policy=pol)
                        close(ref['p'],v.mean())
    print('Success bounds checked in',total,'preview/mode evaluations.')

def audit_boot(name,key,r,prefix='',stat='gain_pp',ci=('low_pp','high_pp')):
    with np.load(root/(name+'-blocks.npz'),allow_pickle=False) as x:
        keys=x[prefix+'keys'].tolist()
        idx=keys.index(key)
        v=x[prefix+'sums'][idx]
        z=x[prefix+'strata']
        assert v.shape==(3,len(z))
        mean=100*v[1].sum()/v[0].sum()
        close(r[stat],mean)
        if r.get('realized_pp'):close(r['realized_pp'],100*v[2].sum()/v[0].sum())
        if resample:
            from aggregate import weights
            w=weights(tuple(z))
            parts=[]
            for a in range(0,len(w),512):
                den,num=w[a:a+512].astype(float).dot(v[:2].T).T
                parts.extend(100*num/den)
            for m,val in zip(ci,np.quantile(parts,[.025,.975])):close(r[m],val)

def transfers():
    assert len(read('pilot'))==1728
    assert len(read('tune'))==201
    close(max(read('tune'),key=lambda z:float(z['p']))['threshold'],.025)
    for key in ('audit','bypass-check','rays','primary-line-check','shifted-line-check','rawcheck'):
        assert sums(read(key),'mismatches')==0
    assert sums(read('audit'),'cases')==579600 and sums(read('audit'),'covered')==257851
    assert sums(read('rays'),'checked')==21980
    for key in ('geometry','bypass','confirm-check','lateral-check','budget-check','meter-1-check'):
        for r in read(key):
            assert int(r.get('violations',0))==0
            assert float(r.get('min_center_mm',r.get('min_low_center_mm',0)))>30
    for r in read('policies'):
        assert int(r['n'])==sum(int(r[t]) for t in ('zero','one','two'))
        assert int(r['reads'])==int(r['one'])+2*int(r['two'])
        if r['panel']=='biased':assert not r['p']
    for name in ('contrasts','order_contrasts'):
        for z in read(name):
            if z['gain_pp']:close(z['gain_pp'],100*(float(z['policy_p'])-float(z['reference_p'])))
            if z['realized_pp']:
                delta=int(z['policy_done'])-int(z['reference_done'])
                assert delta==int(z['wins'])-int(z['losses'])
                close(z['realized_pp'],100*delta/int(z['n']))
    for name in ('primary','shifted','planar','planar2'):
        with np.load(root/(name+'-trace.npz')) as t:
            for k in t.files:
                if not k.endswith('_i'):continue
                a=k[:-2]
                z=row('policies',panel=name,policy=a)
                assert int(z['done'])==sum(map(int,t[a+'_win']))
                i,j=t[k],t[a+'_j']
                assert ((i<0)|(j!=i)).all() and ((i>=0)|(j<0)).all()
                assert int(z['reads'])==int((i>=0).sum()+(j>=0).sum())
            assert np.array_equal(t['fixed_i'],t['swap_i'])
            assert np.array_equal(t['fixed_j']>=0,t['swap_j']>=0)
        p=row('contrasts',panel=name,group='all',policy='adaptive',reference='fixed')
        audit_boot(name,'all.adaptive.fixed',p)
        total=row('subgroups',panel=name,group='all')
        for key in (['no_opener','has_opener'],['free_internal','free_fallback']):
            u=[row('subgroups',panel=name,group=k) for k in key]
            assert sums(u,'n')==int(total['n'])
            close(sum(float(a['share_of_gain']) for a in u),1.)
        print(name,p['n'],'paired gain',round(float(p['gain_pp']),4))
    for r in read('compact'):
        for k,x in [('gap',.5),('forced',.5),('bound',.25),('loss',.25)]:
            assert float(r['max_normalized_'+k])<=x+1e-7
        assert int(r['strict'])<=int(r['branches'])<=int(r['n'])
        assert int(r['errors'])<=int(r['n'])-int(r['certified'])
        assert float(r['mask'])>=float(r['fixed'])-1e-9
        assert float(r['adaptive'])>=float(r['local'])-1e-9
        assert float(r['er'])>=float(r['local_er'])-1e-9
        assert float(r['short'])>=float(r['neighbor'])-1e-9

def confirmation(retimed=False):
    inputs=np.load((root.parent if retimed else root)/'confirm-inputs.npz')
    assert inputs['layout'].shape==(1200,5)
    assert inputs['noise'].shape==(25200,) and inputs['replies'].shape==(25200,5)
    widths=inputs['layout'][:,1]
    assert np.array_equal(np.bincount(widths),np.full(6,200))
    with np.load(root/'confirm-blocks.npz') as d:
        assert len(d.files)==432
        for z in read('confirm'):
            k=z['job'];v=int(z['speed_mm_s'])//10;m=z['policy']
            def vec(p,tag):
                return sum(d[f'{k}_{r}_{p}_{tag}'] for r in ([v] if v else (1,2,4)))
            n=25200 if v else 75600
            assert int(z['n'])==n and int(z['blocks'])==1200
            close(z['p'],vec(m,'p').sum()/n)
            close(z['reads'],vec(m,'read').sum())
            close(z['done'],vec(m,'win').sum())
            diff=vec(z['ref'],'p')-vec(m,'p')
            close(z['gain_pp'],100*diff.sum()/n)
            dz=vec(z['ref'],'win')-vec(m,'win')
            close(z['realized_pp'],100*dz.sum()/n)
            assert dz.sum()==int(z['ref_wins'])-int(z['ref_losses'])
            if resample and not v and k=='planar' and m in ('fixed','always_fixed','neighbor','parallel','sides'):
                from aggregate import weights
                w=weights(tuple(widths))
                for u,label in [(diff,''),
                                (dz,'realized_')]:
                    dist=np.concatenate([q.astype(float).dot(u) for q in np.array_split(w,40)])*100/n
                    lo,hi=np.quantile(dist,[.025,.975])
                    close(z[label+'low_pp'],lo);close(z[label+'high_pp'],hi)
        for v in (1,2,4):
            for k in (('planar',) if retimed else ('planar','free_z','common_due')):
                with np.load(root/f'job-{k}-{v}.npz') as t:
                    for item in t.files:
                        if not item.endswith('_win'):continue
                        m=item[:-4]
                        subj=f'{k}_{v}_{m}_'
                        np.testing.assert_array_equal(d[subj+'win'],t[item].reshape(1200,21).sum(1))
                        np.testing.assert_array_equal(d[subj+'read'],t[m+'_r'].reshape(1200,21).sum(1))
                        i,j=t[m+'_i'],t[m+'_j']
                        assert np.array_equal(t[m+'_r'],(i>=0).astype(int)+(j>=0))
                        assert not ((j>=0)&(i==j)).any()
                        if k=='planar' and m in ('adaptive','fixed'):
                            check=row('rawcheck',speed_mm_s=10*v,policy=m)
                            close(check['p_sum'],d[subj+'p'].sum())
                            close(check['done'],t[item].sum())
                            close(check['reads'],t[m+'_r'].sum())
                            assert float(check['max_abs_block_error'])<1e-8
    z=row('confirm',job='planar',speed_mm_s=0,policy='fixed')
    assert (int(z['done']),int(z['ref_wins']),int(z['ref_losses']))==((41785,3260,373) if retimed else (42112,3252,363))
    close(z['gain_pp'],3.680021296 if retimed else 3.681360983)
    for lab in ('local-fixed','adaptive-fixed','adaptive-neighbor','mask-fixed'):
        u=row('compact-strata',panel='planar',contrast=lab)
        audit_boot('compact',lab,u,'planar_')
    g=row('confirm-groups',job='planar',speed_mm_s=0,group='no_opener')
    close(float(g['gain_pp'])*int(g['cases'])/75600,float(z['gain_pp'])*float(g['share_of_gain']))
    if (root/'confirm-fk.csv').exists():
        q=read('confirm-fk')
        assert len(q)==106 and sums(q,'samples')==(155172 if retimed else 153868)
        assert max(float(r['max_axis_error_mm']) for r in q)<1e-6
    if (root/'links.csv').exists():
        link=read('links')
        assert len(link)==106 and sums(link,'contact_samples')==0
        assert sum(float(t['max_rate_Nm_s'])>1000 for t in link)==(0 if retimed else 8)
        assert min(float(t['link_tool_bank_mm']) for t in link)>0
        assert max(float(t['torque_fraction']) for t in link)<1.
    for name in (('confirm-paths',) if retimed else ('confirm-paths','arm-paths')):
        for r in read(name):
            assert all(float(r[k])<=lim for k,lim in zip(
                 ['velocity_fraction','acceleration','jerk','linear_v','linear_acc','linear_jerk'],[.91,9.1,4550,2.71,8.11,4100]))
    print('FR3',z['gain_pp'],'pp, 1200 layouts, 25200 base trials')

def lazy_index():
    q=read('lazy-check')
    assert len(q)==7 and sums(q,'cases')==239400
    arm=[z for z in q if z['panel'].startswith('planar-')]
    assert len(arm)==3 and sums(arm,'new_rank_cases')==1209 and sums(arm,'short_losses')==1
    for r in q:
        folder='retimed/' if r['panel'].startswith('planar-') else ''
        u=row(folder+'compact',panel=r['panel'])
        assert u['n']==r['cases'] and u['errors']==r['short_losses']
        close(float(u['adaptive'])-float(u['neighbor']),r['neighbor_mean_regret'])
        assert 0<=int(r['unresolved_branches'])<=int(r['changed_baseline'])<=int(r['remote_branches'])
        assert int(r['total_rankings'])>=int(r['cases'])-int(r['certain'])+int(r['new_rank_cases'])
    assert len(read('lazy-summary'))==40 and len(read('lazy-timing'))==320
    for u in read('lazy-summary'):
        seq=find('lazy-timing',panel=u['panel'],method=u['method'])
        assert len(seq)==8 and {int(z['rep']) for z in seq}==set(range(8))
        for k in ('median_ns','p95_ns','p99_ns'):close(u[k],np.median([float(r[k]) for r in seq]))
    print('Exact branch verification and timing summaries checked.')

def allowance():
    assert len(read('mean'))==200
    with np.load(root/'mean-values.npz',allow_pickle=False) as data:
        for z in read('mean'):
            delay,limit,kind=(z[x] for x in ('fee','limit','policy'))
            speed=int(z['speed_mm_s'])
            cells=(speed,) if speed else (10,20,40)
            n=int(z['n'])
            assert n==25200*len(cells)
            total=sum(data[f'{delay}-{v}-{limit}-{kind}'].sum(axis=1) for v in cells)
            for i,label in enumerate(('er','p')):close(z[label],total[i]/n)
            ref=row('mean',fee=delay,speed_mm_s=speed,limit=limit,policy='adaptive')
            close(z['gain_pp'],100*(float(ref['p'])-float(z['p'])))
            if kind!='parallel':assert float(z['gain_pp'])>=-1e-7
            assert float(z['er'])<=float(z['allowance'])+1e-7
            if limit=='unlimited' and kind in ('prefix','adaptive','sub'):
                u=row('budget' if delay=='12' else 'meter-1',cap=5,speed_mm_s=speed,policy=kind)
                close(z['p'],u['p'])
            if not speed and limit in ('one','two','fixed_cost') and kind in ('prefix','sub','parallel'):
                audit_boot('mean',f'{delay}-{speed}-{limit}-{kind}',z)
    print('Expected per-preview caps, all 200 rows checked.')

def extensions(retimed=False):
    for name in ('budget','meter-1'):
        for speed in (0,10,20,40):
            last=0
            for k in range(1,6):
                group={r['policy']:r for r in find(name,cap=k,speed_mm_s=speed)}
                assert len(group)==5
                a=group['adaptive']
                assert last<=float(a['p'])+1e-8
                last=float(a['p'])
                assert float(group['prefix']['p'])<=float(group['sub']['p'])+1e-8
                if k<3:close(a['p'],group['sub']['p'])
                for m,z in group.items():
                    close(z['gain_pp'],100*(float(a['p'])-float(z['p'])))
                    assert int(z['wins'])-int(z['losses'])==int(a['done'])-int(z['done'])
                    if m!='bulk':assert float(z['er'])<=k+1e-9
                if not speed and k in (2,5):audit_boot(name,'0-'+str(k)+'-prefix',group['prefix'])
                if k==2 and name=='budget':
                    for method,orig in [('prefix','fixed'),('adaptive','adaptive'),('bulk','bulk')]:
                        prior=row('confirm',job='planar',policy=orig,speed_mm_s=speed)
                        for tag in ('p','done','reads'):close(group[method][tag],prior[tag])
    for k in ('center','stops','eight','all'):
        z=row('lateral',model=k,policy='fixed',speed_mm_s=0)
        audit_boot('lateral',k+'-0-fixed',z)
        if retimed:continue
        for v in [1,2,4]:
            with np.load(root/f'lateral-{v}.npz') as t:
                for m in ('adaptive','fixed'):
                    idx=['center','stops','eight','all'].index(k)
                    z=row('lateral',model=k,speed_mm_s=10*v,policy=m)
                    assert int(z['done'])==int(t[m+'_win'][idx::4].sum())
    for fee in (1,12):
        for m in ('prefix','skips','ec','count','optimal'):
            a=row('identity',fee=fee,policy='optimal',speed_mm_s=0)
            b=row('identity',fee=fee,policy=m,speed_mm_s=0)
            close(float(b['er'])-float(a['er']),b['saving'])
            audit_boot('identity',f'{fee}-0-{m}',b,stat='saving',ci=('low','high'))
    if retimed:
        z=row('compact',panel='planar')
        assert (z['certified'],z['errors'])==('75546','1')
        for k in ('confirm-check','lateral-check','budget-check','meter-1-check'):
            for r in read(k):
                assert int(r.get('violations',0))==0 and float(r.get('min_center_mm',r.get('min_low_center_mm',0)))>30
        assert sums(read('rawcheck'),'mismatches')==0
        print('Retimed use of budget, path and full-information controls checked.')
        return
    for k in ('primary','shifted'):
        for m in ('fixed','adaptive','always_fixed','always_adapt','neighbor','one','free'):
            z=row('orders',panel=k,policy=m)
            sub=find(k+'-line',method=m)
            assert len(sub)==840 and sums(sub,'runs')==107520
            assert sums(sub,'done')==int(z['done'])
            close(z['p'],np.mean([float(r['prob']) for r in sub]))
        audit_boot(k+'-order','fixed_all',row('order_contrasts',panel=k,group='all',policy='adaptive',reference='fixed'))
        for s in ('112','121','211','022','202','220'):
            z=row('order_contrasts',panel=k,group=s,policy='adaptive',reference='fixed')
            sub=find(k+'-allocation',schedule=s)
            assert len(sub)==840
            for key in ('wins','losses'):assert sums(sub,key)==int(z[key])
        assert sums(read(k+'-line-check'),'checked')==5880
    for split in ('newpaths','newviews','dev'):
        for m in ('limited','adaptive','fixed','open','single','greedy'):
            sub=find('bridge-'+split,method=m)
            u=row('route',split=split,policy=m)
            for key in ('done','reads','silent','visits','bits'):
                assert int(u[key])==sums(sub,key)
    assert sum(int(row('route',split=k,policy='adaptive')['done'])-int(row('route',split=k,policy='fixed')['done'])
               for k in ('newpaths','newviews'))==38
    assert sums(read('servo'),'contact')==0 and sums(read('servo'),'reserve')==5
    assert all(int(r['reserve'])==0 for r in find('servo',control='calibrated'))
    if (root/'storage.csv').exists():
        for z in read('storage-summary'):
            seq=find('storage',format=z['format'],addresses=z['addresses'])
            assert len(seq)==576
            v=np.median([[int(r['ns'+str(j)]) for j in range(5)] for r in seq],axis=1)
            close(z['median_us'],np.median(v)*.001)
            close(z['p95_us'],np.quantile(v,.95)*.001)
    print('Budget, wider paths, exact-route, three stations, original routes and tracking checked.')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('tables',type=Path,nargs='?',default=DATA)
    ap.add_argument('--resample',action='store_true')
    args=ap.parse_args()
    root,resample=args.tables,args.resample
    transfers();confirmation();extensions();lazy_index();curve();opportunities()
    read.cache_clear()
    root=root/'retimed'
    confirmation(True);extensions(True);allowance()
    print('All checks passed.')
