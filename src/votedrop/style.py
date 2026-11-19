"""Figure style, matching the STAT 236 project figures.

Serif STIX type, muted palette, no top/right spines, light single-axis grid,
bold "(a)  Heading" panel titles, one shared legend under the panels, and every
figure saved as both PDF and 300-dpi PNG. Call `use_style()` once per notebook.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
from matplotlib.lines import Line2D

REPO_ROOT = Path(__file__).resolve().parents[2]
FIG_DIR = REPO_ROOT / "results" / "figures"
TAB_DIR = REPO_ROOT / "results" / "tables"

INK, MUTED, NEUTRAL = "#253746", "#697582", "#BCC6CF"
GRID = "#E8ECF0"
ACCENT = "#CB735F"  # highlights and annotations

# One colour and marker per rule, used in every figure.
RULES = ["BT", "Maximal lottery", "Robust lottery"]
COLOR = dict(zip(RULES, ["#426B8A", "#278A80", "#8C79A8"]))
MARKER = dict(zip(RULES, ["o", "s", "D"]))

# Robust lottery at increasing rho: light to dark steps of the same purple.
RHO_COLOR = {0.0: "#C9BFD9", 0.4: "#8C79A8", 1.0: "#54436F"}

# Language groups (Khalaf et al.'s four languages).
LANG_COLOR = {"en": "#48789A", "pl": "#D49A58", "ru": "#498A79", "zh": "#BD6C78"}
LANG_NAME = {"en": "English", "pl": "Polish", "ru": "Russian", "zh": "Chinese"}

FULL_WIDTH = 6.875  # inches; the figure width used throughout


def use_style() -> None:
    mpl.rcParams.update({
        "font.family": "STIXGeneral", "font.size": 8.8, "mathtext.fontset": "stix",
        "axes.labelsize": 8.8, "axes.titlesize": 9.6,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#9DA8B2", "axes.linewidth": .6,
        "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": MUTED, "ytick.color": MUTED,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "axes.axisbelow": True, "pdf.fonttype": 42, "savefig.facecolor": "white",
        "figure.dpi": 130,
    })


def save_figure(fig, name: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG_DIR / f"{name}.{ext}", dpi=300, bbox_inches="tight", pad_inches=.06)


def save_table(frame, name: str, index: bool = False) -> None:
    TAB_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(TAB_DIR / f"{name}.csv", index=index, float_format="%.12g")


def panel_title(ax, letter: str, heading: str) -> None:
    ax.set_title(f"({letter})  {heading}", loc="left", fontweight="bold", pad=9)


def y_grid(ax) -> None:
    ax.grid(False)
    ax.grid(axis="y", color=GRID, lw=.55)


def x_grid(ax) -> None:
    ax.grid(False)
    ax.grid(axis="x", color=GRID, lw=.55)


def rule_legend(fig, rules=RULES, y: float = .005) -> None:
    handles = [Line2D([], [], marker=MARKER[r], color=COLOR[r], lw=1.3, ms=4, label=r) for r in rules]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, y), ncol=len(rules),
               frameon=False, columnspacing=2.6, handlelength=1.8)
