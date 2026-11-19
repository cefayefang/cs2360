"""Load the Arena votes and build the vote tables every rule works from.

The raw dataset is 1.6 GB because each row carries the full conversations.
We only need who played whom, who won, and the language, so `download_votes`
reads just those columns over HTTP and stores a small local parquet file.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATASET = "lmarena-ai/arena-human-preference-140k"
N_SHARDS = 7
REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
VOTES_PATH = DATA_DIR / "votes_140k.parquet"

# `winner` values in the raw data.
DECIDED = ("model_a", "model_b")
TIES = ("tie", "both_bad")

# Khalaf et al. (2026), Table B.2: the four most frequent prompt languages.
KHALAF_LANGUAGES = ("en", "pl", "ru", "zh")

# Khalaf et al. (2026), Table B.1: the 23 models, as named in their released code.
KHALAF_MODELS = [
    "chatgpt-4o-latest-20250326", "claude-3-5-haiku-20241022", "claude-3-5-sonnet-20241022",
    "claude-3-7-sonnet-20250219", "claude-3-7-sonnet-20250219-thinking-32k", "claude-opus-4-20250514",
    "claude-opus-4-20250514-thinking-16k", "claude-sonnet-4-20250514", "claude-sonnet-4-20250514-thinking-32k",
    "deepseek-r1-0528", "deepseek-v3-0324", "gemini-2.0-flash-001", "gemini-2.5-flash", "gemini-2.5-pro",
    "gemma-3-27b-it", "gpt-4.1-mini-2025-04-14", "llama-4-maverick-03-26-experimental",
    "llama-4-maverick-17b-128e-instruct", "mistral-medium-2505", "o3-2025-04-16", "o4-mini-2025-04-16",
    "qwen3-235b-a22b-no-thinking", "qwen3-30b-a3b",
]

LIGHT_COLUMNS = (
    "id, model_a, model_b, winner, language, is_code, timestamp, "
    "evaluation_session_id, evaluation_order, conv_metadata"
)


def download_votes(path: Path = VOTES_PATH, force: bool = False) -> Path:
    """Fetch the vote-level columns of the 140k release into one parquet file."""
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


VOTES_55K_PATH = DATA_DIR / "votes_55k.parquet"
VOTES_55K_URL = "https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/main/train.csv"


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
    """All votes, one row per vote, with a boolean `is_tie` column."""
    df = pd.read_parquet(path)
    unknown = set(df["winner"].unique()) - set(DECIDED) - set(TIES)
    if unknown:
        raise ValueError(f"unexpected winner labels: {unknown}")
    df["is_tie"] = df["winner"].isin(TIES)
    return df


def restrict(
    df: pd.DataFrame,
    models: list[str] | None = None,
    languages: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    """Keep votes where both models are in `models` and the language is in `languages`."""
    mask = np.ones(len(df), dtype=bool)
    if models is not None:
        mask &= df["model_a"].isin(models).to_numpy() & df["model_b"].isin(models).to_numpy()
    if languages is not None:
        mask &= df["language"].isin(languages).to_numpy()
    return df.loc[mask].reset_index(drop=True)


def khalaf_subset(df: pd.DataFrame) -> pd.DataFrame:
    """The main-experiment votes: 23 models, 4 languages (37,109 votes, ties included)."""
    return restrict(df, KHALAF_MODELS, KHALAF_LANGUAGES)


class VoteTable:
    """Vote counts by (group, model i, model j).

    wins[g, i, j]  = decided votes in group g where i beat j
    ties[g, i, j]  = tie votes between i and j in group g (symmetric, i < j and j > i both set)

    Votes inside one entry are interchangeable for BT without covariates and for
    the lotteries, so every search works on these counts instead of single votes.
    """

    def __init__(self, models: list[str], groups: list[str], wins: np.ndarray, ties: np.ndarray):
        self.models = list(models)
        self.groups = list(groups)
        self.wins = wins.astype(np.int64)
        self.ties = ties.astype(np.int64)

    @classmethod
    def from_votes(
        cls,
        df: pd.DataFrame,
        models: list[str] | None = None,
        group_col: str | None = None,
        groups: list[str] | None = None,
    ) -> "VoteTable":
        if models is None:
            models = sorted(set(df["model_a"]) | set(df["model_b"]))
        if group_col is None:
            groups = ["all"]
            g_idx = np.zeros(len(df), dtype=int)
        else:
            if groups is None:
                groups = sorted(df[group_col].unique())
            g_map = {g: k for k, g in enumerate(groups)}
            g_idx = df[group_col].map(g_map).to_numpy()
        m_map = {m: k for k, m in enumerate(models)}
        a = df["model_a"].map(m_map).to_numpy()
        b = df["model_b"].map(m_map).to_numpy()
        if np.isnan(a.astype(float)).any() or np.isnan(b.astype(float)).any():
            raise ValueError("votes contain models outside `models`; call restrict() first")
        a, b = a.astype(int), b.astype(int)
        m, k = len(models), len(groups)
        wins = np.zeros((k, m, m), dtype=np.int64)
        ties = np.zeros((k, m, m), dtype=np.int64)
        w = df["winner"].to_numpy()
        a_won, b_won, tie = w == "model_a", w == "model_b", np.isin(w, TIES)
        np.add.at(wins, (g_idx[a_won], a[a_won], b[a_won]), 1)
        np.add.at(wins, (g_idx[b_won], b[b_won], a[b_won]), 1)
        np.add.at(ties, (g_idx[tie], a[tie], b[tie]), 1)
        np.add.at(ties, (g_idx[tie], b[tie], a[tie]), 1)
        return cls(models, groups, wins, ties)

    # --- sizes -----------------------------------------------------------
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

    def group_sizes(self, decided_only: bool = True) -> np.ndarray:
        d = self.wins.sum(axis=(1, 2))
        return d if decided_only else d + self.ties.sum(axis=(1, 2)) // 2

    # --- views -----------------------------------------------------------
    def pooled(self) -> "VoteTable":
        """Merge all groups into one."""
        return VoteTable(self.models, ["all"], self.wins.sum(0, keepdims=True), self.ties.sum(0, keepdims=True))

    def copy(self) -> "VoteTable":
        return VoteTable(self.models, self.groups, self.wins.copy(), self.ties.copy())

    def drop(self, g: int, i: int, j: int, n: int = 1, tie: bool = False) -> None:
        """Remove n votes, in place: decided votes where i beat j, or ties between i and j."""
        if tie:
            if self.ties[g, i, j] < n:
                raise ValueError("not enough tie votes to drop")
            self.ties[g, i, j] -= n
            self.ties[g, j, i] -= n
        else:
            if self.wins[g, i, j] < n:
                raise ValueError("not enough votes to drop")
            self.wins[g, i, j] -= n
