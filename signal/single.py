"""Exact single-query sampled outcomes for the online experiment."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,FRESH,RATES,N,KINDS
from independent import batches
from aggregate import numeric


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
            with np.load(src/f'prefix-{panel}-{r}.npz') as v:
                for k in ('one_p','now_p'):assert np.max(abs(v[k]-d[k]))<1.e-9
                assert np.array_equal(v['one_er']>0,d['one_i']>=0)
            np.savez_compressed(src/f'single-{panel}-{r}.npz',**d)
            print(panel,r,'complete',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    run('fresh',a.exe,a.source,a.workers)
