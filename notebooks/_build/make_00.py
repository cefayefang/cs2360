"""Builds notebooks/00_diagnostic.ipynb. Run:  python notebooks/_build/make_00.py"""
import nbformat as nbf
from pathlib import Path
nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb.cells = [
md("""# 00 · Data diagnostic

First step of the plan in `project_description/proposal_v2.md`. It answers three questions that decide how each rule is searched later:

1. Is there a Condorcet winner with 23 models and with 53 models?
2. How many votes does the winner lead each opponent by?
3. Do the pooled maximal lottery and the robust lottery at ρ = 0 agree?

All logic lives in `src/votedrop/`; this notebook only calls it, shows tables and saves figures to `results/`."""),
code("""import numpy as np, pandas as pd, matplotlib.pyplot as plt
from votedrop.data import (download_votes, load_votes, khalaf_subset, VoteTable,
                           KHALAF_MODELS, KHALAF_LANGUAGES)
from votedrop import rules
from votedrop.style import *

use_style()
download_votes()            # no-op if data/votes_140k.parquet exists
df = load_votes()
sub = khalaf_subset(df)
full = VoteTable.from_votes(df)
main = VoteTable.from_votes(sub, models=KHALAF_MODELS, group_col='language', groups=list(KHALAF_LANGUAGES))
SHORT = lambda s: (s.replace('-20250514', '').replace('-2025-04-16', '').replace('-20250326', '')
                    .replace('-20250219', '').replace('-20241022', '').replace('-2025-04-14', '')
                    .replace('-03-26-experimental', '-exp').replace('-17b-128e-instruct', '')
                    .replace('-a22b-no-thinking', '').replace('-latest', '').replace('-0528', '').replace('-0324', ''))"""),
md("## 1. Which votes each experiment uses"),
code("""rows = []
for name, t in [('All votes (RQ1, secondary)', full), ('Khalaf subset (main)', main)]:
    rows.append(dict(experiment=name, models=t.n_models, votes=t.n_votes, decided=t.n_decided,
                     ties=t.n_ties, tie_share=round(t.n_ties / t.n_votes, 4)))
data_summary = pd.DataFrame(rows); save_table(data_summary, 'data_summary'); display(data_summary)

lang = pd.DataFrame(dict(language=[LANG_NAME[g] for g in main.groups], votes=main.group_sizes(False),
                         decided=main.group_sizes(True), share_w0=rules.group_shares(main).round(4),
                         khalaf_table_B2=[26172, 4842, 3530, 2565]))
save_table(lang, 'language_groups'); lang"""),
md("The per-language counts match Khalaf et al.'s Table B.2 exactly, so our preprocessing is the same as theirs. Their 37,109 includes ties."),
md("## 2. Condorcet winners and pair coverage"),
code("""def pair_counts(t):
    n = t.wins.sum(0); n = n + n.T
    return n[np.triu_indices(t.n_models, 1)]

rows = []
for name, t in [('All votes, 53 models', full), ('Khalaf subset, 23 models', main)]:
    n = pair_counts(t); M = rules.margin_matrix(t.wins.sum(0))
    cw = rules.condorcet_winner(M); p, _ = rules.maximal_lottery(M)
    rows.append(dict(data=name, pairs=len(n), pairs_with_0_votes=int((n == 0).sum()),
                     pairs_under_10=int((n < 10).sum()), median_votes_per_pair=int(np.median(n)),
                     condorcet_winner=t.models[cw] if cw is not None else 'none',
                     maximal_lottery=', '.join(f'{t.models[i]} {p[i]:.2f}' for i in np.argsort(-p) if p[i] > 0)))
coverage = pd.DataFrame(rows); save_table(coverage, 'coverage_and_condorcet'); display(coverage.T)"""),
md("## 3. The winner's head-to-head leads (main data)"),
code("""W = main.wins.sum(0); top = rules.condorcet_winner(rules.margin_matrix(W))
leads = pd.DataFrame(dict(opponent=main.models, lead_votes=W[top] - W[:, top], decided_votes=W[top] + W[:, top]))
leads = leads.drop(index=top).sort_values('lead_votes').reset_index(drop=True)
save_table(leads, 'winner_leads'); print('Winner:', main.models[top]); leads.head(8)"""),
md("## 4. BT on the same votes"),
code("""def bt_table(t, k=8):
    a, b = rules.to_elo(rules.bt_scores(t)), rules.to_elo(rules.bt_scores(t, use_ties=False))
    out = pd.DataFrame(dict(model=t.models, bt_with_ties=a.round(1), bt_no_ties=b.round(1)))
    return out.sort_values('bt_with_ties', ascending=False).reset_index(drop=True).head(k)
bt_main, bt_full = bt_table(main), bt_table(full)
save_table(bt_main, 'bt_top_main'); save_table(bt_full, 'bt_top_full')
print('Main data'); display(bt_main); print('All votes'); display(bt_full)"""),
md("## 5. Robust lottery across ρ, and the ρ = 0 check"),
code("""Ms, w0 = rules.group_margins(main), rules.group_shares(main)
rhos = np.round(np.linspace(0, 1, 11), 1)
P = np.array([rules.robust_lottery(Ms, w0, r)[0] for r in rhos])
pooled_p, _ = rules.maximal_lottery(rules.margin_matrix(main.wins.sum(0)))
print('rho = 0 equals the pooled maximal lottery:', np.allclose(P[0], pooled_p, atol=1e-6))
keep = np.flatnonzero(P.max(0) > 0.01)
rho_table = pd.DataFrame(P[:, keep].round(3), columns=[main.models[i] for i in keep]); rho_table.insert(0, 'rho', rhos)
save_table(rho_table, 'robust_lottery_by_rho'); rho_table"""),
code("""per_group = []
for k, g in enumerate(main.groups):
    cw = rules.condorcet_winner(Ms[k]); pk, _ = rules.maximal_lottery(Ms[k])
    per_group.append(dict(language=LANG_NAME[g], condorcet_winner=main.models[cw] if cw is not None else 'none',
                          lottery=', '.join(f'{SHORT(main.models[i])} {pk[i]:.2f}' for i in np.argsort(-pk) if pk[i] > 0.005)))
per_group = pd.DataFrame(per_group); save_table(per_group, 'per_language_lottery'); per_group"""),
md("## Figure"),
code("""fig, axs = plt.subplots(1, 3, figsize=(FULL_WIDTH, 2.35), gridspec_kw={'width_ratios': [1, 1.15, 1.1]})

# (a) votes per model pair
ax = axs[0]
bins = np.arange(0, 420, 15)
ax.hist(pair_counts(full), bins=bins, color=NEUTRAL, label='All votes, 53 models')
ax.hist(pair_counts(main), bins=bins, color=COLOR['BT'], alpha=.85, label='Main data, 23 models')
ax.set_xlabel('Decided votes per model pair'); ax.set_ylabel('Model pairs')
ax.legend(frameon=False, fontsize=7.2, loc='upper right'); y_grid(ax); panel_title(ax, 'a', 'Pair coverage')

# (b) the winner's leads
ax = axs[1]
d = leads.head(8).iloc[::-1]
ax.barh(range(len(d)), d.lead_votes, color=COLOR['Maximal lottery'], height=.62)
ax.barh(len(d) - 1, d.lead_votes.iloc[-1], color=ACCENT, height=.62)
for y, (lead, tot) in enumerate(zip(d.lead_votes, d.decided_votes)):
    ax.text(lead + 1.2, y, f'{lead} of {tot}', va='center', fontsize=7.2, color=MUTED)
ax.set_yticks(range(len(d))); ax.set_yticklabels([SHORT(m) for m in d.opponent], fontsize=7.2)
ax.set_xlim(0, d.lead_votes.max() * 1.45); ax.set_xlabel(f'Vote lead of {SHORT(main.models[top])}')
x_grid(ax); panel_title(ax, 'b', 'Closest opponents')

# (c) robust lottery weights across rho
ax = axs[2]
order = keep[np.argsort(-P[-1, keep])]
palette = [COLOR['BT'], '#D49A58', COLOR['Maximal lottery'], COLOR['Robust lottery'], '#BD6C78', '#89939B']
for c, i in zip(palette, order):
    ax.plot(rhos, P[:, i], '-o', color=c, ms=2.6, lw=1.2, label=SHORT(main.models[i]))
ax.set_xlabel(r'Robustness radius $\\rho$'); ax.set_ylabel('Lottery probability'); ax.set_ylim(-.03, 1.05)
y_grid(ax); panel_title(ax, 'c', 'Robust lottery weights')

fig.tight_layout(w_pad=1.3, rect=(0, .09, 1, 1))
h, l = ax.get_legend_handles_labels()
fig.legend(h, l, loc='lower right', bbox_to_anchor=(.995, .0), ncol=5, frameon=False,
           fontsize=7.2, columnspacing=1.3, handlelength=1.5, title='Models in panel (c):', title_fontsize=7.2,
           alignment='left')
save_figure(fig, 'diagnostic')"""),
]
nbf.write(nb, Path(__file__).resolve().parents[1] / '00_diagnostic.ipynb')
