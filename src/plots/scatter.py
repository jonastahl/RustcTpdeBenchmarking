import math
import statistics

from matplotlib.ticker import FixedLocator

from src.plots.config import BACKEND_COLORS, OTHER_COLORS, SURFACE, TEXT_SECONDARY
from src.plots.helpers import ordered, panels, percent, ratio_axis, save

# Markers of the names that aren't backends, in the order of OTHER_COLORS
OTHER_MARKERS = ["o", "s", "^", "D", "v"]


def generate_scatter(plot_name, xs, ys, titles, x_label, y_label, baseline):
    """A panel per title with a point for every name in both xs and ys of the panel ({name: {benchmark: ratio}}, e.g.
    data.relative_to_one_baseline), at the geometric mean of its ratios. x_label and y_label name what the ratios are
    of, baseline what they are relative to. Backends have their color, other names (e.g. settings) get one of
    OTHER_COLORS."""
    names = ordered(dict.fromkeys(name for x in xs for name in x))
    others = [name for name in names if name not in BACKEND_COLORS]

    def style(name):
        if name in BACKEND_COLORS:
            return {"color": BACKEND_COLORS[name], "marker": "o"}
        index = others.index(name) % len(OTHER_COLORS)
        return {"color": OTHER_COLORS[index], "marker": OTHER_MARKERS[index]}

    fig, axes = panels(len(titles), width=4, height=3.4, sharex=False, sharey=False)
    print(f"{x_label} and {y_label.lower()} (geometric mean relative to {baseline}):")
    for ax, title, x, y in zip(axes, titles, xs, ys):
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
        ax.set_ylabel(f"{y_label} relative to {baseline}")

    # Every name once, also if it's missing in the first panel
    legend = {}
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            legend.setdefault(label, handle)
    fig.legend(legend.values(), legend.keys(), loc="outside right upper")
    save(fig, plot_name)
