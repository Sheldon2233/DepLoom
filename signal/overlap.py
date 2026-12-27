"""Let fixed addresses use simultaneous three-bit reads on the same machine."""
from pathlib import Path
import argparse
import numpy as np
from tempfile import TemporaryDirectory
from query import generate, KINDS, FRESH, confirm, RATES, prepare, N
from aggregate import save, numeric
from independent import batches
from control import grid_truth
from summarize import ci

PAIRS=(('paid','half'),('paid','concurrent'),('choose6','half'),('choose12','concurrent'),
       ('route','concurrent'),('choose12','parallel'),('choose12','paid'),('choose6','paid'),
       ('choose12','choose6'),('choose12','route'),('choose6','route'))

def run(panel,exe,src,workers):
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    x=grid_truth(buf,grid)
    with TemporaryDirectory() as directory:
        f=Path(directory)/'in'
        g=Path(directory)/'out'
        for r in RATES:
            clock,charge=prepare(f,buf,grid,r,30.5)
            batches(exe,src,panel,r,15,f,g,workers)
            raw=numeric(g)
            ids=np.arange(1200*N*4)
            assert np.array_equal(raw['id'],ids//4%N) and np.array_equal(raw['block'],ids//(N*4))
            assert np.array_equal(raw['kind'],ids%4)
            d={k:v.reshape(1200,N,4) for k,v in raw.items()}
            for key,t in [('half',58),('concurrent',52)]:
                i,j=d[key+'_i'],d[key+'_j']
                y=d[key+'_y'].astype(int)
                assert np.all((i>=0)&(j>=0)&(i<5)&(j<5)&(i!=j))
                assert np.all(d[key+'_ms']==clock[343+y]+t)
                assert np.all(d[key+'_win']==(d[key+'_ms']+x[:,:,None,1]<=x[:,:,None,0]))
                for m in range(5):
                    known=(i==m)|(j==m)
                    lo=np.where(known,x[:,:,None,6+4*m],x[:,:,None,4+4*m])
                    hi=np.where(known,x[:,:,None,7+4*m],x[:,:,None,5+4*m])
                    off=y-((m-2)*x[:,:,None,2]-x[:,:,None,3])
                    assert np.all((100*np.where(off>=0,off-hi,-off+lo)>charge[343+y]+r*t)|
                                  (np.abs(off)>x[:,:,None,2]//2-16+30.5))
            np.savez_compressed(src/f'overlap-{panel}-{r}.npz',**d)
            print(panel,r,'complete',flush=True)

def report(panel,src,out):
    grid=confirm.LAYOUT if panel=='original' else FRESH
    buf={}
    for r in RATES:
        for file,methods in (('overlap',('half','concurrent')),('control',('route','parallel')),
                             ('separate',('fixed',))):
            with np.load(src/f'{file}-{panel}-{r}.npz') as d:
                for k in methods:buf.setdefault(k,[]).append((d[k+'_p'],d[k+'_win']))
    v={k:np.stack(s,axis=2).astype(float) for k,s in buf.items()}
    for early,late in (('parallel','concurrent'),('concurrent','half'),('half','fixed')):
        assert np.min(v[early][0]-v[late][0])>-1e-9
    for name,k in [('paid','fixed'),('choose6','half'),('choose12','concurrent')]:
        mask=v['route'][0]>v[k][0]+1e-11
        v[name]=np.where(mask[None],v['route'],v[k])
    values=[];paired=[];samples=[]
    out.mkdir(parents=True,exist_ok=True)
    for m,menu in enumerate(KINDS):
        blocks={}
        for name,z in v.items():
            a=z[...,m]
            values.append((panel,menu,name,a[0].size,a[0].mean(),int(a[1].sum()),a[1].mean()))
            blocks[name+'_p']=a[0].sum((1,2))
            blocks[name+'_win']=a[1].sum((1,2)).astype(np.uint8)
        for x,y in PAIRS:
            dp,dw=(v[x]-v[y])[...,m]
            paired.append((panel,menu,x,y,dp.size,dp.mean()*100,dw.mean()*100,
                int((dp>1e-9).sum()),int((dp< -1e-9).sum()),int((dw>0).sum()),int((dw<0).sum())))
            samples.extend([100*dp.mean((1,2)),100*dw.mean((1,2))])
        np.savez_compressed(out/f'overlap-{panel}-{menu}.npz',**blocks)
    q=ci(samples,np.array(grid)[:,1]).reshape(-1,4)
    save(out/f'overlap-paired-{panel}.csv','panel menu x y n expected_pp observed_pp better worse wins losses '
         'low high observed_low observed_high',[(*row,*c) for row,c in zip(paired,q,strict=True)])
    save(out/f'overlap-{panel}.csv','panel menu policy n expected wins observed',values)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=('original','fresh'))
    p.add_argument('exe',type=Path)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--report',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:run(a.panel,a.exe,a.src,a.workers)
    report(a.panel,a.src,a.out)
