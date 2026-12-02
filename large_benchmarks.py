"""Compile time and runtime of large projects: each project is built with every variant and the built binary then runs
some workloads. Results are stored per number of cores in results_file(cores) as
{project: {"build": {variant: [seconds]}, "workloads": {workload: {variant: [seconds]}}}}."""
import json
import shutil
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from src.benchmarks import DEV_PROFILE, GENERATED_DIR, VARIANT_DIR, VARIANTS, variant_wrapper
from src.helper import TMP_DIR, print_table, run_task
from src.plots import Wrapper, generate_heatmap
from src.setup import run_setup

ROOT = Path(__file__).resolve().parent
DEPS_DIR = ROOT / "deps"
RESULTS_DIR = DEPS_DIR / "rustc-perf"
TARGET_DIR = Path(TMP_DIR) / "large"
SIGHTGLASS = DEPS_DIR / "sightglass" / "benchmarks"

VARIANT_NAMES = ["LLVM", "LLVM O1", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote"]
BASELINE = "LLVM"
BUILD_ITERATIONS = 3
WORKLOAD_ITERATIONS = 3
# None uses all cores
CORES = [None, 8]

FALLBACK_WRAPPER = """#!/bin/bash
# Builds the crates in LLVM_CRATES with LLVM_RUSTC, all others with VARIANT_RUSTC
prev=""
for arg in "$@"; do
  if [[ $prev == --crate-name && " $LLVM_CRATES " == *" $arg "* ]]; then
    exec "$LLVM_RUSTC" "$@"
  fi
  prev=$arg
done
exec "$VARIANT_RUSTC" "$@"
"""


@dataclass
class Workload:
    name: str
    args: list


@dataclass
class Project:
    """A cargo project in deps/<name>. TPDE has no assembler, so the llvm_crates (with assembly) are built with LLVM by
    every variant."""
    name: str
    binary: str
    cargo_args: list
    workloads: list
    env: dict = field(default_factory=dict)
    llvm_crates: list = field(default_factory=list)

    @property
    def path(self):
        return DEPS_DIR / self.name


def wasmtime_features():
    # stack-switching contains naked functions
    manifest = tomllib.loads((DEPS_DIR / "wasmtime" / "Cargo.toml").read_text())
    return ",".join(feature for feature in manifest["features"]["default"] if feature != "stack-switching")


def wasmtime_compile(name, wasm):
    # One thread and no cache, so that every run does the same work
    return Workload(name, ["compile", "-C", "parallel-compilation=n", "-C", "cache=n", str(SIGHTGLASS / wasm),
                           "-o", "/dev/null"])


PROJECTS = [
    Project(
        name="wasmtime",
        binary="wasmtime",
        cargo_args=["--no-default-features", "--features", wasmtime_features],
        # rustix makes its syscalls with inline assembly otherwise
        env={"RUSTFLAGS": "--cfg rustix_use_libc"},
        llvm_crates=["wasmtime_internal_fiber", "wasmtime_internal_unwinder", "wasmtime_internal_core"],
        workloads=[
            wasmtime_compile("spidermonkey", "spidermonkey/spidermonkey-json.wasm"),
            wasmtime_compile("sqlite3", "sqlite3/sqlite3.wasm"),
            wasmtime_compile("bz2", "bz2/benchmark.wasm"),
        ],
    ),
]


def results_file(cores):
    return RESULTS_DIR / (f"results_large_cores_{cores}.json" if cores else "results_large.json")


def load_results(cores):
    path = results_file(cores)
    return json.loads(path.read_text()) if path.exists() else {}


def save_results(results, cores):
    results_file(cores).write_text(json.dumps(results, indent=2))


def pinned(command, cores):
    return ["taskset", "--cpu-list", f"0-{cores - 1}", *command] if cores else command


def fallback_wrapper():
    GENERATED_DIR.mkdir(exist_ok=True)
    wrapper = GENERATED_DIR / "large_fallback.sh"
    wrapper.write_text(FALLBACK_WRAPPER)
    wrapper.chmod(0o755)
    return wrapper


def timed(description, command, cores, **kwargs):
    """Wall time of the command, None if it failed."""
    start = time.perf_counter()
    output = run_task(description, pinned(command, cores), allow_failure=True, **kwargs)
    return None if output is None else time.perf_counter() - start


def build(project, variant, target_dir, cores):
    shutil.rmtree(target_dir, ignore_errors=True)
    args = [arg() if callable(arg) else arg for arg in project.cargo_args]
    profile = [f"--config=profile.dev.{setting}" for setting in [*DEV_PROFILE, *VARIANTS[variant][1]]]
    env = {**project.env,
           "RUSTC": str(fallback_wrapper()),
           "VARIANT_RUSTC": str(VARIANT_DIR / variant_wrapper(variant)),
           "LLVM_RUSTC": str(VARIANT_DIR / variant_wrapper("LLVM")),
           "LLVM_CRATES": " ".join(project.llvm_crates)}
    return timed(f"Building {project.name} with {variant}",
                 ["cargo", "build", "--target-dir", str(target_dir), *profile, *args], cores,
                 cwd=project.path, extra_env=env)


def complete(results, project, variant):
    data = results.get(project.name, {})
    return (variant in data.get("build", {})
            and all(variant in data.get("workloads", {}).get(workload.name, {}) for workload in project.workloads))


def run(rerun=False, rerun_variant=lambda name: False):
    """Measures everything that has no results yet, or everything with rerun, or the variants rerun_variant tells."""
    for cores in CORES:
        results = load_results(cores)
        for project in PROJECTS:
            for variant in VARIANT_NAMES:
                if complete(results, project, variant) and not rerun and not rerun_variant(variant):
                    continue
                data = results.setdefault(project.name, {"build": {}, "workloads": {}})
                data["build"].pop(variant, None)
                for series in data["workloads"].values():
                    series.pop(variant, None)

                target_dir = TARGET_DIR / project.name
                builds = [build(project, variant, target_dir, cores) for _ in range(BUILD_ITERATIONS)]
                if None not in builds:
                    data["build"][variant] = builds
                    binary = str(target_dir / "debug" / project.binary)
                    for workload in project.workloads:
                        samples = [timed(f"Running {project.name} {workload.name} ({variant})",
                                         [binary, *workload.args], cores)
                                   for _ in range(WORKLOAD_ITERATIONS)]
                        if None not in samples:
                            data["workloads"].setdefault(workload.name, {})[variant] = samples
                shutil.rmtree(target_dir, ignore_errors=True)
                save_results(results, cores)


def evaluate():
    """A table per number of cores and one heatmap: a row per build and workload, a column per variant and cores."""
    tables, runs = [], []
    for cores in CORES:
        table = {}
        for project, data in load_results(cores).items():
            for variant, samples in data["build"].items():
                table.setdefault(variant, {})[f"{project} (build)"] = samples
            for workload, series in data["workloads"].items():
                for variant, samples in series.items():
                    table.setdefault(variant, {})[f"{project}: {workload}"] = samples
        if table:
            name = f"{cores} cores" if cores else "all cores"
            print_table(table, f"Large benchmarks, {name}", baseline=BASELINE)
            tables.append(table)
            runs.append(Wrapper(name))
    if tables:
        generate_heatmap("large_benchmarks_heatmap", f"Large projects relative to {BASELINE}", tables, runs,
                         relative=BASELINE)


if __name__ == "__main__":
    run_setup()
    run()
    evaluate()
