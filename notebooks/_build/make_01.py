"""Builds notebooks/01_rq1_bt_replication.ipynb. Run:  python notebooks/_build/make_01.py"""
import nbformat as nbf
from pathlib import Path
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb = nbf.v4.new_notebook()
nb.cells = [
md("""# 01 · RQ1: is BT still fragile on newer Arena data?

Huang et al. (2026) found that dropping 2 of 57,477 votes changes the top model under BT. Here we

1. reproduce that result with our own AMIP implementation, which validates the code, and
2. run the same check on the 2025 release (`arena-human-preference-140k`).

The searches are run by `python -m votedrop.experiments rq1`; this notebook reads `results/raw/rq1.json`."""),
code("""import json, numpy as np, pandas as pd, matplotlib.pyplot as plt
from votedrop.style import *
from votedrop.experiments import RAW_DIR
use_style()
rq1 = pd.DataFrame(json.loads((RAW_DIR / 'rq1.json').read_text()))
rq1['percent'] = 100 * rq1.n_dropped / rq1.n_votes
rq1['ties'] = np.where(rq1.use_ties, 'kept (Arena)', 'dropped')"""),
md("## 1. Reproducing Huang et al."),
code("""h = rq1[(rq1.dataset == '55k (Huang et al.)') & rq1.use_ties][['k', 'n_dropped', 'n_votes', 'percent', 'before', 'after']].copy()
h['huang_et_al'] = h.k.map({1: 2, 5: 3})
display(h[['k', 'n_dropped', 'huang_et_al', 'n_votes', 'percent']])
top1 = rq1[(rq1.dataset == '55k (Huang et al.)') & rq1.use_ties & (rq1.k == 1)].iloc[0]
print('Top-1 before:', top1.before, ' after:', top1.after)
pd.DataFrame(top1.drops)"""),
md("""Our implementation returns the same counts as the paper (2 votes for top-1, 3 for top-5), and the two votes it finds are the ones the paper describes: losses of a GPT-4 model to Vicuna-13b and to Stripedhyena-nous-7b."""),
md("## 2. The 2025 release"),
code("""table = rq1[rq1.use_ties].pivot(index='k', columns='dataset', values='n_dropped')
pct = rq1[rq1.use_ties].pivot(index='k', columns='dataset', values='percent').round(4)
out = pd.concat({'votes dropped': table, 'percent of votes': pct}, axis=1)
save_table(rq1.drop(columns=['drops']).assign(before=rq1.before.str.join(' | '), after=rq1.after.str.join(' | ')), 'rq1_bt')
out"""),
code("""summary = rq1[rq1.k == 1][['dataset', 'ties', 'n_models', 'n_votes', 'top_model', 'runner_up', 'elo_gap_1_2', 'n_dropped', 'percent']].round(4)
save_table(summary, 'rq1_top1_summary'); summary"""),
md("## Figure"),
code("""DS = ['55k (Huang et al.)', '140k (all votes)', '140k (main subset)']
DS_COLOR = dict(zip(DS, [NEUTRAL, COLOR['BT'], ACCENT])); DS_MARK = dict(zip(DS, ['o', 's', 'D']))
DS_LABEL = dict(zip(DS, ['55k release (Huang et al.), 57,477 votes', '140k release, all 135,634 votes', '140k release, main subset, 37,109 votes']))
d = rq1[rq1.use_ties]
fig, axs = plt.subplots(1, 3, figsize=(FULL_WIDTH, 2.3))

ax = axs[0]
for ds in DS:
    r = d[d.dataset == ds]
    ax.plot(range(len(r)), r.n_dropped, f'-{DS_MARK[ds]}', color=DS_COLOR[ds], ms=3.4, lw=1.2)
ax.set_xticks(range(5)); ax.set_xticklabels([f'top-{k}' for k in [1, 3, 5, 10, 20]])
ax.set_yscale('log'); ax.set_ylabel('Votes dropped'); y_grid(ax); panel_title(ax, 'a', 'Drop count')

ax = axs[1]
for ds in DS:
    r = d[d.dataset == ds]
    ax.plot(range(len(r)), r.percent, f'-{DS_MARK[ds]}', color=DS_COLOR[ds], ms=3.4, lw=1.2)
ax.axhline(1, color=MUTED, ls='--', lw=.7); ax.text(4, 1.25, "Huang et al.'s 1% robustness level", ha='right', fontsize=7, color=MUTED)
ax.set_xticks(range(5)); ax.set_xticklabels([f'top-{k}' for k in [1, 3, 5, 10, 20]])
ax.set_yscale('log'); ax.set_ylabel('Share of votes (%)'); y_grid(ax); panel_title(ax, 'b', 'As a share of votes')

ax = axs[2]
for ds in DS:
    r = d[d.dataset == ds]
    ax.scatter(r.elo_gap_k, r.n_dropped, s=16, color=DS_COLOR[ds], marker=DS_MARK[ds], zorder=3)
ax.set_xscale('log'); ax.set_yscale('log')
ax.set_xlabel('BT score gap at the top-k boundary (Elo)'); ax.set_ylabel('Votes dropped')
ax.grid(color=GRID, lw=.45); panel_title(ax, 'c', 'Narrow gaps break first')

fig.tight_layout(w_pad=1.2, rect=(0, .1, 1, 1))
from matplotlib.lines import Line2D
fig.legend(handles=[Line2D([], [], marker=DS_MARK[s], color=DS_COLOR[s], lw=1.3, ms=4, label=DS_LABEL[s]) for s in DS],
           loc='lower center', bbox_to_anchor=(.5, .0), ncol=3, frameon=False, columnspacing=1.6, handlelength=1.8, fontsize=7.4)
save_figure(fig, 'rq1_bt')"""),
md("""**Reading.** On the 140k release (April to July 2025) BT needs 62 votes (0.046%) to change the top model, against 2 votes (0.0035%) on the data Huang et al. used. The top model's lead is larger now (26 Elo points over the runner-up, against under 1 point then), and panel (c) shows that the drop count follows the score gap at the boundary. BT is still far below Huang et al.'s 1% robustness level at every k."""),
]
nbf.write(nb, Path(__file__).resolve().parents[1] / '01_rq1_bt_replication.ipynb')
