# Original rail data and independent checks

For the v1.2 paper, start with the [decision study](../study/README.md) and [new data dictionary](study/README.md). The following sections document the earlier rail results and their separate counting conventions.

Run these commands from the repository root with Python 3.10 or later. Both scripts use only the standard library.

```sh
python tools/verify.py
python tools/verify.py --json
python tools/test_verify.py
```

The verifier computes the integer-grid bowl results from motion samples and visibility masks. It compares each reconstructed row with the saved counts. For the continuous-center check and carton experiments it aggregates archived counts and checks consistency across tables. The [full replay](../replay/README.md) regenerates these experiments from frozen inputs.

## Analyses added in v1.1

| File | One row | Reproduce and verify |
|:--|:--|:--|
| [changes.csv](changes.csv) | One bowl observation group where the two rankings select different addresses | `python tools/evidence.py` |
| [timing_case.csv](timing_case.csv) | One current carton center in camera 4, phase 0, approach −12 mm, right step, view 2 | `python tools/timing_case.py` |

In **changes.csv**, `batch`, `mask` and `view` identify the group. The column `histories` counts compatible trajectories and `eligible` counts recoverable history–path–time decisions. The prefixes `full_` and `tie_` denote the per-ray ranking and the tie ablation. Both read at most one tile. Each prefix has a tile address, supported path–time count T, position coverage Q, and a recovery count split by the measured evidence. In the `one` category, at least one measured bit suffices on its own. In `joint_only`, the complete reading suffices and each bit alone leaves a blocker. The difference between the two totals gives `net`. All 14 rows use the original ray counts.

In **timing_case.csv**, the columns `outer`, `inner` and `full` count recoveries at 60 ms from each of two candidate addresses and the complete archive. The two candidate counts overlap. The `histories` column counts all histories at that center.

Both commands above verify the saved rows by default. Pass `--write` to regenerate a file. Run `python tools/timing_figure.py` to rebuild [Figure 6](../figures/timing.svg) from the per-center and time-sweep data. With the [replay dependencies](../replay/requirements.txt) installed, `python tools/compare_supports.py` compares the supported sets for every nonempty address. It reports all groups with a nonconstant clearance profile and, separately, groups that trigger a read. The latter supply Table 5.

## Counting units

A wait is **recoverable** when the current view requires waiting and the same check using the complete visible history allows the requested motion. A one-tile rule recovers the wait if the check passes after reading its selected tile. The reported percentage is 100 times total recovered divided by total recoverable waits. The pool includes every eligible path and dispatch time for the bowl, and the requested direction and specified evaluation times for the cartons.

A **read** counts one selected tile for a history. The same address can affect multiple path and time decisions. A **view** in the bowl comparison groups histories with one mask and one current return signature. Only groups that trigger a read enter the changed-view counts. The same walks recur under many masks, so the millions of decisions share observations.

## Bowl on a rail

| File | Contents |
| --- | --- |
| [Motion samples](../replay/inputs/bowl_motion.csv) | Left and right load displacements in mm at 1 ms intervals, 0 through 100 ms. |
| [deadlines.csv](deadlines.csv) | First failed dispatch check for each of 225 integer centers and both paths, extracted from the original clearance sweep. A value of 81 means every check from 40 through 80 ms passed. |
| [visibility.csv](visibility.csv) | Synthetic camera masks. Preserve leading zeros. The strings cover exposures at −80, −40 and 0 ms, in that order. |
| [bowl_reference.csv](bowl_reference.csv) | One row per mask from the original and additional replays, corresponding to `matched_by_mask.csv` batch C and `extra_mask.csv`. Method columns count recoveries. The verifier computes coverage on ties independently. |
| [bowl_equal_rays.csv](bowl_equal_rays.csv) | Original masks with equal numbers of historical rays per candidate, from `equal_rays_by_mask.csv`. The shared ray total for each mask is in `per_ray_rays`. |
| [bowl_continuous.csv](bowl_continuous.csv) | Original masks from `interval_by_mask.csv`, mode `interval`. These counts fix the selected addresses and allow continuous center positions during verification. Dispatch and sweep times retain the 1 ms grid. |

The rail lies 90 mm from the held load. The verifier checks a combined radius of 82 mm, including a 1 mm margin. For each dispatch delay and motion sample it compares separation with that radius after allowing 0.1 mm of bowl motion per elapsed millisecond. The first failing sample over the sweep determines whether a delay is feasible.

Each exposure contains 20 visibility bits. A one exposes four rays in the corresponding 16 mm bin. Ray coordinates run from −158 through 158 mm at 4 mm pitch. At the fixed transverse offset of 45.25 mm a ray intersects the 46 mm bowl disk for integer axial distances up to 8 mm. The historical tiles partition each frame at −24 and 24 mm. The original generator for mask `m` uses `numpy.random.default_rng(272828 + m).random((3, 20)) >= 0.6`.

Every mask uses the same 17,925 equally weighted three-frame histories. Centers stay within [−112, 112] mm and move at most 4 mm per exposure interval. Masks 64–191 form the original batch. Masks 192–319 vary occlusion on the same motion geometry. In the equal-ray check each candidate retains the smallest historical tile size for its mask, using index-bin midpoints. The all-history reference uses the same thinned tiles, so this condition has its own denominator.

### Selector names

| Column | Pre-read criterion |
| --- | --- |
| `per_ray` | Count distinct compatible position, path and time triples covered by at least one possible single-ray return. |
| `path_time` | Count distinct path and time pairs in that union. |
| `on_ties` | Maximize path and time coverage, then use position coverage only among tied candidates. |
| `edge` | Count rays for which a possible return excludes at least one compatible position. |
| `ec2` | One-step EC² under equal history weights. The complete-history feasibility profile defines the decision class. |
| `joint` | Evaluate coverage with complete hypothetical tile patterns. |
| `best` | Maximize expected recovery across the window under the enumerated history model. |

The tie order favors newer tiles, then fewer rays, then tile name. The bowl comparisons use a common read gate. When every per-ray score vanishes the verifier checks the complete-history recovery count for the skipped view. The full tile return determines recovery after selection.

The matched-pair diagnostic fixes both the exact set of covered path and time pairs and the ray count. It compares tiles with distinct positive position scores on that common set. **W/T/L** counts how often the higher-scoring tile recovers more, the same number, or fewer waits. Pairs can reuse a view. The separate `changes_vs_on_ties` output compares selected addresses. The JSON includes every affected mask and its net change.

### Uncertainty

The paired bootstrap samples 128 masks with replacement 20,000 times within each batch. Each draw retains all histories, paths and times of a mask for both rules. Each replicate computes 100 times the difference in recovered counts divided by the shared eligible total. The 2.5th and 97.5th percentiles use linear interpolation. Differences in percentage points use unrounded counts.

The standard-library implementation starts from the PCG64 state initialized by NumPy with seed 20261222. Its indices match `numpy.random.default_rng(20261222).integers(0, 128, (20000, 128))`. These intervals describe mask variation at fixed geometry. The added coverage-on-ties comparison is a retrospective analysis of the same mask batches.

## Two sliding cartons

The replay uses 40 camera settings, three approaches, eight offsets of the 8 mm ray grid, two directions and 4,941 histories per direction. The resulting 9,486,720 requests reuse the motion model. The primary lateral step is 26 mm.

| File | Contents |
| --- | --- |
| [carton_times.csv](carton_times.csv) | One row per phase and evaluation time from `action_times.csv`. All addresses were selected for 40–80 ms. `exp_window` maximizes expected recovery over this window. |
| [carton_phases.csv](carton_phases.csv) | Phase totals from `phase_8.csv`, `gate_check.csv`, `gate_check_60.csv` and `timing_probe.csv`. |
| [carton_offsets.csv](carton_offsets.csv) | Same-side lateral step sweep from `step_counts.csv`. Addresses use the window and evaluation uses 60 ms. Each row changes the requested step while reusing histories. |

In the phase table, `eligible`, `per_ray`, `ec2` and `tie_pool` pool 41 dispatch times. The verifier checks the available phase totals against the time table. `tie60` records coverage on ties evaluated at 60 ms after window selection. `switched` counts requests where this rule and per-ray scoring selected different addresses.

The `known_*` columns use 60 ms during selection. `known_best` maximizes expected recovery specifically at 60 ms. The gated EC² and per-ray policies have matching read counts for each horizon, stored in `reads` and `known_reads`. The ungated controls use `raw_reads`. A policy optimized for the full window can trail another policy at one evaluation time.

At 60 ms, `valid` counts motions allowed at the true simulated center and `current` counts motions allowed using current observations alone. Their difference counts all excess waits. Of these 1,562,976 waits, 202,865 are recoverable from the available historical observations. The window-selected per-ray rule restores 200,132, or 12.80% of excess waits and 98.65% of recoverable waits. The `ray_wrong_at_60` and `ray_wrong_any` columns count requests where this rule allows motion despite a failed clearance check at the true simulated center, at 60 ms or anywhere in the window. All metrics concern single decisions in replay.
