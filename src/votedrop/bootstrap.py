"""Session bootstrap of the RQ2 deletion counts.

    python -m votedrop.bootstrap --replicates 200 --workers 6

Each replicate draws whole evaluation sessions with replacement (a session's votes stay
together), keeps the cohort's model list fixed, and reruns exactly the RQ2 searches for
both rules on the same resampled votes. The spread shows how much the deletion counts
move when the sample of users changes. It is not a confidence interval for the fewest
votes needed on the original data.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from . import search
from .data import TIES, VoteTable, cohort_votes, coverage_cohort, download_votes, load_votes
from .style import (ACCENT, COLOR, INK, load_json, panel_title, save_figure, save_json, save_table, use_style,
                    y_grid)

SEED = 2360
_STATE: dict = {}


def _init(win_cell, tie_cell, session_sizes, models):
    _STATE.update(win_cell=win_cell, tie_cell=tie_cell, session_sizes=session_sizes, models=models)


def _summary(r: dict) -> dict:
    return {k: r[k] for k in ("status", "before", "after", "lower", "upper", "exact", "method")}


def replicate(seed: int) -> dict:
    """One resample: both rules on the same votes."""
    sizes, models = _STATE["session_sizes"], _STATE["models"]
    m = len(models)
    rng = np.random.default_rng(seed)
    times_drawn = np.bincount(rng.integers(len(sizes), size=len(sizes)), minlength=len(sizes))
    weight = np.repeat(times_drawn, sizes)          # one weight per vote; votes are sorted by session

    def count(cell):
        keep = cell >= 0
        return np.bincount(cell[keep], weights=weight[keep], minlength=m * m).astype(np.int64).reshape(m, m)

    ties = count(_STATE["tie_cell"])
    t = VoteTable(models, count(_STATE["win_cell"]), ties + ties.T)
    return dict(seed=seed, votes=t.n_votes, bt=_summary(search.bt_change(t)),
                lottery=_summary(search.lottery_change(t)))


def run(n: int, workers: int) -> None:
    df = load_votes(download_votes())
    cohort = coverage_cohort(df)
    models = cohort["models"]
    df = cohort_votes(df, models).sort_values("evaluation_session_id", kind="stable")
    if df["evaluation_session_id"].isna().any():
        raise ValueError("votes without a session id cannot be resampled by session")
    session_sizes = df.groupby("evaluation_session_id", sort=False).size().to_numpy()
    index = {name: k for k, name in enumerate(models)}
    a, b = df["model_a"].map(index).to_numpy(), df["model_b"].map(index).to_numpy()
    w = df["winner"].to_numpy()
    win_cell = np.where(w == "model_a", a * len(models) + b, np.where(w == "model_b", b * len(models) + a, -1))
    tie_cell = np.where(np.isin(w, TIES), a * len(models) + b, -1)

    seeds = [int(s.generate_state(1)[0]) for s in np.random.SeedSequence(SEED).spawn(n)]
    with ProcessPoolExecutor(max_workers=workers, initializer=_init,
                             initargs=(win_cell, tie_cell, session_sizes, models)) as pool:
        records = []
        for k, record in enumerate(pool.map(replicate, seeds), 1):
            records.append(record)
            if k % 10 == 0:
                print(f"{k}/{n} replicates", flush=True)
    save_json(dict(sessions=len(session_sizes), votes=len(df), replicates=records), "bootstrap")
    summarize()


def summarize() -> None:
    """Table and figure from results/raw/bootstrap.json and the original-sample results."""
    import matplotlib.pyplot as plt

    use_style()
    records = load_json("bootstrap")["replicates"]
    main = load_json("main")["results"]
    original = {"bt": main["BT top-1"], "lottery": main["Lottery top-1"]}
    names = {"bt": "BT", "lottery": "Maximal lottery"}
    rows = []
    fig, ax = plt.subplots(figsize=(3.6, 3.1), layout="constrained")
    jitter = np.random.default_rng(SEED)
    for x, key in enumerate(names):
        results = [r[key] for r in records]
        same_leader = [r for r in results if r["before"] == original[key]["before"]]
        counts = np.array([r["upper"] for r in results if r["upper"] is not None])
        low, median, high = np.percentile(counts, [2.5, 50, 97.5])
        rows.append(dict(rule=names[key], replicates=len(results), with_a_count=len(counts),
                         ambiguous_baseline=sum(r["status"] == "ambiguous baseline" for r in results),
                         exact_counts=sum(r["exact"] for r in results),
                         same_leader_as_original=len(same_leader),
                         p2_5=low, median=median, p97_5=high, minimum=counts.min(), maximum=counts.max(),
                         original_sample=original[key]["upper"]))
        color = COLOR[names[key]]
        ax.scatter(x + jitter.uniform(-.13, .13, len(counts)), counts, s=7, color=color, alpha=.35, lw=0,
                   label="One resample" if x == 0 else None)
        ax.vlines(x + .26, low, high, color=INK, lw=1.1, label="Middle 95%" if x == 0 else None)
        ax.scatter(x + .26, median, marker="_", s=110, color=INK, label="Median" if x == 0 else None)
        ax.scatter(x - .3, original[key]["upper"], marker="D", s=22, color=ACCENT, zorder=3,
                   label="Original sample" if x == 0 else None)
    ax.set_yscale("log")
    ax.set_xticks(range(len(names)), names.values())
    ax.set_xlim(-.6, len(names) - .4)
    ax.set_ylabel("Votes removed to displace the leader")
    y_grid(ax)
    ax.legend(frameon=False, loc="upper right", handletextpad=.3)
    save_figure(fig, "bootstrap")
    plt.close(fig)

    paired = [(r["bt"]["upper"], r["lottery"]["upper"]) for r in records
              if r["bt"]["upper"] is not None and r["lottery"]["upper"] is not None]
    rows.append(dict(rule="Replicates where BT needed more votes than the lottery", replicates=len(paired),
                     with_a_count=sum(b > l for b, l in paired)))
    save_table(pd.DataFrame(rows), "bootstrap")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replicates", type=int, default=200)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()
    summarize() if args.summarize_only else run(args.replicates, args.workers)
