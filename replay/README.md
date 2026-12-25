# One-tile depth replay

The selector sees the current image and a list of historical ray coordinates and timestamps. It chooses a tile, or skips the read. The evaluator then reveals that tile's whole measurement vector and recomputes the feasible positions. An all-history replay serves as an offline reference.

## Run

From the repository root, use a virtual environment with Python 3.12. The replay only needs NumPy. The reference checks used Python 3.12.14 and NumPy 2.5.5.

```bash
python -m pip install -r replay/requirements.txt
python replay/run.py example
python replay/run.py ties
```

| Command | What it computes |
| --- | --- |
| `python replay/run.py example` | Selection, the two bowl histories, the off-grid clearance check and the counterexample below |
| `python replay/run.py witness` | Only the counterexample to one-ray scoring |
| `python replay/run.py ties` | Coverage on Ties versus full position scoring, including the additional masks |
| `python replay/run.py bowl` | Both quick checks, all bowl baselines, independent score checks, equal-ray controls and sensitivity tests |
| `python replay/run.py cartons` | The 8 mm lattice, all eight sampling phases, direction and width changes, timing and gate controls, and example clearances |
| `python replay/run.py all` | Both full studies |

The quick checks finish first. Allow several minutes for each full study on a CPU. Keep Python assertions enabled. Each run overwrites its own outputs under `replay/results/`. The runner leaves unrelated outputs intact. The studies run locally, with no robot, network, GPU or MuJoCo installation required.

## What to check

**Selection and clearance.** For mask 2, the current view admits centres at 18, 19, 20 and 21 mm on the integer grid. Of six historical candidates, only `B@-40` contains a ray whose possible return can clear the blocking state. Its coordinate is 14 mm. Compare `before_read.csv`, `query_interventions.csv` and `example.csv`. Removing that ray changes the decision to skip. At 60 ms the discrete histories give left and hold. The continuous-position calculation in `grid_sweep.csv` is more conservative. Its lower clearance bound for history A falls from 1.0183 mm at 59 ms to 0.9878 mm at 60 ms against a 1 mm margin. All these calculations sample the trajectory at 1 ms intervals.

**A missed joint signal.** In `witness.csv`, mask 184, view 6 and tile `B@-80` admit 96 current positions. No individual ray can separate the blocking states. Joint patterns cover 93 positions at each of 41 dispatch times on one path, giving 3,813 position–path–time combinations. The full bowl run checks these set unions against 2,104 candidate records in `candidate_by_view.csv`.

**Coverage on Ties.** Both rules use the same read gate. Coverage on Ties first maximizes the number of covered path–time pairs, then compares compatible position counts among the winners. Full scoring counts covered positions for every path and time from the outset. Remaining ties favor newer frames, fewer rays and then the tile name. The two rules and their recoveries are paired by mask and current view in `tie_extension_by_view.csv`.

| Masks | Recoverable cases | Full scoring | Coverage on Ties | Changed views | Difference in percentage points |
| --- | ---: | ---: | ---: | ---: | ---: |
| 64–191 | 39,543,751 | 22,961,427 | 22,279,413 | 9 / 366 | +1.72 |
| 192–319 | 38,126,824 | 22,713,268 | 22,262,232 | 5 / 354 | +1.18 |

`tie_extension.csv` gives paired percentile intervals from 20,000 resamples of 128 whole masks per batch, seed 20261222. The second comparison extends the tie analysis to additional masks drawn from the same geometry. Views count decision groups that triggered a read. A group can contain many histories. Recovery counts newly feasible history–path–time cases among those recoverable with all historical tiles. It measures single-step agreement with the all-history reference.

**Other bowl comparisons.** In `matched_totals.csv` select batch C. `extra_recovery.csv` contains the next 128 masks. Method names retain the original experiment identifiers.

| Identifier | Selector |
| --- | --- |
| `window`, `position` | Per-ray position coverage over 40–80 ms |
| `path_time`, `path` | Covered path–time count |
| `path_position_tie` | Coverage on Ties, in `ties_summary.csv` |
| `direct`, `direct_free` | One-step EC² on disjoint decision profiles, with the shared read gate or its own stopping condition |
| `silhouette_coverage` | Joint-pattern position coverage |
| `best_expected` | Expected recovery under the enumerated trajectory prior |

The joint-pattern and expected-recovery controls appear alongside the simpler rules. In the additional batch, they recover 60.90% and 62.29% of cases, compared with 59.57% for per-ray scoring. `equal_rays_totals.csv`, `footprint_summary.csv`, `position_totals.csv` and `interval_totals.csv` isolate the effects of ray counts, common path–time coverage, position weighting and continuous centre intervals.

**Cartons.** Look in `results/crossing/`. In `pooled.csv` the `ray` row selects over 40–80 ms and recovers 200,132 of 202,865 recoverable waits at 60 ms. The `ray60` row assumes 60 ms during selection and recovers 199,726. The `*_window` columns aggregate decisions across all 41 times. `gate_check.csv` and `gate_check_60.csv` compare the selectors under matched read conditions. `dispatch_cases.csv` identifies 35 groups where the two time assumptions change the ranking. At 60 ms, the switch loses 1,550 cases and gains 1,144. The skipped reads account for zero recoverable waits in this comparison. `timing_probe.csv` evaluates hypothetical dispatch weights. These weights describe a sensitivity test, not observed latency.

## Inputs and scope

- `inputs/bowl_motion.csv` stores the left and right cup displacements exported from the original MuJoCo kinematics at 0–100 ms. The hold displacement is zero. `src/pilot.py` enumerates 17,925 bounded walks on a 1 mm grid. Each visibility mask uses NumPy's default generator with seed `272828 + mask_id`, three exposures and twenty groups of rays per exposure. The first 64 masks support cross-checks. The two main batches follow in order.
- `inputs/carton_visibility.csv` stores 5,760 binary masks exported from the original scene. Each row gives one phase, camera index, approach offset, side and exposure time. Each bit marks a visible sample on the 8 mm lattice. The camera order is the Cartesian product in `src/crossing.py`. The geometric top-face test reproduces the simulated binary returns for the enumerated centres. There are 40 cameras, 3 approach offsets, 8 phases, 2 directions and 4,941 histories per direction, yielding 9,486,720 requests.
- `illustrated_samples.csv`, `illustrated_queries.csv`, `example_width.csv` and `example_width_rays.csv` supply two saved illustrations for a separate fixed-address interval calculation in `src/carton_intervals.py`. The aggregate replay computes its own rankings and outcomes independently of these four files.

The release starts from frozen kinematics and visibility. It reproduces the selector, the synthetic observations and the offline comparisons. The original robot meshes, renderer and camera calibration workflow are outside the package. The results apply to the specified geometry, motion bounds and sampling grids. Closed-loop timing, task completion and real-world safety require separate measurements.
