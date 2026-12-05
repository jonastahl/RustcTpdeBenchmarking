from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots.scatter import generate_compile_runtime_scatter
from src.runs import RunTime, BackendTime, settings_name

BACKENDS = ("LLVM", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote")

CGUS = [16, 2, 1]
CORES = [8, 2, 1]

def get_runs():
    for cgu in CGUS:
        for cores in CORES:
            yield BackendTime(BACKENDS, cgu=cgu, cores=cores, suite="runtime")
    for cgu in CGUS:
        yield RunTime(BACKENDS, cgu=cgu)


def evaluate(results):
    runs = list(get_runs())
    compile_runs = [(run, result) for run, result in zip(runs, results) if isinstance(run, BackendTime)]
    runtimes = {run.cgu: result for run, result in zip(runs, results) if isinstance(run, RunTime)}

    def panel_name(run):
        return settings_name(run.cgu, run.cores, None)

    generate_compile_runtime_scatter("compiletime_vs_runtime_scatter",
                                     f"Backend compile time and runtime relative to LLVM -O0",
                                     [result for _, result in compile_runs],
                                     [runtimes[run.cgu] for run, _ in compile_runs],
                                     [panel_name(run) for run, _ in compile_runs],
                                     runtime_benchmark_groups(), prefix=RT_PREFIX)
