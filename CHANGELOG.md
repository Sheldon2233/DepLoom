# Public record

[Latest paper](paper/DepLoom.pdf) · [Citation](paper/DepLoom.bib) · [Reproduction](signal/README.md)

**MASHIRO MAO** · *DepLoom: Query Selection and Reply Precision for Robot Motion Planning under a Bit Budget*

The dates below refer to the public repository. GitHub displays times in the reader's time zone. The two original commits are dated December 25 in UTC and December 26 in UTC+8. The manuscript uses the author's local calendar date.

| Version | Material available in this repository | Frozen record |
|:--|:--|:--|
| v1.0 · December 2026 | Six-page technical preprint, five figures, the one-tile position score, post-read check, tie ablation, two replay studies, numerical inputs and independent verification. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.0) · [PDF at 1073dbc](https://github.com/Sheldon2233/DepLoom/blob/1073dbcc367de4685b12c2a7910c153fcd7fe664/paper/DepLoom.pdf) · [Selector](https://github.com/Sheldon2233/DepLoom/blob/1073dbcc367de4685b12c2a7910c153fcd7fe664/replay/src/choose_tile.py) |
| Numerical supplement · December 2026 | Outputs from the v1.0 replay and separate sensitivity tables, including sampling pitches, label definitions and warm-cache timing. | [Commit 17a99b9](https://github.com/Sheldon2233/DepLoom/commit/17a99b9c54bcb7a6e162ed66e4b851374a604f5b) · [Archive guide](https://github.com/Sheldon2233/DepLoom/blob/17a99b9c54bcb7a6e162ed66e4b851374a604f5b/data/RESULTS.md) |
| v1.1 · December 2026 | Nine-page revision, the numerical supplement, a criterion for a strict coverage gap, and new analyses of the existing inputs and counts. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.1) · [PDF](https://github.com/Sheldon2233/DepLoom/blob/v1.1/paper/DepLoom.pdf) |
| v1.2 · December 2026 | Four-page short paper, twenty-page technical preprint, graph inference, reference comparisons, task simulation, dense archive measurements and a recorded-depth test. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.2) · [Short](https://github.com/Sheldon2233/DepLoom/blob/v1.2/paper/DepLoom-Short.pdf) · [Full](https://github.com/Sheldon2233/DepLoom/blob/v1.2/paper/DepLoom.pdf) |
| v1.3 · December 2026 | Five-page short paper, 34-page technical preprint, joint wait/read/visit decisions and matched follow-up simulations. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.3) · [Short](https://github.com/Sheldon2233/DepLoom/blob/v1.3/paper/DepLoom-Short.pdf) · [Full](https://github.com/Sheldon2233/DepLoom/blob/v1.3/paper/DepLoom.pdf) |
| v1.4 · December 2026 | Five-page short paper, 18-page preprint, proof and experiments on two historical requests for one transfer, fixed-order follow-up, archived timing correction and whole-arm checks. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.4) · [Short](https://github.com/Sheldon2233/DepLoom/blob/v1.4/paper/DepLoom-Short.pdf) · [Full](https://github.com/Sheldon2233/DepLoom/blob/v1.4/paper/DepLoom.pdf) |
| v1.5 · December 2026 | Eight-page brief and 47-page preprint on query selection, reply precision and full-rank follow-up sets. Includes code, paired results and editable figures. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.5) · [Short](https://github.com/Sheldon2233/DepLoom/blob/v1.5/paper/DepLoom-Short.pdf) · [Full](https://github.com/Sheldon2233/DepLoom/blob/v1.5/paper/DepLoom.pdf) |

## What changed in v1.5

- The first study charges the command bit and gives an independent parallel pair a 12 ms head start. It adds fixed-pair capacity bounds, an exact partition solver, robustness checks, a three-reader control and an intervention on motion range.
- The second study compares full-rank queries under batch read limits. A spending-matched control separates the last address from the first purchase and stopping decision. Longer lists, two orders and a two-bit neighbor rule test how many commands the controller needs.
- [Sample E](data/signal/deadlines/) uses new layouts and millisecond deadline draws. A forward-only replay checks the two-round planner against the stored deployment tape. The release also includes additional MuJoCo tracking tests, a repeated TUD-L test and HOPE recorded depth.
- [Reproduction](signal/README.md) and [data](data/signal/README.md) are versioned independently from the v1.4 study under `fork/`. The complete v1.4 manuscripts and earlier results remain at their [original tag](https://github.com/Sheldon2233/DepLoom/tree/v1.4).

## What changed in v1.4

- The new question is how a shared obstacle directs a second measurement under a deadline. We preserve the earlier four-visit task, [retest it](data/fork/route.csv), and separate the new transfer and [three-station study](data/fork/orders.csv) from earlier results.
- The [method](docs/selection.md) includes a tight bound as a function of fixed-policy success, a [five-slider example](fork/bound.py), exact search and a fast shortlist with a certificate. The [prior-art comparison](docs/overlap.md) covers feasible alternatives, value of information, probing, path evaluation and ordering with free skips.
- [Paired interventions](data/fork/retimed/compact.csv) distinguish selecting a partner from revising the stop decision. All tested motion freedoms, sensor costs, schedules, bulk reads and alternative controllers are in the [data guide](data/fork/README.md).
- [Retiming](fork/retime.py) follows the whole-arm audit. Both clocks remain available. New figures show actual simulated histories. The [editable main figure](figures/editable/branch.drawio) retains the paired timelines.
- The v1.3 code, data, figures and technical notes are included unchanged. Use the [v1.3 tag](https://github.com/Sheldon2233/DepLoom/tree/v1.3) for the corresponding papers and homepage.

## What changed in v1.3

- **Why the unit matters.** The [request comparison](data/study/factorial.csv) separates address scoring across a delay window from a known dispatch. The [paired schedule audit](data/study/divergence.csv) follows the original decisions through all four visits. The 8.81-point single-read gain and the 0.23-point route gain use different denominators and read triggers.
- **Fixed order.** Under the two-read cap and matched memory, the forecast adds seven completions over immediate release in 98,304 trials. A [hindsight scheduler](study/ceiling.py) with the same observations and clearance conditions bounds how much a change in reading or waiting could add.
- **Two rounds.** A separate task permits either visit order for all policies. The controller compares waiting, moving and buying a tile before choosing an action. [Matched comparisons](data/study/task_pairs.csv) attribute 4,764 of the 5,421 extra completions to planning the order, 380 to waiting and 277 to changing the read rule along that sequence of controls. Joint acquisition uses 22.4% fewer reads than separate acquisition with the same action planner.
- **Controls.** The revision includes a no-read planner, a one-candidate policy, address substitutions, transfer-count calibration, different retry clocks, a posterior filter and a control for reserving the last credit. A simple probability gate nearly matches full valuation at a similar read count. The [delay and prior checks](data/study/sensitivity_pairs.csv) identify conditions in which the read advantage shrinks or reverses.
- **Reproducibility.** The [task guide](docs/task.md), [reproduction guide](study/README.md) and [table dictionary](data/study/README.md) distinguish the two tasks, paired draws and follow-ups. The original v1.2 data tables, legacy replay and verification tools remain available unchanged. [Archived v1.2 tree](https://github.com/Sheldon2233/DepLoom/tree/fe0c8e42dfa870dde313d35ea672d9a2a1a218fe).

## What changed in v1.2

- **Method.** Expected recovery under a uniform history prior already appeared as an enumerated control. The new calculation operates on a layered motion graph. It also gives the worst loss, first challenger under a mixture prior and a decomposition of recoverable waits.
- **Comparisons.** The matched gate isolates ranking from additional reads. The first DIRECT test is evaluated separately from EC², including overlapping decision regions. A two-stage analysis separates stopping after the first return from changing the second address.
- **New evidence.** A planar MuJoCo fixture, fixed and continuous registration errors, bounded substitution tests, 36,864 first-release episodes and 6,144 four-visit disturbances extend the two earlier rails. A separate test uses 576 TUD-L depth frames for observation consistency.
- **Timing.** Lookups, selection, online checking and hypothetical service delays have separate measurements. Both compressed and uncompressed storage appear in the comparison.
- **Archival record.** The original replay source, numerical supplement and verification tools remain unchanged. The new [study guide](study/README.md), [data dictionary](data/study/README.md) and [method comparison](docs/related-work.md) document v1.2.

## What changed in v1.1

- **Sections 1–5** clarify the score, the common tie order, the clearance model, the first EC² test and the matched-pair denominator. A tile can win on address order at equal position coverage. All 14 changed groups in the two unthinned batches actually have strictly greater coverage.
- **Section 6** reports how direction and dispatch time affect the carton results.
- **Section 7** traces all six choices in a shared observation, identifies cases in which each rule wins and partitions net recoveries by the sufficiency of individual measured bits. See [the changed groups](data/changes.csv).
- **Section 8** explains the reversal between window and point selection with one camera view, supported by [per-center counts](data/timing_case.csv) and [Figure 6](figures/timing.svg).
- **Section 9** characterizes when no single ray suffices but a joint pattern does. A [candidate-level test](tools/compare_supports.py) checks both bowl batches and the carton fixture.
- **Section 10** adds the timing scope, limitations, artifact version and closed-loop evaluation priorities.

The released selector, motion inputs, historical visibility, comparison rules and primary totals are unchanged. The new results are retrospective analyses of the same replay families. Version 1.0 remains available for citations to the original report. The repository records what was disclosed in each version. The paper is self-published and has not undergone peer review.
