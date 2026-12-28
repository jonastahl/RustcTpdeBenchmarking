import matplotlib.pyplot as plt
from matplotlib import ticker

from src.plots.config import PHASE_COLORS, SURFACE, TEXT, TEXT_SECONDARY
from src.plots.helpers import ordered, percent, save

# Size of the grouped bars in units of the y-axis, a bar and its gap take up 1
GROUP_BAR = 0.8
GROUP_HEADER = 1.2
GROUP_GAP = 0.4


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


def generate_grouped_phases(plot_name, times, x_label, reference, reference_times):
    """The phases of the backends as stacked bars, grouped by benchmark. The benchmarks differ too much in size for a
    common scale, so every group is relative to its slowest backend and the absolute total is written behind the bars.

    times: {benchmark: {backend: {phase: seconds}}}
    reference: name of a backend without phases, its time is only written behind the name of the benchmark
    reference_times: {benchmark: seconds}, the change to it is written behind the totals"""
    times = {benchmark: backends for benchmark, backends in times.items() if backends}
    if not times:
        print(f"Phases {plot_name}: no results, skipped")
        return

    bars = []  # (position, label, {phase: share of the slowest backend}, text behind the bar)
    headers = []  # (position, benchmark)
    position = 0.0
    for benchmark, backends in times.items():
        headers.append((position, benchmark))
        position += GROUP_HEADER
        slowest = max(sum(phases.values()) for phases in backends.values())
        for backend in ordered(backends):
            phases = backends[backend]
            total = sum(phases.values())
            text = f"{total * 1000:.1f} ms"
            if benchmark in reference_times:
                text += f" ({percent(total / reference_times[benchmark])})"
            bars.append((position, backend, {phase: seconds / slowest for phase, seconds in phases.items()}, text))
            position += 1
        position += GROUP_GAP

    fig, ax = plt.subplots(figsize=(6.4, 0.16 * position + 0.9), layout="constrained")
    positions = [bar[0] for bar in bars]
    left = [0.0] * len(bars)
    for phase, color in PHASE_COLORS.items():
        widths = [phases.get(phase, 0.0) for _, _, phases, _ in bars]
        if not any(widths):
            continue
        ax.barh(positions, widths, GROUP_BAR, left=left, color=color, edgecolor=SURFACE, linewidth=0.5, label=phase,
                zorder=3)
        left = [start + width for start, width in zip(left, widths)]

    for (y, _, _, text), end in zip(bars, left):
        ax.annotate(text, (end, y), xytext=(3, 0), textcoords="offset points", va="center",
                    fontsize=7, color=TEXT_SECONDARY)
    for y, benchmark in headers:
        name = ax.text(0, y, benchmark, va="center", fontsize=8, fontweight="bold", color=TEXT)
        if benchmark in reference_times:
            ax.annotate(f"{reference}: {reference_times[benchmark] * 1000:.1f} ms", (1, 0.5), xycoords=name,
                        xytext=(6, 0), textcoords="offset points", va="center", fontsize=7, color=TEXT_SECONDARY)

    ax.set_yticks(positions, [label for _, label, _, _ in bars], fontsize=7)
    ax.set_ylim(position - GROUP_GAP - 0.4, -0.7)
    ax.set_xlim(0, 1.2)  # room for the totals
    ax.set_xticks([tick / 5 for tick in range(6)])
    ax.grid(False, axis="y")
    ax.grid(True, axis="x")
    ax.xaxis.set_major_formatter(ticker.PercentFormatter(1, decimals=0))
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(x_label)
    fig.legend(loc="outside upper center", ncols=5, fontsize=8)
    save(fig, plot_name)
