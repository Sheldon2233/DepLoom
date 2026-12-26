"""Generate a paired, fixed-order transfer fixture from public ray patterns.

A crop is the historical view of one slider. Its local state can be
enumerated without building Cartesian products across stations. The planner
receives only conditional lower clearances and masses. Return IDs and the
true trajectory belong to the separate simulator.
"""
from pathlib import Path
from itertools import product
from functools import lru_cache
import argparse
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "crossing"
GRID = np.arange(16, 177, 2)
SIGNS = (-1, 1)
BASE = 40                 # read-free dispatch delay, ms
TRAVEL = 200              # horizontal crossing time per cell, ms
SHIFT = 40                # one transverse stroke, ms
LIFT = 80                 # one vertical stroke, ms
HALF = 60                 # half the pitch, mm
OFFSET = 18               # mm
HEIGHT = 40               # mm
V = .04                   # mm/ms
CLEAR = 30                # mm, includes a 2 mm reserve
PAST = 50                 # ms before free frame


def rays(pitch, phase):
    # The historical tile covers the full positive half-track. The same
    # calibration is reflected at the opposite side.
    return np.arange(-14, 207, pitch) + phase + .25


def hit(points):
    return (abs(GRID[:, None] - points) <= 14)


def patterns(bits):
    return np.unique(np.packbits(bits, axis=1), axis=0, return_inverse=True)[1].ravel()


@lru_cache(None)
def local(pitch, phase, old_pitch=2):
    """The first law index is the old center, the second is the current one.

    Use integer mass six for each uniformly selected old center. A boundary
    has two possible successors and each interior point has three.
    """
    seen = patterns(hit(rays(pitch, phase)))
    old = patterns(hit(rays(old_pitch, phase % old_pitch)))
    a, b = np.where(abs(GRID[:, None]-GRID) <= V*PAST)
    weight = 6 // np.bincount(a)[a]
    result = {}
    for s in np.unique(seen):
        chosen = seen[b] == s
        y = int(GRID[b[chosen]].min())
        lower = {}
        for z in set(old[a[chosen]]):
            pair = chosen & (old[a] == z)
            lower[int(z)] = int(GRID[b[pair]].min())
        ans = np.array([lower[int(z)] for z in old[a[chosen]]])
        post = {int(x):int(weight[chosen][ans == x].sum()) for x in set(ans)}
        assert min(post) == y
        result[int(s)] = (y, tuple(sorted(post.items())), lower)
    assert sum(m for _,post,_ in result.values() for _,m in post) == 6*len(GRID)
    return seen, old, result


def trajectory(rng, n, slots, persist=False):
    ids = rng.integers(len(GRID), size=(n, slots))
    rows = [ids]
    vel = np.zeros_like(ids)
    for _ in range(44):
        low = np.maximum(ids-1, 0)
        high = np.minimum(ids+1, len(GRID)-1)
        nxt = rng.integers(low, high+1)
        if persist:
            use = (vel != 0) & (ids+vel >= low) & (ids+vel <= high) & (rng.random(ids.shape) < .8)
            nxt = np.where(use, ids+vel, nxt)
        vel = nxt-ids
        ids = nxt
        rows.append(ids)
    return np.stack(rows, axis=-1)


def model(pitch, phases, path, old_pitch=2):
    observed = []
    actual = []
    for phase, (a, b) in zip(phases, path[:, :2]):
        seen, old, result = local(pitch, int(phase), old_pitch)
        y, post, lower = result[int(seen[b])]
        observed.append((y, post))
        actual.append(lower[int(old[a])])
    return observed, actual


def encode(case):
    (block, trial, pitch, n, budget, fee, t0, jitter, extra,
     observed, actual) = case
    header = [block,trial,pitch,n,budget,fee,t0,jitter]
    for y, post in observed:
        header.extend([y,len(post)])
        for v,w in post:
            header.extend([v,w])
    # The suffix goes to the environment only.
    return " ".join(map(str,header+[extra]+actual))


def cases(seed, blocks, runs, pitches, n=4, budget=3, fee=20,
          jitter=160, old_pitch=2, law=False):
    for block in range(blocks):
        rng=np.random.default_rng(np.random.SeedSequence([seed,block]))
        pitch=pitches[block%len(pitches)]
        phases=rng.integers(pitch,size=2*n)
        paths=trajectory(rng,runs,2*n,law)
        draws=rng.integers(-jitter,jitter+1,size=runs)
        for j,path in enumerate(paths):
            observed,actual=model(pitch,phases,path,old_pitch)
            slack=(j% (2*n+1))*80
            target=BASE+n*TRAVEL+slack
            yield (block,j,pitch,n,budget,fee,target,jitter,int(draws[j]),observed,actual),path,phases


def generate(outfile, *args, **kwargs):
    with Path(outfile).open('w',encoding='ascii',newline='\n') as f:
        for case,_,_ in cases(*args,**kwargs):
            print(encode(case),file=f)


if __name__ == '__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('output',type=Path)
    arg.add_argument('--blocks',type=int,default=12)
    arg.add_argument('--runs',type=int,default=36)
    arg.add_argument('--stations',type=int,default=4)
    arg.add_argument('--budget',type=int,default=3)
    arg.add_argument('--fee',type=int,default=20)
    arg.add_argument('--jitter',type=int,default=160)
    arg.add_argument('--seed',type=int,default=14145)
    arg.add_argument('--pitches',type=int,nargs='+',default=[24,32,40,48,56,64])
    a=arg.parse_args()
    generate(a.output,a.seed,a.blocks,a.runs,a.pitches,a.stations,a.budget,a.fee,a.jitter)
