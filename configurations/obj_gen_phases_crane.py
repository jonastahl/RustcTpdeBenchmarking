import statistics

from src.plots.helpers import save_result
from src.plots.stacked import generate_phases
from src.runs import SelfProfile

BASELINE = "Cranelift"
TPDE_LLVM = "TPDE-LLVM traced"
BACKENDS = (BASELINE, TPDE_LLVM, "TPDE", "TPDE inline", "TPDE inline,promote")
BENCHMARKS = ("cranelift-codegen-0.119.0", )


def get_runs():
    yield SelfProfile(BENCHMARKS, BACKENDS)


def evaluate(results):
    results, = results
    benchmarks = [benchmark for benchmark in BENCHMARKS]

    times = {}
    for backend in BACKENDS:
        times[backend] = {}
        for benchmark in benchmarks:
            for phase, samples in results[benchmark]["obj_phases"][backend].items():
                times[backend][phase] = times[backend].get(phase, 0.0) + statistics.median(samples)

    times = {backend.removesuffix(" traced"): phases for backend, phases in times.items()}
    baseline = sum(times[BASELINE].values())
    for backend, phases in times.items():
        total = sum(phases.values())
        for name, value in {**{phase: seconds / total for phase, seconds in phases.items()},
                            "total": total / baseline}.items():
            save_result(f"obj_phase_{backend}_{name}".replace(" ", "_").replace(",", "_"), f"{value * 100:.0f}%")
    generate_phases("obj_gen_phases_crane", times, BASELINE, f"Optimization and object generation time relative to {BASELINE}")

