"""Offline route planner. The feasible sets are exact for the finite lattice.
The planning probabilities use a support projection at each decision, not a
known disturbance or the parameters of the evaluation population.
"""
import numpy as np
from belief import N, adj, reach, members, NEIGHBORS, FULL, CLEAR
from functools import lru_cache

TOL=1.e-11


@lru_cache(None)
def kernels():
    """Symmetric planning mixture. Heading starts at zero for each prediction."""
    u,v=map(np.array,zip(*[(j,k) for j in range(N) for k in NEIGHBORS[j]]))
    deg=np.bincount(u)
    # Entry i describes a walk whose latest edge is (u[i],v[i]).
    ids={(int(j),int(k)):i for i,(j,k) in enumerate(zip(u,v))}
    start=np.zeros((len(u),N))
    start[[ids[j,j] for j in range(N)],range(N)]=1.
    edge=np.array([ids.get((int(k),int(2*k-j)),-1) if j!=k else -1 for j,k in zip(u,v)])
    moving=edge>=0
    out={2:0.,8:0.}
    for p in (0.,.8):
        x=start.copy()
        for n in range(1,9):
            subtotal=np.zeros((N,N))
            np.add.at(subtotal,v,x*np.where(moving,1-p,1.)[:,None])
            y=(subtotal/deg[:,None])[u]
            y[edge[moving]]+=p*x[moving]
            x=y
            if n in out:
                step=np.zeros((N,N))
                np.add.at(step,v,x)
                out[n]+=step.T*.5
    for k,A in out.items():
        np.testing.assert_allclose(A.sum(1),1.)
        for i in range(N):
            assert set(np.flatnonzero(A[i]))==set(members(reach(1<<i,k)))
    return out


class Continuations:
    """Map each possible execution or wait to an observation distribution."""
    def __init__(self,cam,tau=2,flex=False):
        self.cam=cam
        self.tau=tau
        self.flex=flex
        self.durations=(40,40+tau,60,80) if flex else (40,40+tau)
        self.keys=[]
        self.states={}
        self.nodes={}
        self.transitions=[]
        self.factors={}
        self.table={}
        self.subset=[]
        for i in cam.initial:
            for z in range(len(cam.groups)):
                self.intern((i,*cam.start(z)))
        # Expand under all choices of future direction. No simulation rows.
        for key in self.keys:
            i,a,b,x=key
            c=adj(b)&adj(x)
            self.intern_wait(i,c,x)
            for s in (0,1):
                self.intern_moves(s,x,40)
            for k,bs in cam.options(key):
                for z,w,p,y in bs:
                    self.intern_wait(i,p,y)
                    for s in (0,1):
                        self.intern_moves(s,y,40+tau)
        self.build()

    def intern(self,key):
        if key not in self.states:
            self.states[key]=len(self.keys)
            self.keys.append(key)
            self.subset.append(key[3])
        return self.states[key]

    def weights(self,x,n):
        if (x,n) not in self.factors:
            q=kernels()[n][list(members(x))].mean(axis=0)
            vals=[(j,xx,float(q[list(members(xx))].sum()))
                  for j,xx in self.cam.possible(reach(x,n))]
            assert abs(sum(v for _,_,v in vals)-1.)<1.e-11
            self.factors[x,n]=vals
        return self.factors[x,n]

    def transition(self,k,i,p,x,h):
        if k not in self.nodes:
            self.nodes[k]=len(self.transitions)
            a,b,xp=self.cam.future(p,x,h)
            dest=[]
            for j,y,w in self.weights(x,8 if h else 2):
                dest.append((self.intern((i,*self.cam.condition(a,b,y))),w))
            self.transitions.append(dest)
        return self.nodes[k]

    def intern_wait(self,i,p,x):
        j=self.cam.after_wait[i]
        return self.transition((0,j,p,x),j,p,x,0)

    def intern_moves(self,side,x,hmin):
        tag=side,x,hmin
        if tag not in self.table:
            out=[]
            seen=set()
            for h in self.durations:
                if (h!=hmin and h not in (60,80)) or x & ~CLEAR[side,h]:
                    continue
                j=self.cam.after[side,h]
                if j not in seen:
                    node=self.transition((1,j,x),j,None,x,h)
                    out.append((node,h))
                    seen.add(j)
            self.table[tag]=tuple(out)
        return self.table[tag]

    def build(self):
        ix,iy,pr=[],[],[]
        for k,ls in enumerate(self.transitions):
            for j,p in ls:
                ix.append(k)
                iy.append(j)
                pr.append(p)
        self.rows=np.array(ix)
        self.cols=np.array(iy)
        self.mass=np.array(pr)
        self.hold=[]; self.post=[]; self.arm=[]; self.trial=[]
        self.spans=[0]
        for j,key in enumerate(self.keys):
            i,a,b,x=key
            p=adj(b)&adj(x)
            self.hold.append((self.intern_wait(i,p,x),x,40))
            for k,branches in self.cam.options(key):
                size=self.cam.weights(key)[0]
                u=len(self.arm)
                self.arm.append((j,k,len(self.post),len(branches)))
                for z,v,pen,new in branches:
                    self.post.append((self.intern_wait(i,pen,new),new,40+self.tau))
                    self.trial.append((z,u,v/size))
            self.spans.append(len(self.arm))
        self.prior=self.layout(self.hold)
        self.after=self.layout(self.post)
        self.outcome=np.array([p for z,u,p in self.trial])
        self.offset=np.array([o for j,k,o,n in self.arm],int)
        self.parent=np.array([j for j,k,o,n in self.arm],int)
        self.active=np.flatnonzero(np.diff(self.spans))
        self.start=np.array(self.spans)[self.active]
        self.ends=len(self.keys)
        self.size=len(self.transitions)
        self.spans=np.array(self.spans)
        assert self.size==len(self.transitions) and self.rows.max()+1==self.size

    def layout(self,items):
        wait=np.array([j for j,x,h in items],int)
        dispatch=[]
        for s in (0,1):
            values=[self.table[s,x,h] for j,x,h in items]
            slots=[]
            for n in range(max(map(len,values),default=0)):
                present=np.array([len(ops)>n for ops in values])
                idx=np.flatnonzero(present)
                choice=np.array([values[j][n][0] for j in idx])
                slots.append((idx,choice))
            dispatch.append(slots)
        return (wait,dispatch)

    def expect(self,v):
        return np.bincount(self.rows,weights=self.mass*v[self.cols],minlength=self.size)

    def solve(self,cap=12):
        """Projected dynamic program. Store expected values after each transition."""
        self.cap=cap
        self.val={}
        self.ones=np.ones(self.size)
        self.zeros=np.zeros(self.size)
        for n in range(1,5):
            for side in (0,1):
                for w in range(9):
                    for b in range(min(cap,n+w)+1):
                        go0,wait0=self.cont(n,side,w,b)
                        basic=self.maximum(self.prior,side,go0,wait0)
                        if b and self.arm:
                            go1,wait1=self.cont(n,side,w,b-1)
                            after=self.maximum(self.after,side,go1,wait1)
                            gain=np.add.reduceat(after*self.outcome,self.offset)
                            best=np.maximum.reduceat(gain,self.start)
                            basic[self.active]=np.maximum(basic[self.active],best)
                        self.val[n,side,w,b]=self.expect(basic)
        return self

    def cont(self,n,side,w,b):
        go=self.val[n-1,1-side,w,min(n-1+w,b)] if n>1 else self.ones
        wait=self.val[n,side,w-1,min(n+w-1,b)] if w>0 else self.zeros
        return go,wait

    def maximum(self,layout,side,execute,wait):
        stays,choices=layout
        v=wait[stays]
        for ids,nodes in choices[side]:
            v[ids]=np.maximum(v[ids],execute[nodes])
        return v

    def best(self,row,side,execute,wait,w):
        k,x,minimum=row
        opts=self.table[side,x,minimum]
        best=-1.
        h=0
        for node,delay in opts:
            if execute[node]>best+TOL:
                best=execute[node]
                h=delay
        if (w and wait[k]>best+TOL) or not opts:
            return wait[k],0
        return best,h

    def decide(self,key,side,n,w,b):
        """Read address plus a response-indexed (dispatch, next support) plan."""
        idx=self.states[key]
        i,a,d,x=key
        b=min(b,n+w)
        f=self.cont(n,side,w,b)
        v,h=self.best(self.hold[idx],side,*f,w)
        result=(-1,{None:(h,adj(d)&adj(x),x)})
        if b and v<1-TOL:
            f1=self.cont(n,side,w,b-1)
            for l in range(self.spans[idx],self.spans[idx+1]):
                _,addr,o,m=self.arm[l]
                choices={}
                u=0.
                for j in range(o,o+m):
                    z,_,prob=self.trial[j]
                    val,delay=self.best(self.post[j],side,*f1,w)
                    _,_,p,y=self.cam.options(key)[l-self.spans[idx]][1][j-o]
                    choices[z]=(delay,p,y)
                    u+=prob*val
                if u>v+TOL:
                    result=(addr,choices)
                    v=u
        return result
