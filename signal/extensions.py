"""Variable-length replies, one-site three-bit access, and a full-bank control."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import subprocess
import numpy as np
from query import generate, prepare, confirm, FRESH, RATES, N, numeric, KINDS
from aggregate import save
from summarize import load, ci, TOL


def run(panel,dest,exe,limit=1200,rate=None):
    if not __debug__:raise ValueError("enable assertions")
    start=perf_counter()
    buf=generate(panel,limit)
    grid=(confirm.LAYOUT if panel=="original" else FRESH)[:limit]
    dest.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as tmp:
        for r in ([rate] if rate else RATES):
            src=Path(tmp)/"cases.in";res=Path(tmp)/"records.csv"
            t,c=prepare(src,buf,grid,r,30.5)
            print(panel,r,"start",round(perf_counter()-start,2),flush=True)
            with src.open("rb") as inp,res.open("wb") as out:
                subprocess.run([str(exe.resolve()),str(r)],stdin=inp,stdout=out,check=True)
            d=numeric(res)
            idx=np.arange(limit*N*4)
            assert np.array_equal(d['block'],idx//(4*N))
            assert np.array_equal(d['kind'],idx%4)
            assert np.array_equal(d['id'],idx//4%N)
            assert (d['prefixM_bits']==3).all()
            for m in ['prefixM','prefix']:
                i=d[m+'_i'].astype(int);j=d[m+'_j'].astype(int)
                a=d[m+'_width'];bits=d[m+'_bits']
                assert ((i<0)==(a==0)).all() and ((j<0)|(j!=i)).all()
                assert np.array_equal(bits,np.where(j<0,a,3))
                delay=40+12*((i>=0).astype(int)+(j>=0))
                assert np.array_equal(d[m+'_ms'],t[d[m+'_y'].astype(int)+343]+delay)
            rows={k:v.reshape(limit,21,4) for k,v in d.items()}
            np.savez_compressed(dest/f'prefix-{panel}-{r}.npz',**rows)
            for k,kind in enumerate(KINDS):
                print(panel,kind,r,' '.join(f'{name}={rows[name+"_p"][:,:,k].mean():.6f}'
                      for name in ('now','one','prefixM','prefix','bulk')),round(perf_counter()-start,2),flush=True)


def summarize(src,out):
    for c in ('original','fresh'):
        d=load(src,c)
        grid=np.array(confirm.LAYOUT if c=='original' else FRESH)
        a={}
        for r in RATES:
            with np.load(src/f'prefix-{c}-{r}.npz') as data:
                for k in data.files:a.setdefault(k,[]).append(data[k])
        d.update({k:np.stack(v,axis=1) for k,v in a.items()})
        for x,y in [('prefixM','bestM'),('prefix','best'),('brr','prefix'),('mrr','prefixM'),
                    ('bulk','brr'),('prefix','one'),('one','now')]:
            assert np.min(d[x+'_p']-d[y+'_p'])>=-TOL,(x,y)
        rows=[];detail=[];sub=[];inputs=[]
        qb=['now','one','free11','free12','free3','free21','best','prefix','b1r','br1','brr','bulk',
            'force12','force21','bestM','prefixM','mrr']
        for i,m in enumerate(KINDS):
            for q in qb:
                def mean(y):
                    key=q+'_'+y
                    return d[key][:,:,:,i].mean() if key in d else None
                rows.append([c,m,q,d[q+'_p'][:,:,:,i].size,*[mean(y) for y in ('p','win','er','bits')]])
            mask=d['quiet'][:,:,:,i].astype(bool)
            def diff(x,y):
                return (d[x+'_p']-d[y+'_p'])[:,:,:,i]
            for x,y in [('prefixM','force21'),('prefix','free21'),('prefixM','bestM'),('prefix','best'),
                        ('prefix','one'),('brr','prefix'),('bulk','brr')]:
                a=diff(x,y)
                detail.append([c,m,x,y,a.size,100*a.mean(),int((a>TOL).sum()),int((a< -TOL).sum())])
                inputs.append(a.mean((1,2))*100)
            if i==0:
                assert np.all(abs(diff('brr','free3')[mask])<TOL)
                assert np.all(abs(diff('mrr','force21')[mask])<TOL)
            for idx,use in [('stable',mask),('other',~mask)]:
                full=diff('brr','free3')[use]
                pair=diff('brr','b1r')[use]
                sub.append([c,m,idx,int(use.sum()),int((full>TOL).sum()),int((pair>TOL).sum()),
                            full.mean()*100,pair.mean()*100])
        for row,x in zip(detail,ci(inputs,grid[:,1]),strict=True):row.extend(x)
        save(out/f'extras-{c}.csv','panel menu policy n expected observed expected_reads observed_bits',rows)
        save(out/f'prefix-{c}.csv','panel menu x y n expected_pp better worse low high',detail)
        save(out/f'regime-{c}.csv','panel menu condition n three_loss binary_loss three_pp binary_pp',sub)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('panel',choices=['original','fresh','report'])
    a.add_argument('dest',type=Path)
    a.add_argument('exe_or_output',type=Path)
    a.add_argument('--limit',type=int,default=1200)
    a.add_argument('--rate',type=int,choices=RATES)
    x=a.parse_args()
    if x.panel=='report':summarize(x.dest,x.exe_or_output)
    else:run(x.panel,x.dest,x.exe_or_output,x.limit,x.rate)
