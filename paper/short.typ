#let title = "DepLoom: Choosing Two Cached Depth Tiles for Deadline-Constrained Transfers"
#let repo = "https://github.com/Sheldon2233/DepLoom"
#set document(title: title + " | Short version", author: "MASHIRO MAO", keywords: ("robotics", "active perception", "depth history retrieval", "motion planning", "value of information", "adaptive sensing", "adaptivity gap", "occlusion"))
#set text(font: "Libertinus Serif", size: 11.3pt, lang: "en")
#set par(justify: true, leading: 0.71em, spacing: 0.95em)
#let small(body) = text(size: 9pt, fill: rgb("39414a"), body)
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
 header: context [#small[DepLoom #h(1fr) Research brief   /   v1.4   /   December 2026] #v(-4pt) #line(length: 100%, stroke: 0.45pt + gray)],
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
 *MASHIRO MAO* #h(1em) #small[Independent research #h(1em) #link(repo + "/blob/v1.4/paper/DepLoom.pdf")[Full paper and proofs] #h(1em) #link(repo)[Code and data]]
]
#v(4pt)
#block(inset:(x:5mm))[
 #set text(size:10.65pt)
 #set par(leading:0.55em)
 *Abstract.* A robot can take a clear detour or look for a shortcut in cached depth. If two gaps share a moving obstacle, retrieving its tile can identify which neighbor to query even when the first reply alone cannot authorize a crossing. We compare an adaptive two-read plan with the best ordered pair selected from the preview. Both may stop early. We derive a sharp bound on the value of adapting the second address and a fast search with a checkable loss bound. On two transfer simulations the adaptive plan gains 2.49 and 2.69 percentage points in on-time completion. On a planar arm model it gains 3.68 points, or 1.73 at matched expected spending. Restricting the second request to a neighbor recovers most of the advantage. The effect depends on the available routes and the archive interface.
]
#draw(1,"fork/branch","A costly detour remains open. All five strips are masked in the current view. The earlier return at 2 directs the next request to 1 or 3. The lower branch in C gives the paired timelines in D. Both policies pay for two reads before moving. The same 235 ms operation follows each motion. The renders show hidden replay states.")
= The value of an unresolved passage
A longer path can be feasible yet leave too little time for the rest of a task. The Canadian Traveler Problem with remote sensing already captures the value of testing an uncertain shortcut.#cite(1) Robots can also retrieve past depth along a candidate motion.#cite(2,3) The difficult case in Figure 1 is that no single measurement can admit a faster path. Its value depends on the next query.

Our earlier four-visit test combined retrieval, waiting and visit order. Changing visit order first accounted for 4,764 of the 5,421 additional completions in 98,304 routes. We therefore fix the destination and ask what changes when a controller can choose the second tile after observing the first.
#pagebreak()

= How a shared obstacle directs a query
Five sliders form four gaps. A sparse preview provides an interval of possible positions for each slider. A request retrieves one earlier dense depth strip and narrows the interval using a known speed bound. To cross, both bordering intervals must leave room for the load, a 2 mm reserve and obstacle motion until the load clears. Time spent reading tightens this test. The robot can always take a detour.

== A comparison with adaptive stopping
The preview includes a deadline and the conditional distribution of each reply. Let $V_k$ be the probability of meeting the deadline if the controller starts the fastest permitted motion after $k$ requests. It includes the downstream service time. After a first request at $i$ returns $z$, the value of having $j$ available is
$ L_(i j)(z)= max{V_1(z), space bb(E)_(Z_j) V_2(z,Z_j)}. $
A fixed prefix can choose any ordered pair from the preview and may stop after receiving the first reply. The adaptive controller can also change its partner. Their optimal values for a given first request are
$ F_i=max_j bb(E)_z L_(i j)(z), quad A_i=bb(E)_z max_j L_(i j)(z). $
Maximize each over all first choices including immediate dispatch. The resulting values $F$ and $A$ coincide exactly when some adaptive-optimal first choice has a common maximizing partner across all replies of positive probability. A reply for which stopping is optimal allows every partner. Immediate dispatch also counts as a common choice.

== Two unresolved passages
For a pivot shared by two gaps whose endpoints all require a read, let $a$ and $b$ be the chances that the pivot clears the left and right sides at the second dispatch. Let $c$ be the chance of clearing both. Write $u$ and $v$ for the nonnegative improvements over stopping from querying the corresponding neighbor when that side is clear. Each includes the chance the other endpoint fails and the cost of delay. With independent replies,
$ A_i-F_i = min(a u,b v) - c min(u,v). $
A pivot is valuable when it leaves two promising alternatives on different replies. If the same neighbor always wins, the overlap term cancels the smaller expected gain.

== What limits the gain?
Adaptive acquisition and information complementarity have established formulations.#cite(4,5) Precommitted orders with adaptive stopping and graph probing provide close comparisons.#cite(6,7) Here one read concerns a single obstacle. Only the two adjacent requests can share a gap with it.

Let $B$ denote success from the preview alone at the two-read clock. For independent replies and one path per gap, $A-F <= (1-B)/2$. To see tightness, mask three tiles. The middle slider leaves only one side open, with either side equally likely. Each outer slider passes with probability $1-epsilon$. If only a shortcut meets the deadline, querying the middle first gives $1-epsilon$ against $(1-epsilon)/2$ for a fixed pair. More generally, for $B<1$ and $f=(F-B)/(1-B)$, the sharp bound on $(A-F)/(1-B)$ is $min(1-f,2f(1-f))$. The full paper gives a five-slider construction.
#pagebreak()

= Experiments
Each test compares identical previews, latency rules, motion libraries and service draws. We use a 40 ms base delay and 12 ms per serial request. The load moves 120 mm across the fixtures. Service is uniform from 0 to 240 ms in 1 ms steps. We center seven deadline offsets on the completion time of the clear fallback plus 120 ms of service. The stage has a lift. The planar FR3 model has two exterior paths. A separate condition permits lifting on the arm.

The EC² control uses cross-class edge weights for the fastest route.#cite(8) The stage panels each contain 900 layouts and 37,800 trials. The retimed arm panel contains 1,200 layouts and 25,200 trials repeated at three speed bounds. The three evaluations of a trial stay together. We integrate hidden replies and service conditional on each preview and also check sampled paired outcomes. Intervals resample whole layouts 20,000 times within mask widths.
#results(1,"Expected completion (%). All policies except the bottom two can dispatch immediately. Exactly-two policies incur identical delay and volume in every pair.",("Controller","Primary","Shifted","Planar arm"),(
 ("Preview only","40.33","40.46","40.43"),
 ("Probability gate","46.71","47.99","50.05"),
 ("Optimal fixed prefix","51.13","53.07","55.80"),
 ("Adaptive at the fixed expected allowance","52.24","54.26","57.53"),
 ("EC² first test","52.95","55.01","58.28"),
 ("Adaptive within adjacent pairs","53.56","55.70","59.34"),
 ("Adaptive","53.62","55.76","59.48"),
 ("Exactly two, fixed","48.06","50.30","52.83"),
 ("Exactly two, adaptive","51.23","53.64","57.06"),
))
#draw(2,"fork/gain","Planar arm. Panel A shows expected completion (%). Panel B shows paired differences and 95% intervals. The matched policy randomizes between plans under the fixed rule’s expected read count on each preview. EC² chooses its first query by class-edge reduction, then uses an optimal continuation.")
The arm gains 3.68 points (3.53 to 3.83) over the best fixed prefix. Sampled completions rise from 41,785 to 44,672 across 75,600 evaluations, with 3,260 wins and 373 losses. Expected reads rise from 0.820 to 0.988. Limiting the adaptive policy to the same expected spending on each preview retains 1.73 points (1.66 to 1.80). Forcing both to read twice gives 4.23 (4.07 to 4.38).
#pagebreak()
== Where the gain comes from
When the fixed policy's first choice and stop decisions are frozen, reassigning its second address changes only 19 sampled requests on the arm and adds two completions. Keeping the first choice but allowing a different stopping rule and partner adds 2.58 expected points. Choosing the first tile for that continuation adds the other 1.10. The first request has to anticipate the alternatives it creates.

In 53,174 arm evaluations, no single tile could reveal a faster crossing. These cases provided 90.07% of the aggregate gain. By contrast, the 6,097 evaluations in which the preview already certified an interior shortcut gained 0.16 points. A probability gate tuned on 6,300 development trials misses the former opportunities. A stronger rule chooses the first tile by summing the weighted clearance probabilities of adjacent pairs, then optimizes the continuation. It scores 59.19%, only 0.29 points behind full search.

In a post hoc subgroup of 27,590 evaluations, the detour has a positive but uncertain chance of success, the preview selects it and no single read can improve on it at the first clock. The gain is 5.23 points, or 2.75 at matched expected spending. Here two distant reads can certify only a route that one could already certify at the earlier clock. An adjacent second choice is therefore sufficient.
#draw(3,"fork/conditions","Expected completion gain over the best fixed prefix. Left, varying numbers of masked bands on the stage. Center, serial access on the arm. Right, larger motion libraries for both controllers. The lifting control matches slack relative to the faster fallback.")
== Fixed station order
In an exploratory simulation a part passes three independent fixtures in sequence under one deadline. Each policy replans at each station and can spend up to four reads in total, at most two per station. We integrate future previews before choosing a current action. On 120 lines per panel, expected completion rises from 44.23% to 46.32% and from 45.73% to 47.94%. The corresponding sampled gains are 2,178 and 2,308 completions in 107,520 orders per panel. With four mandatory reads assigned in advance, all six possible allocations favor adaptation on both panels.

== Search cost
Grouping replies by whether each side passes the one- and two-read checks gives at most nine groups per slider. A distant address affects a disjoint set of gaps. Its expected value is the upper envelope of three lines in the success of the delayed fallback. Prefix and suffix sweeps evaluate all first choices in $O(R+L log L)$ time for $R$ raw local replies and $L$ gaps.

Keeping the two neighbors and one distant candidate gives a linear-time alternative. A chord bound certifies exact success on 75,546 of the 75,600 arm evaluations. Exhaustive search found a positive loss in one case. An exact implementation needed a new distant ranking in only 1.60% of evaluations.
#pagebreak()

= Interpretation
A clear alternative makes the gain useful only when it consumes a meaningful share of the deadline. On the arm, allowing a fast lift reduces the gain from 3.68 points to 0.06 at equal fallback slack. Allowing every integer-millimeter crossing position in the interior corridors and adjusting the two exterior paths gives a 1.49-point gain. On the earlier four-visit task, the new decision rule changed 45,119 completions to 45,157 in 98,304 routes.

The interface also matters. A priority list chosen separately for each preview with free skips can attain the adaptive optimum under a two-read cap. It puts the optimal first tile at the head, then skips to the desired partner. A genuinely fixed prefix must buy the next tile or stop. With up to five serial reads even the fixed-prefix deficit falls to 0.20 points. An optional whole-bank fetch with one 12 ms delay reaches 63.34%. Local decoding of all five separately compressed strips took a median 0.80 ms on a recorded-depth test. The simulation delay is a controlled setting. A hardware study should measure the access contract first.

The simulations assume independent track motion, calibrated geometry and known response laws. We checked the arm offline with a rigid load in MuJoCo.#cite(9) A torque-rate audit led us to impose a common minimum stroke duration of 160 ms. The original and corrected estimates both round to a gain of 3.68 points. Real camera noise and physical tracking remain open tests.

We also removed the hard cap and limited expected purchases separately on each preview. At an allowance of one tile and a 12 ms fee, the adaptive policy reaches 53.69% against 53.04% for a fixed prefix and 51.86% for the best parallel subset. A priority list with free forward skips reaches 53.69% as well. The two-read result measures the ability to change the next purchase. A skip-enabled interface can supply that ability.

*Conclusion.* The central question is which first observation leaves a useful second choice. With two paid requests and a costly detour, a shared obstacle can direct the second request even when the first cannot permit a crossing. An adjacent-only continuation already comes within 0.14 points on the arm.

#v(4pt)
#small[#link(repo + "/blob/v1.4/paper/DepLoom.pdf")[Full preprint] #h(1em) #link(repo + "/tree/v1.4/fork")[Experiment code] #h(1em) #link(repo + "/tree/v1.4/data/fork")[Paired records] #h(1em) #link(repo + "/blob/v1.4/docs/overlap.md")[Method comparison]]
#v(7pt)
// References begin
#let refitem(k,url,body) = block(breakable:false,above:4pt,below:4pt,grid(columns:(2.25em,1fr),[\[#k\]],link(url,body)))
#text(size:15pt,weight:"bold")[References]
#v(3pt)
#set par(leading:0.42em,justify:false)
#set text(size:9.4pt)
#refitem(1,"https://ijcai.org/proceedings/2009/0080.pdf")[Z. Bnaya, A. Felner and S. E. Shimony. Canadian Traveler Problem with remote sensing. _IJCAI_, 2009.]
#refitem(2,"https://doi.org/10.1109/ICRA.2018.8463195")[P. R. Florence et al. NanoMap: Fast, uncertainty-aware proximity queries with lazy search over local 3D data. _ICRA_, 2018.]
#refitem(3,"https://arxiv.org/abs/2609.21447")[T. Dong et al. FootQuery: Future-touchdown-guided retrieval from depth history for perceptive humanoid locomotion. arXiv:2609.21447, 2026.]
#refitem(4,"https://arxiv.org/abs/1401.3474")[A. Krause and C. Guestrin. Optimal value of information in graphical models. _JAIR_ 35, 557–591, 2009.]
#refitem(5,"https://arxiv.org/abs/1703.08636")[Y. Chen and B. Waggoner. Informational substitutes. _FOCS_, 2016. Full version arXiv:1703.08636.]
#refitem(6,"https://arxiv.org/abs/1911.01632")[S. Chawla et al. Pandora’s box with correlations: Learning and approximation. arXiv:1911.01632, 2019.]
#refitem(7,"https://arxiv.org/abs/2606.09729")[A. Gupta, B. Moseley and R. Zhou. Bayesian probing on graphs. arXiv:2606.09729, 2026.]
#refitem(8,"https://proceedings.neurips.cc/paper/2010/hash/1e6e0a04d20f50967c64dac2d639a577-Abstract.html")[D. Golovin, A. Krause and D. Ray. Near-optimal Bayesian active learning with noisy observations. _NeurIPS_, 2010.]
#refitem(9,"https://doi.org/10.1109/IROS.2012.6386109")[E. Todorov, T. Erez and Y. Tassa. MuJoCo: A physics engine for model-based control. _IROS_, 2012.]
