import math

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MaxNLocator

from src.plots.config import BACKEND_COLORS, NEUTRAL, TEXT_SECONDARY
from src.plots.helpers import ordered, save

SPEEDUP_FORMAT = FuncFormatter(lambda speedup, _: f"{speedup:g}\u00d7")


def draw_speedup(ax, x, ratio, width, backend):
    # From the baseline (1) up if it's faster, down if it's slower. The ratio is the time relative to the baseline
    ax.bar(x, 1 / ratio - 1, width, bottom=1, color=BACKEND_COLORS.get(backend, NEUTRAL), label=backend, zorder=3)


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
        ratios = np.array([results[backend].get(benchmark, np.nan) for benchmark in benchmarks])
        draw_speedup(ax, positions + (index - (len(backends) - 1) / 2) * width, ratios, width * 0.7, backend)
    ax.axhline(1, color=TEXT_SECONDARY, linewidth=1, zorder=4)
    ax.set_xticks(positions, [benchmark.replace(": ", "\n") for benchmark in benchmarks])
    ax.tick_params(axis="x", length=0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=8, steps=[1, 2, 2.5, 5, 10]))
    ax.yaxis.set_major_formatter(SPEEDUP_FORMAT)
    ax.set_ylabel(y_label, fontsize=8)  # the figure is too low for the default size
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
            draw_speedup(ax, position, results[backend].get(benchmark, np.nan), 0.7, backend)
        ax.axhline(1, color=TEXT_SECONDARY, linewidth=0.8, zorder=4)
        ax.set_title(benchmark, fontsize=7, fontweight="normal", pad=3)
        ax.set_xticks([])
        ax.tick_params(axis="y", labelsize=7)
    axes[0].set_ylim(bottom=0)
    axes[0].yaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]))
    axes[0].yaxis.set_major_formatter(SPEEDUP_FORMAT)
    fig.supylabel(y_label, fontsize=8)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper center", ncols=len(backends), fontsize=8,
               handlelength=1.2, columnspacing=1.2)
    save(fig, plot_name)
