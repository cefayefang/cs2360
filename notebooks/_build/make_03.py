"""Builds notebooks/03_rq3_dropped_votes.ipynb. Run:  python notebooks/_build/make_03.py"""
import nbformat as nbf
from pathlib import Path
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb = nbf.v4.new_notebook()
nb.cells = [
md("""# 03 · RQ3: where do the dropped votes come from, and why do the rules differ?

Three checks from the proposal:

1. Do the dropped votes come from model pairs with few votes?
2. Do they come from small language groups?
3. Are they tie votes?

Then the mechanism: how much one vote can move each rule."""),
code("""import json, numpy as np, pandas as pd, matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from votedrop import rules, search
from votedrop.style import *
from votedrop.experiments import RAW_DIR, main_table
use_style()
raw = json.loads((RAW_DIR / 'main.json').read_text()); R = pd.DataFrame(raw['results'])
main = main_table(); pool = main.pooled()
gi = {g: k for k, g in enumerate(main.groups)}; mi = {m: k for k, m in enumerate(main.models)}
SHORT = lambda s: (s.replace('-20250514', '').replace('-2025-04-16', '').replace('-20250326', '').replace('-20250219', '')
                    .replace('-20241022', '').replace('-2025-04-14', '').replace('-03-26-experimental', '-exp')
                    .replace('-17b-128e-instruct', '').replace('-a22b-no-thinking', '').replace('-latest', '')
                    .replace('-0528', '').replace('-0324', ''))
def pick(rule, target='top1', method=None):
    d = R[(R.rule == rule) & (R.target == target)]
    if method: d = d[d.method.str.startswith(method)]
    return d.iloc[0]
RULES5 = [('BT', 'BT', 'AMIP'), ('Maximal lottery', 'Maximal lottery', None), ('Robust, ρ = 0', 'Robust lottery rho=0', None),
          ('Robust, ρ = 0.4', 'Robust lottery rho=0.4', None), ('Robust, ρ = 1', 'Robust lottery rho=1', None)]
RCOL = [COLOR['BT'], COLOR['Maximal lottery'], RHO_COLOR[0.0], RHO_COLOR[0.4], RHO_COLOR[1.0]]"""),
md("## 1. The dropped votes, one row per cell"),
code("""pair_n_pool = pool.wins[0] + pool.wins[0].T
pair_n_grp = main.wins + main.wins.transpose(0, 2, 1)
rows = []
for label, rule, method in RULES5:
    for d in pick(rule, 'top1', method).drops:
        a, b = mi[d['winner']], mi[d['loser']]
        grouped = d['group'] != 'all'
        n_pair = int(pair_n_grp[gi[d['group']], a, b]) if grouped else int(pair_n_pool[a, b])
        rows.append(dict(rule=label, language=LANG_NAME.get(d['group'], 'pooled'), winner=SHORT(d['winner']), loser=SHORT(d['loser']),
                         tie=d['tie'], votes_dropped=d['n'], decided_votes_in_that_pair=n_pair,
                         share_of_pair_dropped=round(d['n'] / n_pair, 3)))
drops = pd.DataFrame(rows); save_table(drops, 'rq3_dropped_votes')
drops[drops.rule != 'BT']"""),
code("""print('BT: the', int(pick('BT', 'top1', 'AMIP').n_dropped), 'dropped votes fall in', (drops.rule == 'BT').sum(), 'cells; tie votes among them:',
      int(drops[(drops.rule == 'BT') & drops.tie].votes_dropped.sum()))
drops[drops.rule == 'BT'].head(10)"""),
md("## 2. Summary by rule"),
code("""med_pool, med_grp = int(np.median(pair_n_pool[np.triu_indices(23, 1)])), {g: int(np.median(pair_n_grp[k][np.triu_indices(23, 1)])) for g, k in gi.items()}
w0 = rules.group_shares(main)
summ = []
for label, rule, method in RULES5:
    d = drops[drops.rule == label]; tot = d.votes_dropped.sum()
    lang = d.groupby('language').votes_dropped.sum()
    small = lang.drop(labels=['English', 'pooled'], errors='ignore').sum()
    summ.append(dict(rule=label, votes_dropped=int(tot), cells=len(d), model_pairs=d[['winner', 'loser']].apply(lambda r: frozenset(r), axis=1).nunique(),
                     tie_votes=int(d[d.tie].votes_dropped.sum()),
                     non_english_share='n/a (pooled)' if 'pooled' in lang.index else f'{small / tot:.0%}',
                     languages=', '.join(f'{k} {int(v)}' for k, v in lang.items())))
summ = pd.DataFrame(summ); save_table(summ, 'rq3_summary')
print('Share of all votes by language (w0):', {LANG_NAME[g]: round(float(w0[k]), 3) for g, k in gi.items()})
print('Median decided votes per model pair: pooled', med_pool, '| by language', {LANG_NAME[g]: v for g, v in med_grp.items()})
summ"""),
md("## 3. Mechanism: how far one vote moves each rule"),
md("""Take the top model, Gemini 2.5 Pro, and one opponent. Dropping one vote that Gemini won lowers Gemini's margin against that opponent.
How much it lowers the number the rule actually uses depends on the rule:

- **Maximal lottery (pooled):** the margin is computed on pooled counts, so one vote moves it by about 2·(losses)/(n²) with n the pooled pair size.
- **Robust lottery, ρ = 0:** each language has its own margin, weighted by its share of votes. One vote in a small language moves that language's margin a lot, then is scaled by the share.
- **Robust lottery, ρ = 1:** the worst language counts in full, so the share no longer scales the effect down.
- **BT:** one vote moves the score gap through the whole likelihood. We measure it with the first-order influence."""),
code("""top = mi['gemini-2.5-pro']
def dM(w, l, eta=1.0):   # change in the smoothed margin when one win is dropped
    return (w - l) / (w + l + 2 * eta) - (w - 1 - l) / (w - 1 + l + 2 * eta)
lev = []
for a in range(23):
    if a == top: continue
    wp, lp = pool.wins[0, top, a], pool.wins[0, a, top]
    lead_pool = (wp - lp) / (wp + lp + 2)
    for g, k in gi.items():
        w, l = main.wins[k, top, a], main.wins[k, a, top]
        if w < 1: continue
        lev.append(dict(opponent=SHORT(main.models[a]), language=g, pair_votes=int(w + l),
                        pooled=dM(wp, lp), rho0=w0[k] * dM(w, l), rho1=dM(w, l),
                        pooled_margin=lead_pool, group_margin=(w - l) / (w + l + 2)))
lev = pd.DataFrame(lev)
lev_med = lev.groupby('language')[['pair_votes', 'pooled', 'rho0', 'rho1']].median().reindex(list(gi)).rename(index=LANG_NAME)
save_table(lev_med.reset_index(), 'rq3_leverage'); lev_med.round(4)"""),
code("""# BT: how the lead erodes as AMIP-ordered votes are removed
wins, ties = pool.wins[0], pool.ties[0]
theta = rules.fit_bt(search._bt_eff(wins, ties, True))
after = mi[pick('BT', 'top1', 'AMIP').after[0]]
cells = search._bt_ordered_cells(wins, ties, True, theta, top, after)
n_bt = int(pick('BT', 'top1', 'AMIP').n_dropped)
ks = sorted(set(list(range(0, n_bt + 1, 5)) + [n_bt]))
elo = lambda th: rules.to_elo(th)[top] - rules.to_elo(th)[after]
bt_curve = pd.DataFrame(dict(votes_dropped=ks, bt_lead_elo=[elo(rules.fit_bt(search._bt_eff(*search._bt_remove_first_k(wins, ties, cells, k)[:2], True), theta0=theta)) for k in ks]))
infl_win, infl_tie = search._bt_influences(wins, ties, True, theta, top, after)
gap0 = theta[top] - theta[after]
print(f'BT lead over {SHORT(main.models[after])}: {elo(theta):.1f} Elo. Largest first-order effect of one vote: {abs(infl_win.min()) / gap0:.2%} of the lead.')
save_table(bt_curve, 'rq3_bt_lead_curve'); bt_curve.iloc[::6]"""),
md("""Why does the robust lottery at ρ = 0 need fewer votes than the pooled maximal lottery, when one vote has about the same leverage in both? Two reasons: Gemini's mixed margin over its closest opponent starts out smaller than its pooled margin, and in a small language the leverage of each further vote grows as the cell empties."""),
code("""a = mi['chatgpt-4o-latest-20250326']
Ms = rules.group_margins(main)
closest = pd.DataFrame(dict(language=[LANG_NAME[g] for g in gi], gemini_wins=main.wins[:, top, a], chatgpt_4o_wins=main.wins[:, a, top],
                            smoothed_margin=Ms[:, top, a].round(3), share_w0=w0.round(3)))
print(f'Pooled margin: {rules.margin_matrix(pool.wins[0])[top, a]:.4f}   Mixed margin at rho = 0: {float(w0 @ Ms[:, top, a]):.4f}')
save_table(closest, 'rq3_closest_opponent'); closest"""),
md("## Figure"),
code("""fig, axs = plt.subplots(1, 3, figsize=(FULL_WIDTH, 2.45), gridspec_kw={'width_ratios': [1.05, 1, 1.05]})

# (a) language mix of the dropped votes against the language mix of all votes
ax = axs[0]
langs = list(gi)
bars = [('All votes', w0)] + [(lab, np.array([drops[(drops.rule == lab) & (drops.language == LANG_NAME[g])].votes_dropped.sum() for g in langs], float))
                              for lab, _, _ in RULES5[2:]]
for y, (lab, v) in enumerate(bars[::-1]):
    v = v / v.sum(); left = 0
    for g, x in zip(langs, v):
        ax.barh(y, x, left=left, color=LANG_COLOR[g], height=.6, edgecolor='white', linewidth=.4); left += x
ax.set_yticks(range(len(bars))); ax.set_yticklabels([b[0] for b in bars[::-1]], fontsize=7.4)
ax.set_xlim(0, 1); ax.set_xticks([0, .5, 1]); ax.set_xticklabels(['0', '50%', '100%']); ax.set_xlabel('Share by prompt language')
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=LANG_COLOR[g]) for g in langs], labels=[LANG_NAME[g] for g in langs],
          loc='upper center', bbox_to_anchor=(.42, -.3), ncol=4, frameon=False, fontsize=6.8, columnspacing=.7, handlelength=.9)
panel_title(ax, 'a', 'Language of dropped votes')

# (b) how far one vote moves the margin each rule uses
ax = axs[1]
x = np.arange(4)
for off, col, key, lab in [(-.22, COLOR['Maximal lottery'], 'pooled', 'Maximal lottery'), (0, RHO_COLOR[0.0], 'rho0', 'Robust, ρ = 0'), (.22, RHO_COLOR[1.0], 'rho1', 'Robust, ρ = 1')]:
    ax.bar(x + off, lev_med[key].to_numpy(), width=.2, color=col, label=lab)
ax.set_yscale('log'); ax.set_xticks(x); ax.set_xticklabels([g.upper() for g in langs])
ax.set_yticks([.003, .01, .03]); ax.set_yticklabels(['0.003', '0.01', '0.03'])
from matplotlib.ticker import NullFormatter
ax.yaxis.set_minor_formatter(NullFormatter()); ax.set_ylim(.002, .25)
ax.set_ylabel('Margin change per vote'); y_grid(ax)
ax.legend(frameon=False, fontsize=6.8, loc='upper left', handlelength=1.1, borderaxespad=.1)
panel_title(ax, 'b', 'Leverage of one vote')

# (c) BT's lead erodes slowly; the lotteries flip long before
ax = axs[2]
ax.plot(bt_curve.votes_dropped, bt_curve.bt_lead_elo, color=COLOR['BT'], lw=1.5)
ax.axhline(0, color=MUTED, ls='--', lw=.7)
for (lab, rule, method), col, dy in zip(RULES5[1:], RCOL[1:], [0, 0, 0, 0]):
    n = int(pick(rule, 'top1', method).n_dropped)
    ax.axvline(n, color=col, lw=1.0, ymax=.93)
ax.text(16, 2.5, 'lotteries flip\\nafter 2 to 10 votes', fontsize=7.2, color=COLOR['Robust lottery'], va='bottom')
ax.text(n_bt, bt_curve.bt_lead_elo.max() * .62, f'BT flips after\\n{n_bt} votes', ha='right', fontsize=7.2, color=COLOR['BT'])
ax.set_xlabel('Votes dropped (most harmful first)'); ax.set_ylabel("BT lead of the top model (Elo)")
y_grid(ax); panel_title(ax, 'c', "BT's lead erodes slowly")
fig.tight_layout(w_pad=1.9)
save_figure(fig, 'rq3_mechanism')"""),
]
nbf.write(nb, Path(__file__).resolve().parents[1] / '03_rq3_dropped_votes.ipynb')
