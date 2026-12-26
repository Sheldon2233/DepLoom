"""Value the return and its next observation on the same set of walks.

An observation that would not change today's release can be useful only
if it changes a subsequent decision. The policy tests this directly by
propagating *differences* between matched branches of the route planner.
"""
from functools import lru_cache
import numpy as np
from belief import N, adj, members, CLEAR, NEIGHBORS, reach, mask
from route import WALKS
from control import TOL, kernels

W=WALKS.T
END=W[-1]
DEG=np.array(list(map(len,NEIGHBORS)))
ADJ=np.zeros((N,N),bool)
for j,ks in enumerate(NEIGHBORS):ADJ[j,list(ks)]=1


@lru_cache(None)
def path_mass():
    """Mix uniform legal transitions and persistent transitions equally.

    Heading starts at zero at the oldest layer. This is a model for ranking.
    No path is removed from the clearance calculation.
    """
    out=[]
    for p in (0.,.8):
        w=np.full(len(END),1/N)
        for t in range(3):
            v=W[t]
            guess=(2*v-W[t-1]).clip(0,N-1)
            has=(t>0)&(guess!=v)&(guess==2*v-W[t-1])&ADJ[v,guess]
            w*=np.where(has,(1-p)/DEG[v]+p*(W[t+1]==guess),1/DEG[v])
        np.testing.assert_allclose(w.sum(),1.)
        out.append(w)
    return (out[0]+out[1])*.5


@lru_cache(maxsize=16384)
def supported(g):
    return np.unpackbits(np.frombuffer(g.to_bytes((N+7)//8,'little'),dtype=np.uint8),
                         bitorder='little')[:N].astype(bool)


ORDER=END.argsort(kind='stable')
CUTS=np.r_[0,np.bincount(END).cumsum()]


@lru_cache(maxsize=8192)
def indices(x):
    return np.concatenate([ORDER[CUTS[t]:CUTS[t+1]] for t in members(x)])


class Matched:
    """Compute one backup with a common predictive law for all proposals."""
    def __init__(self,dp):
        self.dp=dp
        self.cam=dp.cam
        self.feasible={}
        self.policy={}
        self.futures={}
        self.local={}
        self.limit=40+dp.tau

    def walks(self,key):
        if key in self.feasible:return self.feasible[key]
        i,a,b,x=key
        ids=indices(x)
        ids=ids[supported(a)[W[0,ids]] & supported(b)[W[1,ids]]]
        ww=path_mass()[ids]
        ww=ww/ww.sum()
        sets=[]
        for addr,branches in self.cam.options(key):
            t,_,tile,_=self.cam.live[i][addr]
            z=tile.code[W[t,ids]]
            parts=[]
            for k,c,p,y in branches:
                keep=z==k
                assert int(keep.sum())==c
                weights=np.bincount(END[ids[keep]],weights=ww[keep],minlength=N)
                assert mask(weights>0)==y
                parts.append((k,p,y,weights))
            sets.append((addr,parts))
        mass=np.bincount(END[ids],weights=ww,minlength=N)
        out=mass,sets
        self.feasible[key]=out
        return out

    def future(self,node,steps,x):
        # Row for each currently possible center, column for each observation.
        if node not in self.futures:
            nxt=self.dp.transitions[node]
            rows=list(members(x))
            cols=[self.dp.keys[d][-1] for d,r in nxt]
            pr=kernels()[steps][rows]
            ys=np.stack([supported(y) for y in cols]).astype(float)
            mat=pr@ys.T
            np.testing.assert_allclose(mat.sum(1),1.)
            self.futures[node]=(rows,np.array([d for d,r in nxt]),mat)
        return self.futures[node]

    def projected(self,n,side,w,b):
        if not n:return None
        if w<0:return None
        dp=self.dp
        go,wait=dp.cont(n,side,w,b)
        def value(ds):
            # One-step expectation over precomputed backup at possible successor states.
            a=np.array([self.dp.hold[j][0] for j in ds])
            out=wait[a].copy()
            for no,j in enumerate(ds):
                _,x,h=dp.hold[j]
                for d,h in dp.table[side,x,40]:out[no]=max(out[no],go[d])
                if b:
                    g1,w1=dp.cont(n,side,w,b-1)
                    for arm in range(dp.spans[j],dp.spans[j+1]):
                        _,_,start,length=dp.arm[arm]
                        score=0.
                        for z in range(start,start+length):
                            i,y,h=dp.post[z]
                            zbest=w1[i]
                            for d,h in dp.table[side,y,h]:
                                zbest=max(zbest,g1[d])
                            score+=dp.trial[z][2]*zbest
                        out[no]=max(out[no],score)
            return out
        return value

    def vector(self,n,side,w,b,p,x,i,h):
        # Map each terminal center to expected task completion under the
        # successor value. Solver parameters here are still *pre-action*.
        dp=self.dp
        if h and n==1:return np.ones(N)
        if not h and not w:return np.zeros(N)
        if h:
            node=dp.nodes[1,self.cam.after[side,h],x]
            n,side=n-1,1-side
        else:
            node=dp.nodes[0,self.cam.after_wait[i],p,x]
            w-=1
        b=min(n+w,b)
        sig=n,side,w,b,node
        if sig not in self.local:
            rows,ds,mat=self.future(node,8 if h else 2,x)
            v=self.projected(n,side,w,b)(ds)
            vec=np.zeros(N)
            vec[rows]=mat@v
            self.local[sig]=vec
        return self.local[sig]

    def decide(self,key,side,n,w,b,rule):
        i,a,d,x=key
        p0=adj(d)&adj(x)
        basic=(-1,{None:(40 if not x&~CLEAR[side,40] else 0,p0,x)})
        # Act immediately on a known release. Waiting after a failed query
        # is always permitted. No search is needed with a singleton center.
        if (not x&~CLEAR[side,40] and not self.dp.flex) or not b or x.bit_count()==1:
            if not self.dp.flex or x&~CLEAR[side,40] or n==1 or not b:
                return basic
        sig=rule,key,side,n,w,b
        if sig in self.policy:return self.policy[sig]
        limit=self.limit
        def best(p,y,prob,used):
            h0=limit if used else 40
            if rule=='weighted':
                if y&~CLEAR[side,h0]:return 0.,0
                return float(prob.sum()),h0
            opts=[h0,60,80] if self.dp.flex else [h0]
            # Work-conserving class. An eligible visit consumes the same
            # fixed time slot for every feasible dispatch delay.
            if y&~CLEAR[side,h0]:opts=[0]
            choice=(float('-inf'),0)
            for h in opts:
                if h and y&~CLEAR[side,h]:continue
                u=prob @ self.vector(n,side,w,b-used,p,y,i,h)
                if u>choice[0]+TOL:choice=(u,h)
            return choice
        prior,sets=self.walks(key)
        u,h=best(p0,x,prior,0)
        out=(-1,{None:(h,p0,x)})
        if sets and x&~CLEAR[side,40] and u<1-TOL:
            for addr,branches in sets:
                total=0.
                post={}
                for z,p,y,weights in branches:
                    v,h=best(p,y,weights,1)
                    post[z]=(h,p,y)
                    total+=v
                if total>u+TOL:
                    u=total
                    out=(addr,post)
        self.policy[sig]=out
        return out
