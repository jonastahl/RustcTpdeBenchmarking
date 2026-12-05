from src.plots.data import relative_to_baseline
from src.plots.scatter import generate_scatter
from src.runs import RunTime, BackendTime, settings_name

BACKENDS = ("LLVM", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote")

# The first is the baseline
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

    # Every backend with fewer codegen units relative to itself with the baseline, a panel per backend and cores
    base, others = CGUS[0], CGUS[1:]
    compile_ratios = {(cgu, cores): relative_to_baseline(compiletimes[(cgu, cores)], compiletimes[(base, cores)])
                      for cgu in others for cores in CORES}
    runtime_ratios = {cgu: relative_to_baseline(runtimes[cgu], runtimes[base]) for cgu in others}
    panels = [(backend, cores) for backend in BACKENDS for cores in CORES]
    generate_scatter("cgu_compiletime_vs_runtime_scatter",
                     [{settings_name(cgu, None, None): compile_ratios[(cgu, cores)].get(backend, {}) for cgu in others}
                      for backend, cores in panels],
                     [{settings_name(cgu, None, None): runtime_ratios[cgu].get(backend, {}) for cgu in others}
                      for backend, _ in panels],
                     [f"{backend}, {settings_name(None, cores, None)}" for backend, cores in panels],
                     "Backend compile time", "Runtime", settings_name(base, None, None))
