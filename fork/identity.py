"""Match the fastest full-scan action exactly and count accesses."""
from pathlib import Path
import sys,subprocess
import numpy as np
from aggregate import save,numeric,Contrast,CI
from confirm import batch,encode_cases,LAYOUT,TRIALS,RATES
from arm import clock,restriction

NAMES=('full','prefix','skips','ec','count','optimal')

def check(d,grid,rate,noise,spans,fee):
    idx=np.arange(len(noise))
    assert np.array_equal(d['id'],idx%TRIALS) and np.array_equal(d['block'],idx//TRIALS)
    b=idx//TRIALS
    pitch=np.asarray(LAYOUT)[b,2]
    time=np.asarray([[clock(*e[0]),*[clock(0,y) for y in e[1]]] for e in grid])[b]
    limit=np.asarray([[restriction(y,rate) for y in e[1]] for e in grid])[b]
    due=np.asarray([e[2] for e in grid])[b]+40+60*(idx%7)-240
    for m in NAMES:
        bits,r,g,t,win=[d[k].astype(int) for k in (m+'_bits',m+'_r','g',m+'_t',m+'_win')]
        read=(bits[:,None]>>np.arange(5))&1
        assert np.array_equal(read.sum(1),r)
        lo=np.where(read,spans[:,:,2],spans[:,:,0])
        hi=np.where(read,spans[:,:,3],spans[:,:,1])
        v=50*pitch[:,None]-100*np.maximum(hi[:,:-1],-lo[:,1:])>limit+rate*(40+5*fee)
        best=np.column_stack([time[:,0],np.where(v,time[:,1:],5000)])
        assert np.array_equal(g,best.argmin(1)-1)
        assert np.array_equal(t,best.min(1)+40+fee*r)
        assert np.array_equal(t+noise<=due,win)
        assert np.all(win>=d['full_win'])
        assert np.all(d[m+'_er']>=d['optimal_er']-1e-8)
    assert (d['full_r']==5).all()
    return len(idx)

def main(root,exe):
    records,hist,noise,spans=batch(root)
    ci=Contrast(np.asarray(LAYOUT)[:,1])
    pending=[]
    for fee in (1,12):
        cases=[]
        for rate in RATES:
            grid=encode_cases(root,records,'planar',rate)
            with (root/'trial.in').open('rb') as f,(root/f'exact-{fee}-{rate}.out').open('wb') as g:
                subprocess.run([exe,str(rate),str(fee)],stdin=f,stdout=g,check=True)
            d=numeric(root/f'exact-{fee}-{rate}.out')
            check(d,grid,rate,noise,spans,fee)
            cases.append(d)
            print(fee,rate,*[round(d[m+'_er'].mean(),5) for m in NAMES],flush=True)
        for k in [0,*RATES]:
            selected=cases if not k else [cases[RATES.index(k)]]
            def z(t):return np.concatenate([c[t] for c in selected])
            b=z('block').astype(int)
            for m in NAMES:
                key=f'{fee}-{k}-{m}'
                saving=z(m+'_er')-z('optimal_er')
                actual=z(m+'_r')-z('optimal_r')
                ci.add(key,b,np.ones(len(b)),saving/100,actual/100)
                pending.append((key,[fee,10*k,m,len(b),z(m+'_er').mean(),int(z(m+'_r').sum()),int(z(m+'_win').sum()),
                           int((actual>0).sum()),int((actual<0).sum())]))
    result=ci.reduce(root,'identity',True)
    save(root/'identity.csv','fee speed_mm_s policy n er reads done fewer more saving low high actual actual_low actual_high loo_min loo_max',
          [row+list(result[key]) for key,row in pending])

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
