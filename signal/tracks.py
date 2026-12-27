"""Allocate three reply bits over a fixed pair of TUD-L tiles.

A window covers 24 columns across a tile boundary. Its center may move
by at most r integer pixels. Each tile certifies every pixel on its side.
All stored outputs are grouped success counts. No image data exported.
"""
import argparse
from pathlib import Path
from functools import lru_cache
from itertools import product
from zipfile import ZipFile
from io import BytesIO
import json
import sys
import numpy as np
from PIL import Image
from recorded import LEVELS, ORIGINS, ROWS, HALF
from aggregate import save, weights

RADII=(0,2,4,8)
SCORES=('available','eligible','center','mid','ends','one','three','nested',
        'flat_one','flat_three','uniform','wins','losses','over_ends','under_ends')
CONTRASTS=(('three','one'),('three','ends'),('nested','one'),('ends','mid'),
           ('three','uniform'),('flat_three','flat_one'),('available','three'))


def reach(t):
    """Number of columns before the first failure in each row of Booleans."""
    return np.cumprod(t,axis=-1).sum(axis=-1,dtype=np.int16)


def endpoints(depth):
    # Support common to all radii, outward coordinates 0..19.
    tile=depth.reshape(20,5,48)
    plane=np.stack([tile[:,:4,-20:][:,:,::-1],tile[:,1:,:20]],axis=2)
    dense=plane.min(axis=0)
    sparse=np.full_like(dense,65535)
    for i,phase in enumerate((2,1)):
        sparse[:,i,phase::4]=plane[2::5,:,i,phase::4].min(axis=0)
    out=[]
    for z in (dense,sparse):
        u=reach(z[None,...]>np.array(LEVELS)[:,None,None,None])
        out.append(np.stack([HALF-u[:,:,0],u[:,:,1]-HALF],axis=-1))
    a,b=out
    assert np.all(a[:,:,0]>=b[:,:,0]) and np.all(a[:,:,1]<=b[:,:,1])
    return np.stack(out,axis=-2)


def read(archive,repeat=False):
    entries=[];meta=[]
    with ZipFile(archive) as z:
        for scene in (1,2,3):
            root=f'test/{scene:06d}/'
            info=json.loads(z.read(root+'scene_camera.json'))
            for light in range(1,9):
                ids=sorted(int(k) for k,h in info.items() if h['light']==light)
                for split in (1,2,3):
                    mid=len(ids)*((2,3,7) if repeat else (2,4,6))[split-1]//8
                    for t in ids[mid-4:mid+4]:
                        assert info[str(t)]['depth_scale']==1.
                        with Image.open(BytesIO(z.read(root+f'depth/{t:06d}.png'))) as im:
                            f=np.asarray(im)
                        assert f.shape==(480,640) and f.dtype==np.uint16
                        entries.append([endpoints(f[y-10:y+10,x:x+240]) for x,y in product(ORIGINS,ROWS)])
                        meta.append((scene,light,split,t))
    assert len(set(meta))==len(entries)==576
    return np.array(meta),np.array(entries)


def counts(x,y,lower,upper):
    """Weights of intervals clipped to the public feasible window."""
    n=upper-lower+1
    a=np.maximum(lower,x)-lower
    b=np.minimum(upper,y)-lower
    valid=b>=a
    return np.bincount(a[valid]*n+b[valid],minlength=n*n).reshape(n,n)


def score(t,cuts):
    """Training weight of intervals hit by any selected point."""
    out=0
    prev=0
    for j in cuts:
        out+=int(t[prev:j+1,j:].sum())
        prev=j+1
    return out


def select(t,k,required=None):
    """Maximum weighted interval hitting with an optional retained point.

    dp[h,j] keeps the best weight and sorted tuple using h+1 points
    ending at j. An interval containing j is new exactly when its lower
    endpoint exceeds the previous point. Ties prefer points near the
    midpoint and then the lexicographically larger sorted menu.
    """
    n=len(t)
    if not n or k<=0:return ()
    assert t.shape==(n,n) and np.min(t)>=0
    if k>=n:return tuple(range(n))
    if required is not None:assert 0<=required<n
    mass=t[:,::-1].cumsum(axis=1)[:,::-1].cumsum(axis=0).tolist()
    values=[]
    for h in range(k):
        row=[]
        for j in range(n):
            gain=mass[j][j]
            cost=-abs(2*j-n+1)
            if h==0:
                row.append((gain,cost,(j,)) if required is None or j<=required else None)
            else:
                row.append(max(((v[0]+gain-mass[i][j],v[1]+cost,v[2]+(j,))
                    for i,v in enumerate(values[:j]) if v is not None and
                    (required is None or not i<required<j)),default=None))
        values=row
    win=max(v for j,v in enumerate(values) if v and (required is None or j>=required))
    assert score(t,win[2])==win[0] and (required is None or required in win[2])
    return win[2]


def plan(left,right,r):
    """Public training records only. Return a lookup function for previews."""
    @lru_cache(None)
    def lookup(lo,hi):
        if lo>hi:return ((),)*6
        n=hi-lo+1
        prior=np.triu(np.ones((n,n),dtype=np.int64))
        table=counts(left,right,lo,hi)*(n+1)**2+4*prior
        single=select(table,1)
        tri=select(table,3)
        nested=select(table,3,single[0])
        uniform=select(prior,3)
        mid=(n-1)//2
        menus=((mid,),tuple(sorted({0,mid,n-1})),single,tri,nested,uniform)
        return tuple(tuple(lo+v for v in m) for m in menus)
    return lookup


def execute(x,y,points):
    """Send index of first supported point or a null, then confirm it."""
    for j in points:
        if j>=x:return int(j<=y)
    return 0


def evaluate(meta,entries,omit,rad):
    scene,light,split,_=meta.T
    train=(split==1)&(scene!=omit)
    test=(split>1)&((omit==0)|(scene==omit))
    assert train.sum()==(128 if omit else 192)
    groups=np.zeros((24,4,len(SCORES)),dtype=np.int64)
    for row,k,g in product(range(10),range(4),range(4)):
        view=entries[:,row,k,g]
        lookup=plan(*view[train,0].T,rad)
        fixed1,fixed3=lookup(-rad,rad)[2:4]
        for idx in np.flatnonzero(test):
            (x,y),(a,b)=view[idx].tolist()
            lo,hi=max(a,-rad),min(b,rad)
            mid,ends,one,three,nested,uniform=lookup(lo,hi)
            feasible=max(x,-rad)<=min(y,rad)
            eligible=lo<=hi
            p,q,u,v,n,r,s,t=(execute(x,y,menu) for menu in
                            (mid,ends,one,three,nested,fixed1,fixed3,uniform))
            assert max(p,q,u,v,n,r,s,t)<=feasible<=eligible and n>=u
            groups[(scene[idx]-1)*8+light[idx]-1,k]+=[
                feasible,eligible,x<=0<=y,p,q,u,v,n,r,s,t,v>u,v<u,v>q,v<q]
    return groups


def summarize(rows):
    blocks=weights(tuple(np.repeat([1,2,3],8)))
    results=[]
    for split,rad,c in rows:
        assert (c[:,:,SCORES.index('available')]<=640).all()
        for level in [0,*LEVELS]:
            part=c.sum(axis=1) if not level else c[:,LEVELS.index(level)]
            for obj in (0,1,2,3):
                if level and obj:continue
                z=part if not obj else part[8*obj-8:8*obj]
                total=z.sum(axis=0)
                n=len(z)*640*(1 if level else 4)
                for a,b in CONTRASTS:
                    i,j=SCORES.index(a),SCORES.index(b)
                    d=z[:,i]-z[:,j]
                    low,high=(None,None) if obj else np.percentile(100*(blocks@d)/n,[2.5,97.5])
                    results.append((split,rad,level,obj,n,a,b,total[i],total[j],100*d.sum()/n,low,high))
    return results


def run(archive,dest,repeat=False):
    if not __debug__:raise ValueError('enable assertions')
    dest.mkdir(parents=True,exist_ok=True)
    meta,z=read(archive,repeat)
    rows=[];source=[]
    for rad in RADII:
        for split,omit in [('temporal',(0,)),('object',(1,2,3))]:
            groups=sum(evaluate(meta,z,t,rad) for t in omit)
            rows.append((split,rad,groups))
            for k,q in product(range(24),range(4)):
                source.append((split,rad,k//8+1,k%8+1,LEVELS[q],640,*groups[k,q]))
            print(split,rad,groups.sum(axis=(0,1)),flush=True)
    save(dest/'tracks-blocks.csv','split radius object light distance_mm n '+' '.join(SCORES),source)
    save(dest/'tracks.csv','split radius distance_mm object n x y confirmed_x confirmed_y delta_pp low high',summarize(rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--repeat',action='store_true')
    x=p.parse_args()
    run(x.archive,x.dest,x.repeat)
