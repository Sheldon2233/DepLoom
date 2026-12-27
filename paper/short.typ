#let title = "DepLoom: Query Selection and Reply Precision for Robot Motion Planning under a Bit Budget"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#let v15 = repo + "/tree/v1.5"
#set document(title: title + " | Short version", author: "MASHIRO MAO", keywords: ("robotics", "active perception", "interactive quantization", "depth history retrieval", "motion planning", "value of information", "adaptive sensing", "occlusion"))
#set text(font: "Libertinus Serif", size: 11.65pt, lang: "en")
#set par(justify: true, leading: 0.72em, spacing: 0.96em)
#let small(body) = text(size: 9pt, fill: rgb("39414a"), body)
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
 header: context [#small[DepLoom #h(1fr) Research brief   /   v1.5   /   December 2026] #v(-4pt) #line(length: 100%, stroke: 0.45pt + gray)],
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

An earlier transfer study found a 3.68 percentage point gain from planning two requests jointly over a fixed pair.#cite(1) Changing the second address alone while preserving the first request and all stop decisions recovered less than 0.001 points. The two interventions change different decisions. A controller that can adapt its second request may also choose a different first site, or start reading on a different transfer.
#pagebreak()
= Motion planning with two observations
A robot carries a 14 mm radius payload across five moving sliders of the same radius. It can detour around the bank, or use a shorter gap if the evidence clears the chosen path. Each slider has one archived dense scan taken 50 ms before a sparse current view. Occlusion can hide entire sliders. The variable $X_i$ at site $i$ is the rank of its archived scan pattern among those compatible with the public preview $q$. The preview includes the deadline, geometry, service distribution and the conditional probabilities of the ranks.

== Relationship to prior work
Costly edge evaluation, remote sensing and informative path planning already support decisions about what to inspect.#cite(2,3,4) These decisions also occur in depth history retrieval for robot locomotion.#cite(5) Here a shorter route must still pay for the time spent retrieving the evidence. Each response must leave the controller able to name a specific motion that works for every remaining state.

Distributed quantization and interactive function computation study how a sensor can tailor its answer to earlier messages.#cite(6,7) We charge for a message that selects the next sensor and its test. A comparison with an earlier parallel response asks whether that message is worth the delay. We then relax the reply limit and test a different resource constraint, the total number of records read across transfers.

== Feasibility and value
The sites are conditionally independent given $q$. A candidate crossing $a$ imposes a local threshold on at most two neighboring sites. Let $S_(i a)(t)$ contain the ranks for which all compatible slider positions clear the path at dispatch time $t$. If the replies leave cell $C_i$ at each site, the controller may take the crossing when

$ C_i subset.eq S_(i a)(t) quad "for every" i. $

An unread site retains its full support. The check bounds lateral drift over the approach and traversal, accounting for time already spent reading. The robot takes the fastest admissible path. For a deadline $D$, duration $T_a$ and independent downstream service time $H$ with cumulative distribution $G$, its reward is $G(D-t-T_a)$. On a sampled trial the recorded indicator is $t+T_a+H<=D$.

== A choice between precision and another address
A fixed parallel schedule names two sites and allocates two answer bits to one and a single bit to the other. It dispatches at 52 ms. A serial schedule reads a single bit at a shared site, the _pivot_. That bit determines which one-bit instruction to send. The instruction names one of two public address and test pairs. A final one-bit reply permits dispatch at 64 ms. Both schedules use three logical bits and two requests. Both can redesign the protocol from the preview before each transfer. These bit counts assume shared codebooks and a known first site. Packet headers and setup costs depend on the hardware.

The public preview selects the schedule with higher expected reward. For each first message the serial planner compares all permissible second sites and binary tests. Their eligibility depends on the extremes of the first message cell. An interval recursion optimizes the partition, including cells that consist of several disjoint ranges. A separate enumerator over 600 small random instances agreed with the solver on 54,000 fixed-alphabet comparisons.
#pagebreak()
= When to spend one bit on the next site
An instruction that only changes the test at a fixed site cannot improve on the optimal parallel code. That site could send both potential answers in two bits while the pivot returns one. If three sites may respond in parallel, the controller can also send the two possible follow-up tests to different sites in advance. Either way, the controller can reproduce the serial choice at the earlier clock. A gain requires both a change of address and a constraint on simultaneous reads.

#draw(2,"feedback","The controller chooses the schedule from the preview. Parallel inspection has a 12 ms head start. The plot compares the choice with that parallel code for four motion libraries, from gap centers through the full set of paths. Whiskers give paired 95% intervals.")

== A test for complementary crossings
Consider a common clock and assume every improvement over the fallback requires two endpoints of one gap. The ranks qualifying each motion form a prefix or suffix at either end, with opposite directions at the shared pivot. For crossing $a$, let $A_a$ be its qualifying pivot set, $p_a$ the probability of this set, $q_a$ the probability the other end clears and $r_a$ the excess reward. Write $v_a=q_a r_a$.

A binary last reply can certify only one improving action in each branch. One label must cover a rank that blocks all improvements at the chosen gap. If two branches improve, they must address opposite gaps and their pivot sets must cover every rank. For two such motions $a,b$ with $v_a>=v_b$, assign overlap to $a$. The gain is

$ p_a v_a+(1-p_a)v_b, quad A_a union A_b = cal(X)_i. $

Maximizing this expression and the single-test gains $p_a v_a$ gives the best serial value above the fallback in this case. A fixed code has to use one gap. Its two-bit site can name up to three productive motions, whose other endpoints must share the same pass test. The full paper gives both optima and a partition solver for more general menus.

At unequal clocks we evaluate both schedules at their own dispatch times. Figure 1 gives one example. The serial policy has a predicted 48.61% chance of meeting the deadline. Parallel inspection gives 36.18%, or 44.42% with full records. The two histories illustrate why a higher probability still incurs losses.
#pagebreak()
= The role of the motion library
We used a seven-axis Franka Research 3 arm model with rest-to-rest transfers.#cite(8,9) Each scan ray records a hit within 14 mm of the corresponding slider center. The archive samples at 2 mm. At the preview, sliders can have moved one grid step from their archived positions. The controller enumerates those possibilities. It bounds future speeds at 10, 20 or 40 mm/s. The deadline equals the faster detour duration plus 160 ms and one of seven offsets between −240 and 120 ms. The service time is uniform over the integers from 0 to 240 ms.

Two designed grids vary pitch, spacing, shift, mask width and mask pattern. Each has 1,200 layouts with 21 histories per layout. Evaluating each history at three speeds gives 75,600 comparisons per grid. Paired intervals use 20,000 resamples of layouts stratified by mask width. The same service draw applies to every method on a trial.

#results(1,"Two reads, three bits and ±8 mm adjustment. The first three entries report expected on-time completion in percent. The last column gives the expected gain over parallel access in percentage points, with paired 95% intervals.",([Grid],[Parallel],[Serial],[Choice],[Sampled wins / losses],[Gain]),(
 ([A],[60.29],[61.29],[63.25],[2,956 / 604],[2.97 (2.80, 3.13)]),
 ([B],[58.95],[59.41],[61.55],[2,565 / 541],[2.60 (2.45, 2.76)]),
))

A balanced first cut, with both sites and the schedule optimized, comes within 0.27 and 0.23 points. Even when the parallel policy can skip or inspect two complete records, adding a three-bit serial option gains 1.63 and 1.39 points. With all paths, the latter gains fall below 0.01 points.

#draw(3,"width","On 480 additional layouts the gain drops near the offset at which a rail stop alone clears one endpoint. A. The original sweep has simultaneous 95% bands. Dots at 13–15 mm are follow-ups. B. Changing the rail inset moves the drop.")

If the rail ends $s$ mm from the gap center, an offset of $r$ mm guarantees at least $s+r$ mm to the farther slider. The required separation is 30.5 mm, including 0.5 mm for tracking. The first integer offset passing the strict test is $floor(30.5-s)+1$. With the observation history held fixed, the largest drops occur at the predicted 15, 13 and 11 mm for insets of 16, 18 and 20 mm.
#pagebreak()
= Sharing a read allowance across transfers
A historical rank takes at most six bits in these fixtures. In a byte-aligned reply a complete rank can cost as much as one binary answer. We therefore remove the reply limit and count one read per site. Each transfer may use any of the 31 nonempty subsets in parallel at 52 ms, dispatch immediately at 40 ms, or read one site and dispatch at 52 ms or wait for a second reply at 64 ms. Only the last choice depends on whether the second site was fixed in advance. Both policies can stop after the first answer.

The planner sees the remaining read balance $b$, current preview and number $h$ of transfers left. It fits continuation values $J_h(b)$ by backward induction under the empirical law of Grid A, starting with $J_0=0$.#cite(10) After observing a first rank, a second read is worthwhile if its expected improvement exceeds

$ J_(h-1)(b-1)-J_(h-1)(b-2), quad b>=2. $

A fixed plan chooses the best partner before the first answer. A contingent plan chooses the best one for each rank. Both compare the expected returns of these plans with every parallel option. We test the policies on 200 batches of 126 transfers with 126 reads per batch. Grid B uses each history once. Sample D uses 1,200 additional layouts. We integrate over the random credit transitions on each test sequence and separately replay the same realized histories under all policies.

#draw(4,"queues","Expected value of a contingent partner. A. Four ways to constrain the comparison at 126 reads. B. Changing the budget and the range of motion. Intervals in A resample paired batches.")

Changing only the last address on an existing fixed plan adds 15 completions in B and eight in D. Replanning both policies adds 210 and 234. The fixed policy has already spent many credits on simultaneous groups of three or more. Allowing a contingent partner nearly halves the number of such requests in B.

A separate comparison matches the conditional probability $e$ of buying two records. Each fixed plan produces a pair of values, $e$ and expected completion. The best randomized substitute lies on the upper concave envelope at the required $e$. It matches the whole one- or two-read distribution, so induction preserves the distribution of remaining credits. The contingent gain is 2.01 and 2.16 points at matched spending. Reallocating reads reduces it to 0.75 and 0.85 points.
#pagebreak()
= Ordering records or naming sets
A stronger comparator can choose how many additional records to read. For each preview it chooses a pivot and one of 24 permutations of the remaining sites. After the pivot replies, it requests any prefix in a single parallel round. With future previews available to both planners at 126 reads per batch, this order beats the contingent policy restricted to one extra record by 0.099 and 0.075 points in B and D. We now give both methods the same two rounds and allow up to four additional records.

*When one order suffices.* For a fixed pivot and public state, choose a best follow-up set for each possible rank. One order attains the unrestricted value if and only if these choices can form a nested family. Every prefix family is nested. Conversely, appending the new sites at each increase realizes any nested family. More generally, minimize the largest number of incomparable chosen sets over all ties. By Dilworth's theorem this is the minimum number of orders required.#cite(11) Free skipping would allow any order to express every subset.

#draw(5,"commands","A. Sample E, batch 20, trial 55 (zero-based). After rank 10 at tile 2 the best order reads 1 and 3. Command 01 reads only 3. The highlighted actions give the same successful motion at 64 ms. B. On-time gains in paired replay with 126 reads per batch. The second comparison gives both methods the same two-bit field.")

*Choosing the commands.* Given first site $i$ and rank $x$, let $g_i(x,S)$ be the conditional on-time probability after obtaining the follow-up set $S$. The empty set dispatches at 52 ms, every other set at 64 ms. With $b$ credits left before the first read, feasible sets have at most $b-1$ sites. We choose a public menu $cal(M)$ before opening the pivot by maximizing

$ max_(1<=abs(cal(M))<=4) sum_x p_i(x) max_(S in cal(M)) (g_i(x,S)+J_(h-1)(b-1-abs(S))). $

This is a finite choice of contingent actions with a weighted facility location objective.#cite(12,13) At each reward threshold, two sums along the chain compute the chance that every better path fails given $x$. The solver evaluates all feasible sets, removes dominated ones and searches up to four commands. The empty set takes a codeword when included. A two-bit index assumes that the dispatcher already knows the menu. A direct description of four sets would require another 16 bits at a known pivot.
#pagebreak()
= Held-out test and limitations
We fixed the four-command policy and two comparators after examining B and D. Sample E contains 1,200 further layouts disjoint from the earlier sets. We sampled deadline offsets uniformly at integer resolution from −240 to 120 ms and drew a speed per history. Each method sees the current preview, the same Grid A table fitted with a contingent partner and the remaining allowance. Every method also has all parallel subsets and immediate dispatch. The two-bit spatial rule offers stop, either neighbor or both. We resample 200 paired batches 20,000 times.

#results(2,"Sample E, 25,200 transfers at ±8 mm. The first column describes the options after one full record. The bit count covers the command alone. Every rank returned costs one read.",([Follow-ups],[Bits],[Expected (%)],[On time],[Reads]),(
 ([Best single order],[3],[64.027],[16,180],[24,935]),
 ([Adjacent sites only],[2],[64.335],[16,249],[24,898]),
 ([Two selected sets],[1],[64.534],[16,339],[24,888]),
 ([Three selected sets],[2],[64.802],[16,386],[24,869]),
 ([Four selected sets],[2],[64.808],[16,387],[24,866]),
 ([Two optimized orders],[3],[64.807],[16,381],[24,867]),
 ([Any of 16 sets],[4],[64.808],[16,385],[24,867]),
))
The four-command policy gains 0.781 points in expectation over one order. On sampled transfers, 324 wins and 117 losses yield 0.82 points (95% interval 0.66 to 0.99) with 69 fewer reads. Against the spatial rule it gains 0.473 points in expectation and 0.55 in replay (0.38 to 0.71). Allowing three sets or two orders captures nearly the entire gain. Of 11,419 serial starts, 7,314 involved sets that no single order could express. Only 1,168 used all four commands. Given a prepared preview, the 95th percentile of CPU time for the menu calculation was 0.876 ms across E, excluding transport.

== Physical and camera evidence
MuJoCo tracking over 687 offsets reached 0.450 mm peak error under a 1.962 N added downward force. A 30 mm planning distance left 13 of 884,293 sampled executions below the target per load. Replanning at 30.5 mm removed the dips on the 1 ms grid. The sliders follow prescribed trajectories. The score concerns one dispatch and an independent service time. Repeated control under measured communication delays remains a hardware question.

Separate tests on recorded depth check whether two neighboring patches clear a range threshold.#cite(14,15) Choosing the second site adds 47 confirmations in 15,360 tests on TUD-L and 59 on a repeat. A five-bit window selection rule on HOPE adds 11 in 7,520 over a refitted four-position control, or 0.15 points (−0.21 to 0.54). The result varies with scene distance. These image tests measure a local predicate.

When all five records arrive together for the cost of a single request, inspecting them at 52 ms gives 71.57% and 69.76% in A and B at ±8 mm. An implementation should first measure whether reading fewer sites actually releases a scarce resource.

= Conclusion
A delayed answer pays when it distinguishes which side of an obstacle is worth inspecting. A wider crossing range or an extra reader can remove that need. Under pooled read limits, three well-chosen commands capture almost all the benefit of a much larger set of possible requests.
#pagebreak()
#bare("References")
#set par(leading:0.6em,justify:false)
#set text(size:10.4pt)
#refitem(1,"https://github.com/Sheldon2233/DepLoom/releases/tag/v1.4")[MASHIRO MAO. DepLoom: Choosing Two Cached Depth Tiles for Deadline-Constrained Transfers. _Technical preprint_, v1.4, 2026.]
#refitem(2,"https://ijcai.org/proceedings/2009/0080.pdf")[Z. Bnaya, A. Felner, and S. E. Shimony. Canadian Traveler Problem with Remote Sensing. _IJCAI_, 2009.]
#refitem(3,"https://ijcai.org/proceedings/2018/679")[S. Choudhury, S. Srinivasa, and S. Scherer. Bayesian Active Edge Evaluation on Expensive Graphs. _IJCAI_, 2018.]
#refitem(4,"https://proceedings.mlr.press/v238/tan24a.html")[R. Tan, R. Ghuge, and V. Nagarajan. Informative Path Planning with Limited Adaptivity. _AISTATS_, PMLR 238, 4006–4014, 2024.]
#refitem(5,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-Touchdown-Guided Retrieval from Depth History for Perceptive Humanoid Locomotion. _arXiv:2609.21447_, 2026.]
#refitem(6,"https://arxiv.org/abs/1210.8400")[J. Z. Sun and V. K. Goyal. Distributed Quantization Networks. _arXiv:1210.8400_, 2012.]
#refitem(7,"https://arxiv.org/abs/1505.04202")[B. D. Boyle, J. Ren, J. M. Walsh, and S. Weber. Interactive Scalar Quantization for Distributed Resource Allocation. _arXiv:1505.04202_, 2015.]
#refitem(8,"https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3")[Google DeepMind. Franka FR3. _MuJoCo Menagerie_, model and collision geometry, revision a1fdbbd.]
#refitem(9,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez, and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
#refitem(10,"https://pubsonline.informs.org/doi/10.1287/opre.46.1.17")[A. J. Kleywegt and J. D. Papastavrou. The Dynamic and Stochastic Knapsack Problem. _Operations Research_, 46(1), 1998.]
#refitem(11,"https://doi.org/10.2307/1969503")[R. P. Dilworth. A Decomposition Theorem for Partially Ordered Sets. _Annals of Mathematics_, 51(1), 1950.]
#refitem(12,"https://optimization-online.org/2014/03/4294/")[G. A. Hanasusanto, D. Kuhn, and W. Wiesemann. K-Adaptability in Two-Stage Robust Binary Programming. _Optimization Online_, revised 2015.]
#refitem(13,"https://proceedings.mlr.press/v37/wei15.html")[K. Wei, R. Iyer, and J. Bilmes. Submodularity in Data Subset Selection and Active Learning. _ICML_, 2015.]
#refitem(14,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D Object Pose Estimation. _ECCV_, 2018.]
#refitem(15,"https://arxiv.org/abs/2203.05701")[S. Tyree et al. 6-DoF Pose Estimation of Household Objects for Robotic Manipulation: An Accessible Dataset and Benchmark. _IROS_, 2022.]
#v(9pt)
#block(inset:9pt,stroke:0.5pt+gray)[*Full paper and research materials*

#link(v15 + "/paper/DepLoom.pdf")[Full derivations, solver checks and additional experiments] #h(1fr) #link(v15 + "/signal")[Code] #h(1fr) #link(v15 + "/data/signal")[Data]  #h(1fr) #link(v15 + "/figures/editable")[Editable figures]]
