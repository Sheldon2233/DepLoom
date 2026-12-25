# Decision study protocol

Design note for v1.2, recorded after reviewing the v1.1 results. This is an internal protocol, not an external preregistration. Changes and debugging checks belong in the study notes.

**Unit.** One choice per current signature and visibility configuration. A request is a path and a delay. Count only gains over current-only verification. Compare all rules on the same histories and the same available addresses. A skipped read earns zero. Include groups with zero per-ray score. Always use the entire measured tile to verify. All sizes and times refer to these particular implementations.

**Primary questions**

1. For each address, do state-space propagation and direct enumeration agree on the total recoveries and the largest loss to a best single address for the same history? Does an address with zero such loss exist? Test all variable-clearance groups in both archived bowl batches and all 8 mm carton configurations, plus a planar fixture. Keep the reference prior uniform on feasible histories. Report all recoverable waits and the denominator of each conditional analysis.
2. Decompose the difference between the full archive and per-ray coverage into the need to combine addresses, the need to serve different requests with one address, the lack of access to the actual history, and the remaining ranking gap. No choice made with knowledge of a realized history enters a deployable result.
3. Compare nominal expected recovery and worst-case regret, also a 50% mixture. Report ties and the cost of hedging. Test motion reweighting in both directions and toward stationary motion. Score all under the same feasible support. A calibrated probability model and a correct motion bound are different assumptions.
4. Include Coverage on ties, per-ray and joint position coverage, one-step EC² on complete decision labels, an uninformative random address, recency and full reads. Compare with an enumeration that optimizes the same objective, including preprocessing scope. Measure throughput over increasing history lengths and the cost of a local full read. Report when full reads are cheaper.
5. Use a new moving disk on a planar lattice with physically generated rays, three old frames, top-surface sampling, multiple viewpoints, approach offsets and sampling phases. Test a fixed camera registration error in both signs, including a conservative union of possible offsets. Report erroneous releases separately from opportunities lost.
6. Test repeated decisions with sampled moving obstacles, fixed per-episode goal, new frames after waiting and a finite horizon. Measure the first authorized motion, delay, reads and incursions into the specified clearance margin. Report local transfer measurements and explicitly separate simulated latency from measured CPU time.

No claim about hardware operation, general robot safety, publication priority or superiority on untested tasks follows from these comparisons.
