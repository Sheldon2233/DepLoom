"""Minimum separate fixed-field messages over a menu of launch times.

The slot indices are 0,...,K-1 and -1 means never. The input gives the last
slot at which each local predicate passes. Ranks form a strict total order.
A sender knows the public table, its own symbol and no peer symbols.
"""
from dataclasses import dataclass
from bisect import bisect_right
from winners import Route, partition


@dataclass(frozen=True)
class Edge:
    rank: int
    left: tuple
    right: tuple


def index_edges(edges, slots):
    """Map last physical times to indices, including nonuniform menus."""
    if not slots or any(a >= b for a, b in zip(slots, slots[1:])):
        raise ValueError("expected strictly increasing launch times")
    def convert(values):
        return tuple(bisect_right(slots, x)-1 for x in values)
    return [Edge(e.rank, convert(e.left), convert(e.right)) for e in edges]


def snapshot(edges, slot):
    return [(Route(e.rank, tuple(x >= slot for x in e.left),
                   tuple(x >= slot for x in e.right)),) for e in edges]


def reverse(e):
    return Edge(e.rank, e.right, e.left)


def _block(edges, rank, n):
    """Minimum last slot of any better rival, fixing the final symbol.

    The final vector after crossing an edge has the form
        min(C, max(B, e.right[z])).
    One scalar pass per edge is enough. Missing edges reset dependence.
    """
    cost = [-1]*(len(edges[0].left) if edges else n)
    for e in edges:
        b = min(cost)
        if e.rank < rank:
            c = min(map(max, cost, e.left))
            cost = [min(c, max(b, u)) for u in e.right]
        else:
            cost = [b]*len(e.right)
    return cost


def _intersect(own, other):
    """Last live slot in [first,last] intersected with a union of intervals."""
    spans = sorted((lo, hi) for lo, hi in other if hi >= lo)
    starts = []
    furthest = []
    high = -1
    for lo, hi in spans:
        high = max(high, hi)
        starts.append(lo)
        furthest.append(high)
    for lo, hi in own:
        j = bisect_right(starts, hi)-1
        last = min(hi, furthest[j]) if j >= 0 else -1
        yield last if last >= lo else -1


def signature(n, edges, fallback):
    """Last attainable winning slot per incident action, no clock loop."""
    if len(n) != len(edges)+1 or min(n) < 1:
        raise ValueError("chain")
    if len({e.rank for e in edges} | {fallback}) != len(n):
        raise ValueError("ranks")
    for i, e in enumerate(edges):
        if len(e.left) != n[i] or len(e.right) != n[i+1]:
            raise ValueError("lengths")
    marks = [[[-1, -1] for _ in range(k)] for k in n]
    for i, edge in enumerate(edges):
        r = edge.rank
        if r >= fallback:
            continue
        lower = _block(edges[:i], r, n[i])
        upper = _block([reverse(x) for x in reversed(edges[i+1:])], r, n[i+1])
        a = [(d+1, e) for d, e in zip(lower, edge.left)]
        b = [(d+1, e) for d, e in zip(upper, edge.right)]
        for z, k in enumerate(_intersect(a, b)):
            marks[i][z][1] = k
        for z, k in enumerate(_intersect(b, a)):
            marks[i+1][z][0] = k
    return tuple(tuple(map(tuple, t)) for t in marks)


def code(n, edges, fallback):
    return tuple(map(partition, signature(n, edges, fallback)))


def decode(edges, fallback, symbols, slot):
    return min([fallback]+[r.rank for i, r in enumerate(edges)
                           if min(r.left[symbols[i]], r.right[symbols[i+1]]) >= slot])


def direct(n, edges):
    rows = [[[-1, -1] for _ in range(k)] for k in n]
    for i, e in enumerate(edges):
        for j, x in enumerate(e.left):
            rows[i][j][1] = x
        for j, x in enumerate(e.right):
            rows[i+1][j][0] = x
    return tuple(partition(map(tuple, r)) for r in rows)
