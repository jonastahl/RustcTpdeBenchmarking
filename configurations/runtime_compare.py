from src.plots.bars import generate_bar_matrix
from src.plots.data import relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.runs import RunTime

BACKENDS = ("LLVM", "Cranelift", "TPDE-LLVM", "Zunder", "Zunder inline", "Zunder inline,promote")


CGUS = [16]


def get_runs():
    for cgu in CGUS:
        yield RunTime(BACKENDS, cgu=cgu)


def evaluate(results):
    runs = list(get_runs())

    generate_heatmap("runtime_compare_heatmap", map(relative_to_one_baseline, results), runs)

    generate_bar_matrix("runtime_compare_bars", relative_to_one_baseline(results[0]),
                        "Runtime relative to LLVM O0 (log scale)")
