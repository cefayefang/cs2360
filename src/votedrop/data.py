"""Load the Arena votes, build vote-count tables, and select the RQ2 cohort.

The raw 140k dataset is 1.6 GB because each row carries the full conversations.
We only need who played whom, who won, and the session, so `download_votes`
reads just those columns over HTTP and stores a small local parquet file.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"

DATASET = "lmarena-ai/arena-human-preference-140k"
N_SHARDS = 7
VOTES_PATH = DATA_DIR / "votes_140k.parquet"
VOTES_55K_PATH = DATA_DIR / "votes_55k.parquet"
VOTES_55K_URL = "https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/main/train.csv"

# `winner` values in the raw data. Both tie labels are treated as a tie vote.
DECIDED = ("model_a", "model_b")
TIES = ("tie", "both_bad")

LIGHT_COLUMNS = (
    "id, model_a, model_b, winner, language, is_code, timestamp, "
    "evaluation_session_id, evaluation_order, conv_metadata"
)


def download_votes(path: Path = VOTES_PATH, force: bool = False) -> Path:
    """Fetch the vote-level columns of the 2025 (140k) release into one parquet file."""
    import duckdb

    path = Path(path)
    if path.exists() and not force:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    urls = [
        f"https://huggingface.co/datasets/{DATASET}/resolve/main/data/"
        f"train-{i:05d}-of-{N_SHARDS:05d}.parquet"
        for i in range(N_SHARDS)
    ]
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    url_list = ", ".join(f"'{u}'" for u in urls)
    con.execute(
        f"COPY (SELECT {LIGHT_COLUMNS} FROM read_parquet([{url_list}])) "
        f"TO '{path}' (FORMAT PARQUET)"
    )
    con.close()
    return path


def download_votes_55k(path: Path = VOTES_55K_PATH, force: bool = False) -> Path:
    """The 55k release Huang et al. (2026) analyse (57,477 votes). Keeps only the vote columns."""
    import duckdb

    path = Path(path)
    if path.exists() and not force:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(
        "COPY (SELECT id, model_a, model_b, "
        "CASE WHEN winner_model_a = 1 THEN 'model_a' WHEN winner_model_b = 1 THEN 'model_b' ELSE 'tie' END AS winner "
        f"FROM read_csv('{VOTES_55K_URL}', header=true, quote='\"', escape='\"', max_line_size=20000000)) "
        f"TO '{path}' (FORMAT PARQUET)"
    )
    con.close()
    return path


def load_votes(path: Path = VOTES_PATH) -> pd.DataFrame:
    """All votes, one row per vote."""
    df = pd.read_parquet(path)
    unknown = set(df["winner"].unique()) - set(DECIDED) - set(TIES)
    if unknown:
        raise ValueError(f"unexpected winner labels: {unknown}")
    return df


class VoteTable:
    """Vote counts for a fixed list of models.

    wins[i, j] = votes where i beat j
    ties[i, j] = tie or both-bad votes between i and j (symmetric)

    Votes in the same cell are interchangeable for both rules, so every search
    works on these counts instead of on single votes.
    """

    def __init__(self, models: list[str], wins: np.ndarray, ties: np.ndarray):
        self.models = list(models)
        self.wins = np.asarray(wins, dtype=np.int64)
        self.ties = np.asarray(ties, dtype=np.int64)

    @classmethod
    def from_votes(cls, df: pd.DataFrame, models: list[str] | None = None) -> "VoteTable":
        """Count votes among `models` (default: every model in `df`). Other votes are ignored."""
        if models is None:
            models = sorted(set(df["model_a"]) | set(df["model_b"]))
        index = {name: k for k, name in enumerate(models)}
        a = df["model_a"].map(index).to_numpy(dtype=float)
        b = df["model_b"].map(index).to_numpy(dtype=float)
        keep = ~(np.isnan(a) | np.isnan(b))
        a, b = a[keep].astype(int), b[keep].astype(int)
        w = df["winner"].to_numpy()[keep]
        m = len(models)
        wins = np.zeros((m, m), dtype=np.int64)
        ties = np.zeros((m, m), dtype=np.int64)
        a_won, b_won, tie = w == "model_a", w == "model_b", np.isin(w, TIES)
        np.add.at(wins, (a[a_won], b[a_won]), 1)
        np.add.at(wins, (b[b_won], a[b_won]), 1)
        np.add.at(ties, (a[tie], b[tie]), 1)
        np.add.at(ties, (b[tie], a[tie]), 1)
        return cls(models, wins, ties)

    @property
    def n_models(self) -> int:
        return len(self.models)

    @property
    def n_decided(self) -> int:
        return int(self.wins.sum())

    @property
    def n_ties(self) -> int:
        return int(self.ties.sum() // 2)

    @property
    def n_votes(self) -> int:
        return self.n_decided + self.n_ties

    def copy(self) -> "VoteTable":
        return VoteTable(self.models, self.wins.copy(), self.ties.copy())

    def without(self, drops: list[dict]) -> "VoteTable":
        """A copy with the recorded votes removed. Each record is {winner, loser, tie, n}."""
        t = self.copy()
        index = {name: k for k, name in enumerate(t.models)}
        for d in drops:
            i, j, n = index[d["winner"]], index[d["loser"]], int(d["n"])
            if d["tie"]:
                if t.ties[i, j] < n:
                    raise ValueError("not enough tie votes to drop")
                t.ties[i, j] -= n
                t.ties[j, i] -= n
            else:
                if t.wins[i, j] < n:
                    raise ValueError("not enough votes to drop")
                t.wins[i, j] -= n
        return t


def coverage_cohort(df: pd.DataFrame) -> dict:
    """The largest set of models in which every pair was compared at least once.

    A tie or both-bad vote counts as a comparison. The rule looks only at whether
    a pair has votes, never at who won. If several sets have the largest size we
    keep the one with the most votes inside it, then the first in name order.
    """
    table = VoteTable.from_votes(df)
    compared = table.wins + table.wins.T + table.ties
    neighbors = [set(np.flatnonzero(row).tolist()) - {i} for i, row in enumerate(compared)]
    best: list[int] = []
    best_votes = -1
    n_largest = 0

    def visit(clique: list[int], candidates: set[int], excluded: set[int]) -> None:
        # Bron-Kerbosch with pivoting; branches that cannot reach the best size are cut.
        nonlocal best, best_votes, n_largest
        if len(clique) + len(candidates) < len(best):
            return
        if not candidates and not excluded:
            members = sorted(clique)
            votes = int(compared[np.ix_(members, members)].sum() // 2)
            if len(members) > len(best):
                n_largest, best_votes = 0, -1
            n_largest += 1
            if votes > best_votes or (votes == best_votes and members < best):
                best, best_votes = members, votes
            return
        pivot = max(candidates | excluded, key=lambda i: len(candidates & neighbors[i]))
        for i in sorted(candidates - neighbors[pivot]):
            visit(clique + [i], candidates & neighbors[i], excluded & neighbors[i])
            candidates.remove(i)
            excluded.add(i)

    visit([], set(range(table.n_models)), set())
    names = [table.models[i] for i in best]
    sub = VoteTable.from_votes(df, names)
    decided_pairs = sub.wins + sub.wins.T
    upper = np.triu_indices(sub.n_models, 1)
    return dict(
        models=names, n_models=len(names), n_models_before=table.n_models,
        n_votes=sub.n_votes, n_decided=sub.n_decided, n_ties=sub.n_ties,
        n_largest_sets=n_largest,
        pairs=len(upper[0]),
        pairs_without_decided_vote=int((decided_pairs[upper] == 0).sum()),
        pairs_with_equal_wins=int(((decided_pairs[upper] > 0) & (sub.wins[upper] == sub.wins.T[upper])).sum()),
        min_votes_per_pair=int((compared[np.ix_(best, best)][upper]).min()),
    )


def cohort_votes(df: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    """Rows of `df` in which both models belong to `models`."""
    keep = df["model_a"].isin(models) & df["model_b"].isin(models)
    return df.loc[keep].reset_index(drop=True)
