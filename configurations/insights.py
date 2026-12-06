from src.plots.data import relative_to_one_baseline, self_perf_extract_phase
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper
from src.runs import SelfProfile

BACKENDS = ("LLVM", "TPDE", "TPDE inline", "TPDE inline,promote", "TPDE LLVM", "Cranelift")
BENCHMARKS = ("cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1", "tt-muncher")

PHASES = {
    "IR generation crate": "ir_gen_crate",
    "IR generation modules": "ir_gen_modules",
    "Optimization": "optimization",
    "Obj generation": "obj_gen",
    "Linking": "linking",
    "Total cpu time": "total",
}


def get_runs():
    yield SelfProfile(BENCHMARKS, BACKENDS, ir_size=True)


def evaluate(results):
    phases = [relative_to_one_baseline(self_perf_extract_phase(results[0], phase)) for phase in PHASES]
    runs = [Wrapper(phase) for phase in PHASES]

    # All phases together
    generate_heatmap("insights_phases_heatmap", phases, runs, limits=(0.05, 1.1))

    # Each phase separately
    for name, result, run in zip(PHASES.values(), phases, runs):
        generate_heatmap(f"insights_{name}_heatmap", [result], [run])
