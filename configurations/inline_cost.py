from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots import generate_compile_runtime_heatmap, self_perf_results
from src.runs import RunTime, SelfProfile

BACKENDS = ("TPDE", "TPDE inline 10", "TPDE inline 20", "TPDE inline 50", "TPDE inline 100", "TPDE inline 500")

BASELINE = "TPDE"


def get_runs():
    yield RunTime(BACKENDS)
    yield SelfProfile(tuple(f"{RT_PREFIX}{group}" for group in runtime_benchmark_groups()), BACKENDS)


def evaluate(results):
    runtime, self_profile = results
    optimization = self_perf_results(self_profile, "Optimization")[0]

    generate_compile_runtime_heatmap("inline_costs_heatmap", f"Optimization time and runtime relative to {BASELINE}",
                                     [optimization], [runtime], [""], runtime_benchmark_groups(),
                                     relative=BASELINE, prefix=RT_PREFIX, compile_label="Optimization time")
