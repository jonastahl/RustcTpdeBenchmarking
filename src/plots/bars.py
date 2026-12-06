import statistics

import numpy as np

from src.plots.config import BACKEND_COLORS, NEUTRAL
from src.plots.helpers import ordered, panels, save


def generate_bars(plot_name, results, runs, y_label):
    """Absolute times: a panel per benchmark (the scales differ a lot between them), a group of bars per run and a bar
    per backend in it, the median of its samples. results are the samples of every run ({backend: {benchmark:
    [seconds]}}), runs name them."""
    results, runs = list(results), list(runs)
    benchmarks = list(dict.fromkeys(benchmark for result in results for series in result.values()
                                    for benchmark in series))
    if not benchmarks:
        print(f"Bars {plot_name}: no results, skipped")
        return
    backends = ordered({backend for result in results for backend in result})
    run_names = [run.display_name() for run in runs]
    width = 0.8 / len(backends)

    fig, axes = panels(len(benchmarks), width=4, height=3, sharex=False, sharey=False)
    for ax, benchmark in zip(axes, benchmarks):
        for index, backend in enumerate(backends):
            medians = [statistics.median(result[backend][benchmark])
                       if benchmark in result.get(backend, {}) else np.nan for result in results]
            ax.bar(np.arange(len(runs)) + (index - (len(backends) - 1) / 2) * width, medians, width,
                   color=BACKEND_COLORS.get(backend, NEUTRAL), label=backend, zorder=3)
        ax.set_title(benchmark, fontweight="normal")
        ax.set_ylabel(y_label)
        # The runs only if there are several
        ax.set_xticks(np.arange(len(runs)), run_names if len(runs) > 1 else [""] * len(runs))

    # Every backend once, also if it's missing in the first panel
    legend = {}
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            legend.setdefault(label, handle)
    fig.legend(legend.values(), legend.keys(), loc="outside right upper")
    save(fig, plot_name)
