# Worked decisions

For the two-round example at 1,040 ms and a case where spending the last credit loses a route, see [the decision traces](task.md).

## A complete v1.2 example

Run `python study/example.py` with NumPy installed. Figure 1 in the [current paper](../paper/DepLoom.pdf) uses mask 68 and an all-background current view. The older A strip is the expected-gain winner. Its worst loss is 82 requests. C at −80 ms minimizes that loss at 55. Assigning 1.1575% of the prior to a particular path can bring the newer A strip level with the older one.

For the possible path −74, −70, −73 mm, the older A strip returns 18 background bits. Both first failures are 40 ms, so the controller waits. A separate replay with A at −40 ms gives `0000100000` and deadlines 54 and 81 ms. This permits 14 + 41 additional requests. The controller gets only one of those two returns. The older program below labels the background group view 16 by insertion order. The v1.2 arrays number it 0 after sorting the signatures.

## Three v1.1 examples

[v1.1 paper, sections 7–9](https://github.com/Sheldon2233/DepLoom/blob/v1.1/paper/DepLoom.pdf) · [Method](method.md) · [Project](../README.md)

The three examples below use the Python standard library. The first two use the bowl motion samples and masks. The third reconstructs one carton view from a visibility record. Each run keeps stored historical depth out of ranking.

## One view, six addresses

```bash
python tools/explain.py --case ranking
```

Mask 68, view 16 admits 80 present centers and 6,330 paths through the three exposures. Each possible step and time is a separate clearance question. We choose one address for the entire set of questions. The final column shows a separate replay for each possible choice.

| Tile | Visible rays | Path–time count T | Position coverage Q | Recovered out of 245,133 |
|:--|--:|--:|--:|--:|
| A at −40 ms | 10 | 41 | 2,091 | 153,486 |
| B at −40 ms | 4 | 41 | 492 | 28,782 |
| C at −40 ms | 10 | 17 | 136 | 5,508 |
| A at −80 ms | 18 | 41 | 2,091 | 157,563 |
| B at −80 ms | 10 | 41 | 656 | 26,568 |
| C at −80 ms | 12 | 82 | 1,052 | 56,640 |

The tie rule chooses the older C tile, the unique leader in T. The per-ray rule picks the newer A tile on recency after both A tiles tie in Q. The two rules therefore disagree even before the actual returns are known.

**What changes for an individual history?** The two histories below have identical current returns. Consider one request at 60 ms in each history. Zeros denote background and ones hits, in order of increasing rail coordinate.

| Stationary center and request | Read A at −40 ms | Read C at −80 ms |
|:--|:--|:--|
| −48 mm, right | `0000001100` · 12 centers · proceed | `000000000000` · 70 centers · wait |
| 108 mm, left | `0000000000` · 47 centers · wait | `000000000111` · 10 centers · proceed |

Both choices can win an individual comparison. On the whole group the newer A tile gains 96,846 recoveries over C. The largest Q need not maximize recovery under the actual distribution of histories.

## Two background returns

```bash
python tools/explain.py --case joint
```

In mask 184, view 6, the per-ray selector chooses C at −40 ms. Inspect a different candidate, B at −80 ms, to see what it missed. At 60 ms three possible centers block a left step. A single background bit admits all three. For the middle blocker at −8 mm, the earlier center must be in [−16, 0] mm.

| Observation | Possible earlier centers for this blocker |
|:--|:--|
| Background at −10 mm | −1 or 0 mm |
| Background at −6 mm | −16 or −15 mm |
| Both backgrounds in the same exposure | Empty intersection |

The two rays must share one past center. The same conjunction excludes the other two blockers. A hypothetical joint pattern supports 93 present centers for 41 times, giving a joint score of 3,813 against a per-ray score of zero. In the separate replay 7,383 histories produce the all-background pattern. This one candidate recovers 302,703 history–time decisions. The score counts positions and the replay counts histories.

## Four positions or six

```bash
python tools/timing_case.py
```

Camera 4, phase 0, approach −12 mm, right step, view 2. A center that is currently 112–119 mm from the centerline has 81 possible histories. Each previous displacement is an integer between −4 and 4 mm. At 60 ms the motion clears the margin for current centers of 114 mm and above.

![How many histories produce a useful reading, and how the winner changes with time.](../figures/timing.svg)

- A **hit** at 152.25 mm in the outer tile at −40 ms implies a past center of at least 120 mm. Four possible present centers can produce it. The replay counts 9 + 18 + 27 + 36 = **90 histories**.
- **Background** at 88.25 mm in the inner tile at −80 ms implies a past center of at least 122 mm within this group's reachable range. Six possible present centers can produce it. The replay counts 1 + 3 + 6 + 10 + 15 + 21 = **56 histories**.

The full archive resolves 106 waits, with 40 resolved by both candidates. The inner tile supports more present positions at 60 ms, but the outer tile's useful outcome occurs more often. The window-based scores are 128 and 120 in favor of the outer tile. At the single time the scores are 4 and 6 in favor of the inner tile. The script reconstructs the two rankings before replaying the chosen addresses and the full archive. It checks the identified bits against the measured patterns.

[Per-center counts](../data/timing_case.csv) · [All changed bowl choices](../data/changes.csv) · [Raw timing results](../data/carton_times.csv)
