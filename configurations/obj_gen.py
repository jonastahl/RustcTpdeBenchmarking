import statistics

from src.plots.data import filter_by_type
from src.plots.helpers import save_result
from src.plots.stacked import generate_grouped_phases
from src.runs import SelfProfile, SelectionDAGFallbacks
from src.self_profile import HEADER_OBJ, HEADER_OPT
from src.seldag import fallback_share

BASELINE = "LLVM"
PHASES_BACKENDS = ("Cranelift", "TPDE-LLVM traced", "Zunder")
BENCHMARKS = ("cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1", "tt-muncher")


def get_runs():
    yield SelfProfile(BENCHMARKS, (BASELINE, *PHASES_BACKENDS))
    yield SelectionDAGFallbacks()


def evaluate(results):
    isel, = filter_by_type(results, get_runs(), SelectionDAGFallbacks)
    for benchmark, counts in isel.items():
        if (share := fallback_share(counts)) is not None:
            save_result(f"seldag_fallback_{benchmark}", f"{(100*share):.1f}%")

    evaluate_phases(results[0])


def evaluate_phases(results):
    times = {}
    baseline = {}
    for benchmark in BENCHMARKS:
        phases = results[benchmark]["obj_phases"]
        times[benchmark] = {backend.removesuffix(" traced"): {phase: statistics.median(samples)
                                                              for phase, samples in phases[backend].items()}
                            for backend in PHASES_BACKENDS if backend in phases}
        if missing := [backend for backend in PHASES_BACKENDS if backend not in phases]:
            print(f"No phases for {benchmark}: {', '.join(missing)}")
        if llvm := results[benchmark]["phases"].get(BASELINE):
            baseline[benchmark] = statistics.median(map(sum, zip(llvm[HEADER_OPT], llvm[HEADER_OBJ])))
            save_result(f"obj_phase_{benchmark}_{BASELINE}_total", f"{baseline[benchmark] * 1000:.1f}~ms")

    generate_grouped_phases("obj_gen_phases", times,
                            "Optimization and object generation time relative to the slowest backend shown",
                            BASELINE, baseline)

    for benchmark, backends in times.items():
        for backend, phases in backends.items():
            for name, seconds in {**phases, "total": sum(phases.values())}.items():
                save_result(f"obj_phase_{benchmark}_{backend}_{name}".replace(" ", "_"), f"{seconds * 1000:.1f}~ms")

    for benchmark, backends in results.items():
        backends = backends["phases"]
        baseline = backends[BASELINE]
        baseline_total = statistics.median(map(sum, zip(baseline[HEADER_OPT], baseline[HEADER_OBJ])))
        baseline_obj_gen = statistics.median(baseline[HEADER_OBJ])

        for backend, phases in backends.items():
            if backend is BASELINE:
                continue
            backend = backend.replace(' traced', '')
            total = statistics.median(map(sum, zip(phases[HEADER_OPT], phases[HEADER_OBJ])))
            obj_gen = statistics.median(phases[HEADER_OBJ])

            save_result(f"obj_phase_{benchmark}_{backend}_obj".replace(" ", "_"),
                        f"{(obj_gen / baseline_obj_gen - 1) * 100:.1f}%")
            save_result(f"obj_phase_{benchmark}_{backend}_total".replace(" ", "_"),
                        f"{(total / baseline_total - 1) * 100:.1f}%")
