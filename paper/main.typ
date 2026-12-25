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
  #small[Technical preprint  ·  Version 1.0  ·  Self-published, not peer reviewed]
]
#v(2pt)
#block(inset:(x:10pt))[
  #set text(size:10.5pt)
  *Abstract.* A robot holding a cup may lose sight of an obstacle just before the next motion. If the controller can read only one tile from a depth archive, which tile could resolve the decision to move? DepLoom projects a stopping constraint onto visible historical rays and scores each tile by the current obstacle positions for which a possible reading would rule out every blocker. In a single-step bowl replay, the score recovers 58.07% of the waits that a full archive could resolve. A rule that counts resolvable path–time pairs and uses position coverage only to break ties recovers 56.34%. The two rules choose different tiles in just 9 of 366 observation groups. A second replay with two moving cartons exposes a dependence on timing. The position score outperforms one-step EC² at a 60 ms evaluation point but trails it across the full dispatch window. Both experiments measure decisions under a fixed read budget.
]
#fig(1,"selection","From the stopping constraint to one cached tile. At 59 ms only the 18 mm bowl center blocks the left step on the grid. A visible ray in B could exclude that center. The lower rows show two possible measurements and the resulting continuous-position checks.",w:100%)
= Introduction
A grasp changes what a camera can see. When the wrist hides the edge of a moving object, the current image may admit both a clear path and a collision. An earlier depth measurement can help, but the most recent frame may hide the same edge. Even a visible edge may be too far from the positions that matter for stopping.

We study a controller that must choose one historical tile before reading its depths. Two tiles can each resolve a left step at identical dispatch times, yet one may provide useful evidence for many more obstacle positions. DepLoom counts those positions at each path and dispatch time. We test whether that count should determine the first choice or merely break ties, and identify a case in which several rays must be interpreted together.

The read cap models a controller that can afford one transfer from a remote or compressed buffer before deciding. We separate the information carried by that transfer from the time it would take to retrieve it. The same recorded state can then expose how the preferred address changes with the request.

#pagebreak()
= Related work
*Historical depth and visibility.* NanoMap searches past 3D measurements for proximity queries.#cite(1) Lee et al. project points on candidate trajectories into earlier depth frames to find a visible view.#cite(2) Gilhuly et al. plan observations of occluded regions that matter for an intended trajectory,#cite(3) and Hu et al. steer the camera during mobile grasping.#cite(4) Here the camera poses and visibility masks are given. The selection problem arises because the next decision has a budget of one archived tile.

*Decision-directed sensing.* Athena schedules sensing and reuse around decision variables.#cite(5) EC² ranks tests by the expected weight of edges they cut between hypothesis classes.#cite(6) DIRECT extends decision-region reasoning to overlapping regions,#cite(7) while active edge evaluation chooses which costly graph edges to check.#cite(8) We compare the first EC² test under disjoint labels and equal tile costs. DepLoom instead counts the current positions for which at least one possible return settles a clearance check. For a nonempty tile the union below is a covering lower approximation.#cite(9) Our contribution is the construction of its sets from historical visibility, bounded motion and a particular stopping request, and an evaluation of what that choice of score changes.

= Selection before the read
== From possible returns to position coverage
Let $X$ contain the present obstacle positions compatible with the current image. Index a request by $d=(i,h)$, where $i$ denotes a candidate motion and $h$ the delay between exposure and dispatch. The subset $F_d subset.eq X$ satisfies the clearance margin through stopping under the motion model. We score only unresolved requests $D = {d: F_d != X}$. Positions in $X without F_d$ block the request.

A tile header lists its exposure time $-tau$ and visible rays. For each ray $r$ and possible bit $b$ (hit or background), let $A_(r,b)$ contain the current positions consistent with that bit. For a rail with speed bound $v$ and rendering function $g_r$, this gives
$ A_(r,b) = {x in X : exists y in Y, abs(y-x) <= v tau " and " g_r (y)=b}, $
where $Y$ is the admissible historical rail grid. We evaluate both outcomes from geometry. The archived depths remain unread. For each tile $q$ define
$ C_d (q) = union.big_(r in q, b in {0,1}: A_(r,b) subset.eq F_d) A_(r,b), quad
  Q(q) = sum_(d in D) abs(C_d (q)), quad T(q) = sum_(d in D) bold(1)[C_d (q) != emptyset]. $
An outcome contributes if all positions it admits clear the motion. The union counts a position once per request, even when several rays could resolve it. Each grid position receives unit weight irrespective of how many histories reach it. The score measures potential coverage, so a rare return can count as much as a frequent one.

== Tile selection and post-read verification
The per-ray rule maximizes $Q$. Our internal ablation, *Coverage on ties*, maximizes $T$ first and uses $Q$ only among its maximizers. Both prefer a more recent frame, then fewer visible rays and a fixed address order. If every score is zero, they skip the read. A disagreement therefore means that the per-ray rule gives up at least one supported path and time to cover more position–request pairs in total.

Once the address is fixed, the verifier keeps histories consistent with the entire measured tile. It releases the requested motion only when this set is nonempty and all remaining positions clear the margin. An inconsistent reading or any remaining blocker leads to a wait. The evaluation applies the same verifier to every selector.

#pagebreak()
= Single-obstacle replay
== Geometry and evaluation unit
A simulated arm carries a cup of radius 35 mm past a bowl of radius 46 mm on a rail 90 mm ahead. We use prescribed cup displacements from a MuJoCo kinematic fixture.#cite(10) For each left or right motion we sample both the cup at rest and in motion at 1 ms steps over 100 ms. The bowl can move up to 0.10 mm/ms. The shortest surface gap over reachable positions must exceed 1 mm. Dispatch ranges from 40 to 80 ms in integer steps.

The three exposures at $-80$, $-40$ and 0 ms admit 17,925 histories on a 1 mm rail grid from $-112$ to 112 mm, allowing 4 mm per interval. The two older frames each contain three strips. Rays spaced 4 mm apart intersect the bowl plane at a transverse offset of 45.25 mm. Each synthetic mask retains 16 mm blocks independently with probability 0.4. We use masks 64–191 and repeat the comparison on masks 192–319 with the same scene and histories.

For each mask and history, a selector chooses at most one tile for both paths and all 41 times. A *recoverable wait* is a path and time at which the current view requires waiting but all archived tiles together permit motion. Recovery divides the count of those waits resolved by one tile by their total, pooling counts before division. Histories in the same mask share geometry, and nearby times often share a decision.
#fig(2,"clearance","A sensitivity check for the background outcome in Figure 1. Shading marks five additional dispatch times, 55 through 59 ms, that pass the continuous-position test. Time sampling stays at 1 ms. The grid alone would admit later dispatches.",w:96%)
== A single ray can change the decision
In Figure 1 the current observation leaves four grid centers, 18 through 21 mm. At 59 ms only 18 mm blocks the left step. At the previous exposure this center would have been between 14 and 22 mm. The 14 mm ray intersects the bowl for centers within $sqrt(46^2-45.25^2) approx 8.27$ mm. A background return therefore rules out 18 mm. The remaining centers, 19 through 21 mm, contribute at each of ten dispatch times from 57 through 66 ms, giving tile B a score of 30.

The position grid can overestimate the gap. For the interval check we intersect each measured hit or miss constraint with the rail, propagate intervals by the speed bound and intersect them with the current observation. At 59 ms the two illustrated returns yield continuous-position lower bounds of 1.018 and 0.853 mm. At 60 ms the first bound falls to 0.988 mm, even though the grid gives 1.212 mm. Rechecking the original addresses from the first batch with continuous center intervals changes the denominator to 39,214,531 and yields 58.27% for the per-ray score and 54.89% for one-step EC².

#pagebreak()
= When does position coverage change the choice?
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
#fig(3,"recovery","First batch. Left, recovery under the one-tile cap. Right, within each matched pair the two addresses have identical supported path–time sets and equal ray counts. Bars compare broader with narrower position coverage. These pairs test the scoring mechanism separately from the tie ablation.")
*Where ranking matters.* In mask 68, view 16, the older C tile covers 82 path–time pairs and 1,052 position–request pairs. The newer A tile covers only 41 path–time pairs but 2,091 position–request pairs. It recovers 153,486 decisions against 56,640 for C. Across the first batch, all nine changed groups favor the full score in aggregate. They account for 53,899 read requests. For the 64 matched pairs from 57 masks in Figure 3, broader coverage wins 50 comparisons, loses 13 and ties once. Some pairs reuse histories. On the additional masks it wins 46 of 48 comparisons.

*Alternative objectives.* Edge coverage counts informative silhouette rays. One-step EC² assigns equal mass to compatible histories and labels each by its complete-archive decision profile. It minimizes expected residual cross-class edge weight. Per-ray recovery exceeds EC² by 3.14 pp in the first batch (95% interval $[1.23, 5.21]$ pp) and 1.88 pp in the additional batch ($[-0.54, 4.31]$ pp). Scoring complete tile patterns instead of single rays gives 58.86% and 60.90%. On the additional masks the per-ray score trails this joint score by 1.32 pp (paired difference $[-2.86,-0.13]$ pp). Maximizing expected recovery under the replay's exact uniform history prior reaches 60.10% and 62.29%.

#pagebreak()
#set par(leading: 0.55em, spacing: 0.76em)
= Moving cartons and dispatch timing
Two cartons approach the centerline at 0.10 mm/ms while the wrist obscures the rail. A requested step moves the cup 40 mm forward and 26 mm to one side in 200 ms, with a 2 mm reserve. Each older frame has an inner and outer tile on either side. With the direction known, the selector ranks tiles for that side. The two directions are evaluated separately from the same initial state.
#fig(4,"crossing","Counterfactual directions at 60 ms. For the left step, background at 84.25 mm narrows the current left carton distance from 110–115 to 114–115 mm on the grid. A right-side read leaves a possible obstruction. The right panel illustrates the overlap if the withheld step were executed.",w:85%)
We pair 4,941 histories per side by a fixed permutation for each of 40 cameras, three approach poses and eight sampling phases at 8 mm pitch. The two directions give 9,486,720 requests. At 60 ms, exact positions allow 5,754,240 motions and current depth permits 4,191,264. A full archive resolves 202,865 of the resulting 1,562,976 excess waits. The per-ray choice recovers 200,132, or *98.65% of recoverable waits and 12.80% of all excess waits*.
#tab(2,"The information available at selection changes the comparison. Read counts match after gating. With a single known direction and time, every positive tile covers one request, so the tie rule and per-ray score coincide by construction.",table(
 columns:(1fr,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),stroke:none,inset:(x:4pt,y:4pt),
 table.hline(stroke:0.8pt), [*Selection / evaluation*],[*Reads*],[*Eligible*],[*On ties*],[*Per ray*],[*EC²*],
 table.hline(stroke:0.45pt),
 [40–80 ms / 60 ms],[1,451,277],[202,865],[90.41%],[98.65%],[94.22%],
 [40–80 ms / pooled],[1,451,277],[8,374,287],[91.45%],[94.99%],[96.16%],
 [60 ms / 60 ms],[1,061,505],[202,865],[98.45%],[98.45%],[99.49%],
 table.hline(stroke:0.8pt)))
#fig(5,"dispatch","Changing lateral travel at 60 ms (A) and changing the evaluation time at 26 mm (B). Panel B holds the window-based choice fixed. Its steps reflect the discrete position grid. The final row of Table 2 ranks tiles again with the dispatch time known.",w:90%)

#pagebreak()
#set par(leading: 0.61em, spacing: 0.85em)
= Discussion
== Why the ranking reverses
A tile can distinguish many histories that lead to opposite decisions yet clear relatively few of the waits at a particular time. EC² rewards class separation, including evidence for waiting. The position score rewards possible evidence for motion, weighted by the number of distinct centers. Neither objective directly maximizes the count of recovered histories at a particular dispatch time.

Across the 41 dispatch times in the carton replay, EC² recovers 8,052,498 decisions and per-ray coverage recovers 7,954,732. The 60 ms advantage of 8,990 decisions for per-ray coverage occurs within just one part of that window. When both selectors know the exact time, the labels and the request set change. EC² then recovers 201,834 decisions and per-ray coverage recovers 199,726. In 35 groups the per-ray selector switches addresses, losing 1,550 recoveries and gaining 1,144. Skipped reads account for none of the net loss of 406. Against Coverage on ties the pooled gain is 3.54 pp, concentrated in two of the eight sampling phases. Five phases tie and one favors the tie rule. Ray placement is therefore an important variable in testing this mechanism.

== Evidence that requires several rays
*Proposition.* For a fixed tile with a common feasible history model, its per-ray coverage is at most its full-pattern coverage. To see this, take any position counted by a possible bit and a history realizing that bit. The complete pattern of this history admits the same position and only positions compatible with that bit. Its support is therefore also contained in the clear set. Taking the union over bits and summing over requests gives the bound.

The inequality can be strict. For mask 184, view 6, tile B at $-80$ ms, the view admits 96 current centers. No individual bit can remove every blocker. Whole patterns cover 93 centers at each of 41 times for one path, scoring 3,813 against zero. This fixed-tile bound leaves the realized recovery of different selected tiles unordered.

== Implications for manipulation
The strongest finding is that a small number of address changes account for a measurable gain over an already effective tie rule. The experiments assume known occlusion masks, rigid shapes and bounded rail motion. They measure model-based single-step recovery. A closed-loop evaluation should charge for visibility estimation, scoring and transfer, then compare on-time continuation and erroneous releases under matched conditions. Joint scoring is an essential control wherever the camera geometry permits efficient pattern enumeration.

#block(above:7pt)[#text(size:9.3pt)[*Availability and disclosure.* #link(repo)[The public artifact] contains replay inputs, runnable selectors and a separate verification program. Generative AI assisted coding, analysis and manuscript preparation.]]
#v(2pt)
#text(size:13pt,weight:"bold")[References]
#set par(leading:0.39em,spacing:0.48em,justify:false)
#set text(size:9.2pt)
#let refitem(k,url,body) = block(above: 3pt, below: 3pt, grid(columns:(2.12em,1fr),[\[#k\]],link(url,body)))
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
