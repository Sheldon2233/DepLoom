<div align="center">

# DepLoom
### Query Selection and Reply Precision for Robot Motion Planning under a Bit Budget

**MASHIRO MAO** · Robotics preprint · v1.5 · December 2026

[**Short paper · 8 pages**](paper/DepLoom-Short.pdf) &nbsp; · &nbsp; [**Full paper · 47 pages**](paper/DepLoom.pdf) &nbsp; · &nbsp; [**Reproduce**](signal/README.md) &nbsp; · &nbsp; [**中文**](README.zh-CN.md)

[Release](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.5) · [Download ZIP](https://github.com/Sheldon2233/DepLoom/archive/refs/tags/v1.5.zip) · [Results](data/signal/README.md) · [Related work](docs/overlap.md) · [BibTeX](paper/DepLoom.bib)

</div>

**Which piece of depth history should a robot ask for when it already has a clear detour?** The detour can cost the robot its deadline. Two shorter routes share a moving obstacle. Its last visible position can reveal which neighboring gap is worth inspecting, but waiting for an answer also consumes time.

![Two transfers with identical previews. A pivot reply picks a neighbor. In one history it reveals a shortcut, in the other the earlier parallel pair wins.](figures/signal/replies.svg)

*Same preview, different histories.* Both trials have a 1,902 ms deadline. In the first, a conditional second request finishes 532 ms earlier. In the second it misses the deadline and the parallel pair succeeds. The [recorded decisions](data/signal/guarded/trace.csv) and [code map](data/signal/guarded/trace-map.csv) give the observations, dispatch times and motions behind the illustration.

## Two questions, two resource limits

| Question | What both policies get | Comparison | Main result |
|:--|:--|:--|:--|
| Is a delayed address choice worth one bit? | Two reads and three logical bits per transfer | Choose parallel or serial vs. the optimal parallel pair | **+2.97 / +2.60 percentage points** in expected on-time completion on A / B at ±8 mm |
| When reads are pooled, which requests should a command name? | Full ranks, up to two rounds and 126 reads per 126 transfers | Four chosen sets vs. the best single order | **207 more on time, 69 fewer reads** in 25,200 new simulated transfers |
| Does choosing between adjacent sites explain the result? | Same first-site search, same two-bit command and workload | Four chosen sets vs. stop, left, right or both | **138 more on time, 32 fewer reads** on those same transfers |

A transfer is one simulated dispatch followed by a service time. The recorded-depth tests evaluate local range predicates separately. The paper is a technical preprint. It reports simulation, recorded images and local CPU timings.

## One bit for an address

A parallel request returns two bits from one site and one bit from another at 52 ms. A serial request returns one bit from the first site, spends one bit selecting a second site and test, and receives the last bit at 64 ms. The planner can select the better schedule using only the current preview. Each candidate path must clear every position still compatible with the replies.

![Parallel and serial protocols and the effect of lateral motion freedom on expected on-time completion](figures/signal/feedback.svg)

A balanced first split recovers most of the benefit. Optimizing the split adds just 0.27 and 0.23 points. A third simultaneous reader can run both follow-up tests in advance. A wide enough crossing range also removes much of the reason to wait. Moving a rail stop shifts the largest drop in gain to the predicted 15, 13 and 11 mm. See [the matched intervention](data/signal/rail-diff.csv), [the A comparison](data/signal/guarded/overlap-paired-original.csv) and [the B comparison](data/signal/guarded/overlap-paired-fresh.csv).

## Two bits for a set of requests

A byte-aligned reply can already carry a full rank. Here each returned rank costs one read. The two bits index a public menu of at most four follow-ups, including stop when offered. They cover the command alone. All policies may also skip or read any subset in parallel.

The best single order can choose the first site, any permutation of the other four and a prefix length **after** seeing the first rank. This is sufficient when one can choose a nested family of optimal follow-ups. Otherwise a short command can name sets that one order cannot express.

![At the same pivot and budget, a length requests both neighbors and command 01 requests only tile 3. Right, paired completion gains on B, D and E.](figures/signal/commands.svg)

In the [worked example](data/signal/deadlines/example.csv), both methods choose the same motion at 64 ms. The command saves one read. In sample E, 7,314 of 11,419 serial starts offered sets that could not all be expressed as prefixes of one order. The selected set included a nonadjacent site 2,842 times.

### Sample E · 200 paired batches

The layout tuples are disjoint from A–D. Deadline offsets are sampled at integer millisecond resolution. All methods use the same continuation values fitted on A. Policies see the current preview and credit balance. The primary comparison and the spatial control were fixed before generating E.

| Follow-ups | Index bits | Expected on time | On time / 25,200 | Reads |
|:--|--:|--:|--:|--:|
| Optimal single order | 3 | 64.027% | 16,180 | 24,935 |
| Adjacent sites | 2 | 64.335% | 16,249 | 24,898 |
| Two selected sets | 1 | 64.534% | 16,339 | 24,888 |
| Three selected sets | 2 | 64.802% | 16,386 | 24,869 |
| **Four selected sets** | **2** | **64.808%** | **16,387** | **24,866** |
| Two optimized orders | 3 | 64.807% | 16,381 | 24,867 |
| Any of 16 sets | 4 | 64.808% | 16,385 | 24,867 |

Against one order the sampled gain is **0.82 percentage points** (95% paired batch interval 0.66 to 0.99, 324 wins and 117 losses). Against the spatial control it is **0.55 points** (0.38 to 0.71). Three commands and two optimized orders both capture almost all of the gain. The interval measures variation across batches from this fixture generator.

[Orders](data/signal/deadlines/orders-route.csv) · [Menus](data/signal/deadlines/menus-route.csv) · [Paired intervals](data/signal/deadlines/menus-route-paired.csv) · [Alternative training](data/signal/deadlines/menus-stop-paired.csv) · [Forward replay](data/signal/deadlines/forward.csv)

## What changes the conclusion?

- **Replanning.** Changing only the last address adds 15 and eight completions on B and D. Optimizing the first purchase and stopping rule as well adds 210 and 234 against a fixed partner. A longer list with a variable length can already beat a single contingent partner. The set comparison above allows both methods to request multiple records in round two.
- **Access cost.** Reading all five records in one 12 ms call wins when the call costs as little as a local read. The reported logical budgets assume a shared preview and codebook. Sensor, synchronization and transmission costs require measurement on the intended device.
- **Tracking.** At a nominal 30 mm planning separation, 13 of 884,293 distinct simulated trajectories dipped below the target per load. Replanning at 30.5 mm preserved the 30 mm target on the sampled traces. The FR3 check uses a 1 ms grid and prescribed slider paths.
- **Real depth.** On TUD-L, choosing the second patch adds 47 confirmations in 15,360 tests and 59 in a repeat. On HOPE the primary window comparison gains 11 in 7,520, with an interval spanning zero. These counts refer to confirmed windows.

## Run the checks

```bash
python -m pip install -r fork/requirements.txt
python -m unittest discover -s signal -p "test_*.py"
python signal/verify.py
python signal/reproduce.py ../deploom-e --stage e --cxx c++
```

The last command recompiles the C++17 solvers and replays E from the released Grid A tables. No robot model or camera download is needed for that replay. [Full instructions](signal/README.md) cover all experiments, independent enumeration, external assets and figure generation. [Data guide](data/signal/README.md) maps the paper to CSV and NumPy files.

## Research context

Active perception · robot motion planning under uncertainty · cached depth retrieval · adaptive sensing · value of information · interactive quantization · sensor scheduling · adaptive probing · limited adaptivity · deadline-constrained manipulation · FR3 · MuJoCo

[How this relates to prior work](docs/overlap.md) · [Full Typst source](paper/main.typ) · [Short Typst source](paper/short.typ) · [Editable diagrams](figures/editable/) · [Credits and data terms](NOTICE.md)

## Cite this version

```bibtex
@misc{mao2026deploom,
  author = {{MASHIRO MAO}},
  title = {{DepLoom}: Query Selection and Reply Precision for Robot Motion Planning under a Bit Budget},
  year = {2026},
  note = {Technical preprint, version 1.5},
  url = {https://github.com/Sheldon2233/DepLoom/releases/tag/v1.5}
}
```

[Version history](CHANGELOG.md) · [v1.4 and its original papers](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.4) · [v1.3](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.3) · [v1.2](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.2) · [v1.1](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.1) · [v1.0](https://github.com/Sheldon2233/DepLoom/releases/tag/v1.0)
