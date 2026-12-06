"""Reshaping of benchmark results before they are plotted. Results are {backend: {benchmark: samples}} in seconds,
runs (src.runs or helpers.Wrapper) name them."""
import statistics

import pandas as pd
from pandas.core.frame import DataFrame

from src.plots.helpers import Wrapper, ordered

type RESULT = dict[str, list[float]]
type BACKEND_RESULTS = dict[str, RESULT]

type MEDIAN_RESULT = dict[str, float]
type MEDIAN_BACKEND_RESULT = dict[str, MEDIAN_RESULT]



def median_ms(series: RESULT) -> MEDIAN_RESULT:
    return {benchmark: statistics.median(samples) * 1000 for benchmark, samples in series.items()}


def relative(series: RESULT, baseline: RESULT) -> MEDIAN_RESULT:
    """Median divided by median of baseline"""
    medians, baseline_medians = median_ms(series), median_ms(baseline)
    return {benchmark: ms / baseline_medians[benchmark] for benchmark, ms in medians.items()
            if ms > 0 and baseline_medians.get(benchmark, 0) > 0}


def relative_to_one_baseline(results: BACKEND_RESULTS, baseline_name="LLVM") -> MEDIAN_BACKEND_RESULT:
    """Every backend relative to the backend baseline_name, without the baseline itself"""
    if results and baseline_name not in results:
        available = ", ".join(ordered(results))
        raise ValueError(f"Baseline {baseline_name!r} is not in the results (available: {available})")

    return {backend: relative(series, results[baseline_name])
            for backend, series in results.items() if backend != baseline_name}


def relative_to_baseline(results: BACKEND_RESULTS, baseline_results: BACKEND_RESULTS) -> MEDIAN_BACKEND_RESULT:
    """Every backend relative to backend provided in baseline"""
    relative_results = {}
    for backend, series in results.items():
        if backend not in baseline_results:
            print(f"{backend} is not in baseline results")
            continue
        relative_results[backend] = relative(series, baseline_results[backend])
    return relative_results


def build_dataframe(results: list[MEDIAN_BACKEND_RESULT], runs) -> DataFrame:
    rows = []
    for result, run in zip(results, runs):
        for backend, series in result.items():
            for benchmark, val in series.items():
                rows.append({"Run": run.display_name(), "Backend": backend,
                             "Benchmark": benchmark, "Ratio": val})
    return pd.DataFrame(rows, columns=["Run", "Backend", "Benchmark", "Ratio"])


def self_perf_extract_phase(results, phase) -> BACKEND_RESULTS:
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
    return [result for result, run in zip(elements, runs) if type(run) is ty]


def compile_runtime_runs(compiletimes: list[MEDIAN_BACKEND_RESULT], runtimes: list[MEDIAN_BACKEND_RESULT], settings,
                         groups: dict[str, list[str]], prefix="", compile_label="Compile time", compile_runs=None,
                         runtime_runs=None):
    """The compile time and runtime of the runtime benchmarks as (results, runs, row_groups, shared_runs) for
    generate_heatmap, a compile time and a runtime run for each of the settings (names of the runs). compiletimes are
    the results of the copies of the groups, named prefix + group, runtimes the results of their benchmarks, groups
    maps each group to its benchmarks. compile_label names the compile time runs. compile_runs and runtime_runs are
    the runs of the results (if any), their fallbacks to LLVM are marked.

    Every runtime benchmark is a row, named after the benchmark (the names are unique among all groups), row_groups
    names its group. The compile time is of the whole group, so it is the same in all rows of the group
    (shared_runs)."""
    rows = {(group, benchmark): benchmark for group, benchmarks in groups.items() for benchmark in benchmarks}
    if len(set(rows.values())) < len(rows):
        raise ValueError("Runtime benchmark names are not unique among the groups")
    row_groups = {row: group for (group, _), row in rows.items()}
    compile_fallbacks = [run.fallbacks() for run in compile_runs] if compile_runs else [{}] * len(settings)
    runtime_fallbacks = [run.fallbacks() for run in runtime_runs] if runtime_runs else [{}] * len(settings)
    results, runs, shared_runs = [], [], []
    for setting, compiletime, runtime, compile_fallback, runtime_fallback in zip(
            settings, compiletimes, runtimes, compile_fallbacks, runtime_fallbacks):
        compiletime = strip_prefix(compiletime, prefix)
        results.append({backend: {row: series[group] for (group, _), row in rows.items() if group in series}
                        for backend, series in compiletime.items()})
        runs.append(Wrapper(f"{compile_label}, {setting}" if setting else compile_label,
                            {backend: {row for (group, _), row in rows.items() if prefix + group in benchmarks}
                             for backend, benchmarks in compile_fallback.items()}))
        shared_runs.append(runs[-1].display_name())
        results.append({backend: {row: series[benchmark] for (_, benchmark), row in rows.items() if benchmark in series}
                        for backend, series in runtime.items()})
        runs.append(Wrapper(f"Runtime, {setting}" if setting else "Runtime", runtime_fallback))
    return results, runs, row_groups, shared_runs
