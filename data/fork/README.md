# Data dictionary · v1.4

[Study guide](../../fork/README.md) · [Main experiment](retimed/confirm.csv) · [Worked transfer](../../docs/selection.md) · [Preprint](../../paper/DepLoom.pdf)

## Start with the correct clock

**Use `retimed/` for the arm numbers quoted in the paper.** Every nonzero stroke there takes at least 160 ms. The original arm panel remains at the top level under the same stems. Both clocks operate on the same trajectories with the same service draws. The [diagnostic and rationale](../../paper/DepLoom.pdf) explain why timing changed. Stage, three-station and four-visit results stay at the top level and each has its own time convention.

`p` and other success probabilities are fractions from 0 to 1. Multiply by 100 to get percent. Differences ending in `_pp` are already in percentage points. `er` denotes expected number of reads. `done` and `reads` count realized successful trials and realized purchases. Times without an explicit subunit are in ms. Lengths are in mm. Negative address and route IDs represent an unused read or the fallback route. A blank expected value marks an unavailable or deliberately unreported quantity.

## Which file supports each claim?

| Question | Primary files | How to read them |
|---|---|---|
| Does the gain transfer to the old routes? | [Counts](route.csv), [paired differences](route_contrasts.csv), [development](bridge-dev.csv), [new trajectories](bridge-newpaths.csv), [new previews](bridge-newviews.csv) | Add only `newpaths` and `newviews` for 98,304. Both have 49,152 routes. `limited` follows the v1.3 access rule. |
| What happened in development? | [Earlier pilot](pilot.csv), [threshold search](tune.csv) | The four-position pilot and the 6,300-trial threshold development panel are separate studies. |
| How does a single stage perform? | [Policies](policies.csv), [contrasts](contrasts.csv), [preview groups](subgroups.csv), [mechanisms](mechanism.csv) | Select `primary` or `shifted` and group `all` for the two 37,800-trial panels. `planar` and `planar2` in these files denote smaller three-slider bypass tasks. |
| Which intervention helps? | [Stage purchases](purchases.csv), [frontier](frontier.csv), [expected spend](credit.csv), [arm](retimed/compact.csv), [arm intervals](retimed/compact-strata.csv) | `root` keeps the fixed first choice and can replan. `mask` also preserves every purchase decision. `local` caps conditional spending. `short` uses one ranked distant candidate. `errors` counts strict success deficits of that shortlist. |
| How much does motion flexibility matter? | [Lift times](lift.csv), [preliminary kinematic study](arm.csv), [lateral paths](retimed/lateral.csv), [job comparison](retimed/confirm.csv) | `center`, `stops`, `eight` and `all` denote centerlines, travel-stop clipping, ±8 mm and the full integer-offset set. `free_z` allows lifting. `common_due` uses the faster job's deadlines but keeps motion planar. |
| What does the arm actually complete? | [Policies and paired intervals](retimed/confirm.csv), [groups](retimed/confirm-groups.csv), [inputs](confirm-inputs.npz) | `job=planar, speed_mm_s=0` is the equal-weight three-speed average. It comprises 25,200 histories evaluated three ways. Rows at 10, 20 and 40 use one speed. Zero denotes a pooled row. |
| Is the gain sensitive to the archive? | [Stage](access.csv), [arm 12 ms](retimed/budget.csv), [arm 1 ms](retimed/meter-1.csv), [mean constraint](retimed/mean.csv), [identity](retimed/identity.csv) | Hard cap, expected allowance and exact match to the route from a full scan answer different questions. `prefix` cannot skip over an address to inspect a later one. `sub` allows forward skips. |
| What happens to complete orders? | [Counts](orders.csv), [intervals](order_contrasts.csv), [primary lines](primary-line.csv), [shifted lines](shifted-line.csv), [primary allocations](primary-allocation.csv), [shifted allocations](shifted-allocation.csv) | 120 lines × 7 deadlines × 128 sampled orders per panel. Schedules such as `112` mandate one, one and two reads. The order of visits stays fixed. |
| Are the models and implementations consistent? | [Stage](audit.csv), [rays](rays.csv), [paths](geometry.csv), [arm ray reconstruction](retimed/rawcheck.csv), [branch comparison](lazy-check.csv), [success bounds](curve.csv) | Counts include repeated conditions. Numerical cross-checks of one data set are separate from out-of-sample comparisons. |
| How does low-level execution affect the result? | [Servo contrasts](servo.csv), [flags](servo_flags.csv), [arm paths](retimed/confirm-paths.csv), [forward kinematics](retimed/confirm-fk.csv), [link diagnostics](retimed/links.csv), [clearances](retimed/confirm-check.csv) | The servo study drives a Cartesian mass in MuJoCo. The FR3 tables give kinematic path tests and offline inverse dynamics. Torque fractions refer to the most loaded joint relative to its own limit. |
| How long does computation take? | [Planner](timing_summary.csv), [varied synthetic times](lazy-summary.csv), [storage](storage-summary.csv), [second run](repeat/) | Planners use nanoseconds, storage summaries use microseconds. The two 64-gap timing designs use different gap durations. Compare methods within a design. |

## The value of an observation when execution is possible

The [group means](opportunity.csv), [paired contrasts](opportunity-gaps.csv), [disjoint cells](opportunity-cells.csv) and [paired sums](opportunity-blocks.npz) use the retimed planar arm trials. We defined these intersections after inspecting the initial results. These analyses reuse histories and carry pointwise intervals. They add no independent trials.

- `late`, `at_risk` and `certain` describe a zero, strictly intermediate and unit probability of completing on time with immediate dispatch.
- `interior` and `outside` indicate which path the preview would choose. A tie stays on the clear outside route.
- `none` means no individual tile has any supported outcome that could shorten the best preview-only motion at the one-read clock. `some` means at least one does.
- The twelve cross-products partition the panel. Additional summaries overlap. `risk_outside_no_opener` is an alias of `at_risk-outside-none`. `starts` counts first requests by the adaptive plan and `silent` the subset with zero possibility of immediately opening a faster route. `share` weights a group by its contribution to the total expected gain.
- Differences in these contrasts are policy minus reference. `local` randomizes under the preview-level spending allowance. It has expected values only. See [opportunity.py](../../fork/opportunity.py).

## Pairing and intervals

In `contrasts.csv`, `order_contrasts.csv` and `route_contrasts.csv`, differences use policy minus reference. In `retimed/confirm.csv` and `retimed/lateral.csv`, `ref` names the comparator. `gain_pp` is **reference minus row policy**. The reference is adaptive in the primary comparison, forced adaptive for mandatory pairs and the combined policy for its self-comparison. `ref_wins` counts successes unique to the reference. Budget and mean-spending differences follow the adaptive-minus-row convention. A negative value means that the row policy did better. In the full-scan identity table, positive savings mean the optimal evaluation tree needed fewer reads.

Intervals use paired resampling of whole layouts within mask widths. The arm analysis keeps all 21 histories and all speeds in one layout together. For the three-station panel the unit is a line, including all its deadlines. The `*-blocks.npz` archives hold counts and sums for computing these contrasts. A row with `speed_mm_s=0` must never be added to its component rows. The mask, viability and first-opening groups can overlap. A share of aggregate gain uses the sum of paired differences in that group divided by the corresponding full-panel sum.

Conditional success integrates the terminal duration and the possible historical returns. Realized outcomes use one common history and terminal draw per trial. For example, 44,672 divided by 75,600 estimates sampled arm success. The reported 59.48% is the exact conditional mean over the tested preview distribution. The paired count difference of 2,887 gives 3.82 observed points compared with 3.68 expected points.

## Inspect one replay in Python

```python
from pathlib import Path
import numpy as np

root = Path("data/fork")
layout, trial = 542, 3
k = 21 * layout + trial
with np.load(root / "retimed/job-planar-2.npz") as d:
    for name in ["fixed", "adaptive"]:
        print(name, [int(d[name + "_" + suffix][k])
                     for suffix in ["i", "j", "r", "g", "t", "win"]])
with np.load(root / "confirm-inputs.npz") as inputs:
    print("layout", inputs["layout"][layout])
    print("service (ms)", 120 + int(inputs["noise"][k]))
```

The suffix of `job-planar-2.npz` denotes a speed in hundredths of a millimeter per millisecond, here 20 mm/s. The six entries give first and second addresses, purchase count, route ID, pre-service finish time and completion indicator. The [illustrated cases](../../figures/fork/traces.svg) use this layout and trials 17, 3 and 10. The scene was rendered after the decisions were computed.

The [curve archive](curve.npz) has keys `arm-10`, `arm-20` and `arm-40` in the same trial order. Each matrix has columns `B, F, A, local upper bound, forced F, forced A, forced local upper bound`. The local upper bound uses the best adjacent pair values and the best distant single at the delayed clock. The 4,572 cases with `B=1` have zero gain by construction. Normalized values in Figure 3 use the remaining 71,028 evaluations. The plot includes zero gains.

## Reproducibility

[check.py](../../fork/check.py) validates the linked tables and archives. [The runner](../../fork/reproduce.py) builds fresh data outside this directory. The [second run](repeat/) retains the six machine-dependent timing files. The other 124 files matched exactly on the reference environment. These counts exclude this guide and the duplicate measurements. The study retains the original models, exploratory settings, failed outcomes and timing corrections.
