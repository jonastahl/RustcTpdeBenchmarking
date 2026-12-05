from src.plots.data import relative_to_one_baseline
from src.plots.scatter import generate_scatter
from src.runs import RunTime, BackendTime, settings_name

BACKENDS = ("LLVM", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote")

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
    compiletimes = {(run.cgu, run.cores): result for run, result in zip(runs, results) if isinstance(run, BackendTime)}
    runtimes = {run.cgu: result for run, result in zip(runs, results) if isinstance(run, RunTime)}

    settings = [(cgu, cores) for cgu in CGUS for cores in CORES]
    generate_scatter("compiletime_vs_runtime_scatter",
                     [relative_to_one_baseline(compiletimes[(cgu, cores)]) for cgu, cores in settings],
                     [relative_to_one_baseline(runtimes[cgu]) for cgu, _ in settings],
                     [settings_name(cgu, cores, None) for cgu, cores in settings],
                     "Backend compile time", "Runtime", "LLVM")
