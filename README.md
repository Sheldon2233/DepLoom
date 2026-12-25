# DepLoom

**Selecting One Cached Depth Tile Under Occlusion**

MASHIRO MAO · December 2026 · Technical preprint v1.0 · Self-published, not peer reviewed

[**Read the paper**](paper/DepLoom.pdf) · [**Watch the carton replay**](figures/crossing.mp4) · [Reproduce the experiments](replay/README.md) · [Check the counts](data/README.md) · [Results ZIP](data/results.zip?raw=true) · [中文版](README.zh-CN.md)

A robot is carrying a cup. Its wrist hides part of the rail, and the controller has time to retrieve **one tile** from two previous depth frames. Which tile could change a decision to wait?

![A visible ray in tile B could rule out the only blocking bowl center. Two possible full-tile readings lead to different decisions.](figures/selection.png)

### What changes the decision?

1. **Find the blockers.** The current view and motion bounds leave several possible obstacle positions. Some violate the clearance margin for the requested motion.
2. **Rank before reading.** For each visible historical ray, predict which current positions could produce a hit or background. If a possible answer excludes every blocker, count the positions it supports. Count each position once per path and dispatch time within a tile.
3. **Verify after reading.** Retrieve the winning tile and check all its measured returns together. A motion proceeds only if every remaining compatible position satisfies the clearance test and the observation is consistent.

[Selector](replay/src/choose_tile.py) · [Motion model](replay/src/horizon.py) · [Worked example](replay/src/grid_counterexample.py)

### Does position coverage need to come first?

**Coverage on ties** is an internal ablation. It maximizes the number of potentially resolvable path–time pairs, then compares position coverage only among tied tiles. DepLoom uses position coverage from the start. In mask 68, view 16, this trades 82 supported path–time pairs for 41 but raises the number of supported position–request pairs from 1,052 to 2,091. The selected tile recovers 153,486 decisions instead of 56,640.

| Bowl replay | Per ray | Coverage on ties | Difference in pp [95% interval] | Choices changed |
| --- | ---: | ---: | ---: | ---: |
| First 128 masks | 58.07% | 56.34% | +1.72 [0.66, 3.04] | 9 / 366 |
| Additional 128 masks | 59.57% | 58.39% | +1.18 [0.23, 2.44] | 5 / 354 |
| Equal rays, first masks | 52.01% | 48.96% | +3.05 [1.46, 4.93] | 15 / 223 |

**Recovery** is the fraction of waits resolved by a full depth archive that one tile also resolves. The first row is 22,961,427 versus 22,279,413 out of 39,543,751 eligible history–path–time decisions. Differences use unrounded counts. The paired bootstrap resamples whole masks, since the same histories and nearby times recur. Both batches share the scene geometry. The additional comparison and tie ablation are retrospective.

![The joint-pattern and uniform-prior rules also appear in the comparison. The right panel compares matched candidate tiles, a separate diagnostic.](figures/recovery.png)

**Where individual rays miss evidence.** A complete pattern can rule out blockers that every single bit leaves possible. Joint scoring reaches 58.86% and 60.90% on the two batches. Run `python replay/run.py witness` to reconstruct a tile that scores 0 per ray and 3,813 jointly. The 64 pairs in the plot compare broader and narrower coverage at equal ray count and identical supported path–time sets. They answer a different question from the tie ablation.

### What if the dispatch time changes?

![The same view with a left or right request. A read clears the left motion, while the right motion is withheld.](figures/crossing.png)

| Carton replay at 26 mm | Per ray | Coverage on ties | One-step EC² |
| --- | ---: | ---: | ---: |
| Select over 40–80 ms, evaluate at 60 ms | 98.65% | 90.41% | 94.22% |
| Same choices, pool all 41 times | 94.99% | 91.45% | 96.16% |
| Select and evaluate at 60 ms | 98.45% | 98.45%¹ | 99.49% |

¹ With a single direction and time, all positive tiles tie on the path–time count. The two coverage rules coincide by construction. EC² uses disjoint full-archive decision labels, equal costs and uniform compatible histories. The legacy column `direct` in the replay refers to this one-step comparison.

At 60 ms the window-based choice recovers 200,132 of 202,865 recoverable waits, or **12.80% of all 1,562,976 excess waits** relative to exact positions. Across the full window the gain over Coverage on ties comes from two of eight sampling phases. Five phases tie and one favors the ablation. EC² leads in the pooled comparison. These are single-step model-based decisions. Online latency, closed-loop task success and hardware performance remain open questions.

### Inspect the results without running code

[Download 50 replay tables and 44 supplementary files](data/results.zip?raw=true) · [Table guide](data/RESULTS.md) · [Frozen v1.0 release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.0)

The numerical supplement includes camera-level records at four sampling pitches, label and timing controls, and the full outputs of the v1.0 replay. The warm-cache benchmark times ranking alone. The joint rule has a slightly lower median ranking time in that benchmark.

### Reproduce locally

```bash
git clone https://github.com/Sheldon2233/DepLoom.git
cd DepLoom
python tools/verify.py
python tools/test_verify.py
```

The standard-library verifier rebuilds the discrete bowl experiment from motion samples and masks. It checks the continuous-position and carton tables by aggregating recorded counts. Add `--json` to the verifier for machine-readable results.

For the numerical replay, use Python 3.12 in a virtual environment and install NumPy. No robot, GPU, network service or MuJoCo installation is needed for the replay itself.

```bash
python -m pip install -r replay/requirements.txt
python replay/run.py example
python replay/run.py ties
python replay/run.py all
```

The last command reruns both studies from saved kinematics and visibility inputs and writes CSV files under `replay/results/`. The two shorter commands can be run independently. See [the replay guide](replay/README.md) for each experiment and [the data dictionary](data/README.md) for units and denominators.

| Paper item | Entry point or source |
| --- | --- |
| Figures 1 and 2, position interval check | `python replay/run.py example` |
| Table 1, Figure 3, paired bootstrap and equal rays | `python replay/run.py bowl` |
| Table 2, Figures 4 and 5, timing and lateral offset | `python replay/run.py cartons` |
| Strict gap between ray and joint coverage | `python replay/run.py witness` |
| [Typeset manuscript](paper/main.typ) | `typst compile --root . paper/main.typ paper/DepLoom.pdf` (Typst 0.15.1) |
| [Figures](figures/) | [Editable diagrams.net files](figures/editable/) and rendered PDFs |

### Citation

```bibtex
@misc{mao2026deploom,
  author = {{MASHIRO MAO}},
  title = {{DepLoom}: Selecting One Cached Depth Tile Under Occlusion},
  year = {2026},
  howpublished = {GitHub technical preprint, version 1.0},
  url = {https://github.com/Sheldon2233/DepLoom}
}
```

[Machine-readable citation](CITATION.cff) · [Provenance and credits](NOTICE.md) · [Report a reproducibility issue](https://github.com/Sheldon2233/DepLoom/issues)
