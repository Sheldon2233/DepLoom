<div align="center">

# DepLoom
### Selecting One Cached Depth Tile Under Occlusion

**MASHIRO MAO** &nbsp; · &nbsp; Robotics technical preprint v1.1 &nbsp; · &nbsp; December 2026

[**Paper (PDF)**](paper/DepLoom.pdf) &nbsp; · &nbsp; [**Simulation video**](figures/crossing.mp4) &nbsp; · &nbsp; [**Worked examples**](docs/examples.md) &nbsp; · &nbsp; [**Results**](data/RESULTS.md) &nbsp; · &nbsp; [**中文**](README.zh-CN.md)

</div>

As a robot carries a cup, its wrist obscures part of a rail. Four bowl positions fit the current view. Only one would block the next step. The controller can fetch **one of six historical depth tiles**. How can it tell which one to read before seeing any of them?

[![The controller ranks six addresses before reading depth. A ray in the middle tile of the previous frame can rule out the blocking position.](figures/selection.png)](docs/examples.md)

**The idea.** Work backward from the stopping constraint. For each historical ray, predict which current obstacle positions could have produced a hit or background. If a possible return rules out every blocker, count the positions it supports. Count each position once per path and dispatch time within a tile. Read the highest-scoring tile and verify the motion against **all** its measured returns.

**The finding.** Ranking by position coverage instead of using it to break ties changes 9 of 366 choices in the first bowl replay. Those changes recover 682,014 additional history–path–time decisions, raising recovery from 56.34% to 58.07%. A second scene shows why counting possible positions can mislead when some useful returns are rare.

[Download v1.1](https://github.com/Sheldon2233/DepLoom/archive/refs/tags/v1.1.zip) · [First public manuscript](https://github.com/Sheldon2233/DepLoom/blob/1073dbcc367de4685b12c2a7910c153fcd7fe664/paper/DepLoom.pdf) · [Version history](CHANGELOG.md) · [Cite](#citation)

## Try one decision

With Python 3.10+ and the standard library, run the following from the extracted repository.

```bash
python tools/explain.py --case ranking
```

The script computes all six scores from the current observation, historical visibility and motion geometry. It freezes both choices before replaying 6,330 compatible histories. Three candidates illustrate the tradeoff in mask 68, view 16.

| Tile | Supported path–time pairs | Position–request pairs | Recovered after the read |
|:--|--:|--:|--:|
| C at −80 ms · Coverage on ties | 82 | 1,052 | 56,640 |
| A at −40 ms · DepLoom | 41 | 2,091 | 153,486 |
| A at −80 ms · one-step EC² | 41 | 2,091 | 157,563 |

Both A tiles cover the same number of position–request pairs. The per-ray rule selects the newer one. The older one actually recovers 4,077 more decisions. [Inspect both outcomes and the six candidates](docs/examples.md#one-view-six-addresses).

## What the score measures

[Prior depth search](https://arxiv.org/abs/2411.04326) finds past views of a path. [Athena](https://doi.org/10.3390/jsan7010005) schedules sensing around decision variables. [EC²](https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html) values separation between classes of hypotheses. DepLoom asks which **visible archived rays could exclude the positions that block a particular motion** under a one-tile budget. The [method note](docs/method.md) gives the ranking equations, post-read verifier, comparison protocol and relation to [DIRECT](https://doi.org/10.1609/aaai.v29i1.9694).

## Results

A wait is *recoverable* when the current image requires waiting and the complete visible archive would permit motion. **Recovery** is the fraction of those waits resolved by the chosen tile. The unit is a single simulated decision. Trajectories and neighboring dispatch times share observations.

### Does position coverage matter beyond tie-breaking?

*Coverage on ties* is an internal ablation. It maximizes the number of supported path–time pairs and compares position coverage only among tied candidates. The per-ray rule ranks directly by position coverage.

| Bowl replay | Per ray | Coverage on ties | Difference in pp [95% interval] | Changed groups |
|:--|--:|--:|--:|--:|
| First 128 masks | 58.07% | 56.34% | +1.72 [0.66, 3.04] | 9 / 366 |
| Additional 128 masks | 59.57% | 58.39% | +1.18 [0.23, 2.44] | 5 / 354 |
| Equal rays, first batch | 52.01% | 48.96% | +3.05 [1.46, 4.93] | 15 / 223 |

The first row compares 22,961,427 and 22,279,413 recoveries out of 39,543,751. Differences use unrounded counts. Paired intervals resample whole masks 20,000 times. Both batches share one scene and motion family. The tie ablation and additional comparison are retrospective.

![Seven selectors and a separate comparison of 64 matched candidate pairs.](figures/recovery.png)

The right panel compares two candidates on their shared path–time set with equal ray counts. The broader candidate wins 50 pairs, ties once and loses 13. In the separate [changed-group analysis](data/changes.csv), the net difference in recoveries supported by one measured bit accounts for 97.11% of the first batch's gain over the tie rule.

### When do several rays help?

For the first bowl batch, scoring complete tile patterns recovers **58.86%**. The joint rule expands support in 154 of 2,104 candidate tiles in groups that trigger a read. In the additional batch it expands support in 166 of 2,023 candidates and recovers 60.90%. In the carton scene, the two rules support exactly the same position–request pairs at all 5,992 candidate addresses in groups that trigger a read. A [two-ray counterexample](docs/examples.md#two-background-returns) explains how a tile can score zero per ray yet support 3,813 position–request pairs jointly.

### How does timing affect the choice?

[![In the same simulated scene, a read resolves a left step while the right step must wait. Click for the video.](figures/crossing.png)](figures/crossing.mp4)

| Cartons, lateral step 26 mm | Per ray | Coverage on ties | One-step EC² |
|:--|--:|--:|--:|
| Select over 40–80 ms, evaluate at 60 ms | 98.65% | 90.41% | 94.22% |
| Same choices, pool all 41 times | 94.99% | 91.45% | 96.16% |
| Know 60 ms at selection | 98.45% | 98.45%¹ | 99.49% |

¹ With one direction and one time, all positive tiles tie on the path–time count. The coverage rules coincide by construction.

![A single camera view explains the effect of return frequency. Across all views, the sign of the comparison with EC² depends on dispatch time.](figures/timing.svg)

At 60 ms the window-based choice resolves **200,132 of 202,865 recoverable waits**, or **12.80% of all 1,562,976 excess waits** relative to exact positions. EC² leads across the full window. The advantage over the tie rule comes from two of eight sampling phases. Five phases tie and one favors the ablation. [Inspect the 648-history example](docs/examples.md#four-positions-or-six).

## Reproduce the paper

```bash
git clone --branch v1.1 https://github.com/Sheldon2233/DepLoom.git
cd DepLoom
python tools/verify.py
python -m unittest discover -s tools -p "test_*.py"
```

The verifier reconstructs the discrete bowl experiment and checks the continuous-position and carton totals against the archived counts. The NumPy replay below regenerates both studies from exported motion samples and visibility masks. Use Python 3.12 in a virtual environment for the full run.

```bash
python -m pip install -r replay/requirements.txt
python replay/run.py all
python tools/compare_supports.py
```

| Paper item | Command or data |
|:--|:--|
| Figures 1–2 · Selection and continuous-position check | `python replay/run.py example` |
| Table 1 and Figure 3 · Two mask batches and equal rays | `python replay/run.py bowl` |
| Table 2 and Figures 4–5 · Direction, offset and timing | `python replay/run.py cartons` |
| Table 3 · Six candidates | `python tools/explain.py --case ranking` |
| Table 4 · Single-ray and joint contributions | `python tools/evidence.py` · [14 rows](data/changes.csv) |
| Figure 6 · Return frequency and time dependence | `python tools/timing_case.py` · [counts](data/timing_case.csv) · [plot source](tools/timing_figure.py) |
| Table 5 · Support comparison | `python tools/compare_supports.py` · [witness](docs/examples.md#two-background-returns) |

[Replay guide](replay/README.md) · [Data dictionary](data/README.md) · [94 numerical files](data/results.zip?raw=true) · [Typst source](paper/main.typ) · [Editable diagrams](figures/editable/)

To rebuild the PDF, run `typst compile --root . paper/main.typ paper/DepLoom.pdf` from the repository root with Typst 0.15.1.

The inputs fix the camera visibility, geometry and motion bounds. The public replay runs on a CPU without simulator meshes. The study measures single-step recovery. Online retrieval time, erroneous releases on hardware and completed placements require closed-loop tests. The [timing notes](data/RESULTS.md) describe a separate ranking-only CPU measurement.

## Citation

This is a self-published technical preprint. It has not undergone peer review. Cite the version you used.

```bibtex
@misc{mao2026deploom,
  author = {{MASHIRO MAO}},
  title = {{DepLoom}: Selecting One Cached Depth Tile Under Occlusion},
  year = {2026},
  note = {Technical preprint, version 1.1},
  url = {https://github.com/Sheldon2233/DepLoom/releases/tag/v1.1}
}
```

[BibTeX](paper/DepLoom.bib) · [CITATION.cff](CITATION.cff) · [Credits and disclosure](NOTICE.md) · [Report a reproduction issue](https://github.com/Sheldon2233/DepLoom/issues)
