# From a depth return to an address

[Full derivation](../paper/DepLoom.pdf) · [Paired records](../data/fork/README.md) · [Build and check](../fork/README.md)

## What the sensor reports

The preview tells the controller the active mask, the phase on each rail, current sparse ray hits, the motion library and the deadline. The model specifies conditional response probabilities. A request at address `i` supplies the earlier dense hit vector of that rail. Adjacent rails have distinct addresses. A reply is neither a trajectory label nor a noise-free observation of the current center.

At a fixed nominal pitch $P$, the simulated old offset $a$ ranges from $16-P/2$ to $P/2-16$ in 2 mm increments. The new offset $b$ is drawn uniformly from the lattice neighbors within 2 mm, including $a$. Among pairs consistent with the free rays, the conditional weight for one pair is proportional to $1/N(a)$, with $N(a)$ equal to two at the track ends and three in the interior. For each possible old pattern, sum those weights and take the smallest and largest compatible $b$. Normalize the sums over the admissible patterns. These intervals suffice for the two one-sided comparisons. A one-sided comparison must hold for every compatible location.

The [simulator](../fork/scene.py) stores a reply ID so that independent controllers receive the same return if they ask the same question. These IDs and service draws are separate from the [planner's input](../fork/bank.hpp). The planner optimizes over the distribution of each unobserved tile. In particular it cannot inspect a hidden obstacle pose to select an address.

## A worked transfer

For Figure 1 use layout 542, trial 3, speed 20 mm/s, zero-based indices. The pitch is 86 mm. No current hits are visible. Read 2. Its recorded offset is −17 mm and the compatible offsets at the current clock span −19 to −15 mm. The center slider is too close to the left gap to certify that passage. It leaves room for the right gap if the neighboring endpoint clears. Tile 3 gives a compatible interval of 15 to 19 mm relative to its own center. The right crossing is admissible. An order committed to 1 followed by 2 cannot establish both sides of that gap.

| Plan | Requests | Dispatch | Motion | Downstream operation | Finish | Deadline |
|---|---|---:|---:|---:|---:|---:|
| Fixed prefix | 1, 2 | 64 ms | 1,802 ms | 235 ms | 2,101 ms | 1,902 ms |
| Adaptive | 2, 3 | 64 ms | 1,244 ms | 235 ms | 1,543 ms | 1,902 ms |

The same preview and deadline occur in trial 17. The middle return then has offset +7 mm, the useful second request is 1 and both controllers meet the deadline. Trial 10 is a failed search. Both controllers take the outside route and finish late. The views in the [replay](../figures/fork/traces.svg) are rendered after running the decisions.

## Planning with two reads

`V(k,e)` is the chance that the fastest motion allowed by evidence `e` plus the independent terminal service time finishes on time after `k` reads. A fixed prefix chooses both potential addresses at the preview and can decide after the first whether to buy the second. The adaptive alternative can also change its second address.

```text
best = dispatch now
for each first address i
    for each supported reply z
        stop = V(1, evidence + z)
        for each j other than i
            buy[j] = conditional mean over replies w of V(2, evidence + z + w)
            continuation[z,j] = max(stop, buy[j])
    adaptive[i] = mean over z of the best continuation for z
    fixed[i] = best over j of the mean continuation for j
return the best first choice or immediate dispatch for each policy
```

A changing partner in a plotted trace alone says little about the size of the gain. Another partner can tie on every reply, another first address may do as well or immediate dispatch can dominate. Section 4 of the paper gives the necessary and sufficient intersection test and handles all three possibilities.

## Computation and checks

For one path per gap, a response can allow a side at both clocks, only at the earlier clock, or at neither. At most nine pairs of side outcomes need to be distinguished per first address. With a first reply in hand, only the two neighbors can interact with the first obstacle on the same gap.

For a distant address $j$, let $Y_j$ be the best success from that address at the second clock without using the first reply, including the delayed preview. Conditional independence and disjoint incident gaps make its value $E[\max(x,Y_j)]$, where $x$ is the best delayed success with the first reply. If the remote request has two useful outcomes $u \ge v$ with masses $p$ and $q$, its value at $x$ is the maximum of three lines.

$$
x,\qquad pu+(1-p)x,\qquad pu+qv+(1-p-q)x.
$$

Faster outcomes replace the corresponding fraction of the baseline mass. Where both sides clear, assign the joint mass once to the faster crossing. An ordered pair of deadline success and negative finish time preserves the deterministic time tie. The envelope code uses integer cross products on the supported inputs.

| Search | What is retained | Cost after constructing the response laws |
|---|---|---|
| [Grouped](../fork/bank.hpp) | Each ordered pair, at most nine first replies | $O(R+L^2)$ |
| [Indexed](../fork/index.hpp) | Top four partners at each reachable baseline time | $O(R+LK)$ |
| [Two sweeps](../fork/envelope.hpp) | Prefix and suffix hulls of partner values | $O(R+L\log L)$ |
| [Short list](../fork/shortlist.hpp) | Both neighbors and the top eligible remote at the preview baseline | $O(R+L)$ |
| [Lazy index](../fork/lazy.hpp) | Extra rankings only when the bound leaves a competitive remote | $O(R+L(1+K'))$ |

$L$ counts gaps, $R$ counts raw supported replies summed over all tiles, $K$ counts distinct reachable baseline durations and $K'$ counts extra rankings actually requested. At most three addresses are excluded by a given pivot, so the first four suffice. All claims here refer to a one-dimensional bank with one candidate trajectory per gap.

The short list gives a bound on loss of completion probability. Normalize the delayed preview success to zero and certainty to one. Let $m$ be the highest mean distant value. The convex chord from $(0,m)$ to $(1,1)$ dominates every remote value. The single retained remote guarantees at least $\max(x,m)$. The maximum vertical difference is $m(1-m)$, at most a quarter. Rescaling and averaging gives the bound in Proposition 3. It can certify success even if two plans have different expected read counts.

The lazy index uses the same chord to preserve the other tie rules as well. If the fallback time remains unchanged, take the stored best eligible remote. If the time changes, compare the chord with the exact local choices. Prune a strict loss. A tie with stopping favors stopping because it spends less. Any unresolved tie with another purchase triggers a new ranking to resolve time and address. Build that ranking under the original preview, exclude the pivot and its two neighbors, then cache it for other branches at the same gap. [The comparison program](../fork/lazy.cpp) checks every action, including those on unrealized replies.

## Other access rights

A list with unrestricted forward skips can put the optimal first tile at its head. On a reply it can go directly to the chosen second tile. This represents every adaptive policy of depth two. It does not require computing a new permutation in response to the reply. With three or more requests the skipped addresses cannot be recovered. [The budget sweep](../fork/budget.cpp) searches all 120 permutations independently at every preview.

The [mean-allowance test](../fork/mean.cpp) uses the entire five-address tree. A fixed next purchase combines the child frontiers weighted by reply probability, then adds one unit of cost. Sorting the weighted increments by slope gives the frontier of this sum. Taking the upper concave hull over possible next purchases and stopping expresses randomization before the next observation. For a fixed order, maximize over orders at the preview. Permitting a separate order on each later reply would change the comparator. The two batch controls maximize over all 32 subsets before seeing any paid reply. The allowance is conditional on the free preview. It does not allow the controller to shift expected spending from one preview to another.

## Independent reconstruction

[rawcheck.py](../fork/rawcheck.py) receives trajectory coordinates and rebuilds the raw ray patterns, posterior supports, clocks and both two-request policies without the C++ planner. [line_check.py](../fork/line_check.py) uses a separate backward recurrence for all 11,760 three-station values. [check.py](../fork/check.py) checks the published results, including the two versions of the arm clock. The [experiment guide](../fork/README.md) describes the optional assets and commands.
