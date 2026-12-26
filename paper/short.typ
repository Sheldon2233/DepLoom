#let title = "DepLoom: Selecting One Cached Depth Tile Under Occlusion"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#set document(title:title+" | Short version",author:"MASHIRO MAO",keywords:("robotics","active perception","depth retrieval"))
#set text(font:"Libertinus Serif",size:11.2pt,lang:"en")
#set page(paper:"a4",margin:(x:21mm,top:20mm,bottom:19mm),
 header: [#text(size:9pt,fill:rgb("384958"))[DepLoom #h(1fr) Short version  /  v1.3  /  December 2026] #v(-5pt) #line(length:100%,stroke:0.4pt+gray)],
 footer: context [#text(size:9pt,fill:rgb("384958"))[#link(repo+"/tree/v1.3")[github.com/Sheldon2233/DepLoom] #h(1fr) #counter(page).display("1 / 1",both:true)]])
#set par(justify:true,leading:.69em,spacing:.78em)
#set heading(numbering:"1.1")
#show heading.where(level:1): it=>block(above:11pt,below:7pt,text(size:14pt,weight:"bold")[#counter(heading).display() #h(0.4em) #it.body])
#let cite(..ks) = super(typographic:false,size:.73em,"["+ks.pos().map(str).join(", ")+"]")
#let fig(n,id,caption)=block(above:9pt,below:9pt,breakable:false)[
  #image("../figures/"+id+".svg",width:100%,alt:caption)
  #v(-2pt)
  #set par(leading:.38em)
  #text(size:9.4pt)[*Figure #n.* #caption]
]
#let tab(n,cap,header,rows)=block(above:9pt,below:8pt,breakable:false)[
 #text(size:9.5pt)[*Table #n.* #cap]
 #v(-2pt)
 #set text(size:10pt)
 #table(columns:(1fr,)+((auto,)*(header.len()-1)),align:(x,y)=>if x==0 {left} else {right},stroke:none,inset:(x:4pt,y:3pt),
 table.hline(stroke:.8pt),..header.map(x=>strong(x)),table.hline(stroke:.4pt),..rows.flatten(),table.hline(stroke:.8pt))
]
#align(center)[
 #text(weight:"bold",size:20pt)[DepLoom: Selecting One Cached Depth Tile \ Under Occlusion]
 #v(3pt)
 #text(size:12pt)[MASHIRO MAO]
 #v(-2pt)
 #text(size:9.6pt)[Self-published technical preprint  ·  #link(repo+"/blob/v1.3/paper/DepLoom.pdf")[Full paper and proofs]  ·  #link(repo+"/tree/v1.3/study")[Reproduction package]]
]
#block(inset:(x:9pt))[
 *Abstract.* A robot can inspect a cached depth tile when its wrist hides a moving obstacle. We score each tile by the clearance decisions its possible responses would change. A graph calculation agrees with enumeration on 65,487 addresses. For an equal number of reads, a planar replay gains 8.81 percentage points in recovery of resolvable waits. The gain nearly disappears in a fixed sequence of visits. We then compare waiting, reading and executing under a common deadline. When each of two rounds allows either target first, the joint policy completes 45.84% of 98,304 simulated routes, versus 40.33% for an immediate rule. The same action planner with separate acquisition reaches 45.56%. Planning the order explains most of the difference. Choosing one candidate before evaluating its future value matches the full policy’s completion count.
]
#fig(1,"choice","The MuJoCo inset illustrates the task. Green segments mark compatible bowl positions. Visible rays are colored. Two tiles tie in position coverage. Separate replays on the same history show an all-background return and a single hit (filled cell). The tile with higher mean gain can still require waiting.")
= The decision before a read
A visible ray may admit a response that excludes the last blocking obstacle position. A position count gives a rare response as much credit as a frequent one. In Figure 1 the older tile adds 41 passing requests on 3,843 histories. The newer tile adds 41 on 3,321 histories and 55 on 315. This is enough to rank the two tiles before seeing the stored measurements.

Historical projection is established in robot navigation,#cite(1) and FootQuery retrieves previously visible terrain using predicted foot placement.#cite(2) Decision-guided perception also allocates computation by testing how hypothetical objects would affect a planner.#cite(3) We study a different access constraint. Headers expose geometry and past visibility, while each transfer reveals one tile's target measurements. The method solves a specific value-of-information problem#cite(4) and identifies the resulting limit on one-step recovery.

#pagebreak()

= A payoff for each predicted response
A history $omega=(v_0,dots,v_T)$ is a path through successive layers of a motion graph. Every edge satisfies the displacement bound, and the last vertex must match the current observation. Let $Omega$ contain all such paths. A live vertex lies on at least one of them. A historical address $q$ at layer $t_q$ maps a state $v$ to a predicted vector $z_q (v)$ of visible hit and background bits. Before selection, only this mapping and the current observation are known.

A request $(i,h)$ is a motion and a dispatch delay. Obstacle reachability expands with delay, so passing times form a prefix of the integer window $40,dots,80$ ms. The first failing time is $c_i (x)$ at terminal state $x$, with 81 if all times pass. Write $b_i$ for its minimum over compatible terminals. For response $z$, let $d_i (q,z)$ be the minimum over histories predicting that response. An actual read permits motion only if the surviving set is nonempty and $h<d_i (q,z)$. The gain in authorized requests at a live vertex is
$ g_q (v) = sum_i (d_i (q,z_q (v))-b_i). $
The verifier uses the complete observed pattern in all comparisons. Unexpected patterns trigger a wait.

*Mean gain.* Compute prefix counts $a(v)$ forward, and compatible suffix counts $s(v)$ and minimum reachable deadlines backward. Taking the minimum of these deadlines over all live vertices sharing code $z$ yields $d_i (q,z)$. Every prefix and feasible suffix at $v$ can be joined. Thus $a(v)s(v)$ is the number of histories through that vertex. With uniform path weights and $L_t$ the live vertices in layer $t$, the expected gain is
$ mu_q=1/M sum_(v in L_(t_q)) a(v)s(v)g_q (v), quad M=abs(Omega). $
DepLoom v1.1 computed this objective by enumeration as a reference. The graph removes the need to list the histories.

*Worst loss.* For each history define $H(omega)$ as the largest gain among addresses with their ordinary post-read checks. A controller that has yet to read the archive may have to commit to an address that loses on this history. Let $m(v)$ be the largest gain for an address at the layer of $v$, or zero for an empty layer. Propagate the largest $m$ attainable along a prefix ending at $v$ and a suffix beginning there, giving $P(v)$ and $S(v)$. The worst loss of the fixed choice is
$ R_q=max_(v in L_(t_q)) (max(P(v),S(v))-g_q (v)). $
The gain of $q$ is fixed at $v$. Any attaining prefix can be extended along a feasible suffix, and conversely. This proves exactness. With known pattern codes, all means and losses take $O(K(|V|+|E|+sum_q |V_(t_q)|))$ arithmetic operations for $K$ motions. The passes specialize familiar graph inference techniques.#cite(5)

An address with $R_q=0$ wins under every distribution on the same paths with verifier support fixed. On the plane such an address exists in 3,492 of 5,599 groups with a positive one-tile gain. Those groups contain only 35.73% of active histories. The largest observation groups often admit several competing addresses.

*Stability under changes in motion.* Mix a fraction $rho$ of an arbitrary distribution into the uniform prior. For a nominal winner $w$, set $Delta_q=mu_w-mu_q$ and $D_q=max_(omega in Omega) (g_q-g_w)$. A competitor with $D_q>0$ can tie at $rho=Delta_q/(Delta_q+D_q)$ by assigning the added mass to a history attaining $D_q$. Propagating the minimum compatible gain of $w$ to every competing vertex gives all thresholds in one more pair of passes. In Figure 1 the newer tile can tie with a shift of just 1.16% of the prior mass.

#pagebreak()

= Information limits under a single read
We compare two sets of 128 synthetic visibility masks over the same bowl motion, 1,920 camera and target conditions with approaching cartons, and 288 planar configurations. In the planar experiment, a load of radius 19 mm moves 18 mm forward and 22 mm laterally in 120 ms. The obstacle is a disk of radius 22 mm. We check 1 ms samples with a 2 mm reserve and allow obstacle motion up to 0.10 mm/ms. A lattice of 210 positions over four exposures 40 ms apart gives 21,262 possible histories per configuration. MuJoCo rays determine top-face hits and wrist occlusion.

One address serves the delay window and both directions, except for cartons where the side is known. Recovery divides the additional requests a tile clears by the additional requests the entire archive clears, both relative to the current view. Per-ray coverage counts possible current positions for which a ray outcome could exclude every blocker. Joint coverage does so for complete patterns. EC²#cite(6) and DIRECT#cite(7) each choose only the first test, with full-archive deadline vectors as class labels. The graph agrees with explicit enumeration on every address.

#tab(1,"Recovery (%) under a one-tile cap. The mean rule optimizes this metric under the replay’s uniform history weights. Grouping the same histories by explicit enumeration gives exactly the same rates.",
 ("Rule","Bowl 1","Bowl 2","Cartons","Plane"),(
 ("Per ray","58.07","59.57","94.99","76.09"),
 ("Joint patterns","58.86","60.90","94.99","78.92"),
 ("EC²","54.93","57.70","96.16","73.07"),
 ("DIRECT","54.32","56.91","96.16","72.75"),
 ("Mean with per-ray gate","60.10","62.29","96.61","84.90"),
 ("Mean","60.10","62.29","96.61","86.10"),
 ))
On the plane, per-ray coverage and the mean make 2,439,467 reads apiece under the same trigger. The latter gains 8.81 percentage points (pp), with a central 95% range of 7.53 to 11.04 pp across 20,000 paired resamples of 24 camera blocks. The unrestricted mean adds 85,533 reads and reaches 86.10% of 18,431,921 recoverable waits. It resolves 37.16% of all excess waits. Even the complete archive resolves only 43.15%.

#fig(2,"gap","Per-ray recoveries plus four sources of missed requests. A better ranking and read gate can recover the green segment. The blue-gray segment would require knowing the actual past to select an address. Gold requires combining addresses. Sharing one address across requests costs less than 0.02 pp here.")

If either direction at 60 ms suffices, the full archive defines overlapping admissible regions. In the 112 planar groups with overlap, the first DIRECT test recovers 91.59% of 176,157 waits. Maximizing the chance that a single common direction passes recovers 95.59%. This comparison concerns the first test. The full sequential policy has a different budget.

*Bounded errors.* Suppose one historical bit may flip. Two clean patterns can then produce the same reading exactly when they differ in at most two bits.#cite(8) Replacing each predicted deadline by the smallest one in that neighborhood counts requests that pass for every possible reading. With a common one-error verifier, the address optimized for clean returns guarantees 24.17% planar recovery. Optimizing the guarantee raises it to 25.43% while clean recovery falls from 50.27% to 48.89%.

#pagebreak()

= From a single read to four visits
A route requires four visits with a return to rest after each. A visit takes 320 ms including dispatch and dwell. The 1,920 ms deadline permits eight 80 ms waits. A free decision can dispatch at 40 ms. Reading one tile moves dispatch to 42 ms. Each accepted command must pass for every feasible obstacle center at its actual delay. The kinematic simulation checks clearance every millisecond.

*Fixed order.* With the targets alternating in a prescribed sequence, the original mean and per-ray rules issue identical schedules on 3,002 of 3,072 persistent-motion paths. Of the other 70, both miss 45 and both finish ten. The mean wins 11 and loses four, a gain of 0.23 pp. With the per-ray read trigger the mean loses four completions on balance. The 8.81 pp in Section 3 counts individual recoverable requests, including many delays per observation. The route has a single required direction, a specific service time and a chance to wait for another view.

*Two rounds.* Now each round requires A and B in either order. Every policy can choose the first side. The remaining time, feasible histories from current and paid evidence, and number of available reads define a decision state. Under the shared prediction model, $F(I,a)$ is the probability of completing all visits after action $a$ followed by a policy that uses only free observations. This use of a common continuation follows rollout planning.#cite(10)

#fig(3,"order","A paired development example. When A is available, a tile from 40 ms earlier reveals that B is also available. Taking B first leaves time for A, whereas the reverse order misses the deadline.")

*Query rule.* Compare the best free action, including a wait, with reading a tile and then taking the best action for the measured response. Consider only tiles with some chance of certifying a new direction. Buy the best one if its estimated completion gain exceeds 0.01, a threshold set during development. Update the feasible histories with the measured tile and replan at the next decision. The continuation model mixes uniform and persistent motion equally before conditioning on compatible local paths. It never sees the realized disturbance law.

#pagebreak()

= Matched completion results
Each of two panels contains 49,152 trials over 12 camera positions, two approaches, two sampling phases and two motion laws. The second panel changes the camera centers. All policies share the disturbances, geometry and two-read limit per route. In fixed order, retaining evidence and forecasting completion gives 34,759 successes across both panels. Immediate release with the same memory and prior gives 34,752. Even a scheduler that sees the entire disturbance in advance completes at most 35,240 under the same observation and clearance requirements.

#tab(2,"Each round allows either visit first. The panels have equal weight. Reads count paid historical tiles. Every controller must complete both rounds.",
 ("Rule","New paths","New cameras","All reads","Success"),(
 ("Immediate without reads","18,327","19,458","0","38.44%"),
 ("Immediate","19,339","20,307","46,527","40.33%"),
 ("Plan order","21,731","22,679","44,342","45.18%"),
 ("Plan without reads","20,867","22,035","0","43.64%"),
 ("Separate","21,905","22,885","43,599","45.56%"),
 ("Read only if blocked","21,930","22,893","27,821","45.60%"),
 ("Screen one","22,031","23,036","33,496","45.84%"),
 ("Joint","22,029","23,038","33,834","45.84%"),
 ))
Immediate release takes the first available side. Plan order compares feasible sides by their continuation values. Separate also permits a deliberate wait, but still reads only if blocked, ranking by the probability of immediate release. Joint gains 0.252 pp (95% camera bootstrap interval 0.167 to 0.338) and 0.311 pp (0.216 to 0.425) over Separate with 22.4% fewer reads. Of the 277 net gains, 223 occur on routes where the first difference is reading while a visit is available. Screen one evaluates only the most likely candidate to open a direction and matches Joint in aggregate. Access to history adds 2.20 pp with planning and 1.89 pp with immediate release.

*Scope.* The measurements assume exact simulated labels. Strict depth agreement retains six annotated tracks in 96 four-frame clips from TUD-L.#cite(9) A calibrated rule retains 95. At 40 ms of extra delay, Joint gains just 32 completions over Separate. With 2 ms of delay and a uniform-only forecast it loses 97. Hardware evaluation requires measured latency and calibration.

#text(size:12pt,weight:"bold")[Selected references]
#set text(size:9.3pt)
#set par(leading:.39em,spacing:.45em,justify:false)
#let refitem(k,url,body)=block(above:5pt,below:5pt,grid(columns:(2em,1fr),[\[#k\]],link(url,body)))
#refitem(1,"https://doi.org/10.1109/ICRA.2018.8463195")[P. R. Florence et al. NanoMap: Fast, uncertainty-aware proximity queries with lazy search over local 3D data. _ICRA_, 2018.]
#refitem(2,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-touchdown-guided retrieval from depth history for perceptive humanoid locomotion. arXiv:2609.21447, 2026.]
#refitem(3,"https://arxiv.org/abs/2611.23030")[H. P. Cong et al. Check your blind spots: Decision-guided perception by probing the planner with hypothetical objects. arXiv:2611.23030, 2026.]
#refitem(4,"https://arxiv.org/abs/1401.3474")[A. Krause and C. Guestrin. Optimal value of information in graphical models. _JAIR_ 35, 557–591, 2009.]
#refitem(5,"https://doi.org/10.1109/18.910572")[F. R. Kschischang, B. J. Frey and H.-A. Loeliger. Factor graphs and the sum-product algorithm. _IEEE Transactions on Information Theory_ 47(2), 498–519, 2001.]
#refitem(6,"https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html")[D. Golovin, A. Krause and D. Ray. Near-optimal Bayesian active learning with noisy observations. _NeurIPS_, 2010.]
#refitem(7,"https://doi.org/10.1609/aaai.v29i1.9694")[Y. Chen et al. Submodular surrogates for value of information. _AAAI_, 2015.]
#refitem(8,"https://doi.org/10.1002/j.1538-7305.1950.tb00463.x")[R. W. Hamming. Error detecting and error correcting codes. _Bell System Technical Journal_ 29(2), 147–160, 1950.]
#refitem(9,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D object pose estimation. _ECCV_, 2018.]
#refitem(10,"https://doi.org/10.1109/LRA.2020.2978451")[S. Bhattacharya, S. Badyal, T. Wheeler, S. Gil and D. Bertsekas. Reinforcement learning for POMDP: Partitioned rollout and policy iteration with application to autonomous sequential repair problems. _IEEE Robotics and Automation Letters_ 5(3), 3967–3974, 2020.]
#v(5pt)
#text(size:9pt)[*Disclosure.* Generative AI assisted with coding, analysis and manuscript preparation.]
