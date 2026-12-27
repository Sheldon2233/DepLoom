"""Public motion geometry, local observation tables and held-out fixture seeds."""
from functools import lru_cache
from itertools import product
from pathlib import Path
from dataclasses import dataclass
import sys
import numpy as np

FORK = Path(__file__).resolve().parents[1]/"fork"
sys.path.insert(0, str(FORK))
import arm
import confirm
from scene import track, local, cases
from window import Edge
arm.MINIMUM_MS = 160

V15_SEED = 5618491
N = 21
RATES = (1, 2, 4)
SLOTS = (40, 52, 64, 76, 88, 100)
MENUS = {"one": (52,), "six": SLOTS, "all": tuple(range(40,101))}
FRESH = list(product(range(2),range(6),(68,76,84,92,100),
                     (14,26,42,54),(-66,-33,0,33,66)))


def samples(panel):
    if panel == "original":
        for r, tr, phases in confirm.generate():
            yield r, tr, tuple(map(int, phases)), confirm.LAYOUT[r[0]]
        return
    if panel != "fresh":
        raise ValueError(panel)
    for b, layout in enumerate(FRESH):
        scatter, w, p, s, u = layout
        rng = np.random.default_rng([V15_SEED, b, 9])
        erase = rng.choice(5,w,replace=False) if scatter else np.arange(w)+rng.integers(6-w)
        for row, tr, ph in cases([V15_SEED,b],1,N,(p,),(s,),shift=u,disabled=erase):
            yield (b,*row[1:]), track(p)[tr], tuple(map(int,ph)), layout


@dataclass(frozen=True)
class Input:
    pairs: tuple
    x: tuple
    index: dict
    current: tuple
    old: tuple
    by_now: dict
    mass: tuple
    nold: int
    raw: int


@lru_cache(None)
def table(pitch, step, phase, old=2):
    """All possible old IDs, preview IDs, and the corresponding supports."""
    cur, dense, d = local(pitch, step, phase, old)
    pairs = []
    spans = []
    index = {}
    by_now = {}
    mass = []
    for q in sorted(d):
        _, _, rows, ids = d[q]
        lo = len(pairs)
        for z in sorted(ids, key=ids.get):
            a,b,w = rows[ids[z]]
            index[int(z),int(q)] = len(pairs)
            spans.append((int(a), int(b)))
            pairs.append((int(z), int(q)))
            mass.append(w)
        by_now[int(q)] = tuple(range(lo,len(pairs)))
    phase0 = (phase if phase >= 0 else -phase-1) % old
    from scene import inside
    return Input(tuple(pairs), tuple(spans), index, tuple(map(int,cur)),
                 tuple(map(int,dense)), by_now, tuple(mass), len(set(dense)),
                 len(inside(pitch, old, phase0)))


def actual(tr,pitch,cells):
    zq = []
    for loc, obs in zip(tr,cells,strict=True):
        a, b = (int(x)+pitch//2-16 for x in loc[:2])
        zq.append((obs.old[a//2],obs.current[b//2]))
    return tuple(zq)


@lru_cache(None)
def motion(p,u,rate,lift=False):
    (z,y), lanes = arm.options(p,u,4,"outer")
    t = arm.clock(z,y)
    if lift:
        t = min(t, arm.clock(40,0))
    times = [arm.clock(0,v) for v in lanes] + [t]
    # Priority: faster, fallback on exact ties, then lower gap number.
    order = sorted(range(5),key=lambda j:(times[j],-1 if j == 4 else j))
    ranks = tuple(order.index(j) for j in range(5))
    safety = tuple(arm.restriction(v,rate) for v in lanes)
    return ranks, tuple(times[j] for j in order), safety


def make_edges(p,u,rate,domains,lift=False):
    ranks,times,envelope = motion(p,u,rate,lift)
    e = []
    for i in range(4):
        room = 50*p-envelope[i]-1
        # Strict inequality. All terms are hundredths of a millimeter.
        l = tuple((room-100*r)//rate for _,r in domains[i])
        r = tuple((room+100*a)//rate for a,_ in domains[i+1])
        e.append(Edge(ranks[i], l, r))
    return e, ranks[4], times


def oracle(p,u,rate,spans,clock,lift=False):
    ranks, _, env = motion(p,u,rate,lift)
    win = ranks[4]
    for i in range(4):
        if 50*p-100*max(spans[i][1],-spans[i+1][0]) > env[i]+clock*rate:
            win = min(win,ranks[i])
    return win


def timing(slots, times, rank, tlimit):
    return max(0,min(241, tlimit - slots - times[rank] + 1)) / 241
