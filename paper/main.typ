#let title = "DepLoom: Selecting One Cached Depth Tile Under Occlusion"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#set document(title: title, author: "MASHIRO MAO", keywords: ("robotics", "active perception", "depth retrieval", "motion planning"))
#set text(font: "Libertinus Serif", size: 11pt, lang: "en")
#set par(justify: true, leading: 0.63em, spacing: 0.88em)
#let small(body) = text(size: 9pt, fill: rgb("39414a"), body)
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
 header: context [#small[DepLoom #h(1fr) Robotics preprint   /   December 2026] #v(-4pt) #line(length: 100%, stroke: 0.45pt + gray)],
 footer: context [#small[#link(repo)[github.com/Sheldon2233/DepLoom] #h(1fr) #counter(page).display("1 / 1", both: true)]])
#set heading(numbering: "1.1")
#show heading.where(level:1): it => block(above: 13pt, below: 8pt, text(size: 15pt, weight: "bold")[#counter(heading).display() #h(0.45em) #it.body])
#show heading.where(level:2): it => block(above: 11pt, below: 6pt, text(size: 12pt, weight: "bold")[#counter(heading).display() #h(0.4em) #it.body])
#let fig(n,id,cap,w:100%) = block(breakable:false,above: 10pt, below: 10pt)[
  #align(center,image("../figures/"+id+".pdf",width:w,alt:cap))
  #v(-1pt)
  #set par(leading: 0.45em)
  #text(size: 9.8pt)[*Figure #n.* #cap]
]
#let tab(n,cap,body) = block(breakable:false,above:9pt,below:10pt)[
  #text(size:9.8pt)[*Table #n.* #cap]
  #v(-2pt)
  #set text(size:10pt)
  #body
]
#let cite(..ks) = super(text(size:8pt,"["+ks.pos().map(str).join(", ")+"]"))
#align(center)[
  #text(size: 21pt, weight:"bold")[DepLoom: Selecting One Cached Depth Tile \ Under Occlusion]
  #v(3pt)
  #text(size:12pt)[MASHIRO MAO]
  #v(-2pt)
  #small[Technical preprint  ·  Version 1.1  ·  Self-published, not peer reviewed]
]
#v(2pt)
#block(inset:(x:10pt))[
  #set text(size:10.5pt)
  *Abstract.* When a wrist occludes a moving obstacle, one earlier depth reading may resolve whether the arm can continue. Which tile should it read if only one transfer is available? DepLoom ranks tiles by the obstacle positions for which a possible single-ray return would rule out every blocker on a requested path. The controller then checks the motion against the entire measured tile. In a bowl replay, this rule recovers 58.07% of the waits resolvable from the full archive. Using position coverage only to break ties recovers 56.34%. The difference comes from 9 of 366 observation groups. We derive a condition for joint patterns to add evidence and find such gains for 154 of 2,104 bowl candidates. In a two-carton replay, per-ray scoring leads one-step EC² at 59–78 ms but trails it by 1.17 percentage points over all 41 dispatch times.
]
#fig(1,"selection","From the stopping constraint to one cached tile. At 59 ms only the 18 mm bowl center blocks the left step on the grid. A visible ray in B could exclude that center. The lower rows show two possible measurements and the resulting continuous-position checks.",w:100%)
= Introduction
A grasp changes what a camera can see. When the wrist hides the edge of a moving object, the current image may admit both a clear path and a collision. An earlier depth measurement can help, but the most recent frame may hide the same edge. Even a visible edge may be too far from the positions that matter for stopping.

We study a controller that must choose one historical tile before reading its depths. Two tiles can each resolve a left step at identical dispatch times, yet one may provide useful evidence for many more obstacle positions. DepLoom counts those positions at each path and dispatch time. We test whether that count should determine the first choice or merely break ties, and identify a case in which several rays must be interpreted together.

The one-tile budget models a single transfer from a remote or compressed buffer. Holding the scene fixed isolates the information gained from alternative transfers. We examine the decisions on which the rules disagree and the cases in which useful evidence requires several rays.

#pagebreak()
= Related work
*Historical depth and visibility.* NanoMap searches past 3D measurements for proximity queries.#cite(1) Lee et al. project points on candidate trajectories into earlier depth frames to find a visible view.#cite(2) Gilhuly et al. plan observations of occluded regions that matter for an intended trajectory,#cite(3) and Hu et al. steer the camera during mobile grasping.#cite(4) Here the camera poses and visibility masks are given. The selection problem arises because the next decision has a budget of one archived tile.

*Decision-directed sensing.* Athena schedules sensing and reuse around decision variables.#cite(5) EC² ranks tests by the expected weight of edges they cut between hypothesis classes.#cite(6) DIRECT extends decision-region reasoning to overlapping regions,#cite(7) while active edge evaluation chooses which costly graph edges to check.#cite(8) We compare the first EC² test under disjoint labels and equal tile costs. DepLoom instead counts the current positions for which a possible return rules out all blockers. For a nonempty tile, the possible readings induce a cover of the current position set. Taking the union of those supports contained in the clear set gives a covering lower approximation.#cite(9) Our contribution is the construction of its sets from historical visibility, bounded motion and a particular stopping request, and an evaluation of what that choice of score changes.

= Selection before the read
== From possible returns to position coverage
Let $X$ contain the present obstacle positions compatible with the current image. Index a request by $d=(i,h)$, where $i$ denotes a candidate motion and $h$ the delay between exposure and dispatch. The subset $F_d subset.eq X$ satisfies the clearance margin through stopping under the motion model. We score only unresolved requests $D = {d: F_d != X}$. Positions in $X without F_d$ block the request.

A tile header lists its exposure time $-tau$ and visible rays. For each ray $r$ and possible bit $b$ (hit or background), let $A_(r,b)$ contain the current positions consistent with that bit. For a rail with speed bound $v$ and rendering function $g_r$, this gives
$ A_(r,b) = {x in X : exists y in Y, abs(y-x) <= v tau " and " g_r (y)=b}, $
where $Y$ is the historical grid at that exposure. A ray at transverse offset $a$ and rail coordinate $s$ hits the bowl when $a^2+(s-y)^2 <= 46^2$ in squared millimeters. We evaluate both outcomes from geometry. The archived depths remain unread. For each tile $q$ define
$ C_d (q) = union.big_(r in q, b in {0,1}: A_(r,b) subset.eq F_d) A_(r,b), quad
  Q(q) = sum_(d in D) abs(C_d (q)), quad T(q) = sum_(d in D) bold(1)[C_d (q) != emptyset]. $
An outcome contributes if all positions it admits clear the motion. The union counts a position once per request, even when several rays could resolve it. Each grid position receives unit weight irrespective of how many histories reach it. The score measures potential coverage, so a rare return can count as much as a frequent one.

== Tile selection and post-read verification
The per-ray rule maximizes $Q$. Our internal ablation, *Coverage on ties*, maximizes $T$ first and uses $Q$ only among its maximizers. Both prefer a more recent frame, then fewer visible rays and a fixed address order. If every score is zero, they skip the read. A different per-ray choice must cover fewer path–time pairs. It can have a higher $Q$ or tie on $Q$ and win by the address order. In all 14 changed groups across the two bowl batches, $Q$ strictly increases.

Once the address is fixed, the verifier keeps histories consistent with the entire measured tile. It releases the requested motion only when this set is nonempty and all remaining positions clear the margin. An inconsistent reading or any remaining blocker leads to a wait. Each selector uses this same verifier. A tile may contain many useful rays. As each tile costs one read, we also compare methods at equal numbers of visible samples.

#pagebreak()
= Single-obstacle replay
== Geometry and evaluation unit
A simulated arm carries a cup of radius 35 mm past a bowl of radius 46 mm on a rail 90 mm ahead. We use prescribed cup displacements from a MuJoCo kinematic fixture.#cite(10) For each left or right motion we sample both the cup at rest and in motion at 1 ms steps over 100 ms. The bowl can move up to 0.10 mm/ms. For each motion sample $u$ with cup displacement $(a_u,b_u)$, the worst-case center separation for present bowl center $x$ is
$ sqrt((90-a_u)^2+max(0,abs(x-b_u)-0.10(h+u))^2). $
This distance must exceed 82 mm, including a 1 mm surface margin. The stationary cup stays 90 mm from the rail. Dispatch ranges from 40 to 80 ms in integer steps.

The three exposures at $-80$, $-40$ and 0 ms admit 17,925 histories on a 1 mm rail grid from $-112$ to 112 mm, allowing 4 mm per interval. The two older frames each contain three strips. Rays spaced 4 mm apart intersect the bowl plane at a transverse offset of 45.25 mm. Each synthetic mask retains 16 mm blocks independently with probability 0.4. We use masks 64–191 and repeat the comparison on masks 192–319 with the same scene and histories.

For each mask and history, a selector chooses at most one tile for both paths and all 41 times. A *recoverable wait* is a path and time at which the current view requires waiting but all archived tiles together permit motion. Recovery divides the count of those waits resolved by one tile by their total, pooling counts before division. Histories in the same mask share geometry, and nearby times often share a decision.
#fig(2,"clearance","A sensitivity check for the background outcome in Figure 1. Shading marks five additional dispatch times, 55 through 59 ms, that pass the continuous-position test. Time sampling stays at 1 ms. The grid alone would admit later dispatches.",w:88%)
== A single ray can change the decision
In Figure 1 the current observation leaves four grid centers, 18 through 21 mm. At 59 ms only 18 mm blocks the left step. At the previous exposure this center would have been between 14 and 22 mm. The 14 mm ray intersects the bowl for centers within $sqrt(46^2-45.25^2) approx 8.27$ mm. A background return therefore rules out 18 mm. The remaining centers, 19 through 21 mm, contribute at each of ten dispatch times from 57 through 66 ms, giving tile B a score of 30.

A position grid can overestimate the gap. For the interval check we intersect each measured hit or miss constraint with the rail, propagate intervals by the speed bound and intersect them with the current observation. At 59 ms the two illustrated returns yield continuous-position lower bounds of 1.018 and 0.853 mm. At 60 ms the first bound falls to 0.988 mm, even though the grid gives 1.212 mm. Rechecking the original addresses from the first batch with continuous center intervals changes the denominator to 39,214,531 and yields 58.27% for the per-ray score and 54.89% for one-step EC².

#pagebreak()
= Position coverage and tile selection
A path–time count alone recovers 36.07% in the first batch. Giving position coverage just the tie-breaking role raises that figure to 56.34%. This comparison isolates the harder question of whether the ranking should sometimes sacrifice path–time coverage. The full score recovers 22,961,427 of 39,543,751 eligible decisions, a net gain of 682,014 over the tie rule.

#tab(1,"Recovery against Coverage on ties. Differences in percentage points (pp) use unrounded counts. Brackets show paired 95% percentile intervals. The last column counts changed choices among observation groups with a read. Equal rays uses the first batch.",table(
 columns:(1fr,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),stroke:none,inset:(x:4pt,y:4pt),
 table.hline(stroke:0.8pt), [*Mask set*],[*Eligible*],[*On ties*],[*Per ray*],[*Difference (pp)*],[*Changed*],
 table.hline(stroke:0.45pt),
 [First 128],[39,543,751],[56.34%],[58.07%],[+1.72 \[0.66, 3.04\]],[9 / 366],
 [Additional 128],[38,126,824],[58.39%],[59.57%],[+1.18 \[0.23, 2.44\]],[5 / 354],
 [Equal rays],[30,119,011],[48.96%],[52.01%],[+3.05 \[1.46, 4.93\]],[15 / 223],
 table.hline(stroke:0.8pt)))
In each batch we resample 128 whole masks, keeping methods paired, with replacement 20,000 times and recompute each pooled difference. The intervals describe mask variation within this geometry. The tie ablation and the extension to the second batch are retrospective. In the first batch both rules read 1,028,069 tiles, with 15,686,928 visible rays for the full score and 15,530,580 for the tie rule. The equal-ray control thins each nonempty historical tile to the smallest count in its mask using evenly spaced index bins. Recomputing the full reference after thinning gives each selector 981,737 reads and 4,041,896 rays.
#fig(3,"recovery","First batch. Left, recovery under the one-tile cap. Right, within each matched pair the two addresses have identical supported path–time sets and equal ray counts. Bars compare recovery on those shared pairs only, with the broader tile minus the narrower one. This diagnostic is separate from the tie ablation.")
*Where ranking matters.* Section 7 examines one changed view and separates single-ray from joint evidence. Across the first batch, all nine changed groups favor the full score in aggregate. They account for 53,899 read requests. For the 64 matched pairs from 57 masks in Figure 3, broader coverage wins 50 comparisons, loses 13 and ties once. Some pairs reuse histories. On the additional masks it wins 46 of 48 comparisons.

*Alternative objectives.* Edge coverage counts informative silhouette rays. One-step EC² assigns equal mass to compatible histories and labels each by its complete-archive decision profile. For predicted tile pattern $z$, let $n_z$ be its history count and $n_(z,c)$ the count with class $c$. At equal tile costs the first EC² test minimizes the expected residual cross-class edge weight, proportional to
$ sum_z n_z (n_z^2 - sum_c n_(z,c)^2). $
This is the disjoint-label comparison. DIRECT with overlapping decision regions is a separate sequential problem. Per-ray recovery exceeds EC² by 3.14 pp in the first batch (95% interval $[1.23, 5.21]$ pp) and 1.88 pp in the additional batch ($[-0.54, 4.31]$ pp). Scoring complete tile patterns instead of single rays gives 58.86% and 60.90%. On the additional masks the per-ray score trails this joint score by 1.32 pp (paired difference $[-2.86,-0.13]$ pp). Maximizing expected recovery under the replay's exact uniform history prior reaches 60.10% and 62.29%.

#pagebreak()
#set par(leading: 0.55em, spacing: 0.76em)
= Moving cartons and dispatch timing
Two cartons approach the centerline at 0.10 mm/ms while the wrist obscures the rail. A requested step moves the cup 40 mm forward and 26 mm to one side in 200 ms, with a 2 mm reserve. Each older frame has an inner and outer tile on either side. With the direction known, the selector ranks tiles for that side. We evaluate both directions from the same initial state. Each carton starts 90–150 mm from the centerline. Its two preceding 40 ms displacements each range from $-4$ to 4 mm.
#fig(4,"crossing","Counterfactual directions at 60 ms. For the left step, background at 84.25 mm narrows the current left carton distance from 110–115 to 114–115 mm on the grid. A right-side read leaves a possible obstruction. The right panel illustrates the overlap if the withheld step were executed.",w:82%)
We pair 4,941 histories per side by a fixed permutation for each of 40 cameras, three approach poses and eight sampling phases at 8 mm pitch. The two directions give 9,486,720 requests. At 60 ms, exact positions allow 5,754,240 motions and current depth permits 4,191,264. A full archive resolves 202,865 of the resulting 1,562,976 excess waits. The per-ray choice recovers 200,132, or *98.65% of recoverable waits and 12.80% of all excess waits*.
#tab(2,"The information available at selection changes the comparison. EC² skips reads for uniform labels. Its read counts then match the per-ray rule. With a single known direction and time, every positive tile covers one request, so the tie rule and per-ray score coincide by construction.",table(
 columns:(1fr,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),stroke:none,inset:(x:4pt,y:4pt),
 table.hline(stroke:0.8pt), [*Selection / evaluation*],[*Reads*],[*Eligible*],[*On ties*],[*Per ray*],[*EC²*],
 table.hline(stroke:0.45pt),
 [40–80 ms / 60 ms],[1,451,277],[202,865],[90.41%],[98.65%],[94.22%],
 [40–80 ms / pooled],[1,451,277],[8,374,287],[91.45%],[94.99%],[96.16%],
 [60 ms / 60 ms],[1,061,505],[202,865],[98.45%],[98.45%],[99.49%],
 table.hline(stroke:0.8pt)))
#fig(5,"dispatch","Changing lateral travel at 60 ms (A) and changing the evaluation time at 26 mm (B). Panel B holds the window-based choice fixed. Its steps reflect the discrete position grid. The final row of Table 2 ranks tiles again with the dispatch time known.",w:88%)

#pagebreak()
#set par(leading: 0.60em, spacing: 0.82em)
= Evidence in the groups that change tiles
== A change of address under the same observation
Consider mask 68, view 16. Eighty possible bowl centers give the same current image. They admit 6,330 histories, each evaluated for two paths and 41 delays. Of those decisions, 245,133 are recoverable waits. Table 3 separates the geometric scores available before the read from the recoveries measured afterwards.

#tab(3,"All six candidates for this observation. T counts supported path–time pairs and Q counts position–request pairs. The last column evaluates each candidate in a separate replay at the same one-tile budget.",table(
 columns:(auto,auto,auto,auto,auto,1fr),align:(left,right,right,right,right,right),stroke:none,inset:(x:6pt,y:4pt),
 table.hline(stroke:0.8pt), [*Tile*],[*Rays*],[$T$],[$Q$],[*Selected by*],[*Recovered*],
 table.hline(stroke:0.45pt),
 [A, −40 ms],[10],[41],[2,091],[Per ray],[153,486],
 [B, −40 ms],[4],[41],[492],[],[28,782],
 [C, −40 ms],[10],[17],[136],[],[5,508],
 [A, −80 ms],[18],[41],[2,091],[One-step EC²],[157,563],
 [B, −80 ms],[10],[41],[656],[],[26,568],
 [C, −80 ms],[12],[82],[1,052],[Coverage on ties],[56,640],
 table.hline(stroke:0.8pt)))
The older C tile covers all 82 requests. Either A tile covers only 41, yet supports more positions across those requests. Recency breaks the tie between the two A tiles. The newer A tile recovers 96,846 more decisions than the older C tile. The older A tile recovers another 4,077 despite having the same $Q$ as the newer one.

A group average conceals the consequences of a particular read. At 60 ms, consider a bowl that stayed at $-48$ mm. Reading the newer A tile leaves 12 centers and clears a right step. The older C tile leaves 70 and requires waiting. For a stationary bowl at 108 mm, a left step reverses the comparison. C leaves ten centers and clears the step, while A leaves 47 and the step remains blocked. These two histories have the same current signature.

== Single-ray and joint evidence after selection
We revisit every group in which the two coverage rules chose different tiles. For each recovered decision, we ask whether any one of the measured bits would have sufficed on its own. If so, we count the decision once in the single-ray column. The remaining recoveries require multiple bits. Both selectors always verify the whole tile.

#tab(4,"Retrospective breakdown within changed groups. The last three columns count history–path–time decisions. Each difference is the net change between selectors in the corresponding column.",table(
 columns:(auto,1fr,auto,auto,auto),align:(left,left,right,right,right),stroke:none,inset:(x:4pt,y:4.2pt),
 table.hline(stroke:0.8pt), [*Masks*],[*Selector*],[*Single ray*],[*Joint only*],[*Total*],
 table.hline(stroke:0.45pt),
 [First 128],[Per ray],[1,192,444],[19,704],[1,212,148],
 [9 changes],[Coverage on ties],[530,134],[0],[530,134],
 [],[Difference],[+662,310],[+19,704],[+682,014],
 table.hline(stroke:0.35pt),
 [Additional 128],[Per ray],[853,730],[4,410],[858,140],
 [5 changes],[Coverage on ties],[407,104],[0],[407,104],
 [],[Difference],[+446,626],[+4,410],[+451,036],
 table.hline(stroke:0.8pt)))
Single-ray evidence accounts for 97.11% and 99.02% of the respective net gains. The denominator for each percentage is the difference in total recoveries between the two rules. A decision may move from one evidence category to the other when the selected tile changes. Table 4 therefore describes the balance of evidence after selection. Table 1 uses all recoverable waits, including groups in which both selectors chose the same tile.

#pagebreak()
= Dispatch time and the frequency of useful returns
== Position coverage and return frequency at 60 ms
In the carton replay, knowing the exact delay changes which positions count. Consider camera 4, phase 0, an approach offset of $-12$ mm and a right step in view 2. The current image permits center distances of 112 through 119 mm from the centerline. Each distance admits 81 histories, formed by two independent integer displacements from $-4$ to 4 mm. At 60 ms the center must be at least 114 mm away for the cup to clear the carton.

The outer tile at $-40$ ms has a visible ray at 152.25 mm. A hit requires a past center of at least 120 mm, hence a present center of at least 116 mm. This outcome is possible at four current centers. It occurs in 9, 18, 27 and 36 histories at those centers, for 90 recoveries.

The inner tile at $-80$ ms has a visible ray at 88.25 mm. Within this group's reachable range, background requires a past center of at least 122 mm. The longer lag admits six current centers from 114 through 119 mm. Only 1, 3, 6, 10, 15 and 21 histories at those centers produce this return. The full read recovers 56 waits. In this group the indicated bit in each tile yields exactly the same decision as that tile’s full pattern at 60 ms.

#block(breakable:false,above:8pt,below:9pt)[
 #image("../figures/timing.svg",width:100%,alt:"Outer tile recovers 90 and inner tile 56. Differences relative to EC² change sign across the dispatch window.")
 #v(2pt)
 #set par(leading:0.45em)
 #text(size:9.8pt)[*Figure 6.* A. Recoveries among 81 histories at each center in one observation group. The full archive resolves 106 waits. B. Across all groups at 26 mm, window-based choices favor per-ray scoring at 59–78 ms and EC² elsewhere. Bar widths count sampled times. Each height uses that time's recoverable waits.]
]
The window scores are 128 for the outer tile and 120 for the inner tile. Restricting attention to 60 ms reverses their order, four against six. A larger set of possible positions need not carry more probability under the history model. Across the 35 groups that switch tiles, both rankings have unique winners. The switch loses 1,550 recoveries and gains 1,144. The 389,772 additional skips involve zero recoverable waits at 60 ms.

== Evaluation across the dispatch window
The first row of Table 2 evaluates the window-based choices at 60 ms. Per-ray scoring recovers 8,990 more waits than one-step EC². At each time from 40 to 48 ms, it recovers 18,684 fewer. Pooling all 41 times gives 7,954,732 versus 8,052,498 recoveries, a deficit of 97,766. When both methods know the delay in advance, EC² recovers 201,834 waits against 199,726 for per-ray scoring.

Against Coverage on ties the pooled advantage is 3.54 pp. Of the eight sampling phases, two favor the per-ray rule, five tie and one favors the ablation. At 4 mm pitch, per-ray and EC² recovery coincide. The pooled differences at 12 and 16 mm favor EC². Each pitch changes the evidence and the full-archive denominator.

#pagebreak()
= Joint evidence in a single tile
== A criterion for strict inclusion
Fix a tile and an unresolved request $d$. Write $P_x$ for the set of whole-tile patterns that feasible histories ending at position $x$ can produce. Let $B_d$ collect patterns from all blocking positions. For each ray, project $B_d$ onto that coordinate and take the Cartesian product of the projected sets,
$ B_d = union.big_(x in X without F_d) P_x , quad H_d = product_(r in q) pi_r (B_d). $
In this product the bits may come from different blocking histories. A joint check requires one history consistent with every bit.

*Proposition.* Joint scoring covers $x$ exactly when $P_x without B_d != emptyset$. Per-ray scoring covers $x$ exactly when $P_x without H_d != emptyset$. For the same tile and weights, the joint score is at least as large as the per-ray score.

*Proof.* A complete pattern rules out every blocker if it lies outside $B_d$. A single bit does so if it lies outside the projection of $B_d$ for its ray. A pattern contains such a bit precisely when it lies outside $H_d$. Every blocking pattern lies in the product of its projections. Thus $B_d subset.eq H_d$, which gives the bound after summing positions and requests. $square$

For a given position and request, joint scoring alone covers the position when $P_x subset.eq H_d$ but at least one pattern in $P_x$ lies outside $B_d$. For mask 184, view 6, consider the candidate B tile at $-80$ ms. At 60 ms, centers $-9$, $-8$ and $-7$ mm block the left step. Each individual background reading admits all three.

Take the middle blocker, $-8$ mm. At the earlier exposure its center could have been anywhere from $-16$ to 0 mm. A center at 0 mm explains background at $-10$ mm. A center at $-16$ mm explains background at $-6$ mm. No center in that interval explains both. The same test excludes the other two blockers. This candidate scores zero per ray. Joint patterns support 93 centers across 41 times, giving 3,813 position–request pairs. In a separate replay of this tile, the all-background pattern occurs in 7,383 histories and resolves 302,703 decisions.

#tab(5,"Candidate-level comparison of pre-read support in groups that trigger a read. Each address counts once per observation group. The last column is a subset of the preceding one.",table(
 columns:(1fr,auto,auto,auto,auto),align:(left,right,right,right,right),stroke:none,inset:(x:4pt,y:4pt),
 table.hline(stroke:0.8pt), [*Scene*],[*Groups*],[*Candidates*],[*Joint adds support*],[*Of these, $Q=0$*],
 table.hline(stroke:0.45pt),
 [Bowl, first],[366],[2,104],[154],[58],
 [Bowl, additional],[354],[2,023],[166],[62],
 [Cartons, 8 mm],[1,627],[5,992],[0],[0],
 table.hline(stroke:0.8pt)))
The bound compares potential coverage at a fixed address. Different maximizers can still yield different numbers of recovered histories. In the carton fixture, all 9,874 candidates in groups with a nonconstant clearance profile and an available address have identical support under both rules, including groups that skip the read.

== Implications for a controller
A controller can test this distinction offline on its own camera geometry. For each possible current view it can compare the per-ray and joint sets before selecting a scoring rule. In the carton replay both scores select the same address under a common tie order. In the first bowl batch, 58 candidates with zero per-ray support have positive joint support. In four observation groups, a zero-score tile actually recovers more waits than the selected tile. Such cases identify views where the extra cost of joint enumeration warrants measurement.

#pagebreak()
= Discussion and conclusions
Position coverage changes a one-tile decision when the number of path–time pairs favors a tile that resolves relatively few current positions. Most of the gain over a plain path–time count in the first bowl batch comes from using position coverage to break ties. Giving position coverage priority adds another 1.72 percentage points, concentrated in nine observation groups. The second batch shows the same pattern under new masks. The carton study identifies a different constraint. A possible return can be rare, so the preferred tile can change when dispatch time or the history distribution changes.

*Computational cost.* The replay gives each selector the same upper bound of one tile per query. In a separate CPU measurement on 222 carton cases with inputs in memory, median ranking times were 21.017 µs for the per-ray rule, 20.383 µs for joint scoring and 26.017 µs for one-step EC². This measurement excludes constructing the support sets and classes, reading a tile and commanding the arm. The choice between per-ray and joint scoring depends on those costs as well as on the support difference in Table 5.

*Transfer to manipulation.* The experiments use calibrated visibility masks, known rigid geometry, bounded rail motion and discrete sample times. If several objects can explain the same return, the verifier must retain each feasible explanation. A useful closed-loop test would vary calibration and motion error, record retrieval and verification time, and compare on-time continuation, erroneous releases and completed placements under matched deadlines. The single-step results identify the observations on which the ranking changes and supply concrete cases to test in that setting.

#v(2pt)
#text(size:13pt,weight:"bold")[Reproduction and version history]
#v(-1pt)
The #link(repo+"/releases/tag/v1.0")[first public version] reports the two replay studies. Version 1.1 adds the changed-group breakdown, the timing example and the support comparison using the same inputs and selectors. The #link(repo+"/tree/v1.1")[versioned repository] includes frozen motion and visibility inputs, editable figures, numerical tables and independent checks. The simulation images use MuJoCo Menagerie models credited in the repository.

#block(above:5pt)[#text(size:9.5pt)[*Disclosure.* Generative AI assisted coding, analysis and manuscript preparation.]]
#v(2pt)
#text(size:13pt,weight:"bold")[References]
#set par(leading:0.44em,spacing:0.52em,justify:false)
#set text(size:9.6pt)
#let refitem(k,url,body) = block(above: 4pt, below: 4pt, grid(columns:(2.12em,1fr),[\[#k\]],link(url,body)))
#refitem(1,"https://doi.org/10.1109/ICRA.2018.8463195")[P. R. Florence et al. NanoMap: Fast, uncertainty-aware proximity queries with lazy search over local 3D data. _ICRA_, 2018.]
#refitem(2,"https://arxiv.org/abs/2411.04326")[J. Lee et al. Rapid quadrotor navigation in diverse environments using an onboard depth camera. _SSRR_, 2024.]
#refitem(3,"https://doi.org/10.1109/ICRA46639.2022.9811994")[B. Gilhuly et al. Looking for trouble: Informative planning for safe trajectories with occlusions. _ICRA_, 2022.]
#refitem(4,"https://arxiv.org/abs/2605.02487")[T. Hu, A. Xiao, D. Hsu and H. Zhang. Visibility-aware mobile grasping in dynamic environments. arXiv:2605.02487, 2026.]
#refitem(5,"https://doi.org/10.3390/jsan7010005")[J. Lee et al. Athena: Towards decision-centric anticipatory sensor information delivery. _JSAN_ 7(1), 5, 2018.]
#refitem(6,"https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html")[D. Golovin, A. Krause and D. Ray. Near-optimal Bayesian active learning with noisy observations. _NeurIPS_, 2010.]
#refitem(7,"https://doi.org/10.1609/aaai.v29i1.9694")[Y. Chen et al. Submodular surrogates for value of information. _AAAI_, 2015.]
#refitem(8,"https://doi.org/10.24963/ijcai.2018/679")[S. Choudhury, S. Srinivasa and S. Scherer. Bayesian active edge evaluation on expensive graphs. _IJCAI_, 2018.]
#refitem(9,"https://doi.org/10.1186/s40064-016-2670-y")[S. Safari and M. R. Hooshmandasl. On twelve types of covering-based rough sets. _SpringerPlus_ 5, 1003, 2016.]
#refitem(10,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
