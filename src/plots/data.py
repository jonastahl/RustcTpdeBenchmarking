"""Reshaping of benchmark results before they are plotted. Results are {backend: {benchmark: samples}} in seconds,
runs (src.runs or helpers.Wrapper) name them."""
import statistics
from collections import defaultdict

import pandas as pd
from pandas.core.frame import DataFrame

from src.plots.helpers import Wrapper, ordered

type RESULT = dict[str, list[float]]
type BACKEND_RESULTS = dict[str, RESULT]

type MEDIAN_RESULT = dict[str, float]
type MEDIAN_BACKEND_RESULT = dict[str, MEDIAN_RESULT]



def median_ms(series: RESULT) -> MEDIAN_RESULT:
    return {benchmark: statistics.median(samples) * 1000 for benchmark, samples in series.items()}


def relative_to_one_baseline(results: BACKEND_RESULTS, baseline_name="LLVM") -> MEDIAN_RESULT:
    """Prepare results relative to baseline"""

    # Check baseline exists
    if not any(baseline_name in result for result in results):
        available = ", ".join(ordered({backend for result in results for backend in result}))
        raise ValueError(f"Baseline {baseline_name!r} is in none of the results (available: {available}), pass relative=")

    relative = {}
    baseline_medians = median_ms(results[baseline_name])
    for backend, series in results.items():
        medians = median_ms(series)
        if backend == baseline_name:
            continue

        relative[backend] = {
            benchmark: ms / baseline_medians[benchmark]
            for benchmark, ms in medians.items()
            if benchmark in baseline_medians
        }
    return relative

def relative_to_baseline(results: BACKEND_RESULTS, baseline_results: BACKEND_RESULTS) -> MEDIAN_BACKEND_RESULT:
    """Prepare results relative to other results"""

    relative = {}
    for (backend, result) in results:
        if backend not in baseline_results:
            print(f"{backend} is not in baseline results")
            continue
        medians = median_ms(result)
        baseline_medians = median_ms(baseline_results[backend])

        relative[backend] = {
            benchmark: ms / baseline_medians[benchmark]
            for benchmark, ms in medians.items()
            if benchmark in baseline_medians
        }
    return relative

def build_dataframe(results: list[BACKEND_RESULTS], runs) -> DataFrame:
    rows = []
    for result, run in zip(results, runs):
        for backend, series in result.items():
            for benchmark, val in series.items():
                rows.append({"Run": run.display_name(), "Backend": backend,
                             "Benchmark": benchmark, "Ratio": val})
    return pd.DataFrame(rows)


def self_perf_extract_phase(results, phase) -> RESULT:
    """Extract results for a single phase to have the same representation"""
    merged = {}
    for benchmark, data in results.items():
        for backend, phases in data["phases"].items():
            merged.setdefault(backend, {})[benchmark] = phases[phase]
    return merged


def strip_prefix(results, prefix):
    return {backend: {benchmark.removeprefix(prefix): samples for benchmark, samples in series.items()}
            for backend, series in results.items()}

def filter_by_type(elements, runs, ty):
    return [result for result, run in zip(elements, runs) if isinstance(run, ty)]


def compile_runtime_runs(compiletimes: RESULT, runtimes: RESULT, settings, groups: dict[str, list[str]], prefix="", compile_label="Compile time"):
    """The compile time and runtime of the runtime benchmarks as (results, runs, row_groups, shared_runs) for
    generate_heatmap, a compile time and a runtime run for each of the settings (names of the runs). compiletimes are
    the results of the copies of the groups, named prefix + group, runtimes the results of their benchmarks, groups
    maps each group to its benchmarks. compile_label names the compile time runs.

    Every runtime benchmark is a row, named after the benchmark (the names are unique among all groups), row_groups
    names its group. The compile time is of the whole group, so it is the same in all rows of the group
    (shared_runs)."""
    rows = {(group, benchmark): benchmark for group, benchmarks in groups.items() for benchmark in benchmarks}
    if len(set(rows.values())) < len(rows):
        raise ValueError("Runtime benchmark names are not unique among the groups")
    row_groups = {row: group for (group, _), row in rows.items()}
    results, runs, shared_runs = [], [], []
    for setting, compiletime, runtime in zip(settings, compiletimes, runtimes):
        compiletime = strip_prefix(compiletime, prefix)
        results.append({backend: {row: series[group] for (group, _), row in rows.items() if group in series}
                        for backend, series in compiletime.items()})
        runs.append(Wrapper(f"{compile_label}, {setting}" if setting else compile_label))
        shared_runs.append(runs[-1].display_name())
        results.append({backend: {row: series[benchmark] for (_, benchmark), row in rows.items() if benchmark in series}
                        for backend, series in runtime.items()})
        runs.append(Wrapper(f"Runtime, {setting}" if setting else "Runtime"))
    return results, runs, row_groups, shared_runs
