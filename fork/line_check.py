"""Independent backward recurrence for the three-station value.

Vectorize over all remaining times on a 4 ms grid. Enumerate the raw
response pairs (no flag groups) and form an empirical histogram over lanes
for each raw first response and each remaining second address. Compare the
entire set of expected task success rates, including the forced-read pair.
"""
from line import *
from geometry import emit
import csv

RULES=('free','one','fixed','adaptive','neighbor','always_fixed','always_adapt')


def kernels(ctx):
    p=ctx[2]
    spans=ctx[9]
    times=np.array(ctx[8])
    raw=np.array([[a,b] for a,b,_ in spans])
    def score(x,k):
        right=x[...,:-1,1]
        left=-x[...,1:,0]
        gate=50*p-3404-4*(40+12*k+times)
        ok=100*np.maximum(right,left)<gate
        return np.where(ok,2*times,280).min(-1).clip(max=280)
    clock=sorted(set([280]+[int(2*t) for t in times if 2*t<280]))
    def pos(y,k):
        return np.searchsorted(clock,score(y,k))
    points=[np.asarray(row[2]) for row in spans]
    pr=[a[:,2]/a[:,2].sum() for a in points]
    parts=[]
    for i,one in enumerate(points):
        first=np.tile(raw,(len(one),1,1))
        first[:,i,:]=one[:,:2]
        g1=pos(first,1)
        follow=[]
        for j,two in enumerate(points):
            if j==i:continue
            pair=np.repeat(first[:,None],len(two),axis=1)
            pair[:,:,j,:]=two[None,:,:2]
            g2=pos(pair,2)
            weights=np.stack([np.sum(pr[j]*(g2==k),axis=1) for k in range(len(clock))],axis=1)
            follow.append((j,weights))
        # Lossless merge only after raw pair enumeration, by exact
        # equality of first winners and full follow-up histograms.
        z=np.column_stack([g1]+[a for _,a in follow])
        _,idx,ids=np.unique(z,axis=0,return_index=True,return_inverse=True)
        weight=np.bincount(ids.ravel(),weights=pr[i])
        parts.append((weight,g1[idx],[(j,w[idx]) for j,w in follow]))
    return np.array(clock),pos(raw,0),parts


def check(ctx):
    # Remaining variable deadline. All costs are multiples of four.
    timeline=np.arange(-1600,1721,4)
    ix=(3*520+np.array(OFF)+1600)//4
    v=np.broadcast_to(np.clip((timeline+121)/241,0,1),(len(RULES),5,len(timeline))).copy()
    base=np.arange(len(timeline))
    for stage in (2,1,0):
        nxt=np.zeros_like(v)
        for z in ctx[stage*TYPES:(stage+1)*TYPES]:
            clock,g0,parts=kernels(z)
            step=np.maximum(0,base[None,None,:]-(240+clock[None,:,None]+12*np.arange(3)[:,None,None])//4)
            for b in range(5):
                if stage==0 and b<4:continue
                if stage==1 and b<2:continue
                r0=v[:,b][:,step[0,g0]].copy()
                r0[5:]=0.
                if b:
                    v1=v[:,b-1][:,step[1]]
                v2=v[:,max(0,b-2)][:,step[2]]
                for i,(w,g1,follow) in enumerate(parts):
                    if b:
                        r1=v1[:,g1]
                        r0[1:5]=np.maximum(r0[1:5],np.sum(w[None,:,None]*r1[1:5],axis=1))
                    free=np.zeros((len(w),len(timeline)))
                    unrestricted=np.zeros_like(free)
                    adjacent=np.zeros_like(free)
                    for j,mat in follow:
                        if b>=2:
                            for k in (2,3,4):
                                if k==4 and abs(j-i)>1:continue
                                value=np.maximum(mat@v2[k],r1[k])
                                if k==2:r0[2]=np.maximum(r0[2],w@value)
                                if k==3:free=np.maximum(free,value)
                                if k==4:adjacent=np.maximum(adjacent,value)
                        r0[5]=np.maximum(r0[5],w@(mat@v2[5]))
                        unrestricted=np.maximum(unrestricted,mat@v2[6])
                    if b>=2:
                        r0[3]=np.maximum(r0[3],w@free)
                        r0[4]=np.maximum(r0[4],w@adjacent)
                    r0[6]=np.maximum(r0[6],w@unrestricted)
                nxt[:,b]+=r0/TYPES
        v=nxt
    return v[:,4][:,ix]


def compare(root,name,indices):
    with (root/(name+'-line.csv')).open(encoding='ascii') as f:
        rec={(int(x['block']),x['method'],int(x['offset'])):float(x['prob']) for x in csv.DictReader(f)}
    result=[]
    for i in indices:
        tag,ctx,tapes=line(name,i)
        v=check(ctx)
        ref=np.array([[rec[i,z,k] for k in OFF] for z in RULES])
        delta=float(abs(v-ref).max())
        if delta>1.e-9:
            raise ValueError((name,tag,delta,v,ref))
        result.append((name,i,v.size,0))
    return result


if __name__=='__main__':
    root=Path(sys.argv[1])
    for name in SEEDS:
        ids=range(120 if len(sys.argv)<3 else int(sys.argv[2]))
        rows=compare(root,name,ids)
        print(name,len(rows),sum(x[2] for x in rows),flush=True)
        emit(root/(name+'-line-check.csv'),'panel block checked mismatches',rows)
