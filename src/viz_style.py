"""Shared chart style so notebooks and the dashboard read as one system."""
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# Categorical slots, assigned in fixed order and always to the same entity.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GREY, INK, INK_2 = "#b8b8b8", "#191919", "#666666"
SEGMENT_COLORS = {"Retail": BLUE, "SME": ORANGE, "Corporate": AQUA}
GOOD, BAD = "#008a17", "#ec4647"


def apply_style() -> None:
    mpl.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
        "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": GREY, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6", "grid.linewidth": 0.8,
        "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2,
    })


def rupiah_millions(ax, axis: str = "y") -> None:
    fmt = FuncFormatter(lambda v, _: f"Rp {v/1e6:,.0f}M")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def idr(v: float) -> str:
    return f"Rp {int(v / 1e5 + 0.5) / 10:,.1f}M"
