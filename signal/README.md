# Reproducing DepLoom v1.5

[Short paper](../paper/DepLoom-Short.pdf) · [Full paper](../paper/DepLoom.pdf) · [Results by table](../data/signal/README.md) · [Method comparison](../docs/overlap.md)

Run the commands from the repository root. The release uses CPython 3.12, NumPy 2.5.5, Pillow 13.0.0, MuJoCo 3.3.7 and Typst 0.15.1. The C++17 programs were built with Zig 0.14.1 as a C++ driver at `-O3`. Leave Python assertions enabled. The scripts import established arm, fixture and statistics helpers from [fork](../fork/) by path. Keep both directories in place.

## 1. Verify the distributed results

```bash
python -m pip install -r fork/requirements.txt
python -m unittest discover -s signal -p "test_*.py"
python signal/verify.py
```

These checks need no source images, hardware, C++ compiler or network. They recalculate paired summaries from the distributed blocks and tapes, check path samples and verify the enumeration counts. The full solver checks are a separate stage below. Array comparisons use the numeric tolerances in [verify.py](verify.py).

## 2. Rebuild the held-out comparison

```bash
python signal/reproduce.py ../deploom-e --stage e --cxx c++ --workers 4
```

With Zig, replace `--cxx c++` by `--cxx zig` or the absolute path of the Zig executable. For GCC use `--cxx g++`. The driver calls the compiler and Python directly. Choose a new scratch folder outside this repository. All compiled and intermediate files remain there.

This run builds the list and command solvers and the independent enumerator. It reconstructs 1,200 layout tuples and 25,200 transfers in E. The policies use the two Grid A continuation tables in [training.npz](../data/signal/training.npz). The comparison with future public previews zeros the hidden ranks and downstream service draws. The online solvers use a backward pass to evaluate all credit states, then take the decisions in arrival order. Their choice functions receive only current public data, remaining credits and the training table. The script compares the regenerated arrays against the published results in [deadlines](../data/signal/deadlines/).

To check the same four-command decisions in a strictly forward loop and obtain CPU timings, run the following after stage e. On Windows append `.exe` to the two executable paths when passing them to Python.

```bash
python signal/reproduce.py ../deploom-e --stage build --cxx c++
python signal/forward.py ../deploom-e/result/deadlines ../deploom-e/bin/forward data/signal/training.npz
python signal/command_example.py ../deploom-e/result/deadlines ../deploom-e/bin/command_example data/signal/training.npz
```

The example fixes the same balance and horizon for both competitors. Inspect `example.csv` for the lookup table mapping each possible rank to the follow-up request. The figure uses the path and clock from the sampled rank.

## 3. Rebuild the full study

Use a different scratch directory with several GB free. Keep it between stages. Each line assumes earlier stages succeeded. The larger enumerations can take hours. The driver sets BLAS and OpenMP thread counts to one in its child processes. The worker option controls independent solver jobs. Numerical ties and wall times may change with hardware and compiler.

```bash
python signal/reproduce.py ../deploom-full --stage build --cxx c++
python signal/reproduce.py ../deploom-full --stage oracles
python signal/reproduce.py ../deploom-full --stage base
python signal/reproduce.py ../deploom-full --stage methods
python signal/reproduce.py ../deploom-full --stage pools
python signal/reproduce.py ../deploom-full --stage records
python signal/reproduce.py ../deploom-full --stage orders
python signal/reproduce.py ../deploom-full --stage dynamics --xml ../franka_fr3/fr3.xml --mesh ../franka_fr3/assets
python signal/reproduce.py ../deploom-full --stage depth --tudl ../camera/tudl_576.zip --repeat ../camera/tudl_repeat.zip --hope ../camera/hope_test_realsense.zip
python signal/reproduce.py ../deploom-full --stage profile
python signal/reproduce.py ../deploom-full --stage verify
```

Use `--stage all` with the compiler and all five input paths to run that sequence in one process. Stages write summaries to `result/` and solver intermediates to sibling directories. The last stage uses `verify.py --data` on the new summaries. The profile stage measures the local machine. A change in timing may also change the deadline fallback table.

| Stage | Contents |
|:--|:--|
| build, oracles | C++ build, independent enumeration, short-horizon recursion checks |
| base | Nominal and guarded geometry, reply allocations, stopping, prefix messages, partial returns, comparison with earlier motion tables |
| methods | Parallel and serial scheduling, feedback cost, perturbations, three readers, widths, rail limits, examples |
| pools | Three-bit policies with conditional, mean and integer read limits, fitted continuation values, balanced control |
| records | All parallel subsets, optional second full record, fixed and contingent partners, matched spending, D |
| orders | Prefix orders and sets in two rounds, B, D and E with both training tables |
| dynamics | Servo trajectories and merged sampled clearances for both loads |
| depth | TUD-L first and repeated clips, HOPE full-frame and aspect-preserving transfers |
| profile, verify | Processor measurements, ordered forward decisions, matched example, checks of regenerated results |

### External inputs

- **Robot.** Use the [pinned FR3 model](https://github.com/google-deepmind/mujoco_menagerie/tree/a1fdbbd299fac0ac63c22b273f7eda270aed728b/franka_fr3) and the directory containing `link0.stl` through `link7.stl`. [links.py](../fork/links.py) verifies the collision assets. The optional renderer also needs the original visual meshes. No robot driver or hardware connection is used.
- **TUD-L.** Use the [BOP TUD-L archive](https://huggingface.co/datasets/bop-benchmark/tudl/tree/6527f7d4b25d3e2e8dec84529284d9797b15f7b5). The complete test archive with `test/000001/scene_camera.json` and corresponding depth files can serve as both TUD-L arguments. Alternatively, the following two commands fetch the development and evaluation clips and check the selected ranges. Use a fresh folder. These optional downloads require access to the upstream archive.
- **HOPE.** Use the [pinned RealSense test archive](https://huggingface.co/datasets/bop-benchmark/hope/resolve/ddd0a26ca3460085e93b648748160fb25e4b5566/hope_test_realsense.zip). [hope.py](hope.py) checks the archive before evaluation. Its SHA-256 is `20374bf498850ee0b48fc3e9466e985ffb8fa047c1f6034d53e5aba00ce5ca63`. Read [NOTICE](../NOTICE.md) for attribution and source terms.

```bash
python study/tudl_sample.py ../camera
python signal/repeat_frames.py ../camera/tudl_576.zip ../camera
```

## 4. Recreate the figures and papers

The plots use the archived tables. This command rewrites the v1.5 SVG and diagrams.net sources in the checkout. Compile with the repository root so the paper can reference the shared figures. Use an existing output directory.

```bash
python signal/plots.py
typst compile --root . paper/short.typ ../deploom-e/DepLoom-Short.pdf
typst compile --root . paper/main.typ ../deploom-e/DepLoom.pdf
```

The three rendered views used by Figure 1 are included. To render candidate views independently after the methods stage, run the command below with the full upstream model. The view selector uses `full-3-start.png`, `plan-3-top.png` and `plan-17-top.png`. Results can vary by graphics backend.

```bash
python signal/trace.py ../deploom-full/guarded ../deploom-full/result/guarded ../deploom-full/bin/trace --xml ../franka_fr3/fr3.xml --images ../deploom-full/renders
```

## Implementation guide

[Noncrossing reply cells](noncrossing.hpp) · [Independent readers](independent.cpp) · [Charged instruction](control.cpp) · [Earlier dispatch](overlap.cpp) · [Contamination bounds](regret.cpp) · [Robust search](robust.cpp) · [Third reader](triple.cpp) · [Full-record planning](recycle.hpp) · [Continuation values](wallet.py) · [Matched spending](equal_law.py) · [Conditional subset values](list.cpp) · [Ordering controls](orders.cpp) · [Menu search](menus.cpp) · [Random enumeration](check_lists.cpp) · [Strict forward replay](forward.cpp)

The paper reports pointwise optima under a specified future value. The fitted Grid A value table is an online approximation on new queues. A separate dynamic program knows all public previews. See [the data guide](../data/signal/README.md) for which files contain each quantity.
