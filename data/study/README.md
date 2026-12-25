# Reading the v1.2 data

[Reproduction guide](../../study/README.md) · [Paper](../../paper/DepLoom.pdf) · [Earlier rail inputs](../README.md)

Run `python study/check.py` from the repository root for the cross-file checks. The CSVs contain counts unless a column states a unit. Pool numerators and denominators **before** rounding. A replay request is one history, one possible motion and one dispatch delay. Adjacent times and shared histories are dependent. A task completion is a different unit.

## One-tile decision

| Files | Contents |
|:--|:--|
| [bowl_blocks](bowl_blocks.csv), [cartons_blocks](cartons_blocks.csv), [plane_blocks](plane_blocks.csv) | One row per mask or camera. Bowl rows cover two batches of 128 masks, cartons 40 cameras, plane 24 cameras. A configuration fixes the masks, phase and requested motion set. A group also fixes the current observation. `groups` counts those with variable deadline, including groups without an available address. `active` counts positive one-tile groups. `all_histories` includes constant groups. |
| [gaps](gaps.csv) | Numerators for the decomposition. `eligible` is the clean full-archive gain over the current view. `request_oracle` knows history and request. `history_oracle` knows history and chooses one address for the request set. `mean` sees neither. `direction_known` and `direction_time_known` reveal request information while keeping history hidden. |
| [direct](direct.csv) | Profile classes and full-archive decisions. Prefixes `either_`, `overlap_` and `exclusive_` apply to 60 ms with a choice of either motion. `count_both` chooses by the sum of the two release indicators and then measures a single common release. |
| [paired](paired.csv), [comparisons](comparisons.csv) | Paired contrasts in percentage points. `q025` and `q975` are percentiles over 20,000 mask or camera resamples. Each draw retains whole blocks. Replicates with zero denominator are excluded. `loo_low` and `loo_high` omit one block at a time. Wins and losses are counts of blocks. |
| [stability](stability.csv), [challenges](challenges.csv) | Active groups and path mass by prior threshold. For a nonuniversal winner the second file gives one challenger, a reduced fraction and a trajectory witnessing the maximal advantage. State indices and layer numbers are zero based. |
| [bit_errors](bit_errors.csv) | Guaranteed counts with 0, 1 or 2 arbitrary substitutions in the acquired historical tile. `mean1` and `best1` compare the original and error-aware choices under one bounded verifier. `exposed` counts blocked requests vulnerable to some single flip with a strict verifier on the nominal selection. It is an existence count, not an observed error frequency. |

In the block sheets `per_ray`, `joint`, `ties`, `mean`, `ec2`, `balanced` and `minimax` denote gains in requests. Suffix `_reads` counts transfers, one at most per observed history. `mean_on_ray_gate` uses the same read trigger as per-ray coverage. `random_micro` stores expected gain in millionths. The `still_`, `negative_` and `positive_` columns also use millionths, with mass normalized separately in each current group. `fit` uses that distribution at selection. `mix0` through `mix10` give 0 to 100% contamination in steps of 10%. `_regret_weighted` multiplies worst loss by active group size. Divide by `reads`, the active history count.

The bit-error follow-up fixes the nominal trigger and uses a radius-one verifier. `clean_optimal` and `clean_guarantee` are the clean and guaranteed gains of the address optimized for clean returns, then guarantee. `hedge_clean` and `hedge_guarantee` reverse these priorities. `hedge5` gives equal weight to the two gains. `best1_clean` uses the original robust trigger and tie order. This accounts for differences at zero guarantee.

## Sensing

- [plane.npz](plane.npz) contains configuration identifiers, masks and a per-state model of visible samples. [route.npz](route.npz) contains masks at the tool poses of the repeated task and the predicted samples. Both can be rebuilt with `--geometry`.
- [offsets](offsets.csv) checks discrete lateral translations per camera. [intervals](intervals.csv) records constant-response cells. [registration](registration.csv) aggregates fixed errors and a uniform physical translation. The wrong-release fraction is `wrong / allowed`. Correct coverage is `correct / clear`, where `clear` counts requests permitted at the true state.
- [sensor](sensor.csv) and [temporal](temporal.csv) record four-frame counts from BOP TUD-L. `dx` and `dz` are offsets in camera millimeters. Zero on both identifies the reference. The suffix `_frames` counts passing frames, while `strict`, `missing` and `front` require acceptance on all four. A candidate with no predicted hit at a pixel gives no constraint there. [track_counts](track_counts.csv) counts reference retention and translated candidates on the additional windows. See [source and credits](../../NOTICE.md).

## Clock and repeated decisions

| Files | Interpretation |
|:--|:--|
| [timing](timing.csv) | A fixed reference group, with more layers constructed by repeating its oldest visibility. `depth` counts past exposures. `paths` counts compatible histories. |
| [speed](speed.csv) | Mean-only implementations on 24 modal camera groups and six depth cases. `make_index` is paid once for fixed geometry. Prefix `depth_` marks the scaling cases. |
| [storage](storage.csv), [online](online.csv) | 184 paired MuJoCo histories. `index` is a local sample index. Storage measures a resident lookup. Online adds live selection and state filtering. `regret` also obtains the worst loss. `index` as a rule uses a prebuilt pattern-to-terminal count matrix. Times are in microseconds per invocation, not per batch. |
| [budget](budget.csv), [trees](trees.csv) | Known motion, service starting at 40 ms. Every row in the first table has the same 500,010-wait denominator. The second table counts decision-tree branches and reproduces the 2 ms optimum by conditional graph passes. |
| [episodes](episodes.csv) | One release within 480 ms. `released / episodes` is the event rate. Unresolved cases contribute 480 ms to `capped_ms`. Extra and missed releases are paired with per-ray coverage. |
| [route](route.csv), [route_totals](route_totals.csv) | Four alternating visits by 1,920 ms. One camera row contains 256 disturbance streams. `reads` counts retrospective transactions, `tiles` counts blocks. The continuous filter processes full exposures separately. The time grid reuses disturbances. |

All tables describe simulation or replay except the recorded-depth support counts and local timing measurements. An ordered list of deadlines, a successful first release, and four completed visits answer different questions.
