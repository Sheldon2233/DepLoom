# Provenance and credits

MASHIRO MAO · DepLoom · December 2026

The research artifact accompanies the [technical preprint](paper/DepLoom.pdf). It is an independent public release. Generative AI assisted coding, analysis and manuscript preparation. The manuscript links to the original publications for the related methods.

## Simulation

The illustrated scenes use [MuJoCo](https://doi.org/10.1109/IROS.2012.6386109). The arm and gripper visuals are based on the [Franka FR3](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3) and [Franka Emika Panda](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_emika_panda) models from Google DeepMind's MuJoCo Menagerie. The upstream model directories carry their licenses and credits. The scene adds prescribed poses, a fixed grasp, a moving obstacle rail, task objects and cameras. The cup and bowl use cylindrical proxies. The carton distances use box geometry.

The release contains rendered illustrations and a silent replay video, exported cup motion and ray visibility, and numerical replay code. It omits the third-party meshes and simulator installation. The saved inputs define the starting point for reproduction. The images illustrate geometry rather than supplying the selector with extra observations.

## Status and use

The preprint reports offline simulation experiments. The code operates on data and has no hardware interface. This release supplies no separate public license for the original materials. Upstream works retain their respective terms. For reuse requests, contact the maintainer through [GitHub](https://github.com/Sheldon2233/DepLoom/issues).
