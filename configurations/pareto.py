from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots import generate_compile_runtime_scatter
from src.runs import Runtime, BackendTime, settings_name

VARIANTS = ["LLVM", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote"]

CGUS = [None, 2, 1]
CORES = [None, 2, 1]

def get_config():
    return [
        *[BackendTime(VARIANTS, cgu=cgu, cores=cores, suite="runtime") for cgu in CGUS for cores in CORES],
        *[Runtime(VARIANTS, cgu=cgu) for cgu in CGUS],
    ]


def evaluate(results):
    runs = get_config()
    compile_runs = [(run, result) for run, result in zip(runs, results) if isinstance(run, BackendTime)]
    runtimes = {run.cgu: result for run, result in zip(runs, results) if isinstance(run, Runtime)}

    def panel_name(run):
        return ", ".join(filter(None, [Runtime(VARIANTS, cgu=run.cgu).short_name(),
                                       settings_name(None, run.cores, None)]))

    generate_compile_runtime_scatter("compiletime_vs_runtime_scatter",
                                     f"Backend compile time and runtime relative to LLVM -O0",
                                     [result for _, result in compile_runs],
                                     [runtimes[run.cgu] for run, _ in compile_runs],
                                     [panel_name(run) for run, _ in compile_runs],
                                     runtime_benchmark_groups(), prefix=RT_PREFIX)
