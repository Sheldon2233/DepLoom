"""Exact deterministic one-read selection on a finite, layered motion graph.

Only public geometry, a current compatibility mask, and model-predicted outputs
enter plan(). No realized history or acquired historical bit is an input.
A larger deadline means that more dispatch times pass. Deadlines must be
clipped to a common range of consecutive integer request times.
"""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Tile:
    frame: int
    name: str
    bits: np.ndarray    # row per state at this exposure, column per visible ray
    code: np.ndarray    # dense integer ID for each different row
    patterns: int

    @classmethod
    def make(cls, frame, name, bits):
        bits = np.asarray(bits, bool)
        if bits.ndim != 2 or not bits.shape[1]:
            raise ValueError("An address must have at least one visible ray")
        rows, ids = np.unique(np.packbits(bits, axis=1), axis=0, return_inverse=True)
        return cls(frame, name, bits, ids.ravel(), len(rows))

    def order(self):
        return -self.frame, self.bits.shape[1], self.name


@dataclass(frozen=True)
class Graph:
    sizes: tuple
    edges: tuple         # one pair of aligned predecessor/successor indices per step
    prefix: tuple        # number of paths arriving at each node, including that node

    @classmethod
    def make(cls, sizes, edges):
        sizes = tuple(map(int, sizes))
        if len(sizes) < 2 or min(sizes) < 1 or len(edges) + 1 != len(sizes):
            raise ValueError("Expected one edge layer per transition")
        prefix = [np.ones(sizes[0], dtype=np.int64)]
        checked = []
        for t, (u, v) in enumerate(edges):
            u, v = np.asarray(u, dtype=np.intp), np.asarray(v, dtype=np.intp)
            if u.ndim != 1 or u.shape != v.shape or not len(u):
                raise ValueError("Bad transition layer")
            if min(u.min(), v.min()) < 0 or u.max() >= sizes[t] or v.max() >= sizes[t+1]:
                raise ValueError("Edge endpoint out of range")
            if np.unique(u * sizes[t+1] + v).size != len(u):
                raise ValueError("Duplicate edges would change the prior")
            bound = int(prefix[-1].max()) * int(np.bincount(v).max())
            if bound > np.iinfo(np.int64).max:
                raise OverflowError("Use shorter chains or arbitrary precision")
            c = np.zeros(sizes[t+1], dtype=np.int64)
            np.add.at(c, v, prefix[-1][u])
            prefix.append(c)
            checked.append((u, v))
        return cls(sizes, tuple(checked), tuple(prefix))


@dataclass
class Plan:
    tiles: tuple
    base: np.ndarray
    mass: int
    deadlines: list    # full-tile posterior first failures indexed by return code
    totals: np.ndarray
    loss: np.ndarray   # worst loss against a history-informed single address
    choice: dict       # -1 denotes skip
    local: tuple       # nodewise best for each path and for the shared choice

    def verify(self, address, observed):
        """Return the common lower deadlines after a complete tile read.

        An off-model pattern has no authorization. The caller must handle None
        as a wait, including when the requested set of times is empty.
        """
        if address == -1:
            return self.base
        q = self.tiles[address]
        observed = np.asarray(observed)
        if observed.shape != (q.bits.shape[1],) or not np.isin(observed, (0, 1)).all():
            return None
        hit = np.flatnonzero((q.bits == observed).all(axis=1))
        if not len(hit):
            return None
        a = self.deadlines[address][q.code[hit[0]]]
        return None if a[0] == INF else a


INF = np.iinfo(np.int32).max


def minimum(table, index, n):
    dst = np.full((n, table.shape[1]), INF, dtype=np.int32)
    for k in range(table.shape[1]):
        np.minimum.at(dst[:, k], index, table[:, k])
    return dst


def plan(graph, tiles, compatible, cut):
    """Uniform over compatible paths. Tie order is newer, fewer rays, name.

    At equal minimax loss prefer higher mean, then the same address order.
    The balanced rule puts equal weight on nominal and worst-case regret.
    """
    tiles = tuple(sorted(tiles, key=Tile.order))
    cut = np.asarray(cut, dtype=np.int32)
    compatible = np.asarray(compatible, bool)
    n = graph.sizes
    if compatible.shape != (n[-1],) or cut.ndim != 2 or cut.shape[0] != n[-1]:
        raise ValueError("Terminal state count mismatch")
    if cut.min() < 0 or cut.max() >= INF:
        raise ValueError("Deadline out of range")
    terminal = compatible & (graph.prefix[-1] > 0)
    if not terminal.any():
        raise ValueError("Current observation has no compatible history")
    base = cut[terminal].min(axis=0)
    mass = sum(map(int, graph.prefix[-1][terminal]))
    if mass * max(1, int((cut.max(axis=0) - base).sum())) * 2 > np.iinfo(np.int64).max:
        raise OverflowError("Frame statistics exceed int64")
    horizon = len(n) - 1
    count = terminal.astype(np.int64)
    ends = np.where(terminal[:, None], cut, INF)
    groups = [[] for _ in n]
    for j, tile in enumerate(tiles):
        if not (0 <= tile.frame < horizon and len(tile.code) == n[tile.frame]):
            raise ValueError("A candidate must describe a complete historical state layer")
        groups[tile.frame].append(j)
    gain = [None] * len(tiles)
    verify = [None] * len(tiles)
    totals = np.zeros(len(tiles), dtype=np.int64)
    maxima = [np.zeros((size,cut.shape[1]+1),dtype=np.int64) for size in n]
    local = [z[:,-1] for z in maxima]
    live = [None] * horizon
    # Backward pass for compatible suffix counts and tight lower deadlines.
    for t in reversed(range(horizon)):
        u, v = graph.edges[t]
        count2 = np.zeros(n[t], dtype=np.int64)
        # Ignore nodes with no possible prefix, including during propagation.
        valid = graph.prefix[t][u] > 0
        np.add.at(count2, u[valid], count[v[valid]])
        count = count2
        ends = minimum(ends[v], u, n[t])
        live[t] = count > 0
        ends[~live[t]] = INF
        weight = graph.prefix[t] * count
        for j in groups[t]:
            q = tiles[j]
            d = minimum(ends, q.code, q.patterns)
            verify[j] = d
            durations = d[q.code].astype(np.int64)-base
            durations[~live[t]] = 0
            np.maximum(maxima[t][:,:-1],durations,out=maxima[t][:,:-1])
            g = durations.sum(axis=1)
            gain[j] = g
            totals[j] = weight @ g
            np.maximum(local[t], g, out=local[t])
    # The best alternative can occur before, at, or after the chosen layer.
    # Keep the largest local gain on each feasible prefix and suffix.
    peak = [a.copy() for a in local]
    for t, (u, v) in enumerate(graph.edges):
        np.maximum.at(peak[t+1], v, peak[t][u])
    right = local[-1].copy()
    loss = np.zeros_like(totals)
    for t in reversed(range(horizon)):
        u, v = graph.edges[t]
        further = local[t].copy()
        np.maximum.at(further, u, right[v])
        right = further
        rival = np.maximum(peak[t], right)
        for j in groups[t]:
            loss[j] = (rival[live[t]] - gain[j][live[t]]).max()
    picks = {'mean': -1, 'balanced': -1, 'minimax': -1}
    if totals.any():
        picks['mean'] = int(totals.argmax())
        picks['balanced'] = min(range(len(tiles)), key=lambda i: (mass*loss[i]-totals[i], -totals[i], i))
        picks['minimax'] = min(range(len(tiles)), key=lambda i: (loss[i], -totals[i], i))
    return Plan(tiles, base, mass, verify, totals, loss, picks, tuple(maxima))


def hindsight(graph, compatible, result):
    """Count how much an observer who knew the history could recover.

    With shared selection, take the maximal SUM over motion axes. For a
    separate address per request, sum the axis-wise maxima: each outcome
    allows a prefix of the as-yet unresolved dispatch times. For each
    threshold, count paths that never reach it. Use distinct levels only.
    """
    terminal = np.asarray(compatible,bool)
    all_values=[]
    for col in range(result.local[0].shape[1]):
        gains = [m[:,col] for m in result.local]
        levels = np.unique(np.concatenate(gains))
        total = last = 0
        for level in map(int,levels[levels>0]):
            counts=(gains[0]<level).astype(np.int64)
            for t,(u,v) in enumerate(graph.edges):
                new=np.zeros(graph.sizes[t+1],np.int64)
                np.add.at(new,v,counts[u])
                new[gains[t+1]>=level]=0
                counts=new
            hit = result.mass-int(counts[terminal].sum())
            total += (level-last)*hit
            last=level
        all_values.append(total)
    return all_values[-1],sum(all_values[:-1])
