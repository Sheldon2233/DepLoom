# Joint control experiments · design record

The original v1.2 comparison and its paired first-divergence audit were inspected before designing these experiments. This file states the design for developing a controller and checking generalization. It is an internal record, with no external registration.

## Original test and primary follow-up

Maintain [the route task](route-protocol.md). A decision sees the rest frame, may keep all earlier **paid** outputs and free decision frames, and may buy at most one of the previous three exposures' tiles. A successful dispatch occupies eight 40 ms periods. Waiting costs two. Each decision can use the remaining time, sign, visits and retrospective allowance. Earlier acquired information may be compressed into feasible sets. The maximum speed, the clearance predicate, true paths and future disturbance sequences are shared by all methods. Future poses influence which sample strips will remain visible. A hidden disk index or a future frame is never passed to an action selector.

First test at 2 ms, keeping the 1,920 ms horizon. Keep the original unlimited retrospective allowance (effectively 12). Also give each controller **two** transactions for the entire route, half as many as visits. This is a controlled resource test, not a measured property of a particular robot. Report the full 0, 1, 2, 4, 8 and 12 sweep for common controllers. Every attempt, even a failed query, costs one. A query that fails to allow motion incurs no additional wait beyond 80 ms. Count bytes or addresses separately from the elapsed time. Include waiting, single-step mean ranking, retained observations alone, retained mean, a fixed reserve rule and an approach that estimates the value of waiting or acting over remaining visits. Separate the value of retaining previous evidence from changing the scheduler. Streaming and privileged true-center schedules are diagnostic controls with different access rights.

For the nominal task the earliest decision time is 40 ms without a read or 42 ms with one. As a separate control allow postponing an executable motion to 60 or 80 ms within the existing 320 ms window, subject to the dispatch-specific clearance bound. All schedules that use this extension receive the same time menu. Verify the new poses using the existing MuJoCo visibility arrays. Check 0 and 4 ms transaction prices separately. No extra sensor data are supplied at a delayed start.

## Pairing and generalization

Use the published 64 trajectories per configuration, seed 190241, for development. Assess both motion populations with equal weight. The primary statistic is completion of the four-visit task by the deadline, paired per trajectory. Compare with the retained immediate-gain controller and with the original v1.2 mean at 2 ms. Use whole camera clusters for the paired bootstrap (20,000 resamples) and publish wins, losses, read counts and any 1 ms sampled clearance violations. Keep all approaches and phases in a camera together. Separate time sweeps, read caps, observation rights and free-streaming results. Do not treat frames, delays or camera sub-configurations as independent trials.

For confirmation lock the chosen rule before generating fresh trajectories with seed 912713 and 512 paths per configuration and motion model. Evaluate at the same 12 camera positions with the same two approaches and two phases. Hold out a second set of 12 camera centers at the product of x = −90, −50, −10 mm, y = ±55 mm and z = 355, 415 mm using seed 1320917. Use 512 trajectories per combination of camera, approach, phase and motion model. No knowledge of the generating population may be used to select the controller. The number of trials and all camera groups are fixed in advance of the confirmation. Any changes after inspecting that test must be identified separately.

## Development decisions before generating the two confirmation panels

The fixed-order experiment retains its original priority. The early projected
dynamic programs (`joint.py`) use the design above. The two alternative
transaction prices and within-slot delay are development diagnostics. The
fixed-timing mean with memory, no-read memory, fresh mean and common-prior
immediate rules are repeated independently in `dispatch.py`. The selected
fixed-order forecast (`conserve`) only considers a read that could release
the next visit. It compares the value of finishing all visits against waiting
for a free frame. Both continuation estimates follow the same motion law and
use only future decision frames. They are recomputed at each real decision.
Report the 2 and 12 caps and release all cap results. Assess 40 ms retry with
a failed query costing 80 ms (`serial`) or 40 ms (`parallel`) separately.
These are scheduling assumptions added after initial development.

### Secondary task with flexible order

The fixed sequence leaves little scope to change a visit even when an
alternate direction is clear. This motivated a new task after inspection
of the original development group. Each of two rounds requires one visit
on each side. The first side is free in each round. Compare controllers
**within** the same task. Maintain the 80 ms retry, 320 ms slots, 40/42 ms
dispatch options, same total deadline and physical test. Everyone receives
the same choices of side, observation rights and budget. Resolve equal
side scores by the initial random preference, then the side opposite to
the last completed visit. Keep the 2 and 12 caps. A controller may choose
to wait even when a direction is currently certified.

The primary flexible rule is `limited`. A candidate tile must have a possible
response certifying a currently unavailable direction. Maximize the expected
probability of completing the remaining visits over eligible commands and
waiting after each response. Read only when the resulting value exceeds
the best free action by more than 0.01. The threshold was chosen in development
for the completion versus transaction trade-off, not fitted to hardware.
The tail assumes no more paid reads, then takes a feasible direction in
preference order at each future decision. Replan online. Carry the true
support of evidence forward. Estimate probabilities from a local equal mixture
of the two laws with a fresh initial heading at the oldest of four layers.
No realization labels or future measurements enter a controller.

Primary contrasts at two reads on each confirmation panel, pooling both
motion models with equal weight, are against `weighted` (current release),
`blind` (same wait and order planning with no reads), `separate` (same
planning with reads selected only when blocked by maximizing immediate
release), `unlock` (same planning, rank by probability of adding any
direction, no fee) and `screen` (same as unlock with the same completion
threshold). Also report `pend` (restrict the main policy to blocked
epochs), `two` (plan just the next two visits with the full remaining
wait allowance), `tight` (zero fee) and the ungated full forecast `joint`.
The release includes the controller variants evaluated on the corrected clock.
Early development runs passed 80 ms wait counts to a 40 ms internal
clock. All reported results use the corrected conversion, tested against
physical transition enumeration. No confirmation trajectories had been
generated when this error was corrected.

For both tasks report pairwise wins, losses, aggregate differences, read
counts, camera-cluster resampling intervals and 1 ms sampled clearance
checks. Treat additional ablations and motion subgroups as descriptive.
Use no downstream threshold selection or trajectory rejection. The new
panels share disturbance draws across methods and tasks, so their reuse
across policies or clocks does not increase the sample size.
