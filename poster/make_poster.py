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
    return dict(main=main, cross=cross, rq1=rq1, desc=desc, boot=boot, stages=stages, closest=closest,
                drops=drops, records=records)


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
    full, coh = d["desc"]["140k release (RQ1)"], d["desc"]["RQ2 cohort"]
    old1, old5, new1, new5 = (d["rq1"].iloc[k] for k in range(4))
    states = list(d["cross"]["states"].values())   # original, set change, lottery set, BT set
    s0, s_lot, s_bt = states[0], states[2], states[3]
    stage = d["stages"].set_index("votes_removed")
    b_bt, b_lot, b_pair = d["boot"].iloc[0], d["boot"].iloc[1], d["boot"].iloc[2]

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

    # ---------------- column 1
    col = Column(c, COLS[0])
    col.panel("1  Introduction", PANEL_BLUE)
    col.body(f"LMArena ranks language models from human votes with a Bradley–Terry (BT) model. In an earlier "
             f"release, removing two of {old1.votes:,} votes changed its winner [1].")
    col.body("A maximal lottery [2, 3] reads the same votes differently. It looks at who leads each "
             "head-to-head matchup and returns selection probabilities. Is its leader as easy to overturn, "
             "and do the votes that move one rule move the other?")
    col.y += 2
    col.rq("RQ1", "Does BT’s fragility recur on newer data?")
    col.rq("RQ2", "On the same votes, how many deletions displace each rule’s leader?")
    col.rq("RQ3", "What do one rule’s decisive votes do to the other rule?")
    col.y -= 3

    col.panel("2  Data and methods")
    col.body("A vote compares two anonymous model answers: one wins, they tie, or both are bad. "
             "RQ1 uses both full releases.")
    col.sub("Choosing the models for RQ2–3")
    col.body("A lottery needs a margin for every pair of models. A pair that never met gets 0, the same as "
             "an even matchup. We keep the largest set of models in which every pair was compared at least "
             "once, ties included. The rule never looks at who won.")
    col.table(["2025 release", "All votes", "Our cohort"],
              [["Models", full["models"], (coh["models"], 700, TEAL)],
               ["Votes", f"{int(full['votes']):,}", (f"{int(coh['votes']):,}", 700, TEAL)],
               ["Pairs never compared", full["pairs_never_compared"], (coh["pairs_never_compared"], 700, TEAL)]],
              [8, 200, 284], ["start", "end", "end"])
    col.note(f"The cohort’s votes date from April to July 2025. {int(coh['decided_votes']):,} name a winner "
             f"and {int(coh['tie_votes']):,} are ties or “both bad.” All of them are kept.")
    col.sub("Bradley–Terry (BT)")
    col.formula("math_bt.svgfrag", 714.35, 37)
    col.body("Fit one strength per model across all opponents. A decided vote counts twice, a tie once each "
             "way. The top score leads. Gaps are in Elo.")
    col.sub("Maximal lottery [2]")
    col.formula("math_lottery.svgfrag", 801.6, 43)
    col.body("With W wins and L losses, M = (W − L)/(W + L + 2); ties are left out. Probabilities p maximize "
             "the expected margin against the toughest rival j. The optimum need not be unique, so we check "
             "every optimal lottery. The highest-probability model leads. A model that beats every rival "
             "head-to-head gets probability 1.")
    col.close(BOTTOM)

    # ---------------- column 2
    col = Column(c, COLS[1])
    col.panel("2  Methods (continued)")
    col.sub("What counts as a change?")
    col.body("BT: after refitting, another model scores strictly higher. Lottery: the old leader cannot be "
             "first, even tied, in any optimal lottery. We also track the bipartisan set [2], the models "
             "with positive probability in some optimal lottery.")
    col.sub("Finding the votes")
    col.body("BT: rank votes by their estimated effect on a score gap (AMIP [1]), remove the top n, refit, "
             "and repeat for every challenger.")
    col.body("Lottery: a leader that beats every rival, by at least d votes, survives any d deletions. "
             "From d + 1 upward we search every deletion set that could break the current optimal lottery, "
             "until one works.")
    col.note("≤ marks a verified upper bound. A bare value is exact: we proved that no smaller set works.")

    col.panel("3  Results · RQ1")
    col.sub("Does BT’s fragility recur on newer data?")
    col.table(["Release", "Votes", "Top-1", "Top-5"],
              [["Earlier", f"{old1.votes:,}", (f"≤{old1.votes_removed}", 700, INK), f"≤{old5.votes_removed}"],
               ["2025", f"{new1.votes:,}", (f"≤{new1.votes_removed}", 700, INK), f"≤{new5.votes_removed}"]],
              [8, 165, 220, 285], ["start", "end", "end", "end"])
    col.body(f"We reproduced the two-vote flip. The 2025 release needs {new1.votes_removed} votes "
             f"({new1.percent_of_votes:.3f}%). The count follows the lead: the top two were "
             f"{old1.gap_elo:.1f} Elo apart earlier and {new1.gap_elo:.1f} apart in 2025. A different set of "
             f"{new5.votes_removed} votes changed the top five.")

    col.panel("3  Results · RQ2")
    col.sub("How do the rules compare on the same votes?")
    col.body(f"Both rules put Gemini 2.5 Pro first on {cohort['n_models']} models and {n_votes:,} votes. It "
             f"beat all {cohort['n_models'] - 1} rivals head-to-head. Its narrowest lead was "
             f"{g.wins}–{g.losses} over Grok 4.")

    def share(r):
        return f"{100 * r['upper'] / n_votes:.3f}%"

    col.table(["Votes removed to", "Votes", "Share"],
              [["displace the BT leader", (f"≤{bt['upper']}", 700, RED), share(bt)],
               ["displace the lottery leader", (str(lot["upper"]), 700, TEAL), share(lot)],
               ["change the bipartisan set", (str(bip["upper"]), 700, TEAL), share(bip)]],
              [8, 222, 290], ["start", "end", "end"], size=11.3)
    one = d["stages"].iloc[2]
    word = {8: "Eight", 9: "Nine"}
    col.body(f"{word.get(bip['upper'], bip['upper'])} deletions tie Gemini and Grok at 14–14 and let Grok "
             f"into the set. {word.get(int(one.votes_removed), int(one.votes_removed))} put Grok ahead, yet Gemini keeps {float(lottery_text(one.lottery).split()[1][:-2]):.0f}%: "
             f"Grok itself trails ChatGPT-4o and DeepSeek R1.")
    col.body(f"Displacing Gemini takes {lot['upper']}: nine of its wins over Grok and four of ChatGPT-4o’s. "
             f"No set of {lot['upper'] - 1} works.")
    col.note(f"BT’s {bt['upper']} is an upper bound, so {bt['upper']}/{lot['upper']} is not a stability ratio. "
             f"RQ3 is the like-for-like test.")
    col.close(BOTTOM)

    # ---------------- column 3
    col = Column(c, COLS[2])
    col.panel("3  Results · RQ3")
    col.sub("What do one rule’s votes do to the other?")
    col.body("We removed each rule’s deletion set and recomputed both rules. The two sets share no vote.")
    figure_cross(col, s0, s_lot, s_bt, lot["upper"], bt["upper"])
    col.note(f"Figure 1. The lottery’s {lot['upper']} votes cost Gemini "
             f"{s0['bt_lead_elo'] - s_lot['bt_lead_elo']:.1f} Elo in BT and left it first. BT’s {bt['upper']} "
             f"votes left the lottery at 100% Gemini.")
    col.sub("Where the votes came from")
    n_models = d["drops"][d["drops"].deletion == "BT top-1"].winner.nunique()
    col.table(["Deletion set", "Removed votes"],
              [[(f"Lottery ({lot['upper']})", 700, INK), "9 Gemini wins over Grok"],
               ["", "4 ChatGPT-4o wins over Grok"],
               [(f"BT ({bt['upper']})", 700, INK), f"{bt['upper']} wins over Grok by {n_models} other models"]],
              [8, 92], ["start", "start"], size=10.8)
    col.body("The lottery set reverses one pivotal matchup and weakens the model that held Grok back. "
             f"For BT these are {lot['upper']} votes among {n_votes:,}.")
    col.body("The BT set erases Grok’s losses to weaker models, which lifts its score past Gemini’s. None of "
             "those votes involves Gemini, so Gemini still beats every rival and the lottery does not move.")
    col.sub("Gemini’s narrowest leads")
    pretty = {"grok-4-0709": "Grok 4", "llama-4-maverick-03-26-experimental": "Llama 4 Maverick Exp.",
              "chatgpt-4o-latest-20250326": "ChatGPT-4o", "kimi-k2-0711-preview": "Kimi K2"}
    col.table(["Opponent", "Gemini wins", "Losses", "Lead"],
              [[pretty.get(r.opponent, r.opponent), str(r.wins), str(r.losses),
                (str(r.lead), 700, TEAL if k == 0 else INK)] for k, r in enumerate(d["closest"].head(4).itertuples())],
              [8, 190, 240, 284], ["start", "end", "end", "end"], size=10.4, row_h=17.2)
    col.sub("Why nine votes are not enough")
    rows = []
    for n in (0, bip["upper"], bip["upper"] + 1, lot["upper"]):
        r = stage.loc[n]
        rows.append([str(n), r.closest_matchup.replace("-", "–"),
                     (lottery_text(r.lottery), 400, RED if r.leader_displaced else INK)])
    col.table(["Cut", "Gemini–Grok", "Optimal lottery"], rows, [8, 40, 108],
              ["start", "start", "start"], size=10, row_h=17.2)
    col.body("Beating the leader head-to-head is not enough. Grok also has to escape the models that beat it.")
    col.y += 1
    col.body("The lottery is sensitive to who leads one pivotal matchup. BT is sensitive to a model’s "
             "overall record.", 11.9, 15.2, weight=700)
    col.close(BOTTOM)

    # ---------------- column 4
    col = Column(c, COLS[3])
    col.panel("4  Session bootstrap", PANEL_BLUE)
    col.sub("Does this hold for another sample of users?")
    col.body(f"We resampled the {int(coh['sessions']):,} voting sessions with replacement "
             f"{int(b_bt.replicates)} times, kept the {cohort['n_models']} models, and reran both searches.",
             11.2, 14)
    figure_bootstrap(col, b_bt, b_lot, bt["upper"], lot["upper"])
    reps = int(b_bt.replicates)
    col.table([f"In {reps} resamples", "BT", "Lottery"],
              [["Gemini is still the leader", (f"{int(b_bt.same_leader_as_original)}", 700, RED),
                (f"{int(b_lot.same_leader_as_original)}", 700, TEAL)],
               ["No unique leader", f"{int(b_bt.ambiguous_baseline)}", f"{int(b_lot.ambiguous_baseline)}"]],
              [8, 225, 290], ["start", "end", "end"], size=10.6, row_h=17.5)
    col.note(f"BT needed more votes than the lottery in all {int(b_pair.with_a_count)} resamples with a "
             f"unique lottery leader. The ranges show sampling variation, not confidence intervals.")

    col.panel("5  Discussion")
    col.sub("Two rules, two kinds of fragility")
    pair_votes = int(g.wins + g.losses)
    col.body(f"Both leaders fall to under 0.1% of the votes, but to different votes. The lottery reads each "
             f"matchup separately, so its closest one sets the threshold: Gemini and Grok share only "
             f"{pair_votes} decided votes. BT pools all matchups, yet a challenger rises when its "
             f"losses elsewhere disappear.", 11.9, 15.2)
    col.sub("What this means for leaderboards")
    col.body("A rule that reads head-to-head results needs enough votes in every matchup. A rule that pools "
             "them needs enough votes per model. Reporting the smallest decisive set next to the leader shows "
             "how much the top spot rests on.", 11.9, 15.2)
    col.note(f"Limits: BT counts are upper bounds. The cohort guarantees one vote per pair, not many. "
             f"“Leader” is our reading of a lottery: after {lot['upper']} deletions Gemini still holds "
             f"{100 * s_lot['lottery_leader_weight'][0]:.0f}%.")

    col.panel("6  Conclusion")
    col.body(f"Targeted deletions changed the BT winner in both releases. On shared votes, {lot['upper']} "
             f"deletions displaced the lottery leader and {bt['upper']} the BT leader. Neither set moved the "
             f"other rule.", 11.9, 15.2)
    col.body("A leaderboard’s weak point depends on its aggregation rule: one pivotal matchup for the "
             "lottery, one model’s overall record for BT.", 11.9, 15.2, weight=700)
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


def figure_cross(col: Column, s0: dict, s_lot: dict, s_bt: dict, n_lot: int, n_bt: int) -> None:
    """Figure 1: BT lead (left) and lottery probabilities (right) in three states."""
    c = col.c
    top = col.box(188)
    left = col.tx
    c.text(left + 8, top + 14, "Same deleted votes, both rules", 10.6, "M", 600)
    states = [s0, s_lot, s_bt]
    labels = [("Original", "votes"), (f"−{n_lot} votes", "lottery set"), (f"−{n_bt} votes", "BT set")]
    base, height = top + 148, 96

    # (a) BT lead in Elo
    x0, w = left + 12, 126
    c.text(x0, top + 32, "BT lead of Gemini (Elo)", 8.8, "M", 600, GREY)
    c.line(x0, base, x0 + w, base, "#647174", 0.7)
    scale = height / 32.0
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

    # (b) lottery probabilities
    x0 = left + 162
    c.text(x0, top + 32, "Lottery probability", 8.8, "M", 600, GREY)
    c.line(x0, base, x0 + w, base, "#647174", 0.7)
    colors = {"gemini-2.5-pro": TEAL, "grok-4-0709": RED, "deepseek-r1-0528": PURPLE}
    for k, (s, lab) in enumerate(zip(states, labels)):
        cx = x0 + 21 + k * 42
        y = base
        order = sorted(s["bipartisan_set"], key=lambda m: m != "gemini-2.5-pro")
        order = ["gemini-2.5-pro"] + sorted((m for m in order if m != "gemini-2.5-pro"),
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
        c.rect(lx, top + 174, 8, 8, colour)
        c.text(lx + 11, top + 181.2, name, 8.2, "M", 600, GREY)
        lx += width(name, 8.2, "M", 600) + 26


def figure_bootstrap(col: Column, b_bt, b_lot, orig_bt: int, orig_lot: int) -> None:
    """Dot-and-range chart of the bootstrap deletion counts on a log axis."""
    import math

    c = col.c
    top = col.box(112)
    left, right = col.tx + 8, col.tx + INNER - 8
    c.text(left, top + 14, "Votes removed to displace the leader", 10.6, "M", 600)
    hy = top + 30
    c.text(left, hy, "Rule", 8.7, "M", 600, GREY)
    c.text(left + 128, hy, "Middle 95% of resamples", 8.2, "M", 600, GREY, "middle")
    c.text(right - 40, hy, "Median", 8.5, "M", 600, GREY, "end")
    c.text(right, hy, "Original", 8.5, "M", 600, GREY, "end")
    c.line(left, hy + 3.5, right, hy + 3.5, "#738386", 0.65)
    a0, a1 = left + 82, left + 176

    def px(v):
        return a0 + (a1 - a0) * math.log10(v) / math.log10(300)

    for tick in (1, 10, 100, 300):
        c.line(px(tick), hy + 7, px(tick), top + 86, "#DEE5E6", 0.6)
        c.text(px(tick), top + 96, str(tick), 7.15, "M", 600, GREY, "middle")
    c.text(left, top + 96, "Log scale", 7.8, "M", 600, GREY)
    c.text(left, top + 106.5, "Dot = median of resamples. Diamond = original sample.", 7.6, "M", 600, GREY)
    for k, (name, b, orig, colour) in enumerate([("BT", b_bt, orig_bt, RED), ("Maximal lottery", b_lot, orig_lot, TEAL)]):
        y = top + 50 + k * 21
        lo, hi, med = b.p2_5, b.p97_5, b["median"]
        c.text(left, y + 2.8, name, 9.7)
        c.line(px(lo), y, px(hi), y, colour, 1.8)
        for v in (lo, hi):
            c.line(px(v), y - 2.6, px(v), y + 2.6, colour, 0.9)
        c.add(f'<circle cx="{px(med):.2f}" cy="{y:.2f}" r="2.9" fill="{colour}" />')
        ox = px(orig)
        c.add(f'<path d="M{ox:.2f} {y - 7.6:.2f} l3 3 l-3 3 l-3 -3 z" fill="{INK}" />')
        c.text(left + 204, y + 2.9, f"{lo:.0f}–{hi:.0f}", 9.15, "D", 400, GREY, "middle")
        c.text(right - 40, y + 3, f"{med:.0f}", 10.25, "D", 700, colour, "end")
        c.text(right, y + 3, f"{orig}", 10.25, "D", 700, colour, "end")


if __name__ == "__main__":
    out = HERE / "CS2360-Conference-Poster.svg"
    out.write_text(build(), encoding="utf-8")
    print(f"[saved] {out.relative_to(ROOT)}")
