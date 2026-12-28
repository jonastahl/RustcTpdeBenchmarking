import statistics

from src.plots.data import relative_to_one_baseline, self_perf_extract_phase
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper, save_result
from src.runs import SelfProfile

BACKENDS = ("LLVM", "TPDE-LLVM", "Zunder", "Cranelift")
BENCHMARKS = ("cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1", "tt-muncher")

PHASE = "IR generation modules"

def get_runs():
    yield SelfProfile(BENCHMARKS, BACKENDS)


def evaluate(results):
    phases = [relative_to_one_baseline(self_perf_extract_phase(results[0], PHASE))]
    runs = [Wrapper("")]

    generate_heatmap("insights_ir_gen_modules_heatmap", phases, runs)

    llvm_ctfe_stress_abosolute = statistics.median(results[0]["ctfe-stress-5"]["phases"]["LLVM"][PHASE]) * 1000
    save_result("ir_gen_llvm_ctfe_stress_absolute", f"{llvm_ctfe_stress_abosolute:.1f}ms")


