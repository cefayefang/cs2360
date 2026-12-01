"""The two ranking rules, each computed from a VoteTable.

Bradley-Terry (BT)  -> one score per model; the highest score is the leader.
Maximal lottery     -> probabilities over models; the model with the highest
                       probability is the leader.

A maximal lottery need not be unique, so every lottery question here is asked
about ALL optimal lotteries, never about the one a solver happens to return.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import linprog
from scipy.sparse.csgraph import connected_components
from scipy.special import expit

from .data import VoteTable

TOL = 1e-7


# --------------------------------------------------------------------------
# Maximal lottery
# --------------------------------------------------------------------------
def margin_matrix(wins: np.ndarray) -> np.ndarray:
    """M[i, j] = (w_ij - w_ji) / (w_ij + w_ji + 2).

    Only votes that picked a winner enter. The +2 is Laplace smoothing (one
    virtual win each way), as in Khalaf et al. A pair with no decided vote gets 0.
    """
    w = wins.astype(float)
    return (w - w.T) / (w + w.T + 2.0)


def _face_lp(M: np.ndarray, c: np.ndarray, extra_A: np.ndarray | None = None):
    """Minimise c.x over the optimal lotteries {p >= 0, sum p = 1, p^T M >= 0}.

    `extra_A` adds rows  extra_A @ x <= 0  and may use one extra free variable
    placed after p (then c and extra_A have m + 1 columns).
    """
    m = M.shape[0]
    n = len(c)
    A = np.zeros((m, n))
    A[:, :m] = -M.T
    if extra_A is not None:
        A = np.vstack([A, extra_A])
    A_eq = np.zeros((1, n))
    A_eq[0, :m] = 1.0
    bounds = [(0, None)] * m + [(None, None)] * (n - m)
    res = linprog(c, A_ub=A, b_ub=np.zeros(len(A)), A_eq=A_eq, b_eq=[1.0], bounds=bounds, method="highs")
    if not res.success:
        raise RuntimeError(f"lottery LP failed: {res.message}")
    return res


def maximal_lottery(M: np.ndarray) -> np.ndarray:
    """One optimal lottery (the solver's choice). Use the functions below for claims about all of them."""
    p = _face_lp(M, np.zeros(M.shape[0])).x
    p = np.where(p < 1e-9, 0.0, p)
    return p / p.sum()


def weight_range(M: np.ndarray, i: int) -> tuple[float, float]:
    """Smallest and largest probability model i receives across all optimal lotteries."""
    e = np.zeros(M.shape[0])
    e[i] = 1.0
    return float(_face_lp(M, e).fun), float(-_face_lp(M, -e).fun)


def bipartisan_set(M: np.ndarray) -> list[int]:
    """Models with positive probability in at least one optimal lottery (Khalaf et al., Def. 3)."""
    return [i for i in range(M.shape[0]) if weight_range(M, i)[1] > TOL]


def best_lead(M: np.ndarray, i: int, return_lottery: bool = False):
    """max over optimal lotteries of  p_i - max_{j != i} p_j.

    >= 0 : some optimal lottery puts i first (alone or tied).
    <  0 : in EVERY optimal lottery another model has strictly more probability.
    """
    m = M.shape[0]
    c = np.zeros(m + 1)
    c[-1] = -1.0                                   # maximise s
    rows = np.zeros((m - 1, m + 1))                # s - p_i + p_j <= 0
    others = [j for j in range(m) if j != i]
    rows[np.arange(m - 1), others] = 1.0
    rows[:, i] = -1.0
    rows[:, -1] = 1.0
    res = _face_lp(M, c, rows)
    return (float(-res.fun), res.x[:m]) if return_lottery else float(-res.fun)


def possible_leaders(M: np.ndarray) -> list[int]:
    """Models that are first (alone or tied) in at least one optimal lottery."""
    cw = condorcet_winner(M)
    if cw is not None:
        return [cw]
    return [i for i in range(M.shape[0]) if best_lead(M, i) >= -TOL]


def condorcet_winner(M: np.ndarray) -> int | None:
    """The model with a strictly positive margin against every other model, or None."""
    off = ~np.eye(M.shape[0], dtype=bool)
    idx = np.flatnonzero(np.all((M > 0) | ~off, axis=1))
    return int(idx[0]) if len(idx) == 1 else None


# --------------------------------------------------------------------------
# Bradley-Terry
# --------------------------------------------------------------------------
def bt_weights(wins: np.ndarray, ties: np.ndarray) -> np.ndarray:
    """Arena's weighted BT: a decided vote counts 2 for the winner, a tie counts 1 each way."""
    return 2.0 * wins + ties


def bt_connected(W: np.ndarray) -> bool:
    """Finite BT scores exist only if every model can reach every other along 'beat' edges."""
    return connected_components(W > 0, directed=True, connection="strong")[0] == 1


def fit_bt(W: np.ndarray, theta0: np.ndarray | None = None, max_iter: int = 200, tol: float = 1e-10) -> np.ndarray:
    """Maximum-likelihood BT scores from W (W[i, j] = weight of i beating j), mean fixed at 0.

    Newton's method on  sum_ij W_ij log sigmoid(theta_i - theta_j).
    """
    m = W.shape[0]
    N = W + W.T
    theta = np.zeros(m) if theta0 is None else theta0.astype(float).copy()
    for _ in range(max_iter):
        s = expit(theta[:, None] - theta[None, :])
        grad = (W - N * s).sum(1)
        h = N * s * (1.0 - s)
        H = np.diag(h.sum(1)) - h           # negative Hessian (a graph Laplacian, singular along 1)
        step = np.linalg.lstsq(H + np.ones((m, m)) / m, grad, rcond=None)[0]
        theta = theta + step
        theta -= theta.mean()
        if np.max(np.abs(step)) < tol:
            break
    return theta


def bt_scores(table: VoteTable) -> np.ndarray | None:
    """BT scores, or None when the votes do not pin down finite scores."""
    W = bt_weights(table.wins, table.ties)
    if not bt_connected(W):
        return None
    theta = fit_bt(W)
    grad = (W - (W + W.T) * expit(theta[:, None] - theta[None, :])).sum(1)
    if not np.all(np.isfinite(theta)) or np.max(np.abs(grad)) > 1e-6:
        raise RuntimeError("BT fit did not converge")
    return theta


def to_elo(theta: np.ndarray) -> np.ndarray:
    """Arena's display scale: 400 * log10-odds, centred at 1000."""
    return 400.0 * theta / np.log(10.0) + 1000.0
