"""Small hand-checkable cases for the three rules."""
import numpy as np
import pandas as pd

from votedrop.data import VoteTable
from votedrop import rules


def votes(rows):
    """rows: (model_a, model_b, n_a_wins, n_b_wins, language)"""
    out = []
    for a, b, na, nb, lang in rows:
        out += [dict(model_a=a, model_b=b, winner="model_a", language=lang)] * na
        out += [dict(model_a=a, model_b=b, winner="model_b", language=lang)] * nb
    return pd.DataFrame(out)


def test_same_votes_two_winners():
    # The slide example: A beats B 90:10, C beats A 55:45, C beats B 55:45.
    t = VoteTable.from_votes(votes([("A", "B", 90, 10, "en"), ("C", "A", 55, 45, "en"), ("C", "B", 55, 45, "en")]))
    assert t.models == ["A", "B", "C"]
    theta = rules.bt_scores(t)
    assert t.models[int(np.argmax(theta))] == "A"          # BT: most total wins
    M = rules.margin_matrix(t.wins[0], eta=0)
    assert rules.condorcet_winner(M) == 2                   # C beats everyone head to head
    p, v = rules.maximal_lottery(M)
    assert np.allclose(p, [0, 0, 1]) and abs(v) < 1e-9


def test_rock_paper_scissors_is_uniform():
    t = VoteTable.from_votes(votes([("A", "B", 60, 40, "en"), ("B", "C", 60, 40, "en"), ("C", "A", 60, 40, "en")]))
    M = rules.margin_matrix(t.wins[0], eta=0)
    assert rules.condorcet_winner(M) is None
    p, _ = rules.maximal_lottery(M)
    assert np.allclose(p, [1 / 3] * 3, atol=1e-7)


def test_robust_lottery_two_languages():
    # English 1000 votes X:Y = 60:40, Chinese 100 votes X:Y = 30:70.
    t = VoteTable.from_votes(votes([("X", "Y", 600, 400, "en"), ("X", "Y", 30, 70, "zh")]),
                             group_col="language")
    Ms, w0 = rules.group_margins(t, eta=0), rules.group_shares(t)
    p0, _ = rules.robust_lottery(Ms, w0, rho=0.0)
    p1, v1 = rules.robust_lottery(Ms, w0, rho=1.0)
    assert np.allclose(p0, [1, 0], atol=1e-7)
    assert np.allclose(p1, [1 / 3, 2 / 3], atol=1e-7)
    assert abs(v1 - (-0.4 / 3)) < 1e-7


def test_rho_zero_equals_maximal_lottery_on_mixed_margins():
    rng = np.random.default_rng(0)
    m, K = 6, 3
    wins = rng.integers(5, 60, size=(K, m, m))
    for g in range(K):
        np.fill_diagonal(wins[g], 0)
    t = VoteTable([f"m{i}" for i in range(m)], [f"g{k}" for k in range(K)], wins, np.zeros_like(wins))
    Ms, w0 = rules.group_margins(t), rules.group_shares(t)
    p_r, _ = rules.robust_lottery(Ms, w0, rho=0.0)
    p_m, _ = rules.maximal_lottery(np.einsum("k,kij->ij", w0, Ms))
    assert np.allclose(p_r, p_m, atol=1e-6)


def test_bt_recovers_known_scores():
    rng = np.random.default_rng(1)
    theta = np.array([1.0, 0.3, -0.2, -1.1])
    m, n = len(theta), 200_000
    W = np.zeros((m, m))
    for i in range(m):
        for j in range(i + 1, m):
            k = rng.binomial(n, 1 / (1 + np.exp(-(theta[i] - theta[j]))))
            W[i, j], W[j, i] = k, n - k
    est = rules.fit_bt(W)
    assert np.allclose(est, theta - theta.mean(), atol=0.02)


def test_iterative_lotteries_orders_a_chain():
    # Transitive: 0 > 1 > 2 > 3
    M = np.array([[0, .2, .2, .2], [-.2, 0, .2, .2], [-.2, -.2, 0, .2], [-.2, -.2, -.2, 0]])
    tiers = rules.iterative_lotteries(M)
    assert tiers == [[0], [1], [2], [3]]
    assert rules.top_k_from_tiers(tiers, 2) == {0, 1}


def test_robust_lottery_rho_one_matches_direct_lp():
    # At rho = 1 every mixture is allowed, so the problem is  max_p min_{k,a} (p^T M^(k))_a.
    from scipy.optimize import linprog
    rng = np.random.default_rng(3)
    m, K = 7, 4
    wins = rng.integers(3, 40, size=(K, m, m))
    for g in range(K):
        np.fill_diagonal(wins[g], 0)
    t = VoteTable([f"m{i}" for i in range(m)], [f"g{k}" for k in range(K)], wins, np.zeros_like(wins))
    Ms, w0 = rules.group_margins(t), rules.group_shares(t)
    _, v = rules.robust_lottery(Ms, w0, rho=1.0)
    A = np.vstack([np.hstack([-Ms[k].T, np.ones((m, 1))]) for k in range(K)])
    res = linprog(np.r_[np.zeros(m), -1], A_ub=A, b_ub=np.zeros(K * m),
                  A_eq=np.r_[np.ones(m), 0][None], b_eq=[1], bounds=[(0, None)] * m + [(None, None)])
    assert abs(v - res.x[-1]) < 1e-7
