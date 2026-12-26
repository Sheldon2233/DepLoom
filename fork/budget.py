"""Remove the two-address cap and permit free skips in a priority list."""
import sys,subprocess
import numpy as np
from pathlib import Path
from aggregate import save,numeric,Contrast,CI
from confirm import batch,encode_cases,LAYOUT,TRIALS,RATES
from arm import clock,restriction

POLICIES=('prefix','sub','adaptive','static')

def check(d,grid,rate,noise,spans,hist,fee):
    i=np.arange(len(d['id']))//5
    assert np.array_equal(d['cap'],np.arange(len(i))%5+1)
    assert np.array_equal(d['id'],i%TRIALS) and np.array_equal(d['block'],i//TRIALS)
    pitch=np.asarray(LAYOUT)[i//TRIALS,2]
    timing=np.asarray([[clock(*e[0]),*[clock(0,y) for y in e[1]]] for e in grid])[i//TRIALS]
    limit=np.asarray([[restriction(y,rate) for y in e[1]] for e in grid])[i//TRIALS]
    due=np.asarray([e[2] for e in grid])[i//TRIALS]+40+60*(i%7)-240
    ymin=1e10
    traces=[]
    for m in POLICIES:
        bits,r,g,t,win=[d[m+'_'+k].astype(int) for k in ('bits','r','g','t','win')]
        read=(bits[:,None]>>np.arange(5))&1
        assert np.all((read.sum(1)==r)&(r<=d['cap']))
        u=spans[i]
        lo=np.where(read,u[:,:,2],u[:,:,0])
        hi=np.where(read,u[:,:,3],u[:,:,1])
        dispatch=40+fee*r
        v=50*pitch[:,None]-100*np.maximum(hi[:,:-1],-lo[:,1:])>limit+rate*dispatch[:,None]
        best=np.column_stack([timing[:,0],np.where(v,timing[:,1:],5000)])
        assert np.array_equal(g,best.argmin(1)-1)
        assert np.array_equal(t,best.min(1)+dispatch)
        assert np.array_equal(win,t+noise[i]<=due)
        traces.append(np.column_stack([g,dispatch,i]))
    a=np.unique(np.concatenate(traces),axis=0)
    idx=np.flatnonzero(np.any(np.diff(a[:,:2],axis=0),axis=1))+1
    from arm import path
    coords=np.asarray([[e[0][1],*e[1]] for e in grid])
    checked=0
    for tab in np.split(a,idx):
        g,start=tab[0,:2]
        for y in np.unique(coords[tab[:,2]//TRIALS,g+1]):
            side=tab[coords[tab[:,2]//TRIALS,g+1]==y,2]
            x=path(0,y)[0][:,0]
            valid=np.flatnonzero(abs(x)<32)
            clk=start+valid
            j=1+clk//(200//rate)
            alpha=clk%(200//rate)/(200//rate)
            for k in range(0,len(side),512):
                ids=side[k:k+512]
                b=np.asarray(LAYOUT)[ids//TRIALS]
                for s in range(5):
                    off=hist[ids,s]
                    pos=off[:,j]*(1-alpha)+off[:,j+1]*alpha+((s-2)*b[:,2]-b[:,4])[:,None]
                    dist=x[valid]**2+(pos-y)**2
                    ymin=min(ymin,float(np.sqrt(dist.min())))
                    checked+=dist.size
    assert ymin>30
    return rate*10,len(d['cap']),len(a),checked,ymin

def main(root,exe,fee=12):
    prefix="budget" if fee==12 else f"meter-{fee}"
    records,hist,noise,spans=batch(root)
    ds=[]
    checks=[]
    for rate in RATES:
        grid=encode_cases(root,records,'planar',rate)
        print('Orders at speed',rate*10,flush=True)
        with (root/'trial.in').open('rb') as inp,(root/f'{prefix}-{rate}.out').open('wb') as out:
            subprocess.run([exe,str(rate),str(fee)],stdin=inp,stdout=out,check=True)
        d=numeric(root/f'{prefix}-{rate}.out')
        checks.append(check(d,grid,rate,noise,spans,hist,fee))
        with np.load(root/f'job-planar-{rate}.npz') as prior:
            if fee==12:
                assert abs(d["bulk_p"].mean()-d["bulk_p"][1::5].mean())<1e-9
                for tag,old in [('prefix','fixed'),('adaptive','adaptive')]:
                    for sym in ('win','t','r','g'):
                        assert np.array_equal(d[tag+'_'+sym][1::5],prior[old+'_'+sym])
        ds.append(d)
        print('Mean completion',*(np.round(d[k+'_p'].reshape(-1,5).mean(0),5) for k in POLICIES),flush=True)
    ci=Contrast(np.asarray(LAYOUT)[:,1])
    pending=[]
    for rate in [0,*RATES]:
        group=ds if not rate else [ds[RATES.index(rate)]]
        for k in range(1,6):
            def vec(tag):return np.concatenate([z[tag][k-1::5] for z in group])
            block=vec('block').astype(int)
            for method in (*POLICIES,"bulk"):
                val=vec(method+'_p')
                win=vec(method+'_win')
                diff=vec('adaptive_win')-win
                key=f'{rate}-{k}-{method}'
                ci.add(key,block,np.ones_like(win),vec('adaptive_p')-val,diff)
                pending.append((key,[rate*10,k,method,len(win),val.mean(),vec(method+('_er' if method!='bulk' else '_r')).mean(),int(win.sum()),
                                     int(vec(method+'_r').sum()),int(sum(diff>0)),int(sum(diff<0))]))
    results=ci.reduce(root,prefix,True)
    save(root/(prefix+'.csv'),'speed_mm_s cap policy n p er done reads wins losses '+CI,
         [row+list(results[key]) for key,row in pending])
    save(root/(prefix+'-check.csv'),'speed_mm_s n trips checks min_center_mm',checks)

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve(),int(sys.argv[3]) if len(sys.argv)>3 else 12)
