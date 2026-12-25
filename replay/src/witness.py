"""Reconstruct one tile for which jointly interpreting all bits matters."""
import numpy as np
import check_query as ck
import geometry as g
import horizon as hz
import pilot as pl
import silhouette as sl
from coverage_identity import covered
from physics import OUT, write


def main():
    jobs = pl.tile_list(184, g.THIN)
    ids = np.flatnonzero(ck.frame_groups(jobs) == 6)
    headers = ck.metadata(jobs)
    header = next(h for h in headers if h.tile == "B" and h.time_ms == -80)
    per_ray = dict(ck.masks(headers))[header][ids]
    signatures = next(s for h, _, s in sl.projected(headers, g.Y, g.RADIUS, g.SPEED)
                      if h == header)[ids]
    # Remove path-time pairs already certified from the current image.
    free = hz.CUT[ids].T[:, None, :] > np.arange(40, 81)[None, :, None]
    free = free[~free.all(axis=-1)]
    single = covered(free, per_ray.reshape(len(ids), -1).T)
    joint = covered(free, signatures.T)
    assert len(ids) == 96 and per_ray[:, :, 0].all()
    assert not single.any() and joint.sum() == 93*41
    assert sorted(joint.sum(axis=1).tolist()) == [0]*41 + [93]*41
    result = dict(mask=184, view=6, tile="B@-80", positions=len(ids),
                  single_score=int(single.sum()), joint_score=int(joint.sum()))
    write(OUT/"witness.csv", [result])
    print(result)


if __name__ == "__main__":
    main()
