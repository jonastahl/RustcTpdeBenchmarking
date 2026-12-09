from src.benchmark_results import compiletime_results, runtime_results
from src.benchmarks import run_compiletime_benchmark, BackendTask, run_runtime_benchmark
from src.fallbacks import check_fallbacks
from src.seldag import BACKEND as ISEL_BACKEND, check_isel, isel_results
from src.runs import CompileTime, SelfProfile, RunTime, CompileTimeConfig, RunTimeConfig, SelectionDAGFallbacks
from src.sections import section_codegen_results
from src.self_profile import run_self_profile, self_profile_results


class Jobs:
    """Manages all the different runs, merges them if equal and runs them"""

    def __init__(self, runs, rerun: bool, rerun_variants: list[str] | None):
        self.rerun = rerun
        self.rerun_variants = rerun_variants
        self.compiletime: dict[CompileTimeConfig, set[str]] = {}
        self.runtime: dict[RunTimeConfig, set[str]] = {}
        self.self_profiles: dict[CompileTimeConfig, dict[str, tuple[set[str], bool]]] = {}
        self.isel: set[CompileTimeConfig] = set()
        for run in runs:
            if isinstance(run, CompileTime): # also includes BackendTime
                self.compiletime.setdefault(run.key, set()).update(run.backends)
            elif isinstance(run, RunTime):
                self.runtime.setdefault(run.key, set()).update(run.backends)
            elif isinstance(run, SelfProfile):
                for backend in run.backends:
                    benchmarks, ir_size = self.self_profiles.setdefault(run.key, {}).setdefault(backend, (set(), False))
                    benchmarks.update(run.benchmarks)
                    self.self_profiles[run.key][backend] = (benchmarks, ir_size | run.ir_size)
            elif isinstance(run, SelectionDAGFallbacks):
                self.isel.add(run.key)
            else:
                raise TypeError(f"Unknown run: {run!r}")

    def task(self, backend):
        return BackendTask(name=backend, purge=self.rerun or backend in (self.rerun_variants or []))

    def run(self):
        """rerun: delete all previous results, rerun_variant: delete only specified run"""
        for config, backends in self.compiletime.items():
            run_compiletime_benchmark([self.task(backend) for backend in backends], config, compiletime_db(config))
        for config, backends in self.runtime.items():
            run_runtime_benchmark([self.task(backend) for backend in backends], config, runtime_db(config))
        for config, profiles in self.self_profiles.items():
            for backend, (benchmarks, ir_size) in profiles.items():
                run_self_profile(self.task(backend), benchmarks, ir_size, config)
        for config in self.isel:
            check_isel(config, purge=self.task(ISEL_BACKEND).purge)

        checks = {}
        for config, backends in self.compiletime.items():
            checks.setdefault((config.suite, config.cgu), (config, set()))[1].update(backends)
        for config, backends in self.runtime.items():
            checks.setdefault(("runtime", config.cgu), (CompileTimeConfig(suite="runtime", cgu=config.cgu), set()))[1] \
                .update(backends)
        for config, backends in checks.values():
            check_fallbacks([self.task(backend) for backend in backends], config)

    def results(self):
        """Prints the results of all jobs and returns them, in the same structure as the jobs."""
        return {
            "compiletime": {
                config: compiletime_results(compiletime_db(config), config, backends)
                for config, backends in self.compiletime.items()
            },
            "backend": {
                config: section_codegen_results(compiletime_db(config), config, backends)
                for config, backends in self.compiletime.items()
            },
            "runtime": {
                config: runtime_results(runtime_db(config), config, backends)
                for config, backends in self.runtime.items()
            },
            "self_profile": {
                config: self_profile_results(config, profiles)
                for config, profiles in self.self_profiles.items()
            },
            "isel": {config: isel_results(config) for config in self.isel},
        }

def compiletime_db(config: CompileTimeConfig):
    """The database of the compile time results with these settings"""
    return f"results_compiletime_{config.suite}t_cgu{config.cgu}_threads{config.threads}_cores{config.cores}.db"

def runtime_db(config: RunTimeConfig):
    """The database of the runtime results with this number of codegen units (None is the one of DEV_PROFILE)."""
    return f"results_runtime_cgu{config.cgu}.db"