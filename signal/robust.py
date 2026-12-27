"""Optimize robust three-bit routing and compare with certifying the nominal tree."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,FRESH,RATES,N,KINDS
from independent import batches
from aggregate import numeric,save
from summarize import ci

EPS=(0,1,5,10,20)
def run(panel,exe,src,workers):
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    with TemporaryDirectory() as directory:
        f=Path(directory)/'preview'
        g=Path(directory)/'audit'
        for r in RATES:
            prepare(f,buf,grid,r,30.5)
            batches(exe,src,panel,r,15,f,g,workers)
            raw=numeric(g)
            ids=np.arange(1200*N*4)
            assert np.array_equal(raw['id'],ids//4%N) and np.array_equal(raw['block'],ids//(N*4))
            assert np.array_equal(raw['kind'],ids%4)
            d={k:v.reshape(1200,N,4) for k,v in raw.items()}
            with np.load(src/f'regret-{panel}-{r}.npz') as old,np.load(src/f'control-{panel}-{r}.npz') as b:
                assert np.max(abs(d['reference']-np.maximum(old['skip'],b['parallel_p'])))<1.e-9
                assert np.max(abs(d['best0_lower']-np.maximum(old['lower0'],0)))<1.e-9
                for e in EPS:
                    prefix=f'best{e}_'
                    assert np.min(d[prefix+'lower']-old['lower'+str(e)])>-1.e-9
                    assert np.all(d[prefix+'p']<=old['route']+1e-9)
                    assert np.all((d[prefix+'i']==-1)==(d[prefix+'lower']==0.))
            np.savez_compressed(src/f'robust-{panel}-{r}.npz',**d)
            print(panel,r,'checked',flush=True)


def report(panel,src,out):
    grid=confirm.LAYOUT if panel=='original' else FRESH
    groups={}
    for r in RATES:
        for file,select in (('regret',lambda k:k.startswith('lower') or k in ['skip','skip_win']),
                            ('control',lambda k:k in ['parallel_p','parallel_win','route_p','route_win']),
                            ('robust',lambda k:k.endswith(('_lower','_p','_win')) or k in ['reference','candidates','pairs'])):
            with np.load(src/f'{file}-{panel}-{r}.npz') as d:
                for k in d.files:
                    if select(k):groups.setdefault(k,[]).append(d[k])
    v={k:np.stack(a,axis=1) for k,a in groups.items()}
    out.mkdir(parents=True,exist_ok=True)
    ref=v['reference']
    sw=np.where(v['parallel_p']>v['skip']+1.e-11,v['parallel_win'],v['skip_win'])
    vals=[];summaries=[];cost=[]
    for m,menu in enumerate(KINDS):
        blocks={}
        n=ref[...,m].size
        a,b=v['candidates'][...,m],v['pairs'][...,m]
        cost.append((panel,menu,n,a.max(),b.max(),a.mean(),b.mean(),int((b>0).sum())))
        for e in EPS:
            k=f'best{e}_'
            bound=v[k+'lower'][...,m]
            before=np.maximum(v['lower'+str(e)][...,m],0.)
            take=bound>1.e-9
            pre=before>1.e-9
            assert np.min(bound-before)>-1.e-9
            assert not (pre&~take).any()
            cert=np.where(take,bound,0.)
            base=np.where(pre,before,0.)
            x=np.where(take,(v[k+'p']-ref)[...,m],0.)
            y=np.where(take,(v[k+'win']-sw)[...,m],0.)
            old=np.where(pre,(v['route_p']-ref)[...,m],0.)
            obs=np.where(pre,(v['route_win']-sw)[...,m],0.)
            assert np.min(x-cert)>-1.e-9 and np.max(x-v['best0_lower'][...,m])<1.e-9
            assert np.min(old-base)>-1.e-9
            better=cert>base+1.e-9
            diff=cert-base
            z=(cert,diff,x,x-old,y,y-obs)
            summaries.append((panel,menu,e,n,int(pre.sum()),int(take.sum()),int(better.sum()),
                              int((take&~pre).sum()),int(((v[k+'p']<v['route_p']-1e-9)[...,m]&take).sum()),
                              int((y>0).sum()),int((y<0).sum()),100*base.mean(),*(100*q.mean() for q in z)))
            for a,b in zip(('bound','increase','expected','cost','observed','net'),z,strict=True):
                vals.append(100*b.mean((1,2)))
                blocks[f'{a}{e}']=b.sum((1,2))
            for key,mask in [('routed',take),('changed',better),('new',take&~pre)]:
                blocks[key+str(e)]=mask.sum((1,2)).astype(np.uint8)
        np.savez_compressed(out/f'robust-{panel}-{menu}.npz',**blocks)
    q=ci(vals,np.array(grid)[:,1]).reshape(-1,12)
    cols='bound increase expected cost observed net'.split()
    save(out/f'robust-{panel}.csv','panel menu epsilon_pct n before routed improved new lower_nominal '
         'wins losses old_pp '+' '.join(x+'_pp' for x in cols)+' '+
         ' '.join(x+'_'+end for x in cols for end in ('low','high')),
         [(*row,*c) for row,c in zip(summaries,q,strict=True)])
    save(out/f'robust-cost-{panel}.csv','panel menu n max_branches max_pairs mean_branches mean_pairs live',cost)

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
