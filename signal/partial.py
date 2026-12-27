"""Codes that preserve a motion decision under any subset of returned tiles.

An absent reply keeps its preview-only predicate. At each end of each
route the preview passes through min(expiry) over the local support. For
a code used before the preview, take the minimum inside each preview class.
"""
from window import _intersect, Edge
from winners import partition


def worst(x, groups):
    lo = {}
    for q, v in zip(groups,x,strict=True):
        lo[q] = min(lo.get(q,v),v)
    return tuple(lo[q] for q in groups)


def absent(edges, groups):
    """At site i the receiver knows q_i even when z_i is absent."""
    return [Edge(e.rank,worst(e.left,groups[i]),worst(e.right,groups[i+1]))
            for i,e in enumerate(edges)]


def signature(n, edges, fallback, cap=2):
    """At most cap replies, with known erasure addresses and clock menu.

    The algorithm assumes a common preview. Two replies suffice to
    witness every change. See before() for pre-preview encoders.
    """
    if cap < 0 or len(n) != len(edges)+1 or min(n)<1:
        raise ValueError("cap or chain")
    if len({e.rank for e in edges} | {fallback}) != len(n):
        raise ValueError("ranks")
    marks = [[[-1,-1] for _ in range(k)] for k in n]
    guaranteed = -1
    rivals = [[-1]*k for k in n]
    for i in sorted(range(len(edges)), key=lambda j: edges[j].rank):
        e = edges[i]
        if e.rank >= fallback or not cap:
            break
        if len(e.left)!=n[i] or len(e.right)!=n[i+1]:
            raise ValueError("lengths")
        spans = []
        for j,own in ((i,e.left),(i+1,e.right)):
            spans.append([(max(guaranteed,h)+1,v) for h,v in zip(rivals[j],own)])
        for j,o in ((0,1),(1,0)):
            peer = spans[o] if cap>=2 else [(-1,min((e.left,e.right)[o]))]
            for z,k in enumerate(_intersect(spans[j],peer)):
                marks[i+j][z][o] = k
        # From here, e is a better rival for all remaining candidates.
        lo,hi = min(e.left),min(e.right)
        guaranteed = max(guaranteed,min(lo,hi))
        for j,own,m in ((i,e.left,hi),(i+1,e.right,lo)):
            rivals[j] = [max(a,min(v,m)) for a,v in zip(rivals[j],own)]
    return tuple(tuple(map(tuple,t)) for t in marks)


def code(n, edges, fallback, cap=2):
    return tuple(map(partition,signature(n,edges,fallback,cap=cap)))


def before(n, edges, fallback, previews):
    """All erasure masks. Augment each site by one absence per preview.

    Output tags for present symbols only. For fixed q, two old symbols
    conflict iff those tags differ. Feed this result to compile_fields().
    """
    from sweep import code as complete
    m = tuple(k+len(set(q)) for k,q in zip(n,previews,strict=True))
    def grow(v,q):
        low = worst(v,q)
        return tuple(v)+tuple(dict(zip(q,low)).values())
    both = [Edge(e.rank,grow(e.left,previews[i]),grow(e.right,previews[i+1]))
            for i,e in enumerate(edges)]
    tags = complete(m,both,fallback)
    return tuple(row[:k] for row,k in zip(tags,n))


def select(edges, missing, mask):
    return [Edge(e.rank, e.left if mask>>i&1 else a.left,
                 e.right if mask>>(i+1)&1 else a.right)
            for i,(e,a) in enumerate(zip(edges,missing,strict=True))]
