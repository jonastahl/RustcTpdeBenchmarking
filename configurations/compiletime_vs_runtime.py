from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots.data import compile_runtime_runs, relative_to_baseline, relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.runs import RunTime, BackendTime

BACKENDS = ("LLVM", "LLVM O1", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote", "TPDE MIR2",
            "TPDE inline MIR2", "TPDE inline,promote MIR2")

CGUS = [16, 2, 1]


def get_runs():
    for cgu in CGUS:
        yield BackendTime(BACKENDS, cgu=cgu, suite="runtime")
    for cgu in CGUS:
        yield RunTime(BACKENDS, cgu=cgu)


def evaluate(results):
    runs = list(get_runs())

    compiletimes = {run.cgu: (run, result) for run, result in zip(runs, results) if isinstance(run, BackendTime)}
    runtimes = {run.cgu: (run, result) for run, result in zip(runs, results) if isinstance(run, RunTime)}
    base = CGUS[0]

    def heatmap(name, cgu, compiletime, runtime):
        heatmap_results, heatmap_runs, row_groups, shared_runs = compile_runtime_runs(
            [compiletime], [runtime], [""], runtime_benchmark_groups(), prefix=RT_PREFIX,
            compile_runs=[compiletimes[cgu][0]], runtime_runs=[runtimes[cgu][0]])
        generate_heatmap(name, heatmap_results, heatmap_runs, row_groups=row_groups, shared_runs=shared_runs)

    heatmap("compiletime_vs_runtime_heatmap", base,
            relative_to_one_baseline(compiletimes[base][1]), relative_to_one_baseline(runtimes[base][1]))

    # Every backend with fewer codegen units relative to itself with the default
    for cgu in CGUS[1:]:
        heatmap(f"compiletime_vs_runtime_cgu{cgu}_heatmap", cgu,
                relative_to_baseline(compiletimes[cgu][1], compiletimes[base][1]),
                relative_to_baseline(runtimes[cgu][1], runtimes[base][1]))
