"""Shared helpers of the plots: saving, colors, formatting, ratio axes and statistics."""
import math
import re

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from matplotlib.textpath import TextPath
from matplotlib.ticker import FixedLocator, FuncFormatter, MaxNLocator, NullLocator

from src.plots import config
from src.plots.config import BACKEND_COLORS, BACKEND_ORDER, BOOTSTRAP_SAMPLES, NEUTRAL, WIDE_RANGE, WIDE_TICKS


class Wrapper:
    """A run named by hand, for plots whose runs aren't runs of src.runs (e.g. one per phase)."""
    def __init__(self, name):
        self._name = name

    def display_name(self):
        return self._name


##### SAVING #####

def save(fig, name):
    """Saves the figure as results/<name>.pdf and .png and closes it."""
    config.RESULTS_DIR.mkdir(exist_ok=True)
    for extension, dpi in [("pdf", "figure"), ("png", 200)]:
        fig.savefig(config.RESULTS_DIR / f"{name}.{extension}", dpi=dpi, bbox_inches="tight")
        print(f"Graph: {config.RESULTS_DIR / name}.{extension}")
    plt.close(fig)


def save_result(key, value):
    """Saves a single value for the thesis in SINGLE_RESULTS, where \\result{key} prints it. The value is written as it
    is (a string is LaTeX, e.g. r"9.1\\,\\%"). The other keys in the file are kept, the same key is overwritten."""
    if not re.fullmatch(r"[\w.:+-]+", key):
        raise ValueError(f"Result key {key!r} may only contain letters, digits and _ . : + -")
    results = {}
    if config.SINGLE_RESULTS.exists():
        for line in config.SINGLE_RESULTS.read_text().splitlines():
            if match := re.fullmatch(r"\\resultdef\{(.*?)\}\{(.*)\}", line):
                results[match[1]] = match[2]
    results[key] = str(value)
    config.SINGLE_RESULTS.write_text("".join(f"\\resultdef{{{key}}}{{{value}}}\n"
                                             for key, value in sorted(results.items())))
    print(f"Result {key}: {value}")


##### COLORS AND TEXT #####

def backend_color(name):
    return BACKEND_COLORS.get(name, NEUTRAL)


def ordered(names):
    """The backends in the order of BACKEND_ORDER, unknown ones last."""
    return sorted(names, key=lambda name: BACKEND_ORDER.index(name) if name in BACKEND_ORDER else len(BACKEND_ORDER))


def text_color(background):
    """Dark or white text, whichever is readable on the background color."""
    return ".15" if sns.utils.relative_luminance(background) > 0.408 else "w"


def text_width(text, fontsize):
    """Width of the text in inches with the default font."""
    return TextPath((0, 0), text, size=fontsize).get_extents().width / 72


def percent(ratio):
    """The ratio as change in %, with one decimal for small changes that aren't whole."""
    change = (ratio - 1) * 100
    if abs(change) < 0.05:
        return "0%"
    if abs(change) < 10 and abs(change - round(change)) >= 0.05:
        return f"{change:+.1f}%"
    return f"{change:+.0f}%"


##### AXES #####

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


def ratio_ticks(lo, hi):
    """Ticks between the ratios lo and hi: round changes in %, or WIDE_TICKS for a wide range."""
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


##### STATISTICS #####

def geomean_ci(values):
    """Geometric mean and its 95% confidence interval, bootstrapped over the values (benchmarks)."""
    logs = np.log(np.asarray(values, dtype=float))
    rng = np.random.default_rng(0)
    means = logs[rng.integers(0, len(logs), (BOOTSTRAP_SAMPLES, len(logs)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return math.exp(logs.mean()), math.exp(low), math.exp(high)
