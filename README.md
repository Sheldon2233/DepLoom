<div align="center">

# DepLoom
### Choosing Two Cached Depth Tiles for Deadline-Constrained Transfers

**Active perception · Robot motion planning · Depth history retrieval**

**MASHIRO MAO** · Robotics preprint · v1.4 · December 2026

[**Short paper · 5 pages**](paper/DepLoom-Short.pdf) &nbsp; · &nbsp; [**Full paper · 18 pages**](paper/DepLoom.pdf) &nbsp; · &nbsp; [**Reproduce**](fork/README.md) &nbsp; · &nbsp; [**中文**](README.zh-CN.md)

[Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.4) · [Download ZIP](https://github.com/Sheldon2233/DepLoom/archive/refs/tags/v1.4.zip) · [Data](data/fork/README.md) · [Prior work](docs/overlap.md) · [BibTeX](paper/DepLoom.bib) · [Earlier versions](CHANGELOG.md)

</div>

DepLoom studies **when to query cached depth despite a feasible path**. It combines budgeted active sensing, adaptive information acquisition and deadline-aware motion planning for robot manipulation under occlusion.

A robot can go around a row of moving fixtures. The detour is clear, but it may leave too little time for the next operation. **Which two pieces of cached depth could establish a shorter crossing?**

One read alone may leave every shortcut closed. Reading the obstacle shared by two gaps first can tell the robot which of its neighbors to check. DepLoom plans the first address together with the decision to stop, check the left neighbor, check the right neighbor or look farther away.

[![An arm crosses a bank of sliding fixtures. Two possible historical returns lead to different second addresses. One example compares two dispatches at 64 ms.](figures/fork/branch.svg)](docs/selection.md)

In the lower example, the two policies pay for two tiles and dispatch at **64 ms**. The fixed pair leaves the arm with the detour. Reading tile 2 first and then tile 3 qualifies a short crossing. The transfer and downstream operation finish in 1,543 ms instead of 2,101 ms, against a 1,902 ms deadline. [Follow the raw returns](docs/selection.md) · [Editable diagram](figures/editable/branch.drawio) · [Successful and missed transfers](figures/fork/traces.svg)

## Research questions

- **Value of information.** When should a robot inspect an uncertain shortcut if a clear detour already exists?
- **Sequential sensor selection.** Can two individually insufficient depth measurements establish clearance between moving obstacles?
- **Adaptivity gap.** How much does a conditional second query gain over a fixed query order with adaptive stopping, and when can free skips recover the same policy?

**Related areas** include active feature acquisition, decision-theoretic planning, stochastic probing, motion planning under uncertainty and MuJoCo simulation with a Franka Research 3 arm. [Closest prior work and differences](docs/overlap.md) · [Two-query algorithm](docs/selection.md)

[中文研究问题](README.zh-CN.md) · 主动感知 · 历史深度检索 · 遮挡下的机器人运动规划 · 序贯观测选择

## What changes under a shared deadline?

The comparison holds visit order, motion choices, preview and clearance tests fixed. The fixed policy optimizes both potential addresses **for each preview**. It can stop after any return and choose the final path from the observed evidence. The adaptive policy can also condition the second address on the first response. That option changes which first address is worth buying.

| Simulated task | Best fixed prefix | Adaptive | Difference in percentage points (95% interval) |
|:--|--:|--:|--:|
| Cartesian transfer, primary | 51.13% | 53.62% | +2.49 [2.37, 2.62] |
| Cartesian transfer, shifted | 53.07% | 55.76% | +2.69 [2.57, 2.81] |
| Planar FR3 transfer | 55.80% | **59.48%** | **+3.68 [3.53, 3.83]** |
| Three stations, primary | 44.23% | 46.32% | +2.09 [1.85, 2.33] |
| Three stations, shifted | 45.73% | 47.94% | +2.21 [1.99, 2.43] |

Entries are model-expected on-time completion. Each transfer allows up to two serial reads at 12 ms each. Three-station orders share four credits and keep the station sequence fixed. The arm panel uses 25,200 common histories evaluated at three speeds within 1,200 layouts. The 95% intervals use 20,000 paired block resamples. The [arm results](data/fork/retimed/confirm.csv) include sampled outcomes as well. The adaptive method wins 3,260 and loses 373, for 44,672 versus 41,785 completions over 75,600 evaluations.

[![Arm completion across three speeds and comparisons at equal time, matched expected purchases and different access rights.](figures/fork/gain.svg)](data/fork/retimed/confirm.csv)

## What explains the 3.68 points?

- **Spending matters.** The methods average 0.988 and 0.820 reads. Constraining the adaptive plan to the fixed rule’s expected spending at each preview retains **1.73 points** [1.66, 1.80]. Forcing both to take exactly two reads gives 57.06% versus 52.83%, a **4.23-point** difference. Compulsory reads can waste time.
- **The first choice and stopping rule matter together.** Keep the fixed first choice, then optimize the next action and the gain is 2.58 points. Preserve its buy-or-stop decisions as well and switching the second address alone adds just 0.00035 points. [Paired interventions](data/fork/retimed/compact.csv)
- **A clear detour and a clear shortcut have different implications.** In 53,174 evaluations no individual tile could reveal a faster path at the one-read clock. These contribute 90.07% of the expected gain. When the preview already permits an interior shortcut, the advantage is 0.16 points. [All groups](data/fork/retimed/confirm-groups.csv)
- **Simple alternatives work well.** A probability threshold tuned on development data reaches 50.05%. A deadline-weighted adjacent-pair score with optimal continuation reaches 59.19%. Restricting second reads to neighbors reaches 59.34%. The full search adds **0.14 points** over this last policy.

**When the detour still has a chance.** In a post hoc split, 27,590 evaluations have a viable but uncertain detour, no faster route in the preview and no single tile that could open a faster crossing at the first clock. Expected completion rises from 45.19% to 50.42% (+5.23 points, 95% interval 5.03 to 5.43), or by 2.75 points with the conditional spending limit. The adjacent-only policy matches the optimum throughout this group. These are the same histories as in the main table. [All 12 cells](data/fork/opportunity-cells.csv) · [Contrasts](data/fork/opportunity-gaps.csv)

## What does the theory predict?

With a first address fixed, a common second address is sufficient exactly when the sets of optimal partners intersect across the supported replies. Stopping is available in every partner comparison. Global equality requires such a first address among the adaptive optima, including immediate dispatch if it ties.

Let $B$ be success with preview evidence at the two-read clock, $F$ the best fixed success and $A$ adaptive success. For $B<1$ put $f=(F-B)/(1-B)$. With independent conditional replies and one route per gap, the sharp bound is

$$0\leq\frac{A-F}{1-B}\leq\min\{1-f,2f(1-f)\}\leq\frac{1}{2}.$$

A five-slider family approaches this curve. Only two neighbors share a passage with a first address. An independent distant request can still rescue a branch when both neighbors fail. The [rational checks](fork/bound.py) enumerate every first choice and fixed pair. The [per-preview audit](data/fork/curve.csv) checks both stopping rules across 705,600 inputs, including repeated conditions.

[![Three continuations in the sharp example and a histogram of normalized gains for planar arm previews.](figures/fork/curve.svg)](paper/DepLoom.pdf)

The [planner](fork/bank.hpp) groups replies by their effect on the two incident gaps at both dispatch times. A [two-sweep search](fork/envelope.hpp) solves the two-request problem in $O(R+L\log L)$ time for $R$ supported replies and $L$ gaps. A [linear shortlist](fork/shortlist.hpp) certifies optimal success in 75,546 of 75,600 arm evaluations and loses success in one. An [exact lazy index](fork/lazy.hpp) builds a new distant ranking only when a bound leaves the choice unresolved. [Algorithm and worked example](docs/selection.md)

## When should the controller fetch the whole frame?

[![How mask width, read count, transaction delay and motion flexibility change the advantage.](figures/fork/conditions.svg)](data/fork/README.md)

With two reads, a preordered list with free forward skips can express **every** adaptive second choice. At five reads and 1 ms per request, even the fixed-prefix gap falls to 0.015 points. When one transaction can return all five tiles, an optional bulk fetch reaches 63.34%. With a fast lift the adaptive advantage at equal slack is 0.061 points. With all integer lateral offsets it is 1.49 points. An [expected allowance study](data/fork/retimed/mean.csv) removes the hard cap.

The 12 ms charge is a simulation parameter. In two local CPU measurements on 576 resident TUD-L frames, decoding all five individually compressed strips took a median 0.80 and 0.98 ms. A full frame is an attractive choice on this machine. These measurements cover decoding and extraction. The [timing protocol](fork/storage.py) and [repeat](data/fork/repeat/storage-summary.csv) are available.

The arm study uses prescribed kinematics, inverse dynamics and collision checks. The [clock correction](fork/retime.py) applies the same 160 ms minimum nonzero stroke to every policy. Both sets of results are archived. The [Cartesian servo test](data/fork/servo.csv) is a separate simulation. Physical execution and end-to-end archive latency remain open experiments.

## Why change the task from v1.3?

In the [previous four-visit study](https://github.com/Sheldon2233/DepLoom/tree/v1.3), changing visit order first accounted for 4,764 of 5,421 additional completions. The last joint decision accounted for 277. On those same 98,304 paths, the new [two-request comparison](data/fork/route.csv) adds **38 completions** over a fixed prefix. Requiring the first test to be able to open an option immediately wins 12 more than the adaptive forecast. The new bank isolates shared boundaries with a fixed destination. Its larger effects concern that geometry. [Development cases and closest studies](docs/overlap.md) · [Version history](CHANGELOG.md)

## Reproduce

From the repository root with Python 3.12 and NumPy, run

```bash
python fork/theorem.py
python fork/bound.py
python fork/check.py --resample
```

The [reproduction guide](fork/README.md) covers a new simulation from seeds, C++17, MuJoCo, external assets, plotting and Typst compilation. All tables, including ties and negative controls, have a [data guide](data/fork/README.md). The [original replay](replay/), [four-visit experiment](study/README.md) and [older comparison notes](docs/related-work.md) remain available.

## Cite

```bibtex
@misc{mao2026deploom,
  author = {{MASHIRO MAO}},
  title = {{DepLoom}: Choosing Two Cached Depth Tiles for Deadline-Constrained Transfers},
  year = {2026},
  note = {Technical preprint, version 1.4},
  url = {https://github.com/Sheldon2233/DepLoom/releases/tag/v1.4}
}
```

[Provenance, credits and terms](NOTICE.md) · [Citation metadata](CITATION.cff) · [Typst sources](paper/)
