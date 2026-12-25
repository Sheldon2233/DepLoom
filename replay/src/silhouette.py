"""Group centres by their predicted silhouette in one indexed tile.
Each centre is a geometry hypothesis. No recorded depth is an input.
"""
import numpy as np
from choose_tile import Candidate

def projected(headers,positions,radius,speed):
    y=np.asarray(positions)
    assert np.all(np.diff(y)==1)
    out=[]
    for h in headers:
        assert h.time_ms<0 and len(h.rays)>0
        x,s=np.asarray(h.rays).T
        covered=x**2+(s-y[:,None])**2<=radius**2
        # Geometrically possible patterns indexed by latent prior centre.
        patterns,ids=np.unique(np.packbits(covered,axis=1),axis=0,return_inverse=True)
        # Map each pattern to the subset of current centres that could cause it.
        labels=np.unpackbits(patterns,axis=1)[:,:len(s)]
        feasible=np.zeros((len(y),len(patterns)),dtype=bool)
        # Bounded motion in an unobstructed rail with a 1 mm grid.
        lo=int(np.floor(-h.time_ms*speed))
        for d in range(-lo,lo+1):
            old=np.arange(max(0,-d),min(len(y),len(y)-d))
            feasible[old+d,ids[old]]=True
        out.append((h,labels,feasible))
    return tuple(out)

def choose(compatible,cutoff,model,window,mode='joint'):
    """Two ablations with identical possible silhouettes.
    joint: count path/time pairs that could become feasible under a pattern.
    coverage: also count each current centre for which the pattern is possible.
    """
    assert mode in ['joint','coverage']
    idx=np.asarray(compatible,dtype=int)
    cut=cutoff[idx]
    first=np.maximum(window[0],cut.min(axis=0))
    end=window[1]+1
    if np.all(first>=np.minimum(end,cut.max(axis=0))):
        return None,()
    offers=[]
    for h,patterns,feasible in model:
        a=feasible[idx]
        used=a.any(axis=0)
        cols=patterns[used]
        a=a[:,used]
        # For each tile, the latest expiry that any possible return could permit.
        d=np.where(a[...,None],cut[:,None,:],end).min(axis=0)
        gain=np.maximum(0,np.minimum(d,end)-first)
        restored=int(gain.max(axis=0).sum())
        score=restored
        if mode=='coverage':
            # Number of feasible position, path and time triples for which a
            # pattern can change the decision. Count overlapping events once.
            score=int(np.where(a[...,None],gain,0).max(axis=1).sum())
        reasons=tuple((int(i),int(first[i]),int(first[i]+gain[j,i]-1),
                         ''.join(str(k)for k in cols[j]))for j,i in np.argwhere(gain>0))
        offers.append(Candidate(h,score,reasons))
    ranked=sorted(offers,key=lambda c:(-c.coverage,-c.header.time_ms,len(c.header.rays),c.header.tile))
    return (ranked[0]if ranked and ranked[0].coverage else None),tuple(ranked)
