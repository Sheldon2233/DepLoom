"""Integrate a frozen policy over possible remaining budgets for each test queue."""
from argparse import ArgumentParser
from pathlib import Path
from itertools import product
from tempfile import TemporaryDirectory
import subprocess
import numpy as np
from wallet import read, subset, TYPES, COMPARE, LIMITS, KINDS, H, B
from aggregate import save
from summarize import ci


def integrate(exe, x, n, points, tab):
    h,b = np.subtract(tab.shape,1)
    count = len(x)//h
    assert len(x)==h*count and points.shape[2]==3
    with TemporaryDirectory() as tmp:
        f = Path(tmp)/'train'
        g = Path(tmp)/'values'
        with f.open('w',encoding='ascii') as z:
            print(count,h,b,file=z)
            np.savetxt(z,tab[:-1],fmt='%.17g')
            for i in np.arange(len(x)).reshape(count,h)[:,::-1].ravel():
                print(*x[i],n[i],*points[i,:n[i]].ravel(),file=z)
        with f.open('rb') as a,g.open('wb') as y:
            subprocess.run([str(exe.resolve())],stdin=a,stdout=y,check=True)
        return np.loadtxt(g).reshape(count,b+1,5)


def run(src,exe,dest,menu,order=None):
    values={}; scores=[]; results=[]; vectors=[]
    test=KINDS.index(menu)
    with np.load(dest/f'wallet-{menu}.npz') as d:
        for i,label in enumerate(TYPES):
            x,y,n,points = subset(read(src,'fresh',test,i),order)
            tab = np.load(src/f'wallet-{menu}-{label}.npy')[0]
            got = integrate(exe,x,n,points[:,:,[0,1,8] if i==1 else [0,1,2]],tab)
            if i==0: assert np.max(abs(got[:,:,0]-got[:,:,1]))<1.e-8
            if i==1: assert np.min(got[:,:,1]-got[:,:,0]) > -1.e-8
            if i==2: assert np.min(got[:,:,0]-got[:,:,1]) > -1.e-8
            for cap in LIMITS:
                full=got[:,cap]
                values[label+'_'+str(cap)] = full
                top=d[f'upper_{label}_{cap}']
                values['future_'+label+'_'+str(cap)] = top[:,None]
                assert np.all(full[:,0] <= top+1.e-8)
                if i==0:
                    assert np.max(abs(full[:,0]-d[f'parallel_{cap}'][:,0]))<1.e-8
                if i==1:
                    values[f'opened_{cap}']=full[:,1:2]
                    assert np.min(d[f'upper_route_{cap}']-full[:,1]) > -1.e-8
                if i==2:
                    values[f'matched_{cap}'] = full[:,1:2]
                    assert np.min(d[f'upper_stop_{cap}']-full[:,1]) > -1.e-8
                scores.append((menu,cap,label,*full.mean(0)[[0,1,2,3,4]]/H,top.mean()/H))
    comparisons=[(a,b) for a,b in COMPARE if 'future_opened'!=a and 'future_matched'!=b]
    for cap,(a,b) in product(LIMITS,comparisons):
        v=values[f'{a}_{cap}'][:,0]
        u=values[f'{b}_{cap}'][:,0]
        d=(v-u)*100/H
        results.append((menu,cap,a,b,d.mean()))
        vectors.append(d)
    intervals=ci(vectors,np.zeros(len(v),int))
    save(dest/f'integrated-{menu}.csv','menu cap policy expected alternate reads serial stopped future',scores)
    save(dest/f'integrated-paired-{menu}.csv','menu cap x y expected_pp low high',
         [(*r,*z) for r,z in zip(results,intervals,strict=True)])
    np.savez_compressed(dest/f'integrated-{menu}.npz',**values)
    print('integrated',menu,flush=True)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for k in ('exe','src','dest'):
        p.add_argument(k,type=Path)
    p.add_argument('--menu',choices=KINDS)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    for name in KINDS:
        if not a.menu or name==a.menu:
            run(a.src,a.exe,a.dest,name)
