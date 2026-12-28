from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots.data import compile_runtime_runs, relative_to_one_baseline, self_perf_extract_phase
from src.plots.heatmap import generate_heatmap
from src.runs import RunTime, SelfProfile

BACKENDS = ("Zunder", "Zunder inline 10", "Zunder inline 20", "Zunder inline 50", "Zunder inline 100", "Zunder inline 500")

BASELINE = "Zunder"


def get_runs():
    yield RunTime(BACKENDS)
    yield SelfProfile(tuple(f"{RT_PREFIX}{group}" for group in runtime_benchmark_groups()), BACKENDS)


def evaluate(results):
    runtime, self_profile = results
    optimization = self_perf_extract_phase(self_profile, "Optimization")

    heatmap_results, runs, row_groups, shared_runs = compile_runtime_runs(
        [relative_to_one_baseline(optimization, BASELINE)], [relative_to_one_baseline(runtime, BASELINE)], [""],
        runtime_benchmark_groups(), prefix=RT_PREFIX, compile_label="Optimization time")
    generate_heatmap("inline_costs_heatmap", heatmap_results, runs, row_groups=row_groups, shared_runs=shared_runs)
