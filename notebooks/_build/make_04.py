"""Builds notebooks/04_bootstrap.ipynb. Run:  python notebooks/_build/make_04.py"""
import nbformat as nbf
from pathlib import Path
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb = nbf.v4.new_notebook()
nb.cells = [
md("""# 04 · Bootstrap: are the drop counts an accident of this sample?

The maximal lottery's count of 10 comes from one model pair (Gemini 2.5 Pro against ChatGPT-4o, 58 votes to 49).
A different sample of votes would give a different lead in that pair, so we resample the 37,109 votes with replacement and repeat the main experiment on every resample:
find each rule's top model, then search for the fewest votes whose removal changes it.

- **Vote-level** resampling draws single votes (as Arena and Khalaf et al. do for their intervals).
- **Session-level** resampling draws whole evaluation sessions, because votes cast in one session are not independent.

The resamples are run by `python -m votedrop.bootstrap`; this notebook reads `results/raw/bootstrap.json`.

Two things to keep in mind when reading the numbers. The drop count is an integer that jumps when a pair is close to a tie, so we report percentile ranges of the bootstrap distribution and do not call them confidence intervals. And for BT every count is an upper bound, here as in the main experiment."""),
code("""import json, numpy as np, pandas as pd, matplotlib.pyplot as plt
from matplotlib.patches import Patch
from votedrop.style import *
from votedrop.experiments import RAW_DIR
use_style()
raw = json.loads((RAW_DIR / 'bootstrap.json').read_text())
RULE = ['BT', 'Maximal lottery', 'Robust lottery rho=0', 'Robust lottery rho=0.4', 'Robust lottery rho=1']
NICE = ['BT', 'Maximal lottery', 'Robust lottery, ρ = 0', 'Robust lottery, ρ = 0.4', 'Robust lottery, ρ = 1']
RCOL = [COLOR['BT'], COLOR['Maximal lottery'], RHO_COLOR[0.0], RHO_COLOR[0.4], RHO_COLOR[1.0]]
TOP0 = raw['original']['BT']['top']
rows = []
for r in raw['replicates']:
    for rule in RULE:
        d = r['rules'][rule]
        rows.append(dict(by=r['by'], rep=r['rep'], rule=rule, top=d['top'], n=d['n'], lower_bound=d['lower_bound'],
                         condorcet=d.get('condorcet'), top_prob=d.get('top_prob'), elo_gap=d.get('elo_gap')))
D = pd.DataFrame(rows)
print(raw['n_vote'], 'vote-level and', raw['n_session'], 'session-level resamples;', raw['n_sessions_in_data'], 'sessions in the data')
print('searches that found no set:', int(D.n.isna().sum()))"""),
md("## 1. Distribution of the drop count"),
code("""q = lambda s, p: float(np.nanpercentile(s, p))
def summary(by):
    out = []
    for rule, nice in zip(RULE, NICE):
        d = D[(D.by == by) & (D.rule == rule)]
        o = raw['original'][rule]
        row = dict(rule=nice, original=o['n'], median=q(d.n, 50), p2_5=q(d.n, 2.5), p97_5=q(d.n, 97.5), min=int(d.n.min()), max=int(d.n.max()),
                   same_top_model=(d.top == TOP0).mean())
        if rule != 'BT':
            row.update(top_is_condorcet_winner=d.condorcet.astype(bool).mean(), count_is_exact=(d.lower_bound == d.n).mean(),
                       lower_bound_median=q(d.lower_bound, 50))
        out.append(row)
    return pd.DataFrame(out)
S_vote, S_sess = summary('vote'), summary('session')
save_table(S_vote, 'bootstrap_vote'); save_table(S_sess, 'bootstrap_session')
print('Vote-level'); S_vote.round(3)"""),
code("""print('Session-level'); S_sess.round(3)"""),
md("""`original` is the count on the real votes. `p2_5` and `p97_5` bound the middle 95% of the resamples. `same_top_model` is the share of resamples whose top model is still Gemini 2.5 Pro.
For the lotteries, `top_is_condorcet_winner` is the share of resamples where the top model beats every opponent (under the rule's own margins), and `count_is_exact` is the share where the lower bound equals the count found."""),
md("## 2. Is the lottery easier to flip than BT in the same resample?"),
code("""def paired(by):
    w = D[D.by == by].pivot(index='rep', columns='rule', values='n')
    out = []
    for rule, nice in zip(RULE[1:], NICE[1:]):
        ratio = w['BT'] / w[rule]
        out.append(dict(rule=nice, resamples=len(w), lottery_below_bt=(w[rule] < w['BT']).mean(),
                        ratio_median=q(ratio, 50), ratio_p2_5=q(ratio, 2.5), ratio_p97_5=q(ratio, 97.5), ratio_min=float(ratio.min())))
    return pd.DataFrame(out)
P_vote, P_sess = paired('vote'), paired('session')
save_table(P_vote, 'bootstrap_paired_vote'); save_table(P_sess, 'bootstrap_paired_session')
print('Vote-level: BT drop count divided by the lottery drop count, within each resample'); P_vote.round(2)"""),
code("""print('Session-level'); P_sess.round(2)"""),
md("## 3. Who is the top model in each resample?"),
code("""SHORT = lambda s: s.replace('-latest-20250326', '').replace('-2025-04-16', '').replace('-0528', '').replace('-03-26-experimental', '-exp')
tops = (D[D.by == 'vote'].assign(top=lambda d: d.top.map(SHORT)).groupby(['rule', 'top']).size().unstack(fill_value=0)
        .reindex(RULE).rename(index=dict(zip(RULE, NICE))))
tops = (tops / raw['n_vote']).loc[:, lambda t: t.max().sort_values(ascending=False).index]
save_table(tops.reset_index(), 'bootstrap_top_model'); tops.round(3)"""),
md("## 4. Does the lottery count follow the closest pair?"),
code("""ml = D[(D.by == 'vote') & (D.rule == 'Maximal lottery')]
ml = ml.assign(condorcet=ml.condorcet.astype(bool))
cw = ml[ml.condorcet]
print(f'Maximal lottery: the top model is a Condorcet winner in {ml.condorcet.mean():.1%} of resamples.')
print(f'  with a Condorcet winner : median count {cw.n.median():.0f}, lower bound equals the count in {(cw.lower_bound == cw.n).mean():.1%}')
print(f'  without                 : median count {ml[~ml.condorcet].n.median():.0f}')
bt = D[(D.by == 'vote') & (D.rule == 'BT')]
print(f'BT: correlation between the Elo lead of the top model and the drop count = {np.corrcoef(bt.elo_gap, bt.n)[0, 1]:.2f}')"""),
md("## Figure"),
code("""fig, axs = plt.subplots(1, 3, figsize=(FULL_WIDTH, 2.55), gridspec_kw={'width_ratios': [1.2, 1.1, 1]})
labels = ['BT', 'Max.\\nlottery', 'Robust\\nρ = 0', 'Robust\\nρ = 0.4', 'Robust\\nρ = 1']
rng = np.random.default_rng(0)

# (a) every resample is one point; the bar marks the median, the diamond the count on the real votes
ax = axs[0]
for x, (rule, col) in enumerate(zip(RULE, RCOL)):
    v = D[(D.by == 'vote') & (D.rule == rule)].n.dropna().to_numpy()
    ax.scatter(x + rng.uniform(-.27, .27, len(v)), v * np.exp(rng.uniform(-.045, .045, len(v))), s=2.2, color=col, alpha=.45, lw=0)
    ax.hlines(np.median(v), x - .36, x + .36, color=INK, lw=1.1)
    ax.scatter([x], [raw['original'][rule]['n']], marker='D', s=17, facecolor='white', edgecolor=ACCENT, lw=1.1, zorder=5)
ax.set_yscale('log'); ax.set_ylim(.7, 600); ax.set_yticks([1, 10, 100]); ax.set_yticklabels(['1', '10', '100'])
ax.set_xticks(range(5)); ax.set_xticklabels(labels, fontsize=6.9); ax.set_ylabel('Votes to change the top-1')
y_grid(ax); panel_title(ax, 'a', 'Drop count in each resample')
ax.scatter([], [], marker='D', s=17, facecolor='white', edgecolor=ACCENT, lw=1.1, label='real votes')
ax.plot([], [], color=INK, lw=1.1, label='median')
ax.legend(loc='upper right', frameon=False, fontsize=6.8, handlelength=1.2, borderaxespad=.1)

# (b) how often the top model is the same as on the real votes
ax = axs[1]
for by, off, hatch in [('vote', -.19, None), ('session', .19, '////')]:
    S = S_vote if by == 'vote' else S_sess
    ax.bar(np.arange(5) + off, 100 * S.same_top_model, width=.36, color=RCOL, hatch=hatch, edgecolor='white', lw=.4)
for x, v in enumerate(100 * S_vote.same_top_model):
    ax.text(x, max(v, 100 * S_sess.same_top_model[x]) + 2.5, f'{v:.0f}', ha='center', fontsize=7.2)
ax.set_ylim(0, 122); ax.set_yticks([0, 50, 100]); ax.set_xticks(range(5)); ax.set_xticklabels(labels, fontsize=6.1)
ax.set_ylabel('Resamples with the same top model (%)'); y_grid(ax); panel_title(ax, 'b', 'Is the top model stable?')
ax.legend(handles=[Patch(facecolor=NEUTRAL, label='by vote'), Patch(facecolor=NEUTRAL, hatch='////', edgecolor='white', label='by session')],
          loc='upper right', frameon=False, fontsize=6.8, ncol=2, handlelength=1.1, columnspacing=1, borderaxespad=0)

# (c) BT count over lottery count, within a resample
ax = axs[2]
w = D[D.by == 'vote'].pivot(index='rep', columns='rule', values='n')
for x, (rule, col) in enumerate(zip(RULE[1:], RCOL[1:])):
    r = (w['BT'] / w[rule]).dropna().to_numpy()
    ax.scatter(x + rng.uniform(-.27, .27, len(r)), r * np.exp(rng.uniform(-.03, .03, len(r))), s=2.2, color=col, alpha=.45, lw=0)
    ax.hlines(np.median(r), x - .36, x + .36, color=INK, lw=1.1)
ax.axhline(1, color=MUTED, ls='--', lw=.7); ax.text(3.45, 1.12, 'equal', ha='right', fontsize=6.8, color=MUTED)
ax.set_yscale('log'); ax.set_ylim(.7, 600); ax.set_yticks([1, 10, 100]); ax.set_yticklabels(['1', '10', '100'])
ax.set_xticks(range(4)); ax.set_xticklabels(labels[1:], fontsize=6.9); ax.set_ylabel('BT count ÷ lottery count')
y_grid(ax); panel_title(ax, 'c', 'BT against each lottery')
fig.tight_layout(w_pad=1.3)
save_figure(fig, 'bootstrap')"""),
]
nbf.write(nb, Path(__file__).resolve().parents[1] / '04_bootstrap.ipynb')
