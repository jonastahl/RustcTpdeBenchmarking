from src.plots.data import relative_to_one_baseline
from src.plots.scatter import generate_scatter
from src.runs import RunTime, BackendTime, settings_name

BACKENDS = ("LLVM", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote")

CGUS = [16, 2, 1]
CORES = [8]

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

    baseline_name = "LLVM 16 CGUs"
    settings = [(cgu, cores) for cgu in CGUS for cores in CORES]
    baseline_comp = compiletimes[(16, 8)]["LLVM"]
    rel_comp = [
        relative_to_one_baseline(
            {
                **compiletimes[(cgu, cores)],
                baseline_name: baseline_comp,
            },
            baseline_name=baseline_name
        )
        for cgu, cores in settings
    ]
    baseline_run = runtimes[16]["LLVM"]
    rel_run = [
        relative_to_one_baseline(
            {
                **runtimes[cgu],
                baseline_name: baseline_run,
            },
            baseline_name=baseline_name
        )
        for cgu, cores in settings
    ]
    generate_scatter("pareto_scatter",
                     rel_comp,
                     rel_run,
                     [settings_name(cgu, None, None) for cgu, cores in settings],
                     "Backend compile time", "Runtime", baseline_name)
