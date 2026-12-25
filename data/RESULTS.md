# Numerical supplement to DepLoom v1.0

The paper and reproducible code are frozen in the [v1.0 release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.0). This archive adds the resulting tables and separate sensitivity studies. All distances are in millimeters and all motion times in milliseconds unless the column specifies otherwise.

## Reproduced tables

The 50 CSV files in `reproduced/` came from a clean extraction of the published artifact followed by `python replay/run.py all`. Of the 47 files with earlier records, 45 agree row for row after filtering the two multi-pitch carton tables to 8 mm. The other two changes are the descriptive case name in `carton_intervals.csv` and floating-point differences below 1e-12 mm in the realized gaps in `grid_exposures.csv`. The new files are `tie_extension.csv`, `tie_extension_by_view.csv` and `witness.csv`.

| Question | Files inside reproduced/ |
| --- | --- |
| Does coverage change the selected tile? | `tie_extension.csv`, `tie_extension_by_view.csv`, `position_by_view.csv` and `ties_summary.csv` |
| What if ray counts are matched? | `equal_rays_totals.csv`, `equal_rays_by_mask.csv` |
| Do two tiles resolve the same path and time pairs? | `footprint_summary.csv`, `footprint_pairs.csv` and `extra_pairs.csv` |
| Where can whole patterns help? | `witness.csv` and `candidate_by_view.csv` |
| How sensitive is recovery to position discretization? | `grid_sweep.csv` and `interval_totals.csv` |
| Which requests trigger a read? | `crossing/gate_check.csv` and `crossing/gate_check_60.csv` |
| What changes with timing? | `crossing/dispatch_cases.csv`, `crossing/timing_probe.csv` and `crossing/action_times.csv` |
| Does the lateral step matter? | `crossing/step_counts.csv` and `crossing/step_changes.csv` |

Bowl batch C contains the first 128 masks in the paper. The earlier A and B masks are exploratory. In archived column names `direct` means one-step EC², `window` or `ray` denotes per-ray scoring, and `path_position_tie` or `tie_only` denotes Coverage on ties. Raw reading counts in `pooled.csv` precede the matched skip rule. For the paper's read totals use the gate checks.

## Supplementary records

These are selected original numerical exports beyond the standard replay command. Their independent variable and scope matter when comparing results.

- `supplementary/bowl/` includes geometry, pilot and score diagnostics. In `coverage_yield.csv`, Q counts possible position–request triples, P lifts them to histories, T counts realized decisions supported by one ray, J counts additional joint evidence and R equals T plus J. This table's T differs from the paper's path–time count. The label sensitivity experiment compares complete EC² decision classes with an internal sum of binary edge objectives.
- `supplementary/cartons/pooled.csv` and `paired.csv` include 4, 8, 12 and 16 mm sampling pitches. Each pitch changes both the evidence available and the full-history denominator. Use the `phase_camera_*` tables for detail. At 4 mm the per-ray and one-step EC² scores tie. At 12 mm EC² leads over the pooled dispatch window, despite the per-ray lead at 60 ms. Files named `phase_*` with no prefix for the camera or time window give per-phase counts. Files without a phase or aggregation index, including `summary.csv`, are separate scenario diagnostics.
- `pair_product_total.csv` weights all left/right history combinations in the direction comparison. `step_distances.csv` checks endpoint gaps for the lateral sweep. `visibility_check.csv` records camera checks.
- `selector_summary.csv` reports a warm-cache ranking microbenchmark. The medians are 21.017 µs for per-ray scoring and 20.383 µs for joint scoring. Inputs are already in memory. The test excludes index creation, support construction, retrieval, control and rendering. See `selector_environment.json` for sampling details. The benchmark does not measure end-to-end speed.

Identifiers in these tables describe simulated states and observation groups. Histories recur across masks, directions and timings. Keep these dependencies when computing uncertainty. `SHA256SUMS` lists the files and hashes of the uncompressed contents.
