import json
import re
import shutil
from pathlib import Path

from src.benchmarks import BACKENDS_DIR, compiletime_command, variant_wrapper
from src.config import ROOT
from src.fallbacks import LogTracker
from src.helper import TMP_DIR, run_task
from src.runs import CompileTimeConfig
from src.self_profile import build_llvm_tool

COLLECTOR_DIR = ROOT / "deps/rustc-perf"
CHECK_WRAPPER = BACKENDS_DIR / "seldag_fallback_check.sh"
CHECK_DIR = TMP_DIR / "isel_check"
IRBLOCKS = TMP_DIR / "irblocks"

BACKEND = "LLVM"

REASONS = [
    ("FastISel missed terminator", "terminator"),
    ("FastISel missed call", "call"),
    ("FastISel didn''t lower all arguments: ", "arguments"),
    ("FastISel missed", "instruction"),
]
COUNTS = ["functions", "blocks", "invoke_blocks", *(reason for _, reason in REASONS), "other"]
BLOCK_REASONS = ["terminator", "instruction"]


def isel_file(config: CompileTimeConfig):
    return COLLECTOR_DIR / f"seldag_fallbacks_suite_{config.suite}_cgu{config.cgu}.json"


def check_isel(config: CompileTimeConfig, purge: bool):
    file = isel_file(config)
    if file.exists() and not purge:
        return
    build_llvm_tool("irblocks.c", IRBLOCKS)
    shutil.rmtree(CHECK_DIR, ignore_errors=True)
    CHECK_DIR.mkdir(parents=True)
    log = CHECK_DIR / "isel.log"
    log.touch()
    tracker = LogTracker(log, Entries())
    output = run_task(f"Counting the SelectionDAG fallbacks of {BACKEND} (suite={config.suite} cgu={config.cgu})",
                      compiletime_command(BACKEND, config, str(CHECK_DIR / "check.db"), 1, str(CHECK_WRAPPER)),
                      cwd=COLLECTOR_DIR,
                      allow_failure=True,
                      extra_env={"ISEL_CHECK_RUSTC": variant_wrapper(BACKEND), "ISEL_CHECK_DIR": str(CHECK_DIR),
                                 "ISEL_CHECK_LOG": str(log)},
                      on_line=tracker.on_line)
    tracker.finish()
    shutil.rmtree(CHECK_DIR, ignore_errors=True)
    if not tracker.entries:
        print(f"No entries in provided by tracker")
        return
    # last result wins
    results = {benchmark: dict(entries) for benchmark, entries in tracker.entries.items()}
    file.write_text(json.dumps(results, indent=1, sort_keys=True))


class Entries:
    def __init__(self):
        self.counted = {}

    def __call__(self, log):
        entries = []
        for line in log.read_text().splitlines():
            crate, extra, folder = line.split("\t")
            if folder not in self.counted:
                self.counted[folder] = count_folder(Path(folder))
            entries.append((crate + extra, self.counted[folder]))
        return entries


def count_folder(folder):
    counts = dict.fromkeys(COUNTS, 0)
    modules = sorted(str(module) for module in folder.glob("*.rcgu.bc"))
    if modules:
        for line in run_task(f"Count the blocks of {folder.name}", [str(IRBLOCKS), *modules]).splitlines():
            blocks, invokes = map(int, line.rsplit(" ", 3)[1:])
            counts["blocks"] += blocks
            counts["invoke_blocks"] += invokes
    for remarks in folder.glob("remarks/*.yaml"):
        for reason in fallback_reasons(remarks):
            counts[reason] += 1
    shutil.rmtree(folder, ignore_errors=True)
    return counts


def fallback_reasons(remarks):
    failure = False
    with remarks.open() as file:
        for line in file:
            if line.startswith("--- "):
                failure = False
            elif line.startswith("Name:"):
                failure = line.split(":", 1)[1].strip() == "FastISelFailure"
            elif failure and (match := re.match(r"\s+- String:\s+(.*)", line)):
                failure = False
                message = match.group(1).strip().strip("'\"").replace("''", "'")
                yield next((reason for prefix, reason in REASONS if message.startswith(prefix)), "other")


##### RESULTS #####

def isel_results(config: CompileTimeConfig):
    file = isel_file(config)
    stored = json.loads(file.read_text()) if file.exists() else {}
    results = {benchmark: {count: sum(unit[count] for unit in units.values()) for count in COUNTS}
               for benchmark, units in stored.items()}
    print_isel(results, config)
    return results


def fallback_share(counts):
    if not counts["blocks"]:
        return None
    return sum(counts[reason] for reason in BLOCK_REASONS) / counts["blocks"]


def print_isel(results, config):
    if not results:
        return
    header = ["Benchmark", "Blocks", "Invoke blocks", "SelectionDAG blocks",
              *[reason.capitalize() for _, reason in REASONS], "Other"]
    rows = []
    for benchmark, counts in sorted(results.items()):
        share = fallback_share(counts)
        invokes = counts["invoke_blocks"] / counts["blocks"] if counts["blocks"] else None
        rows.append([benchmark, str(counts["blocks"]),
                     "-" if invokes is None else f"{invokes * 100:.1f}%",
                     "-" if share is None else f"{share * 100:.1f}%",
                     *[str(counts[reason]) for _, reason in REASONS], str(counts["other"])])
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
    separator = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    line = lambda row: "| " + " | ".join(cell.ljust(widths[0]) if i == 0 else cell.rjust(widths[i])
                                         for i, cell in enumerate(row)) + " |"
    print(f"SelectionDAG fallbacks of {BACKEND} (suite={config.suite} cgu={config.cgu})")
    print("\n".join([separator, line(header), separator, *map(line, rows), separator]))
