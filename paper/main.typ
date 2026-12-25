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
 #small[Robotics technical preprint  ·  Version 1.2  ·  Self-published, not peer reviewed]
]
#v(1pt)
#block(inset:(x:8pt))[
 #set text(size:10.45pt)
 *Abstract.* When a wrist hides a moving obstacle, an earlier depth tile can reveal whether a robot can proceed. The challenge is to select the address before seeing its contents. We express the gain from a possible tile response as the number of additional dispatch times for which every compatible obstacle trajectory clears a proposed motion. A layered motion graph computes the mean gain, worst loss relative to the best address for each history, and the sensitivity of the preferred address to the motion prior. On 65,487 candidates, the graph agrees with explicit enumeration. In a planar replay, the mean-optimal choice recovers 86.10% of waits resolvable by the archive, compared with 76.09% for per-ray coverage. With one possible bit flip and the same verifier, optimizing for the worst reading raises guaranteed recovery from 24.17% to 25.43% at a cost of 1.38 points on clean returns. In a separate four-visit task at 2 ms per read, the nominal rule gains 0.23 percentage points under persistent motion and ties per-ray coverage under uniform transitions. In local CPU tests, selection and verification take 0.575 ms for one compressed band versus 2.697 ms for all bands. With uncompressed arrays, the full read is faster.
]
#draw(1,"choice","The MuJoCo inset illustrates the task. Green segments mark compatible centers on the rail. Colored ticks mark visible rays. The bars group histories by additional requests released. Separate reads on one history yield background only (empty cells) or one hit (filled cell). Each replay pays for one tile.")
= Introduction
A robot carrying a cup must check that the way past a moving bowl remains clear. The wrist hides the rail. Earlier images show parts of it, but time permits a single read. Two visible strips may each admit a response that settles the decision. The more useful response may be rare.

In Figure 1 two tiles cover the same 2,091 pairs of present positions and requests. Across 6,330 possible histories, the older tile resolves 157,563 requests and the newer one 153,486. Geometry and motion constraints determine the preference before either read. The returned measurements determine whether motion can begin.

We quantify how many missed requests a better ranking can recover. Others require evidence from several tiles or knowledge of which history occurred. The distinction guides the choice between refining the score, paying for a second read and waiting for another view.

#pagebreak()

= Related work
== Historical visibility and motion planning
Retaining depth images lets a robot answer geometric questions when the latest view is occluded. NanoMap searches earlier observations for proximity queries under pose uncertainty.#cite(1) Lee et al. project trajectory samples into stored views and maintain a stopping action.#cite(2) In humanoid locomotion, FootQuery uses predicted touchdowns to retrieve features from earlier depth images.#cite(3) These methods establish that an intended motion can guide a search through depth history. Our setting charges for reading a stored tile. Its timestamp, calibration and self-visibility mask are available at selection, while its target measurements remain hidden.

Occlusion also affects where to sense. Gilhuly et al. identify regions from which an unseen object could threaten an intended trajectory.#cite(4) Hu et al. control camera visibility during mobile grasping.#cite(5) A planner can guide spatial allocation even before a detector sees the relevant object. Cong et al. test hypothetical objects for their effect on the planner and allocate high-resolution perception accordingly.#cite(6) Here a past exposure has already occurred. A useful query must distinguish *histories* that explain the current observation but allow different motions.

== Decisions under an observation budget
An observation has value when it changes a downstream decision. Athena schedules acquisition and reuse around decision variables.#cite(7) Cong and Luong analyze the decision value of spending additional perception compute.#cite(8) The one-step objective here is an instance of the value of information with a fixed clearance verifier. Krause and Guestrin study the evaluation and selection of observations in graphical models.#cite(9) Valancius et al. train a policy to select features conditional on previous acquisitions.#cite(10) The maximization of expected recovery also appears as an enumerated reference in #link(repo+"/tree/v1.1")[DepLoom v1.1].

A related family of methods seeks enough evidence to identify a class or an acceptable decision. EC² favors tests that eliminate cross-class edges.#cite(11) DIRECT combines edge objectives for overlapping decision regions,#cite(12) and active edge evaluation uses decision regions to guide costly graph checks.#cite(13) A test can cut many edges while leaving every possible measured outcome ambiguous for the motion of interest. Conversely, a rare, unambiguous outcome can authorize a step even when the other outcomes distinguish few classes. We implement the first tests of both criteria under matched labels and compare them again when either of two directions would suffice.

== Scope of the contribution
The computational question is how to score possible reads on a motion model with many more histories than states. We reduce each measured-pattern check to a local payoff on a layered graph. That reduction permits joint computation of expected recovery and worst hindsight loss, followed by a test of how much a change in the prior can alter the winning address. A second analysis separates losses due to the read limit, the hidden history and the chosen ranking rule. We also derive the one-tile decision under bounded observation errors. Recorded depths test observation consistency. Simulated tasks measure what remains of a one-step gain when the controller can wait.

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

= Discussion
== Why single-step gains shrink over a task
On the persistent-motion task at 2 ms, the mean rule completes 11 trials that per-ray coverage misses and loses four that it completes. This gives a net 0.23 pp across 3,072 trials (paired range −0.07 to 0.59 pp). With the same condition for initiating a read, the mean completes four fewer trials. On uniform transitions the mean completes 25 more individual visits, yet both rules finish the same 869 trials. A local release matters for completion only when subsequent visits also fit within the remaining time. Waiting can supply the missing evidence at a later decision.

The adaptive policy gains 23 completions over per-ray coverage under persistent motion (0.75 pp, range 0.29 to 1.27). Most of that gain is available with a predetermined second address and an early stop. Jointly choosing both stages adds five completions over that strategy and three over the greedy alternative. It also uses 2,772 more tiles than the greedy alternative. The comparisons describe the value of this specific budget and horizon. A task-level planner could instead value the time left for later visits.

== Implications for archive design
A one-tile constraint is most relevant when the controller can access headers cheaply and historical samples occupy separately serviced blocks. A compact local belief or a batched archive can remove much of the incentive. With persistent motion and a 4 ms transaction the serial archive completes 1,176 trials and the mean completes 1,207. The batched archive completes 1,225. The streaming controller completes 1,291 by continuously processing frames, including ones the selective policies never access.

== Transfer to robot sensing
Every sampled excursion maintains the specified clearance reserve in simulation. The policies share the same verifier and assumptions about motion. The planar task models the load and the self-occluding wrist. Other links, contact dynamics and tracking error would change the clearance calculation. The depth diagnostic shows how an overly strict observation model can discard the reference trajectory. Relaxation keeps more candidates, some of which may still block the command. The bounded-error result requires an upper bound on historical errors and an accurate current observation.

A physical evaluation should synchronize raw depth, joint motion and storage transactions with independent pose measurements of the load and obstacle. The first test is whether the retained set includes the observed motion. The second is whether evidence arrives in time to act. Paired trials under the same disturbances should record completion by the deadline, tail latency, transferred bytes and releases that violate the measured reserve.

== Conclusion
The graph calculation makes the consequences of a single read explicit. It identifies the best address for a stated prior, the trajectories on which the choice loses and the observations for which no ranking can recover the missing evidence. On the rail, hidden history accounts for most missed requests. On the plane, ranking and hidden history contribute similar losses. Under repeated motion, the cost of accessing evidence and the option to wait determine how much of a one-step improvement reaches the task.

#pagebreak()
#text(size:15pt,weight:"bold")[Reproducibility and disclosure]
#v(2pt)
#text(size:10.2pt)[The #link(repo+"/tree/v1.2")[versioned repository] contains the #link(repo+"/blob/v1.2/study/README.md")[study guide], inputs, executable selectors, competing rules, outcome tables and editable plots. The #link(repo+"/tree/v1.1")[earlier version] documents per-ray coverage and the original rail experiments. The planar geometry can be regenerated with MuJoCo. The repository credits MuJoCo Menagerie for the rail illustrations. The recorded-depth test uses the external #link("https://bop.felk.cvut.cz/datasets/")[BOP TUD-L] data. It ships per-clip counts and code. Generative AI assisted with code, analysis and manuscript preparation.]
#v(4pt)
#text(size:15pt,weight:"bold")[References]
#set par(leading:0.5em,spacing:0.55em,justify:false)
#set text(size:9.9pt)
#let refitem(k,url,body) = block(above:5.1pt,below:5.1pt,grid(columns:(2.20em,1fr),[\[#k\]],link(url,body)))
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
#refitem(18,"https://arxiv.org/abs/2605.10495")[C. Jansen and G. Schollmeyer. Robust Bayes acts under prior perturbations: Contamination, stability, and selection paths. arXiv:2605.10495, 2026.]
#refitem(19,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
#refitem(20,"https://doi.org/10.1186/s40064-016-2670-y")[S. Safari and M. R. Hooshmandasl. On twelve types of covering-based rough sets. _SpringerPlus_ 5, 1003, 2016.]
#refitem(21,"https://arxiv.org/abs/1209.5601")[F. Min, Q. Hu and W. Zhu. Feature selection with test cost constraint. arXiv:1209.5601, 2012.]
#refitem(22,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D object pose estimation. _ECCV_, 2018.]
#refitem(23,"https://doi.org/10.1016/j.robot.2011.03.005")[L. Jaulin. Set-membership localization with probabilistic errors. _Robotics and Autonomous Systems_ 59(6), 489–495, 2011.]
#refitem(24,"https://doi.org/10.1002/j.1538-7305.1950.tb00463.x")[R. W. Hamming. Error detecting and error correcting codes. _Bell System Technical Journal_ 29(2), 147–160, 1950.]
