"""A per-preview choice between two access interfaces, with shared fallback.

Uses only expected policy values to choose. The hidden tape is accessed by
the simulator for scoring. The comparator fixes ONE interface for a panel,
but each interface can still decline to read based on the preview.
"""
import argparse
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
import subprocess
import csv
import numpy as np
from query import KINDS, generate, prepare, FRESH, confirm, RATES, N
from aggregate import save, numeric, weights, B
from summarize import load, ci, TOL
FEES=(12,24,36,48,60,72,84,96,120)


def evaluate(panel,exe,src,output):
    start=perf_counter()
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    d=load(src,panel)
    for name in ('p','win','er'):
        d['prefix_'+name]=np.stack([np.load(src/f'prefix-{panel}-{r}.npz')['prefix_'+name]
                                   for r in RATES],axis=1)
    output.mkdir(exist_ok=True,parents=True)
    screens={}
    with TemporaryDirectory() as temp:
        path=Path(temp)
        for rate in RATES:
            file=path/'input'
            prepare(file,buf,grid,rate,30.5)
            target=path/'record.csv'
            with file.open('rb') as inp,target.open('wb') as out:
                subprocess.run([str(exe.resolve()),str(rate),*map(str,FEES)],stdin=inp,stdout=out,check=True)
            a=numeric(target)
            q0=np.arange(1200*N*4*len(FEES));q=q0//len(FEES)
            assert np.array_equal(q//(4*N),a['block'])
            assert np.array_equal((q//4)%N,a['id'])
            assert np.array_equal(q%4,a['kind'])
            assert np.array_equal(np.array(FEES)[q0%len(FEES)],a['fee'])
            for f in ['bulk_p','win','buy']:
                screens.setdefault(f,[]).append(a[f].reshape(1200,N,4,len(FEES)))
            print(panel,rate,round(perf_counter()-start,2),flush=True)
    z={f:np.stack(t,axis=1) for f,t in screens.items()}
    backup={}
    with (output/f'bank-{panel}.csv').open(encoding='ascii') as f:
        for r in csv.DictReader(f):backup[r['menu'],int(r['fee_ms'])]=float(r['bulk'])
    rows=[];diffs=[]
    for k,m in enumerate(KINDS):
        for l,fee in enumerate(FEES):
            b,w,buy=[z[v][:,:,:,k,l] for v in ('bulk_p','win','buy')]
            # 84 ms is reserved for this dense sweep on some panels.
            if (m,fee) in backup:assert abs(backup[m,fee]-b.mean())<=1.e-9
            for tag in ('free21','prefix','brr'):
                a,y,er=[d[tag+'_'+u][:,:,:,k] for u in ('p','win','er')]
                choose=b>a+1.e-11
                assert not np.any(choose&(buy==0))
                score=np.where(choose,b,a);win=np.where(choose,w,y)
                pay=np.where(choose,5,er)
                chosen='bulk' if b.mean()>a.mean() else 'tiles'
                # Report BOTH differences. The confidence bound for
                # improvement over the better interface must allow the
                # comparator to switch in each bootstrap draw.
                for v in (a,b):
                    diffs.append((score-v).mean((1,2))*100)
                rows.append([panel,m,fee,tag,chosen,a.mean(),b.mean(),score.mean(),
                             y.mean(),w.mean(),win.mean(),choose.mean(),pay.mean(),
                             100*(score.mean()-max(a.mean(),b.mean()))])
    samples=np.column_stack(diffs)
    weights0=weights(tuple(np.array(grid)[:,1]))
    y=np.empty((B,len(rows)))
    for i in range(0,B,500):
        v=weights0[i:i+500].astype(float)@samples/1200
        y[i:i+500]=np.minimum(v[:,::2],v[:,1::2])
    for row,pair in zip(rows,np.percentile(y,[2.5,97.5],axis=0).T,strict=True):row.extend(pair)
    save(output/f'interface-{panel}.csv','panel menu bulk_ms tiles better_interface tile_p bank_p choice_p '
         'tile_obs bank_obs choice_obs bank_selected expected_tiles better_pp low high',rows)
    print(panel,'complete',round(perf_counter()-start,2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['original','fresh'])
    p.add_argument('exe',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    x=p.parse_args()
    evaluate(x.panel,x.exe,x.source,x.output)
