"""Additional queue test E. The primary comparison is the four-command
menu versus the best single prefix order, at +/-8 mm, with 126 reads,
route prices from A, and a secondary two-bit adjacent-neighbor comparison.
Draw the deadline independently at integer millisecond resolution.
"""
from pathlib import Path
from argparse import ArgumentParser
import numpy as np
from fixtures import confirm, FRESH, N
from width import layouts as c_layouts
from replicate import layouts as d_layouts
from scene import cases, encode, track
from stream import H

SEED=39050819
ORDER=94044061


def layouts():
    used=set(confirm.LAYOUT)|set(FRESH)|set(c_layouts())|set(d_layouts())
    rng=np.random.default_rng(SEED)
    out=[]
    for i in range(1200):
        while True:
            v=(int(rng.integers(2)),i%6,2*int(rng.integers(33,52)),
               int(rng.integers(14,59)),int(rng.integers(-72,73)))
            if v not in used:
                break
        used.add(v)
        out.append(v)
    return out


def offsets():
    return np.random.default_rng([SEED,44]).integers(-240,121,(1200,N))


def histories(grid):
    buf=[];tape=[]
    off=offsets()
    for b,(scatter,w,p,s,u) in enumerate(grid):
        rng=np.random.default_rng([SEED,b,9])
        erase=rng.choice(5,w,replace=False) if scatter else np.arange(w)+rng.integers(6-w)
        for row,tr,_ in cases([SEED,b],1,N,(p,),(s,),shift=u,disabled=erase,offsets=off[b]):
            buf.append(encode((b,*row[1:])).split(' ',12))
            tape.append(track(p)[tr])
    h=np.stack(tape)
    rng=np.random.default_rng([SEED,96])
    p,s=np.array(grid)[:,[2,4]].repeat(N,axis=0).T
    b=p[:,None]//2-16
    later=[h[:,:,k] for k in range(h.shape[-1])]
    while len(later)<65:
        lo=np.maximum(later[-1]-2,-b)
        hi=np.minimum(later[-1]+2,b)
        later.append(lo+2*rng.integers(0,(hi-lo)//2+1))
    return buf,np.stack(later,axis=-1)+((np.arange(-2,3)*p[:,None]-s[:,None])[:,:,None])


def indices():
    rng=np.random.default_rng(ORDER)
    z=np.empty((200,H,3),int)
    buckets=np.arange(1200).reshape(200,6)
    for j in range(6):rng.shuffle(buckets[:,j])
    for j,a in enumerate(buckets):
        z[j,:,0]=np.repeat(a,N)
        z[j,:,1]=rng.integers(3,size=H)
        z[j,:,2]=np.tile(np.arange(N),6)
        rng.shuffle(z[j])
    assert np.unique(z[:,:,0]*N+z[:,:,2]).size==25200
    return z


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    a.dest.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(a.dest/'design.npz',layouts=np.asarray(layouts()),index=indices(),offsets=offsets())
