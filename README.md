<div align="center">

# DepLoom
### Selecting One Cached Depth Tile Under Occlusion

**MASHIRO MAO** · Robotics technical preprint · v1.2 · December 2026

[**Short paper · 4 pages**](paper/DepLoom-Short.pdf) &nbsp; · &nbsp; [**Full paper · 20 pages**](paper/DepLoom.pdf) &nbsp; · &nbsp; [**Reproduce**](study/README.md) &nbsp; · &nbsp; [**中文**](README.zh-CN.md)

[Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.2) · [Download ZIP](https://github.com/Sheldon2233/DepLoom/archive/refs/tags/v1.2.zip) · [Simulation video](figures/crossing.mp4) · [Results](data/study/README.md) · [Prior work](docs/related-work.md) · [BibTeX](paper/DepLoom.bib)

</div>

A robot is carrying a cup past a moving bowl. Its wrist blocks the latest view. **If there is time to read just one strip of an earlier depth image, which strip could change the decision to wait?**

[![Two historical tiles tie in position coverage. The older one has higher expected gain but leaves this particular motion blocked.](figures/choice.svg)](docs/examples.md)

Both strips cover 2,091 pairs of possible positions and requests. The older strip gains **24.89 requests per history** on average, compared with **24.25** for the newer one. In the last two rows a separate replay of the same history shows what each address would return. The policy can read just one. [Run this example](study/example.py) or [inspect the six candidate tiles](docs/examples.md).

## What the graph computes

A request is a motion and a dispatch delay. At selection time, the controller knows the current view, its past poses, calibrated visibility and the bound on obstacle motion. It can predict what a strip would show for each possible state. It has yet to see the actual historical measurements.

1. **Work backward from clearance.** For each motion, find the first delay that fails at each possible current position. Pass the earliest reachable failure backward through the motion graph. Merge vertices that predict the same complete tile response.
2. **Count the decisions a read can change.** Combine the number of paths reaching each vertex with the number of compatible continuations. Weight its additional passing requests by that count. The best mean matches direct enumeration on **65,487 candidate addresses** across 9,830 observation groups.
3. **Find where that choice loses.** Propagate the largest alternative gain along feasible paths. This gives the worst loss against a single address chosen with knowledge of the history. A further pass identifies a competing tile and the smallest change to the prior that can bring it level.
4. **Verify the measured tile.** Release a requested motion only if it passes for every surviving history. The worked example shows why a high score cannot authorize motion by itself.

[Selector](study/envelope.py) · [Stability and counterexamples](study/stability.py) · [Bounded errors](study/bit_errors.py) · [Two-read policy](study/two.py) · [Derivations](paper/main.typ)

The [previous version](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.1) already computed the mean by enumeration as a reference. This revision gives a graph calculation for the mean, the largest loss and sensitivity to the prior. It measures how much of the shortfall is attributable to ranking and how much requires different information. The [comparison with prior work](docs/related-work.md) covers historical depth retrieval, decision-guided sensing, value of information and decision regions.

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

**Repeated motion.** When a wait yields new observations, local gains can shrink. In 36,864 first-release episodes the mean adds 108 releases over per-ray coverage. In a separate four-visit kinematic task, an assumed 2 ms per transaction gives the following paired results. The same disturbance streams are used for every controller. The service cost is a sensitivity setting, independent of the CPU measurements above.

| Four visits by 1,920 ms | Uniform / 3,072 | Persistent / 3,072 | Tiles, persistent |
|:--|--:|--:|--:|
| Per-ray coverage | 869 | 1,204 | 6,585 |
| Mean, same trigger | 869 | 1,200 | 6,595 |
| Mean | 869 | 1,211 | 10,024 |
| Fixed pair with early stop | 869 | 1,222 | 16,898 |
| Adaptive, up to two | 871 | 1,227 | 17,230 |
| Full archive in one transaction | 872 | 1,234 | 87,610 |
| Continuous filter | 881 | 1,291 | 0 retrospective |

Under persistent motion the mean adds seven completions, or 0.23 points. The paired camera range runs from −0.07 to +0.59 points. With the original read trigger it completes four fewer tasks. Continuously processing every exposure yields the highest completion count here and incurs processing outside the historical transfer count. [All service costs](data/study/route_totals.csv) · [Paired differences](data/study/comparisons.csv) · [Task design](study/route-protocol.md)

## What happens when observations disagree?

A [recorded-depth diagnostic](study/temporal-protocol.md) uses **576 TUD-L depth frames**. In 96 four-frame evaluation clips, strict 10 mm agreement at every predicted hit retains six reference tracks. An empirically calibrated mismatch threshold retains 95, including 54 in which the annotated track is the sole survivor among nine alternatives. The clips include supplied poses and synthetic translations. This tests consistency of observations, separately from robot motion.

In a [bounded-error simulation](study/bit-protocol.md), one historical bit may flip. Keeping the same error-tolerant verifier, optimizing for the worst return raises guaranteed planar recovery from 24.17% to 25.43% and reduces clean recovery from 50.27% to 48.89%. A measured error distribution and an independent clearance reference remain necessary for physical deployment.

[![Carton task in the original MuJoCo kinematic fixture.](figures/crossing.png)](figures/crossing.mp4)

*The earlier carton replay illustrates the motion geometry.* [Video](figures/crossing.mp4) · [Earlier figures](figures/editable/) · [Original numerical supplement](data/RESULTS.md)

## Reproduce

```bash
git clone --branch v1.2 --depth 1 https://github.com/Sheldon2233/DepLoom.git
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
  note = {Technical preprint, version 1.2},
  url = {https://github.com/Sheldon2233/DepLoom/releases/tag/v1.2}
}
```

[CITATION.cff](CITATION.cff) · [BibTeX](paper/DepLoom.bib) · [Credits and disclosure](NOTICE.md) · [Report a reproduction issue](https://github.com/Sheldon2233/DepLoom/issues)
