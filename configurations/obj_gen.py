import statistics

from src.plots.data import relative_to_one_baseline, self_perf_extract_phase, filter_by_type
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper, save_result
from src.runs import SelfProfile, SelectionDAGFallbacks
from src.seldag import fallback_share

BACKENDS = ("LLVM", "TPDE LLVM", "TPDE", "Cranelift")
BENCHMARKS = ("cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1", "tt-muncher")

PHASE = "Obj generation"

def get_runs():
    yield SelfProfile(BENCHMARKS, BACKENDS)
    yield SelectionDAGFallbacks()


def evaluate(results):
    phases = [relative_to_one_baseline(self_perf_extract_phase(results[0], PHASE))]
    runs = [Wrapper("")]

    isel, = filter_by_type(results, get_runs(), SelectionDAGFallbacks)
    fallbacks = {benchmark: share for benchmark, counts in isel.items() if
                 (share := fallback_share(counts)) is not None}

    generate_heatmap("insights_obj_gen_heatmap", phases, runs,
                     extra=[fallbacks] if fallbacks else None, extra_title="",
                     extra_labels=["LLVM SelectionDAG fallback"])

    for benchmark, share in fallbacks.items():
        save_result(f"seldag_fallback_{benchmark}", f"{(100*share):.1f}%")


