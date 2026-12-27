"""Nested lateral menus on layout sample C. All widths use identical inputs."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from independent import batches, prepare, confirm, FRESH, RATES, N, numeric, save
from scene import cases, encode
from aggregate import weights

SEED=27813491
CAPS=(0,1,2,4,6,8,10,12,16,20,24,28,32,40,52)
SIZE=480


def layouts():
    used=set(confirm.LAYOUT)|set(FRESH)
    rng=np.random.default_rng(SEED)
    out=[]
    for b in range(SIZE):
        while True:
            v=(b//6%2,b%6,2*int(rng.integers(33,52)),int(rng.integers(14,59)),
               int(rng.integers(-72,73)))
            if v not in used:break
        used.add(v)
        out.append(v)
    return out


def records(grid):
    buf=[]
    for b,(scatter,w,p,s,u) in enumerate(grid):
        rng=np.random.default_rng([SEED,b,9])
        erase=rng.choice(5,w,replace=False) if scatter else np.arange(w)+rng.integers(6-w)
        for row,_,_ in cases([SEED,b],1,N,(p,),(s,),shift=u,disabled=erase):
            buf.append(encode((b,*row[1:])).split(' ',12))
    return buf


def compute(exe,src,workers):
    grid=layouts()
    buf=records(grid)
    src.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as folder:
        t=Path(folder)
        for r in RATES:
            prepare(t/'preview',buf,grid,r,30.5)
            batches(exe,src,'width',r,(1<<len(CAPS))-1,t/'preview',t/'out',workers)
            d=numeric(t/'out')
            idx=np.arange(len(grid)*N*len(CAPS))
            assert np.array_equal(d['kind'],idx%len(CAPS))
            assert np.array_equal(d['cap'],np.array(CAPS)[idx%len(CAPS)])
            assert np.array_equal(d['id'],idx//len(CAPS)%N)
            assert np.array_equal(d['block'],idx//(len(CAPS)*N))
            np.savez_compressed(src/f'width-{r}.npz',**{k:v.reshape(SIZE,N,len(CAPS)) for k,v in d.items()})


def report(src,out):
    v={}
    for r in RATES:
        with np.load(src/f'width-{r}.npz') as arr:
            for k in arr.files:v.setdefault(k,[]).append(arr[k])
    v={k:np.stack(vals,axis=1) for k,vals in v.items()}
    grid=np.array(layouts())
    assert np.all(v['route']+1e-9>=v['cut']) and np.all(v['cut']+1e-9>=v['median'])
    v['ref']=np.maximum(v['raw'],v['skip'])
    v['refwin']=np.where(v['raw']>v['skip']+1e-11,v['uwin'],v['swin'])
    for key,other in [('choice','fixed'),('extra','ref')]:
        take=v['route']>v[other]+1e-11
        v[key]=np.where(take,v['route'],v[other])
        v[key+'win']=np.where(take,v['rwin'],v['fwin' if other=='fixed' else 'refwin'])
        v[key+'route']=take
    v['balanced']=np.maximum(v['fixed'],v['median'])
    for k in ('fixed','route','raw','skip','ref','choice','extra'):
        assert np.min(np.diff(v[k],axis=-1))>=-1e-9,k
    out.mkdir(parents=True,exist_ok=True)
    keys='fixed route raw skip ref choice extra balanced cut fwin choicewin refwin extrawin choiceroute extraroute'.split()
    blocks={k:v[k].sum((1,2)) for k in keys}
    np.savez_compressed(out/'width.npz',layouts=grid,caps=CAPS,**blocks)
    z=weights(tuple(grid[:,1])).astype(float)
    ratio=N*len(RATES)
    rows=[]
    for x,y in [('choice','fixed'),('extra','ref'),('choice','balanced'),('choicewin','fwin'),('extrawin','refwin')]:
        d=(blocks[x]-blocks[y])*100./ratio
        g=d.mean(0)
        rep=(z@d)/SIZE
        lo,hi=np.percentile(rep,[2.5,97.5],axis=0)
        # Simultaneous band over the fifteen caps for one contrast.
        half=np.percentile(np.max(np.abs(rep-g[None]),axis=1),95)
        for j,w in enumerate(CAPS):
            rows.append((x,y,w,ratio*SIZE,v[x][...,j].mean(),v[y][...,j].mean(),
                         g[j],lo[j],hi[j],g[j]-half,g[j]+half,
                         int((v[x][...,j]-v[y][...,j]>1e-9).sum()),
                         int((v[x][...,j]-v[y][...,j]<-1e-9).sum())))
    save(out/'width.csv','x y mm n mean_x mean_y gain_pp low high simultaneous_low simultaneous_high better worse',rows)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('exe','src','out'):a.add_argument(k,type=Path)
    a.add_argument('--workers',type=int,default=4)
    a.add_argument('--report',action='store_true')
    args=a.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not args.report:compute(args.exe,args.src,args.workers)
    report(args.src,args.out)
