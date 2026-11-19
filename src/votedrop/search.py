"""Search for a small set of votes whose removal changes a rule's top-k.

Every function returns a `DropResult` whose drops have been applied and the rule
recomputed, so each reported count is a verified upper bound on the true drop count.

BT        : AMIP (Broderick et al. 2020; Huang et al. 2026), plus a greedy check.
Lotteries : a lower bound from the Condorcet winner's leads, a greedy search,
            and a single-cell scan. Top-1 changes are confirmed to be strict
            (they hold for every optimal lottery, not just the one the solver returns).

Votes with the same (group, winner, loser) are interchangeable for these rules,
so all searches work on the counts in a `VoteTable`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict

import numpy as np
from itertools import combinations_with_replacement

from scipy.optimize import linprog
from scipy.special import expit

from . import rules
from .data import VoteTable

TOL = 1e-7


@dataclass
class DropResult:
    rule: str                       # e.g. "BT", "Maximal lottery", "Robust lottery rho=0.4"
    target: str                     # "top1" or "top5"
    method: str                     # search that produced the drops
    found: bool
    n_dropped: int | None = None
    before: list[str] = field(default_factory=list)   # top-k before
    after: list[str] = field(default_factory=list)    # top-k after
    drops: list[dict] = field(default_factory=list)   # {group, winner, loser, tie, n}
    lower_bound: int | None = None
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _drop_records(table: VoteTable, drops: dict) -> list[dict]:
    """drops: {(g, i, j, tie): n}  ->  readable records."""
    out = []
    for (g, i, j, tie), n in sorted(drops.items(), key=lambda kv: -kv[1]):
        out.append(dict(group=table.groups[g], winner=table.models[i], loser=table.models[j],
                        tie=bool(tie), n=int(n)))
    return out


def apply_drops(table: VoteTable, records: list[dict]) -> VoteTable:
    """Return a copy of `table` with the recorded votes removed."""
    t = table.copy()
    gi = {g: k for k, g in enumerate(t.groups)}
    mi = {m: k for k, m in enumerate(t.models)}
    for r in records:
        t.drop(gi[r["group"]], mi[r["winner"]], mi[r["loser"]], r["n"], tie=r["tie"])
    return t


# ==========================================================================
# Bradley-Terry
# ==========================================================================
def _bt_eff(wins: np.ndarray, ties: np.ndarray, use_ties: bool) -> np.ndarray:
    return 2.0 * wins + ties if use_ties else wins.astype(float)


def _bt_influences(wins, ties, use_ties, theta, a, b):
    """First-order change in theta_a - theta_b from dropping ONE vote of each cell.

    Returns (infl_win[i, j], infl_tie[i, j]): win cells are 'i beat j'; tie cells use i < j.
    """
    m = len(theta)
    W = _bt_eff(wins, ties, use_ties)
    N = W + W.T
    s = expit(theta[:, None] - theta[None, :])
    h = N * s * (1.0 - s)
    H = np.diag(h.sum(1)) - h
    e = np.zeros(m)
    e[a], e[b] = 1.0, -1.0
    q = np.linalg.lstsq(H + np.ones((m, m)) / m, e, rcond=None)[0]
    dq = q[:, None] - q[None, :]
    c = 2.0 if use_ties else 1.0
    infl_win = -c * s.T * dq                     # gradient of a win of i over j is c*sigma_ji*(e_i - e_j)
    infl_tie = -(s.T - s) * dq if use_ties else np.zeros_like(dq)
    return infl_win, infl_tie


def _bt_ordered_cells(wins, ties, use_ties, theta, a, b):
    """Cells whose removal lowers theta_a - theta_b, most harmful first: (infl, i, j, tie, count)."""
    infl_win, infl_tie = _bt_influences(wins, ties, use_ties, theta, a, b)
    m = len(theta)
    cells = []
    for i in range(m):
        for j in range(m):
            if i == j:
                continue
            if wins[i, j] > 0 and infl_win[i, j] < 0:
                cells.append((infl_win[i, j], i, j, False, int(wins[i, j])))
            if use_ties and i < j and ties[i, j] > 0 and infl_tie[i, j] < 0:
                cells.append((infl_tie[i, j], i, j, True, int(ties[i, j])))
    cells.sort(key=lambda c: c[0])
    return cells


def _bt_remove_first_k(wins, ties, cells, k):
    w, t = wins.copy(), ties.copy()
    drops = {}
    left = k
    for _, i, j, tie, count in cells:
        if left <= 0:
            break
        n = min(left, count)
        if tie:
            t[i, j] -= n
            t[j, i] -= n
        else:
            w[i, j] -= n
        drops[(0, i, j, tie)] = n
        left -= n
    return w, t, drops


def amip_pair(wins, ties, use_ties, theta, a, b, kmax):
    """Fewest votes, taken in AMIP order, whose removal puts b above a. Returns (k, drops) or None."""
    cells = _bt_ordered_cells(wins, ties, use_ties, theta, a, b)
    total = sum(c[4] for c in cells)
    hi = int(min(kmax, total))
    if hi < 1:
        return None

    def flipped(k):
        w, t, _ = _bt_remove_first_k(wins, ties, cells, k)
        th = rules.fit_bt(_bt_eff(w, t, use_ties), theta0=theta)
        return th[a] < th[b]

    if not flipped(hi):
        return None
    lo = 0                                   # lo never flips, hi flips
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if flipped(mid):
            hi = mid
        else:
            lo = mid
    _, _, drops = _bt_remove_first_k(wins, ties, cells, hi)
    return hi, drops


def bt_top_k(theta: np.ndarray, k: int) -> list[int]:
    return list(np.argsort(-theta)[:k])


def bt_amip(table: VoteTable, k: int = 1, use_ties: bool = True, kmax: int | None = None,
            max_pairs: int | None = None) -> DropResult:
    """AMIP robustness check of the BT top-k (Huang et al. 2026, Algorithm 1), on vote counts."""
    t = table.pooled()
    wins, ties = t.wins[0], t.ties[0]
    theta = rules.fit_bt(_bt_eff(wins, ties, use_ties))
    top = bt_top_k(theta, k)
    rest = [j for j in range(t.n_models) if j not in top]
    pairs = sorted(((theta[i] - theta[j], i, j) for i in top for j in rest))
    if max_pairs:
        pairs = pairs[:max_pairs]
    name = "BT" if use_ties else "BT (no ties)"
    best_k = (kmax if kmax is not None else t.n_votes) + 1
    best = None
    for _, i, j in pairs:
        out = amip_pair(wins, ties, use_ties, theta, i, j, best_k - 1)
        if out is not None and out[0] < best_k:
            best_k, best = out[0], out[1]
    res = DropResult(rule=name, target=f"top{k}", method="AMIP + refit", found=best is not None,
                     before=[t.models[i] for i in top])
    if best is None:
        return res
    w, tt, _ = _bt_remove_first_k(wins, ties, [], 0)
    for (g, i, j, tie), n in best.items():
        if tie:
            tt[i, j] -= n; tt[j, i] -= n
        else:
            w[i, j] -= n
    th2 = rules.fit_bt(_bt_eff(w, tt, use_ties))
    after = bt_top_k(th2, k)
    assert set(after) != set(top), "AMIP result failed verification"
    res.n_dropped, res.after = int(best_k), [t.models[i] for i in after]
    res.drops = _drop_records(t, best)
    return res


def bt_greedy(table: VoteTable, k: int = 1, use_ties: bool = True, n_challengers: int = 4,
              n_candidates: int = 20, kmax: int = 2000) -> DropResult:
    """Greedy check for BT: drop one vote at a time, re-fitting after every drop.

    At each step the `n_candidates` most harmful cells (by the current first-order
    influence) are each tried with an exact refit, and the best one is dropped.
    """
    t = table.pooled()
    wins0, ties0 = t.wins[0], t.ties[0]
    theta0 = rules.fit_bt(_bt_eff(wins0, ties0, use_ties))
    top = bt_top_k(theta0, k)
    rest = [j for j in range(t.n_models) if j not in top]
    pairs = sorted(((theta0[i] - theta0[j], i, j) for i in top for j in rest))[:n_challengers]
    name = "BT" if use_ties else "BT (no ties)"
    best_k, best = kmax + 1, None
    for _, a, b in pairs:
        wins, ties, theta = wins0.copy(), ties0.copy(), theta0.copy()
        drops: dict = {}
        steps = 0
        while theta[a] >= theta[b] and steps < best_k - 1:
            cells = _bt_ordered_cells(wins, ties, use_ties, theta, a, b)[:n_candidates]
            if not cells:
                break
            trial = []
            for _, i, j, tie, _ in cells:
                w, tt = wins.copy(), ties.copy()
                if tie:
                    tt[i, j] -= 1; tt[j, i] -= 1
                else:
                    w[i, j] -= 1
                th = rules.fit_bt(_bt_eff(w, tt, use_ties), theta0=theta)
                trial.append((th[a] - th[b], i, j, tie, w, tt, th))
            _, i, j, tie, wins, ties, theta = min(trial, key=lambda x: x[0])
            drops[(0, i, j, tie)] = drops.get((0, i, j, tie), 0) + 1
            steps += 1
        if theta[a] < theta[b] and steps < best_k:
            best_k, best = steps, (drops, theta)
    res = DropResult(rule=name, target=f"top{k}", method="greedy + refit", found=best is not None,
                     before=[t.models[i] for i in top])
    if best is not None:
        res.n_dropped = int(best_k)
        res.after = [t.models[i] for i in bt_top_k(best[1], k)]
        res.drops = _drop_records(t, best[0])
    return res


# ==========================================================================
# Lotteries
# ==========================================================================
def lottery_inputs(table: VoteTable, eta: float = rules.ETA):
    return rules.group_margins(table, eta), rules.group_shares(table)


def pure_value(M_stack: np.ndarray, w0: np.ndarray, rho: float, i: int) -> float:
    """Worst-case margin of model i played alone:  min_{w in W(w0, rho)} min_{a != i} sum_k w_k M^(k)_{ia}.

    Positive means i is a strict robust Condorcet winner, so the lottery is 100% on i.
    """
    C = np.delete(M_stack[:, i, :], i, axis=1)          # (K, m-1)
    K = C.shape[0]
    if K == 1 or rho <= 0:
        return float((w0 @ C).min())
    if rho >= 1:
        return float(C.min())
    worst = np.inf
    for col in C.T:
        w = w0.copy()
        lo = int(np.argmin(col))
        budget = rho
        for k in np.argsort(-col):                       # take mass from the best groups for i
            if k == lo or budget <= 0:
                continue
            move = min(w[k], budget)
            w[k] -= move; w[lo] += move; budget -= move
        worst = min(worst, float(w @ col))
    return worst


def strictly_not_top(M_stack: np.ndarray, w0: np.ndarray, rho: float, i: int, eps: float = 1e-9) -> bool:
    """True if in EVERY optimal lottery some other model has strictly more probability than i.

    Solves: maximise s  s.t.  p is an optimal robust lottery and  p_i - p_j >= s for all j != i.
    """
    K, m, _ = M_stack.shape
    c, A, b, A_eq, b_eq, bounds, it = rules.robust_lp(M_stack, w0, rho)
    res = linprog(c, A_ub=A, b_ub=b, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    v = res.x[it]
    n = A.shape[1]
    extra = []
    r = np.zeros(n + 1); r[it] = -1.0                     # -t <= -(v - eps)
    extra.append((r, -(v - eps)))
    for j in range(m):
        if j == i:
            continue
        r = np.zeros(n + 1); r[-1] = 1.0; r[i] = -1.0; r[j] = 1.0   # s - p_i + p_j <= 0
        extra.append((r, 0.0))
    A2 = np.vstack([np.hstack([A, np.zeros((A.shape[0], 1))])] + [e[0][None] for e in extra])
    b2 = np.concatenate([b, [e[1] for e in extra]])
    c2 = np.zeros(n + 1); c2[-1] = -1.0
    res2 = linprog(c2, A_ub=A2, b_ub=b2, A_eq=np.hstack([A_eq, np.zeros((1, 1))]), b_eq=b_eq,
                   bounds=bounds + [(None, None)], method="highs")
    return bool(res2.success and res2.x[-1] < -TOL)


def _rule_name(rho) -> str:
    return "Maximal lottery" if rho is None else f"Robust lottery rho={rho:g}"


def _prep(table: VoteTable, rho):
    """rho=None means the pooled maximal lottery: merge the groups, then treat as rho = 0."""
    if rho is None:
        return table.pooled(), 0.0
    return table.copy(), float(rho)


def condorcet_lower_bound(table: VoteTable, rho, max_n: int = 40) -> int | None:
    """Fewest votes that stop the top model from being a strict (robust) Condorcet winner.

    While the top model's worst-case margin against every opponent is positive, putting 100%
    on it is the unique lottery (Khalaf et al., Theorem 8), so no smaller set of drops can
    change the top-1. Only votes the top model won against an opponent can lower its margin
    against that opponent, so we enumerate how many such votes to drop in each group and
    recompute exactly. (Drops in other cells move the group shares by about 1/N each, three
    orders of magnitude too little to matter here.)
    Returns None if the top model is not a strict robust Condorcet winner to begin with.
    """
    t, r = _prep(table, rho)
    Ms, w0 = lottery_inputs(t)
    p, _ = rules.solve_lottery(Ms, w0, r)
    cw = int(np.argmax(p))
    if pure_value(Ms, w0, r, cw) <= 0:
        return None
    K = len(t.groups)
    for n in range(1, max_n + 1):
        for a in range(t.n_models):
            if a == cw:
                continue
            for combo in combinations_with_replacement(range(K), n):
                alloc = np.bincount(combo, minlength=K)
                if np.any(alloc > t.wins[:, cw, a]):
                    continue
                t.wins[:, cw, a] -= alloc
                Ms2, w2 = lottery_inputs(t)
                broken = pure_value(Ms2, w2, r, cw) < 0
                t.wins[:, cw, a] += alloc
                if broken:
                    return n
    return None


def lottery_one_opponent(table: VoteTable, rho, max_n: int) -> DropResult:
    """Top-1 search over drops of votes the top model won against ONE opponent, split across groups.

    Tries every opponent and every way to split n = 1, 2, ..., max_n votes over the language
    groups, and returns the smallest n that strictly changes the top-1.
    """
    t, r = _prep(table, rho)
    Ms, w0 = lottery_inputs(t)
    p, _ = rules.solve_lottery(Ms, w0, r)
    i0 = int(np.argmax(p))
    K = len(t.groups)
    res = DropResult(rule=_rule_name(rho), target="top1", method="one-opponent enumeration", found=False,
                     before=[t.models[i0]])
    for n in range(1, max_n + 1):
        for a in range(t.n_models):
            if a == i0:
                continue
            for combo in combinations_with_replacement(range(K), n):
                alloc = np.bincount(combo, minlength=K)
                if np.any(alloc > t.wins[:, i0, a]):
                    continue
                t.wins[:, i0, a] -= alloc
                Ms2, w2 = lottery_inputs(t)
                hit = False
                if pure_value(Ms2, w2, r, i0) < 0:
                    p2, _ = rules.solve_lottery(Ms2, w2, r)
                    if p2[i0] - np.delete(p2, i0).max() < -TOL and strictly_not_top(Ms2, w2, r, i0):
                        hit = True
                        res.found, res.n_dropped = True, n
                        res.after = [t.models[int(np.argmax(p2))]]
                        res.drops = _drop_records(t, {(g, i0, a, False): int(c) for g, c in enumerate(alloc) if c})
                t.wins[:, i0, a] += alloc
                if hit:
                    return res
    return res


def lottery_greedy_top1(table: VoteTable, rho, max_steps: int = 300, verbose: bool = False) -> DropResult:
    """Greedy top-1 search for a (robust) lottery.

    Each step tries dropping one vote from every non-empty cell and keeps the drop that
    (1) most reduces  p_top - max_j p_j,  ties broken by (2) the lower worst-case margin of
    the top model played alone. Criterion (2) is what makes progress while the top model
    still holds 100%: it shrinks the smallest head-to-head lead.
    """
    t, r = _prep(table, rho)
    Ms, w0 = lottery_inputs(t)
    p, _ = rules.solve_lottery(Ms, w0, r)
    i0 = int(np.argmax(p))
    was_cw = pure_value(Ms, w0, r, i0) > 0
    res = DropResult(rule=_rule_name(rho), target="top1", method="greedy + re-solve", found=False,
                     before=[t.models[i0]], lower_bound=condorcet_lower_bound(table, rho))
    drops: dict = {}
    cw_broken_at = None
    K, m = len(t.groups), t.n_models
    for step in range(1, max_steps + 1):
        best = None
        for g in range(K):
            base_g = Ms[g].copy()
            for a in range(m):
                for b in range(m):
                    if a == b or t.wins[g, a, b] <= 0:
                        continue
                    t.wins[g, a, b] -= 1
                    Ms[g] = rules.margin_matrix(t.wins[g])
                    w = rules.group_shares(t)
                    v = pure_value(Ms, w, r, i0)
                    if v > -1e-12:
                        # still a (weak) robust Condorcet winner: putting 100% on it stays optimal,
                        # so the top-1 has not strictly changed. Do not let solver tie-breaking guide us.
                        gap = float(p[i0] - np.delete(p, i0).max()) if v <= 1e-12 and not was_cw else 1.0
                    else:
                        p2, _ = rules.solve_lottery(Ms, w, r)
                        gap = float(p2[i0] - np.delete(p2, i0).max())
                    key = (round(gap, 9), v)
                    if best is None or key < best[0]:
                        best = (key, g, a, b)
                    t.wins[g, a, b] += 1
                    Ms[g] = base_g
        if best is None:
            break
        _, g, a, b = best
        t.wins[g, a, b] -= 1
        drops[(g, a, b, False)] = drops.get((g, a, b, False), 0) + 1
        Ms, w0 = lottery_inputs(t)
        p, _ = rules.solve_lottery(Ms, w0, r)
        if was_cw and cw_broken_at is None and pure_value(Ms, w0, r, i0) < 0:
            cw_broken_at = step
        gap = float(p[i0] - np.delete(p, i0).max())
        if verbose:
            print(f"  step {step}: drop {t.groups[g]} {t.models[a]} > {t.models[b]} | gap {gap:+.4f}")
        if gap < -TOL and strictly_not_top(Ms, w0, r, i0):
            res.found, res.n_dropped = True, step
            res.after = [t.models[int(np.argmax(p))]]
            break
    res.drops = _drop_records(t, drops)
    res.note = f"top model stopped being the Condorcet winner after {cw_broken_at} drops" if cw_broken_at else ""
    return res


# ---- top-k for lotteries: iterative (robust) lotteries --------------------
def lottery_tiers(M_stack: np.ndarray, w0: np.ndarray, rho: float, k: int = 5) -> list[list[int]]:
    """Iterative lotteries until the tiers cover the first k places."""
    remaining = list(range(M_stack.shape[1]))
    tiers, covered = [], 0
    while remaining and covered < k:
        if len(remaining) == 1:
            tiers.append(remaining[:]); break
        sub = M_stack[:, remaining][:, :, remaining]
        p, _ = rules.solve_lottery(sub, w0, rho)
        support = [remaining[i] for i in np.flatnonzero(p > TOL)]
        tiers.append(support)
        covered += len(support)
        remaining = [x for x in remaining if x not in support]
    return tiers


def lottery_top_set(M_stack, w0, rho, k) -> frozenset:
    if k == 1:
        p, _ = rules.solve_lottery(M_stack, w0, rho)
        return frozenset([int(np.argmax(p))])
    return frozenset(x for tier in lottery_tiers(M_stack, w0, rho, k) for x in tier)


def lottery_single_cell(table: VoteTable, rho, k: int = 5, best: int | None = None) -> DropResult:
    """Scan every cell: the fewest votes from ONE cell whose removal changes the top-k set.

    For each cell we test dropping as many votes as allowed; if that changes the set we bisect
    for the smallest such number. A drop that leaves the affected margin at exactly zero is not
    counted, because the result would then depend on the solver's tie-breaking.
    """
    t, r = _prep(table, rho)
    Ms, w0 = lottery_inputs(t)
    base = lottery_top_set(Ms, w0, r, k)
    best_n = (best if best is not None else t.n_votes) + 1
    best_cell = None
    K, m = len(t.groups), t.n_models

    def changed(g, a, b, n):
        t.wins[g, a, b] -= n
        Ms2, w2 = lottery_inputs(t)
        if k == 1:      # the second LP decides strictness, so exact ties need no special case
            out = lottery_top_set(Ms2, w2, r, 1) != base and strictly_not_top(Ms2, w2, r, next(iter(base)))
        else:
            tie_now = t.wins[g, a, b] == t.wins[g, b, a]
            out = (not tie_now) and lottery_top_set(Ms2, w2, r, k) != base
        t.wins[g, a, b] += n
        return out

    for g in range(K):
        for a in range(m):
            for b in range(m):
                count = int(t.wins[g, a, b])
                hi = min(count, best_n - 1)
                if a == b or hi < 1 or not changed(g, a, b, hi):
                    continue
                lo = 0
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    if changed(g, a, b, mid):
                        hi = mid
                    else:
                        lo = mid
                best_n, best_cell = hi, (g, a, b)
    res = DropResult(rule=_rule_name(rho), target=f"top{k}", method="single-cell scan", found=best_cell is not None,
                     before=sorted(t.models[i] for i in base))
    if best_cell is not None:
        g, a, b = best_cell
        t.wins[g, a, b] -= best_n
        Ms2, w2 = lottery_inputs(t)
        res.n_dropped = int(best_n)
        res.after = sorted(t.models[i] for i in lottery_top_set(Ms2, w2, r, k))
        res.drops = _drop_records(t, {(g, a, b, False): best_n})
    return res


# ==========================================================================
# Random-drop baseline
# ==========================================================================
def random_drop(table: VoteTable, n: int, rng: np.random.Generator) -> VoteTable:
    """Remove n votes chosen uniformly at random from all votes (ties included)."""
    K, m = len(table.groups), table.n_models
    iu = np.triu_indices(m, 1)
    tie_counts = table.ties[:, iu[0], iu[1]]              # (K, pairs)
    colors = np.concatenate([table.wins.ravel(), tie_counts.ravel()])
    take = rng.multivariate_hypergeometric(colors, n)
    t = table.copy()
    t.wins -= take[: table.wins.size].reshape(table.wins.shape)
    tt = take[table.wins.size:].reshape(tie_counts.shape)
    t.ties[:, iu[0], iu[1]] -= tt
    t.ties[:, iu[1], iu[0]] -= tt
    return t


def top1(table: VoteTable, rule: str, rho=None) -> int:
    """Index of the top model under 'bt', 'bt_no_ties' or 'lottery' (rho=None means pooled maximal lottery)."""
    if rule == "bt":
        return int(np.argmax(rules.bt_scores(table)))
    if rule == "bt_no_ties":
        return int(np.argmax(rules.bt_scores(table, use_ties=False)))
    t, r = _prep(table, rho)
    Ms, w0 = lottery_inputs(t)
    return int(np.argmax(rules.solve_lottery(Ms, w0, r)[0]))


# ==========================================================================
# Exhaustive checks for very small drop counts
# ==========================================================================
def lottery_one_vote(table: VoteTable, rho, k: int = 1) -> dict | None:
    """Try every single decided vote. Returns the first one whose removal changes the top-k, else None.

    A negative answer proves that the drop count is at least 2. (Tie votes do not enter the
    margins; they only move the group shares by about 1/N, so they are not tried.)
    """
    t, r = _prep(table, rho)
    Ms, w0 = lottery_inputs(t)
    base = lottery_top_set(Ms, w0, r, k)
    for g in range(len(t.groups)):
        for a in range(t.n_models):
            for b in range(t.n_models):
                if a == b or t.wins[g, a, b] <= 0:
                    continue
                t.wins[g, a, b] -= 1
                Ms2, w2 = lottery_inputs(t)
                if k == 1:
                    # Judge strictness with the second LP for EVERY vote. A cheap pre-filter on the
                    # solver's own answer could miss a change the solver happened not to show.
                    hit = strictly_not_top(Ms2, w2, r, next(iter(base)))
                else:
                    tie_now = t.wins[g, a, b] == t.wins[g, b, a]
                    hit = (not tie_now) and lottery_top_set(Ms2, w2, r, k) != base
                t.wins[g, a, b] += 1
                if hit:
                    return dict(group=t.groups[g], winner=t.models[a], loser=t.models[b], tie=False, n=1)
    return None


def bt_exhaustive(table: VoteTable, k: int = 1, use_ties: bool = True, max_n: int = 2) -> int | None:
    """Try every set of up to `max_n` votes for BT. Returns the smallest size that changes the top-k, else None.

    A None answer proves that the BT drop count exceeds `max_n`.
    """
    t = table.pooled()
    wins, ties = t.wins[0], t.ties[0]
    theta = rules.fit_bt(_bt_eff(wins, ties, use_ties))
    top = set(bt_top_k(theta, k))
    m = t.n_models
    cells = [(i, j, False) for i in range(m) for j in range(m) if i != j and wins[i, j] > 0]
    if use_ties:
        cells += [(i, j, True) for i in range(m) for j in range(i + 1, m) if ties[i, j] > 0]

    def take(w, tt, c):
        i, j, tie = c
        if tie:
            if tt[i, j] < 1:
                return False
            tt[i, j] -= 1; tt[j, i] -= 1
        else:
            if w[i, j] < 1:
                return False
            w[i, j] -= 1
        return True

    def changed(combo):
        w, tt = wins.copy(), ties.copy()
        if not all(take(w, tt, c) for c in combo):
            return False
        th = rules.fit_bt(_bt_eff(w, tt, use_ties), theta0=theta, max_iter=20, tol=1e-9)
        return set(bt_top_k(th, k)) != top

    for n in range(1, max_n + 1):
        for combo in combinations_with_replacement(cells, n):
            if changed(combo):
                return n
    return None
