"""Which LLVM passes of the O1 pipeline bring which improvements in compile time and runtime: the variants of
src.benchmarks.LLVM_PASS_VARIANTS on the runtime benchmarks, like compiletime_vs_runtime, relative to LLVM -O0.

`python3 -m configurations.llvm_passes` prints the passes of the O1 pipeline, from which the variants take the
parameters of their passes."""
import statistics
from pathlib import Path

from src.benchmarks import RT_PREFIX, LLVM_PASS_OPTIMIZATIONS
from src.helper import run_task
from src.plots import save_result, generate_heatmap
from src.runs import Runtime

VARIANTS = ["LLVM", "IR-O1", *LLVM_PASS_OPTIMIZATIONS]

def get_config():
    return [
        Runtime(VARIANTS),
    ]


def evaluate(results):
    runs = get_config()

    generate_heatmap(f"llvm_passes_heatmap",
                     f"LLVM passes: runtime relative to LLVM -O0",
                     results, runs)

    results = results[0]
    for variant in VARIANTS[1:]:
        ratios = [statistics.median(samples) / statistics.median(results["LLVM"][benchmark])
                  for benchmark, samples in results[variant].items() if benchmark in results["LLVM"]]
        change = (statistics.geometric_mean(ratios) - 1) * 100
        save_result(f"passes_rt_{variant.replace(' ', '_')}",
                    f"{change:+.1f}".replace("-", "$-$") + r"\,\%")


TOOLCHAIN = "+nightly-2026-10-28"
TARGET = "x86_64-unknown-linux-gnu"
PIPELINE_LEVEL = "O1"

