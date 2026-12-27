"""A longer fixed list and a variable-address set, both with two rounds.
The sequence of all public previews is known in advance. Use no realized
tile ranks, future motions or service-time draws at any stage.
"""
from argparse import ArgumentParser
from contextlib import nullcontext
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from query import generate,prepare,FRESH,N
import replicate,stream,final_panel
from summarize import ci
from aggregate import save
from stream import H,LIMITS

LABELS=('stop','route','prefix','subset','online')
PAIRS=(('prefix','stop'),('subset','route'),('subset','prefix'),('route','prefix'),('online','prefix'))


def run(panel,exe,dest,workers):
    if panel=='B':
        grid=FRESH
        buf=generate('fresh',len(grid))
        ids=stream.indices()
    else:
        test=replicate if panel=='D' else final_panel
        grid=test.layouts()
        buf,_=test.histories(grid)
        ids=test.indices()
    with TemporaryDirectory() as tmp:
        t=Path(tmp)/'preview'
        env=[]
        for r in (1,2,4):
            prepare(t,buf,grid,r,30.5)
            lines=t.read_text('ascii').splitlines()
            env.append(' '.join(a.split()[1] for a in lines[1:802]))
        head='\n'.join([*lines[1:802],*env])
        public=[' '.join(a.split()[:-6]+['0']*6) for a in lines[802:]]
        def one(part):
            text=[f'{len(part)} {H} {max(LIMITS)}',head]
            for j in part:
                text.append(str(j))
                for b,r,i in ids[j,::-1]:
                    text.append(f'{grid[b][4]} {r} '+public[b*N+i])
            raw=subprocess.run([str(exe.resolve())],input=('\n'.join(text)+'\n').encode('ascii'),
                               stdout=subprocess.PIPE,check=True)
            q=np.fromstring(raw.stdout,sep=' ').reshape(len(part),4,3+max(LIMITS))
            assert np.all(q[:,:,0]==part[:,None]) and np.all(q[:,:,1]==np.arange(4))
            return q[:,:,2:]
        chunks=np.array_split(np.arange(200),20)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            values=np.concatenate(list(pool.map(one,chunks)))
    assert np.min(np.diff(values,axis=2))>=-1.e-8
    assert np.min(values[:,2]-values[:,0])>=-1.e-8
    assert np.min(values[:,3]-values[:,1:3].max(1))>=-1.e-8
    result=[];stats=[];cases={};levels=[]
    with (np.load(dest/'integrated-offset8.npz') if panel!='E' else nullcontext()) as q:
        for cap in LIMITS:
            col={name:values[:,j,cap] for j,name in enumerate(LABELS[:4])}
            for label in (LABELS[:2] if q is not None else ()):
                assert np.max(abs(col[label]-q[f'future_{label}_{cap}'][:,0]))<1.e-8
            if q is not None:col['online']=q[f'route_{cap}'][:,0]
            for name in col:
                cases[f'{name}_{cap}']=col[name]
                levels.append((panel,cap,name,col[name].mean()/H))
            for a,b in PAIRS:
                if a not in col:continue
                d=100*(col[a]-col[b])/H
                stats.append(d)
                result.append((panel,cap,a,b,d.mean()))
    q=ci(stats,np.zeros(200,int))
    save(dest/'lists.csv','panel cap policy expected',levels)
    save(dest/'lists-paired.csv','panel cap x y expected_pp low high',
         [(*r,*z) for r,z in zip(result,q,strict=True)])
    np.savez_compressed(dest/'lists.npz',**cases)
    print(panel,'all prefix and subset checks passed',flush=True)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['B','D','E'])
    p.add_argument('exe',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    run(a.panel,a.exe,a.dest,a.workers)
