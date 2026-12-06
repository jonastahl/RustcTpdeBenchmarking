import json
import os
import re
from pathlib import Path

from src.config import BASELINE, EX_COMPILE_TESTS
from src.helper import print_table
from src.runs import CompileTimeConfig

COLLECTOR_DIR = Path(__file__).resolve().parent.parent / "deps/rustc-perf"
LOG_DIR = Path(os.environ.get("CARGO_HOME", "~/.cargo")).expanduser() / "log"

CARGO_CONFIGS = ["unstable.build-analysis=true", "unstable.section-timings=true", "build.analysis.enabled=true"]

CODEGEN = "codegen"


class Tracker:
    """The sections are written out to a log file so we need to read it from there..."""

    # The collector runs the benchmarks one after another, printing both before any cargo invocation of the benchmark
    RUNNING = re.compile(r"(?:Preparing|Running) ([^\s:]+)")

    def __init__(self, db, backend):
        self.current = None # currently running benchmark
        self.processed_benchmarks = []
        self.seen = set(LOG_DIR.glob("*.jsonl")) # already existing logs
        self.db = db
        self.backend = backend

    def collect(self):
        for log in sorted(set(LOG_DIR.glob("*.jsonl")) - self.seen):
            self.seen.add(log)
            sections = parse_log(log)
            log.unlink()
            if sections is None:
                continue
            if self.current is None:
                print(f"No benchmark was running when {log.name} was written, skipped")
                continue
            self.add_section(sections)
            self.processed_benchmarks.append(self.current)

    def on_line(self, line):
        if match := self.RUNNING.match(line.strip()):
            self.collect()
            self.current = match.group(1)

    def finish(self):
        self.collect()

    def add_section(self, results):
        file = sections_file(self.db)
        stored = json.loads(file.read_text()) if file.exists() else {}

        entry = stored.setdefault(self.backend, {}).setdefault(self.current, {})
        if self.current not in self.processed_benchmarks:
            entry.clear()
        for section, seconds in results.items():
            entry.setdefault(section, []).append(seconds)
        file.write_text(json.dumps(stored, indent=1))

def parse_log(log):
    """find start and end of requested sections"""
    requested, begins, sections = set(), {}, {}
    for line in log.read_text().splitlines():
        event = json.loads(line)
        reason = event["reason"]
        if reason == "unit-registered" and event.get("requested"):
            requested.add(event["index"])
        elif reason == "unit-section-started" and event["index"] in requested:
            begins[event["section"]] = event["elapsed"]
        elif reason == "unit-section-finished" and event["index"] in requested and event["section"] in begins:
            section = event["section"]
            sections[section] = sections.get(section, 0.0) + event["elapsed"] - begins.pop(section)
    if CODEGEN not in sections:
        return None
    return sections

def remove_sections(db: str, backend=None):
    file = sections_file(db)
    if backend is None:
        file.unlink(missing_ok=True)
    elif file.exists():
        stored = json.loads(file.read_text())
        stored.pop(backend, None)
        file.write_text(json.dumps(stored, indent=1))


def section_codegen_results(db: str, config: CompileTimeConfig, backends: set[str]):
    """Prints and returns {variant: {benchmark: samples}}"""
    file = sections_file(db)
    stored = json.loads(file.read_text()) if file.exists() else {}
    results = {backend: {benchmark: sections[CODEGEN]
                         for benchmark, sections in series.items()
                         if CODEGEN in sections and not benchmark.startswith(tuple(EX_COMPILE_TESTS))}
               for backend, series in stored.items()
               if backend in backends}
    from src.fallbacks import compiletime_fallbacks
    print_table(results, f"Section {CODEGEN} ", BASELINE, marked=compiletime_fallbacks(config))
    return results


def sections_file(db):
    """We store section results reparately as db doesn't store them by default"""
    return COLLECTOR_DIR / f"{db.removesuffix('.db')}_sections.json"