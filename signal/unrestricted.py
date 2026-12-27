"""Allow arbitrary first replies via the noncrossing partition algorithm."""
from allocation import verify
from query import generate, prepare, KINDS, confirm, FRESH, RATES, N, numeric
import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import numpy as np


PAIRS = {'free21':'b21','free11':'b11','free22':'b22','free12':'b12','free3':'three',
         'force21':'m21','force12':'m12','fix21':'f21','fixforce':'mf21'}


def run(panel,dest,exe,rate,limit=1200,fee=12,kinds=(0,1,2,3),compare=None,radius=30.):
    if not __debug__:
        raise ValueError("enable assertions")
    start=perf_counter()
    buf=generate(panel,limit)
    grid=(confirm.LAYOUT if panel=='original' else FRESH)[:limit]
    dest.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as tmp:
        for r in ([rate] if rate else RATES):
            src=Path(tmp)/"cases.in"
            res=Path(tmp)/"records.csv"
            ab=prepare(src,buf,grid,r,radius)
            print(panel,r,"start",round(perf_counter()-start,2),flush=True)
            with src.open("rb") as inp,res.open("wb") as out:
                subprocess.run([str(exe.resolve()),str(r),str(sum(1<<k for k in kinds)),str(fee)],
                               stdin=inp,stdout=out,check=True)
            d=numeric(res)
            verify(d,buf,grid,r,*ab,fee,kinds)
            assert len(d['block'])==limit*N*len(kinds)
            rows={}
            for key,v in d.items():
                typ=float if key.endswith(('_p','_er')) else np.int64 if key.endswith(('_first','_second')) else np.int32
                rows[key]=v.astype(typ).reshape(limit,N,len(kinds))
            for variant in ('force21','force12','fixforce','fixforce12'):
                assert np.all(rows[variant+'_bits']==3)
            if compare:
                with np.load(compare/f'bits-{panel}-{r}-{fee}.npz') as old:
                    for a,b in PAIRS.items():
                        diff=rows[a+'_p']-old[b+'_p'][:limit,:,list(kinds)]
                        assert diff.min()>=-1e-9,(a,b,diff.min())
                        if a in ('free11','free12','force12'):
                            assert diff.max()<1e-9,(a,b,diff.max())
                        print(a, 'positive',int((diff>1e-9).sum()),'max',diff.max(),flush=True)
            np.savez_compressed(dest/f'open-{panel}-{r}-{fee}.npz',**rows)
            for m,k in enumerate(kinds):
                print(panel,KINDS[k],r,fee,' '.join(f'{name}={rows[name+"_p"][:,:,m].mean():.6f}'
                    for name in ('free11','free12','free21','fix21','fix12','force12','force21','fixforce','fixforce12')),
                    round(perf_counter()-start,2),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("panel",choices=["original","fresh"])
    a.add_argument("dest",type=Path)
    a.add_argument("exe",type=Path)
    a.add_argument("--limit",type=int,default=1200)
    a.add_argument("--rate",type=int,choices=RATES)
    a.add_argument("--fee",type=int,default=12)
    a.add_argument("--radius",type=float,default=30.,choices=[30.,30.5])
    a.add_argument("--kinds",nargs='+',type=int,choices=range(4),default=list(range(4)))
    a.add_argument("--compare",type=Path)
    x=a.parse_args()
    run(x.panel,x.dest,x.exe,x.rate,x.limit,x.fee,sorted(set(x.kinds)),x.compare,x.radius)
