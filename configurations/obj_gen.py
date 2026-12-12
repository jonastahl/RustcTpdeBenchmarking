import statistics

from src.plots.data import relative_to_one_baseline, self_perf_extract_phase
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper, save_result
from src.runs import SelfProfile

BACKENDS = ("LLVM", "TPDE LLVM", "TPDE", "Cranelift")
BENCHMARKS = ("cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1", "tt-muncher")

PHASE = "Obj generation"

def get_runs():
    yield SelfProfile(BENCHMARKS, BACKENDS)


def evaluate(results):
    phases = [relative_to_one_baseline(self_perf_extract_phase(results[0], PHASE))]
    runs = [Wrapper("")]

    generate_heatmap("insights_obj_gen_heatmap", phases, runs)


