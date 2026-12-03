"""Compile time and runtime of the same code: the runtime benchmarks of rustc-perf, whose groups are also run as
compile-time benchmarks (src.benchmarks.RT_PREFIX), with the default number of codegen units (16) and with one."""

from src.benchmarks import RT_PREFIX, runtime_benchmark_groups
from src.plots import generate_compile_runtime_heatmap, relative_to_own_baseline
from src.runs import Runtime, BackendTime

VARIANTS = ["LLVM", "LLVM O1", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote", "TPDE MIR2",
            "TPDE inline MIR2", "TPDE inline,promote MIR2"]

# None is the default of the dev profile, 16 codegen units
CGUS = [None, 2, 1]
CORES = [8, 2]


def get_config():
    return [
        *[BackendTime(VARIANTS, cgu=cgu, cores=core, suite="runtime") for cgu in CGUS for core in CORES],
        *[Runtime(VARIANTS, cgu=cgu) for cgu in CGUS],
    ]


def evaluate(results):
    runs = get_config()
    (default_compile, one_compile), (default_runtime, one_runtime) = results[:len(CGUS)], results[len(CGUS):]
    default, one = [run.short_name() for run in runs[len(CGUS):]]

    generate_compile_runtime_heatmap("compiletime_vs_runtime_heatmap",
                                     f"Backend compile time and runtime relative to LLVM -O0, {default}",
                                     [default_compile], [default_runtime], [""], runtime_benchmark_groups(),
                                     prefix=RT_PREFIX)

    # Every variant with one codegen unit relative to itself with the default, for every benchmark
    def relative_to_default(results, defaults):
        return relative_to_own_baseline({variant: (series, defaults[variant]) for variant, series in results.items()
                                         if variant in defaults}, default)

    generate_compile_runtime_heatmap("compiletime_vs_runtime_cgu1_heatmap",
                                     f"Backend compile time and runtime with {one} relative to {default}",
                                     [relative_to_default(one_compile, default_compile)],
                                     [relative_to_default(one_runtime, default_runtime)], [""],
                                     runtime_benchmark_groups(), relative=default, prefix=RT_PREFIX)
