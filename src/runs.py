"""Defines the runs a configuration can query"""
from dataclasses import dataclass, fields

from src.config import SUITES, CGU_DEFAULT, CORES_DEFAULT, THREADS_DEFAULT, BACKENDS
from src.helper import check_names


def settings_name(cgu, cores, threads):
    names = []
    if cores is not None:
        names.append(f"{cores} Core" if cores == 1 else f"{cores} Cores")
    if cgu is not None:
        names.append(f"{cgu} Cgu" if cgu == 1 else f"{cgu} Cgus")
    if threads is not None:
        names.append(f"{threads} Thread" if threads == 1 else f"{threads} Threads")
    return ", ".join(names)

@dataclass(frozen=True, kw_only=True)
class CompileTimeConfig:
    # Set to default names so the databases have distinctive names
    cgu: int = CGU_DEFAULT
    cores: int = CORES_DEFAULT
    threads: int = THREADS_DEFAULT
    suite: str = "compile"

    def __post_init__(self):
        assert isinstance(self.cgu, int)
        assert isinstance(self.cores, int)
        assert isinstance(self.threads, int)
        assert isinstance(self.suite, str)

    def name(self):
        return f"Compiletime[cores={self.cores} cgu={self.cgu} threads={self.threads} suite={self.suite}]"

    def compact(self):
        return f"cores{self.cores}_cgu{self.cgu}_threads{self.threads}_suite={self.suite}"

@dataclass(frozen=True)
class CompileTime(CompileTimeConfig):
    """wall-time of the compile time benchmarks

    Results: {backend: {benchmark: [samples]}}"""

    backends: tuple[str, ...]

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "backends", tuple(self.backends))
        check_names(self.backends, BACKENDS, "backends")
        check_names([self.suite], SUITES, "suite")

    @property
    def key(self):
        return CompileTimeConfig(
            **{f.name: getattr(self, f.name) for f in fields(CompileTimeConfig)}
        )

    def display_name(self):
        return settings_name(self.cgu, self.cores, self.threads)

    def extract_results(self, results):
        data = results["compiletime"][self.key]
        return {name: data[name] for name in self.backends if name in data}

    def fallbacks(self):
        """{backend: {benchmarks whose measured crate TPDE LLVM compiled partly with LLVM}}"""
        from src.fallbacks import compiletime_fallbacks
        return {name: benchmarks for name, benchmarks in compiletime_fallbacks(self.key).items()
                if name in self.backends}

@dataclass(frozen=True)
class BackendTime(CompileTime):
    """Wall-time of the backend time of compiletime tests

    Results: {backend: {benchmark: [samples]}}"""

    def extract_results(self, results):
        data = results["backend"][self.key]
        return {name: data[name] for name in self.backends if name in data}

@dataclass(frozen=True)
class SelectionDAGFallbacks(CompileTimeConfig):
    def __post_init__(self):
        super().__post_init__()
        check_names([self.suite], SUITES, "suite")

    @property
    def key(self):
        return CompileTimeConfig(cgu=self.cgu, suite=self.suite)

    def display_name(self):
        return settings_name(self.cgu, None, None)

    def extract_results(self, results):
        return results["isel"][self.key]

@dataclass(frozen=True, kw_only=True)
class RunTimeConfig:
    cgu: int = CGU_DEFAULT

    def __post_init__(self):
        assert isinstance(self.cgu, int)

    def name(self):
        return f"Runtime[cgu={self.cgu}]"

@dataclass(frozen=True)
class RunTime(RunTimeConfig):
    """Wall-time of the run time benchmarks

    Results: {backend: {benchmark: [samples]}}"""
    backends: tuple

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "backends", tuple(self.backends))
        check_names(self.backends, BACKENDS, "backends")

    @property
    def key(self):
        return RunTimeConfig(
            **{f.name: getattr(self, f.name) for f in fields(RunTimeConfig)}
        )

    def display_name(self):
        return settings_name(self.cgu, None, None)

    def extract_results(self, results):
        data = results["runtime"][self.key]
        return {name: data[name] for name in self.backends if name in data}

    def fallbacks(self):
        """{backend: {benchmarks of which TPDE LLVM compiled any crate partly with LLVM}}"""
        from src.fallbacks import runtime_fallbacks
        return {name: benchmarks for name, benchmarks in runtime_fallbacks(self.key).items() if name in self.backends}


@dataclass(frozen=True)
class SelfProfile(CompileTimeConfig):
    """Self-profile crates of compile time benchmarks split up by different phases and can measure the size of the IR

    Results: {benchmark: {"phases": {backend: {phase: [samples]}},
                          "obj_phases": {backend: {phase of the object generation: [samples]}},
                          "ir_size": {IR_SIZE_LLVM: bytes or None, IR_SIZE_TPDE: bytes or None} or None}}"""
    benchmarks: tuple[str, ...]
    backends: tuple[str, ...]
    ir_size: bool = False

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "benchmarks", tuple(self.benchmarks))
        object.__setattr__(self, "backends", tuple(self.backends))
        from src.self_profile import BACKENDS as PROFILE_BACKENDS
        check_names(self.backends, PROFILE_BACKENDS, "self-profile backends")
        check_names([self.suite], SUITES, "suite")

    @property
    def key(self):
        return CompileTimeConfig(
            **{f.name: getattr(self, f.name) for f in fields(CompileTimeConfig)}
        )

    def name(self):
        return f"SelfProfile"

    def display_name(self):
        return ""

    def extract_results(self, results):
        selected = {}
        for benchmark in self.benchmarks:
            data = results["self_profile"][self.key].get(benchmark, {"phases": {}, "obj_phases": {}, "ir_size": {}})
            selected[benchmark] = {
                "phases": {name: data["phases"][name] for name in self.backends if name in data["phases"]},
                "obj_phases": {name: data["obj_phases"][name] for name in self.backends if name in data["obj_phases"]},
                "ir_size": data["ir_size"] if self.ir_size else None,
            }
        return selected
