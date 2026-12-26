"""Five serial addresses with no hard cap. Use the retimed arm only."""
from pathlib import Path
import subprocess,sys,csv
import numpy as np
import arm
from confirm import batch,encode_cases,LAYOUT,TRIALS,RATES
from aggregate import save,numeric,Contrast,CI

METHODS=('serial','prefix','sub','adaptive','parallel')
LIMIT=('half','one','two','fixed_cost','unlimited')

def solve(root,exe,fee,rate):
    fn=root/f'mean-{fee}-{rate}.out'
    with (root/'trial.in').open('rb') as inp,fn.open('wb') as out:
        subprocess.run([exe,str(rate),str(fee)],stdin=inp,stdout=out,check=True)
    d=numeric(fn)
    idx=np.arange(len(d['quota']))
    assert len(idx)==25200*5
    assert np.array_equal(d['quota'],idx%5) and np.array_equal(d['id'],idx//5%TRIALS)
    assert np.array_equal(d['block'],idx//(TRIALS*5))
    for m in METHODS:
        assert np.all(d[m+'_er']<=d['allowance']+1e-8)
        assert np.all(d[m+'_er']>=-1e-9)
    for k in ('prefix','adaptive','sub'):
        with (root/('budget.csv' if fee==12 else 'meter-1.csv')).open(encoding='ascii') as inp:
            tab={(int(r['speed_mm_s']),int(r['cap'])):float(r['p']) for r in csv.DictReader(inp) if r['policy']==k}
        assert abs(tab[10*rate,5]-d[k+'_p'][4::5].mean())<1e-8
        if k=='prefix':assert abs(tab[10*rate,2]-d['fixed_pair'][3::5].mean())<1e-8
    if fee==12:
        with (root/'compact.csv').open(encoding='ascii') as inp:
            item=next(z for z in csv.DictReader(inp) if z['panel']==f'planar-{rate*10}')
        assert abs(float(item['local'])-d['local_pair'][3::5].mean())<1e-8
        assert abs(float(item['er'])-d['allowance'][3::5].mean())<1e-8
    return d

def main(root,exe):
    arm.MINIMUM_MS=160
    records,*_=batch(root)
    full={}
    for rate in RATES:
        encode_cases(root,records,'planar',rate)
        for fee in (12,1):
            print('Mean',rate*10,fee,flush=True)
            full[fee,rate]=solve(root,exe,fee,rate)
    ci=Contrast(np.asarray(LAYOUT)[:,1])
    pending=[]
    blockdata={}
    for fee in (12,1):
        for rate in (0,*RATES):
            ds=[full[fee,r] for r in (RATES if not rate else [rate])]
            for k,level in enumerate(LIMIT):
                def vec(t):return np.concatenate([d[t][k::5] for d in ds])
                ids=vec('block').astype(int)
                for method in METHODS:
                    val=vec(method+'_p')
                    cost=vec(method+'_er')
                    key=f'{fee}-{10*rate}-{level}-{method}'
                    ci.add(key,ids,np.ones_like(val),vec('adaptive_p')-val,np.zeros_like(val))
                    pending.append((key,[fee,rate*10,level,method,len(ids),vec('allowance').mean(),cost.mean(),val.mean()]))
                    if rate:blockdata[key]=np.stack([np.bincount(ids,weights=x) for x in (cost,val)])
    u=ci.reduce(root,'mean',True)
    save(root/'mean.csv','fee speed_mm_s limit policy n allowance er p gain_pp low_pp high_pp',
          [row+list(u[key][:3]) for key,row in pending])
    np.savez_compressed(root/'mean-values.npz',**blockdata)

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
