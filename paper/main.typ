#let title = "DepLoom: Choosing Two Cached Depth Tiles for Deadline-Constrained Transfers"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#set document(title: title, author: "MASHIRO MAO", keywords: ("robotics", "active perception", "depth history retrieval", "motion planning", "value of information", "adaptive sensing", "adaptivity gap", "occlusion"))
#set text(font: "Libertinus Serif", size: 11.3pt, lang: "en")
#set par(justify: true, leading: 0.71em, spacing: 0.95em)
#let small(body) = text(size: 9pt, fill: rgb("39414a"), body)
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
 header: context [#small[DepLoom #h(1fr) Robotics preprint   /   v1.4   /   December 2026] #v(-4pt) #line(length: 100%, stroke: 0.45pt + gray)],
 footer: context [#small[#link(repo)[github.com/Sheldon2233/DepLoom] #h(1fr) #counter(page).display("1 / 1", both: true)]])
#set heading(numbering: "1.1")
#show heading.where(level:1): it => block(above: 13pt, below: 8pt, text(size: 15pt, weight: "bold")[#counter(heading).display() #h(0.45em) #it.body])
#show heading.where(level:2): it => block(above: 11pt, below: 6pt, text(size: 12pt, weight: "bold")[#counter(heading).display() #h(0.4em) #it.body])
#let tab(n,cap,body) = block(breakable:false,above:9pt,below:10pt)[
  #text(size:9.8pt)[*Table #n.* #cap]
  #v(-2pt)
  #set text(size:10pt)
  #body
]
#let cite(..ks) = super(typographic:false, size:0.72em, "["+ks.pos().map(str).join(", ")+"]")
#set math.equation(numbering:"(1)")
#let draw(n,id,cap,w:100%) = block(breakable:false,above:9pt,below:9pt)[
  #align(center,image("../figures/"+id+".svg",width:w,alt:cap))
  #v(-2pt)
  #set par(leading:0.45em)
  #text(size:9.7pt)[*Figure #n.* #cap]
]
#let results(n,cap,h,rows,sz:10pt)=tab(n,cap,[
 #set text(size:sz)
 #table(columns:(1fr,)+((auto,)*(h.len()-1)),align:(x,y)=>if x==0 {left} else {right},stroke:none,inset:(x:4pt,y:3.2pt),
    table.hline(stroke:0.85pt),..h.map(x=>strong(x)),table.hline(stroke:0.45pt),
    ..rows.flatten(),table.hline(stroke:0.85pt))
])
#let headingtitle = [DepLoom: Choosing Two Cached Depth Tiles \ for Deadline-Constrained Transfers]
#align(center)[
 #text(size:20pt,weight:"bold",headingtitle)
 #v(4pt)
 *MASHIRO MAO* #h(1em) #small[Independent research #h(1em) #link(repo)[Code and paired traces]]
]
#v(4pt)
#block(inset:(x:5mm))[
 #set text(size:10.65pt)
 #set par(leading:0.55em)
 *Abstract.* A robot can take a clear detour now or spend two reads of cached depth to find a shorter passage. A useful first read may leave every shortcut closed. When two gaps share a moving obstacle, its past position can determine which neighbor is worth querying next. We compare a policy that plans both requests jointly with the best ordered pair chosen from the same preview. Both can stop after either reply. We characterize when adaptation helps, derive a sharp bound as a function of fixed-policy success and give an exact search. A fixed list with free skips matches the adaptive optimum. On two simulated transfer panels, adaptive selection raises expected on-time completion by 2.49 and 2.69 percentage points. On a separate planar arm model, it raises completion from 55.80% to 59.48%. Capping expected reads at the fixed policy’s level for each preview retains 1.73 points. Changing only the second address while preserving the first and the stop decisions gains less than 0.001 points. Restricting second requests to neighbors comes within 0.15 points of full search. The advantage depends on the motion constraint and the access budget. Allowing a fast lift reduces it to 0.06 points.
]
#small[*Keywords* #h(0.4em) Active perception, depth history retrieval, motion planning under uncertainty, adaptivity gap.]
#draw(1,"fork/branch","A shared obstacle directs the next query. The preview in B hides all five bands. A return at address 2 narrows the current position of the middle slider. The two rows of C show different histories with the same preview. In D, the lower history gives both policies the same 64 ms dispatch time. Retrieving tiles 2 and 3 opens a shorter crossing. The renders show the simulated scene during replay.")
= Introduction
A transfer can miss its deadline even when a clear route is available. An arm moving a part across a row of sliding fixtures can go around the row, but a downstream operation still needs time. A short crossing may leave enough time for both operations. Current depth can be sparse or occluded, and fetching earlier dense measurements takes time of its own.

A row of sliding fixtures gives this choice a useful structure. Each internal passage depends on two obstacles. An observation of one obstacle can rule out the passage on its left while keeping the one on its right viable. The expected value of that observation depends on which second measurement the interface will allow.
#pagebreak()

Remote sensing can pay even when a known path is available.#cite(1) In Figure 1, neither endpoint of a narrow passage is known well enough to allow entry. A controller that prices only the next opening can dismiss every request. A two-request plan can select the common endpoint first, then inspect whichever of the two neighboring gaps is still promising.

A fixed policy can choose an optimal pair from the preview, stop on an unfavorable return and replan the motion after each read. An adaptive policy has one additional freedom. It can condition the second address on the first reply. This freedom also changes which first address is worth buying. We ask how much it improves the probability of finishing the whole transfer on time.

== Separating retrieval from visit order
An earlier four-visit benchmark combined visit ordering, waiting and retrieval. Across 98,304 paired routes, completion increased from 39,646 to 45,067. Changing visit order first accounted for 4,764 of the 5,421 additional completions. Waiting added 380 and the final joint decision added 277. These increments depend on the order of the interventions. On fresh routes, a 0.055 gate calibrated to development read counts trailed by 28 and three completions. The gains were 0.057 points (0.014 to 0.106) and 0.006 (−0.026 to 0.041).

We revisited the original 98,304 routes, allowing both credits in one decision. Each read cost 2 ms and a 0.01 utility charge. The controller forecast no further purchases after this decision and replanned at the next visit. A fixed pair completed 45,119 routes and adaptive addressing completed 45,157. Requiring the first request to have a chance of opening an option immediately completed 45,169. These small differences motivate a controlled study of shared obstacles. Section 6 returns to multi-transfer orders.

== Contributions
#block(inset:(left:3mm))[
 *\(1\) A criterion for useful branching.* We identify when a fixed prefix can attain the adaptive optimum. A two-gap formula separates the value of alternatives from overlap between them. For independent replies on a row, we give a sharp bound at each fixed-policy success level and a five-slider construction that approaches it.

 *\(2\) A search specialized to shared boundaries.* We group equivalent replies, reduce distant queries to a small set of linear functions and give an exact search for a row of gaps. An even simpler rule keeps just one distant candidate and reports a computable bound on the loss.

 *\(3\) A controlled test of the mechanism.* We hold the destination and the motion library fixed, compare equal-delay and matched-spending policies, and test when lifting, alternative paths, relaxed access or a faster interface erase the gain.
]
#draw(2,"fork/traces","Three outcomes from the same fully masked layout at 20 mm/s. In A, both controllers use the left gap. In B, the adaptive plan takes the right gap and meets the 1,902 ms deadline. In C, the second reply still requires a detour. Both controllers finish late. Times include the same downstream draw within each pair.")
#pagebreak()
= Related work
== Sensing when action is already feasible
In the Canadian Traveler Problem with remote sensing, a traveler can pay to test an uncertain shortcut while a longer path remains open.#cite(1) Robots also face this choice under partial observability. Act-Then-Measure estimates the value of a costly observation after an action.#cite(2) Assistance for grasping and online partially observable control trades intervention cost against the improvement in the robot's decision.#cite(3,4) These precedents establish why an agent may seek information while it can act. The question here concerns two individually insufficient measurements and how their acquisition order affects a deadline.

== Motion-conditioned retrieval and perception
When past observations cover a region hidden from the current camera, the proposed motion suggests where to look. NanoMap performs lazy proximity queries on local depth data. FootQuery uses future footholds to retrieve earlier observations.#cite(5,6) Athena schedules sensor information delivery around the variables needed for a decision.#cite(7) More recent work prices perception compute by its effect on a downstream choice and uses hypothetical objects to identify image regions that can change the plan.#cite(8,9) We study an interface that returns a single historical strip per request. The same strip can resolve one side of two competing paths. Its influence on the next request is central to the analysis.

== Decision regions and path evaluation
With a finite set of hypotheses, an experiment can eliminate ambiguity about the appropriate action. EC² scores tests by the weight of edges they cut between classes. DIRECT extends this line of work to overlapping decision regions.#cite(10,11) Active edge evaluation seeks useful collision checks on a costly graph, while adaptive path probing can reduce the number of queries needed to identify a short route.#cite(12,13) Here a test reveals one endpoint of two gaps. Time spent querying shrinks the set of admissible movements. A controller can stop before it identifies the fastest route if the currently supported route already meets the deadline with certainty.

== Adaptive information acquisition
Dynamic programming for value of information and the complementarity of signals explain how a pair can have value despite zero gain from either signal alone.#cite(14,15) In active feature acquisition, a policy can plan a sequence of measurements for a particular input and learn when to stop and predict.#cite(16,17) Partially adaptive Pandora policies commit to an order and stop in response to observations.#cite(18) A preordered list with skips offers different rights, as recent work on ranking also illustrates.#cite(19) We compare these interfaces explicitly. With two reads, unrestricted skipping can implement every adaptive second choice.

Graph probing supplies a close structural precedent. In Bayesian probing, querying an edge exposes both endpoint states and can earn a reward on that edge.#cite(20) We query one vertex, then execute a single admissible edge or take a detour. Stochastic function certification and Boolean function evaluation study the cost of resolving a discrete outcome.#cite(21,22) Adaptivity results for stochastic probing often bound a ratio for objectives such as monotone submodular reward.#cite(23) A gap that needs both endpoints violates diminishing returns. Our additive bound follows from the number of neighboring endpoints and the independence of distant replies.
#pagebreak()

= Decision model
== Evidence and admissible actions
Number the $L+1$ sliders from $0$ to $L$. Gap $g$ lies between sliders $g$ and $g+1$. The preview $h$ contains the current sparse depth, the mask, the motion library and the deadline $D$. There is always a clear alternative. A read at $i$ returns the earlier dense depth pattern $Z_i$. In the model the $Z_i$ are independent conditional on $h$. The controller receives their distributions and observes only the patterns it requests. It can issue at most two distinct requests before committing to one crossing.

For each slider we enumerate pairs of past and current locations consistent with the preview. A reply retains only pairs that match that depth pattern. Let $[l_i, r_i]$ contain the remaining current offsets from the nominal center. For the positive transverse direction pointing from $i$ to $i+1$, the two sides of a gap must satisfy
$ r_g < c_g(k), quad -l_(g+1) < c_g(k). $
The allowance $c_g(k)$ accounts for footprint, elapsed time and possible further motion before and during passage after $k$ reads. It decreases as the dispatch time increases. Section 5 derives it for two trajectory families. Both controllers apply the same test to the full returned pattern. The probability of a reply affects which tile they buy. Even a rare compatible position can exclude a route.

== Stopping and choosing an address
Let $t_k = 40 + k tau$ ms be the dispatch time and $T_k(e)$ the duration of the fastest permitted motion given the evidence $e$. The downstream operation takes independent time $H$, with cumulative distribution $G$. Stopping yields
$ V_k(e) = G(D - t_k - T_k(e)). $
The terminal decision can choose a different route after every reply. We suppress $h$ and write $z$ for the first reply. For each unused address $j$, compare buying $j$ with stopping now,
$ L_(i j)(z) = max { V_1(z), space bb(E)_(Z_j) V_2(z, Z_j) }. $
The evidence implicitly includes the addresses. The fixed policy chooses $j$ before observing $z$ but can still stop on any branch. Thus the adaptive and fixed values after committing to $i$ are
$ A_i = bb(E)_z max_(j != i) L_(i j)(z), quad F_i = max_(j != i) bb(E)_z L_(i j)(z). $
Include the option to dispatch immediately by setting $A_emptyset = F_emptyset = V_0(h)$. Then $A = max_i A_i$ and $F = max_i F_i$. In a separate experiment both policies must take exactly two reads. We omit the stop and skip options in that comparison. We break ties by fewer expected reads, earlier expected finish, then address.

These definitions make the information restriction precise. A predetermined list with permission to skip any remaining addresses for free can put an optimal first request at the head, then skip to the desired second request after observing its reply. With a cap of two, such a list attains $A$. The contrast $A-F$ measures the cost of committing the second address, a restriction that matters for a queued pair or a fixed inspection sequence.
#pagebreak()
= When does the first reply matter?
== A criterion that handles ties
*Proposition 1.* The gain from conditioning the second address is positive precisely when every optimal adaptive first request lacks a single partner that is optimal on every positive-probability reply. Immediate dispatch counts as a first choice with a common continuation.

_Proof._ For a given $i$, the best common partner incurs the smallest average gap to the reply-wise maximum. Hence
$ A-F = min_i { (A-A_i) + (A_i-F_i) }, quad
 A_i-F_i = min_j bb(E)_z [max_b L_(i b)(z)-L_(i j)(z)]. $
Both terms in braces are nonnegative. The second vanishes exactly when the sets of maximizing partners intersect on the support of $Z_i$. Stopping is already included in each $L_(i j)$. A branch on which stopping is optimal imposes no restriction. A different optimal first address with a common partner suffices for equality. #h(1fr) $square$

== A shared boundary between two unresolved gaps
Suppose each side of each gap still needs evidence. After the pivot $i$ is read, only the two adjacent tiles can complete a passage. Let $a,b$ be the probabilities that the pivot clears its left and right sides at the second dispatch, and $c$ the probability it clears both. Let $W_k$ denote the clear detour's success after $k$ reads. With $p_l$ the left neighbor's chance of clearing its side and $U_l$ the success through the left gap at the second dispatch, define
$ u = max {0, p_l (U_l - W_2) + W_2 - W_1}. $
Define $v$ analogously on the right. Independence makes $u$ constant whenever the pivot clears the left side. The time cost applies even when the other endpoint fails. Conditioning on left only, right only, both or neither gives
$ A_i-W_1 = a u + b v - c min(u,v), quad F_i-W_1 = max(a u,b v), $
$ A_i-F_i = min(a u,b v) - c min(u,v). $
A pivot with two valuable but mutually exclusive outcomes can be worth reading even when it cannot open either gap by itself. If the same request always wins, the difference vanishes. The cost of the first read can also erase a positive difference at this pivot when immediate dispatch remains optimal.

== A physical example
Three fully masked rails at $-80,0,80$ mm define two gaps. Each earlier offset is $-16$ or $+16$ mm. The middle sign is fair and each outer slider has the outward offset with probability $1-epsilon$, independently, with $0 < epsilon < 1$. The current center is within 2 mm of the recorded center. A dense read distinguishes the signs. The near and far sides give at most 26 and at least 54 mm of separation from the gap center. The required separation at crossing is between them.

With the stage motion in Section 5 and a deterministic 400 ms deadline after subtracting service, crossing after two reads takes 364 ms. Lifting takes at least 520 ms. One read cannot certify a gap. Querying the middle first and using its sign to choose an outer tile succeeds with probability $1-epsilon$. Either fixed neighboring pair succeeds with probability $(1-epsilon)/2$.
#pagebreak()

== When a local search is exact

*Corollary.* Suppose stopping is allowed. If no supported single reply can produce a faster route than the best preview route at the one-read clock, an optimal policy uses only adjacent second requests.

_Proof._ Two distant addresses touch disjoint sets of gaps. Any route they certify together is available from one of their replies alone at the second clock, hence also at the earlier clock. By hypothesis its duration cannot improve on the earlier preview route. Stopping after the first reply can use that route and avoids the extra delay. Apply this argument to every first address. #h(1fr) $square$

== A sharp bound for partially visible scenes
*Proposition 2.* Let $B$ be the success probability of the best route certified by the preview at the two-read clock. Assume one route per gap, conditionally independent replies, nested sets of compatible positions and clearance tests that tighten with delay. If $B=1$, then $A=F=1$. Otherwise set $f=(F-B)/(1-B)$ and $a=(A-B)/(1-B)$. For either optional or compulsory pairs,
$ 0 <= a-f <= min {1-f, 2 f (1-f)} <= 1/2. $
For each fixed $f$, the bound is the supremum over these models. Its peak gives the simpler bound $A-F <= (1-B)/2$. The factor $2 f (1-f)$ improves on the half bound when a fixed policy rarely succeeds. In this regime the adaptive increment over $B$ can approach three times the fixed increment.

_Proof._ Scale all successes on $[B,1]$ to $[0,1]$. Consider a first address $i$. After reply $z$, let $x$ be the best scaled success using this evidence alone at the second clock. Let $h$ be the value of stopping after one read, or $x$ for a compulsory pair. Then $h>=x$. A fixed continuation always retains at least $h$ even if the second read brings no improvement.

*Adjacent requests.* Let $w(z)$ be the best value from $h$ and the two neighboring continuations. A missing neighbor contributes $h$. A fixed partner on either side earns its own improvement above $h$. The larger of the two improvements is at most their sum. Thus, with $W_i=bb(E)w(z)$,
$ W_i <= 2f - bb(E)h <= 2f. $

*Distant requests.* For $abs(j-i)>1$ the two observations affect disjoint sets of gaps. Querying $j$ has value $bb(E)max(x,Y_j)$, where $Y_j$ is the best scaled success from $j$ and the preview alone at the second clock. Its distribution is independent of $z$. Let $m_i$ be the largest $bb(E)Y_j$ among distant requests, or zero if none exist. Committing to that partner gives $m_i<=f$. Since $max(x,Y_j)<= x+(1-x)Y_j$ and $w>=x$, even a reply-dependent partner gives at most $w+(1-w)m_i$.

Averaging over replies bounds the scaled value for this root by
$ W_i + (1-W_i)m_i <= f+(1-f) min(1,2f). $
Immediate dispatch is also available to the fixed policy when permitted. Maximizing over roots proves the inequality. The next construction establishes sharpness. #h(1fr) $square$

*An instance-specific bound.* The left side of (11) needs only local pair values and a ranking of single requests at the delayed clock. Include immediate dispatch when permitted and undo the scaling. On the planar arm trials in Section 6 this upper bound exceeds optimal success by 0.29 percentage points on average. Using the universal curve alone leaves 14.22 points of slack.
#pagebreak()

== Why a third continuation matters
Take five sliders with centers at $-80, 0, 80, 160, 240$ mm. Use the stage in Section 5 with a 200 ms lift each way and a 600 ms budget for dispatch and motion. All four centerlines meet the deadline after two reads if clear. The lift takes at least 640 ms. The preview is masked, and this construction uses independent, nonuniform histories.

Use $0<f<1/2$ and a small $epsilon>0$. Slider 1 is the pivot. Its earlier offset is $+16$ or $-16$ mm with probability $r=f/(1-epsilon)$ each, and zero otherwise. Choose $epsilon$ so $2r<1$. At the two-read clock the allowance at either incident gap is 1.40 mm. A zero return leaves a 2 mm uncertainty on each side and clears neither. Each sign clears just one side. Sliders 0 and 2 independently lie away from the pivot with probability $1-epsilon$ and lie closer otherwise, using offsets of magnitude 16 mm.

Slider 3 has a known earlier offset of $-16$ mm. This excludes gap 2 and clears its side of gap 3. Slider 4 has earlier offset $+16$ mm with probability $f$ and $-16$ mm otherwise. Reading it alone succeeds with probability $f$. Any fixed pair either relies on this distant test or completes at most one pivot gap. Thus $F=f$ and $B=0$. The pivot-first policy succeeds with probability
$ 2 f + (1-2r)f -> 3f-2f^2 quad "as" quad epsilon -> 0. $
For $1/2<=f<1$, omit the zero outcome and give the positive sign probability $f/(1-epsilon)$, using a fair sign at $f=1/2$. The distant test keeps $F=f$ and the pivot policy approaches one. The endpoints are immediate. A common probability of a sufficiently short service time adds a baseline $B$ without changing the scaled values.

#draw(3,"fork/curve","A shows the first reply at tile 1 and the second request it selects. Dashed arrows point to the gap tested by that request. B plots the gain (A − F)/(1 − B) against (F − B)/(1 − B) for 71,028 planar arm evaluations with B < 1 and optional stops. Each bin counts evaluations, including ties. The orange curve is a worst case over independent reply laws.")

== Exact search on a row
A reply has two side tests. Each side can fail at both clocks, pass only at the earlier clock or pass at both. The nine possible pairs of flags preserve all stopping and routing values. We sum the probability masses of identical pairs and keep a map from every raw pattern to its group. Grouping $R$ supported local replies costs $O(R)$. Comparing all ordered pairs now costs $O(R+L^2)$.
#pagebreak()
For each first request only its two neighbors need a new two-endpoint calculation. At the second clock a distant request can add at most two faster gap times. For a baseline $x$, its value $f_j(x)=bb(E) max(x,Y_j)$ is the upper envelope of at most three lines. Starting from the line $x$, replace the mass on $x$ by its gap value for the fastest outcome and then for the next fastest. Taking the maximum of the three lines retains just those improvements that exceed $x$.

To find the best distant request, sweep from left to right, adding address $i-2$ before evaluating $i$. Sweep in reverse for addresses $j>=i+2$. Baseline values need only the best delayed preview time and the times of incident gaps. A discrete Li Chao tree#cite(24) supports insertion and lookup in $O(log L)$ time. For equal success we compare the expected finish times. The ordered points $(G(D-t),-t)$ are monotone in $t$, so the same single-intersection test works for this lexicographic comparison. The two sweeps cost $O(R+L log L)$ including grouping. An alternative stores the four best addresses for each of $K$ distinct reachable baseline times. At most three addresses are excluded by a first read and its two neighbors. This direct index costs $O(R+L K)$.


== A linear-time alternative with a certificate
Rank distant addresses once at $B$. For each pivot keep its two neighbors and the best eligible distant request from this ranking. Recompute the three values at the realized baseline and include stopping. Four entries in the initial ranking suffice to recover the distant candidate. The resulting search takes $O(R+L)$ time.

*Proposition 3.* The loss in expected success is at most $(1-B)/4$. A computable per-preview upper bound often certifies exact success.

_Proof._ Use the normalization of Proposition 2. For a given first address take $m=m_i$. Each distant function $f_j$ is convex, with $f_j(0)<=m$ and $f_j(1)=1$. Its chord gives $f_j(x)<=x+(1-x)m$. Repricing the highest-ranked distant request ensures at least $max(x,m)$. Their difference is at most $m(1-m)<=1/4$. Taking expectations and maximizing over first requests preserve the additive bound. Where no distant request exists, the neighbors and stop option exhaust the choices. #h(1fr) $square$

For a tighter bound, take the larger of the chord and the exact local choices on each branch. Average over replies and maximize over first addresses, including immediate dispatch. Subtract the success attained by the short list. A zero difference certifies success optimality. The test concerns success alone. Equal-success policies can use different numbers of requests.

#results(1,"Median decision time in microseconds with response laws resident in memory. The 64-gap inputs repeat local structures to measure scaling. They are timing tests only.",("Gaps","Raw","Grouped","Time index","Two sweeps","Short list","Neighbors"),(
 ("4","25.8","3.4","2.4","3.4","2.4","2.2"),
 ("64","—","153.0","29.5","34.7","27.0","24.3"),
))
We measured seven rounds on a Core i9-13900H. These times exclude sensing, transport and construction of the local laws. We checked the optimized decisions against direct enumeration and tested the short list separately. Among 75,600 evaluations on the retimed planar arm, 75,546 received a zero-loss certificate. The short list lost success in one case, by 1.00 percentage point on that preview. Its mean loss was 0.000013 points. An exact version reuses the old ranking when the fastest baseline time is unchanged. Otherwise it builds a new ranking only if the chord permits a distant choice to win, including ties on secondary criteria. Only 1,209 evaluations (1.60%) needed a new ranking. It reproduced the grouped policy on 239,400 evaluations and 768 synthetic inputs. On a separate 64-gap test with varied times, its median was 49.9 μs against 265.8 μs for grouped enumeration. A repeat gave 72.5 and 336.4 μs.
#pagebreak()

= Experiments
== Simulated sensing and motion
A transfer moves a cylindrical load from $x=-60$ to $+60$ mm. Five sliders on parallel tracks at $x=0$ have nominal transverse coordinates $(i-2)P-s$ with pitch $P$ and workspace offset $s$. Each internal route crosses halfway between two nominal centers. The load and slider radii are 14 mm each. A 2 mm reserve sets the required center separation to 30 mm.

Each historical offset is independent and uniform on the 2 mm grid from $16-P/2$ to $P/2-16$. The current offset is uniform over that location and its available immediate neighbors. Subsequent offsets follow the same transition with linear interpolation. The historical sample precedes the preview by one step. A top-down ray hits a slider when it lands within 14 mm of its center on the scan line. Each preview band has a random sampling phase and a sparse spacing, or is fully masked. A paid tile returns the entire earlier 2 mm pattern in one band. We condition on that pattern, retaining the nonuniform transition weights at track ends.

*Cartesian stage.* The lateral approach to centerline $y_g$ takes $d_g$ ms. A raised cosine carries the load across in 200 ms and a second stroke returns it to the destination axis. The fallback lifts 40 mm in 140 ms, crosses, then descends in 140 ms. For lengths in millimeters and time in milliseconds, the stage uses
$ d_g=2 ceil(1/2 max {pi abs(y_g)/4, pi sqrt(abs(y_g)/0.16)}), quad
c_g(k)=P/2-34.04-0.04(t_k+d_g). $
To see why this covers the crossing, write $u$ for absolute time from its midpoint. While $abs(x)<=30$, $u<=100/3$ and $abs(x)=60 sin(pi u/200)>=0.9u$. The maximum transverse separation required of a slider at the start of the crossing is bounded by
$ sqrt(900-x^2)+0.04(100+u) <= 34+0.04 u - 0.81 u^2/60 < 34.04. $
Approach and return occur at $abs(x)=60$. Track limits keep all other sliders clear of the centerline. We checked 21,980 simulated depth rays against MuJoCo#cite(25) and sampled executed paths at 1 ms intervals.

*Seven-joint arm.* We generated upright Franka Research 3 (FR3) trajectories with rest-to-rest quintic strokes. In the planar condition, two clear exterior routes pass at $plus.minus(2.5P+16)-s$. The faster one sets the fallback. A second condition also allows lifting. For speed bound $w$ in mm/ms, subtract from $P/2$ the following quantity, rounded up to 0.01 mm,
$ w t_k + max_n {sqrt(900-x_(min,n)^2)+ w(n+1)}. $
Here $x_(min,n)$ is the minimum absolute longitudinal coordinate on millisecond interval $[n,n+1]$ after motion starts. Include only intervals within 30 mm of the bank. Both controllers use the same library, clock and clearance test.
#pagebreak()
== Test panels and evidence
We selected the task family after studying the small effects on the four-visit route. The following panels give each mask width from zero to five the same weight. They measure performance across a designed range of difficulty. Field frequencies would change the average. We used separate seeds for development, evaluation and the arm study.

#results(2,"Transfer designs. Lengths are in mm. Equally spaced grids include both endpoints. Each block has a fixed layout and sampling phase. Each trial has a new motion history and terminal duration.",("Panel","Pitches","Ray spacing","Offset","Blocks","Trials per block"),(
 ("Development","64–96 by 8","16, 32, 48","−80 to 80 by 40","450","14"),
 ("Primary","64–96 by 8","16, 32, 48","−80 to 80 by 40","900","42"),
 ("Shifted","68–100 by 8","20, 36, 52","−90 to 90 by 45","900","42"),
 ("Arm","70–102 by 8","18, 30, 46, 58","−72 to 72 by 36","1,200","21"),
),sz:9.4pt)
The stage uses a contiguous mask and a 40 mm/s speed bound with a 50 ms sample period. The arm study pairs contiguous and scattered masks. It reuses each of 25,200 trials at 10, 20 and 40 mm/s with periods of 200, 100 and 50 ms. We average the speeds within each layout. The resulting 75,600 evaluations share 1,200 layout blocks.

A serial read costs 12 ms unless stated otherwise. Service $H$ is uniform over the integers from 0 through 240 ms. If $T_"alt"$ is the motion duration of the always-clear fallback, we set $D=40+T_"alt"+120+delta$ ms, with seven equally frequent offsets from $-240$ to $+120$ in steps of 60 ms. Each panel includes jobs for which the fallback is late, uncertain or certain to finish. A separate comparison holds absolute deadlines fixed across arm constraints.

*Primary measure.* We integrate the probabilities of the latent tile returns and service duration conditional on each preview. This gives the expected fraction of complete transfers that meet the deadline. We also run the policies against a common sampled history and service draw per trial. A paired win is a deadline met only by the adaptive policy. All failures enter the denominator. We report 95% percentile intervals from 20,000 paired resamples of whole layout blocks within mask widths. They describe variation under the panel design. Alternative models and subgroup results are sensitivity analyses.

== A timing correction
The initial arm study used velocity, acceleration and jerk limits. An inverse-dynamics check later found estimated torque rates above 1,000 Nm/s on eight of 106 paths. We imposed a minimum of 160 ms on every nonzero stroke for all methods and recomputed clearance, actions and deadlines. We report this correction throughout the arm results and retain the original study alongside it. On its original clock, expected success rose from 56.26% to 59.94%, a gain of 3.68 points (95% interval 3.53 to 3.83). The correction uses the same trials.
#pagebreak()

= Results
== Completion under a two-read limit
#results(3,"Expected on-time completion (%). The last pair of columns report expected purchases per transfer on the planar arm and the count of on-time outcomes in 75,600 paired arm evaluations. Exactly-two policies have a separate mandatory budget.",("Policy","Primary","Shifted","Arm","Reads","On time"),(
 ("Dispatch on preview","40.33","40.46","40.43","0.000","30,306"),
 ("At most one","45.28","46.35","48.12","0.235","36,084"),
 ("Probability gate","46.71","47.99","50.05","0.314","37,544"),
 ("Require a possible opening","46.91","48.17","50.13","0.302","37,607"),
 ("Best fixed prefix","51.13","53.07","55.80","0.820","41,785"),
 ("Keep its first choice","52.65","54.73","58.38","0.916","43,761"),
 ("EC² first test","52.95","55.01","58.28","0.950","43,706"),
 ("Weighted adjacent pairs","53.39","55.50","59.19","1.017","44,468"),
 ("Adjacent second only","53.56","55.70","59.34","0.976","44,583"),
 ("Adaptive","53.62","55.76","59.48","0.988","44,672"),
 ("Exactly two, fixed","48.06","50.30","52.83","2.000","39,611"),
 ("Exactly two, adaptive","51.23","53.64","57.06","2.000","42,918"),
))
Across the primary and shifted stage panels, the gains over the optimal fixed prefix were 2.49 points (2.37 to 2.62) and 2.69 (2.57 to 2.81). Against the same sampled histories the primary count rose from 19,344 to 20,313, with 1,128 wins and 159 losses. The shifted count rose from 20,018 to 21,109, with 1,245 wins and 154 losses. Each denominator was 37,800.

#draw(4,"fork/gain","Planar arm results. A shows expected on-time completion (%) by speed. B gives paired differences with 95% layout intervals. The first row forces both policies to buy two. Matched reads limits the adaptive policy's expected count to the fixed policy's allowance on each preview. The parallel pair has one transaction delay.")
The arm gained 3.68 points (3.53 to 3.83) over the best fixed prefix. On sampled outcomes it gained 2,887 completions, with 3,260 wins and 373 losses, or 3.82 points (3.57 to 4.07). The adaptive controller spent 74,889 reads against 62,132. Its largest advantage appeared at 10 mm/s. At 40 mm/s more compatible positions could reach the crossing during the maneuver, reducing the number of useful second requests.
#pagebreak()
== What does the additional freedom buy?
*Equal time and volume.* Forcing two purchases gives both policies the same dispatch time on every trial. The adaptive gains are 3.17, 3.34 and 4.23 points across the primary, shifted and arm panels. Forced purchase can waste time. On the arm the best adaptive policy with a stop option scores 59.48%, compared with 57.06% when forced to read twice. A different control, an up-front pair with one parallel delay and the option to read one or neither, reaches 56.51%. Choosing between parallel and sequential service from the preview reaches 59.71%.

*Match expected purchases locally.* For each first address, rank its reply groups by the conditional improvement from a second request. Adding groups in this order traces the upper frontier of success versus expected reads for that first address. Take the upper concave hull across first addresses and immediate dispatch. Mixing two adjacent policies on the hull respects the two-read cap on every trial. At each preview we limit spending to the fixed policy's expected count. The resulting gains are 1.11 (1.05 to 1.18), 1.19 (1.13 to 1.25) and 1.73 (1.66 to 1.80) points. These are model-based comparisons. The mixing constraint permits different purchases on particular outcomes.

#results(4,"Changes relative to the optimal fixed prefix in percentage points. The interventions below are separate comparisons. The first row preserves the exact number of purchases on every reply.",("Intervention","Primary","Shifted","Arm"),(
 ("Change only the second address","0.00018","0.00005","0.00035"),
 ("Keep the first choice, replan after its reply","1.52","1.66","2.58"),
 ("Plan the first choice and continuation together","2.49","2.69","3.68"),
 ("Limit expected reads within each preview","1.11","1.19","1.73"),
))
*Trace the mechanism.* If the fixed rule declines to buy a second tile, replacing its address alone cannot help. Where it already buys a pair, it often has a good partner. On the arm, preserving the first choice and the entire buy-or-stop rule changed only 19 realized second addresses and added two completions. Letting that same first choice lead to a different stopping rule as well as a different partner adds 2.58 expected points. Choosing the first request for this richer continuation adds another 1.10. This explains why a policy designed to branch can work even when a last-minute substitution rarely helps.

== Which previews benefit?
On 53,174 of the 75,600 arm evaluations, no single tile could reveal a faster path at the one-read clock. These cases gained 4.71 points and contributed 90.07% of the total expected difference. The corresponding shares were 89.60% and 90.94% on the stage. The rule defining this subgroup uses the preview and response laws alone.

A clear detour was available everywhere. Among the 40,723 arm evaluations in which immediate success lay strictly between zero and one, the gain was 3.89 points. In the 6,097 evaluations already admitting a faster interior passage, it was only 0.16 points. Cases with an uncertain but positive chance of immediate completion account for 56.94% of the expected gain. The other 43.06% come from cases where immediate dispatch is certain to miss.

A post hoc cross-tabulation isolates 27,590 evaluations in which a detour might still finish on time, the preview selects the detour and no single read can improve the route at the first clock. Success rises from 45.19% to 50.42%, a gain of 5.23 points (5.03 to 5.43), or 2.75 (2.64 to 2.85) at matched expected spending. The local policy matches the optimum as Section 4.4 predicts. Weighted pairs trail by 0.035 points. On 12,081 comparable detour cases with a possible single-read opening, the fixed-prefix gap is 1.10 points (0.98 to 1.23).
#pagebreak()

== Simple policies and alternative interfaces
A probability gate ranks requests by the chance of opening a faster route at the paid clock. We selected its threshold of 0.025 from 201 values on 6,300 development transfers. It can retry once. Requiring some chance of an immediate opening while granting the optimal two-step continuation barely improves the score. Both rules discard the first request in precisely the situation illustrated by Figure 1.

A stronger heuristic sums each incident pair's clearance probability multiplied by the deadline benefit of its gap over the delayed fallback. After choosing a pivot it can skip or use the optimal continuation. It comes within 0.29 points on the arm. An EC² control ranks the first test by the expected cut of cross-class probability mass, with the fastest route under all returns at the two-read clock as the class. It then has the same continuation rights. Its deficit is 1.20 points (1.08 to 1.32). This compares first-test objectives on a common state space.

Restricting only the second request to a neighbor retains most of the benefit. The advantage of full search over this local adaptive policy is 0.055 and 0.053 points on the stage and 0.14 (0.12 to 0.16) on the arm. For a small bank, planning the two adjacent alternatives captures most of what matters. The distant search mainly supplies an optimality check.

#draw(5,"fork/conditions","Expected gain over the best fixed prefix. A varies mask width on the two stage panels. B varies serial cost and the maximum number of requests on the arm. C varies the permitted motions on the arm. Error bars in C give 95% paired layout intervals. The lifting condition uses the faster fallback to set deadlines.")
At three, four and five purchases the arm gains over the best fixed prefix fall to 1.27, 0.36 and 0.20 points. An order optimized per preview with free skips comes within 0.017 points at every cap. With five reads and a 1 ms delay the fixed-prefix deficit itself falls to 0.015 points. An interface that can fetch the entire bank for one 12 ms fee, or skip the fetch, reaches 63.34%. A free stream reaches 64.76%. Both exceed the two-read adaptive result.

A serial access contract can also limit spending on average, allowing the controller to spend more on a difficult reply. We next remove the per-transfer cap of two and separate this kind of allowance from a strict limit.
#pagebreak()

== An expected allowance with access to all five tiles
The archive now permits any number of distinct requests up to five. Conditional on each preview, the controller must keep expected purchases below a specified allowance. A particular reply can lead to three or more reads. This control tests whether the two-read cap itself accounts for the difference in Figure 4.

At each information state, form the upper concave hull of expected purchases and success. For a fixed next request, add one purchase and combine the replies' frontiers using their probabilities. The weighted sum of the piecewise linear frontiers is obtained by merging their segments in descending order of marginal improvement. Take the upper hull across requests and stopping. The fixed-prefix and skip-enabled policies optimize over all 120 permutations at the preview. Each has its own optimal stopping decisions. The two batch policies choose among all 32 address subsets, including the empty set. A parallel batch pays one interval for any nonempty subset. A serial batch pays for every tile in the chosen subset.

#results(5,"Expected completion (%) on the retimed planar arm. The allowance applies separately to each preview. The last column gives adaptive minus fixed prefix in points. The pair-cost row uses each preview’s expected spending under the optimal two-address prefix.",("Allowance","Serial batch","Parallel batch","Prefix","With skips","Adaptive","Gain"),(
 ("1 at 12 ms","51.34","51.86","53.04","53.69","53.69","0.65"),
 ("2 at 12 ms","56.28","57.66","59.29","60.52","60.52","1.24"),
 ("Pair cost at 12 ms","53.77","54.60","57.01","57.96","57.96","0.95"),
 ("5 at 12 ms","60.58","63.34","61.53","61.72","61.73","0.20"),
 ("1 at 1 ms","52.59","52.63","54.37","55.04","55.04","0.67"),
 ("2 at 1 ms","58.60","58.70","61.63","62.90","62.91","1.27"),
 ("5 at 1 ms","64.36","64.62","64.48","64.49","64.49","0.015"),
),sz:9.3pt)

At one expected tile and 12 ms per transaction, adaptive selection gains 0.65 points (0.62 to 0.67) over the best prefix and 1.82 (1.75 to 1.89) over the parallel batch. The three consume 0.621, 0.616 and 0.643 tiles on average. Forward skips recover all but 0.00015 points. At the original prefix's expected spend of 0.820 tiles, the best unrestricted-length prefix and adaptive policies both spend 0.820 to three decimals. Their difference falls from 1.73 points under the two-read cap to 0.95 (0.91 to 0.99). The cap amplifies the result. A controller that can freely bypass unpromising requests can capture almost the entire remaining gain.

== Reproducing the route of a complete scan
For comparison, we required every policy to return exactly the route that a full serial scan would choose at the five-read clock. It may stop only when all completions of the remaining evidence agree on the route. Under the 12 ms clock an optimal decision tree needs 1.676 reads on average, compared with 1.853 for a fixed prefix, 1.723 with logical skips and 1.770 for EC². The saving over logical skips is 0.047 reads (0.044 to 0.051). This separate objective values economy at a fixed decision.
#pagebreak()
== Motion flexibility and missing data
The fixed arm controller improves from 55.80% on centerlines to 64.45% with lateral adjustment of up to 8 mm and 75.04% with all admissible integer-millimeter offsets. The adaptive margins are 3.68, 4.13 and 1.49 points. Both adjusted searches clip reachable positions at rail stops and allow inward adjustment of exterior paths. Clipping alone preserves the centerline result. With full width, a controller can often move the path away from the more uncertain side. This reduces the need to retrieve both endpoints.

When lifting is available, the advantage on the arm falls to 0.061 points (0.052 to 0.071) at equal slack relative to the faster fallback. Keeping the arm planar but assigning the same absolute deadlines as the lifting job gives 1.24 points (1.16 to 1.32). On the stage, shortening each vertical stroke from 140 to 50 ms removes the advantage altogether. A smaller three-slider planar task with a closer exterior route gives only 0.33 and 0.37 points on two additional test grids.

#results(6,"Sensitivity of the primary stage comparison. Each row changes one setting. A lost reply costs the full transaction and leaves the prior unchanged. The persistent-motion row uses actual paired outcomes because the planner's probability law differs from the simulator's.",("Setting","Gain (points)","95% interval"),(
 ("2 ms per request","3.11","2.98 to 3.25"),
 ("24 ms per request","1.72","1.61 to 1.83"),
 ("40 ms per request","0.79","0.73 to 0.85"),
 ("Known service time","1.95","1.86 to 2.06"),
 ("12 mm historical spacing","2.04","1.92 to 2.17"),
 ("Scattered mask","2.16","2.03 to 2.29"),
 ("10% independent erasures","1.95","1.85 to 2.05"),
 ("30% independent erasures","1.04","0.98 to 1.09"),
 ("50% independent erasures","0.38","0.36 to 0.40"),
 ("Persistent motion, observed difference","2.20","1.97 to 2.43"),
))
== Tracking and arm diagnostics
A separate MuJoCo test drove a 250 g Cartesian carrier with critically damped position servos, 30 N per axis and a 1 ms integration step. We charged the time to settle within 1 mm and 10 mm/s. At 100 rad/s, five policies on the same shifted case entered the 2 mm reserve without contact. Using measured primitive tracking envelopes and settling times in planning removed these incursions. At 200 rad/s, the calibrated policies gained 2.29 and 2.47 points in sampled completion.

For the retimed arm we checked 155,172 poses on 106 distinct paths against the FR3 model.#cite(26) The check included collision hulls, a 200 g tool and a rigid 250 g payload. The model recorded no self or fixture contacts. The peak estimated torque used 48.0% of the corresponding limit. The largest adjacent torque change was 822 Nm/s.#cite(27) These offline estimates include armature and damping and omit dry friction, compliance and servo tracking error.
#pagebreak()

== From one transfer to a complete order
We next placed three independent fixtures in a prescribed sequence with one deadline. A part returns to the line axis after each crossing. Each intermediate stop includes 50 ms of settling, charged equally to elapsed time and deadline. Unused reads carry over. Evidence expires because each fixture has its own archive. The controller sees the current preview and the distribution of future previews. At each station the fixed policy may choose a fresh ordered pair from its preview, remaining time and credits.

Each of 120 lines per panel has eight equally likely preview types per station. We calculate completion by backward induction over remaining time and credits, averaging the optimal value at the next station over its eight types. The seven deadlines have offsets from $-600$ to $+120$ ms by 120 ms relative to three 520 ms fallback transfers plus 120 ms of service and 100 ms of settling. We test 128 sampled orders at each line and deadline, for 107,520 per panel. A second implementation enumerated raw replies and independently recovered all 11,760 policy values.

#draw(6,"fork/stations","Complete orders. The top row permits up to four reads, allocated during the order. The next two rows mandate four reads with the indicated station allocations. The bottom row requires six. Each comparison keeps the same visit sequence and allocation rights for both methods.")
With four shared credits the expected order success rose from 44.23% to 46.32% on the primary panel and from 45.73% to 47.94% on the shifted panel. The paired gains were 2.09 (1.85 to 2.33) and 2.21 (1.99 to 2.43) points. Sampled successes rose by 2,178 and 2,308. The adaptive policies used an average of 1.98 and 1.95 reads per order, against 1.82 and 1.81.

For a strict volume control we fixed all six allocations of exactly four reads across three stations, at most two per station. The three permutations of $(1,1,2)$ give only one chance to condition the second address. Gains range from 1.60 to 1.76 points across panels. Those of $(0,2,2)$ give two chances and yield 3.25 to 3.42 points. With two requests required at every station the differences reach 4.91 and 5.09 points. Mandatory reads can depress absolute completion, so the four-credit comparison with optional stopping is the operational result.

These orders reuse the same physical mechanism at three independent fixtures. The earlier four-visit task has a different observation process and a shared scene. Its 38 additional completions under adaptive addressing remain the more relevant estimate for that task.
#pagebreak()
= Discussion
== When is the interface worth building?
The case for two adaptive requests is strongest when the robot must stay in a plane, an exterior route consumes much of the deadline, and the archive limits how much data a policy can fetch. The first measurement then has two roles. It restricts the feasible position of a moving obstacle and selects which of two competing passages to check. The latter role is easiest to see when both passages initially need two observations.

A hard quota needs an application-specific justification. We timed local access on 576 resident TUD-L depth frames from the BOP benchmark.#cite(28) Each frame was divided into five vertical strips and converted to a small response. Reading one independently compressed strip took a median 0.166 ms. All five took 0.804 ms. A PNG frame required 1.87 ms for one strip and 1.88 ms for five because decoding serves the whole frame. A repeat gave 0.218 and 0.981 ms for independent strips and 2.33 ms for either PNG request. Each strip returned six bytes from 43 depth tests on the middle row. These timings cover local decoding and extraction only. They support reading the whole frame on this machine. The 12 ms transaction in the simulation is a controlled delay. It would require a different interface, such as a rate-limited connection, to justify it in deployment.

Where arbitrary skips are free, a priority list can realize the best two-read rule. Where a whole frame costs one transaction, fetching it is more effective in our tests. Where only two addresses can be served, a neighbor-restricted policy is an attractive implementation. The chord test can often settle the choice without a second ranking.

== Limits and next experiments
The demonstrations use known track geometry, independent conditional reply laws, exact band identities and bounded movement. Historical positions are inferred from synthetic ray patterns. Occlusions are specified by the experiment. The storage test uses real depth data for timing alone. The three-station orders also assume independent fixture resets. A moving object that spans several strips can change the posterior of a distant query. That coupling invalidates the independent remote value used in Propositions 2 and 3.

The next experiment should measure the access contract before selecting a controller. The same device should log the time to retrieve the preview, one strip, a pair in parallel and the whole frame under load. A physical test would then replay synchronized depth and actuator traces, calibrate the motion envelope on separate trials, and compare on held-out layouts with occlusion from the arm itself. Reporting detours, missed deadlines, contacts and extra requests together would expose errors in the response model and in tracking.

= Conclusion
A shared obstacle can be the best first observation precisely because it tells a robot which other obstacle to examine. On the planar arm benchmark, planning both choices raises expected completion by 3.68 points over the best fixed pair with stopping. Changing only the second address while preserving every purchase adds less than 0.001 points. A list with free skips implements either second choice. The useful decision is to choose a first request for the alternatives it creates and to stop when neither alternative justifies another delay. The gain contracts when lifting is cheap, a short path is already available or the archive can serve the entire frame.
#pagebreak()
// References begin
#let refitem(k,url,body) = block(breakable:false,above:8.2pt,below:8.2pt,grid(columns:(2.25em,1fr),[\[#k\]],link(url,body)))
#text(size:15pt,weight:"bold")[References]
#v(3pt)
#set par(leading:0.55em,justify:false)
#set text(size:10.55pt)
#refitem(1,"https://ijcai.org/proceedings/2009/0080.pdf")[Z. Bnaya, A. Felner and S. E. Shimony. Canadian Traveler Problem with remote sensing. _IJCAI_, 2009.]
#refitem(2,"https://arxiv.org/abs/2303.08271")[M. Krale, T. D. Simão and N. Jansen. Act-Then-Measure: Reinforcement learning for partially observable environments with active measuring. _ICAPS_, 2023.]
#refitem(3,"https://arxiv.org/abs/2310.14402")[M. Masarwy, Y. Goshen, D. Dovrat and S. Keren. Value of assistance for grasping. arXiv:2310.14402, 2023.]
#refitem(4,"https://proceedings.mlr.press/v305/goshen25a.html")[Y. Goshen and S. Keren. Estimating value of assistance for online POMDP robotic agents. _CoRL_, 1079–1101, 2025.]
#refitem(5,"https://doi.org/10.1109/ICRA.2018.8463195")[P. R. Florence et al. NanoMap: Fast, uncertainty-aware proximity queries with lazy search over local 3D data. _ICRA_, 2018.]
#refitem(6,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-touchdown-guided retrieval from depth history for perceptive humanoid locomotion. arXiv:2609.21447, 2026.]
#refitem(7,"https://doi.org/10.3390/jsan7010005")[J. Lee et al. Athena: Towards decision-centric anticipatory sensor information delivery. _JSAN_ 7(1), 5, 2018.]
#refitem(8,"https://arxiv.org/abs/2609.35910")[H. P. Cong and H. V. D. Luong. The decision value of perception compute. arXiv:2609.35910, 2026.]
#refitem(9,"https://arxiv.org/abs/2611.23030")[H. P. Cong et al. Check your blind spots: Decision-guided perception by probing the planner with hypothetical objects. arXiv:2611.23030, 2026.]
#refitem(10,"https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html")[D. Golovin, A. Krause and D. Ray. Near-optimal Bayesian active learning with noisy observations. _NeurIPS_, 2010.]
#refitem(11,"https://doi.org/10.1609/aaai.v29i1.9694")[Y. Chen et al. Submodular surrogates for value of information. _AAAI_, 2015.]
#refitem(12,"https://doi.org/10.24963/ijcai.2018/679")[S. Choudhury, S. Srinivasa and S. Scherer. Bayesian active edge evaluation on expensive graphs. _IJCAI_, 2018.]
#refitem(13,"https://proceedings.neurips.cc/paper/2020/hash/62da5a6d47be0029801ba74a17e47e1a-Abstract.html")[A. Bhaskara, S. Gollapudi, K. Kollias and K. Munagala. Adaptive probing policies for shortest path routing. _NeurIPS_, 2020.]
#refitem(14,"https://arxiv.org/abs/1401.3474")[A. Krause and C. Guestrin. Optimal value of information in graphical models. _JAIR_ 35, 557–591, 2009.]
#refitem(15,"https://arxiv.org/abs/1703.08636")[Y. Chen and B. Waggoner. Informational substitutes. _FOCS_, 2016. Full version arXiv:1703.08636.]
#refitem(16,"https://ijcai.org/proceedings/2026/860")[L. Aronsson, A. Rahbar and M. H. Chehreghani. A survey on active feature acquisition strategies. _IJCAI_, 7740–7748, 2026.]
#refitem(17,"https://arxiv.org/abs/2605.05511")[L. Aronsson and M. H. Chehreghani. Non-myopic active feature acquisition via pathwise policy gradients. arXiv:2605.05511, 2026.]
#refitem(18,"https://arxiv.org/abs/1911.01632")[S. Chawla et al. Pandora’s box with correlations: Learning and approximation. arXiv:1911.01632, 2019.]
#refitem(19,"https://arxiv.org/abs/2612.09019")[P. Li. When query order changes the cost of ranking from rounded summaries. arXiv:2612.09019, 2026.]
#refitem(20,"https://arxiv.org/abs/2606.09729")[A. Gupta, B. Moseley and R. Zhou. Bayesian probing on graphs. arXiv:2606.09729, 2026.]
#refitem(21,"https://arxiv.org/abs/2604.02611")[R. Ghuge, J. Moondra and M. Singh. Stochastic function certification with correlations. arXiv:2604.02611, 2026.]
#refitem(22,"https://arxiv.org/abs/2208.03810")[L. Hellerstein, D. Kletenik, N. Liu and R. T. Witter. Adaptivity gaps for the stochastic Boolean function evaluation problem. arXiv:2208.03810, 2022.]
#refitem(23,"https://arxiv.org/abs/1902.01461")[D. Bradač, S. Singla and G. Zuzic. (Near) optimal adaptivity gaps for stochastic multi-value probing. arXiv:1902.01461, 2019.]
#refitem(24,"https://cp-algorithms.com/geometry/convex_hull_trick.html")[CP-Algorithms contributors. Convex hull trick and Li Chao tree. _Algorithms for Competitive Programming_.]
#refitem(25,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
#refitem(26,"https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3")[Google DeepMind. Franka Research 3 model. _MuJoCo Menagerie_, revision a1fdbbd.]
#refitem(27,"https://frankarobotics.github.io/docs/robot_specifications.html")[Franka Robotics. Control interface specification and robot limits. _Franka Control Interface_, FR3 limits.]
#refitem(28,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D object pose estimation. _ECCV_, 2018.]
