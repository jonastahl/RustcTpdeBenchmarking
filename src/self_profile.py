import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

from src.benchmarks import COMPILE_BENCH_ROOT, ROOT, BackendTask, COMPILE_ITERATIONS, DEV_PROFILE
from src.config import HOST, TOOLCHAIN, BASELINE, LLVM_PASS_OPTIMIZATIONS
from src.helper import TMP_DIR, run_task, print_table
from src.runs import CompileTimeConfig

HEADER_IR_crate = "IR generation crate"
HEADER_IR_modules = "IR generation modules"
HEADER_OPT = "Optimization"
HEADER_LTO = "LTO"
HEADER_OBJ = "Obj generation"
HEADER_LINK = "Linking"
HEADER_TOTAL = "Total cpu time"

LLVM_OPT = ["LLVM_module_optimize"]
LLVM_LTO = ["LLVM_thin_lto_global_analysis", "LLVM_thin_lto_optimize"]
LINK = ["link"]

# Phases of the object generation as in the TPDE paper plus the optimizations, by the events that measure them. Whatever
# they don't cover is misc, mostly symbols, globals, writing the object file and the overhead of the measurement.
# The *_ns are recorded as artifact sizes by RustcTpde, as an event per function is too expensive
MISC = "Misc"
OBJ_PHASES_TPDE = {
    "Optimization": ["TPDE_module_optimize"],
    "Prepass": ["tpde_preparation_ns"],
    "Analysis": ["tpde_analysis_ns"],
    "CodeGen": ["tpde_codegen_ns"],
}
# From LLVM's time trace, OptModule is the codegen pipeline of LLVM for the modules TPDE-LLVM can't compile
OBJ_PHASES_TPDE_LLVM = {
    "Optimization": LLVM_OPT,
    "Prepass": ["TPDE_Prepass"],
    "Analysis": ["TPDE_Analysis"],
    "CodeGen": ["TPDE_CodeGen"],
    "LLVM fallback": ["OptModule"],
}
OBJ_PHASES_CRANELIFT = {
    "Optimization": ["Remove unreachable blocks", "Remove constant phi-nodes"],
    "Analysis": ["Control flow graph", "Dominator tree"],
    "ISel": ["VCode lowering"],
    "RegAlloc": ["Register allocation"],
    "Encoding": ["VCode emission"],  # includes its finalization
}

BACKEND_TPDE = ROOT / "deps/RustcTpde/target/release/librustc_codegen_tpde.so"
BACKEND_TPDE_NO_CACHE = ROOT / "deps/RustcTpde/target-no-cache/release/librustc_codegen_tpde.so"

BACKENDS = {
    "LLVM": {
        "flag": "",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": LLVM_OPT,
        "lto": LLVM_LTO,
        "obj": ["LLVM_module_codegen_emit_obj"],
    },
    "LLVM O1": {
        "flag": "",
        "opt_level": 1,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": LLVM_OPT,
        "lto": LLVM_LTO,
        "obj": ["LLVM_module_codegen_emit_obj"],
    },
    "LLVM O2": {
        "flag": "",
        "opt_level": 2,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": LLVM_OPT,
        "lto": LLVM_LTO,
        "obj": ["LLVM_module_codegen_emit_obj"],
    },
    "LLVM O3": {
        "flag": "",
        "opt_level": 3,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": LLVM_OPT,
        "lto": LLVM_LTO,
        "obj": ["LLVM_module_codegen_emit_obj"],
    },
    **{
        name: {
            "flag": f"-Cpasses={LLVM_PASS_OPTIMIZATIONS[name][0]}",
            "ir_crate": ["codegen_crate"],
            "ir_module": ["codegen_module"],
            "opt": LLVM_OPT,
            "lto": LLVM_LTO,
            "obj": ["LLVM_module_codegen_emit_obj"],
        }
        for name in ("inline", "inl+sroa+sccp+simplifycfg_min")
    },
    "Zunder": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE}",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    "Zunder no-cache": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE_NO_CACHE}",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    "Zunder inline": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE} -Cllvm-args=inline=yes",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    "Zunder inline,promote": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE} -Cllvm-args=inline=yes -Cllvm-args=promote=yes",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    "Zunder MIR2": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE}",
        "opt_level": 2,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    "Zunder inline MIR2": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE} -Cllvm-args=inline=yes",
        "opt_level": 2,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    "Zunder inline,promote MIR2": {
        "flag": f"-Zcodegen-backend={BACKEND_TPDE} -Cllvm-args=inline=yes -Cllvm-args=promote=yes",
        "opt_level": 2,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": ["TPDE_module_optimize"],
        "lto": [],
        "obj": ["TPDE_module_codegen_emit_obj"],
    },
    **{
        f"Zunder inline {cost}": {
            "flag": f"-Zcodegen-backend={BACKEND_TPDE} -Cllvm-args=inline=yes",
            "env": {"TPDE_INLINE_COST": str(cost)},
            "ir_crate": ["codegen_crate"],
            "ir_module": ["codegen_module"],
            "opt": ["TPDE_module_optimize"],
            "lto": [],
            "obj": ["TPDE_module_codegen_emit_obj"],
        }
        for cost in [10, 20, 50, 100, 500]
    },
    "TPDE-LLVM": {
        "flag": f"-Zllvm-tpde",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": LLVM_OPT,
        "lto": LLVM_LTO,
        "obj": ["LLVM_module_codegen_emit_obj"],
    },
    # The self-profile has no phases of TPDE-LLVM, only LLVM's time trace. Separate as the trace makes it slower
    "TPDE-LLVM traced": {
        "flag": f"-Zllvm-tpde",
        "time_trace": True,
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen_module"],
        "opt": LLVM_OPT,
        "lto": LLVM_LTO,
        "obj": ["LLVM_module_codegen_emit_obj"],
    },
    "Cranelift": {
        "flag": "-Zcodegen-backend=cranelift",
        "ir_crate": ["codegen_crate"],
        "ir_module": ["codegen cgu"],
        "opt": ["Remove unreachable blocks", "Remove constant phi-nodes"],
        "lto": [],
        "obj": ["compile functions", "compile assembly", "write object file"],
    },
}

def object_phases(backend, content):
    """{phase: seconds} of the object generation with the optimizations, None if the profile has no phases"""
    config, artifacts = BACKENDS[backend], content["artifacts"]
    if backend == "Cranelift":
        phases, total = OBJ_PHASES_CRANELIFT, config["obj"]  # its optimizations are part of compile functions
    elif backend.startswith("Zunder") and "tpde_codegen_ns" in artifacts:
        phases, total = OBJ_PHASES_TPDE, [*config["opt"], *config["obj"]]
    elif "TPDE_CodeGen" in content["times"]:
        phases, total = OBJ_PHASES_TPDE_LLVM, [*config["opt"], *config["obj"]]
    else:
        return None
    seconds = {**content["times"], **{name: ns * 1e-9 for name, ns in artifacts.items() if name.endswith("_ns")}}
    phase = lambda events: sum(seconds.get(event, 0.0) for event in events)
    times = {name: phase(events) for name, events in phases.items()}
    return {**times, MISC: max(phase(total) - sum(times.values()), 0.0)}

SUMMARY_FILE = "summary.json"
IR_SIZE_FILE = "ir_bytes.json"
IRSIZE = Path(TMP_DIR) / "irsize"

def run_self_profile(backend: BackendTask,
                     benchmarks: set[str],
                     ir_size: bool,
                     config: CompileTimeConfig):
    backend_config = BACKENDS[backend.name]
    key = backend_key(backend.name)

    for benchmark in sorted(benchmarks):
        bench_dir = COMPILE_BENCH_ROOT / benchmark

        target_dir = Path(TMP_DIR) / f"target-prof-{benchmark}-{key}"
        prof_dir = bench_dir / f"prof-{key}" / config.compact()

        if backend.purge:
            shutil.rmtree(prof_dir, ignore_errors=True)

        for iteration in range(COMPILE_ITERATIONS):
            iteration_dir = prof_dir / str(iteration)
            if iteration_dir.exists():
                continue
            description = f"Self profile {config.name()}: {backend.name}, {benchmark} ({iteration + 1}/{COMPILE_ITERATIONS})"

            # Build into separate first to not overwrite last result
            partial_dir = prof_dir / f"{iteration}.partial"
            shutil.rmtree(partial_dir, ignore_errors=True)
            shutil.rmtree(target_dir, ignore_errors=True)

            rustflags = f"{backend_config['flag']} -Zthreads={config.threads}"

            output = run_task(description,
                     [
                         "taskset", "--cpu-list", f"0-{config.cores - 1}",
                         "env", f"RUSTFLAGS={rustflags}",
                         *[f"{variable}={value}" for variable, value in backend_config.get("env", {}).items()],
                         *cargo_build(benchmark, target_dir, profile_settings(backend_config, config),
                                      [f"-Zself-profile={partial_dir}",
                                       *(["-Zllvm-time-trace"] if backend_config.get("time_trace") else [])]),
                     ],
                     cwd=bench_dir,
                     allow_failure=True)

            if output is None:
                shutil.rmtree(prof_dir, ignore_errors=True)
                break
            if not find_profiles(partial_dir):
                print(f"Skipping <{description}>: no self-profiles, probably a proc-macro crate")
                shutil.rmtree(prof_dir, ignore_errors=True)
                break
            build_summary(description, partial_dir, time_trace_totals(target_dir))
            partial_dir.rename(iteration_dir)
            drop_raw_profiles(iteration_dir)
        shutil.rmtree(target_dir, ignore_errors=True)

        if ir_size and "LLVM" in backend.name and prof_dir.exists() and not (prof_dir / IR_SIZE_FILE).exists() \
            and "TPDE" not in backend.name:
            measure_llvm_ir(benchmark, backend_config, prof_dir, target_dir, config)

def backend_key(name):
    return name.lower().replace(" ", "-")

def profile_dir(benchmark, backend, config):
    return COMPILE_BENCH_ROOT / benchmark / f"prof-{backend_key(backend)}" / config.compact()

def profile_settings(backend_config, config):
    profile = dict(setting.split("=", 1) for setting in DEV_PROFILE)
    if "opt_level" in backend_config:
        profile["opt-level"] = str(backend_config["opt_level"])
    profile["codegen-units"] = str(config.cgu)
    return profile

def cargo_build(benchmark, target_dir, profile, rustc_args=()):
    file = COMPILE_BENCH_ROOT / benchmark / "perf-config.json"
    test_config = json.loads(file.read_text()) if file.exists() else {}
    rustc_opts = [*test_config.get("cargo_rustc_opts", "").split(), *rustc_args]

    return ["cargo", TOOLCHAIN, "rustc",
            "--target", HOST,
            "--target-dir", str(target_dir),
            *[arg for setting, value in profile.items() for arg in ("--config", f"profile.dev.{setting}={value}")],
            *test_config.get("cargo_opts", "").split(),
            *(["--", *rustc_opts] if rustc_opts else [])]

def find_profiles(folder):
    return [profile for profile in folder.glob("*.mm_profdata") if not profile.name.startswith("___-")]

def time_trace_totals(target_dir):
    """{event: seconds} of LLVM's time trace, summed up over all threads"""
    totals = defaultdict(float)
    for file in target_dir.rglob("*.llvm_timings.json"):
        for event in json.loads(file.read_text())["traceEvents"]:
            if event["name"].startswith("Total "):
                totals[event["name"].removeprefix("Total ")] += event["dur"] * 1e-6
    return totals

def build_summary(description, folder, trace):
    file = folder / SUMMARY_FILE
    if file.exists():
        return json.loads(file.read_text())

    raw = find_profiles(folder)
    if not raw:
        raise FileNotFoundError(f"{folder} has neither {SUMMARY_FILE} nor self-profiles")
    times = defaultdict(float)
    artifacts = defaultdict(int)
    total = 0.0
    names = []
    for profile in raw:
        profile_times, profile_total, profile_artifacts = summarize(f"{description}, {profile.name}", profile)
        names.append(profile.name)
        total += profile_total
        for event, time in profile_times.items():
            times[event] += time
        for name, size in profile_artifacts.items():
            artifacts[name] += size
    times.update(trace)
    summary = {"profiles": sorted(names), "total": total, "times": dict(times), "artifacts": dict(artifacts)}
    file.write_text(json.dumps(summary))
    return summary

def summarize(description, profile):
    output = run_task("Fetch self perf results of " + description,
                      ["summarize", "summarize", str(profile)])
    times = {}
    artifacts = {}
    total = 0.0
    for line in output.splitlines():
        match = re.fullmatch(r"Total cpu time: (.+)", line.strip())
        if match:
            total = parse_seconds(match.group(1))
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and (match := re.fullmatch(r"(\d+) bytes", cells[1])): # ir size
            artifacts[cells[0]] = int(match.group(1))
            continue
        if len(cells) < 4 or not re.fullmatch(r"[\d.]+\s*(ns|µs|us|ms|s)", cells[3]): # times
            continue
        times[cells[0].rstrip(" .")] = parse_seconds(cells[3])
    return times, total, artifacts

UNITS = {"ns": 1e-9, "µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0}
def parse_seconds(text: str):
    match = re.fullmatch(r"([\d.]+)\s*(ns|µs|us|ms|s)", text.strip())
    return float(match.group(1)) * UNITS[match.group(2)]

def drop_raw_profiles(folder):
    if (folder / SUMMARY_FILE).exists():
        for profile in folder.glob("*.mm_profdata"):
            profile.unlink()

def measure_llvm_ir(benchmark, backend_config, prof_dir, target_dir, config):
    shutil.rmtree(target_dir, ignore_errors=True)
    output = run_task(f"Build {benchmark} with LLVM IR files",
                      [
                          "env", f"RUSTFLAGS=-Znext-solver=coherence {backend_config['flag']}",
                          *[f"{variable}={value}" for variable, value in backend_config.get("env", {}).items()],
                          *cargo_build(benchmark, target_dir, profile_settings(backend_config, config),
                                       ["-Csave-temps"]),
                      ],
                      cwd=COMPILE_BENCH_ROOT / benchmark,
                      allow_failure=True)
    if output is None:
        return

    build_llvm_tool("irsize.c", IRSIZE)

    modules = defaultdict(list)
    for module in target_dir.rglob("*.no-opt.bc"):
        # Named <crate>-<hash>.<codegen unit>.rcgu.no-opt.bc
        modules[module.name.split(".")[0].rsplit("-", 1)[0]].append(str(module))
    sizes = {}
    for crate, files in modules.items():
        output = run_task(f"Measure the LLVM IR of {crate}", [str(IRSIZE), *files])
        sizes[crate] = sum(int(line.rsplit(" ", 1)[1]) for line in output.splitlines())
    (prof_dir / IR_SIZE_FILE).write_text(json.dumps(sizes))
    shutil.rmtree(target_dir, ignore_errors=True)

def build_llvm_tool(source, output):
    """Builds on of our c tools again our use LLVM version"""
    sysroot = Path(run_task("Find the sysroot", ["rustc", TOOLCHAIN, "--print", "sysroot"]))
    library = next((sysroot / "lib").glob("libLLVM*.so*"))
    run_task(f"Compile {source}",
             ["cc", "-O2", str(ROOT / "src" / source), str(library), f"-Wl,-rpath,{library.parent}", "-o", str(output)])

##### RESULTS #####

def self_profile_results(config: CompileTimeConfig,
                         backends: dict[str, tuple[set[str], bool]]):
    """Prints and returns the requested results in
    {
        benchmark: {
            "phases": { backend: { phase: [samples] }},
            "obj_phases": { backend: { phase: [samples] }},
            "ir_size": { backend: int }
        }
    }"""

    results = {}
    for backend, (benchmarks, ir_size) in backends.items():
        backend_config = BACKENDS[backend]

        for benchmark in benchmarks:
            prof_dir = profile_dir(benchmark, backend, config)
            results.setdefault(benchmark, {"phases": {}, "obj_phases": {}, "ir_size": {}})

            phases = {
                HEADER_IR_crate: [],
                HEADER_IR_modules: [],
                HEADER_OPT: [],
                HEADER_OBJ: [],
                HEADER_LTO: [],
                HEADER_LINK: [],
                HEADER_TOTAL: [],
            }

            for i in range(COMPILE_ITERATIONS):
                file = prof_dir / str(i) / SUMMARY_FILE
                if not file.exists():
                    continue

                content = json.loads(file.read_text())
                phases[HEADER_TOTAL].append(content["total"])

                phase = lambda events: sum((content["times"].get(event, 0.0) for event in events), 0.0)
                phases[HEADER_IR_crate].append(phase(backend_config["ir_crate"]))
                phases[HEADER_IR_modules].append(phase(backend_config["ir_module"]))
                phases[HEADER_OPT].append(phase(backend_config["opt"]))
                phases[HEADER_LTO].append(phase(backend_config["lto"]))
                phases[HEADER_OBJ].append(phase(backend_config["obj"]))
                phases[HEADER_LINK].append(phase(LINK))
                for name, seconds in (object_phases(backend, content) or {}).items():
                    results[benchmark]["obj_phases"].setdefault(backend, {}).setdefault(name, []).append(seconds)

                if ir_size and "Zunder" in backend and "LLVM" not in backend:
                    results[benchmark]["ir_size"][backend] = content["artifacts"].get("tpde_ir_bytes", 0) or None
            if not phases[HEADER_TOTAL]:
                continue
            results[benchmark]["phases"][backend] = phases

            if ir_size and "LLVM" in backend and "TPDE" not in backend:
                file = prof_dir / IR_SIZE_FILE
                if not file.exists():
                    continue
                content = json.loads(file.read_text())
                results[benchmark]["ir_size"][backend] = sum(content.values())


    for benchmark, entry in sorted(results.items()):
        if entry["phases"]:
            print_table(entry["phases"], f"Self profile {benchmark} ({config.name()})", BASELINE)
            print_ir_sizes(entry["ir_size"])

    return results

def print_ir_sizes(sizes):
    print("IR sizes: ", ", ".join([f"{backend}: {size}" for backend, size in sizes.items()]))
