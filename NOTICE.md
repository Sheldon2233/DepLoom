# Provenance and credits

MASHIRO MAO · DepLoom · December 2026

The research artifact accompanies the [technical preprint](paper/DepLoom.pdf). It is an independent public release. Generative AI assisted coding, analysis and manuscript preparation. The manuscript links to the original publications for the related methods.

## Query selection, precision and pooled reads

The v1.5 [code](signal/README.md) and [numerical results](data/signal/README.md) use procedural transfer fixtures and archived arm helpers from v1.4. The [diagram sources](figures/editable/) and [vector plots](figures/signal/) include three simulated views rendered from the pinned FR3 model with [trace.py](signal/trace.py). The archive includes no robot meshes, recorded images, access credentials or model weights. The small numerical training file contains continuation values calculated from synthetic Grid A previews.

The recorded-depth analysis samples the TUD-L frames described below. A second evaluation uses disjoint clips and reuses the development frames. The external camera study uses the [HOPE dataset](https://github.com/swtyree/hope-dataset) from S. Tyree et al., [6-DoF Pose Estimation of Household Objects for Robotic Manipulation: An Accessible Dataset and Benchmark](https://arxiv.org/abs/2203.05701), IROS 2022, via the [BOP RealSense test split](https://huggingface.co/datasets/bop-benchmark/hope/tree/ddd0a26ca3460085e93b648748160fb25e4b5566). The analysis resizes depth frames, samples horizontal strips and reports aggregate window counts. The near-range variant changes the depth scale. The [BOP dataset page](https://bop.felk.cvut.cz/datasets/) lists both collections under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). To the extent that the numerical image results in data/signal constitute adapted material, they are provided under those same terms.

## Two-request transfer study

The v1.4 [experiments](fork/README.md) generate rail histories, masks and service times procedurally. The [figures](figures/fork/) use numerical results and [MuJoCo renders](fork/visual.py) of three selected simulated histories. The FR3 chain, geometry and source revision are specified in the [arm audit](fork/links.py). The additional tool and payload are geometric proxies. The repository contains no Menagerie meshes. [Planner](fork/bank.hpp), [verification](fork/check.py) and [plotting](fork/figures.py) code accompany the article. The bibliographic and technical comparisons link to the original publications and upstream repositories.

The [local access timings](data/fork/storage-summary.csv) and [second run](data/fork/repeat/storage-summary.csv) used the same 576 TUD-L frames documented below. The supplied measurements describe local processing cost. Archive content is external. The slider simulations have independent, generated observations.

## Earlier simulations

The illustrated scenes use [MuJoCo](https://doi.org/10.1109/IROS.2012.6386109). The arm and gripper visuals are based on the [Franka FR3](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3) and [Franka Emika Panda](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_emika_panda) models from Google DeepMind's MuJoCo Menagerie. The upstream model directories carry their licenses and credits. The scene adds prescribed poses, a fixed grasp, a moving obstacle rail, task objects and cameras. The cup and bowl use cylindrical proxies. The carton distances use box geometry.

The release contains rendered illustrations and a silent replay video, exported cup motion and ray visibility, and numerical replay code. It omits the third-party meshes and simulator installation. The saved inputs define the starting point for reproduction. The images illustrate geometry rather than supplying the selector with extra observations.

The earlier planar scenes use elementary shapes specified directly in [make_plane.py](study/make_plane.py). The older selection diagram reuses the original MuJoCo rail render embedded in the editable selection drawing. Counts and response bars use the observation for mask 68. The render illustrates the geometry independently of the mask.

For the v1.3 four-visit experiments, [route_masks.py](study/route_masks.py) generates the ray masks. [route.py](study/route.py) supplies prescribed kinematics and a clearance check. The two timelines in the [order diagram](figures/order.svg) follow one matched simulated development case. The trajectory examples, plots and aggregate task tables are generated from this study. The route experiments use no third-party robot mesh or recorded human motion.

## Recorded depths

The TUD-L (TU Dresden Light) evaluation used data credited to T. Hodaň, F. Michel and colleagues in [BOP: Benchmark for 6D Object Pose Estimation](https://arxiv.org/abs/1808.08319), ECCV 2018. See the [official dataset list](https://bop.felk.cvut.cz/datasets/) and the [versioned archive](https://huggingface.co/datasets/bop-benchmark/tudl/tree/6527f7d4b25d3e2e8dec84529284d9797b15f7b5). TUD-L is listed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We sampled depth frames and compared model projections under the supplied poses and artificial translations. Raw images, meshes and pose annotations are external. The public numerical outputs of this analysis are sensor.csv, temporal.csv and track_counts.csv in data/study. To the extent these data constitute adapted material, they are provided under the same CC BY-SA 4.0 terms.

## Status and use

The preprint reports replay, simulation, local CPU timing and a recorded-depth consistency test. The code operates on data and has no hardware interface. This release supplies no separate public license for the original materials. Upstream works retain their respective terms. For reuse requests, contact the maintainer through [GitHub](https://github.com/Sheldon2233/DepLoom/issues).
