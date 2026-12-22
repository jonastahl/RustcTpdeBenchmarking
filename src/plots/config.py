from pathlib import Path

import matplotlib

from src.config import ROOT

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from src.config import LLVM_PASS_BACKENDS  # noqa: E402

RESULTS_DIR = ROOT / "results"
SINGLE_RESULTS = RESULTS_DIR / "single_results.tex"

##### COLORS #####

SURFACE = "#ffffff"
TEXT = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#e4e3df"
NEUTRAL = "#8a8984"

# Color schema blue, gray, red -> faster, equal, slower
DIVERGING = LinearSegmentedColormap.from_list("diverging", ["#2a78d6", "#f0efec", "#e34948"])
# Use for just displaying fraction like backend share
SEQUENTIAL = LinearSegmentedColormap.from_list("sequential", ["#f0efec", "#8a8984", "#3a3936"])

# Order of the backends should always be the same
BACKEND_ORDER = ["LLVM", "Cranelift", "TPDE LLVM", "TPDE", "TPDE inline", "TPDE inline,promote",
                 "TPDE MIR2", "TPDE inline MIR2", "TPDE inline,promote MIR2",
                 "TPDE inline 10", "TPDE inline 20", "TPDE inline 50", "TPDE inline 100", "TPDE inline 500",
                 *LLVM_PASS_BACKENDS,
                 "LLVM O1", "LLVM O2", "LLVM O3",
                 "LLVM O1 noLTO", "LLVM O2 noLTO", "LLVM O3 noLTO"]

BACKEND_COLORS = {
    "LLVM": "#e34948",
    "LLVM O1": "#2a78d6",
    "LLVM O2": "#1baf7a",
    "LLVM O3": "#eb6834",
    "LLVM O1 noLTO": "#8fbdf2",
    "LLVM O2 noLTO": "#82d9ba",
    "LLVM O3 noLTO": "#f6ae8c",
    "TPDE": "#eda100",
    "TPDE inline": "#008300",
    "TPDE inline 10": "#53c44d",
    "TPDE inline 20": "#33a92f",
    "TPDE inline 50": "#008300", # equals normal inline
    "TPDE inline 100": "#006e00",
    "TPDE inline 500": "#024f02",
    "TPDE inline,promote": "#1e528a",
    "TPDE MIR2": "#f5c95c",
    "TPDE inline MIR2": "#7ccf73",
    "TPDE inline,promote MIR2": "#6f9fd6",
    "TPDE LLVM": "#6250d6",
    "Cranelift": "#e87ba4",
}
OTHER_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#6250d6", "#8a8984"]

##### RATIO AXES #####

# Ratio axes that span more than a factor of WIDE_RANGE get these ticks, evenly spread on the log scale
WIDE_RANGE = 2.5
WIDE_TICKS = [0.01, 0.02, 0.05, 0.1, 0.2, 1 / 3, 0.5, 2 / 3, 1, 1.5, 2, 3, 5, 10, 20]

##### HEATMAP #####

# Cell size in inches, fits a sign and three digits (or a share like 100%)
HEATMAP_CELL_WIDTH = 0.3
HEATMAP_CELL_HEIGHT = 0.2
HEATMAP_CBAR_WIDTH = 0.12
HEATMAP_FONTSIZE = 7
HEATMAP_CELL_FONTSIZE = 6
HEATMAP_LINE = 0.5
HEATMAP_RUN_LINE = 0.8
# Name of the first row of the heatmaps, the average of each column
AVERAGE_ROW = "Geomean"

##### STYLE #####

# Set to my thesis font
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
