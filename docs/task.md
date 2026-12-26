# Choosing a visit, a read or a wait

[Full paper, Sections 9–13](../paper/DepLoom.pdf) · [Five-page version](../paper/DepLoom-Short.pdf) · [Design](../study/joint-protocol.md) · [Reproduction](../study/README.md) · [Data](../data/study/README.md)

## The decision at the camera

Every 40 ms the simulator produces a calibrated view. At each decision the controller sees the current target bits at rest, along with the tool poses and visibility masks of the last three exposures. It may keep earlier observations acquired at decisions. It may buy **one strip from one of those three exposures**. Its answer is the complete bit pattern on visible rays. The bit identifies whether that ray hits the top of the disk. Unknown and occluded measurements contribute no target bit.

The controller retains sets of feasible centers. An update intersects the observed layer with a compatible set and propagates support along the lattice in both directions. A ranking probability never removes a feasible center. Each action must pass for every remaining center at the actual delay. The monitor checks the interpolated motion at 1 ms resolution against the simulated trajectory.

A visit takes 320 ms including dispatch, a 240 ms out-and-back excursion and dwell. A free dispatch starts at 40 ms. A paid dispatch starts at 42 ms in the main comparison. A retry costs 80 ms, including a failed query if there was one. A read uses a credit even when it ends in a wait. With four visits and 1,920 ms, a route can accommodate eight waits. All v1.3 controllers stop when the remaining visits can no longer fit. A failure contributes 1,920 ms to capped duration. The historical v1.2 experiment continued while a single visit still fit. Compare transfer counts **within** a stopping rule.

## The two questions

**Fixed order.** Alternate A, B, A, B or the reverse. A clear visit goes ahead. When blocked, the forecast reads only if some return can release the next visit and the expected chance of finishing exceeds the value of waiting. [Fixed controller](../study/forecast.py) · [Simulator](../study/dispatch.py) · [Per-ray controls](../study/transport.py)

**Two rounds.** Each round requires one A and one B. The order within each round is free for every controller. A direction that passes now may be easy to verify again after a return. A narrow chance to serve the other direction may expire. The controller may wait despite a certified visit or read despite having a feasible choice. [Controller](../study/policy.py) · [Simulator and variants](../study/rounds.py)

## How the choice is made

1. Evaluate waiting and each free, certified visit. Call the best estimated completion probability **V₀**.
2. For each address, predict the entire set of possible response patterns from the compatible paths. **U** is the probability that a response certifies a direction unavailable before the read. Keep addresses with U greater than zero.
3. For each eligible tile, group paths by their predicted response. Within each group choose one action for all paths, including a possible wait. Average the resulting probability of completion over the groups. Call it **V**. The controller knows these probabilities before seeing the actual response.
4. Buy the best tile when a credit remains and V exceeds V₀ by more than 0.01. The threshold is a development choice. It represents a trade-off between estimated task success and paid access. The 2 ms dispatch charge enters the separate clearance test.
5. Apply the action for the actual pattern and update the feasible histories. Replan at the next decision. Equal action values favor execution and then the preferred side. Address ties favor newer frames, fewer visible rays and strip ID.

The forecast assumes no additional paid observations after the first decision. It propagates the hidden motion and predicted free views, taking the first certified target at future decisions. The online policy can use the remaining budget when it replans. The local motion model mixes uniform and persistent transitions equally at the oldest of four frames, with zero incoming displacement. It conditions on retained feasibility and propagates the incoming edge and motion law through the forecast. Replanning resets the local probability model while preserving the constraints from acquired evidence.

The **one-candidate rule** ranks by U, then computes V for that address alone. The **probability-only gate** ranks by U and reads at or above 0.055. The **separate** rule uses the same action planner but reads only when every direction is blocked. It picks the highest probability of clearing a visit. The [method dictionary](../data/study/README.md) gives the exact program names.

## Two actual trajectories

[![Before and after a read, with aligned timelines](../figures/order.svg)](../data/study/task_examples.csv)

**Gain.** At 1,040 ms the policy has one credit left. It can visit A. A tile from 1,000 ms has six visible rays. The measured pattern 010000 reduces 38 current centers to three. B passes at the paid delay. Visiting B and then A finishes at 1,680 ms. If the controller starts with A, B remains blocked at 1,360, 1,440, 1,520 and 1,600 ms.

**Loss.** In a second route B is available at 720 ms. The forecast rises from 55.98% to 59.36% with a read. Its actual return leaves all four centers possible, and the controller still visits B. At 1,040 ms, a policy that retained its last credit can verify A. The joint policy has spent that opportunity. A [last-credit correction](../study/credit-protocol.md) gained one and lost one on separate follow-up paths. Both examples come from development and illustrate mechanisms.

Run `python study/cases.py` to regenerate the [decision traces](../data/study/task_examples.csv). Each row includes the initial directions, the actual tile if read, the surviving set and the time of dispatch. Values in the last columns are estimates before the simulated response.

## What the comparisons identify

[![Read gains in immediate and planned controllers](../figures/access.svg)](../data/study/contributions.csv)

The immediate controller gains 1,861 completions when allowed reads. The planner gains 2,165. Their difference of 304 estimates the change in the value of access **between action policies**. A different comparison holds the planner fixed and replaces its separate read rule with joint valuation. It yields 277 extra completions. These two contrasts reuse the same trajectories and cannot be added.

[![Paired outcomes by first disagreement](../figures/first.svg)](../data/study/first_summary.csv)

Joint and Separate make the same decisions throughout 77,108 of 98,304 routes. Their first difference is a read while a visit is already feasible on 5,671 routes (268 wins and 45 losses for Joint), a skipped purchase while blocked on 14,177 (82 and 35), and a different address on 1,348 (18 and 11). In the first group, 1,189 reads reveal a new direction and the robot takes it. These routes contribute 233 wins and two losses. The [first-difference analysis](../study/first-protocol.md) groups trajectories after the main comparison. It includes subsequent changes to both evidence and actions.

A controlled intervention instead permits a read only when blocked and retains joint valuation. This policy completes 44,823 routes using 27,821 reads. Allowing purchases when a motion is already feasible gives 244 more completions for 6,013 additional reads. The 223 net completions in the first row above refer to a different baseline and partition.

The [address substitution](../study/address-protocol.md) keeps the acquisition function and post-read planner fixed. It changes only the ranking after a purchase is authorized. Each policy visits its own subsequent states. First-test EC² and DIRECT are components in this comparison. The [read-rate control](../study/rate-protocol.md) uses two disjoint panels and chooses its probability threshold using only the development transfer count. The [latency and motion controls](../study/sensitivity-protocol.md) reuse the primary panels. No policy receives the actual motion regime as an input.

The [hindsight bound](../study/ceiling.py) is an offline search over wait, visit, no read and each possible actual tile at a decision. The search knows the realized trajectory but must pass the verifier using only evidence earned on each candidate schedule. A different true-center reference skips the observation constraint. The continuous filter consumes all exposures. Both have different access rights from the online selectors.

## When the forecast changes the answer

Increasing the extra delay from 2 to 20 to 40 ms reduces the joint gain over separate acquisition from 277 to 203 to 32 completions. At 40 ms, both camera intervals span zero. A forecast using only uniform moves at 2 ms gains 50 on uniformly moving obstacles and loses 147 on persistent ones. This reversal occurs on the same routes as the main test. The [full comparison](../data/study/sensitivity_pairs.csv) includes the 0.055 probability rule and both motion populations.

The [motion filter](../study/filter-protocol.md) uses 49,152 further trials, with seeds 7321037 and 8491021. The local controller restarts its motion weights at every decision. The filter carries the distribution over the motion law and incoming edge, predicts across the unobserved interval and conditions on the next acquired evidence. The verifier uses the same feasible set for a given observation history. We measure squared error of the estimated probability of persistent motion at the last attempted epoch, before its read. The simulator supplies the population label for evaluation alone.

| Initial persistent probability | Update | Mean squared error | Completed / 49,152 | Reads |
|:--|:--|--:|--:|--:|
| 0.5 | Restart | 0.184 | 22,519 | 16,912 |
| 0.5 | Carry | 0.042 | 22,533 | 16,654 |
| 0.1 | Restart | 0.308 | 22,468 | 13,832 |
| 0.1 | Carry | 0.065 | 22,506 | 14,146 |

With initial mass 0.5, the carried joint policy gains 13 and one completions over local restart. With mass 0.1, it gains 29 and nine. Only the 29-route contrast has a camera interval wholly above zero. At equal initial weights the carried joint controller wins seven more routes in aggregate than the carried 0.055 rule. At 0.1 it loses two. [Filter contrasts and intervals](../data/study/filter_pairs.csv)

## Reproduction scope

The [original plan](../study/route-protocol.md) and the [joint design](../study/joint-protocol.md) document successive experiments. The main comparisons use the same 98,304 routes for every clock and ablation. The last-credit and read-rate checks each add their own independent 98,304 disturbances, using the same geometry families. The motion-filter check adds its own 49,152 routes. Each follow-up is reported separately. The results describe kinematic motion, exact simulated labels and a finite lattice. The recorded TUD-L experiment tests depth consistency independently of this controller.

No robot processes or drivers are required. Run `python study/reproduce.py --quick` to check the tables and `python study/reproduce.py --geometry --jobs 2` for the full simulation. See the [study guide](../study/README.md) for dependencies, external data and timing.
