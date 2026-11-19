"""Run every experiment and write the raw results to results/raw/*.json.

    python -m votedrop.experiments            # everything
    python -m votedrop.experiments rq1 main   # selected parts

The notebooks only read these files, so the slow searches run once.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from . import rules, search
from .data import (KHALAF_LANGUAGES, KHALAF_MODELS, VOTES_55K_PATH, VoteTable, download_votes,
                   download_votes_55k, khalaf_subset, load_votes)

RAW_DIR = Path(__file__).resolve().parents[2] / "results" / "raw"
RHO_GRID = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
RHO_MAIN = [0.0, 0.4, 1.0]
TOP_KS = [1, 3, 5, 10, 20]
SEED = 2360


def _save(name: str, obj) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"{name}.json").write_text(json.dumps(obj, indent=1))
    print(f"[saved] results/raw/{name}.json", flush=True)


def _log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main_table() -> VoteTable:
    df = khalaf_subset(load_votes(download_votes()))
    return VoteTable.from_votes(df, models=KHALAF_MODELS, group_col="language", groups=list(KHALAF_LANGUAGES))


def full_table() -> VoteTable:
    return VoteTable.from_votes(load_votes(download_votes()))


# --------------------------------------------------------------------------
def run_rq1() -> None:
    """RQ1: BT fragility on Huang et al.'s 55k data and on the 2025 release (all votes)."""
    out = []
    datasets = {
        "55k (Huang et al.)": VoteTable.from_votes(load_votes(download_votes_55k())),
        "140k (all votes)": full_table(),
        "140k (main subset)": main_table(),
    }
    for name, t in datasets.items():
        for use_ties in (True, False):
            theta = rules.bt_scores(t, use_ties)
            order = np.argsort(-theta)
            elo = rules.to_elo(theta)
            n_votes = t.n_votes if use_ties else t.n_decided
            for k in TOP_KS:
                if k >= t.n_models:
                    continue
                r = search.bt_amip(t, k=k, use_ties=use_ties)
                _log(f"RQ1 {name} ties={use_ties} top-{k}: {r.n_dropped}")
                out.append(dict(dataset=name, use_ties=use_ties, k=k, n_models=t.n_models, n_votes=n_votes,
                                top_model=t.models[order[0]], runner_up=t.models[order[1]],
                                elo_gap_1_2=float(elo[order[0]] - elo[order[1]]),
                                elo_gap_k=float(elo[order[k - 1]] - elo[order[k]]), **r.to_dict()))
    _save("rq1", out)


# --------------------------------------------------------------------------
def run_main() -> None:
    """RQ2: all rules on the main data (23 models, 4 languages, 37,109 votes)."""
    t = main_table()
    results, checks = [], {}

    # ---- BT ----
    for use_ties in (True, False):
        for k in (1, 5):
            r = search.bt_amip(t, k=k, use_ties=use_ties)
            _log(f"main {r.rule} top-{k} AMIP: {r.n_dropped}")
            results.append(r.to_dict())
        r = search.bt_greedy(t, k=1, use_ties=use_ties, kmax=600)
        _log(f"main {r.rule} top-1 greedy: {r.n_dropped}")
        results.append(r.to_dict())
    for k in (1, 5):
        n = search.bt_exhaustive(t, k=k, use_ties=True, max_n=2 if k == 1 else 1)
        checks[f"BT top{k} exhaustive"] = dict(max_n_tried=2 if k == 1 else 1, smallest_found=n)
        _log(f"main BT top-{k} exhaustive check: {n}")

    # ---- lotteries, top-1 ----
    # Three searches, cheapest first; each later one only looks for something smaller.
    for rho in [None] + RHO_GRID:
        lb = search.condorcet_lower_bound(t, rho)
        sc = search.lottery_single_cell(t, rho, k=1)
        cands = [sc] if sc.found else []
        ub = min(c.n_dropped for c in cands) if cands else 30
        oo = search.lottery_one_opponent(t, rho, max_n=min(ub - 1, 9)) if ub > 1 else None
        if oo is not None and oo.found:
            cands.append(oo)
            ub = oo.n_dropped
        gr = search.lottery_greedy_top1(t, rho, max_steps=ub - 1) if ub > 1 else None
        if gr is not None and gr.found:
            cands.append(gr)
        best = min(cands, key=lambda c: c.n_dropped)
        if lb is None:                      # top model already shares probability: only the 1-vote check is certified
            lb = 1 if best.n_dropped == 1 or search.lottery_one_vote(t, rho, k=1) is not None else 2
        best.lower_bound = lb
        _log(f"main {best.rule} top-1: {best.n_dropped} (lower bound {lb}) via {best.method}")
        d = best.to_dict()
        d["rho"] = rho
        d["single_cell_n"] = sc.n_dropped
        d["one_opponent_n"] = oo.n_dropped if oo is not None else None
        d["greedy_n"] = gr.n_dropped if gr is not None else None
        results.append(d)

    # ---- lotteries, top-5 ----
    for rho in [None] + RHO_MAIN:
        s = search.lottery_single_cell(t, rho, k=5)
        one = search.lottery_one_vote(t, rho, k=5) if s.n_dropped and s.n_dropped > 1 else None
        s.lower_bound = 1 if (s.n_dropped == 1) else (2 if one is None and s.found else 1)
        _log(f"main {s.rule} top-5: {s.n_dropped} (lower bound {s.lower_bound})")
        d = s.to_dict()
        d["rho"] = rho
        results.append(d)

    _save("main", dict(n_votes=t.n_votes, n_decided=t.n_decided, results=results, checks=checks))


# --------------------------------------------------------------------------
def run_baseline(n_rep: int = 1000) -> None:
    """Random drops: how often does the top-1 change when the same number of votes is dropped at random?"""
    t = main_table()
    raw = json.loads((RAW_DIR / "main.json").read_text())
    worst = {}
    for r in raw["results"]:
        if r["target"] != "top1" or not r["found"]:
            continue
        if r["rule"] == "BT" and r["method"].startswith("AMIP"):
            worst[("bt", None)] = r["n_dropped"]
        if r["rule"].endswith("lottery") or "rho=" in r["rule"]:
            if r.get("rho") in (None, 0.0, 0.4, 1.0):
                worst[("lottery", r.get("rho"))] = r["n_dropped"]
    one_pct = int(round(0.01 * t.n_votes))
    sizes = sorted(set([one_pct, int(round(0.05 * t.n_votes))] + list(worst.values())))
    rng = np.random.default_rng(SEED)
    base = {key: search.top1(t, key[0], key[1]) for key in worst}
    out = []
    for n in sizes:
        hits = {key: 0 for key in worst}
        for _ in range(n_rep):
            t2 = search.random_drop(t, n, rng)
            for key in worst:
                hits[key] += int(search.top1(t2, key[0], key[1]) != base[key])
        for key, h in hits.items():
            name = "BT" if key[0] == "bt" else search._rule_name(key[1])
            out.append(dict(rule=name, rho=key[1], n_random=n, share_of_votes=n / t.n_votes, n_rep=n_rep,
                            top1_changed=h, frac_changed=h / n_rep, worst_case_n=worst[key]))
        _log(f"baseline n={n}: " + ", ".join(f"{k[0]}{'' if k[1] is None else k[1]}={h}" for k, h in hits.items()))
    _save("baseline", out)


# --------------------------------------------------------------------------
def run_full() -> None:
    """Secondary: the maximal lottery on all 135,634 votes and 53 models."""
    t = full_table()
    W = t.wins.sum(0)
    n = W + W.T
    iu = np.triu_indices(t.n_models, 1)
    M = rules.margin_matrix(W)
    p, _ = rules.maximal_lottery(M)
    cw = rules.condorcet_winner(M)
    g = search.lottery_greedy_top1(t, None, max_steps=60)
    _log(f"full maximal lottery top-1: {g.n_dropped}")
    top = int(np.argmax(p))
    _save("full", dict(
        n_models=t.n_models, n_votes=t.n_votes, n_decided=t.n_decided, n_pairs=len(iu[0]),
        pairs_without_votes=int((n[iu] == 0).sum()), pairs_under_10=int((n[iu] < 10).sum()),
        condorcet_winner=t.models[cw] if cw is not None else None,
        lottery={t.models[i]: float(p[i]) for i in np.argsort(-p) if p[i] > 0},
        top_model=t.models[top], top_model_votes=int(W[top].sum() + W[:, top].sum()),
        top_model_opponents_never_met=int((np.delete(n[top], top) == 0).sum()),
        top1=g.to_dict()))


PARTS = {"rq1": run_rq1, "main": run_main, "baseline": run_baseline, "full": run_full}

if __name__ == "__main__":
    for part in (sys.argv[1:] or list(PARTS)):
        _log(f"=== {part} ===")
        PARTS[part]()
