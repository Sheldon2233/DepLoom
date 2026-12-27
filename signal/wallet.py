"""Full-rank control on the same queues: 0 to 5 parallel reads, plus
an optional second serial read with either a fixed or a contingent address.
Only the outcome step may access realized rewards or realized expenditure.
"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
import subprocess
import numpy as np
from query import KINDS, RATES, N
from stream import H, LIMITS, indices
from aggregate import save
from summarize import ci

TYPES = ('parallel','stop','route')
COMPARE = [('stop','parallel'), ('route','stop'), ('route','parallel'),
           ('route','matched'), ('route','future_parallel'), ('route','future_stop'),
           ('future_route','future_stop'), ('future_route','route'),
           ('opened','stop'), ('route','opened'),
           ('future_opened','future_stop'), ('future_route','future_matched')]
B = max(LIMITS)


def read(src, panel, m, kind):
    """Parallel alternatives by count, and serial alternatives grouped by preview."""
    parallel = []
    serial = []
    for j, r in enumerate(RATES):
        with np.load(src/f'bytes-{panel}-{r}.npz') as data:
            parallel.append(np.stack([np.stack([data[f'raw{k}_{suffix}'][...,m]
                                    for k in range(6)], axis=-1)
                             for suffix in ('p','win')], axis=-1))
        if kind:
            with np.load(src/f'recycle-{panel}-{r}.npz') as d:
                ids = (d['kind']==m) & (d['adaptive']==kind-1)
                keys = ('p','extra','matched','reads','win','held_win','changed','destinations',
                        'opened','open_win','swapped')
                i = ((d['block'][ids]*3+j)*N+d['id'][ids]).astype(int)
                serial.append(np.column_stack([i]+[d[k][ids] for k in keys]))
    # C-order flattening: layout, speed, trial.
    parallel = np.stack(parallel,axis=1)
    shape = parallel.shape[:3]
    assert shape == (1200,3,21)
    px = parallel[...,0].reshape(-1,6)
    py = parallel[...,1].reshape(-1,6)
    if not kind:
        return px,py,np.zeros(px.shape[0],int),np.empty((len(px),0,11))
    data = np.vstack(serial)
    data = data[data[:,0].argsort(kind='stable')]
    row = data[:,0].astype(int)
    num = np.bincount(row,minlength=len(px))
    col = np.arange(len(row))-(num.cumsum()-num)[row]
    bank = np.zeros((len(px),num.max(),11))
    bank[row,col] = data[:,1:]
    assert np.all(bank[:,:,1] <= 1)
    return px,py,num,bank


def subset(a,order=None):
    lookup = np.ravel_multi_index((indices() if order is None else order).transpose(2,0,1),(1200,3,21)).ravel()
    return tuple(v[lookup] for v in a)


def table(exe, px, num, public, future=False, horizon=H, limit=B):
    # Only these three public inputs enter the continuation program.
    assert public.shape[2] == 2
    with TemporaryDirectory() as folder:
        name = Path(folder)/'values'
        dst = Path(folder)/'policy'
        with name.open('w',encoding='ascii') as f:
            print(int(future),len(px),horizon,limit,file=f)
            for v,c,w in zip(px,num,public,strict=True):
                print(*v,c,*w[:c].ravel(),file=f)
        with name.open('rb') as f,dst.open('wb') as g:
            subprocess.run([str(exe.resolve())],stdin=f,stdout=g,check=True)
        t = np.loadtxt(dst).reshape(-1,horizon,limit+1)
    assert t.shape[0]==(len(px)//horizon if future else 1)
    return np.pad(t,((0,0),(1,0),(0,0)))


def decide(px,num,public,price,b):
    """Select the first operation using only expected rewards and costs."""
    n = len(px)
    remains = b[:,None]-np.arange(6)[None,:]
    values = px + np.take_along_axis(price,np.maximum(remains,0),axis=1)
    k = (np.where(remains>=0,values,-np.inf)-1.e-12*np.arange(6)).argmax(1)
    if not public.shape[1]:
        return k, np.full(n,-1)
    p,e = public.transpose(2,0,1)
    term = np.take_along_axis(price,np.maximum(remains[:,1:3],0),axis=1)
    value = p + term[:,0,None]+(term[:,1]-term[:,0])[:,None]*e
    value = np.where(np.arange(value.shape[1])[None,:] < num[:,None],value,-np.inf)
    best = value.argmax(1)
    i = np.arange(n)
    use = (b>=2)&(value[i,best]>values[i,k]+1.e-11)
    return k,np.where(use,best,-1)


def replay(data, tab, cap, kind, future=False):
    px,py,num,bank=data
    n = len(px)//H
    assert n*H==len(px)
    reads = np.full(n,cap)
    totals = np.zeros((n,H,14))
    for t in range(H):
        ids = np.arange(n)*H+t
        w = np.broadcast_to(tab[:,H-t-1], (n,tab.shape[-1]))
        k,j = decide(px[ids], num[ids], bank[ids,:,:2], w, reads)
        # From here on, realized costs may alter the next budget.
        s = j>=0
        a = totals[:,t]
        a[:,0] = a[:,2] = a[:,11] = px[ids,k]
        a[:,1] = a[:,3] = a[:,12] = py[ids,k]
        a[:,4] = k
        a[:,9] = k>=3
        a[:,10] = k==5
        if s.any():
            assert kind
            z = bank[ids[s],j[s]]
            a[s,:5] = z[:,[0,4,2,5,3]]
            a[s,5] = 1
            a[s,6] = z[:,3]==1
            a[s,7] = z[:,6]
            a[s,8] = z[:,7]>=2
            a[s,9:11] = 0
            a[s,11:14] = z[:,8:11]
        reads -= a[:,4].astype(int)
        assert min(reads)>=0
    if kind<2:
        assert not totals[:,:,7:9].sum()
        assert np.allclose(totals[:,:,:2],totals[:,:,2:4])
    if future and not kind:
        assert np.max(abs(totals[:,:,0].sum(1)-tab[:,H,cap])) < 1.e-8
    return totals


def run(src,exe,dest,m,fit=True,order=None):
    menu=KINDS[m]
    records={}; files={}; scores=[]; details=[]; trials=[]; bounds=[]
    for kind,label in enumerate(TYPES):
        path=src/f'wallet-{menu}-{label}.npy'
        if fit:
            x,_,n,w=read(src,'original',m,kind)
            opt=table(exe,x,n,w[:,:,:2])
            np.save(path,opt)
            del x,n,w
        opt=np.load(path)
        print(menu,label,'train',opt[0,H,126]/H,flush=True)
        data=subset(read(src,'fresh',m,kind),order)
        x,y,n,w=data
        ahead=table(exe,x,n,w[:,:,:2],True)
        for c in LIMITS:
            # This is the expectation over all possible histories, including
            # uncertain downstream read counts, at known future previews.
            files[f'upper_{label}_{c}']=ahead[:,H,c]
            bounds.append((menu,c,label,opt[0,H,c]/H,ahead[:,H,c].mean()/H))
            if kind:
                assert np.min(ahead[:,H,c]-files[f'upper_{TYPES[kind-1]}_{c}'])>=-1.e-8
            for key,tab,future in [(label,opt,False),('future_'+label,ahead,True)]:
                total=replay(data,tab,c,kind,future)
                files[f'{key}_{c}']=total.sum(1)
                p,t,matched,held,spend,serial,stop,changed,many,big,full,opened,extra,swap=total.transpose(2,0,1)
                scores.append((menu,c,key,t.size,p.mean(),t.sum(),t.mean(),spend.mean(),spend.sum(1).max(),
                               serial.sum(),stop.sum(),changed.sum(),many.sum(),big.sum(),full.sum()))
                records[c,key]=p,t
                if kind:
                    alter=('future_' if future else '')+('matched' if kind==2 else 'opened')
                    pv,uv=(matched,held) if kind==2 else (opened,extra)
                    records[c,alter]=pv,uv
                    scores.append((menu,c,alter,t.size,pv.mean(),uv.sum(),uv.mean(),
                                   spend.mean(),spend.sum(1).max(),serial.sum(),stop.sum(),
                                   changed.sum() if kind==2 else swap.sum(),'',big.sum(),full.sum()))
        del data,x,y,n,w,ahead
    for c,(first,second) in product(LIMITS,COMPARE):
        p,t=records[c,first];q,u=records[c,second]
        d=100*(p-q);e=100*(t-u)
        trials.extend([d.mean(1),e.mean(1)])
        details.append((menu,c,first,second,t.size,d.mean(),e.mean(),(t>u).sum(),(t<u).sum()))
    intervals=ci(trials,np.zeros(200,int)).reshape(-1,4)
    np.savez_compressed(dest/f'wallet-{menu}.npz',**files)
    save(dest/f'wallet-{menu}.csv','menu cap policy n path_mean wins observed reads max_used '
         'serial stopped changed multiple three_plus all_five',scores)
    save(dest/f'wallet-paired-{menu}.csv',
         'menu cap x y n path_pp observed_pp wins losses path_low path_high observed_low observed_high',
         [(*r,*cirow) for r,cirow in zip(details,intervals,strict=True)])
    save(dest/f'wallet-values-{menu}.csv','menu cap policy train future',bounds)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for k in ('exe','src','dest'):
        p.add_argument(k,type=Path)
    p.add_argument('--menu',choices=KINDS)
    p.add_argument('--report',action='store_true')
    a=p.parse_args()
    if not __debug__: raise ValueError('enable assertions')
    for m,name in enumerate(KINDS):
        if not a.menu or name==a.menu:
            run(a.src,a.exe,a.dest,m,not a.report)
