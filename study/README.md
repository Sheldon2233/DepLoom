# Reproducing the v1.3 study

[Full preprint](../paper/DepLoom.pdf) · [Short paper](../paper/DepLoom-Short.pdf) · [Data dictionary](../data/study/README.md) · [Related work](../docs/related-work.md) · [v1.1 rail experiments](../replay/README.md)

Start in the repository root. No GPU, weights, robot connection or network access is needed for the simulation replay. The reference environment used 64-bit Windows, Python 3.12.14, NumPy 2.5.5, MuJoCo 3.3.7 and Pillow 13.0.0. The published CPU measurements used a Core i9-13900H.

## A short check

```bash
python -m pip install numpy==2.5.5
python study/example.py
python study/reproduce.py --quick
```

The example produces the six scores in Figure 1. A at −80 ms gains 157,563 requests over 6,330 compatible histories. A at −40 ms gains 153,486. The exact threshold for the first challenger is 1359/117409. The two counterfactual reads at the end of the program are separate replays, each restricted to one address.

The quick check runs 24 unit tests, recomputes paired summaries, checks the recorded-depth counts, cross-checks the saved timings and rebuilds the eleven analytical figures in memory. It reads the published block tables. Use the full run below to regenerate those blocks.

## Full deterministic run

```bash
python -m pip install -r study/requirements.txt
python study/reproduce.py --geometry --jobs 3
```

Use one worker on a memory-constrained machine. Omitting `--geometry` reuses three ray archives and removes the MuJoCo dependency. Normal invocations compare the recomputed rows with the published CSVs, with assertions enabled. The three geometry checks compare arrays by value. Keep Python optimization flags off. For a new experiment, work in a separate copy. Individual numerical programs accept `--write` to replace their outputs. The measurement programs use `--save` instead.

| Preprint | Program | What it independently checks or measures |
|:--|:--|:--|
| Sections 3–6, Figure 1, Table 1 | [compare.py](compare.py), [example.py](example.py) | Rebuild full response classes from pathwise bit vectors. Check every reachable posterior deadline, expected total, worst loss and hindsight count against the graph. The rail totals also have checks against the original inputs. |
| Sec. 5, Figure 2 | [make_plane.py](make_plane.py), [route_masks.py](route_masks.py) | Generate calibrated MuJoCo rays using elementary shapes. Check predicted top-face bits and the additional task cameras. |
| Sec. 6 | [direct.py](direct.py) | Reconstruct the first EC² and DIRECT tests. Check residual edges on explicit small examples, then evaluate disjoint and overlapping regions. |
| Sections 6–7, Figure 3, Tables 2–3 | [summary.py](summary.py), [stability.py](stability.py) | Separate the four losses. Verify every competitor’s history-specific advantage in active groups. Store an attaining path for each vulnerable mean winner. |
| Sec. 7.3, Figure 4 | [error.py](error.py), [interval.py](interval.py) | Evaluate three sampled shifts and the exact finite partition for a common lateral translation. |
| Sec. 7.4, Table 4 | [observations.py](observations.py), [temporal.py](temporal.py) | Count compatible pose tracks in measured depths. Raw frames require the separate step below. |
| Sec. 7.5, Table 5 | [bit_errors.py](bit_errors.py) | Check every possible single flip and compare the guaranteed deadlines with the distance calculation. |
| Sections 8.1–8.4, Figure 5A, Table 6 | [timing.py](timing.py), [speed.py](speed.py), [storage.py](storage.py), [online.py](online.py) | CPU measurements. Raw batches are included. The default replay checks medians and decisions. Local timing runs are separate. |
| Sec. 8.5, Figure 5B, Table 7 | [budget.py](budget.py), [two.py](two.py) | Compare one address, fixed and adaptive pairs, serial and batched access. Check a conditional graph solution against two-step enumeration at 2 ms. |
| Sec. 9.1, Table 8 | [rollout.py](rollout.py) | Paired first-release episodes with new observations after each wait. |
| Sec. 9.2, Figure 6, Table 9 | [route.py](route.py) | Simulate four visits, visibility changes, two obstacle processes and three service costs. |
| All | [audit.py](audit.py), [check.py](check.py), [figures.py](figures.py) | Aggregate registration and task results, compare related counters and render editable SVGs. |
| Sec. 10, Figure 7 | [bridge.py](bridge.py), [factorial.py](factorial.py) | Compare two schedules on every old route. Recompute one-read recovery while changing the request, camera and clearance test. |
| Sec. 11, Figure 8 | [belief.py](belief.py), [forecast.py](forecast.py), [cases.py](cases.py) | Retain feasible positions, forecast visits from free observations and reproduce two complete decision traces. |
| Sec. 12, Tables 12–13 | [joint.py](joint.py), [dispatch.py](dispatch.py), [ceiling.py](ceiling.py), [transport.py](transport.py) | Evaluate fixed order, retry clocks, projections, historical selectors and a trajectory-aware scheduling bound. |
| Sec. 12, Tables 14–15 | [rounds.py](rounds.py), [contributions.py](contributions.py), [first.py](first.py) | Compare acquisition and planning with two visits per round. Compute the effect of access to history with and without planning. |
| Sec. 12, Tables 16–17 | [address.py](address.py), [rate.py](rate.py) | Substitute address rankings under a common gate and compare a simpler read rule calibrated on development runs. |
| Sec. 12, follow-ups | [sensitivity.py](sensitivity.py), [filtering.py](filtering.py), [credit.py](credit.py) | Change the transfer delay or forecast law. Test Bayesian updating and reserving the final credit on separate new samples. |
| Sec. 12, implementation | [policy.py](policy.py), [task_stats.py](task_stats.py), [task_figures.py](task_figures.py) | Check decision maps, summarize paired trials, resample cameras and reproduce Figures 7–11. |

## Reproducing a task comparison

The [task guide](../docs/task.md) describes the observation and action model. The [data dictionary](../data/study/README.md) maps table labels to executable policies. In particular, **Joint in the two-round results uses `limited` in the code.** The internal name `joint` in those files denotes an earlier rule without the eligibility condition or the read fee.

```bash
python study/bridge.py
python study/dispatch.py --jobs 2 --split dev newpaths newviews
python study/rounds.py --jobs 2 --split dev newpaths newviews
python study/task_stats.py
python study/contributions.py
python study/policy.py --audit
```

These commands check the original schedule comparison, fixed-order controllers, two-round controllers, aggregate contrasts and an independent implementation of four decision rules. The last command checks all response branches at 208,765 development decisions. It shares the transition model and partition routine with the evaluator. To check only saved counts, run `task_stats.py` and `contributions.py` from this list with the same `study/` prefix. The full run also recomputes the projected controllers, ceilings, selector controls, timing sensitivity and follow-ups. A worker may keep several hundred MiB of continuation arrays. Expect the full simulation to take hours on a laptop. The quick check does not generate new routes.

The simulator draws the disturbance once per trial. All controllers face the same disk motion and initial target preference. Their chosen visits and waits change the images they can subsequently acquire. The `dev` panel has 6,144 routes. `newpaths` and `newviews` each have 49,152 fresh routes. Within each panel the methods, budgets, clocks and two task definitions reuse these draws. An observation frame, counterfactual return or repeated use of a trajectory is never an extra trial. The calibrated read rule, credit option and carried-motion filter have their own streams. See the [joint design](joint-protocol.md), [address control](address-protocol.md), [read-rate control](rate-protocol.md), [credit control](credit-protocol.md), [latency test](sensitivity-protocol.md), [motion filter](filter-protocol.md) and [first disagreement analysis](first-protocol.md).

The geometry step checks [make_plane.py](make_plane.py), [route_masks.py](route_masks.py) and `python study/joint.py --mode geometry`. Subsequent policies use the verified visibility arrays. MuJoCo provides calibrated rays for prescribed poses. A separate kinematic calculation evaluates clearance along each motion. The program sends no commands to hardware.

## What the selector can see

[fixtures.py](fixtures.py) supplies a layered graph, terminal compatibility, a per-state deadline array and a collection of possible historical observations. A tile’s rows are **predictions for every possible past state**. The current signature, camera calibration and arm poses determine which rays are available. The realized response is unknown when choosing. Complete path lists in the fixtures support the offline reference calculations. The selector in [envelope.py](envelope.py) receives no list of realized poses.

```python
# Run with study/ on the Python module search path.
from envelope import plan

def decide(graph, tiles, current, deadlines, read, motion, delay):
    p = plan(graph, tiles, current, deadlines)
    address = p.choice["mean"]
    if address < 0:
        return delay < p.base[motion]
    actual = read(p.tiles[address])
    verified = p.verify(address, actual)
    return verified is not None and delay < verified[motion]
```

`current` is a Boolean array over the last layer. `deadlines[x, i]` is the first failing integer delay for motion i. A 40 means every delay fails. An 81 means every delay passes. A zero-gain query skips the archive. An unsupported current observation raises a validation error. Unknown measured words yield a wait. The example assumes the same address serves all motions and times as in Table 1. An implementation with a known request can first test the current view, then rank for that request alone.

**Cost assumptions.** Exact uniform path counts use signed 64-bit integers and conservative overflow checks. Longer chains or denser graphs may require arbitrary precision. The mean, worst loss and prior sensitivity formulas assume that feasible prefixes and suffixes at a vertex can be joined. If velocity or bias changes feasible continuations, it belongs in the vertex state. Motion reweighting in the paper uses the enumerator. The special mean-only implementations in `speed.py` use the fixture's reachable states, 40–81 deadlines and short chains.

## Recorded TUD-L depth

The [BOP TUD-L dataset](https://bop.felk.cvut.cz/datasets/) is external. The repository includes only analysis code and counts. [Source snapshot](https://huggingface.co/datasets/bop-benchmark/tudl/tree/6527f7d4b25d3e2e8dec84529284d9797b15f7b5) · [BOP paper](https://arxiv.org/abs/1808.08319) · [Attribution and license](../NOTICE.md)

The optional helper reads approximately 330 MB of public ZIP ranges and writes a smaller local sample. It checks the archived directory and each consumed member. Use a new directory outside this repository. If a server does not support byte ranges, use the original `tudl_test_all.zip` and `tudl_models.zip` in place of the two local archives. The BOP challenge subset alone omits many required frames.

```bash
python study/tudl_sample.py ../tudl-data
python study/reproduce.py --quick --tudl ../tudl-data/tudl_576.zip ../tudl-data/tudl_models.zip
```

For an independent full run, replace `--quick` with `--geometry --jobs 3`. The programs require Pillow for the external PNGs. They use three objects, eight lighting sequences each and three eight-frame windows per sequence. Midpoint clips informed the rule. The quarter and three-quarter windows test the frozen thresholds. The 576 frames are disjoint over time within each sequence. The objects, camera and lighting sequences are shared. Pose annotation uses manual alignment followed by ICP. The evaluation is a check of depth consistency under a supplied track set. It measures neither obstacle detection nor motion success. See the [initial protocol](sensor-protocol.md) and [temporal check](temporal-protocol.md).

## Local timing

```bash
python study/timing.py
python study/speed.py
python study/storage.py
python study/online.py
```

Run each alone on an idle CPU. Timing and speed use NumPy only. Storage and online regenerate dense MuJoCo range data. Storage times decoding and lookup with prior compilation. Online includes fresh selection, retrieval and verification with resident geometry and codes. Acquisition, visibility generation, system I/O and robot control are outside both clocks. `online.py --report` reads the saved batches. The paper uses the median across per-case medians. These hardware-dependent numbers will vary. The stated 0, 2 and 4 ms transactions in the route experiment are controlled assumptions.

Run `python study/policy.py` to inspect the saved controller measurements. In a working copy, `python study/policy.py --save` replaces the timing samples with local measurements. The benchmark cycles through four policies on 1,081 inputs chosen at development reads. Continuation tables and observation partitions are warm. Address selection and action valuation are recomputed. The benchmark excludes transfer, image acquisition, building the tables and sending a command.

## How the design evolved

The [first protocol](protocol.md) follows the v1.1 rail results. The [four-visit protocol](route-protocol.md) follows the initial release study. Both are internal design notes. The stability radius, DIRECT comparison, overlap test, exact offset partition, simple second-read controls, shared-trigger task comparison, continuous-filter controls, indexed timing and dense storage analyses are follow-ups. The [historical fault protocol](bit-protocol.md) follows the recorded-depth diagnostic. The clean-return optimum and mixture sweep at fixed verification radius are additional comparisons after inspecting the one-bit result. The nominal and bounded-error experiments have distinct observation models. None of these notes constitutes an external preregistration.

The [joint design](joint-protocol.md) records the fixed-order study and the subsequent choice to allow either order within a round. Early development exposed a clock-unit error. All reported results use a corrected conversion between 80 ms wait slots and 40 ms frames. The [transition tests](test_joint.py) include a one-wait case. The read-rate, last-credit and filtering experiments use separate fresh samples after inspection of the main results. Other sensitivity comparisons reuse the main draws.

[First release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.0) · [v1.1 preprint](https://github.com/Sheldon2233/DepLoom/blob/v1.1/paper/DepLoom.pdf) · [Version history](../CHANGELOG.md)
