"""Paired analysis at the layout level. Inputs contain controller outputs only.

Use full precision internally, publish ratios as proportions and differences in
percentage points. All bootstrap replicates retain whole blocks and the number
of blocks per mask width. Within a subgroup resample sums and denominators
together, including the blocks with no members. Never resample decisions.
"""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import sys, csv, shutil
import numpy as np
from geometry import load, emit
from panels import SETS, FOLLOW
from bypass import BYPASS

MAIN=('primary','shifted')
FULL=(*MAIN,*BYPASS)
ROOT=Path(__file__).resolve().parents[1]
B=20000
SEED=316482
FMT='.10g'
EPS=1e-9


def read(file):
    with file.open(encoding='ascii') as f:return list(csv.DictReader(f))


def numeric(file):
    with file.open(encoding='ascii') as f:labels=f.readline().strip().split(',')
    return dict(zip(labels,np.loadtxt(file,delimiter=',',skiprows=1).T))


def save(file,header,rows):
    def tidy(v):
        if v is None:return ''
        if isinstance(v,(float,np.floating)):return format(float(v),FMT)
        return v
    emit(file,header,([tidy(q) for q in row] for row in rows))


@lru_cache(maxsize=3)
def weights(strata):
    z=np.asarray(strata)
    out=np.empty((B,len(z)),dtype=np.uint8)
    rng=np.random.default_rng(SEED)
    rows=np.arange(512)[:,None]
    for k in np.unique(z):
        ids=np.flatnonzero(z==k)
        size=len(ids)
        for a in range(0,B,512):
            n=min(512,B-a)
            draws=rng.integers(size,size=(n,size))
            count=np.bincount((draws+rows[:n]*size).ravel(),minlength=n*size)
            assert count.max()<256
            out[a:a+n,ids]=count.reshape(n,size)
    assert np.all(out.sum(1)==len(z))
    return out


class Contrast:
    """Each entry records total weight, conditional gain and realized gain."""
    def __init__(self,strata):
        self.strata=np.asarray(strata,dtype=int)
        self.names=[]
        self.rows=[]

    def add(self,key,block,cases,dp,change):
        m=len(self.strata)
        arr=np.stack([np.bincount(block,weights=q,minlength=m) for q in (cases,dp,change)])
        assert key not in self.names and arr.shape==(3,m) and arr[0].sum()>0
        self.rows.append(arr)
        self.names.append(key)

    def reduce(self,folder,label,archive=False):
        x=np.asarray(self.rows)
        # W replicates x blocks. Fold several contrasts into one BLAS call.
        w=weights(tuple(self.strata))
        mat=x.reshape(-1,len(self.strata)).T.copy()
        y=np.empty((B,mat.shape[1]))
        for a in range(0,B,500):
            y[a:a+500]=w[a:a+500].astype(float)@mat
        y=y.reshape(B,-1,3)
        assert (y[:,:,0]>0).all()
        q=np.quantile(100*y[:,:,1:]/y[:,:,:1],[.025,.975],axis=0)
        if archive:
            np.savez_compressed(folder/(label+'-blocks.npz'),strata=self.strata,keys=np.asarray(self.names),sums=x)
        out={}
        for i,key in enumerate(self.names):
            t,p,r=x[i].sum(1)
            obs=np.array([p,r])
            loo=100*(obs[:,None]-x[i,1:,:])/(t-x[i,0,:])
            out[key]=(100*p/t,*q[:,i,0],100*r/t,*q[:,i,1],*loo[0,[loo[0].argmin(),loo[0].argmax()]])
        return out


CI='gain_pp low_pp high_pp realized_pp realized_low_pp realized_high_pp loo_min_pp loo_max_pp'


def local_hull(root,name,d):
    idx,dr,dp=np.loadtxt(root/(name+'.front'),delimiter=',',skiprows=1).T
    idx=idx.astype(int)
    n=len(d['id'])
    # The frontier for each preview is stored with descending marginal gains.
    q=dp/dr
    if ((q[1:]-q[:-1]>1e-8)&(idx[1:]==idx[:-1])).any():raise ValueError('slope')
    assert np.allclose(np.bincount(idx,dr,minlength=n),d['adaptive_er'],atol=1e-8)
    assert np.allclose(np.bincount(idx,dp,minlength=n)+d['free_p'],d['adaptive_p'],atol=1e-8)
    p=d['free_p'].copy()
    r=np.zeros_like(p)
    for i,a,c in zip(idx,dr,q):
        b=min(a,max(0,d['fixed_er'][i]-r[i]))
        p[i]+=b*c
        r[i]+=b
    # If a plateau occurs, waste no reads beyond it. Here no plateau starts
    # below the fixed budget for a positive gain, up to numerical precision.
    assert (r<=d['fixed_er']+EPS).all()
    assert (p>=d['fixed_p']-EPS).all() and (p<=d['adaptive_p']+EPS).all()
    d['local_p']=p
    d['local_er']=r
    order=np.argsort(-q,kind='stable')
    x=np.r_[0,dr[order].cumsum()]/n
    y=np.r_[0,dp[order].cumsum()]/n+d['free_p'].mean()
    need=d['fixed_er'].mean()
    pooled=float(np.interp(need,x,y))
    assert p.mean()<=pooled+EPS
    pts=np.unique(np.r_[0,np.arange(.025,x[-1],.025),need,x[-1]])
    curve=[(name,m,s) for m,s in zip(pts,np.interp(pts,x,y))]
    return (name,need,r.mean(),d['fixed_p'].mean(),p.mean(),pooled,x[-1],y[-1]),curve


def join_paired(root,name,d):
    alt=numeric(root/(name+'.paired'))
    assert all(np.array_equal(alt[k],d[k]) for k in ('block','id'))
    d.update(alt)
    for tag,old in [('swap','fixed'),('locked','adaptive')]:
        for z in ('i','r','er'):d[tag+'_'+z]=d[old+'_'+z]
        assert np.array_equal(d[tag+'_j']>=0,d[old+'_j']>=0)
    assert (d['swap_p']>=d['fixed_p']-EPS).all()
    assert (d['locked_p']<=d['fixed_p']+EPS).all()
    assert (d['swap_p']<=d['fixedroot_p']+EPS).all()


def subgroups(d):
    zero=d['openers']==0
    chance=d['free_p']
    width=d['hood']
    low=d['free_g']>=0
    yield 'all',np.ones(len(width),bool)
    yield 'some_slack',(chance>EPS)&(chance<1-EPS)
    yield 'certain_late',chance<EPS
    yield 'certain_on_time',chance>=1-EPS
    yield 'no_opener',zero
    yield 'has_opener',~zero
    yield 'free_internal',low
    yield 'free_fallback',~low
    yield 'no_side',d['cover']==1
    yield 'partial',(width>0)&(width<width.max())
    for i in np.unique(width):yield 'width_'+str(int(i)),width==i
    for i in np.unique(d['off']):yield 'offset_'+str(int(i)),d['off']==i
    for i in np.unique(abs(d['shift'])):yield 'lateral_'+str(int(i)),abs(d['shift'])==i


def rates(d,method,mask):
    k=int(mask.sum())
    r=d[method+'_r'][mask]
    w=d[method+'_win'][mask]
    er=d[method+'_er'][mask]
    time=d[method+'_t'][mask]
    et=None if method+'_et' not in d else d[method+'_et'][mask].mean()
    loss=(d['free_win'][mask]>w).sum()
    return (k,d[method+'_p'][mask].mean(),int(w.sum()),er.mean(),int(r.sum()),et,time.mean(),
            int((r==0).sum()),int((r==1).sum()),int((r==2).sum()),int(loss))


def gather(root,out,name,store):
    print('Transfer',name,flush=True)
    d=load(root,name)
    n=len(d['id'])
    base=d['free_p']
    delta=d['adaptive_p']-d['fixed_p']
    full=name in FULL
    allrows=np.ones(n,bool)
    assert abs(delta-d['rootgap']+d['rootloss']).max()<EPS
    assert min(delta)>-EPS
    assert np.all((delta<=EPS)|(d['change']>0))
    methods=[s[:-2] for s in d if s.endswith('_r')]
    if full:
        join_paired(root,name,d)
        methods+=['swap','locked']
        if name in MAIN:
            row,curve=local_hull(root,name,d)
            store['credit'].append(row)
            store['frontier'].extend(curve)
    for m in methods:
        assert (d[m+'_p']<=d['adaptive_p']+EPS).all()
        stats=list(rates(d,m,allrows))
        if name=='biased':stats[1]=stats[3]=stats[5]=None
        store['policies'].append((name,m,*stats))
    block=d['block'].astype(int)
    groups=np.unique(block,return_index=True)[1]
    fields=d['hood'][groups].astype(int)
    assert np.array_equal(fields[block],d['hood'])
    ci=Contrast(fields)
    masks=list(subgroups(d)) if full else [('all',allrows)]
    matrix=[]
    for group,q in masks:
        if not q.any():continue
        parts=[('adaptive','fixed'),('always_adapt','always_fixed')]
        if group=='all' and full:
            parts+=[('adaptive',m) for m in methods if m not in ('fixed','adaptive','always_fixed','always_adapt')]
            parts+=[('fixedroot','fixed'),('swap','fixed'),('neighbor','fixed'),('fixed','single'),
                    ('fixed','batch'),('batch','single'),('single','free')]
            if name in MAIN:parts.append(('local','fixed'))
        for m,c in parts:
            label='.'.join([group,m,c])
            diff=d[m+'_p'][q]-d[c+'_p'][q]
            v=d[m+'_win'][q]-d[c+'_win'][q] if m!='local' else np.zeros(q.sum())
            ci.add(label,block[q],np.ones(len(diff)),diff,v)
            matrix.append((label,[name,group,m,c,int(q.sum()),d[c+'_p'][q].mean(),
                          d[m+'_p'][q].mean(),int(d[c+'_win'][q].sum()),
                          int(d[m+'_win'][q].sum()) if m!='local' else None,
                          int((v>0).sum()) if m!='local' else None,int((v<0).sum()) if m!='local' else None]))
    vals=ci.reduce(out,name,full)
    for key,row in matrix:
        v=list(vals[key])
        if row[2]=='local':v[3:6]=[None]*3
        if name=='biased':
            v[:3]=[None]*3
            v[6:]=[None]*2
            row[5]=row[6]=None
        store['contrasts'].append((*row,*v))
    if not full:return
    for g,q in masks:
        if not q.any():continue
        store['subgroups'].append((name,g,int(q.sum()),int((delta[q]>EPS).sum()),
             delta[q].sum()/delta.sum(),*[d[x+'_p'][q].mean() for x in ('free','single','fixed','adaptive','gate','opening','sides')],
             d['fixed_er'][q].mean(),d['adaptive_er'][q].mean()))
    for label,q in [('all',allrows),('silent_root',d['silent']>0),('strict_gain',delta>EPS),
                   ('first_changed',d['adaptive_i']!=d['fixed_i']),('contingent',d['change']>0),
                   ('new_purchase',d['fixed_er']<=EPS),('zero_opener',d['openers']==0)]:
        if not q.any():continue
        store['mechanism'].append((name,label,int(q.sum()),int((delta[q]>EPS).sum()),delta[q].sum()/delta.sum(),
            d['rootgap'][q].mean()*100,d['rootloss'][q].mean()*100,delta[q].mean()*100,
            int((d['adaptive_win'][q]>d['fixed_win'][q]).sum()),int((d['adaptive_win'][q]<d['fixed_win'][q]).sum())))
    for a,c in [('adaptive','fixed'),('swap','fixed'),('adaptive','locked'),('always_adapt','always_fixed')]:
        for k in range(3):
            for j in range(3):
                q=(d[c+'_r']==k)&(d[a+'_r']==j)
                v=d[a+'_win'][q]-d[c+'_win'][q]
                store['purchases'].append((name,a,c,k,j,int(q.sum()),int((d[a+'_i'][q]!=d[c+'_i'][q]).sum()),
                    int((d[a+'_j'][q]!=d[c+'_j'][q]).sum()),int((v>0).sum()),int((v<0).sum())))
    # Portable per-decision traces with one column per quantity.
    keys='block id pitch step shift hood off cover openers silent change free_g'.split()
    trace={k:d[k].astype(np.int16) for k in keys}
    for m in ('free','single','fixed','adaptive','always_fixed','always_adapt','gate','sides','neighbor','swap','fixedroot'):
        for z in ('i','j','t','win'):
            a=m+'_'+z
            trace[a]=d[a].astype(np.int16)
    np.savez_compressed(out/(name+'-trace.npz'),**trace)


def access(root,store,name):
    d=numeric(root/(name+'.access'))
    for fee in np.unique(d['fee']):
        q=d['fee']==fee
        assert (d['stream'][q]+EPS>=d['bulk'][q]).all()
        store['access'].append((name,int(fee),int(q.sum()),*[d[a][q].mean() for a in
            ('serial','serial_r','parallel','parallel_r','bulk','five','stream','dual','parallel_dual')],
             *[int(d[a+'_win'][q].sum()) for a in ('serial','parallel','bulk','five')]))


def subset(rows,tag,kind=float):
    return np.array([kind(q[tag]) for q in rows])


def sums(rows,*tags):
    return tuple(int(subset(rows,t,int).sum()) for t in tags)


def line_study(root,out,name,store):
    rows=read(root/(name+'-line.csv'))
    fixed=[r for r in rows if r['method']=='fixed']
    block=subset(fixed,'block',int)
    width=subset(fixed,'width',int)
    off=subset(fixed,'offset',int)
    assert len(rows)==5880 and np.all(block%6==width)
    ci=Contrast(np.arange(120)%6)
    stage=[]
    cells={k:[r for r in rows if r['method']==k] for k in sorted({x['method'] for x in rows})}
    groups=[('all',block>=0)]+[('width_'+str(i),width==i) for i in range(6)]
    groups+=[('offset_'+str(i),off==i) for i in np.unique(off)]
    for label,q in groups:
        for key,obs in cells.items():
            ref='always_adapt' if key.startswith('always_') else 'adaptive'
            if label!='all' and key not in ('fixed','always_fixed','neighbor'):continue
            subsetrows=[r for r,keep in zip(obs,q) if keep]
            count,done,used,elapsed,wins,losses=sums(subsetrows,'runs','done','bought','time','ref_wins','ref_losses')
            if label=='all':
                store['orders'].append((name,key,count,done,used,elapsed,*[subset(obs,u).mean() for u in ('prob','reads','ms')]))
            if key==ref:continue
            units=subset(obs,'runs',int)[q]
            comparison=cells[ref]
            p=subset(obs,'prob')[q]
            a=subset(comparison,'prob')[q]
            assert np.min(a-p)>-EPS
            delta=subset(comparison,'done',int)[q]-subset(obs,'done',int)[q]
            assert delta.sum()==wins-losses
            id=key+'_'+label
            ci.add(id,block[q],units,(a-p)*units,delta)
            stage.append((id,(name,label,ref,key,count,p.mean(),a.mean(),done,int(delta.sum())+done,wins,losses)))
    rows=read(root/(name+'-allocation.csv'))
    for alloc in sorted({x['schedule'] for x in rows}):
        r=[z for z in rows if z['schedule']==alloc]
        assert len(r)==840
        counts=subset(r,'runs',int)
        p,a=[subset(r,u) for u in ('p_fixed','p_adapt')]
        assert (a>=p-EPS).all()
        count,c,d,w,l=sums(r,'runs','done_fixed','done_adapt','wins','losses')
        assert d-c==w-l
        ci.add(alloc,subset(r,'block',int),counts,(a-p)*counts,subset(r,'done_adapt')-subset(r,'done_fixed'))
        stage.append((alloc,(name,alloc,'adaptive','fixed',count,p.mean(),a.mean(),c,d,w,l)))
    vals=ci.reduce(out,name+'-order',True)
    for key,row in stage:
        store['order_contrasts'].append((*row,*vals[key]))


def servo(root,out,name,store):
    seen=[]
    for mode in ('servo','calibrated'):
        orig=read(root/(name+'-'+mode+'.csv'))
        for r in orig:
            if int(r['contact']) or int(r['unsettled']) or int(r['reserve']):seen.append((mode,*r.values()))
        for freq in ('100','200','400'):
            group=[r for r in orig if r['omega']==freq]
            cells={m:[r for r in group if r['method']==m] for m in sorted({x['method'] for x in group})}
            ci=Contrast(subset(cells['fixed'],'hood',int))
            entries=[]
            for key,r in cells.items():
                ref='always_adapt' if key.startswith('always_') else 'adaptive'
                idx=subset(r,'block',int)
                assert np.array_equal(idx,np.arange(900))
                den=subset(r,'tasks')
                errors=subset(cells[ref],'done')-subset(r,'done')
                nums=sums(r,'tasks','done','wins','losses','unsettled','contact','reserve')
                assert errors.sum()==nums[2]-nums[3]
                ci.add(key,idx,den,errors,errors)
                entries.append((name,mode,freq,key,ref,*nums,subset(r,'extra_ms').sum()/den.sum(),subset(r,'peak_mm').max()))
            z=ci.reduce(out,'')
            for row in entries:store['servo'].append((*row,*z[row[3]][:3]))
    store['servo_flags'].extend(seen)


def bridge(root,out,name,store):
    rows=read(root/('bridge-'+name+'.csv'))
    cells={k:[r for r in rows if r['method']==k] for k in sorted({r['method'] for r in rows})}
    def labels(z):return tuple(z[k] for k in ('camera','phase','approach','persistent'))
    v1={labels(r):r for r in read(ROOT/'data'/'study'/('pair_'+name+'.csv')) if r['cap']=='2' and r['method']=='limited'}
    assert len(v1)==96
    for r in cells['limited']:
        before=v1[labels(r)]
        for a,b in [('done','done'),('reads','reads'),('visits','visits'),('bits','visible_bits'),('time','ms')]:
            assert int(r[a])==int(before[b])
    ci=Contrast(np.zeros(12,dtype=int))
    for k,r in cells.items():
        assert len(r)==96
        store['route'].append((name,k,*sums(r,'runs','done','reads','doubles','already','silent','visits','bits','time')))
        if k=='adaptive':continue
        a,b=cells['adaptive'],r
        assert list(map(labels,a))==list(map(labels,b))
        delta=subset(a,'done')-subset(b,'done')
        assert np.array_equal(delta,subset(a,'win_'+k)-subset(a,'loss_'+k))
        ci.add(k,subset(a,'camera',int),subset(a,'runs'),delta,delta)
    vals=ci.reduce(out,'')
    for k,v in vals.items():
        store['route_contrasts'].append((name,'adaptive',k,*sums(cells['adaptive'],'runs','win_'+k,'loss_'+k),*v[:3]))


def lift_sweep(root,store,name):
    d=numeric(root/(name+'-lift.csv'))
    hood=np.loadtxt(root/(name+'.layout'),skiprows=1,delimiter=',',usecols=(2,)).astype(int)
    ci=Contrast(hood)
    rows=[]
    fields='free fixed adaptive gate forced_gain fixed_er adaptive_er'.split()
    totals='fixed_done adaptive_done wins losses'.split()
    for frame in (0,1):
        for t in sorted(set(d['stroke'].astype(int))):
            q=(d['relative']==frame)&(d['stroke']==t)
            idx=d['block'][q].astype(int)
            assert np.array_equal(idx,np.arange(len(hood)))
            p=(d['adaptive'][q]-d['fixed'][q])
            w=d['adaptive_done'][q]-d['fixed_done'][q]
            key=(frame,t)
            ci.add(key,idx,d['n'][q],d['n'][q]*p,w)
            rows.append((name,frame,t,int(d['n'][q].sum()),*[d[f][q].mean() for f in fields],
                         *[int(d[f][q].sum()) for f in totals]))
    v=ci.reduce(root,'')
    for row in rows:store['lift'].append((*row,*v[row[1:3]]))
    np.savez_compressed(root/(name+'-lift.npz'),**d)


def arm_results(root,out):
    for base in ['arm','arm-blocks','arm-paths','confirm','confirm-blocks','confirm-check','confirm-groups',
                 'confirm-inputs','confirm-paths','primary-lift','shifted-lift']:
        ext='.npz' if base.endswith(('inputs','blocks','lift')) else '.csv'
        shutil.copyfile(root/(base+ext),out/(base+ext))
    for name in ('arm-fk.csv','confirm-fk.csv','storage.csv','storage-summary.csv','links.csv'):
        if (root/name).is_file():shutil.copyfile(root/name,out/name)
    for k in ('planar','common_due','free_z'):
        for j in [1,2,4]:
            file=f'job-{k}-{j}.npz'
            shutil.copyfile(root/file,out/file)


def bench(root,store):
    rows=read(root/'timing.csv')
    tags=['lanes','covered','method','n']
    def key(r):return tuple(r[x] for x in tags)
    for k in sorted({key(r) for r in rows}):
        arr=[z for z in rows if key(z)==k]
        assert len(arr)==7
        store['timing_summary'].append((*k,len(arr),*[np.median(subset(arr,z)) for z in ('median_ns','p95_ns','p99_ns')]))


COMMON='panel group policy reference n reference_p policy_p reference_done policy_done wins losses '
HEADER={
 'policies':'panel policy n p done er reads et_ms ms zero one two lost_from_free',
 'contrasts':COMMON+CI,
 'subgroups':'panel group n strict share_of_gain free single fixed adaptive gate opening sides fixed_er adaptive_er',
 'mechanism':'panel group n strict share_of_gain root_pp first_recovery_pp gain_pp wins losses',
 'purchases':'panel policy reference reference_reads policy_reads n changed_first changed_second wins losses',
 'lift':'panel relative stroke n free fixed adaptive gate forced_gain fixed_er adaptive_er fixed_done adaptive_done wins losses '+CI,
 'credit':'panel fixed_er local_er fixed_p local_p pooled_p adaptive_er adaptive_p',
 'frontier':'panel mean_reads success',
 'access':'panel fee n serial serial_er parallel parallel_er bulk five stream forced_serial forced_parallel serial_done parallel_done bulk_done five_done',
 'orders':'panel policy n done reads total_ms p er et_ms',
 'order_contrasts':COMMON+CI,
 'servo':'panel control omega policy reference n done ref_wins ref_losses unsettled contact reserve mean_settle_ms peak_tracking_mm ref_gain_pp low_pp high_pp',
 'servo_flags':'control panel omega block hood method tasks done wins losses extra_ms unsettled contact reserve peak_tracking_mm',
 'route':'split policy n done reads doubles already silent visits bits total_ms',
 'route_contrasts':'split policy reference n wins losses gain_pp low_pp high_pp',
 'timing_summary':'lanes covered method n rounds median_ns p95_ns p99_ns',
}


def main(root,out):
    out.mkdir(parents=True,exist_ok=True)
    store=defaultdict(list)
    for name in (*FULL,'development',*FOLLOW):
        gather(root,out,name,store)
    print('Orders and replay',flush=True)
    for name in MAIN:
        access(root,store,name)
        lift_sweep(root,store,name)
        line_study(root,out,name,store)
        servo(root,out,name,store)
    for name in ('dev','newpaths','newviews'):bridge(root,out,name,store)
    bench(root,store)
    arm_results(root,out)
    for f in ['compact.csv','compact-strata.csv','compact-blocks.npz','lateral.csv',
              'lateral-check.csv','lateral-blocks.npz','lateral-1.npz','lateral-2.npz','lateral-4.npz',
              'budget.csv','budget-blocks.npz','budget-check.csv',
              'meter-1.csv','meter-1-blocks.npz','meter-1-check.csv','identity.csv','identity-blocks.npz','rawcheck.csv']:
        shutil.copyfile(root/f,out/f)
    for tag,header in HEADER.items():
        rows=store[tag]
        if not all(len(r)==len(header.split()) for r in rows):raise ValueError(tag)
        save(out/(tag+'.csv'),header,rows)
    for name in ('curve.npz','opportunity.csv','opportunity-gaps.csv','opportunity-cells.csv','opportunity-blocks.npz'):
        shutil.copyfile(root/name,out/name)
    for p in ('curve','audit','rays','tune','timing','lazy-check','lazy-summary','lazy-timing','servo_check','bypass-check','pilot','bridge-dev','bridge-newpaths','bridge-newviews'):
        shutil.copyfile(root/(p+'.csv'),out/(p+'.csv'))
    for name in MAIN:
        for tag in ('allocation','line','line-check','calibrated-check'):
            path=name+'-'+tag+'.csv'
            shutil.copyfile(root/path,out/path)
        for mode in ('servo','calibrated'):
            r=read(root/(name+'-'+mode+'.csv'))
            keys='omega block hood tasks done wins losses extra_ms unsettled contact reserve'.split()
            np.savez_compressed(out/(name+'-'+mode+'.npz'),method=np.asarray([z['method'] for z in r]),
                               **{k:subset(r,k,int) for k in keys},peak_mm=subset(r,'peak_mm'))
    for suffix,names in [('geometry',[*SETS,*FOLLOW]),('bypass',list(BYPASS))]:
        lines=[(root/(n+'.'+suffix)).read_text(encoding='ascii').splitlines() for n in names]
        (out/(suffix+'.csv')).write_text('\n'.join([lines[0][0]]+[x[1] for x in lines])+'\n',encoding='ascii',newline='\n')
    if (root/'retimed'/'rawcheck.csv').exists():
        from retime import move_tables
        move_tables(root,out)
    print('Tables',len(list(out.rglob('*.*'))),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
