"""Figure style, matching the STAT 236 project figures.

Serif STIX type, muted palette, no top/right spines, light single-axis grid,
bold "(a)  Heading" panel titles. Every figure is saved as PDF and 300-dpi PNG.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "results" / "raw"
TAB_DIR = REPO_ROOT / "results" / "tables"
FIG_DIR = REPO_ROOT / "results" / "figures"

INK, MUTED, NEUTRAL = "#253746", "#697582", "#BCC6CF"
GRID = "#E8ECF0"
ACCENT = "#CB735F"  # highlights and annotations
COLOR = {"BT": "#426B8A", "Maximal lottery": "#278A80"}

FULL_WIDTH = 6.875  # inches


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


def save_json(obj, name: str) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"{name}.json").write_text(json.dumps(obj, indent=1, allow_nan=False))
    print(f"[saved] results/raw/{name}.json", flush=True)


def load_json(name: str):
    return json.loads((RAW_DIR / f"{name}.json").read_text())


def save_table(frame, name: str) -> None:
    TAB_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(TAB_DIR / f"{name}.csv", index=False, float_format="%.6g")
    print(f"[saved] results/tables/{name}.csv", flush=True)


def save_figure(fig, name: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG_DIR / f"{name}.{ext}", dpi=300, bbox_inches="tight", pad_inches=.06)
    print(f"[saved] results/figures/{name}.pdf/.png", flush=True)


def panel_title(ax, letter: str, heading: str) -> None:
    ax.set_title(f"({letter})  {heading}", loc="left", fontweight="bold", pad=9)


def y_grid(ax) -> None:
    ax.grid(False)
    ax.grid(axis="y", color=GRID, lw=.55)


def x_grid(ax) -> None:
    ax.grid(False)
    ax.grid(axis="x", color=GRID, lw=.55)
