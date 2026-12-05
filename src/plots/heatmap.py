"""Heatmap: a row per benchmark, a column per run and backend, the cells are ratios (see data.py) shown as change in %."""
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.ticker import FuncFormatter

from src.plots.config import (AVERAGE_ROW, DIVERGING, HEATMAP_CBAR_WIDTH, HEATMAP_CELL_FONTSIZE, HEATMAP_CELL_HEIGHT,
                              HEATMAP_CELL_WIDTH, HEATMAP_FONTSIZE, HEATMAP_LINE, SEQUENTIAL, SURFACE)
from src.plots.data import build_dataframe
from src.plots.helpers import ordered, percent, ratio_ticks, save, text_width

# The column labels above the cells
COLUMN_LABELS = {"rotation": 45, "ha": "left", "va": "bottom", "rotation_mode": "anchor"}


def generate_heatmap(plot_name, results, runs, extra=None, extra_title=None, limits=None, row_groups=None,
                     shared_runs=()):
    """results are the ratios of every run ({backend: {benchmark: ratio}}, e.g. data.relative_to_one_baseline), runs
    name them. Every benchmark is a row (alphabetically, ignoring case), every run and backend a column, the backend
    names above and the run names below the columns. The first row is the average of each column (geometric mean).

    limits: (low, high) ratio of the color scale, by default symmetric at the 98th percentile of the changes.
    extra: shares between 0 and 1 of every run ({benchmark: share}), drawn as own columns after the heatmap.
    row_groups: {row: group}, the rows of a group are kept together and the group is named left of them. The runs in
    shared_runs have the same value in all rows of a group, it is written once per group (see
    data.compile_runtime_runs)."""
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
    table = pd.concat([average.to_frame(AVERAGE_ROW).T, table])

    annot = table.map(cell_text)
    # The shared value only in the middle row of each group
    if shared:
        for rows in table.index[1:].groupby([group(row) for row in table.index[1:]]).values():
            for row in rows.drop(rows[len(rows) // 2]):
                annot.loc[row, shared] = ""

    if limits:
        low, high = math.log(limits[0]), math.log(limits[1])
    else:
        high = np.nanpercentile(np.abs(table.to_numpy()), 98)
        low = -high

    ##### FIGURE #####

    run_labels = [run for run in run_names if any(column[0] == run for column in columns)]
    extra_columns = len(run_labels) if extra else 0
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
    # The run names only if there are several
    style_axes(ax, [backend for _, backend in columns], run_labels if len(run_labels) > 1 else [],
               [sum(column[0] == run for column in columns) for run in run_labels])
    ax.tick_params(axis="y", labelsize=HEATMAP_FONTSIZE, length=0)
    ax.get_yticklabels()[0].set_fontweight("bold")
    cbar_ax.tick_params(labelsize=HEATMAP_FONTSIZE)
    if row_groups:
        label_groups(ax, [group(row) for row in table.index[1:]])

    if extra:
        shares = pd.DataFrame({run.display_name(): pd.Series(values, dtype=float) for run, values in zip(runs, extra)})
        shares = shares.reindex(index=table.index, columns=run_labels)
        shares.loc[AVERAGE_ROW] = shares.iloc[1:].mean()
        extra_ax = fig.add_axes((HEATMAP_CELL_WIDTH * len(columns) / width, 0,
                                 HEATMAP_CELL_WIDTH * extra_columns / width, 1))
        sns.heatmap(shares, annot=shares.map(lambda v: "" if np.isnan(v) else f"{v * 100:.0f}%"), fmt="",
                    annot_kws={"fontsize": HEATMAP_CELL_FONTSIZE}, linewidths=HEATMAP_LINE, linecolor=SURFACE,
                    cmap=SEQUENTIAL, vmin=0, vmax=1, cbar=False, yticklabels=False, ax=extra_ax)
        # The runs above the columns and the title below, or the title above a single column
        if len(run_labels) > 1:
            style_axes(extra_ax, run_labels)
            extra_ax.xaxis.set_label_position("bottom")
            extra_ax.set_xlabel(extra_title or "", fontsize=HEATMAP_FONTSIZE + 1)
        else:
            style_axes(extra_ax, [extra_title or ""])

    save(fig, plot_name)


def cell_text(value):
    """The ratio (as logarithm) as change in % without decimals"""
    if np.isnan(value):
        return ""
    change = round((math.exp(value) - 1) * 100)
    return "0" if change == 0 else f"{change:+d}"


def style_axes(ax, top_labels, bottom_labels=(), bottom_widths=()):
    """The labels of a heatmap: top_labels above every column, bottom_labels below groups of columns as wide as
    bottom_widths, with ticks between the groups."""
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.grid(False)
    ax.xaxis.tick_top()
    ax.set_xticks(np.arange(len(top_labels)) + 0.5, top_labels, fontsize=HEATMAP_FONTSIZE, **COLUMN_LABELS)
    if bottom_labels:
        bounds = np.cumsum([0, *bottom_widths])
        bottom = ax.secondary_xaxis("bottom")
        bottom.set_xticks((bounds[:-1] + bounds[1:]) / 2, bottom_labels, fontsize=HEATMAP_FONTSIZE + 1)
        bottom.set_xticks(bounds[1:-1], minor=True)
        bottom.tick_params(which="minor", length=12)
        bottom.spines["bottom"].set_visible(False)


def label_groups(ax, groups):
    """The groups (one per row after the average row) left of the row labels, with ticks between them."""
    bounds = [1] + [row + 1 for row in range(1, len(groups)) if groups[row] != groups[row - 1]] + [len(groups) + 1]
    names = [groups[start - 1] for start in bounds[:-1]]
    left = ax.secondary_yaxis("left")
    # Outside of the row labels
    offset = max(text_width(label.get_text(), HEATMAP_FONTSIZE) for label in ax.get_yticklabels()) * 72 + 6
    left.spines["left"].set_position(("outward", offset))
    left.spines["left"].set_visible(False)
    left.set_yticks([(start + end) / 2 for start, end in zip(bounds, bounds[1:])], names, fontsize=HEATMAP_FONTSIZE + 1)
    left.set_yticks(bounds[1:-1], minor=True)
    left.tick_params(which="major", length=0)
    left.tick_params(which="minor", length=6)
