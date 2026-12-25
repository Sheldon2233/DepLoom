#let title = "DepLoom: Selecting One Cached Depth Tile Under Occlusion"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#set document(title:title+" | Short version",author:"MASHIRO MAO",keywords:("robotics","active perception","depth retrieval"))
#set text(font:"Libertinus Serif",size:11.2pt,lang:"en")
#set page(paper:"a4",margin:(x:21mm,top:20mm,bottom:19mm),
 header: [#text(size:9pt,fill:rgb("384958"))[DepLoom #h(1fr) Short version  /  v1.2  /  December 2026] #v(-5pt) #line(length:100%,stroke:0.4pt+gray)],
 footer: context [#text(size:9pt,fill:rgb("384958"))[#link(repo+"/tree/v1.2")[github.com/Sheldon2233/DepLoom] #h(1fr) #counter(page).display("1 / 1",both:true)]])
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
 #text(size:9.6pt)[Self-published technical preprint  ·  #link(repo+"/blob/v1.2/paper/DepLoom.pdf")[Full paper and proofs]  ·  #link(repo+"/tree/v1.2/study")[Reproduction package]]
]
#block(inset:(x:9pt))[
 *Abstract.* Which historical depth tile should a robot read when its wrist hides a moving obstacle? We convert the set of dispatch times that pass a clearance check into a payoff for each possible response. Forward and backward passes on a motion graph compute the gain a controller can expect from a tile and its largest loss to the best address for the actual history. The calculation agrees with enumeration on 65,487 candidate addresses. On a planar replay, expected-gain selection recovers 86.10% of waits that a full archive can resolve, compared with 76.09% for per-ray coverage. At the same read count it recovers 84.90%. In a four-visit task that advantage shrinks to seven additional completions out of 3,072 under persistent motion and disappears under uniform transitions. Read cost and the option to wait determine how much the single-step improvement matters.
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
On the plane, per-ray coverage and the mean under the same read trigger each trigger 2,439,467 reads. The latter gains 8.81 percentage points (pp), with a central 95% range of 7.53 to 11.04 pp across 20,000 paired resamples of 24 camera blocks. The unrestricted mean adds 85,533 reads and reaches 86.10% of 18,431,921 recoverable waits. It resolves 37.16% of all excess waits. Even the complete archive resolves only 43.15%.

#fig(2,"gap","Per-ray recoveries plus four sources of missed requests. A better ranking and read gate can recover the green segment. The blue-gray segment would require knowing the actual past to select an address. Gold requires combining addresses. Sharing one address across requests costs less than 0.02 pp here.")

If either direction at 60 ms suffices, the full archive defines overlapping admissible regions. In the 112 planar groups with overlap, the first DIRECT test recovers 91.59% of 176,157 waits. Maximizing the chance that a single common direction passes recovers 95.59%. This comparison concerns the first test. The full sequential policy has a different budget.

*Bounded errors.* Suppose one historical bit may flip. Two clean patterns can then produce the same reading exactly when they differ in at most two bits.#cite(8) Replacing each predicted deadline by the smallest one in that neighborhood counts requests that pass for every possible reading. With a common one-error verifier, the address optimized for clean returns guarantees 24.17% planar recovery. Optimizing the guarantee raises it to 25.43% while clean recovery falls from 50.27% to 48.89%.

#pagebreak()
= Retrieval cost and repeated motion
For a planar group of 6,136 compatible histories, mean and worst-loss scoring takes 0.872 ms on a Core i9-13900H, compared with 15.60 ms by explicit enumeration. Both methods receive predicted codes. For the mean alone, an index that stores pattern counts by terminal state needs only 39 µs per query across 24 reference groups (median), after 5.95 ms of setup. Over 184 simulated histories, online mean selection, decompression and verification together take a median 0.575 ms against 2.697 ms to decode and filter all bands. On uncompressed arrays the ordering reverses, with 0.261 ms for one and 0.041 ms for all. Geometry and predicted codes are resident in both tests.

We also evaluate a four-visit kinematic task on 12 new camera positions. The tool must alternate between two targets and return to rest each time within a total of 1,920 ms. Waiting uses 80 ms. An excursion consumes 320 ms including delay. A decision starts at 40 ms with an assumed 2 ms per transaction. This is a separate sensitivity experiment. Each motion model supplies the same 3,072 disturbances to every method. Under persistence the disk repeats its last nonzero displacement with probability 0.8 when feasible. In the two-read comparisons, both policies can stop after the first observation. Only the adaptive policy can change the second address in response to the first.

#tab(2,"Completed tasks and retrospective tile counts at 2 ms. The streaming filter consumes every exposure as it arrives. Its continuous processing cost is outside the tile count.",
 ("Rule","Uniform","Reads","Persistent","Reads"),(
 ("Per ray","869","6,425","1,204","6,585"),
 ("Mean, same gate","869","6,373","1,200","6,595"),
 ("Mean","869","11,747","1,211","10,024"),
 ("Fixed pair, early stop","869","19,618","1,222","16,898"),
 ("Adaptive, up to two","871","20,745","1,227","17,230"),
 ("Stream","881","0","1,291","0"),
 ))
Under persistence the mean gains 0.23 pp over per-ray coverage. The central 95% range across paired camera resamples spans −0.07 to 0.59 pp. Holding the trigger fixed reverses the sign. An adaptive second read gains 0.75 pp over per-ray coverage, but adds only five tasks beyond an early stop with fixed addresses. The strongest route result comes from continuously propagating the feasible set.

*Implication.* The graph quantifies the price of choosing an address with incomplete information. Its practical value depends on access costs, how often the controller can wait and the reliability of the observation model. In 96 four-frame TUD-L clips,#cite(9) strict 10 mm depth consistency retains six annotated tracks. A mismatch threshold calibrated on disjoint clips of other objects retains 95. Only 54 clips retain the reference alone among nine candidates. This sensor test uses annotated poses. A robot evaluation requires independent clearance observations.

#v(3pt)
#text(size:12pt,weight:"bold")[Selected references]
#set text(size:9.3pt)
#set par(leading:.39em,spacing:.45em,justify:false)
#let refitem(k,url,body)=block(above:3.4pt,below:3.4pt,grid(columns:(2em,1fr),[\[#k\]],link(url,body)))
#refitem(1,"https://doi.org/10.1109/ICRA.2018.8463195")[P. R. Florence et al. NanoMap: Fast, uncertainty-aware proximity queries with lazy search over local 3D data. _ICRA_, 2018.]
#refitem(2,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-touchdown-guided retrieval from depth history for perceptive humanoid locomotion. arXiv:2609.21447, 2026.]
#refitem(3,"https://arxiv.org/abs/2611.23030")[H. P. Cong et al. Check your blind spots: Decision-guided perception by probing the planner with hypothetical objects. arXiv:2611.23030, 2026.]
#refitem(4,"https://arxiv.org/abs/1401.3474")[A. Krause and C. Guestrin. Optimal value of information in graphical models. _JAIR_ 35, 557–591, 2009.]
#refitem(5,"https://doi.org/10.1109/18.910572")[F. R. Kschischang, B. J. Frey and H.-A. Loeliger. Factor graphs and the sum-product algorithm. _IEEE Transactions on Information Theory_ 47(2), 498–519, 2001.]
#refitem(6,"https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html")[D. Golovin, A. Krause and D. Ray. Near-optimal Bayesian active learning with noisy observations. _NeurIPS_, 2010.]
#refitem(7,"https://doi.org/10.1609/aaai.v29i1.9694")[Y. Chen et al. Submodular surrogates for value of information. _AAAI_, 2015.]
#refitem(8,"https://doi.org/10.1002/j.1538-7305.1950.tb00463.x")[R. W. Hamming. Error detecting and error correcting codes. _Bell System Technical Journal_ 29(2), 147–160, 1950.]
#refitem(9,"https://arxiv.org/abs/1808.08319")[T. Hodaň et al. BOP: Benchmark for 6D object pose estimation. _ECCV_, 2018.]
#v(2pt)
#text(size:9pt)[*Disclosure.* Generative AI assisted with coding, analysis and manuscript preparation.]
