# Results

CS 2360r · Team 5 (Faye Fang, Evonne Chen) · run on Nov 19, 2026

On the same 37,109 Arena votes, Bradley–Terry needs 195 dropped votes to change the top model, the maximal lottery needs 10, and the robust lottery needs 6 at ρ = 0 and 2 at ρ = 1. The rules proposed as more principled or more robust than BT are far easier to flip by dropping votes.

The takeaway is a trade-off, not that lotteries are bad. Protecting small groups means giving their votes more weight, and small groups have few votes, so a few votes can decide the top model. The papers that propose these rules do not report this cost.

Every number below comes from votes that were actually removed and the rule recomputed. The plan is in `proposal_v2.md`; a Chinese explanation is in `项目理解文档.md`.

## 1. Main result

Main data: Khalaf et al.'s 23 models and 4 prompt languages, 37,109 votes (27,039 decided, 10,070 ties). Gemini 2.5 Pro is the top model under every rule.

| Rule | Votes to change the top-1 | Share of votes | How certain | New top-1 | Votes to change the top-5 |
| --- | --- | --- | --- | --- | --- |
| BT | 195 | 0.53% | upper bound | DeepSeek R1 | 26 |
| Maximal lottery (pooled) | 10 | 0.027% | exact | ChatGPT-4o | 4 |
| Robust lottery, ρ = 0 | 6 | 0.016% | exact | ChatGPT-4o | 2 |
| Robust lottery, ρ = 0.4 | 3 | 0.008% | 2 or 3 | Llama 4 Maverick Exp | 1 |
| Robust lottery, ρ = 1 | 2 | 0.005% | exact | Llama 4 Maverick Exp | 1 |

Figure: `results/figures/main_comparison.png`. Tables: `results/tables/main_top1.csv`, `main_top5.csv`.

## 2. RQ1: BT is still fragile on newer data, but less so

| Data | Votes | Top-1 | Top-5 | BT lead of the top model |
| --- | --- | --- | --- | --- |
| 55k release (Huang et al.) | 57,477 | 2 (0.0035%) | 3 | 0.7 Elo |
| 140k release, all votes | 135,634 | 62 (0.046%) | 20 | 26 Elo |
| 140k release, main subset | 37,109 | 195 (0.53%) | 26 | 38 Elo |

- **Our code reproduces Huang et al.** On their data our AMIP implementation finds 2 votes for the top-1 and 3 for the top-5, the same as the paper. The two votes are the ones the paper describes: losses of a GPT-4 model to Vicuna-13b and to Stripedhyena-nous-7b.
- **The 2025 data needs 31 times more votes** (62 against 2). The top model now leads by 26 Elo points, against under 1 point in the older data.
- **BT stays below the 1% level** Huang et al. use to call a ranking robust, at every k from 1 to 20. On all 2025 votes, one vote changes the top-20.
- **The drop count follows the score gap** at the top-k boundary (panel c of the figure).

Figure: `results/figures/rq1_bt.png`. Table: `results/tables/rq1_bt.csv`.

## 3. RQ2a: the maximal lottery is about 20 times easier to flip than BT

- **The lottery's count is set by one model pair.** Gemini 2.5 Pro beats ChatGPT-4o by 58 votes to 49, a lead of 9. Dropping 9 of Gemini's wins ties the pair; the 10th puts ChatGPT-4o ahead and ends Gemini's status as Condorcet winner. This confirms H1.
- **The count of 10 is exact.** While Gemini leads every opponent it keeps 100% of the lottery, so fewer than 10 drops cannot change the top-1.
- **BT pools information across pairs.** The same 10 votes lower Gemini's BT lead from 37.6 to 36.8 Elo. BT's own worst-case set is 195 votes, all of them losses of DeepSeek R1 to seven different models.
- **Ties do not explain the gap.** BT fitted without ties needs 182 of 27,039 decided votes.

Table: `results/tables/cross_application.csv`.

## 4. RQ2b: a larger ρ makes the robust lottery easier to flip

| ρ | 0 | 0.1 | 0.2 | 0.3 | 0.4 | 0.5 | 0.6 to 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Votes to change the top-1 | 6 | 7 | 7 | 4 | 3 | 3 | 2 |
| Certified range | exact | 2 to 7 | 2 to 7 | 2 to 4 | 2 to 3 | 2 to 3 | exact |

- **H2 holds in direction.** The count falls from 6 or 7 votes at small ρ to 2 votes for every ρ of 0.6 or more.
- **It is not monotone at small ρ.** We find 7 votes at ρ = 0.1 and 0.2 against 6 at ρ = 0. The values between 0.1 and 0.5 are upper bounds, so the true curve may be lower there.
- **Even ρ = 0 is easier to flip than the pooled lottery** (6 against 10). The robust lottery computes a margin per language and then mixes them. In Russian and Chinese, Gemini and ChatGPT-4o have met in only 9 and 6 decided votes.

Table: `results/tables/rho_sweep_top1.csv`.

## 5. RQ3: the dropped votes come from thin cells in small language groups

| Rule | Votes dropped | Model pairs | Languages of the dropped votes | Tie votes |
| --- | --- | --- | --- | --- |
| BT | 195 | 7 | pooled (BT does not use language) | 0 |
| Maximal lottery | 10 | 1 | pooled | 0 |
| Robust lottery, ρ = 0 | 6 | 1 | Russian 3, Chinese 3 | 0 |
| Robust lottery, ρ = 0.4 | 3 | 1 | Chinese 3 | 0 |
| Robust lottery, ρ = 1 | 2 | 1 | Russian 2 | 0 |

- **Sparse pairs: yes.** Every lottery set sits in one model pair. For the robust lotteries the pair has 6 to 9 decided votes in that language; the median pair has 72 in English, 14 in Polish, 9 in Russian and 7 in Chinese.
- **Small language groups: yes.** All dropped votes for the robust lotteries are Russian or Chinese. These groups hold 9.5% and 6.9% of the votes; English holds 70.5%.
- **Ties: no.** No worst-case set contains a tie. Ties cannot change a lottery at all, since they do not enter the margins.

**Mechanism.** One vote that Gemini won moves the margin each rule uses by a different amount.

| Language | Median decided votes per pair with Gemini | Maximal lottery (pooled) | Robust, ρ = 0 | Robust, ρ = 1 |
| --- | --- | --- | --- | --- |
| English | 87 | 0.0044 | 0.0044 | 0.0062 |
| Polish | 21 | 0.0044 | 0.0026 | 0.020 |
| Russian | 10.5 | 0.0044 | 0.0049 | 0.051 |
| Chinese | 9 | 0.0044 | 0.0044 | 0.064 |

- At ρ = 0 the language share scales a small group's large effect back down, so one vote counts about the same everywhere.
- At ρ = 1 the worst language counts in full. One Chinese vote then moves the margin about 15 times more than it does in the pooled lottery.
- For BT, the largest effect of any single vote is 0.5% of Gemini's lead.

Figure: `results/figures/rq3_mechanism.png`. Tables: `results/tables/rq3_dropped_votes.csv`, `rq3_leverage.csv`, `rq3_closest_opponent.csv`.

## 6. Random drops almost never change the top-1

We dropped votes at random 1,000 times for each size: 2, 3, 6, 10, 195, 371 (1% of votes) and 1,855 (5%).

- BT, the maximal lottery and the robust lottery at ρ = 0 and 0.4: the top-1 never changed, at any size.
- Robust lottery at ρ = 1: the top-1 changed in 0.3% of runs at 195 and 371 votes, and in 2.2% of runs at 1,855 votes.

So the fragility comes from a few specific votes, not from dropping votes in general. Two chosen votes do what 1,855 random votes almost never do.

Figure: `results/figures/random_baseline.png`. Table: `results/tables/random_baseline.csv`.

## 7. Secondary: the maximal lottery breaks down on all 53 models

- 177 of the 1,378 model pairs have no votes, and 224 have fewer than 10.
- There is no Condorcet winner. The lottery puts 76% on `gemini-2.5-pro-preview-03-25`, a model with 1,389 votes that never met 27 of its 52 opponents.
- Four dropped votes change this top-1.

A lottery treats a pair with no votes as a tie, so a model that avoided strong opponents can win. We use the full data for BT only and report this as a finding. Khalaf et al. restrict to 23 models for the same reason.

Table: `results/tables/secondary_full_lottery.csv`.

## 8. How certain each number is

| Number | Status | Why |
| --- | --- | --- |
| Maximal lottery top-1 = 10 | exact | Lower bound from the Condorcet winner's leads equals the count found |
| Robust lottery top-1, ρ = 0 → 6 | exact | Same argument on the mixed margins |
| Robust lottery top-1, ρ ≥ 0.6 → 2 | exact | Every single vote was tried and none changes the top-1 |
| Robust lottery top-1, ρ = 0.1 to 0.5 | upper bound, at least 2 | Three searches; every single vote was tried |
| Lottery top-5 | upper bound; exact where it is 1 or 2 | Single-cell scan, plus the single-vote check |
| BT top-1 = 195, top-5 = 26 | upper bound | No certified lower bound exists for BT |

Evidence that the BT number is not far off: AMIP and a greedy search with exact refits return the same 195; no set of one or two votes changes the BT top-1 (all 288,420 sets were tried); and the largest single-vote effect is 0.5% of the lead. In 500 bootstrap resamples the BT count never falls below 80 (section 12).

All top-1 changes for lotteries are strict: after the drops, some other model has more probability than the old top model in every optimal lottery, not only in the one the solver returns.

## 9. Limitations

- **BT has no lower bound.** The claim that BT is sturdier than the lotteries rests on the BT evidence above, not on a proof.
- **One dataset, one grouping.** All results use one Arena release and prompt language as the only group label. The bootstrap in section 12 covers sampling noise within this release, not differences between releases.
- **Top-1 of a mixed lottery.** We define it as the model with the highest probability. At ρ = 1 Gemini holds 57% before the drops, so "top-1" is a weaker statement there than under BT.
- **Top-5 of a lottery** uses iterative lotteries and can contain more than five models. Its search tries one cell at a time.
- **Laplace smoothing and margins** follow Khalaf et al.'s released code. We did not test other choices.
- **Not done.** Style-controlled BT, and adding or flipping votes (Oyarhoseini et al., 2026).

## 10. Poster guide

| Message | Figure | One-line caption |
| --- | --- | --- |
| The headline | `main_comparison.png`, panels a and b | Votes needed to change the top-1 and top-5: BT 195 and 26, lotteries 10 or fewer |
| The trade-off | `main_comparison.png`, panel c | Protecting small groups (larger ρ) lowers the count from 6 to 2 |
| Why | `rq3_mechanism.png` | The dropped votes are Russian and Chinese; one such vote has 15 times the leverage at ρ = 1 |
| It is not noise | `random_baseline.png` | 1,855 random votes almost never do what 2 chosen votes do |
| Replication | `rq1_bt.png` | Our code reproduces Huang et al.; BT needs 62 votes on the 2025 data |
| It is not this sample | `bootstrap.png` | In 500 resamples of the votes, every lottery needs fewer votes than BT; BT keeps the same top model in all of them, the maximal lottery in 71% |
| It follows from the rules | Section 11, Proposition 2 table | One Chinese vote weighs 14.5 times more at ρ = 1 than at ρ = 0 |
| Data | `diagnostic.png` | Pair coverage, Gemini's closest opponents, lottery weights across ρ |

Every figure is saved as PDF and 300-dpi PNG in `results/figures/`.

## 11. Why the lotteries are easier to flip: three propositions

The results in sections 3 to 5 follow from three short statements. Each is checked numerically in `tests/test_propositions.py`.

**Notation.** In language group g, w^g_ij is the number of votes where model i beat model j, n^g_ij = w^g_ij + w^g_ji, and the margin is M^g_ij = (w^g_ij − w^g_ji) / (n^g_ij + 2η). Group g holds a share s_g of all votes. Without the superscript the counts are pooled over groups, and d_ij = w_ij − w_ji is the pooled lead of i over j.

The robust lottery at radius ρ scores a model c played alone by

v_c(ρ) = min over w in W(ρ) and over opponents a of Σ_g w_g · M^g_ca,

where W(ρ) is the set of group weights within total-variation distance ρ of the shares s. If v_c(ρ) > 0, c is a strict robust Condorcet winner and the lottery puts 100% on c (Khalaf et al., Theorem 8).

### Proposition 1: the maximal lottery's drop count is at least the smallest lead plus one

*Statement.* Let c be the Condorcet winner of the pooled votes and d* = min over a of d_ca its smallest lead. Then no set of d* or fewer dropped votes changes the top-1 of the maximal lottery.

*Proof.* Dropping one vote lowers each lead d_ca by at most 1. After at most d* drops every d_ca is still 0 or more, so every margin M_ca is 0 or more. Putting 100% on c then guarantees a payoff of at least 0, which is the value of the game, so it is still an optimal lottery. The top-1 has not strictly changed. ∎

*What it says.*
- The bound depends on one model pair. The other 36,953 votes cannot help Gemini once ChatGPT-4o is ahead in their 107 decided votes.
- Tie votes play no role.
- The bound need not be tight: after d* + 1 drops c is no longer the Condorcet winner, but it can still have the highest probability in a mixed lottery. On our data it is tight: d* = 9 and the count is 10.

### Proposition 2: the leverage of one vote

*Statement.* Dropping one vote that c won over a in group g lowers M^g_ca by exactly

Δ = 2(l + η) / ((n + 2η)(n + 2η − 1)),

where n = n^g_ca and l = w^g_ac. The weight of group g in v_c(ρ) is at most min(1, s_g + ρ), and it equals this when g is the worst group for c against a. So one vote lowers the term that decides c's status by up to min(1, s_g + ρ) · Δ.

*Proof.* The first part is the difference of (w − l)/(n + 2η) and (w − 1 − l)/(n − 1 + 2η). For the second, the weights in W(ρ) move at most ρ of probability away from s, and the minimising choice moves it onto the group with the lowest margin. ∎

*What it says.*
- Δ is about 1/n for a balanced pair, so it is large where a pair has few votes.
- At ρ = 0 the factor is s_g. A pair's votes in group g are about s_g times its pooled votes, so s_g · Δ is close to the pooled effect. One vote counts about the same in every language.
- At ρ = 1 the factor is 1. Compared with ρ = 0 the effect is 1/s_g times larger: 1.4 times in English, 7.7 in Polish, 10.5 in Russian and 14.5 in Chinese. This is the 15-fold leverage in section 5.
- The formula leaves out the change of about 1/N in the shares s_g themselves.

| Gemini 2.5 Pro against ChatGPT-4o | Votes (Gemini : ChatGPT-4o) | Δ | Share s_g | Effect at ρ = 0 | Effect at ρ = 1 |
| --- | --- | --- | --- | --- | --- |
| English | 43 : 34 | 0.011 | 0.705 | 0.0080 | 0.011 |
| Polish | 9 : 6 | 0.051 | 0.130 | 0.0067 | 0.051 |
| Russian | 3 : 6 | 0.127 | 0.095 | 0.0121 | 0.127 |
| Chinese | 3 : 3 | 0.143 | 0.069 | 0.0099 | 0.143 |
| Pooled | 58 : 49 | 0.0085 | 1 | 0.0085 | not used |

### Proposition 3: a larger ρ can only make the Condorcet status easier to break

*Statement.* For any vote table, v_c(ρ) does not increase with ρ. So any set of drops that ends c's strict robust Condorcet status at ρ also ends it at every larger ρ, and the fewest such drops, L(ρ), does not increase with ρ. At ρ = 1, L(1) is the smallest lead of c in any single group against any opponent, plus one.

*Proof.* W(ρ) is contained in W(ρ′) for ρ < ρ′, and a minimum over a larger set is no larger. This holds for the table after any drops, which gives the claim about L. At ρ = 1, W contains the weight that puts everything on one group, so v_c(1) is the smallest single-group margin. ∎

*What it says.* This is the trade-off stated as a fact about the rule. Protecting small groups means taking the minimum over more group weights, and that can only lower the top model's guaranteed margin.

| ρ | 0 | 0.05 | 0.1 | 0.2 | 0.4 | 1 |
| --- | --- | --- | --- | --- | --- | --- |
| v for Gemini 2.5 Pro | 0.077 | 0.055 | 0.033 | −0.008 | −0.085 | −0.273 |
| L(ρ): drops to end the Condorcet status | 6 | 3 | 2 | 0 | 0 | 0 |

From ρ = 0.2 on, Gemini is not a robust Condorcet winner even before any drop, because it trails ChatGPT-4o by 3 votes to 6 in Russian. The lottery is then mixed.

*Why the measured counts in section 4 are not monotone.* L(ρ) counts the drops needed to end the Condorcet status. The drop count counts the drops needed until another model has the highest probability. The second can be larger than the first, and Proposition 3 does not order it. At ρ = 0.1, 2 drops end the Condorcet status, while the smallest set we found that changes the top-1 has 7 votes.

**BT has no counterpart.** A BT score depends on all pairs at once, so no single pair bounds the drop count. This is why BT has only an upper bound, and also why it is sturdier: the largest first-order effect of one vote is 0.5% of the lead.

## 12. Bootstrap: the gap is not an accident of this sample

The maximal lottery's count of 10 comes from one pair of models. To see how much such numbers depend on the sample, we resampled the 37,109 votes with replacement and repeated the main experiment on each resample: find each rule's top model, then search for the fewest votes that change it. We drew 500 resamples of single votes and 200 resamples of whole evaluation sessions.

| Rule | Real votes | Median over resamples | Middle 95% | Smallest, largest | Top model is still Gemini 2.5 Pro |
| --- | --- | --- | --- | --- | --- |
| BT | 195 | 186 | 114 to 265 | 80, 294 | 100% |
| Maximal lottery | 10 | 6 | 1 to 20 | 1, 28 | 71% |
| Robust lottery, ρ = 0 | 6 | 4 | 1 to 18 | 1, 27 | 73% |
| Robust lottery, ρ = 0.4 | 3 | 2 | 1 to 9 | 1, 25 | 79% |
| Robust lottery, ρ = 1 | 2 | 1 | 1 to 6 | 1, 14 | 61% |

- **Every lottery needs fewer votes than BT in all 500 resamples.** The largest lottery count in any resample is 28; the smallest BT count is 80.
- **The gap is large in every resample.** Within a resample, BT needs a median of 28 times as many votes as the maximal lottery (middle 95%: 9 to 187 times; smallest: 5.8 times). For the robust lottery at ρ = 1 the median is 139 times.
- **The lotteries do not agree on the top model across resamples.** BT ranks Gemini 2.5 Pro first in all 500. The maximal lottery does so in 71%; ChatGPT-4o is first in 14% and DeepSeek R1 in 11%. So the lotteries are sensitive to ordinary sampling noise as well as to chosen drops.
- **A Condorcet winner exists in only 54% of resamples.** In those, the lower bound of Proposition 1 equals the count found in 62% of cases.
- **Session-level resampling gives the same picture.** The data has 34,530 sessions for 37,109 votes, so the two schemes differ little: BT median 190, maximal lottery 7, and every lottery below BT in all 200 resamples.

How to read these numbers:

- The ranges are percentiles of the bootstrap distribution. The drop count is an integer that jumps when a pair is near a tie, so we do not call them confidence intervals.
- The real-data counts sit above the bootstrap medians for the lotteries (10 against 6). A lottery's count follows the closest pair, and resampling adds noise to every pair, which pulls the smallest lead down.
- Every BT count is still an upper bound, and so are the lottery counts in resamples without a Condorcet winner. The comparison within a resample is between the sets our searches found.
- Each resample uses the lower bound, the single-cell scan and the one-opponent enumeration. The greedy search is left out; on the real votes it never gave the smallest set.

Figure: `results/figures/bootstrap.png`. Tables: `results/tables/bootstrap_vote.csv`, `bootstrap_session.csv`, `bootstrap_paired_vote.csv`, `bootstrap_paired_session.csv`, `bootstrap_top_model.csv`. Notebook: `notebooks/04_bootstrap.ipynb`.
