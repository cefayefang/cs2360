"""Numeric checks of the three propositions in results.md, and of the bootstrap helpers."""
import numpy as np
import pandas as pd

from votedrop import bootstrap, rules, search
from votedrop.data import KHALAF_LANGUAGES, KHALAF_MODELS, VoteTable


def two_language_table():
    # C beats A and B in English by a wide lead, and only narrowly in the small Chinese group.
    rows = []
    for a, b, na, nb, lang in [("C", "A", 60, 40, "en"), ("C", "B", 70, 30, "en"), ("A", "B", 50, 50, "en"),
                               ("C", "A", 4, 2, "zh"), ("C", "B", 5, 1, "zh"), ("A", "B", 3, 3, "zh")]:
        rows += [dict(model_a=a, model_b=b, winner="model_a", language=lang)] * na
        rows += [dict(model_a=a, model_b=b, winner="model_b", language=lang)] * nb
    return VoteTable.from_votes(pd.DataFrame(rows), group_col="language")


def test_prop1_fewer_drops_than_the_smallest_lead_keep_the_condorcet_winner():
    t = two_language_table().pooled()
    c = t.models.index("C")
    lead = (t.wins[0, c] - t.wins[0, :, c])
    lead[c] = 10 ** 9
    a = int(np.argmin(lead))
    assert lead[a] == 22                                   # C over A: 64 to 42
    assert search.condorcet_lower_bound(t, None) == 23     # smallest lead + 1
    t.wins[0, c, a] -= 22                                  # exactly the lead: a tie, C still weakly on top
    M = rules.margin_matrix(t.wins[0])
    assert M[c].min() == 0 and not search.strictly_not_top(M[None], np.ones(1), 0.0, c)


def test_prop2_leverage_formula_is_exact():
    t = two_language_table()
    c, a, eta = t.models.index("C"), t.models.index("A"), rules.ETA
    Ms = rules.group_margins(t)
    for g in range(2):
        w, l = t.wins[g, c, a], t.wins[g, a, c]
        n = w + l
        formula = 2 * (l + eta) / ((n + 2 * eta) * (n + 2 * eta - 1))
        t2 = t.copy()
        t2.wins[g, c, a] -= 1
        assert np.isclose(Ms[g, c, a] - rules.group_margins(t2)[g, c, a], formula)


def test_prop3_robust_condorcet_status_gets_easier_to_break_as_rho_grows():
    t = two_language_table()
    c = t.models.index("C")
    Ms, w0 = search.lottery_inputs(t)
    grid = [0.0, 0.2, 0.5, 0.8, 1.0]
    values = [search.pure_value(Ms, w0, rho, c) for rho in grid]
    assert all(x >= y - 1e-12 for x, y in zip(values, values[1:]))
    bounds = [search.condorcet_lower_bound(t, rho) for rho in grid]
    assert all(b is not None for b in bounds)
    assert all(x >= y for x, y in zip(bounds, bounds[1:])) and bounds[0] > bounds[-1]
    assert bounds[-1] == 3                                  # rho = 1: the Chinese lead over A (4 to 2) plus one


def test_bootstrap_table_matches_vote_table_and_resamples_keep_size():
    rng = np.random.default_rng(1)
    n = 400
    codes = dict(g=rng.integers(0, 4, n), a=rng.integers(0, 5, n), b=rng.integers(5, 10, n),
                 outcome=rng.integers(0, 3, n), session=np.sort(rng.integers(0, 150, n)))
    codes["by_session"] = np.argsort(codes["session"], kind="stable")
    codes["session_start"] = np.concatenate([[0], np.cumsum(np.bincount(codes["session"]))])
    t = bootstrap.table_from_rows(codes, np.arange(n))
    df = pd.DataFrame(dict(model_a=np.array(KHALAF_MODELS)[codes["a"]], model_b=np.array(KHALAF_MODELS)[codes["b"]],
                           winner=np.array(["model_a", "model_b", "tie"])[codes["outcome"]],
                           language=np.array(KHALAF_LANGUAGES)[codes["g"]]))
    ref = VoteTable.from_votes(df, models=KHALAF_MODELS, group_col="language", groups=list(KHALAF_LANGUAGES))
    assert (t.wins == ref.wins).all() and (t.ties == ref.ties).all() and t.n_votes == n
    assert len(bootstrap.resample_rows(codes, rng, "vote")) == n
    rows = bootstrap.resample_rows(codes, rng, "session")
    picked = np.bincount(codes["session"][rows], minlength=len(codes["session_start"]) - 1)
    size = np.bincount(codes["session"])
    assert (picked % np.maximum(size, 1) == 0).all()        # sessions are drawn whole
