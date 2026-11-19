"""The three ranking rules, each computed from a VoteTable.

BT               -> a score per model (Arena's weighted Bradley-Terry)
Maximal lottery  -> a probability over models (Fishburn 1984)
Robust lottery   -> a probability over models (Khalaf et al. 2026, Theorem 17)

Margins, smoothing, tie handling and group shares follow Khalaf et al.'s
released code (lmarena.ipynb), which we checked line by line:
  * margins use decided votes only:  M_ij = (w_ij - w_ji) / (n_ij + 2*eta)
  * group shares w0 count every vote, ties included
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import linprog

from .data import VoteTable

ETA = 1.0  # Laplace smoothing constant in Khalaf et al.


# --------------------------------------------------------------------------
# Margins
# --------------------------------------------------------------------------
def margin_matrix(wins: np.ndarray, eta: float = ETA, normalize: bool = True) -> np.ndarray:
    """Majority margin matrix from a (m, m) win-count matrix.

    normalize=True  : Khalaf et al.   M_ij = (w_ij - w_ji) / (n_ij + 2*eta), 0 if n_ij = 0
    normalize=False : Lanctot et al.  M_ij = w_ij - w_ji  (raw vote lead)
    """
    w = wins.astype(float)
    diff = w - w.T
    if not normalize:
        return diff
    n = w + w.T
    with np.errstate(divide="ignore", invalid="ignore"):
        M = np.where(n > 0, diff / (n + 2.0 * eta), 0.0)
    return M


def group_margins(table: VoteTable, eta: float = ETA) -> np.ndarray:
    """Stack of per-group margin matrices, shape (K, m, m)."""
    return np.stack([margin_matrix(table.wins[g], eta) for g in range(len(table.groups))])


def group_shares(table: VoteTable) -> np.ndarray:
    """w0: each group's share of all votes (ties included, as in Khalaf et al.)."""
    sizes = table.group_sizes(decided_only=False).astype(float)
    return sizes / sizes.sum()


# --------------------------------------------------------------------------
# Lotteries
# --------------------------------------------------------------------------
def _clean(p: np.ndarray, tol: float = 1e-9) -> np.ndarray:
    p = np.where(p < tol, 0.0, p)
    return p / p.sum()


def maximal_lottery(M: np.ndarray) -> tuple[np.ndarray, float]:
    """Solve  max_p min_j (p^T M)_j  over the simplex.  Returns (p, value); value is 0 in theory."""
    m = M.shape[0]
    # variables: p_1..p_m, t ; maximise t  s.t.  t - (p^T M)_j <= 0 for all j
    c = np.zeros(m + 1)
    c[-1] = -1.0
    A_ub = np.hstack([-M.T, np.ones((m, 1))])
    b_ub = np.zeros(m)
    A_eq = np.hstack([np.ones((1, m)), np.zeros((1, 1))])
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[1.0],
                  bounds=[(0, None)] * m + [(None, None)], method="highs")
    if not res.success:
        raise RuntimeError(f"maximal lottery LP failed: {res.message}")
    return _clean(res.x[:m]), float(res.x[-1])


def robust_lottery(M_stack: np.ndarray, w0: np.ndarray, rho: float) -> tuple[np.ndarray, float]:
    """Distributionally robust lottery (Khalaf et al., Theorem 17).

    max_p  min_{w : TV(w, w0) <= rho}  min_j  sum_k w_k (p^T M^(k))_j

    Variables, in order: p (m), t (1), mu (m), lam (m), gamma (m*K).
    """
    K, m, _ = M_stack.shape
    n_var = m + 1 + m + m + m * K
    ip, it, imu, ilam, igam = 0, m, m + 1, 2 * m + 1, 3 * m + 1

    def gam(a: int, k: int) -> int:
        return igam + a * K + k

    rows, rhs = [], []
    for a in range(m):
        # t - mu_a + 2 rho lam_a - sum_k w0_k gamma_ak <= 0
        r = np.zeros(n_var)
        r[it] = 1.0
        r[imu + a] = -1.0
        r[ilam + a] = 2.0 * rho
        for k in range(K):
            r[gam(a, k)] = -w0[k]
        rows.append(r); rhs.append(0.0)
        for k in range(K):
            # mu_a + gamma_ak - p^T M^(k)[:, a] <= 0
            r = np.zeros(n_var)
            r[imu + a] = 1.0
            r[gam(a, k)] = 1.0
            r[ip:ip + m] = -M_stack[k][:, a]
            rows.append(r); rhs.append(0.0)
            # gamma_ak - lam_a <= 0   and   -gamma_ak - lam_a <= 0
            r = np.zeros(n_var); r[gam(a, k)] = 1.0; r[ilam + a] = -1.0
            rows.append(r); rhs.append(0.0)
            r = np.zeros(n_var); r[gam(a, k)] = -1.0; r[ilam + a] = -1.0
            rows.append(r); rhs.append(0.0)
    c = np.zeros(n_var)
    c[it] = -1.0
    A_eq = np.zeros((1, n_var))
    A_eq[0, ip:ip + m] = 1.0
    bounds = ([(0, None)] * m + [(None, None)] + [(None, None)] * m
              + [(0, None)] * m + [(None, None)] * (m * K))
    res = linprog(c, A_ub=np.array(rows), b_ub=np.array(rhs), A_eq=A_eq, b_eq=[1.0],
                  bounds=bounds, method="highs")
    if not res.success:
        raise RuntimeError(f"robust lottery LP failed: {res.message}")
    return _clean(res.x[ip:ip + m]), float(res.x[it])


def lottery(table: VoteTable, rho: float | None = None, eta: float = ETA) -> np.ndarray:
    """Convenience wrapper.

    rho=None : maximal lottery on pooled votes (all groups merged, then margins).
    rho>=0   : robust lottery on the table's groups (per-group margins, mixed by w0).
    """
    if rho is None:
        return maximal_lottery(margin_matrix(table.wins.sum(0), eta))[0]
    return robust_lottery(group_margins(table, eta), group_shares(table), rho)[0]


def condorcet_winner(M: np.ndarray) -> int | None:
    """Index of the model with a strictly positive margin against every other model, or None."""
    m = M.shape[0]
    off = ~np.eye(m, dtype=bool)
    ok = np.all((M > 0) | ~off, axis=1)
    idx = np.flatnonzero(ok)
    return int(idx[0]) if len(idx) == 1 else None


def iterative_lotteries(M: np.ndarray, tol: float = 1e-9) -> list[list[int]]:
    """Iterative maximal lotteries (Lanctot et al. 2023): solve, remove the support, repeat.

    Returns tiers of model indices, best tier first.
    """
    remaining = list(range(M.shape[0]))
    tiers = []
    while remaining:
        sub = M[np.ix_(remaining, remaining)]
        if len(remaining) == 1:
            tiers.append(remaining[:]); break
        p, _ = maximal_lottery(sub)
        support = [remaining[i] for i in np.flatnonzero(p > tol)]
        tiers.append(support)
        remaining = [r for r in remaining if r not in support]
    return tiers


def top_k_from_tiers(tiers: list[list[int]], k: int) -> set[int]:
    """Every model in the tiers that cover the first k places."""
    out: set[int] = set()
    for tier in tiers:
        if len(out) >= k:
            break
        out |= set(tier)
    return out


# --------------------------------------------------------------------------
# Bradley-Terry
# --------------------------------------------------------------------------
def bt_weights(table: VoteTable, use_ties: bool = True) -> np.ndarray:
    """Effective win matrix for Arena's weighted BT, pooled over groups.

    Arena counts each decided vote twice and each tie as one win plus one loss.
    With use_ties=False ties are dropped and decided votes count once.
    """
    wins = table.wins.sum(0).astype(float)
    if not use_ties:
        return wins
    return 2.0 * wins + table.ties.sum(0).astype(float)


def fit_bt(W: np.ndarray, max_iter: int = 200, tol: float = 1e-10) -> np.ndarray:
    """Maximum-likelihood BT scores from an effective win matrix W (W_ij = weight of i beating j).

    Newton's method on  sum_ij W_ij log sigmoid(theta_i - theta_j),  with the mean score fixed at 0.
    """
    m = W.shape[0]
    N = W + W.T
    theta = np.zeros(m)
    for _ in range(max_iter):
        d = theta[:, None] - theta[None, :]
        s = 1.0 / (1.0 + np.exp(-d))
        grad = (W - N * s).sum(1)
        h = N * s * (1.0 - s)
        H = np.diag(h.sum(1)) - h           # negative Hessian (a graph Laplacian, singular along 1)
        step = np.linalg.lstsq(H + np.ones((m, m)) / m, grad, rcond=None)[0]
        theta = theta + step
        theta -= theta.mean()
        if np.max(np.abs(step)) < tol:
            break
    return theta


def bt_scores(table: VoteTable, use_ties: bool = True) -> np.ndarray:
    return fit_bt(bt_weights(table, use_ties))


def to_elo(theta: np.ndarray) -> np.ndarray:
    """Arena's display scale: 400 * log10-odds, centred at 1000."""
    return 400.0 * theta / np.log(10.0) + 1000.0
