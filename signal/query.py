"""Reproduce the two-question study with the same trajectories for all policies."""
import argparse
import subprocess
from pathlib import Path
from time import perf_counter
from tempfile import TemporaryDirectory
import numpy as np
from fixtures import samples, RATES, N, FRESH, confirm, arm
from scene import encode
from aggregate import numeric


KINDS = ("center","offset8","interior","all")
METHODS = ("queued","fixed","median","threshold","joint","repeat")


def generate(panel,limit):
    encoded = []
    for r,tr,phase,layout in samples(panel):
        if r[0]>=limit:
            break
        encoded.append(encode(r).split(" ",12))
    return encoded


def charge(y,rate,radius=30.):
    if radius==30.:
        return arm.restriction(y,rate)
    if not 30.<radius<31.:
        raise ValueError("integer paths need new track-stop handling for this radius")
    x = arm.path(0,y)[0][:,0]
    u = np.where(x[:-1]*x[1:]<=0,0,np.minimum(abs(x[:-1]),abs(x[1:])))
    k = np.flatnonzero(u<=radius)
    return int(np.ceil((100*np.sqrt(radius**2-u[k]**2)+rate*(k+1)).max()))


def prepare(file,buf,grid,rate,radius=30.):
    a = np.array([arm.clock(0,y) for y in range(-343,344)])
    c = np.array([charge(y,rate,radius) for y in range(-343,344)])
    with file.open("w",newline="\n",encoding="ascii") as f:
        print(len(grid),*(t[-1] for t in grid),file=f)
        for y in range(-400,401):
            print(*((a[y+343],c[y+343]) if abs(y)<=343 else (999999,999999)),file=f)
        for b,entry in enumerate(grid):
            _,_,p,_,s = entry
            h = arm.clock(0,arm.outer(p,4,s))
            for row in buf[b*N:(b+1)*N]:
                print(*row[:6],int(row[6])+h-480,row[7],*([0]*13),row[12],file=f)
    return a,c


def verify(d,buf,grid,rate,times,charges):
    idx = np.arange(len(d['kind']))//4
    block = idx//N
    assert np.array_equal(d['block'],block)
    assert np.array_equal(d['id'],idx%N)
    assert np.array_equal(d['kind'],np.arange(len(idx))%4)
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
    for name in METHODS:
        def col(field):
            return d[name+'_'+field].astype(np.int64)
        i,j,t,y,w,q1,q2 = map(col,('i','j','t','y','win','q1','q2'))
        assert ((i>=0)|(j<0)).all()
        if name!='repeat':
            assert ((j<0)|(i!=j)).all()
        clock = 40+12*((i>=0).astype(int)+(j>=0))
        assert (t==times[y+343]+clock).all()
        assert (w==(t+log[:,0]<=due)).all()
        for h in range(5):
            # The realized history is used only to check the dispatched route.
            used = ((h==i)|(h==j)).astype(int)
            t0 = log[np.arange(len(idx)),6+4*h+2*used]
            t1 = log[np.arange(len(idx)),7+4*h+2*used]
            off = y-((h-2)*p-u)
            margin = 100*np.where(off>=0,off-t1,-off+t0)
            mechanical = np.abs(off)>(p//2-16+30)
            assert np.all((margin>charges[y+343]+rate*clock)|mechanical)
    # No raw-layer scheduling advantages from changing the clock.
    for name in ['queued','fixed','threshold','joint','repeat','rawfix','raw','firstbit','lastbit']:
        scores=d[name+'_p'].reshape(-1,4)
        assert np.min(np.diff(scores,axis=1))>=-1e-9, name


def run(panel,dest,exe,limit=1200,save_input=None):
    if not __debug__:
        raise ValueError("enable assertions")
    start = perf_counter()
    buf = generate(panel,limit)
    grid = (confirm.LAYOUT if panel=="original" else FRESH)[:limit]
    assert len(buf)==len(grid)*N
    dest.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        for rate in RATES:
            src = Path(tmp)/"cases.in"
            res = Path(tmp)/"records.csv"
            ab = prepare(src,buf,grid,rate)
            if save_input:
                import shutil
                shutil.copyfile(src,save_input/f'cases-{panel}-{rate}.in')
            print(panel,rate,"start",round(perf_counter()-start,2),flush=True)
            with src.open("rb") as inp,res.open("wb") as out:
                subprocess.run([str(exe.resolve()),str(rate)],stdin=inp,stdout=out,check=True)
            d = numeric(res)
            verify(d,buf,grid,rate,*ab)
            assert len(d['block'])==limit*N*len(KINDS)
            rows={}
            for key,v in d.items():
                typ = float if key.endswith(('_p','_er')) else np.int64 if key.endswith(('_q1','_q2')) else np.int32
                rows[key]=v.astype(typ).reshape(limit,N,4)
            np.savez_compressed(dest/f'questions-{panel}-{rate}.npz',**rows)
            for m,kind in enumerate(KINDS):
                print(panel,kind,rate,' '.join(f'{name}={rows[name+"_p"][:,:,m].mean():.6f}'
                    for name in (*METHODS,'firstbit','lastbit','rawfix','raw')),round(perf_counter()-start,2),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("panel",choices=["original","fresh"])
    a.add_argument("dest",type=Path)
    a.add_argument("exe",type=Path)
    a.add_argument("--limit",type=int,default=1200)
    a.add_argument("--save-input",type=Path)
    x=a.parse_args()
    run(x.panel,x.dest,x.exe,x.limit,x.save_input)
