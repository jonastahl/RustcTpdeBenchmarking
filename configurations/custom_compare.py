from src.plots.data import relative
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper
from src.runs import BackendTime

# Each custom variant with the stock variant it is compared with
PAIRS = {"Custom LLVM": "LLVM", "Custom TPDE": "TPDE"}
BACKENDS = (*PAIRS.values(), *PAIRS)

# The same cores as compiletime_compare, whose runs of the stock variants are reused
CORES = [32, 2, 1]


def get_runs():
    for cores in CORES:
        yield BackendTime(BACKENDS, cores=cores)


def relative_results(results):
    """The results of the runs of one kind (one per entry of CORES) for generate_heatmap, every custom variant relative
    to its stock variant on the same number of cores."""
    return [{custom: relative(result.get(custom, {}), result.get(stock, {})) for custom, stock in PAIRS.items()}
            for result in results]


def evaluate(results):
    runs = [Wrapper(f"{cores} Core" if cores == 1 else f"{cores} Cores") for cores in CORES]

    generate_heatmap("custom_compare_backend_heatmap", relative_results(results), runs)
