"""An exact conditional second read on a layered graph for one known motion.

Assume the current minimum fails at service start. For each possible first
tile response, either release immediately or restrict that layer and rerun
the one-read solver at the second deadline, excluding the acquired tile.
Discard branches that cannot beat an already completed policy.
"""
from dataclasses import dataclass
import argparse
from collections import Counter
import numpy as np
from fixtures import DATA,plane
from envelope import Graph,INF,plan
from compare import check_csv
from budget import group,TAU


@dataclass
class Tree:
    first: int
    follow: dict
    paths: int
    released: int
    reads: int
    counters: Counter

    def execute(self, acquire):
        """acquire(index) returns a measured bit vector, using sorted indices.

        Only a visited address reaches this callback. A missing or
        inconsistent vector, including a correct-looking impossible code,
        causes a wait. Result is (release, number of acquired tiles).
        """
        if self.first<0:
            return False,0
        def read(i):
            response=acquire(i)
            if response is None:
                return None
            values=np.asarray(response)
            if values.ndim!=1 or not np.isin(values,(0,1)).all():
                return None
            return tuple(values)
        bits=read(self.first)
        if bits not in self.follow:
            return False,1
        immediate,j,allowed=self.follow[bits]
        if j<0:
            return immediate,1
        return read(j) in allowed,2


def subgraph(g,t,m):
    edges=list(g.edges)
    for k in range(max(0,t-1),t+1):
        a,b=edges[k]
        valid=m[b if k<t else a]
        edges[k]=(a[valid],b[valid])
    return Graph.make(g.sizes,edges)


def solve(graph,tiles,current,cut,h1,h2):
    """Both h1 and h2 are integer dispatch times. Ties prefer fewer reads."""
    if h2<h1 or np.min(cut[current])>h1:
        raise ValueError('Use a currently blocked request with ordered deadlines')
    p=plan(graph,tiles,current,cut[:,None])
    tiles=p.tiles
    costs=Counter()
    best=Tree(-1,{},p.mass,0,0,costs)
    for j,q in enumerate(tiles):
        # Precompute path mass for every state at the query layer.
        suffix=np.asarray(current,np.int64)
        maximum=np.where(current,cut,-1)
        for t in range(len(graph.edges)-1,q.frame-1,-1):
            a,b=graph.edges[t]
            x=np.zeros(graph.sizes[t],np.int64)
            high=np.full(len(x),-1)
            valid=graph.prefix[t][a]>0
            np.add.at(x,a[valid],suffix[b[valid]])
            np.maximum.at(high,a,maximum[b])
            suffix,maximum=x,high
        ways=graph.prefix[q.frame]*suffix
        assert int(ways.sum())==p.mass
        other=[i for i in range(len(tiles)) if i!=j]
        blocks=[]
        recovered=0
        follow={}
        for z,lower in enumerate(p.deadlines[j][:,0]):
            if lower==INF:
                continue
            in_bin=(q.code==z)&(ways>0)
            mass=int(ways[in_bin].sum())
            bits=tuple(q.bits[np.flatnonzero(in_bin)[0]])
            costs['outcomes']+=1
            if lower>h1:
                follow[bits]=(True,-1,None)
                recovered+=mass
                costs['first_ok']+=1
            elif np.any(maximum[in_bin]>h2) and other:
                blocks.append((mass,bits,in_bin))
            else:
                costs['no_suffix']+=1
        # Even perfect second evidence cannot release a history ending in
        # a failed state. Counting all paths in unresolved bins is cheaper
        # and gives a valid, possibly loose, upper bound.
        left=sum(x[0] for x in blocks)
        n=p.mass
        for index,(mass,bits,subset) in enumerate(sorted(blocks,key=lambda x:-x[0])):
            if recovered+left<best.released or (recovered+left==best.released and n>=best.reads):
                costs['dominated']+=len(blocks)-index
                break
            left-=mass
            g=subgraph(graph,q.frame,subset)
            result=plan(g,[tiles[i] for i in other],current,(cut[:,None]>h2).astype(int))
            if mass!=result.mass:
                raise AssertionError("Subset weight mismatch")
            costs['solved']+=1
            k=result.choice['mean']
            if k>=0:
                second=tiles[other[k]]
                ok=result.deadlines[k][second.code,0]==1
                follow[bits]=(False,other[k],{tuple(row) for row in second.bits[ok]})
                recovered+=int(result.totals[k])
                n+=mass
        else:
            if (recovered,-n)>(best.released,-best.reads):
                best=Tree(j,follow,p.mass,recovered,n,costs)
    return best


def run(write):
    tau=2
    index=int(np.flatnonzero(TAU==tau)[0])
    cache={}
    table=[]
    totals=Counter()
    for s in plane():
        # Identical current labels and exact pattern rows yield the same tree.
        ids=(s.now.tobytes(),tuple((q.frame,q.name,q.bits.shape,q.bits.tobytes()) for q in s.tiles))
        if ids not in cache:
            stats=Counter()
            labels=s.now[s.sessions[:,-1]]
            tiles=sorted(s.tiles,key=lambda q:q.order())
            for label in np.unique(s.now):
                current=s.now==label
                paths=s.sessions[labels==label]
                for i in range(2):
                    cut=s.cut[:,i]
                    if cut[current].min()!=40 or cut[current].max()==40:
                        continue
                    tree=solve(s.graph,tiles,current,cut,40+tau,40+2*tau)
                    codes=np.stack([q.code[paths[:,q.frame]] for q in tiles])
                    oracle=group(codes,cut[paths[:,-1]])
                    assert tree.released==oracle['adaptive'][index]
                    assert tree.reads==oracle['adaptive_tiles'][index]
                    # Execute once per distinct history of responses.
                    unique,ix,weights=np.unique(codes.T,axis=0,return_index=True,return_counts=True)
                    yes=reads=0
                    for walk,n in zip(paths[ix],weights):
                        def acquire(k):
                            q=tiles[k]
                            return q.bits[walk[q.frame]]
                        go,fee=tree.execute(acquire)
                        yes+=int(go*n)
                        reads+=int(fee*n)
                    assert (yes,reads)==(tree.released,tree.reads)
                    stats.update(groups=1,addresses=len(tiles),mass=tree.paths,releases=yes,reads=reads)
                    stats.update(tree.counters)
            cache[ids]=stats
        row=cache[ids]
        totals.update(row)
        table.append(dict(config=s.config,**row))
    print('tau',tau,dict(totals))
    assert totals['outcomes']==sum(totals[k] for k in ('first_ok','no_suffix','dominated','solved'))
    check_csv(DATA/'trees.csv',table,write)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    run(parser.parse_args().write)
