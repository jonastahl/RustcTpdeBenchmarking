from src.plots.data import filter_by_type, relative, relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.runs import CompileTime, BackendTime

BACKENDS = ("LLVM", "LLVM O1", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote")

CORES = [32, 2, 1]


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
    backend_runs = filter_by_type(runs, runs, BackendTime)

    generate_heatmap("compiletime_compare_heatmap", map(relative_to_one_baseline, compile_results), compile_runs,
                     extra=[relative(b["LLVM"], c["LLVM"]) for c, b in zip(compile_results, backend_results)],
                     extra_title="Backend share (LLVM)")
    generate_heatmap("compiletime_compare_backend_heatmap",
                     map(relative_to_one_baseline, backend_results),
                     backend_runs)
