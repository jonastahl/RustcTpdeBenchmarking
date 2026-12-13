from src.plots.data import relative_to_one_baseline, self_perf_extract_phase
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper
from src.runs import SelfProfile

BACKENDS = ("LLVM", "TPDE", "TPDE inline", "TPDE inline,promote", "inline", "inl+sroa+sccp+simplifycfg_min")
BENCHMARKS = (
    "rt-arc-rc", "rt-bufreader", "rt-compression", "rt-fmt", "rt-hashmap", "rt-nbody", "rt-nes", "rt-parsing", "rt-svg",
    "rt-text-search")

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
    generate_heatmap("insights_optimizations_heatmap", phases, runs)
