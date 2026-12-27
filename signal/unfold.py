"""A paired sequence of dispatch and decoder changes at fixed bit cost."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,FRESH,RATES,N,KINDS
from independent import batches
from aggregate import numeric,save
from summarize import ci


def run(panel,exe,src,workers):
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    with TemporaryDirectory() as directory:
        f=Path(directory)/'in'
        g=Path(directory)/'out'
        for r in RATES:
            prepare(f,buf,grid,r,30.5)
            batches(exe,src,panel,r,15,f,g,workers)
            raw=numeric(g)
            ids=np.arange(1200*N*4)
            assert np.array_equal(raw['id'],ids//4%N)
            assert np.array_equal(raw['block'],ids//(N*4))
            assert np.array_equal(raw['kind'],ids%4)
            d={k:v.reshape(1200,N,4) for k,v in raw.items()}
            with np.load(src/f'control-{panel}-{r}.npz') as a:
                assert np.max(abs(a['route_p']-d['serial']))<1.e-9
                assert np.array_equal(a['changes'],d['changes'])
            print(panel,r,'complete',flush=True)
            np.savez_compressed(src/f'unfold-{panel}-{r}.npz',**d)


def report(panel,src,out):
    out.mkdir(exist_ok=True,parents=True)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    get={}
    for r in RATES:
        for stem,fields in [('unfold','serial earlier redecode all changes'),
                            ('overlap','concurrent_p'),('triple','triple_p')]:
            with np.load(src/f'{stem}-{panel}-{r}.npz') as a:
                for key in fields.split():get.setdefault(key,[]).append(a[key])
    z={k:np.stack(v,axis=1) for k,v in get.items()}
    values=[];rows=[]
    for i,name in enumerate(KINDS):
        d={k:v[...,i] for k,v in z.items()}
        f=d['concurrent_p'];s=d['serial'];t=d['triple_p']
        routed=s>f+1.e-11
        assert np.min(d['changes'][routed])==1
        old=np.maximum(f,s)
        # Subsequent increments in this chain never change the set of
        # previews on which the original policy requested serial access.
        cases={'parallel':f,'choice':old,'earlier':np.where(routed,d['earlier'],f),
               'redecode':np.where(routed,d['redecode'],f),'both':np.where(routed,d['all'],f),
               'recoded':np.where(routed,t,f),'best':np.maximum(f,t)}
        seq=list(cases)
        for j,(a,b) in enumerate(zip(seq,seq[1:])):
            diff=cases[b]-cases[a]
            assert np.min(diff)>-1.e-9
            values.append(diff.mean((1,2))*100)
            rows.append((panel,name,b,a,f.size,routed.sum(),cases[b].mean(),diff.mean()*100,
                         np.sum(diff>1.e-9)))
        np.savez_compressed(out/f'unfold-{panel}-{name}.npz',
                            **{k:v.sum((1,2)) for k,v in cases.items()})
    intervals=ci(values,np.array(grid)[:,1])
    save(out/f'unfold-{panel}.csv','panel menu x y n routed expected delta_pp improved low high',
         [(*row,*b) for row,b in zip(rows,intervals,strict=True)])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['original','fresh'])
    for k in ('exe','src','out'):p.add_argument(k,type=Path)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--report',action='store_true')
    p.add_argument('--generate-only',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:run(a.panel,a.exe,a.src,a.workers)
    if not a.generate_only:report(a.panel,a.src,a.out)
