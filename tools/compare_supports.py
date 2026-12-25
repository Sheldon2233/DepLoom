"""Compare per-ray and whole-tile position sets before a read, using NumPy.

Each candidate is one address within one current observation group. The read
subset keeps every candidate in groups with at least one positive ray score.
The joint_only column counts candidates with positive joint and zero ray score.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "replay" / "src"))
import crossing as ex
import geometry as g
import horizon as hz
from choose_tile import Header, predicted_support
from silhouette import projected


def bowl(first):
    for mask in range(first, first + 128):
        keep = np.random.default_rng(272828 + mask).random((3, 20)) >= 0.6
        visible = [[s for s in g.PIXELS if row[(s + 160) // 16]] for row in keep]
        jobs = g.jobs(visible, g.THIN)
        current = [x for x in jobs if x[0] == 2]
        bits = [g.render(current, (0, 0, int(y))) for y in g.Y]
        labels = {v: i for i, v in enumerate(dict.fromkeys(bits))}
        headers = [Header(g.S[k], name, rays) for k, name, rays in jobs if k < 2]
        ray = predicted_support(headers, g.Y, g.RADIUS, g.SPEED, (-112, 112))
        joint = {h: s for h, _, s in projected(headers, g.Y, g.RADIUS, g.SPEED)}
        yield np.array([labels[x] for x in bits]), hz.CUT, [(s, joint[h]) for h, s in ray]


def cartons():
    previous = ex.PHASE
    try:
        for phase in range(8):
            ex.PHASE = phase
            for cam in ex.CAMERAS:
                for app in ex.APPROACH:
                    masks = ex.exposure(cam, app, 8)
                    for visible, side, depth in zip(masks, ex.NAMES, ex.record_tops(8)):
                        now = depth[ex.Y - ex.BINS[0]][:, visible[2]]
                        codes = ex.indices(now) if now.shape[1] else np.zeros(len(ex.Y), int)
                        pairs = []
                        for h in ex.build_headers(visible, side, 8):
                            if h.time_ms < 0:
                                ray, (_, _, joint), _ = ex.support(h)
                                pairs.append((ray, joint))
                        yield codes, ex.CUT, pairs
    finally:
        ex.PHASE = previous


def cover(blocked, support):
    # Boolean products. Each row is one unresolved path and time.
    sets = support.reshape(support.shape[0], -1)
    usable = ~(blocked @ sets)
    return usable @ sets.T


def compare(frames):
    all_groups, read_groups = Counter(), Counter()
    for codes, cutoff, pairs in frames:
        for code in np.unique(codes):
            ids = np.flatnonzero(codes == code)
            cut = cutoff[ids]
            # Keep every group with at least one tile and a nonconstant
            # decision profile, including those that skip the eventual read.
            if not pairs or np.all(cut == cut[0]):
                continue
            blocked = (cut.T[:, None, :] <= ex.TIMES[None, :, None]).reshape(-1, len(ids))
            blocked = blocked[blocked.any(axis=1)]
            counts = Counter(groups=1, candidates=len(pairs))
            for ray, joint in pairs:
                a = cover(blocked, ray[ids])
                b = cover(blocked, joint[ids])
                if (a & ~b).any():
                    raise AssertionError("Per-ray support escaped joint support")
                counts["positive"] += int(a.any())
                counts["joint_extends"] += int((b & ~a).any())
                counts["joint_only"] += int(b.any() and not a.any())
            all_groups.update(counts)
            if counts["positive"]:
                read_groups.update(counts)
    return {"nonconstant": dict(all_groups), "read": dict(read_groups)}


def main():
    cases = {"original": lambda: bowl(64), "additional": lambda: bowl(192), "cartons": cartons}
    # Regression totals. The selection and support calculations never read them.
    fields = ("groups", "candidates", "positive", "joint_extends", "joint_only")
    expected = {
        "original": ((671, 3833, 854, 154, 58), (366, 2104, 854, 154, 58)),
        "additional": ((684, 3896, 826, 166, 62), (354, 2023, 826, 166, 62)),
        "cartons": ((2740, 9874, 2775, 0, 0), (1627, 5992, 2775, 0, 0)),
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["all", *cases], default="all")
    case = parser.parse_args().case
    for name, frames in cases.items():
        if case in ("all", name):
            result = compare(frames())
            for group, target in zip(("nonconstant", "read"), expected[name]):
                if tuple(result[group][k] for k in fields) != target:
                    raise AssertionError((name, group, result[group], target))
            print(name, json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
