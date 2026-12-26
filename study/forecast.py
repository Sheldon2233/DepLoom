"""Paired completion values for reading, dispatching and waiting.

The rollout tail uses only future decision frames. The policy replans at
the next real decision. Clearance uses all possible centers, independently
of the distribution used to predict the value of a read.
"""
from functools import lru_cache
import numpy as np
from belief import N, CLEAR, adj, reach, members, FULL, EXC, REST, BITS
from coupled import path_mass, indices, supported, END, W, DEG, ADJ
from control import TOL


@lru_cache(None)
def motion():
    """States consist of an ordered pair of adjacent centers.

    The old center records velocity. The diagonal represents a stationary disk.
    Each column is a successor slot (self or one of four neighbors).
    """
    u,v=np.where(ADJ)
    idx=np.full(ADJ.shape,-1,int)
    idx[u,v]=np.arange(len(u))
    neigh=np.zeros((N,5),int)
    for j in range(N):
        neigh[j,:DEG[j]]=np.flatnonzero(ADJ[j])
    dest=idx[v[:,None],neigh[v]]
    valid=np.arange(5)[None,:]<DEG[v,None]
    dest[~valid]=0
    straight=2*v-u
    repeat=(u!=v)&(straight>=0)&(straight<N)&ADJ[v,straight.clip(0,N-1)]
    pu=valid/DEG[v,None]
    pp=pu*np.where(repeat,.2,1.)[:,None]+.8*(
        (neigh[v]==straight[:,None])&valid&repeat[:,None])
    np.testing.assert_allclose(pp.sum(1),1.)
    return u,v,idx,dest,pu,pp


@lru_cache(None)
def priors():
    """Conditional probabilities for ranking only. Each law gets half mass."""
    out=[]
    u,v,idx,dest,pu,pp=motion()
    for law in (pu,pp):
        w=np.full(len(END),.5/N)
        for t in range(3):
            prev=idx[W[max(0,t-1)],W[t]]
            nxt=idx[W[t],W[t+1]]
            w*=np.sum(np.where(dest[prev]==nxt[:,None],law[prev],0.),axis=1)
        out.append(w)
    np.testing.assert_allclose(sum(out),path_mass())
    return np.stack(out),idx[W[2],END]


@lru_cache(maxsize=16384)
def rows_of(x):
    return np.flatnonzero(supported(x)[motion()[1]])


class Tail:
    """Evaluate the policy that uses all future free frames and no new reads."""
    def __init__(self,camera,stride):
        self.cam=camera
        self.stride=stride
        self.cache={}
        self.ones=np.ones((2,len(motion()[0])))
        self.zeros=self.ones*0
        self.path={}
        self.dest=motion()[3]
        self.law=np.stack(motion()[4:])

    def target(self,g,n,side):
        return side if not g&~CLEAR[side,40] else None

    def unroll(self,x,n,side,w,steps):
        if not n:return self.ones
        if w<0:return self.zeros
        key=x,n,side,w,steps
        if key in self.cache:return self.cache[key]
        # Transition to the next current frame. For every attainable
        # observation continue from its own conditional feasible set.
        f=reach(x,steps)
        v=self.zeros.copy()
        for _,g in self.cam.possible(f):
            take=self.target(g,n,side)
            if take is not None:
                rest=self.unroll(g,n-1,1-take,w,8)
            else:
                rest=self.unroll(g,n,side,w-self.stride,self.stride)
            ix=rows_of(g)
            v[:,ix]=rest[:,ix]
        for t in range(steps-1,-1,-1):
            src=rows_of(reach(x,t))
            v[:,src]=(self.law[:,src,:]*v[:,self.dest[src]]).sum(2)
        self.cache[key]=v
        return v

    def gain(self,x,n,side,w,wait=0):
        if wait:
            return self.unroll(x,n,side,w-wait,wait)
        return self.unroll(x,n-1,1-side,w,8)


class Forecast:
    """Memoize weights, clearance and outcomes, with exact support retention."""
    def __init__(self,cam,clock='fixed',tau=2):
        self.cam=cam
        self.keep_velocity=False
        self.h=40+tau
        self.clock=clock
        self.step=2 if clock=='fixed' else 1
        self.fail=1 if clock=='parallel' else 2
        self.tail=Tail(cam,self.step)
        self.next={}
        self.menu={}
        self.decisions={}
        self.views={}
        self.counters={}
        self.fast={}
        self.plain={}

    def start(self,i,z):
        a,b,x=self.cam.start(z)
        return (i,a,b,adj(b)&adj(x),x)

    def update(self,idx,sets,side,h,dt,now):
        args=idx,sets,side,h,dt,now
        if args not in self.next:
            group=self.cam.groups[now]
            if h:
                i=self.cam.after[side,h]
                x=sets[-1]
                a,b,c,y=reach(x,5),reach(x,6),reach(x,7),reach(x,8)
            else:
                poses=self.cam.history[idx][dt:]+(REST,)*dt
                i=self.cam.menu(poses)
                tmp=list(sets[dt:])
                for _ in range(dt):tmp.append(adj(tmp[-1]))
                a,b,c,y=tmp
            y &= group
            c &= adj(y)
            b &= adj(c)
            a &= adj(b)
            assert y and c and b and a
            self.next[args]=(i,a,b,c,y)
        return self.next[args]

    def partition(self,key):
        if key in self.menu:return self.menu[key]
        i,a,b,c,x=key
        ids=indices(x)
        ids=ids[supported(a)[W[0,ids]]&supported(b)[W[1,ids]]&supported(c)[W[2,ids]]]
        assert len(ids)>0
        weights,edges=priors()
        probs=weights[:,ids]
        probs/=probs.sum()
        edge=edges[ids]
        pos=np.unique(edge)
        def mass(keep):
            return np.array([np.bincount(edge[keep],weights=r[keep],
                              minlength=len(motion()[0]))[pos] for r in probs])
        total=mass(slice(None))
        out=[]
        for k,(t,j,tile,split) in enumerate(self.cam.live[i]):
            relevant=(a,b,c)[t]
            if any(relevant&~s==0 for s in split):continue
            pat=tile.code[W[t,ids]]
            branches=[]
            for z,g in enumerate(split):
                if not g&relevant:continue
                s=[a,b,c,x]
                s[t]&=g
                for d in range(t,0,-1):s[d-1]&=adj(s[d])
                for d in range(t,3):s[d+1]&=adj(s[d])
                keep=pat==z
                assert keep.any()
                branches.append((z,int(keep.sum()),tuple(s),mass(keep)))
            if not self.keep_velocity and all(s[-1]==x for z,count,s,m in branches):continue
            out.append((k,branches))
        self.menu[key]=(total,pos,out)
        return self.menu[key]

    def rank(self,key,side,n,w):
        """All scores use the same hidden walks before the read.

        One array element is the conditional completion value per mode and
        incoming edge. A read branch has subprobability mass, not a new prior.
        """
        sig=key,side,n,w
        if sig in self.fast:return self.fast[sig]
        prior,pos,options=self.partition(key)
        tail=self.tail
        no=tail.gain(key[-1],n,side,w,self.step)[:,pos]
        skip=float((prior*no).sum())
        candidates=[]
        for k,branches in options:
            immediate=0
            chance=0.
            val=0.
            useful=0.
            choices={}
            for z,count,sets,p in branches:
                y=sets[-1]
                ok=not y&~CLEAR[side,self.h]
                h=self.h if ok else 0
                if ok:
                    immediate+=count
                    chance+=float(p.sum())
                future=tail.gain(y,n,side,w,0 if h else self.fail)[:,pos]
                val+=float((p*future).sum())
                useful+=float((p*np.maximum(future-no,0.)).sum())
                choices[z]=(h,sets)
            candidates.append((k,choices,immediate,chance,val-skip,useful))
        self.fast[sig]=candidates
        return candidates

    def decide(self,key,side,n,w,b,rule):
        """Dispatch with clearance; else compare waiting and one paid query."""
        x=key[-1]
        clear=not x&~CLEAR[side,40]
        basic=(-1,{None:(40 if clear else 0,key[1:])})
        if clear or not b or rule=='hold' or x.bit_count()==1:return basic
        if rule=='reserve' and b<n and w>0:return basic
        val=0.
        ans=basic
        for k,choices,immediate,chance,delta,gross in self.rank(key,side,n,w):
            if rule in ('greedy','reset','reserve'):score=immediate
            elif rule=='weighted':score=chance
            elif rule=='threshold':score=chance if w<self.fail or chance>=.5 else 0.
            elif rule=='route':score=delta
            elif rule=='conserve':score=delta if immediate and delta>TOL else 0.
            elif rule=='price':score=delta if delta>.001 else 0.
            else:raise ValueError(rule)
            if score>val+TOL:
                ans=(k,choices)
                val=score
        return ans
