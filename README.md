<div align="center">

# DepLoom
### Selecting One Cached Depth Tile Under Occlusion

**MASHIRO MAO** · Robotics technical preprint · v1.3 · December 2026

[**Short paper · 5 pages**](paper/DepLoom-Short.pdf) &nbsp; · &nbsp; [**Full paper · 34 pages**](paper/DepLoom.pdf) &nbsp; · &nbsp; [**Reproduce**](study/README.md) &nbsp; · &nbsp; [**中文**](README.zh-CN.md)

[Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.3) · [Download ZIP](https://github.com/Sheldon2233/DepLoom/archive/refs/tags/v1.3.zip) · [Simulation video](figures/crossing.mp4) · [Results](data/study/README.md) · [Prior work](docs/related-work.md) · [BibTeX](paper/DepLoom.bib)

</div>

A robot carrying a load can reach A now. The wrist hides part of a moving obstacle, so B must wait. **Would one cached depth tile reveal that the robot should visit B first?** DepLoom evaluates the possible returns before fetching a strip, then checks the measured return against every compatible obstacle position.

[![A single historical strip reduces 38 possible centers to three. B becomes feasible. Taking B first makes both visits fit.](figures/order.svg)](data/study/task_examples.csv)

At 1,040 ms, only one read remains. The controller predicts a 32.06% chance of finishing with the best free action and 34.14% with a read. One hit among six visible rays leaves three possible centers. Both visits now pass. Starting with B finishes at 1,680 ms. Starting with A leaves B blocked until the deadline. [Paired example and counterexample](docs/task.md) · [Online policy](study/policy.py) · [Simulation](study/rounds.py)

## When does a better decision finish the task?

**Fixed order.** Changing only the address ranking recovers **8.81 percentage points** more single-step requests on a planar replay. The original four-visit test gives a different comparison. On 3,072 persistent-motion paths, mean and per-ray selection issue identical commands at identical times on 3,002 paths. Of the other 70, the mean wins 11 and loses four, a net **0.23 points**. With the per-ray read trigger held fixed, the mean loses four completions overall. [Single-step controls](data/study/factorial.csv) · [Schedule comparison](data/study/divergence.csv)

[![Of the 70 differing schedules, both policies miss 45 and both finish ten.](figures/schedules.svg)](study/bridge.py)

With fresh trajectories, two reads per route and identical memory, the completion forecast gains **seven completions out of 98,304** over immediate release under the same prior. Even a scheduler that sees the full trajectory in advance can complete only 35,240 routes using the allowed observations, compared with 34,759 online. [Bound and assumptions](study/ceiling.py)

**Two rounds with a choice of order.** Each round requires one visit to A and one to B. All policies can choose either first. Each has two paid reads over the entire 1,920 ms route, one per decision at most. They share camera geometry, the initial preference and the underlying disturbance. Each policy sees only the observations it acquires along its own schedule. A read costs 2 ms of dispatch delay. This is a second task with its own controls.

| Policy | New paths / 49,152 | Shifted cameras / 49,152 | Completion | Total reads |
|:--|--:|--:|--:|--:|
| Immediate release | 19,339 | 20,307 | 40.33% | 46,527 |
| Earliest cutoff | 20,331 | 21,343 | 42.39% | 45,883 |
| Plan visit order | 21,731 | 22,679 | 45.18% | 44,342 |
| Plan order and waiting without reads | 20,867 | 22,035 | 43.64% | 0 |
| Same planner, separate read rule | 21,905 | 22,885 | 45.56% | 43,599 |
| Read only when blocked | 21,930 | 22,893 | 45.60% | 27,821 |
| Score one candidate | 22,031 | 23,036 | 45.84% | 33,496 |
| **Joint wait, read and execute** | **22,029** | **23,038** | **45.84%** | **33,834** |

The joint rule compares the best free action, including waiting, with the value of reading and choosing an action after the response. A read must have some chance of opening an additional direction. The estimated gain in completion probability must exceed 0.01, set in development.

* **Where the 5.51 points come from.** In successive comparisons, planning the order adds 4,764 completions. Allowing deliberate waits adds 380. Changing acquisition adds 277. These increments depend on the comparison order.
* **Holding the action planner fixed.** Relative to separate acquisition, joint decisions gain 0.252 points (95% camera interval 0.167 to 0.338) and 0.311 points (0.216 to 0.425). They use 22.4% fewer transactions and 14.6% fewer visible target bits. A controller with no historical reads and the same planner finishes 2,165 fewer routes.
* **How much scoring is necessary?** Selecting one candidate by its probability of opening a direction matches full scoring in total completions, with 338 fewer reads. On fresh follow-up trajectories a simple 5.5% probability cutoff, matched to the development read count, comes within 0.057 and 0.006 points of full scoring. The second interval includes zero.

[![Paired completion gains and camera-level uncertainty. The right panel resolves the smaller differences between read rules.](figures/outcomes.svg)](data/study/task_pairs.csv)

[![First decision that differs between Joint and Separate. The largest net gain occurs when Joint reads while one side is already clear.](figures/first.svg)](data/study/first_summary.csv)

Joint and Separate make identical decisions on 77,108 routes. Among the rest, **223 of the 277 net extra completions** occur on routes where Joint first reads while a visit is possible. Another 47 come from routes where it initially skips a read while blocked, and seven from routes where the policies choose different tiles. The counts include later actions. [How the groups are defined](study/first-protocol.md)

[![The benefit of history with planning and with immediate release.](figures/access.svg)](data/study/contributions.csv)

**When the read advantage shrinks.** With the same order and wait planner, joint acquisition gains 277 completions at 2 ms of extra delay and 32 at 40 ms. Under a uniform-only forecast at 2 ms it loses 97. In these last two conditions both camera intervals include zero. On a separate set of 49,152 routes, carrying the estimated motion law across visits reduces its Brier score from 0.184 to 0.042 with equal initial weights, yet adds only 14 completions. [Delay and prior sweep](data/study/sensitivity_pairs.csv) · [Motion filter](data/study/filter_pairs.csv)

[Controller and results guide](docs/task.md) · [Primary design](study/joint-protocol.md) · [Address substitutions](data/study/address_pairs.csv) · [Rate control](data/study/rate_pairs.csv) · [All paired results](data/study/task_pairs.csv)

These are kinematic simulations. MuJoCo supplies ray visibility at 127 tool poses per camera. The moving disk follows a lattice and observations have exact target labels. The simulator checks the 2 mm reserve every millisecond. The main panels reuse the same 98,304 routes across tasks and policies. The CPU timing study is separate from the assumed transfer delay.

## A single read under occlusion

A robot is carrying a cup past a moving bowl. Its wrist blocks the latest view. **Which strip of an earlier depth image could change the decision to wait?**

[![Two historical tiles tie in position coverage. The older one has higher expected gain but leaves this particular motion blocked.](figures/choice.svg)](docs/examples.md)

Both strips cover 2,091 pairs of possible positions and requests. The older strip gains **24.89 requests per history** on average, compared with **24.25** for the newer one. In the last two rows a separate replay of the same history shows what each address would return. The policy can read just one. [Run this example](study/example.py) or [inspect the six candidate tiles](docs/examples.md).

## What the graph computes

A request is a motion and a dispatch delay. At selection time, the controller knows the current view, its past poses, calibrated visibility and the bound on obstacle motion. It can predict what a strip would show for each possible state. It has yet to see the actual historical measurements.

1. **Work backward from clearance.** For each motion, find the first delay that fails at each possible current position. Pass the earliest reachable failure backward through the motion graph. Merge vertices that predict the same complete tile response.
2. **Count the decisions a read can change.** Combine the number of paths reaching each vertex with the number of compatible continuations. Weight its additional passing requests by that count. The best mean matches direct enumeration on **65,487 candidate addresses** across 9,830 observation groups.
3. **Find where that choice loses.** Propagate the largest alternative gain along feasible paths. This gives the worst loss against a single address chosen with knowledge of the history. A further pass identifies a competing tile and the smallest change to the prior that can bring it level.
4. **Verify the measured tile.** Release a requested motion only if it passes for every surviving history. The worked example shows why a high score cannot authorize motion by itself.

[Selector](study/envelope.py) · [Stability and counterexamples](study/stability.py) · [Bounded errors](study/bit_errors.py) · [Two-read policy](study/two.py) · [Derivations](paper/main.typ)

[Version 1.1](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.1) already computed the mean by enumeration as a reference. [Version 1.2](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.2) introduced a graph calculation for the mean, the largest loss and sensitivity to the prior. It measures how much of the shortfall is attributable to ranking and how much requires different information. The [comparison with prior work](docs/related-work.md) covers historical depth retrieval, decision-guided sensing, value of information and decision regions.

## How much can one read recover?

A recoverable wait is a request that the current view blocks and the complete archive would clear. Each method can read at most one historical tile. All use the same post-read check. The metric pools requests over the 40–80 ms window. **These percentages concern single decisions.** Task completions appear below.

| Selection rule | Bowl 1 | Bowl 2 | Cartons | Planar disk |
|:--|--:|--:|--:|--:|
| Coverage on ties | 56.34% | 58.39% | 91.45% | 69.63% |
| Per-ray coverage | 58.07% | 59.57% | 94.99% | 76.09% |
| Joint position coverage | 58.86% | 60.90% | 94.99% | 78.92% |
| EC², first test | 54.93% | 57.70% | 96.16% | 73.07% |
| DIRECT, first test | 54.32% | 56.91% | 96.16% | 72.75% |
| Mean gain, same trigger as per ray | 60.10% | 62.29% | 96.61% | 84.90% |
| **Mean gain, graph or enumeration** | **60.10%** | **62.29%** | **96.61%** | **86.10%** |
| Full-archive recoverable waits | 39,543,751 | 38,126,824 | 8,374,287 | 18,431,921 |

The mean rule directly optimizes this metric for equally weighted compatible histories. On the plane, at **2,439,467 reads for each policy**, changing only the ranking adds 1,623,018 recoveries, or **8.81 percentage points**. Allowing another 85,533 reads brings the gain to 10.01 points. Among all 42,713,538 excess waits, the mean resolves 37.16% and even the full archive resolves only 43.15%.

[![Decomposition of the additional waits that require better ranking, knowledge of the history or several reads.](figures/gap.svg)](data/study/gaps.csv)

On the bowl fixture, the hidden history accounts for much of the gap. On the plane the ranking and the unavailable history cost similar amounts. EC² and DIRECT are evaluated under the same first-test budget, with an additional test for overlapping admissible motions. [First-test code](study/direct.py) · [Block comparisons](data/study/paired.csv) · [Counts](data/study/gaps.csv)

## When does selecting a tile pay off?

**Computation.** For one group of 6,136 compatible histories, mean and worst-loss scoring takes 0.872 ms on the graph and 15.60 ms by explicit enumeration. Both receive precomputed response codes. A prebuilt index is faster for the mean alone when the geometry repeats. [Timing scope](study/README.md#local-timing)

**Storage.** On 184 paired MuJoCo depth histories, the median CPU times below include selection, access, decoding where needed and filtering of the candidate states. Geometry and predicted codes are resident. Full reads skip selection. The full archive resolves 1,123 requests before charging time, compared with 999 for one selected band. [Measurements](data/study/online.csv)

| Historical storage | Mean, one tile | All available tiles |
|:--|--:|--:|
| Individually compressed bands | 0.575 ms | 2.697 ms |
| Raw range arrays | 0.261 ms | 0.041 ms |
| Pre-extracted bits | 0.259 ms | 0.020 ms |

**Original v1.2 route comparison.** When a wait yields new observations, local gains can shrink. In 36,864 first-release episodes the mean adds 108 releases over per-ray coverage. In a separate four-visit kinematic task, an assumed 2 ms per transaction gives the following paired results. The same disturbance streams are used for every controller. The service cost is a sensitivity setting, independent of the CPU measurements above.

| Four visits by 1,920 ms | Uniform / 3,072 | Persistent / 3,072 | Tiles, persistent |
|:--|--:|--:|--:|
| Per-ray coverage | 869 | 1,204 | 6,585 |
| Mean, same trigger | 869 | 1,200 | 6,595 |
| Mean | 869 | 1,211 | 10,024 |
| Fixed pair with early stop | 869 | 1,222 | 16,898 |
| Adaptive, up to two | 871 | 1,227 | 17,230 |
| Full archive in one transaction | 872 | 1,234 | 87,610 |
| Continuous filter | 881 | 1,291 | 0 retrospective |

Under persistent motion the mean adds seven completions, or 0.23 points. The paired camera bootstrap interval runs from −0.07 to +0.59 points. With the original read trigger it completes four fewer tasks. Continuously processing every exposure yields the highest completion count here and incurs processing outside the historical transfer count. [All service costs](data/study/route_totals.csv) · [Paired differences](data/study/comparisons.csv) · [Task design](study/route-protocol.md)

## What happens when observations disagree?

A [recorded-depth diagnostic](study/temporal-protocol.md) uses **576 TUD-L depth frames**. In 96 four-frame evaluation clips, strict 10 mm agreement at every predicted hit retains six reference tracks. An empirically calibrated mismatch threshold retains 95, including 54 in which the annotated track is the sole survivor among nine alternatives. The clips include supplied poses and synthetic translations. This tests consistency of observations, separately from robot motion.

In a [bounded-error simulation](study/bit-protocol.md), one historical bit may flip. Keeping the same error-tolerant verifier, optimizing for the worst return raises guaranteed planar recovery from 24.17% to 25.43% and reduces clean recovery from 50.27% to 48.89%. A measured error distribution and an independent clearance reference remain necessary for physical deployment.

[![Carton task in the original MuJoCo kinematic fixture.](figures/crossing.png)](figures/crossing.mp4)

*The earlier carton replay illustrates the motion geometry.* [Video](figures/crossing.mp4) · [Earlier figures](figures/editable/) · [Original numerical supplement](data/RESULTS.md)

## Reproduce

```bash
git clone --branch v1.3 --depth 1 https://github.com/Sheldon2233/DepLoom.git
cd DepLoom
python -m pip install numpy==2.5.5
python study/example.py
python study/reproduce.py --quick
```

The quick run tests the code and audits the saved results. The [study guide](study/README.md) covers the full replay, regeneration of MuJoCo rays, optional external depth data and machine-specific timing. [Tables and units](data/study/README.md) · [Original replay](replay/README.md) · [Version history](CHANGELOG.md)

Rebuild both papers with Typst 0.15.1 from the repository root.

```bash
typst compile --root . paper/main.typ paper/DepLoom.pdf
typst compile --root . paper/short.typ paper/DepLoom-Short.pdf
```

## Citation

This is a self-published technical preprint. It has not undergone peer review. Please cite the version used.

```bibtex
@misc{mao2026deploom,
  author = {{MASHIRO MAO}},
  title = {{DepLoom}: Selecting One Cached Depth Tile Under Occlusion},
  year = {2026},
  note = {Technical preprint, version 1.3},
  url = {https://github.com/Sheldon2233/DepLoom/releases/tag/v1.3}
}
```

[CITATION.cff](CITATION.cff) · [BibTeX](paper/DepLoom.bib) · [Credits and disclosure](NOTICE.md) · [Report a reproduction issue](https://github.com/Sheldon2233/DepLoom/issues)
