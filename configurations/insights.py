from src.plots.data import relative_to_one_baseline, self_perf_extract_phase
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper
from src.runs import SelfProfile

BACKENDS = ("LLVM", "TPDE LLVM", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote")
BENCHMARKS = (
    "bitmaps-3.2.1", "clap_derive-4.5.32", "deep-vector", "deeply-nested-multi", "derive-stress", "diesel-2.2.10",
    "enum-stress", "html5ever-0.31.0", "hyper-1.6.0", "issue-46449", "issue-88862", "libc-0.2.172", "many-assoc-items",
    "nalgebra-0.33.0", "projection-caching", "regex-automata-0.4.8", "regression-31157", "serde-1.0.219",
    "serde_derive-1.0.219", "syn-2.0.101", "tokio-1.53.1", "tuple-stress", "typenum-1.18.0", "ucd",
    "unicode-normalization-0.1.24", "unused-warnings",

    "cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1", "tt-muncher")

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
    generate_heatmap("insights_phases_heatmap", phases, runs)

    # for name, result, run in zip(PHASES.values(), phases, runs):
    #     generate_heatmap(f"insights_{name}_heatmap", [result], [run])
