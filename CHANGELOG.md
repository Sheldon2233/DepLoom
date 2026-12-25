# Public record

[Latest paper](paper/DepLoom.pdf) · [Citation](paper/DepLoom.bib) · [Reproduction](study/README.md)

**MASHIRO MAO** · *DepLoom: Selecting One Cached Depth Tile Under Occlusion*

The dates below refer to the public repository. GitHub displays times in the reader's time zone. The two original commits are dated December 25 in UTC and December 26 in UTC+8. The manuscript uses the author's local calendar date.

| Version | Material available in this repository | Frozen record |
|:--|:--|:--|
| v1.0 · December 2026 | Six-page technical preprint, five figures, the one-tile position score, post-read check, tie ablation, two replay studies, numerical inputs and independent verification. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.0) · [PDF at 1073dbc](https://github.com/Sheldon2233/DepLoom/blob/1073dbcc367de4685b12c2a7910c153fcd7fe664/paper/DepLoom.pdf) · [Selector](https://github.com/Sheldon2233/DepLoom/blob/1073dbcc367de4685b12c2a7910c153fcd7fe664/replay/src/choose_tile.py) |
| Numerical supplement · December 2026 | Outputs from the v1.0 replay and separate sensitivity tables, including sampling pitches, label definitions and warm-cache timing. | [Commit 17a99b9](https://github.com/Sheldon2233/DepLoom/commit/17a99b9c54bcb7a6e162ed66e4b851374a604f5b) · [Archive guide](https://github.com/Sheldon2233/DepLoom/blob/17a99b9c54bcb7a6e162ed66e4b851374a604f5b/data/RESULTS.md) |
| v1.1 · December 2026 | Nine-page revision, the numerical supplement, a criterion for a strict coverage gap, and new analyses of the existing inputs and counts. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.1) · [PDF](https://github.com/Sheldon2233/DepLoom/blob/v1.1/paper/DepLoom.pdf) |
| v1.2 · December 2026 | Four-page short paper, twenty-page technical preprint, graph inference, reference comparisons, task simulation, dense archive measurements and a recorded-depth test. | [Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.2) · [Short](https://github.com/Sheldon2233/DepLoom/blob/v1.2/paper/DepLoom-Short.pdf) · [Full](https://github.com/Sheldon2233/DepLoom/blob/v1.2/paper/DepLoom.pdf) |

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
