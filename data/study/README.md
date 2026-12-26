# Reading the v1.3 data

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

## From release opportunities to task completions

The new [controller guide](../../docs/task.md) and [design record](../../study/joint-protocol.md) accompany Sections 10–12. All time, read, attempt and completion fields in the block files are **totals over the row** unless the name specifies a rate. Divide by `runs` for a per-route average. `rate` in [task_totals.csv](task_totals.csv) is a percentage. `done` counts routes completing four visits by 1,920 ms. Early projected controllers call it `complete`.

| File | Interpretation |
|:--|:--|
| [factorial.csv](factorial.csv) | Enumerated four-frame histories, grouped by layout family, camera and outward or return clearance. `window` selects across both directions and the delay range. `fixed_replay` scores the same choices at 42 ms. `delay` selects at 42 ms, `direction` knows only the direction, `request` knows both, and `dispatch` also skips motions already possible at 40 ms. `ray` and `mean` share a trigger. `eligible` counts requests recoverable by at least one tile. `unrestricted` allows the mean its own trigger. |
| [bridge.csv](bridge.csv) | Original four-visit draws, with one row per camera and motion law. Local response counts are anchored to the per-ray schedule. `epochs` includes late attempts, `at_rest` counts unassisted dispatches and `actual_ok` uses the hidden center at 40 ms. Alternative schedules run from the beginning on the same disturbance. |
| [divergence.csv](divergence.csv) | Paired original schedules. `same_schedule` counts identical dispatch sequences. First- and second-policy columns classify the first departure and its eventual outcome. A different read need not change a dispatch. |
| [task_examples.csv](task_examples.csv) | Two traced development examples. The pre-read values precede the measured return. A separate comparison suppresses the read at the highlighted epoch. |
| [newviews.npz](newviews.npz) | Shifted-camera ray visibility, indexed like the original route masks. The main scripts regenerate motion from fixed random seeds. |

### Trial units and files

Each camera contributes two ray phases, two initial approaches and two populations. `persistent` or `pop` equal to 0 denotes uniform neighboring moves. Value 1 denotes persistent motion, which repeats a feasible nonzero displacement with probability 0.8 and otherwise draws uniformly. `both` pools the two equally sized populations. Observation geometry is common. Which past frames become available depends on the chosen motions. For each split and population the generator uses the base seed plus `4 × camera + 2 × approach + phase + 1000 × persistent`.

| Panel | Base seed | Routes per cell | Total | Example block file |
|:--|--:|--:|--:|:--|
| Development | 190241 | 64 | 6,144 | [pair_dev.csv](pair_dev.csv) |
| Original cameras, new disturbances | 912713 | 512 | 49,152 | [pair_newpaths.csv](pair_newpaths.csv) |
| Shifted cameras, new disturbances | 1320917 | 512 | 49,152 | [pair_newviews.csv](pair_newviews.csv) |

`cap` is a whole-route upper limit. `attempts` counts decisions and `reads` counts all historical transactions, including those followed by waiting (`misses`). `visits` counts completed visits, including partial routes. `ms` or `capped_ms` charges a failure the full horizon. `breaches` counts violations at the 1 ms clearance samples. `known` or `oracle` uses the actual center and `stream` uses all exposures. `frames` counts frames for the latter. These references have additional information. Their counts can repeat across methods. Never sum repeated references or add trials across clocks and budgets.

| Family and example | Comparison |
|:--|:--|
| [joint_newpaths_primary2.csv](joint_newpaths_primary2.csv) | Initial fixed-order projected controllers. `retain` keeps free observations. `joint` and `coupled` use different approximations to the continuation. Development variants test the delay menu and 0 or 4 ms service. |
| [fixed_newpaths.csv](fixed_newpaths.csv), [clock_newviews.csv](clock_newviews.csv) | Prescribed order. `fixed` waits 80 ms. `serial` retries after 40 ms without a transaction and 80 ms after a failed read. `parallel` retries after 40 ms in either case. |
| [rays_newpaths.csv](rays_newpaths.csv), [ray_pairs.csv](ray_pairs.csv) | Per-ray transfer to the new stopping rule. `ray` and `ray_gate` use the per-ray trigger with ray and mean ranking. `memory_ray` and `memory_gate` retain evidence. `adapted_ray` scores the available target set in the two-round task. |
| [ceiling.csv](ceiling.csv) | Offline search on the fixed sequence. Suffixes indicate credit limits. `free` allows waiting, `forced` requires dispatch as soon as the free or measured observation permits it. Every action still needs clearance based on acquired evidence. `known` is a separate true-center reference. |
| [pair_newpaths.csv](pair_newpaths.csv), [pair_newviews.csv](pair_newviews.csv) | Two rounds each requiring one A and one B. `read_clear` counts purchases when a free visit exists. `opened` counts purchases revealing an additional direction. `wait_clear` counts waits with a feasible visit after the decision. `swaps` counts departures from the preferred side. `visible_bits` sums the lengths of returned visible words. `probe` counts reads whose response map always waits. |

### Policies in the main task tables

Read the `clock` column before interpreting the policy name. In particular **Joint in Tables 14–18 is `limited`**, while `joint` is a distinct, earlier ablation. The same internal label in the initial projected-controller files refers to a different implementation.

| Task | Keys | Meaning |
|:--|:--|:--|
| Fixed order | `reset`, `hold`, `greedy` | Fresh mean, memory without reads, retained mean. |
| Fixed order | `weighted`, `threshold`, `reserve` | Immediate release probability, a 0.5 probability threshold unless slack is exhausted, or a credit reserve when remaining visits exceed the credits. |
| Fixed order | `route`, `conserve`, `price` | Positive forecast gain, the same rule requiring possible immediate release, or an ungated gain above 0.001. `conserve` is the main fixed-order forecast. |
| Two rounds | `hold`, `blind` | Immediate or planned actions with no paid observations. |
| Two rounds | `greedy`, `weighted`, `urgent` | Immediate release using counts or motion weights. `urgent` breaks the choice of side by earliest clearance cutoff. |
| Two rounds | `order`, `separate` | Both use immediate release probability for a read only when blocked. The former plans visit order. The latter can also wait deliberately. |
| Two rounds | `work`, `gate`, `select`, `pend` | Blocked-only controls. `work` evaluates release with compulsory execution. `gate` first ranks by probability and checks forecast gain. `select` permits deliberate waits. `pend` also requires a gain above 0.01. |
| Two rounds | `unlock`, `local`, `cheap` | Select by probability of opening a direction, requiring positive probability, at least 0.05 or at least 0.10. |
| Two rounds | `filter`, `screen` | Evaluate the continuation for the highest-probability candidate only. Require positive gain or a gain above 0.01. |
| Two rounds | `tight`, `limited`, `two` | Evaluate all candidates with a positive opening probability. Require positive gain for `tight` and a gain above 0.01 for `limited` and its two-visit approximation `two`. |
| Two rounds | `joint`, `frugal`, `cost`, `adaptive`, `short` | Remove the opening requirement. Charge 0, 0.001, 0.01 or 0.01 times visits per remaining credit. `short` uses the reduced horizon and 0.01. |

### Paired uncertainty and follow-ups

[task_pairs.csv](task_pairs.csv) reports `method` minus `reference` for the same trial IDs. `wins` and `losses` count discordant completions. `delta_pp` is 100 times their difference divided by `runs`. `lo` and `hi` are central 95% intervals from 20,000 paired camera resamples. `positive` and `negative` count cameras with a net gain or loss. `loo_min` and `loo_max` omit one camera in turn. Read changes are transactions per route. [contributions.csv](contributions.csv) reports the planning and history contrasts, including their difference in differences. The camera grids are designed, and controls reuse trials. These are descriptive comparisons.

| File | Inputs and controls |
|:--|:--|
| [first_summary.csv](first_summary.csv) | Partition the two main panels by the first difference between Joint and Separate. `same` counts identical decisions. `read_while_clear` denotes a purchase only by Joint with an available visit. `skip_while_blocked` denotes a purchase only by Separate. `different_address` denotes purchases of different tiles. `opens` and `take_new` refer to the newly available direction in the first group with a purchase by Joint only. The intervals use the whole panel denominator. A change of target or wait counts as `different_action`. A change of dispatch delay also counts toward `different_dispatch`. Reads count entire routes. |
| [address_pairs.csv](address_pairs.csv) | Change the ranking inside the same acquisition gate. `recent` selects the newest eligible frame, then the fewest visible rays and lowest strip index, `ties` ranks by number of covered directions then position count, `ray` by position count, `count` by walks, `prob` by probability. `ec` and `direct` use first-test criteria, with `_prior` for the local motion weights. The substitutions can change later observations. |
| [credit_pairs.csv](credit_pairs.csv) | New seeds 2753011 and 3610003, 49,152 routes per panel. `save_all` and `save_one` price a future last-credit opportunity. |
| [rate_dev.csv](rate_dev.csv), [rate_pairs.csv](rate_pairs.csv) | Development read-count calibration, then new seeds 5112011 and 6172013 with 49,152 trials per panel. `50`, `55` and `60` denote probability cutoffs in thousandths. |
| [sensitivity_pairs.csv](sensitivity_pairs.csv) | The main draws with extra service `tau` in ms and a controller prior of `mix`, `uniform` or `persistent`. `pop` always refers to the actual simulator population. |
| [filter_pairs.csv](filter_pairs.csv) | New seeds 7321037 and 8491021, 24,576 routes per panel. `prior_tenths` is initial persistent mass in tenths. `carry_` propagates the probability distribution. `local_` restarts the weights at each decision. `brier` averages squared error of the final pre-action probability of persistent motion. The block tables store the sum of errors rounded individually in billionths. |
| [decision_audit.csv](decision_audit.csv), [decision_time.csv](decision_time.csv) | Agreement on all development decisions and warm policy benchmarks. `setup_ns` and the four run columns are nanoseconds. `cache_bytes` counts resident continuation arrays. Repeated setup sizes refer to the same camera and phase. |

All tables describe simulation or replay except the recorded-depth support counts and local timing measurements. An ordered list of deadlines, a successful first release, and four completed visits answer different questions.
