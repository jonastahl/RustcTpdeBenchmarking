from src.plots import Wrapper, generate_heatmap, relative_to_own_baseline
from src.runs import BackendTime

BACKENDS = ("LLVM", "LLVM O1", "TPDE", "TPDE inline", "TPDE inline,promote")

CORES = [32, 2, 1]

# None is the default of the dev profile, 16 codegen units
CGU = 1
BASELINE_CGU = 16
BASELINE = "16 Cgu"


def get_runs():
    for cores in CORES:
        for cgu in (CGU, BASELINE_CGU):
            yield BackendTime(BACKENDS, cgu=cgu, cores=cores)


def evaluate(results):
    runs = list(get_runs())
    by_settings = {(run.cores, run.cgu): result for run, result in zip(runs, results)}

    heatmap_results, heatmap_runs = [], []
    for cores in CORES:
        result, baseline = by_settings[(cores, CGU)], by_settings[(cores, BASELINE_CGU)]
        heatmap_results.append(relative_to_own_baseline(
            {variant: (series, baseline.get(variant, {})) for variant, series in result.items()}, BASELINE))
        heatmap_runs.append(Wrapper(f"{cores} Core" if cores == 1 else f"{cores} Cores"))

    generate_heatmap("cgu_compare_backend_heatmap",
                     "Backend time with 1 Cgu relative to 16 Cgus of the same backend",
                     heatmap_results, heatmap_runs,
                     relative=BASELINE)
