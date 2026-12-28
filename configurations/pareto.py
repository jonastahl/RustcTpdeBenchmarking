from statistics import geometric_mean

from src.plots.data import filter_by_type, relative
from src.plots.helpers import ordered
from src.plots.scatter import generate_pareto
from src.runs import RunTime, BackendTime, settings_name

BACKENDS = (
    "LLVM", "LLVM O1", "LLVM O2",
    # "LLVM O1 noLTO", "LLVM O2 noLTO",
    "Cranelift", "TPDE-LLVM",
    "Zunder", "Zunder inline", "Zunder inline,promote",
    # "Zunder MIR2", "Zunder inline MIR2", "Zunder inline,promote MIR2",
    # "LLVM O1 fast-codegen", "LLVM O2 fast-codegen",
    # "MIR2 IR-O1", "MIR2 IR-O1 DAG+Greedy",
    "IR-O1"
)

CGUS = [16, 2, 1]
CORES = 8
BASELINE = "LLVM"


def get_runs():
    for cgu in CGUS:
        yield BackendTime(BACKENDS, cgu=cgu, cores=CORES, suite="runtime")
    for cgu in CGUS:
        yield RunTime(BACKENDS, cgu=cgu)


def evaluate(results):
    runs = list(get_runs())
    compiletimes = filter_by_type(results, runs, BackendTime)
    runtimes = filter_by_type(results, runs, RunTime)
    base_compile = compiletimes[0][BASELINE]
    base_run = runtimes[0][BASELINE]

    points = {}
    for cgu, compiletime, runtime in zip(CGUS, compiletimes, runtimes):
        for backend in ordered(compiletime.keys() & runtime.keys()):
            x = geometric_mean(relative(compiletime[backend], base_compile).values())
            y = geometric_mean(relative(runtime[backend], base_run).values())
            points[(settings_name(cgu, None, None), backend)] = ((x - 1) * 100, (y - 1) * 100)

    ZOOM_EXCLUDE = (
        "LLVM O1", "LLVM O2",
        "LLVM O1 noLTO", "LLVM O2 noLTO",
        "LLVM O1 fast-codegen", "LLVM O2 fast-codegen",
        "MIR2 IR-O1", "MIR2 IR-O1 DAG+Greedy",
        "IR-O1"
    )

    generate_pareto("pareto_scatter",
                    points,
                    "Backend compile time", "Runtime",
                    f"{BASELINE} {CGUS[0]} CGUs",
                    zoom_exclude=ZOOM_EXCLUDE)
