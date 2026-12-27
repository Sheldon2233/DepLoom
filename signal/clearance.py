"""Check forward-dynamics trajectories against moving obstacles.

The obstacle tapes affect the audit only. On each of the two panels we
merge equal (history, speed, y, dispatch) records before computing the
minimum separation on the 1 ms grid. An execution at a different time
or along a different trajectory counts as another distinct record.
"""
import argparse
from pathlib import Path
import numpy as np
from fixtures import samples, confirm, FRESH, RATES, N
from aggregate import save, numeric
from query import KINDS


POL = ('b11','b12','b21','b1r','f21','brr','m12','m21','mrr','mf21','balanced','equal')


def histories(panel):
    layouts = confirm.LAYOUT if panel=='original' else FRESH
    h = np.stack([t for r,t,ph,lay in samples(panel)])
    # Reproduce the original extension tape and use a new independent
    # stream for the second panel. Hold the same tape across all policies.
    rng = np.random.default_rng([confirm.SEED if panel=='original' else 5618491,96])
    p,s = np.array(layouts)[:,[2,4]].repeat(N,axis=0).T
    bound = p[:,None]//2-16
    later = [h[:,:,k] for k in range(h.shape[-1])]
    while len(later)<65:
        lo = np.maximum(later[-1]-2,-bound)
        hi = np.minimum(later[-1]+2,bound)
        later.append(lo+2*rng.integers(0,(hi-lo)//2+1))
    steps = np.stack(later,axis=-1)
    return steps+((np.arange(-2,3)*p[:,None]-s[:,None])[:,:,None])


def distances(trips,tracks,cache,rate):
    runs = np.flatnonzero(np.any(np.diff(trips[:,:2],axis=0),axis=1))+1
    least = np.full(len(trips),np.inf)
    checks = 0
    for ix in np.split(np.arange(len(trips)),runs):
        y,t = trips[ix[0],:2]
        x = np.load(cache/f'plant_{y}.npy')
        live = np.flatnonzero(abs(x[:,0])<=40)
        r = live+t
        j = 1+r//(200//rate)
        u = (r%(200//rate))/(200//rate)
        assert j.max()+1<tracks.shape[2]
        for a in range(0,len(ix),512):
            where = ix[a:a+512]
            for g in range(5):
                off = tracks[trips[where,2],g]
                pos = off[:,j]*(1-u)+off[:,j+1]*u
                diff = x[live,0]**2+(pos-x[live,1])**2
                least[where]=np.minimum(least[where],np.sqrt(diff.min(axis=1)))
                checks+=diff.size
    # Outside the window, x alone gives a lower bound of 40 mm.
    return np.minimum(least,40.),checks


def extended(panel,rate,src,lab,tapes):
    # Recover every additional public policy that records the dispatched path.
    plans={}
    for name,suffix in [('bits','-12'),('open','-12'),('prefix',''),
                        ('control',''),('separate',''),('overlap','')]:
        with np.load(src/f'{name}-{panel}-{rate}{suffix}.npz') as d:
            for col in d.files:
                if not col.endswith('_y'):continue
                method=col[:-2]
                if name=='bits' and method in POL and method!='mrr':continue
                y=d[col].astype(int)
                clock=40+12*((d[method+'_i']>=0).astype(int)+(d[method+'_j']>=0))
                if method in ('parallel','concurrent'):clock[:]=52
                if method=='half':clock[:]=58
                plans[method]=(y,clock,d[method+'_p'])
    for policy,left in [('paid','route'),('simple','cut'),('balanced_cut','median')]:
        a=plans[left];b=plans['fixed']
        take=a[2]>b[2]+1e-11
        plans[policy]=tuple(np.where(take,u,v) for u,v in zip(a,b))
    with np.load(src/f'regret-{panel}-{rate}.npz') as d:
        plans['skip']=(d['skip_y'].astype(int),np.full(d['skip_y'].shape,40),d['skip'])
        lower={e:d['lower'+str(e)] for e in (0,1,5,10,20)}
    def pick(name,left,right,take=None):
        a,b=plans[left],plans[right]
        if take is None:take=a[2]>b[2]+1.e-11
        plans[name]=tuple(np.where(take,u,v) for u,v in zip(a,b))
    for tag,a,b in [('joint','route','concurrent'),('choose6','route','half'),
                    ('joint_cut','cut','concurrent'),('joint_median','median','concurrent'),
                    ('fast_skip','concurrent','skip'),('joint_skip','route','fast_skip'),
                    ('raw_skip','parallel','skip'),('raw_joint','route','raw_skip'),
                    ('raw_median','median','raw_skip'),('raw_both','mrr','raw_skip')]:
        pick(tag,a,b)
    for e,lb in lower.items():pick('screen'+str(e),'route','concurrent',lb>1e-9)
    with np.load(src/f'robust-{panel}-{rate}.npz') as d:
        for e in (0,1,5,10,20):
            key=f'best{e}'
            move=d[key+'_y'].astype(int)
            valid=d[key+'_lower']>1.e-9
            # Compare the optimized tree to the same faster full-pair
            # policy on each qualified preview. Unselected trials reuse it.
            a=(move,np.full(move.shape,64),d[key+'_p'])
            plans[key]=tuple(np.where(valid,u,v) for u,v in zip(a,plans['raw_skip']))
    del plans['mrr']  # already in the base group
    for method,(y,clock,_) in plans.items():
        for k,menu in enumerate(KINDS):
            t=clock[:,:,k].ravel()
            tapes.append(np.column_stack([y[:,:,k].ravel(),t,np.arange(len(t))]))
            lab.append((method,menu))


def audit(panel,src,dest,cache,plant=None,all_plans=False):
    hist=histories(panel)
    summaries=[]
    raw={}
    for rate in RATES:
        lab=[];tapes=[]
        with np.load(src/f'bits-{panel}-{rate}-12.npz') as d:
            for method in POL:
                for k,name in enumerate(KINDS):
                    def read(s):
                        return d[method+'_'+s][:,:,k].ravel()
                    time=40+12*((read('i')>=0).astype(int)+(read('j')>=0))
                    tapes.append(np.column_stack([read('y'),time,np.arange(len(time))]))
                    lab.append((method,name))
        if all_plans:extended(panel,rate,src,lab,tapes)
        trips,index=np.unique(np.concatenate(tapes),axis=0,return_inverse=True)
        index=index.reshape(len(lab),-1)
        for g in (0,200):
            which='paths' if g==0 else 'force_200'
            table=numeric((plant or src)/f'{which}_-343_343.csv')
            settled=(table['settled']==table['duration'])
            pos=cache if not g else cache/'200'
            closest,checks=distances(trips,hist,pos,rate)
            print(panel,rate,g,len(trips),checks,closest.min(),flush=True)
            assert (closest>28).all() and settled[trips[:,0]+343].all()
            raw[f'min_{rate}_{g}']=closest
            raw[f'trip_{rate}']=trips.astype(np.int32)
            summaries.append((panel,rate*10,g,'union','distinct',len(trips),checks,
                              closest.min(),(closest<=30).sum(),(closest<=28).sum()))
            for l,(pol,kind) in enumerate(lab):
                x=closest[index[l]]
                summaries.append((panel,rate*10,g,pol,kind,len(x),None,
                                  x.min(),(x<=30).sum(),(x<=28).sum()))
    dest.mkdir(exist_ok=True,parents=True)
    stem='extended' if all_plans else 'separation'
    save(dest/f'{stem}-{panel}.csv',
         'panel speed_mm_s static_g policy paths n grid_checks min_mm below_reserve below_diameter',summaries)
    np.savez_compressed(src/f'{stem}-{panel}.npz',**raw)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel',choices=['original','fresh'])
    parser.add_argument('source',type=Path)
    parser.add_argument('dest',type=Path)
    parser.add_argument('cache',type=Path)
    parser.add_argument('--plant',type=Path)
    parser.add_argument('--all-plans',action='store_true',help='also include independent, charged and prefix policies')
    x=parser.parse_args()
    audit(x.panel,x.source,x.dest,x.cache,x.plant,x.all_plans)
