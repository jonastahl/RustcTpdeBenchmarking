from src.plots.data import filter_by_type, relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.runs import BackendTime

BACKENDS = ("LLVM", "Cranelift", "TPDE-LLVM", "Zunder")

CORES = [8, 2, 1]


def get_runs():
    for cores in CORES:
        yield BackendTime(BACKENDS, cores=cores)


def evaluate(results):
    runs = list(get_runs())
    backend_results = filter_by_type(results, runs, BackendTime)
    backend_runs = filter_by_type(runs, runs, BackendTime)

    generate_heatmap("compiletime_backend_heatmap",
                     map(relative_to_one_baseline, backend_results),
                     backend_runs)

