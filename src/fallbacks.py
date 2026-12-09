import json
import re
import shutil

from src.config import BACKENDS, ROOT, RT_PREFIX
from src.benchmarks import BACKENDS_DIR, compiletime_command, runtime_benchmark_groups, variant_wrapper
from src.helper import TMP_DIR, run_task
from src.runs import CompileTimeConfig, RunTimeConfig

COLLECTOR_DIR = ROOT / "deps/rustc-perf"
CHECK_WRAPPER = BACKENDS_DIR / "fallback_check.sh"
CHECK_DIR = TMP_DIR / "fallback_check"
LLVM_TPDE_FLAG = "-Zllvm-tpde"

# Crates that aren't part of a runtime benchmark binary
BUILD_ONLY_CRATE = re.compile(r"^build_script_")
BUILD_ONLY_TYPES = {"proc-macro"}


def uses_llvm_tpde(backend):
    """Whether the variant compiles with -Zllvm-tpde and might fall back to LLVM"""
    script, _, *flags = BACKENDS[backend]
    return LLVM_TPDE_FLAG in (BACKENDS_DIR / script).read_text() or any(
        flag.startswith(LLVM_TPDE_FLAG) for flag in (flags[0] if flags else []))


def fallbacks_file(suite, cgu):
    return COLLECTOR_DIR / f"fallbacks_suite_{suite}_cgu{cgu}.json"


def load(file):
    return json.loads(file.read_text()) if file.exists() else {}


def store(file, backend, results):
    stored = load(file)
    stored[backend] = results
    file.write_text(json.dumps(stored, indent=1, sort_keys=True))


def to_check(backends, file):
    """The backends of the tasks (BackendTask) that use TPDE LLVM and weren't checked yet or are rerun"""
    stored = load(file)
    return [backend.name for backend in backends
            if uses_llvm_tpde(backend.name) and (backend.purge or backend.name not in stored)]


def check_fallbacks(backends, config: CompileTimeConfig):
    """Checks the benchmarks of the suite of the config with its codegen units (the other settings don't matter)"""
    file = fallbacks_file(config.suite, config.cgu)
    for backend in to_check(backends, file):
        shutil.rmtree(CHECK_DIR, ignore_errors=True)
        CHECK_DIR.mkdir(parents=True)
        log = CHECK_DIR / "fallbacks.log"
        log.touch()
        tracker = LogTracker(log)
        output = run_task(f"Checking LLVM fallbacks of {backend} (suite={config.suite} cgu={config.cgu})",
                          compiletime_command(backend, config, str(CHECK_DIR / "check.db"), 1, str(CHECK_WRAPPER)),
                          cwd=COLLECTOR_DIR,
                          allow_failure=True,
                          extra_env=check_env(backend, log),
                          on_line=tracker.on_line)
        tracker.finish()
        # Without results the check failed, not storing them lets the next run check again
        if output is None or not tracker.entries:
            print(f"Checking the LLVM fallbacks of {backend} failed, nothing stored")
            continue
        results = {benchmark: {
            "measured": sorted({crate for crate, primary, _ in entries if primary}),
            "any": sorted({crate for crate, _, types in entries
                           if not BUILD_ONLY_CRATE.match(crate) and not BUILD_ONLY_TYPES & set(types)}),
        } for benchmark, entries in tracker.entries.items()}
        store(file, backend, results)
        report(backend, results)
    shutil.rmtree(CHECK_DIR, ignore_errors=True)


def check_env(backend, log):
    return {"FALLBACK_CHECK_RUSTC": variant_wrapper(backend), "FALLBACK_CHECK_LOG": str(log)}


def parse_log(log):
    """[(crate, primary, [crate types])] of the log of fallback_check.sh"""
    entries = []
    for line in log.read_text().splitlines():
        crate, primary, types = line.split("\t")
        entries.append((crate, primary == "primary", types.split()))
    return entries


def report(backend, results):
    for kind in ("measured", "any"):
        fallbacks = {benchmark: crates[kind] for benchmark, crates in results.items() if crates[kind]}
        print(f"{backend} fell back to LLVM in {len(fallbacks)} of {len(results)} benchmarks ({kind} crates)"
              + "".join(f"\n  {benchmark}: {', '.join(crates)}" for benchmark, crates in sorted(fallbacks.items())))


class LogTracker:
    """Assigns the entries of the log to the benchmark the collector is running, it runs them one after another and
    prints before any cargo invocation of a benchmark which one it is"""
    RUNNING = re.compile(r"(?:Preparing|Running) ([^\s:]+)")

    def __init__(self, log, parse=parse_log):
        self.log = log
        self.parse = parse  # all entries of the log
        self.read = 0  # entries of the log that are already assigned
        self.current = None
        self.entries = {}  # {benchmark: [entries of parse, by default (crate, primary, types)]}

    def collect(self):
        entries = self.parse(self.log)
        new, self.read = entries[self.read:], len(entries)
        if self.current is not None:
            self.entries.setdefault(self.current, []).extend(new)
        elif new:
            print(f"No benchmark was running when {len(new)} fallbacks were logged, skipped")

    def on_line(self, line):
        if match := self.RUNNING.match(line.strip()):
            self.collect()
            self.current = match.group(1)

    def finish(self):
        self.collect()


##### RESULTS #####

def compiletime_fallbacks(config: CompileTimeConfig):
    """{backend: {benchmarks whose measured crate fell back}}"""
    return {backend: {benchmark for benchmark, crates in results.items() if crates["measured"]}
            for backend, results in load(fallbacks_file(config.suite, config.cgu)).items()}


def runtime_fallbacks(config: RunTimeConfig):
    """{backend: {benchmarks of which any crate of their group fell back}}"""
    groups = runtime_benchmark_groups()
    return {backend: {benchmark for name, crates in results.items() if crates["any"]
                      for benchmark in groups.get(name.removeprefix(RT_PREFIX), [])}
            for backend, results in load(fallbacks_file("runtime", config.cgu)).items()}
