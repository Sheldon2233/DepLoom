"""Mean-only competitors with equal decision outputs. No realized history.

Report setup and query separately. The precomputed index is a matrix of path
multiplicities from each address pattern to each terminal state. This is a
strong alternative for repeated observations under fixed calibration.
"""
import argparse
import csv
import platform
from time import perf_counter_ns
import numpy as np
from envelope import minimum,plan
from fixtures import DATA,plane,Graph,enumerate_paths
from timing import case


def by_graph(g,tiles,current,cut):
    """Mean only. Reuse prefix counts and the predicted outcome codebook."""
    base=cut[current].min(axis=0)
    count=current.astype(np.int64)
    last=np.where(current[:,None],cut,1_000_000)
    totals=np.zeros(len(tiles),dtype=np.int64)
    layers=[[] for _ in g.edges]
    for j,q in enumerate(tiles):
        layers[q.frame].append((j,q))
    for t in reversed(range(len(g.edges))):
        a,b=g.edges[t]
        nxt=np.zeros(g.sizes[t],np.int64)
        np.add.at(nxt,a,count[b])
        count=nxt
        last=minimum(last[b],a,g.sizes[t])
        weight=g.prefix[t]*count
        for j,q in layers[t]:
            floor=minimum(last,q.code,q.patterns)
            totals[j]=weight@(floor[q.code]-base).sum(axis=1)
    return totals


def by_list(ids,labels,bins,cut):
    """Give the enumeration all compatible walks and per-tile labels."""
    base=cut[ids].min(axis=0)
    end=cut[ids]
    vals=[]
    for code,n in zip(labels,bins):
        floor=minimum(end,code,n)
        freq=np.bincount(code,minlength=n)
        vals.append(freq@(floor-base).sum(axis=1))
    return np.array(vals)


def make_index(g,tiles):
    # Suffix paths ending at each terminal. This fixture uses a uniform
    # initial state. All products and counts are small enough for int64.
    paths=np.eye(g.sizes[-1],dtype=np.int64)
    out=[None]*len(tiles)
    for t in reversed(range(len(g.edges))):
        a,b=g.edges[t]
        new=np.zeros((g.sizes[t],g.sizes[-1]),np.int64)
        np.add.at(new,a,paths[b])
        paths=new
        joint=g.prefix[t][:,None]*paths
        for i,q in enumerate(tiles):
            if q.frame==t:
                mat=np.zeros((q.patterns,g.sizes[-1]),np.int64)
                np.add.at(mat,q.code,joint)
                out[i]=mat
    stack=np.ascontiguousarray(np.vstack(out).T)
    return stack,np.cumsum([0]+[q.patterns for q in tiles[:-1]])


def by_index(saved,current,cut):
    table,start=saved
    mass=table[current]
    end=cut[current]
    lower=end.min(axis=0)
    freq=mass.sum(axis=0)
    gain=np.zeros(len(freq),np.int64)
    live=mass>0
    for i in range(end.shape[1]):
        gain+=np.where(live,end[:,i,None],81).min(axis=0)-lower[i]
    return np.add.reduceat(freq*gain,start)


def profile(s,group,loops,rng):
    current=s.now==group
    g=s.graph
    tiles=s.tiles
    ids=s.sessions[current[s.sessions[:,-1]]]
    cut=s.cut
    assert g.prefix[-1].sum()<10**10
    assert all((p>0).all() for p in g.prefix)
    def encode():
        return [q.code[ids[:,q.frame]] for q in tiles]
    bins=[q.patterns for q in tiles]
    codes=encode()
    target=plan(g,tiles,current,cut).totals
    saved=make_index(g,tiles)
    terminals=ids[:,-1]
    trials={
        'graph_mean':lambda:by_graph(g,tiles,current,cut),
        'indexed_mean':lambda:by_index(saved,current,cut),
        'list_mean':lambda:by_list(terminals,codes,bins,cut),
        'graph_all':lambda:plan(g,tiles,current,cut).totals,
    }
    for fn in trials.values():
        np.testing.assert_array_equal(fn(),target)
    trials['make_index']=lambda:make_index(g,tiles)
    trials['encode_paths']=encode
    reps={name:loops for name in trials}
    reps['make_index']=1
    logs={k:[] for k in trials}
    for _ in range(9):
        for name in rng.permutation(list(trials)):
            count=reps[name]
            fn=trials[name]
            start=perf_counter_ns()
            for _ in range(count):
                fn()
            logs[name].append((perf_counter_ns()-start)/count/1000)
    for name,samples in logs.items():
        yield dict(config=s.config,label=int(group),paths=len(ids),tiles=len(tiles),
                   live=int(current.sum()),index_bytes=sum(v.nbytes for v in saved),
                   code_bytes=sum(v.nbytes for v in codes),method=name,loops=reps[name],
                   median_us=round(float(np.median(samples)),3),
                   **{f'batch{j}_us':round(x,3) for j,x in enumerate(samples)})


def run():
    from types import SimpleNamespace
    rng=np.random.default_rng(55089)
    rows=[]
    # A single reference view per camera. Hold approach and phase fixed.
    for s in plane():
        if not s.config.endswith('_0_0'):
            continue
        s.tiles=tuple(sorted(s.tiles,key=lambda q:q.order()))
        group=np.bincount(s.now[s.sessions[:,-1]]).argmax()
        rows.extend(profile(s,group,5,rng))
    assert len(rows)==144
    for name in dict.fromkeys(r['method'] for r in rows):
        vals=[r['median_us'] for r in rows if r['method']==name]
        print(name,np.percentile(vals,[25,50,75]),flush=True)
    for depth in (1,2,3,4,5,6):
        g,make,current,cut=case(depth)
        s=SimpleNamespace(config='depth_'+str(depth),now=current.astype(int),sessions=enumerate_paths(g),
                          tiles=make(),graph=g,cut=cut)
        case_rows=list(profile(s,1,max(1,8//(depth**2)),rng))
        rows.extend(case_rows)
        print(depth,[r['median_us'] for r in case_rows],flush=True)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',action='store_true')
    opts=p.parse_args()
    print(platform.system(),platform.python_version(),np.__version__)
    data=run()
    if opts.save:
        with (DATA/'speed.csv').open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,list(data[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(data)
