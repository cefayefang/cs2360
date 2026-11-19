"""Builds notebooks/02_main_comparison.ipynb. Run:  python notebooks/_build/make_02.py"""
import nbformat as nbf
from pathlib import Path
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb = nbf.v4.new_notebook()
nb.cells = [
md("""# 02 · RQ2: BT, maximal lottery and robust lottery on the same votes

All rules run on the main data: Khalaf et al.'s 23 models and 4 languages, 37,109 votes.
For each rule we report the drop count: the number of votes whose removal changes the top-1 (or top-5).
Every count comes from votes that were actually removed and the rule recomputed.

The searches are run by `python -m votedrop.experiments main baseline`; this notebook reads `results/raw/`."""),
code("""import json, numpy as np, pandas as pd, matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from votedrop import rules, search
from votedrop.style import *
from votedrop.experiments import RAW_DIR, main_table
use_style()
raw = json.loads((RAW_DIR / 'main.json').read_text())
R = pd.DataFrame(raw['results']); N = raw['n_votes']
main = main_table()
SHORT = lambda s: (s.replace('-20250514', '').replace('-2025-04-16', '').replace('-20250326', '').replace('-20250219', '')
                    .replace('-20241022', '').replace('-2025-04-14', '').replace('-03-26-experimental', '-exp')
                    .replace('-17b-128e-instruct', '').replace('-a22b-no-thinking', '').replace('-latest', '')
                    .replace('-0528', '').replace('-0324', ''))

def bound(r):
    if r.lower_bound is not None and not pd.isna(r.lower_bound) and int(r.lower_bound) == int(r.n_dropped):
        return 'exact'
    if r.lower_bound is not None and not pd.isna(r.lower_bound):
        return f'between {int(r.lower_bound)} and {int(r.n_dropped)}'
    return 'upper bound'

def pick(rule, target, method=None):
    d = R[(R.rule == rule) & (R.target == target)]
    if method: d = d[d.method.str.startswith(method)]
    return d.iloc[0]

ROWS = [('BT', 'BT', 'AMIP'), ('BT (no ties)', 'BT (no ties)', 'AMIP'), ('Maximal lottery', 'Maximal lottery', None),
        ('Robust lottery, ρ = 0', 'Robust lottery rho=0', None), ('Robust lottery, ρ = 0.4', 'Robust lottery rho=0.4', None),
        ('Robust lottery, ρ = 1', 'Robust lottery rho=1', None)]"""),
md("## 1. Main result: top-1"),
code("""def result_table(target):
    rows = []
    for label, rule, method in ROWS:
        r = pick(rule, target, method)
        n_base = raw['n_decided'] if 'no ties' in rule else N
        rows.append(dict(rule=label, drop_count=int(r.n_dropped), bound=bound(r),
                         percent_of_votes=round(100 * r.n_dropped / n_base, 4),
                         before=', '.join(SHORT(x) for x in r.before), after=', '.join(SHORT(x) for x in r.after),
                         search=r.method))
    return pd.DataFrame(rows)

top1 = result_table('top1'); save_table(top1, 'main_top1'); top1"""),
md("## 2. Top-5"),
code("""top5 = result_table('top5'); save_table(top5, 'main_top5')
pd.set_option('display.max_colwidth', 120); top5"""),
md("""For the lotteries the top-5 set comes from iterative lotteries and holds every model in the tiers that cover the first five places, so it can have more than five members."""),
md("## 3. Which votes were dropped"),
code("""def drops_of(rule, target, method=None):
    d = pd.DataFrame(pick(rule, target, method).drops)
    d['winner'], d['loser'] = d.winner.map(SHORT), d.loser.map(SHORT)
    return d
for label, rule, method in ROWS[2:]:
    print(label); display(drops_of(rule, 'top1', method))
print('BT (first rows of', len(pick('BT', 'top1', 'AMIP').drops), 'cells)'); drops_of('BT', 'top1', 'AMIP').head(8)"""),
md("## 4. Do the two search methods agree?"),
code("""chk = []
for rule in ['BT', 'BT (no ties)']:
    chk.append(dict(rule=rule, AMIP=int(pick(rule, 'top1', 'AMIP').n_dropped), greedy=int(pick(rule, 'top1', 'greedy').n_dropped)))
chk = pd.DataFrame(chk); display(chk)
lot = R[R.target.eq('top1') & R.rho.notna() | R.rule.eq('Maximal lottery') & R.target.eq('top1')][['rule', 'single_cell_n', 'one_opponent_n', 'greedy_n', 'n_dropped', 'lower_bound', 'method']]
save_table(lot, 'lottery_search_agreement'); display(lot)
print('Exhaustive BT checks:', raw['checks'])"""),
md("""- For BT, AMIP and the greedy search return the same count, and no set of one or two votes changes the top-1. The BT number is still an upper bound: no certified lower bound exists for BT.
- For the maximal lottery and for ρ = 0 the lower bound equals the count found, so those numbers are exact."""),
md("## 5. Cross-check: apply one rule's worst-case votes to the other rule"),
code("""def bt_gap(t):
    th = rules.to_elo(rules.bt_scores(t)); o = np.argsort(-th)
    return t.models[o[0]], float(th[o[0]] - th[o[1]])
pool = main.pooled()
ml10 = search.apply_drops(pool, pick('Maximal lottery', 'top1').drops)
bt195 = search.apply_drops(pool, pick('BT', 'top1', 'AMIP').drops)
def ml_top(t):
    p = rules.maximal_lottery(rules.margin_matrix(t.wins.sum(0)))[0]
    return ', '.join(f'{SHORT(t.models[i])} {p[i]:.2f}' for i in np.argsort(-p) if p[i] > 0.005)
cross = pd.DataFrame([
    dict(votes_removed='none', n=0, bt_top=SHORT(bt_gap(pool)[0]), bt_lead_elo=round(bt_gap(pool)[1], 1), maximal_lottery=ml_top(pool)),
    dict(votes_removed="the lottery's worst-case set", n=int(pick('Maximal lottery', 'top1').n_dropped), bt_top=SHORT(bt_gap(ml10)[0]), bt_lead_elo=round(bt_gap(ml10)[1], 1), maximal_lottery=ml_top(ml10)),
    dict(votes_removed="BT's worst-case set", n=int(pick('BT', 'top1', 'AMIP').n_dropped), bt_top=SHORT(bt_gap(bt195)[0]), bt_lead_elo=round(bt_gap(bt195)[1], 1), maximal_lottery=ml_top(bt195)),
])
save_table(cross, 'cross_application'); cross"""),
md("## 6. Robust lottery across ρ"),
code("""sweep = R[R.target.eq('top1') & R.rho.notna()].sort_values('rho')[['rho', 'n_dropped', 'lower_bound', 'before', 'after', 'method']].copy()
sweep['before'], sweep['after'] = sweep.before.str[0].map(SHORT), sweep.after.str[0].map(SHORT)
save_table(sweep, 'rho_sweep_top1'); sweep"""),
md("## 7. Random-drop baseline"),
code("""B = pd.DataFrame(json.loads((RAW_DIR / 'baseline.json').read_text()))
base = B.pivot_table(index='rule', columns='n_random', values='frac_changed')
base = base.reindex(['BT', 'Maximal lottery', 'Robust lottery rho=0', 'Robust lottery rho=0.4', 'Robust lottery rho=1'])
save_table(base.reset_index(), 'random_baseline')
print('Share of', int(B.n_rep.iloc[0]), 'random drops of each size that change the top-1'); base"""),
md("## 8. Secondary: the maximal lottery on all 53 models"),
code("""full = json.loads((RAW_DIR / 'full.json').read_text())
sec = pd.DataFrame([dict(models=full['n_models'], votes=full['n_votes'], model_pairs=full['n_pairs'], pairs_without_votes=full['pairs_without_votes'],
                         pairs_under_10_votes=full['pairs_under_10'], condorcet_winner=full['condorcet_winner'] or 'none',
                         lottery=', '.join(f'{k} {v:.2f}' for k, v in full['lottery'].items()),
                         top_model_votes=full['top_model_votes'], opponents_top_model_never_met=full['top_model_opponents_never_met'],
                         top1_drop_count=full['top1']['n_dropped'], new_top=', '.join(full['top1']['after']))]).T
save_table(sec.T, 'secondary_full_lottery'); sec"""),
md("""With all 53 models the maximal lottery is not well posed: 177 of 1,378 model pairs have no votes, there is no Condorcet winner, and most of the probability goes to a preview model with few votes that never met many of its rivals. We therefore use the full data for BT only (notebook 01) and report this as a finding."""),
md("## Figures"),
code("""fig, axs = plt.subplots(1, 3, figsize=(FULL_WIDTH, 2.45), gridspec_kw={'width_ratios': [1.05, 1.05, 1]})
labels = ['BT', 'Max.\\nlottery', 'Robust\\nρ = 0', 'Robust\\nρ = 0.4', 'Robust\\nρ = 1']
keys = [ROWS[0], ROWS[2], ROWS[3], ROWS[4], ROWS[5]]
cols = [COLOR['BT'], COLOR['Maximal lottery'], RHO_COLOR[0.0], RHO_COLOR[0.4], RHO_COLOR[1.0]]
for ax, target, letter, head in [(axs[0], 'top1', 'a', 'Votes to change the top-1'), (axs[1], 'top5', 'b', 'Votes to change the top-5')]:
    vals = [int(pick(k[1], target, k[2]).n_dropped) for k in keys]
    ax.bar(range(5), vals, color=cols, width=.66)
    for x, v in enumerate(vals):
        ax.text(x, v * 1.18, str(v), ha='center', va='bottom', fontsize=8.2, color=INK)
    ax.set_yscale('log'); ax.set_ylim(.6, max(vals) * 4)
    ax.set_xticks(range(5)); ax.set_xticklabels(labels, fontsize=6.9)
    ax.set_ylabel('Votes dropped (of 37,109)'); y_grid(ax); panel_title(ax, letter, head)

ax = axs[2]
ax.plot(sweep.rho, sweep.n_dropped, '-D', color=COLOR['Robust lottery'], ms=3.4, lw=1.3)
ax.axhline(int(pick('Maximal lottery', 'top1').n_dropped), color=COLOR['Maximal lottery'], ls='--', lw=.9)
ax.text(1.0, int(pick('Maximal lottery', 'top1').n_dropped) + .35, 'Maximal lottery (pooled)', ha='right', fontsize=7, color=COLOR['Maximal lottery'])
ax.set_ylim(0, int(pick('Maximal lottery', 'top1').n_dropped) + 2.2)
ax.set_xlabel(r'Robustness radius $\\rho$'); ax.set_ylabel('Votes to change the top-1')
y_grid(ax); panel_title(ax, 'c', 'Larger ρ, fewer votes')
fig.tight_layout(w_pad=1.1)
save_figure(fig, 'main_comparison')"""),
code("""sizes = sorted(B.n_random.unique())
fig, axs = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.3), gridspec_kw={'width_ratios': [1.25, 1]})
ax = axs[0]
names = ['BT', 'Maximal lottery', 'Robust lottery rho=0', 'Robust lottery rho=0.4', 'Robust lottery rho=1']
nice = ['BT', 'Maximal lottery', 'Robust, ρ = 0', 'Robust, ρ = 0.4', 'Robust, ρ = 1']
marks = ['o', 's', 'D', 'D', 'D']
for nm, lab, c, mk in zip(names, nice, cols, marks):
    d = B[B.rule == nm].sort_values('n_random')
    ax.plot(d.n_random, 100 * d.frac_changed, f'-{mk}', color=c, ms=3.2, lw=1.2, label=lab)
ax.set_xscale('log'); ax.set_xlabel('Votes dropped at random'); ax.set_ylabel('Runs where the top-1 changed (%)')
ax.set_ylim(-.25, 6); y_grid(ax); panel_title(ax, 'a', 'Random drops rarely matter')
worst_rand = B.loc[B.frac_changed.idxmax()]
ax.annotate(f'{100 * worst_rand.frac_changed:.1f}% of runs, with 5% of votes dropped', (worst_rand.n_random, 100 * worst_rand.frac_changed),
            xytext=(60, 3.6), fontsize=7.2, color=RHO_COLOR[1.0], arrowprops=dict(arrowstyle='-', color=RHO_COLOR[1.0], lw=.6))
ax.legend(frameon=False, fontsize=7.2, loc='upper left', ncol=2, columnspacing=1.0, handlelength=1.5)

ax = axs[1]
one_pct = min(sizes, key=lambda s: abs(s - round(.01 * N)))
worst = [int(pick(k[1], 'top1', k[2]).n_dropped) for k in keys]
rand = [100 * float(B[(B.rule == nm) & (B.n_random == w)].frac_changed.iloc[0]) for nm, w in zip(names, worst)]
y = np.arange(5)[::-1]
ax.barh(y + .17, [100] * 5, color=cols, height=.3)
ax.barh(y - .17, rand, color='#D0D8DF', height=.3)
for yy, w, r_ in zip(y, worst, rand):
    ax.text(101, yy + .17, f'{w} chosen votes', va='center', fontsize=7, color=INK)
    ax.text(max(r_, 0) + 1.5, yy - .17, f'{r_:.1f}% at random', va='center', fontsize=7, color=MUTED)
ax.set_yticks(y); ax.set_yticklabels(nice, fontsize=7.4); ax.set_xlim(0, 165); ax.set_xticks([0, 50, 100])
ax.set_xlabel('Runs where the top-1 changed (%)'); x_grid(ax); panel_title(ax, 'b', 'Chosen votes against random votes')
fig.tight_layout(w_pad=1.4)
save_figure(fig, 'random_baseline')"""),
]
nbf.write(nb, Path(__file__).resolve().parents[1] / '02_main_comparison.ipynb')
