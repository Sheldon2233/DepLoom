"""Measure preparation of all three-port options for the ±8 mm stream."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import argparse
import numpy as np
from query import prepare,generate,FRESH
from aggregate import save,numeric


def run(exe,src,out):
    with TemporaryDirectory() as folder:
        f=Path(folder)/'in';g=Path(folder)/'out'
        prepare(f,generate('fresh',1200),FRESH,2,30.5)
        with f.open('rb') as a,g.open('wb') as b:
            subprocess.run([str(exe.resolve()),'2','2'],stdin=a,stdout=b,check=True)
        d=numeric(g)
    assert np.array_equal(d['block'],np.arange(1200).repeat(3))
    assert np.all(d['id']==d['block']%21) and np.all(d['kind']==1)
    for key,stem,ref in [('single','prefix','one'),('pair','overlap','concurrent'),
                         ('triple','triple','triple'),('route','control','route')]:
        with np.load(src/f'{stem}-fresh-2.npz') as a:
            z=a[ref+'_p'][np.arange(1200),np.arange(1200)%21,1]
            assert np.max(abs(z.repeat(3)-d[key]))<1.e-8
    raw=np.stack([d[k+'_ms'].reshape(1200,3) for k in ('first','pair','three','route')],axis=2)
    np.savez_compressed(out/'stream-clock.npz',durations=raw)
    rows=[]
    for method,use in [('fixed2',[0,1]),('choice2',[0,1,3]),('fixed3',[0,1,2]),('choice3',[0,1,2,3])]:
        t=np.median(raw[:,:,use].sum(2),axis=1)
        rows.append([method,len(t),*np.percentile(t,[50,95,99,100]),(t>2).sum(),(t>10).sum(),(t>40).sum()])
        print(method,rows[-1],flush=True)
    save(out/'stream-clock.csv','method n p50_ms p95_ms p99_ms max_ms over2 over10 over40',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('exe','src','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    run(a.exe,a.src,a.out)
