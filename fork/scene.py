"""Planar transfer across an ordered bank of independent moving sliders.

All lengths are mm and all times ms. An optical scanner exposes the free
sparse preview at 0 and supplies dense addressable records at -50. The
integer response IDs denote complete top-face bit patterns, not positions.
"""
import numpy as np
from pathlib import Path
from functools import lru_cache
from math import pi, ceil, sqrt

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"/"fork"
X=60
R=30
V=.04
T=200
LEAD=40
AGE=50
H=40
UP=140
STEPS=18


def stroke(mm):
    """Symmetric raised cosine, rounded up to a 2 ms time grid."""
    return 2*ceil(max(pi*abs(mm)/4,pi*sqrt(abs(mm)/.16))/2)


def track(pitch):
    return np.arange(16-pitch//2,pitch//2-15,2)


def rays(pitch, step, phase):
    return np.arange(-pitch//2,pitch//2,step)+phase+.25


def inside(pitch, step, phase):
    if step==0 or phase<0:
        return np.empty(0)
    pts=rays(pitch,step,phase)
    return pts[abs(pts)<pitch/2]


def bits(pitch, step, phase):
    y=track(pitch)
    return abs(y[:,None]-inside(pitch,step,phase))<=14


def code(bits):
    if bits.shape[1]==0:
        return np.zeros(len(bits),int)
    return np.unique(np.packbits(bits,axis=1),axis=0,return_inverse=True)[1].ravel()


@lru_cache(None)
def local(pitch,step,phase,old=2):
    y=track(pitch)
    now=code(bits(pitch,step,phase))
    hist=code(bits(pitch,old,(phase if phase>=0 else -phase-1)%old))
    a,b=np.where(abs(y[:,None]-y)<=V*AGE)
    mass=6//np.bincount(a)[a]
    out={}
    for s in np.unique(now):
        m=now[b]==s
        ids={}
        responses=[]
        for z in sorted(set(hist[a[m]])):
            k=m&(hist[a]==z)
            ids[int(z)]=len(responses)
            responses.append((int(y[b[k]].min()),int(y[b[k]].max()),int(mass[k].sum())))
        out[int(s)]=(int(y[b[m]].min()),int(y[b[m]].max()),tuple(responses),ids)
    assert sum(sum(w for l,h,w in r) for _,_,r,_ in out.values())==6*len(y)
    return now,hist,out


def paths(rng,runs,n,pitch,law=0):
    grid=track(pitch)
    a=rng.integers(len(grid),size=(runs,n))
    if law==1:
        a=(a+rng.integers(len(grid),size=a.shape))//2
    out=[a]
    vel=np.zeros_like(a)
    for _ in range(STEPS):
        lo=np.maximum(a-1,0)
        hi=np.minimum(a+1,len(grid)-1)
        b=rng.integers(lo,hi+1)
        if law:
            use=(vel!=0)&(a+vel>=lo)&(a+vel<=hi)&(rng.random(size=a.shape)<.8)
            b=np.where(use,a+vel,b)
        vel=b-a
        a=b
        out.append(a)
    return np.stack(out,axis=-1)


def cases(seed,blocks,runs,pitches=(64,72,80,88,96),steps=(16,32,48,64,96),lanes=4,
          fee=12,jitter=120,old=2,law=0,offsets=(-240,-180,-120,-60,0,60,120),
          hood=0,shift=0,position=None,disabled=None):
    for i in range(blocks):
        rng=np.random.default_rng(np.random.SeedSequence([*np.atleast_1d(seed).tolist(),i]))
        p=pitches[i%len(pitches)]
        step=steps[(i//len(pitches))%len(steps)]
        n=lanes+1
        phases=rng.integers(step or 2,size=n)
        if hood:
            k=(i//(len(pitches)*len(steps)))%(n-hood+1)
            if position is not None:
                k=position
            phases[k:k+hood]=-phases[k:k+hood]-1
        if disabled is not None:
            phases[list(disabled)]=-phases[list(disabled)]-1
        opt=[local(p,step,int(x),old) for x in phases]
        route=paths(rng,runs,n,p,law)
        shock=rng.integers(-jitter,jitter+1,size=runs)
        shifts=[stroke((j+.5-lanes/2)*p-shift) for j in range(lanes)]
        for j,path in enumerate(route):
            deadline=T+LEAD+UP*2+offsets[j%len(offsets)]
            public=[]
            hidden=[]
            for (now,hist,out),(a,b) in zip(opt,path[:,:2]):
                l,h,obs,ids=out[int(now[b])]
                public.append((l,h,obs))
                hidden.append(ids[int(hist[a])])
            row=(i,j,p,step,lanes,fee,deadline,jitter,shifts,public,int(shock[j]),hidden)
            yield row,path,phases


def encode(case):
    i,j,p,step,lanes,fee,deadline,jitter,shifts,public,shock,hidden=case
    arr=[i,j,p,step,lanes,fee,deadline,jitter,*shifts]
    for lo,hi,obs in public:
        arr.extend([lo,hi,len(obs)])
        for a,b,w in obs:
            arr.extend([a,b,w])
    return " ".join(map(str,arr+[shock]+hidden))


def generate(path,*args,**kw):
    with Path(path).open("w",encoding="ascii",newline="\n") as f:
        for case,_,_ in cases(*args,**kw):
            f.write(encode(case)+"\n")
