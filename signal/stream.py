"""Transfer a spending policy to unseen preview streams with exact integer caps.

Prices come from independent development previews. The online interface
receives one value vector, the remaining allowance, and the remaining count.
Only the offline comparator is given later previews. Selectors never receive
sampled outcomes. Batch order is fixed before evaluation.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from itertools import product
import numpy as np
from query import RATES,KINDS,N,FRESH
from aggregate import save
from summarize import ci
from triple import price

SEED=719231
H=126
LIMITS=(63,126,189,252)
LABELS=('fixed2','choice2','fixed3','choice3')
TESTS=(('choice2','fixed2'),('choice3','fixed3'),('choice2','future_fixed2'),
       ('choice3','future_fixed3'),('choice3','choice2'),('fixed3','fixed2'),
       ('choice2','fixed3'),('future_choice2','future_fixed2'),('future_choice3','future_fixed3'),
       ('future_choice3','choice3'),('future_fixed3','fixed3'))


def load(src,panel):
    data={}
    for i in RATES:
        for f,names in [('prefix',['now','one']),('overlap',['concurrent']),
                        ('triple',['triple']),('control',['route'])]:
            with np.load(src/f'{f}-{panel}-{i}.npz') as z:
                for tag in names:
                    for suffix in (('_p','_win') if panel=='fresh' else ('_p',)):
                        name=tag+suffix
                        if name not in z:
                            assert suffix=='_win' and f=='prefix'
                            with np.load(src/f'single-{panel}-{i}.npz') as a:
                                data.setdefault(name,[]).append(a[name])
                        else:data.setdefault(name,[]).append(z[name])
    def join(suffix):
        return np.stack([np.stack(data[x+suffix],axis=1)
                        for x in ('now','one','concurrent','triple','route')],axis=-1)
    if panel=='original':return join('_p')
    return join('_p'),join('_win').astype(np.uint8)


def indices():
    rng=np.random.default_rng(SEED)
    levels=np.array(FRESH)[:,1]
    grouped=np.stack([rng.permutation(np.flatnonzero(levels==k)) for k in range(6)],axis=1)
    b=np.broadcast_to(grouped[:,:,None],(200,6,N))
    j=np.broadcast_to(np.arange(N),b.shape)
    rate=np.array([rng.permutation(np.repeat(np.arange(3),7)) for _ in range(1200)]).reshape(b.shape)
    z=np.stack((b,rate,j),axis=-1).reshape(200,H,3)
    for part in z:rng.shuffle(part)
    assert len(np.unique(z[:,:,0]*N+z[:,:,2]))==len(FRESH)*N
    return z


def prices(exe,training,h,b):
    # Do not fit on Grid B, even for threshold or budget selection.
    with TemporaryDirectory() as folder:
        f=Path(folder)/'train'
        with f.open('w') as g:
            print(len(training),h,b,file=g)
            np.savetxt(g,training,fmt='%.16g')
        with f.open('rb') as g:
            r=subprocess.run([str(exe.resolve())],stdin=g,capture_output=True,check=True)
    return np.pad(np.fromstring(r.stdout,sep=' ').reshape(4,h,b+1),((0,0),(1,0),(0,0)))


def restrict(v,kind):
    m=3 if kind<2 else 4
    q=v[...,:m].copy()
    if kind%2:q[...,2]=np.maximum(q[...,2],v[...,4])
    return q


def online(v,policy,credits):
    # Tie order is skip, one, two, three. The caller resolves a tied
    # two-site decision in favor of the parallel pair.
    count,h,k=v.shape
    spent=np.empty((count,h),dtype=np.uint8)
    budget=np.full(count,credits,dtype=int)
    for step in range(h):
        r=budget[:,None]-np.arange(k)
        gains=v[:,step]+policy[h-step-1,np.maximum(r,0)]
        best=np.where(r<0,-np.inf,gains-1.e-12*np.arange(k)).argmax(axis=1)
        spent[:,step]=best
        budget-=best
    assert budget.min()>=0
    return spent


def offline(v,limit):
    count,h,k=v.shape
    values=np.zeros((count,limit+1))
    parents=np.zeros((h,count,limit+1),np.uint8)
    for i in range(h-1,-1,-1):
        current=values+v[:,i,[0]]
        for l in range(1,min(k,limit+1)):
            option=values[:,:-l]+v[:,i,[l]]
            take=option>current[:,l:]+1.e-11
            current[:,l:][take]=option[take]
            parents[i,:,l:][take]=l
        values=current
    def solve(b):
        path=np.zeros((count,h),np.uint8)
        budget=np.full(count,b,dtype=int)
        for i in range(h):
            path[:,i]=parents[i,np.arange(count),budget]
            budget-=path[:,i]
        assert min(budget)>=0
        z=np.take_along_axis(v,path[:,:,None],axis=2)[:,:,0]
        assert np.max(abs(z.sum(1)-values[:,b]))<1.e-8
        return path
    return solve


def replay(v,w,kind,chosen):
    index=np.where((chosen==2)&(kind%2==1)&(v[...,4]>v[...,2]+1.e-11),4,chosen)
    # The one-query column includes the option of immediate dispatch.
    index=np.where((index==1)&(v[...,1]<=v[...,0]+1.e-11),0,index)
    counts=np.stack([(index==i).sum(axis=1) for i in range(5)],axis=1)
    usage=counts @ np.array([0,1,2,3,2])
    p,y=[np.take_along_axis(x,index[:,:,None],axis=2)[:,:,0] for x in (v,w)]
    assert np.max(abs(p-np.take_along_axis(restrict(v,kind),chosen[:,:,None],axis=2)[:,:,0]))<1.e-9
    return p,y,usage,counts


def develop(exe,src):
    a=load(src,'original')
    for j,menu in enumerate(KINDS):
        d=a[...,j,:].reshape(-1,5)
        policy=prices(exe,d,H,max(LIMITS))
        for k,cap in product(range(4),LIMITS):
            ceiling=price(restrict(d,k),cap/H)[0]
            assert policy[k,H,cap]/H<=ceiling+1.e-9
        print(menu,policy[:,H,H]/H,flush=True)
        np.save(src/f'continuation-{menu}.npy',policy)


def run(src,dest):
    dest.mkdir(exist_ok=True,parents=True)
    idx=indices()
    v,w=[a[tuple(idx.transpose(2,0,1))] for a in load(src,'fresh')]
    scores=[];contrasts=[]
    for m,menu in enumerate(KINDS):
        x=v[...,m,:]
        y=w[...,m,:]
        tables=np.load(src/f'continuation-{menu}.npy')
        records={}
        bundles={}
        for k,label in enumerate(LABELS):
            model=restrict(x,k)
            future=offline(model,max(LIMITS))
            for c in LIMITS:
                for key,pick in [(label,online(model,tables[k],c)),('future_'+label,future(c))]:
                    p,t,n,uses=replay(x,y,k,pick)
                    assert np.all(n<=c)
                    records[c,key]=p,t
                    scores.append((menu,c,key,x.shape[0],p.size,p.mean(),int(t.sum()),t.mean(),
                                   n.mean()/H,n.max(),*uses.sum(0)))
                    bundles[f'{key}_{c}']=np.column_stack((p.sum(1),t.sum(1),n,uses))
                assert np.min((records[c,'future_'+label][0]-records[c,label][0]).sum(1))>-1.e-8
        details=[];samples=[]
        for c,(a,b) in product(LIMITS,TESTS):
            p,t=records[c,a];q,u=records[c,b]
            d=(p-q)*100;e=(t.astype(float)-u)*100
            samples.extend([d.mean(axis=1),e.mean(axis=1)])
            details.append((menu,c,a,b,p.size,d.mean(),e.mean(),int((t>u).sum()),int((t<u).sum())))
        intervals=ci(samples,np.zeros(len(v),int)).reshape(-1,4)
        contrasts.extend([(*r,*z) for r,z in zip(details,intervals,strict=True)])
        np.savez_compressed(dest/f'stream-{menu}.npz',index=idx,**bundles)
        print('verified',menu,flush=True)
    save(dest/'stream.csv','menu cap policy batches n expected wins observed reads max_used skip one pair three serial',scores)
    save(dest/'stream-paired.csv',
         'menu cap x y n expected_pp observed_pp wins losses low high observed_low observed_high',contrasts)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('exe','src','dest'):p.add_argument(k,type=Path)
    p.add_argument('--develop-only',action='store_true')
    p.add_argument('--report',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:develop(a.exe,a.src)
    if not a.develop_only:run(a.src,a.dest)
