from src.seldag import fallback_share
from src.plots.data import filter_by_type, relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import save_result
from src.runs import BackendTime, SelectionDAGFallbacks

BACKENDS = ("LLVM", "Cranelift", "TPDE LLVM", "TPDE")

CORES = [8, 2, 1]


def get_runs():
    for cores in CORES:
        yield BackendTime(BACKENDS, cores=cores)
    yield SelectionDAGFallbacks()


def evaluate(results):
    runs = list(get_runs())
    backend_results = filter_by_type(results, runs, BackendTime)
    backend_runs = filter_by_type(runs, runs, BackendTime)

    isel, = filter_by_type(results, runs, SelectionDAGFallbacks)
    fallbacks = {benchmark: share for benchmark, counts in isel.items() if (share := fallback_share(counts)) is not None}

    generate_heatmap("compiletime_backend_heatmap",
                     map(relative_to_one_baseline, backend_results),
                     backend_runs,
                     extra=[fallbacks] if fallbacks else None, extra_title="",
                     extra_labels=["LLVM SelectionDAG fallback"])
    
    for benchmark, share in fallbacks.items():
        save_result(f"seldag_fallback_{benchmark}", f"{(100*share):.1f}%")

