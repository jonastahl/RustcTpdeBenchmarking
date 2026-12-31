import math

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MaxNLocator

from src.plots.config import BACKEND_COLORS, NEUTRAL, TEXT_SECONDARY
from src.plots.helpers import ordered, ratio_axis, save


def generate_bars(plot_name, results, y_label):
    benchmarks = list(dict.fromkeys(benchmark for series in results.values() for benchmark in series))
    if not benchmarks:
        print(f"Bars {plot_name}: no results, skipped")
        return
    backends = ordered(results)
    positions = np.arange(len(benchmarks))
    width = 0.75 / len(backends)

    fig, ax = plt.subplots(figsize=(max(5, 1.3 * len(benchmarks) + 1.5), 1.5), layout="constrained")
    for index, backend in enumerate(backends):
        changes = [(results[backend].get(benchmark, np.nan) - 1) * 100 for benchmark in benchmarks]
        ax.bar(positions + (index - (len(backends) - 1) / 2) * width, changes, width * 0.7,
               color=BACKEND_COLORS.get(backend, NEUTRAL), label=backend, zorder=3)
    ax.axhline(0, color=TEXT_SECONDARY, linewidth=1, zorder=4)
    ax.set_xticks(positions, [benchmark.replace(": ", "\n") for benchmark in benchmarks])
    ax.tick_params(axis="x", length=0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=8, steps=[1, 2, 2.5, 5, 10]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:+g}%" if value else "0%"))
    ax.set_ylabel(y_label)
    fig.legend(loc="outside right upper")
    save(fig, plot_name)


def generate_bar_matrix(plot_name, results, y_label, cols=6):
    benchmarks = list(dict.fromkeys(benchmark for series in results.values() for benchmark in series))
    if not benchmarks:
        print(f"Bars {plot_name}: no results, skipped")
        return
    backends = ordered(results)
    rows = math.ceil(len(benchmarks) / cols)

    fig, axes = plt.subplots(rows, cols, figsize=(1.2 * cols, 1.05 * rows + 0.5), sharex=True, sharey=True,
                             squeeze=False, layout="constrained")
    axes = axes.flatten()
    for ax in axes[len(benchmarks):]:
        ax.remove()
    for ax, benchmark in zip(axes, benchmarks):
        for position, backend in enumerate(backends):
            # From the baseline (1) up or down to the ratio
            ax.bar(position, results[backend].get(benchmark, np.nan) - 1, 0.7, bottom=1,
                   color=BACKEND_COLORS.get(backend, NEUTRAL), label=backend, zorder=3)
        ax.axhline(1, color=TEXT_SECONDARY, linewidth=0.8, zorder=4)
        ax.set_title(benchmark, fontsize=7, fontweight="normal", pad=3)
        ax.set_xticks([])
        ax.tick_params(axis="y", labelsize=7)
    ratio_axis(axes[0])  # shared by all panels
    fig.supylabel(y_label, fontsize=8)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper center", ncols=len(backends), fontsize=8,
               handlelength=1.2, columnspacing=1.2)
    save(fig, plot_name)
