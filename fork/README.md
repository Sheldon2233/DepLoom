# Reproducing the two-request transfer study

[Paper](../paper/DepLoom.pdf) · [Table dictionary](../data/fork/README.md) · [Policy and example](../docs/selection.md) · [Prior art](../docs/overlap.md)

Run all commands from the repository root. Use a fresh scratch directory outside this tree. The archive contains the small inputs and aggregated outputs. Larger task tapes, compilers, robot assets, raw TUD-L frames and build caches stay outside the repository.

## 1. Check the release without a simulator

Python 3.12 with NumPy is sufficient for these checks. Use a normal interpreter with assertions enabled. [requirements.txt](requirements.txt) gives the exact versions used for the full run.

```bash
python fork/theorem.py
python fork/bound.py
python fork/check.py --resample
```

The first test checks the two-gap identity, ties and a physical limiting example. The second uses exact fractions and all possible first/second choices on a family of five-slider instances, including all stopping rights. The final command re-creates the key paired intervals with 20,000 replicates from archived blocks and checks the published comparisons under both motion clocks. Omit `--resample` for a faster arithmetic check.

For a separate raw-history implementation, create a scratch directory and use

```bash
python -c "from pathlib import Path; Path('../dep-run').mkdir(exist_ok=True)"
python fork/rawcheck.py data/fork/retimed 1200 ../dep-run/arm-check.csv
```

This rebuilds all 25,200 base trials at the three speeds. It constructs the ray patterns and posteriors anew, checks the selected addresses, time and realized success, and verifies conditional totals against the block archive. It shares the prescribed trajectory coordinates. The second argument can be a smaller number of layouts for a smoke test. Use `data/fork` in place of `data/fork/retimed` for the earlier clock.

## 2. Run new simulations from the recorded seeds

Use Python 3.12, the three packages in [requirements.txt](requirements.txt), and a compiler with C++17 support. The archived run used Zig 0.14.1 as a C++ driver on Windows and one BLAS thread. The scripts select the executable suffix by operating system. To run the core stage experiment, including the entire development sweep and controls, use

```bash
python -m pip install -r fork/requirements.txt
python fork/reproduce.py ../dep-run --cc c++ --steps build bank
```

The default driver is `c++`. For GCC pass `--cc g++`. With Zig pass `--cc zig c++`. Do not pass other compiler flags in this field. The runner supplies `-std=c++17 -O3 -DNDEBUG`. Use `python fork/reproduce.py --help` to list stages. Each stage reads the files produced by its predecessors. A complete run creates many large intermediate tables. Use a volume with ample space.

The following command runs the simulation, retiming, controls, independent checks and table export from scratch. Set `OPENBLAS_NUM_THREADS=1` in your shell for predictable resampling cost. The worker count applies to the older route replay.

```bash
python fork/reproduce.py ../dep-run --cc c++ --jobs 4
```

The default run omits mesh-dependent checks and the recorded-depth benchmark when assets are absent. To include all optional tests, supply the following three paths. Change these paths to the location of your copies. The script reads local files and never commands hardware.

```bash
python fork/reproduce.py ../dep-run --jobs 4 --cc c++ --fr3 ../franka_fr3/fr3.xml --assets ../franka_fr3/assets --tudl ../tudl_576.zip
python fork/check.py ../dep-run/tables --resample
```

- Use [MuJoCo Menagerie, revision a1fdbbd](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3). The kinematic check needs the unmodified XML. The link audit needs `link0.stl` through `link7.stl`. The [reader](links.py) checks their upstream Git identifiers. Rendering also uses the visual meshes under the original directory. See [links.py](links.py) and Sections 5 and 6 of the preprint for the model and numerical checks.
- Use the 576 TUD-L test depth PNGs from the [versioned BOP data](https://huggingface.co/datasets/bop-benchmark/tudl/tree/6527f7d4b25d3e2e8dec84529284d9797b15f7b5). The [sampling helper](../study/tudl_sample.py) creates this archive. Run `python study/tudl_sample.py ../tudl-data` if you need to download the sample, then use `--tudl ../tudl-data/tudl_576.zip`. The ZIP reader accepts a path ending in `/<scene number>/depth/<frame number>.png` for each frame and ignores unrelated members. There must be exactly 576 such depth images. [Credits and terms](../NOTICE.md)
- The original and revised trajectory clocks share histories. The main comparison uses `tables/retimed/confirm.csv`. The clock change is a sensitivity analysis following an inverse-dynamics diagnostic. `tables/confirm.csv` is the original design.
- The full run writes into the chosen output only. Rerunning a stage can replace that stage's scratch files. Use a fresh directory to keep an earlier result.

## 3. Read the pipeline

| Stage | Input and output |
|---|---|
| `build` | Compiles all C++17 executables including a small earlier [pilot](../crossing/scene.py). |
| `pilot bank` | [scene.py](scene.py) and [panels.py](panels.py) generate integer track histories and response laws. [experiment.cpp](experiment.cpp) selects a development threshold and scores the transfer panels. [bank.hpp](bank.hpp) separates observed evidence from replay-only fields. |
| `motion bypass paired lift` | MuJoCo ray and tracking checks, a smaller planar bank, matched-purchase interventions and changes to lift duration. |
| `arm confirm compact lateral` | Kinematic exploration, a fresh FR3 panel, short-list audit and motion flexibility tests. [confirm.py](confirm.py) controls the three speeds within each base trial. |
| `budget meter identity raw links` | Hard caps at 12 and 1 ms, exact agreement with a complete scan, independent raw-ray reconstruction and optional whole-arm checks. |
| `retime mean` | [retime.py](retime.py) reruns arm controls using a common minimum stroke duration. [mean.cpp](mean.cpp) computes expected-spend frontiers for all five addresses. |
| `lazy curve` | Compare exact decision trees including unobserved branches and tie rules. [curve.cpp](curve.cpp) checks both stopping regimes, intermediate inequalities for every root and the final tight envelope. |
| `opportunity` | Reuse the retimed histories for [all twelve intersections](opportunity.py) of current feasibility, known shortcuts and possible single-tile improvements. |
| `storage orders bridge timing` | Optional local access timing, three-station orders with a fixed sequence, a return to the released v1.3 tasks, and planner benchmarks. |
| `tables validate` | Save the results under `tables/` and check counts, intervals, agreements and limits. |

For instance, after running the full sequence, reproduce only the proof audit and export fresh summaries with `python fork/reproduce.py ../dep-run --steps curve tables validate`. Run dependent stages in their listed order. The optional stages require their source paths each time they are rerun.

## 4. Generate the figures and papers

The vector builder uses the archived numbers and the four included PNG renders. It needs NumPy, Pillow and MuJoCo. Figure 1 also writes a diagrams.net file next to the output directory. The views in Figures 1 and 2 can be regenerated from the indicated FR3 assets with the second command. An OpenGL backend is needed for fresh renders, and pixel output can vary with driver.

```bash
python fork/figures.py ../dep-run/figures/fork
python fork/visual.py ../franka_fr3/fr3.xml ../dep-run/renders
typst compile --root . paper/main.typ ../dep-run/DepLoom.pdf
typst compile --root . paper/short.typ ../dep-run/DepLoom-Short.pdf
```

The figure builder reads its archived render inputs from `figures/fork`. The optional render command writes alternative view files to a separate directory. The PDFs use vector plots, Libertinus Serif for body text and Arial or Liberation Sans in figures. [Figure 1 source](../figures/editable/branch.drawio) · [Author and citation](../CITATION.cff)

## Scope and interpretation

The [preprint](../paper/DepLoom.pdf) gives the study populations, controls, clock correction, measurement assumptions and sensitivity tests. The study used separate development and evaluation seeds without public preregistration. [The data dictionary](../data/fork/README.md) distinguishes the original and revised timing tables. The scripts used about 2 GB of intermediate files in the reference run. We used Typst 0.15.1.

A second full execution reproduced all 124 non-timing outputs byte for byte. Wall-clock measurements fluctuate. The [second timing set](../data/fork/repeat/) preserves all six time-dependent files. Different toolchains can change floating-point rounding, archive serialization and the order of ties. Compare the numerical checks and recorded policy choices when reproducing on other platforms.
