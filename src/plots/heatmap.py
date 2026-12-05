"""Heatmaps: a row per benchmark, a column per run and backend, the cells relative to a baseline backend.
generate_heatmap draws all of them, the other functions prepare special cases for it."""
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
from matplotlib.transforms import ScaledTranslation, blended_transform_factory

from src.plots.config import (AVERAGE_ROW, DIVERGING, HEATMAP_CBAR_GAP, HEATMAP_CBAR_WIDTH, HEATMAP_CELL_FONTSIZE,
                              HEATMAP_CELL_PADDING, HEATMAP_EXTRA_GAP, HEATMAP_FONTSIZE, HEATMAP_LINE,
                              HEATMAP_ROW_HEIGHT, HEATMAP_SEPARATOR, SEQUENTIAL, SURFACE, TEXT, TEXT_SECONDARY)
from src.plots.data import benchmark_frame, compile_runtime_runs, self_perf_results
from src.plots.helpers import Wrapper, ordered, percent, ratio_ticks, save, text_color, text_width

# The column labels above the cells
COLUMN_LABELS = {"rotation": 45, "ha": "left", "va": "bottom", "rotation_mode": "anchor"}


def generate_heatmap(plot_name, title, results, runs, relative="LLVM", limits=None, extra=None, extra_title=None,
                     row_groups=None, shared_runs=()):
    """Every benchmark (rows) with every run and backend (columns) relative to the backend relative, sorted
    alphabetically (ignoring case). Missing cells are benchmarks a backend failed on, backends without any result in a
    run get no column. limits is the (low, high) ratio of the color scale, beyond which the colors saturate, by default
    symmetric around the baseline at the 98th percentile of the changes.

    extra are additional columns {label: {benchmark: share}} with shares between 0 and 1, shown in % at the end of each
    row with their own color scale, under extra_title.

    row_groups {row: group} keeps the rows of a group together and names the group left of them: the groups and the
    rows within a group are sorted alphabetically. The runs named in shared_runs have the same value in every row of a
    group, which is drawn as one cell spanning the rows of the group.

    The columns are named above the cells, the first row is the average of each column: the geometric mean of the
    ratios of all rows, in the shared runs of all groups, and the mean of the extra shares."""
    df = benchmark_frame(results, runs, relative)
    if df.empty:
        print(f"Heatmap {plot_name}: no results, skipped")
        return
    run_names = [run.display_name() for run in runs]
    multi = len(run_names) > 1

    ##### TABLE #####

    # One column per run and backend, named "run\nbackend" (only the backend with a single run). Backends without
    # results in a run get no column, runs without any results none at all.
    column_name = lambda run, backend: f"{run}\n{backend}" if multi else backend
    df["Column"] = [column_name(run, backend) for run, backend in zip(df["Run"], df["Backend"])]
    present = set(df["Column"])
    backends = ordered(set(df["Backend"]))
    run_backends = [(run, [backend for backend in backends if column_name(run, backend) in present])
                    for run in run_names]
    run_backends = [(run, names) for run, names in run_backends if names]
    columns = [column_name(run, backend) for run, names in run_backends for backend in names]

    # The cells are the logarithms of the ratios, so that the colors (and averages) are symmetric around the baseline
    df["Value"] = np.log(df["Ratio"])
    table = df.pivot_table(index="Benchmark", columns="Column", values="Value").reindex(columns=columns)
    # Alphabetically, ignoring case (ties by the exact name, so the order is deterministic), with row groups by the
    # name of the group first
    group_of = {row: row_groups.get(row, row) if row_groups else "" for row in table.index}
    table = table.loc[sorted(table.index, key=lambda row: (group_of[row].lower(), group_of[row], row.lower(), row))]
    spans = group_spans(table.index, row_groups) if row_groups else []
    shared = [column for column in columns
              if (column.split("\n")[0] if multi else run_names[0]) in shared_runs] if row_groups else []

    # The average of every column as the first row, the mean of the logarithms (the geometric mean of the ratios). In
    # the shared columns, every group counts once instead of once per row.
    average = table.mean(axis=0)
    for column in shared:
        average[column] = np.nanmean([table[column].iloc[start - 1:start - 1 + count].mean()
                                      for _, start, count in spans])
    table = pd.concat([average.to_frame(AVERAGE_ROW).T, table])

    def cell_text(value):
        if np.isnan(value):
            return ""
        change = round((math.exp(value) - 1) * 100)
        return "0" if change == 0 else f"{change:+d}"

    annot = table.map(cell_text)
    merged = merge_shared_cells(table, annot, shared, spans)

    if limits:
        low, high = math.log(limits[0]), math.log(limits[1])
    else:
        high = np.nanpercentile(np.abs(table.to_numpy()), 98)
        low = -high

    if extra:
        shares = pd.DataFrame({label: pd.Series(values, dtype=float) for label, values in extra.items()})
        shares = shares.reindex(index=table.index, columns=list(extra))
        shares.loc[AVERAGE_ROW] = shares.iloc[1:].mean()

    ##### LAYOUT #####

    # Fixed cell sizes in inches, the labels around the cells extend the figure when it is saved (bbox_inches="tight")
    cell = max(text_width("+888", HEATMAP_CELL_FONTSIZE), text_width("100%", HEATMAP_CELL_FONTSIZE)) \
        + HEATMAP_CELL_PADDING
    height = HEATMAP_ROW_HEIGHT * len(table)
    heat_width = cell * len(columns)
    extra_width = cell * len(extra) + HEATMAP_EXTRA_GAP if extra else 0
    width = heat_width + extra_width + HEATMAP_CBAR_GAP + HEATMAP_CBAR_WIDTH

    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes((0, 0, heat_width / width, 1))
    if extra:
        extra_ax = fig.add_axes(((heat_width + HEATMAP_EXTRA_GAP) / width, 0,
                                 (extra_width - HEATMAP_EXTRA_GAP) / width, 1))
    cbar_height = 0.5 if len(table) > 15 and not extra else 1
    cbar_ax = fig.add_axes((1 - HEATMAP_CBAR_WIDTH / width, (1 - cbar_height) / 2, HEATMAP_CBAR_WIDTH / width,
                            cbar_height))

    ##### CELLS #####

    sns.heatmap(table, annot=annot, fmt="", annot_kws={"fontsize": HEATMAP_CELL_FONTSIZE}, linewidths=HEATMAP_LINE,
                linecolor=SURFACE, ax=ax, cbar_ax=cbar_ax, xticklabels=True, yticklabels=True, cmap=DIVERGING,
                center=0, vmin=low, vmax=high,
                cbar_kws={"format": FuncFormatter(lambda v, _: percent(math.exp(v))),
                          "ticks": [math.log(tick) for tick in ratio_ticks(math.exp(low), math.exp(high))],
                          "label": f"Relative to {relative}"})
    ax.set_ylabel("")
    ax.set_xlabel("")
    ax.grid(False)
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", labelsize=HEATMAP_FONTSIZE)
    ax.tick_params(axis="y", labelsize=HEATMAP_FONTSIZE)
    ax.set_xticks(np.arange(len(columns)) + 0.5)
    # The run is named above the columns of each run (see below)
    ax.set_xticklabels([column.split("\n")[-1] for column in columns], **COLUMN_LABELS)
    # The average row is set apart from the others, its label in bold
    ax.axhline(1, color=SURFACE, linewidth=HEATMAP_SEPARATOR)
    ax.get_yticklabels()[0].set_fontweight("bold")
    draw_merged_cells(ax, merged)
    cbar_ax.tick_params(labelsize=HEATMAP_FONTSIZE)
    cbar_ax.yaxis.label.set_fontsize(HEATMAP_FONTSIZE + 1)
    if row_groups:
        draw_group_brackets(fig, ax, table, spans)

    if extra:
        sns.heatmap(shares, annot=shares.map(lambda v: "" if np.isnan(v) else f"{v * 100:.0f}%"), fmt="",
                    annot_kws={"fontsize": HEATMAP_CELL_FONTSIZE}, linewidths=HEATMAP_LINE, linecolor=SURFACE,
                    cmap=SEQUENTIAL, vmin=0, vmax=1, cbar=False, xticklabels=True, yticklabels=False, ax=extra_ax)
        extra_ax.set_ylabel("")
        extra_ax.set_xlabel("")
        extra_ax.grid(False)
        extra_ax.axhline(1, color=SURFACE, linewidth=HEATMAP_SEPARATOR)
        extra_ax.xaxis.tick_top()
        extra_ax.tick_params(axis="x", labelsize=HEATMAP_FONTSIZE)
        extra_ax.set_xticks(np.arange(len(extra)) + 0.5)
        extra_ax.set_xticklabels(list(extra), **COLUMN_LABELS)

    ##### HEADERS #####

    # Points from the top of the cells to the top of the column labels, the run names, the extra title and the title
    # go above
    renderer = fig.canvas.get_renderer()

    def labels_top(axes):
        return (max(label.get_window_extent(renderer).y1 for label in axes.get_xticklabels())
                - ax.get_window_extent(renderer).y1) * 72 / fig.dpi

    top = max(labels_top(ax), labels_top(extra_ax) if extra else 0)

    def header(axes, text, x):
        axes.annotate(text, xy=(x, 1), xycoords=("data", "axes fraction"), xytext=(0, top + 3),
                      textcoords="offset points", ha="center", va="bottom", fontsize=HEATMAP_FONTSIZE + 1, color=TEXT,
                      annotation_clip=False)

    # Separate the runs and name them above their columns. If a run name is wider than its columns, all are wrapped at
    # the commas.
    texts = []
    if multi:
        wrap = any(text_width(run, HEATMAP_FONTSIZE + 1) > cell * len(names) - 0.15 and ", " in run
                   for run, names in run_backends)
        position = 0
        for index, (run, names) in enumerate(run_backends):
            if index:
                ax.axvline(position, color=SURFACE, linewidth=HEATMAP_SEPARATOR)
            texts.append(run.replace(", ", "\n") if wrap else run)
            header(ax, texts[-1], position + len(names) / 2)
            position += len(names)
    if extra and extra_title:
        # Wrapped if it is wider than its columns
        text = extra_title
        if text_width(text, HEATMAP_FONTSIZE + 1) > cell * len(extra) - 0.05:
            text = text.replace(" (", "\n(") if " (" in text else text.replace(" ", "\n")
        texts.append(text)
        header(extra_ax, text, len(extra) / 2)
    lines = max((text.count("\n") + 1 for text in texts), default=0)

    # Above the headers, matplotlib only accounts for the column labels of the heatmap itself
    ax.set_title(title + " (change in %)", pad=6 + 10 * lines + max(0.0, top - labels_top(ax)))
    save(fig, plot_name)


def generate_heatmap_self_perf(plot_name, title, results, phases, relative="LLVM", limits=None):
    """generate_heatmap of several phases of self-profile results, one group of backend columns per phase."""
    generate_heatmap(plot_name, title, [self_perf_results(results, phase)[0] for phase in phases],
                     [Wrapper(phase) for phase in phases], relative, limits)


def generate_compile_runtime_heatmap(plot_name, title, compiletimes, runtimes, settings, groups, relative="LLVM",
                                     prefix="", compile_label="Compile time"):
    """generate_heatmap with the compile time of the runtime benchmark groups next to the runtime of each of their
    benchmarks (rows), see data.compile_runtime_runs."""
    results, runs, row_groups, shared_runs = compile_runtime_runs(compiletimes, runtimes, settings, groups, prefix,
                                                                  compile_label)
    generate_heatmap(plot_name, title, results, runs, relative, row_groups=row_groups, shared_runs=shared_runs)


##### PARTS OF generate_heatmap #####

def group_spans(rows, row_groups):
    """The rows of each group as [group, first row, number of rows] in the order of the rows. The first row counts from
    1, the average row comes first in the table."""
    spans = []
    for index, row in enumerate(rows):
        group = row_groups.get(row, row)
        if spans and spans[-1][0] == group:
            spans[-1][2] += 1
        else:
            spans.append([group, index + 1, 1])
    return spans


def merge_shared_cells(table, annot, shared, spans):
    """The cells of the shared columns that are drawn as one per group, as [(column index, first row, rows, value,
    text)] with the value of the first row that has one. Their texts are removed from annot, draw_merged_cells writes
    them once per group."""
    cells = []
    for column in shared:
        x = list(table.columns).index(column)
        for _, start, count in spans:
            if count == 1:
                continue
            rows = table[column].iloc[start:start + count]
            present = [row for row in range(count) if not np.isnan(rows.iloc[row])]
            if present:
                cells.append((x, start, count, rows.iloc[present[0]], annot.iat[start + present[0], x]))
            annot.iloc[start:start + count, x] = ""
    return cells


def draw_merged_cells(ax, cells):
    """Draws the cells of merge_shared_cells over the cells of their rows, in the colors of the heatmap of ax."""
    mesh = ax.collections[0]
    for x, start, count, value, text in cells:
        color = mesh.cmap(mesh.norm(value))
        ax.add_patch(Rectangle((x, start), 1, count, facecolor=color, edgecolor=SURFACE, linewidth=HEATMAP_LINE))
        ax.text(x + 0.5, start + count / 2, text, ha="center", va="center", fontsize=HEATMAP_CELL_FONTSIZE,
                color=text_color(color))


def draw_group_brackets(fig, ax, table, spans):
    """The name of each group left of the row labels of ax, with a bracket over its rows. A group with a single row of
    the same name needs none."""
    renderer = fig.canvas.get_renderer()
    offset = max(label.get_window_extent(renderer).width for label in ax.get_yticklabels()) * 72 / fig.dpi + 10
    to_left = (blended_transform_factory(ax.transAxes, ax.transData)
               + ScaledTranslation(-offset / 72, 0, fig.dpi_scale_trans))
    for group, start, count in spans:
        if count == 1 and table.index[start] == group:
            continue
        ax.plot([0, 0], [start + 0.2, start + count - 0.2], color=TEXT_SECONDARY, linewidth=0.8, transform=to_left,
                clip_on=False)
        ax.annotate(group, xy=(0, start + count / 2), xycoords=to_left, xytext=(-4, 0), textcoords="offset points",
                    ha="right", va="center", fontsize=HEATMAP_FONTSIZE + 1, color=TEXT, annotation_clip=False)
