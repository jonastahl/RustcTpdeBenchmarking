import os
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

# Ensure that the right cargo is used
env = os.environ.copy()
cargo_bin = Path("~/.cargo/bin").expanduser()

TMP_DIR = Path(__file__).resolve().parent.parent / "tmp"
os.makedirs(TMP_DIR, exist_ok=True)

env["PATH"] = f"{cargo_bin}{os.pathsep}{env.get('PATH', '')}"
env["CARGO_PROFILE_DEV_DEBUG"] = "0"
env["CARGO_PROFILE_RELEASE_DEBUG"] = "0"
env["TMPDIR"] = str(TMP_DIR)
env["CARGO_INCREMENTAL"] = "0"

# ANSI escape codes for terminal colors and actions
YELLOW = '\033[93m'
GREEN = '\033[92m'
RED = '\033[91m'
RESET = '\033[0m'
CLEAR_LINE = '\033[K'

def run_task(description: str,
             command: list[str],
             cwd=Path("."),
             allow_failure=False,
             extra_env=None,
             on_line=None): # called after every line with the lines content, allows us to execute an action after tests
    print(f"[{YELLOW}⋯{RESET}] {description}", end="", flush=True)

    process = subprocess.Popen(
        command,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, # Merge stderr into stdout so we don't miss errors
        text=True,
        env={**env, **(extra_env or {})}
    )

    # Read output live and show currentl ine
    full_output = []
    visible_prefix_len = 4 + len(description) + 3
    for line in iter(process.stdout.readline, ''):
        full_output.append(line)
        if on_line:
            on_line(line)

        clean_line = line.strip().replace('\t', ' ')

        columns, _ = shutil.get_terminal_size()
        available_space = max(0, columns - visible_prefix_len)
        truncated_line = clean_line[:available_space]

        # Overwrite with updated state
        sys.stdout.write(f"\r{CLEAR_LINE}[{YELLOW}⋯{RESET}] {description} > {truncated_line}")
        sys.stdout.flush()

    process.wait()

    if process.returncode == 0:
        # Overwrite with green success message
        print(f"\r{CLEAR_LINE}[{GREEN}✔{RESET}] {description}")
        output = "".join(full_output).strip()
        return output
    else:
        # Overwrite with red failure message and dump the full captured log
        print(f"\r{CLEAR_LINE}[{RED}✖{RESET}] {description}\n")
        print("".join(full_output).strip())
        if not allow_failure:
            sys.exit(1)
        # Continues in case we wanna tolerate this failure
        print(f"\n[{YELLOW}!{RESET}] Continuing despite failure of: {description}")
        return None

def format_value(value, stdev=None, unit=" ms", signed=False):
    text = f"{value:+.1f}{unit}" if signed else f"{value:.1f}{unit}"
    return text if stdev is None else f"{text} ± {stdev:.1f}{unit}"

FALLBACK_MARK = "*"
FALLBACK_NOTE = "TPDE fell back to LLVM in at least one CGU"

def print_table(table: Dict[str, Dict[str, List[float]]], title = "", baseline = None, transpose = False,
                marked: Dict[str, set] = None):
    """Prints a table with the first line as a baseline and others relative to this baseline.
    Baseline default is the first column.
    If there are multiple values given, it calculates the median and the stdev
    Shows an average for every column in the bottom.
    marked: {column: {rows}} cells with FALLBACK_MARK (TPDE fell back to LLVM)"""
    marked = marked or {}

    if baseline is not None and baseline not in table and table:
        baseline = next(iter(table))

    # prepare all the data by sorting and preparing medians
    headers = sorted(table.keys(), key=lambda header: (header != baseline, header))
    rows = sorted({key for column in table.values() for key in column})
    values = {
        col: {
            row: (statistics.median(samples), statistics.stdev(samples) if len(samples) > 1 else None)
            for row, samples
            in column.items()
        }
        for col, column
        in table.items()
    }

    def cell(col: str, row: str):
        if row not in values[col]:
            return "-"
        if row in marked.get(col, ()):
            return f"{FALLBACK_MARK} {plain_cell(col, row)}"
        return plain_cell(col, row)

    def plain_cell(col: str, row: str):
        (median, stdev) = values[col][row]
        stdev_ms = None if stdev is None else stdev * 1000

        if baseline is None or col == baseline:
            return format_value(median * 1000, stdev_ms)

        if baseline not in values or row not in values[baseline]:
            return "-"
        (base, _) = values[baseline][row]
        if base == 0:
            return format_value(median * 1000, stdev_ms, signed=True)
        return format_value((median / base - 1) * 100, None if stdev is None else stdev / base * 100,
                            unit="%", signed=True)

    def average(col: str):
        if baseline is None or col == baseline:
            medians = [value[0] for value in (values[col].get(row) for row in rows) if value is not None]
            return format_value(sum(medians) / len(medians) * 1000) if medians else "-"
        relatives = [values[col][row][0] / values[baseline][row][0] for row in rows
                     if values[col].get(row, (0, ))[0] and values.get(baseline, {}).get(row, (0, ))[0]]
        return format_value((statistics.geometric_mean(relatives) - 1) * 100, unit="%", signed=True) if relatives else "-"

    cells = ([[title, *headers]]
             + [[row, *[cell(col, row) for col in headers]] for row in rows]
             + [["Average", *[average(col) for col in headers]]])

    if transpose:
        cells = [list(row) for row in zip(*cells)]

    widths = [max(len(row[i]) for row in cells) for i in range(len(cells[0]))]
    separator = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    print(separator)
    for index, row in enumerate(cells):
        if index == len(cells) - 1 and not transpose:
            print(separator)
        print("| " + " | ".join(cell.ljust(widths[0]) if i == 0 else cell.rjust(widths[i])
                                for i, cell in enumerate(row)) + " |")
        if index == 0:
            print(separator)
    print(separator)
    if any(row in values[col] for col, rows in marked.items() if col in values for row in rows):
        print(f"{FALLBACK_MARK} {FALLBACK_NOTE}")

def check_names(names, available, kind):
    unknown = [name for name in names if name not in available]
    if unknown:
        raise ValueError(f"Unknown {kind}: {', '.join(unknown)} (available: {', '.join(available)})")