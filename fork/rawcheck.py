"""Pure Python reconstruction of the planar, two-transaction comparison.

Rebuild each local observation from the physical track and raw hit vectors.
Use no imported policies, flag tests, response tables, path clocks, or scoring
routines. The prescribed trajectory coordinates are inputs. Use NumPy over
all raw first and second outcomes, also when several imply the same path.
"""
from functools import lru_cache
from pathlib import Path
import numpy as np
import sys,csv
from arm import path
from confirm import generate
from geometry import emit
from scene import DATA

def hit(p,spacing,phase,x):
    q=np.arange(-p//2,p//2,spacing)+phase+.25
    q=q[np.abs(q)<p/2]
    return tuple((abs(q-x)<=14).tolist())

@lru_cache(None)
def raw(p,step,phase):
    pts=list(range(16-p//2,p//2-15,2))
    assert all(abs(x)<=p/2-16 for x in pts)
    old={x:hit(p,2,(phase if phase>=0 else -phase-1)%2,x) for x in pts}
    now={x:hit(p,step,phase,x) if phase>=0 else () for x in pts}
    table={}
    for a in pts:
        neighbors=[b for b in pts if abs(a-b)<=2]
        for b in neighbors:
            outcomes=table.setdefault(now[b],{})
            outcomes.setdefault(old[a],[]).append((b,1/len(neighbors)))
    out={}
    for key,rows in table.items():
        order=sorted(rows)
        weights=np.array([sum(m for v,m in rows[k]) for k in order])
        lo=np.array([min(v for v,m in rows[k]) for k in order])
        hi=np.array([max(v for v,m in rows[k]) for k in order])
        out[key]=weights/weights.sum(),lo,hi,{k:t for t,k in enumerate(order)}
    return old,now,out

def evidence(p,spacing,phase,a,b):
    old,cur,table=raw(p,spacing,phase)
    w,l,h,index=table[cur[b]]
    return w,l,h,index[old[a]]

@lru_cache(None)
def route(y,r):
    x=path(0,y)[0][:,0]
    # Largest lateral incursion in any 1 ms interval, in 0.01 mm.
    v=0
    for t,(x0,x1) in enumerate(zip(x[:-1],x[1:]),1):
        if x0>30 or x1< -30:continue
        near=max(0,x0,-x1)
        v=max(v,r*t+100*np.sqrt(max(0,30**2-near**2)))
    return len(x)-1,int(np.ceil(v))

def check(root=DATA,limit=1200,target=None):
    def snapshot(file):
        src=root/file
        if file=='confirm-inputs.npz' and not src.exists():src=root.parent/file
        with np.load(src) as d:return {k:d[k] for k in d.files}
    hidden=snapshot('confirm-inputs.npz')
    audit=snapshot('confirm-blocks.npz')
    bmax=limit
    rates=(1,2,4)
    certs={r:snapshot(f'job-planar-{r}.npz') for r in rates}
    totals=np.zeros((3,2,bmax,3))
    num=0
    for row,tr,ph in generate():
        b,s,p,step=row[:4]
        if b>=bmax:break
        case=b*21+s
        _,_,P,S,off=hidden['layout'][b]
        assert p==P and step==S and np.array_equal(ph,hidden['phase'][b])
        msgs=[evidence(p,step,int(ph[j]),*map(int,tr[j,:2])) for j in range(5)]
        assert [a[-1] for a in msgs]==hidden['replies'][case].tolist()
        prior=np.array([(l.min(),h.max()) for _,l,h,k in msgs])
        for k,r in enumerate(rates):
            # Stride over the duration and the return dimension, never
            # inspect which output will occur in computing a decision.
            outer=min(route(y-off,r)[0] for y in (-5*p//2-16,5*p//2+16))
            d=[route((g-1.5)*p-off,r) for g in range(4)]
            due=outer+160+(s%7)*60-240
            serv=int(hidden['noise'][case])+120
            def expected(t):return np.clip(due-t+1,0,241)/241
            # Position depth tables for the two incident clearances.
            def arrive(count,i=-1,j=-1):
                nt=40+count*12
                home=[(u,v) for u,v in prior]
                size1=size2=1
                if i>=0:
                    w,l,h,_=msgs[i];size1=len(l)
                    home[i]=(l[:,None],h[:,None])
                if j>=0:
                    w,l,h,_=msgs[j];size2=len(l)
                    home[j]=(l[None,:],h[None,:])
                a=np.full((size1,size2),outer+nt)
                for g,(ms,over) in enumerate(d):
                    if ms>=outer:continue
                    clear1=((p/2-home[g][1])*100>over+nt*r)
                    clear2=((p/2+home[g+1][0])*100>over+nt*r)
                    a=np.minimum(a,np.where(clear1&clear2,ms+nt,100000))
                return a
            t=int(arrive(0)[0,0])
            opt0=(float(expected(t)),0,t)
            # Lexicographic tie break, with finite arithmetic tolerance.
            def rank(v):return round(v[0],9),-round(v[1],9),-round(v[2],6)
            f=a=opt0
            fbuy=abuy=(-1,-1,t)
            for i,(weight,_,_,tape) in enumerate(msgs):
                t1=arrive(1,i).ravel()
                p1=expected(t1)
                bestp=p1.copy()
                bestt=t1.astype(float)
                addr=np.full(len(t1),-1)
                actual=t1[tape]
                for j,(zw,_,_,tape2) in enumerate(msgs):
                    if i==j:continue
                    t2=arrive(2,i,j)
                    p2=expected(t2)@zw
                    tm=t2@zw
                    take=p2>p1+1e-10
                    pfix=np.where(take,p2,p1)
                    cur=(weight@pfix,1.+weight@take,weight @ np.where(take,tm,t1))
                    if rank(cur)>rank(f):
                        f=cur
                        fbuy=(i,j,t2[tape,tape2]) if take[tape] else (i,-1,t1[tape])
                    pick=(p2>bestp+1.e-10)|((abs(p2-bestp)<1.e-10)&(addr>=0)&(tm<bestt-1e-7))
                    bestp[pick]=p2[pick];bestt[pick]=tm[pick];addr[pick]=j
                    if pick[tape]:actual=t2[tape,tape2]
                cur=(weight@bestp,1.+weight@(addr>=0),weight@bestt)
                if rank(cur)>rank(a):
                    a=cur;abuy=(i,addr[tape],actual)
            for u,(pol,v,buy) in enumerate([('fixed',f,fbuy),('adaptive',a,abuy)]):
                seen=certs[r]
                i,j,fin=buy
                y=fin+serv<=due
                actual=tuple(int(seen[pol+'_'+n][case]) for n in ('i','j','t','win'))
                assert actual==(i,j,fin,y),(b,s,r,pol,actual,buy,y)
                totals[k,u,b]+=[v[0],int(y),int(i>=0)+int(j>=0)]
        num+=1
        if s==20 and b%200==0:print('Raw histories',num,flush=True)
    assert num==21*bmax
    summary=[]
    for k,r in enumerate(rates):
        for u,pol in enumerate(['fixed','adaptive']):
            ref=np.column_stack([audit[f'planar_{r}_{pol}_{t}'][:bmax] for t in ('p','win','read')])
            delta=abs(totals[k,u]-ref)
            assert delta.max()<1e-8,(r,pol,delta.max())
            summary.append((r*10,pol,num,*totals[k,u].sum(axis=0),delta.max(),0))
    emit(target if target is not None else root/'rawcheck.csv','speed_mm_s policy n p_sum done reads max_abs_block_error mismatches',summary)

if __name__=='__main__':
    import arm
    src=Path(sys.argv[1])
    if src.resolve().name=='retimed':arm.MINIMUM_MS=160
    target=Path(sys.argv[3]) if len(sys.argv)>3 else None
    if target is None and DATA in (src.resolve(),*src.resolve().parents):
        raise SystemExit('Set a scratch CSV as the third argument when checking archived data.')
    check(src,int(sys.argv[2]) if len(sys.argv)>2 else 1200,target)
