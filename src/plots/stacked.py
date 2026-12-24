import matplotlib.pyplot as plt
from matplotlib import ticker

from src.plots.config import PHASE_COLORS, SURFACE
from src.plots.helpers import save


def generate_phases(plot_name, times, baseline, x_label):
    fig, ax = plt.subplots(figsize=(6.4, 0.38 * len(times) + 1.1), layout="constrained")
    total = sum(times[baseline].values())
    left = dict.fromkeys(times, 0.0)
    for phase, color in PHASE_COLORS.items():
        widths = [phases.get(phase, 0.0) / total for phases in times.values()]
        if not any(widths):
            continue
        ax.barh(list(times), widths, 0.6, left=list(left.values()), color=color, edgecolor=SURFACE, linewidth=0.5,
                label=phase, zorder=3)
        left = {backend: start + width for (backend, start), width in zip(left.items(), widths)}

    ax.invert_yaxis()
    ax.set_xlim(0, max(1, *left.values()))
    ax.grid(False, axis="y")
    ax.grid(True, axis="x")
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f"{x:g} ms"))
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(x_label)
    fig.legend(loc="outside upper center", ncols=5, fontsize=8)
    save(fig, plot_name)
