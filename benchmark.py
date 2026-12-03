"""Runs the benchmarks of the configurations in configurations/ and evaluates them.

Every configuration is a python file with two functions:
- get_config() returns the list of runs (see src/runs.py) it needs
- evaluate(results) receives the results of these runs as a list, in the same order as returned by get_config

The runs of all configurations are merged first, so that a variant is only run once per database and a backend only
once per self-profiled benchmark, even if several configurations need it. Benchmarks that already have results from
a previous run are skipped as well, unless --rerun is given. Afterwards all results are printed and handed to the
configurations."""
import argparse
import importlib
import shutil
from pathlib import Path

from src.helper import TMP_DIR
from src.jobs import Jobs
from src.setup import run_setup

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = ROOT / "configurations"

def detect_configs():
    """Allows us to just create new configurations in the configuration/ folder.
    Every configuration specifies which benchmarks it wants to run and processes their results after the run.
    Duplicate benchmarks between runs are not run multiple times.
    """
    return sorted(path.stem for path in CONFIG_DIR.glob("*.py") if not path.name.startswith("_"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("configurations", nargs="*", metavar="configuration",
                        help=f"Only run these configurations (default: all of {', '.join(detect_configs())})")
    parser.add_argument("--rerun", action="store_true",
                        help="Delete the existing results of the selected runs and rerun them")
    parser.add_argument("--rerun-variants", nargs="+", default=[], metavar="backend",
                        help="Delete the previous results of these backends (exact names) and rerun them")
    parser.add_argument("--results", action="store_true",
                        help="Skip setup and benchmarking, only evaluate the results of previous runs")
    parser.add_argument("--rebuild", action="store_true",
                        help="Rebuild the custom rustc even if it is already installed")
    args = parser.parse_args()

    available_configs = detect_configs()
    unknown = set(args.configurations) - set(available_configs)
    if unknown:
        print(f"Available configurations: ")
        parser.error(f"Unknown configurations: {', '.join(sorted(unknown))}\nAvailable: {', '.join(available_configs)}")

    configurations = {name: importlib.import_module(f"configurations.{name}")
                      for name in args.configurations or available_configs}
    print(f"Running configurations: {', '.join(configurations.keys())}")

    # compact all the runs together into jobs to avoid duplication
    runs = {name: list(configuration.get_runs()) for name, configuration in configurations.items()}
    jobs = Jobs((run for config in runs.values() for run in config), rerun=args.rerun, rerun_variants=args.rerun_variants)

    try:
        if not args.results:
            run_setup(rebuild=args.rebuild)
            jobs.run()

        results = jobs.results()
        for name, configuration in configurations.items():
            print(f"\n=== Evaluate {name} ===")
            configuration.evaluate([run.extract_results(results) for run in runs[name]])
    finally:
        # We clean tmp dir to keep the machine usable
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == '__main__':
    main()
