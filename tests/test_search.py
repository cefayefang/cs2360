"""Hand-checkable cases for the drop searches."""
import numpy as np
import pandas as pd

from votedrop.data import VoteTable
from votedrop import rules, search


def votes(rows):
    out = []
    for a, b, na, nb, lang in rows:
        out += [dict(model_a=a, model_b=b, winner="model_a", language=lang)] * na
        out += [dict(model_a=a, model_b=b, winner="model_b", language=lang)] * nb
    return pd.DataFrame(out)


def slide_example():
    return VoteTable.from_votes(votes([("A", "B", 90, 10, "en"), ("C", "A", 55, 45, "en"), ("C", "B", 55, 45, "en")]))


def test_maximal_lottery_needs_lead_plus_one():
    # C leads A by 10 votes and B by 10 votes. Ten drops only tie C with A; the 11th puts A ahead,
    # and A then beats both B and C, so A is the new Condorcet winner.
    t = slide_example()
    assert search.condorcet_lower_bound(t, None) == 11
    for res in (search.lottery_greedy_top1(t, None), search.lottery_single_cell(t, None, k=1)):
        assert res.found and res.n_dropped == 11
        assert res.before == ["C"] and res.after == ["A"]
        assert res.drops == [dict(group="all", winner="C", loser="A", tie=False, n=11)]


def test_bt_amip_and_greedy_flip_and_verify():
    t = slide_example()
    amip, greedy = search.bt_amip(t, k=1), search.bt_greedy(t, k=1)
    assert amip.found and greedy.found and amip.before == ["A"]
    assert greedy.n_dropped <= amip.n_dropped
    after = search.apply_drops(t.pooled(), amip.drops)
    assert t.models[int(np.argmax(rules.bt_scores(after)))] != "A"


def test_exhaustive_agrees_on_a_tiny_case():
    # A beats B 3:2 with a few ties: one vote is enough to tie or flip the BT order.
    df = votes([("A", "B", 3, 2, "en")])
    t = VoteTable.from_votes(df)
    assert search.bt_amip(t, k=1, use_ties=False).n_dropped == search.bt_exhaustive(t, k=1, use_ties=False, max_n=3)


def test_strict_check_rejects_exact_ties():
    # A and B tied head to head and both beat C: every mix of A and B is optimal, so A is still weakly top.
    M = np.array([[0, 0, .2], [0, 0, .2], [-.2, -.2, 0]])[None]
    assert not search.strictly_not_top(M, np.array([1.0]), 0.0, 0)
    M2 = np.array([[0, -.1, .2], [.1, 0, .2], [-.2, -.2, 0]])[None]
    assert search.strictly_not_top(M2, np.array([1.0]), 0.0, 0)


def test_small_group_gives_leverage_under_rho_one():
    # X leads 60:40 in English and 12:8 in Chinese. Pooled, X leads by 24 votes, so 25 drops are needed.
    # With rho = 1 the Chinese group counts in full: 5 drops there end X's Condorcet status (7:8),
    # but the lottery then mixes X and Y, and X stays ahead until 7 drops (5:8).
    t = VoteTable.from_votes(votes([("X", "Y", 60, 40, "en"), ("X", "Y", 12, 8, "zh")]), group_col="language")
    assert search.condorcet_lower_bound(t, None) == 25
    assert search.condorcet_lower_bound(t, 1.0) == 5
    r = search.lottery_one_opponent(t, 1.0, max_n=8)
    assert r.found and r.n_dropped == 7 and r.drops[0]["group"] == "zh"


def test_random_drop_removes_exactly_n_votes():
    t = slide_example()
    t2 = search.random_drop(t, 25, np.random.default_rng(0))
    assert t2.n_votes == t.n_votes - 25 and (t2.wins >= 0).all()
