import math

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

from src.plots.config import BACKEND_COLORS, GRID, NEUTRAL, SURFACE, TEXT_SECONDARY
from src.plots.helpers import ordered, save

GROUP_MARKERS = ["s", "^", "o", "D", "v"]

def generate_pareto(plot_name, points, x_label, y_label, baseline, zoom_exclude=()):
    groups = list(dict.fromkeys(group for group, _ in points))
    names = ordered(dict.fromkeys(name for _, name in points))
    markers = dict(zip(groups, GROUP_MARKERS))

    def draw(ax, shown, size, ticks):
        shown = {(group, name): point for (group, name), point in points.items() if name in shown}
        ax.axhline(0, color=TEXT_SECONDARY, linestyle="--", linewidth=1, zorder=1)
        ax.axvline(0, color=TEXT_SECONDARY, linestyle="--", linewidth=1, zorder=1)
        for (group, name), (x, y) in shown.items():
            ax.scatter(x, y, s=size, marker=markers[group], color=BACKEND_COLORS[name], edgecolor=SURFACE,
                       linewidth=1, zorder=3)
        # The pareto front: by compile time, every point with a better runtime than all before it
        front, best = [], math.inf
        for x, y in sorted(shown.values()):
            if y < best:
                front.append((x, y))
                best = y
        ax.plot(*zip(*front), color=TEXT_SECONDARY, linewidth=1, zorder=2)
        print("  Pareto front: " + ", ".join(f"({x:+.0f}%, {y:+.0f}%)" for x, y in front))
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_locator(MaxNLocator(nbins=ticks, steps=[1, 2, 2.5, 5, 10]))
            axis.set_major_formatter(FuncFormatter(lambda value, _: "0%" if abs(value) < 0.5 else f"{value:+.0f}%"))
        ax.grid(True, color=GRID, linewidth=0.6)

    fig, ax = plt.subplots(figsize=(6.4, 4.4), layout="constrained")
    draw(ax, names, 40, 8)
    ax.set_xlim(-100, max(0, *(x for x, _ in points.values())) + 10)
    ax.set_ylim(-100, max(0, *(y for _, y in points.values())) + 10)
    ax.set_xlabel(f"{x_label} relative to {baseline}")
    ax.set_ylabel(f"{y_label} relative to {baseline}")

    inset = ax.inset_axes([0.36, 0.48, 0.62, 0.45], zorder=10)
    draw(inset, [name for name in names if name not in zoom_exclude], 28, 6)
    inset.margins(0.1)
    inset.tick_params(labelsize=7)
    inset.set_title(f"Without {' and '.join(name for name in zoom_exclude if name in names)}", fontsize=8,
                    fontweight="normal")
    for spine in inset.spines.values():
        spine.set(visible=True, color=NEUTRAL, linewidth=0.8)

    def handle(**style):
        return plt.Line2D([], [], linestyle="", markersize=7, markeredgecolor=SURFACE, **style)
    legend = fig.legend([handle(), *(handle(marker="o", color=BACKEND_COLORS[name]) for name in names),
                         handle(), *(handle(marker=markers[group], color=NEUTRAL) for group in groups),
                         handle(), plt.Line2D([], [], color=TEXT_SECONDARY, linewidth=1)],
                        ["Backend", *names, "CGUs", *groups, "", "Pareto front"], loc="outside right upper",
                        handlelength=1.5)
    for text in legend.get_texts():
        if text.get_text() in ("Backend", "CGUs"):
            text.set_position((-25, 0))

    # White area behind zoom
    fig.canvas.draw()
    box = inset.get_tightbbox().padded(4 * fig.dpi / 72).transformed(ax.transAxes.inverted())
    ax.add_patch(plt.Rectangle((box.x0, box.y0), 1 - box.x0, 1 - box.y0, transform=ax.transAxes,
                               facecolor=SURFACE, edgecolor="none", zorder=9, clip_on=False))
    save(fig, plot_name)