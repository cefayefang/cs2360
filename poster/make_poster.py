"""Build poster/CS2360-Conference-Poster.svg (48 x 36 in).

    .venv/bin/python poster/make_poster.py

The layout, fonts and colours follow the team's earlier poster. Every number is read
from results/ (run ./run_all.sh and ./run_all.sh bootstrap first), so the poster cannot
drift from the results. The *.svgfrag files hold the embedded fonts, their licence, the
dataset QR code and the two typeset formulas.
"""

from __future__ import annotations

import base64
import io
import json
import re
import subprocess
from html import escape
from pathlib import Path

import pandas as pd
from PIL import ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TAB, RAW = ROOT / "results" / "tables", ROOT / "results" / "raw"

INK, GREY, TEAL, RED = "#22282A", "#3F494C", "#295663", "#A34330"
PANEL, PANEL_BLUE, HEAD = "#E3E3E3", "#B3CBD3", "#79939D"
PURPLE = "#8C79A8"
FAMILY = {"D": "Domine,Georgia,serif", "M": "Montserrat,Helvetica,Arial,sans-serif",
          "S": "Poster STIXGeneral,STIXGeneral,STIX Two Math,Cambria Math,Times New Roman,serif"}
COLS = [23.4, 376.8, 732.0, 1086.6]         # left edge of the four columns
WIDTH, PAD, TOP, BOTTOM, GAP = 330, 16, 194, 1055, 16
INNER = WIDTH - 2 * PAD                     # 298

# ---- fonts (for measuring text) ------------------------------------------
_fonts_css = (HERE / "fonts.svgfrag").read_text()
_FONT = {}
for fam, weight, data in re.findall(
        r"font-family:'([^']+)';font-weight:(\d+);font-style:\w+;src:url\(data:font/woff;base64,([A-Za-z0-9+/=]+)\)",
        _fonts_css):
    key = {"Domine": "D", "Montserrat": "M", "Poster STIXGeneral": "S"}.get(fam)
    if key:
        _FONT[(key, int(weight))] = ImageFont.truetype(io.BytesIO(base64.b64decode(data)), 200)


def width(text: str, size: float, font: str = "D", weight: int = 400) -> float:
    return _FONT[(font, weight)].getlength(text) * size / 200


# ---- drawing primitives ----------------------------------------------------
class Canvas:
    def __init__(self):
        self.out: list[str] = []

    def add(self, s: str) -> None:
        self.out.append(s)

    def rect(self, x, y, w, h, fill, rx=0):
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx}" fill="{fill}" />')

    def line(self, x1, y1, x2, y2, stroke="#647174", sw=0.7, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{stroke}" stroke-width="{sw}"{d} />')

    def text(self, x, y, s, size=11.45, font="D", weight=400, fill=INK, anchor="start"):
        """Text that may contain '≤', which only the STIX font has."""
        w = sum(width(part, size, "S" if part == "≤" else font, 400 if part == "≤" else weight)
                for part in re.split("(≤)", s) if part)
        x0 = x - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
        if "≤" not in s:
            self.add(f'<text x="{x0:.3f}" y="{y:.2f}" fill="{fill}" font-size="{size}" xml:space="preserve" '
                     f'font-family="{FAMILY[font]}" font-weight="{weight}">{escape(s)}</text>')
            return
        spans, cx = [], x0
        for part in re.split("(≤)", s):
            if not part:
                continue
            f, wt = ("S", 400) if part == "≤" else (font, weight)
            spans.append(f'<tspan x="{cx:.3f}" font-family="{FAMILY[f]}" font-weight="{wt}">{escape(part)}</tspan>')
            cx += width(part, size, f, wt) + (1.2 if part == "≤" else 0)
        self.add(f'<text y="{y:.2f}" fill="{fill}" font-size="{size}" xml:space="preserve">{"".join(spans)}</text>')


def wrap(text: str, size: float, max_width: float, font="D", weight=400) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and width(trial, size, font, weight) > max_width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


class Column:
    """Stacks panels in one column. `y` is always the baseline of the next line of text."""

    def __init__(self, canvas: Canvas, x: float):
        self.c, self.x, self.tx = canvas, x, x + PAD
        self.top = TOP
        self.y = 0.0
        self.panels: list[tuple[int, float, str]] = []      # (index in canvas.out, top, fill)

    def panel(self, title: str, fill: str = PANEL) -> None:
        if self.panels:
            self.close()
        self.panels.append((len(self.c.out), self.top, fill))
        self.c.add("")                                       # placeholder for the panel rectangle
        self.c.text(self.tx, self.top + 31, title, 18.1, "M", 800)
        self.y = self.top + 50

    def close(self, bottom: float | None = None) -> None:
        index, top, fill = self.panels[-1]
        content_end = self.y - 14.25 + 10
        if bottom is not None and content_end > bottom:
            print(f"WARNING: column at x={self.x} overflows by {content_end - bottom:.0f}")
        elif bottom is not None:
            print(f"column at x={self.x}: {bottom - content_end:.0f} spare")
        end = bottom if bottom is not None else self.y - 14.25 + 15
        self.c.out[index] = (f'<rect x="{self.x}" y="{top:.2f}" width="{WIDTH}" height="{end - top:.2f}" rx="5.2" '
                             f'fill="{fill}" />')
        self.top = end + GAP

    def body(self, text: str, size=11.45, lead=14.25, fill=INK, weight=400, x=None, w=None) -> None:
        x = self.tx if x is None else x
        for line in wrap(text, size, (INNER if w is None else w), "D", weight):
            self.c.text(x, self.y, line, size, "D", weight, fill)
            self.y += lead
        self.y += 4.75

    def note(self, text: str) -> None:
        self.y -= 1.5
        self.body(text, 10.65, 13.35, GREY)

    def sub(self, text: str) -> None:
        self.y -= 1.5
        self.c.text(self.tx, self.y, text, 13.1, "D", 700)
        self.y += 18

    def rq_head(self, label: str, text: str) -> None:
        """Bold sub-heading with the research-question label in front."""
        self.y -= 1.5
        self.c.text(self.tx, self.y - 0.4, label, 11.2, "M", 800, TEAL)
        self.c.text(self.tx + 33, self.y, text, 12.3, "D", 700)
        self.y += 18

    def rq(self, label: str, text: str) -> None:
        self.c.text(self.tx, self.y, label, 10.3, "M", 600, TEAL)
        for line in wrap(text, 11.4, INNER - 32):
            self.c.text(self.tx + 32, self.y, line, 11.4)
            self.y += 14
        self.y += 3

    def box(self, height: float) -> float:
        """White box for a table, formula or figure. Returns its top; moves y below it."""
        top = self.y - 12
        self.c.rect(self.tx, top, INNER, height, "#FFFFFF")
        self.y = top + height + 17
        return top

    def bullet(self, text: str, size=10.65, lead=13.35, fill=GREY) -> None:
        self.c.text(self.tx + 1, self.y, "•", size, "D", 400, fill)
        for line in wrap(text, size, INNER - 11):
            self.c.text(self.tx + 11, self.y, line, size, "D", 400, fill)
            self.y += lead
        self.y += 2.5

    def table(self, header: list[str], rows: list[list], xs: list[float], anchors: list[str],
              size=11.1, row_h=18.3, title: str | None = None) -> None:
        """Rows are lists of cells; a cell is text or (text, weight, fill). xs are offsets from the box edge."""
        extra = 16 if title else 0
        top = self.box(extra + 19.5 + row_h * len(rows) + 5)
        left, right = self.tx + 8, self.tx + INNER - 8
        if title:
            self.c.text(left, top + 14, title, 10.6, "M", 600)
        y = top + extra + 14.5
        for h, x, a in zip(header, xs, anchors):
            self.c.text(self.tx + x, y, h, 9.4, "M", 600, GREY, a)
        self.c.line(left, y + 4, right, y + 4, "#647174", 0.8)
        for k, row in enumerate(rows):
            y += row_h + (0.4 if k == 0 else 0)
            if k:
                self.c.line(left, y - row_h + 4.4, right, y - row_h + 4.4, "#D4DCDD", 0.55)
            for cell, x, a in zip(row, xs, anchors):
                s, wt, fill = cell if isinstance(cell, tuple) else (cell, 400, INK)
                self.c.text(self.tx + x, y, s, size, "D", wt, fill, a)

    def formula(self, fragment: str, old_top: float, height: float) -> None:
        top = self.box(height)
        self.c.add(f'<g transform="translate({self.x - COLS[0]:.2f},{top - old_top:.2f})">'
                   + (HERE / fragment).read_text() + "</g>")


# ---- data ------------------------------------------------------------------
def load() -> dict:
    main = json.loads((RAW / "main.json").read_text())
    cross = json.loads((RAW / "cross.json").read_text())
    rq1 = pd.read_csv(TAB / "rq1.csv")
    desc = pd.read_csv(TAB / "data_description.csv").set_index("statistic")
    boot = pd.read_csv(TAB / "bootstrap.csv")
    stages = pd.read_csv(TAB / "lottery_stages.csv")
    closest = pd.read_csv(TAB / "closest_matchups.csv")
    drops = pd.read_csv(TAB / "dropped_votes.csv")
    records = json.loads((RAW / "bootstrap.json").read_text())["replicates"]
    curve = pd.read_csv(TAB / "removal_curve.csv")
    coverage = json.loads((RAW / "coverage.json").read_text())
    return dict(main=main, cross=cross, rq1=rq1, desc=desc, boot=boot, stages=stages, closest=closest,
                drops=drops, records=records, curve=curve, coverage=coverage)


NAMES = {"gemini-2.5-pro": "Gemini", "grok-4-0709": "Grok", "deepseek-r1-0528": "DeepSeek",
         "chatgpt-4o-latest-20250326": "4o"}


def lottery_text(cell: str) -> str:
    """'gemini-2.5-pro 64.0%; grok-4-0709 28.5%' -> 'Gemini 64%, Grok 29%' (ranges keep both ends)."""
    parts = []
    for item in cell.split("; "):
        name, value = item.rsplit(" ", 1)
        value = "–".join(f"{float(v):.0f}" for v in value.rstrip("%").split("-")) + "%"
        parts.append(f"{NAMES.get(name, name)} {value}")
    return ", ".join(parts)


# ---- the poster -------------------------------------------------------------
def build() -> str:
    d = load()
    c = Canvas()
    res = d["main"]["results"]
    cohort = d["main"]["cohort"]
    n_votes = cohort["n_votes"]
    bt, lot, bip = res["BT top-1"], res["Lottery top-1"], res["Bipartisan set"]
    g = d["closest"].iloc[0]                       # the leader's closest matchup
    old, full, coh = (d["desc"][k] for k in ("55k release (RQ1)", "140k release (RQ1)", "RQ2 cohort"))
    states = list(d["cross"]["states"].values())   # original, set change, lottery set, BT set
    s0, s_lot, s_bt = states[0], states[2], states[3]
    b_bt, b_lot, b_pair = d["boot"].iloc[0], d["boot"].iloc[1], d["boot"].iloc[2]
    curve = d["curve"]
    one_matchup = int(curve[curve.leader_displaced].votes_removed.min())

    # masthead
    c.rect(0, 0, 1440, 1080, "#FFFFFF")
    c.rect(0, 0, 1440, 174, HEAD)
    c.text(720, 51, "How Sensitive Are Top LLM Rankings to Vote Removal?", 37.8, "M", 800, "#FFFFFF", "middle")
    c.text(720, 94, "Bradley–Terry versus Maximal Lotteries", 37.8, "M", 800, "#FFFFFF", "middle")
    c.text(720, 130, "Faye Fang and Evonne Chen", 23.1, "D", 400, "#FFFFFF", "middle")
    c.text(720, 156, "Harvard University", 19, "D", 400, "#FFFFFF", "middle")
    c.text(74, 79, "CS 2360r", 18.4, "M", 800, "#FFFFFF", "middle")
    c.text(74, 104, "Team 5", 14.4, "D", 400, "#FFFFFF", "middle")
    c.rect(1327, 32, 72, 72, "#FFFFFF")
    link = "https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k"
    c.add(f'<a xlink:href="{link}">' + (HERE / "qr.svgfrag").read_text() + "</a>")
    c.text(1363, 121, "Arena dataset", 10.9, "M", 600, "#FFFFFF", "middle")

    def pct(x):
        return f"{100 * float(x):.0f}%"

    def num(x):
        return f"{int(float(x)):,}"

    # ---------------- column 1: introduction, data
    col = Column(c, COLS[0])
    col.panel("1  Introduction", PANEL_BLUE)
    col.body(f"LMArena ranks language models from human votes with a Bradley–Terry (BT) model. BT has two "
             f"known weaknesses. Removing two of {int(float(old['votes'])):,} votes changed its winner [1]. And it "
             f"need not rank first a model that beats every rival head-to-head, nor can it express a cycle "
             f"(A beats B, B beats C, C beats A).")
    col.sub("A better rule in theory")
    col.body("The maximal lottery fixes the second weakness: a model that beats every rival gets "
             "probability 1, and a cycle shares the probability. It was proposed for ranking models [3] and "
             "applied to Arena votes [2]. Is it robust to vote removal? No one has checked.")
    col.y += 1
    col.rq("RQ1", "Does BT’s fragility recur on newer data?")
    col.rq("RQ2", "On the same votes, how many deletions displace each rule’s leader?")
    col.rq("RQ3", "What do one rule’s decisive votes do to the other rule?")
    col.y -= 3

    col.panel("2  Data")
    col.body("We use two public LMArena releases of human preference votes (QR code above). In a vote a user "
             "compares two anonymous model answers: one wins, they tie, or both are bad. We count the last "
             "two as ties.")
    col.table(["", "Earlier", "2025", "Our cohort"],
              [["Models", num(old["models"]), num(full["models"]), (num(coh["models"]), 700, TEAL)],
               ["Votes", num(old["votes"]), num(full["votes"]), (num(coh["votes"]), 700, TEAL)],
               ["Tie votes"] + [pct(float(x["tie_votes"]) / float(x["votes"])) for x in (old, full)]
               + [(pct(float(coh["tie_votes"]) / float(coh["votes"])), 700, TEAL)],
               ["Pairs never compared", num(old["pairs_never_compared"]), num(full["pairs_never_compared"]),
                (num(coh["pairs_never_compared"]), 700, TEAL)]],
              [8, 162, 218, 284], ["start", "end", "end", "end"], size=10.6, row_h=17.4)
    col.note("RQ1 uses both full releases. The 2025 votes date from April to July 2025.")
    col.sub("Choosing the cohort for RQ2–3")
    col.body("A lottery needs a margin for every pair of models. A pair that never met gets 0, the same as an "
             "even matchup. We keep the largest set of models in which every pair was compared at least once, "
             "ties included. The rule never looks at who won. All votes among those models are kept.")
    figure_coverage(col, d["coverage"])
    col.close(BOTTOM)

    # ---------------- column 2: methods, RQ1
    col = Column(c, COLS[1])
    col.panel("3  Methods")
    col.sub("Bradley–Terry (BT)")
    col.formula("math_bt.svgfrag", 714.35, 37)
    col.body("Fit one strength per model across all opponents. A decided vote counts twice, a tie once each "
             "way. The top score leads. Gaps are in Elo.")
    col.sub("Maximal lottery [2]")
    col.formula("math_lottery.svgfrag", 801.6, 43)
    col.body("With W wins and L losses, M = (W − L)/(W + L + 2); ties are left out. Probabilities p maximize "
             "the expected margin against the toughest rival j. A model that beats every rival gets "
             "probability 1. The optimum need not be unique, so we check every optimal lottery.")
    col.sub("What counts as a change?")
    col.body("BT: after refitting, another model scores strictly higher. Lottery: the highest-probability "
             "model leads, and it is displaced when it cannot be first, even tied, in any optimal lottery.")
    col.body("An earlier warning is the bipartisan set [2]: the models with positive probability in some "
             "optimal lottery. It grows when a rival first gets a chance of being picked.")
    col.sub("Finding the votes")
    col.body("BT: rank votes by their estimated effect on a score gap (AMIP [1]), remove the top n, refit, "
             "and repeat for every challenger.")
    col.body("Lottery: a leader that beats every rival by at least d votes survives any d deletions. From "
             "d + 1 upward we search every deletion set that could break the current optimal lottery.")
    col.note("≤ marks a verified upper bound. A bare value is exact: no smaller set works.")

    col.panel("4  Results")
    col.rq_head("RQ1", "Does BT’s fragility recur on newer data?")
    huang = ["2", "3", "–", "–"]             # reported by Huang et al. [1], Section 4.2
    rows = []
    for k, r in enumerate(d["rq1"].itertuples()):
        rows.append(["Earlier" if k == 0 else "2025" if k == 2 else "", r.target.replace("top-", "Top-"),
                     huang[k], (f"≤{r.votes_removed}", 700, INK), f"{r.percent_of_votes:.3f}%",
                     f"{r.gap_elo:.1f}"])
    col.table(["Release", "Change", "[1]", "Ours", "Share", "Elo gap"], rows, [8, 62, 128, 168, 226, 284],
              ["start", "start", "end", "end", "end", "end"], size=10.6, row_h=17.2)
    r1, r3 = d["rq1"].iloc[0], d["rq1"].iloc[2]
    col.body(f"We match Huang et al. [1] on the earlier release: two votes for the leader, three for the "
             f"top five. The 2025 release needs {r3.votes_removed} votes, still {r3.percent_of_votes:.3f}% of "
             f"the data. The count follows the Elo gap at the boundary: {r1.gap_elo:.1f} between the top two "
             f"earlier, {r3.gap_elo:.1f} in 2025.")
    col.close(BOTTOM)

    # ---------------- column 3: RQ2, RQ3
    col = Column(c, COLS[2])
    col.panel("4  Results (continued)")
    col.rq_head("RQ2", "How do the two rules compare?")
    col.body(f"Both rules put Gemini 2.5 Pro first. It beat all {cohort['n_models'] - 1} rivals head-to-head, "
             f"Grok 4 most narrowly ({g.wins}–{g.losses}).")

    def share(r):
        return f"{100 * r['upper'] / n_votes:.3f}%"

    col.table(["Votes removed to", "Votes", "Share"],
              [["displace the BT leader", (f"≤{bt['upper']}", 700, RED), share(bt)],
               ["displace the lottery leader", (str(lot["upper"]), 700, TEAL), share(lot)],
               ["change the bipartisan set", (str(bip["upper"]), 700, TEAL), share(bip)]],
              [8, 222, 284], ["start", "end", "end"], size=10.8, row_h=17.4)
    figure_curve(col, curve, bip["upper"], one_matchup)
    nine = curve.iloc[bip["upper"] + 1]
    col.note(f"Figure 1. At {bip['upper']} the matchup ties and Grok enters the bipartisan set. At "
             f"{bip['upper'] + 1} Grok leads it, yet Gemini keeps {100 * nine.lottery_weight_min:.0f}% because "
             f"Grok trails ChatGPT-4o and DeepSeek R1. Gemini falls at {one_matchup}.")
    col.body(f"Also removing four ChatGPT-4o wins over Grok displaces Gemini with {lot['upper']} votes. No set "
             f"of {lot['upper'] - 1} works.")

    col.y += 5
    col.rq_head("RQ3", "What do one rule’s votes do to the other?")
    figure_cross(col, s0, s_lot, s_bt, lot["upper"], bt["upper"])
    n_models = d["drops"][d["drops"].deletion == "BT top-1"].winner.nunique()
    col.note(f"Figure 2. Each rule’s deletion set, applied to both rules. The two sets share no vote.")
    col.body(f"The lottery set reverses one pivotal matchup. For BT it is {lot['upper']} votes among "
             f"{n_votes:,}: Gemini loses {s0['bt_lead_elo'] - s_lot['bt_lead_elo']:.1f} Elo and stays first.")
    col.body(f"The BT set is {bt['upper']} wins over Grok by {n_models} other models. Grok’s score passes "
             f"Gemini’s, but no Gemini vote is touched, so the lottery does not move.")
    col.body("Neither deletion set moves the other rule.", 11.9, 15.2, weight=700)
    col.close(BOTTOM)

    # ---------------- column 4: bootstrap, discussion, conclusion
    col = Column(c, COLS[3])
    col.panel("5  Session bootstrap", PANEL_BLUE)
    col.sub("Does this hold for another sample of users?")
    reps = int(b_bt.replicates)
    col.body(f"We resampled the {int(float(coh['sessions'])):,} voting sessions {reps} times with replacement "
             f"and reran both searches on the same {cohort['n_models']} models.", 11.2, 14)
    figure_swarm(col, d["records"], b_bt, b_lot, bt["upper"], lot["upper"])
    col.note(f"Figure 3. BT needed more votes than the lottery in all {int(b_pair.with_a_count)} resamples "
             f"with a unique lottery leader.")

    col.panel("6  Discussion")
    col.sub("Better in theory, still fragile")
    pair_votes = int(g.wins + g.losses)
    col.body(f"On the same votes the lottery leader fell to {lot['upper']} deletions, fewer than the "
             f"{bt['upper']} we found for BT, and fewer in every resample.", 11.4, 14.4)
    col.sub("Its strength is its weak point")
    col.body(f"The lottery reads each head-to-head matchup directly. That is why Gemini, which beats every "
             f"rival, gets probability 1. It is also why the closest matchup sets the threshold: Gemini and "
             f"Grok share only {pair_votes} decided votes. BT pools all matchups, so those votes barely "
             f"register; it falls when a rival’s other losses are removed.", 11.4, 14.4)
    col.sub("Limitations")
    col.bullet("BT counts are upper bounds; we have no lower bound.")
    col.bullet("One cohort. A pair needs only one vote to count.")
    col.bullet(f"“Leader” is our reading: Gemini still holds {100 * s_lot['lottery_leader_weight'][0]:.0f}%.")
    col.y += 2

    col.panel("7  Conclusion")
    col.body(f"Respecting Condorcet winners and cycles does not make a ranking rule robust to vote removal. "
             f"{lot['upper']} deletions displaced the maximal-lottery leader and {bt['upper']} the BT leader, "
             f"each under 0.1% of the votes.", 11.4, 14.4)
    col.body("Robustness to vote removal should be a criterion when choosing how to rank models.",
             11.9, 15.2, weight=700)
    col.note("Future work: robustness to added and flipped votes.")
    col.close(BOTTOM)

    # references
    y = 1068.4
    c.text(23.4, y, "References", 9.1, "M", 800)
    refs = [("https://proceedings.iclr.cc/paper_files/paper/2026/hash/92d777fb721936613b6444b07c4ffc18-Abstract-Conference.html",
             "[1] Huang et al. Dropping Just a Handful of Preferences Can Change Top Large Language Model Rankings. ICLR 2026."),
            ("https://proceedings.mlr.press/v306/khalaf26a.html",
             "[2] Khalaf et al. Robust AI Evaluation through Maximal Lotteries. ICML 2026."),
            ("https://arxiv.org/abs/2312.03121",
             "[3] Lanctot et al. Evaluating Agents using Social Choice Theory. arXiv:2312.03121.")]
    x = 90
    for url, label in refs:
        c.add(f'<a xlink:href="{url}">')
        c.text(x, y, label, 8.3)
        c.add("</a>")
        x += width(label, 8.3) + 16
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    c.text(1416.6, y, f"Code and results · cefayefang/cs2360 · {commit}", 8.3, "M", 600, TEAL, "end")

    title = "How Sensitive Are Top LLM Rankings to Vote Removal? Bradley–Terry versus Maximal Lotteries"
    head = ('<?xml version=\'1.0\' encoding=\'utf-8\'?>\n<svg xmlns="http://www.w3.org/2000/svg" '
            'xmlns:xlink="http://www.w3.org/1999/xlink" width="48in" height="36in" viewBox="0 0 1440 1080" '
            f'version="1.1" role="img"><title>{escape(title)}</title>'
            "<desc>Read each column from top to bottom, then move right. Faye Fang and Evonne Chen, "
            "Harvard University.</desc>")
    return (head + (HERE / "font_license.svgfrag").read_text() + _fonts_css + "\n".join(c.out) + "</svg>\n")


def figure_coverage(col: Column, cov: dict) -> None:
    """Which pairs of models were ever compared: one small square per pair."""
    c = col.c
    n, k = len(cov["models"]), cov["n_cohort"]
    cell = 2.9
    size = n * cell
    top = col.box(size + 22)
    x0, y0 = col.tx + 10, top + 11
    for i, row in enumerate(cov["compared"]):
        for j, v in enumerate(row):
            if i == j:
                continue
            inside = i < k and j < k
            fill = (TEAL if inside else "#9DB3BA") if v == "1" else "#F3D9D3"
            c.rect(x0 + j * cell, y0 + i * cell, cell - 0.35, cell - 0.35, fill)
    edge = k * cell - 0.2
    c.line(x0, y0 + edge, x0 + size, y0 + edge, INK, 0.6)
    c.line(x0 + edge, y0, x0 + edge, y0 + size, INK, 0.6)
    tx = x0 + size + 12
    c.text(tx, top + 22, "Was each pair of", 9.4, "M", 600)
    c.text(tx, top + 33.5, "models compared?", 9.4, "M", 600)
    y = top + 52
    for fill, lines in [(TEAL, ["Yes, both models", "in the cohort"]), ("#9DB3BA", ["Yes, but a model", "is left out"]),
                        ("#F3D9D3", ["Never compared"])]:
        c.rect(tx, y - 7, 8, 8, fill)
        for line in lines:
            c.text(tx + 12, y, line, 8.6, "M", 600, GREY)
            y += 10.5
        y += 5
    y += 4
    for line in [f"{n} models, most votes", "first. Lines mark the", f"{k} cohort models."]:
        c.text(tx, y, line, 8.6, "M", 600, GREY)
        y += 10.5


def figure_curve(col: Column, curve: pd.DataFrame, tie_at: int, displaced_at: int) -> None:
    """Figure 1: both rules as Gemini's wins over Grok are removed one at a time."""
    c = col.c
    top = col.box(186)
    left = col.tx + 8
    c.text(left, top + 14, "Removing Gemini’s wins over Grok, one at a time", 10.2, "M", 600)
    x0, x1, y0, y1 = left + 30, col.tx + INNER - 14, top + 154, top + 32
    n_max = int(curve.votes_removed.max())

    def px(n):
        return x0 + (x1 - x0) * n / n_max

    def py(v):                       # v in [0, 1]
        return y0 - (y0 - y1) * v

    for v in (0, .5, 1):
        c.line(x0, py(v), x1, py(v), "#DEE5E6", 0.6)
        c.text(x0 - 5, py(v) + 3, f"{100 * v:.0f}%", 8.2, "M", 600, GREY, "end")
    for n in range(0, n_max + 1, 2):
        c.text(px(n), y0 + 11, str(n), 8.2, "M", 600, GREY, "middle")
    c.text((x0 + x1) / 2, y0 + 23, "Gemini wins over Grok removed", 8.8, "M", 600, INK, "middle")
    base = curve.bt_lead_elo.iloc[0]
    # BT: share of the original Elo lead that remains
    pts = " ".join(f"{px(r.votes_removed):.2f},{py(r.bt_lead_elo / base):.2f}" for r in curve.itertuples())
    c.add(f'<polyline points="{pts}" fill="none" stroke="{RED}" stroke-width="1.6" />')
    # lottery: Gemini's probability (a vertical range where the optimum is not unique)
    pts = " ".join(f"{px(r.votes_removed):.2f},{py(r.lottery_weight_max if r.votes_removed <= tie_at else r.lottery_weight_min):.2f}"
                   for r in curve.itertuples())
    c.add(f'<polyline points="{pts}" fill="none" stroke="{TEAL}" stroke-width="1.6" />')
    tie = curve.iloc[tie_at]
    c.line(px(tie_at), py(tie.lottery_weight_max), px(tie_at), py(tie.lottery_weight_min), TEAL, 1.6)
    for r in curve.itertuples():
        v = r.lottery_weight_max if r.votes_removed <= tie_at else r.lottery_weight_min
        hollow = r.leader_displaced
        c.add(f'<circle cx="{px(r.votes_removed):.2f}" cy="{py(v):.2f}" r="2.1" fill="{"#FFFFFF" if hollow else TEAL}" '
              f'stroke="{TEAL}" stroke-width="0.9" />')
    last = curve.iloc[-1]
    c.text(x1, py(last.bt_lead_elo / base) + 11, f"BT lead (share of {base:.1f} Elo)", 8.4, "M", 600, RED, "end")
    c.text(px(.4), py(.86), "Gemini’s lottery", 8.4, "M", 600, TEAL)
    c.text(px(.4), py(.86) + 10, "probability", 8.4, "M", 600, TEAL)
    c.text(px(tie_at) - 4, py(.60), f"tie at {tie_at}", 8.2, "M", 600, INK, "end")
    c.line(px(displaced_at), py(curve.iloc[displaced_at].lottery_weight_min) + 4, px(displaced_at), py(.16), INK, 0.5)
    c.text(px(displaced_at), py(.07), "no longer first", 8.2, "M", 600, INK, "end")


def figure_cross(col: Column, s0: dict, s_lot: dict, s_bt: dict, n_lot: int, n_bt: int) -> None:
    """Figure 2: BT lead (left) and lottery probabilities (right) in three states."""
    c = col.c
    top = col.box(200)
    left = col.tx
    c.text(left + 8, top + 14, "Same deleted votes, both rules", 10.2, "M", 600)
    states = [s0, s_lot, s_bt]
    labels = [("Original", "votes"), (f"−{n_lot} votes", "lottery set"), (f"−{n_bt} votes", "BT set")]
    base, height = top + 160, 108

    x0, w = left + 12, 126
    c.text(x0, top + 31, "BT lead of Gemini (Elo)", 8.8, "M", 600, GREY)
    c.line(x0, base, x0 + w, base, "#647174", 0.7)
    scale = height / 33.0
    for k, (s, lab) in enumerate(zip(states, labels)):
        cx = x0 + 21 + k * 42
        v = s["bt_lead_elo"]
        if v > 0:
            c.rect(cx - 13, base - v * scale, 26, v * scale, TEAL)
        else:
            c.rect(cx - 13, base, 26, max(-v * scale, 1.6), RED)
        c.text(cx, base - max(v, 0) * scale - 4, f"{v:+.1f}".replace("-", "−"), 9.1, "M", 600,
               INK if v > 0 else RED, "middle")
        c.text(cx, base + 12, lab[0], 7.9, "M", 600, GREY, "middle")
        c.text(cx, base + 21.5, lab[1], 7.9, "M", 600, GREY, "middle")
    c.text(x0 + 21 + 84, base - 16, "Grok first", 8.2, "M", 600, RED, "middle")

    x0 = left + 162
    c.text(x0, top + 31, "Lottery probability", 8.8, "M", 600, GREY)
    c.line(x0, base, x0 + w, base, "#647174", 0.7)
    colors = {"gemini-2.5-pro": TEAL, "grok-4-0709": RED, "deepseek-r1-0528": PURPLE}
    for k, (s, lab) in enumerate(zip(states, labels)):
        cx = x0 + 21 + k * 42
        y = base
        order = ["gemini-2.5-pro"] + sorted((m for m in s["bipartisan_set"] if m != "gemini-2.5-pro"),
                                             key=lambda m: -s["bipartisan_set"][m][0])
        for m in order:
            p = s["bipartisan_set"][m][0]
            h = p * height
            y -= h
            c.rect(cx - 13, y, 26, h - 0.6, colors.get(m, GREY))
            if p > .2:
                c.text(cx, y + h / 2 + 3.2, f"{100 * p:.0f}%", 8.6, "M", 600, "#FFFFFF", "middle")
        c.text(cx, base + 12, lab[0], 7.9, "M", 600, GREY, "middle")
        c.text(cx, base + 21.5, lab[1], 7.9, "M", 600, GREY, "middle")
    c.text(x0 + 21 + 42, base - height - 4, "Grok first", 8.2, "M", 600, RED, "middle")
    lx = left + 62
    for name, colour in [("Gemini 2.5 Pro", TEAL), ("Grok 4", RED), ("DeepSeek R1", PURPLE)]:
        c.rect(lx, top + 186, 8, 8, colour)
        c.text(lx + 11, top + 193.2, name, 8.2, "M", 600, GREY)
        lx += width(name, 8.2, "M", 600) + 26


def figure_swarm(col: Column, records: list[dict], b_bt, b_lot, orig_bt: int, orig_lot: int) -> None:
    """Figure 3: histogram of the bootstrap deletion counts for each rule, on a shared log axis.

    Bar height is the number of resamples in that bin, so both directions of the plot carry meaning.
    """
    import math

    c = col.c
    top = col.box(188)
    left, right = col.tx + 8, col.tx + INNER - 8
    c.text(left, top + 14, "How many votes displace the leader, in 200 resamples", 10.2, "M", 600)
    a0, a1 = left + 92, right - 4
    v_max = 200
    edges = [10 ** (k / 8) for k in range(int(8 * math.log10(v_max)) + 2)]    # 8 bins per factor of ten

    def px(v):
        return a0 + (a1 - a0) * math.log10(v) / math.log10(v_max)

    series = [("bt", "BT", b_bt, orig_bt, RED), ("lottery", "Maximal lottery", b_lot, orig_lot, TEAL)]
    counts = {}
    for key, *_ in series:
        values = [r[key]["upper"] for r in records if r[key]["upper"] is not None]
        counts[key] = [sum(lo <= v < hi for v in values) for lo, hi in zip(edges, edges[1:])]
    tallest = max(max(v) for v in counts.values())
    row_h = 50
    for k, (key, name, b, orig, colour) in enumerate(series):
        base = top + 80 + k * 68
        c.line(a0 - 3, base, a1, base, "#647174", 0.7)
        for (lo, hi), n in zip(zip(edges, edges[1:]), counts[key]):
            if n and lo < v_max:
                x_lo, x_hi = px(max(lo, 1) * .985 if lo <= 1 else lo), px(min(hi, v_max))
                h = row_h * n / tallest
                c.rect(x_lo + 0.4, base - h, x_hi - x_lo - 0.8, h, colour)
        c.text(left, base - 38, name, 9.7)
        c.text(left, base - 26, f"median {b['median']:.0f}", 8.2, "M", 600, colour)
        c.text(left, base - 16, f"95%: {b.p2_5:.0f}–{b.p97_5:.0f}", 8.2, "M", 600, GREY)
        c.text(left, base - 6, f"original {orig}", 8.2, "M", 600, INK)
        ox = px(orig)
        c.line(ox, base, ox, base - row_h - 3, INK, 0.9, dash="2.2 1.8")
        c.add(f'<path d="M{ox:.2f} {base - row_h - 9:.2f} l3 3 l-3 3 l-3 -3 z" fill="{INK}" />')
        # height scale: one tick at the tallest bar of the figure
        c.line(a0 - 3, base, a0 - 3, base - row_h, "#647174", 0.7)
        c.text(a0 - 6, base - row_h + 3, str(tallest), 7.6, "M", 600, GREY, "end")
        c.text(a0 - 6, base + 2.5, "0", 7.6, "M", 600, GREY, "end")
    axis = top + 80 + 68
    for tick in (1, 2, 5, 10, 20, 50, 100, 200):
        c.line(px(tick), axis, px(tick), axis + 3, "#647174", 0.7)
        c.text(px(tick), axis + 12, str(tick), 7.6, "M", 600, GREY, "middle")
    c.text((a0 + a1) / 2, axis + 24, "Votes removed (log scale)", 8.8, "M", 600, INK, "middle")
    c.text(left, top + 182, "Bar height = number of resamples. Dashed line and diamond = original sample.", 7.4,
           "M", 600, GREY)


if __name__ == "__main__":
    out = HERE / "CS2360-Conference-Poster.svg"
    out.write_text(build(), encoding="utf-8")
    print(f"[saved] {out.relative_to(ROOT)}")
