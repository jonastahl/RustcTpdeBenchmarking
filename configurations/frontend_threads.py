"""Compile time with the parallel frontend (-Zthreads), restricted to different numbers of cores. Everything is relative
to LLVM -O0 without the parallel frontend on the same number of cores, so that the LLVM columns show the effect of the
parallel frontend alone."""
from src.plots.data import relative
from src.plots.heatmap import generate_heatmap
from src.runs import CompileTime

BACKEND = ("LLVM", "Zunder")

FRONTEND_THREADS = [8, 2, 1]
CORES = [32, 8, 2]

BASELINE_VARIANT = "LLVM"
BASELINE_THREADS = 2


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
        heatmap_results.append({name: relative(series, baseline) for name, series in result.items()
                                if not (run.threads == BASELINE_THREADS and name == BASELINE_VARIANT)})
        heatmap_runs.append(run)

    generate_heatmap("frontend_threads_heatmap", heatmap_results, heatmap_runs)
