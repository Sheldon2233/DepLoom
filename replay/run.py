"""Run the standalone depth-tile replay from frozen geometry inputs."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def launch(module, *args):
    print(f"Running {module} ...", flush=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'src'/f'{module}.py'), *args],
                   cwd=ROOT, check=True)


def main():
    if not __debug__:
        raise RuntimeError("Replay uses Python assertions. Disable -O and PYTHONOPTIMIZE.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=["example", "witness", "ties", "bowl", "cartons", "all"])
    study = parser.parse_args().study
    if study in ("example", "bowl", "all"):
        sys.path.insert(0, str(ROOT/'src'))
        import check_query
        check_query.before()
        check_query.p.example()
        launch("grid_counterexample", "--out", "results")
    if study in ("witness", "example", "bowl", "all"):
        launch("witness")
    if study in ("ties", "bowl", "all"):
        launch("tie_extension")
    if study in ("bowl", "all"):
        for module in ("check_query", "controls", "compare", "check_extra",
                       "audit_direct", "coverage_identity", "ray_budget", "position_ablation", "matched_footprints"):
            launch(module)
        launch("ties", "--code", ".", "--output", "results")
        launch("interval_sensitivity")
        launch("extra_masks")
    if study in ("cartons", "all"):
        for module in ("sweep_phase", "summarize_crossing", "action_pairs", "check_gate",
                       "same_side", "timing_probe"):
            launch(module)
        launch("dispatch_cases", "--output", "results/crossing")
        launch("carton_intervals", "--input", "inputs", "--out", "results")
    print("Replay completed. See replay/results/.")


if __name__ == "__main__":
    main()
