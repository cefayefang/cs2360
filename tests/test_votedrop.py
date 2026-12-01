"""Small hand-checkable cases, plus brute-force checks of the searches."""
from itertools import combinations_with_replacement

import numpy as np
import pandas as pd
import pytest

from votedrop import rules, search
from votedrop.data import VoteTable, coverage_cohort


def table(wins, ties=None, names=None):
    wins = np.array(wins)
    ties = np.zeros_like(wins) if ties is None else np.array(ties)
    return VoteTable(names or [chr(65 + k) for k in range(len(wins))], wins, ties)


# ---- data -----------------------------------------------------------------
def test_cohort_counts_ties_as_comparisons_and_breaks_size_ties_by_votes():
    rows = [("A", "B", "model_a"), ("A", "C", "tie"), ("B", "C", "both_bad"),
            ("A", "D", "model_a"), ("B", "D", "model_b"), ("A", "D", "tie")]
    df = pd.DataFrame(rows, columns=["model_a", "model_b", "winner"])
    cohort = coverage_cohort(df)                 # C and D never met: {A,B,C} or {A,B,D}
    assert cohort["n_largest_sets"] == 2
    assert cohort["models"] == ["A", "B", "D"]   # 4 votes inside, against 3 for {A,B,C}
    assert cohort["n_votes"] == 4 and cohort["n_ties"] == 1


def test_votes_outside_the_model_list_are_ignored():
    df = pd.DataFrame([("A", "B", "model_a"), ("A", "C", "model_b")], columns=["model_a", "model_b", "winner"])
    assert VoteTable.from_votes(df, ["A", "B"]).n_votes == 1


# ---- rules ----------------------------------------------------------------
def test_margin_ignores_ties_and_smooths():
    assert rules.margin_matrix(np.array([[0, 6], [2, 0]]))[0, 1] == pytest.approx(0.4)
    assert rules.margin_matrix(np.array([[0, 0], [0, 0]]))[0, 1] == 0


def test_condorcet_winner_gets_everything():
    M = rules.margin_matrix(np.array([[0, 5, 5], [3, 0, 5], [3, 3, 0]]))
    assert rules.condorcet_winner(M) == 0
    assert rules.maximal_lottery(M) == pytest.approx([1, 0, 0])
    assert rules.bipartisan_set(M) == [0] and rules.possible_leaders(M) == [0]


def test_symmetric_cycle_is_one_third_each():
    M = rules.margin_matrix(np.array([[0, 5, 3], [3, 0, 5], [5, 3, 0]]))
    assert rules.condorcet_winner(M) is None
    assert rules.maximal_lottery(M) == pytest.approx([1 / 3] * 3)
    assert rules.possible_leaders(M) == [0, 1, 2]


def test_an_even_matchup_has_many_optimal_lotteries():
    M = np.zeros((2, 2))
    assert rules.possible_leaders(M) == [0, 1]
    assert rules.weight_range(M, 0) == pytest.approx((0, 1))


def test_bt_two_models_matches_the_win_share():
    t = table([[0, 6], [2, 0]], [[0, 2], [2, 0]])       # 6 wins, 2 losses, 2 ties -> 7 : 3
    theta = rules.bt_scores(t)
    assert 1 / (1 + np.exp(theta[1] - theta[0])) == pytest.approx(0.7)


def test_bt_reports_disconnected_votes():
    assert rules.bt_scores(table([[0, 3], [0, 0]])) is None    # B never beat A


# ---- searches -------------------------------------------------------------
def test_two_models_set_changes_at_the_tie_and_leader_falls_one_vote_later():
    t = table([[0, 4], [2, 0]])
    assert search.bipartisan_change(t)["upper"] == 2
    r = search.lottery_change(t)
    assert (r["lower"], r["upper"], r["exact"]) == (3, 3, True)
    assert r["after"] == ["B"]


def brute_force_lottery(t, leader, max_n):
    cells = [(a, b) for a in range(t.n_models) for b in range(t.n_models) if a != b]
    for n in range(1, max_n + 1):
        for combo in combinations_with_replacement(cells, n):
            w = t.wins.copy()
            for a, b in combo:
                w[a, b] -= 1
            if w.min() >= 0 and search._displaced(w, leader):
                return n
    return None


@pytest.mark.parametrize("seed", range(6))
def test_lottery_count_matches_brute_force(seed):
    rng = np.random.default_rng(seed)
    wins = rng.integers(1, 5, size=(4, 4))
    np.fill_diagonal(wins, 0)
    t = table(wins)
    r = search.lottery_change(t)
    if r["status"] == "ambiguous baseline":
        return
    leader = t.models.index(r["before"][0])
    truth = brute_force_lottery(t, leader, 5)
    if truth is not None:
        assert r["exact"] and r["upper"] == truth
    else:
        assert r["upper"] is None or r["upper"] > 5


def test_bt_witness_really_changes_the_leader():
    rng = np.random.default_rng(1)
    wins = rng.integers(5, 30, size=(5, 5))
    np.fill_diagonal(wins, 0)
    ties = rng.integers(0, 5, size=(5, 5))
    ties = ties + ties.T
    np.fill_diagonal(ties, 0)
    t = table(wins, ties)
    r = search.bt_change(t)
    assert r["status"] == "verified" and sum(d["n"] for d in r["drops"]) == r["upper"]
    before = np.argmax(rules.bt_scores(t))
    after = rules.bt_scores(t.without(r["drops"]))
    assert np.argmax(after) != before and t.models[np.argmax(after)] == r["after"][0]


def test_bt_top5_is_about_membership():
    rng = np.random.default_rng(2)
    wins = rng.integers(5, 30, size=(8, 8))
    np.fill_diagonal(wins, 0)
    t = table(wins)
    r = search.bt_change(t, k=5)
    assert r["status"] == "verified" and set(r["after"]) != set(r["before"])


@pytest.mark.parametrize("seed", range(4))
def test_exhaustive_check_agrees_with_brute_force(seed):
    rng = np.random.default_rng(100 + seed)
    wins = rng.integers(0, 4, size=(5, 5))
    np.fill_diagonal(wins, 0)
    for leader in range(5):
        if search._displaced(wins, leader):
            continue
        t = table(wins)
        truth = brute_force_lottery(t, leader, 3)
        for budget in (1, 2, 3):
            found = search._smaller_witness(wins, leader, budget)
            assert (found is not None) == (truth is not None and truth <= budget)
            if found is not None:
                w = wins.copy()
                for (a, b, _), n in found.items():
                    w[a, b] -= n
                assert sum(found.values()) <= budget and search._displaced(w, leader)
