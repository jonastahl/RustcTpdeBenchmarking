from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from src.config import LLVM_PASS_BACKENDS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = ROOT / "results"
# Single values for the thesis, see helpers.save_result
SINGLE_RESULTS = ROOT / "single_results.tex"

##### COLORS #####

SURFACE = "#ffffff"
TEXT = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#e4e3df"
NEUTRAL = "#8a8984"

# Changes: blue is faster, red slower than the baseline
DIVERGING = LinearSegmentedColormap.from_list("diverging", ["#2a78d6", "#f0efec", "#e34948"])
# Absolute times and shares
SEQUENTIAL = LinearSegmentedColormap.from_list("sequential", ["#f0efec", "#2a78d6", "#0d2f5c"])

# The order of the backends in legends and heatmap columns, unknown ones come last
BACKEND_ORDER = ["LLVM", "LLVM O1", "LLVM O2", "LLVM O3", "Cranelift", "TPDE", "TPDE inline", "TPDE inline,promote",
                 "TPDE MIR2", "TPDE inline MIR2", "TPDE inline,promote MIR2",
                 "TPDE inline 10", "TPDE inline 20", "TPDE inline 50", "TPDE inline 100", "TPDE inline 500",
                 "TPDE LLVM", *LLVM_PASS_BACKENDS]
BACKEND_COLORS = {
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

##### STATISTICS #####

# Resamples of the bootstrapped confidence intervals
BOOTSTRAP_SAMPLES = 10000

# Ratio axes that span more than a factor of WIDE_RANGE get these ticks, evenly spread on the log scale
WIDE_RANGE = 2.5
WIDE_TICKS = [0.01, 0.02, 0.05, 0.1, 0.2, 1 / 3, 0.5, 2 / 3, 1, 1.5, 2, 3, 5, 10, 20]

##### HEATMAP #####

# Geometry in inches: the cells fit a sign and three digits (or a share like 100%)
HEATMAP_CELL_PADDING = 0.08
HEATMAP_ROW_HEIGHT = 0.2
HEATMAP_EXTRA_GAP = 0.08
HEATMAP_CBAR_GAP = 0.12
HEATMAP_CBAR_WIDTH = 0.12
HEATMAP_FONTSIZE = 7
HEATMAP_CELL_FONTSIZE = 6
# Width of the white lines between cells, and between the average row / runs
HEATMAP_LINE = 0.5
HEATMAP_SEPARATOR = 4
# Name of the first row of the heatmaps, the average of each column
AVERAGE_ROW = "Average"

##### STYLE #####

# Palatino like the thesis, if installed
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
