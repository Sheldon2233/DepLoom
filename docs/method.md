# Per-ray position coverage in v1.1

The [current paper](../paper/DepLoom.pdf) uses this rule as a baseline. The [graph selector](../study/envelope.py) ranks whole response patterns by the number of compatible histories and the requests each reading resolves. See [the study](../study/README.md) for the graph calculation and [related work](related-work.md) for the overlap with earlier methods.

[Wait, read and execute in v1.3](task.md) · [v1.1 preprint](https://github.com/Sheldon2233/DepLoom/blob/v1.1/paper/DepLoom.pdf) · [Worked examples](examples.md) · [Replay protocol](../replay/README.md)

DepLoom maps a candidate stopping motion to one archived depth address. The camera, motion family and visible ray coordinates are given. The available actions are **read one tile** or **skip**. Each replay begins from the same state for all selectors.

## Inputs and decisions

| Stage | Information available | Output |
|:--|:--|:--|
| Current observation | Current depth signature, calibration, object shape and motion bound | Compatible present positions |
| Candidate evaluation | Request, time window, historical timestamps and unmasked ray coordinates | Predicted supports for possible readings |
| Selection | Predicted supports and clearance constraints | One address or skip |
| Verification | Measured bits from the selected tile and current observation | Proceed only if every remaining position clears the requested step |
| Offline comparison | Current-only, selected-tile and full-archive decisions | Recoverable waits and recoveries |

The visibility record marks where a reading could be obtained. The actual hit or background bits at those locations remain unavailable to the selector.

## The ranking rule

For request $d$ (path and dispatch delay), let $F_d$ be the clear positions among the current candidates $X$. We count only requests for which at least one position still blocks motion. For visible ray $r$ and possible bit $b$, let $A_{r,b}$ contain the current positions from which some feasible history could produce that bit.

$$
C_d(q)=\bigcup_{r\in q,\,b\in\{0,1\}:\ A_{r,b}\subseteq F_d} A_{r,b},
\qquad Q(q)=\sum_d |C_d(q)|.
$$

A possible bit contributes when all positions it admits clear the request. The union prevents repeated counting of a position for the same request. Each compatible center has unit weight. The model uses ray coordinates and displacement bounds to predict both outcomes.

The ablation *Coverage on ties* maximizes the number of requests with a nonempty set $C_d(q)$ and uses $Q$ only among the maximizers. Remaining ties favor the newer tile, then fewer visible rays and fixed address order. With one direction and one instant all positive candidates support the same request. The two coverage rules then give the same choice.

After selection, all bits in the read must agree with the **same history**. An empty set of feasible histories or any remaining blocker yields a wait. An all-zero ranking skips retrieval and keeps the current-only decision. See the [selector](../replay/src/choose_tile.py), [bowl checks](../replay/src/check_query.py) and [carton replay](../replay/src/crossing.py).

## Relation to existing approaches

| Work | Decision studied | Connection to this experiment |
|:--|:--|:--|
| [NanoMap](https://doi.org/10.1109/ICRA.2018.8463195) and [Lee et al.](https://arxiv.org/abs/2411.04326) | Search past measurements for spatial or path queries | DepLoom fixes a budget of one tile and compares the positions that its possible returns could resolve. |
| [Visibility-aware mobile grasping](https://arxiv.org/abs/2605.02487) | Control the camera to address visibility during grasping | The observed viewpoints are fixed here. The decision is which address to read. |
| [Athena](https://doi.org/10.3390/jsan7010005) | Schedule sensing and reuse around a decision variable | The stopping geometry supplies the blockers and a motion bound maps them to possible historical returns. |
| [EC²](https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html) and [DIRECT](https://doi.org/10.1609/aaai.v29i1.9694) | Select tests to distinguish hypotheses or resolve decision regions | Only the first EC² test under disjoint labels, uniform compatible histories and equal costs is evaluated. The archived name `direct` refers to that implementation. |
| [Covering lower approximations](https://doi.org/10.1186/s40064-016-2670-y) | Union of covering elements contained in a target set | The set operator is established. Here its elements are supports of possible historical returns, and the target set depends on stopping clearance. |

The compared numerical rules are listed in [the data dictionary](../data/README.md). The other works above provide context. The repository contains no empirical head-to-head comparison with a complete mapping, active camera or multi-step DIRECT system.

## A diagnostic for joint patterns

For a given tile, let $P_x$ contain all patterns that could arise from histories ending at position $x$. Let $B_d$ contain the patterns possible at blocking positions, and let $H_d$ be the Cartesian product of their one-ray projections. A joint pattern can resolve a position if $P_x$ contains a pattern outside $B_d$. A single bit can do so if $P_x$ contains a pattern outside $H_d$. The difference arises when every bit is individually consistent with some blocker, yet no blocking history explains the complete pattern.

| Groups triggering retrieval | Groups | Candidate addresses | Joint support strictly larger | Of these, per-ray score zero |
|:--|--:|--:|--:|--:|
| Bowl, first batch | 366 | 2,104 | 154 | 58 |
| Bowl, additional batch | 354 | 2,023 | 166 | 62 |
| Cartons, 8 mm | 1,627 | 5,992 | 0 | 0 |

An address counts once per observation group. These are counts of candidate addresses, not decisions or trials. `python tools/compare_supports.py` checks each position and request, including nonconstant groups that skip retrieval. The actual frequency of a useful pattern is a separate quantity.

## Scope of the original experiments

The bowl uses synthetic occlusion masks and prescribed motion. The cartons use exported visibility and known rail geometry. The selector has a one-transfer constraint and the verifier samples time at 1 ms. The follow-up in v1.2 measures query time under several storage layouts and runs repeated kinematic tasks. A physical evaluation still needs independent clearance measurements and the cost of estimating visibility.
