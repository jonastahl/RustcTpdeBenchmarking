import statistics

from src.config import LLVM_PASS_OPTIMIZATIONS
from src.plots.data import relative_to_one_baseline, relative
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import save_result
from src.runs import RunTime

BACKENDS = ("LLVM", *LLVM_PASS_OPTIMIZATIONS, "LLVM O1")

def get_runs():
    return [
        RunTime(BACKENDS)
    ]


def evaluate(results):
    runs = list(get_runs())
    generate_heatmap("llvm_passes_heatmap", map(relative_to_one_baseline, results), runs)

    results = results[0]
    for variant in BACKENDS[1:]:
        ratios = relative(results.get(variant, {}), results["LLVM"]).values()
        if not ratios:
            continue
        change = (statistics.geometric_mean(ratios) - 1) * 100
        save_result(f"pass_rt_{variant.replace(' ', '_')}",
                    f"{change:+.1f}".replace("-", "$-$") + r"\,\%")

PIPELINE_LEVEL = "O1"

