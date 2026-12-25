"""Audit the one-ray score by directly taking unions of subsets.

Optional diagnostic. From replay run python -B src/coverage_identity.py
after src/audit_direct.py. This audit uses recorded totals only to check
the rule. It neither chooses a read for the controller nor edits any file.
"""
from collections import Counter, defaultdict
import csv
import numpy as np
import check_query as ck
import geometry as g
import horizon as hz
import pilot as pl
import silhouette as sl

def covered(free, sets):
    """Boolean product: a return is usable iff it covers no blocking state."""
    assert sets.dtype == free.dtype == bool and sets.any(axis=0).all()
    contained = ~((~free) @ sets.T)
    return contained @ sets

def main():
    tables = defaultdict(lambda: defaultdict(list))
    with (g.ROOT / "results/candidate_by_view.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["batch"] == "C":
                tables[int(row["mask"])][int(row["view"])].append(row)
    count = Counter()
    for j in range(64, 192):
        jobs = pl.tile_list(j, g.THIN)
        now = ck.frame_groups(jobs)
        hd = ck.metadata(jobs)
        ray = dict(ck.masks(hd))
        joint = {h: s for h, _, s in sl.projected(hd, g.Y, g.RADIUS, g.SPEED)}
        for group, records in tables[j].items():
            count["views"] += 1
            ids = np.flatnonzero(now == group)
            d = hz.CUT[ids].T
            free = (d[:,None,:] > np.arange(40, 81)[None,:,None]).reshape(-1,len(ids))
            free = free[~free.all(axis=1)]
            meta = {x["tile"]:x for x in records}
            assert len(meta) == len(hd)
            for h in hd:
                z = meta[f"{h.tile}@{h.time_ms}"]
                y = ray[h][ids].reshape(len(ids),-1).T
                possible = covered(free, y)
                all_bits = covered(free, joint[h][ids].T)
                assert int(z["coverage"]) == int(possible.sum())
                assert (all_bits | ~possible).all()
                assert bool(int(z["recovered"])) == bool(all_bits.any())
                count["candidates"] += 1
                count["joint_extends"] += int(np.any(all_bits & ~possible))
                count["zero"] += int(not possible.any())
                if j == 184 and group == 6 and h.tile == "B" and h.time_ms == -80:
                    assert len(ids) == 96 and not possible.any() and all_bits.sum() == 93*41
                    assert ray[h][ids,: ,0].all()
            ours = next(x for x in records if int(x["ours"]))
            comp = next(x for x in records if int(x["direct"]))
            if ours != comp:
                count["different"] += 1
                count["different_requests"] += int(ours["trajectories"])
                strict = int(ours["uncut"]) > int(comp["uncut"]) and int(ours["coverage"]) > int(comp["coverage"])
                count["strict"] += int(strict)
                count["tie_ray"] += int(ours["coverage"] == comp["coverage"])
                count["tie_ec2"] += int(ours["uncut"] == comp["uncut"])
            zero = [r for r in records if not int(r["coverage"]) and int(r["recovered"]) > 0]
            count["zero_with_joint_gain"] += len(zero)
            count["views_zero_with_joint_gain"] += bool(zero)
            count["views_zero_beats_chosen"] += any(int(z["recovered"]) > int(ours["recovered"]) for z in zero)
    print(dict(count))

if __name__ == "__main__":
    main()
