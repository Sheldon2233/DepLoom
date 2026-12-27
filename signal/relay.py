"""Information needed by the second reader after the first stage is fixed."""
import argparse
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
import subprocess
import numpy as np
from query import KINDS, generate, prepare, FRESH, confirm, RATES, N
from aggregate import save, numeric
from summarize import ci

KEYS=('force21','force12','fixforce','fixforce12')


def execute(panel,exe,inputs,temp,rate=None,limit=1200):
    seed=generate(panel,limit)
    grid=(confirm.LAYOUT if panel=='original' else FRESH)[:limit]
    start=perf_counter()
    for r in (RATES if not rate else [rate]):
        target=temp/f'relay-{panel}-{r}.csv'
        src=temp/f'{panel}-{r}.in'
        prepare(src,seed,grid,r,30.5)
        with src.open('rb') as f,target.open('wb') as g:
            subprocess.run([str(exe.resolve()),str(r)],stdin=f,stdout=g,check=True)
        table=numeric(target)
        idx=np.arange(limit*N*4)
        assert np.array_equal(table['block'],idx//(N*4))
        assert np.array_equal(table['id'],(idx//4)%N)
        assert np.array_equal(table['kind'],idx%4)
        arrays={k:v.reshape(limit,N,4) for k,v in table.items()}
        with np.load(inputs/f'open-{panel}-{r}-12.npz') as a:
            for tag in KEYS:
                np.testing.assert_allclose(arrays[tag+'_p'],a[tag+'_p'][:limit],atol=1.e-9,rtol=0)
                assert np.all(arrays[tag+'_width']>=1)
        np.savez_compressed(inputs/f'relay-{panel}-{r}.npz',**arrays)
        print(panel,r,round(perf_counter()-start,1),flush=True)


def report(panel,inputs,out):
    out.mkdir(exist_ok=True,parents=True)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    o={};v={}
    for stem,bundle in [('relay',o),('open',v)]:
        for r in RATES:
            with np.load(inputs/(f'{stem}-{panel}-{r}'+('-12' if stem=='open' else '')+'.npz')) as d:
                for k in d.files:
                    if any(k.startswith(key+'_') for key in KEYS):
                        bundle.setdefault(k,[]).append(d[k])
        for k,rows in bundle.items():
            bundle[k]=np.stack(rows,axis=1)
    stats=[];line=[];runs=[];paired=[];ci_inputs=[]
    for m,menu in enumerate(KINDS):
        masks={}
        for tag in KEYS:
            prefix=tag+'_'
            def get(x):return o[prefix+x][:,:,:,m]
            w,f=get('width'),get('feedback')
            a=2 if tag in ('force21','fixforce') else 1
            b=3-a
            assert w.shape==(1200,3,N) and w.max()<=1+(2**b-1)*2**a
            assert f.min()>=0 and f.max()<=a
            bins=np.bincount(w.astype(int).ravel(),minlength=8)[1:]
            use=np.bincount(f.astype(int).ravel(),minlength=3)
            stats.append((panel,menu,tag,a,b,w.size,*bins,*use,get('ew').mean(),get('ef').mean()))
            for x,p,W,h,l in [('full','p','win',a,b),('one','one','w1',0,1),
                              ('two','two','w2',0,2),('side','side','ws',1,1)]:
                val=get(p)
                win=v[prefix+W][:,:,:,m] if x=='full' else get(W)
                masks[tag+'_'+x]=(val,win)
                line.append((panel,menu,tag,x,a,h,l,a+h+l,val.size,val.mean(),int(win.sum()),win.mean()))
            for k in range(1,8):
                use=w==k
                if not use.any():continue
                for op in ('one','two','side'):
                    d=(get('p')-get(op))[use]
                    runs.append((panel,menu,tag,k,op,d.size,int((d>1e-9).sum()),int((d< -1e-9).sum()),100*d.mean()))
        blocks={}
        for base,rev in [('force21','force12'),('fixforce','fixforce12')]:
            for L,R in [(base+'_full',base+'_one'),(base+'_full',base+'_side'),
                        (base+'_full',base+'_two'),(rev+'_full',rev+'_two'),
                        (base+'_one',rev+'_two'),(base+'_side',rev+'_full'),
                        (base+'_two',rev+'_full'),(base+'_two',base+'_side')]:
                p,w=masks[L];q,u=masks[R]
                d=100*(p-q);e=100*(w-u)
                paired.append((panel,menu,L,R,d.size,d.mean(),e.mean(),int((d>1.e-7).sum()),
                               int((d< -1.e-7).sum()),int((w>u).sum()),int((w<u).sum())))
                ci_inputs.extend([d.mean((1,2)),e.mean((1,2))])
        for key,(p,w) in masks.items():
            blocks[key+'_p']=p.sum((1,2))
            blocks[key+'_win']=w.sum((1,2)).astype(np.uint8)
        np.savez_compressed(out/f'relay-{panel}-{menu}.npz',**blocks)
    cuts=ci(ci_inputs,np.array(grid)[:,1]).reshape(-1,4)
    save(out/f'relay-size-{panel}.csv','panel menu policy a b n labels1 labels2 labels3 labels4 labels5 labels6 labels7 '
         'feedback0 feedback1 feedback2 mean_last_no_feedback mean_feedback_same_reply',stats)
    save(out/f'relay-{panel}.csv','panel menu policy code first feedback second total n expected wins observed',line)
    save(out/f'relay-loss-{panel}.csv','panel menu policy labels code n worse better regret_pp',runs)
    save(out/f'relay-paired-{panel}.csv','panel menu x y n expected_pp observed_pp better worse wins losses '
         'low high observed_low observed_high',[(*r,*q) for r,q in zip(paired,cuts,strict=True)])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel',choices=['original','fresh'])
    parser.add_argument('exe',type=Path)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--rate',type=int,choices=RATES)
    parser.add_argument('--limit',type=int,default=1200)
    parser.add_argument('--report',action='store_true')
    a=parser.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:
        with TemporaryDirectory() as tmp:execute(a.panel,a.exe,a.inputs,Path(tmp),a.rate,a.limit)
    if a.report or (not a.rate and a.limit==1200):report(a.panel,a.inputs,a.out)
