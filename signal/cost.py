"""CPU timing of the final schedules. Validate all timed answers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import numpy as np
import argparse
from query import prepare,generate,FRESH,KINDS
from aggregate import save,numeric

def clock(exe,src,out):
    with TemporaryDirectory() as folder:
        f=Path(folder)/'in';g=Path(folder)/'out'
        prepare(f,generate('fresh',1200),FRESH,2,30.5)
        with f.open('rb') as a,g.open('wb') as b:
            subprocess.run([str(exe.resolve()),'2'],stdin=a,stdout=b,check=True)
        d=numeric(g)
    rows=[]
    buf=np.zeros((4,3,3,1200))
    for h,tag in enumerate(('concurrent','screen','redesign')):
        stem,col=[('overlap','concurrent_p'),('regret','lower5'),('robust','best5_lower')][h]
        with np.load(src/f'{stem}-fresh-2.npz') as a:
            target=np.maximum(0.,a[col])
        for m,menu in enumerate(KINDS):
            for r in range(3):
                mask=(d['kind']==m)&(d['trial']==r)&(d['method']==h)
                b=d['block'][mask].astype(int)
                assert np.array_equal(b,np.arange(1200)) and np.array_equal(d['id'][mask],b%21)
                assert np.max(abs(d['score'][mask]-target[b,b%21,m]))<1.e-9
                buf[m,h,r]=d['ms'][mask]
            v=np.median(buf[m,h],axis=0)
            rows.append([menu,tag,len(v),3,*np.percentile(v,[50,90,95,99,100]),int((v>40).sum())])
    save(out/'clock.csv','menu method n repetitions p50_ms p90_ms p95_ms p99_ms max_ms over40',rows)
    np.savez_compressed(out/'clock.npz',elapsed=buf)
    print('All timed decisions agree with the complete runs.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    clock(a.exe,a.src,a.out)
