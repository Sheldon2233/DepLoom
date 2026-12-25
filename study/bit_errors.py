"""One tile, a perfect current observation and bounded historical bit errors.

The verifier and the robust score use different radii. For an actual tile
return retain every live code at distance <= b. For a possible clean code,
take the least deadline across codes at distance <= 2*b. The latter equals
the coordinatewise worst verified deadline over all allowed returns.
"""
from collections import Counter,defaultdict
import argparse
import numpy as np
from compare import check_csv,possible_sets,coverage_picks
from fixtures import DATA,records,bowl,cartons,plane
from envelope import INF,plan,minimum


def codebook(q):
    _,first=np.unique(q.code,return_index=True)
    words=q.bits[first]
    distance=np.count_nonzero(words[:,None,:]!=words[None,:,:],axis=2)
    return words,distance


def verify_bounded(words,post,reading,b):
    """Posterior first failures in the supported model. None means wait."""
    y=np.asarray(reading)
    if y.shape!=(words.shape[1],) or not np.isin(y,(0,1)).all() or b<0:
        return None
    keep=(np.count_nonzero(words!=y,axis=1)<=b)&(post[:,0]!=INF)
    return post[keep].min(axis=0) if keep.any() else None


def guaranteed(dist,post,b):
    if b<0:
        raise ValueError('Negative error budget')
    return np.where(dist[:,:,None]<=2*b,post[None,:,:],INF).min(axis=1)


def frequencies(g,compatible,tiles):
    """Uniform path multiplicity of each live code. No concrete path input."""
    mass=[None]*len(g.sizes)
    count=compatible.astype(np.int64)
    for t in reversed(range(len(g.edges))):
        a,b=g.edges[t]
        tmp=np.zeros(g.sizes[t],np.int64)
        live=g.prefix[t][a]>0
        np.add.at(tmp,a[live],count[b[live]])
        count=tmp
        mass[t]=g.prefix[t]*count
    counts=[]
    for q in tiles:
        n=np.zeros(q.patterns,np.int64)
        np.add.at(n,q.code,mass[q.frame])
        counts.append(n)
    return counts


def select(g,compatible,p,books,b):
    """Return the best robust tile, every robust total and worst deadlines."""
    f=frequencies(g,compatible,p.tiles)
    values=[]
    floor=[]
    for scores,(_,d),post in zip(f,books,p.deadlines):
        assert int(scores.sum())==p.mass
        low=guaranteed(d,post,b)
        floor.append(low)
        hit=scores>0
        values.append(int(scores[hit]@(low[hit]-p.base).sum(axis=1)))
    j=int(np.argmax(values)) if any(values) else -1
    return j,np.array(values),floor


def outcomes(words):
    """Explicit enumeration of each live word with zero or one flip."""
    variants=np.r_[np.zeros((1,words.shape[1]),bool),np.eye(words.shape[1],dtype=bool)]
    perturbed=words[:,None,:]^variants[None,:,:]
    flat=perturbed.reshape(-1,words.shape[1])
    _,id_=np.unique(np.packbits(flat,axis=1),axis=0,return_inverse=True)
    return id_.reshape(len(words),-1)


def explicit_one(table,post):
    """Aggregate all clean patterns that can produce each reading."""
    n=int(table.max())+1
    ids=table.ravel()
    result=minimum(np.repeat(post,table.shape[1],axis=0),ids,n)
    lower=result[table].min(axis=1)
    upper=result[table].max(axis=1)
    # The nominal verifier accepts only readings equal to clean words.
    exact=minimum(post,table[:,0],n)[table]
    unsafe=np.where(exact==INF,0,exact).max(axis=1)
    return lower,upper,unsafe


def inspect(s):
    stats=Counter()
    tiles=tuple(sorted(s.tiles,key=lambda q:q.order()))
    if not tiles:
        return stats  # a group with no address cannot contribute a gain
    books=[codebook(q) for q in tiles]
    flips=[outcomes(words) for words,_ in books]
    supports=possible_sets(s,tiles)
    current=s.now[s.sessions[:,-1]]
    for label in np.unique(s.now):
        mask=s.now==label
        ids=np.flatnonzero(mask)
        if np.all(s.cut[ids]==s.cut[ids[0]]):
            continue
        p=plan(s.graph,tiles,mask,s.cut)
        nominal=p.choice['mean']
        ray=coverage_picks(ids,s.cut,supports)['per_ray']
        paths=s.sessions[current==label]
        true=s.cut[paths[:,-1]]
        stats.update(groups=1,candidates=len(tiles))
        # Pre-read computations have no access to the realized trajectories.
        outputs=[select(s.graph,mask,p,books,b) for b in (0,1,2)]
        np.testing.assert_array_equal(outputs[0][1],p.totals)
        for b,(best,scores,_) in enumerate(outputs):
            assert best<0 or nominal>=0
            stats.update({f'best{b}':int(scores[best]) if best>=0 else 0,
                          f'mean{b}':int(scores[nominal]) if nominal>=0 else 0,
                          f'ray{b}':int(scores[ray]) if ray>=0 else 0,
                          f'reads{b}':len(paths) if best>=0 else 0,
                          f'rerank{b}':int(best>=0 and best!=nominal),
                          f'strict{b}':int(best>=0 and scores[best]>scores[nominal])})
        # Follow-up after the b=1 stress test. Keep the radius-one verifier
        # fixed. Compare clean-return gain and a one-flip guarantee on a
        # common trigger, including ties among zero-guarantee addresses.
        clean_gains=[]
        for j,q in enumerate(tiles):
            lower,upper,unsafe=explicit_one(flips[j],p.deadlines[j])
            code=q.code[paths[:,q.frame]]
            lo=lower[code]
            np.testing.assert_array_equal(lo,outputs[1][2][j][code])
            assert np.all(upper[code]<=true)
            assert int((lo-p.base).sum())==outputs[1][1][j]
            clean=np.where(books[j][1][:,:,None]<=1,p.deadlines[j][None,:,:],INF).min(axis=1)
            clean_gains.append(int((clean[code]-p.base).sum()))
            if j==nominal:
                stats.update(exposed=int(np.maximum(unsafe[code]-true,0).sum()),
                             blocked=int((81-true).sum()),true_eligible=int((true-p.base).sum()))
                stats['clean_with_b1']+=clean_gains[j]
        if nominal>=0:
            q1,guarantee,_=outputs[1]
            best_clean=max(range(len(tiles)),key=lambda i:(clean_gains[i],guarantee[i]))
            hedge=max(range(len(tiles)),key=lambda i:(guarantee[i],clean_gains[i]))
            assert guarantee[hedge]==guarantee.max()
            assert all(x<=y for x,y in zip(guarantee,clean_gains))
            stats.update(best1_clean=clean_gains[q1] if q1>=0 else 0,
                         clean_optimal=clean_gains[best_clean],clean_guarantee=int(guarantee[best_clean]),
                         hedge_clean=clean_gains[hedge],hedge_guarantee=int(guarantee[hedge]),
                         hedge_disagree=int(best_clean!=hedge),hedge_cost=clean_gains[best_clean]-clean_gains[hedge])
            for w in (1,2,5,8,9):
                j=max(range(len(tiles)),key=lambda i:((10-w)*clean_gains[i]+w*int(guarantee[i]),clean_gains[i]))
                stats.update({f'hedge{w}_clean':clean_gains[j],f'hedge{w}_guarantee':int(guarantee[j])})
    return stats


def summarize(table):
    for name in ('bowl1','bowl2','cartons','plane'):
        sel=[r for r in table if r['scene']==name]
        x=Counter()
        for row in sel:
            x.update({k:int(v) for k,v in row.items() if k not in ('scene','block')})
        gap=next(r for r in records(DATA/'gaps.csv') if r['scene']==name)
        den=int(gap['eligible'])
        assert x['mean0']==x['best0']==int(gap['mean'])
        assert x['ray0']==int(gap['per_ray'])
        assert x['best0']>=x['best1']>=x['best2']>=0
        print(name,'denominator',den,dict(x))
        print('percent',[(k,round(100*x[k]/den,3)) for k in
                        ('ray1','mean1','best1','mean2','best2','clean_with_b1')],flush=True)


def run():
    rows=[]
    for fn in (bowl,cartons,plane):
        totals=defaultdict(Counter)
        for s in fn():
            totals[s.family,s.block].update(inspect(s))
        for (name,block),c in totals.items():
            rows.append(dict(scene=name,block=block,**c))
        print('Done',fn.__name__,flush=True)
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--report',action='store_true')
    args=parser.parse_args()
    file=DATA/'bit_errors.csv'
    if args.report:
        summarize(list(records(file)))
    else:
        data=run()
        summarize(data)
        check_csv(file,data,args.write)
