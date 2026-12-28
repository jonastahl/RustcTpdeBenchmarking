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
BACKEND_ORDER = ["LLVM", "Cranelift", "TPDE-LLVM", "Zunder", "Zunder inline", "Zunder inline,promote",
                 "Zunder MIR2", "Zunder inline MIR2", "Zunder inline,promote MIR2",
                 "Zunder inline 10", "Zunder inline 20", "Zunder inline 50", "Zunder inline 100", "Zunder inline 500",
                 *LLVM_PASS_BACKENDS,
                 "LLVM O1", "LLVM O2", "LLVM O3",
                 "LLVM O1 noLTO", "LLVM O2 noLTO", "LLVM O3 noLTO"
                 "LLVM O1 fast-codegen", "LLVM O2 fast-codegen", "LLVM O3 fast-codegen"]

BACKEND_COLORS = {
    "Zunder": "#CCBB44",
    "Zunder inline": "#228833",
    "Zunder inline,promote": "#4477AA",
    "LLVM": "#EE6677",
    "LLVM O1": "#AA3377",
    "Cranelift": "#66CCEE",
    "TPDE-LLVM": "#000000",
    "LLVM O2": "#6699CC",
    "LLVM O3": "#662506",
    "LLVM O1 noLTO": "#FFAABB",
    "LLVM O2 noLTO": "#EE8026",
    "LLVM O3 noLTO": "#444444",
    "LLVM O1 fast-codegen": "#66CCEE",
    "LLVM O2 fast-codegen": "#EE6677",
    "LLVM O3 fast-codegen": "#000000",
    "IR-O1": "#EE8026",
    "MIR2 IR-O1": "#CCBB44",
    "MIR2 IR-O1 DAG+Greedy": "#228833",
    "Zunder MIR2": "#775500",
    "Zunder inline MIR2": "#44AA99",
    "Zunder inline,promote MIR2": "#332288",
    "Zunder inline 10": "#ACD39E",
    "Zunder inline 20": "#5AAE61",
    "Zunder inline 50": "#228833",  # equals normal inline
    "Zunder inline 100": "#186024",
    "Zunder inline 500": "#0A3313",
}
OTHER_COLORS = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#AA3377"]

PHASE_COLORS = {
    "Optimization": "#EE6677",
    "Prepass": "#AA3377",
    "Analysis": "#CCBB44",
    "ISel": "#77AADD",
    "RegAlloc": "#004488",
    "Encoding": "#99DDFF",
    "CodeGen": "#4477AA",
    "LLVM fallback": "#444444",
    "Misc": "#BBBBBB",
}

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
