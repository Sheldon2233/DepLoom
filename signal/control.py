"""Three charged bits. The controller can use one bit to select a reader and test.

All plans are fixed-width and require two replies. The schedule can vary with
the public preview. Raw pair controls include the case of parallel dispatch.
"""
from pathlib import Path
import argparse
from time import perf_counter
from tempfile import TemporaryDirectory
import subprocess
import numpy as np
from query import generate, KINDS, FRESH, confirm, RATES, prepare, N
from aggregate import save, numeric
from summarize import ci

DESIGNS=('route','cut','median','feedback','fixedraw','parallel')
OTHERS=('fixed','mrr','force21')
TESTS=(('route','fixed'),('route','feedback'),('route','fixedraw'),('route','parallel'),
       ('route','median'),('route','cut'),('cut','median'),('fixedraw','fixed'),
       ('force21','fixedraw'),('force21','parallel'),('mrr','fixedraw'),('mrr','parallel'),
       ('paid','fixed'),('paid','route'),('paid','fixedraw'),('paid','parallel'),
       ('force21','paid'),('paid','simple'),('simple','fixed'),('paid','balanced'))


def run(panel,exe,src):
    begin=perf_counter()
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    with TemporaryDirectory() as directory:
        f=Path(directory)/'preview'
        out=Path(directory)/'result'
        for r in RATES:
            clock,charge=prepare(f,buf,grid,r,30.5)
            print(panel,r,'start',round(perf_counter()-begin,2),flush=True)
            with f.open('rb') as stream,out.open('wb') as g:
                subprocess.run([str(exe.resolve()),str(r)],stdin=stream,stdout=g,check=True)
            data=numeric(out)
            ids=np.arange(1200*N*4)
            assert np.array_equal(data['id'],ids//4%N) and np.array_equal(data['block'],ids//(N*4))
            assert np.array_equal(data['kind'],ids%4)
            d={k:v.reshape(1200,N,4) for k,v in data.items()}
            with np.load(src/f'bits-{panel}-{r}-12.npz') as a:
                assert np.max(abs(d['route_p']-a['m11_p']))<1e-9
                assert np.max(d['fixedraw_p']-a['mrr_p'])<1e-9
            direct=grid_truth(buf,grid)
            for key in DESIGNS:
                t=52 if key=='parallel' else 64
                y=d[key+'_y'].astype(int)
                i,j=d[key+'_i'],d[key+'_j']
                assert np.all((i>=0)&(j>=0)&(i<5)&(j<5)&(i!=j))
                assert np.all((d[key+'_p']>=-1e-9)&(d[key+'_p']<=1.+1e-9))
                assert np.all(d[key+'_ms']==clock[343+y]+t)
                # Validate each chosen motion against the realized full
                # supports at the two sites and the preview elsewhere.
                x=direct
                assert np.all(d[key+'_win']==(d[key+'_ms']+x[:,:,None,1]<=x[:,:,None,0]))
                for m in range(5):
                    known=(i==m)|(j==m)
                    lo=np.where(known,x[:,:,None,6+4*m],x[:,:,None,4+4*m])
                    hi=np.where(known,x[:,:,None,7+4*m],x[:,:,None,5+4*m])
                    off=y-((m-2)*x[:,:,None,2]-x[:,:,None,3])
                    assert np.all((100*np.where(off>=0,off-hi,-off+lo)>charge[343+y]+r*t)|
                                  (np.abs(off)>x[:,:,None,2]//2-16+30.5))
            np.savez_compressed(src/f'control-{panel}-{r}.npz',**d)
            print(panel,r,'done',round(perf_counter()-begin,2),flush=True)


def grid_truth(buf,grid):
    from fixtures import arm
    result=[]
    for b,entry in enumerate(grid):
        pitch,shift=entry[2],entry[4]
        delay=arm.clock(0,arm.outer(pitch,4,shift))-480
        for row in buf[b*N:(b+1)*N]:
            z=iter(map(int,row[12].split()))
            q=[]
            for _ in range(5):
                lo,hi,n=next(z),next(z),next(z)
                q.append([(lo,hi)]+[(next(z),next(z),next(z))[:2] for _ in range(n)])
            jitter=next(z)
            a=[int(row[6])+delay,jitter,pitch,shift]
            for g in q:a.extend((*g[0],*g[1+next(z)]))
            result.append(a)
    return np.asarray(result).reshape(1200,N,-1)


def report(panel,src,out):
    out.mkdir(parents=True,exist_ok=True)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    raw={};changes=[]
    for r in RATES:
        for f,names in [(f'control-{panel}-{r}',DESIGNS),
                        (f'separate-{panel}-{r}',('fixed',)),
                        (f'bits-{panel}-{r}-12',('mrr',)),
                        (f'open-{panel}-{r}-12',('force21',))]:
            with np.load(src/(f+'.npz')) as d:
                if 'changes' in d:changes.append(d['changes'])
                for x in names:raw.setdefault(x,[]).append((d[x+'_p'],d[x+'_win']))
    v={x:np.stack(z,axis=2).astype(float) for x,z in raw.items()}
    chosen=np.stack(changes,axis=1)
    assert np.all(v['route'][0]+1e-9>=v['feedback'][0])
    assert np.all((v['route'][0]<=v['fixedraw'][0]+1e-9)|(chosen==1))
    assert np.all(v['force21'][0]+1e-9>=np.maximum(v['route'][0],v['fixed'][0]))
    for name,x in [('paid','route'),('simple','cut'),('balanced','median')]:
        # All three rules choose using the preview only. Ties prefer
        # scheduled addresses that consume no control bit.
        v[name]=np.where((v[x][0]>v['fixed'][0]+1e-11)[None],v[x],v['fixed'])
    profiles=[];lines=[];pairs=[];samples=[]
    for m,menu in enumerate(KINDS):
        saveblocks={}
        a,b,c,e=[v[x][0,...,m] for x in ('route','fixed','fixedraw','parallel')]
        profiles.append((panel,menu,a.size,int(chosen[...,m].sum()),int((a>b+1e-9).sum()),
                         int((b>a+1e-9).sum()),int((a>c+1e-9).sum()),int((a>e+1e-9).sum())))
        for x,z in v.items():
            t=z[...,m]
            lines.append((panel,menu,x,t[0].size,t[0].mean(),int(t[1].sum()),t[1].mean()))
            saveblocks[x+'_p']=t[0].sum(axis=(1,2))
            saveblocks[x+'_win']=t[1].sum(axis=(1,2)).astype(np.uint8)
        for x,y in TESTS:
            dp,dw=v[x][...,m]-v[y][...,m]
            samples.extend([100*dp.mean((1,2)),100*dw.mean((1,2))])
            pairs.append((panel,menu,x,y,dp.size,100*dp.mean(),100*dw.mean(),
                         int((dp>1e-9).sum()),int((dp< -1e-9).sum()),
                         int((dw>0).sum()),int((dw<0).sum())))
        np.savez_compressed(out/f'control-{panel}-{menu}.npz',**saveblocks)
    q=ci(samples,np.array(grid)[:,1]).reshape(-1,4)
    save(out/f'control-paired-{panel}.csv','panel menu x y n expected_pp observed_pp better worse wins losses '
         'low high observed_low observed_high',[(*row,*c) for row,c in zip(pairs,q,strict=True)])
    save(out/f'control-{panel}.csv','panel menu policy n expected wins observed',lines)
    save(out/f'choices-{panel}.csv','panel menu n switches use_control prefer_precision beat_raw beat_parallel',profiles)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=('original','fresh'))
    p.add_argument('exe',type=Path)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--report',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:run(a.panel,a.exe,a.src)
    report(a.panel,a.src,a.out)
