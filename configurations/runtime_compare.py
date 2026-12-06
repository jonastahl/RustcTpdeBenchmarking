from src.plots.data import relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.runs import RunTime

BACKENDS = ("LLVM", "Cranelift", "TPDE LLVM", "LLVM O1", "TPDE", "TPDE inline", "TPDE inline,promote", "TPDE MIR2", "TPDE inline MIR2", "TPDE inline,promote MIR2")


CGUS = [16, 2, 1]


def get_runs():
    for cgu in CGUS:
        yield RunTime(BACKENDS, cgu=cgu)


def evaluate(results):
    runs = list(get_runs())

    generate_heatmap("runtime_compare_heatmap", map(relative_to_one_baseline, results), runs)
