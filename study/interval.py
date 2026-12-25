"""Continuous, shared lateral registration offset in the planar sensor model.

Cell weights are one per distinct interval. Every interior breakpoint has
a one-sided match because coincident joins are either all entries or all
exits. The exact closed interval is covered even at tangencies. The table
also supports reweighting by the physical length of a cell.
"""
import argparse
from collections import Counter,defaultdict
import numpy as np

from fixtures import DATA, plane_model, records
from compare import check_csv
from envelope import plan,Tile,INF
from error import lift

MODELS=('nominal','three','interval')
SAMPLES=(-2.,-1.,0.,1.,2.)


def partition(phase):
    xy=plane_model()[0][0]
    aim=np.array([(x,y+phase*2+.25) for y in range(-96,96,8) for x in (56.25,76.25)])
    # An observation at point p sees a disk at s-(0,e) when
    # e lies between dy-r and dy+r, using dy=s_y-p_y.
    dx,dy=(xy[:,None]-aim[None]).transpose(2,0,1)
    span=np.sqrt(22**2-dx**2)
    lo=dy-span
    hi=dy+span
    changes=np.unique(np.r_[lo.ravel(),hi.ravel()])
    b=np.r_[-2,changes[(changes>-2)&(changes<2)],2]
    assert np.diff(b).min()>1.e-4
    assert not np.any(np.isin(changes,(-2.,2.)))
    def model(e):
        return ((e>=lo)&(e<=hi)).reshape(len(xy),3,16)
    bits = np.stack([model(e) for e in (b[:-1]+b[1:])/2])
    for i,e in enumerate(b[1:-1]):
        assert not (np.any(lo==e) and np.any(hi==e))
        assert any(np.array_equal(model(e),a) for a in bits[i:i+2])
    ids = {}
    for e in SAMPLES:
        i = int(np.searchsorted(b[1:-1],e))
        assert np.array_equal(model(e),bits[i])
        ids[e]=i
    assert len(bits)==23
    return b,bits,ids


def labels(bits):
    return np.unique(np.packbits(bits,axis=1),axis=0,return_inverse=True)[1].ravel()


def simulate(masks,model,subset,g):
    _,_,cut,walks=plane_model()
    count,n=model.shape[:2]
    bits=model.reshape(count*n,3,16)
    train=(np.array(subset)[:,None]*n+np.arange(n)).ravel()
    now=labels(bits[:,masks[3]])
    headers=[]
    info={}
    for t in range(3):
        for j,keep in enumerate(masks[t]):
            if keep.any():
                all_bits=bits[:,j,:][:,keep]
                headers.append(Tile.make(t,str(j),all_bits[train]))
                info[t,str(j)]=labels(all_bits)
    truth=cut[walks[:,-1]]
    end=(np.arange(count)[:,None]*n+walks[:,-1]).ravel()
    key=now[end]
    # Bucket realized histories by current pattern. Histories enter the
    # evaluation only after the selector has chosen a query for that pattern.
    idx=key.argsort(kind='stable')
    freq=np.bincount(key,minlength=now.max()+1)
    start=freq.cumsum()-freq
    post=np.full((len(idx),2),40,np.int32)
    reads=np.zeros(len(idx),bool)
    unknown=np.ones(len(idx),bool)
    state=np.tile(cut,(len(subset),1))
    width=len(walks)
    seen=now[train]
    for code in np.unique(seen):
        mask=seen==code
        low=state[mask].min(axis=0)
        choice=-1
        if np.any(state[mask]!=low):
            p=plan(g,headers,mask,state)
            choice=p.choice['mean']
        rows=idx[start[code]:start[code]+freq[code]]
        if choice<0:
            post[rows]=low
            unknown[rows]=False
        else:
            q=p.tiles[choice]
            symbol=info[q.frame,q.name]
            book=np.full((symbol.max()+1,2),INF,np.int32)
            book[symbol[train]]=p.deadlines[choice][q.code]
            observed=symbol[(rows//width)*n+walks[rows%width,q.frame]]
            out=book[observed]
            valid=out[:,0]!=INF
            post[rows[valid]]=out[valid]
            reads[rows]=True
            unknown[rows[valid]]=False
    yes=post.reshape(count,width,2)
    for cell in subset:
        assert np.all(yes[cell]<=truth)
    wrong=np.maximum(yes-truth,0).sum(axis=(1,2))
    correct=(np.minimum(yes,truth)-40).sum(axis=(1,2))
    hits=reads.reshape(count,width).sum(axis=1)
    reject=unknown.reshape(count,width).sum(axis=1)
    return [Counter(histories=width,clear=int((truth-40).sum()),
               allowed=int(ok+err),correct=int(ok),wrong=int(err),reads=int(q),unknown=int(u))
            for ok,err,q,u in zip(correct,wrong,hits,reject)]


def run(write):
    _,g,_,_=plane_model()
    graphs={1:g,3:lift(g,3),23:lift(g,23)}
    cells=[partition(i) for i in range(4)]
    data=defaultdict(Counter)
    cache={}
    with np.load(DATA/'plane.npz',allow_pickle=False) as f:
        ids,masks,pred=(f[k] for k in ('ids','visibility','predicted'))
    for phase,(b,bits,ids0) in enumerate(cells):
        for j,err in enumerate([-2.,0.,2.]):
            np.testing.assert_array_equal(bits[ids0[err]],pred[phase,j])
    for j,((cam,a,phase),v) in enumerate(zip(ids,masks)):
        if j%24==0:
            print("Configuration",j,flush=True)
        b,bits,ids0=cells[phase]
        for name,sub in zip(MODELS,[[ids0[0]],[ids0[x] for x in (-2,0,2)],list(range(len(bits)))]):
            key = (name,int(phase),v.tobytes())
            if key not in cache:
                cache[key]=simulate(v,bits,sub,graphs[len(sub)])
            for i,t in enumerate(cache[key]):
                data[name,int(phase),i].update(t)
    table=[]
    for (name,phase,i),t in sorted(data.items()):
        b=cells[phase][0]
        table.append(dict(model=name,phase=phase,cell=i,lo=round(b[i],12),hi=round(b[i+1],12),**t))
    check_csv(DATA/'intervals.csv',table,write)
    for name in MODELS:
        for e in SAMPLES:
            total=sum([data[name,ph,cells[ph][2][e]] for ph in range(4)],Counter())
            if name!='interval' and e in (-2,0,2):
                tag='nominal' if name=='nominal' else 'union'
                rows=[r for r in records(DATA/'offsets.csv') if r['model']==tag and int(r['shift_mm'])==e]
                for col in ('correct','wrong','allowed','reads','unknown'):
                    assert sum(int(r[col]) for r in rows)==total[col],(name,e,col,total)
            print(name,e,round(100*total['wrong']/total['allowed'],5),
                  round(100*total['correct']/total['clear'],5),total['wrong'],total['allowed'],flush=True)
        # Equal camera weighting and a single continuous uniform offset in [-2,2].
        expected=Counter()
        for ph,(b,_,_) in enumerate(cells):
            for i,width in enumerate(np.diff(b)):
                u=data[name,ph,i]
                expected.update({k:v*width/4 for k,v in u.items()})
        print(name,'uniform',round(100*expected['wrong']/expected['allowed'],5),
              round(100*expected['correct']/expected['clear'],5),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    run(parser.parse_args().write)
