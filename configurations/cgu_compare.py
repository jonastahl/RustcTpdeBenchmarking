from src.plots.data import relative_to_baseline
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper
from src.runs import BackendTime

BACKENDS = ("LLVM", "LLVM O1", "TPDE", "TPDE inline", "TPDE inline,promote")

CORES = [32, 2, 1]

# None is the default of the dev profile, 16 codegen units
CGU = 1
BASELINE_CGU = 16


def get_runs():
    for cores in CORES:
        for cgu in (CGU, BASELINE_CGU):
            yield BackendTime(BACKENDS, cgu=cgu, cores=cores)


def evaluate(results):
    runs = list(get_runs())
    by_settings = {(run.cores, run.cgu): result for run, result in zip(runs, results)}

    # Every backend with CGU relative to itself with BASELINE_CGU
    generate_heatmap("cgu_compare_backend_heatmap",
                     [relative_to_baseline(by_settings[(cores, CGU)], by_settings[(cores, BASELINE_CGU)])
                      for cores in CORES],
                     [Wrapper(f"{cores} Core" if cores == 1 else f"{cores} Cores") for cores in CORES])
