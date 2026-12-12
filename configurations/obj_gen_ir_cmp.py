import statistics

from src.plots.data import relative_to_one_baseline, self_perf_extract_phase, relative
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper, save_result
from src.plots.scatter import generate_change_scatter
from src.runs import SelfProfile

BACKENDS = ("TPDE LLVM", "TPDE")
BENCHMARKS = (
    "bitmaps-3.2.1", "deeply-nested-multi", "derive-stress", "enum-stress", "html5ever-0.31.0",
    "hyper-1.6.0", "issue-46449", "issue-88862", "libc-0.2.172", "many-assoc-items", "regex-automata-0.4.8",
    "regression-31157", "serde-1.0.219", "syn-2.0.101", "tokio-1.53.1", "ucd", "unicode-normalization-0.1.24",

    "cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1",
    "tt-muncher")

PHASE = "Obj generation"

def get_runs():
    yield SelfProfile(BENCHMARKS, BACKENDS)


def evaluate(results):
    phases = [relative_to_one_baseline(self_perf_extract_phase(results[0], PHASE), baseline_name="TPDE LLVM")]
    runs = [Wrapper("")]

    generate_heatmap("insights_obj_gen_ir_cmp_heatmap", phases, runs)

    obj_gen = self_perf_extract_phase(results[0], PHASE)
    tpde, tpde_llvm =  obj_gen["TPDE"], obj_gen["TPDE LLVM"]
    generate_change_scatter("insights_obj_gen_ir_cmp_scatter", tpde, tpde_llvm,
                            "TPDE", "TPDE LLVM", "Object generation time")

    mean = (statistics.geometric_mean(relative(tpde, tpde_llvm).values()) - 1) * 100
    save_result("tpde_vs_tpde_llvm_mean", f"{mean:.1f}%")

