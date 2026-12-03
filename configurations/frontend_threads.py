"""Compile time with the parallel frontend (-Zthreads), restricted to different numbers of cores. Everything is relative
to LLVM -O0 without the parallel frontend on the same number of cores, so that the LLVM columns show the effect of the
parallel frontend alone."""
from src.plots import Wrapper, generate_heatmap
from src.runs import CompileTime

BACKEND = ("LLVM", "TPDE")

FRONTEND_THREADS = [8, 2, 1]
CORES = [32, 8, 2]

BASELINE_VARIANT = "LLVM"
BASELINE_THREADS = 2
BASELINE = "LLVM -O0, 2 threads"


def get_runs():
    for cores in CORES:
        for threads in FRONTEND_THREADS:
            yield CompileTime(BACKEND, cores=cores, threads=threads)


def evaluate(results):
    runs = list(get_runs())
    by_settings = {(run.cores, run.threads): result for run, result in zip(runs, results)}

    heatmap_results, heatmap_runs = [], []
    for run, result in zip(runs, results):
        baseline = by_settings[(run.cores, BASELINE_THREADS)].get(BASELINE_VARIANT)
        if baseline is None:
            continue
        variants = {name: series for name, series in result.items()
                    if not (run.threads == BASELINE_THREADS and name == BASELINE_VARIANT)}
        heatmap_results.append({BASELINE: baseline, **variants})
        heatmap_runs.append(Wrapper(run.display_name()))

    generate_heatmap("frontend_threads_heatmap",
                     "",
                     heatmap_results, heatmap_runs,
                     relative=BASELINE)
