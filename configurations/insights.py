from src.plots import Wrapper, generate_heatmap, generate_heatmap_self_perf, self_perf_results
from src.runs import SelfProfile

BACKENDS = ("LLVM", "TPDE", "TPDE inline", "TPDE inline,promote", "TPDE LLVM", "Cranelift")
BENCHMARKS = ("clap-derive-4.5.32", "cranelift-codegen-0.119.0", "large-workspace", "ripgrep-1.4.1.1")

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
    # All phases together
    generate_heatmap_self_perf("insights_phases_heatmap",
                               "Compiler phases relative to LLVM -O0",
                               results[0],
                               list(PHASES),
                               limits=(0.05, 1.1))

    # Each phase separately
    for phase, name in PHASES.items():
        generate_heatmap(f"insights_{name}_heatmap",
                         f"{phase} relative to LLVM -O0",
                         self_perf_results(results[0], phase), [Wrapper(phase)])
