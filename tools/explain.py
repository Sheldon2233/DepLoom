"""Trace two bowl views. From the repository root run python tools/explain.py."""

import argparse
import itertools
from collections import Counter, defaultdict

import verify as v


def address(q):
    return f"{q[2]}@-{q[0]}"


def select(mask, view, deadlines):
    """Rank tiles using only the current signature, headers and motion model."""
    record = next(row for row in v.table("visibility", False) if int(row["mask"]) == mask)
    centers = v.current_groups(record)[view]
    first = v.earliest(centers, deadlines)
    tiles = v.headers(record)
    scores = {q: v.score(centers, first, deadlines, q[0], rays) for q, rays in tiles.items()}
    # The header tuple orders remaining ties by age, ray count and strip name.
    full = min(tiles, key=lambda q: (-scores[q]["per_ray"], q))
    tie = min(tiles, key=lambda q: (-scores[q]["path_time"], -scores[q]["per_ray"], q))
    v.check(scores[full]["per_ray"] > 0, "This view triggers no read.")
    return centers, tiles, scores, full, tie


def replay(centers, tiles, deadlines, queries):
    """Enumerate walks after ranking. Each query gets a separate one-tile replay."""
    first = v.earliest(centers, deadlines)
    masks = {q: sum(v.BIT[r] for r in rays) for q, rays in tiles.items()}
    frames = {age: sum(b for q, b in masks.items() if q[0] == age) for age in (40, 80)}
    whole = defaultdict(set)
    counts = Counter()
    supports = {q: defaultdict(set) for q in queries}
    observations = Counter()
    for y in centers:
        for b in v.near(y):
            for a in v.near(b):
                visible = {80: v.HITS[a] & frames[80], 40: v.HITS[b] & frames[40]}
                signature = (visible[80], visible[40])
                whole[signature].add(y)
                counts[signature] += 1
                for q in queries:
                    bits = visible[q[0]] & masks[q]
                    supports[q][bits].add(y)
                    observations[q, bits] += 1

    def gain(group):
        return sum(v.earliest(group, deadlines)) - sum(first)

    eligible = sum(counts[s] * gain(group) for s, group in whole.items())
    recovered = {q: sum(observations[q, b] * gain(group) for b, group in groups.items())
                 for q, groups in supports.items()}
    return sum(counts.values()), eligible, recovered, supports, observations


def stationary_example(centers, tiles, supports, deadlines, queries, axis, ms):
    """Return a stationary history where only the first query clears the step."""
    examples = []
    for y in centers:
        result = []
        for q in queries:
            bits = v.HITS[y] & sum(v.BIT[r] for r in tiles[q])
            pattern = "".join("1" if bits & v.BIT[r] else "0" for r in tiles[q])
            remains = supports[q][bits]
            result.append((pattern, len(remains), v.earliest(remains, deadlines)[axis] > ms))
        if result[0][2] and not result[1][2]:
            examples.append((y, result))
    v.check(examples, "No distinguishing stationary history for the chosen step.")
    return examples[len(examples) // 2]


def ranking_example(deadlines):
    mask, view = 68, 16
    centers, tiles, scores, full, tie = select(mask, view, deadlines)
    print(f"Mask {mask}, view {view} | {len(centers)} compatible centers")
    print("One address for both paths and all dispatch times from 40 to 80 ms.")
    print("Before reading: T counts path-time pairs, Q counts position-path-time triples.")
    print("Tile      Rays    T      Q   Choice")
    for q in sorted(tiles):
        label = "Per ray" if q == full else "Coverage on ties" if q == tie else ""
        row = f"{address(q):8} {q[1]:5} {scores[q]['path_time']:4} {scores[q]['per_ray']:6,}"
        print(f"{row}   {label}".rstrip())
    print("Equal Q scores favor the newer tile in the per-ray ranking.")

    n, eligible, recovered, supports, _ = replay(centers, tiles, deadlines, tiles)
    print(f"\nAfter reading: {n:,} histories, {eligible:,} recoverable waits.")
    for q in (full, tie):
        print(f"  {address(q)} recovers {recovered[q]:,} ({100*recovered[q]/eligible:.2f}%)")
    best = max(recovered, key=recovered.get)
    print(f"  Net gain for per ray: {recovered[full]-recovered[tie]:+,}")
    print(f"  Best observed tile in this view: {address(best)} ({recovered[best]:,})")

    ms = 60
    print(f"\nTwo stationary histories at {ms} ms, one per direction.")
    print("Both selectors start from the same observation and read one tile each.")
    print("Bits follow increasing ray coordinate (0 background, 1 hit).")
    for axis, queries in ((1, (full, tie)), (0, (tie, full))):
        y, reads = stationary_example(centers, tiles, supports, deadlines, queries, axis, ms)
        print(f"  Center {y} mm throughout, step {('left', 'right')[axis]}")
        for q, (pattern, count, clear) in zip(queries, reads):
            print(f"    {address(q)}  {pattern:<12}  {count:2} centers  "
                  f"{'proceed' if clear else 'wait'}")


def joint_example(deadlines):
    mask, view = 184, 6
    centers, tiles, scores, full, _ = select(mask, view, deadlines)
    q = next(q for q in tiles if q[0] == 80 and q[2] == "B")
    print(f"Mask {mask}, view {view} | {len(centers)} compatible centers")
    print(f"Candidate {address(q)} has per-ray Q = {scores[q]['per_ray']:,} "
          f"and joint Q = {scores[q]['joint']:,}.")
    print(f"The per-ray rule selects {address(full)}. Inspect {address(q)} separately.")
    n, _, gains, groups, counts = replay(centers, tiles, deadlines, [q])
    rays = tiles[q]
    blockers = {y for y in centers if deadlines[y][0] <= 60}

    def possible(sample):
        mask_bits = sum(v.BIT[r] for r in sample)
        return set().union(*(ys for bits, ys in groups[q].items() if not bits & mask_bits))

    v.check(all(blockers <= possible([r]) for r in rays), "A miss removes a blocker.")
    pairs = [p for p in itertools.combinations(rays, 2) if blockers.isdisjoint(possible(p))]
    pair = min(pairs, key=lambda p: p[1] - p[0])
    print(f"  Left step at 60 ms, blocking centers in mm: {sorted(blockers)}")
    print(f"  Each individual background return keeps all {len(blockers)} blockers.")
    print(f"  Background on both {pair[0]} and {pair[1]} mm removes every blocker.")
    print("  The two returns must agree on one historical center.")
    print(f"  All-background pattern {'0'*len(rays)} occurs in {counts[q, 0]:,} of "
          f"{n:,} walks and leaves {len(groups[q][0])} centers.")
    first = v.earliest(centers, deadlines)
    covered = sum(v.earliest(groups[q][0], deadlines)) - sum(first)
    v.check(covered * len(groups[q][0]) == scores[q]["joint"], "Unexpected pattern support.")
    v.check(covered * counts[q, 0] == gains[q], "Unexpected pattern gain.")
    print(f"  {len(groups[q][0])} centers x {covered} requests = {scores[q]['joint']:,} "
          "possible triples.")
    print(f"  {counts[q, 0]:,} walks x {covered} requests = {gains[q]:,} recovered waits.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("ranking", "joint", "both"), default="both")
    case = parser.parse_args().case
    deadlines = v.first_failures()
    if case != "joint":
        ranking_example(deadlines)
    if case == "both":
        print()
    if case != "ranking":
        joint_example(deadlines)


if __name__ == "__main__":
    main()
