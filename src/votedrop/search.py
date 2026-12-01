"""Find a small set of votes whose removal changes a rule's outcome.

Every reported count comes from votes that were actually removed and the rule
recomputed, so it is a verified UPPER bound on the fewest votes needed. A count
is called exact only when a proved LOWER bound equals it.

BT       : AMIP (Broderick et al. 2020; Huang et al. 2026) picks the votes, a refit confirms.
Lottery  : a lower bound from the leader's smallest head-to-head lead; a witness from
           deletions inside one matchup; then an exhaustive check, one extra deletion
           at a time, that finds the smallest set or proves none exists at that size.

Each result is a plain dict:
    status   'verified' | 'no verified witness' | 'ambiguous baseline' | 'disconnected' | 'tied baseline'
    before   leader(s) or top-k set before deletion
    after    the same after deletion (verified results only)
    lower    proved lower bound (None if we have none)
    upper    verified number of deleted votes (None if no witness was found)
    exact    lower == upper
    drops    [{winner, loser, tie, n}, ...]
"""

from __future__ import annotations

import numpy as np
from scipy.special import expit

from . import rules
from .data import VoteTable
from .rules import TOL


def _result(status: str, before: list[str], **kw) -> dict:
    out = dict(status=status, before=before, after=None, lower=None, upper=None, exact=False,
               method=None, drops=[])
    out.update(kw)
    out["exact"] = out["upper"] is not None and out["upper"] == out["lower"]
    return out


def _records(table: VoteTable, drops: dict) -> list[dict]:
    """{(i, j, tie): n} -> readable records, largest first."""
    return [dict(winner=table.models[i], loser=table.models[j], tie=bool(tie), n=int(n))
            for (i, j, tie), n in sorted(drops.items(), key=lambda kv: -kv[1])]


# ==========================================================================
# Bradley-Terry: AMIP
# ==========================================================================
def _bt_influences(wins, ties, theta, a, b):
    """First-order change in theta_a - theta_b from dropping ONE vote of each kind.

    Returns (infl_win[i, j], infl_tie[i, j]); win cells are 'i beat j'.
    """
    m = len(theta)
    W = rules.bt_weights(wins, ties)
    N = W + W.T
    s = expit(theta[:, None] - theta[None, :])
    h = N * s * (1.0 - s)
    H = np.diag(h.sum(1)) - h
    e = np.zeros(m)
    e[a], e[b] = 1.0, -1.0
    q = np.linalg.lstsq(H + np.ones((m, m)) / m, e, rcond=None)[0]
    dq = q[:, None] - q[None, :]
    infl_win = -2.0 * s.T * dq          # a win of i over j has gradient 2 * sigma_ji * (e_i - e_j)
    infl_tie = -(s.T - s) * dq
    return infl_win, infl_tie


def _bt_ordered_cells(wins, ties, theta, a, b):
    """Cells whose removal lowers theta_a - theta_b, most harmful first: (influence, i, j, tie, count)."""
    infl_win, infl_tie = _bt_influences(wins, ties, theta, a, b)
    m = len(theta)
    cells = []
    for i in range(m):
        for j in range(m):
            if i == j:
                continue
            if wins[i, j] > 0 and infl_win[i, j] < 0:
                cells.append((infl_win[i, j], i, j, False, int(wins[i, j])))
            if i < j and ties[i, j] > 0 and infl_tie[i, j] < 0:
                cells.append((infl_tie[i, j], i, j, True, int(ties[i, j])))
    cells.sort(key=lambda c: c[0])
    return cells


def _bt_remove_first_k(wins, ties, cells, k):
    w, t = wins.copy(), ties.copy()
    drops, left = {}, k
    for _, i, j, tie, count in cells:
        if left <= 0:
            break
        n = min(left, count)
        if tie:
            t[i, j] -= n
            t[j, i] -= n
        else:
            w[i, j] -= n
        drops[(i, j, tie)] = n
        left -= n
    return w, t, drops


def _amip_pair(wins, ties, theta, a, b, kmax):
    """Fewest votes, taken in AMIP order, whose removal puts b strictly above a. (k, drops) or None."""
    cells = _bt_ordered_cells(wins, ties, theta, a, b)
    hi = int(min(kmax, sum(c[4] for c in cells)))
    if hi < 1:
        return None

    def flipped(k):
        w, t, _ = _bt_remove_first_k(wins, ties, cells, k)
        th = rules.fit_bt(rules.bt_weights(w, t), theta0=theta)
        return th[b] > th[a] + TOL

    if not flipped(hi):
        return None
    lo = 0                                   # lo does not flip, hi flips
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if flipped(mid):
            hi = mid
        else:
            lo = mid
    return hi, _bt_remove_first_k(wins, ties, cells, hi)[2]


def bt_change(table: VoteTable, k: int = 1) -> dict:
    """Votes whose removal changes the BT top-k set (k = 1: the leader is strictly overtaken).

    For every (model in the top-k, model outside) pair, AMIP orders the votes by their
    estimated effect on the score gap; we remove the first n, refit, and bisect on n.
    The smallest verified n over all pairs is returned. It is an upper bound.
    """
    wins, ties = table.wins, table.ties
    theta = rules.bt_scores(table)
    if theta is None:
        return _result("disconnected", [])
    order = np.argsort(-theta)
    top, rest = list(order[:k]), list(order[k:])
    before = [table.models[i] for i in top]
    if theta[order[k - 1]] - theta[order[k]] <= TOL:
        return _result("tied baseline", before)
    pairs = sorted((theta[i] - theta[j], i, j) for i in top for j in rest)
    best_n, best = table.n_votes + 1, None
    for _, i, j in pairs:
        found = _amip_pair(wins, ties, theta, i, j, best_n - 1)
        if found is not None and found[0] < best_n:
            best_n, best = found
    if best is None:
        return _result("no verified witness", before, method="AMIP + refit")
    drops = _records(table, best)
    after = rules.bt_scores(table.without(drops))
    if after is None or after[rest].max() <= after[top].min() + TOL:
        return _result("no verified witness", before, method="AMIP + refit")
    return _result("verified", before, upper=int(best_n), drops=drops, method="AMIP + refit",
                   after=[table.models[i] for i in np.argsort(-after)[:k]])


# ==========================================================================
# Maximal lottery: the leader is strictly displaced
# ==========================================================================
def _displaced(wins: np.ndarray, i: int) -> bool:
    """True if model i cannot be first, even tied, in any optimal lottery of these votes."""
    M = rules.margin_matrix(wins)
    if np.delete(M[i], i).min() >= 0:       # i loses to nobody, so 100% on i is still optimal
        return False
    return rules.best_lead(M, i) < -TOL


def _fewest_in_cell(wins: np.ndarray, i: int, a: int, b: int, first: int, cap: int) -> int | None:
    """Fewest votes 'a beat b' (at least `first`, at most `cap`) whose removal displaces i.

    Tests `first`, then the largest allowed number, then bisects between them.
    """
    cap = min(cap, int(wins[a, b]))
    if first > cap:
        return None

    def hit(n):
        wins[a, b] -= n
        out = _displaced(wins, i)
        wins[a, b] += n
        return out

    if hit(first):
        return first
    if cap == first or not hit(cap):
        return None
    lo, hi = first, cap
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if hit(mid):
            hi = mid
        else:
            lo = mid
    return hi


def _greedy(wins: np.ndarray, i: int, max_steps: int) -> dict | None:
    """Remove one vote at a time, each time the vote that most hurts leader i.

    A vote is scored by (1) the leader's best achievable probability lead after removing it,
    then (2) the leader's worst head-to-head margin, which is what moves while the leader
    still loses to nobody. Returns {(a, b, False): n} once i is displaced, else None.
    """
    w = wins.copy()
    m = len(w)
    drops: dict = {}
    for _ in range(max_steps):
        best = None
        for a in range(m):
            for b in range(m):
                if a == b or w[a, b] <= 0:
                    continue
                w[a, b] -= 1
                M = rules.margin_matrix(w)
                worst = np.delete(M[i], i).min()
                lead = 1.0 if worst >= 0 else rules.best_lead(M, i)
                key = (round(lead, 9), worst)
                if best is None or key < best[0]:
                    best = (key, a, b)
                w[a, b] += 1
        if best is None:
            return None
        (lead, _), a, b = best
        w[a, b] -= 1
        drops[(a, b, False)] = drops.get((a, b, False), 0) + 1
        if lead < -TOL:
            return drops
    return None


def _smaller_witness(wins: np.ndarray, i: int, budget: int, max_nodes: int = 5000):
    """Exhaustive check: can ANY set of at most `budget` deletions displace leader i?

    Returns a deletion set {(a, b, False): n} if one exists, None if provably none does,
    and "gave up" if the search grew past `max_nodes`.

    Why this is exhaustive. Take the current votes and one optimal lottery p in which i is
    first. p stays optimal, with i first, unless some constraint  sum_a p_a M[a, b] >= 0
    breaks. Only deleting votes 'a beat b' with p_a > 0 lowers that sum. So every displacing
    set must contain such a vote, for a column b that the remaining budget can push below 0.
    We branch on exactly those votes and repeat from the new votes.
    """
    m = len(wins)
    seen: set = set()

    def witness(M):
        if np.delete(M[i], i).min() >= 0:
            p = np.zeros(m)
            p[i] = 1.0
            return p
        lead, p = rules.best_lead(M, i, return_lottery=True)
        return p if lead >= -TOL else None

    def visit(w, drops, left):
        key = tuple(sorted(drops.items()))
        if key in seen:
            return None
        seen.add(key)
        if len(seen) > max_nodes:
            raise OverflowError
        M = rules.margin_matrix(w)
        p = witness(M)
        if p is None:
            return dict(drops)
        if left == 0:
            return None
        support = np.flatnonzero(p > 1e-9)
        slack = p @ M
        for b in range(m):
            cells, reach = [], 0.0          # reach: the most these deletions could lower column b
            for a in support:
                if a == b or w[a, b] <= 0:
                    continue
                k = min(left, int(w[a, b]))
                reach += p[a] * (M[a, b] - (w[a, b] - k - w[b, a]) / (w[a, b] - k + w[b, a] + 2.0))
                cells.append(a)
            if reach <= slack[b] + 1e-9:
                continue
            for a in cells:
                w[a, b] -= 1
                drops[(a, b, False)] = drops.get((a, b, False), 0) + 1
                found = visit(w, drops, left - 1)
                w[a, b] += 1
                drops[(a, b, False)] -= 1
                if drops[(a, b, False)] == 0:
                    del drops[(a, b, False)]
                if found is not None:
                    return found
        return None

    try:
        return visit(wins.copy(), {}, budget)
    except OverflowError:
        return "gave up"


def lottery_change(table: VoteTable, max_greedy_steps: int = 60) -> dict:
    """Votes whose removal strictly displaces the maximal-lottery leader.

    Lower bound. If the leader beats every other model head to head and its smallest
    lead is d votes, then after any d deletions it still loses to nobody, so putting
    100% on it is still optimal. At least d + 1 deletions are needed.

    Witnesses. (1) Delete the leader's wins against one opponent. (2) If the leader
    did not start as a Condorcet winner, also try every other single matchup cell.

    Closing the gap. If the witness is above the lower bound, an exhaustive check asks,
    for one more allowed deletion at a time, whether any set of that size works. Each "no"
    raises the lower bound by one; the first "yes" is the exact minimum. If the check
    grows too large it stops, a greedy search looks for a better witness, and the count
    is reported as a range.
    """
    wins = table.wins.copy()
    m = table.n_models
    M = rules.margin_matrix(wins)
    leaders = rules.possible_leaders(M)
    before = [table.models[i] for i in leaders]
    if len(leaders) != 1:
        return _result("ambiguous baseline", before)
    i = leaders[0]
    leads = wins[i] - wins[:, i]
    started_cw = rules.condorcet_winner(M) == i
    lower = int(np.delete(leads, i).min()) + 1 if started_cw else 1

    best_n, best, method = table.n_decided + 1, None, None
    for j in sorted((j for j in range(m) if j != i), key=lambda j: leads[j]):
        first = max(int(leads[j]) + 1, 1)   # the leader must at least fall behind j
        n = _fewest_in_cell(wins, i, i, j, first, best_n - 1)
        if n is not None:
            best_n, best, method = n, {(i, j, False): n}, "one matchup"
        if best_n == lower:
            break
    if not started_cw and best_n > lower:
        for a in range(m):
            for b in range(m):
                if a in (b, i):
                    continue
                n = _fewest_in_cell(wins, i, a, b, 1, best_n - 1)
                if n is not None:
                    best_n, best, method = n, {(a, b, False): n}, "one matchup"
    one_matchup = None if best is None else _records(table, best)   # kept for comparison in the report
    # Close the gap: allow one more deletion at a time until some set works.
    gave_up = False
    while best_n > lower and not gave_up:
        found = _smaller_witness(wins, i, lower)
        if found == "gave up":
            gave_up = True
        elif found is None:
            lower += 1                      # proved: no set of that size works
        else:
            best_n, best, method = sum(found.values()), found, "exhaustive"
    if gave_up and best_n > lower:
        found = _greedy(wins, i, min(best_n - 1, max_greedy_steps))
        if found is not None:
            best_n, best, method = sum(found.values()), found, "greedy"
    if best is None:
        return _result("no verified witness", before, lower=lower)
    drops = _records(table, best)
    after = rules.margin_matrix(table.without(drops).wins)
    assert rules.best_lead(after, i) < -TOL, "lottery witness failed verification"
    return _result("verified", before, lower=lower, upper=int(best_n), drops=drops, method=method,
                   after=[table.models[x] for x in rules.possible_leaders(after)], one_matchup=one_matchup)


# ==========================================================================
# Maximal lottery: the bipartisan set changes
# ==========================================================================
def bipartisan_change(table: VoteTable) -> dict:
    """Votes whose removal changes the bipartisan set, starting from a Condorcet winner.

    With a Condorcet winner the set is that one model. Fewer than d deletions (d = its
    smallest head-to-head lead) leave it a Condorcet winner, so the set cannot change.
    Deleting d of its wins against a closest opponent ties that matchup; we then check
    by LP that the opponent can receive positive probability.
    """
    wins = table.wins
    M = rules.margin_matrix(wins)
    cw = rules.condorcet_winner(M)
    before = [table.models[i] for i in rules.bipartisan_set(M)]
    if cw is None:
        return _result("no Condorcet winner at baseline", before)
    leads = wins[cw] - wins[:, cw]
    d = int(np.delete(leads, cw).min())
    for j in np.flatnonzero(leads == d):
        if j == cw:
            continue
        drops = _records(table, {(cw, int(j), False): d})
        after = rules.bipartisan_set(rules.margin_matrix(table.without(drops).wins))
        if set(after) != {cw}:
            return _result("verified", before, lower=d, upper=d, drops=drops, method="tie the closest matchup",
                           after=[table.models[x] for x in after])
    return _result("no verified witness", before, lower=d)
