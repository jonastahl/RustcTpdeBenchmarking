"""Scatter plot of compile time against runtime, one point per backend."""
import math

from matplotlib.ticker import FixedLocator

from src.plots.config import BACKEND_COLORS, NEUTRAL, SURFACE, TEXT_SECONDARY
from src.plots.data import relative_to_one_baseline, strip_prefix
from src.plots.helpers import geomean_ci, ordered, panels, percent, ratio_axis, save


def generate_compile_runtime_scatter(plot_name, title, compiletimes, runtimes, settings, groups, relative="LLVM",
                                     prefix="", compile_label="Backend compile time"):
    """Per setting (one panel each), every backend as a point with the average compile time of the runtime benchmark
    groups on the x axis and the average runtime of their benchmarks on the y axis, both relative to the baseline,
    with the bootstrapped 95% confidence interval as error bars. The averages are geometric means like the average row
    of generate_compile_runtime_heatmap: the compile time over the groups, the runtime over the benchmarks. Arguments
    like data.compile_runtime_runs."""
    fig, axes = panels(len(settings), width=4, height=3.4, sharex=False, sharey=False)
    print(f"{compile_label} and runtime (geometric mean relative to {relative}, 95% CI):")
    benchmarks = {benchmark for names in groups.values() for benchmark in names}
    for ax, setting, compiletime, runtime in zip(axes, settings, compiletimes, runtimes):
        compiletime = {backend: {group: samples for group, samples in series.items() if group in groups}
                       for backend, series in strip_prefix(compiletime, prefix).items()}
        runtime = {backend: {benchmark: samples for benchmark, samples in series.items() if benchmark in benchmarks}
                   for backend, series in runtime.items()}
        compile_ratios = relative_to_one_baseline(compiletime, relative)
        runtime_ratios = relative_to_one_baseline(runtime, relative)

        for backend in ordered(set(compile_ratios) & set(runtime_ratios)):
            if not compile_ratios[backend] or not runtime_ratios[backend]:
                continue
            x, x_low, x_high = geomean_ci(list(compile_ratios[backend].values()))
            y, y_low, y_high = geomean_ci(list(runtime_ratios[backend].values()))
            ax.errorbar(x, y, xerr=[[x - x_low], [x_high - x]], yerr=[[y - y_low], [y_high - y]], fmt="o",
                        color=BACKEND_COLORS.get(backend, NEUTRAL), markersize=6, elinewidth=1, capsize=0,
                        label=backend, zorder=3)
            print(f"  {setting or '':>8} {backend:>24}: compile {percent(x)} [{percent(x_low)}, {percent(x_high)}], "
                  f"runtime {percent(y)} [{percent(y_low)}, {percent(y_high)}]")

        # The baseline at 1/1 with dashed lines through it
        ax.scatter([1], [1], marker="o", s=36, facecolor=SURFACE, edgecolor=TEXT_SECONDARY, linewidth=1.2, zorder=3,
                   label=f"{relative} (baseline)")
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
        if len(settings) > 1:
            ax.set_title(setting, fontweight="normal")
        ax.set_xlabel(f"{compile_label} relative to {relative}")
        ax.set_ylabel(f"Runtime relative to {relative}")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, title="Backend", loc="outside right upper")
    if len(settings) > 1:
        fig.suptitle(title, fontweight="bold", fontsize=10)
    else:
        # Over the panel, the figure is wider because of the legend
        axes[0].set_title(title)
    save(fig, plot_name)
