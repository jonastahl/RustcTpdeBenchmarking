"""Compile time and runtime of large projects: each project is built with every variant and the built binary then runs
some workloads. Results are stored per number of cores in results_file(cores) as
{project: {"build": {variant: [seconds]}, "workloads": {workload: {variant: [seconds]}}}}."""
import json
import re
import shutil
import subprocess
import time
import tomllib
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from src.benchmarks import DEV_PROFILE, GENERATED_DIR, variant_wrapper, BACKENDS_DIR
from src.config import BACKENDS, NIGHTLY, CGU_DEFAULT
from src.fallbacks import CHECK_WRAPPER, uses_llvm_tpde
from src.helper import TMP_DIR, print_table, run_task
from src.plots.bars import generate_bars
from src.plots.data import relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper, save_result
from src.setup import run_setup

ROOT = Path(__file__).resolve().parent
DEPS_DIR = ROOT / "deps"
RESULTS_DIR = DEPS_DIR / "rustc-perf"
TARGET_DIR = Path(TMP_DIR) / "large"
SIGHTGLASS = DEPS_DIR / "sightglass" / "benchmarks"

VARIANT_NAMES = ["LLVM", "LLVM O1", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote"]
# Variants whose crates are counted: how many TPDE compiles and how many fall back to LLVM (see count_crates)
CRATE_COUNT_VARIANTS = ["TPDE", "TPDE LLVM"]
BASELINE = "LLVM"
BUILD_ITERATIONS = 3
WORKLOAD_ITERATIONS = 3
# None uses all cores
CORES = [None, 8]

FALLBACK_WRAPPER = """#!/bin/bash
# Builds the crates in LLVM_CRATES with LLVM_RUSTC, all others with VARIANT_RUSTC.
# With REPORT_STABLE, build scripts that check the version don't see the nightly channel.
# With CRATE_LOG, every crate is appended to it as "crate<TAB>llvm" or "crate<TAB>variant" (only for counting).
if [[ -n ${REPORT_STABLE:-} && $1 == -vV ]]; then
  "$LLVM_RUSTC" -vV | sed 's/-nightly//'
  exit
fi
prev=""
crate=""
for arg in "$@"; do
  # we always pass this to llvm otherwise he thinks that cranelift builds without std, which leads to a crash
  [[ $arg == --emit=llvm-ir ]] && exec "$LLVM_RUSTC" "$@"
  [[ $prev == --crate-name ]] && crate=$arg
  prev=$arg
done
if [[ -n $crate && " $LLVM_CRATES " == *" $crate "* ]]; then
  [[ -n ${CRATE_LOG:-} ]] && printf '%s\tllvm\n' "$crate" >> "$CRATE_LOG"
  exec "$LLVM_RUSTC" "$@"
fi
[[ -n $crate && -n ${CRATE_LOG:-} ]] && printf '%s\tvariant\n' "$crate" >> "$CRATE_LOG"
exec "$VARIANT_RUSTC" "$@"
"""


@dataclass
class Workload:
    """Arguments of the binary, callables are called right before the run (e.g. to create an input)."""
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


DUCKDB_URL = "https://github.com/duckdb/duckdb/releases/download/v1.5.6/duckdb_cli-linux-amd64.zip"
TURSO_PERF = DEPS_DIR / "turso" / "perf"
# 15 creates a view, which a readonly database doesn't allow, 21 takes longer than 5 minutes
TPCH_QUERIES = [f"{query}" for query in range(1, 23) if query not in (15, 21)]
# Queries Turso supports that return rows and take at most a minute with TPDE
TPCDS_QUERIES = ["02", "06", "07", "27", "36", "38", "47", "50", "57", "59", "62", "66", "68", "76", "79", "84", "88",
                 "90", "95", "99"]


def duckdb():
    path = DEPS_DIR / "duckdb" / "duckdb"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        archive = path.parent / "duckdb.zip"
        urllib.request.urlretrieve(DUCKDB_URL, archive)
        zipfile.ZipFile(archive).extractall(path.parent)
        path.chmod(0o755)
    return path


def tpc_database(extension, generator, scale_factor=0.01):
    """The TPC-H and TPC-DS tables"""
    path = TARGET_DIR / f"{extension}.db"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)

    def query(sql):
        load = f"INSTALL {extension}; LOAD {extension}; CALL {generator}(sf={scale_factor});"
        return subprocess.run([duckdb(), "-csv", "-noheader", "-c", load + sql], check=True, capture_output=True,
                              text=True).stdout

    decimals = query("SELECT table_name, column_name FROM information_schema.columns "
                     "WHERE data_type LIKE 'DECIMAL%';").split()
    query("".join(f"ALTER TABLE {table} ALTER {column} TYPE DOUBLE;"
                  for table, column in (line.split(",") for line in decimals))
          + f"INSTALL sqlite; LOAD sqlite; ATTACH '{path}' AS out (TYPE sqlite); COPY FROM DATABASE memory TO out;")
    return path


def tpc_queries(name, directory, queries):
    path = TARGET_DIR / f"{name}.sql"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join((directory / f"{query}.sql").read_text() for query in queries))
    return path


def turso_tpc(name, extension, generator, directory, queries):
    return Workload(name, ["-q", "-m", "list", "--readonly", lambda: str(tpc_database(extension, generator)),
                           lambda: f".read {tpc_queries(name, directory, queries)}"])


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
    Project(
        name="turso",
        binary="tursodb",
        cargo_args=["-p", "turso_cli"],
        # TPDE some intrinsics, we can prevent them with those configs
        # REPORT_STABLE: we trick it into thinking it's not on NIGHTLY
        # -> then it doesn't compile an abort which no longer exists in the current nightly version
        env={"RUSTFLAGS": "--cfg rustix_use_libc --cfg aes_force_soft --cfg polyval_force_soft", "REPORT_STABLE": "1"},
        # More missing SIMD intrinsics, no fallback so we use LLVM
        llvm_crates=["tantivy_bitpacker", "rand_chacha", "aes", "simdutf8"],
        workloads=[
            turso_tpc("tpc-h", "tpch", "dbgen", TURSO_PERF / "tpc-h" / "queries", TPCH_QUERIES),
            turso_tpc("tpc-ds", "tpcds", "dsdgen", TURSO_PERF / "tpc-ds" / "queries", TPCDS_QUERIES),
        ],
    ),
    Project(
        name="rustfish",
        binary="rustfish",
        cargo_args=[],
        workloads=[
            # The bench of Stockfish: the default positions searched to depth 13 with a 16 MB hash table and one
            # thread, which is deterministic
            Workload("bench", ["bench", "16", "1", "13"]),
        ],
    ),
]


def results_file(cores):
    return RESULTS_DIR / (f"results_large_cores_{cores}.json" if cores else "results_large.json")


def crates_file():
    """{project: {variant: {"total": number of crates, "llvm": [crates compiled (partly) with LLVM]}}}"""
    return RESULTS_DIR / "results_large_crates.json"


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


def resolved(args):
    return [arg() if callable(arg) else arg for arg in args]


def timed(description, command, cores, **kwargs):
    """Wall time of the command, None if it failed."""
    start = time.perf_counter()
    output = run_task(description, pinned(command, cores), allow_failure=True, **kwargs)
    return None if output is None else time.perf_counter() - start


def build_command(project, variant, target_dir):
    """(command, env) building the project with the variant. TPDE LLVM falls back to LLVM for every module it can't
    compile by itself, so it builds the llvm_crates too."""
    settings = [*DEV_PROFILE, f"codegen-units={CGU_DEFAULT}", *BACKENDS[variant][1]]
    profile = [f"--config=profile.dev.{setting}" for setting in settings]
    env = {**project.env,
           "RUSTUP_TOOLCHAIN": NIGHTLY,
           "RUSTC": str(fallback_wrapper()),
           "VARIANT_RUSTC": variant_wrapper(variant),
           "LLVM_RUSTC": variant_wrapper("LLVM"),
           "LLVM_CRATES": "" if uses_llvm_tpde(variant) else " ".join(project.llvm_crates)}
    return ["cargo", "build", "--target-dir", str(target_dir), *profile, *resolved(project.cargo_args)], env


def build(project, variant, target_dir, cores):
    shutil.rmtree(target_dir, ignore_errors=True)
    command, env = build_command(project, variant, target_dir)
    return timed(f"Building {project.name} with {variant}", command, cores, cwd=project.path, extra_env=env)


def count_crates(project, variant):
    """{"total": number of crates, "llvm": [crates compiled (partly) with LLVM]} of a separate build that isn't
    measured: the llvm_crates, and with TPDE LLVM the crates in which it fell back to LLVM for at least one module
    (variants/fallback_check.sh, see src/fallbacks.py). Build scripts don't count. None if the build failed."""
    target_dir = TARGET_DIR / f"{project.name}-crates"
    shutil.rmtree(target_dir, ignore_errors=True)
    crate_log, fallback_log = TARGET_DIR / "crates.log", TARGET_DIR / "fallbacks.log"
    for log in (crate_log, fallback_log):
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")
    command, env = build_command(project, variant, target_dir)
    env["CRATE_LOG"] = str(crate_log)
    if uses_llvm_tpde(variant):
        env.update(FALLBACK_CHECK_RUSTC=env["VARIANT_RUSTC"], FALLBACK_CHECK_LOG=str(fallback_log),
                   VARIANT_RUSTC=str(CHECK_WRAPPER))
    output = run_task(f"Counting the crates of {project.name} with {variant}", command, allow_failure=True,
                      cwd=project.path, extra_env=env)
    shutil.rmtree(target_dir, ignore_errors=True)
    if output is None:
        return None

    crates = {}
    for line in crate_log.read_text().splitlines():
        crate, compiler = line.split("\t")
        crates[crate] = compiler
    fallbacks = {line.split("\t")[0] for line in fallback_log.read_text().splitlines()}
    crates = {crate: compiler for crate, compiler in crates.items() if not crate.startswith("build_script_")}
    return {"total": len(crates),
            "llvm": sorted(crate for crate, compiler in crates.items() if compiler == "llvm" or crate in fallbacks)}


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
                                         [binary, *resolved(workload.args)], cores)
                                   for _ in range(WORKLOAD_ITERATIONS)]
                        if None not in samples:
                            data["workloads"].setdefault(workload.name, {})[variant] = samples
                shutil.rmtree(target_dir, ignore_errors=True)
                save_results(results, cores)

    counts = json.loads(crates_file().read_text()) if crates_file().exists() else {}
    for project in PROJECTS:
        for variant in CRATE_COUNT_VARIANTS:
            if variant in counts.get(project.name, {}) and not rerun and not rerun_variant(variant):
                continue
            count = count_crates(project, variant)
            if count is not None:
                counts.setdefault(project.name, {})[variant] = count
                crates_file().write_text(json.dumps(counts, indent=2))


def evaluate():
    """A table per number of cores, a heatmap relative to BASELINE (a row per build and workload, a column per variant
    and cores) and the absolute times as bars, one plot for the builds and one for the workloads."""
    tables, builds, workloads, runs = [], [], [], []
    for cores in CORES:
        build_times, workload_times = {}, {}
        for project, data in load_results(cores).items():
            for variant, samples in data["build"].items():
                build_times.setdefault(variant, {})[project] = samples
            for workload, series in data["workloads"].items():
                for variant, samples in series.items():
                    workload_times.setdefault(variant, {})[f"{project}: {workload}"] = samples
        table = {variant: {**{f"{project} (build)": samples for project, samples in build_times.get(variant, {}).items()},
                           **workload_times.get(variant, {})}
                 for variant in {*build_times, *workload_times}}
        if table:
            name = f"{cores} cores" if cores else "all cores"
            print_table(table, f"Large benchmarks, {name}", baseline=BASELINE)
            tables.append(table)
            builds.append(build_times)
            workloads.append(workload_times)
            runs.append(Wrapper(name))
    evaluate_crates()
    generate_heatmap("large_benchmarks_heatmap", [relative_to_one_baseline(table, BASELINE) for table in tables], runs)
    generate_bars("large_benchmarks_compiletime", builds, runs, "Build time (s)")
    generate_bars("large_benchmarks_runtime", workloads, runs, "Runtime (s)")


def evaluate_crates():
    """Prints how many crates TPDE compiled and how many fell back to LLVM, and saves the numbers for the thesis as
    large:<project>:<variant>:crates (all), :tpde_crates (compiled by TPDE) and :llvm_crates (fell back)."""
    if not crates_file().exists():
        return
    for project, variants in json.loads(crates_file().read_text()).items():
        for variant, count in variants.items():
            llvm = len(count["llvm"])
            print(f"{project} with {variant}: {count['total'] - llvm} of {count['total']} crates compiled by TPDE, "
                  f"{llvm} fell back to LLVM" + (f" ({', '.join(count['llvm'])})" if llvm else ""))
            key = f"large:{project}:" + re.sub(r"[^\w.:+-]", "_", variant)
            save_result(f"{key}:crates", count["total"])
            save_result(f"{key}:tpde_crates", count["total"] - llvm)
            save_result(f"{key}:llvm_crates", llvm)


if __name__ == "__main__":
    run_setup()
    run()
    evaluate()
