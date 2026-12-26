"""Additional stopped crossing coordinates on the FR3 panel."""
from pathlib import Path
import sys,subprocess,shutil
import numpy as np
from aggregate import save,numeric,Contrast,CI
from confirm import batch,encode_cases,LAYOUT,TRIALS,RATES
from arm import clock,path,restriction

KINDS=['center','stops','eight','all']
NAMES=['free','single','fixed','adaptive','always_fixed','always_adapt','opening']

def build(root,records,rate):
    grid=encode_cases(root,records,'planar',rate)
    costs={i:(clock(0,i),restriction(i,rate)) for i in range(-343,344)}
    with (root/'lateral.in').open('wb') as out:
        def put(arr):out.write((' '.join(map(str,arr))+'\n').encode('ascii'))
        put([len(LAYOUT),*[z[-1] for z in LAYOUT]])
        for y in range(-400,401):put(costs.get(y,(999999,999999)))
        with (root/'trial.in').open('rb') as f:shutil.copyfileobj(f,out)
    return grid,costs

def check(root,d,rate,grid,costs,hist,noise,spans):
    # Independently recover the actual bought responses and a worst-side
    # certificate for the executed coordinate. Sample the taped motion too.
    kind=d['kind'].astype(int)
    idx=np.arange(len(kind))//4
    assert np.array_equal(d['id'],idx%TRIALS) and np.array_equal(d['block'],idx//TRIALS)
    assert np.array_equal(kind,np.arange(len(kind))%4)
    b=idx//TRIALS
    _,width,pitch,step,shift=np.asarray(LAYOUT)[b].T
    t_end=np.asarray([e[2] for e in grid])[b]+40+60*(idx%7)-240
    traces=[]
    with np.load(root/f'job-planar-{rate}.npz') as cached:
        for pol in NAMES:
            x,z,y,t,win=[d[pol+'_'+f].astype(int) for f in ('i','j','y','t','win')]
            if pol in ('fixed','adaptive','always_fixed','always_adapt'):
                for sym,a in [('i',x),('j',z),('t',t),('win',win)]:
                    assert np.array_equal(cached[pol+'_'+sym],a[kind==0]),(pol,sym,rate)
            assert np.all((x<0)|(x!=z)) and np.all((z<0)|(x>=0))
            k=(x>=0).astype(int)+(z>=0)
            dispatch=40+12*k
            c=np.array([costs[h] for h in y])
            assert np.array_equal(t,c[:,0]+dispatch)
            assert np.array_equal(t+noise[idx]<=t_end,win)
            for j in range(5):
                got=((x==j)|(z==j)).astype(int)
                offset=y+shift-(j-2)*pitch
                bound=c[:,1]+rate*dispatch
                margin=100*np.where(offset>=0,offset-spans[idx,j,1+2*got],-offset+spans[idx,j,2*got])
                stops=abs(offset)>pitch//2-16+30
                assert np.all((margin>bound)|stops),(pol,rate,j)
            traces.append(np.column_stack([y,dispatch,idx]))
    trips=np.unique(np.vstack(traces),axis=0)
    runs=np.flatnonzero(np.any(np.diff(trips[:,:2],axis=0),axis=1))+1
    closest=1e10
    checked=0
    p,s=np.asarray(LAYOUT)[:,[2,4]].T
    for a in np.split(trips,runs):
        y,dispatch=a[0,:2]
        x=path(0,y)[0][:,0]
        live=np.flatnonzero(abs(x)<=32)
        r=dispatch+live
        j=1+r//(200//rate)
        u=(r%(200//rate))/(200//rate)
        for begin in range(0,len(a),512):
            ids=a[begin:begin+512,2]
            block=ids//TRIALS
            for l in range(5):
                off=hist[ids,l]
                pos=off[:,j]*(1-u)+off[:,j+1]*u+((l-2)*p[block]-s[block])[:,None]
                dist=x[live]**2+(pos-y)**2
                closest=min(closest,float(np.sqrt(dist.min())))
                checked+=dist.size
    assert closest>30
    return rate*10,len(d['kind']),len(NAMES),len(trips),checked,closest

def main(root,exe):
    records,hist,noise,spans=batch(root)
    ds=[]
    checks=[]
    for rate in RATES:
        print('Lateral sweep',10*rate,flush=True)
        grid,cost=build(root,records,rate)
        with (root/'lateral.in').open('rb') as f,(root/'lateral.out').open('wb') as g:
            subprocess.run([exe,str(rate)],stdin=f,stdout=g,check=True)
        d=numeric(root/'lateral.out')
        checks.append(check(root,d,rate,grid,cost,hist,noise,spans))
        ds.append(d)
        np.savez_compressed(root/f'lateral-{rate}.npz',**{k:v.astype(np.int16) for k,v in d.items()
                           if k.startswith(('adaptive_','fixed_')) and not k.endswith(('_p','_er'))})
    strata=np.asarray(LAYOUT)[:,1]
    ci=Contrast(strata)
    rows=[]
    waiting=[]
    for j,key in enumerate(KINDS):
        for rate in [0,*RATES]:
            group=ds if rate==0 else [ds[RATES.index(rate)]]
            def vec(k):return np.concatenate([d[k][j::4] for d in group])
            block=vec('block').astype(int)
            for m in NAMES:
                a='always_adapt' if m.startswith('always') else 'adaptive'
                gain=vec(a+'_p')-vec(m+'_p')
                diff=vec(a+'_win')-vec(m+'_win')
                k=f'{key}-{rate}-{m}'
                ci.add(k,block,np.ones(len(block)),gain,diff)
                waiting.append((k,[key,rate*10,m,a,len(block),vec(m+'_p').mean(),int(vec(m+'_win').sum()),
                       vec(m+'_er').mean(),int(sum(diff>0)),int(sum(diff<0))]))
                if m=='fixed':print(key,rate*10,'pp',round(100*gain.mean(),4),flush=True)
    vals=ci.reduce(root,'lateral',True)
    for k,row in waiting:rows.append([*row,*vals[k]])
    save(root/'lateral.csv','model speed_mm_s policy ref n p done er ref_wins ref_losses '+CI,rows)
    save(root/'lateral-check.csv','speed_mm_s cases policies trips checks min_center_mm',checks)

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
