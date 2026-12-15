import math
import statistics

import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, LogLocator, MultipleLocator, NullFormatter

from src.plots.config import BACKEND_COLORS, GRID, NEUTRAL, OTHER_COLORS, SURFACE, TEXT_SECONDARY
from src.plots.data import median_ms, relative
from src.plots.helpers import ordered, panels, percent, ratio_axis, save

OTHER_MARKERS = ["o", "s", "^", "D", "v"]

def generate_change_scatter(plot_name, series, baseline, name, baseline_name, measure, labels=None,
                            outlier_distance=10):
    ratios = relative(series, baseline)
    base_ms = median_ms(baseline)
    change = {benchmark: (ratio - 1) * 100 for benchmark, ratio in ratios.items()}
    mean = (statistics.geometric_mean(ratios.values()) - 1) * 100
    if labels is None: # label everything further away from geomean
        median = statistics.median(change.values())
        labels = [benchmark for benchmark, value in change.items() if abs(value - median) > outlier_distance]

    fig, ax = plt.subplots(figsize=(6.4, 3.6), layout="constrained")
    ax.axhline(0, color=NEUTRAL, linewidth=0.8, zorder=1)
    ax.axhline(mean, color=TEXT_SECONDARY, linewidth=0.8, linestyle=(0, (4, 3)), zorder=1)

    ax.scatter([base_ms[benchmark] for benchmark in change], list(change.values()), s=34,
               color=BACKEND_COLORS.get(name, OTHER_COLORS[0]), edgecolor=SURFACE, linewidth=1.2, zorder=3)

    ax.set_xscale("log")
    ax.xaxis.set_major_locator(LogLocator(base=10))
    ax.xaxis.set_minor_locator(LogLocator(base=10, subs=(2, 5)))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda ms, _: f"{ms:g}\u2009ms"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.margins(x=0.08)
    low = min(min(change.values()), mean)
    ax.set_ylim(math.floor(low / 10) * 10 - 5, 5)
    ax.yaxis.set_major_locator(MultipleLocator(10))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: "0%" if abs(value) < 0.5 else f"{value:+.0f}%"))
    ax.grid(True, axis="both", color=GRID, linewidth=0.6)
    ax.set_xlabel(f"{measure} of {baseline_name} (log scale)")
    ax.set_ylabel(f"Change of {name} relative to {baseline_name}")

    lo, hi = (math.log(limit) for limit in ax.get_xlim())
    for benchmark in labels:
        if benchmark not in change:
            continue
        right = (math.log(base_ms[benchmark]) - lo) / (hi - lo) > 0.8
        ax.annotate(benchmark, (base_ms[benchmark], change[benchmark]), xytext=(-6 if right else 6, 0),
                    textcoords="offset points", ha="right" if right else "left", va="center", fontsize=7,
                    color=TEXT_SECONDARY, zorder=4)

    ax.annotate(f"geometric mean {mean:+.0f}%", (0, mean), xycoords=("axes fraction", "data"),
                xytext=(3, 3), textcoords="offset points", ha="left", va="bottom", fontsize=7, color=TEXT_SECONDARY)
    save(fig, plot_name)


def generate_scatter(plot_name, xs, ys, titles, x_label, y_label, baseline):
    names = ordered(dict.fromkeys(name for x in xs for name in x))
    others = [name for name in names if name not in BACKEND_COLORS]

    def style(name):
        if name in BACKEND_COLORS:
            return {"color": BACKEND_COLORS[name], "marker": "o"}
        index = others.index(name) % len(OTHER_COLORS)
        return {"color": OTHER_COLORS[index], "marker": OTHER_MARKERS[index]}

    fig, axes = panels(len(titles), width=4, height=3.4, sharex=False, sharey=False)
    print(f"{x_label} and {y_label.lower()} (geometric mean relative to {baseline}):")
    for i, (ax, title, x, y) in enumerate(zip(axes, titles, xs, ys)):
        for name in names:
            if not x.get(name) or not y.get(name):
                continue
            x_mean = statistics.geometric_mean(x[name].values())
            y_mean = statistics.geometric_mean(y[name].values())
            ax.scatter([x_mean], [y_mean], s=36, label=name, zorder=3, **style(name))
            print(f"  {title:>24} {name:>24}: {x_label.lower()} {percent(x_mean)}, "
                  f"{y_label.lower()} {percent(y_mean)}")

        # The baseline at 1/1 with dashed lines through it
        ax.scatter([1], [1], marker="o", s=36, facecolor=SURFACE, edgecolor=TEXT_SECONDARY, linewidth=1.2, zorder=3,
                   label=f"{baseline} (baseline)")
        ax.axhline(1, color=TEXT_SECONDARY, linestyle="--", linewidth=1, zorder=1)
        ax.axvline(1, color=TEXT_SECONDARY, linestyle="--", linewidth=1, zorder=1)
        ax.margins(0.08)
        ratio_axis(ax, "x")
        ratio_axis(ax, "y")
        # The panels are narrow for the wide range of the compile times: only ticks at least a sixth of the axis apart,
        # always with the baseline
        lo, hi = ax.get_xlim()
        gap = math.log(hi / lo) / 6
        ticks = [1]
        for tick in sorted(ax.get_xticks(), key=lambda tick: abs(math.log(tick))):
            if all(abs(math.log(tick / kept)) >= gap for kept in ticks):
                ticks.append(tick)
        ax.xaxis.set_major_locator(FixedLocator(sorted(ticks)))

        ax.grid(True, axis="both")
        if len(titles) > 1:
            ax.set_title(title, fontweight="normal")
        ax.set_xlabel(f"{x_label} relative to {baseline}")
        if i == 0:
            ax.set_ylabel(f"{y_label} relative to {baseline}")

    # Every name once, also if it's missing in the first panel
    legend = {}
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            legend.setdefault(label, handle)
    fig.legend(legend.values(), legend.keys(), loc="outside right upper")
    save(fig, plot_name)
