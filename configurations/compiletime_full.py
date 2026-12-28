from src.plots.data import filter_by_type, relative, relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import save_result
from src.runs import CompileTime, BackendTime

BACKENDS = ("LLVM", "Cranelift", "TPDE-LLVM", "Zunder")

CORES = [8, 2, 1]


def get_runs():
    for cores in CORES:
        yield CompileTime(BACKENDS, cores=cores)
    for cores in CORES:
        yield BackendTime(BACKENDS, cores=cores)


def evaluate(results):
    runs = list(get_runs())
    compile_results = filter_by_type(results, runs, CompileTime)
    compile_runs = filter_by_type(runs, runs, CompileTime)
    backend_results = filter_by_type(results, runs, BackendTime)

    backend_share = [relative(b["LLVM"], c["LLVM"]) for c, b in zip(compile_results, backend_results)]

    generate_heatmap("compiletime_full_heatmap", map(relative_to_one_baseline, compile_results), compile_runs,
                     extra=backend_share,
                     extra_title="Backend share (LLVM)")

    for run, share in zip(compile_runs, backend_share):
        max_val = max(share.values())
        max_name = [name for name, val in share.items() if val == max_val][0]
        save_result(f"backend_share_cores{run.cores}_max_name", max_name)
        save_result(f"backend_share_cores{run.cores}_max_val", f"{(100*max_val):.1f}%")
