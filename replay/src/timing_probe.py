"""Sensitivity of the one-tile rule to dispatch weights in the 8 mm rail replay.
Run after sweep_phase.py and summarize_crossing.py.
Search uses visible geometry, support and the current reading only. Every comparison
freezes the tile address before the archived depths are used for scoring.
"""
import argparse
from collections import Counter
from pathlib import Path
import csv
import sys
import numpy as np


def profile(ys, cut, models, times):
    # Each row is the position count for each dispatch time, for one tile.
    # Sum over time to recover the score in the manuscript.
    start = int(cut.min())
    rows = []
    for support in models.values():
        mask = support[ys].reshape(len(ys), -1)
        expiry = np.where(mask, cut[:, None], times[-1] + 1).min(axis=0)
        best = np.where(mask, expiry[None, :], start).max(axis=1)
        rows.append(((best[:, None] > times) & (times >= start)).sum(axis=0))
    return np.array(rows)


def run(folder, output):
    sys.path.insert(0, str(folder / "src"))
    import crossing as ex
    from choose_tile import select

    pitch = 8
    times = ex.TIMES
    weights = np.arange(1, len(times) + 1)
    # Prefix mass before each first-failure time. These are synthetic profiles,
    # not arm latency measurements. Evaluate every policy against each profile.
    mass = {k: np.r_[0, np.cumsum(x)] for k, x in
            (("early", weights[::-1]), ("late", weights))}
    variants = ("uniform", "early", "late", "duration", "tie_only", "position_only")
    result = []
    try:
        for phase in range(pitch):
            ex.PHASE = phase
            stats = Counter()
            per_rule = {k: Counter() for k in variants}
            for cam in ex.CAMERAS:
                raw = ex.record_tops(pitch)
                for app in ex.APPROACH:
                    masks = ex.exposure(cam, app, pitch)
                    for visible, side, depth in zip(masks, ex.NAMES, raw):
                        hs = sorted((h for h in ex.build_headers(visible, side, pitch)
                                     if h.time_ms < 0), key=ex.rank_address)
                        now = (ex.indices(depth[ex.Y - 82][:, visible[2]])
                               if visible[2].any() else np.zeros(len(ex.Y), int))
                        current = now[ex.WALKS[:, 2] - ex.Y[0]]
                        models = {h: ex.support(h)[0] for h in hs}
                        picks = {k: np.full(ex.N, -1, dtype="i2") for k in variants}
                        for code in np.unique(now):
                            ys = np.flatnonzero(now == code)
                            cut = ex.CUT[ys, 0]
                            if not hs or cut.min() == cut.max():
                                continue
                            s = profile(ys, cut, models, times)
                            u = s.sum(axis=1)
                            top, ranked = select(ys, ex.CUT, tuple(models.items()), (40, 80))
                            assert {h: int(ui) for h, ui in zip(hs, u)} == {
                                r.header: r.coverage for r in ranked}
                            if u.max() == 0:
                                assert top is None
                                continue
                            pick = int(u.argmax())
                            assert hs[pick] == top.header
                            mask = current == code
                            size = int(mask.sum())
                            duration = (s > 0).sum(axis=1)
                            # The duration-first rule uses position counts only to break ties.
                            tied = int(np.where(duration == duration.max(), u, -1).argmax())
                            by_pos = s.max(axis=1)
                            indices = (pick, (s @ weights[::-1]).argmax(), (s @ weights).argmax(),
                                       duration.argmax(), tied, by_pos.argmax())
                            for name, idx in zip(variants, indices):
                                picks[name][mask] = idx
                                per_rule[name]["switches"] += int(idx != pick) * size
                            stats["read_groups"] += 1
                            stats["reads"] += size
                            # Can any strictly positive dispatch weights make another tile win?
                            # If no column has a larger count, the uniform winner weakly
                            # dominates. Identical profiles share the same deterministic tie break.
                            if (s.max(axis=0) > s[pick]).any():
                                stats["crossing_groups"] += 1
                                stats["crossing_requests"] += size
                        # After all selections are fixed, look up real archived depth and
                        # re-evaluate the possible positions for the selected address.
                        before = ex.group_min(current, ex.TRUTH)
                        joint = current.copy()
                        post = []
                        for h in hs:
                            col = np.searchsorted(ex.points(pitch), np.array(h.rays)[:, 1])
                            bits = depth[ex.WALKS[:, ex.LAGS.index(h.time_ms)] - 82][:, col]
                            code = ex.indices(bits)
                            post.append(ex.group_min(ex.paircode(current, code), ex.TRUTH))
                            joint = np.unique(ex.paircode(joint, code), return_inverse=True)[1].ravel()
                        full = ex.group_min(joint, ex.TRUTH)
                        stats["requests"] += ex.N
                        stats["eligible"] += int((full - before).sum())
                        stats["eligible_60"] += int(((before <= 60) & (full > 60)).sum())
                        for key, prefix in mass.items():
                            stats["eligible_" + key] += int((prefix[full - times[0]]
                                                             - prefix[before - times[0]]).sum())
                        outcomes = np.array(post + [before])
                        for name in variants:
                            after = outcomes[picks[name], np.arange(ex.N)]
                            assert ((before <= after) & (after <= full) & (full <= ex.TRUTH)).all()
                            per_rule[name]["restored"] += int((after - before).sum())
                            for key, prefix in mass.items():
                                per_rule[name]["restored_" + key] += int((
                                    prefix[after - times[0]] - prefix[before - times[0]]).sum())
                            per_rule[name]["restored_60"] += int(((before <= 60) & (after > 60)).sum())
            for name in variants:
                row = dict(phase=phase, rule=name)
                row.update({k: stats[k] for k in ("requests", "read_groups", "reads", "crossing_groups",
                                                  "crossing_requests", "eligible", "eligible_60",
                                                  "eligible_early", "eligible_late")})
                row.update({k: per_rule[name][k] for k in ("switches", "restored", "restored_60",
                                                               "restored_early", "restored_late")})
                result.append(row)
    finally:
        ex.PHASE = None
    for path, fields in [("phase_window_8.csv", ("eligible", "restored")),
                         ("phase_8.csv", ("eligible", "restored", "requests", "reads"))]:
        with (folder / "results/crossing" / path).open(encoding="utf-8-sig") as f:
            base = {int(r["phase"]): r for r in csv.DictReader(f) if r["method"] == "ray"}
        for row in result:
            if row["rule"] == "uniform":
                for key in fields:
                    k = key + "_60" if path == "phase_8.csv" and key in fields[:2] else key
                    assert row[k] == int(base[row["phase"]][key]), (row, key)
    with output.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(result[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    for name in variants:
        print(name, {k: sum(row[k] for row in result if row["rule"] == name)
                     for k in list(result[0])[2:]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--code", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    run(args.code, args.output or args.code / "results/crossing/timing_probe.csv")
