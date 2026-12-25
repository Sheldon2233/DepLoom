"""Independent integer-grid replay and count audit. Uses only Python's standard library."""

import argparse
import csv
import itertools
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CENTERS = range(-112, 113)
RAYS = range(-158, 159, 4)
STRIPS = (("A", -160, -24), ("B", -24, 24), ("C", 24, 160))
AXES = (0, 1)
# On this integer rail, the half-chord sqrt(46**2 - 45.25**2) is between 8 and 9 mm.
BIT = {r: 1 << i for i, r in enumerate(RAYS)}
HITS = {y: sum(BIT[r] for r in RAYS if abs(r - y) <= 8) for y in CENTERS}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def table(name, numeric=True):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as file:
        raw = list(csv.DictReader(file))
    if numeric:
        return [{key: int(value) for key, value in row.items()} for row in raw]
    return raw


def total(rows, key):
    return sum(row[key] for row in rows)


def near(y, distance=4):
    return range(max(-112, y - distance), min(112, y + distance) + 1)


def first_failures():
    """Check clearance by forward simulation at 1 ms. Use no inverse deadline formula."""
    motion = DATA.parent / "replay" / "inputs" / "bowl_motion.csv"
    with motion.open(encoding="utf-8", newline="") as file:
        frames = list(csv.DictReader(file))
    check([int(t["ms"]) for t in frames] == list(range(101)), "Invalid motion times")
    paths = [[((90 - float(t[side + "_x_mm"])) ** 2, float(t[side + "_y_mm"]), ms)
              for ms, t in enumerate(frames)] for side in ("left", "right")]
    # The held load is 90 mm from the rail, beyond the 35 + 46 + 1 mm radius.
    # At each sweep sample, the bowl can move by 0.1 mm per elapsed millisecond.
    def fails(y, path):
        for delay in range(40, 81):
            for dx2, center, ms in path:
                dy = max(0.0, abs(y - center) - (delay + ms) / 10)
                if dx2 + dy * dy <= 82 ** 2:
                    return delay
        return 81

    return {y: tuple(fails(y, path) for path in paths) for y in CENTERS}


def visible(mask):
    check(len(mask) == 20 and set(mask) <= set("01"), "Invalid visibility pattern")
    return [r for r in RAYS if mask[(r + 160) // 16] == "1"]


def headers(record):
    """Index by age, visible ray count and name, also the final tie order."""
    tiles = {}
    for age, column in ((40, "prior"), (80, "older")):
        rays = visible(record[column])
        for name, low, high in STRIPS:
            block = [r for r in rays if low <= r < high]
            if block:
                tiles[age, len(block), name] = block
    return tiles


def earliest(ys, deadlines):
    return tuple(min(deadlines[y][k] for y in ys) for k in AXES)


def score(ys, lo, deadlines, age, rays):
    """Score a tile from possible returns, before observing a historical measurement."""
    reach = {y: near(y, age // 10) for y in ys}
    # Each possible bit has a set of compatible current centers. Duplicates do not
    # change coverage. Edge coverage counts discriminating rays, not bit outcomes.
    supports = set()
    edges = 0
    for r in rays:
        hit = tuple(y for y, a in reach.items() if a.start <= r + 8 and a.stop > r - 8)
        miss = tuple(y for y, a in reach.items() if a.start < r - 8 or a.stop > r + 9)
        edges += any(0 < len(group) < len(ys) for group in (hit, miss))
        supports.update((hit, miss))

    def union_score(groups):
        # At each position and on each path, every gain is a prefix of the
        # currently blocked times. A union thus keeps the latest exclusive end.
        end = {y: list(lo) for y in ys}
        for group in groups:
            if group:
                a, b = earliest(group, deadlines)
                for y in group:
                    end[y][0] = max(end[y][0], a)
                    end[y][1] = max(end[y][1], b)
        span = tuple(max(t[k] for t in end.values()) for k in AXES)
        return sum(sum(t) - sum(lo) for t in end.values()), span

    per_ray, span = union_score(supports)
    # A joint return is the entire visible bit pattern of this historical tile.
    bits = sum(BIT[r] for r in rays)
    patterns = defaultdict(set)
    for y, domain in reach.items():
        for old in domain:
            patterns[HITS[old] & bits].add(y)
    joint, _ = union_score(patterns.values())
    return dict(per_ray=per_ray, path_time=sum(span) - sum(lo), span=span,
                edge=edges, joint=joint)


def replay_view(ys, tiles, deadlines):
    """Return the pre-read choice, matched pairs and gain under complete tile reads."""
    lo = earliest(ys, deadlines)
    if not tiles or all(deadlines[y] == lo for y in ys):
        return None
    scores = {q: score(ys, lo, deadlines, q[0], rays) for q, rays in tiles.items()}

    def ranking(*criteria):
        return min(tiles, key=lambda q: tuple(-scores[q][k] for k in criteria) + q)

    selected = {key: ranking(key) for key in ("path_time", "edge", "per_ray", "joint")}
    selected["on_ties"] = ranking("path_time", "per_ray")
    ask = scores[selected["per_ray"]]["per_ray"] > 0

    # Compress all histories in this view by their two complete old-frame
    # signatures and current center. Multiplicities implement the uniform prior.
    bits = {q: sum(BIT[r] for r in rays) for q, rays in tiles.items()}
    frames = {age: sum(bits[q] for q in tiles if q[0] == age) for age in (40, 80)}
    counts = Counter((HITS[b] & frames[40], HITS[a] & frames[80], y)
                     for y in ys for b in near(y) for a in near(b))
    full = {}
    for b, a, y in counts:
        prev = full.get((b, a), (81, 81))
        full[b, a] = (min(prev[0], deadlines[y][0]), min(prev[1], deadlines[y][1]))
    full_counts = Counter()
    for (b, a, _), n in counts.items():
        full_counts[full[b, a]] += n

    def gain(distribution, until=(81, 81)):
        return sum(n * (min(a, until[0]) + min(b, until[1]) - sum(lo))
                   for (a, b), n in distribution.items())

    eligible = gain(full_counts)
    if not ask:
        check(eligible == 0, "Skipped a view with recoverable waits")
        return None

    after = {}
    uncut = {}
    for q in tiles:
        by_return = defaultdict(Counter)
        for (b, a, _), n in counts.items():
            observed = (b if q[0] == 40 else a) & bits[q]
            by_return[observed][full[b, a]] += n
        # The full-observation classes form a refinement of the tile classes.
        # The one-tile deadline is their componentwise minimum. One-step EC2
        # minimizes expected remaining cross-class edge mass up to a common factor.
        after[q] = Counter()
        uncut[q] = 0
        for classes in by_return.values():
            size = sum(classes.values())
            label = tuple(min(pair[k] for pair in classes) for k in AXES)
            after[q][label] += size
            uncut[q] += size * (size**2 - sum(n**2 for n in classes.values()))
    recovered = {q: gain(after[q]) for q in tiles}
    selected["ec2"] = min(tiles, key=lambda q: (uncut[q], *q))
    selected["best"] = min(tiles, key=lambda q: (-recovered[q], *q))

    pairs = Counter()
    for a, b in itertools.combinations(tiles, 2):
        p, q = sorted((a, b), key=lambda t: -scores[t]["per_ray"])
        span = scores[p]["span"]
        if (p[1] == q[1] and span == scores[q]["span"]
                and scores[p]["per_ray"] > scores[q]["per_ray"] > 0):
            delta = gain(after[p], span) - gain(after[q], span)
            pairs["higher" if delta > 0 else "lower" if delta < 0 else "equal"] += 1
    result = Counter({rule: recovered[q] for rule, q in selected.items()})
    for rule, q in selected.items():
        result[rule + "_rays"] = q[1] * sum(counts.values())
    result.update(reads=sum(counts.values()), eligible=eligible, groups=1)
    if selected["per_ray"] != selected["on_ties"]:
        result.update(changed=1, changed_reads=result["reads"])
        result["better"] = int(result["per_ray"] > result["on_ties"])
        result["worse"] = int(result["per_ray"] < result["on_ties"])
    result.update(pairs)
    return result


def current_groups(record):
    current = sum(BIT[r] for r in visible(record["current"]))
    groups = defaultdict(list)
    for y in CENTERS:
        groups[HITS[y] & current].append(y)
    return list(groups.values())


def replay_mask(record, deadlines, thin=False):
    tiles = headers(record)
    if thin:
        # Match the number of rays per candidate, keeping the current frame.
        size = min(map(len, tiles.values()))
        tiles = {(age, size, name): [rays[(2 * i + 1) * n // (2 * size)] for i in range(size)]
                 for (age, n, name), rays in tiles.items()}
    row = Counter()
    for ys in current_groups(record):
        result = replay_view(ys, tiles, deadlines)
        if result:
            row.update(result)
    row["matched_masks"] = int(row["higher"] + row["lower"] + row["equal"] > 0)
    return row


BOWL = ("per_ray", "on_ties", "path_time", "edge", "ec2", "joint", "best")
REPLICATES = 20_000


def mask_draws():
    """PCG64 draws matching default_rng(20261222).integers(0,128,(20000,128))."""
    # Initial state and odd increment after seeding. This skips the need to
    # reimplement SeedSequence. A single word supplies two bounded draws.
    state = 239879150469138737354635205053530873063
    increment = 222577511061130071255501523942670890919
    multiplier = 47026247687942121848144207491837523525
    mask64 = (1 << 64) - 1
    mask128 = (1 << 128) - 1
    for _ in range(REPLICATES):
        batch = bytearray()
        for _ in range(64):
            state = (state * multiplier + increment) & mask128
            k = state >> 122
            x = ((state >> 64) ^ state) & mask64
            word = ((x >> k) | (x << (64 - k))) & mask64
            batch.extend(((word >> 25) & 127, word >> 57))
        yield bytes(batch)


def resample(values, draws):
    return [sum(map(values.__getitem__, ids)) for ids in draws]


def rates(rows, methods):
    eligible = total(rows, "eligible")
    counts = {}
    for name in methods:
        check(all(0 <= r[name] <= r["eligible"] for r in rows), f"Invalid {name} counts")
        n = total(rows, name)
        counts[name] = {"recovered": n, "percent": 100 * n / eligible}
    return dict(eligible=eligible, methods=counts)


def compare_masks(rows, draws, methods):
    """Resample paired mask totals, retaining all histories and times per mask."""
    check(len(rows) == 128, "Mask bootstrap requires a complete batch")
    result = rates(rows, methods)
    result["reads"] = total(rows, "reads")
    result["masks"] = len(rows)
    denominators = resample([r["eligible"] for r in rows], draws)
    check(min(denominators) > 0, "Empty bootstrap replicate")
    for name, group in result["methods"].items():
        if name + "_rays" in rows[0]:
            group["rays"] = total(rows, name + "_rays")
        if name == "per_ray":
            continue
        delta = [r["per_ray"] - r[name] for r in rows]
        differences = [100 * n / d for n, d in zip(resample(delta, draws), denominators)]
        q = statistics.quantiles(differences, n=40, method="inclusive")
        group["per_ray_minus_pp"] = 100 * sum(delta) / result["eligible"]
        group["paired_95_pp"] = [q[0], q[-1]]
        group["mask_wins_ties_losses"] = [sum(x > 0 for x in delta), delta.count(0),
                                         sum(x < 0 for x in delta)]
    return result


def indexed(name, key, indices):
    rows = table(name, numeric=name != "visibility")
    check([int(r[key]) for r in rows] == list(indices), f"Row sequence error in {name}")
    return rows


def bowl_results():
    raw = indexed("deadlines", "center_mm", CENTERS)
    deadlines = first_failures()
    for r in raw:
        check(deadlines[r["center_mm"]] == (r["left_ms"], r["right_ms"]),
              f"Unexpected first failure at {r['center_mm']} mm")
    records = indexed("visibility", "mask", range(64, 320))
    reference = indexed("bowl_reference", "mask", range(64, 320))
    thinned = indexed("bowl_equal_rays", "mask", range(64, 192))
    draws = list(mask_draws())
    check(list(draws[0][:6]) == [7, 62, 119, 74, 116, 5], "Unexpected bootstrap stream")
    walks = sum(len(near(b)) for y in CENTERS for b in near(y))
    check(walks == 17_925, "Incorrect number of rail histories")
    reports = {}
    for key, start, ref in (("original", 0, reference[:128]), ("additional", 128, reference[128:]),
                            ("equal_rays", 0, thinned)):
        rows = []
        for mask, expected in zip(records[start:start + 128], ref):
            row = replay_mask(mask, deadlines, thin=key == "equal_rays")
            for field, n in expected.items():
                if field != "mask":
                    check(row[field] == n,
                          f"{key} mask {mask['mask']} {field}: replay {row[field]}, file {n}")
            check(all(row[m] <= row["best"] <= row["eligible"] for m in BOWL),
                  "A one-tile rule exceeded the best expected recovery")
            if key == "equal_rays":
                check(len({row[m + "_rays"] for m in BOWL}) == 1, "Unequal ray counts")
            rows.append(row)
        out = compare_masks(rows, draws, BOWL)
        out["histories"] = walks * len(rows)
        out["changes_vs_on_ties"] = {k: total(rows, k) for k in
                                     ("groups", "changed", "changed_reads", "better", "worse")}
        out["changes_vs_on_ties"]["affected_masks"] = [
            dict(mask=target["mask"], changed_views=r["changed"], changed_reads=r["changed_reads"],
                 eligible=r["eligible"], per_ray=r["per_ray"], on_ties=r["on_ties"],
                 net=r["per_ray"] - r["on_ties"])
            for target, r in zip(ref, rows) if r["changed"]]
        out["matched_pairs"] = {k: total(rows, k) for k in
                                ("matched_masks", "higher", "equal", "lower")}
        reports[key] = out
    continuous = indexed("bowl_continuous", "mask", range(64, 192))
    check(all(a["reads"] == b["reads"] for a, b in zip(continuous, reference)),
          "Read counts changed in the continuous-center check")
    reports["continuous_centers"] = compare_masks(continuous, draws, ("per_ray", "ec2"))
    return reports


def carton_results():
    times = table("carton_times")
    phases = indexed("carton_phases", "phase", range(8))
    offsets = indexed("carton_offsets", "offset_mm", range(10, 43, 4))
    check([(r["phase"], r["ms"]) for r in times] == list(itertools.product(range(8), range(40, 81))),
          "Incomplete phase-by-time table")
    at60 = [r for r in times if r["ms"] == 60]
    for phase, point in zip(phases, at60):
        group = [r for r in times if r["phase"] == phase["phase"]]
        for field in ("eligible", "per_ray", "ec2"):
            check(total(group, field) == phase[field], f"Phase subtotal mismatch in {field}")
        check(0 <= point["eligible"] <= phase["valid"] - phase["current"] <= phase["requests"],
              "Inconsistent recoverable and excess waits")
        check(0 <= phase["known_reads"] <= phase["reads"] <= phase["raw_reads"] <= phase["requests"],
              "Inconsistent read counts")
        check(0 <= phase["switched"] <= phase["reads"], "Invalid address changes")
        check(0 <= phase["ray_wrong_at_60"] <= phase["ray_wrong_any"] <= phase["requests"],
              "Inconsistent false release counts")
        point["on_ties"] = phase["tie60"]
    main = next(r for r in offsets if r["offset_mm"] == 26)
    for field in ("eligible", "edge", "per_ray", "ec2"):
        check(main[field] == total(at60, field), f"26 mm total mismatch in {field}")
    pooled = rates(times, ("per_ray", "ec2", "edge", "joint", "exp_window"))
    pooled["methods"]["on_ties"] = rates(phases, ("tie_pool",))["methods"]["tie_pool"]
    point = rates(at60, ("per_ray", "on_ties", "ec2", "edge", "joint", "exp_window"))
    known = rates([dict(eligible=row["eligible"], per_ray=ph["known_ray"],
                        ec2=ph["known_ec2"], exp_60=ph["known_best"])
                   for row, ph in zip(at60, phases)], ("per_ray", "ec2", "exp_60"))
    check(all(pooled["methods"]["exp_window"]["recovered"] >= item["recovered"]
              for item in pooled["methods"].values()), "Inconsistent window utility bound")
    check(all(known["methods"]["exp_60"]["recovered"] >= item["recovered"]
              for item in known["methods"].values()), "Inconsistent known-time utility bound")
    counts = {k: total(phases, k) for k in ("requests", "valid", "current", "reads",
                                            "known_reads", "raw_reads", "switched",
                                            "ray_wrong_at_60", "ray_wrong_any")}
    excess = counts["valid"] - counts["current"]
    counts["excess_waits_at_60"] = excess
    counts["percent_excess_recovered_at_60"] = 100 * total(at60, "per_ray") / excess
    return dict(counts=counts, window_pooled=pooled, window_at_60=point, known_60=known,
                offset_sweep_at_60=rates(offsets, ("per_ray", "ec2", "edge")))


def show(name, result):
    print(f"\n{name}   eligible {result['eligible']:,}", end="")
    if "reads" in result:
        print(f"   reads {result['reads']:,}", end="")
    print()
    for method, entry in result["methods"].items():
        print(f"  {method:<10} {entry['recovered']:>11,}  {entry['percent']:6.2f}%", end="")
        if "paired_95_pp" in entry:
            low, high = entry["paired_95_pp"]
            print(f"  per_ray minus rule {entry['per_ray_minus_pp']:+6.2f} pp"
                  f"  95% [{low:+.2f}, {high:+.2f}]", end="")
        print()
    if "matched_pairs" in result:
        a = result["changes_vs_on_ties"]
        b = result["matched_pairs"]
        print(f"  Changed vs on_ties {a['changed']}/{a['groups']} views"
              f" ({a['changed_reads']:,} reads), better/worse {a['better']}/{a['worse']}")
        print(f"  Matched pairs W/T/L {b['higher']}/{b['equal']}/{b['lower']}"
              f" over {b['matched_masks']} masks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print machine-readable results")
    args = parser.parse_args()
    bowl = bowl_results()
    carton = carton_results()
    if args.json:
        print(json.dumps(dict(bowl=bowl, carton=carton), indent=2))
        return
    print("Bowl: independent replay from frozen motion, plus one archived sensitivity check")
    for name, result in bowl.items():
        show(name, result)
    print("\nCartons: aggregation of archived counts")
    for name, result in carton.items():
        if name != "counts":
            show(name, result)
    n = carton["counts"]
    print(f"\n  Window and known-60 gated reads: {n['reads']:,} and {n['known_reads']:,}")
    print(f"  Window per_ray at 60 ms: {n['percent_excess_recovered_at_60']:.2f}% of"
          f" {n['excess_waits_at_60']:,} excess waits recovered")
    print("\nAll reference comparisons and count checks passed.")


if __name__ == "__main__":
    main()
