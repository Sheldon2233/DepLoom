"""Matched online follow-up lists on B, D and E. The default continuation
table is the two-read contingent policy fitted on Grid A. The precomputed
table is public and identical for all four choices, with a second fit as
a sensitivity test. No model is fitted on the test sequences.
"""
from argparse import ArgumentParser
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import io
import numpy as np
from query import generate,prepare,FRESH,N
import replicate,stream,final_panel
from summarize import ci
from aggregate import save
from stream import H,LIMITS
from clearance import histories,distances

LABELS=('prefix','pair','spatial','subset')
PAIRS=(('pair','prefix'),('subset','pair'),('subset','prefix'),('spatial','prefix'),
       ('pair','spatial'),('subset','spatial'))


def run(panel,src,exe,dest,workers,training,free=False):
    names=('two','three','four','five','eight','any','stop','local') if free else LABELS
    pairs=(('two','stop'), ('three','two'), ('four','three'), ('five','four'),
           ('eight','five'), ('any','eight'), ('any','two'), ('any','three'),
           ('any','four'), ('any','five'), ('four','local')) if free else PAIRS
    count=len(names)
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
        f=Path(tmp)/'in'
        env=[]
        for r in (1,2,4):
            prepare(f,buf,grid,r,30.5)
            lines=f.read_text('ascii').splitlines()
            env.append(' '.join(a.split()[1] for a in lines[1:802]))
        w=np.load(src/f'wallet-offset8-{training}.npy')[0,:-1]
        assert w.shape==(H,max(LIMITS)+1)
        t=io.StringIO()
        np.savetxt(t,w,fmt='%.17g')
        head='\n'.join([t.getvalue(),*lines[1:802],*env])
        def one(part):
            text=[f'{len(part)} {H} {max(LIMITS)}',head]
            for j in part:
                text.append(str(j))
                for b,r,i in ids[j]:
                    text.append(f'{grid[b][4]} {r} '+lines[802+b*N+i])
            raw=subprocess.run([str(exe.resolve())],input=('\n'.join(text)+'\n').encode('ascii'),
                               stdout=subprocess.PIPE,check=True)
            q=np.fromstring(raw.stdout,sep=' ').reshape(len(part),count,4,9+H*8)
            assert np.all(q[:,:,:,0]==part[:,None,None])
            assert np.all(q[:,:,:,1]==np.arange(count)[None,:,None])
            assert np.all(q[:,:,:,2]==np.array(LIMITS))
            print(panel,training,part[0],flush=True)
            return q
        with ThreadPoolExecutor(max_workers=workers) as pool:
            out=np.concatenate(list(pool.map(one,np.array_split(np.arange(200),20))))
    key=('menus-' if free else 'orders-')+training
    blocks=out[:,:,:,3:9]
    tapes=out[:,:,:,9:].reshape(200,count,4,H,8).astype(np.int16)
    assert np.min(tapes[...,1])>=0 and np.max(tapes[...,1])<=5
    assert np.all(tapes[...,1].sum(-1)<=np.array(LIMITS))
    assert np.all(blocks[...,1]<=np.array(LIMITS)+1.e-8)
    assert np.all(tapes[...,4]<=tapes[...,3])
    assert np.all(np.isin(tapes[...,7],[40,52,64]))
    assert np.all((tapes[...,7]==40)==(tapes[...,1]==0))
    assert np.all((tapes[...,7]==64)==((tapes[...,2]==1)&(tapes[...,1]>1)))
    assert np.all(tapes[...,5]==(tapes[...,1]>=3))
    summaries=[];stats=[];comparisons=[]
    with np.load(dest/'lists.npz') as ahead:
        for j,cap in enumerate(LIMITS):
            for k,label in enumerate(names):
                t=tapes[:,k,j]
                a=blocks[:,k,j]
                z=ahead[f'{"prefix" if label=="prefix" else "stop" if label=="stop" else "subset"}_{cap}']
                assert np.min(z-a[:,0])>-1.e-8
                summaries.append((panel,cap,label,t.shape[0]*H,*a.mean(axis=0)/H,*t[:,:,:6].sum(axis=(0,1))))
            for first,second in pairs:
                a=names.index(first); b=names.index(second)
                u=(blocks[:,a,j,0]-blocks[:,b,j,0])*100/H
                e=tapes[:,a,j,:,0]-tapes[:,b,j,:,0]
                v=e.mean(1)*100
                stats.extend([u,v])
                comparisons.append((panel,cap,first,second,u.mean(),v.mean(),(e>0).sum(),(e<0).sum()))
            if free:
                with np.load(dest/f'orders-{training}.npz') as original:
                    alt=original['blocks'][:,0,j]
                    replay=original['tapes'][:,0,j,:,0]
                for k,first in enumerate(names):
                    if first=='stop':continue
                    u=(blocks[:,k,j,0]-alt[:,0])*100/H
                    e=tapes[:,k,j,:,0]-replay
                    v=e.mean(1)*100
                    stats.extend([u,v])
                    comparisons.append((panel,cap,first,'prefix',u.mean(),v.mean(),(e>0).sum(),(e<0).sum()))
                continue
            for first in ('pair','subset'):
                k=names.index(first)
                u=(blocks[:,k,j,0]-ahead[f'prefix_{cap}'])*100/H
                stats.extend([u,np.zeros_like(u)])
                comparisons.append((panel,cap,first,'future_prefix',u.mean(),None,None,None))
    q=ci(stats,np.zeros(200,int)).reshape(-1,4)
    np.savez_compressed(dest/f'{key}.npz',blocks=blocks,tapes=tapes)
    save(dest/f'{key}.csv','panel cap policy n expected mean_reads serial need_two need_more many '
         'wins reads starts conflicts beyond large',summaries)
    save(dest/f'{key}-paired.csv','panel cap x y expected_pp observed_pp wins losses low high observed_low observed_high',
         [(*r,*z[:2],*(z[2:] if r[-1] is not None else [None,None])) for r,z in zip(comparisons,q,strict=True)])
    print(panel,'verified',training,flush=True)


def audit(panel,dest,cache,free=False):
    test=replicate if panel=='D' else final_panel
    ix=stream.indices() if panel=='B' else test.indices()
    if panel=='B':
        h=histories('fresh')
    else:
        _,h=test.histories(test.layouts())
    trips=[]
    stem='menus' if free else 'orders'
    for name in ('route','stop'):
        with np.load(dest/f'{stem}-{name}.npz') as f:
            a=f['tapes']
        t=np.broadcast_to(ix[:,None,None,:,0]*N+ix[:,None,None,:,2],a.shape[:-1])
        r=np.broadcast_to(ix[:,None,None,:,1],t.shape)
        trips.append(np.stack([a[...,6],a[...,7],t,r],axis=-1).reshape(-1,4))
    a=np.concatenate(trips)
    output=[]
    for speed in range(3):
        jobs=np.unique(a[a[:,3]==speed,:3],axis=0)
        for force in (0,200):
            q,count=distances(jobs,h,cache if not force else cache/'200',2**speed)
            assert np.min(q)>30
            output.append((panel,10*2**speed,force,len(jobs),count,q.min(),(q<=30).sum()))
    save(dest/f'{stem}-clearance.csv','panel speed_mm_s static_g n grid_checks min_mm below_reserve',output)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['B','D','E'])
    for k in ('src','exe','dest'):p.add_argument(k,type=Path)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--training',choices=['route','stop'],default='route')
    p.add_argument('--audit',type=Path)
    p.add_argument('--free',action='store_true',help='use menus.cpp with arbitrary subsets')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if a.audit:audit(a.panel,a.dest,a.audit,a.free)
    else:run(a.panel,a.src,a.exe,a.dest,a.workers,a.training,a.free)
