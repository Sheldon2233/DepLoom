"""Rebuild the carton example in Figure 6, using the standard library.

The only inputs to ranking are camera visibility, current returns, and the
geometry and motion model. Check the old measurements after choosing the tiles.
"""
import argparse
import csv
from collections import Counter, defaultdict
from zipfile import ZipFile

from evidence import archived, check_csv
from verify import DATA, check


def clear(d, h):
    # At the endpoint the forward gap to the near carton face is 24 mm.
    # The lateral gap to the near face is clipped at zero. Use tenths of a mm.
    lateral = max(0, 10 * (d - 26 - 33) - (h + 200))
    return 240**2 + lateral**2 > 370**2


def rays():
    with (DATA.parent / "replay/inputs/carton_visibility.csv").open(encoding="utf-8") as f:
        return {int(r["ms"]): [16.25 + 8*i for i, b in enumerate(r["visible_bits"]) if b == "1"]
                for r in csv.DictReader(f) if (r["phase"], r["camera"], r["approach"], r["side"])
                == ("0", "4", "-12", "R")}


def bit(y, s):
    return abs(y-s) <= 33


def image(y, ss):
    return tuple(bit(y, s) for s in ss)


def rank(xs, headers):
    # One direction. For each delay count each covered current center once.
    scores = {}
    for q, samples in headers.items():
        step = q[0] // 10
        supports = defaultdict(set)
        for x in xs:
            for old in range(x-step, x+step+1):
                for s in samples:
                    supports[s, bit(old, s)].add(x)
        profile = {}
        for h in range(40, 81):
            blockers = {x for x in xs if not clear(x, h)}
            covered = set()
            if blockers:
                for group in supports.values():
                    if group.isdisjoint(blockers):
                        covered.update(group)
            profile[h] = len(covered)
        scores[q] = sum(profile.values()), profile[60]
    return scores


def run():
    visible = rays()
    current = sorted({image(d, visible[0]) for d in range(90, 151)})[2]
    xs = [d for d in range(90, 151) if image(d, visible[0]) == current]
    check(xs == list(range(112, 120)), "Unexpected current observation")
    headers = {}
    for age in (40, 80):
        for label in ("in", "out"):
            ss = [s for s in visible[-age] if (s < 112) == (label == "in")]
            if ss:
                headers[age, len(ss), label] = ss
    scores = rank(xs, headers)
    window, point = [min(headers, key=lambda q: (-scores[q][i], q)) for i in (0, 1)]
    check(window[::2] == (40, "out") and point[::2] == (80, "in"), "Changed selection")
    print("Before reading, window and 60 ms scores")
    for q, score in scores.items():
        print(f"  {q[2]} at -{q[0]} ms  {score}")

    walks = [(x, x+a, x+a+b) for x in xs for a in range(-4, 5) for b in range(-4, 5)]
    def decisions(which):
        groups = defaultdict(set)
        patterns = []
        for w in walks:
            key = tuple(image(w[q[0] // 40], headers[q]) for q in which)
            groups[key].add(w[0])
            patterns.append(key)
        return [all(clear(x, 60) for x in groups[k]) for k in patterns]

    a, b, full = decisions([window]), decisions([point]), decisions(list(headers))
    check(152.25 in headers[window] and 88.25 in headers[point], "Required ray hidden")
    rows = []
    for d in xs:
        ids = [i for i, w in enumerate(walks) if w[0] == d]
        for i in ids:
            check(a[i] == bit(walks[i][1], 152.25), "Outer bit differs from the tile decision")
            check(b[i] == (not bit(walks[i][2], 88.25)), "Inner bit differs from the tile decision")
            check((not a[i] and not b[i]) or full[i], "Full-history check failed")
        def count(dec):
            return sum(dec[i] for i in ids)
        rows.append(dict(center_mm=d, histories=len(ids), outer=count(a),
                         inner=count(b), full=count(full)))
    print("After reading, histories recovered at 60 ms")
    for r in rows:
        print(f"  {r['center_mm']} mm    outer {r['outer']:2d}   inner {r['inner']:2d}   full {r['full']:2d}")
    with ZipFile(DATA / "results.zip") as z:
        swaps = archived(z, "reproduced/crossing/dispatch_cases.csv")
        row = next(s for s in swaps if (s["phase"], s["camera"], s["app"], s["side"], s["view"])
                   == ("0", "4", "-12", "R", "2"))
    actual = (*scores[window], *scores[point], sum(a), sum(b), sum(full))
    fields = ("ww", "wt", "tw", "tt", "window", "at_60", "eligible")
    check(actual == tuple(int(row[k]) for k in fields), "Mismatch with archived results")
    delta = Counter()
    for s in swaps:
        check(s["category"] == "strict_switch", "Recheck ties")
        delta[int(s["phase"])] += int(s["gained"]) - int(s["lost"])
    check(sum(delta.values()) == -406, "Switch totals changed")
    print(f"  Total  outer {sum(a)}, inner {sum(b)}, full archive {sum(full)}")
    print("Known time minus window across all changed groups by phase:", dict(sorted(delta.items())))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace data/timing_case.csv")
    write = parser.parse_args().write
    check_csv(DATA / "timing_case.csv", run(), write)
