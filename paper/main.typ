#let title = "DepLoom: Selecting One Cached Depth Tile Under Occlusion"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#set document(title: title, author: "MASHIRO MAO", keywords: ("robotics", "active perception", "depth retrieval", "motion planning"))
#set text(font: "Libertinus Serif", size: 11.3pt, lang: "en")
#set par(justify: true, leading: 0.71em, spacing: 0.95em)
#let small(body) = text(size: 9pt, fill: rgb("39414a"), body)
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
 header: context [#small[DepLoom #h(1fr) Robotics preprint   /   December 2026] #v(-4pt) #line(length: 100%, stroke: 0.45pt + gray)],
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
#let headingtitle = [DepLoom: Selecting One Cached Depth Tile \ Under Occlusion]
#align(center)[
 #text(size:21pt,weight:"bold",headingtitle)
 #v(2pt)
 #text(size:12pt)[MASHIRO MAO]
 #v(-2pt)
 #small[Robotics technical preprint  ·  Version 1.3  ·  Self-published, not peer reviewed]
]
#v(1pt)
#block(inset:(x:8pt))[
 #set text(size:10.45pt)
 *Abstract.* When a robot’s wrist occludes a moving obstacle, a cached depth tile can change whether the robot should wait or which motion it should execute. We score each address before reading its contents by propagating clearance deadlines through a motion graph. The mean gain and worst loss agree with enumeration for 65,487 addresses. On a planar replay, changing only the ranking raises recovery of resolvable waits from 76.09% to 84.90%. This advantage shrinks on a fixed sequence of visits. In 3,072 persistent-motion trials, only 70 schedules differ between the unrestricted mean and per-ray rules. We therefore evaluate reads against the best available action, including waiting. When either visit in each of two rounds can come first, the joint policy completes 45.84% of 98,304 simulated routes, compared with 40.33% for immediate release and 45.56% for the same action planner with a separate read rule. The joint rule uses 22.4% fewer reads than separate acquisition. Planning the visit order accounts for most of the gain. Evaluating one promising tile matches the pooled completion count of scoring all eligible tiles.
]
#draw(1,"choice","The MuJoCo inset illustrates the task. Green segments mark compatible centers on the rail. Colored ticks mark visible rays. The bars group histories by additional requests released. Separate reads on one history yield background only (empty cells) or one hit (filled cell). Each replay pays for one tile.")
= Introduction
A robot carrying a cup must check that the way past a moving bowl remains clear. The wrist hides the rail. Earlier images show parts of it, but time permits a single read. Two visible strips may each admit a response that settles the decision. The more useful response may be rare.

In Figure 1 two tiles cover the same 2,091 pairs of present positions and requests. Across 6,330 possible histories, the older tile resolves 157,563 requests and the newer one 153,486. Geometry and motion constraints determine the preference before either read. The returned measurements determine whether motion can begin.

The value of reading also depends on what the robot could do instead. A later view may settle the same question for free. Alternatively, a tile can reveal a second feasible visit while the first is already clear. We compare those choices under a common route deadline.

#pagebreak()

= Related work
== Historical visibility and motion planning
Retaining depth images lets a robot answer geometric questions when the latest view is occluded. NanoMap searches earlier observations for proximity queries under pose uncertainty.#cite(1) Lee et al. project trajectory samples into stored views and maintain a stopping action.#cite(2) In humanoid locomotion, FootQuery uses predicted touchdowns to retrieve features from earlier depth images.#cite(3) These methods establish that an intended motion can guide a search through depth history. Our setting charges for reading a stored tile. Its timestamp, calibration and self-visibility mask are available at selection, while its target measurements remain hidden.

Occlusion also affects where to sense. Gilhuly et al. identify regions from which an unseen object could threaten an intended trajectory.#cite(4) Hu et al. control camera visibility during mobile grasping.#cite(5) A planner can guide spatial allocation even before a detector sees the relevant object. Cong et al. test hypothetical objects for their effect on the planner and allocate high-resolution perception accordingly.#cite(6) Here a past exposure has already occurred. A useful query must distinguish *histories* that explain the current observation but allow different motions.

== Decisions under an observation budget
An observation has value when it changes a downstream decision. Athena schedules acquisition and reuse around decision variables.#cite(7) Cong and Luong analyze the decision value of spending additional perception compute.#cite(8) The one-step objective here is an instance of the value of information with a fixed clearance verifier. Krause and Guestrin study the evaluation and selection of observations in graphical models.#cite(9) Valancius et al. train a policy to select features conditional on previous acquisitions.#cite(10) The maximization of expected recovery also appears as an enumerated reference in #link(repo+"/tree/v1.1")[DepLoom v1.1].

A related family of methods seeks enough evidence to identify a class or an acceptable decision. EC² favors tests that eliminate cross-class edges.#cite(11) DIRECT combines edge objectives for overlapping decision regions,#cite(12) and active edge evaluation uses decision regions to guide costly graph checks.#cite(13) A test can cut many edges while leaving every possible measured outcome ambiguous for the motion of interest. Conversely, a rare, unambiguous outcome can authorize a step even when the other outcomes distinguish few classes. We implement the first tests of both criteria under matched labels and compare them again when either of two directions would suffice.

== Scope of the contribution
We compute the mean gain, worst hindsight loss and sensitivity of the preferred address to the motion prior on a layered graph. We then separate the effects of ranking, hidden history and the read limit, including the case of bounded observation errors. Finally, we ask when a controller should spend a read given the option to wait or change the order of two visits. Matched simulations isolate the effects of memory, timing and action choice.

#pagebreak()

= Motion verification with a hidden history
== Available information
Let $G=(V,E)$ be a directed graph with layers $V_0, dots, V_T$ at successive exposures. An edge joins two states consistent with the motion bound. The latest observation determines the compatible terminal set $X subset.eq V_T$. A history $omega=(v_0, dots, v_T)$ is a complete path with $v_T in X$. Denote this nonempty set of paths by $Omega$. A vertex is live if at least one such path visits it.

A tile $q$ is a spatial strip at a historical exposure $t_q<T$. The header provides the locations of visible rays. For a state $v in V_(t_q)$ the sensor model predicts the entire bit vector $z_q (v)$. Each bit records a hit on the modeled target surface or its absence. Grouping equal predictions gives a compact pattern code. The planner knows the *mapping* from states to codes. The code for the actual exposure is available only after the read. A real sensor would need a calibrated rule for converting raw depth to these observations.

== From a clearance constraint to a deadline
A request $(i,h)$ specifies one of $K$ motions and an integer dispatch delay $h in {40, dots,80}$ ms. The obstacle can move during the delay and throughout the motion. As $h$ increases, its possible occupied region expands. Thus the passing times for a terminal state $x$ form a prefix. Define $c_i (x)$ as the first failing time, clipped to 40 for an empty prefix and 81 if all times pass. The terminal check includes a prescribed clearance reserve and the full sampled motion to rest.

For the current observation alone, path $i$ passes when $h<b_i$, where $b_i=min_(omega in Omega) c_i (v_T)$. Reading a tile yields a more specific bound. Define
$ Omega_(q,z) &= {omega in Omega : z_q (v_(t_q))=z}, \
  d_i (q,z) &= min_(omega in Omega_(q,z)) c_i (v_T). $ <post>
For a nonempty set, the verifier releases motion $i$ exactly when $h<d_i (q,z)$. An unknown pattern or an empty set triggers a wait. For each possible history, the number of additional requests authorized by the address is
$ g_q (v_(t_q)) = sum_(i=1)^K (d_i (q,z_q (v_(t_q))) - b_i). $ <gain>
Every term is nonnegative because observing the tile restricts the set of histories. The gain counts all requests equally. When the direction and time are known, a single binary pass indicator replaces the vector of deadlines. When either direction suffices, the maximum of those two post-read indicators gives one point for a release. A common feasible direction must exist across all surviving histories.

== An example of the verifier
For the bowl history $(-74,-70,-73)$ mm in the two replays of Figure 1, the older tile shows only background, leaving both first failures at 40 ms. Reading the newer tile in a separate replay yields first failures of 54 and 81 ms. This resolves $14+41=55$ requests. The older tile wins on average because 3,843 histories gain 41 requests each. The newer tile yields 41 on 3,321 histories and 55 on 315 others. The address with the larger mean still requires waiting on the illustrated history.

The visible subset of a tile can depend on the wrist pose. Our headers contain only that geometry, which the selector can reconstruct from the pose history. They contain no summaries of the hidden obstacle. This assumption makes the cost of acquiring a target measurement explicit.

#pagebreak()

= Exact one-tile selection
== Expected recovery without path enumeration
A direct evaluator groups every compatible history by the predicted response to every candidate. The number of histories can grow exponentially in the number of exposures. The key simplification is that the gain in @gain depends on a history only through its state at the candidate exposure. The *value* at this state still depends on every history that shares its predicted pattern.

Let $a(v)$ count all prefixes ending at $v$, and $s(v)$ all suffixes from $v$ to compatible terminals. At a terminal, set $s(x)=1$ for $x in X$ and zero elsewhere. Initialize $e_i (x)=c_i (x)$ on $X$ and $infinity$ elsewhere. For earlier vertices the updates are
$ s(v)=sum_(v->w) s(w), quad e_i (v)=min_(v->w)e_i (w), quad
  d_i (q,z)=min_(v in L_(q,z))e_i (v), $ <passes>
where $L_t$ is the set of live vertices at layer $t$ and $L_(q,z)$ contains the live vertices in layer $t_q$ with pattern $z$. Prefix counts start at one on the first layer and propagate forward by addition. A zero prefix or suffix count excludes the vertex. An empty minimum has value $infinity$.

*Proposition 1.* With a uniform distribution over compatible paths, an optimal deterministic address maximizes
$ mu_q = 1/M sum_(v in L_(t_q)) a(v)s(v) g_q (v), quad M=|Omega|. $ <mean>
*Proof.* Each prefix at $v$ can be combined with every compatible suffix from $v$. Their Cartesian product gives exactly $a(v)s(v)$ histories. Backward induction gives the least terminal deadline along any such suffix. Taking the minimum over live vertices with a common code therefore recovers @post. Grouping the pathwise gain by the vertex at $t_q$ gives @mean. $square$

== Worst loss against a history-informed choice
Write $H(omega)=max_q g_q (v_(t_q))$. The benchmark can name a different address for each history. Its verifier receives the ordinary tile response and uses @post, with no extra information carried by the choice of address. For a fixed address define regret $R_q=max_(omega in Omega)(H(omega)-g_q (v_(t_q)))$ in units of missed requests.

At each vertex let $m(v)$ be the greatest gain of any tile located at that vertex’s layer, or zero if none exists. Compute the largest local gain attainable along a prefix or suffix through $v$. Each maximum can be updated from adjacent layers.
$ P(v) &= max(m(v), max_(u->v) P(u)), \
  S(v) &= max(m(v), max_(v->w) S(w)). $ <maxpass>
Use only live vertices, with zero for a missing neighbor. The two passes preserve the best alternative regardless of whether its exposure precedes, coincides with or follows the proposed read.

#pagebreak()

== Exact worst loss and a robust choice
*Proposition 2.* The worst loss of every tile can be computed from the two passes in @maxpass.
$ R_q = max_(v in L_(t_q)) (max(P(v),S(v))-g_q (v)). $ <regret>
*Proof.* Condition on the vertex at the chosen exposure. The subtracted gain is then fixed. Every alternative occurs on the prefix or suffix, hence is bounded by one of the two maxima. An attaining prefix can be joined to any compatible suffix at that vertex, and conversely. At the same exposure the alternative must use the same vertex. Maximizing over these vertices proves the identity. $square$

Path counting and extremum propagation use standard graph algorithms.#cite(14,15) The local payoff makes these operations sufficient for both objectives. Given pattern codes, let $A=sum_q |V_(t_q)|$. Scoring all addresses takes $O(K(|V|+|E|+A))$ arithmetic operations. This excludes construction of the graph, motion deadlines and predicted bit vectors. The implementation checks for path-count overflow in signed 64-bit arithmetic. If two paths reaching one vertex have different feasible futures, the vertex state must encode the difference.

A zero-loss address is optimal under every distribution on the same paths, with the verifier fixed. The converse follows by concentrating probability on any history where another tile does better. A minimax rule chooses the smallest $R_q$ among deterministic addresses.#cite(16) To interpolate between that choice and the mean, let $p=(1-rho)p_0+rho nu$ with uniform $p_0$ and arbitrary $nu$ on $Omega$.#cite(17) The worst expected hindsight loss is $(1-rho)(EE_(p_0) H-mu_q)+rho R_q$. Dropping the common term gives the score $(1-rho)mu_q-rho R_q$ to maximize.

== Stability of the preferred address
The stability of a Bayes decision depends on the allowed perturbations.#cite(18) For a nominal winner $w$ and competitor $q$, put $Delta_q=mu_w-mu_q$ and $D_q=max_(omega in Omega) (g_q (v_(t_q))-g_w (v_(t_w)))$. Under the mixture above, the largest expected advantage of $q$ is $-(1-rho)Delta_q+rho D_q$. The winner remains optimal for every mixture up to
$ rho^* = min_(q: D_q>0) Delta_q/(Delta_q+D_q), $ <radius>
with value one for an empty minimum. For a threshold below one, a competitor can tie at the threshold and win beyond it. A nominal tie with positive $D_q$ gives zero.

To compute every $D_q$, propagate the *minimum* payoff of $w$ from its own layer in both directions over live edges. At each rival vertex this gives the least winner payoff compatible with that vertex. Subtract it from the rival gain and maximize by address. This additional pass uses the same asymptotic cost. In Figure 1 the older tile has a total advantage of 4,077 requests. Its largest loss to the newer tile is 55 on the history in Section 3.3. The threshold is $rho^* = 4077/(4077+6330 times 55) approx 1.16%$. The minimax rule chooses strip C at $-80$ ms and limits regret to 55 requests, compared with 82 for either of the illustrated addresses.

#pagebreak()

= Experimental design
== Motion and observation models
*Bowl on a rail.* A cup of radius 35 mm moves past a bowl of radius 46 mm on a rail 90 mm ahead. We use stored left and right motions from a MuJoCo kinematic fixture.#cite(19) At each millisecond $u$ of the 100 ms motion, the swept center separation for a present bowl center $x$ and cup displacement $(a_u,b_u)$ must satisfy
$ sqrt((90-a_u)^2+max(0,abs(x-b_u)-0.10(h+u))^2) > 82 " mm". $
The rail speed bound is 0.10 mm/ms. The final millimeter is a reserve. Three exposures 40 ms apart admit 17,925 histories on a 1 mm grid from $-112$ to 112 mm. Two older frames each have three strips. The two batches use different sets of 128 synthetic masks over the same rays, motions and histories. The masks retain 16 mm blocks independently with probability 0.4.

*Moving cartons.* A 200 ms step moves the load 40 mm forward and 26 mm laterally between approaching cartons. We evaluate the requested side with a 2 mm reserve, 4,941 admissible histories, two past exposures and two strips per exposure. There are 40 camera poses, three approaches, eight phases of the 8 mm ray grid and two directions. This gives 1,920 configurations. Both rail fixtures use the v1.1 inputs.

#draw(2,"plane","The new planar fixture. A. The disk center moves on a 6 by 35 grid. The two hollow circles mark the possible load endpoints. B. The self-occlusion mask changes during approach. Each of the first three rows supplies up to three candidate strips. The last row is the current view.")

*Planar disk.* A load of radius 19 mm starts at the origin and follows a raised cosine to $(18,plus.minus 22)$ mm in 120 ms. The disk radius is 22 mm. With 2 mm reserve, the center distance from the current disk position to the load at sample $u$ must exceed $43+0.10(h+u)$ mm. The prediction allows motion in any direction. The archived disk centers stay or move to one axial neighbor on a 4 mm grid every 40 ms, giving 21,262 four-frame histories. Twenty-four camera positions, three approach offsets and four sampling phases give 288 configurations and 180 distinct combinations of phase and visibility masks. MuJoCo rays determine self-occlusion and top-face hits. Two longitudinal tracks of rays sample the disk plane at a lateral pitch of 8 mm. Each historical exposure contributes three strips of up to 16 unmasked bits, for six to nine nonempty addresses over the full buffer. The observation model distinguishes the top face from other surfaces. It discards depth variation within each class.

#pagebreak()

== Recovery and competing selectors
A *recoverable wait* is a history, motion and delay for which current evidence requires waiting and the complete archive permits motion. Recovery is the fraction of those waits that pass after the chosen read, pooling integer counts before division. One address serves both directions in the bowl and plane and the specified direction for cartons. The time window has 41 equally weighted delays. We score a skipped read as zero gain.

*Position coverage.* For a request let $F$ be the clear current states. A possible ray outcome defines the set of present states reachable from past states yielding that outcome. The union of such sets contained in $F$ is a covering lower approximation.#cite(20) Its size, summed over unresolved requests, gives the per-ray score. Coverage on ties ranks first by how many requests have nonempty coverage and uses the per-ray score only among tied candidates. Joint coverage forms the same union using whole-tile patterns. These objectives count possible positions. In cost-constrained feature selection, the positive region counts examples assigned unambiguously to decision classes.#cite(21) Here we credit only unambiguous releases, once for each request and each path producing the response.

*Decision-region controls.* Label each history by its full-archive vector of first failures. For a possible response $z$ let $n_z$ be its multiplicity and $e_z$ the number of unordered pairs with that response but distinct labels. The first EC² test minimizes $sum_z n_z e_z$. For DIRECT, construct one graph per decision region. Each graph merges the region into a single class and partitions outsiders by their membership vectors. Write $e_(j,z)$ for its residual pairs. With constant costs, uniform paths and a common set of regions, the first test minimizes
$ sum_z n_z product_j e_(j,z). $ <direct>
The normalizing factors in DIRECT’s noisy-OR objective are independent of the address.#cite(12) For $m$ disjoint labels the product becomes $e_z^m$. Thus the first tests can disagree even with the same labels. The separate overlap experiment in Section 6 uses the full membership construction.

*Read decisions.* We skip when the corresponding gain or coverage is everywhere zero. The two edge criteria skip on a single class. Recency and random selection act only in groups with varying deadlines and available tiles. At ties we prefer newer exposures, fewer visible rays, then address order. Equal worst losses favor the larger mean. The verifier receives the complete measured tile under every one-read method.

== Design checks and uncertainty
Explicit enumeration checks every posterior deadline, total gain, worst loss and both hindsight totals in all 9,830 groups with variable deadlines. This covers 65,487 candidate addresses. A second pass checks every competing advantage in groups with positive gain. The graph and enumeration agree throughout.

For paired differences we resample 128 entire masks per bowl batch, 40 camera blocks for cartons or 24 for the plane, with replacement 20,000 times. The reported ranges are the 2.5th and 97.5th percentiles of pooled differences. They describe sensitivity to the sampled views within each fixture. Reused trajectories and neighboring delays remain together within a block.

*Design history.* The two rail studies are retrospective. The planar study and its follow-up task use separate camera sets and observation phases. We report the complete grids of assumed transaction times in the repository. Shared-gate, DIRECT and simpler two-read controls followed the initial route study.

#pagebreak()

= Single-read results
== Recovery with equal access to the archive
#results(1,"Recovery as a percentage of waits resolved by the full archive. The first row gives the denominator. The half mixture uses equal nominal and worst-loss weights. All one-read methods share a maximum of one address per query.",
 ("Rule","Bowl 1","Bowl 2","Cartons","Plane"),(
 ("Recoverable waits","39,543,751","38,126,824","8,374,287","18,431,921"),
 ("Recent","10.26","11.75","25.20","19.95"),
 ("Uniform random","25.42","26.34","52.75","26.78"),
 ("Coverage on ties","56.34","58.39","91.45","69.63"),
 ("Per-ray coverage","58.07","59.57","94.99","76.09"),
 ("Joint coverage","58.86","60.90","94.99","78.92"),
 ("EC², first test","54.93","57.70","96.16","73.07"),
 ("DIRECT, first test","54.32","56.91","96.16","72.75"),
 ("Mean, per-ray read gate","60.10","62.29","96.61","84.90"),
 ("Mean, graph or enumeration","60.10","62.29","96.61","86.10"),
 ("Half mixture","59.04","60.98","96.40","85.84"),
 ("Minimax regret","59.04","60.98","95.31","85.10"),
 ))
The nominal mean maximizes this replay metric by construction. The comparison measures how much the simpler objectives leave unresolved. The gain over per-ray coverage is 2.04 and 2.72 percentage points (pp) in the two bowl batches, 1.62 pp with cartons and 10.01 pp on the plane. The two edge objectives differ in 137 planar groups and give identical choices in the carton replay.

On the plane the mean selects 2,525,000 reads, compared with 2,439,467 for per-ray coverage and 2,527,106 for the edge tests. Requiring the mean to read only where per-ray coverage triggers gives 1,623,018 additional recoveries at equal read count, or 8.81 pp (paired range 7.53 to 11.04). Removing that restriction adds 222,196 recoveries for 85,533 more reads. Under the common gate all 24 camera blocks favor the mean.

== Overlapping decisions at a known time
At 60 ms, suppose either direction is acceptable. A history belongs to the region for each direction the full archive clears, or to a separate wait region when neither passes. We include groups where the current observation clears neither and at least one history is recoverable. Each tile earns one point when its actual outcome leaves a direction that works for every remaining history.

In the 112 planar groups containing histories where both directions pass, 176,157 waits are recoverable. DIRECT’s first test resolves 161,333 (91.59%), EC² on disjoint membership codes resolves 164,189 (93.21%), and maximizing the probability of a common direction resolves 168,394 (95.59%). The last difference from DIRECT is 4.01 pp. Six camera blocks contribute a gain and 18 tie. All methods here take one test at most.

Across all 1,342 eligible planar groups at 60 ms, including mutually exclusive directions, the three rates are 78.02%, 79.22% and 87.75%. The first-test difference between the mean rule and DIRECT thus depends on which decision regions are present. Treating a history that clears both directions as worth two points changes just ten recovered waits on this fixture.

#pagebreak()

== Separating the sources of missed requests
The planar test has 237,698,496 requests that pass at the true state. Current observations authorize 194,984,958 of them, leaving 42,713,538 excess waits. Even the complete archive resolves only 43.15% of these. With this broader denominator the mean rule resolves 37.16% and per-ray coverage resolves 32.84%. The 86.10% in Table 1 uses the smaller denominator of 18,431,921 recoverable waits.

Let $F$ count requests recovered by the full archive. A history-informed evaluator can test each tile separately with the ordinary verifier and count a request if any tile succeeds. Call this count $U$. If the evaluator must choose one address per history for the entire request set, the total is $H_* = sum_omega H(omega)$, summed across groups. A selector seeing only the current observation achieves at most $B=sum_"groups" M max_q mu_q$. Write $Q$ for the recovery count of per-ray coverage. Then
$ F-Q=(F-U)+(U-H_*)+(H_*-B)+(B-Q). $ <gaps>
Each term is nonnegative. From left to right, the terms measure the need to combine tiles, the cost of sharing one address across requests, the loss from hiding the realized history and the remaining loss from ranking and skipping. The two hindsight counts use additional information solely to pick the address. The verifier always uses the same response class.

#draw(3,"gap","Share of all recoverable waits. Navy and green together give the best expected one-tile result with the history hidden. The shared-tile segment is below 0.02 percentage points in both bowl batches and zero in the other two rows.")

For Bowl 1 the 41.93 pp missing under per-ray coverage consist of 4.43 pp requiring combined evidence, 0.006 pp from sharing an address, 35.46 pp from the hidden history and 2.04 pp from ranking. A new score using the same information can address only the last term. On the plane, ranking costs 10.01 pp, close to the 10.63 pp cost of the hidden history. Combining tiles accounts for another 3.27 pp.

The hindsight counts also admit a graph calculation. For any positive threshold, remove vertices whose local best gain reaches it. Subtract the remaining path count from $M$ to count histories that reach the threshold at least once. Summing over thresholds gives the shared-address hindsight total. Applying this procedure separately to each motion and summing gives $U$, because each tile resolves a prefix of the outstanding times for that motion.

== Information available at selection
Revealing the requested direction before the read increases mean recovery from 60.10% to 66.40% in Bowl 1 and from 86.10% to 87.20% on the plane. Supplying the delay as well yields 66.75% and 88.48%. These alternatives keep history hidden. Their gains can exceed the small sharing term in @gaps because the latter is measured *after* revealing the history. The order in which information is granted matters.

#pagebreak()

= Sensitivity to motion and sensing assumptions
== Changes in the distribution of histories
A rule can have high nominal recovery and still lose many requests to another address on one compatible trajectory. For each active group, we compute the largest loss over histories and average these maxima with weights proportional to group size. An active group admits at least one positive single-tile gain. The loss unit is one request out of 82 in the two-direction cases or 41 for cartons.

#results(2,"Stability of the mean winner and average groupwise worst loss. The first pair of columns counts groups with a universally optimal choice. The mass column weights them by history count. Fragile is the percentage of active history mass in groups with a stability threshold below 5%.",
 ("Fixture","Universal","Active","Mass","Fragile","Mean","Half","Minimax"),(
 ("Bowl 1","238","366","7.50%","33.90%","69.22","67.42","67.42"),
 ("Bowl 2","226","354","7.44%","32.53%","71.08","68.31","68.31"),
 ("Cartons","896","1,627","68.16%","11.03%","4.81","4.16","4.11"),
 ("Plane","3,492","5,599","35.73%","41.47%","18.03","17.60","17.57"),
 ),sz:9.8pt)
The largest groups are often the ambiguous ones. In Bowl 1 a universal winner exists in 65% of active groups, yet these groups contain only 7.50% of active histories. On the plane, the half mixture reduces average worst loss from 18.03 to 17.60 requests at a nominal recovery cost of 0.26 pp. The minimax choice reduces it to 17.57 at a cost of 1.01 pp. The criterion controls missed opportunities, while the verifier handles motion clearance.

== Motion reweighting
Within each observation group we reweight histories by $2^(-L)$, $2^(-y)$ or $2^y$, with $L$ the total Manhattan travel and $y$ the signed net lateral displacement in millimeters. Each group keeps its original mass. All paths remain eligible for verification. The matched mean uses the generating weights, a reference for the value of knowing that distribution.

#results(3,"Recovery (%) under alternative motion weights. Every rule except the matched mean retains its nominal choice.",
 ("Fixture and weights","Per ray","Mean","Half","Minimax","Matched mean"),(
 ("Plane, short travel","80.38","89.39","89.09","88.16","89.86"),
 ("Plane, negative","77.73","84.92","85.27","84.81","90.59"),
 ("Plane, positive","79.72","86.00","85.71","84.86","90.90"),
 ("Cartons, negative","93.34","92.93","93.50","92.78","94.06"),
 ("Cartons, positive","98.63","98.96","98.59","98.42","98.96"),
 ))
With negative carton displacement the nominal mean falls below per-ray coverage. The half mixture performs better in that case, yet it trails the nominal mean under positive displacement. The worst mixture in @radius concentrates on a specific compatible path. A directional change in motion shifts probability across many paths and need not reverse the ranking in the same way.

#pagebreak()

== A continuous registration error
The preceding experiment varies the probabilities of feasible histories. A calibration error changes which histories the controller considers possible. The observation model places the apparent disk center at $x-(0,delta)$ for a true center $x$ and a fixed unknown lateral offset $delta in [-2,2]$ mm. The shift applies to all four exposures. The tool mask and the physical clearance test remain in robot coordinates.

For a sampled ray intercept $p$ and disk center $x$, write $(a,b)=x-p$ in the plane. The disk covers the sample when
$ b-sqrt(22^2-a^2) <= delta <= b+sqrt(22^2-a^2) $
for $abs(a)<=22$. Sorting all interval endpoints inside the uncertainty range gives 22 breakpoints per sampling phase. Between consecutive breakpoints all predicted bits are constant. At each breakpoint the observed vector equals the vector on one adjacent interval. We check this explicitly for every phase. Thus 23 representatives cover the entire offset interval for these samples and grid states.

We duplicate the motion graph once per representative and allow transitions only within a copy. This preserves a common offset across time. The selector assigns equal prior mass to each copy before conditioning. For evaluation with a uniform physical offset we weight the counts for each interval by its width and pool before division.

#draw(4,"offset","Lateral registration error in the planar replay. A. A wrong release violates the sampled clearance criterion at the true state. B. Correct releases divided by all requests that pass at the true state. The three-offset model uses −2, 0 and +2 mm. Its three exact test points miss the errors in between.")

At $+1$ mm, the three-offset model issues 2,723,419 wrong releases among 192,726,475 authorizations (1.41%). The interval model retains every compatible history. It issues zero wrong releases under this offset model and raises correct coverage from 79.93% to 84.45%. Some formerly unknown readings now have a valid explanation. With perfect alignment, the extra explanations reduce correct coverage from 88.71% for the nominal model to 85.78%.

Averaged over a uniform offset, the nominal, three-offset and interval models give wrong-release fractions of 1.34%, 0.71% and 0%, and correct coverage of 64.32%, 81.44% and 84.27%. The exact interval reduction uses known disk size, grid-valued centers, top-face observations and one constant translation. Changing self-occlusion, rotation or independent depth errors would require additional observation states.

#pagebreak()

== Observation support in recorded depth
In a real depth image, the surface predicted at an annotated pose can fall behind another object, receive no depth or differ from the measured distance. We use the TUD-L test sequences from BOP to examine how often a candidate survives repeated consistency checks.#cite(22) The benchmark supplies camera calibration, object models and poses initialized by manual alignment and propagated with iterative closest point registration. These annotations serve as references for a sensor diagnostic.

For each of three objects and eight lighting conditions, we take eight consecutive exposures centered at the midpoint of the sequence. We split them into two four-frame clips. A $4 times 4$ grid in the first annotated bounding box supplies 16 fixed pixel locations for all four frames. We cast those rays into the transformed evaluation mesh. We compare the optical-axis depth of each predicted first intersection with the recorded depth. A ray missing the mesh places no constraint on that track.

At a tolerance of 10 mm, demanding a valid and consistent depth at every predicted intersection retains just 2 of 48 midpoint tracks. Ignoring missing measurements retains 5. Accepting both missing returns and any nearer surface as possible occlusion raises the count to 9. A single missing or inconsistent return can therefore eliminate an otherwise plausible four-frame explanation.

*Temporal evaluation.* We evaluate a relaxed consistency rule motivated by set-membership localization with outliers.#cite(23) For each track, count the fraction of valid predicted hits with absolute depth error above 10 mm. Use the maximum fraction on the midpoint clips of the other two objects as the cutoff. The cutoffs are $17/35$, $17/35$ and $8/17$. The rule and tolerance reflect the midpoint results. We freeze them and take two more eight-frame windows per sequence, centered at one quarter and three quarters. This gives 96 disjoint four-frame clips of the same objects and lighting conditions.

#results(4,"Recorded-depth consistency on the additional windows. Each reference has four alternatives per shift magnitude, translated in either sign along the horizontal or optical camera axis. Unique counts clips in which the reference alone survives among the nine tracks.",
 ("Acceptance rule","Reference / 96","Unique / 96","20 mm / 384","40 mm / 384"),(
 ("Strict","6","6","0","0"),
 ("Ignore missing","8","8","0","0"),
 ("Allow nearer returns","16","0","58","51"),
 ("Mismatch fraction","95","54","64","14"),
 ),sz:9.7pt)
The mismatch rule retains 31 of 32 reference tracks for the first object and all 32 for each of the others. In 41 clips the reference survives alongside at least one translated candidate. One clip retains no candidate. The test gives the observation model the annotated grid and the reference among the alternatives. It measures consistency under those conditions. Turning the remaining ambiguity into a motion decision requires a model of all physically plausible trajectories, including those absent from this nine-track set.

#pagebreak()

== Selecting a tile under bounded observation errors
We return to the four replays to test how a sensing error can change the preferred address. The current observation is exact. Up to $b$ of the historical bits in the chosen tile may flip at arbitrary locations. This is a controlled fault model. The recorded depths above give continuous residuals and missing values, with no known bound on binary substitutions.

*Response and guarantee.* For a received word $y$, retain every feasible pattern $z'$ whose Hamming distance from $y$ is at most $b$. Take the minimum deadline over the retained patterns for each motion. An empty result requires a wait. Before reading, a clean prediction $z$ can guarantee only the requests that pass for every possible $y$. Define
$ d_i^((b)) (q,z)=min_(z': d_H (z,z')<=2b) d_i (q,z'). $ <ball>
Here the minimum ranges over feasible clean patterns. This expression uses the classical intersection criterion for Hamming balls.#cite(24) Any two clean words consistent with a common reading differ on at most $2b$ bits. Conversely, when they differ on at most $2b$ bits, split the differing positions into two sets of at most $b$ and copy one set from each word. Both clean words can then generate the same reading. Hence @ball gives the exact worst first failure for each motion.

Replacing the deadline in @gain by @ball makes @mean count requests that pass for all allowed corruptions. A different corruption can witness failure for each request. Distances are precomputed among the distinct words of each tile. If there are $J_q$ patterns, evaluating the dense minima adds $O(K sum_q J_q^2)$ work. We check the one-error result on all 65,487 addresses by explicitly generating every single substitution and the clean reading.

#results(5,"Guaranteed recovery (%) relative to the clean full archive. Within each row group the verifier is identical. The nominal selector uses the address picked for an error-free archive. The robust selector ranks by the guarantee.",
 ("Historical errors and ranking","Bowl 1","Bowl 2","Cartons","Plane"),(
 ("One, per ray","34.56","35.04","22.13","23.67"),
 ("One, nominal mean","35.11","37.37","22.13","17.92"),
 ("One, robust mean","38.64","40.78","22.13","25.43"),
 ("Two, nominal mean","4.35","4.40","2.89","4.44"),
 ("Two, robust mean","5.61","5.98","3.49","11.04"),
 ))
In the planar replay, optimizing for one error adds 1,383,681 guaranteed recoveries over the nominal address. All 678 changes among positive-guarantee groups strictly improve the count. Retaining the nominal read trigger gives the same guarantee.

A follow-up comparison fixes the one-error verifier and the nominal read trigger. One selector maximizes recovery with clean readings, breaking ties by the guarantee. The other reverses these priorities. On the plane their clean rates are 50.27% and 48.89%. Their guarantees are 24.17% and 25.43%. Accounting for the verifier itself explains much of the improvement over the nominal selection. Optimizing the guarantee adds 1.26 pp at a clean cost of 1.38 pp. The carton fixture gives identical rates under both choices.

#pagebreak()

= Computation and the cost of a read
== Computing identical decisions
On a Core i9-13900H running Windows, Python 3.12.14 and NumPy 2.5.5, we time the graph and an enumerator on identical posterior and regret calculations. Both have precomputed pattern codes. The graph has prefix counts and the enumerator receives compatible paths. For camera 1, central approach and zero phase, the largest current group contains 6,136 four-frame histories. Median scoring time across 11 batches is 0.872 ms on the graph and 15.60 ms by enumeration. Grouping the predicted patterns takes another 0.992 ms. Repeating the oldest mask for a longer history produces 664,430 paths at six past exposures and over $2 times 10^15$ at twenty. This is a scaling test with fixed state width.

#draw(5,"cost","A. CPU medians for the same mean and regret outputs, on a log scale. B. Fraction of the archive’s recoverable waits at 40 ms that still pass when reads take time. Lines join tested costs. The batched archive takes one transaction. The serial archive needs one per available tile.")

For mean gain alone, a stronger alternative stores the number of paths from each pattern to each terminal. A query sums over the compatible columns and takes minima over entries with positive counts. For the most frequent group at each of 24 cameras, we time nine batches in shuffled order, fixing central approach and zero phase. The median across camera medians is 902 µs with precomputed path codes, 224 µs for mean-only graph scoring and 39 µs with the index. Index construction takes 5.95 ms. The index is attractive when many observations reuse fixed visibility and motion geometry. It trades the graph’s online propagation for a table with one entry per pattern and terminal state. The reference group uses a 599,832-byte index.

== Cost of a resident archive lookup
For the nine tiles of the reference group, each visible pattern fits in two bytes. A fresh graph evaluation including a read and verification takes 917 µs. Reading all nine resident tiles and propagating the compatible state set takes 79 µs. With decisions compiled for that group, a single lookup takes 0.31 µs and nine individual reads with a joint lookup take 2.79 µs. A single contiguous 18-byte read and joint lookup takes just 0.18 µs. The full table has 370 joint keys, compared with 23 entries in the selected-tile lookup, including incompatible codes.

These measurements favor packed local access for this small archive. Selective retrieval becomes a systems question when exposures are stored separately or require decoding. The next test measures the decoding cost of a simulated depth archive on the same machine. A separate sensitivity study assigns service costs explicitly.

#pagebreak()

== Dense depth and the cost of decoding
A packed binary archive assumes someone has already identified the relevant surface at ingestion. To measure the cost of doing this later, we regenerate dense range data in MuJoCo. At each of the 24 central-approach, phase-zero camera configurations we take the most frequent current observation. The mean rule skips one of these groups. For each remaining group we draw eight distinct compatible histories, giving 184 paired cases. Selection and the response tables are fixed before the realized samples are accessed.

Each past frame contains 384 by 144 single-precision first-return ranges. Rays pass through a regular grid on the target plane. A band contains 128 rows. These are calibrated simulated samples, so the visible points specified in a tile header occur at exact array locations. We compress each band independently, each frame independently, or the entire archive as one block with zlib level 1. For comparison we also retain raw arrays and pre-extracted bits.

#results(6,"Median and 95th percentile across 184 per-history median access times. Bytes denote median compressed payload or bytes sampled from raw arrays, excluding memory-system overhead. Lookup tables are already resident.",
 ("Storage and access","Bytes","Median µs","95th µs"),(
 ("One compressed band","56,076.5","303.25","328.16"),
 ("All nonempty bands","463,099.5","2,521.15","2,673.57"),
 ("One compressed frame","158,003.5","840.55","896.80"),
 ("All compressed frames","471,089.5","2,528.25","2,676.95"),
 ("One compressed archive","464,588.0","2,564.80","2,749.49"),
 ("Raw samples, one tile","64","2.27","2.50"),
 ("Raw samples, all tiles","500","18.89","20.20"),
 ("Extracted bits, one tile","2","0.069","0.077"),
 ("Extracted bits, all tiles","17","0.072","0.080"),
 ))
For each case we shuffle access methods across 11 batches and measure decompression where applicable, extraction of the permitted visible bits, and lookup of the posterior deadline. Every decoded pattern matches its independently predicted code. Each lookup agrees with the corresponding table for that address or full archive. The one-tile and full-archive verifiers can return different deadlines.

== Selection, decoding and verification together
We repeat all 184 cases with online selection and verification. Geometry, visibility masks, predicted codes and the current set are resident. Both the mean-only graph and the full read filter the candidate states after decoding, with no precomputed table of posterior decisions. The full read skips selection. We randomize execution order in each of 11 batches.

With independently compressed bands, the mean-only query takes a median 0.575 ms against 2.697 ms for a full read. It is faster in all 184 paired case medians. Computing worst loss as well and using the resulting deadline table takes 0.695 ms. The fixed-geometry index takes 0.370 ms. With raw arrays, full filtering takes 0.041 ms against 0.261 ms for the mean-only graph. Even the indexed selector takes 0.057 ms. Pre-extracted bits further favor a full read.

The full archive releases 1,123 additional requests on these histories before charging latency. The mean releases 999 and per-ray coverage 851. Selective access trades some opportunities for lower decoding cost. The following comparison varies transaction cost explicitly, independently of these CPU measurements.

#pagebreak()

== One or two transactions before dispatch
For a known motion, we start service at 40 ms. A tile costs $tau$ ms and a release after $k$ sequential transactions uses $h_k=40+k tau$. We count a release only if $h_k<=80$ and the post-read lower deadline exceeds $h_k$. Precomputed decisions are available at the start of service. This model isolates transaction cost from CPU time. The reference is the 500,010 planar waits resolvable by a complete archive at 40 ms, among 12,246,912 history–direction requests.

A fixed pair policy picks two addresses and pays both costs. An early-stop variant commits to the pair but releases on the first response whenever possible. It also skips the second transaction if no continuation with that tile can help. A greedy policy selects the best single read, then chooses a second address conditional on the response. It skips if no single address can succeed. A two-step policy optimizes both choices in advance, including branches where only joint evidence can resolve the request.

For an initial address $q$ and return $z$, let $n_z=|Omega_(q,z)|$. Let $A_z$ be $n_z$ if the first observation suffices at $h_1$ and zero otherwise. Write $B_(z,r)$ for the number of histories in that branch that would pass after a second read $r$ at $h_2$. The best two-step value is
$ max_q sum_z max(A_z, max_(r!=q) B_(z,r)). $ <two>
Branches share only the first address. Restricting the graph to the vertices with first code $z$ makes the second decision an ordinary one-read problem for the later deadline. A branch can stop when the first response suffices or every compatible terminal misses the second deadline.

#results(7,"Additional requests released as a percentage of the 40 ms reference. The last column counts tile transfers at 2 ms, including unsuccessful reads. The batched archive pays for one transaction even though it transfers all tiles.",
 ("Policy","0 ms","1 ms","2 ms","4 ms","8 ms","Tiles at 2 ms"),(
 ("Best single","89.55","89.55","89.55","79.84","62.73","2,342,873"),
 ("Fixed pair","96.86","96.86","87.08","68.43","56.34","4,492,996"),
 ("Pair, early stop","96.86","96.86","95.91","85.33","67.27","2,835,528"),
 ("Greedy, up to two","97.43","97.43","96.02","85.34","67.50","2,930,659"),
 ("Optimal, up to two","97.92","97.92","96.66","86.13","67.97","2,993,151"),
 ("Serial archive","100.00","77.81","58.22","48.55","0.00","14,149,219"),
 ("Batched archive","100.00","100.00","100.00","90.50","71.49","19,067,033"),
 ),sz:9.8pt)
At 2 ms the fixed pair loses to a single read. Early stopping recovers 44,118 additional requests over the fixed pair. Adapting the second address adds 3,755 more. The conditional graph solver and direct two-step enumeration agree on 483,297 releases and 2,993,151 transfers over 3,240 variable groups. This extension can require a new graph pass for each first response. Among 161,289 candidate first responses, 28,382 allow immediate motion, and 47,000 have no feasible second-stage release. An upper bound on the remaining recoveries eliminates 3,144 branches that cannot improve the incumbent policy. The solver evaluates the remaining 82,763.

The best two-stage policy also improves on choosing the first address greedily. At 2 ms it adds 3,201 releases, or 0.64 pp, at the cost of 62,492 extra tile transfers. Choosing the second address adaptively accounts for a much smaller change than allowing an early stop.

#pagebreak()

= Repeated decisions and task completion
== First release with new observations
A one-step score counts many delays and sometimes two directions for the same observation. An episode presents one requested motion, one actual delay and the option to wait. We sample 128 episodes per planar configuration, for 36,864 paired episodes. Each starts with a uniformly sampled four-frame history. Later transitions draw uniformly from legal neighbors including staying still. The requested direction remains fixed. Dispatch delay is uniform over 40–80 ms, drawn independently for each decision and shared across controllers. Here every method receives the same exogenous delay.

The controller can try six times, 80 ms apart. A wait brings two new exposures into a rolling four-frame buffer. The load remains at rest until release. Scoring uses the requested direction and the full time window. Each accepted motion follows the prescribed trajectory. We check the linearly interpolated obstacle and the load every millisecond. No released motion breaches the 2 mm reserve in these episodes. The episode ends on the first release or at 480 ms. A wait can therefore let the controller succeed without reading any older tile if the obstacle later moves into view.

#results(8,"Releases within 480 ms. Mean time assigns 480 ms to every unresolved episode. Reads count retrospective tile accesses. The streaming filter processes an extra 207,230 complete exposures.",
 ("Observation policy","Releases","Rate","Mean ms","Reads"),(
 ("Current frame","18,582","50.41%","291.44","0"),
 ("Per-ray coverage","19,407","52.64%","281.18","30,005"),
 ("Joint coverage","19,427","52.70%","280.76","35,399"),
 ("EC²","19,405","52.64%","281.16","35,747"),
 ("Mean with per-ray gate","19,479","52.84%","280.09","29,715"),
 ("Mean","19,515","52.94%","279.72","35,052"),
 ("Full rolling archive","19,627","53.24%","278.20","313,894"),
 ("Retain decision frames","18,596","50.44%","291.36","0"),
 ("Retain reads, per ray","19,440","52.73%","280.90","24,242"),
 ("Retain reads, mean","19,536","52.99%","279.57","26,737"),
 ("Stream every exposure","19,632","53.26%","278.16","0"),
 ))
Relative to per-ray coverage, the mean releases 140 additional episodes and misses 32, a net 108 or 0.29 pp (paired range 0.18 to 0.42). The difference with the same read gate is 72 episodes. Aggregate reads can differ even with a common gate because an earlier release ends further queries.

An additional controller retains all decision frames and previously acquired tile readings. It carries the reachable set into the oldest active layer and assigns equal weight to each surviving suffix. With this memory the mean gains 96 releases over per-ray coverage (0.26 pp). Updating the feasible set at every exposure yields another 96 releases over the mean with memory. Streaming is a strong alternative when its continuous processing cost is affordable.

#pagebreak()

== Four alternating visits under a deadline
A second task requires the load to alternate between two targets for four visits, returning to rest at the origin each time. An out-and-back excursion lasts 240 ms. A successful command occupies a 320 ms slot including delay and dwell. A wait uses 80 ms. The 1,920 ms horizon therefore permits eight waits. Past exposures now depend on the tool’s previous motions. The disk stays in the half-plane $x>=56$ mm, so the verifier intersects its speed envelope with that constraint during the excursion. We retain the 1 ms sampling interval and the 2 mm reserve.

The test uses 12 new camera positions, two approaches, two sampling phases and 64 trajectories per configuration for each motion model. The initial disk center is uniform. Each transition either samples a legal neighbor including stay, or, in the persistent model, repeats the last nonzero increment with probability 0.8 when feasible. A stay resets persistence. Every controller sees the same disturbance stream for a given trial. It learns the next target and transaction cost before reading. The mean and two-step rules optimize each decision under uniform path weights. A controller that can proceed from the current view does so at 40 ms. Otherwise each transaction adds its stated cost. All historical selectors except the continuous filter start a fresh four-frame query at every decision.

#results(9,"Completed four-visit tasks out of 3,072 per column. All results assume 2 ms per transaction. The tile columns count transfers. The continuous filter uses complete exposures. A batched transfer contains every available tile.",
 ("Policy","Uniform","Tiles","Persistent","Tiles"),(
 ("Current view","849","0","1,129","0"),
 ("Per ray","869","6,425","1,204","6,585"),
 ("EC², first test","864","11,893","1,208","10,068"),
 ("DIRECT, first test","863","11,899","1,207","10,077"),
 ("Mean, per-ray gate","869","6,373","1,200","6,595"),
 ("Mean","869","11,747","1,211","10,024"),
 ("Fixed pair, early stop","869","19,618","1,222","16,898"),
 ("Greedy, up to two","870","15,473","1,224","14,458"),
 ("Optimal, up to two","871","20,745","1,227","17,230"),
 ("Serial archive","866","85,482","1,202","74,593"),
 ("Batched archive","872","104,763","1,234","87,610"),
 ("Stream every exposure","881","0","1,291","0"),
 ))
#draw(6,"visits","Paired completion differences at an assumed 2 ms per transaction. The central points count extra completions minus lost completions, divided by all trials. A tie can hide a change in the number of individual visits.",w:93%)

#pagebreak()

= From a released motion to a completed route
== What the two percentages measure
The 8.81 pp in Section 6 and the 0.23 pp in Table 9 measure different interventions. In the planar replay a request specifies one of two directions and one of 41 possible delays. The denominator includes only waits that a complete archive resolves. Changing the address on exactly the same 2,439,467 reads adds 1,623,018 recoveries among 18,431,921 such waits. A single observation can contribute to many requests.

The route specifies one direction and charges 2 ms per read. The camera poses, motion distribution and clearance calculation also change. The check now includes the return stroke and the disk’s workspace limit. A controller can retry after 80 ms. Each trajectory contributes one binary outcome. For the 0.23 pp comparison, the mean and per-ray rules each choose when to read. The mean makes 10,024 reads against 6,585 for per-ray coverage in the persistent group. At the original trigger the mean completes 1,200 persistent routes, four fewer than per-ray coverage. This comparison also changes later observations whenever the selected motion changes.

== Replaying the same decision states
To isolate the address choice, we freeze the states reached by per-ray coverage and replay each alternative once at those states. The full archive is available in one diagnostic transaction at 42 ms. The counts include all attempts recorded under the original stopping rule, even if four visits have already become infeasible.

#results(10,"Additional releases on the per-ray schedule. Archive counts blocked requests resolved by all tiles. Free counts immediate releases. Paid policies share the clearance test at 42 ms.",
 ("Motion","Attempts","Free","Archive","Per ray","Same gate","Mean"),(
 ("Uniform","44,911","5,406","369","296","308","327"),
 ("Persistent","37,718","8,006","611","448","441","493"),
 ))
Only 611 of 29,712 blocked attempts under persistence admit a release with the archive. At equal triggers the mean gains 11 and loses 18 of these opportunities. Allowing it to request additional tiles raises its tally to 493. The large planar ranking gain has already disappeared at the decision level on this distribution.

#draw(7,"schedules","Original mean and per-ray runs under persistence. The top strip covers every route. The expanded strip shows only trials in which a command was first issued at a different time.")

Of the 70 differing schedules, 28 miss the deadline even with the current disk center revealed at every decision. The two policies both fail on 45 schedules and both succeed on ten. The remaining 11 wins and four losses give $(11-4)/3072$, or 0.23 pp. The corresponding uniform comparison changes 39 schedules without changing a single completion outcome.

#pagebreak()

== Varying the request, clearance test and camera layout
We repeated the one-step comparison on every four-frame walk of the planar lattice. The 21,262 walks all have equal weight within each configuration. For the original layout we use the 288 combinations of camera, approach and sampling phase from Section 5. For the route layout we use all 48 combinations at the initial decision of Section 9.2. This comparison uses only initial views.

#results(11,"Gain from ranking by the mean instead of per-ray coverage. Each row uses its own common read trigger. Eligible counts waits resolved by the full archive. Per ray and Mean count recoveries.",
 ("Layout and clearance","Query","Eligible","Per ray","Mean","Gain (pp)"),(
 ("Plane, outward","Window","18,431,921","14,025,326","15,648,344","8.81"),
 ("Plane, outward","Known","500,010","389,498","423,204","6.74"),
 ("Route, outward","Window","4,874,955","3,685,039","3,882,142","4.04"),
 ("Route, outward","Known","134,525","108,398","112,195","2.82"),
 ("Plane, return","Window","12,387,886","9,020,441","10,390,333","11.06"),
 ("Plane, return","Known","226,710","147,789","180,625","14.48"),
 ("Route, return","Window","5,039,903","4,056,001","4,305,486","4.95"),
 ("Route, return","Known","136,701","116,397","119,783","2.48"),
 ))
*Window* uses one tile choice for all directions and delays. *Known* gives each selector a specific direction, skips motions clear at 40 ms and evaluates any read at 42 ms. *Outward* checks the approach to the waypoint. *Return* checks the complete excursion with the disk confined to its workspace.

The apparent advantage depends on the interaction between geometry and the decision. Under the outward test, specifying the request reduces the gain from 8.81 to 6.74 pp. Changing to the route layout reduces it to 2.82 pp. Checking the full return brings it to 2.48 pp. At the original cameras, the full return test instead widens the gap to 14.48 pp for a known request. These changes depend on which requests enter the denominator.

The last row still assigns equal weight to every compatible walk at initialization. On the actual per-ray schedule the robot repeatedly sees histories shaped by earlier visits and by the disk’s motion. Among recoverable attempts the matched ranking gains 12 of 369 under uniform transitions and loses seven of 611 under persistence. Its objective counts histories equally. The simulator draws transitions from a state-dependent distribution, and the controller chooses which states to revisit. Both changes affect the value of a response.

#pagebreak()

= Joint decisions under a route deadline
== When another direction is available
In a fixed sequence, a clear first visit gives the controller little reason to inspect the past. Consider instead two rounds of service. Each round requires a visit to A and a visit to B, in either order. The next round starts after both returns. The load, camera, disk, trajectory, wait and deadline remain those of Section 9. Each policy in this task has the same freedom to choose the first side. This second task asks whether reading can improve a decision even while one motion already passes.

#draw(8,"order","A development trajectory in the second round. Dots show possible disk centers on a cropped lattice, with color marking the feasible subset. The tile discloses six visible bits. The two schedules agree up to 1,040 ms. The last failed retry at 1,600 ms leaves too little time for a visit.")

A is clear at 1,040 ms. Waiting or visiting A immediately gives a best estimated completion probability of 32.06%. Before accessing the tile, the controller estimates 34.14% if it reads and then chooses an action. The observed pattern leaves three of 38 possible current centers. B now passes too. Taking B first leaves A available at 1,360 ms. With A first, B stays blocked at every remaining decision. Both policies start this round with one read left.

== A counterexample to spending the last read
In a second development trajectory, B is available at 720 ms. The forecast assigns 55.98% to the best free action and 59.36% to reading. The measured tile leaves all four centers possible. Both controllers visit B, but only the controller that skipped the read can still query the archive at 1,040 ms. It uses that query to verify A. The other controller runs out of time. These two selected traces identify opposite effects of reserving access. Section 12 measures their net effect on new disturbances.

#pagebreak()

== Valuing a read before observing its contents
Let $I$ contain the current observation, the known tool poses, the feasible histories retained from earlier decisions, the outstanding visits, the remaining time and the remaining read budget. Write $C_h (I)$ for the set of outstanding directions that pass the clearance check for every compatible center at delay $h$. Include the action $W$ for one wait. At most one historical tile may be read per decision. Its response $z$ restricts $I$ to $I_(q z)$ and consumes one credit.

Let $F(I,a)$ be the forecast probability that the route finishes by the deadline if the controller first takes $a$ and then uses only free views. The best free choice and the value of querying tile $q$ are
$ V_0 (I) &= max_(a in C_40 (I) union {W}) F(I,a), \
  V_q (I) &= sum_z p(z | I,q) max_(a in C_42 (I_(q z)) union {W}) F(I_(q z),a). $
Here a subscript on $C$ specifies milliseconds. The maximization inside the sum chooses a common action for every history with the same response. The address itself must be chosen before that response. Only the measured branch determines the command.

A candidate must have a possible response adding a direction to the free set. Define its probability of doing so as
$ U_q (I) = sum_z p(z | I,q) bold(1) [C_42 (I_(q z)) without C_40 (I) != emptyset]. $
The joint policy takes the highest $V_q$ among tiles with $U_q>0$ if a credit remains and $V_q>V_0+0.01$. Otherwise it takes the best free action. The 0.01 threshold, chosen on development trajectories, prices a scarce read in units of estimated completion probability. It is separate from the 2 ms transaction. A single-candidate variant scores all tiles by $U_q$ and evaluates $V_q$ only for the winner.

== Computing a continuation
At each decision we restrict the four most recent exposure layers to states consistent with acquired evidence. A feasible edge joins neighbors or a stay. The prediction starts uniformly over centers at the oldest layer with zero incoming displacement. It mixes the two motion laws equally before conditioning on the retained constraints. For each possible return we sum the joint probability mass by motion law and incoming edge. The likelihoods restart locally at the next real decision. Feasibility propagates across the whole route.

The forecast advances eight 40 ms transitions after a visit or two after a wait. At each future decision it groups reachable centers by the predicted visible bits, takes a feasible direction in preference order, and waits if none passes. It assigns one to completion and zero to exhausted slack with visits outstanding. Backward expectation over the same hidden transitions gives $F$ for each candidate. The controller replans after each actual observation. The policy uses the remaining budget to decide whether a query is available. The continuation approximates the value of later decisions with no further paid reads.

#pagebreak()

== Relation to active perception and control
Planning under partial observability already couples control to the information available at each step.#cite(25) In manipulation, Pajarinen and Kyrki model uncertain actions and occluded objects in a partially observable decision process.#cite(26) Models with observation costs study whether to acquire a state measurement before acting or to control and measure jointly.#cite(27,28) Evaluating candidate decisions under a fixed continuation is a standard form of rollout.#cite(29)

The specific decision here concerns a historical strip that may change which visit is admissible *now*. The response refers to a past position, so it constrains the current motion only through the time-indexed graph. Its price can also shrink the set of admissible dispatches. The criterion $U_q$ identifies opportunities to open another direction. The difference $V_q-V_0$ asks whether any of those opportunities warrants spending a read before the next free observation.

== Evaluation protocol
Each panel includes 12 camera positions, two approaches, two ray phases, two motion laws and 512 independently generated trajectories per combination. The first panel uses new disturbances at the original cameras. The second changes both the disturbances and camera centers. Each panel has 49,152 routes. All controllers share the initial target preference and disk trajectory of each route. After each visit the preferred side switches to the opposite of the side just served. Value ties favor execution, then the preferred side. Decisions affect which tool poses enter the history. The online policies see neither the realized motion law nor future disk states. Offline bounds are labeled separately.

The 6,144 original routes served as development data. The fixed-order results motivated the two-round task. We fixed its primary rules before generating the new trajectories. The main comparisons use a two-read cap over the entire route and a 12-read control. Twelve is the maximum number of decisions under the 80 ms retry clock. We count unsuccessful queries as reads. Every controller stops when the time left falls below 320 ms times the number of visits still required. We score a failed route at the 1,920 ms horizon. Earlier termination changes the number of reads relative to Table 9, whose simulation continued while a single visit still fit.

For each paired comparison we resample the 12 cameras with replacement 20,000 times, retaining all phases, approaches and motion laws within a camera. Intervals give the central 95% of differences. Camera positions form a designed grid. These intervals describe sensitivity to that grid. We report the panels separately. The pooled rate weights their trajectories equally. Replaying those paths under another clock, cap or precedence rule supplies a matched comparison, with the same sample size.

*Checks.* MuJoCo supplies visibility for 127 tool poses at each camera. At dispatch the simulator checks the true center against the same deadline as the feasible set. It then checks the interpolated motion every millisecond. All accepted visits in these simulations maintained the specified 2 mm reserve at those samples.

#pagebreak()

= Task completion under matched observation budgets
== Fixed order isolates the value of memory
First keep the original four targets in the prescribed sequence. A free release goes ahead immediately. When blocked, the fixed-order forecast compares waiting with a read that has some chance of allowing the required motion. It reads only for a positive estimated gain and executes any certified return. This comparison uses no additional probability threshold. The two-round policy in the next section also chooses direction and permits deliberate waits.

#results(12,"Fixed order, at most two reads per route. Each panel contains 49,152 trials. Reads count historical tiles over all trials. Both mean rules use uniform weights on compatible paths. The weighted rule uses the same local motion model as the forecast.",
 ("Policy","New paths","Reads","New cameras","Reads"),(
 ("Current views with memory","16,225","0","17,129","0"),
 ("Fresh mean","16,308","33,355","17,385","27,359"),
 ("Retained mean","16,924","23,470","17,810","18,699"),
 ("Weighted immediate","16,926","23,383","17,826","18,690"),
 ("Completion forecast","16,932","23,388","17,827","18,741"),
 ("All exposures","17,212","0","18,111","0"),
 ("Exact center at each decision","19,833","0","20,219","0"),
 ))
Retaining earlier evidence adds 616 and 425 completions to the fresh mean. The forecast completes 34,759 routes, compared with 34,752 for weighted immediate. The panel differences are 0.012 pp (−0.004 to 0.028) and 0.002 pp (−0.004 to 0.008). At the 12-read cap those differences are four and minus one. When the next visit is fixed and an unproductive read fits within the normal wait, predicting the remaining route rarely changes whether the deadline is met.

== The cost of missing a frame
A separate timing test allows a fresh attempt every 40 ms. With serial access, a read that fails to authorize a visit returns after the next frame boundary, so the controller retries at 80 ms. With pipelining the controller can still use the 40 ms frame. Both rules see the same timing alternatives within each comparison. The visit slot stays at 320 ms.

At the two-read cap, the serial forecast gains 26 completions over weighted immediate on new paths and eight on new cameras. It reads 15,816 versus 18,459 tiles and 12,027 versus 14,760. With pipelining the gains fall to nine and two. The serial gains are 0.053 pp (0.012 to 0.098) and 0.016 pp (−0.026 to 0.065). The changed retry clock affects both methods. We attribute only the paired within-clock differences to the controller.

#pagebreak()

== How many fixed-order failures can a better selector prevent?
We replayed the per-ray selector with the same two-credit limit and stopping rule as Table 12. On new paths it completes 16,301 routes. Giving it the same memory as the forecast raises that count to 16,896. On new cameras the counts are 17,384 and 17,770. The forecast gains 0.073 pp and 0.116 pp over per-ray scoring with memory, using 42,129 reads across both panels against 33,627. Replacing only the fresh per-ray ranking by the mean at its original trigger gains two completions in the first panel and loses three in the second.

*Hindsight bound.* For each realized trajectory we let an offline planner choose the time and address of every read. The planner sees the entire trajectory for selecting actions. A motion must still pass the clearance test using only evidence earned on its branch. Let $D(I,t)$ be the minimum number of further reads needed to complete all visits. For each choice $q$ of a tile or no read, condition the state on its actual return. Enumerate each permitted action $a$, including waiting. With $I'$ the resulting state at the next decision, the recursion is
$ D(I,t) = min_(q,a) { c(q) + D(I',t + delta(a)) }. $
Here $c$ is one for a read and zero otherwise. A wait advances time by 80 ms and a visit by 320 ms. Completion costs zero. Insufficient time costs infinity. A route counts at budget $b$ if $D(I_0,0) <= b$. Every legal online schedule appears in this finite search, so the count bounds online performance for the specified verifier.

#results(13,"Fixed sequence on the same 98,304 trials. The offline search can also read or wait while a motion is clear. The last row relaxes the observation requirement.",
 ("Information and timing","New paths","New cameras","Total"),(
 ("Offline, no historical reads","16,252","17,158","33,410"),
 ("Offline, one read","17,073","17,966","35,039"),
 ("Offline, two reads","17,183","18,057","35,240"),
 ("Offline, twelve reads","17,197","18,070","35,267"),
 ("True center at every decision","19,833","20,219","40,052"),
 ))
At two reads the forecast falls 481 completions (0.49 pp) short of the offline scheduler. Even twelve credits add just 27 successes to the bound. Revealing the current center instead adds 4,812 over the two-read bound. The observations leave many routes uncertifiable even with perfect scheduling. Requiring immediate execution whenever a free or paid release passes lowers the two-read bound by just 92, to 35,148.

*Other planners.* A dynamic program that uses uniform weights on feasible centers to predict each future view completes 34,666 routes with 70,431 reads. Weighting its next observation by the current path mixture and executing whenever clear yields 34,799 completions with 50,414 reads. This gains 40 over the fixed-order forecast at a cost of 8,285 extra reads.

#pagebreak()

== Two visits per round in either order
All policies may choose either outstanding direction and retain the evidence they collect. The immediate rule dispatches the first certified side in preference order. When both sides are blocked, it selects the tile most likely to permit a visit. The earliest-cutoff variant breaks a choice between two certified sides by taking the one with less dispatch margin. The order planner instead uses $F$ to choose among feasible visits. The separate controller adds the option to wait when a visit is available, while leaving the immediate acquisition rule intact.

#results(14,"Two rounds, two reads per route. Counts in each panel use 49,152 paired trials. The last column pools both panels. Each round requires one visit per side.",
 ("Policy","New paths","Reads","New cameras","Reads","Pooled"),(
 ("Immediate","19,339","26,157","20,307","20,370","40.33%"),
 ("Earliest cutoff","20,331","25,852","21,343","20,031","42.39%"),
 ("Plan order","21,731","25,106","22,679","19,236","45.18%"),
 ("Plan without reads","20,867","0","22,035","0","43.64%"),
 ("Separate","21,905","24,748","22,885","18,851","45.56%"),
 ("Blocked only","21,930","15,062","22,893","12,759","45.60%"),
 ("Open-side score","21,983","27,333","23,018","21,854","45.78%"),
 ("Screen one","22,031","17,709","23,036","15,787","45.84%"),
 ("Joint","22,029","17,893","23,038","15,941","45.84%"),
 ))
The joint policy gains 5.47 and 5.56 pp over the immediate rule. Planning the visit order alone accounts for 4,764 of the 5,421 net extra completions along this sequence of comparisons. Allowing the same planner to wait adds 380 more. The remaining 277 come from changing the read decision. The increments depend on comparison order. A per-ray rule that sums coverage over outstanding directions and executes the first clear side completes 39,504 routes with 41,160 reads.

#draw(9,"outcomes","Positive values favor the joint policy. Each point compares the same disturbance streams. Panel B resolves the smaller differences between acquisition rules with a common action planner.")

#pagebreak()

== Which part of the read decision matters?
The joint policy wins 168 and loses 44 routes against the separate controller on the first panel. On the second panel it wins 200 and loses 47. The gains of 0.252 pp (0.167 to 0.338) and 0.311 pp (0.216 to 0.425) come with 22.4% fewer historical reads overall. Each of the 24 camera groups has a positive net difference. The gains over separate acquisition are larger under persistent motion (0.415 and 0.472 pp) than under uniform motion (0.090 and 0.151 pp). Access to the archive adds 2,165 completions with planning and 1,861 with immediate release. The difference is 304 routes, or 0.31 pp.

#draw(10,"access","Effects of archive access on task completion. Without reads, planning order and waiting already adds 5,117 completions. The difference between the two read gains is 0.305 pp (0.110 to 0.529) and 0.313 pp (0.142 to 0.505) on the individual panels.",w:97%)

*Reading while a visit is available.* Blocked only retains the joint value calculation and threshold, but permits a read only if every outstanding visit is blocked. Relaxing this condition adds 99 and 145 completions. It also increases total reads from 27,821 to 33,834. In 6,809 of those 33,834 reads, at least one visit was available before the read. The option costs transfers and can consume the last credit, as the second example illustrates.

*Selecting the address.* The open-side score maximizes $U_q$, reads whenever that probability is positive and uses the same action planner after the response. Screening a single winner adds the 0.01 threshold. Full joint scoring instead evaluates every eligible address. Screen one wins two more routes in the first panel and loses two in the second. The methods disagree on 38 outcomes among 98,304. Their paired intervals for full scoring minus screening are −0.022 to 0.014 pp and −0.010 to 0.020 pp. Screen one uses 338 fewer reads. Screening offers a simpler way to choose the address in this setting.

#results(15,"Budget and horizon controls, pooled over the two panels. All rows retain the same clearance test. A zero fee still incurs the 2 ms service delay and consumes a credit.",
 ("Controller","Cap","Completed","Reads"),(
 ("No eligibility filter or fee","2","44,672","109,207"),
 ("Eligible tiles, zero fee","2","45,009","49,254"),
 ("Next two visits only","2","45,004","36,164"),
 ("Joint","2","45,067","33,834"),
 ("Joint","12","45,219","36,104"),
 ("Open-side score","12","45,295","96,275"),
 ))
With 12 credits, the open-side score completes 76 more tasks than the joint rule and spends 60,171 more reads. Thus a fee chosen for scarce credits can reject useful evidence when transfers are plentiful. The shorter forecast plans the next two visits with all remaining wait time. Extending it to all visits gains 63 completions under the two-read cap.

#pagebreak()

== Where the acquisition policies first diverge
Joint and Separate agree throughout 77,108 routes. We group the others by the first decision where they choose different reads. Up to that point they have the same information and the same action planner.

#draw(11,"first","Joint versus Separate. Each route enters one row at most. Wins and losses count final completion outcomes, including later decisions. Both panels use the same two-read cap.",w:95%)

On 5,671 routes Joint first reads while one visit is possible. It opens and takes the other direction on 1,189 of them. In this subset Joint wins 233 routes and loses two. Across the entire group the net gain is 223. The corresponding panel gains are 85 and 138. The blocked-only intervention in Section 12.5 changes the policy on every visit and yields a different contrast.

== Substituting the tile selector
Each controller uses the full joint rule to decide whether to read. At purchase we replace the address ranking alone. The planner acts on the selected response. Different results can change subsequent purchases.

#results(16,"Paired address substitutions, 49,152 trials per panel. Pooled wins and losses are for full scoring against each row. Reads are totals for the named policy.",
 ("Ranking","New paths","New cameras","Wins","Losses","Reads"),(
 ("Most recent eligible","21,455","22,756","959","103","33,848"),
 ("Coverage on ties","21,987","22,937","196","53","33,951"),
 ("Per-ray coverage","21,996","23,007","111","47","33,988"),
 ("EC², uniform","21,986","22,980","169","68","34,145"),
 ("DIRECT, uniform","21,988","22,965","182","68","34,083"),
 ("EC², mixture","21,985","22,973","171","62","34,154"),
 ("DIRECT, mixture","21,987","22,952","184","56","34,119"),
 ("Uniform path count","22,016","23,024","62","35","33,815"),
 ("Opening probability","22,028","23,035","19","15","33,855"),
 ("Full scoring","22,029","23,038","–","–","33,834"),
 ))
For each blocked side, the full archive at 42 ms defines a region of histories certifying that visit. Histories in neither region form a wait class. EC² uses the exact membership classes. DIRECT allows the two motion regions to overlap. We test both uniform path weights and the planner’s mixture.

On 27,545 of the joint policy’s 33,834 purchases, at least two eligible addresses compete. Replacing the ranking with $U_q$ would change 1,727 addresses at those states. When allowed to follow its own observations, that replacement wins 15 routes and loses 19. Full scoring gains 0.002 pp (−0.014 to 0.018) and 0.006 pp (−0.006 to 0.022). By comparison it gains 0.085 and 0.175 pp over the mixture-weighted DIRECT test. The ranking matters most against a rule that uses recency alone.

The probability row uses full scoring to authorize a read. Screen one in Table 14 needs only the value of its chosen address.

#pagebreak()

== Does a local probability threshold suffice?
The separate controller in Table 14 reads only when every direction is blocked. A stronger alternative allows the same purchases as the joint policy but uses a simpler gate. It picks the tile most likely to open a new direction and reads when $max_q U_q$ reaches a fixed threshold. It uses the same planner to choose whether to wait and which side to visit. It needs no forecast for hypothetical tile responses.

We selected a threshold by matching the joint policy’s total reads on the 6,144 development routes. The search used 31 thresholds from zero to 0.15 at increments of 0.005. A cutoff of 0.055 gave 2,270 reads, closest to the joint policy’s 2,258. Selection used only read counts. We then generated 49,152 new routes at each of the two camera layouts, separate from the primary comparison. Each policy again had two credits per route.

#results(17,"Follow-up with fresh disturbances and the same wait and order planner. The middle threshold was chosen on development data. Adjacent thresholds measure sensitivity. Each column of counts refers to one panel.",
 ("Rule","Original sites","Reads","Shifted sites","Reads"),(
 ("Separate","22,097","24,821","22,666","18,824"),
 ("Probability ≥ 0.050","22,224","18,517","22,821","16,432"),
 ("Probability ≥ 0.055","22,219","18,338","22,819","16,253"),
 ("Probability ≥ 0.060","22,216","17,997","22,810","15,954"),
 ("Screen one","22,247","17,766","22,823","16,023"),
 ("Joint","22,247","17,956","22,822","16,199"),
 ))
Against the calibrated gate, the joint policy wins 51 and loses 23 trials at the original sites. It wins 28 and loses 25 at shifted sites. The two differences are 0.057 pp (0.014 to 0.106) and 0.006 pp (−0.026 to 0.041). Joint reads 34,155 tiles compared with 34,591 for the calibrated rule, a difference of 1.26%. The comparison with separate acquisition yields larger gains of 0.305 and 0.317 pp on these same trials.

The local probability captures much of the decision value. It can identify a useful read even while another direction is available. The completion forecast additionally weighs how much that new direction matters for the deadline. The small difference at shifted sites favors testing the local rule first where forecasting costs are high.

*Transaction accounting.* A tile can expose different numbers of rays. Across the main trials the joint controller transfers 411,152 visible target bits compared with 481,470 for separate acquisition, a reduction of 14.6%. The 22.4% reduction counts tile transactions. Neither measure includes headers, padding or the source depth image.

#pagebreak()

== Sensitivity to service time and predicted motion
The main comparison assumes the planner knows the service time and gives each motion law half the prior mass. We varied one assumption at a time on the same 98,304 trajectories. Every controller pays the specified delay on a purchase. The free dispatch remains at 40 ms, the retry at 80 ms and the next visit slot at 320 ms. Both motion populations remain in the test when a controller predicts with just one law.

#results(18,"Two-round task with two reads. Delay is the extra time before dispatch. All counts pool the two camera grids. The last column gives Joint minus Separate in completions.",
 ("Delay","Forecast","Separate","Reads","Joint","Reads","Gain"),(
 ("0 ms","Mixture","44,795","44,172","45,084","34,276","+289"),
 ("2 ms","Mixture","44,790","43,599","45,067","33,834","+277"),
 ("4 ms","Mixture","44,705","42,649","44,980","32,825","+275"),
 ("20 ms","Mixture","44,408","35,246","44,611","27,007","+203"),
 ("40 ms","Mixture","44,058","28,884","44,090","18,144","+32"),
 ("2 ms","Uniform","44,647","43,565","44,550","22,323","−97"),
 ("2 ms","Persistent","44,766","43,674","45,042","36,316","+276"),
 ))
A longer transaction leaves fewer opportunities to change the visit. At 20 ms, joint acquisition gains 0.177 and 0.236 pp. At 40 ms the gains fall to 0.020 pp (−0.024 to 0.059) and 0.045 pp (−0.006 to 0.104). Under uniform-only prediction, joint acquisition gains 50 completions on uniform motion and loses 147 on persistent motion. Both camera intervals for the combined populations include zero. The 0.055 probability rule completes 44,873 routes with that forecast, 323 more than joint acquisition, using 10,795 additional reads.

== Inferring the motion law across visits
A follow-up used 24,576 fresh routes per grid. We replaced the local restart with a filter that carries the joint probability of the motion law and the two most recent centers. After a wait or visit it predicts the first edge of the next four-frame window and conditions on acquired observations. Both controllers use the same observation rights. The filter learns from the route without receiving its true motion law.

With equal prior weights, the mean squared error of the persistent-motion probability at the final decision falls from 0.184 to 0.042. The joint controller completes 22,533 routes instead of 22,519, an increase of 14 in 49,152. With initial persistent mass 0.1, the error falls from 0.308 to 0.065 and completions rise from 22,468 to 22,506. Of these 38 gains, 29 come from the original cameras and nine from the shifted cameras. Identifying the motion law more accurately changes relatively few completion outcomes.

#pagebreak()

== Reserving the last transaction
The forecast values future free observations but assigns no value to a future paid read. The failure in Section 11 motivates a direct test of this approximation. With two visits and one credit left, suppose the planner would buy a tile although its best free action already visits a side. For that free visit, we propagate the mixture through eight transitions and condition on the next free image. We then permit a single extra transaction at that future decision. The forecast may select a different future address for each possible free image. Every hidden history producing that image shares the same choice.

Let $Y$ denote the observation after the return and $I_Y$ the corresponding information state. The extra value of retaining a credit for that decision is
$ R(I,a) = sum_y p(y | I,a) max(0, max_q V_q (I_y) - 0.01 - V_0 (I_y)). $
We set the increment to zero when no tile can clear the last visit. The controller compares buying now with $V_0(I)+R(I,a)$, charging the same fee on the current purchase. At the next real decision the policy uses its actual evidence.

This analysis followed inspection of the two main panels. We used two additional disjoint seeds with 49,152 fresh trials each. Adding this option changes an action on ten routes at the original cameras and twelve at the shifted cameras. It gains one completion in the first panel and loses one in the second. The corresponding single-candidate correction changes 23 routes, also with one gain and one loss. On these fresh panels the original joint policy gains 0.267 and 0.281 pp over separate acquisition. The last-credit correction adds no net completions.

== Computation and verification
A separate implementation computes one policy at a time. It agrees with the joint experiment driver on 208,765 development decisions across four controllers, including the action assigned to each possible response. The two implementations share their observation partitions and transition model. Independent tests enumerate feasible paths and physical transitions, including a case with just one 80 ms wait left.

We timed all 1,081 distinct development inputs on which the joint policy requested a tile. For each input we recomputed each choice four times, rotating the order of methods. With the partitions and continuation tables resident, the median and 95th percentile of the per-input medians were 0.106 and 0.877 ms for full scoring, 0.068 and 0.516 ms for one candidate, and 0.013 and 0.125 ms for immediate release. Peak stored continuation arrays occupied 267.5 MiB in one camera and phase. These CPU measurements exclude table construction, image access and control. The 2 ms read delay in the experiments is a separate assumption.


The historical graph calculation in Section 4 avoids listing complete paths. The reference task planner uses enumeration of 21,262 four-frame walks and caches future values on pairs of adjacent centers. Increasing the spatial resolution or history length will require a more compact state representation.

#pagebreak()

= Discussion
== The controller benefits from a choice of actions
A historical tile can matter in two ways. It can release a required motion when the current view is inconclusive. It can also reveal a second way to proceed, allowing the controller to leave an easier visit for later. The fixed-order comparison tests the first effect. Under the shared motion prior and evidence, the completion forecast changes few outcomes. The second round in Figure 8 illustrates the second effect. Reading an apparently unnecessary tile changes the route through the remaining targets.

The incremental comparisons in Table 14 separate three design choices. Choosing the side by its continuation value supplies the largest gain. Allowing a deliberate wait helps when the first feasible visit would leave a difficult target for the return. Pricing a read against both of those free actions yields a smaller gain while limiting demand for historical data. On the tested lattice, the probability of opening an additional direction is an effective way to choose a single candidate for that valuation.

== Limits of the evidence
These comparisons keep the feasible set independent of the probabilities used for ranking. The simulator supplies exact top-face labels and the same admissible motion graph used by the verifier. At a 40 ms service delay or under a uniform-only forecast, the intervals for the incremental effect of joint acquisition span zero. The delay is prescribed. Full-frame processing, compressed storage and remote access can place very different demands on a robot. The continuous filter in Table 12 consumes every exposure and avoids historical transfers. Its higher fixed-order completion rate makes it a useful reference where online processing is affordable.

The planar model includes a load, self-occlusion and a moving disk. The two-round variant assumes that precedence constraints allow either visit first. Tasks with a required sequence need the fixed-order comparison. Accelerations, link geometry, controller latency, contact dynamics and calibration drift would change the feasible set. Section 7 shows why even small registration errors warrant attention.

A physical evaluation should log synchronized depth, joint states, transfer timestamps and independent obstacle poses. It should first test whether the compatible set covers the measured motion. A paired trial can then compare the same precedence rules, transfer limits and full decision latencies, with clearance and completion as separate outcomes.

== Conclusion
On a fixed route the robot gains more from remembering past observations than from predicting the value of another read. When task order is flexible, a tile can be useful even if the robot is ready to move. The largest gain comes from choosing which visit to attempt first. Selecting the tile by its chance of opening a direction, then evaluating that one option against the best free action, matches the pooled completion count of full scoring with fewer reads.

#pagebreak()

#text(size:15pt,weight:"bold")[References]
#set par(leading:0.5em,spacing:0.55em,justify:false)
#set text(size:10.4pt)
#let refitem(k,url,body) = block(above:6.8pt,below:6.8pt,grid(columns:(2.20em,1fr),[\[#k\]],link(url,body)))
#refitem(1,"https://doi.org/10.1109/ICRA.2018.8463195")[P. R. Florence et al. NanoMap: Fast, uncertainty-aware proximity queries with lazy search over local 3D data. _ICRA_, 2018.]
#refitem(2,"https://arxiv.org/abs/2411.04326")[J. Lee et al. Rapid quadrotor navigation in diverse environments using an onboard depth camera. _SSRR_, 2024.]
#refitem(3,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-touchdown-guided retrieval from depth history for perceptive humanoid locomotion. arXiv:2609.21447, 2026.]
#refitem(4,"https://doi.org/10.1109/ICRA46639.2022.9811994")[B. Gilhuly et al. Looking for trouble: Informative planning for safe trajectories with occlusions. _ICRA_, 2022.]
#refitem(5,"https://arxiv.org/abs/2605.02487")[T. Hu et al. Visibility-aware mobile grasping in dynamic environments. arXiv:2605.02487, 2026.]
#refitem(6,"https://arxiv.org/abs/2611.23030")[H. P. Cong et al. Check your blind spots: Decision-guided perception by probing the planner with hypothetical objects. arXiv:2611.23030, 2026.]
#refitem(7,"https://doi.org/10.3390/jsan7010005")[J. Lee et al. Athena: Towards decision-centric anticipatory sensor information delivery. _JSAN_ 7(1), 5, 2018.]
#refitem(8,"https://arxiv.org/abs/2609.35910")[H. P. Cong and H. V. D. Luong. The decision value of perception compute. arXiv:2609.35910, 2026.]
#refitem(9,"https://arxiv.org/abs/1401.3474")[A. Krause and C. Guestrin. Optimal value of information in graphical models. _JAIR_ 35, 557–591, 2009.]
#refitem(10,"https://proceedings.mlr.press/v235/valancius24a.html")[M. Valancius, M. Lennon and J. Oliva. Acquisition conditioned oracle for nongreedy active feature acquisition. _ICML_, 2024.]
#refitem(11,"https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html")[D. Golovin, A. Krause and D. Ray. Near-optimal Bayesian active learning with noisy observations. _NeurIPS_, 2010.]
#refitem(12,"https://doi.org/10.1609/aaai.v29i1.9694")[Y. Chen et al. Submodular surrogates for value of information. _AAAI_, 2015.]
#refitem(13,"https://doi.org/10.24963/ijcai.2018/679")[S. Choudhury, S. Srinivasa and S. Scherer. Bayesian active edge evaluation on expensive graphs. _IJCAI_, 2018.]
#refitem(14,"https://doi.org/10.1109/18.910572")[F. R. Kschischang, B. J. Frey and H.-A. Loeliger. Factor graphs and the sum-product algorithm. _IEEE Transactions on Information Theory_ 47(2), 498–519, 2001.]
#refitem(15,"https://proceedings.mlr.press/v9/weiss10a.html")[D. Weiss and B. Taskar. Structured prediction cascades. _AISTATS_, 2010.]
#refitem(16,"https://ijcai.org/proceedings/2003/46")[T. Wang and C. Boutilier. Incremental utility elicitation with the minimax regret decision criterion. _IJCAI_, 2003.]
#refitem(17,"https://scholars.duke.edu/publication/652713")[J. Berger and L. M. Berliner. Robust Bayes and empirical Bayes analysis with ε-contaminated priors. _Annals of Statistics_ 14, 461–486, 1986.]

#pagebreak()

#text(size:15pt,weight:"bold")[References (continued)]
#set par(leading:0.5em,spacing:0.55em,justify:false)
#set text(size:10.4pt)
#let refitem(k,url,body) = block(above:6.8pt,below:6.8pt,grid(columns:(2.20em,1fr),[\[#k\]],link(url,body)))
#refitem(18,"https://arxiv.org/abs/2605.10495")[C. Jansen and G. Schollmeyer. Robust Bayes acts under prior perturbations: Contamination, stability, and selection paths. arXiv:2605.10495, 2026.]
#refitem(19,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
#refitem(20,"https://doi.org/10.1186/s40064-016-2670-y")[S. Safari and M. R. Hooshmandasl. On twelve types of covering-based rough sets. _SpringerPlus_ 5, 1003, 2016.]
#refitem(21,"https://arxiv.org/abs/1209.5601")[F. Min, Q. Hu and W. Zhu. Feature selection with test cost constraint. arXiv:1209.5601, 2012.]
#refitem(22,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D object pose estimation. _ECCV_, 2018.]
#refitem(23,"https://doi.org/10.1016/j.robot.2011.03.005")[L. Jaulin. Set-membership localization with probabilistic errors. _Robotics and Autonomous Systems_ 59(6), 489–495, 2011.]
#refitem(24,"https://doi.org/10.1002/j.1538-7305.1950.tb00463.x")[R. W. Hamming. Error detecting and error correcting codes. _Bell System Technical Journal_ 29(2), 147–160, 1950.]
#refitem(25,"https://doi.org/10.1016/S0004-3702(98)00023-X")[L. P. Kaelbling, M. L. Littman and A. R. Cassandra. Planning and acting in partially observable stochastic domains. _Artificial Intelligence_ 101, 99–134, 1998.]
#refitem(26,"https://doi.org/10.1016/j.artint.2015.04.001")[J. Pajarinen and V. Kyrki. Robotic manipulation of multiple objects as a POMDP. _Artificial Intelligence_ 247, 213–228, 2017.]
#refitem(27,"https://proceedings.neurips.cc/paper/2021/hash/83e8fe6279ad25f15b23c6298c6a3584-Abstract.html")[H. A. Nam, S. Fleming and E. Brunskill. Reinforcement learning with state observation costs in action-contingent noiselessly observable Markov decision processes. _NeurIPS_, 2021.]
#refitem(28,"https://ojs.aaai.org/index.php/ICAPS/article/view/27197")[M. Krale, T. D. Simão and N. Jansen. Act-then-measure: Reinforcement learning for partially observable environments with active measuring. _ICAPS_, 212–220, 2023.]
#refitem(29,"https://doi.org/10.1109/LRA.2020.2978451")[S. Bhattacharya, S. Badyal, T. Wheeler, S. Gil and D. Bertsekas. Reinforcement learning for POMDP: Partitioned rollout and policy iteration with application to autonomous sequential repair problems. _IEEE Robotics and Automation Letters_ 5(3), 3967–3974, 2020.]
#v(12pt)

#text(size:15pt,weight:"bold")[Reproducibility and disclosure]
#v(2pt)
#text(size:10.2pt)[The #link(repo+"/tree/v1.3")[versioned repository] contains the #link(repo+"/blob/v1.3/study/README.md")[study guide], inputs, executable selectors, competing rules, outcome tables and editable plots. The #link(repo+"/tree/v1.1")[earlier version] documents per-ray coverage and the original rail experiments. The planar geometry can be regenerated with MuJoCo. The repository credits MuJoCo Menagerie for the rail illustrations. The recorded-depth test uses the external #link("https://bop.felk.cvut.cz/datasets/")[BOP TUD-L] data. It ships per-clip counts and code. Generative AI assisted with code, analysis and manuscript preparation.]
#v(4pt)
