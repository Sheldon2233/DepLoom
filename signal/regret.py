"""Overlap-aware routing with a prior contamination test.

All choices, including the contamination test, depend only on the public
preview. The script joins sampled outcomes after forming these choices.
"""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,FRESH,RATES,N,KINDS
from independent import batches
from aggregate import numeric,save
from summarize import ci

EPS=(0,1,5,10,20)
BASE=('concurrent','parallel','route','cut','median','skip')
TESTS=[('joint','concurrent'),('joint','joint_cut'),('joint','joint_median'),
       ('raw_joint','raw_fast'),('raw_joint','raw_median'),('raw_joint','raw_skip'),
       ('joint_skip','fast_skip'),('joint_skip','skip'),('joint_skip','raw_skip'),
       ('pair_only','concurrent'),('screen0','concurrent'),('screen5','concurrent'),
       ('screen10','concurrent'),('screen20','concurrent'),('screen5','screen0'),
       ('joint','screen0'),('joint','pair_only'),('raw_joint','raw_both')]
# raw_joint permits the full-record fixed alternative or the three-bit route.
# raw_both also gives the serial channel two lossless replies.
def run(panel,exe,src,workers):
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    with TemporaryDirectory() as directory:
        f=Path(directory)/'preview'
        g=Path(directory)/'audit'
        for r in RATES:
            prepare(f,buf,grid,r,30.5)
            batches(exe,src,panel,r,15,f,g,workers)
            raw=numeric(g)
            ids=np.arange(1200*N*4)
            assert np.array_equal(raw['id'],ids//4%N) and np.array_equal(raw['block'],ids//(N*4))
            assert np.array_equal(raw['kind'],ids%4)
            d={k:v.reshape(1200,N,4) for k,v in raw.items()}
            with np.load(src/f'control-{panel}-{r}.npz') as a,np.load(src/f'prefix-{panel}-{r}.npz') as z:
                assert np.allclose(d['route'],a['route_p'],atol=1e-9,rtol=0)
                assert np.array_equal(d['win'],a['route_win'])
                assert np.allclose(d['skip'],z['now_p'],atol=1e-9,rtol=0)
                gap=d['route']-np.maximum(d['skip'],a['parallel_p'])
                assert np.allclose(d['lower0'],gap,atol=1e-9,rtol=0)
                assert np.all((gap<=1e-9)|(a['changes']==1))
            for e in EPS:
                q=d['lower'+str(e)]
                assert np.all((q<=1e-9)|(d['radius']>=e/100-1e-9))
                assert np.all((q>=-1e-9)|(d['radius']<=e/100+1e-9))
            assert np.max(np.diff(np.stack([d['lower'+str(e)] for e in EPS]),axis=0))<1e-9
            np.savez_compressed(src/f'regret-{panel}-{r}.npz',**d)
            print(panel,r,'checked',flush=True)

def report(panel,src,out):
    grid=confirm.LAYOUT if panel=='original' else FRESH
    arrays={};bounds={};extra=[]
    for r in RATES:
        for file,methods,suffix in (('overlap',('concurrent',),''),('control',('parallel','route','cut','median'),''),
                                    ('bits',('mrr',),'-12')):
            with np.load(src/f'{file}-{panel}-{r}{suffix}.npz') as d:
                for k in methods:arrays.setdefault(k,[]).append((d[k+'_p'],d[k+'_win']))
        with np.load(src/f'regret-{panel}-{r}.npz') as d:
            arrays.setdefault('skip',[]).append((d['skip'],d['skip_win']))
            for e in EPS:bounds.setdefault(e,[]).append(d['lower'+str(e)])
        with np.load(src/f'prefix-{panel}-{r}.npz') as d:extra.append(d['one_p'])
    v={k:np.stack(g,axis=2).astype(float) for k,g in arrays.items()}
    lb={e:np.stack(g,axis=1) for e,g in bounds.items()}
    with np.load(src/f'switch-{panel}.npz') as d:eligible=d['eligible'].astype(bool)
    def better(a,b,eligible=True):
        return np.where((eligible&(v[a][0]>v[b][0]+1e-11))[None],v[a],v[b])
    v['joint']=better('route','concurrent')
    v['joint_cut']=better('cut','concurrent')
    v['joint_median']=better('median','concurrent')
    v['pair_only']=better('route','concurrent',eligible)
    v['fast_skip']=better('concurrent','skip')
    v['joint_skip']=better('route','fast_skip')
    v['raw_fast']=v['parallel']
    v['raw_skip']=better('parallel','skip')
    v['raw_joint']=better('route','raw_skip')
    v['raw_both']=better('mrr','raw_skip')
    v['raw_median']=better('median','raw_skip')
    for e in EPS:
        v['screen'+str(e)]=np.where((lb[e]>1e-9)[None],v['route'],v['concurrent'])
    assert np.max(v['raw_joint'][0]-v['raw_both'][0])<1e-9
    assert np.max(v['joint'][0]-v['joint_cut'][0])<1e-9
    other=np.maximum(v['concurrent'][0],np.stack(extra,axis=1))
    summaries=[];paired=[];samples=[];stats=[];bins=[];robust=[];model=[]
    out.mkdir(parents=True,exist_ok=True)
    for m,menu in enumerate(KINDS):
        blocks={}
        for name,z in v.items():
            a=z[...,m]
            summaries.append((panel,menu,name,a[0].size,a[0].mean(),int(a[1].sum()),a[1].mean()))
            blocks[name+'_p']=a[0].sum((1,2))
            blocks[name+'_win']=a[1].sum((1,2)).astype(np.uint8)
        raw=v['raw_skip'][...,m];r=v['route'][...,m]
        dp,dw=r-raw
        # The nonrouted branch in raw_joint is exactly the benchmark.
        for e in EPS:
            lower=lb[e][...,m]
            take=lower>1e-9
            a=np.where(take,lower,0.)
            y=np.where(take,dp,0.)
            z=np.where(take,dw,0.)
            assert np.min(y-a)>-1e-9
            assert np.min(raw[0]-v['concurrent'][0,...,m])>-1e-9
            robust.append((panel,menu,e,take.size,int(take.sum()),int((take&eligible[...,m]).sum()),
                          a.mean()*100,y.mean()*100,z.mean()*100,
                          int((z>0).sum()),int((z<0).sum()),100*y.sum()/max(1,take.sum())))
            stats.extend([100*vec.mean((1,2)) for vec in (a,y,z)])
            blocks['min'+str(e)]=a.sum((1,2))
            blocks['chosen'+str(e)]=take.sum((1,2)).astype(np.uint8)
        for x,y in TESTS:
            dp,dw=(v[x]-v[y])[...,m]
            paired.append((panel,menu,x,y,dp.size,dp.mean()*100,dw.mean()*100,
                int((dp>1e-9).sum()),int((dp< -1e-9).sum()),int((dw>0).sum()),int((dw<0).sum())))
            samples.extend([100*dp.mean((1,2)),100*dw.mean((1,2))])
        for name,g in [('three',other[...,m]),('any',raw[0])]:
            model.append((panel,menu,name,g.size,g.mean(),np.maximum(g,r[0]).mean(),
                          100*np.maximum(r[0]-g,0.).mean(),int((r[0]>g+1e-9).sum())))
        # Margins against the faster lossless comparator are determined
        # without outcomes. Separate weak and strong prior predictions.
        for a,b in [(-2,0),(0,.02),(.02,.05),(.05,.10),(.10,.20),(.20,1.)]:
            diff=r-raw
            subset=(diff[0]>a+1e-9)&(diff[0]<=b+1e-9)
            n=int(subset.sum())
            bins.append((panel,menu,a,b,n,*(100*val[subset].mean() if n else None for val in diff),
                         int((diff[1][subset]>0).sum()),int((diff[1][subset]<0).sum())))
        np.savez_compressed(out/f'regret-{panel}-{menu}.npz',**blocks)
    st=np.array(grid)[:,1]
    q=ci(samples,st).reshape(-1,4)
    save(out/f'regret-paired-{panel}.csv','panel menu x y n expected_pp observed_pp better worse wins losses '
         'low high observed_low observed_high',[(*row,*c) for row,c in zip(paired,q,strict=True)])
    save(out/f'regret-{panel}.csv','panel menu policy n expected wins observed',summaries)
    save(out/f'contamination-{panel}.csv','panel menu epsilon_pct n routed paired lower_pp expected_pp observed_pp '
         'wins losses conditional_expected_pp bound_low bound_high low high observed_low observed_high',
         [(*row,*c) for row,c in zip(robust,ci(stats,st).reshape(-1,6),strict=True)])
    save(out/f'calibration-{panel}.csv','panel menu lower upper n expected_pp observed_pp wins losses',bins)
    save(out/f'one-or-two-{panel}.csv','panel menu width n nonadaptive routed gain_pp selected',model)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=('original','fresh'))
    p.add_argument('exe',type=Path)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--report',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:run(a.panel,a.exe,a.src,a.workers)
    report(a.panel,a.src,a.out)
