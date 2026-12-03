import math
import re
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

from src.config import LLVM_PASS_BACKENDS

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
from matplotlib.textpath import TextPath
from matplotlib.ticker import FixedLocator, FuncFormatter, MaxNLocator, NullLocator
from matplotlib.transforms import ScaledTranslation, blended_transform_factory

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"

SURFACE = "#ffffff"
TEXT = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#e4e3df"
NEUTRAL = "#8a8984"

VARIANT_ORDER = ["LLVM", "LLVM O1", "LLVM O2", "LLVM O3", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote",
                 "TPDE MIR2", "TPDE inline MIR2", "TPDE inline,promote MIR2",
                 "TPDE inline 10", "TPDE inline 20", "TPDE inline 50", "TPDE inline 100", "TPDE inline 500",
                 "TPDE LLVM", *LLVM_PASS_BACKENDS]
VARIANT_COLORS = {
    "LLVM": "#e34948",
    "LLVM O1": "#2a78d6",
    "LLVM O2": "#1baf7a",
    "LLVM O3": "#eb6834",
    "TPDE": "#eda100",
    "TPDE inline": "#008300",
    # One green ramp from light (low cost factor, little inlining) to dark (high cost factor). 50 is the default of the
    # backend, so it has the color of "TPDE inline".
    "TPDE inline 10": "#53c44d",
    "TPDE inline 20": "#33a92f",
    "TPDE inline 50": "#008300",
    "TPDE inline 100": "#006e00",
    "TPDE inline 500": "#024f02",
    "TPDE inline,promote": "#1e528a",
    "TPDE MIR2": "#f5c95c",
    "TPDE inline MIR2": "#7ccf73",
    "TPDE inline,promote MIR2": "#6f9fd6",
    "TPDE LLVM": "#6250d6",
    "Cranelift": "#e87ba4",
}


def variant_color(name):
    return VARIANT_COLORS.get(name, NEUTRAL)


for path in font_manager.findSystemFonts():
    if Path(path).stem.lower() in {f"{family}-{style}" for family in ["texgyrepagella", "p052"]
                                   for style in ["regular", "roman", "bold", "italic", "bolditalic"]}:
        font_manager.fontManager.addfont(path)

plt.rcParams.update({
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.size": 9,
    "font.family": "serif",
    "font.serif": ["TeX Gyre Pagella", "P052", "DejaVu Serif"],
    "pdf.fonttype": 3,
    "text.color": TEXT,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.labelcolor": TEXT_SECONDARY,
    "axes.edgecolor": GRID,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "xtick.color": TEXT_SECONDARY,
    "ytick.color": TEXT_SECONDARY,
    "xtick.major.size": 0,
    "legend.frameon": False,
})


def ordered(names):
    """The variants in the order of their colors, unknown ones last."""
    return sorted(names, key=lambda name: VARIANT_ORDER.index(name) if name in VARIANT_ORDER else len(VARIANT_ORDER))


def save(fig, name):
    RESULTS_DIR.mkdir(exist_ok=True)
    fig.savefig(RESULTS_DIR / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(RESULTS_DIR / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Graph: {RESULTS_DIR / name}.pdf")
    print(f"Graph: {RESULTS_DIR / name}.png")


SINGLE_RESULTS = ROOT / "single_results.tex"


def save_result(key, value):
    """Saves a single value for the thesis in results/single_results.tex, where \\result{key} prints it. The value is
    written as it is (a string is LaTeX, e.g. r"9.1\\,\\%"). The other keys in the file are kept, the same key is
    overwritten."""
    if not re.fullmatch(r"[\w.:+-]+", key):
        raise ValueError(f"Result key {key!r} may only contain letters, digits and _ . : + -")
    results = {}
    if SINGLE_RESULTS.exists():
        for line in SINGLE_RESULTS.read_text().splitlines():
            match = re.fullmatch(r"\\resultdef\{(.*?)\}\{(.*)\}", line)
            if match:
                results[match[1]] = match[2]
    results[key] = str(value)
    RESULTS_DIR.mkdir(exist_ok=True)
    SINGLE_RESULTS.write_text("".join(f"\\resultdef{{{key}}}{{{value}}}\n" for key, value in sorted(results.items())))
    print(f"Result {key}: {value}")


def median_of_series(series):
    return {key: statistics.median(values) * 1000 for (key, values) in series.items()}


def medians_of_backend(config):
    return {key: median_of_series(config) for (key, config) in config.items()}


class Wrapper:
    def __init__(self, name):
        self._name = name

    def name(self):
        return self._name

    def display_name(self):
        return self._name

DIVERGING = LinearSegmentedColormap.from_list("diverging", ["#2a78d6", "#f0efec", "#e34948"])
SEQUENTIAL = LinearSegmentedColormap.from_list("sequential", ["#f0efec", "#2a78d6", "#0d2f5c"])

BOOTSTRAP_SAMPLES = 10000

# Heatmap geometry in inches: the cells fit a sign and three digits (or a share like 100%)
HEATMAP_CELL_PADDING = 0.08
HEATMAP_ROW_HEIGHT = 0.2
HEATMAP_EXTRA_GAP = 0.08
HEATMAP_CBAR_GAP = 0.12
HEATMAP_CBAR_WIDTH = 0.12
# The compact heatmaps only show the colors: narrow cells, low rows (higher with row groups, whose names are next to
# the rows)
HEATMAP_COMPACT_CELL = 0.13
HEATMAP_COMPACT_ROW_HEIGHT = 0.05
HEATMAP_COMPACT_GROUP_ROW_HEIGHT = 0.11
# Name of the first row of the heatmaps, the average of each column
AVERAGE_ROW = "Average"


def text_width(text, fontsize):
    """Width of the text in inches with the default font."""
    return TextPath((0, 0), text, size=fontsize).get_extents().width / 72


def benchmark_frame(results, runs, relative="LLVM"):
    """The median of every benchmark in ms as a long frame with the columns Run, Backend, Benchmark and Time (ms). With
    relative, the baseline is left out and Baseline (ms) and Ratio (time / baseline) are added, only for the benchmarks
    that both have results. Times of 0 (a phase the backend doesn't have) are left out, they don't fit a log scale."""
    if relative and not any(relative in result for result in results):
        available = ", ".join(ordered({backend for result in results for backend in result}))
        raise ValueError(f"Baseline {relative!r} is in none of the results (available: {available}), pass relative=")
    rows = []
    for run, result in zip(runs, results):
        medians = medians_of_backend(result)
        baseline = medians.get(relative) if relative else None
        for backend, series in medians.items():
            if backend == relative:
                continue
            for benchmark, ms in series.items():
                if ms <= 0:
                    continue
                row = {"Run": run.display_name(), "Backend": backend, "Benchmark": benchmark, "Time (ms)": ms}
                if relative:
                    if baseline is None or baseline.get(benchmark, 0) <= 0:
                        continue
                    row["Baseline (ms)"] = baseline[benchmark]
                    row["Ratio"] = ms / baseline[benchmark]
                rows.append(row)
    return pd.DataFrame(rows)


def self_perf_results(results, phase):
    """The time of one phase of self-profile results as a single run ({backend: {benchmark: samples}}), so that the
    benchmarks are the data points instead of the iterations."""
    merged = defaultdict(dict)
    for benchmark, data in results.items():
        for backend, phases in data["phases"].items():
            merged[backend][benchmark] = phases[phase]
    return [dict(merged)]


def percent(ratio):
    """The ratio as change in %, with one decimal for small changes that aren't whole."""
    change = (ratio - 1) * 100
    if abs(change) < 0.05:
        return "0%"
    if abs(change) < 10 and abs(change - round(change)) >= 0.05:
        return f"{change:+.1f}%"
    return f"{change:+.0f}%"


# Ticks of ratio axes that span more than a factor of WIDE_RANGE, evenly spread on the log scale
WIDE_RANGE = 2.5
WIDE_TICKS = [0.01, 0.02, 0.05, 0.1, 0.2, 1 / 3, 0.5, 2 / 3, 1, 1.5, 2, 3, 5, 10, 20]


def ratio_ticks(lo, hi):
    if hi / lo > WIDE_RANGE:
        return [tick for tick in WIDE_TICKS if lo <= tick <= hi]
    changes = MaxNLocator(nbins=7, steps=[1, 2, 2.5, 5, 10]).tick_values((lo - 1) * 100, (hi - 1) * 100)
    return [1 + change / 100 for change in changes if change > -100 and lo <= 1 + change / 100 <= hi]


def ratio_axis(ax, axis="y"):
    """Puts ratios on a log scale with the ticks labeled as relative change in %. Call after plotting."""
    if axis == "y":
        ax.set_yscale("log")
        lo, hi = ax.get_ylim()
        target = ax.yaxis
    else:
        ax.set_xscale("log")
        lo, hi = ax.get_xlim()
        target = ax.xaxis
    target.set_major_locator(FixedLocator(ratio_ticks(lo, hi)))
    target.set_major_formatter(FuncFormatter(lambda ratio, _: percent(ratio)))
    target.set_minor_locator(NullLocator())


def geomean_ci(values):
    """Geometric mean and its 95% confidence interval, bootstrapped over the benchmarks."""
    logs = np.log(np.asarray(values, dtype=float))
    rng = np.random.default_rng(0)
    means = logs[rng.integers(0, len(logs), (BOOTSTRAP_SAMPLES, len(logs)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return math.exp(logs.mean()), math.exp(low), math.exp(high)


def panels(count, width=3.6, height=2.8, sharex=True, sharey=True):
    """A grid of up to three panels per row, the unused ones removed. A single panel is larger."""
    cols = min(count, 3)
    rows = math.ceil(count / cols)
    size = (6.4, 4) if count == 1 else (width * cols, height * rows)
    fig, axes = plt.subplots(rows, cols, figsize=size, sharex=sharex, sharey=sharey, squeeze=False,
                             layout="constrained")
    axes = axes.flatten()
    for ax in axes[count:]:
        ax.remove()
    return fig, axes[:count]


def baseline_line(ax, relative, axis="y"):
    line = ax.axhline if axis == "y" else ax.axvline
    line(1, color=TEXT_SECONDARY, linestyle="--", linewidth=1, zorder=1, label=f"{relative} (baseline)")


def spread_labels(positions, gap):
    """Moves the label positions (sorted ascending) apart until neighbors are at least gap away, keeping their mean."""
    positions = list(positions)
    for _ in range(50):
        moved = False
        for i in range(1, len(positions)):
            overlap = gap - (positions[i] - positions[i - 1])
            if overlap > 1e-9:
                positions[i - 1] -= overlap / 2
                positions[i] += overlap / 2
                moved = True
        if not moved:
            break
    return positions


def generate_distribution_plot(plot_name, title, results, runs, relative="LLVM"):
    """Per run, the results of all benchmarks of each backend sorted from best to worst, so that the share of benchmarks
    with a given change can be read off. The dotted lines are the geometric means over all benchmarks, labeled on the
    right. Also prints the geometric means with their bootstrapped 95% confidence interval."""
    df = benchmark_frame(results, runs, relative)
    value = "Ratio" if relative else "Time (ms)"
    backends = ordered(set(df["Backend"]))
    run_names = [run.display_name() for run in runs]

    fig, axes = panels(len(run_names))
    means = {}
    print(f"Geometric mean ({'relative to ' + relative if relative else 'ms'}, 95% CI):")
    for ax, run in zip(axes, run_names):
        means[run] = []
        for backend in backends:
            values = np.sort(df[(df["Run"] == run) & (df["Backend"] == backend)][value].to_numpy())
            if len(values) == 0:
                continue
            share = (np.arange(len(values)) + 0.5) / len(values) * 100
            ax.plot(share, values, color=variant_color(backend), linewidth=2, label=backend, zorder=3)

            mean, low, high = geomean_ci(values)
            ax.axhline(mean, color=variant_color(backend), linestyle=":", linewidth=1.2, zorder=2)
            means[run].append(mean)
            interval = (f"{percent(mean)} [{percent(low)}, {percent(high)}]" if relative
                        else f"{mean:.1f} [{low:.1f}, {high:.1f}] ms")
            print(f"  {run or backend:>22} {backend:>16}: {interval} (n={len(values)})")
        if relative:
            baseline_line(ax, relative)
        else:
            ax.set_yscale("log")
        if len(run_names) > 1:
            ax.set_title(run, fontweight="normal")
        ax.grid(axis="x")
        ax.set_xlim(0, 100)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda share, _: f"{share:.0f}%"))

    if relative:
        ratio_axis(axes[0])
    for ax in axes:
        if ax.get_subplotspec().is_first_col():
            ax.set_ylabel(f"Relative to {relative}" if relative else "Time (ms)")
        if ax.get_subplotspec().is_last_row() or len(run_names) == 1:
            ax.set_xlabel("Benchmarks (sorted)")
    # The geomean lines are identified by their color, the label only carries the value
    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(plt.Line2D([], [], color=NEUTRAL, linestyle=":", linewidth=1.2))
    labels.append("Geometric mean")
    fig.legend(handles, labels, title="Backend", loc="outside right upper")
    fig.suptitle(title, fontweight="bold", fontsize=10)

    # Label the geomeans right of each panel, spread apart where they would overlap
    fig.canvas.draw()
    for ax, run in zip(axes, run_names):
        to_axes = ax.transScale + ax.transLimits
        order = sorted(means[run])
        fractions = [to_axes.transform((1, mean))[1] for mean in order]
        gap = 7 / (ax.get_window_extent().height * 72 / fig.dpi)
        for mean, fraction in zip(order, spread_labels(fractions, gap)):
            ax.annotate(percent(mean) if relative else f"{mean:.0f}", xy=(1, fraction), xycoords="axes fraction",
                        xytext=(3, 0), textcoords="offset points", fontsize=6, color=TEXT_SECONDARY, va="center",
                        annotation_clip=False)
    save(fig, plot_name)


def generate_distribution_plot_self_perf(plot_name, title, results, runs, phase, relative="LLVM"):
    """generate_distribution_plot of one phase of self-profile results, with the benchmarks as data points."""
    generate_distribution_plot(plot_name, title, self_perf_results(results, phase), [Wrapper(phase)], relative)


def generate_heatmap(plot_name, title, results, runs, relative="LLVM", limits=None, extra=None, extra_title=None,
                     row_groups=None, shared_runs=(), absolute=None, absolute_title=None, absolute_shared=()):
    """Every benchmark (rows) with every run and backend (columns), sorted alphabetically (ignoring case). Missing
    cells are benchmarks a backend failed on, backends without any result in a run get no column. limits is the
    (low, high) ratio of the color scale, beyond which the colors saturate, by default symmetric around the baseline at
    the 98th percentile of the changes.

    extra are additional columns {label: {benchmark: share}} with shares between 0 and 1, shown in % at the end of each
    row with their own color scale, under extra_title.

    absolute are additional columns {label: {benchmark: ms}} at the start of each row, e.g. the times of the baseline,
    under absolute_title. Their colors are on a log scale of their own per column, without a color bar, the cells show
    the times. The columns named in absolute_shared are shared by the rows of a group, like shared_runs.

    row_groups {row: group} keeps the rows of a group together and names the group left of them: the groups and the
    rows within a group are sorted alphabetically. The runs named in shared_runs have the same
    value in every row of a group, which is drawn as one cell spanning the rows of the group.

    The columns are named above the cells, the first row is the average of each column: the geometric mean of the
    ratios (or times) of all rows, in the shared runs of all groups, and the mean of the extra shares.

    Next to plot_name, a compact version plot_name_compact only shows the colors, without the values and the row
    labels (the names of the row groups and of the average row are kept)."""
    df = benchmark_frame(results, runs, relative)
    if df.empty:
        print(f"Heatmap {plot_name}: no results, skipped")
        return
    backends = ordered(set(df["Backend"]))
    run_names = [run.display_name() for run in runs]
    multi = len(run_names) > 1

    df["Column"] = [f"{run}\n{backend}" if multi else backend for run, backend in zip(df["Run"], df["Backend"])]
    present = set(df["Column"])
    # The backends with results per run, runs without any are left out
    run_backends = [(run, [backend for backend in backends if (f"{run}\n{backend}" if multi else backend) in present])
                    for run in run_names]
    run_backends = [(run, names) for run, names in run_backends if names]
    columns = [f"{run}\n{backend}" if multi else backend for run, names in run_backends for backend in names]
    if relative:
        df["Value"] = np.log(df["Ratio"])
    else:
        df["Value"] = np.log10(df["Time (ms)"])
    table = df.pivot_table(index="Benchmark", columns="Column", values="Value").reindex(columns=columns)
    # Alphabetically, ignoring case (ties by the exact name, so the order is deterministic), with row groups by the
    # name of the group first
    group_of = {row: row_groups.get(row, row) if row_groups else "" for row in table.index}
    table = table.loc[sorted(table.index, key=lambda row: (group_of[row].lower(), group_of[row], row.lower(), row))]

    # The rows of each group as (group, first row index, number of rows), in the order of the table
    group_spans = []
    if row_groups:
        for index, row in enumerate(table.index):
            group = row_groups.get(row, row)
            if group_spans and group_spans[-1][0] == group:
                group_spans[-1][2] += 1
            else:
                group_spans.append([group, index + 1, 1])
    # The shared runs are drawn as one cell spanning all rows of a group, see below
    shared = [column for column in columns
              if (column.split("\n")[0] if multi else run_names[0]) in shared_runs] if row_groups else []

    # The average of every column as the first row, the mean of the logarithms (the geometric mean of the ratios or
    # times). In the shared runs, every group counts once instead of once per row.
    average = table.mean(axis=0)
    for column in shared:
        average[column] = np.nanmean([table[column].iloc[start - 1:start - 1 + count].mean()
                                      for _, start, count in group_spans])
    table = pd.concat([average.to_frame(AVERAGE_ROW).T, table])

    if relative:
        def cell(v):
            if np.isnan(v):
                return ""
            change = round((math.exp(v) - 1) * 100)
            return "0" if change == 0 else f"{change:+d}"

        annot = table.map(cell)
        if limits:
            low, high = math.log(limits[0]), math.log(limits[1])
        else:
            high = np.nanpercentile(np.abs(table.to_numpy()), 98)
            low = -high
        ticks = [math.log(tick) for tick in ratio_ticks(math.exp(low), math.exp(high))]
        style = {"cmap": DIVERGING, "center": 0, "vmin": low, "vmax": high,
                 "cbar_kws": {"format": FuncFormatter(lambda v, _: percent(math.exp(v))), "ticks": ticks,
                              "shrink": 0.5 if len(table) > 15 else 1, "label": f"Relative to {relative}"}}
    else:
        annot = table.map(lambda v: "" if np.isnan(v) else f"{10 ** v:.0f}")
        style = {"cmap": SEQUENTIAL,
                 "cbar_kws": {"format": FuncFormatter(lambda v, _: f"{10 ** v:.0f}"),
                              "shrink": 0.5 if len(table) > 15 else 1,
                              "label": "Time (ms)"}}
    merged =[(column, start, count, annot[column].iloc[start:start + count].replace("", np.nan).dropna(),
               table[column].iloc[start:start + count].dropna())
              for column in shared for _, start, count in group_spans if count > 1]
    for column, start, count, _, _ in merged:
        annot.iloc[start:start + count, columns.index(column)] = ""

    cbar_kws = style.pop("cbar_kws")
    del cbar_kws["shrink"]
    if extra:
        shares = pd.DataFrame({label: pd.Series(values, dtype=float) for label, values in extra.items()})
        shares = shares.reindex(index=table.index, columns=list(extra))
        shares.loc[AVERAGE_ROW] = shares.iloc[1:].mean()
    if absolute:
        times = pd.DataFrame({label: pd.Series(values, dtype=float) for label, values in absolute.items()})
        times = np.log10(times.where(times > 0).reindex(index=table.index, columns=list(absolute)))
        # The geometric mean like the other columns, in the shared columns over the groups
        times.loc[AVERAGE_ROW] = times.iloc[1:].mean()
        for label in absolute_shared:
            times.loc[AVERAGE_ROW, label] = np.nanmean([times[label].iloc[start:start + count].mean()
                                                        for _, start, count in group_spans])
        times_annot = times.map(lambda v: "" if np.isnan(v) else milliseconds(10 ** v))
        # Each column scaled to 0..1 for its own colors
        span = (times.max() - times.min()).replace(0, 1)
        times_colors = (times - times.min()) / span
        merged_times = [(label, start, count) for label in absolute_shared if label in absolute
                        for _, start, count in group_spans if count > 1]
        for label, start, count in merged_times:
            times_annot.iloc[start:start + count, list(absolute).index(label)] = ""

    def render(name, compact):
        """The heatmap, or with compact only the colors: no values, no row labels, small cells."""
        # Fixed cell sizes, the labels around the cells extend the figure when it is saved (bbox_inches="tight")
        if compact:
            cell = HEATMAP_COMPACT_CELL
            row_height = HEATMAP_COMPACT_GROUP_ROW_HEIGHT if row_groups else HEATMAP_COMPACT_ROW_HEIGHT
            fontsize, line, separator = 6, 0.25, 2
        else:
            cell = max(text_width("+888", 6), text_width("100%", 6)) + HEATMAP_CELL_PADDING
            row_height = HEATMAP_ROW_HEIGHT
            fontsize, line, separator = 7, 0.5, 4
        heat_width, height = cell * len(columns), row_height * len(table)
        extra_width = cell * len(extra) + HEATMAP_EXTRA_GAP if extra else 0
        absolute_width = cell * len(absolute) + HEATMAP_EXTRA_GAP if absolute else 0
        width = absolute_width + heat_width + extra_width + HEATMAP_CBAR_GAP + HEATMAP_CBAR_WIDTH
        fig = plt.figure(figsize=(width, height))
        ax = fig.add_axes((absolute_width / width, 0, heat_width / width, 1))
        # The axes with the row labels, the leftmost one
        label_ax = ax
        if absolute:
            label_ax = fig.add_axes((0, 0, (absolute_width - HEATMAP_EXTRA_GAP) / width, 1))
        if extra:
            extra_ax = fig.add_axes(((absolute_width + heat_width + HEATMAP_EXTRA_GAP) / width, 0,
                                     (extra_width - HEATMAP_EXTRA_GAP) / width, 1))
        cbar_height = 0.5 if len(table) > 15 and not extra and not compact else 1
        cbar_ax = fig.add_axes((1 - HEATMAP_CBAR_WIDTH / width, (1 - cbar_height) / 2, HEATMAP_CBAR_WIDTH / width,
                                cbar_height))
        sns.heatmap(table, annot=False if compact else annot, fmt="", annot_kws={"fontsize": 6}, linewidths=line,
                    linecolor=SURFACE, ax=ax, cbar_ax=cbar_ax, cbar_kws=cbar_kws, xticklabels=True,
                    yticklabels=not compact and not absolute, **style)
        if absolute:
            sns.heatmap(times_colors, annot=False if compact else times_annot, fmt="", annot_kws={"fontsize": 6},
                        linewidths=line, linecolor=SURFACE, cmap=SEQUENTIAL, vmin=0, vmax=1, cbar=False,
                        xticklabels=True, yticklabels=not compact, ax=label_ax)
            label_ax.set_ylabel("")
            label_ax.set_xlabel("")
            label_ax.grid(False)
            label_ax.axhline(1, color=SURFACE, linewidth=separator)
            absolute_mesh = label_ax.collections[0]
            for label, start, count in merged_times:
                value = times_colors[label].iloc[start]
                if np.isnan(value):
                    continue
                color = absolute_mesh.cmap(absolute_mesh.norm(value))
                x = list(absolute).index(label)
                label_ax.add_patch(Rectangle((x, start), 1, count, facecolor=color, edgecolor=SURFACE, linewidth=line))
                if not compact:
                    text = ".15" if sns.utils.relative_luminance(color) > 0.408 else "w"
                    label_ax.text(x + 0.5, start + count / 2, milliseconds(10 ** times[label].iloc[start]),
                                  ha="center", va="center", fontsize=6, color=text)
        cbar_ax.tick_params(labelsize=fontsize)
        cbar_ax.yaxis.label.set_fontsize(fontsize + 1)
        ax.set_ylabel("")
        ax.set_xlabel("")
        label_ax.tick_params(axis="y", labelsize=7)
        ax.tick_params(axis="x", labelsize=fontsize)
        ax.grid(False)
        # One cell per group for the shared runs, over the cells of its rows, with the color of the value
        mesh = ax.collections[0]
        for column, start, count, labels, values in merged:
            if values.empty:
                continue
            color = mesh.cmap(mesh.norm(values.iloc[0]))
            x = columns.index(column)
            ax.add_patch(Rectangle((x, start), 1, count, facecolor=color, edgecolor=SURFACE, linewidth=line))
            if not labels.empty and not compact:
                text = ".15" if sns.utils.relative_luminance(color) > 0.408 else "w"
                ax.text(x + 0.5, start + count / 2, labels.iloc[0], ha="center", va="center", fontsize=6, color=text)
        # The average row is set apart from the others, its label in bold, in the compact version the only row label
        ax.axhline(1, color=SURFACE, linewidth=separator)
        if compact:
            label_ax.annotate(AVERAGE_ROW, xy=(0, 0.5), xycoords=("axes fraction", "data"),
                              xytext=(-8 if row_groups else -4, 0),
                        textcoords="offset points", ha="right", va="center", fontsize=fontsize + 1, color=TEXT,
                        fontweight="bold", annotation_clip=False)
        else:
            label_ax.get_yticklabels()[0].set_fontweight("bold")
        # The name of each group left of the row labels, with a bracket over its rows. A group with a single row of
        # the same name needs none, unless the row labels are left out.
        if row_groups:
            if compact:
                offset = 4
            else:
                renderer = fig.canvas.get_renderer()
                offset = max(label.get_window_extent(renderer).width
                             for label in label_ax.get_yticklabels()) * 72 / fig.dpi + 10
            to_left = blended_transform_factory(label_ax.transAxes, label_ax.transData) + ScaledTranslation(-offset / 72, 0,
                                                                                                fig.dpi_scale_trans)
            for group, start, count in group_spans:
                if count == 1 and table.index[start] == group and not compact:
                    continue
                inset = 0.2 if count > 1 or not compact else 0.1
                label_ax.plot([0, 0], [start + inset, start + count - inset], color=TEXT_SECONDARY, linewidth=0.8,
                        transform=to_left, clip_on=False)
                label_ax.annotate(group, xy=(0, start + count / 2), xycoords=to_left, xytext=(-4, 0),
                            textcoords="offset points", ha="right", va="center", fontsize=fontsize + 1, color=TEXT,
                            annotation_clip=False)
        # Labels of the columns at the top, right above the average row: rotated, vertical in the narrow compact cells
        rotation = {"rotation": 90, "ha": "center", "va": "bottom"} if compact else {
            "rotation": 45, "ha": "left", "va": "bottom", "rotation_mode": "anchor"}
        ax.xaxis.tick_top()
        ax.set_xticks(np.arange(len(columns)) + 0.5)
        ax.set_xticklabels([column.split("\n")[-1] for column in columns], **rotation)
        if extra:
            sns.heatmap(shares, annot=False if compact else shares.map(lambda v: "" if np.isnan(v) else f"{v * 100:.0f}%"),
                        fmt="", annot_kws={"fontsize": 6}, linewidths=line, linecolor=SURFACE, cmap=SEQUENTIAL, vmin=0,
                        vmax=1, cbar=False, xticklabels=True, ax=extra_ax)
            extra_ax.set_ylabel("")
            extra_ax.set_xlabel("")
            extra_ax.set_yticks([])
            extra_ax.tick_params(axis="x", labelsize=fontsize)
            extra_ax.xaxis.tick_top()
            extra_ax.set_xticks(np.arange(len(extra)) + 0.5)
            extra_ax.set_xticklabels(list(extra), **rotation)
            extra_ax.axhline(1, color=SURFACE, linewidth=separator)
            extra_ax.grid(False)
        if absolute:
            label_ax.xaxis.tick_top()
            label_ax.tick_params(axis="x", labelsize=fontsize)
            label_ax.set_xticks(np.arange(len(absolute)) + 0.5)
            label_ax.set_xticklabels(list(absolute), **rotation)
        # Points from the top of the cells to the top of the column labels, the run names, the extra title and the
        # title go above
        renderer = fig.canvas.get_renderer()
        labels_top = (max(label.get_window_extent(renderer).y1
                          for axes in [ax] + ([extra_ax] if extra else []) + ([label_ax] if absolute else [])
                          for label in axes.get_xticklabels())
                      - ax.get_window_extent(renderer).y1) * 72 / fig.dpi

        def header(axes, text, x):
            axes.annotate(text, xy=(x, 1), xycoords=("data", "axes fraction"), xytext=(0, labels_top + 3),
                          textcoords="offset points", ha="center", va="bottom", fontsize=fontsize + 1, color=TEXT,
                          annotation_clip=False)

        # Separate the runs and name them above their group of columns, the columns only name the backend
        lines = 0
        if multi:
            position = 0
            # If a run name is wider than its columns, all are wrapped to fit above them: at the commas, and in the
            # narrow compact cells also at the spaces if that is not enough
            too_wide = lambda text, names: max(text_width(line, fontsize + 1) for line in text.split("\n")) \
                > cell * len(names) - 0.15
            run_names = {run: run for run, _ in run_backends}
            for separator_text in [", "] + ([" "] if compact else []):
                if any(too_wide(name, names) and separator_text in name for (run, names), name
                       in zip(run_backends, run_names.values())):
                    run_names = {run: name.replace(separator_text, "\n") for run, name in run_names.items()}
            lines = max(name.count("\n") + 1 for name in run_names.values())
            for index, (run, names) in enumerate(run_backends):
                if index:
                    ax.axvline(position, color=SURFACE, linewidth=separator)
                header(ax, run_names[run], position + len(names) / 2)
                position += len(names)
        if extra and extra_title:
            # Next to the run names, wrapped if it is wider than the columns
            text = extra_title
            if text_width(text, fontsize + 1) > cell * len(extra) - 0.05:
                text = text.replace(" (", "\n(") if " (" in text else text.replace(" ", "\n")
            header(extra_ax, text, len(extra) / 2)
            lines = max(lines, text.count("\n") + 1)
        if absolute and absolute_title:
            text = absolute_title
            if text_width(text, fontsize + 1) > cell * len(absolute) - 0.05:
                text = text.replace(" (", "\n(") if " (" in text else text.replace(" ", "\n")
            header(label_ax, text, len(absolute) / 2)
            lines = max(lines, text.count("\n") + 1)
        full_title = title + (" (change in %)" if relative else " (ms)")
        pad = 6 + 10 * lines
        if compact:
            # The narrow cells are often less wide than the title: centered over the whole figure, above the run names
            fig.suptitle(full_title, y=1 + (labels_top + pad + 4) / 72 / height, va="bottom", fontweight="bold")
        else:
            # Above the column labels of the heatmap, which matplotlib accounts for by itself
            ax.set_title(full_title, pad=pad + max(0.0, labels_top - (
                max(label.get_window_extent(renderer).y1 for label in ax.get_xticklabels())
                - ax.get_window_extent(renderer).y1) * 72 / fig.dpi))
        save(fig, name)

    render(plot_name, compact=False)


def milliseconds(ms):
    """A time in ms that fits a heatmap cell: with one decimal below 10 ms, in seconds from 10 s."""
    if ms < 10:
        return f"{ms:.1f}"
    if ms < 10000:
        return f"{ms:.0f}"
    return f"{ms / 1000:.0f}s"


def relative_to_own_baseline(pairs, baseline):
    """Results for generate_heatmap with relative=baseline in which every variant is relative to its own baseline:
    pairs is {variant: (series, baseline series)}, both {benchmark: samples}. The samples of each benchmark are divided
    by the median of the same benchmark in the baseline series, the baseline is 1 for all benchmarks. So every cell is
    the median of the variant divided by the median of its baseline, benchmarks missing in either are left out."""
    normalized = {}
    for variant, (series, base) in pairs.items():
        medians = {benchmark: statistics.median(samples) for benchmark, samples in base.items()}
        normalized[variant] = {benchmark: [sample / medians[benchmark] for sample in samples]
                               for benchmark, samples in series.items() if medians.get(benchmark)}
    benchmarks = {benchmark for series in normalized.values() for benchmark in series}
    return {baseline: {benchmark: [1.0] for benchmark in benchmarks}, **normalized}


def backend_shares(compiletimes, backendtimes, variant):
    """{benchmark: share} of the backend in the compile time of variant: backend time / compile time of the medians."""
    total = median_of_series(compiletimes[variant])
    backend = median_of_series(backendtimes[variant])
    return {benchmark: backend[benchmark] / time for benchmark, time in total.items() if benchmark in backend}


def generate_heatmap_self_perf(plot_name, title, results, phases, relative="LLVM", limits=None):
    """generate_heatmap of several phases of self-profile results, one group of backend columns per phase."""
    generate_heatmap(plot_name, title, [self_perf_results(results, phase)[0] for phase in phases],
                     [Wrapper(phase) for phase in phases], relative, limits)


def runtime_per_group(results, groups):
    """Runtime results {variant: {benchmark: samples}} as {variant: {group: [geometric mean of the benchmark medians]}},
    with groups {group: [benchmark]}. A group is left out for a variant that lacks any of its benchmarks, its mean
    wouldn't be comparable to the one of the baseline."""
    per_group = {}
    for variant, series in results.items():
        for group, benchmarks in groups.items():
            if benchmarks and all(benchmark in series for benchmark in benchmarks):
                mean = statistics.geometric_mean(statistics.median(series[benchmark]) for benchmark in benchmarks)
                per_group.setdefault(variant, {})[group] = [mean]
    return per_group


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
        results.append({variant: {row: series[group] for (group, _), row in rows.items() if group in series}
                        for variant, series in compiletime.items()})
        runs.append(Wrapper(f"{compile_label}, {setting}" if setting else compile_label))
        shared_runs.append(runs[-1].display_name())
        results.append({variant: {row: series[benchmark] for (_, benchmark), row in rows.items() if benchmark in series}
                        for variant, series in runtime.items()})
        runs.append(Wrapper(f"Runtime, {setting}" if setting else "Runtime"))
    return results, runs, row_groups, shared_runs


def strip_prefix(results, prefix):
    """{variant: {benchmark: samples}} with the prefix removed from the benchmark names."""
    return {variant: {benchmark.removeprefix(prefix): samples for benchmark, samples in series.items()}
            for variant, series in results.items()}


def generate_compile_runtime_heatmap(plot_name, title, compiletimes, runtimes, settings, groups, relative="LLVM",
                                     prefix="", compile_label="Compile time", absolute_baseline=False):
    """generate_heatmap with the compile time of the runtime benchmark groups next to the runtime of each of their
    benchmarks (rows), see compile_runtime_runs. With absolute_baseline, the times of the baseline itself are shown in
    ms left of the changes, one column per run."""
    results, runs, row_groups, shared_runs = compile_runtime_runs(compiletimes, runtimes, settings, groups, prefix,
                                                                  compile_label)
    absolute = None
    if absolute_baseline:
        absolute = {run.display_name(): median_of_series(result[relative])
                    for run, result in zip(runs, results) if relative in result}
    generate_heatmap(plot_name, title, results, runs, relative, row_groups=row_groups, shared_runs=shared_runs,
                     absolute=absolute, absolute_title=f"{relative} (ms)", absolute_shared=shared_runs)

def generate_compile_runtime_scatter(plot_name, title, compiletimes, runtimes, settings, groups, relative="LLVM",
                                     prefix="", compile_label="Backend compile time"):
    """Per setting (one panel each), every variant as a point with the average compile time of the runtime benchmark
    groups on the x axis and the average runtime of their benchmarks on the y axis, both relative to the baseline,
    with the bootstrapped 95% confidence interval as error bars. The averages are geometric means like the average row
    of generate_compile_runtime_heatmap: the compile time over the groups, the runtime over the benchmarks. Arguments
    like compile_runtime_runs."""
    fig, axes = panels(len(settings), width=4, height=3.4, sharex=False, sharey=False)
    print(f"{compile_label} and runtime (geometric mean relative to {relative}, 95% CI):")
    for ax, setting, compiletime, runtime in zip(axes, settings, compiletimes, runtimes):
        compiletime = {variant: {group: samples for group, samples in series.items() if group in groups}
                       for variant, series in strip_prefix(compiletime, prefix).items()}
        benchmarks = {benchmark for names in groups.values() for benchmark in names}
        runtime = {variant: {benchmark: samples for benchmark, samples in series.items() if benchmark in benchmarks}
                   for variant, series in runtime.items()}
        compile_df = benchmark_frame([compiletime], [Wrapper(setting)], relative)
        runtime_df = benchmark_frame([runtime], [Wrapper(setting)], relative)
        backends = [backend for backend in ordered(set(compile_df["Backend"]) & set(runtime_df["Backend"]))]
        for backend in backends:
            x, x_low, x_high = geomean_ci(compile_df[compile_df["Backend"] == backend]["Ratio"])
            y, y_low, y_high = geomean_ci(runtime_df[runtime_df["Backend"] == backend]["Ratio"])
            color = variant_color(backend)
            ax.errorbar(x, y, xerr=[[x - x_low], [x_high - x]], yerr=[[y - y_low], [y_high - y]], fmt="o",
                        color=color, markersize=6, elinewidth=1, capsize=0, label=backend, zorder=3)
            print(f"  {setting or '':>8} {backend:>24}: compile {percent(x)} [{percent(x_low)}, {percent(x_high)}], "
                  f"runtime {percent(y)} [{percent(y_low)}, {percent(y_high)}]")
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