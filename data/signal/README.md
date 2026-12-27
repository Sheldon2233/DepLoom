# v1.5 data guide

[Paper](../../paper/DepLoom.pdf) · [Short version](../../paper/DepLoom-Short.pdf) · [Run the experiments](../../signal/README.md) · [Check all archived blocks](../../signal/verify.py)

## Start with the two central comparisons

1. For the three-bit protocol open [A](guarded/overlap-paired-original.csv) or [B](guarded/overlap-paired-fresh.csv). Select `menu=offset8`, `x=choose12`, `y=concurrent`. The serial branch pays an additional 12 ms. Both schedules spend three bits and two reads. The effect is per transfer, with 75,600 evaluations per grid. The two grids contain 1,200 layouts each. Each of 21 histories per layout is reused at three speeds.
2. For the pooled full-rank test open [E](deadlines/menus-route-paired.csv). Select `cap=126`, `x=four`, `y=prefix` for the primary comparison or `y=local` for the equal two-bit control. There are 25,200 transfers, grouped into 200 batches of 126. The index names the second-round subset. The first and any follow-up records return complete ranks. The cap is a maximum number of records per batch.

`expected` and `observed` are proportions. A suffix `_pp` denotes percentage points. A policy's `wins` in a level table counts successful trials. In a paired table `wins` counts trials where only x succeeds and `losses` counts the converse. The observed change equals 100 times the net wins divided by the number of trials. Numeric rounding can make differences between displayed levels differ from rounded effects. The 95% intervals resample the full paired unit 20,000 times. The workload or layout mix and the fitted control rules remain part of the estimand.

## Paper to data

| Full paper | Main files | Interpretation |
|:--|:--|:--|
| §1, Fig. 1 | [trace](guarded/trace.csv), [pivot map](guarded/trace-map.csv) | Two histories sharing a preview and deadline |
| §§4–5 | [fixed and prefix enumeration](oracle.csv), [independent](independent-oracle.csv), [capacity](kraft.csv), [witness](witness.csv) | Separate finite examples and enumeration checks |
| §§6–7.4 | [A](guarded/scores-original.csv), [B](guarded/scores-fresh.csv), [interactions](guarded/interactions-fresh.csv), [relay](guarded/relay-paired-fresh.csv), [independent readers](guarded/separate-paired-fresh.csv) | Reply allocations, feedback information and stopping |
| §§7.5–7.7 | [instruction](guarded/control-paired-fresh.csv), [parallel](guarded/overlap-fresh.csv), [positive margins](guarded/regret-paired-fresh.csv), [robust optimization](guarded/robust-fresh.csv) | Three charged bits, advance for fixed pairs and sensitivity to prior errors |
| §7.8 | [width](width.csv), [rail](rail.csv), [offset contrasts](rail-diff.csv) | Sample C, 480 new layouts with 63 evaluations each |
| §§7.9–7.11 | [three readers](guarded/ports-fresh.csv), [decomposition](guarded/unfold-fresh.csv), [conditional mixtures](guarded/mix.csv), [pooled](guarded/pool-fresh.csv), [online](guarded/stream-paired.csv), [balanced](guarded/balanced.csv) | Three-bit alternatives with single, mean or integer caps |
| §§7.12–7.15 | [B replay](guarded/wallet-offset8.csv), [D replay](holdout/wallet-offset8.csv), [B integrated](guarded/integrated-paired-offset8.csv), [D integrated](holdout/integrated-paired-offset8.csv), [matched spending](holdout/law-offset8.csv) | Full ranks with any parallel subset, or one pivot and at most one more site |
| §§7.16–7.18 | [future previews](deadlines/lists-paired.csv), [orders](deadlines/orders-route.csv), [commands](deadlines/menus-route.csv), [example](deadlines/example.csv) | Full ranks with a parallel second round, up to four more sites |
| §§8.1–8.2 | [nominal tracking](paths_-343_343.csv), [added force](force_200_-343_343.csv), [nominal separation](nominal/separation-fresh.csv), [guarded](guarded/extended-fresh.csv), [E](deadlines/menus-clearance.csv), [timing](latency.csv), [noise](sensor.csv), [dependence](dependence.csv) | Milliseconds, center distances in mm and sensitivity comparisons |
| §§8.3–8.7 | [pairs](image-paired.csv), [tracks](tracks.csv), [seams](seams.csv), [capacity](capacity.csv), [repeat](repeat/), [HOPE](hope.csv), [aspect](hope-aspect.csv) | Local window confirmations with clustered intervals |
| §9 | [bulk](guarded/bank-fresh.csv), [interface](guarded/interface-fresh.csv), [clock](clock.csv), [fallback](timeout.csv), [three readers](stream-clock.csv), [E CPU](deadlines/forward.csv) | Modelled access delays and measured processor time are separate quantities |
| Appendices | [fields](fields.csv), [partial returns](subset.csv), [trace comparison](binary.csv) | Motion identity and message length checks under the stated earlier settings |

## Directory and method names

- `original` is A and `fresh` is B. [nominal](nominal/) uses the 30 mm planning distance. [guarded](guarded/) uses 30.5 mm for the main comparisons. `center`, `offset8`, `interior` and `all` are increasingly broad trajectory libraries. Additional camera controls use pixel units.
- [holdout](holdout/) contains sample D. [deadlines](deadlines/) is E. The design files store layout tuples and indices. A tuple records mask family, number of hidden sites, pitch, sparse spacing and rail shift. E also stores one millisecond offset for each history. Both designs exclude earlier layout tuples. D was an additional test for the full-record comparison and informed the subsequent menu design. E was generated after the menu comparison was fixed.
- `force21` and `force12` are shared mandatory protocols. `fixforce` fixes addresses. These are reply-only counts. `concurrent` optimizes independent replies at 52 ms. `route` in the overlap table uses one instruction and two binary replies at 64 ms. `choose12` selects between them. `ports` and `stream` allow three sites in the corresponding controls.
- `wallet` stores sampled policy paths. `path_mean` averages conditional rewards along those paths. `integrated` integrates over all credit transitions conditional on the test previews and supplies the reported expectations. Here `stop` fixes the second site and can stop after one. `route` can choose it conditionally. `opened` and `matched` change only the partner after preserving all stopping decisions. `law` gives the refitted fixed substitute with the same conditional distribution of spending. `future_` indicates advance access to future public previews.
- `orders-route` and `menus-route` use the same continuation table trained on A with a contingent second site. The suffix `-stop` changes the common table to the one trained with a fixed partner. The arrays are [training.npz](training.npz), keys `route` and `stop`, shape (1, 127, 253). Axes are a singleton, remaining horizon and balance. Only the price comes from that simpler training policy. Each online planner solves its own current decision.
- Equal-valued choices are resolved deterministically. The order and free-menu solvers can choose different ties. Use `any` from the menu solver for the comparison between four and sixteen sets. `subset` is the independent all-set implementation in the order solver.

## Inspect a single decision

The [order](deadlines/orders-route.npz) and [command](deadlines/menus-route.npz) files store `blocks` with shape (200, policies, 4, 6) and `tapes` with shape (200, policies, 4, 126, 8). The third axis is the cap 63, 126, 189 or 252.

- Order policies run in the order prefix, pair of orders, two spatial orders, unrestricted subset. Command policies run in the order two, three, four, five, eight, any, fixed partner, local.
- Block totals give expected completions, reads, serial starts, two indicators of a gap in the current priced value, and purchases of at least three records. For orders the gaps compare unrestricted sets with one and two orders. For menus they compare unrestricted sets with two and three commands.
- Each tape row gives sampled success, reads, serial start, the two gap flags, at least three reads, crossing coordinate and dispatch time. The per-transfer success flags align across methods even when the credit paths differ.
- [forward.npz](deadlines/forward.npz) replays four commands on E with cap 126. `decisions` stores batch number, horizon after this transfer, balance before the transfer, the eight tape columns, pivot, rank, total site mask and four follow-up masks. Site i is bit i. An unused slot is −1, a stop is 0. The recorded rank and pivot are −1 outside a serial start. The `us` array gives the three timings in microseconds. The order of the codewords is the order of their first use across sorted ranks.
- The selected [example](deadlines/example.csv) is zero-based batch 20, transfer 55. The example holds the balance fixed at 68 for both methods. Here `score` is reward plus the change in continuation value. `len1` through `len4` are masks for the ordered prefixes. Column `x` is a possible pivot rank. Column `action` is its follow-up mask.

```python
import numpy as np
from pathlib import Path

root = Path("data/signal/deadlines")
four = np.load(root / "menus-route.npz")["tapes"][:, 2, 1]
order = np.load(root / "orders-route.npz")["tapes"][:, 0, 1]
gain = four[..., 0] - order[..., 0]
print(int((gain > 0).sum()), int((gain < 0).sum()), int(gain.sum()))
print(int(four[..., 1].sum() - order[..., 1].sum()))
assert np.all(four[..., 1].sum(1) <= 126)
```

Expected output is 324 wins, 117 losses, a net 207 completions and −69 reads. The [full checks](../../signal/verify.py) also verify the intervals and the per-transfer replay.
