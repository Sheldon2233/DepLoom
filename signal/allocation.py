"""Paired evaluation of reply alphabets and decision-dependent quantizers."""
import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import numpy as np
from query import generate, prepare, KINDS, confirm, FRESH, RATES, N, numeric


def verify(d,buf,grid,rate,times,charges,fee,kinds):
    idx = np.arange(len(d['kind']))//len(kinds)
    block = idx//N
    assert np.array_equal(d['block'],block)
    assert np.array_equal(d['id'],idx%N)
    assert np.array_equal(d['kind'],np.asarray(kinds)[np.arange(len(idx))%len(kinds)])
    p,u = np.array(grid)[block][:,[2,4]].T
    before = []
    for line in buf:
        data = iter(map(int,line[12].split()))
        a = []
        for i in range(5):
            l,r,count = next(data),next(data),next(data)
            a.append([(l,r)]+[(next(data),next(data),next(data))[:2] for _ in range(count)])
        delta = next(data)
        z = list(data)
        before.append([delta,*z,*[q for i,v in enumerate(a) for q in (*v[0],*v[1+z[i]])]])
    log = np.asarray(before,dtype=int)[idx]
    due = np.minimum(times[343-(5*p//2+16)-u],times[343+(5*p//2+16)-u])+40+60*(idx%7)-240
    ndx = np.arange(len(idx))
    for name in [k[:-2] for k in d if k.endswith('_p')]:
        def col(field):
            return d[name+'_'+field].astype(np.int64)
        i,j,t,y,w,q1,q2 = map(col,('i','j','t','y','win','first','second'))
        assert ((i>=0)|(j<0)).all() and ((i!=j)|(i<0)).all()
        clock = 40+fee*((i>=0).astype(int)+(j>=0))
        assert (t==times[y+343]+clock).all()
        assert (w==(t+log[:,0]<=due)).all()
        assert ((i<0)|((q1 >> log[ndx,i+1])&1)).all()
        assert ((j<0)|((q2 >> log[ndx,j+1])&1)).all()
        if name.startswith('m'):
            assert (j>=0).all()
            if name in ('m12','m21','mf21'):
                assert (col('bits')==3).all()
        for h in range(5):
            used = ((h==i)|(h==j)).astype(int)
            t0 = log[ndx,6+4*h+2*used]
            t1 = log[ndx,7+4*h+2*used]
            off = y-((h-2)*p-u)
            margin = 100*np.where(off>=0,off-t1,-off+t0)
            mechanical = np.abs(off)>(p//2-16+30)
            assert np.all((margin>charges[y+343]+rate*clock)|mechanical)
        if name not in ('balanced','equal','other'):
            scores=d[name+'_p'].reshape(-1,len(kinds))
            if len(kinds)>1:
                assert np.min(np.diff(scores,axis=1))>=-1e-9, name


def run(panel,dest,exe,limit=1200,rate=None,fee=12,kinds=(0,1,2,3),compare=None,radius=30.,records=None,tag='bits'):
    if not __debug__:
        raise ValueError("enable assertions")
    start = perf_counter()
    buf = generate(panel,limit) if records is None else records
    grid = (confirm.LAYOUT if panel=="original" else FRESH)[:limit]
    assert len(buf)==len(grid)*N
    dest.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        for r in ([rate] if rate else RATES):
            src = Path(tmp)/"cases.in"
            res = Path(tmp)/"records.csv"
            ab = prepare(src,buf,grid,r,radius)
            print(panel,r,"start",round(perf_counter()-start,2),flush=True)
            with src.open("rb") as inp,res.open("wb") as out:
                subprocess.run([str(exe.resolve()),str(r),str(sum(1<<k for k in kinds)),str(fee)],
                               stdin=inp,stdout=out,check=True)
            d = numeric(res)
            verify(d,buf,grid,r,*ab,fee,kinds)
            assert len(d['block'])==limit*N*len(kinds)
            rows={}
            for key,v in d.items():
                typ = float if key.endswith(('_p','_er')) else np.int64 if key.endswith(('_first','_second')) else np.int16
                rows[key]=v.astype(typ).reshape(limit,N,len(kinds))
            if compare and fee==12:
                with np.load(compare/f'questions-{panel}-{r}.npz') as old:
                    for a,b in [('joint','b11'),('raw','brr'),('lastbit','br1'),('firstbit','b1r')]:
                        for q in ['p','er']:
                            np.testing.assert_allclose(rows[f'{b}_{q}'],old[f'{a}_{q}'][:limit,:,list(kinds)],
                                                       atol=1e-8,rtol=0,err_msg=f'{a}_{q}')
            np.savez_compressed(dest/f'{tag}-{panel}-{r}-{fee}.npz',**rows)
            for m,k in enumerate(kinds):
                print(panel,KINDS[k],r,fee,' '.join(f'{name}={rows[name+"_p"][:,:,m].mean():.6f}'
                    for name in ('b11','b12','b21','b22','f21','m12','m21','brr','b1r','br1')),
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
    run(x.panel,x.dest,x.exe,x.limit,x.rate,x.fee,sorted(set(x.kinds)),x.compare,x.radius)
