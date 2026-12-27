"""Recalculate the paired tables from the distributed blocks without a simulator.

This validates the released summaries. It does not reconstruct a sensor
archive, run a new experiment, or certify physical safety.
"""
from pathlib import Path
from collections import defaultdict
import csv
import numpy as np
from fixtures import FRESH,confirm,N,RATES
from aggregate import weights
from query import KINDS
from width import CAPS,layouts
from timeout import evaluate
from kraft import resources

ROOT=Path(__file__).resolve().parents[1]/'data'/'signal'
NAMES=('blocks','relay','control','separate','overlap','regret','robust')
COUNT=N*len(RATES)
PANELS={'original':confirm.LAYOUT,'fresh':FRESH}


def rows(folder,name):
    with (folder/(name+'.csv')).open(encoding='ascii') as f:
        return list(csv.DictReader(f))


def close(a,b,where=''):
    a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float)
    if not np.allclose(a,b,rtol=3e-9,atol=2e-7):
        raise AssertionError((where,a,b))


def boot(values,strata):
    w=weights(tuple(strata))
    x=np.asarray(values,dtype=float)
    out=np.empty((len(w),len(x)))
    for i in range(0,len(w),500):out[i:i+500]=w[i:i+500].astype(float)@x.T/len(strata)
    return np.percentile(out,(2.5,97.5),axis=0).T


def merged(folder,panel,menu,ports):
    all_arrays={}
    for f in NAMES+(('ports',) if ports else ()):
        with np.load(folder/f'{f}-{panel}-{menu}.npz',allow_pickle=False) as a:
            for k in a.files:
                name=('ports_'+k if f=='ports' else k)
                if f=='control' and k.startswith('balanced_'):name='control_'+k
                v=a[k].astype(float)
                assert np.all(np.isfinite(v))
                if name in all_arrays:close(v,all_arrays[name],(f,panel,menu,name))
                all_arrays[name]=v
    return all_arrays


def transfer(ports):
    folder=ROOT/'guarded'
    checks=0
    for panel,grid in PANELS.items():
        inc=[];interval=[];notes=[];n=len(grid)*COUNT
        def add(x,l,h,label):
            inc.append(x)
            interval.append((l,h))
            notes.append(label)
        for menu in KINDS:
            t=merged(folder,panel,menu,ports)
            close(t['grid'],grid,'layout/frame order')
            for k,v in t.items():
                if k.endswith(('_p','_win')):assert np.min(v)>-1e-8 and np.max(v)<=COUNT+1e-7
            for stem in ('scores','overlap','regret','relay','separate','control'):
                for r in rows(folder,stem+'-'+panel):
                    if r['menu']!=menu or int(r.get('speed_mm_s',0)):continue
                    method=r.get('method',r.get('policy'))
                    if stem=='relay':method+='_'+r['code']
                    if stem=='control' and method=='balanced':method='control_balanced'
                    if method+'_p' not in t:continue
                    close(t[method+'_p'].sum()/n,r['expected'],(stem,panel,menu,method))
                    close(t[method+'_win'].sum(),r.get('wins',r.get('win_count')))
                    close(t[method+'_win'].sum()/n,r['observed'])
            for stem in ('paired','overlap-paired','regret-paired','relay-paired','separate-paired','control-paired'):
                for r in rows(folder,stem+'-'+panel):
                    if r['menu']!=menu:continue
                    x,y=r['x'],r['y']
                    if stem=='control-paired':
                        x,y=('control_balanced' if s=='balanced' else s for s in (x,y))
                    title=(panel,menu,stem,x,y)
                    if x+'_p' not in t or y+'_p' not in t:
                        if stem!='paired':raise ValueError(title)
                        continue
                    dp=(t[x+'_p']-t[y+'_p'])*100/COUNT
                    dw=(t[x+'_win']-t[y+'_win'])*100/COUNT
                    close(dp.mean(),r['expected_pp'],title)
                    close(dw.mean(),r['observed_pp'],title)
                    close(dw.sum()*COUNT/100,int(r['wins'])-int(r['losses']),title)
                    assert int(r['wins'])+int(r['losses'])<=n==int(r['n'])
                    add(dp,r['low'],r['high'],title)
                    add(dw,r['observed_low'],r['observed_high'],title)
            for r in rows(folder,'interactions-'+panel):
                if r['menu']!=menu:continue
                fixed,flex=('fixforce','force') if r['purchase']=='mandatory' else ('fix','free')
                fa,fb=(('fixforce','fixforce12') if fixed=='fixforce' else ('fix21','fix12'))
                x=(t[flex+'21_p']-t[flex+'12_p']-t[fa+'_p']+t[fb+'_p'])*100/COUNT
                close(x.mean(),r['interaction_pp'])
                add(x,r['low'],r['high'],(panel,menu,'interaction'))
            for r in rows(folder,'contamination-'+panel):
                if r['menu']!=menu:continue
                e=r['epsilon_pct'];v=t['min'+e]*100/COUNT
                close(v.mean(),r['lower_pp'])
                close(t['chosen'+e].sum(),r['routed'])
                add(v,r['bound_low'],r['bound_high'],(panel,menu,'bound',e))
                if e=='0':close(t['raw_joint_p']-t['raw_skip_p'],t['min0'])
                close(t['bound'+e]-t['increase'+e],t['min'+e])
            for r in rows(folder,'robust-'+panel):
                if r['menu']!=menu:continue
                e=r['epsilon_pct']
                for tag in ('bound','increase','expected','cost','observed','net'):
                    x=t[tag+e]*100/COUNT
                    close(x.mean(),r[tag+'_pp'])
                    add(x,r[tag+'_low'],r[tag+'_high'],(panel,menu,tag,e))
                for a,b in [('changed','improved'),('routed','routed'),('new','new')]:
                    close(t[a+e].sum(),r[b])
            close(t['joint_p'],t['choose12_p'])
            close(t['joint_p'],t['joint_cut_p'])
            if ports:
                for r in rows(folder,'ports-paired-'+panel):
                    if r['menu']!=menu:continue
                    x=(t['ports_'+r['x']]-t['ports_'+r['y']])*100/COUNT
                    close(x.mean(),r['delta_pp'])
                    add(x,r['low'],r['high'],(panel,menu,'ports'))
                for r in rows(folder,'ports-'+panel):
                    if r['menu']==menu:close(t['ports_'+r['rule']].sum()/n,r['mean'])
                close(t['ports_parallel'],t['concurrent_p'])
                close(t['ports_pairchoice_p'],t['joint_p'])
                close(t['ports_three'],t['ports_both'])
                results={(r['rule'],float(r['cap'])):float(r['expected'])
                         for r in rows(folder,'pool-'+panel) if r['menu']==menu}
                for cap in (.5,1.,1.25,1.5,2.):
                    assert results['either3',cap]>=max(results['route2',cap],results['parallel3',cap])-1e-8
                    assert results['parallel3',cap]>=results['parallel2',cap]-1e-8
        q=boot(inc,np.asarray(grid)[:,1])
        for val,want,label in zip(q,interval,notes,strict=True):close(val,want,label)
        checks+=len(inc)
    print('Transfer tables:',checks,'paired layout intervals checked.')


def width():
    with np.load(ROOT/'width.npz') as a:
        close(a['layouts'],layouts());close(a['caps'],CAPS)
        z=weights(tuple(a['layouts'][:,1])).astype(float)
        n=len(z[0])
        tracks=rows(ROOT,'width')
        for x,y in sorted({(r['x'],r['y']) for r in tracks}):
            d=(a[x].astype(float)-a[y].astype(float))*100/COUNT
            g=d.mean(0);rep=z@d/n
            q=np.percentile(rep,(2.5,97.5),axis=0)
            half=np.percentile(abs(rep-g).max(1),95)
            for r in tracks:
                if (r['x'],r['y'])!=(x,y):continue
                i=CAPS.index(int(r['mm']))
                close([g[i],q[0,i],q[1,i],g[i]-half,g[i]+half],
                      [r[k] for k in ('gain_pp','low','high','simultaneous_low','simultaneous_high')])
                for k,h in [(x,'mean_x'),(y,'mean_y')]:close(a[k][:,i].mean()/COUNT,r[h])
    with np.load(ROOT/'rail.npz') as a:
        close(a['layouts'],layouts())
        for stem in ('rail','rail-diff'):
            rr=rows(ROOT,stem)
            for tag in sorted({(r['sample'],r['inset'],r['x'],r['y']) for r in rr}):
                sample,s,x,y=tag
                pre=f'{sample}_{s}_'
                d=(a[pre+x].astype(float)-a[pre+y].astype(float))*100/COUNT
                if stem=='rail-diff':d=np.diff(d,axis=1)
                g=d.mean(0);rep=z@d/n
                q=np.percentile(rep,(2.5,97.5),axis=0)
                half=np.percentile(abs(rep-g).max(1),95)
                sub=[r for r in rr if (r['sample'],r['inset'],r['x'],r['y'])==tag]
                assert len(sub)==len(g)
                for i,r in enumerate(sub):
                    close([g[i],*q[:,i]],[r.get('gain_pp',r.get('delta_pp')),r['low'],r['high']])
                    if stem=='rail-diff':
                        close([g[i]-half,g[i]+half],[r['simultaneous_low'],r['simultaneous_high']])
                        if x=='choice' and int(r['to_mm'])==31-int(s):assert i==np.argmin(g)
    print('Widths and rail interventions: all pointwise and simultaneous intervals checked.')


def camera():
    mat=weights(tuple(np.repeat([1,2,3],8))).astype(float)
    def group(r):return 8*(int(r['object'])-1)+int(r['light'])-1
    def check(r,z):
        n=int(r['n']);i,j=r['x'],r['y']
        assert n==sum(int(s.get('n',1)) for s in z)
        x=np.array([int(s[i]) for s in z]);y=np.array([int(s[j]) for s in z])
        close([x.sum(),y.sum()],[r['confirmed_x'],r['confirmed_y']])
        close((x-y).sum()*100/n,r.get('delta_pp',r.get('observed_delta_pp')))
        if 'wins' in r:close([(x>y).sum(),(y>x).sum()],[r['wins'],r['losses']])
        if r.get('object','0')!='0':
            assert r['low']==r['high']==''
            return 0
        g=np.bincount([group(s) for s in z],weights=x-y)
        assert len(g)==24
        close(np.percentile((mat@g)*(100./n),[2.5,97.5]),(r['low'],r['high']),r)
        return 1
    ids=set();checks=0
    for folder in (ROOT,ROOT/'repeat'):
        qry=rows(folder,'image-queries')
        ht=rows(folder,'image-held-object')
        keys=('object','light','frame','bank','row','distance_mm')
        def key(s):return tuple(s[q] for q in keys)
        assert list(map(key,qry))==list(map(key,ht))
        assert len(set(map(key,qry)))==len(qry)==15360
        frames={key(q)[:3] for q in qry}
        assert len(frames)==384 and not frames&ids
        ids.update(frames)
        for r in rows(folder,'image-paired'):
            source=qry if r['split']=='temporal' else ht
            z=[s for s in source if r['object']=='0' or s['object']==r['object']]
            checks+=check(r,z)
        for stem in ('anchor','capacity','tracks','seams'):
            groups=defaultdict(list)
            for h in rows(folder,stem+'-blocks'):
                groups[h['split'],h['radius']].append(h)
                if stem=='anchor':
                    v={k:int(h[k]) for k in ('choose','four','choose_w','choose_l','fixed','available')}
                    assert v['fixed']<=v['choose']<=v['available']
                    assert v['choose']-v['four']==v['choose_w']-v['choose_l']
            for r in rows(folder,stem):
                obj=r.get('object','0');level=r['distance_mm']
                q=[s for s in groups[r['split'],r['radius']] if
                   (level=='0' or s['distance_mm']==level) and (obj=='0' or s['object']==obj)]
                checks+=check(r,q)
    print('Recorded depth:',len(ids),'distinct evaluation frames,',checks,'paired intervals checked.')


def execution():
    for name in ('paths','force_200'):
        a=rows(ROOT,name+'_-343_343')
        assert [int(q['y']) for q in a]==list(range(-343,344))
        assert max(float(s['tracking_mm']) for s in a)<.5
        assert all(s['duration']==s['settled'] and
                   all(int(s[k])==0 for k in ('clip','contacts','saturations','joint_limit')) for s in a)
    for label,stem,count,miss in [('nominal','separation',884293,13),
                                  ('guarded','separation',878350,0),
                                  ('guarded','extended',1738704,0)]:
        for g in ('0','200'):
            q=[r for p in PANELS for r in rows(ROOT/label,stem+'-'+p) if r['static_g']==g]
            it=[r for r in q if r['policy']=='union']
            assert len(it)==6 and sum(int(r['n']) for r in it)==count
            assert sum(int(r['below_reserve']) for r in it)==miss
            assert all(int(r['below_diameter'])==0 for r in q)
            for r in it:
                subset=[s for s in q if s['speed_mm_s']==r['speed_mm_s'] and
                        s['panel']==r['panel'] and s['policy']!='union']
                close(min(float(x['min_mm']) for x in subset),r['min_mm'])
    for q in rows(ROOT/'guarded','trace'):
        assert int(q['total'])==int(q['arm_end'])+int(q['service'])
        assert (int(q['total'])<=int(q['due']))==int(q['win'])
    with np.load(ROOT/'clock.npz') as t,np.load(ROOT/'timed-values.npz') as q:
        z=t['elapsed'];rep=evaluate(z[:,0],q['concurrent'],z[:,1],q,[1,2,5,10,20,40])
        for v,r in zip(rep,rows(ROOT,'timeout'),strict=True):
            assert v[0]==r['menu']
            close(v[1:],list(r.values())[1:])
    print('Forward tracking, merged execution counts, example and timing tables checked.')



def external():
    w=weights((0,)*40).astype(float)
    checks=0
    for stem in ('hope','hope-aspect'):
        cells=rows(ROOT,stem+'-blocks')
        by={}
        for d in cells:
            s,r,g,k=map(int,[d[i] for i in ('scale','radius','scene','distance_mm')])
            key=(s,r,g,k)
            assert key not in by and 1<=g<=40
            by[key]=d
            for a,b,u,v in [('choice','refit','wins','losses'),('choice','nested','over_kept','under_kept'),
                             ('three','single','position_w','position_l'),('adjacent','nested','side_w','side_l')]:
                assert int(d[a])-int(d[b])==int(d[u])-int(d[v])
            assert int(d['primary'])<=int(d['choice'])<=int(d['available'])
            assert max(int(d[k]) for k in ('three','single','ends','midpoint'))<=int(d['all_fixed'])
        assert len(by)==2*4*40*4
        for r in rows(ROOT,stem):
            s,t,k=[int(r[h]) for h in ('scale','radius','distance_mm')]
            x,y=r['x'],r['y']
            z=[]
            for g in range(1,41):
                level=(k,) if k else tuple(n//s for n in (1000,1500,2000,3000))
                group=[by[s,t,g,j] for j in level]
                z.append([sum(int(v[b]) for v in group) for b in ('frames',x,y)])
            n,a,b=np.array(z).T
            assert n.sum()==188*len(level)
            n*=10*(4 if x in ('three','ends') else 1)
            close([n.sum(),a.sum(),b.sum(),100*(a-b).sum()/n.sum()],
                  [r[h] for h in ('n','confirmed_x','confirmed_y','delta_pp')])
            close(np.percentile(100*(w@(a-b))/(w@n),[2.5,97.5]),[r['low'],r['high']])
            checks+=1
    print('HOPE:',checks,'paired scene intervals checked.')


def port_checks():
    folder=ROOT/'guarded'
    n=hits=wide=0
    for p in PANELS:
        for r in rows(folder,'bridge-'+p):
            with np.load(folder/f"bridge-{p}-{r['menu']}.npz") as d:
                for i,j in zip(('n','advantage','same_cell','net','extra','cover','wide','positive'),
                        ('eligible','above_fixed','above_serial','above_both','extra_sum','above_single_serial',
                        'mass_over_half','positive_mass'),strict=True):close(d[i].sum(),r[j])
                n+=d['n'].sum()
                hits+=d['same_cell'].sum()
                wide+=d['wide'].sum()
                assert np.all(d['same_cell']<=d['wide'])
        for menu in KINDS:
            with (np.load(folder/f'unfold-{p}-{menu}.npz') as d,
                  np.load(folder/f'ports-{p}-{menu}.npz') as u):
                close(d['best'],u['fanout_p'])
                close(d['choice'],u['pairchoice_p'])
                close(d['parallel'],u['parallel'])
                a=[];lo=[]
                for r in rows(folder,'unfold-'+p):
                    if r['menu']!=menu:continue
                    v=d[r['x']];z=(v-d[r['y']])*100/COUNT
                    assert z.min()>=-1.e-8
                    close(v.mean()/COUNT,r['expected'])
                    close(z.mean(),r['delta_pp'])
                    a.append(z);lo.append([r['low'],r['high']])
                close(boot(a,np.array(PANELS[p])[:,1]),lo)
        for g in ('0','200'):
            a=[r for r in rows(folder,'ports-separation-'+p) if r['static_g']==g]
            assert len(a)==15 and all(int(r['below_reserve'])==0 and float(r['min_mm'])>30 for r in a)
            for s in ('10','20','40'):
                q=[d for d in a if d['speed_mm_s']==s]
                close(q[0]['min_mm'],min(float(d['min_mm']) for d in q[1:]))
    assert (n,wide,hits)==(322250,3140,1)
    a,b=rows(folder,'bridge-trace')
    p,q,m=float(a['pass_right']),float(b['pass_left']),float(a['intersection_mass'])
    assert float(a['reward'])==float(b['reward'])==1.
    close([p*6/7,p*6/7+q/7,m*(p+q-p*q)],[a[k] for k in ('fixed','serial','three')])
    print('Third reader: geometric counts, trace, decompositions and separation checked.')


def online_check():
    from stream import indices,H,TESTS
    folder=ROOT/'guarded'
    scores=rows(folder,'stream')
    effects=rows(folder,'stream-paired')
    ns=0
    for m in KINDS:
        with np.load(folder/f'stream-{m}.npz') as d:
            close(d['index'],indices())
            for r in scores:
                if r['menu']!=m:continue
                key=r['policy']+'_'+r['cap'];z=d[key]
                assert z.shape==(200,8)
                p,w,n,*rest=z.T
                close(np.sum(rest,axis=0),H)
                close(z[:,3:]@np.array([0,1,2,3,2]),n)
                assert max(n)<=int(r['cap'])
                if 'fixed' in key:assert rest[4].sum()==0
                if '2_' in key:assert rest[3].sum()==0
                close([p.mean()/H,w.sum(),w.mean()/H,n.mean()/H,n.max(),*z[:,3:].sum(0)],
                      [r[j] for j in ('expected','wins','observed','reads','max_used','skip','one','pair','three','serial')])
                if key.startswith('future_'):assert np.all(p>=d[key[7:]][:,0]-1.e-8)
            a=[];want=[]
            for r in effects:
                if r['menu']!=m:continue
                u,v=(d[r[t]+'_'+r['cap']] for t in ('x','y'))
                z=100*(u[:,:2]-v[:,:2]).T/H
                close(z.mean(axis=1),[r['expected_pp'],r['observed_pp']])
                close((u[:,1]-v[:,1]).sum(),int(r['wins'])-int(r['losses']))
                a.extend(z)
                want.extend([[r['low'],r['high']],[r['observed_low'],r['observed_high']]])
                ns+=1
            close(boot(a,[0]*200),want)
    assert ns==len(TESTS)*4*4
    print('Online test:',2*ns,'paired batch intervals and all integer budgets checked.')


def followups():
    """Audit pooled spending, substitutions, order and command comparisons."""
    H=126
    z=[];want=[]
    def check(v,r,field='expected_pp',lo='low',hi='high'):
        assert v.shape==(200,)
        close(v.mean(),r[field],str(r))
        z.append(v);want.append([r[lo],r[hi]])
    def paired(r,v):
        a,b=v(r['x']),v(r['y'])
        check(100*(a[:,0]-b[:,0])/H,r)
        if r.get('observed_pp'):
            check(100*(a[:,1]-b[:,1])/H,r,'observed_pp','observed_low','observed_high')
            close((a[:,1]-b[:,1]).sum(),int(r['wins'])-int(r['losses']))
    g=ROOT/'guarded'
    for panel,grid in PANELS.items():
        vv=[];ww=[]
        for r in rows(g,'mix'):
            if r['panel']!=panel:continue
            with np.load(g/f'mix-{panel}-{r["menu"]}.npz') as a:
                x,y,k=a['totals'].T
            close([x.mean()/COUNT,y.mean()/COUNT,k.sum(),(y-x).mean()*100/COUNT],
                  [r[t] for t in ('parallel','choice','breaks','gain_pp')])
            vv.append((y-x)*100/COUNT)
            ww.append([r['low'],r['high']])
        close(boot(vv,np.asarray(grid)[:,1]),ww)
    for m in KINDS:
        with np.load(g/f'balanced-{m}.npz') as u,np.load(g/f'stream-{m}.npz') as v:
            for r in rows(g,'balanced'):
                if r['menu']!=m:continue
                def pick(name):
                    a=(u if name=='balanced' else v)[name+r['sites']+'_'+r['cap']]
                    assert np.max(a[:,2])<=int(r['cap'])
                    return a
                paired(r,pick)
        for d in (g,ROOT/'holdout'):
            with (np.load(d/f'wallet-{m}.npz') as w,np.load(d/f'integrated-{m}.npz') as i,
                  np.load(d/f'law-{m}.npz') as s):
                for r in rows(d,'wallet-'+m):
                    k=r['policy']+'_'+r['cap']
                    a=w[k.replace('matched','route').replace('opened','stop')]
                    assert a.shape==(200,14)
                    l=2 if 'matched' in k else 11 if 'opened' in k else 0
                    p,t=a[:,l:l+2].T
                    assert max(a[:,4])<=int(r['cap'])
                    close([p.mean()/H,t.sum(),t.mean()/H,a[:,4].mean()/H,a[:,4].max(),
                           *a[:,[5,6,9,10]].sum(0)],
                          [r[v] for v in ('path_mean','wins','observed','reads','max_used',
                                           'serial','stopped','three_plus','all_five')])
                for r in rows(d,'wallet-paired-'+m):
                    def record(label):
                        a=w[label.replace('matched','route').replace('opened','stop')+'_'+r['cap']]
                        k=2 if 'matched' in label else 11 if 'opened' in label else 0
                        return a[:,k:k+2]
                    a,b=record(r['x']),record(r['y'])
                    check((a[:,0]-b[:,0])*100/H,r,'path_pp','path_low','path_high')
                    check((a[:,1]-b[:,1])*100/H,r,'observed_pp','observed_low','observed_high')
                    close((a[:,1]-b[:,1]).sum(),int(r['wins'])-int(r['losses']))
                for r in rows(d,'integrated-'+m):
                    k=r['policy']+'_'+r['cap']
                    a=i[k];f=i['future_'+k][:,0]
                    assert a.shape==(200,5) and max(a[:,2])<=int(r['cap'])+1.e-7
                    assert min(f-a[:,0])>=-1.e-7
                    close([*a.mean(0)/H,f.mean()/H],
                          [r[t] for t in ('expected','alternate','reads','serial','stopped','future')])
                for r in rows(d,'integrated-paired-'+m):
                    paired(r,lambda name:i[name+'_'+r['cap']])
                for r in rows(d,'law-'+m):
                    f=r['cap'];u=s['substitute_'+f];a=i['route_'+f]
                    close(u.mean()/H,r['substitute'])
                    assert np.min(u-a[:,1])>=-1.e-7 and np.min(a[:,0]-u)>=-1.e-7
                    v={'law':a[:,0]-u,'refit':u-a[:,1],'spending':i['stop_'+f][:,0]-u}
                    check(v[r['comparison']]*100/H,r)
    import forward
    with np.load(ROOT/'training.npz') as fit:
        assert set(fit.files)=={'route','stop'}
        for name in fit.files:
            v=fit[name]
            assert v.shape==(1,127,253) and np.isfinite(v).all()
            assert np.min(np.diff(v,axis=-1))>=-1.e-7
            close(v[:,0,:],0.)
    target=ROOT/'deadlines'
    with np.load(target/'forward.npz') as f,np.load(target/'menus-route.npz') as q:
        decisions=f['decisions']
        starts=decisions[decisions[:,:,11]>=0]
        assert len(starts)==11419
        books=starts[:,14:18]
        close((books>=0).sum(-1).tolist().count(4),1168)
        chains=sum(all((i&j) in (i,j) for i in w if i>=0 for j in w if j>=0) for w in books)
        assert len(starts)-chains==7314
        assert sum(any((m>>j)&1 and abs(j-i)>1 for j in range(5)) for i,m in starts[:,[11,13]])==2842
        example=rows(target,'example')
        ex=[r for r in example if r['x']==r['rank']]
        assert [r['rule'] for r in ex]==['prefix','four']
        assert [int(r['mask']) for r in ex]==[14,12]
        assert all(int(r['dispatch'])==64 and int(r['y'])==-10 for r in ex)
        close([ex[1][k] for k in ('budget','pivot','rank','mask')],decisions[20,55,[2,11,12,13]])
        times=forward.check(np.concatenate([f['decisions'],f['us']],axis=2),q['tapes'][:,2,1])
        for a,r in zip(times,rows(target,'forward'),strict=True):
            assert a[0]==r['method']
            close(a[1:],list(r.values())[1:])
    from orders import LABELS,LIMITS
    from final_panel import indices,layouts as newlayouts,offsets
    from replicate import layouts as dlayouts
    old=set(FRESH)|set(confirm.LAYOUT)|set(layouts())|set(dlayouts())
    assert len(set(newlayouts())-old)==1200
    with np.load(ROOT/'deadlines'/'design.npz') as e:
        for k,v in [('index',indices()),('layouts',newlayouts()),('offsets',offsets())]:
            assert np.array_equal(e[k],v)
        assert e['offsets'].min()==-240 and e['offsets'].max()==120
    for d in (g,ROOT/'holdout',ROOT/'deadlines'):
        for r in rows(d,'orders-clearance')+rows(d,'menus-clearance'):
            assert float(r['min_mm'])>30.43 and int(r['below_reserve'])==0
        with np.load(d/'lists.npz') as l:
            for r in rows(d,'lists'):
                close(l[r['policy']+'_'+r['cap']].mean()/H,r['expected'])
            for r in rows(d,'lists-paired'):
                paired(r,lambda name:l[name+'_'+r['cap']][:,None])
            for fit in ('route','stop'):
                cache={}
                for k,names in [('orders',LABELS),('menus',('two','three','four','five','eight','any','stop','local'))]:
                    stem=k+'-'+fit
                    with np.load(d/(stem+'.npz')) as q:
                        b=q['blocks'];t=q['tapes']
                    assert t.shape==(200,len(names),4,H,8) and b.shape==t.shape[:3]+(6,)
                    assert np.all((0<=t[...,1])&(t[...,1]<=5))
                    assert np.all(t[...,1].sum(-1)<=np.array(LIMITS))
                    assert np.all(b[...,1]<=np.array(LIMITS)+1.e-7)
                    assert np.all(np.isin(t[...,0],[0,1]))
                    assert np.all(t[...,7]==np.where(t[...,1]==0,40,
                                           np.where((t[...,2]==1)&(t[...,1]>1),64,52)))
                    for r in rows(d,stem):
                        a,j=names.index(r['policy']),LIMITS.index(int(r['cap']))
                        x,y=b[:,a,j],t[:,a,j]
                        close([*x.mean(0)/H,*y[:,:,:6].sum((0,1))],list(r.values())[4:])
                        bound='prefix' if r['policy']=='prefix' else 'stop' if r['policy']=='stop' else 'subset'
                        assert np.min(l[bound+'_'+r['cap']]-x[:,0])>=-1.e-7
                        cache[r['policy'],r['cap']]=x[:,0],y[...,0]
                    for r in rows(d,stem+'-paired'):
                        def pick(u):
                            if u=='future_prefix':return l['prefix_'+r['cap']][:,None]
                            v,y=cache[u,r['cap']]
                            return np.column_stack((v,y.sum(1)))
                        paired(r,pick)
                        if r['wins']:
                            e=cache[r['x'],r['cap']][1]-cache[r['y'],r['cap']][1]
                            close([(e>0).sum(),(e<0).sum()],[r['wins'],r['losses']])
    close(boot(z,[0]*200),want)
    print('Follow-ups:',len(z),'paired intervals, budgets, rank menus and deployment tapes checked.')


def examples():
    _,q=resources(20)
    for r in rows(ROOT,'kraft')[:7]:
        k=int(r['prefix'])
        assert q[k][0]<=2**int(r['bits'])<q[k+1][0]
    for name,fields in [('wallet-oracle',{'menus':500,'tuples':48886,'prices':11000}),
                         ('lists-oracle',{'tuples':81635,'conditional':72750,'alphabets':5667070,'checks':24640,'local_checks':2240}),
                         ('oracle',{'checks':54000,'prefix_checks':6000,'bank_checks':600}),
                         ('independent-oracle',{'checks':2400,'charged_checks':1800,'nested_menus':600}),
                         ('sensitivity-oracle',{'comparators':11000,'perturbations':21000}),
                         ('robust-oracle',{'checks':5000,'trees':1589328}),
                         ('bridge-oracle',{'menus':3000,'partition_triples':3029312,'beats_serial':13,'beats_both':12}),
                         ('triple-oracle',{'menus':1000,'partition_triples':530461})]:
        r,=rows(ROOT,name)
        for k,v in fields.items():assert int(r[k])==v
    print('Capacity recurrence and enumeration totals checked.')


if __name__=='__main__':
    from argparse import ArgumentParser
    p=ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=ROOT)
    ROOT=p.parse_args().data.resolve()
    if not __debug__:raise ValueError('Run without -O.')
    examples()
    execution()
    camera()
    external()
    online_check()
    followups()
    port_checks()
    width()
    transfer(True)
