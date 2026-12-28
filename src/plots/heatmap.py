"""Heatmap: a row per benchmark, a column per run and backend, the cells are ratios (see data.py) shown as change in %."""
import itertools
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter

from src.plots.config import (AVERAGE_ROW, DIVERGING, HEATMAP_CBAR_WIDTH, HEATMAP_CELL_FONTSIZE, HEATMAP_CELL_HEIGHT,
                              HEATMAP_CELL_WIDTH, HEATMAP_FONTSIZE, HEATMAP_LINE, HEATMAP_RUN_LINE, SEQUENTIAL, SURFACE, TEXT)
from src.helper import FALLBACK_MARK, FALLBACK_NOTE
from src.plots.data import build_dataframe
from src.plots.helpers import ordered, percent, ratio_ticks, save, text_color

# The column labels above the cells
COLUMN_LABELS = {"rotation": 45, "ha": "left", "va": "bottom", "rotation_mode": "anchor"}
# Points between the lines of the run names
HEADER_LINE = 1.4 * (HEATMAP_FONTSIZE + 1)


def generate_heatmap(plot_name, results, runs, extra=None, extra_title=None, limits=None, row_groups=None,
                     shared_runs=(), extra_labels=None, geomean=True):
    """extra: shares (0 to 1) as {benchmark: share} shown right of the heatmap under extra_title, a column per run
    or, with extra_labels, a column per label"""
    results, runs = list(results), list(runs)
    df = build_dataframe(results, runs)
    if df.empty:
        print(f"Heatmap {plot_name}: no results, skipped")
        return
    row_groups = row_groups or {}

    ##### TABLE #####

    # Logarithms of the ratios, so the colors and the averages are symmetric around the baseline
    df["Value"] = np.log(df["Ratio"])
    table = df.pivot_table(index="Benchmark", columns=["Run", "Backend"], values="Value")
    run_names = [run.display_name() for run in runs]
    columns = [(run, backend) for run in run_names for backend in ordered(set(df["Backend"])) if (run, backend) in table]
    table = table.reindex(columns=pd.MultiIndex.from_tuples(columns))
    group = lambda row: row_groups.get(row, row)
    table = table.loc[sorted(table.index, key=lambda row: (group(row).lower(), group(row), row.lower(), row))]

    # In the shared runs every group counts once for the average, not once per row
    average = table.mean()
    shared = [column for column in columns if column[0] in shared_runs]
    if shared:
        average[shared] = table[shared].groupby(group).mean().mean()
    if geomean:
        table = pd.concat([average.to_frame(AVERAGE_ROW).T, table])

    # The groups with several rows as (first row, number of rows), the average is row 0. Their cells in the shared
    # runs are merged into one.
    spans, start = [], 1
    for _, rows in itertools.groupby(table.index[1:], key=group):
        count = len(list(rows))
        if count > 1:
            spans.append((start, count))
        start += count
    merged = [columns.index(column) for column in shared]

    # The cells for which TPDE fell back to LLVM as (row, column) indices, not the average
    fallbacks = {(run.display_name(), backend): benchmarks for run in runs if hasattr(run, "fallbacks")
                 for backend, benchmarks in run.fallbacks().items()}
    marked = {(y, x) for x, column in enumerate(columns) for y, row in enumerate(table.index)
              if y > 0 and row in fallbacks.get(column, ()) and not np.isnan(table.iat[y, x])}

    annot = table.map(cell_text)
    for y, x in marked:
        annot.iat[y, x] += FALLBACK_MARK
    for x in merged:
        for start, count in spans:
            annot.iloc[start:start + count, x] = ""

    if limits:
        low, high = math.log(limits[0]), math.log(limits[1])
    else:
        high = np.nanpercentile(np.abs(table.to_numpy()), 98)
        low = -high

    ##### FIGURE #####

    run_labels = [run for run in run_names if any(column[0] == run for column in columns)]
    extra_names = extra_labels or [run.display_name() for run in runs]
    extra_order = extra_labels or run_labels
    extra_columns = len(extra_order) if extra else 0
    width = HEATMAP_CELL_WIDTH * (len(columns) + extra_columns + 1) + HEATMAP_CBAR_WIDTH
    fig = plt.figure(figsize=(width, HEATMAP_CELL_HEIGHT * len(table)))
    ax = fig.add_axes((0, 0, HEATMAP_CELL_WIDTH * len(columns) / width, 1))
    cbar_ax = fig.add_axes((1 - HEATMAP_CBAR_WIDTH / width, 0, HEATMAP_CBAR_WIDTH / width, 1))

    # Short heatmaps have only room for the ends and the baseline on the color scale
    ticks = ratio_ticks(math.exp(low), math.exp(high))
    if len(ticks) > len(table) + 1:
        ticks = [tick for tick in ticks if tick in (ticks[0], 1, ticks[-1])]

    sns.heatmap(table, annot=annot, fmt="", annot_kws={"fontsize": HEATMAP_CELL_FONTSIZE}, linewidths=HEATMAP_LINE,
                linecolor=SURFACE, ax=ax, cbar_ax=cbar_ax, xticklabels=True, yticklabels=True, cmap=DIVERGING,
                center=0, vmin=low, vmax=high,
                cbar_kws={"format": FuncFormatter(lambda v, _: percent(math.exp(v))),
                          "ticks": [math.log(tick) for tick in ticks]})
    label_columns(ax, [backend for _, backend in columns])
    ax.tick_params(axis="y", labelsize=HEATMAP_FONTSIZE, length=0)
    if geomean:
        ax.get_yticklabels()[0].set_fontweight("bold")
    cbar_ax.tick_params(labelsize=HEATMAP_FONTSIZE)
    merge_cells(ax, table, merged, spans, marked)
    if marked:
        ax.annotate(f"{FALLBACK_MARK} {FALLBACK_NOTE}", xy=(0, 0), xycoords="axes fraction", xytext=(0, -4),
                    textcoords="offset points", ha="left", va="top", fontsize=HEATMAP_FONTSIZE,
                    annotation_clip=False)
    # Lines between the columns of the runs, over the height of the cells
    widths = [sum(column[0] == run for column in columns) for run in run_labels]
    for x in np.cumsum(widths)[:-1]:
        ax.axvline(x, color=TEXT, linewidth=HEATMAP_RUN_LINE)

    if extra:
        shares = pd.DataFrame({name: pd.Series(values, dtype=float) for name, values in zip(extra_names, extra)})
        shares = shares.reindex(index=table.index, columns=extra_order)
        shares.loc[AVERAGE_ROW] = shares.iloc[1:].mean()
        extra_ax = fig.add_axes((HEATMAP_CELL_WIDTH * len(columns) / width, 0,
                                 HEATMAP_CELL_WIDTH * extra_columns / width, 1))
        sns.heatmap(shares, annot=shares.map(lambda v: "" if np.isnan(v) else f"{v * 100:.0f}%"), fmt="",
                    annot_kws={"fontsize": HEATMAP_CELL_FONTSIZE}, linewidths=HEATMAP_LINE, linecolor=SURFACE,
                    cmap=SEQUENTIAL, vmin=0, vmax=1, cbar=False, yticklabels=False, ax=extra_ax)
        # The labels or a column per run under the title, or just the title over a single column
        if extra_labels:
            label_columns(extra_ax, extra_labels)
        else:
            label_columns(extra_ax, distinct_parts(run_labels) if len(run_labels) > 1 else [extra_title or ""])

    # The runs above their columns, only if there are several
    if len(run_labels) > 1:
        renderer = fig.canvas.get_renderer()
        axes = [ax, extra_ax] if extra else [ax]
        # Points from the top of the cells to the top of the column labels
        offset = max(label.get_window_extent(renderer).y1 for axis in axes for label in axis.get_xticklabels())
        offset = (offset - ax.get_window_extent(renderer).y1) * 72 / fig.dpi + 4
        header(ax, [name.split(", ") for name in distinct_parts(run_labels)], widths, offset)
        if extra:
            header(extra_ax, [[extra_title or ""]], [extra_columns], offset)

    save(fig, plot_name)


def cell_text(value):
    if np.isnan(value):
        return ""
    change = round((math.exp(value) - 1) * 100)
    return "0" if change == 0 else f"{change:+d}"


def distinct_parts(names):
    """The names without the comma separated parts all of them share (e.g. the default settings of the runs)"""
    parts = [name.split(", ") for name in names]
    common = set.intersection(*map(set, parts))
    return [", ".join(part for part in name if part not in common) for name in parts]


def label_columns(ax, labels):
    """Labels above every column of the heatmap ax"""
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.grid(False)
    ax.xaxis.tick_top()
    ax.set_xticks(np.arange(len(labels)) + 0.5, labels, fontsize=HEATMAP_FONTSIZE, **COLUMN_LABELS)


def header(ax, names, widths, offset):
    """The names over their groups of columns (as wide as widths), offset points above the cells. The parts of the
    names are stacked, consecutive groups that start with the same parts get them once over all of them (e.g. the
    cores over the threads)."""
    levels = max(map(len, names))
    bounds = np.cumsum([0, *widths])
    for level in range(levels):
        prefix = lambda index: names[index][:level + 1]
        start = 0
        for end in range(1, len(names) + 1):
            if end < len(names) and prefix(end) == prefix(start):
                continue
            label = names[start][level] if level < len(names[start]) else ""
            ax.annotate(label, xy=((bounds[start] + bounds[end]) / 2, 1), xycoords=("data", "axes fraction"),
                        xytext=(0, offset + (levels - 1 - level) * HEADER_LINE), textcoords="offset points",
                        ha="center", va="bottom", fontsize=HEATMAP_FONTSIZE + 1, annotation_clip=False)
            start = end


def merge_cells(ax, table, columns, spans, marked=()):
    """Draws the cells of the columns (indices) in every span of rows (first row, number of rows) as one, with the
    value of their first row, marked if one of its cells (row, column) is"""
    mesh = ax.collections[0]
    for x in columns:
        for start, count in spans:
            values = table.iloc[start:start + count, x].dropna()
            if values.empty:
                continue
            color = mesh.cmap(mesh.norm(values.iloc[0]))
            ax.add_patch(Rectangle((x, start), 1, count, facecolor=color, edgecolor=SURFACE, linewidth=HEATMAP_LINE))
            mark = FALLBACK_MARK if any((y, x) in marked for y in range(start, start + count)) else ""
            ax.text(x + 0.5, start + count / 2, cell_text(values.iloc[0]) + mark, ha="center", va="center",
                    fontsize=HEATMAP_CELL_FONTSIZE, color=text_color(color))
