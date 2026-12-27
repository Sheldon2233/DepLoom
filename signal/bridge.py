"""Verify the three-site geometric prediction against the general solver."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,FRESH,RATES,N,KINDS
from independent import batches
from aggregate import numeric,save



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
            np.savez_compressed(src/f'bridge-{panel}-{r}.npz',**d)
            print(panel,r,int(d['eligible'].sum()),flush=True)


def report(panel,src,out):
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    g={}
    for r in RATES:
        with (np.load(src/f'bridge-{panel}-{r}.npz') as d,
              np.load(src/f'overlap-{panel}-{r}.npz') as fixed,
              np.load(src/f'triple-{panel}-{r}.npz') as three):
            ok=d['eligible']>0
            assert np.max(abs(fixed['concurrent_p']-d['fixed'])[ok])<1.e-9
            assert np.max(abs(three['triple_p']-d['three'])[ok])<1.e-9
            for key in ('eligible','serial','single','fixed','three','intersection','mass','winner'):
                g.setdefault(key,[]).append(d[key])
    u={k:np.stack(v,axis=1) for k,v in g.items()}
    for i,label in enumerate(KINDS):
        a,b,f,s,t,z,m,w=[u[x][...,i] for x in ('eligible','serial','fixed','single','three','intersection','mass','winner')]
        ok=a>0
        beat=t>b+1.e-9
        additional=np.maximum(0,t-np.maximum(b,f))
        assert not np.any(beat&(z<=s+1.e-9))
        values=dict(n=ok,advantage=t>f+1.e-9,same_cell=beat,net=additional>1.e-9,
                    extra=additional,cover=b>s+1.e-9,wide=m>.5,positive=m>0)
        assert np.all(w[beat]>.5)
        counts={k:v.sum((1,2)) for k,v in values.items()}
        rows.append((panel,label,a.size,*[v.sum() for v in counts.values()]))
        np.savez_compressed(out/f'bridge-{panel}-{label}.npz',**counts)
    save(out/f'bridge-{panel}.csv',
         'panel menu total eligible above_fixed above_serial above_both extra_sum above_single_serial mass_over_half positive_mass',rows)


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
