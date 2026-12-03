from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots import generate_compile_runtime_heatmap, relative_to_own_baseline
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

    compiletimes = {run.cgu: result for run, result in zip(runs, results) if isinstance(run, BackendTime)}
    runtimes = {run.cgu: result for run, result in zip(runs, results) if isinstance(run, RunTime)}
    names = {run.cgu: run.display_name() for run in runs if isinstance(run, RunTime)}
    base = 16
    default = names[base]

    generate_compile_runtime_heatmap("compiletime_vs_runtime_heatmap",
                                     f"Backend compile time and runtime relative to LLVM -O0, {default}",
                                     [compiletimes[base]], [runtimes[base]], [""], runtime_benchmark_groups(),
                                     prefix=RT_PREFIX)

    # Every variant with one codegen unit relative to itself with the default, for every benchmark
    def relative_to_default(results, defaults):
        return relative_to_own_baseline({variant: (series, defaults[variant]) for variant, series in results.items()
                                         if variant in defaults}, default)

    for cgu in CGUS[1:]:
        generate_compile_runtime_heatmap(f"compiletime_vs_runtime_cgu{cgu}_heatmap",
                                         f"Backend compile time and runtime with {names[cgu]} relative to {default}",
                                         [relative_to_default(compiletimes[cgu], compiletimes[base])],
                                         [relative_to_default(runtimes[cgu], runtimes[base])], [""],
                                         runtime_benchmark_groups(), relative=default, prefix=RT_PREFIX)
