# Four-visit simulation design

This follow-up was designed after the single-release, retrieval-cost and registration studies. The design fixes the following settings before running the route comparison. It is an internal record. There is no external preregistration or data split for learning.

## Task and motion

A tool with a cylindrical load starts at rest. It must touch four alternating planar waypoints and return to rest after each visit. The first sign is random. One motion follows a raised cosine out to (18, ±22) mm at 120 ms and back to the origin at 240 ms. A wait lasts 80 ms. A release uses a 320 ms slot, including 40–80 ms of dispatch delay, the 240 ms excursion and any remaining dwell. The deadline is 1,920 ms, which allows four visits and eight waits. Only complete visits count. Record completion, completed visits, time capped at the horizon, historical transactions, transferred tiles and sampled clearance incursions. Compare mean and per-ray completion on the same streams, keeping complete camera blocks paired.

Keep the disk lattice, self-occluding tool, observation model and speed bound from the planar fixture. Use twelve new camera centers in mm from the product of {−100, −60, −20}, {−45, 45} and {340, 400}, two approach offsets {−12, 12} and ray phases {1, 5} mm. Actual past poses determine each visibility mask. A moving tool can change the next decision's history. Every observation has an exact top-face label. No offset is injected here.

Use 64 paths per configuration in each of two populations. Initialize the disk uniformly at the oldest exposure. Sample a legal neighbor or stay with equal probability. In the second population, with probability 0.8 repeat the previous nonzero increment if feasible, and otherwise draw from the first rule. A zero increment resets persistence. Hold the full disturbance stream and initial target fixed across controllers. The prior for the one-read optimizer remains uniform over compatible four-frame paths. Use seed 190241.

## Decisions

The next target and service time are known. Current-only clearance at 40 ms takes precedence. If blocked, compare one per-ray tile, one mean-optimal tile, the best contingent policy with up to two tile transactions, all tiles read sequentially, and all tiles in one transaction. Also compare no retrospective reads and an online filter consuming every exposure since initialization. A transaction costs 0, 2 or 4 ms beyond 40 ms. The model charges no CPU time. The one-tile and fixed full-archive rules condition on the resulting delay. A second read is used only after a first return that leaves the motion unresolved and makes some continuation useful. Skip unnecessary reads. Recompute the remaining support from the current and acquired bits within a decision. The streaming controller alone retains the entire observation history. A fixed choice at one decision optimizes that decision. The controllers never use future obstacle states.

The continuous raised-cosine motion and the interpolated obstacle are checked at 1 ms resolution. Four visits are a simulated kinematic task. The evaluation omits contact dynamics, torque tracking, segmentation and joint limits. No physical controller is connected.

## Geometry and controls fixed before running

For this longer task the disk remains in the work area x ≥ 56 mm during the return and dwell as well as the outward step. At each sample intersect the speed envelope with this half-plane. The stationary tool has at least 56 mm center clearance. Stop requesting decisions when there is no time left for a complete 320 ms slot. Include a binary-label one-step EC² control at the known handoff. Use common recency, visible ray count and name tie order at equal score.
