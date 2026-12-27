"""Independent one-shot messages for selecting a route on a chain.

Ranks are unique and smaller is better. A route is a conjunction of one
local predicate at each end of an edge. A final constant action is feasible.
Work with all supported symbols, never with the realized symbols of peers.
"""
from dataclasses import dataclass
from itertools import product
from math import prod


@dataclass(frozen=True)
class Route:
    rank: int
    left: tuple
    right: tuple


def partition(keys):
    """Stable class IDs in local symbol order."""
    ids = {}
    return tuple(ids.setdefault(k, len(ids)) for k in keys)


def bits(k):
    if k < 1:
        raise ValueError("empty alphabet")
    return (k - 1).bit_length()


def widths(labels):
    return tuple(bits(len(set(x))) for x in labels)


def joint_width(labels):
    """For one central packer of separate class IDs, not separate fields."""
    return bits(prod(len(set(x)) for x in labels))


def best(ts, scene, default):
    return min([default] + [r.rank for i, edge in enumerate(ts) for r in edge
                            if r.left[scene[i]] and r.right[scene[i + 1]]])


def _check(sizes, edges, fallback):
    if not sizes or min(sizes) < 1 or len(edges)+1 != len(sizes):
        raise ValueError("bad chain")
    all_ranks = [fallback]
    for i, edge in enumerate(edges):
        for r in edge:
            if (len(r.left), len(r.right)) != (sizes[i], sizes[i+1]):
                raise ValueError("wrong predicate length")
            all_ranks.append(r.rank)
    if len(all_ranks) != len(set(all_ranks)):
        raise ValueError("use a total order, including ties")


def single(sizes, edges, fallback):
    """Linear pass. Forward values maximize the minimum feasible rank.

    The forward vector at i includes the fallback and the edges to the
    left of i. The backward vector includes only the fallback and edges
    to its right. No other input is needed at the split.
    """
    def push(values, own, other, rank):
        high = max(values)
        avoid = max((v for v, a in zip(values, own) if not a), default=rank)
        blocked = min(high, max(rank, avoid))
        return [blocked if ok else high for ok in other]

    forward = [[fallback]*sizes[0]]
    for r, in edges:
        forward.append(push(forward[-1], r.left, r.right, r.rank))
    backward = [None]*len(sizes)
    backward[-1] = [fallback]*sizes[-1]
    for i in range(len(edges)-1, -1, -1):
        r, = edges[i]
        backward[i] = push(backward[i+1], r.right, r.left, r.rank)

    marks = [[0]*n for n in sizes]
    for i, (r,) in enumerate(edges):
        a = [ok and val > r.rank for ok, val in zip(r.left, forward[i])]
        b = [ok and val > r.rank for ok, val in zip(r.right, backward[i+1])]
        if any(a) and any(b):
            for j, ok in enumerate(a):
                if ok:
                    marks[i][j] |= 2
            for j, ok in enumerate(b):
                if ok:
                    marks[i+1][j] |= 1
    return marks


def parallel(sizes, edges, fallback):
    """Several AND routes can compete on a single pair of sites."""
    tables = []
    for i, edge in enumerate(edges):
        table = [[fallback]*sizes[i+1] for _ in range(sizes[i])]
        for r in sorted(edge, key=lambda r: -r.rank):
            if r.rank >= fallback:
                continue
            for a, left in enumerate(r.left):
                if left:
                    for b, right in enumerate(r.right):
                        if right:
                            table[a][b] = r.rank
        tables.append(table)
    f = [[fallback]*sizes[0]]
    for edge in tables:
        f.append([max(map(min, f[-1], col)) for col in zip(*edge)])
    marks = [[set() for _ in range(n)] for n in sizes]
    back = [fallback]*sizes[-1]
    for i in range(len(tables)-1, -1, -1):
        before = []
        for a, row in enumerate(tables[i]):
            before.append(max(map(min, row, back)))
            for b, r in enumerate(row):
                if r < min(f[i][a], back[b]):
                    marks[i][a].add(r)
                    marks[i+1][b].add(r)
        back = before
    return [[tuple(sorted(z)) for z in edge] for edge in marks]


def labels(sizes, menus, fallback, method="winner"):
    """Code for all dispatches. Each menu is a list of edge-tuples."""
    menus = list(menus)
    if not menus:
        raise ValueError("empty dispatch menu")
    keys = [[[] for _ in range(m)] for m in sizes]
    for edges in menus:
        _check(sizes, edges, fallback)
        if method == "winner":
            marks = (single if all(len(e) == 1 for e in edges)
                     else parallel)(sizes, edges, fallback)
        elif method == "side":
            marks = [[[] for _ in range(n)] for n in sizes]
            for i, edge in enumerate(edges):
                for r in edge:
                    for j, side in ((i, r.left), (i+1, r.right)):
                        for a, ok in enumerate(side):
                            marks[j][a].append(bool(ok))
            marks = [[tuple(a) for a in row] for row in marks]
        else:
            raise ValueError(method)
        for histories, flags in zip(keys, marks):
            for history, flag in zip(histories, flags):
                history.append(flag)
    return tuple(partition(map(tuple, row)) for row in keys)


def representative(code):
    """Use any common class member at the decoder."""
    return tuple(tuple(row.index(a) for a in row) for row in code)


def brute(sizes, menus, fallback):
    """Independent definition. Compare the winner in every context."""
    grid = list(product(*(range(n) for n in sizes)))
    f = {x: tuple(best(e, x, fallback) for e in menus) for x in grid}
    out = []
    for i, n in enumerate(sizes):
        signatures = [[] for _ in range(n)]
        for x in grid:
            signatures[x[i]].append(f[x])
        out.append(partition(map(tuple, signatures)))
    return tuple(out)


def pack(code, symbols):
    """Little-endian fixed fields. The public codebook gives the widths."""
    word = shift = 0
    for row, symbol, w in zip(code, symbols, widths(code), strict=True):
        word |= row[symbol] << shift
        shift += w
    return word.to_bytes((shift + 7)//8, "little")


def unpack(code, packet):
    """Return a representative tuple. A malformed field is an error."""
    word = int.from_bytes(packet, "little")
    size = widths(code)
    if len(packet) != (sum(size)+7)//8 or word >> sum(size):
        raise ValueError("length or padding")
    out = []
    for row, w in zip(code, size):
        out.append(row.index(word & ((1 << w)-1)))
        word >>= w
    return tuple(out)
