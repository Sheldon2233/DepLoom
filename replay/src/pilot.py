"""Bowl motion histories, observation signatures and the two example traces.
No real robot, learned policy or online scheduling benchmark is involved.
"""
from itertools import combinations
import numpy as np
import geometry as g
import horizon as hz
from physics import OUT, write


def neighbors(i):
    return range(max(0, i - g.V), min(g.N, i + g.V + 1))


# Rows give indices of bowl positions at -80, -40 and 0 ms.
WALKS = np.array([(a, b, c) for b in range(g.N) for a in neighbors(b)
                  for c in neighbors(b)], dtype=np.int32)
DATES = hz.CUT[WALKS[:, -1]]
assert len(WALKS) == 17925


def tile_list(mask_id, columns):
    keep = np.random.default_rng(272828 + mask_id).random((3, 20)) >= .6
    visible = [tuple(s for s in g.PIXELS if row[(s + 160) // 16]) for row in keep]
    return g.jobs(visible, columns)


def signatures(tile):
    # Equal return vectors receive the same integer label. No approximation.
    k, _, samples = tile
    x, s = np.asarray(samples).T
    hits = x ** 2 + (s - g.Y[:, None]) ** 2 <= g.RADIUS ** 2
    ids = np.unique(np.packbits(hits, axis=1), axis=0, return_inverse=True)[1]
    return ids[WALKS[:, k]]


def join(a, b):
    return np.unique(a * (g.N + 1) + b, return_inverse=True)[1]


def worst_case(labels, dates=DATES):
    # Both paths must be evaluated over all indistinguishable histories.
    d = np.full((int(labels.max()) + 1, 2), hz.SENTINEL, dtype=np.int16)
    np.minimum.at(d, labels, dates)
    return d[labels]


def one_mask(idx, columns):
    tiles = tile_list(idx, columns)
    names = [signatures(job) for job in tiles]
    old = tuple(i for i, job in enumerate(tiles) if job[0] < 2)
    current = np.zeros(len(WALKS), dtype=np.int64)
    for j, job in enumerate(tiles):
        if job[0] == 2:
            current = join(current, names[j])
    n = int(current.max()) + 1

    # Enumerate at most 64 subsets. Break ties by preferring newer tiles.
    subsets = [s for k in range(len(old) + 1) for s in combinations(old, k)]
    subsets.sort(key=lambda s: (len(s), tuple(-i for i in reversed(s))))
    labels = {(): current}
    for s in subsets[1:]:
        labels[s] = join(labels[s[:-1]], names[s[-1]])
    d = {s: worst_case(keys) for s, keys in labels.items()}
    full = d[old]

    def sufficient(s, instant):
        # Decisions at all integer times coincide iff clipped deadlines coincide.
        if instant:
            mismatch = (d[s] > hz.LO) != (full > hz.LO)
        else:
            mismatch = d[s] != full
        bad = current[mismatch.any(axis=1)]
        return np.bincount(bad, minlength=n) == 0

    window = {s: sufficient(s, False) for s in subsets}
    instant = {s: sufficient(s, True) for s in subsets}
    d40 = np.empty_like(full)
    count40 = count80 = greedy = 0
    fixed = next(len(s) for s in subsets if window[s].all())
    size = np.bincount(current)
    for group in range(n):
        short = next(s for s in subsets if instant[s][group])
        long = next(s for s in subsets if window[s][group])
        rows = current == group
        d40[rows] = d[short][rows]
        count40 += size[group] * len(short)
        count80 += size[group] * len(long)
        kept = old
        for j in old:
            trial = tuple(i for i in kept if i != j)
            if window[trial][group]:
                kept = trial
        greedy += size[group] * len(kept)
    assert (d40 <= full).all() and ((d40 > hz.LO) == (full > hz.LO)).all()
    missed = int((d40 < full).any(axis=1).sum())
    waits = int((d40.max(axis=1) < full.max(axis=1)).sum())
    return dict(columns=len(columns), mask=idx, cases=len(WALKS),
                all_tiles=len(old) * len(WALKS), fixed=fixed * len(WALKS),
                only40=count40, window=count80, chronological=greedy,
                missed_path=missed, missed_all=waits)


def example():
    tiles = tile_list(2, g.THIN)
    old = next(job for job in tiles if job[:2] == (1, 'B'))
    current = [job for job in tiles if job[0] == 2]
    prior = None
    records = []
    for lab, pos in [('a', (24, 23, 20)), ('b', (18, 18, 18))]:
        view = g.render(current, pos)
        assert prior is None or prior == view
        prior = view
        bits = g.render([old], pos)[0]
        possible = [y for y in g.Y if g.render(current, (0, 0, y)) == view]
        prev = [y for y in g.Y if g.render([old], (0, y, 0))[0] == bits]
        narrowed = [y for y in possible if any(abs(y - b) <= g.V for b in prev)]
        def cut(positions):
            return hz.CUT[np.isin(g.Y, positions)].min(axis=0)
        left, right = cut(narrowed)
        assert cut(possible).tolist() == [57, 40] and right == 40
        assert left == (67 if lab == 'a' else 57)
        records.append(dict(history=lab, y80=pos[0], y40=pos[1], y0=pos[2],
                            current=' '.join(map(str, possible)),
                            pixels=' '.join(str(s) for _, s in old[2]),
                            returns=' '.join(map(str, bits)), prev_min=min(prev),
                            updated=' '.join(map(str, narrowed)),
                            first_failed_L_ms=left, R_failed_at_40=True,
                            at_60_ms='Left' if left > 60 else 'Hold'))
    write(OUT/'example.csv', records)


if __name__ == '__main__':
    example()
    all_rows = []
    for columns in (g.THIN, g.AREA):
        rows = [one_mask(i, columns) for i in range(32)]
        all_rows.extend(rows)
        totals = {k: int(sum(r[k] for r in rows)) for k in list(rows[0])[2:]}
        print(len(columns), 'column(s)', totals, flush=True)
    write(OUT/'pilot.csv', all_rows)
