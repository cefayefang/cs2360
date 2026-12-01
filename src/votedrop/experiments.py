"""Run the study and write results/raw (JSON), results/tables (CSV) and results/figures.

    python -m votedrop.experiments            # cohort, rq1, main
    python -m votedrop.experiments main       # one stage

cohort : pick the RQ2 models from the votes (data.coverage_cohort) and describe the data.
rq1    : BT top-1 and top-5 on the complete 55k and 140k releases.
main   : RQ2 (BT vs maximal lottery on the cohort) and RQ3 (same deletions, both rules).
The session bootstrap is separate: python -m votedrop.bootstrap
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import rules, search
from .data import VoteTable, cohort_votes, coverage_cohort, download_votes, download_votes_55k, load_votes
from .style import (ACCENT, COLOR, FULL_WIDTH, INK, MUTED, NEUTRAL, load_json, panel_title, save_figure,
                    save_json, save_table, use_style, y_grid)


def cohort_table() -> tuple[VoteTable, dict]:
    df = load_votes(download_votes())
    cohort = coverage_cohort(df)
    return VoteTable.from_votes(df, cohort["models"]), cohort


def n_drops(result: dict) -> int:
    return sum(d["n"] for d in result["drops"])


# --------------------------------------------------------------------------
def describe(name: str, df: pd.DataFrame, models: list[str] | None = None) -> dict:
    """Descriptive statistics of one sample: size, vote outcomes, and how well pairs are covered."""
    t = VoteTable.from_votes(df, models)
    if models is not None:
        df = cohort_votes(df, models)
    pairs = np.triu_indices(t.n_models, 1)
    decided = (t.wins + t.wins.T)[pairs]
    compared = decided + t.ties[pairs]
    per_model = (t.wins + t.wins.T + t.ties).sum(1)
    share = df["winner"].value_counts(normalize=True)
    out = dict(sample=name, models=t.n_models, votes=t.n_votes, decided_votes=t.n_decided, tie_votes=t.n_ties,
               share_model_a=share.get("model_a", 0.0), share_model_b=share.get("model_b", 0.0),
               share_tie=share.get("tie", 0.0), share_both_bad=share.get("both_bad", 0.0),
               pairs=len(decided), pairs_never_compared=int((compared == 0).sum()),
               pairs_only_ties=int(((compared > 0) & (decided == 0)).sum()),
               pairs_equal_wins=int(((decided > 0) & (t.wins[pairs] == t.wins.T[pairs])).sum()),
               pairs_under_10_decided=int((decided < 10).sum()),
               votes_per_pair_min=int(compared.min()), votes_per_pair_median=float(np.median(compared)),
               votes_per_pair_max=int(compared.max()), decided_per_pair_median=float(np.median(decided)),
               votes_per_model_min=int(per_model.min()), votes_per_model_median=float(np.median(per_model)),
               votes_per_model_max=int(per_model.max()))
    if "evaluation_session_id" in df:       # the 55k release has no session or time columns
        when = pd.to_datetime(df["timestamp"])
        out.update(sessions=int(df["evaluation_session_id"].nunique()), first_vote=str(when.min().date()),
                   last_vote=str(when.max().date()))
    return out


def run_cohort() -> None:
    """Select the RQ2 cohort and describe the three samples (the data section of the report)."""
    df = load_votes(download_votes())
    table, cohort = cohort_table()
    save_json(cohort, "cohort")
    rows = [describe("55k release (RQ1)", load_votes(download_votes_55k())),
            describe("140k release (RQ1)", df),
            describe("RQ2 cohort", df, cohort["models"])]
    def show(v):
        if isinstance(v, float):
            return "" if np.isnan(v) else (f"{v:.3f}" if v < 1 else f"{v:g}")
        return v

    frame = pd.DataFrame(rows).set_index("sample").T.map(show)
    save_table(frame.rename_axis("statistic").reset_index(), "data_description")
    full = VoteTable.from_votes(df)
    excluded = sorted(set(full.models) - set(cohort["models"]))
    per_model = dict(zip(full.models, (full.wins + full.wins.T + full.ties).sum(1)))
    never = (full.wins + full.wins.T + full.ties) == 0
    np.fill_diagonal(never, False)
    save_table(pd.DataFrame([dict(model=m, votes=int(per_model[m]),
                                  models_never_compared_with=int(never[full.models.index(m)].sum()))
                             for m in excluded]), "excluded_models")
    # Which pairs of models were ever compared (cohort models first, then the excluded ones).
    order = sorted(cohort["models"], key=lambda m: -per_model[m]) + sorted(excluded, key=lambda m: -per_model[m])
    idx = [full.models.index(m) for m in order]
    compared = (full.wins + full.wins.T + full.ties)[np.ix_(idx, idx)] > 0
    save_json(dict(models=order, n_cohort=len(cohort["models"]),
                   compared=["".join("1" if v else "0" for v in row) for row in compared]), "coverage")
    plot_data(table)


def plot_data(table: VoteTable) -> None:
    """Data figure: how many decided votes each pair of cohort models has."""
    import matplotlib.pyplot as plt

    use_style()
    pairs = np.triu_indices(table.n_models, 1)
    decided = (table.wins + table.wins.T)[pairs]
    fig, ax = plt.subplots(figsize=(3.6, 2.6), layout="constrained")
    ax.hist(decided, bins=np.arange(0, decided.max() + 10, 10), color=COLOR["Maximal lottery"], alpha=.85)
    ax.axvline(np.median(decided), color=MUTED, lw=.9, ls="--")
    ax.annotate(f"median {np.median(decided):.0f}", (np.median(decided), ax.get_ylim()[1] * .93),
                xytext=(4, 0), textcoords="offset points", color=MUTED)
    ax.set_xlabel("Decided votes between a pair of models")
    ax.set_ylabel("Number of pairs")
    y_grid(ax)
    save_figure(fig, "data")
    plt.close(fig)


# --------------------------------------------------------------------------
def run_rq1() -> None:
    """RQ1: how many deletions change the BT top-1 and top-5 on the complete releases?"""
    rows = []
    for release, path in [("55k (Huang et al.)", download_votes_55k()), ("140k (2025)", download_votes())]:
        t = VoteTable.from_votes(load_votes(path))
        elo = np.sort(rules.to_elo(rules.bt_scores(t)))[::-1]
        for k in (1, 5):
            r = search.bt_change(t, k)
            print(f"RQ1 {release} top-{k}: {r['upper']}", flush=True)
            # gap_elo: score gap between place k and place k + 1 before any deletion
            rows.append(dict(release=release, models=t.n_models, votes=t.n_votes, target=f"top-{k}",
                             gap_elo=float(elo[k - 1] - elo[k]), **r))
    save_json(rows, "rq1")
    save_table(pd.DataFrame([dict(release=r["release"], models=r["models"], votes=r["votes"], target=r["target"],
                                  votes_removed=r["upper"], percent_of_votes=100 * r["upper"] / r["votes"],
                                  gap_elo=r["gap_elo"], before=", ".join(r["before"]), after=", ".join(r["after"]))
                             for r in rows]), "rq1")


# --------------------------------------------------------------------------
def snapshot(table: VoteTable, bt_leader: int, lottery_leader: int) -> dict:
    """Both rules on one vote table, described relative to the original leaders."""
    theta = rules.bt_scores(table)
    elo = rules.to_elo(theta)
    order = np.argsort(-elo)
    M = rules.margin_matrix(table.wins)
    members = rules.bipartisan_set(M)
    low, high = rules.weight_range(M, lottery_leader)
    return dict(
        bt_top=table.models[order[0]],
        bt_lead_elo=float(elo[bt_leader] - np.delete(elo, bt_leader).max()),
        bt_top5=[table.models[i] for i in order[:5]],
        lottery_possible_leaders=[table.models[i] for i in rules.possible_leaders(M)],
        lottery_best_lead=rules.best_lead(M, lottery_leader),
        lottery_leader_weight=[low, high],
        bipartisan_set={table.models[i]: list(rules.weight_range(M, i)) for i in members},
    )


def run_main() -> None:
    """RQ2 and RQ3 on the cohort."""
    table, cohort = cohort_table()
    theta = rules.bt_scores(table)
    elo = rules.to_elo(theta)
    order = np.argsort(-elo)
    M = rules.margin_matrix(table.wins)
    cw = rules.condorcet_winner(M)
    baseline = dict(
        bt_top5=[dict(model=table.models[i], elo=float(elo[i])) for i in order[:5]],
        condorcet_winner=None if cw is None else table.models[cw],
        lottery_possible_leaders=[table.models[i] for i in rules.possible_leaders(M)],
        bipartisan_set=[table.models[i] for i in rules.bipartisan_set(M)],
    )
    if cw is not None:
        leads = table.wins[cw] - table.wins[:, cw]
        closest = [j for j in np.argsort(leads) if j != cw][:5]
        baseline["closest_matchups"] = [dict(opponent=table.models[j], wins=int(table.wins[cw, j]),
                                             losses=int(table.wins[j, cw]), lead=int(leads[j])) for j in closest]
        save_table(pd.DataFrame(baseline["closest_matchups"]), "closest_matchups")

    results = {"BT top-1": search.bt_change(table), "Lottery top-1": search.lottery_change(table),
               "Bipartisan set": search.bipartisan_change(table)}
    for name, r in results.items():
        print(f"RQ2 {name}: lower {r['lower']}, upper {r['upper']} ({r['method']})", flush=True)
    save_json(dict(cohort=cohort, baseline=baseline, results=results), "main")

    def bound(r):
        if r["upper"] is None:
            return "none found"
        return "exact" if r["exact"] else "upper bound"

    save_table(pd.DataFrame([dict(outcome=name, votes_removed=r["upper"], lower_bound=r["lower"], kind=bound(r),
                                  percent_of_votes=100 * r["upper"] / cohort["n_votes"],
                                  before=", ".join(r["before"]), after=", ".join(r["after"]), search=r["method"])
                             for name, r in results.items()]), "main")

    # RQ3: apply each deletion set to both rules.
    drops = [dict(deletion=name, winner=d["winner"], loser=d["loser"], tie=d["tie"], votes_removed=d["n"],
                  wins_before=int(table.wins[table.models.index(d["winner"]), table.models.index(d["loser"])]),
                  losses_before=int(table.wins[table.models.index(d["loser"]), table.models.index(d["winner"])]),
                  ties_before=int(table.ties[table.models.index(d["winner"]), table.models.index(d["loser"])]))
             for name, r in results.items() for d in r["drops"]]
    save_table(pd.DataFrame(drops), "dropped_votes")
    if cw is not None:
        save_table(lottery_stages(table, cw, results["Lottery top-1"]), "lottery_stages")
        save_table(removal_curve(table, cw, results["Lottery top-1"]), "removal_curve")
    bt_leader, lottery_leader = int(order[0]), rules.possible_leaders(M)[0]
    states = {"Original votes": snapshot(table, bt_leader, lottery_leader)}
    labels = {"Bipartisan set": "set-change", "Lottery top-1": "lottery", "BT top-1": "BT"}
    for name in ("Bipartisan set", "Lottery top-1", "BT top-1"):
        r = results[name]
        if r["upper"] is not None:
            states[f"Remove the {r['upper']} {labels[name]} votes"] = snapshot(table.without(r["drops"]),
                                                                              bt_leader, lottery_leader)
    cross = dict(bt_leader=table.models[bt_leader], lottery_leader=table.models[lottery_leader], states=states)
    save_json(cross, "cross")
    save_table(pd.DataFrame([dict(votes=label, bt_top=s["bt_top"], bt_lead_of_original_leader_elo=s["bt_lead_elo"],
                                  lottery_possible_leaders=", ".join(s["lottery_possible_leaders"]),
                                  lottery_leader_weight_min=s["lottery_leader_weight"][0],
                                  lottery_leader_weight_max=s["lottery_leader_weight"][1],
                                  bipartisan_set=", ".join(s["bipartisan_set"]))
                             for label, s in states.items()]), "cross")
    plot_cross()


def lottery_stages(table: VoteTable, cw: int, top1: dict) -> pd.DataFrame:
    """The lottery as the leader's wins over its closest opponent are removed, then the two witnesses.

    Rows: nothing removed; the matchup tied (d votes); the leader one vote behind (d + 1);
    the smallest deletion inside that one matchup; the smallest deletion overall.
    """
    leads = table.wins[cw] - table.wins[:, cw]
    rival = min((j for j in range(table.n_models) if j != cw), key=lambda j: leads[j])
    d = int(leads[rival])

    def within(n):
        return [dict(winner=table.models[cw], loser=table.models[rival], tie=False, n=n)]

    cases = [("Original votes", []), (f"Tie the closest matchup ({d} votes)", within(d)),
             (f"Leader one vote behind ({d + 1} votes)", within(d + 1))]
    if top1.get("one_matchup"):
        cases.append(("Smallest deletion inside one matchup", top1["one_matchup"]))
    cases.append(("Smallest deletion overall", top1["drops"]))
    rows = []
    for label, drops in cases:
        after = table.without(drops)
        M = rules.margin_matrix(after.wins)
        ranges = {after.models[i]: rules.weight_range(M, i) for i in rules.bipartisan_set(M)}
        rows.append(dict(
            stage=label, votes_removed=sum(x["n"] for x in drops),
            removed="; ".join(f"{x['n']} x {x['winner']} beat {x['loser']}" for x in drops),
            closest_matchup=f"{after.wins[cw, rival]}-{after.wins[rival, cw]}",
            possible_leaders=", ".join(after.models[i] for i in rules.possible_leaders(M)),
            leader_displaced=rules.best_lead(M, cw) < -rules.TOL,
            lottery="; ".join(f"{m} {100 * lo:.1f}%" if hi - lo < 1e-6 else f"{m} {100 * lo:.1f}-{100 * hi:.1f}%"
                              for m, (lo, hi) in sorted(ranges.items(), key=lambda kv: -kv[1][1]))))
    return pd.DataFrame(rows)


def removal_curve(table: VoteTable, cw: int, top1: dict) -> pd.DataFrame:
    """Both rules as the leader's wins over its closest opponent are removed one at a time.

    Runs from 0 to one vote past the smallest single-matchup deletion that displaces the leader.
    """
    leads = table.wins[cw] - table.wins[:, cw]
    rival = min((j for j in range(table.n_models) if j != cw), key=lambda j: leads[j])
    last = sum(x["n"] for x in top1["one_matchup"]) + 1 if top1.get("one_matchup") else int(leads[rival]) + 6
    rows = []
    for n in range(min(last, int(table.wins[cw, rival])) + 1):
        after = table.without([dict(winner=table.models[cw], loser=table.models[rival], tie=False, n=n)])
        elo = rules.to_elo(rules.bt_scores(after))
        M = rules.margin_matrix(after.wins)
        low, high = rules.weight_range(M, cw)
        rows.append(dict(votes_removed=n, matchup=f"{after.wins[cw, rival]}-{after.wins[rival, cw]}",
                         bt_lead_elo=float(elo[cw] - np.delete(elo, cw).max()),
                         lottery_weight_min=low, lottery_weight_max=high,
                         lottery_possible_leaders=", ".join(after.models[i] for i in rules.possible_leaders(M)),
                         leader_displaced=rules.best_lead(M, cw) < -rules.TOL))
    return pd.DataFrame(rows)


DISPLAY = {"gemini-2.5-pro": "Gemini 2.5 Pro", "grok-4-0709": "Grok 4", "deepseek-r1-0528": "DeepSeek R1",
           "chatgpt-4o-latest-20250326": "ChatGPT-4o"}


def short(name: str) -> str:
    return DISPLAY.get(name, name)


def plot_cross() -> None:
    """RQ3 figure: the original votes, then each rule's deletion set, under both rules."""
    import matplotlib.pyplot as plt

    use_style()
    cross = load_json("cross")
    leader = short(cross["bt_leader"])
    states, labels = [], []
    for name, state in cross["states"].items():
        if name == "Original votes":
            states.append(state)
            labels.append("Original\nvotes")
        elif "set-change" not in name:              # the bipartisan-set deletion is in cross.csv only
            n, rule = name.split(" ")[2:4]
            states.append(state)
            labels.append(f"Remove {n} votes\n(displace the\n{rule} leader)")
    x = np.arange(len(states))
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL_WIDTH, 3.0), layout="constrained")

    lead = [s["bt_lead_elo"] for s in states]
    a.bar(x, lead, width=.62, color=[COLOR["BT"] if v > 0 else ACCENT for v in lead])
    a.axhline(0, color=MUTED, lw=.7)
    for xi, v, s in zip(x, lead, states):
        a.annotate(f"{v:+.1f} Elo\n{short(s['bt_top'])} first", (xi, max(v, 0)), xytext=(0, 4),
                   textcoords="offset points", ha="center", va="bottom", fontsize=7.6)
    a.set_ylabel(f"BT lead of {leader} over its best rival")
    a.set_ylim(-3, max(lead) * 1.3)
    panel_title(a, "a", "Bradley\u2013Terry")
    y_grid(a)

    # Lottery probabilities. In these three states the optimal lottery is unique, so one bar is exact.
    models = []
    for s in states:
        assert all(high - low < 1e-6 for low, high in s["bipartisan_set"].values()), "lottery is not unique"
        models += [m for m in sorted(s["bipartisan_set"], key=lambda m: -s["bipartisan_set"][m][0]) if m not in models]
    palette = dict(zip(models, [COLOR["Maximal lottery"], ACCENT, "#8C79A8", "#D49A58", NEUTRAL]))
    for xi, s in zip(x, states):
        bottom = 0.0
        for m in models:
            if m not in s["bipartisan_set"]:
                continue
            p = s["bipartisan_set"][m][0]
            b.bar(xi, p, bottom=bottom, width=.62, color=palette[m], edgecolor="white", lw=.6,
                  label=short(m) if short(m) not in b.get_legend_handles_labels()[1] else None)
            inside = p > .2
            b.annotate(f"{100 * p:.0f}%", (xi if inside else xi + .34, bottom + p / 2),
                       ha="center" if inside else "left", va="center", color="white" if inside else INK)
            bottom += p
        top = s["lottery_possible_leaders"][0]
        b.annotate(f"{short(top)} first", (xi, 1), xytext=(0, 4), textcoords="offset points", ha="center",
                   va="bottom", fontsize=7.6)
    b.set_ylim(0, 1.3)
    b.set_yticks([0, .25, .5, .75, 1], ["0%", "25%", "50%", "75%", "100%"])
    b.set_ylabel("Lottery probability")
    b.legend(frameon=False, loc="upper center", bbox_to_anchor=(.5, -.3), ncol=len(models), columnspacing=1.4)
    panel_title(b, "b", "Maximal lottery")
    y_grid(b)
    for ax in (a, b):
        ax.set_xticks(x, labels)
        ax.set_xlim(-.55, len(x) - .3)
    save_figure(fig, "cross")
    plt.close(fig)


STAGES = {"cohort": run_cohort, "rq1": run_rq1, "main": run_main, "figures": plot_cross}

if __name__ == "__main__":
    chosen = sys.argv[1:] or ["cohort", "rq1", "main"]
    unknown = [s for s in chosen if s not in STAGES]
    if unknown:
        sys.exit(f"unknown stage {unknown}; choose from {list(STAGES)}")
    for stage in chosen:
        STAGES[stage]()
