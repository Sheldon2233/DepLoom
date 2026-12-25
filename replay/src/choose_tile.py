"""One-tile selector for the rail example. No archive, files or simulator imports.

Inputs are the current compatible states and their first failed dispatch checks,
a camera model, a time window, and archive *headers*.  Ray (x,s) identifies
a location, never a measurement. A useful ray has a possible return that rules
out every currently blocking state at some candidate path and dispatch time.
"""
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Header:
    time_ms: int
    tile: str
    rays: tuple  # transverse offset x and rail coordinate s, in millimetres

@dataclass(frozen=True)
class Candidate:
    header: Header
    coverage: int
    witnesses: tuple  # path index, x, s, possible bit, first time, last time

def predicted_support(headers, positions, radius, speed, rail):
    """For each past ray, return the states from which hit/miss remain possible.

    The replay uses a one-millimetre rail lattice and an exact speed limit.
    This function can be cached by camera geometry, time lag and index mask.
    No historical image or previous centre is available to this function.
    """
    ys = np.asarray(positions, dtype=float)
    rows = []
    for h in headers:
        if h.time_ms >= 0 or not h.rays:
            raise ValueError("a header must describe a nonempty archived tile")
        dx, s = np.asarray(h.rays, dtype=float).T
        shift = np.floor(-h.time_ms * speed)
        lo = np.maximum(ys - shift, rail[0])[:,None]
        hi = np.minimum(ys + shift, rail[1])[:,None]
        # Integer s and endpoints, so nearest and farthest distances are exact.
        if not (np.equal(s, np.rint(s)).all() and np.equal(ys, np.rint(ys)).all()):
            raise ValueError("integer rail samples and centres required")
        nearest = np.maximum(0., np.maximum(lo - s, s - hi))
        farthest = np.maximum(np.abs(s - lo), np.abs(s - hi))
        hit = dx**2 + nearest**2 <= radius**2
        miss = dx**2 + farthest**2 > radius**2
        rows.append((h, np.stack([miss,hit], axis=2)))
    return tuple(rows)

def select(compatible, first_failed, support, window, *, by_position=True):
    """Rank by current position, path and time checks a single ray could resolve.

    For each hypothetical bit keep every compatible present state.  The earliest
    failure among those states is a conditional deadline, not a measured bit.
    Each (present centre, path, millisecond) counts once per tile, even if
    several rays could help. Set by_position=False for the path/time ablation.
    Equal scores favor a more recent frame, fewer rays, then the tile name. Only a real read can change a motion decision.
    """
    start, end = window
    idx = np.asarray(compatible, dtype=int)
    cut = np.asarray(first_failed, dtype=int)[idx]
    if not len(idx) or start > end:
        raise ValueError("require a nonempty current state set and time window")
    current = cut.min(axis=0)
    first = np.maximum(start, current)
    limit = np.minimum(end + 1, cut.max(axis=0))
    if np.all(first >= limit):
        return None, ()
    options = []
    for h, possible in support:
        mask = possible[idx]
        # Earliest failure among remaining states, for each (ray, bit, path).
        d = np.where(mask[..., None], cut[:,None,None,:], end + 1).min(axis=0)
        d = np.where(mask.any(axis=0)[...,None], d, current)
        last = np.minimum(end + 1, d)
        score = int(np.maximum(0, last.max(axis=(0,1)) - first).sum())
        if by_position:
            possible_expiry = np.where(mask[...,None], last, 0).max(axis=(1,2))
            score = int(np.maximum(0, possible_expiry-first).sum())
        reasons = []
        for r,b,i in np.argwhere(last > first):
            x,s = h.rays[r]
            s = int(s) if float(s).is_integer() else float(s)
            reasons.append((int(i),float(x),s,int(b),int(first[i]),int(last[r,b,i]-1)))
        options.append(Candidate(h, score, tuple(reasons)))
    ranked = sorted(options, key=lambda x:(-x.coverage, -x.header.time_ms,
                                           len(x.header.rays), x.header.tile))
    answer = ranked[0] if ranked and ranked[0].coverage else None
    return answer, tuple(ranked)
