"""Full-history crossover against two 12 ms requests on identical layouts."""
import argparse
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
import subprocess
import numpy as np
from query import KINDS, generate, prepare, FRESH, confirm, RATES, N
from aggregate import save, numeric
from summarize import ci, TOL


def evaluate(panel,exe,src,output):
    start=perf_counter()
    buf=generate(panel,1200)
    grid=confirm.LAYOUT if panel=='original' else FRESH
    output.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as temp:
        path=Path(temp)
        bank={}
        for rate in RATES:
            prepare(path/str(rate),buf,grid,rate,30.5)
        def simulate(fees):
            fees=sorted(set(fees)-bank.keys())
            if not fees:return
            print(panel,'table',fees,round(perf_counter()-start,1),flush=True)
            a=[]
            for rate in RATES:
                target=path/'value.csv'
                with (path/str(rate)).open('rb') as i,target.open('wb') as o:
                    subprocess.run([str(exe.resolve()),str(rate),*map(str,fees)],stdin=i,stdout=o,check=True)
                d=numeric(target)
                n=len(fees);idx=np.arange(1200*4*n)
                assert np.array_equal(d['block'],idx//(4*n))
                assert np.array_equal(d['kind'],idx//n%4)
                assert np.array_equal(d['fee'],np.array(fees)[idx%n])
                score=np.stack([d['sum_p'],d['reads']],axis=-1).reshape(1200,4,n,2)/N
                if 12 in fees:
                    with np.load(src/f'prefix-{panel}-{rate}.npz') as z:
                        np.testing.assert_allclose(z['bulk_p'].mean(1),score[:,:,fees.index(12),0],atol=2.e-11,rtol=0)
                a.append(score)
            a=np.mean(a,axis=0)
            for k,f in enumerate(fees):bank[f]=a[:,:,k,:]
        compare={}
        for name,prefix,tail in [('free21','open','-12'),('prefix','prefix',''),('brr','bits','-12')]:
            compare[name]=np.mean([np.load(src/f'{prefix}-{panel}-{rate}{tail}.npz')[name+'_p'].mean(1)
                                   for rate in RATES],axis=0)
        simulate([12,24,36,48,60,72,96,120])
        # Monotonicity permits binary search over integer single-read fees.
        for _ in range(12):
            inner=[];brackets=[]
            for name,a in compare.items():
                for k,m in enumerate(KINDS):
                    delta={x:(t[:,k,0]-a[:,k]).mean() for x,t in sorted(bank.items())}
                    assert max(np.diff(list(delta.values())))<TOL
                    hi=min((x for x in delta if delta[x]<=TOL),default=None)
                    if hi is None:inner.append(2*max(delta));continue
                    lo=max((x for x in delta if delta[x]>TOL),default=None)
                    if lo is None:raise ValueError("scan down to lower delays")
                    if hi-lo>1:inner.append((hi+lo)//2)
                    brackets.append([panel,m,name,a[:,k].mean(),lo,hi,100*delta[lo],100*delta[hi]])
            if not inner:break
            simulate(inner)
        else:raise ValueError("fee search")
        table=[];inputs=[]
        for fee,z in sorted(bank.items()):
            for k,m in enumerate(KINDS):
                dp=100*(z[:,k,0]-compare['free21'][:,k])
                table.append([panel,m,fee,z[:,k,0].mean(),z[:,k,1].mean(),dp.mean()])
                inputs.append(dp)
        for row,z in zip(table,ci(inputs,np.array(grid)[:,1]),strict=True):row.extend(z)
        save(output/f'bank-{panel}.csv','panel menu fee_ms bulk expected_reads bulk_vs_free21_pp low high',table)
        save(output/f'crossing-{panel}.csv','panel menu method prob faster_ms crossover_ms '
             'bulk_lead_faster_pp bulk_lead_crossover_pp',brackets)
        print(panel,brackets[:4],round(perf_counter()-start,2),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('panel',choices=['original','fresh'])
    a.add_argument('exe',type=Path)
    a.add_argument('source',type=Path)
    a.add_argument('output',type=Path)
    args=a.parse_args()
    evaluate(args.panel,args.exe,args.source,args.output)
