"""Reshaping of benchmark results before they are plotted. Results are {backend: {benchmark: samples}} in seconds,
runs (src.runs or helpers.Wrapper) name them."""
import statistics
from collections import defaultdict

import pandas as pd

from src.plots.helpers import Wrapper, ordered


def median_ms(series):
    """{benchmark: samples in s} as {benchmark: median in ms}."""
    return {benchmark: statistics.median(samples) * 1000 for benchmark, samples in series.items()}


def benchmark_frame(results, runs, relative="LLVM"):
    """The median of every benchmark relative to the median of the backend relative, as a long frame with the columns
    Run, Backend, Benchmark and Ratio, without the baseline itself. Only benchmarks that both have results are in it,
    times of 0 (a phase a backend doesn't have) are left out, they don't fit a log scale."""
    if not any(relative in result for result in results):
        available = ", ".join(ordered({backend for result in results for backend in result}))
        raise ValueError(f"Baseline {relative!r} is in none of the results (available: {available}), pass relative=")
    rows = []
    for run, result in zip(runs, results):
        medians = {backend: median_ms(series) for backend, series in result.items()}
        baseline = medians.get(relative, {})
        for backend, series in medians.items():
            if backend == relative:
                continue
            for benchmark, ms in series.items():
                if ms > 0 and baseline.get(benchmark, 0) > 0:
                    rows.append({"Run": run.display_name(), "Backend": backend, "Benchmark": benchmark,
                                 "Ratio": ms / baseline[benchmark]})
    return pd.DataFrame(rows)


def self_perf_results(results, phase):
    """The time of one phase of self-profile results as a single run ([{backend: {benchmark: samples}}]), so that the
    benchmarks are the data points instead of the iterations."""
    merged = defaultdict(dict)
    for benchmark, data in results.items():
        for backend, phases in data["phases"].items():
            merged[backend][benchmark] = phases[phase]
    return [dict(merged)]


def relative_to_own_baseline(pairs, baseline):
    """Results for generate_heatmap with relative=baseline in which every backend is relative to its own baseline:
    pairs is {backend: (series, baseline series)}, both {benchmark: samples}. The samples of each benchmark are divided
    by the median of the same benchmark in the baseline series, the baseline is 1 for all benchmarks. So every cell is
    the median of the backend divided by the median of its baseline, benchmarks missing in either are left out."""
    normalized = {}
    for backend, (series, base) in pairs.items():
        medians = {benchmark: statistics.median(samples) for benchmark, samples in base.items()}
        normalized[backend] = {benchmark: [sample / medians[benchmark] for sample in samples]
                               for benchmark, samples in series.items() if medians.get(benchmark)}
    benchmarks = {benchmark for series in normalized.values() for benchmark in series}
    return {baseline: {benchmark: [1.0] for benchmark in benchmarks}, **normalized}


def backend_shares(compiletimes, backendtimes, backend):
    """{benchmark: share} of the backend time in the compile time of backend, of the medians."""
    total = median_ms(compiletimes[backend])
    codegen = median_ms(backendtimes[backend])
    return {benchmark: codegen[benchmark] / time for benchmark, time in total.items() if benchmark in codegen}


def strip_prefix(results, prefix):
    """{backend: {benchmark: samples}} with the prefix removed from the benchmark names."""
    return {backend: {benchmark.removeprefix(prefix): samples for benchmark, samples in series.items()}
            for backend, series in results.items()}


def compile_runtime_runs(compiletimes, runtimes, settings, groups, prefix="", compile_label="Compile time"):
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
