"""Exact three-port comparator and the value of a pooled read allowance."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,FRESH,RATES,N,KINDS
from independent import batches
from aggregate import numeric,save
from summarize import ci


def run(panel,exe,src,workers,menus,limit):
    buf=generate(panel,limit)
    grid=(confirm.LAYOUT if panel=='original' else FRESH)[:limit]
    with TemporaryDirectory() as directory:
        f=Path(directory)/'preview'
        g=Path(directory)/'ports'
        for r in RATES:
            prepare(f,buf,grid,r,30.5)
            batches(exe,src,panel,r,sum(1<<i for i in menus),f,g,workers)
            raw=numeric(g)
            ids=np.arange(limit*N*len(menus))
            assert np.array_equal(raw['id'],ids//len(menus)%N)
            assert np.array_equal(raw['block'],ids//(N*len(menus)))
            assert np.array_equal(raw['kind'],np.array(menus)[ids%len(menus)])
            d={k:v.reshape(limit,N,len(menus)) for k,v in raw.items()}
            with np.load(src/f'control-{panel}-{r}.npz') as a,np.load(src/f'overlap-{panel}-{r}.npz') as z:
                upper=np.maximum(d['triple_p'],z['concurrent_p'][:limit,:,menus])
                assert np.max(a['route_p'][:limit,:,menus]-upper)<1e-9
                mask=a['changes'][:limit,:,menus]==1
                assert np.max((a['route_p'][:limit,:,menus]-d['triple_p'])*mask)<1e-9
            with np.load(src/f'prefix-{panel}-{r}.npz') as a:
                assert np.max(d['triple_p']-a['bulk_p'][:limit,:,menus])<1e-9
            print(panel,r,round(d['triple_p'].mean(),6),d['tried'].max(),flush=True)
            if limit==1200 and len(menus)==4:
                np.savez_compressed(src/f'triple-{panel}-{r}.npz',**d)


def price(values,budget):
    """Exact conditional LP at a mean read cap with per-preview randomization.

    Columns are the best successes at 0,1,... requests. Values for one
    include the option to skip. A false purchase is never beneficial.
    """
    n,k=values.shape
    if k not in (3,4) or not 0<=budget<=k-1:raise ValueError('cap or shape')
    zero=values[:,0]
    base=np.zeros(n,dtype=int)
    ids=np.arange(n)
    slopes=[];widths=[]
    # Trace the concave hull at each preview, longest jump first on ties.
    for _ in range(1,k):
        delta=np.arange(k)[None,:]-base[:,None]
        inc=values-values[ids,base,None]
        ratio=np.divide(inc,delta,where=delta>0,out=np.full_like(inc,-1.))
        j=k-1-np.argmax(ratio[:,::-1],axis=1)
        s=ratio[ids,j]
        step=np.where(s>1.e-12,j-base,0)
        slopes.append(s[step>0]);widths.append(step[step>0])
        base+=step
    z=np.concatenate(slopes)
    w=np.concatenate(widths)
    idx=np.argsort(-z,kind='stable')
    z=z[idx];w=w[idx]
    cumulative=np.cumsum(w,dtype=float)
    cap=n*budget
    use=np.minimum(w,np.maximum(0.,cap-(cumulative-w)))
    marginal=0. if w.sum()<=cap else float(z[np.searchsorted(cumulative,cap)])
    primal=zero.mean()+float(use@z)/n
    # The dual upper bound also certifies the ordering at a tied slope.
    dual=(values-marginal*np.arange(k)).max(axis=1).mean()+budget*marginal
    if abs(primal-dual)>1.e-9:raise AssertionError((primal,dual))
    return primal,use.sum()/n,marginal


def report(panel,src,out):
    out.mkdir(exist_ok=True,parents=True)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    get={}
    for r in RATES:
        for stem,keys in [('prefix','now_p one_p bulk_p'),('control','route_p route_win'),
                          ('overlap','concurrent_p concurrent_win'),('triple','triple_p triple_win')]:
            with np.load(src/f'{stem}-{panel}-{r}.npz') as a:
                for key in keys.split():get.setdefault(key,[]).append(a[key])
    v={k:np.stack(z,axis=1).astype(float) for k,z in get.items()}
    allrows=[];stats=[];samples=[];front=[]
    for m,name in enumerate(KINDS):
        d={k:z[...,m] for k,z in v.items()}
        p=d['concurrent_p'];q=d['route_p'];u=d['triple_p'];a=d['one_p'];z=d['now_p']
        assert np.min(d['bulk_p']-np.maximum.reduce([p,q,u,a]))>=-1e-9
        # A common fallback uses no third address. One portal may get
        # three bits or the two portals may receive the 2+1 allocation.
        x=np.maximum(p,a)
        y=np.maximum(x,q)
        t=np.maximum(x,u)
        assert np.min(t-y)>-1e-9
        # Unfolding all serial branches at 52 ms is feasible on three ports.
        want=q>x+1.e-10
        need=np.where(p>a+1.e-10,2,(a>z+1.e-10).astype(int))
        n=y.size
        prices={'parallel2':(z,a,p),'route2':(z,a,np.maximum(p,q)),
                'parallel3':(z,a,p,u),'either3':(z,a,np.maximum(p,q),u)}
        for budget in (.5,1.,1.25,1.5,2.):
            for method,vec in prices.items():
                value,reads,shadow=price(np.stack(vec,axis=-1).reshape(n,-1),budget)
                front.append((panel,name,method,budget,n,value,reads,shadow))
        vals={'parallel':p,'serial':q,'triple':u,'two':x,'choose':y,'three':t,
              'both':np.maximum(q,t),'reads2':np.where(want,2,need),
              'unfold':np.where(want,3,need),'reads3':np.where(u>x+1.e-10,3,need)}
        # Mandatory two or mandatory three, without the one-shot option.
        for key in ('p','win'):
            x1=d['concurrent_'+key];y1=d['route_'+key];z1=d['triple_'+key]
            vals['pairchoice_'+key]=np.where(q>p+1.e-11,y1,x1)
            vals['fanout_'+key]=np.where(u>p+1.e-11,z1,x1)
        assert np.all(vals['fanout_p']>=vals['pairchoice_p']-1.e-9)
        for key,z0 in vals.items():allrows.append((panel,name,key,n,z0.mean()))
        for left,right in [('choose','two'),('three','choose'),('both','three'),
                            ('fanout_p','pairchoice_p'),('fanout_win','pairchoice_win')]:
            change=vals[left]-vals[right]
            samples.append(change.mean((1,2))*100)
            stats.append((panel,name,left,right,n,change.mean()*100,int((change>1.e-9).sum()),
                          int((change< -1.e-9).sum())))
        blocks={k:s.sum((1,2)) for k,s in vals.items()}
        np.savez_compressed(out/f'ports-{panel}-{name}.npz',**blocks)
    save(out/f'ports-{panel}.csv','panel menu rule n mean',allrows)
    save(out/f'ports-paired-{panel}.csv','panel menu x y n delta_pp better worse low high',
         [(*row,*b) for row,b in zip(stats,ci(samples,np.asarray(grid)[:,1]),strict=True)])
    save(out/f'pool-{panel}.csv','panel menu rule cap n expected mean_reads dual_price',front)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel',choices=('original','fresh'))
    for k in ('exe','src','out'):parser.add_argument(k,type=Path)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--report',action='store_true')
    x=parser.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not x.report:run(x.panel,x.exe,x.src,x.workers,[0,1,2,3],1200)
    report(x.panel,x.src,x.out)
