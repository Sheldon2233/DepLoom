"""CPU cost breakdown. Run separately from correctness tests.

Inputs are resident in process memory. One payload is an exact binary
measurement vector, encoded as a little-endian integer. Both methods see
the same bytes and precomputed geometry. No artificial sleep is timed.
"""
import argparse
import csv
import platform
from statistics import median
from time import perf_counter_ns
import numpy as np

from fixtures import DATA, plane, Graph, enumerate_paths
from envelope import Tile, plan, minimum, hindsight


def timing(f, loops, samples=11):
    for _ in range(2):
        f()
    times=[]
    for _ in range(samples):
        start=perf_counter_ns()
        for _ in range(loops):
            f()
        times.append((perf_counter_ns()-start)/loops/1000)
    return times


def case(steps):
    # Configuration 1_0_0 has three visible tiles at each historical frame.
    # Repeat the oldest visibility layer for a longer history.
    s = next(x for x in plane() if x.config=='1_0_0')
    n=len(s.cut)
    edges=(s.graph.edges[0],)*steps
    graph=Graph.make((n,)*(steps+1),edges)
    group = s.now==np.bincount(s.now).argmax()
    def build():
        return tuple(sorted([Tile.make(t,q.name,q.bits) for t in range(steps)
                     for q in s.tiles if q.frame==max(0, t+3-steps)],key=Tile.order))
    return graph,build,group,s.cut


def enumerated(tiles,walks,cut):
    # Give the baseline compatible paths and predicted pattern codes for free.
    end=cut[walks[:,-1]]
    base=end.min(axis=0)
    gains=[]
    for q in tiles:
        code=q.code[walks[:,q.frame]]
        post=minimum(end,code,q.patterns)
        gains.append((post[code]-base).sum(axis=1,dtype=np.int64))
    a=np.stack(gains,axis=0)
    return a.sum(axis=1), (a.max(axis=0)-a).max(axis=1)


def payload(q):
    coeff=2**np.arange(q.bits.shape[1])
    return q.bits.astype(int)@coeff


def prepare(graph,tiles,current,cut):
    """In-memory addresses, response lookup for the winner and stream reader."""
    p=plan(graph,tiles,current,cut)
    x=p.choice['mean']
    assert x>=0
    bitmaps=[payload(q) for q in tiles]
    lookup={int(z):p.deadlines[x][c] for z,c in zip(bitmaps[x],tiles[x].code)}
    # A stationary trajectory, chosen from the middle of this current signature.
    ids=np.flatnonzero(current)
    y=ids[len(ids)//2]
    storage=[memoryview(int(a[y]).to_bytes(2,'little')) for a in bitmaps]
    def read(i):
        return int.from_bytes(storage[i].tobytes(),'little')
    def selected():
        return lookup[read(x)]
    def all_tiles():
        possible=np.ones(graph.sizes[0],bool)
        for i in range(len(graph.edges)):
            for j,q in enumerate(tiles):
                if q.frame==i:
                    possible &= bitmaps[j]==read(j)
            a,b=graph.edges[i]
            possible=np.bincount(b[possible[a]],minlength=graph.sizes[i+1])>0
        return cut[possible & current].min(axis=0)
    def fresh():
        # Online graph passes and direct bit comparison. No trained value table.
        a=plan(graph,tiles,current,cut)
        j=a.choice['mean']
        q=tiles[j]
        match=np.flatnonzero(bitmaps[j]==read(j))[0]
        return a.deadlines[j][q.code[match]]
    # Batch a contiguous copy as a separate control. Freeze the same
    # pattern dictionary into bytes once for this current signature.
    bulk=memoryview(b''.join(x.tobytes() for x in storage))
    def packed_all():
        return rows_by_bytes[bulk.tobytes()]
    def compiled_all():
        key=tuple(read(i) for i in range(len(tiles)))
        return reference[key]
    reference={}
    if len(graph.edges)<=3:
        paths=enumerate_paths(graph)
        sub=paths[current[paths[:,-1]]]
        for path in sub:
            key=tuple(int(bitmap[path[q.frame]]) for bitmap,q in zip(bitmaps,tiles))
            reference[key]=np.minimum(reference.get(key,cut[path[-1]]),cut[path[-1]])
        rows_by_bytes={b''.join(x.to_bytes(2,'little') for x in key):val for key,val in reference.items()}
        np.testing.assert_array_equal(compiled_all(),all_tiles())
        np.testing.assert_array_equal(packed_all(),all_tiles())
    assert np.all(selected()<=all_tiles())
    np.testing.assert_array_equal(selected(),fresh())
    return selected,all_tiles,fresh,compiled_all,packed_all,len(reference),len(lookup)


def run():
    rows=[]
    for depth in [1,2,3,4,5,6,8,12,16,20]:
        graph,build,current,cut=case(depth)
        tiles=build()
        result=plan(graph,tiles,current,cut)
        assert len(tiles)==depth*3
        query=lambda:plan(graph,tiles,current,cut)
        trials={'graph':(query, max(1,20//depth)), 'group_patterns':(build, max(1,20//depth))}
        patterns=None
        one_keys=None
        if depth<=6:
            paths=enumerate_paths(graph)
            selected=paths[current[paths[:,-1]]]
            assert result.mass==len(selected)
            exhaustive=lambda:enumerated(tiles,selected,cut)
            t,l=exhaustive()
            np.testing.assert_array_equal(t,result.totals)
            np.testing.assert_array_equal(l,result.loss)
            trials['enumerate']=(exhaustive, max(1,20000//len(selected)))
        if depth==3:
            one,all_reads,fresh,memoized,bulk,patterns,one_keys=prepare(graph,tiles,current,cut)
            trials.update(compiled_one=(one,1000), online_all=(all_reads,100),
                          online_one=(fresh,10), compiled_all=(memoized,100), packed_all=(bulk,1000))
        # Additional diagnostic only. Neither selection method needs these ceilings.
        trials['hindsight']=(lambda:hindsight(graph,current,result),1)
        print('depth',depth,'paths',result.mass,'tiles',len(tiles),flush=True)
        for method,(fn,count) in trials.items():
            values=timing(fn,count)
            rows.append(dict(depth=depth,method=method,tiles=len(tiles),paths=result.mass,
                             single_keys=one_keys if one_keys is not None else '',
                             patterns=patterns if patterns is not None else '',
                             loops=count,median_us=round(median(values),3),
                             **{f'batch{j}_us':round(x,3) for j,x in enumerate(values)}))
            print(method,rows[-1]['median_us'],flush=True)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',action='store_true',help="Update the local timing record")
    arg=p.parse_args()
    print(platform.system(),platform.python_version(),np.__version__)
    rows=run()
    if arg.save:
        with (DATA/'timing.csv').open('w',encoding='utf8',newline='') as f:
            out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            out.writeheader()
            out.writerows(rows)
