"""Bootstrap of the drop counts: how much do they move when the votes are resampled?

Each replicate resamples the main data with replacement (single votes, or whole evaluation
sessions), finds the top model of every rule on the resampled votes, and searches for the
fewest votes whose removal changes it. So every replicate repeats the main experiment.

    python -m votedrop.bootstrap              # 500 vote-level + 200 session-level replicates
    python -m votedrop.bootstrap 40 20        # smaller run

To keep a replicate cheap the lottery search uses the lower bound, the single-cell scan and the
one-opponent enumeration. The greedy search is left out: on the original votes it never beat
the other two.
"""

from __future__ import annotations

import json
import sys
import time
from multiprocessing import Pool

import numpy as np

from . import rules, search
from .data import KHALAF_LANGUAGES, KHALAF_MODELS, TIES, VoteTable, download_votes, khalaf_subset, load_votes
from .experiments import RAW_DIR, RHO_MAIN, SEED

RHOS = [None] + RHO_MAIN
_CODES: dict = {}


def vote_codes() -> dict:
    """The main votes as integer arrays: group, model a, model b, outcome (0 a won, 1 b won, 2 tie), session."""
    df = khalaf_subset(load_votes(download_votes()))
    m_map = {m: k for k, m in enumerate(KHALAF_MODELS)}
    g_map = {g: k for k, g in enumerate(KHALAF_LANGUAGES)}
    w = df["winner"].to_numpy()
    outcome = np.where(w == "model_a", 0, np.where(w == "model_b", 1, 2))
    assert np.isin(w[outcome == 2], TIES).all()
    session = df["evaluation_session_id"].astype("category").cat.codes.to_numpy()
    order = np.argsort(session, kind="stable")
    counts = np.bincount(session)
    return dict(g=df["language"].map(g_map).to_numpy(), a=df["model_a"].map(m_map).to_numpy(),
                b=df["model_b"].map(m_map).to_numpy(), outcome=outcome, session=session,
                by_session=order, session_start=np.concatenate([[0], np.cumsum(counts)]))


def table_from_rows(codes: dict, rows: np.ndarray) -> VoteTable:
    g, a, b, o = codes["g"][rows], codes["a"][rows], codes["b"][rows], codes["outcome"][rows]
    m, k = len(KHALAF_MODELS), len(KHALAF_LANGUAGES)
    wins = np.zeros((k, m, m), dtype=np.int64)
    ties = np.zeros((k, m, m), dtype=np.int64)
    np.add.at(wins, (g[o == 0], a[o == 0], b[o == 0]), 1)
    np.add.at(wins, (g[o == 1], b[o == 1], a[o == 1]), 1)
    np.add.at(ties, (g[o == 2], a[o == 2], b[o == 2]), 1)
    np.add.at(ties, (g[o == 2], b[o == 2], a[o == 2]), 1)
    return VoteTable(KHALAF_MODELS, list(KHALAF_LANGUAGES), wins, ties)


def resample_rows(codes: dict, rng: np.random.Generator, by: str) -> np.ndarray:
    n = len(codes["g"])
    if by == "vote":
        return rng.integers(0, n, n)
    start = codes["session_start"]
    picked = rng.integers(0, len(start) - 1, len(start) - 1)       # sessions, with replacement
    return np.concatenate([codes["by_session"][start[s]:start[s + 1]] for s in picked])


def measure_bt(t: VoteTable) -> dict:
    theta = rules.bt_scores(t)
    order = np.argsort(-theta)
    elo = rules.to_elo(theta)
    r = search.bt_amip(t, k=1)
    return dict(top=t.models[order[0]], runner_up=t.models[order[1]],
                elo_gap=float(elo[order[0]] - elo[order[1]]), n=r.n_dropped, lower_bound=None)


def measure_lottery(t: VoteTable, rho) -> dict:
    """Top model and its drop count [lower_bound, n] for one lottery rule."""
    tt, r = search._prep(t, rho)
    Ms, w0 = search.lottery_inputs(tt)
    p, _ = rules.solve_lottery(Ms, w0, r)
    top = int(np.argmax(p))
    is_cw = bool(search.pure_value(Ms, w0, r, top) > 0)
    lb = search.condorcet_lower_bound(t, rho, max_n=60) if is_cw else None
    sc = search.lottery_single_cell(t, rho, k=1)
    ub = sc.n_dropped if sc.found else None
    if ub is None or (ub > 1 and (lb is None or lb < ub)):
        oo = search.lottery_one_opponent(t, rho, max_n=min((ub or 10) - 1, 9))
        if oo.found:
            ub = oo.n_dropped
    if lb is None:      # top model already shares probability: only the single-vote check is certified
        lb = 1 if ub == 1 or search.lottery_one_vote(t, rho, k=1) is not None else 2
    return dict(top=t.models[top], top_prob=float(p[top]), condorcet=is_cw, n=ub, lower_bound=lb)


def measure(t: VoteTable) -> dict:
    out = {"BT": measure_bt(t)}
    for rho in RHOS:
        out[search._rule_name(rho)] = measure_lottery(t, rho)
    return out


def _init() -> None:
    _CODES.update(vote_codes())


def _replicate(job) -> dict:
    by, rep, seed = job
    rows = resample_rows(_CODES, np.random.default_rng(seed), by)
    t0 = time.time()
    out = dict(by=by, rep=rep, n_votes=int(len(rows)), rules=measure(table_from_rows(_CODES, rows)))
    out["seconds"] = round(time.time() - t0, 1)
    return out


def run(n_vote: int = 500, n_session: int = 200, processes: int = 8) -> None:
    jobs = []
    for by, n, stream in (("vote", n_vote, 1), ("session", n_session, 2)):
        seeds = np.random.SeedSequence([SEED, stream]).spawn(n)
        jobs += [(by, i, s) for i, s in enumerate(seeds)]
    out = []
    t0 = time.time()
    with Pool(processes, initializer=_init) as pool:
        for i, r in enumerate(pool.imap_unordered(_replicate, jobs), 1):
            out.append(r)
            if i % 25 == 0 or i == len(jobs):
                print(time.strftime("%H:%M:%S"), f"bootstrap {i}/{len(jobs)} ({time.time() - t0:.0f}s)", flush=True)
    out.sort(key=lambda r: (r["by"] != "vote", r["rep"]))
    codes = vote_codes()
    original = measure(table_from_rows(codes, np.arange(len(codes["g"]))))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / "bootstrap.json").write_text(json.dumps(
        dict(n_vote=n_vote, n_session=n_session, n_sessions_in_data=int(len(codes["session_start"]) - 1),
             original=original, replicates=out), indent=1))
    print("[saved] results/raw/bootstrap.json", flush=True)


if __name__ == "__main__":
    args = [int(x) for x in sys.argv[1:]]
    run(*args)
