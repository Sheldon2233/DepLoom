"""One movable window, four possible seams and a charged four-bit budget.

The first reply can name left, right or neither. A single instruction
chooses the second reader. A fallback request pads the null case. The
other design sends two independent two-bit replies at a fixed seam.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import argparse
import numpy as np
from tracks import read, LEVELS, RADII, counts, score, select, execute
from recorded import observations
from aggregate import weights, save

COLUMNS=('available','visible','one','three','geometric','raw','switch','chosen',
         'wins','losses','change','switch_only','switch_won','switch_lost')
CONTRASTS=(('chosen','three'),('chosen','raw'),('chosen','geometric'),
           ('three','one'),('three','geometric'),('raw','three'),('switch','three'))


@lru_cache(None)
def prior(n,m):
    """Four independent-uniform draws distributed over the two pivot limits."""
    a=np.arange(n);b=np.arange(m)
    # Left seam has lower bound at the outside tile, upper at pivot.
    # Right seam has the opposite endpoint assignment. Include nulls.
    alpha=(a+1)/(n+1)
    beta=(m-b)/(m+1)
    u=(n-a)/(n+1)
    v=(b+1)/(m+1)
    prior_mass=4./((n+1)*(m+1))
    overlap=np.minimum(alpha[:,None],beta[None,:])
    total=4*((u*alpha)[:,None]+(v*beta)[None,:]-np.outer(u,v)*overlap)
    return a,b,prior_mass*alpha,prior_mass*beta,total


def local(x,y,n):
    # Clip to n positions, including one null on each side.
    return np.clip(x,0,n),np.clip(y,-1,n-1)


def compile_pair(left,right,n,m):
    """Optimize one crossing per neighbor. Average over pivot observations.

    Each observed pivot pair gets the 16-neighbor empirical weights plus
    its share of four uniform draws. Add the prior-only answer for every
    unseen pair analytically and correct the occupied cells below.
    """
    x,h=local(*left,n)
    z,y=local(*right,m)
    a,b,p,q,base=prior(n,m)
    total=base.copy()
    buckets={}
    for k,key in enumerate(zip(h,z)):
        buckets.setdefault(tuple(map(int,key)),[]).append(k)
    lookups={}
    for (i,j),cases in buckets.items():
        l=p*(a<=i)
        r=q*(b>=j)
        v=l+((x[cases,None]<=a)&(a<=i)).sum(0)
        w=r+((y[cases,None]>=b)&(b>=j)).sum(0)
        total+=np.maximum(v[:,None],w[None,:])-np.maximum(l[:,None],r[None,:])
        lookups[i,j]=(v,w)
    best=np.max(total)
    # In ties prefer smaller aggregate distance from the two midpoints.
    options=np.argwhere(total>=best-1.e-10)
    i,j=min(options.tolist(),key=lambda z:(abs(2*z[0]-n+1)+abs(2*z[1]-m+1),-z[0],-z[1]))
    route={k:int(w[j]>v[i]+1.e-11) for k,(v,w) in lookups.items()}
    default=int(q[j]>p[i]+1.e-11)
    return float(total[i,j]),i,j,route,default


def choose(plan,h,z):
    _,a,b,seen,default=plan
    if h<a:return 1 if z<=b else -1
    if z>b:return 0
    return seen.get((h,z),default)


def prepare(view,sample,rad):
    """Prepare all codebooks without the dense evaluation values."""
    table=[]
    best={k:(-1,None) for k in ('one','three','geometric')}
    for j,(lo,hi) in enumerate(sample):
        x=max(int(lo),-rad);y=min(int(hi),rad)
        n=y-x+1
        if n<=0:
            table.append(None)
            continue
        h=view[:,j,0]-x
        l=view[:,j,1]-x
        table.append(((h,l),x,n))
        t=counts(h,l,0,n-1)*(n+1)**2+4*np.triu(np.ones((n,n),dtype=np.int64))
        for name,points in [('one',select(t,1)),('three',select(t,3)),
                            ('geometric',tuple(sorted({0,(n-1)//2,n-1})))]:
            val=score(t,points)/(n+1)**2
            if val>best[name][0]+1.e-10:
                best[name]=val,(j,tuple(v+x for v in points))
    choice=(-1,None)
    for j in range(3):
        if table[j] is None or table[j+1] is None:continue
        left,lo,n=table[j]
        right,ro,m=table[j+1]
        plan=compile_pair(left,right,n,m)
        if plan[0]>choice[0]+1.e-10:
            choice=plan[0],(j,lo,n,ro,m,plan)
    return best,choice


def play(plans,test,rad):
    fixed,(prob,rule)=plans
    any_dense=int(any(max(-rad,x)<=min(rad,y) for x,y in test))
    def evaluate(name):
        action=fixed[name][1]
        return 0 if action is None else execute(*test[action[0]],action[1])
    one,three,geom=map(evaluate,('one','three','geometric'))
    available=fixed['three'][1]
    if available is None:return np.zeros(len(COLUMNS),dtype=np.int64)
    x,y=test[available[0]]
    raw=int(max(-rad,x)<=min(rad,y))
    if rule is None:
        swap=three
    else:
        j,l,n,r,m,plan=rule
        h=max(-1,min(n-1,int(test[j,1]-l)))
        z=max(0,min(m,int(test[j+1,0]-r)))
        label=choose(plan,h,z)
        if label==0:
            assert test[j,1]>=l+plan[1]
            swap=int(test[j,0]<=l+plan[1])
        elif label==1:
            assert test[j+1,0]<=r+plan[2]
            swap=int(test[j+1,1]>=r+plan[2])
        else:swap=0
    use=prob>fixed['three'][0]+1.e-10
    winner=swap if use else three
    assert max(one,raw,geom,swap)<=any_dense and three<=raw
    return np.array([any_dense,1,one,three,geom,raw,swap,winner,int(winner>three),
                     int(winner<three),int(use),int(rule is not None),
                     int(swap>three),int(swap<three)],dtype=np.int64)


def run(archive,dest,repeat=False):
    if not __debug__:raise ValueError('assertions required')
    dest.mkdir(exist_ok=True,parents=True)
    meta,all_pairs=read(archive,repeat)
    frames=list(observations(archive,repeat))
    assert np.array_equal(np.array([x[:4] for x,_,_ in frames]).reshape(576,10,4)[:,0],meta)
    sparse=np.array([v for _,_,v in frames],dtype=np.int32).reshape(576,10,10)
    scene,light,split,_=meta.T
    everything=[]
    for protocol,omit in (('temporal',(0,)),('object',(1,2,3))):
        z=np.zeros((len(RADII),24,4,len(COLUMNS)),dtype=np.int64)
        for obj in omit:
            train=np.flatnonzero((split==1)&(scene!=obj))
            test=np.flatnonzero((split>1)&((scene==obj)|(obj==0)))
            for row in range(10):
                by_seen={}
                for t in test:
                    g=8*(scene[t]-1)+light[t]-1
                    dist=np.abs(sparse[train,row]-sparse[t,row]).sum(axis=1)
                    near=train[np.argsort(dist,kind='stable')[:16]]
                    for d,rad in product(range(4),RADII):
                        preview=all_pairs[t,row,d,:,1]
                        key=(d,rad,tuple(near),preview.tobytes())
                        if key not in by_seen:
                            by_seen[key]=prepare(all_pairs[near,row,d,:,0],preview,rad)
                        outcome=play(by_seen[key],all_pairs[t,row,d,:,0],rad)
                        z[RADII.index(rad),g,d]+=outcome
                print(protocol,obj,row,flush=True)
        everything.append((protocol,z))
    entries=[];summary=[]
    samples=weights(tuple(np.repeat([1,2,3],8))).astype(float)
    for mode,z in everything:
        for k,rad in enumerate(RADII):
            for g,level in product(range(24),range(4)):
                entries.append((mode,rad,g//8+1,g%8+1,LEVELS[level],160,*z[k,g,level]))
            for level in [0,*LEVELS]:
                q=z[k].sum(axis=1) if level==0 else z[k,:,LEVELS.index(level)]
                n=3840 if level else 15360
                assert np.max(q)<=(160 if level else 640)
                v=q.sum(axis=0)
                if not level:print(mode,rad,v,flush=True)
                for x,y in CONTRASTS:
                    i,j=COLUMNS.index(x),COLUMNS.index(y)
                    d=q[:,i]-q[:,j]
                    lo,hi=np.percentile(100*(samples@d)/n,[2.5,97.5])
                    summary.append((mode,rad,level,n,x,y,v[i],v[j],100*d.sum()/n,lo,hi))
    save(dest/'seams-blocks.csv','split radius object light distance_mm n '+' '.join(COLUMNS),entries)
    save(dest/'seams.csv','split radius distance_mm n x y confirmed_x confirmed_y delta_pp low high',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--repeat',action='store_true')
    a=p.parse_args()
    run(a.archive,a.dest,a.repeat)
