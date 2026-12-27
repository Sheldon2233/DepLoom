#let title = "DepLoom: Query Selection and Reply Precision for Robot Motion Planning under a Bit Budget"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#let v15 = repo + "/tree/v1.5"
#set document(title: title, author: "MASHIRO MAO", keywords: ("robotics", "active perception", "interactive quantization", "depth history retrieval", "motion planning", "value of information", "adaptive sensing", "occlusion"))
#set text(font: "Libertinus Serif", size: 11.65pt, lang: "en")
#set par(justify: true, leading: 0.72em, spacing: 0.96em)
#let small(body) = text(size: 9pt, fill: rgb("39414a"), body)
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
 header: context [#small[DepLoom #h(1fr) Robotics preprint   /   v1.5   /   December 2026] #v(-4pt) #line(length: 100%, stroke: 0.45pt + gray)],
 footer: context [#small[#link(repo)[github.com/Sheldon2233/DepLoom] #h(1fr) #counter(page).display("1 / 1", both: true)]] )
#set heading(numbering: "1.1")
#show heading.where(level:1): it => block(above: 13pt, below: 8pt, text(size: 15pt, weight: "bold")[#counter(heading).display() #h(0.45em) #it.body])
#show heading.where(level:2): it => block(above: 11pt, below: 6pt, text(size: 12pt, weight: "bold")[#counter(heading).display() #h(0.4em) #it.body])
#let tab(n,cap,body) = block(breakable:false,above:9pt,below:10pt)[
  #set par(leading:0.45em)
  #text(size:9.7pt)[*Table #n.* #cap]
  #v(-2pt)
  #set text(size:10pt)
  #body
]
#let cite(..ks) = "\u{2060}" + super(typographic:false, size:0.72em, "["+ks.pos().map(str).join(", ")+"]")
#set math.equation(numbering:"(1)")
#let draw(n,id,cap,w:100%) = block(breakable:false,above:9pt,below:9pt)[
  #align(center,image("../figures/signal/"+id+".svg",width:w,alt:cap))
  #v(-2pt)
  #set par(leading:0.45em)
  #text(size:9.7pt)[*Figure #n.* #cap]
]
#let results(n,cap,h,rows,sz:10pt)=tab(n,cap,[
 #set text(size:sz)
 #table(columns:(1fr,)+((auto,)*(h.len()-1)),align:(x,y)=>if x==0 {left} else {right},stroke:none,inset:(x:4.3pt,y:3.2pt),
    table.hline(stroke:0.85pt),..h.map(x=>strong(x)),table.hline(stroke:0.45pt),
    ..rows.flatten(),table.hline(stroke:0.85pt))
])
#let refitem(k,url,body) = block(breakable:false,above:7.5pt,below:7.5pt,grid(columns:(2.25em,1fr),[\[#k\]],link(url,body)))
#let bare(title)=block(above:12pt,below:8pt,text(size:15pt,weight:"bold",title))
#let headingtitle = [DepLoom: Query Selection and Reply Precision \ for Robot Motion Planning under a Bit Budget]
#align(center)[
 #text(size:19.7pt,weight:"bold",headingtitle)
 #v(3pt)
 *MASHIRO MAO* #h(1em) #small[Independent research #h(1em) #link(v15)[Code and results]]
]
#v(3pt)
#block(inset:(x:4mm))[
 #set text(size:10.6pt)
 #set par(leading:0.51em)
 *Abstract.* When two gaps share a moving obstacle, its past position can tell a robot which neighbor to inspect. We derive when the value of this choice exceeds the cost of a delayed, coarser reply. With two reads, three logical bits and ±8 mm of lateral adjustment, choosing between serial and parallel inspection raises expected on-time completion by 2.97 and 2.60 percentage points over optimal parallel codes in two simulated grids. A third simultaneous read removes the advantage. For full records under a shared read budget, we characterize when an ordered list can reproduce every useful follow-up. We then optimize the sets named by a two-bit command. On 25,200 new transfers this policy completes 207 more on time than the best single order and 138 more than a two-bit neighbor rule. Three commands come within 0.006 percentage points of four in expectation.
]
#small[*Keywords* #h(0.5em) Active perception, interactive quantization, motion planning, depth history retrieval.]
#draw(1,"replies","Two outcomes under one public preview. A–C. In MuJoCo replay, the old offset at tile 2 selects one of two neighbors. Green cells are the offsets mapped to each instruction. The neighbor checks its own offset. D. Despite a 12 ms delay the conditional request uncovers a shorter path. E. In the second trial the check fails. The parallel pair certifies a different crossing and finishes first. Both schedules use three bits.")

= Introduction
Consider a robot carrying a part past moving fixtures with a clear detour around them. A shorter crossing can leave enough time to finish the next operation before its deadline. The difficulty is that an occluded view may leave both ends of a gap uncertain. Which pieces of depth history should the controller retrieve, and should it wait for one before requesting the other?

An earlier transfer study found a 3.68 percentage point gain from planning two requests jointly over a fixed pair.#cite(1) Changing the second address alone while preserving the first request and all stop decisions recovered less than 0.001 points. This contrast motivates a comparison that charges for the instruction itself and gives the fixed schedule a head start.
#pagebreak()
In Figure 1 the visible geometry and the 1,902 ms deadline are identical across the two trials. A parallel pair reads tiles 1 and 2 and dispatches at 52 ms. The serial policy reads tile 2 and uses the sign of its offset to select tile 3 for a negative value or tile 1 for a positive one. It dispatches at 64 ms. Before reading, its predicted chance of success is 48.61%, against 36.18% for the parallel code and 44.42% even for full parallel observations. In the second trial, the coarse test rejects a gap that the parallel code can certify.

Suppose an archive can serve two records per transfer. A controller can use both slots at once, or keep one slot in reserve until it knows which record to ask for. We study when this delay pays for itself. We then relax the read cap and compare the two schedules at the same average cost.

= Related work
== Planning with costly observations
The Canadian Traveler Problem with remote sensing assigns a cost to inspecting uncertain edges.#cite(2) DIRECT and BISECT select expensive edge evaluations to identify a feasible path.#cite(3) Adaptive routing, limited-adaptivity planning and stochastic probing compare contingent probes with advance commitments.#cite(4,5,6) Bayesian probing on graphs couples rewards through hidden endpoint states.#cite(7) In robot task planning, Park et al. ask when an external answer can reduce belief uncertainty.#cite(8) Here the robot has a feasible detour. A shortcut must save time and remain admissible for every state compatible with two messages.

== Sensor information and robot decisions
Athena schedules acquisition and cache reuse around decision requirements.#cite(9) FootQuery retrieves depth history for predicted touchdown regions.#cite(10) Action-based sensors and sufficient information structures formalize which distinctions a controller needs.#cite(11,12) Collision-oriented depth compression predicts free travel.#cite(13) Pedram et al. optimize when, where and at what resolution to transmit a map for planning.#cite(14) DEEP measures the downstream value of extra perception compute under resource constraints.#cite(15) We compare local refinement with changing the next address under a fixed bit cap.

== Quantization and feedback
Sequential detection couples quantization to stopping.#cite(16) Distributed quantization networks use messages between sensors. Interactive scalar quantization trades rounds against rate when selecting an extremum.#cite(17,18) Feedback can have zero asymptotic value for some detection networks.#cite(19) Joint quantizer and controller design, rate-efficient policies and the geometry of decision partitions also have established precedents.#cite(20,21,22) In our problem the decoder must name a specific crossing. Two replies that establish the existence of some passage can still leave every individual path uncertain.

== Contribution
We derive how many crossings a fixed pair can certify and when a single bit can direct the second request to a more useful neighbor. We give an exact test of the gain against earlier parallel reads under prior perturbations. Moving a mechanical stop then tests a geometric prediction for where this gain collapses. For a shared read allowance, we construct a fixed-address policy with the same conditional distribution of spending. We then characterize when an ordering suffices and optimize a small set of follow-up requests. Sections 7.6, 7.14 and 7.18 compare the schedules, spending rules and commands.
#pagebreak()
= Motion and information model
== What the planner observes
A public preview $q$ specifies the current depth tests, the geometry, a deadline $D$, the available trajectories and the conditional distribution of each cached observation. Tile $i$ stores a local observation $X_i$ in a finite ordered set $cal(X)_i$. The planner knows the probabilities $p_i (x) = Pr(X_i=x | q)$, with positive mass on every listed symbol. In the planning model the tiles are conditionally independent. We suppress $q$ in the notation.

A serial query takes $tau$ milliseconds. After $k$ serial requests the robot can dispatch at $t_k = t_0 + k tau$. The first encoder sees its own observation and the public problem. The second reader knows its address. In the shared model it also sees the first answer. In the independent model it uses a single public test at each address. Before opening any record, the planner maps every possible response to a motion or another request. Both readers know the resulting codebook. We also consider a charged instruction that tells the next reader both its identity and its test.

== Clearance under partial information
For each candidate trajectory $a$, let $S_(i a) (t)$ be the set of tile symbols consistent with passage at dispatch time $t$. A symbol passes only when every physical state it represents clears the prescribed envelope. If the transcript leaves the set $C_i$ possible at tile $i$, the motion is admissible exactly when

$ C_i subset.eq S_(i a) (t) quad "for all" i. $

An unread tile retains $C_i = cal(X)_i$. For an interior crossing, at most two adjacent sites constrain the path. Each local test accepts a prefix or suffix of the order, including the entire set or the empty set. Later dispatch can only shrink the acceptance sets. A clear exterior route is always available. These assumptions let us check entire message cells without drawing individual states.

== Deadline objective and budgets
Let $T_a$ be the motion time and $G$ the distribution function of an independent downstream service time $H$. The conditional reward for a certified trajectory is

$ u_k (a) = Pr(t_k + T_a + H <= D) = G(D-t_k-T_a). $

A policy maximizes mean reward. Ties favor fewer expected requests and then earlier expected motion completion. A mandatory policy queries two distinct sites. An optional policy can dispatch immediately or stop after one. The notation $2+1$ reserves four messages at the first site and two at the second. The alternative $1+2$ reverses the capacities. Unused message labels are permitted. Mandatory fixed-width replies occupy all allocated bits, even for predictable answers.

An adaptive policy can choose the second address from the first message. A fixed policy commits to both addresses and their order from $q$ alone. It may still tailor the second test to the first reply, stop when allowed and select the best admissible motion at the end. Both policies can choose a different first address for each preview.

== The cost of a reply
The preview selects a public protocol before any tile opens. The first address is public. In the reply-only comparison, the request address costs zero bits. In the charged comparison, every change in destination or test after the first answer must be encoded in an instruction. A one-bit instruction selects one of two public address–test pairs. Independent fixed requests can run concurrently at $t_1$. The main charged test compares two complete schedules, each using two reads. Section 7.9 relaxes this cap. Timing and silence convey no extra information. We count logical bits, with packet costs discussed in Section 9.
#pagebreak()
= What the first reply must distinguish
== A shared obstacle with three possible decisions
Consider one trajectory per gap and a first query at a site shared by two adjacent gaps. We call this site the pivot. Suppose a preview-only motion as fast as the best one at $t_1$ remains admissible at $t_2$, and a single unrestricted reply at $t_1$ can never qualify a faster motion. We call this the _stable_ case. Because admissibility shrinks with time, any faster route at $t_2$ must require two replies.

*Proposition 1.* In the stable case, three first messages and a binary second reply attain the unrestricted two-site value. The result holds for either stopping rule, even with independent readers.

*Proof.* Fix the first site. Any improvement requires a gap incident on that site. A nonadjacent second request leaves at least one missing endpoint of every faster gap. For each adjacent gap, the pivot either qualifies its own side at $t_2$ or rules it out. If it qualifies, the conditional value of checking the other side is constant across all qualifying pivot symbols by independence. A yes/no answer from that neighbor selects the shortcut or the common fallback. With optional stopping, choose the more valuable eligible side or stop when neither improves on the fallback at $t_1$. Under mandatory purchase, compare against the fallback at $t_2$ and fill an unused query if needed. The address identifies the only relevant gap. These three instructions and one final bit suffice. Optimize the first address and, when permitted, compare with immediate dispatch. $square$

#draw(2,"mechanisms","Three finite examples under two mandatory requests. A shared obstacle can direct a query to one of two neighbors. Parallel tracks in a single gap can require the same early precision with both addresses fixed. A neighbor with three different outcomes can instead reward a more precise final reply. Each fraction gives the optimum for the indicated order.")

*Necessity.* Let the pivot allow left only, neither or right only with equal probability. The two neighboring sites independently pass with probability $1/2$. Set shortcut reward to one and fallback reward to zero. The ternary instruction yields $1/3$. With a binary first alphabet, the message containing “neither” can certify no side. Its complement can certify at most one. Starting at a neighbor also exposes only one possible gap. Thus the optimum is $1/6$, even with an unrestricted second reply. Committing to both addresses reduces either allocation to $1/6$.

The stable condition is testable before reading. At $t_1$, examine all motions faster than the best preview route. Each such motion must have at least two endpoints whose tests reject some currently possible symbol. At $t_2$, check that a preview route of the same duration remains. These two checks determine when the planner can use a three-way instruction without evaluating a larger reply alphabet.
#pagebreak()
== Parallel tracks with fixed addresses
Now keep the two endpoints fixed and share the first reply with the second reader. Each endpoint accepts a contiguous set of tracks. The left endpoint reports a lower limit $X$ and the right an upper limit $Y$. Both are independent and uniform on $0, dots, n-1$. Track $r$ succeeds when $X <= r <= Y$. A certified track has reward one and the fallback has reward zero. Let $A$ be the first alphabet size, $k=min(A,n)$ and $n=k q + s$ with $0 <= s < k$.

*Proposition 2.* For any second alphabet with at least two symbols, the best success probability is

$ V_A = (n(n+1) - k q(q-1) - 2 s q)/(2 n^2). $

*Proof.* Start with $X$. For a first message with possible values $C$, the smallest admissible track is $r=max C$. The last site only needs to report whether $Y >= r$. Any smaller track fails for a member of $C$, and a larger track can only reduce the chance of success. For each $x in C$, merging loses the $r-x$ pairs with $x <= Y < r$. Sorting the cell maxima and assigning each $x$ to the smallest maximum covering it can only reduce loss. This gives contiguous cells. A cell of size $c$ loses $c(c-1)/2$ pairs. Transferring one value from a larger cell to a smaller one reduces total loss whenever their sizes differ by at least two. The optimum therefore uses $k-s$ cells of size $q$ and $s$ of size $q+1$. Subtract their losses from the $n(n+1)/2$ feasible pairs and divide by $n^2$. Reversing the two sites reflects the triangle and gives the same result. $square$

For three tracks, two first messages recover five of nine pairs. Three first messages recover all six feasible pairs. The two policies buy the same records in either order. Merging rows 0 and 1, for example, loses the pair $(0,0)$. The early bit matters because the planner must choose which track the second site should check. This is a one-sided loss calculation for an ordered comparison. A zero-error protocol that must decide every pair has to distinguish every row of this triangle.

For an $n$-track gap with $k$ equal-width first cells and $k$ dividing $n$, the absolute loss from the full-information value simplifies to $(n-k)/(2 n k)$. It tends to $1/(2 k)$ as the track grid becomes finer at fixed reply capacity. The effect persists under arbitrary refinement of the last message. In a real motion library tracks can take different times, so this expression describes a controlled special case.


== A reversal when the final decision has three outcomes
Let a fair pivot choose left or right. Each neighbor independently allows no shortcut, a slow shortcut only or both slow and fast shortcuts, with equal probability. Their rewards are $0$, $1/2$ and $1$. A binary pivot reply and a ternary neighbor reply attain the full expected value $1/2$. A binary final reply must merge two of the three outcomes. Grouping slow and fast permits the slow route on both. Grouping blocked and slow permits the fast route on one. Each choice yields $1/3$. Starting from a neighbor can qualify a shortcut only when the pivot points to it, giving at most $1/4$.

The three examples isolate different decisions. The first asks where to look. The second asks which crossing to certify. The third needs to choose among motion speeds after observing the last endpoint. The balance depends on the available trajectories and their deadline rewards. The accompanying finite enumerator checks all message partitions and every first address for these examples.
#pagebreak()
== An exact tradeoff between feedback and precision
Return to the fixed pair with equal rewards in Proposition 2. Allow either endpoint to block every track. On $n$ tracks numbered $0,dots,n-1$, the lower limit $X=n$ and upper limit $Y=-1$ encode these failures. Every pair is possible, with arbitrary positive weights.

*Proposition 3.* Let the two reply alphabets have sizes $A,B>=2$. An instruction to the second reader is a function of the first reply with at most $F>=1$ values. The optimal probability of certifying a track equals the largest probability that $[X,Y]$ contains at least one of

$ K = min(n, A-1, F(B-1)) $

chosen track positions. Empty intervals count as failures.

*Proof.* Take a first cell and let $x^*$ be its largest lower limit. Every motion chosen on that branch must use a position at least $x^*$. The cell containing $n$ can never succeed. The other cell maxima therefore hit every successful interval with at most $A-1$ positions. Now fix a feedback instruction. Each second cell has a smallest upper limit $y^*$. Every successful interval reaching this cell contains $y^*$, because the selected position is at most $y^*$ and at least its own lower limit. The cell containing $-1$ can never succeed. Taking these points over the instructions gives a second hitting set of size at most $F(B-1)$. The smaller bound applies.

Conversely, order any $K$ positions and group them into at most $F$ lists of at most $B-1$ positions each. Send the index of the first position at least $X$, or a null. The controller forwards just the list index, using a default instruction for a null. The second reader identifies the largest position on that list at most $Y$, or sends a null. The controller can compare the two positions and certify exactly the intervals hit by the chosen set. $square$

Maximum coverage of intervals by a prescribed number of points is a classical problem.#cite(23) Our reduction identifies how many points a distributed interface can use. For a candidate point $j$ following $i<j$, the extra covered mass is $Pr(i<X<=j<=Y)$. A dynamic program over the last point and the number chosen takes $O(K n^2)$ time after tabulating these masses. It also applies to weighted empirical intervals.

#results(1,"Equal-reward crossings with both null states and at least three tracks. A fixed feedback field is counted once. All cases use two requests.",([First bits],[Feedback bits],[Last bits],[Total bits],[Usable positions]),(
 ([1],[0],[2],[3],[1]),
 ([2],[0],[1],[3],[1]),
 ([2],[1],[1],[4],[2]),
 ([2],[2],[1],[5],[3]),
 ([2],[0],[2],[4],[3]),
))
*Corollary (paid feedback).* Charge $a$ bits for the first reply, $f$ for feedback and $b$ for the last reply, with $T=a+f+b$. The two bounds on $K$ are $2^a - 1$ and $2^(f+b)-2^f$. The smaller is at most $2^floor(T/2)-1$. Two independent replies of widths $floor(T/2)$ and $ceil(T/2)$ attain this bound up to the cap $n$. If the second reader already sees the first answer, $T-1$ early bits and one last bit instead support up to $2^(T-1)-1$ positions. The null states are essential here.
#pagebreak()
== Prefix messages and the cost of a test
#set math.equation(numbering:none)
Proposition 3 charges fixed widths. A different interface permits a short reply on one branch in exchange for a longer reply on another. We charge every bit on the path. A charged instruction specifies the next address and the entire response map. The first reply and the instruction each use a prefix code. A sole predetermined instruction has length zero. Every issued query requires a nonempty answer. Reply length and timing carry no information outside these codes.

*Proposition 4.* For the fixed pair in Proposition 3 and a worst-case budget $T$, choose a prefix tree of instructions. Assign instruction $g$ length $c_g$, terminal width $b_g>=1$ and $k_g$ useful positions. Let $d_g$ be one for a single instruction that also accommodates the first null, and zero elsewhere. The largest feasible number of positions is the largest $sum_g k_g$ up to $n$, subject to

$ k_g <= 2^(b_g)-1, quad sum_g (k_g+d_g) 2^(c_g+b_g) <= 2^T. $
#set math.equation(numbering:"(1)")

A null-only instruction is allowed. Any unused leaf may be deleted. Weight the resulting positions by the interval coverage objective in Proposition 3.

*Proof.* Group the first messages by their instruction. Within group $g$, the two arguments of Proposition 3 give hitting sets bounded by the number of productive first labels and by $2^(b_g)-1$. Their union across groups covers every successful pair. With a worst-case cap, each first word in the group has length at most $T-c_g-b_g$. The first code must also represent a null. Kraft's inequality gives the stated sum. A prefix-free terminal code can be padded to its maximum width within each group because every second observation can follow every first label. Conversely, assign $k_g+d_g$ first words of the stated maximum lengths by Kraft's inequality. Give each group its assigned list and use the two rank tests in Proposition 3. $square$

Let $Q_d(k)$ be the minimum weighted sum above for $k$ positions and $d in {0,1}$ nulls. A single instruction costs $(k+d)2^ceil(log_2(k+1))$ for $k>=1$. An internal node costs twice the sum of the two child costs. Minimize over splits of $k,d$ between nonempty children, with $Q_1(0)=2$. This takes $O(k^2)$ time for all capacities through $k$. For $T=2, dots, 8$, the maximum numbers of positions are $1,1,3,4,7,9,15$. A direct enumeration of feasible lengths agrees.

*Even budgets.* By Cauchy–Schwarz and the instruction Kraft inequality, $(sum_g k_g)^2 <= sum_g k_g^2 2^(c_g)<2^T$ for a positive count. At even $T$, balanced independent replies meet the resulting integer bound. At five bits a prefix code can support four positions. Three use one instruction, the fourth uses another, and the first null shares the latter. This choice also provides a way to redirect a failed test to a different neighbor.
#pagebreak()
= Optimizing both replies
== Terminal decisions
For a first site $i$ and a first message cell $C$, consider a second site $j != i$. Retain trajectories admissible on $C$ and on every unqueried site at $t_2$. The remaining condition for each trajectory at $j$ is a prefix or suffix. Let $L_(i j) (C,J)$ be the largest $u_2$ of a trajectory covering a set $J$ of second symbols. Ties favor shorter duration. We write $p_j (J)$ for the total conditional mass in $J$.

*Lemma 1.* A terminal encoder with at most $B$ labels admits an optimal partition into at most $B$ intervals of the ordered observations.

*Proof.* Fix the set of at most $B$ actions selected by a feasible encoder. Assign symbols to the highest-priority action that accepts them. Each action removes a prefix or suffix from the remaining interval. The newly assigned symbols are therefore contiguous, and this reassignment can only improve the score. $square$

Index the second symbols from 1 to $n_j$. Define $F_b (r)$ for the first $r$ symbols, at a fixed $i,C,j$. Then

$ F_b (r) = max_(0 <= l < r) { F_(b-1) (l) + p_j ([l+1,r]) L_(i j) (C,[l+1,r]) }. $

The empty prefix scores zero. A positive prefix with zero labels is infeasible. The table uses $O(B n_j^2)$ time after interval rewards are available. Two one-sided scans over the motion list give the fastest action covering each interval from its two endpoints. A common detour guarantees coverage.

== A continuation has a constant value on its support
A continuation specifies a stop motion or a second address, a terminal encoder and a motion for each terminal label. Each motion accepts an interval of first-site observations. The intersection of these intervals is the set on which the entire continuation is admissible. The second observation law is independent of the first symbol, so the continuation has one conditional value everywhere in this interval.

Write $V_i (I)$ for the best continuation valid on the whole first interval $I$. For each possible second address take $F_B (n_j)$, maximize over addresses, and include the best admissible one-read motion when stopping is allowed. For a fixed pair, hold $j$ constant throughout the first partition. In every case the optimization depends on publicly computable probabilities and support sets.

There are two reasons why a more precise first label can help. The destination of the next query can change, and the test at a given destination can change. A fixed pair retains the second possibility.

*Example.* Suppose the first sensor narrows a lower limit to $C={0,1}$ in Figure 2B. The only universally valid choices from its side are tracks 1 and 2. The last sensor tests $Y >= 1$. If a finer first cell isolates $X=0$, the test becomes $Y >= 0$ and track 0 is always available. A second message that exactly reports $Y=0$ cannot rescue the coarser cell, since $X=1$ would violate clearance. The lost option is the ability to qualify track 0 before the second query.

*Ordered baseline.* If all first cells must be contiguous, replace each terminal interval reward in (5) by $V_i$ for the corresponding first interval and use the first-site probabilities. This simpler search is exact for ordered bins. The next section gives an exact algorithm when a first message can correspond to several disjoint ranges.
#pagebreak()
== Exact first messages by noncrossing partitions
A first label can recur after another label. Figure 3 shows a case where that extra freedom improves completion. We use a weaker ordering property that holds for every optimal value.

*Lemma 2.* Some optimal first partition contains no four ordered symbols assigned to labels $A,B,A,B$ with $A != B$.

*Proof.* Fix selected continuations and give them a common priority by conditional value, then by expected purchases and finish time. Resolve all remaining ties consistently. Reassign each symbol to the best continuation that accepts it. This preserves feasibility and can only improve the objective. If $A$ has higher priority, its support interval contains the intervening $B$ symbol. That symbol would have selected $A$. If $B$ has higher priority, the same contradiction applies to the intervening $A$. $square$

The proof uses the interval-envelope property familiar from Davenport–Schinzel sequences.#cite(24) It permits nested cells. Let $D_k (I)$ denote the best _unnormalized_ reward on first interval $I$ using at most $k$ messages. The one-cell value is $p_i (I) V_i (I)$. For larger $k$, consider all cuts into two nonempty consecutive intervals $I_1,I_2$ and all positive budgets adding to $k$. When the two endpoints have different labels, the split candidate is the best $D_h (I_1) + D_(k-h) (I_2)$. The other candidate shares a label between the two endpoints of $I$. Its value is

$ p_i (I) V_i (I) + max_(cal(H)) sum_((J,h) in cal(H)) (D_h (J) - p_i (J) V_i (I)). $

Here $cal(H)$ contains disjoint strict interior intervals, each with a positive budget $h$, and their total budget is at most $k-1$. The empty collection is allowed. A weighted interval schedule over the interior computes the maximum.

#draw(3,"cuts","A noncontiguous first label in the original grid. At 20 mm/s the exact code reuses S on both sides of A. The three other messages trigger distinct tests at tile 2. The ordered and exact rows each use four labels. The gain is small but rules out an exact reduction to threshold bins.")

*Why the cases suffice.* If the first cell ends before the rightmost symbol, cut at its last occurrence. Every other label lies on one side of that cut by Lemma 2. Otherwise the endpoint cell spans all of $I$. Its continuation must cover the full interval, including the gaps between occurrences. The intervening subproblems have disjoint label sets and are exactly the intervals in (6). Conversely, assigning an outer continuation and filling any allowed gaps yields a valid code. Induction on $k$ proves optimality.
#pagebreak()
== A prefix code with at most three bits
Fixed widths provide a clean experiment. A sensor that can terminate a message after inspecting its record has another option. One first outcome can take a single bit and leave two bits for the neighbor. Two other outcomes can take two bits each and leave one. A three-bit first message can lead directly to dispatch if stopping is allowed.

For example, with a strict three-bit cap the word set `0, 10, 11` permits a four-way terminal decision after the short code and a binary one after each long code. The controller must announce the same decodable mapping to both readers. Gains over $2+1$ thus measure the value of different widths within a single preview.


For a prefix-free first code, a word of length $ell$ consumes $c = 2^(3-ell)$ units out of eight by the Kraft inequality. We require a nonempty response to each active query. The word leaves space for $c$ possible terminal labels. When $c=1$ the policy must stop, since every active request consumes at least one bit. Thus $c in {2,4}$ under mandatory purchase and $c in {1,2,4}$ under optional purchase. Fixed widths are feasible special cases.

Use the recurrence from Section 5.3 with $k$ counting units. A split distributes units between children. An outer message of cost $c$ leaves at most $k-c$ units for nested intervals, and $V_i$ uses the terminal capacity associated with $c$. Maximize over $c$. For fixed word lengths, Lemma 2 still applies because the payoff and the admissible set of each continuation remain fixed. Kraft feasibility depends only on lengths. The assignment to bit strings can follow the partition search. This gives the optimum within the stated class of two distinct queries and a prefix-free first message. At a purchased terminal site we pad the reply to its remaining width.

== Implementation and independent checks
Let $n$ be the number of first symbols after merging adjacent symbols with identical admissibility sets, and $K$ the first alphabet size or the Kraft budget. The interval table uses $O(K n^2)$ memory. After computing the continuation table, ordered bins take $O(K n^2)$ time. Enumerating outer intervals, budgets and weighted interior schedules takes $O(K^3 n^4)$ time in the worst case for the implemented search. Terminal tables are cached by the set of currently admissible actions. These bounds exclude the offline generation of trajectories.

For each candidate first address, solve the table on its entire support. At the root compare these values and, when permitted, immediate dispatch. Reconstruct the chosen partition by backtracking. Before replay we check all terminal rectangles against (1), require complete and disjoint message coverage and recompute the score of the decoded tree. The simulation then opens only the records requested by this tree.

A separate enumerator compares the solver with all set partitions on 600 random motion menus, including noncontiguous and crossing partitions. It evaluated 26,108,166 terminal partitions. All 54,000 fixed-alphabet comparisons agreed on success, expected purchases and completion time within numerical tolerance. An unrestricted subset recursion agreed on 6,000 prefix-code comparisons. Direct enumeration of all five observations also agreed with 600 full-bank values. Appendix A describes an independent check using exact sufficient messages.
#pagebreak()
== Planning without a feedback channel
Consider independent readers. Each knows its own record, the preview and the fact that it received a request. The second address can depend on the first answer, but all branches reaching a given second address share one response map. We require both requests in this section.

*Fixed addresses.* With both addresses fixed and their order chosen freely before reading, any $2+1$ protocol can be executed in reverse as a $1+2$ protocol. Query the readers in reverse order, retain their maps and swap the decoder inputs. The same motion results for every pair. This gives equality of the optimal values for the two allocations for any motion rewards. Early precision can help a fixed pair only if the protocol includes some further asymmetry, such as feedback or stopping.

*Adaptive addresses with a binary second reply.* Relax the common-map requirement and solve Section 5.3. If all branches visiting the same reader implement a common binary test up to relabeling, the upper bound is attained. A branch choosing one constant motion accepts either output of that test. If two tests conflict at reader $j$, enumerate a common binary partition there, fix it, and solve again. The remaining readers are still relaxed. Prune a branch once its optimistic value cannot improve the incumbent. Along each search path, a new reader is fixed at every conflict.

To see why this is exact, fix all the other choices and consider two labels at $j$. The support of a label is the intersection of the local admissible sets of the motions it must authorize across all incoming branches. This is an interval. Its value per symbol, averaged over the incoming branches, is constant by independence. The higher-value label may take its full support, leaving the complement to the other. Enumerating an interval and its complement therefore suffices, including the case of a constant map. For a locked reader the first-site continuations still have interval support, so Lemma 2 applies unchanged.

*Adaptive addresses with a binary first reply.* If the two answers select different destinations, the second address identifies the branch. An independent reader can run the same terminal policy as a reader that sees the first answer. Enumerate binary first partitions as above and optimize over distinct address pairs. If both answers select the same reader, the fixed-pair reversal already covers the case. This exhausts the possibilities.

This search can be expensive. With $s$ candidate second sites and at most $n$ symbols per site, a direct bound on its leaf count is $O(n^(2s))$. We use it as an offline comparator. The code checks that every terminal partition depends only on the requested site and public information. On 600 further random problems, an independent enumeration evaluated 1,788,390 pairs of local partitions. All 2,400 optimal-value checks agreed. Six problems favored $1+2$, sixteen favored $2+1$, and the rest tied in completion probability.

*Preserving an existing policy.* To reproduce an existing map without feedback, group second symbols by the vector of motions the controller would choose over every incoming branch. Different vectors require different labels, and a vector index suffices. With $m$ branches and $B$ ordered terminal cells per branch, their common refinement has at most $1+m(B-1)$ intervals. For $2+1$ this gives at most five labels at a reader. Section 7 measures the effect of sending fewer.
#pagebreak()
== When should a bit buy a different address?
Charge three bits in total, with two mandatory replies of positive fixed width. A public preview permits two schedules. In the first, the readers return two bits and one bit independently. Let $V_F$ be the best fixed-pair value from Section 5.6. In the second, one answer bit selects a one-bit instruction, followed by a one-bit reply. Let $V_R$ be its optimum. Both schedules can choose the first reader. The best value is $max(V_F,V_R)$. A first message that changes only the test at the same address cannot improve on $V_F$. That reader could send the two potential answers in advance. A strict gain requires a change of address.

*Proposition 5.* Fix a common dispatch time and subtract the best preview-only reward. Suppose every improving motion requires both ends of one gap. At each end of each gap, the nontrivial acceptance sets are nested. At a shared endpoint they extend from opposite extremes for the two gaps. For a motion $a$ through a gap incident to a pivot, let $A_a$ be its pivot acceptance set, $p_a$ its probability, $q_a$ the pass probability at its neighbor, and $r_a>0$ its excess reward. Write $v_a=q_a r_a$. The routed value above the fallback is the larger of the best single test $max_a p_a v_a$ and

$ max_(a,b) {p_a v_a + (1-p_a) v_b}. $

The maximum ranges over ordered pairs on opposite sides of a common pivot with $A_a union A_b = cal(X)_i$. Ignore an empty list. For the fixed value, choose either orientation of one gap and a list $L$ of one to three motions through it. Maximize

$ (min_(a in L) q_a) sum_x p_i (x) max({0} union {r_a : a in L, x in A_a}). $

With no improving motions both gains are zero.

*Proof.* The most restrictive observation at either end rules out every improving motion on that gap. It consumes one label. A binary terminal reply therefore supports at most one improving action per first branch. One productive branch gives the single-test bound. Two productive branches must use opposite gaps because a single gap has a pivot null. Together their supports must cover the pivot. On overlap, assign all mass to the larger $v_a$. Trying both orders implements this choice. For a fixed pair the two-bit side has at most three productive labels. All use the same binary terminal test. The largest admissible pass cell is the intersection of their nested neighbor sets, of probability $min q_a$. At the first site assign each symbol to its highest-reward available motion. These constructions attain both bounds. $square$

*Algorithm.* Sort each side by increasing pivot mass. For a given priority motion, the complementary motions that complete a cover form a suffix. A binary search and suffix maximum give the best partner. With constant-time set tests this takes $O(m log m)$ time for $m$ incident motions. Enumerating fixed triples takes cubic time with nested sets. Section 7.5 checks this rule against the general solver.
#pagebreak()
== Comparing a serial query with every faster fixed pair
Parallel readers can reply a full request earlier. A useful test should account for how soon a fixed pair can act and how much it can learn. Give that pair unrestricted observations at $t_1$. Also allow immediate dispatch at $t_0$. Call this set of fixed alternatives $cal(F)$. It covers a single early observation too, since another reader can return in the same slot. The admissible motion after a full reply is simply the fastest one for that observation. This choice remains optimal under any change of observation probabilities with the same support.

Fix the three-bit serial policy $R$ designed for the nominal conditional law $P$. On a joint history $z$ let $d_f (z)$ be its on-time probability at $t_2$ minus that of alternative $f in cal(F)$ at the earlier clock. Both probabilities integrate the independent service time. We allow a fraction $epsilon$ of the observation law at each preview to change arbitrarily within the support. Such contamination models quantify the sensitivity of a decision to its prior.#cite(25) We keep the preview, motion tests, service law and deadlines fixed.

*Proposition 6.* Write $Delta_f=bb(E)_P d_f$ and $m_f=min_z d_f (z)$. The minimum advantage of $R$ over the best fixed alternative across all laws $(1-epsilon)P+epsilon Q$ on the same support is

$ L(epsilon) = min_(f in cal(F)) ((1-epsilon) Delta_f + epsilon m_f). $

A positive value certifies a gain even if the fixed pair is reselected under the changed law. When every $Delta_f>0$, the guarantee holds for $epsilon$ strictly below $min_(f:m_f<0) Delta_f/(Delta_f-m_f)$, with an empty minimum taken as one. For Figure 1 the threshold is 4.72%.

*Proof and computation.* Take the minimum over $f$ and $Q$ jointly. For a fixed competitor, concentrating $Q$ on a history with the smallest difference attains the bound. The serial tree has at most four leaves. Each specifies a motion and two local message cells. Within a leaf, the difference is smallest where the fixed pair can execute its fastest possible motion. Scan that pair's paths in order and keep the first one compatible with the leaf. Compatibility requires full support on every unread site of the fixed policy and nonempty intersection with the leaf's sets at its two observed sites. The product support makes these checks sufficient. Take the smallest difference across leaves. $square$

For five tiles the procedure compares ten pairs and immediate dispatch. It visits at most four serial rectangles for each candidate, without enumerating histories at the other sites. The same calculation permits a correlated $Q$. The nominal tree remains fixed throughout. Exhaustive tests on 244,554 states across 1,000 random menus agreed on all 11,000 competitor means and extrema and 21,000 perturbed bounds.
#pagebreak()
== Optimizing the worst-case gain
Can a different first partition or terminal test keep a positive advantage when Proposition 6 rejects the nominal tree? We optimize that advantage directly. For a fixed contamination level $epsilon$, enumerate the first address and two candidate continuations, one for each first bit. For a given second address, a continuation names two motions. Use the faster one wherever it passes and the slower one elsewhere. This reassignment weakly improves reward on every history and therefore preserves the optimum. Discard pairs that fail to cover the second support. The common support of their motions at the pivot is the set of symbols where the continuation can run.

Let $v_c$ be the nominal reward of continuation $c$ conditional on a supported pivot symbol. It is constant by independence. For a fixed competitor $f$, let $u_f$ be its nominal mean. For each pivot symbol $x$ and supported continuation, tabulate

$ h_c (x) = min_f (epsilon min_(z:z_i=x)(u_c (z)-u_f (z)) - (1-epsilon) u_f). $

Here $u_c(z)$ and $u_f(z)$ denote the two conditional rewards on the complete history, with service time integrated out. Set $h_c(x)=-infinity$ outside the support. The inner minimum uses the same intersection test as Proposition 6.

*Proposition 7.* For two continuations $a,b$ with $v_a >= v_b$, consider the largest feasible floor $lambda^* = min_x max(h_a (x),h_b (x))$. Try this value and all distinct finite $h_a (x)$ below it. For each trial $lambda$, assign $x$ to $a$ if $h_a(x)>=lambda$ and to $b$ otherwise. The largest value of

$ lambda + (1-epsilon) sum_x p_i (x) v_(c(x)) $

over these assignments is the maximum worst-case gain for the two continuations. If the supports leave a symbol uncovered, discard the pair.

*Proof.* For a fixed assignment, the minimum in Proposition 6 separates into its nominal routed reward times $1-epsilon$ and the smallest selected $h_c(x)$. Fix a lower bound on this last term. All feasible symbols can be assigned to the higher-value continuation independently. The assignment changes only at its penalty levels. Between changes the largest feasible floor is best. This gives exactly the stated search. $square$

The scan costs $O(n log n)$ per pair after forming the tables for $n$ pivot symbols. With the option to retain the fixed policy, discard pairs whose nominal gain is already nonpositive. A positive gain requires two distinct second addresses. A direct enumeration of 1,589,328 decision trees on 1,000 random menus matched the optimum in all 5,000 checks. Section 7.7 measures how much this optimization adds over checking the nominal policy alone.
#pagebreak()
== What a third simultaneous request buys
A three-bit cap also permits one bit from each of three readers if a third read is available. All three answers reach the planner at $t_1$. Send the pivot test and the two possible follow-up tests together. The controller can use the pivot answer to ignore one follow-up. If both instructions address the same site, use two bits there. The original action remains feasible at the earlier clock. Thus parallel access to _up to_ three sites weakly dominates the charged serial tree for every history. This construction can require a third record.

*Proposition 8.* At a common dispatch time under Proposition 5, suppose local tests at opposite gaps are prefixes and suffixes of the pivot order. Let $R$ denote the best serial excess reward. With at least three sites, the best excess reward from three distinct simultaneous binary observations is the larger of $R$ and

$ max_(a,b) m_(a b) (v_a+v_b-q_a q_b min(r_a,r_b)), quad m_(a b)=Pr(X_i in A_a inter A_b). $

Here $a,b$ use opposite gaps at pivot $i$. The second term can strictly improve on $R$ only if $m_(a b)>1/2$ for some pair.

*Proof.* Three queried sites on a line support at most two complete gaps. A single gap can use at most one productive bit value at each end because the null consumes the other. For two gaps, each has only one productive pivot cell and one productive outer cell. If the pivot cells differ, the pivot answer selects a side. This is exactly the serial cover in Proposition 5. If they coincide, the productive cell lies in $A_a inter A_b$. On that cell the controller can use either passing neighbor. It takes the higher reward when both pass. Independence gives the displayed expectation. Enlarging each cell to its full admissible set attains it. Conversely, a serial single test can ignore the third bit, and both sides of a serial cover can be queried in parallel.

For positive overlap the opposing tests cover the pivot order. The serial policy can give priority to the higher $v$ on the overlap. With $v_a>=v_b$, its value is at least $m_(a b) v_a + (1-m_(a b))v_b$. The joint term is at most $m_(a b)(v_a+v_b)$. Subtraction proves the threshold. $square$

*Sharpness.* Let the pivot permit only the left gap, either gap, or only the right gap with probabilities $(1-m)/2,m,(1-m)/2$. Each outer reader independently passes with probability $q$, and a shortcut earns one. The best serial and fixed-pair values are $q$ and $(1+m)q/2$. The joint test gives $m q(2-q)$. For every $1/2<m<1$, choosing $0<q<2-1/m$ makes the joint test strictly better. At $m=0.8$ and $q=0.5$ the serial, fixed and joint values are 0.50, 0.45 and 0.60.

For general path libraries, fix the other two encoders and decoder. A label is admissible on an interval and has constant conditional utility there, as in Section 5.6. Give the better label its full support at each reader in turn. Each binary map is then an interval and its complement. We search these maps for all ten triples, pruning partial choices by revealing unresolved records in full. There are $O(n^6)$ combinations per triple for at most $n$ symbols per site.
#pagebreak()
= Transfer experiment
== Geometry, trajectories and timing
The simulated robot holds a cylindrical payload of radius 14 mm at a fixed height. It moves from $(-60,0)$ to $(60,0)$ mm in the task plane. Five sliders of radius 14 mm move along $x=0$ on separate bounded rails. Their nominal centers are $y_i=(i-2)P-u$ for $i=0,dots,4$, with pitch $P$ and shift $u$. The arm first moves laterally to a crossing coordinate $y$, traverses the bank, and returns laterally to the goal. We use the same seven-axis Franka Research 3 kinematics and rest-to-rest quintic strokes as the previous study.#cite(1,26,27) Each nonzero stroke lasts at least 160 ms.

Each offset lies in $[-B,B]$, where $B=P/2-16$ mm. The two detours cross at $plus.minus (2.5P+16)-u$. Let $T_"out"$ be the faster detour duration. We evaluate four nested libraries. *Centers* offers each gap midpoint and both detours. *±8 mm* adds integer offsets up to 8 mm on either side of each midpoint. *Interior* includes every integer crossing between nominal centers. *All paths* adds the remaining integer exterior crossings up to each detour. The set of physical trajectories is the same for every policy in a comparison.

Dispatch starts at $t_0=40$ ms, with $tau=12$ ms per request unless varied. For trial $h=0,dots,20$, the task deadline and the downstream service time in milliseconds are

$ D = 40 + T_"out" + 120 + delta_h, quad delta_h = -240 + 60 (h mod 7), quad H tilde "Unif"{0,dots,240}. $

Shorter deadlines make detours costly. At the longest deadline a detour can finish on time, so skipping a request is valuable. The offsets cycle three times in each layout.

== Depth observations and priors
An ideal top-face scanner records a binary hit where a ray falls within 14 mm of a slider center. In each rail cell, the archived scan at $-50$ ms uses 2 mm spacing. The current preview uses a coarser spacing and can hide complete cells. A sampled phase shifts the first ray from the left cell edge by an integer number of millimeters plus 0.25 mm. The dense phase retains the integer shift modulo two. A tile symbol is the full local pattern of old hits compatible with the current preview.

We sample each old offset uniformly on the 2 mm grid. The current offset is uniform over the same position and the valid immediate neighbors. Enumeration of these pairs gives the conditional law and the least and greatest current offsets for each symbol. We order symbols by those bounds. The nominal dense scan identifies the old grid position in every tested cell. Its conditional rank therefore provides a compact, lossless reference. The planner never sees the sampled current position.

The two main grids contain 19 to 36 positions per slider. For an unmasked site the current scan often removes most of them. For a masked site, the possible position after opening the old tile can still span two adjacent steps. The encoder therefore makes decisions about an interval of possible current positions. A single inferred point would understate the uncertainty closest to the rail.
#pagebreak()
== Clearance and tracking allowance
The 2 mm step over the previous 50 ms permits speeds up to 40 mm/s. From the preview onward the speed bound $w$ is 10, 20 or 40 mm/s. The motion check accounts for the time already spent on queries and the tool's approach. For each millisecond interval $[n,n+1]$ after launch, let $a_n$ be the smallest absolute longitudinal distance from the nominal tool center to the rail. Express $w$ in mm/ms. For an intended center separation $d$, define

$ M_y (d,w) = ceil(max_(n : a_n <= d) (sqrt(d^2-a_n^2)+w(n+1)))_(0.01 "mm"). $

The ceiling rounds upward to the next hundredth of a millimeter. At a site below $y$, let $b$ be the largest compatible current offset toward the crossing. At a site above $y$, take the negative of the smallest offset. A trajectory passes that site if

$ abs(y-y_i)-b > M_y (d,w)+w t_k quad "or" quad abs(y-y_i) - B > d. $

The first inequality covers every time in an interval by combining the closest longitudinal position with the largest allowed lateral displacement. The second uses the physical rail stop. Only the two adjacent sliders can constrain an interior crossing. At either exterior, only the end slider can constrain it. We use $d=30.5$ mm for the main experiment, allowing 2 mm beyond the two radii plus 0.5 mm for tracking. Section 8 reports the check that motivated the extra allowance.

== Paired fixture grids
#results(2,"Independent seeds and grid values. Both grids cross the same numbers of factor levels. Offsets, pitch and sparse spacing are in millimeters.",([Factor],[Grid A],[Grid B]),(
 ([Pitch],[70, 78, 86, 94, 102],[68, 76, 84, 92, 100]),
 ([Sparse spacing],[18, 30, 46, 58],[14, 26, 42, 54]),
 ([Shift],[−72, −36, 0, 36, 72],[−66, −33, 0, 33, 66]),
 ([Hidden sites],[0 to 5],[0 to 5]),
 ([Mask law],[Contiguous or random],[Contiguous or random]),
 ([Seed],[21073169],[5618491]),
))
Grid A reuses the previous arm fixtures.#cite(1) Grid B changes all nonzero spacing and shift levels, the pitches and the random stream. These are designed sensitivity grids. Each has 1,200 layouts and 21 histories per layout. Reusing the same history and service draw at three speeds yields 75,600 evaluations per library. Speed settings, motion libraries and policy variants reuse observations. We resample whole layouts within each of six mask widths, preserving 200 layouts per width. The 95% intervals use 20,000 paired percentile replicates. They describe sensitivity to the fixture mix within each grid.

For every preview, expected completion integrates over compatible histories and the service law. Observed completion uses the realized historical patterns and one common service draw per trial. We report both. The former isolates a policy difference under a known model. The latter measures how often one policy actually changes the outcome on a paired draw. Within-grid evaluations share history and geometry, so their raw counts overstate the number of independent layouts.
#pagebreak()
= Results
== Moving one bit earlier at equal reply cost
With a shared first answer and both requests required, the arm dispatches at 64 ms regardless of the first reply. Both designs have eight available reply strings. Each optimizes its first address, reply map, second address, terminal test and motion. Across both grids and all four libraries the higher-capacity first reply increases mean completion. Table 3 reports every library, including the cases where the difference is smallest.

#results(3,"Two requests and exactly three reply bits. Rates are percentages. Gains and paired 95% intervals are in percentage points. Observed gains use the sampled histories and service draws. Differences use unrounded values.",([Grid and paths],[1 + 2],[2 + 1],[Expected gain],[Observed gain]),(
 ([A   Centers],[54.91],[56.35],[1.44  (1.37, 1.50)],[1.50  (1.38, 1.62)]),
 ([A   ±8 mm],[61.67],[64.29],[2.62  (2.56, 2.68)],[2.57  (2.43, 2.71)]),
 ([A   Interior],[68.81],[70.93],[2.12  (2.06, 2.18)],[2.15  (2.00, 2.30)]),
 ([A   All paths],[69.93],[71.82],[1.89  (1.84, 1.94)],[1.90  (1.75, 2.04)]),
 ([B   Centers],[52.86],[54.70],[1.84  (1.76, 1.92)],[1.77  (1.64, 1.90)]),
 ([B   ±8 mm],[59.77],[62.37],[2.60  (2.55, 2.66)],[2.59  (2.45, 2.74)]),
 ([B   Interior],[66.35],[68.52],[2.16  (2.11, 2.22)],[2.28  (2.13, 2.42)]),
 ([B   All paths],[67.44],[69.35],[1.92  (1.87, 1.97)],[2.05  (1.91, 2.20)]),
))
#draw(4,"attribution","Left, the gain from moving one bit earlier. Right, the gain with fixed addresses plus the interaction with address choice. Green labels report the interaction. The near-zero fixed component on center paths is smaller than the line width.")

For ±8 mm in Grid A, $2+1$ finishes 48,335 of 75,600 evaluations on time. The reverse allocation finishes 46,393. Of the paired outcomes, 2,281 favor $2+1$ and 339 favor $1+2$. In Grid B the totals are 46,994 and 45,033, with 2,280 wins and 319 losses. The same order leads on mean conditional value and on sampled outcomes.

Against the two-bit baseline $1+1$, the extra first bit adds 2.99 and 2.96 points on these libraries. Spending it at the second site adds 0.38 and 0.36 points. Even an unrestricted final reply following one first bit reaches only 61.69% and 59.79% at this clock. The most useful refinement precedes the last observation.
#pagebreak()
== Address choice and motion choice
For shared replies, let $A_(a b)$ and $F_(a b)$ denote the expected scores of an adaptive and a fixed address strategy with $a$ first bits and $b$ final bits. Each policy optimizes both fields under its own constraint. We report the interaction in percentage points,

$ I = 100 ((A_21 - A_12) - (F_21 - F_12)). $

This difference of differences measures how much of the early-bit advantage disappears when both addresses must be chosen before reading. It includes any resulting change in the optimal first address. It is distinct from changing the second request in isolation while freezing an existing plan.

#results(4,"Attribution at two mandatory requests. The first two columns give completion rates for fixed addresses. The next two give the gain from enabling address adaptation at each split. The last column gives their difference in percentage points.",([Grid and paths],[Fixed 1 + 2],[Fixed 2 + 1],[Address 1 + 2],[Address 2 + 1],[Interaction]),(
 ([A   Centers],[52.34],[52.34],[2.58],[4.01],[1.44]),
 ([A   ±8 mm],[58.13],[60.34],[3.54],[3.94],[0.41]),
 ([A   Interior],[68.49],[69.79],[0.32],[1.14],[0.82]),
 ([A   All paths],[69.51],[70.72],[0.42],[1.10],[0.68]),
 ([B   Centers],[51.03],[51.04],[1.82],[3.66],[1.84]),
 ([B   ±8 mm],[56.65],[58.78],[3.12],[3.59],[0.47]),
 ([B   Interior],[65.99],[67.37],[0.36],[1.15],[0.79]),
 ([B   All paths],[67.00],[68.24],[0.44],[1.11],[0.68]),
),sz:9.55pt)
With one path per gap, moving the bit earlier changes fixed-pair completion by just 0.0014 and 0.0020 points. The stable condition in Proposition 1 holds on 53,761 previews in Grid A and 54,111 in Grid B, counting each speed. Three first messages followed by one bit match unrestricted optional access on every such preview. With a binary first message and a full final reply, 13,905 and 15,455 of these scores are strictly lower. Outside this condition the three-message policy trails full replies on 736 and 760 center-path evaluations.

Adding only 8 mm on either side of each center changes the role of the first reply. A fixed pair now retains 2.21 of 2.62 points in Grid A and 2.13 of 2.60 in Grid B. The interaction is 0.41 points (95% interval 0.35 to 0.46) and 0.47 (0.41 to 0.53). The first message often narrows the feasible crossing positions before a particular neighbor is tested, as in Proposition 2.

The broadest libraries reach the highest completion. They also expose cases where extra precision at the last site matters. Among 75,600 previews with all paths, $1+2$ has the higher conditional score in 3,256 and 3,342 cases. At ±8 mm those counts fall to 459 and 375. Letting the planner choose between the two fixed splits on each ±8 mm preview adds only 0.0044 and 0.0043 points over always using $2+1$.
#pagebreak()
== Stopping and stronger reply policies
Releasing the requirement to buy both replies allows the planner to trade information against time. Under this contract $2+1$ gains 2.49 and 2.46 points over $1+2$ at ±8 mm. It also buys slightly more records and sends more bits on average. The equal-cost experiment in Table 3 isolates the effect of allocation.

#results(5,"Optional queries on the ±8 mm library. P is expected completion in percent. R is the expected number of requests. Bits count the fields actually returned on the sampled trials. Full replies send an index in the conditional support.",([Policy],[P, A],[R, A],[Bits, A],[P, B],[R, B],[Bits, B]),(
 ([One bit each],[63.34],[0.986],[0.99],[61.66],[0.933],[0.93]),
 ([1 + 2],[63.65],[1.011],[1.40],[61.95],[0.960],[1.33]),
 ([1 + full],[63.67],[1.012],[2.57],[61.97],[0.960],[2.42]),
 ([Fixed pair, 2 + 1],[62.61],[0.916],[1.55],[61.22],[0.872],[1.48]),
 ([Equal rank, 2 + 1],[64.63],[1.064],[1.67],[62.85],[1.027],[1.62]),
 ([Balanced, 2 + 1],[64.61],[1.064],[1.67],[62.81],[1.030],[1.62]),
 ([Three first labels + 1 bit],[65.32],[1.018],[1.65],[63.60],[0.969],[1.58]),
 ([Adaptive 2 + 1],[66.14],[1.037],[1.68],[64.42],[0.986],[1.60]),
 ([Prefix, at most 3 bits],[66.23],[1.033],[1.83],[64.51],[0.984],[1.75]),
 ([2 + 2],[66.22],[1.044],[2.09],[64.49],[0.994],[1.99]),
 ([Full + 1],[67.13],[1.067],[3.60],[65.45],[1.023],[3.48]),
 ([Full + full],[67.20],[1.068],[5.27],[65.52],[1.024],[5.06]),
))
The equal-rank baseline splits ordered observations into four bins by symbol rank. Balanced bins minimize the sum of squared cell masses. Both still optimize the first address, stopping and the terminal rule. Task-specific grouping adds 1.51 and 1.56 points over equal ranks. Restricting the first encoder to three labels loses 0.83 and 0.82 points. A fourth label matters once several tracks share the same two endpoints.

One three-bit observation with the option to skip reaches 52.70% and 52.21%. A prefix code can spend three bits at the first site and stop or preserve capacity for the next site. It adds 0.087 and 0.097 points over fixed $2+1$ at ±8 mm and 0.636 and 0.626 with all paths. It can slightly exceed $2+2$ at ±8 mm because the latter permits only four first labels, including on branches that terminate early.

The ordered four-cell solver matches the exact mandatory $2+1$ value in all 604,800 evaluations. With optional stopping, it loses in three cases, all on Grid A at ±8 mm. The largest change is 0.0692 points on one preview (Figure 3). In this model, the practical value of the general algorithm is to quantify what the simpler implementation gives up.
#pagebreak()
== The price of feedback
On the center paths a single address usually determines which test to run. With several crossings, two instructions can reach the same reader but specify different tests. We first remove access to the first answer while keeping both queries mandatory. The planner reoptimizes the entire code in Section 5.6. It can still use the first answer to select the second address. Section 7.5 charges explicitly for this decision.

#results(6,"Independent readers, two requests and three reply bits. Fixed pairs attain the same value in either order of bit widths. The gain compares 2 + 1 with 1 + 2 at adaptive addresses in percentage points, with paired 95% intervals.",([Grid and paths],[Fixed, either split],[1 + 2],[2 + 1],[Expected gain]),(
 ([A   Centers],[52.34],[54.91],[56.35],[1.43 (1.37, 1.50)]),
 ([A   ±8 mm],[58.12],[61.66],[62.70],[1.04 (1.00, 1.07)]),
 ([A   Interior],[68.47],[68.79],[70.17],[1.38 (1.33, 1.43)]),
 ([A   All paths],[69.48],[69.91],[71.12],[1.22 (1.17, 1.26)]),
 ([B   Centers],[51.03],[52.86],[54.69],[1.84 (1.76, 1.91)]),
 ([B   ±8 mm],[56.64],[59.77],[60.82],[1.05 (1.02, 1.08)]),
 ([B   Interior],[65.97],[66.34],[67.69],[1.35 (1.30, 1.40)]),
 ([B   All paths],[66.97],[67.42],[68.60],[1.19 (1.14, 1.23)]),
))

For ±8 mm the observed gains are 1.00 points (1,312 wins, 554 losses) and 1.02 (1,218 wins, 445 losses). Restoring the first answer to the second reader adds 1.59 and 1.56 points for $2+1$ but less than 0.005 points for $1+2$. With two first labels, sending them to distinct readers already identifies the branch. Four labels often need distinct tests at one reader.

*Keeping the original first decision.* Take the shared $2+1$ policy and fix its first encoder and second addresses. Each second reader now chooses a common ordered partition. A single binary test per reader gives 62.28% and 60.37%. Reoptimizing the entire independent policy adds 0.42 and 0.45 points. Freezing the first decision overstates the penalty for removing feedback.

With four charged bits we can send one control bit to choose between two binary tests, or give the reader a two-bit reply and send it no control bit. Here the destination address is still implicit. We keep the original first decision in both cases. The two-bit final reply reaches 64.31% and 62.39%, ahead of the control bit by 0.17 points in each grid. Against the shared $2+1$ policy the observed differences are 0.015 and 0.001 points, with both intervals spanning zero.

*Exact motion preservation.* The largest common refinement over reachable readers needs at most four labels in 73,610 and 73,398 of the 75,600 previews per grid. The remaining 1,990 and 2,202 require five. If retaining a binary last reply, sending just enough feedback to reproduce the original decoder averages 0.52 and 0.51 bits per trial, with widths known from the preview and requested address.
#pagebreak()
== Paying for the instruction
We now charge for every choice of address or test after the first observation. Both schedules use three bits. The controller compares their expected completion probabilities before either request and selects the faster fixed schedule on ties. We first hold the launch time at 64 ms, then allow fixed requests to overlap.

At a common clock, the choice raises completion from 58.12% to 61.61% in Grid A and from 56.64% to 59.72% in Grid B at ±8 mm. The gains are 3.49 points (3.31 to 3.67) and 3.08 (2.91 to 3.25). Always spending the bit on routing reaches 61.29% and 59.41%. Averaging over the same histories, the conditional schedule wins 3,285 sampled trials and loses 505 against the fixed schedule in Grid A. In Grid B it wins 2,801 and loses 447.

*Where the gain comes from.* The paired-endpoint hypotheses of Proposition 5 hold on 322,810 of the 604,800 evaluations. The geometric rule matches both optima throughout this subset. Its formulas also agree with exhaustive search on 600 random nested menus. In each grid it identifies the following structure at ±8 mm.

#results(7,"Coverage of the pivot by two opposing tests. The right column gives the contribution to the overall expected gain over 75,600 evaluations per grid. The comparison uses a common dispatch time.",([Grid and condition],[Evaluations],[Routing better],[Contribution (pp)]),(
 ([A   Cover exists],[16,734],[16,192],[3.025]),
 ([A   No cover],[31,832],[0],[0.000]),
 ([A   Other action sets],[27,034],[6,203],[0.464]),
 ([B   Cover exists],[14,226],[13,955],[2.669]),
 ([B   No cover],[34,584],[0],[0.000]),
 ([B   Other action sets],[26,790],[5,447],[0.409]),
))
Two complementary motions account for about 87% of the improvement. Coverage is necessary within the paired class. It can still be cheaper to resolve one gap more finely. In the broadest library, many improving motions need only one site. Only 99 and 578 previews satisfy the paired condition and admit a cover. Overall gains shrink to 0.17 and 0.18 points despite higher completion.

*How complex must the first test be?* An optimized threshold matches the best binary first partition on every transfer evaluation. A counterexample outside the paired class shows why this equality depends on the menu. Let $X$ take $0,1,2$ with probabilities $0.1,0.2,0.7$. Independent binary observations $Y,Z$ pass with probabilities $0.5,0.95$. A motion paying one requires $X<=1$ and $Y=1$. Two other motions pay $0.5$ for $X>=1$ and $0.65$ for $Z=1$. The fallback pays zero. Test $Y$ when $X=1$ and $Z$ otherwise. This earns $0.2(0.75)+0.8(0.6175)=0.644$. Exhaustive enumeration gives $0.640$ for both the best threshold and the best fixed code.
#pagebreak()
== How much is a head start worth?
The fixed pair can request both observations at once, dispatching at 52 ms. The serial policy must wait until 64 ms. At either clock we recompute clearance and service probabilities before choosing a code. A test-only instruction to the same address is still dominated by the earlier fixed pair.

#draw(5,"feedback","Parallel readers spend all three bits on measurements. The serial branch spends one on an instruction that selects a reader and its test. The preview chooses the schedule. The plot compares this choice with always using the optimal parallel pair. Both alternatives may change with every preview.")

#results(8,"Two requests and three bits at ±8 mm. Means are expected on-time completion in percent. The last columns compare the choice with the best fixed pair in percentage points, with paired 95% intervals.",([Fixed dispatch],[Fixed],[Serial],[Choice],[Expected gain],[Observed gain]),(
 ([A   64 ms],[58.12],[61.29],[61.61],[3.49 (3.31, 3.67)],[3.68 (3.43, 3.92)]),
 ([A   58 ms],[59.23],[61.29],[62.43],[3.20 (3.03, 3.37)],[3.37 (3.13, 3.61)]),
 ([A   52 ms],[60.29],[61.29],[63.25],[2.97 (2.80, 3.13)],[3.11 (2.87, 3.35)]),
 ([B   64 ms],[56.64],[59.41],[59.72],[3.08 (2.91, 3.25)],[3.11 (2.88, 3.34)]),
 ([B   58 ms],[57.82],[59.41],[60.64],[2.82 (2.66, 2.98)],[2.86 (2.63, 3.08)]),
 ([B   52 ms],[58.95],[59.41],[61.55],[2.60 (2.45, 2.76)],[2.68 (2.45, 2.90)]),
),sz:9.7pt)

With full overlap the preview selects the serial code on 17,043 and 14,977 of 75,600 trials. It yields 47,520 and 46,406 sampled completions against 45,168 and 44,382 for parallel reads. Wins and losses are 2,956 to 604 and 2,565 to 541. Relative to always routing, choosing from the preview adds 1.96 and 2.15 points in expectation. The ability to decline a serial query matters more than refining the best binary cut.

A simpler rule balances the first two cell probabilities as closely as an ordered cut allows. It still optimizes the pivot, both follow-up tests and the choice of schedule. It reaches 62.98% and 61.33%, leaving 0.27 and 0.23 points for optimizing the cut. Restricting routing to the paired-endpoint class retains 2.63 and 2.31 points of the full gain. Adding immediate dispatch or one three-bit reply to both action sets leaves the advantage at 2.96 and 2.60 points.
#pagebreak()
== Can a later binary query beat earlier full observations?
Give the fixed schedule two complete observations in parallel at 52 ms or immediate dispatch at 40 ms. The serial option still uses just one bit in each direction and a final bit at 64 ms. It must beat every one of these eleven alternatives to be selected. We first test nominal probabilities and then apply the contamination check in Proposition 6.

At ±8 mm, adding the serial option raises expected completion from 63.62% to 65.25% in Grid A and from 62.30% to 63.69% in Grid B. It changes the decision on 13,303 and 11,816 previews. On those previews alone the predicted advantages are 9.26 and 8.89 points. Across all trials the observed gains are 1.74 points (2,079 wins and 760 losses) and 1.42 (1,823 wins and 753 losses). With all paths, the expected gains are below 0.01 points and the observed differences straddle zero.

#results(9,"Sensitivity at ±8 mm. Route only when the serial tree beats every fixed alternative throughout the contamination set. The floor averages these positive margins over all 75,600 previews, assigning zero elsewhere. Nominal and sampled gains use the original law. All differences are in percentage points.",([Grid and ε],[Routed],[Floor],[Nominal],[Sampled (95% interval)]),(
 ([A   0%],[13,303],[1.629],[1.629],[1.74 (1.55, 1.94)]),
 ([A   1%],[12,690],[1.483],[1.626],[1.72 (1.52, 1.92)]),
 ([A   5%],[9,890],[0.970],[1.540],[1.56 (1.38, 1.75)]),
 ([A   10%],[7,238],[0.455],[1.311],[1.30 (1.14, 1.46)]),
 ([A   20%],[682],[0.055],[0.122],[0.12 (0.08, 0.16)]),
 ([B   0%],[11,816],[1.390],[1.390],[1.42 (1.24, 1.60)]),
 ([B   1%],[10,887],[1.262],[1.385],[1.39 (1.22, 1.57)]),
 ([B   5%],[8,667],[0.808],[1.313],[1.31 (1.16, 1.48)]),
 ([B   10%],[6,100],[0.368],[1.100],[1.15 (1.00, 1.29)]),
 ([B   20%],[532],[0.039],[0.100],[0.12 (0.09, 0.16)]),
),sz:9.9pt)
The bound credits only the decision to replace a fixed plan. On the other previews both policies use the same alternative. The guarantee keeps the distribution of previews fixed. At 5% contamination, redesigning the serial code by Proposition 7 raises the floors by just 0.00138 and 0.00125 points. It adds four qualifying previews in Grid A and zero in Grid B. At 10% the corresponding counts are eighteen and three. For this transfer it is enough to test the nominal tree.

Full observations remain valuable. If both schedules can use lossless replies, the same comparison with skipping reaches 67.34% and 65.69%, adding another 2.09 and 2.00 points over the mixed interface. The three-bit result identifies an opportunity to choose a different address before paying for high resolution.
#pagebreak()
== Why the gain falls when the arm can move farther
A wider path library can help both schedules while reducing the value of waiting. To locate this change, we sampled 480 new layouts, 80 at each mask width (sample C, seed 27813491). The pitch is an even integer from 66 to 102 mm. Ray spacing and shift are integer draws from 14 to 58 mm and −72 to 72 mm. We exclude the layout tuples of Grids A and B. The same 21 histories and three speeds per layout give 30,240 evaluations at each width. Only the allowed offsets from each gap center change. Both detours stay fixed. We use the 95th percentile of the maximum absolute deviation over widths in 20,000 stratified layout resamples for each simultaneous band.

#draw(6,"width","Expected gain in percentage points. A. Bars give simultaneous 95% bands over the original 15 widths for each comparison. Follow-up measurements at 13, 14 and 15 mm have dots only. The plot stops at 16 mm. At each of the six larger widths, the three-bit gain lies between 0.104 and 0.106 points. B. Holding observations fixed and changing the rail inset moves the drop in gain. Rows share a vertical scale, with a baseline of zero.")

In the original sweep, routing gains 2.67 to 2.72 points at widths of 6, 8, 10 and 12 mm. At 8 mm, the expected gain is 2.71 points (simultaneous band 2.45 to 2.96), with 1,080 sampled wins and 223 losses. Over full parallel observations or immediate dispatch the gain is 1.46 points. After observing the drop between 12 and 16 mm, we tested the three intermediate widths. From 14 to 15 mm the fixed pair improves from 61.15% to 68.12%, while the choice improves from 63.74% to 68.23%. The difference falls from 2.59 to 0.10 points.

*Geometric prediction.* Let $s$ denote the rail inset, so the maximum excursion from a nominal center is $P/2-s$. At an offset of $r$ mm toward one slider, the other slider stays at least $s+r$ mm away laterally. The first integer offset that clears it by the stop alone is $floor(d-s)+1$. With $d=30.5$ mm and $s=16$ mm, the transition occurs at 15 mm. A crossing at that offset can now depend on only one observation. The other endpoint can still block the crossing.

*Matched test.* On the same layouts we regenerated the history within the tightest rail, using a central optical cell of width $P-8$ mm. We then varied only the post-preview rail limit. For insets of 16, 18 and 20 mm the largest drop occurs at the predicted 15, 13 and 11 mm. The drops are 2.18, 2.35 and 2.46 points. These are changes in the value of the schedule under the stated clearance rule. Their locations depend on the rail geometry and the chosen reserve.
#pagebreak()
== When a third reader removes the advantage
The two-read cap rules out a simple alternative. Send the pivot and both possible follow-ups together, with one bit per reader. For the serial schedule in Figure 1, this means querying tiles 1, 2 and 3. The recipient can replay the serial decoder 12 ms earlier. It can also change the path after seeing the unused bit.

#results(10,"Relaxing the read cap at ±8 mm with three bits. The first row is the choice in Table 8. Subsequent rows report expected completion in percent and the change from the previous row in points. Rows two through five change only cases originally routed.",([Permitted change],[Grid A],[Change],[Grid B],[Change]),(
 ([Two reads, choice of schedule],[63.254],[–],[61.553],[–]),
 ([Launch the same motion at 52 ms],[63.528],[+0.274],[61.801],[+0.248]),
 ([Rethink the motion using two answers],[63.530],[+0.002],[61.803],[+0.002]),
 ([Use both neighbor answers],[63.625],[+0.095],[61.900],[+0.096]),
 ([Optimize all three binary tests],[63.703],[+0.077],[61.988],[+0.088]),
 ([Allow a triple on every preview],[64.018],[+0.315],[62.299],[+0.311]),
))
The ability to select a triple even when the original policy favored the parallel pair accounts for 0.32 and 0.31 points. This exceeds the gain from earlier dispatch alone. Relative to the two-read choice, the best parallel pair or triple adds 0.76 points (0.73 to 0.79) and 0.75 points (0.72 to 0.78). The sampled gains are 0.80 and 0.75 points. This decomposition depends on the order in Table 10.

*When both neighbors matter.* At a common 52 ms dispatch, 322,250 of 604,800 evaluations across both grids and four libraries satisfy Proposition 5. Of these, 3,140 admit a pivot overlap above one half. A triple strictly exceeds the best serial tree in just one. A third reader usually buys an earlier start or another choice of protocol, with little further gain from joint evidence on the same gap pair.

In that case (Grid B, layout 198, trial 0, centers, 10 mm/s) a 1,724 ms deadline permits either of two shortcuts. The crossing at 17 mm requires offsets in $[-14,10]$ mm at tile 2 and at least $-10$ mm at tile 3. The crossing at $-83$ mm requires $[-8,16]$ mm at tile 2 and at most 8 mm at tile 1. Both pivot sets have probability $6/7$, with overlap $5/7$. The two neighbor pass probabilities are $0.474$ and $0.397$. A triple targets the overlap and accepts either neighbor. Its completion probability is 0.488, versus 0.463 for serial and 0.406 for a fixed pair.

We checked Proposition 8 on 3,000 random instances by searching 3,029,312 partition triples. We also compared the general three-reader optimizer with 530,461 exhaustive combinations in 1,000 separate small instances. The optimum values agreed throughout.
#pagebreak()
== Read budgets for a single preview and for a workload
If three readers are available but reads consume a shared resource, the comparison changes. Consider a public choice among immediate dispatch, a single three-bit observation, a parallel pair, a parallel triple and the serial tree. Each option fixes the number of reads before observing any reply. Let $z,a,f,t,r$ be their conditional rewards. The single option includes skipping when the observation is worthless. Reads take 12 ms per round. Each queried schedule uses three logical bits.

*Two reads on average for this preview.* A parallel policy can mix a triple with a less expensive option. For example, it can request one record half the time and three the other half. The optimum under this conditional mean cap is

$ K(q) = max{z,a,f,(a+t)/2,(z+2t)/3}. $

The best policy with serial access has value $max(K(q),r)$. To see this, take the upper boundary of the convex hull of the cost and reward pairs. A vertex of the feasible mixture set uses one option, or it interpolates between costs on either side of two. Only zero and three, or one and three, can straddle this cap. A serial plan already costs two. Randomizing between it and a cheaper plan gives at most the better reward.

Equivalently, the serial tree is uniquely preferable at some positive price $lambda$ per read exactly when

$ r > f quad "and" quad max(0,t-r) < lambda < min(r-a,(r-z)/2) $

has a solution. Subtract the priced rewards of the four parallel choices from $r-2lambda$ to obtain these inequalities. The interval is nonempty with $r>f$ exactly when $r>K(q)$. It identifies transfers on which a third result is worth less than the second conditional read.

At ±8 mm, routing beats the mixture on 15,633 of 75,600 previews in Grid A and 13,704 in Grid B. Allowing it improves the parallel envelope from 61.93% to 64.10% and from 60.61% to 62.47%. The gains are 2.17 points (2.05 to 2.29) and 1.86 points (1.75 to 1.97). With all paths they fall to 0.074 and 0.080 points.

*Pooling across previews.* Now assign the same weight to every evaluation within a grid. A common mean cap lets the planner spend more on promising transfers and skip others. At each preview form the upper concave envelope of reward against reads. Purchase positive segments across the grid in descending order of slope, mixing at the last segment as needed. This respects the within-preview ordering. The marginal price gives a matching upper bound by summing the best priced reward on each preview and adding back the price of the budget.

At one read per transfer, adding the serial option increases expected completion from 63.25% to 63.85% in Grid A and from 62.01% to 62.40% in Grid B. At two reads both gains vanish. The parallel planner needs only 1.56 and 1.49 reads on average to attain its unconstrained value. This calculation uses the workload distribution in advance. A finite queue with an integer allowance raises a different question.
#pagebreak()
== Online decisions with a finite read allowance
We treat each transfer as a multiple-choice stochastic knapsack decision.#cite(28,29) Let $V_k(q)$ be the best available value at read count $k$. Feedback changes only $V_2$ from $f$ to $max(f,r)$. Under independent draws from the empirical law of Grid A, the continuation value for $h$ transfers and $b$ remaining reads satisfies

$ J_0(b)=0, quad J_h(b)=bb(E)_(q tilde A) max_(0<=k<=min(b,L)) (V_k(q)+J_(h-1)(b-k)). $

Here $L$ is two or three. We fit a separate table for each action set. The online decision maximizes the expression inside the expectation with the current preview. It sees neither future previews nor realized outcomes. A comparison planner knows the entire sequence of previews and solves the corresponding deterministic allocation exactly.

Grid B yields 200 shuffled batches of 126 transfers. Each contains one layout per mask width and all 21 histories per layout, with seven randomly assigned to each speed. No history appears twice. The tables stay fixed. We resample the 200 batches as paired units 20,000 times. The test measures transfer to a structured workload with an exact integer cap.

#draw(7,"stream","Grid B, ±8 mm. A. Expected gain from adding the serial option at the indicated maximum number of sites per transfer. Whiskers give paired 95% intervals. B. Choices over 25,200 transfers when each batch can spend 126 reads and up to three sites are available.")

At 126 reads and three sites the online choice raises expected completion from 61.47% to 62.03%, a gain of 0.557 points (0.511 to 0.604). It completes 15,629 transfers against 15,493, with 257 wins and 121 losses, a sampled gain of 0.540 points (0.377 to 0.710). Mean usage is 0.967 versus 0.964 reads. Even against the parallel planner with future previews, the expected gain is 0.251 points (0.202 to 0.300).

A balanced first cut with its own continuation table recovers 0.460 points. Exact cuts add 0.097 points (0.082 to 0.114) and 27 sampled completions (98 wins, 71 losses). At 189 reads the observed advantage over parallel access disappears, with 34 wins and 34 losses. With all paths at 126 reads the gain is 0.032 points in expectation and six completions on the sample. The value of feedback depends jointly on the crossing geometry and the scarcity of reads.
#pagebreak()
== Full records and the option to return a read
A site needs at most six bits to report a complete rank. On a byte-aligned channel, both a binary answer and a full rank can therefore occupy a single reply byte. We relax the bit limit and charge one request and one reply field per site. All methods can read _any subset_ of the five sites concurrently at 52 ms, or dispatch immediately at 40 ms. A serial plan can buy one full record, dispatch at 52 ms or request a second full record and dispatch at 64 ms. It pays only for records received. We compare a policy that sets both addresses in advance with one that can revise the second address. Both can stop after the first answer.

*The decision after one read.* Fix a first site $i$. Let $s_i(x)$ be the best reward for dispatch after seeing $X_i=x$, and $w_(i j)(x)$ the mean reward for asking $j$ next. Both use the shortest admissible motion given the available replies. If at least two credits remain before starting, the opportunity cost of a second read is

$ lambda = J_(h-1)(b-1) - J_(h-1)(b-2). $

After the first read, ask again when $w_(i j)(x)-s_i(x)>lambda$. A fixed pair uses the same $j$ for every $x$. A contingent pair takes the best $j$ for that answer. For the first site $i$, the gain from this freedom before choosing among other schedules is

$ bb(E)_x max_j [w_(i j)(x)-s_i(x)-lambda]_(+) - max_j bb(E)_x [w_(i j)(x)-s_i(x)-lambda]_(+). $

The brackets denote the positive part. Each side includes the option to return the read. Equality holds precisely when some second address attains the largest positive part at every supported first answer. The gap for this first site can be large even if a parallel schedule makes it irrelevant.

*Choosing the first read.* Each stopping rule has a mean completion probability $p$ and a probability $e$ of taking two reads. Its contribution to the queue is $p+J_(h-1)(b-1)-e lambda$. Sort positive improvements in decreasing order. Adding all equal improvements together gives every candidate stop set needed for any nonnegative price. For a fixed pair do this for each ordered pair. For contingent queries do it once per first site after maximizing over second sites for each symbol. Discard points below the upper concave envelope, including the parallel one- and two-site options. Compare the remaining candidates with all 31 nonempty parallel subsets and immediate dispatch. With only one credit left, a single parallel read covers every feasible serial choice.

For training, average the resulting maximum over Grid A in (19). For evaluation, hold the table fixed. The next state uses the actual number of reads. We compute conditional means by a separate backward pass on the test sequence. For a selected serial plan it weights the two future values by $1-e$ and $e$. The controller sees only the current preview and budget. This calculation integrates over future spending as well as the current outcome.
#pagebreak()
== Identifying the contribution of the second address
Changing only the final address of an existing fixed plan answers a narrow question. If the plan rarely buys a second read, the intervention has few chances to help. The reverse experiment faces a different issue. Forcing a policy designed for contingent reads to keep its original first request can leave it with an especially poor fixed partner. We measure both effects and construct an intermediate comparison that gives the fixed policy a new first site.

*Proposition 9.* At a given preview and credit state, let $U_F(e)$ be the upper concave envelope of the fixed-address rewards at probability $e$ of using two reads. Include the best single parallel site at zero and the best parallel pair at one. For any serial plan with data $(e,p)$, the best fixed substitute preserving the distribution of its read count earns exactly $U_F(e)$. For a queue of independent transfers conditional on the public previews, replacing each selected serial plan by its substitute preserves the distribution of remaining credits after every transfer.

*Proof.* A deterministic fixed protocol has one pivot, one partner and a set of first symbols on which to continue. At a prescribed probability of continuing, a randomized rule earns most by taking the symbols with largest improvement first, randomizing at the last tie if necessary. An exchange of equal mass from a smaller to a larger improvement proves the ordering. Ordering negative improvements adds nothing to the upper envelope. The parallel pair can act earlier on every outcome of a serial plan. Its point at $e=1$ therefore dominates the downward part of each fixed pair's curve at matched spending by interpolation.

The set of attainable mean pairs under public randomization is the convex hull over these protocols. The upper boundary at $e$ uses at most two vertices. Both schedules spend either one or two reads, so matching $e$ matches the whole conditional distribution. Keep any other selected option unchanged. Given the same current state the two policies then have identical credit transitions. Induction proves the queue claim. $square$

*Reading the comparison.* Suppose $R$ and $F$ are optimal contingent and fixed policies for a common workload law. Let $F^+$ replace the partner after every second purchase of $F$ by the best partner for that first answer. Let $R^-$ fix the best single partner of $R$ while preserving its first site and every stop decision. Let $M$ use the envelope substitute for $R$. Writing $V$ for expected completions gives

$ 0 <= V(F^+)-V(F) <= V(R)-V(F) <= V(R)-V(M) <= V(R)-V(R^-). $

The first two comparisons follow by feasibility. The substitute is feasible for the fixed policy and can reproduce the frozen rule, proving the last two. The inequalities require optimality under the same law. We test the ordering separately after transferring policies from Grid A. The interventions preserve which transfers receive parallel access. They isolate the contribution of the second address at different levels of replanning.
#pagebreak()
== Can the planner recover the benefit by changing when it reads?
We first ran the full-record comparison on the same 200 batches of Grid B. For replication we fixed the ±8 mm library, 126 credits and the comparison with a fixed partner and optional stopping. We generated 1,200 new layouts (sample D, seed 410783109) using the ranges of sample C and excluded every tuple from A, B and C. Each batch again contains six layouts, one per mask width. We drew a speed independently for each history and shuffled the groups and transfers with seed 410783111. We retained all Grid A tables. Each test set has 25,200 transfers.

#results(11,"Full ranks with 126 reads per 126 transfers. Both serial policies also have all parallel subsets available. Expected completion integrates over future budgets. Counts and reads refer to paired replay. The last row of each set grants the fixed policy all future public previews.",([Policy],[Expected (%)],[On time],[Reads],[Serial starts],[Early stops]),(
 ([B   Parallel only],[64.41],[16,191],[24,711],[0],[0]),
 ([B   Fixed partner],[65.17],[16,378],[24,651],[5,503],[3,492]),
 ([B   Contingent partner],[65.92],[16,588],[24,675],[8,928],[3,514]),
 ([B   Fixed, future previews],[65.51],[16,447],[25,199],[5,374],[3,432]),
 ([D   Parallel only],[64.66],[16,329],[24,814],[0],[0]),
 ([D   Fixed partner],[65.51],[16,544],[24,756],[5,902],[3,702]),
 ([D   Contingent partner],[66.36],[16,778],[24,761],[9,285],[3,571]),
 ([D   Fixed, future previews],[65.88],[16,632],[25,200],[5,810],[3,665]),
),sz:9.7pt)

*Main comparison.* Allowing the second address to depend on the first answer gains 0.749 points (0.704 to 0.796) in Grid B and 0.849 (0.791 to 0.908) in D. On the sampled histories, 407 wins and 197 losses add 210 completions in B, or 0.83 points (0.65 to 1.02). In D, 423 wins and 189 losses add 234, or 0.93 points (0.75 to 1.12). All intervals use 20,000 paired batch resamples. Against a fixed planner with advance access to every public preview, the online gains are 0.407 and 0.478 points in expectation. Only the public previews of later transfers are revealed.

The change concerns which transfers receive two reads. In B the fixed policy requests at least three simultaneous records 4,541 times. The contingent policy does so 2,304 times. It starts 3,425 more serial attempts and stops after the first read only 22 more times. In D the corresponding changes are 2,246 fewer large requests, 3,383 more serial attempts and 131 fewer early stops. Routing lets the planner spend two reads on tasks for which a fixed pair would often need a third.

*Solver checks.* Direct enumeration of 48,886 symbol tuples on 500 random menus matched the selected values for 16,000 subsets, including the empty set, and 11,000 priced serial comparisons. A second recursion checked 3,024 training, future-preview and fixed-policy values on small queues.
#pagebreak()
== Why changing the last address alone recovers so little
In Grid B, changing the partner of the fixed policy after its first answer changes 69 purchases and adds 15 sampled completions. Under the contingent policy, freezing the best partner in advance changes 1,737 purchases and costs 573 completions. For D, the corresponding counts are 89 changes for eight additional completions and 1,854 changes for 621 lost completions. The former policy has already committed to large parallel reads in many of the cases where a variable partner would help.

#draw(8,"queues","Full ranks on the two test sets. A. At ±8 mm, the four rows show the effects in (22), from the most restricted intervention on a fixed policy to the reverse intervention on a contingent policy. Whiskers show paired 95% intervals. B. Both policies can change their first request and stopping rule. The vertical scale reports percentage points for both panels.")

*Matched spending.* Refitting the first site, partner and stopping rule at the contingent policy's probability of a second purchase recovers 0.242 points in B and 0.238 in D over simply freezing the partner. The contingent advantage under this restriction is 2.008 points (1.898 to 2.118) and 2.158 (2.033 to 2.280). Giving the fixed planner freedom to move reads between transfers recovers a further 1.258 and 1.309 points. This leaves the smaller deployment comparison in Table 11.

*Effect of scarcity.* Reducing the batch allowance to 63 increases the expected gain over the refitted fixed planner to 1.21 and 1.23 points. Raising it to 252 reduces the gain to 0.052 and 0.087. At that allowance the fixed planner with future previews leads the online contingent plan by 0.082 and 0.086 points. With all paths and 126 credits the online comparison yields 0.349 and 0.380 points, or 76 and 91 additional sampled completions.

The full-record experiment and Figure 7 use different interfaces. A full first rank can identify the best partner and also decide whether to return a read. In the three-bit test the schedule commits to its read count in advance. The two gains describe separate policies. The full-record experiment shows how a robot can use the same idea on a byte-aligned service when the scarce resource is the number of records read.
#pagebreak()
== What an optimal reading order can recover
An archive could also let the robot choose _how many_ additional records to retrieve after seeing the first one. For each preview and remaining allowance, let it choose the pivot and any ordering of the other four sites. After observing the pivot it selects a prefix of length zero through four. The entire prefix arrives in a single round. This gives the planner an adaptive read count and one fixed ordering. The price, clock and access to parallel subsets stay unchanged.

This comparison changes the conclusion of Table 11. With future previews available to both planners and 126 credits, the best single ordering beats the policy limited to one additional variable address by 0.099 points in B and 0.075 in D. When we allow both sides to request up to four additional records in parallel, choosing any subset beats a single ordering by 0.527 points in B and 0.583 in D. The remaining question is which sets the controller must be able to name.

#draw(9,"commands","A. Sample E, batch 20, trial 55 (zero-based), 68 credits left. Shading marks the action after rank 10 at tile 2. Length 2 requests tiles 1 and 3. Command 01 requests only tile 3. Both dispatch at 64 ms, cross at −10 mm and meet the deadline. B. Paired replay at ±8 mm and 126 reads per batch. Whiskers give 95% intervals. E uses new layouts and millisecond deadline offsets.")

*When is one order enough?* Fix the public state, pivot and continuation values. For each possible first rank, collect every follow-up subset attaining the highest conditional value. A single ordering is optimal exactly when one can choose a maximizing set for each rank so that all chosen sets are nested by inclusion. Indeed, prefixes are nested. Conversely, listing the new sites at each increase in a nested family realizes all its sets as prefixes.

*Proposition 10.* The minimum number of public orderings required for the unrestricted value equals the smallest width over these choices of maximizing sets. Width is the largest number of pairwise incomparable sets.

*Proof.* All ranks have positive mass, so a policy attaining the unrestricted mean must achieve the maximum at every rank. Each order covers a chain. Dilworth's theorem gives a chain cover of size equal to the width.#cite(30) Extending each chain to a permutation as above proves attainability. Minimizing over ties proves the claim. $square$

If the controller may skip arbitrary entries after seeing the rank, one list can realize every subset. The restriction of interest is the set of requests the command can express.
#pagebreak()
== Two bits to select a follow-up set
A two-bit field can name four subsets. At each preview and budget it can agree on those subsets before the pivot opens. A message then selects the action for the observed rank. A stop consumes one codeword if offered. The command travels to a dispatcher that issues all requests in that set together. Every returned rank still costs one read. A first reply arrives at 52 ms. The robot dispatches then if it stops and at 64 ms otherwise.

For pivot $i$, rank $x$ and follow-up set $S$ excluding $i$, let $g_i(x,S)$ be the conditional on-time probability using the fastest certified motion. In particular $g_i(x,emptyset)=s_i(x)$. With $h$ transfers including this one and $b>=1$ credits left, set

$ a_x(S)=g_i(x,S) + J_(h-1)(b-1-abs(S)), quad abs(S) <= b-1. $

The best public menu $cal(M)$ of at most $K$ commands for this pivot has value

$ max_(1<=abs(cal(M))<=K) sum_x p_i(x) max_(S in cal(M)) a_x(S). $

We maximize over pivots and compare with dispatch and all feasible parallel subsets. The queue uses its realized balance after each transfer. Preselecting a few actions for later choice is familiar from finite adaptability and decision-dependent observation.#cite(31,32) The objective is a weighted facility location function.#cite(33) Here each entry includes a motion check, a dispatch delay and the value of the unused reads.

*Computing the entries.* For a fixed read set, discard paths that require more information. Sort the remaining paths by decreasing reward $u_1 >= dots >= u_m$ with a universally feasible fallback last. Let $F_j(x)$ be the conditional probability that none of the first $j$ paths is certified. Then

$ g_i(x,S) = u_1 - sum_(j=1)^(m-1) (u_j - u_(j+1)) F_j(x). $

The sum subtracts each drop in reward exactly when every earlier path fails. Each path depends on at most two neighbors. At a reward threshold, the restrictions that retain failure on each edge leave an interval of ranks at one endpoint given the other. A forward and a backward sum along the five sites give the failure probabilities on either side conditional on $x$. Their product gives $F_j(x)$ by independence. This supplies all pivots for each read set. Unread symbols retain the universal clearance check throughout.

*Search and accounting.* We discard pointwise dominated actions and search the remaining subsets of at most 16 commands. An unrestricted solution using at most $K$ distinct actions also solves the restricted problem. The dispatcher must share the preview, balance, continuation table and tie rule, or receive the menu separately. Two bits count the index alone. Sending a fresh menu also costs up to four four-bit masks in a direct representation with a known pivot and four entries.
#pagebreak()
== Testing the command set on new deadlines
We used B and D to compare orders and menu sizes. For an additional test we fixed four commands, the ±8 mm library, a budget of 126 and two comparators. The primary comparator optimizes the pivot and all 24 orders. A second uses the same two bits to name stop, the left neighbor, the right neighbor or both. It also optimizes the pivot. Boundary sites and low balances remove unavailable actions. All policies can choose immediate dispatch or any feasible parallel subset instead. All use the same Grid A continuation table fitted with one contingent partner and optional stopping. This isolates the current decision rule. No policy sees future previews.

Sample E uses 1,200 new layout tuples disjoint from A through D, with the same factor ranges as D. We drew each deadline offset independently and uniformly from the 361 integers between −240 and 120 ms. We retained 21 histories per layout, drew one speed per history and shuffled 200 batches of 126 transfers. The layout and ordering seeds are 39050819 and 94044061. All methods face the same histories and service times.

#results(12,"Sample E, 25,200 transfers. The bit count names one of the available follow-ups in a fixed-width field. A parallel schedule requires no such field. The last two columns are sampled counts.",([Follow-up options],[Bits],[Expected (%)],[On time],[Reads]),(
 ([One best order, five lengths],[3],[64.027],[16,180],[24,935]),
 ([Adjacent sites only],[2],[64.335],[16,249],[24,898]),
 ([Two selected sets],[1],[64.534],[16,339],[24,888]),
 ([Three selected sets],[2],[64.802],[16,386],[24,869]),
 ([Four selected sets],[2],[64.808],[16,387],[24,866]),
 ([Two optimized orders],[3],[64.807],[16,381],[24,867]),
 ([Any of 16 sets],[4],[64.808],[16,385],[24,867]),
))

The four-command policy beats one order by 0.781 points in expectation (0.726 to 0.837). In replay it wins 324 transfers and loses 117, adding 207 completions or 0.82 points (0.66 to 0.99) with 69 fewer reads. Against the adjacent rule it gains 0.473 points in expectation (0.437 to 0.508) and 138 completions (310 wins, 172 losses). Using the fixed-partner training table instead leaves expected gains of 0.713 and 0.508 points.

At the same budget the four-command gains over one order are 0.559 and 0.641 points in expectation in B and D, with 165 and 149 extra completions. Three commands come within 0.006 points of four in each set. Moving from four to sixteen adds less than 0.0002 points. The useful freedom is to name incomparable sets. A second optimized order captures nearly all of it as well.

A forward replay reproduced every dispatch and outcome in E. Of 11,419 serial starts, 7,314 had follow-up sets that could not be nested. Only 1,168 used all four commands. The selected request included a nonadjacent site in 2,842 cases.

A separate enumeration over 320 random menus checked 72,750 conditional values against 81,635 symbol tuples and 24,640 comparisons using 5,667,070 candidate alphabets. Another 2,240 checks covered the spatial rule. In the trajectory checks for both training tables and all four caps, the minimum sampled distance exceeded 30.43 mm in B, D and E.
#pagebreak()
= Tests beyond the nominal model
== Tracking and clearance in forward dynamics
The analytic envelope assumes a nominal tool path. To measure tracking error, we ran all 687 integer offsets from −343 to 343 mm under the FR3 position servos in MuJoCo 3.3.7.#cite(26,34) The controller compensates nominal inertia, bias and passive forces. The 450 g rigid extension includes the 250 g payload. A second run adds 1.962 N downward at the payload center while retaining the nominal inertia. We integrated at 1 ms and held each final target for another 500 ms.

The largest tool error was 0.321 mm at nominal load and 0.450 mm under the extra force. Every trajectory reached the target within 1 mm at a speed below 10 mm/s by the planned finish and stayed within both limits for the rest of the trace. We observed zero command clips, torque saturations or contacts in the arm and table model.

#draw(10,"checks","Left, minimum sampled tool-to-slider center distance over distinct executions, grouped by the separation used for planning. The dashed line marks the 30 mm target. Right, additional pairs confirmed by choosing the second address from the first reply on recorded depth. Bars show paired 95% intervals across lighting groups.")

We replayed each simulated tool trace against five prescribed slider trajectories on the same 1 ms grid. Each slider takes a bounded step of at most 2 mm every 200, 100 or 50 ms with linear interpolation. We merged identical history, speed, dispatch and path choices across twelve policies and four libraries. At a planning distance of 30 mm, 13 of 884,293 distinct executions per load dipped inside the 30 mm reserve. The minimum stayed above the 28 mm contact diameter. This finding motivated a 0.5 mm allowance. Replanning all comparisons at 30.5 mm left 878,350 distinct executions per load, with minima of 30.455 and 30.457 mm. Extending the check on Grids A and B to 68 policies, including parallel and robust plans, gave 1,738,704 distinct traces per load. All stayed above 30 mm on the sampling grid. The 347,392 three-reader executions per load gave minima of 30.479 and 30.487 mm. Across 931,888 distinct full-record candidates per load in B and D the minima were 30.439 and 30.441 mm.

== Delay, observation error and dependence
On Grid B at ±8 mm, increasing the query delay from 1 to 12 to 30 ms changes the mandatory gain of ordered $2+1$ from 2.49 to 2.60 to 2.83 points. The optional gain falls from 2.48 to 2.46 to 2.34 points as the mean number of purchases falls from 1.106 to 0.986 to 0.856. With the option to stop, expensive observations affect fewer tasks.

We also displaced each archived position by −2, 0 or 2 mm with probabilities 0.1, 0.8 and 0.1, clipping at the rail limits. Recomputing the posterior and admissible sets under this law gives 59.38% versus 57.01% on the same mandatory comparison, a gain of 2.37 points (2.31 to 2.42).
#pagebreak()
To test an unmodeled dependency, we froze the policies and tilted the initial offsets toward a common random direction. Given a fair sign $Z$, an offset $x$ has probability $(1+Z c x/B)/n$ on its $n$ grid points. Averaging over the sign leaves every marginal unchanged. We reweighted paired outcomes by the mean of the two joint likelihood ratios. At $c=0,0.5,0.9$, the mandatory sampled gain on Grid B at ±8 mm was 2.59, 2.49 and 2.24 points. At the strongest tilt the interval was 2.08 to 2.39 and the effective sample size was 13,247 of 25,200 histories. This test changes the ranking probabilities while retaining every possible obstacle configuration.

== Selecting adjacent patches on measured depth
Does a first answer help choose a second location in camera data? We used 576 TUD-L depth images from BOP.#cite(35) Each of three objects appears under eight lighting conditions. For each combination we took eight consecutive frames near each quartile of the sequence. The first clips supply 192 development frames. The two later clips supply 384 evaluation frames. The earlier study used these records for storage measurements.#cite(1)

Each image gives ten horizontal strips, each with five adjacent 48-pixel tiles. A candidate pair crosses a tile boundary. Its two abutting $12 times 20$ pixel patches must both exceed a range threshold at every pixel. A missing return fails. The preview samples 12 of 240 pixels per patch and excludes pairs that already fail. At each strip location, we retrieve the 16 development examples closest in absolute distance summed over the ten sparse minima.

The fixed rule selects the eligible pair with the most dense successes among the neighbors. The adaptive rule can keep this pair or ask a shared tile which side to pursue. It tries the preferred side when its local patch passes, then the other side when only that patch passes. The neighboring tile confirms its own patch. A ternary pivot reply and one confirmation bit suffice. We score each candidate rule by its success count, adding one for the fixed rule and 1.5 for a two-sided rule, with a common denominator of 20. This smoothing corresponds to four examples with independent fair patch outcomes.

#results(13,"Confirmed pairs at two queried tiles or fewer. Each threshold has 3,840 tests. Wins and losses compare the two rules on the same frame and strip.",([Range],[Any dense pair],[Fixed],[Adaptive],[Wins],[Losses]),(
 ([1.0 m],[3,422],[3,303],[3,339],[52],[16]),
 ([1.5 m],[2,314],[2,268],[2,277],[9],[0]),
 ([2.0 m],[2,199],[2,170],[2,171],[6],[5]),
 ([3.0 m],[1,895],[1,887],[1,888],[1],[0]),
 ([Total],[9,830],[9,628],[9,675],[68],[21]),
))

The preview admits 10,507 tests, including 677 without any qualifying dense pair. Choosing the second location adds 47 confirmations in 15,360 tests, or 0.31 points (0.12 to 0.49). At 1 m alone it adds 36. Excluding the test object from the development pool gives 9,630 versus 9,575, a gain of 0.36 points (0.11 to 0.64). One object has 14 wins and 14 losses on that split.

Figure 10 also shows rules based on matching the ten sparse pass flags and on pooling examples at the same location and threshold. We resample eight lighting groups within each object 20,000 times, keeping both clips, all strips and thresholds together. The intervals condition on three objects and the fitted rules. These tests measure a range predicate in a single frame.
#pagebreak()
== Fixed boundaries with movable windows
We returned to the same images to isolate the fixed-pair effect in Figure 2B. Hold the two addresses fixed and slide a $24 times 20$ window across their boundary by at most $r$ pixels. The left patch then has width $12-d$ and the right $12+d$ for a rightward displacement $d$. Let $l$ and $h$ count consecutive columns on each side of the seam with every pixel beyond the threshold. Valid offsets satisfy

$ max(-r,12-l) <= d <= min(r,h-12). $

We use the same sparse sampling lattice as in Section 8.3. It bounds the interval before either dense reply. Unsampled pixels on either side can invalidate all offsets. Thus each side needs a null under a conservative product support. With the first answer shared, the best $1+2$ protocol can name one offset and $2+1$ can name three (Proposition 3). The two replies always occupy three bits, with padding when the preview already rules out all positions.

For each strip, seam and threshold we clip every development interval to the public sparse bounds. A weighted interval search selects one or three positions before reading. For $n$ remaining offsets, each nonempty interval receives an extra weight of $4/(n+1)^2$. This corresponds to four draws from independent uniform endpoints including the null states. We applied the same rule to all four seams. Each row of Table 14 therefore covers $384 times 10 times 4 times 4 = 61,440$ paired tests, including blocked windows.

#results(14,"Confirmed windows, with the original development clips. The last column compares the two fitted menus in percentage points. The geometric rule uses the two endpoints and midpoint of the sparse range.",([Radius],[All offsets],[1 + 2],[2 + 1],[Geometric],[Gain (95% interval)]),(
 ([0 px],[21,698],[21,698],[21,698],[21,698],[0.00 (0.00, 0.00)]),
 ([2 px],[22,278],[21,953],[22,167],[22,272],[0.35 (0.26, 0.45)]),
 ([4 px],[23,003],[22,393],[22,962],[22,975],[0.93 (0.76, 1.11)]),
 ([8 px],[24,650],[23,462],[24,526],[24,546],[1.73 (1.53, 1.94)]),
))
At ±8 pixels, moving the bit earlier gains 1,065 confirmations and loses one. Excluding the test object from the development pool gives 24,504 versus 23,423, a difference of 1.76 points (1.54 to 1.99). On the original split the gain ranges from 0.72 points at 3 m to 3.86 at 1 m. Without fitting, the endpoints and midpoint recover 24,546 windows against 23,534 for the midpoint alone, a difference of 1.65 points (1.43 to 1.87).

The geometric rule slightly exceeds the fitted three-point rule, by 0.033 points at ±8 pixels. The measured gain comes from supporting more than one position. Without sharing the first answer, both three-bit allocations support one position and the optimal fixed-pair gap is zero. Two independent two-bit replies recover the same three-position capability. These camera tests concern spatial choices in recorded images, with lighting groups as in Section 8.3.
#pagebreak()
== Choosing a window across four seams
Now allow all four seams to compete for the same two queries. Each strip contributes one outcome per threshold and radius, or 15,360 tests per evaluation set. The task is to identify any window that passes the dense range test. A sparse failure can eliminate a position before the first message. All readers share the sparse bounds. We charge the instruction explicitly.

*Four bits.* Two independent two-bit replies can recover three positions at a single seam. Alternatively, place one position at each of two adjacent seams. Two first bits can indicate which position to try, including a null. One instruction bit identifies the next tile and its test. A final bit completes the check. On previews with no remaining window the controller declares failure without reading. The pivot uses both of its local limits to select the more promising admissible side under the fitted distribution. We enumerate all adjacent seams and positions and compare the best estimate with that of the fixed rule.

At ±8 pixels the resulting choice confirms 10,360 windows against 10,374 for the fixed rule. Excluding the test object gives 10,278 versus 10,306. Trading two useful positions on one seam for a second address can cost too much. This observation suggested a five-bit test that keeps the original three positions intact.

#draw(11,"tracks","The pivot and its primary neighbor share three offsets. A local failure releases an extra bit to check the adjacent window. Right, the additional confirmations over a refitted four-position rule on the repeat clips. Intervals resample lighting groups. Both methods use at most five bits.")

*Five bits.* Use the prefix tree in Proposition 4. First fit a primary seam and three positions by interval coverage. Orient the pivot to supply the lower bound, reflecting the coordinate if necessary. If a primary position passes locally, the pivot sends the index of the first such position. Instruction 0 asks the primary neighbor for its two-bit upper rank. If none passes locally, the pivot instead sends 110 or 111 to encode failure or success on its side of one adjacent position. Instruction 1 asks the other neighbor for one bit. A null still consumes its scheduled fields.

The preview decides whether to spend this last position on the adjacent seam or add it to the original list. In either case, every success of the original three positions survives. A rejected primary position at the final reader leaves no further request. The alternative applies only when the first reader can rule out the whole primary list.
#pagebreak()
== Replication and model selection on recorded depth
For each proposed adjacent position we count the development examples in which all three primary positions fail at the pivot and the adjacent window passes on both tiles. Add four times the probability of this event under independent uniform ranks, including nulls. For an extra position on the primary seam we count the new intervals it covers with the same smoothing. We choose the larger increment and favor the primary seam on ties.

The fully refitted comparator may change its seam and all four offsets. It uses the same five-bit code, with the fourth test on the main seam. Its fitted coverage is optimal for a single seam under Proposition 4. It can give up a window the original three positions would have found. Our rule preserves the initial list, which can help when estimating coverage from sixteen examples.

*Repeat clips.* Before evaluating new frames we fixed the rules, the primary radius of eight pixels and the two comparisons against three and four fixed positions. The repeat uses eight consecutive frames near three eighths and seven eighths of each original image stream. It shares the same 192 development frames and contains 384 further evaluation frames. The two evaluation sets have disjoint frame IDs but share objects, scenes and lighting. The split excluding the test object removes that object from the development pool.

On the repeat clips at ±8 pixels, our rule confirms 10,551 of 15,360 windows against 10,503 for the best fitted four positions. It wins 81 and loses 33, a gain of 0.31 points (0.11 to 0.53). With the test object excluded it confirms 10,527 versus 10,454, with 101 wins and 28 losses, a gain of 0.48 points (0.24 to 0.74). Against three fixed positions the increments are 91 and 99, without a loss. Keeping those three and always adding a fourth on the primary seam gives 10,508 and 10,477. Allowing a switch adds 43 or 50 windows to that matched control, or 0.28 (0.10 to 0.49) and 0.33 (0.18 to 0.49) points. At ±4 pixels the differences against four positions are −11 and +11. Both intervals include zero. On the initial clips at ±8 pixels the differences were +64 and +1.

On the same repeat frames, the four-bit choice gains 17 windows or loses 16 at ±8 pixels, depending on the split. At fixed seams with shared first replies, three positions recover 24,826 windows versus 23,646 with one. Endpoints and midpoint recover 24,863. Without sliding the window, choosing a second address as in Section 8.3 adds 59 pairs in 15,360 tests.

*Exploratory refit.* We subsequently allowed a search over both seams, all four positions and which side to take at each pair of pivot ranks. For a fixed alternate position, each newly covered rank adds the positive part of its expected gain over taking the alternative. Summing these increments gives the interval recurrence of Section 4.4. The larger search found 10,483 and 10,479 windows at ±8 pixels on the repeat, losing 68 and 48 relative to the preserved list. Under this small development sample, more freedom to fit a routing decision did little for accuracy.
#pagebreak()
== Transfer to a different depth camera and scene collection
The TUD-L splits reuse three objects. To test the same rules in different scenes, we took all 188 RealSense test images from the BOP release of HOPE.#cite(35,36) They cover 40 scenes. The 192 TUD-L development frames, choice of 16 neighbors, smoothing and tie rules remain fixed. Each test uses a sparse preview of one HOPE frame. The only dense data available to a policy are its requested replies.

The primary test uses ±8 pixels and the original thresholds of 1, 1.5, 2 and 3 m. We resize the full 1,920 by 1,080 depth map to 640 by 480 with nearest-neighbor sampling. A second version preserves aspect ratio by centering a 640 by 360 map vertically. All test strips lie within the image. For a separate near-range check we double the HOPE depths before matching and testing. This halves the physical thresholds and changes which development frames appear closest.

#results(15,"HOPE. Each row uses 7,520 strip and threshold pairs. Available counts tests with at least one valid window. The last column compares the five-bit choice with a refitted four-position rule in percentage points.",([Range and view],[Available],[Refit],[Keep four],[Choice],[Gain (95% interval)]),(
 ([Original, full],[404],[355],[352],[366],[0.15 (−0.21, 0.54)]),
 ([Original, aspect],[436],[376],[388],[404],[0.37 (0.08, 0.74)]),
 ([Near, full],[2,743],[2,331],[2,303],[2,446],[1.53 (0.88, 2.20)]),
 ([Near, aspect],[2,708],[2,265],[2,289],[2,413],[1.97 (1.29, 2.72)]),
),sz:9.7pt)
For each interval we resample all 40 scenes with replacement 20,000 times, keeping each scene's numerator and denominator together. Lighting conditions share a camera pose within each scene. The primary comparison has 27 wins and 16 losses. Its interval includes zero. Keeping the three original positions and adding a fourth at the same seam gives 352 confirmations. The option to move the fourth position adds 14 with no losses, or 0.19 points (0.05 to 0.36). Always moving it when possible gives 351.

Only 5.4% of the primary tests contain any valid window. That fraction rises to 36.5% at the shorter ranges. Of the 115 extra confirmations over refitting in the near-range check, 101 occur at 0.5 m. The gain depends on the distribution of distances and on how the image is sampled.

The result for a fixed pair is more consistent. Across the four seams, three fitted positions find 727 windows in 30,080 primary tests against 577 for one, a gain of 0.50 points (0.22 to 0.86). The endpoints and midpoint find 751, exceeding the fitted three by 24. At shorter ranges the same counts are 6,025, 5,060 and 6,170. The simple geometric rule makes good use of extra positions under a change of camera. These measurements concern valid windows in the sampled depth maps. The transfer experiment uses a separate physical and observation model.
#pagebreak()
= Access costs and scope
== When to fetch all five records
A single request that returns the entire bank in 12 ms dominates the two-query interface. It can reproduce every decision on the same observations at an equal or earlier dispatch time. At ±8 mm, it achieves 71.57% and 69.76%, compared with 66.14% and 64.42% for optional $2+1$. Both interfaces may skip the purchase.

#draw(12,"interfaces","Expected completion when a single bulk request takes longer than a local request. Dotted markers indicate the first integer delay at which the bulk mean falls to or below the local mean. The upper curve lets the planner choose the interface separately for each preview.")

For each bulk delay, we recompute every route's admissibility and reward. For a given motion duration, a forward pass along the sliders sums the probability that all routes at least that fast fail. It retains the current endpoint symbol to account for shared tests. Differences between successive probabilities give the distribution of the fastest certified motion. We compare its expected reward with immediate dispatch.

The first integer delay at which $2+1$ matches or exceeds the bulk mean is 76 ms in Grid A and 75 ms in Grid B. The corresponding delays are 52 and 51 ms for centers, 84 and 83 for interior paths, and 83 for both full libraries. With two unrestricted replies, the ±8 mm crossovers fall to 61 and 60 ms. Adjacent delays near the crossover give very similar means. These values describe this fixture mix and service model.

At a bulk delay of 72 ms, choosing the interface with higher expected value before opening the archive raises completion to 68.11% and 66.27% at ±8 mm. The better single interface averages 66.39% and 64.60%. The gains are 1.72 points (1.67 to 1.76) and 1.68 (1.63 to 1.72), allowing the better comparator to change in each resample. Bulk purchases occur on 28.7% and 27.6% of previews. Counting each as five records gives 1.95 and 1.87 expected records per preview. This policy requires a service that supports both access modes.
#pagebreak()
== Reply accounting and computational cost
A bit counts a choice between two public alternatives. The planner and readers must already share the preview, the trajectory list and the codebook. In an ordinary packet, two independently addressed sites among five can require two three-bit indices. With byte-aligned replies, two short answers occupy two bytes. Two raw ranks among at most 36 symbols fit in the same space. In earlier local measurements, decoding five cached depth regions together took roughly 0.8 to 2.4 ms.#cite(1) That service favors bulk access.

#results(16,"CPU milliseconds on an Intel Core i9-13900H. Each library uses one rotating trial from each of 1,200 Grid B layouts at 20 mm/s. We take the median of three runs per preview. The last column gives the 95th percentile for the full library.",([Calculation],[±8 mm median],[95th],[All median],[95th]),(
 ([Shared $2+1$, optional],[0.134],[0.380],[0.373],[2.777]),
 ([Prefix, optional],[0.251],[0.962],[0.743],[11.829]),
 ([Parallel, three bits],[0.233],[0.744],[0.718],[9.825]),
 ([Serial tree and check],[0.141],[0.535],[0.319],[2.511]),
 ([Direct robust search],[0.042],[0.155],[0.210],[4.624]),
))
These timings include path filtering and C++ policy selection. The serial check computes extra baselines. Direct search prunes any pair that cannot beat the faster full records and returns only positive improvements. Both use precomputed stroke and clearance tables. Sensor processing, posterior construction, codebook distribution and archive access are separate.

We reserve 40 ms to prepare the parallel code followed by the serial alternative. At ±8 mm their combined median is 0.375 ms and maximum 2.341 ms. With 2 ms, six previews have only the parallel option. With all paths, the parallel calculation alone exceeds 40 ms on four of 1,200 previews. Falling back to immediate dispatch costs 0.050 points in this subset.

For the online study we timed all candidate values at ±8 mm on the same 1,200 previews. With three sites the median and 95th percentile are 0.474 and 1.851 ms for parallel access, or 0.638 and 2.558 ms with feedback. These measurements exclude the continuation lookup and transport.

On E we timed motion filtering, subset values, menu search and continuation lookup with rank tables ready, before transmission. Across 25,200 previews the median of three runs per preview had a median of 0.153 ms, a 95th percentile of 0.876 ms and a maximum of 5.075 ms.

= Conclusion
One bit can be worth spending on an address when two shortcuts cover complementary outcomes of the same obstacle. At ±8 mm the three-bit schedule gains 2.97 and 2.60 points over the optimal parallel code. A balanced cut recovers most of this gain. Moving the rail stop shifts the offset at which a single observation suffices. A third parallel request can simulate the serial tree.

With full records the choice of follow-up affects which transfers merit a first read. A single ordering can match arbitrary requests when optimal follow-up sets are nested. With one read per transfer pooled across a batch, four commands outperform that order by 207 completions in 25,200 new trials. Three commands capture almost the same value.

The transfer tests cover one simulated dispatch. Recorded images test a separate range predicate. A hardware study should time preview and codebook preparation, compare serial, parallel and bulk reads at equal deadlines, and test whether moving a physical stop shifts the preferred schedule as predicted.
#pagebreak()
#bare("Appendix A   Messages that preserve the chosen motion")
*Purpose.* The three-bit study accepts a loss in return for a hard cap on replies. For an independent check, we instead preserve the fastest admissible motion for every supported history. This appendix uses the earlier center-path model at 30 mm, with ties resolved by a fixed public priority. It allows a menu of possible dispatch times. The receiver learns the dispatch slot after the messages have been encoded.

*Separate messages.* Fix the preview. Two local symbols are equivalent if replacing one with the other leaves the winner unchanged at every slot for every common completion at the other sites. This is the usual distinguishability criterion from distributed function computation.#cite(37,38) Any pair distinguished by a completion requires different labels. Conversely, one representative per class suffices. Replace the input one site at a time. The Cartesian support makes all intermediate inputs valid, and each substitution preserves the winner. If site $i$ has $m_i$ classes, the minimum sum of separate fixed widths is $sum_i ceil(log_2 m_i)$ bits.

*Last winning slots.* For each endpoint symbol and each incident route, mark the last slot at which the route can win under any completion, using $-1$ when it can never win. Equal marks are necessary by definition. To prove sufficiency, suppose two symbols produce different winners under one completion at slot $t$. The higher-priority winner must fail locally after substitution, since every other site is unchanged. This route is incident on the site. Its local acceptance shrinks with time, so its mark for the substituted symbol is less than $t$. Its original mark is at least $t$, a contradiction. The possible winning slots themselves can have gaps.

*Computing the marks.* Process gaps in priority order until reaching the constant fallback. For a target edge every previous edge must fail. To specify such a failure, assign the rival edge to either endpoint. Write $e$ for the last passing slot of that local test. At each site, minimize the maximum expiry over tests assigned to it, using $-1$ for the empty set. The choices of symbols separate once the assignments are fixed. Minimize the largest site cost over the assignments. This gives the smallest possible last expiry among the rivals. The first slot that can exclude them all is one greater.

Previously processed edges form disjoint chains. A component needs a two-by-two table indexed by the assignment of its first and last edges. When a new edge joins two components, combine costs by maximum, then minimize over the two internal orientations at each join. At an outer endpoint we can evaluate the cost for each specific symbol by fixing it instead of minimizing over it. The minimum for every other component is independent of that choice.

For the new edge each endpoint symbol now gives an interval from the first slot excluding faster rivals on its side to its local expiry. Include the common lower bound from all other components. The last intersection with any interval on the opposite side gives the mark. Sorting the opposite intervals by start and storing prefix maxima of their ends implements these queries. With $L$ gaps and $n_i$ symbols at site $i$, the sweep takes $O(L log L + sum_i n_i log(1+n_i))$ time after indexing the expiries. Each site participates in at most two insertions and each component merge has constant-size interior state.
#pagebreak()
#bare("Appendix B   Partial returns and a replay check")
*Missing records.* A missing site uses its preview test, the intersection of all local tests over the supported symbols. A code preserving a winner when all sites reply can fail if some replies are absent. If any subset distinguishes two symbols at a given slot, keep just the replies at the two endpoints of the higher-priority winner. Making other sites absent can only remove feasible routes. The winner remains admissible on the original side of the comparison and still fails after substitution. Thus a witness with at most two present records suffices. A code that separates every such witness preserves the chosen motion for every subset.

For an encoder that must send before the preview exists, construct a graph on old symbols. Join two symbols if some common local preview permits both and distinguishes their outcomes under some remote completion. A proper coloring gives a decodable label because the receiver learns the local preview. A conflicting pair requires separate colors. The implementation finds a minimum coloring by branch search. Missing symbols can be included by adding a separate absence state for each possible local preview.

#results(17,"Mean fixed field lengths in bits for the five-tile center library. Six slots run from 40 to 100 ms in 12 ms steps. The dense menu uses every integer millisecond over the same range. Central encoding observes all tiles before sending.",([Encoding],[A, 52 ms],[A, six],[A, dense],[B, six]),(
 ([Old position given preview],[22.245],[22.245],[22.245],[22.466]),
 ([All local pass expiries],[5.070],[6.734],[6.734],[6.679]),
 ([Discard locally dominated tests],[3.970],[5.375],[5.375],[5.274]),
 ([Last winning slots],[3.931],[5.350],[5.351],[5.255]),
 ([Send before preview],[5.794],[7.790],[7.790],[7.774]),
 ([Central winner sequence],[1.720],[2.439],[2.440],[2.388]),
))
A simple test removes routes that could never win against an individually guaranteed rival or that have no possible partner. It comes within 0.025 bits of the exact separate code on the six-slot menus. In Grid A, collecting the exact five fields in one byte-aligned packet takes 1.030 bytes on average. Rounding each field separately takes 2.896. In a synthetic chain with 64 gaps, 32 symbols per site and 601 slots, the Python sweep took 2.70 ms versus 531.13 ms for independent slot computations. With six slots these medians were 2.33 and 4.95 ms over five runs.

*Adaptive replay.* In 2,403 Grid A and 2,125 Grid B evaluations, some equivalence class for complete returns contains a distinction needed for partial returns. For the earlier two-request experiment we preserve singleton choices at 52 ms and singleton and pair choices at 64 ms. Independence preserves the remaining outcome law, so optimal stopping and address selection can use the message masses alone. On the 75,600 archived Grid A evaluations this replan reproduces every requested address, route, finish time and observed outcome for both strategies. Adaptive completion is 59.48% against 55.80% for fixed addresses. The adaptive policy returns 1.576 bits per trial on average, compared with 1.763 for the local pass tests and 4.898 for conditional position indices.
#pagebreak()
#bare("References")
#set par(leading:0.59em,justify:false)
#set text(size:10.1pt)
#refitem(1,"https://github.com/Sheldon2233/DepLoom/releases/tag/v1.4")[MASHIRO MAO. DepLoom: Choosing Two Cached Depth Tiles for Deadline-Constrained Transfers. _Technical preprint_, v1.4, 2026.]
#refitem(2,"https://ijcai.org/proceedings/2009/0080.pdf")[Z. Bnaya, A. Felner, and S. E. Shimony. Canadian Traveler Problem with Remote Sensing. _IJCAI_, 2009.]
#refitem(3,"https://ijcai.org/proceedings/2018/679")[S. Choudhury, S. Srinivasa, and S. Scherer. Bayesian Active Edge Evaluation on Expensive Graphs. _IJCAI_, 2018.]
#refitem(4,"https://proceedings.neurips.cc/paper/2020/hash/62da5a6d47be0029801ba74a17e47e1a-Abstract.html")[A. Bhaskara, S. Gollapudi, K. Kollias, and K. Munagala. Adaptive Probing Policies for Shortest Path Routing. _NeurIPS_, 2020.]
#refitem(5,"https://proceedings.mlr.press/v238/tan24a.html")[R. Tan, R. Ghuge, and V. Nagarajan. Informative Path Planning with Limited Adaptivity. _AISTATS_, PMLR 238, 4006–4014, 2024.]
#refitem(6,"https://arxiv.org/abs/1902.01461")[D. Bradac, S. Singla, and G. Zuzic. (Near) Optimal Adaptivity Gaps for Stochastic Multi-Value Probing. _arXiv:1902.01461_, 2019.]
#refitem(7,"https://arxiv.org/abs/2606.09729")[A. Gupta, B. Moseley, and R. Zhou. Bayesian Probing on Graphs. _arXiv:2606.09729_, 2026.]
#refitem(8,"https://arxiv.org/abs/2612.14322")[C. Park et al. When and What to Query in Robot Task Planning under Partial Observability. _arXiv:2612.14322_, 2026.]
#refitem(9,"https://www.mdpi.com/2224-2708/7/1/5")[J. Lee et al. Athena: Towards Decision-Centric Anticipatory Sensor Information Delivery. _Journal of Sensor and Actuator Networks_, 7(1), 5, 2018.]
#refitem(10,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-Touchdown-Guided Retrieval from Depth History for Perceptive Humanoid Locomotion. _arXiv:2609.21447_, 2026.]
#refitem(11,"https://arxiv.org/abs/2006.04003")[G. McFassel and D. A. Shell. Every Action Based Sensor. _arXiv:2006.04003_, 2020.]
#refitem(12,"https://arxiv.org/abs/2502.13852")[B. Sakcak, V. K. Weinstein, K. G. Timperi, and S. M. LaValle. Minimally sufficient structures for information-feedback policies. _arXiv:2502.13852_, 2025.]
#refitem(13,"https://arxiv.org/abs/2309.05289")[M. Kulkarni and K. Alexis. Task-driven Compression for Collision Encoding based on Depth Images. _arXiv:2309.05289_, 2023.]
#refitem(14,"https://arxiv.org/abs/2506.20579")[A. R. Pedram, E. Psomiadis, D. Maity, and P. Tsiotras. Communication-Aware Map Compression for Online Path-Planning: A Rate-Distortion Approach. _arXiv:2506.20579_, 2025.]
#refitem(15,"https://arxiv.org/abs/2609.35910")[Hoang Pham Cong and Ho Viet Duc Luong. The Decision Value of Perception Compute. _arXiv:2609.35910_, 2026.]
#refitem(16,"https://arxiv.org/abs/math/0608556")[X. Nguyen, M. J. Wainwright, and M. I. Jordan. On optimal quantization rules for some problems in sequential decentralized detection. _arXiv:math/0608556_, 2006, revised 2008.]
#refitem(17,"https://arxiv.org/abs/1210.8400")[J. Z. Sun and V. K. Goyal. Distributed Quantization Networks. _arXiv:1210.8400_, 2012.]
#refitem(18,"https://arxiv.org/abs/1505.04202")[B. D. Boyle, J. Ren, J. M. Walsh, and S. Weber. Interactive Scalar Quantization for Distributed Resource Allocation. _arXiv:1505.04202_, 2015.]
#refitem(19,"https://arxiv.org/abs/1108.6121")[W. P. Tay. The Value of Feedback in Decentralized Detection. _arXiv:1108.6121_, 2011.]
#pagebreak()
#bare("References (continued)")
#refitem(20,"https://epubs.siam.org/doi/10.1137/21M1448707")[D. Maity and P. Tsiotras. Optimal Quantizer Scheduling and Controller Synthesis for Partially Observable Linear Systems. _SIAM Journal on Control and Optimization_, 61(4), 2023.]
#refitem(21,"https://arxiv.org/abs/1704.08931")[J. Ren, S. Torabi, and J. M. Walsh. A Framework for Rate Efficient Control of Distributed Discrete Systems. _arXiv:1704.08931_, 2017.]
#refitem(22,"https://arxiv.org/abs/1701.08458")[V. A. Vaishampayan and M. F. Bollauf. Communication Cost of Transforming a Nearest Plane Partition to the Voronoi Partition. _arXiv:1701.08458_, 2017.]
#refitem(23,"https://doi.org/10.1016/j.ipl.2016.11.001")[P. Damaschke. Refined algorithms for hitting many intervals. _Information Processing Letters_, 118, 117–122, 2017.]
#refitem(24,"https://msl.cs.uiuc.edu/planning/node304.html")[S. M. LaValle. Davenport–Schinzel Sequences. _Planning Algorithms_, Section 6.5.2, Cambridge University Press, 2006.]
#refitem(25,"https://arxiv.org/abs/2605.10495")[C. Jansen and G. Schollmeyer. Robust Bayes Acts under Prior Perturbations: Contamination, Stability, and Selection Paths. _arXiv:2605.10495_, 2026.]
#refitem(26,"https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3")[Google DeepMind. Franka FR3. _MuJoCo Menagerie_, model and collision geometry, revision a1fdbbd.]
#refitem(27,"https://frankarobotics.github.io/docs/robot_specifications.html")[Franka Robotics. Control Interface Specification and Robot Limits. _Franka Control Interface documentation_, accessed December 2026.]
#refitem(28,"https://ijcai.org/proceedings/2015/63")[L. Tran-Thanh, Y. Xia, T. Qin, and N. R. Jennings. Efficient Algorithms with Performance Guarantees for the Stochastic Multiple-Choice Knapsack Problem. _IJCAI_, 2015.]
#refitem(29,"https://pubsonline.informs.org/doi/10.1287/opre.46.1.17")[A. J. Kleywegt and J. D. Papastavrou. The Dynamic and Stochastic Knapsack Problem. _Operations Research_, 46(1), 1998.]
#refitem(30,"https://doi.org/10.2307/1969503")[R. P. Dilworth. A Decomposition Theorem for Partially Ordered Sets. _Annals of Mathematics_, 51(1), 1950.]
#refitem(31,"https://optimization-online.org/2014/03/4294/")[G. A. Hanasusanto, D. Kuhn, and W. Wiesemann. K-Adaptability in Two-Stage Robust Binary Programming. _Optimization Online_, revised 2015.]
#refitem(32,"https://arxiv.org/abs/2004.08490")[P. Vayanos, A. Georghiou, and H. Yu. Robust Optimization with Decision-Dependent Information Discovery. _arXiv:2004.08490_, 2020.]
#refitem(33,"https://proceedings.mlr.press/v37/wei15.html")[K. Wei, R. Iyer, and J. Bilmes. Submodularity in Data Subset Selection and Active Learning. _ICML_, 2015.]
#refitem(34,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez, and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
#refitem(35,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D Object Pose Estimation. _ECCV_, 2018.]
#refitem(36,"https://arxiv.org/abs/2203.05701")[S. Tyree et al. 6-DoF Pose Estimation of Household Objects for Robotic Manipulation: An Accessible Dataset and Benchmark. _IROS_, 2022.]
#refitem(37,"https://www.mit.edu/~medard/itmanet/papers/dcc.pdf")[V. Doshi, D. Shah, M. Médard, and S. Jaggi. Distributed Functional Compression through Graph Coloring. _Data Compression Conference_, 2007.]
#refitem(38,"https://arxiv.org/abs/0912.2820")[R. Appuswamy, M. Franceschetti, N. Karamchandani, and K. Zeger. Network Coding for Computing: Cut-Set Bounds. _arXiv:0912.2820_, 2009, revised 2010.]
