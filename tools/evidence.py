"""Recompute which actual readings suffice in every changed bowl group.

Run from any directory. No dependencies. The standard report checks the CSV
distributed with the paper. Use --write to regenerate that table.
"""
import argparse
import csv
import io
from collections import Counter, defaultdict
from zipfile import ZipFile

import explain
import verify as v


def archived(z, name):
    with z.open(name) as raw:
        return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig")))


def sufficient(centers, rays, tile, deadlines):
    """Count released decisions with a single sufficient bit and with the whole tile."""
    first = v.earliest(centers, deadlines)
    masks = [v.BIT[r] for r in rays]
    all_bits = sum(masks)
    patterns = defaultdict(set)
    positions = defaultdict(set)
    counts = Counter()
    for y in centers:
        for prev in v.near(y):
            for older in v.near(prev):
                old = prev if tile[0] == 40 else older
                pattern = v.HITS[old] & all_bits
                patterns[pattern].add(y)
                counts[pattern] += 1
    for p, ys in patterns.items():
        for bit in masks:
            positions[bit, p & bit].update(ys)
    cut = {k: v.earliest(ys, deadlines) for k, ys in positions.items()}
    either = Counter()
    for p, ys in patterns.items():
        whole = v.earliest(ys, deadlines)
        for i in v.AXES:
            alone = max(cut[bit, p & bit][i] for bit in masks)
            v.check(first[i] <= alone <= whole[i], "Invalid pattern refinement")
            either["one"] += counts[p] * (alone - first[i])
            either["joint_only"] += counts[p] * (whole[i] - alone)
    return either["one"], either["joint_only"]


def analyze():
    deadlines = v.first_failures()
    with ZipFile(v.DATA / "results.zip") as z:
        rows = archived(z, "reproduced/tie_extension_by_view.csv")
        earlier = {(r["mask"], r["view"], r["tile"]): r for r in
                   archived(z, "supplementary/bowl/coverage_yield.csv")}
    v.check(len(rows) == 366 + 354, "Missing observation groups")
    out = []
    for row in rows:
        if row["full_tile"] == row["tie_tile"]:
            v.check(row["delta"] == "0", "Identical choices give different results")
            continue
        m, w = int(row["mask"]), int(row["view"])
        ys, tiles, scores, full, tie = explain.select(m, w, deadlines)
        v.check(scores[full]["path_time"] < scores[tie]["path_time"], "Expected T tradeoff")
        v.check(scores[full]["per_ray"] >= scores[tie]["per_ray"], "Expected Q tradeoff")
        n, eligible, recovered, _, _ = explain.replay(ys, tiles, deadlines, [full, tie])
        v.check(eligible == int(row["eligible"]), "Full-history count differs")
        r = dict(batch="first" if m < 192 else "additional", mask=m, view=w,
                 histories=n, eligible=eligible)
        for key, tile in (("full", full), ("tie", tie)):
            name = explain.address(tile)
            one, extra = sufficient(ys, tiles[tile], tile, deadlines)
            v.check(row[key + "_tile"] == name, "Choice differs from the archived address")
            v.check(one + extra == recovered[tile] == int(row[key]), "Recovery count differs")
            if m < 192:
                prev = earlier[str(m), str(w), name]
                v.check((one, extra) == (int(prev["T"]), int(prev["J"])), "Bit check differs")
            r.update({key + "_tile": name, key + "_T": scores[tile]["path_time"],
                      key + "_Q": scores[tile]["per_ray"], key + "_one": one,
                      key + "_joint_only": extra, key + "_total": one + extra})
        r["net"] = r["full_total"] - r["tie_total"]
        v.check(r["net"] == int(row["delta"]), "Paired difference differs")
        out.append(r)
    return out


def check_csv(path, rows, write):
    if write:
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    with path.open(encoding="utf-8", newline="") as file:
        expected = list(csv.DictReader(file))
    v.check(expected == [{k: str(value) for k, value in r.items()} for r in rows], path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace data/changes.csv")
    rows = analyze()
    check_csv(v.DATA / "changes.csv", rows, parser.parse_args().write)
    for batch in ("first", "additional"):
        part = [r for r in rows if r["batch"] == batch]
        print(batch, "changed views:", len(part))
        for k in ("histories", "eligible", "full_one", "tie_one", "full_joint_only",
                  "tie_joint_only", "full_total", "tie_total", "net"):
            print(f"  {k:20} {v.total(part, k):,}")
        for k in ("one", "joint_only"):
            net = v.total(part, "full_" + k) - v.total(part, "tie_" + k)
            print(f"  {k:20} {net:+,} ({100*net/v.total(part, 'net'):.2f}% of net)")


if __name__ == "__main__":
    main()
