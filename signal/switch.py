"""Audit the geometric rule against the general optimum on each eligible preview."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import subprocess
import numpy as np
from query import generate, KINDS, FRESH, confirm, RATES, prepare, N
from aggregate import save, numeric


def run(panel,exe,src,out):
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    fields={}
    with TemporaryDirectory() as directory:
        f=Path(directory)/'in'
        g=Path(directory)/'out'
        for rate in RATES:
            prepare(f,buf,grid,rate,30.5)
            with f.open('rb') as a,g.open('wb') as b:
                subprocess.run([str(exe.resolve()),str(rate)],check=True,stdin=a,stdout=b)
            d=numeric(g)
            for key,x in d.items():fields.setdefault(key,[]).append(x.reshape(1200,N,4))
            ids=np.arange(1200*N*4)
            assert np.array_equal(d['id'],ids//4%N) and np.array_equal(d['block'],ids//(4*N))
            assert np.array_equal(d['kind'],ids%4)
            for name,k in (('separate','fixed'),('control','route'),('prefix','quiet')):
                with np.load(src/f'{name}-{panel}-{rate}.npz') as q:
                    data=q[k+'_p'] if k!='quiet' else q[k]
                    fields.setdefault('full_'+k,[]).append(data)
            print(panel,rate,int(d['eligible'].sum()),flush=True)
    d={k:np.stack(v,axis=1) for k,v in fields.items()}
    r=d['full_route']
    f=d['full_fixed']
    positive=r>f+1e-9
    delta=np.maximum(r-f,0.)
    good=d['eligible'].astype(bool)
    cover=d['cover'].astype(bool)
    assert np.all(~d['full_quiet'].astype(bool)|good)
    assert np.all(~(good&positive)|cover)
    assert np.all(~good|((d['single']<=d['fixed']+1e-9)&(d['single']<=d['route']+1e-9)))
    for k in ('fixed','route','paid'):
        v=np.maximum(r,f) if k=='paid' else d['full_'+k]
        assert np.max(abs(d[k]-v)[good])<1e-9,(panel,k,np.max(abs(d[k]-v)[good]))
    np.savez_compressed(src/f'switch-{panel}.npz',**d)
    rows=[]
    for m,menu in enumerate(KINDS):
        for category,mask in (('all',np.ones_like(good)),('paired',good),('covered',good&cover),
            ('uncovered',good&~cover),('other',~good),('stable',d['full_quiet'].astype(bool))):
            a=mask[...,m]
            def mean(x):return x[...,m][a].mean() if a.any() else None
            rows.append((panel,menu,category,int(a.sum()),int(positive[...,m][a].sum()),
                        100*(delta[...,m]*a).mean(),mean(f),mean(r),mean(np.maximum(r,f)),
                        mean(d['single']) if not (mask&~good).any() else None))
    out.mkdir(exist_ok=True,parents=True)
    save(out/f'switch-{panel}.csv','panel menu subset n route_better gain_contribution_pp fixed route paid single',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=('original','fresh'))
    p.add_argument('exe',type=Path)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    run(a.panel,a.exe,a.src,a.out)
