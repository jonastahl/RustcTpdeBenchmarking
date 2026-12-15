import argparse
import importlib
import shutil

import large_benchmarks
from src import ir_stats
from src.config import ROOT
from src.helper import TMP_DIR
from src.jobs import Jobs
from src.setup import run_setup

CONFIG_DIR = ROOT / "configurations"

def detect_configs():
    """Allows us to just create new configurations in the configuration/ folder.
    Every configuration specifies which benchmarks it wants to run and processes their results after the run.
    Duplicate benchmarks between runs are not run multiple times.
    """
    return sorted(path.stem for path in CONFIG_DIR.glob("*.py") if not path.name.startswith("_"))

SPECIAL_CONFIGS = ["large", "ir_stats"]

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
    available_configs.extend(SPECIAL_CONFIGS)
    unknown = set(args.configurations) - set(available_configs)
    if unknown:
        print(f"Available configurations: ")
        parser.error(f"Unknown configurations: {', '.join(sorted(unknown))}\nAvailable: {', '.join(available_configs)}")

    configurations = {name: importlib.import_module(f"configurations.{name}")
                      for name in args.configurations or available_configs
                      if name not in SPECIAL_CONFIGS}
    print(f"Running configurations: {', '.join(args.configurations or configurations.keys())}")

    # compact all the runs together into jobs to avoid duplication
    runs = {name: list(configuration.get_runs()) for name, configuration in configurations.items()}
    jobs = Jobs((run for config in runs.values() for run in config), rerun=args.rerun, rerun_variants=args.rerun_variants)

    try:
        if not args.results:
            run_setup(rebuild=args.rebuild)
            jobs.run()
            if len(args.configurations) == 0 or "large" in args.configurations:
                large_benchmarks.run(args.rerun, args.rerun_variants)
            if "ir_stats" in args.configurations:
                ir_stats.collect_ir_infos()

        results = jobs.results()
        for name, configuration in configurations.items():
            print(f"\n=== Evaluate {name} ===")
            configuration.evaluate([run.extract_results(results) for run in runs[name]])
        if len(args.configurations) == 0 or "large" in args.configurations:
            large_benchmarks.evaluate()
        if "ir_stats" in args.configurations:
            ir_stats.evaluate_ir_infos()
    finally:
        # We clean tmp dir to keep the machine usable
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == '__main__':
    main()
