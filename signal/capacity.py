"""Optimize the admitted five-bit menus at a measured depth strip.

For each choice of the main and alternative seams, orient both so that
the pivot reports a lower bound and the outer tile reports an upper one.
The first reader chooses between the best usable point on each side.
Extra public frames and fitting rules are documented in README.md.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import argparse
import numpy as np
from tracks import read, LEVELS, RADII, counts, score
from recorded import observations
from aggregate import weights, save
from anchor import fit, play, COLUMNS as ANCHOR

COLUMNS=('available','fixed','four','nested','redirect','choose','refit','primary','cross',
         'routed','stayed','improved','lost','anchor_w','anchor_l','switch_w','switch_l')
CONTRASTS=(('refit','four'),('refit','choose'),('refit','fixed'),('refit','nested'),
           ('refit','redirect'),('choose','four'),('choose','fixed'),('choose','nested'))


def orient(pairs,lower,width,reverse=False):
    a=np.asarray(pairs)-lower
    if reverse:a=width-1-a[...,::-1]
    return np.stack((np.clip(a[...,0],0,width),np.clip(a[...,1],-1,width-1)),axis=-1)


@lru_cache(maxsize=None)
def prior(n,m):
    # x and z are the two lower bounds measured by the pivot.
    # p = Pr(main peer >= a), q = Pr(alternative peer >= b).
    a=np.arange(n)
    b=np.arange(m)
    p=(n-a)/(n+1)
    q=(m-b)/(m+1)
    mass=4/((n+1)*(m+1))
    gain=mass*((m-b[:,None])*p[None,:]+(b[:,None]+1)*np.maximum(0.,p[None,:]-q[:,None]))
    default=4*(b+1)*(m-b)/(m+1)**2
    return a,b,p,q,mass,gain,default


def joint(main,other,n,m):
    """Exact additive gains for placing a main point after the previous one.

    For a fixed alternative point b, take it when feasible unless the
    observer expects a main point to do better. Store the contribution
    of each newly served x. The other coordinate z is summed out here.
    """
    a,b,p,q,mass,gain,default=prior(n,m)
    gains=np.broadcast_to(gain[:,None,:],(m,n,n)).copy()
    baseline=default.copy()
    seen={}
    for k,(x,z) in enumerate(zip(main[:,0],other[:,0])):
        seen.setdefault((int(x),int(z)),[]).append(k)
    rows={}
    for (x,z),ids in seen.items():
        old_l=p*mass
        old_r=q*mass*(b>=z)
        new_l=old_l+(main[ids,1,None]>=a).sum(0)
        new_r=old_r+((other[ids,1,None]>=b)&(b>=z)).sum(0)
        baseline+=new_r-old_r
        if x<n:
            gains[:,x]+=np.maximum(new_l[None,:]-new_r[:,None],0)-np.maximum(old_l[None,:]-old_r[:,None],0)
        rows[x,z]=(new_l,new_r)
    # For a point j immediately following i the new mass consists
    # precisely of x in (i,j]. Baseline is counted once.
    acc=gains.cumsum(axis=1)
    i=np.arange(n); v=acc[:,i,i]
    step=v[:,None,:]-acc
    step[:,i[:,None]>=i[None,:]]=-np.inf
    parents=[]
    for _ in range(min(n,3)-1):
        options=v[:,:,None]+step
        parents.append(np.argmax(options,axis=1))
        v=options.max(axis=1)
    matrix=baseline[:,None]+v
    b0,t=np.unravel_index(np.argmax(matrix),matrix.shape)
    result=float(matrix[b0,t])
    positions=[int(t)]
    for back in reversed(parents):
        positions.append(int(back[b0,positions[-1]]))
    return result,tuple(reversed(positions)),int(b0),rows


def action(answer,u,v,n,m):
    _,points,b,seen=answer
    x,z=int(u[0]),int(v[0])
    a=next((t for t in points if t>=x),None)
    if a is None and b<z:return 0,False,-1
    if a is None:take=True
    elif b<z:take=False
    elif (x,z) in seen:
        p,q=seen[x,z]
        take=q[b]>p[a]+1.e-10
    else:
        take=(m-b)*(n+1)>(n-a)*(m+1)
    if take:return int(v[1]>=b),True,b
    return int(u[1]>=a),False,a


def train(events,preview,rad):
    reference=fit(events,preview,rad)
    if reference is None:return None
    options={}
    for j,(lo,hi) in enumerate(preview):
        l=max(-rad,int(lo));n=min(rad,int(hi))-l+1
        if n>0:options[j]=(l,n)
    f,pts=reference[1]
    l,n=options[f]
    t=counts(*events[:,f].T,l,l+n-1)*(n+1)**2+4*np.triu(np.ones((n,n),dtype=np.int64))
    best=score(t,tuple(a-l for a in pts))/(n+1)**2
    winner=None
    for j in options:
        l,n=options[j]
        for k in [j-1,j+1]:
            if k not in options:continue
            h,m=options[k]
            main=orient(events[:,j],l,n,j<k)
            other=orient(events[:,k],h,m,k<j)
            ans=joint(main,other,n,m)
            if ans[0]>best+1e-9:
                best=ans[0]
                winner=(j,k,l,h,n,m,ans)
    return reference,winner


def compare(plans,test,rad):
    if plans is None:return np.zeros(len(COLUMNS),int)
    reference,winner=plans
    d=dict(zip(ANCHOR,play(reference,test,rad)))
    if winner is None:
        v=int(d['four']);right=False
    else:
        j,k,l,h,n,m,ans=winner
        a=orient(test[j],l,n,j<k)
        b=orient(test[k],h,m,k<j)
        v,right,point=action(ans,a,b,n,m)
        if v:
            k,l,n,reverse=(k,h,m,k<j) if right else (j,l,n,j<k)
            position=l+(n-1-point if reverse else point)
            assert test[k,0]<=position<=test[k,1] and -rad<=position<=rad
    assert v<=d['available']
    return np.asarray([*(d[k] for k in COLUMNS[:6]),v,winner is not None and not right,right,
          winner is not None,winner is None,v>d['four'],v<d['four'],d['choose']>d['four'],
          d['choose']<d['four'],v>d['choose'],v<d['choose']],dtype=np.int64)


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
            trainidx=np.flatnonzero((split==1)&(scene!=obj))
            idx=np.flatnonzero((split>1)&((scene==obj)|(obj==0)))
            for row in range(10):
                by_seen={}
                for t in idx:
                    g=8*(scene[t]-1)+light[t]-1
                    dist=np.abs(sparse[trainidx,row]-sparse[t,row]).sum(axis=1)
                    near=trainidx[np.argsort(dist,kind='stable')[:16]]
                    for d,rad in product(range(4),RADII):
                        preview=all_pairs[t,row,d,:,1]
                        key=(d,rad,tuple(near),preview.tobytes())
                        if key not in by_seen:
                            by_seen[key]=train(all_pairs[near,row,d,:,0],preview,rad)
                        z[RADII.index(rad),g,d]+=compare(by_seen[key],all_pairs[t,row,d,:,0],rad)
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
    save(dest/'capacity-blocks.csv','split radius object light distance_mm n '+' '.join(COLUMNS),entries)
    save(dest/'capacity.csv','split radius distance_mm n x y confirmed_x confirmed_y delta_pp low high',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--repeat',action='store_true')
    a=p.parse_args()
    run(a.archive,a.dest,a.repeat)
