from src.plots import backend_shares, generate_heatmap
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
    compile_runs, backend_runs = runs[:len(CORES)], runs[len(CORES):]
    compile_results, backend_results = results[:len(CORES)], results[len(CORES):]

    shares = {run.display_name(): backend_shares(compiletime, backendtime, "LLVM")
              for run, compiletime, backendtime in zip(compile_runs, compile_results, backend_results)
              if "LLVM" in compiletime and "LLVM" in backendtime}
    generate_heatmap("compiletime_compare_heatmap", "Compiletime relative to LLVM -O0", compile_results, compile_runs,
                     extra=shares, extra_title="Backend share (LLVM)")
    generate_heatmap("compiletime_compare_backend_heatmap", "Backend compiletime relative to LLVM -O0",
                     backend_results, backend_runs)
