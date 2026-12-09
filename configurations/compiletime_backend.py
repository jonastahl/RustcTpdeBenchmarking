from src.plots.data import relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.runs import BackendTime

BACKENDS = ("LLVM", "Cranelift", "TPDE LLVM", "TPDE")

CORES = [8, 2, 1]


def get_runs():
    for cores in CORES:
        yield BackendTime(BACKENDS, cores=cores)


def evaluate(results):
    runs = list(get_runs())

    generate_heatmap("compiletime_backend_heatmap",
                     map(relative_to_one_baseline, results),
                     runs)
