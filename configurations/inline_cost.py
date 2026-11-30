"""How the cost factor of the TPDE inliner affects the time of the optimization and the runtime, on the runtime
benchmarks (the self-profiles of their compile-time copies src.benchmarks.RT_PREFIX), laid out like
compiletime_vs_runtime."""
from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots import generate_compile_runtime_heatmap, self_perf_results
from src.runs import Runtime, SelfProfile

VARIANTS = ["TPDE", "TPDE inline 10", "TPDE inline 20", "TPDE inline 50", "TPDE inline 100", "TPDE inline 500"]

BASELINE = "TPDE"


def get_config():
    return [
        Runtime(VARIANTS),
        SelfProfile([f"{RT_PREFIX}{group}" for group in runtime_benchmark_groups()], VARIANTS),
    ]


def evaluate(results):
    runtime, self_profile = results
    optimization = self_perf_results(self_profile, "Optimization")[0]

    generate_compile_runtime_heatmap("inline_costs_heatmap", f"Optimization time and runtime relative to {BASELINE}",
                                     [optimization], [runtime], [""], runtime_benchmark_groups(),
                                     relative=BASELINE, prefix=RT_PREFIX, compile_label="Optimization time")
