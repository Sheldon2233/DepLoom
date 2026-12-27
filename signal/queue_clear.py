"""Replay the full-rank query menus with tracked tool paths and bounded sliders.

All candidates for the observed history are included, whether purchased
or not. Merge identical (path, dispatch, trial) tuples within each speed.
"""
from pathlib import Path
from argparse import ArgumentParser
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from query import N, prepare, RATES, generate, FRESH
from control import grid_truth
from aggregate import numeric, save
from clearance import distances, histories
from replicate import layouts, histories as replication


def run(panel, directory, exe, cache, dest):
    if panel=='B':
        hist=histories('fresh')
        grid=FRESH
        buf=generate('fresh',len(grid))
    else:
        grid=layouts()
        buf,hist=replication(grid)
        directory=directory/'holdout'
    result=[]
    truth=grid_truth(buf,grid)
    for r in RATES:
        b=[]
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/'in';g=Path(tmp)/'out'
            clock,_=prepare(f,buf,grid,r,30.5)
            with np.load(directory/f'recycle-fresh-{r}.npz') as data:
                d={k:data[k] for k in data}
            if 'open_y' not in d:
                with f.open('rb') as a,g.open('wb') as z:
                    subprocess.run([str(exe.resolve()),str(r),'15'],stdin=a,stdout=z,check=True)
                v=numeric(g)
                for k in d: assert np.array_equal(d[k],v[k])
                d=v
        t=np.where(d['reads']==2,64,52)
        idx=(d['block']*N+d['id']).astype(int)
        def check(y,t,task,win):
            y=y.astype(int)
            a=truth.reshape(-1,truth.shape[-1])[task]
            assert np.array_equal((clock[y+343]+t+a[:,1]<=a[:,0]),win)
            b.append(np.stack([y,t,task],axis=-1))
        for field,output in [('y','win'),('held_y','held_win'),('open_y','open_win')]:
            check(d[field],t,idx,d[output])
        with np.load(directory/f'bytes-fresh-{r}.npz') as data:
            for j in range(6):
                y=data[f'raw{j}_y'].ravel()
                check(y,np.full(len(y),52 if j else 40),np.arange(len(y))//4,data[f'raw{j}_win'].ravel())
        tasks=np.unique(np.concatenate(b).astype(np.int32),axis=0)
        for g in (0,200):
            dmin,count=distances(tasks,hist,cache if not g else cache/'200',r)
            assert np.isfinite(dmin).all() and (dmin>30).all()
            result.append((panel,10*r,g,len(dmin),count,dmin.min(),(dmin<=30).sum()))
            print(panel,r,g,len(dmin),dmin.min(),flush=True)
    save(dest/f'wallet-clearance-{panel}.csv','panel speed_mm_s static_g n grid_checks min_mm below_reserve',result)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['B','D'])
    for name in ('src','exe','cache','dest'):p.add_argument(name,type=Path)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    run(a.panel,a.src,a.exe,a.cache,a.dest)
