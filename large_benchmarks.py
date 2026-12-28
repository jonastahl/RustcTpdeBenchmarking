import json
import shutil
import statistics
import subprocess
import time
import tomllib
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from src.benchmarks import DEV_PROFILE, GENERATED_DIR, variant_wrapper
from src.config import BACKENDS, NIGHTLY, CGU_DEFAULT
from src.fallbacks import CHECK_WRAPPER, uses_llvm_tpde
from src.helper import TMP_DIR, print_table, run_task
from src.plots.bars import generate_bars
from src.plots.data import relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import Wrapper, save_result

ROOT = Path(__file__).resolve().parent
DEPS_DIR = ROOT / "deps"
RESULTS_DIR = DEPS_DIR / "rustc-perf"
TARGET_DIR = Path(TMP_DIR) / "large"
SIGHTGLASS = DEPS_DIR / "sightglass" / "benchmarks"

BACKEND_NAMES = ["LLVM", "Cranelift", "TPDE-LLVM", "Zunder", "Zunder inline", "Zunder inline,promote"]

CRATE_COUNT_VARIANTS = ["Zunder", "TPDE-LLVM"]
BASELINE = "LLVM"
BUILD_ITERATIONS = 3
WORKLOAD_ITERATIONS = 3
CORES = [8]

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
    name: str
    args: list


@dataclass
class Project:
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
    manifest = tomllib.loads((DEPS_DIR / "wasmtime" / "Cargo.toml").read_text())
    return ",".join(feature for feature in manifest["features"]["default"] if feature != "stack-switching")


def wasmtime_compile(name, wasm):
    return Workload(name, ["compile", "-C", "parallel-compilation=n", "-C", "cache=n", str(SIGHTGLASS / wasm),
                           "-o", "/dev/null"])


DUCKDB_URL = "https://github.com/duckdb/duckdb/releases/download/v1.5.6/duckdb_cli-linux-amd64.zip"
TURSO_PERF = DEPS_DIR / "turso" / "perf"
# Purely read-only query -> excludes 15, 21 takes too long
TPCH_QUERIES = [f"{query}" for query in range(1, 23) if query not in (15, 21)]
# Supported queries taking less than a minute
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
        # Otherwise turso sets some crates on opt-level 3
        cargo_args=["-p", "turso_cli",
                    *[f"--config=profile.dev.package.{package}.opt-level=0"
                      for package in ("turso_macros", "syn", "proc-macro2", "quote", "similar")]],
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
    start = time.perf_counter()
    output = run_task(description, pinned(command, cores), allow_failure=True, **kwargs)
    return None if output is None else time.perf_counter() - start


def build_command(project, backend, target_dir):
    settings = [*DEV_PROFILE, f"codegen-units={CGU_DEFAULT}", *BACKENDS[backend][1]]
    profile = [f"--config=profile.dev.{setting}" for setting in settings]
    env = {**project.env,
           "RUSTUP_TOOLCHAIN": NIGHTLY,
           "RUSTC": str(fallback_wrapper()),
           "VARIANT_RUSTC": variant_wrapper(backend),
           "CARGO_INCREMENTAL": "0",
           "LLVM_RUSTC": variant_wrapper("LLVM"),
           "LLVM_CRATES": "" if uses_llvm_tpde(backend) else " ".join(project.llvm_crates)}
    return ["cargo", "build", "--target-dir", str(target_dir), *profile, *resolved(project.cargo_args)], env


def build(project, backend, target_dir, cores):
    shutil.rmtree(target_dir, ignore_errors=True)
    command, env = build_command(project, backend, target_dir)
    return timed(f"Building {project.name} with {backend}", command, cores, cwd=project.path, extra_env=env)


def count_crates(project, backend):
    """How many crates of the compilation fell back to LLVM"""
    target_dir = TARGET_DIR / f"{project.name}-crates"
    shutil.rmtree(target_dir, ignore_errors=True)
    crate_log, fallback_log = TARGET_DIR / "crates.log", TARGET_DIR / "fallbacks.log"
    for log in (crate_log, fallback_log):
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")
    command, env = build_command(project, backend, target_dir)
    env["CRATE_LOG"] = str(crate_log)
    if uses_llvm_tpde(backend):
        env.update(FALLBACK_CHECK_RUSTC=env["VARIANT_RUSTC"], FALLBACK_CHECK_LOG=str(fallback_log),
                   VARIANT_RUSTC=str(CHECK_WRAPPER))
    output = run_task(f"Counting the crates of {project.name} with {backend}", command, allow_failure=True,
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


def complete(results, project, backend):
    data = results.get(project.name, {})
    return (backend in data.get("build", {})
            and all(backend in data.get("workloads", {}).get(workload.name, {}) for workload in project.workloads))


def run(rerun: bool, rerun_backends: list[str]):
    for cores in CORES:
        results = load_results(cores)
        for project in PROJECTS:
            for backend in BACKEND_NAMES:
                purge = rerun or backend in (rerun_backends or [])
                if complete(results, project, backend) and not purge:
                    continue
                data = results.setdefault(project.name, {"build": {}, "workloads": {}})
                data["build"].pop(backend, None)
                for series in data["workloads"].values():
                    series.pop(backend, None)

                target_dir = TARGET_DIR / project.name
                builds = [build(project, backend, target_dir, cores) for _ in range(BUILD_ITERATIONS)]
                if None not in builds:
                    data["build"][backend] = builds
                    binary = str(target_dir / "debug" / project.binary)
                    for workload in project.workloads:
                        samples = [timed(f"Running {project.name} {workload.name} ({backend})",
                                         [binary, *resolved(workload.args)], cores)
                                   for _ in range(WORKLOAD_ITERATIONS)]
                        if None not in samples:
                            data["workloads"].setdefault(workload.name, {})[backend] = samples
                shutil.rmtree(target_dir, ignore_errors=True)
                save_results(results, cores)

    counts = json.loads(crates_file().read_text()) if crates_file().exists() else {}
    for project in PROJECTS:
        for backend in CRATE_COUNT_VARIANTS:
            purge = rerun or backend in (rerun_backends or [])
            if backend in counts.get(project.name, {}) and not purge:
                continue
            count = count_crates(project, backend)
            if count is not None:
                counts.setdefault(project.name, {})[backend] = count
                crates_file().write_text(json.dumps(counts, indent=2))


def evaluate():
    tables, builds, workloads, runs = [], [], [], []
    for cores in CORES:
        build_times, workload_times = {}, {}
        for project, data in load_results(cores).items():
            for backend, samples in data["build"].items():
                if backend not in BACKEND_NAMES:
                    continue
                build_times.setdefault(backend, {})[project] = samples
            for workload, series in data["workloads"].items():
                for backend, samples in series.items():
                    if backend not in BACKEND_NAMES:
                        continue
                    workload_times.setdefault(backend, {})[f"{project}: {workload}"] = samples
        table = {backend: {**{f"{project} (build)": samples for project, samples in build_times.get(backend, {}).items()},
                           **workload_times.get(backend, {})}
                 for backend in {*build_times, *workload_times}}
        if table:
            name = f"{cores} cores" if cores else "all cores"
            print_table(table, f"Large benchmarks, {name}", baseline=BASELINE)
            tables.append(table)
            builds.append(build_times)
            workloads.append(workload_times)
            runs.append(Wrapper(name))
    generate_heatmap("large_benchmarks_heatmap", [relative_to_one_baseline(table, BASELINE) for table in tables], runs)

    assert len(CORES) == 1
    relative_builds = relative_to_one_baseline(builds[0], BASELINE)
    generate_bars("large_benchmarks_compiletime", relative_builds, f"Build time relative to {BASELINE} O0")
    generate_bars("large_benchmarks_runtime", relative_to_one_baseline(workloads[0], BASELINE),
                  f"Runtime relative to {BASELINE} O0")

    for backend, benchmarks in builds[0].items():
        for benchmark, val in benchmarks.items():
            save_result(f"large_{backend.replace(' ', '_').replace(',', '_')}_{benchmark.replace(' (build)', '')}_abs",
                        f"{statistics.median(val)*1000:.1f} ms")

    for backend, benchmarks in relative_builds.items():
        for benchmark, val in benchmarks.items():
            save_result(f"large_{backend.replace(' ', '_').replace(',', '_')}_{benchmark.replace(' (build)', '')}",
                        f"{(val - 1)*100:.1f}%")

