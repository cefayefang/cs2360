# Results

All numbers come from `./run_all.sh` and `./run_all.sh bootstrap`; tables are in `results/tables/`, full output including every deleted vote in `results/raw/`. Research questions and methods are in [proposal.md](proposal.md).

Every count was checked by removing the votes and recomputing the rule. **Upper bound** means the removal works but a smaller one may exist. **Exact** means we also proved that no smaller removal works.

## Summary

| | Data | Result |
|---|---|---|
| RQ1 | 55k release, 57,477 votes | BT top-1 changes after removing 2 votes, top-5 after 3 |
| RQ1 | 2025 release, 135,634 votes | BT top-1 changes after 62 votes, top-5 after 20 |
| RQ2 | Cohort: 46 models, 128,971 votes | BT leader displaced by 77 votes (upper bound); lottery leader by exactly 13; bipartisan set changes at exactly 8 |
| RQ3 | Same cohort | The two deletion sets share no vote, and each moves only its own rule |
| Bootstrap | 200 session resamples of the cohort | BT median 76 votes (middle 95%: 31–120), lottery median 8 (1–19); BT needed more votes than the lottery in every replicate |

## RQ1: BT on the complete releases

| Release | Votes | Target | Votes removed | Share of votes | Score gap before | Change |
|---|---:|---|---:|---:|---:|---|
| 55k (Huang et al.), 64 models | 57,477 | top-1 | 2 | 0.003% | 0.7 Elo | `gpt-4-1106-preview` → `gpt-4-0125-preview` |
| | | top-5 | 3 | 0.005% | 2.4 Elo | `mistral-medium` replaces `qwen1.5-72b-chat` |
| 140k (2025), 53 models | 135,634 | top-1 | 62 | 0.046% | 26.2 Elo | `gemini-2.5-pro` → `gemini-2.5-pro-preview-03-25` |
| | | top-5 | 20 | 0.015% | 3.3 Elo | `gemini-2.5-pro-preview-05-06` replaces `chatgpt-4o-latest-20250326` |

"Score gap before" is the BT gap between the two places at the boundary (first and second for top-1, fifth and sixth for top-5) before any deletion.

The two-vote change on the 55k release matches Huang et al. The 2025 release needs 31 times as many votes for the top-1 and has 2.4 times as many votes in total, so the difference is not a matter of dataset size: as a share of votes it is still 13 times larger. The count tracks the score gap. The 55k leader was ahead by 0.7 Elo, the 2025 leader by 26.2, and on the 2025 release the top-5 (gap 3.3 Elo) is easier to change than the top-1. All four counts are AMIP upper bounds. Table: `rq1.csv`.

## The RQ2 cohort

The rule (largest set of models in which every pair was compared at least once, ties counted, most votes among equally large sets) selects 46 of the 53 models. Two sets of 46 exist; the chosen one keeps more votes.

| | All 2025 votes | Cohort |
|---|---:|---:|
| Models | 53 | 46 |
| Votes | 135,634 | 128,971 |
| Decided votes / tie votes | 98,348 / 37,286 | 93,511 / 35,460 |
| Model pairs | 1,378 | 1,035 |
| Pairs never compared | 175 | 0 |
| Pairs with tie votes only | 2 | 0 |
| Pairs with decided votes and equal wins | 36 | 23 |

Other descriptive facts about the cohort:

- Votes were cast between 17 April and 24 July 2025, in 110,358 evaluation sessions.
- Outcomes: 36% model A, 37% model B, 16% `tie`, 12% `both_bad`.
- Votes per model range from 1,538 to 9,853 (median 5,832).
- Votes per pair range from 1 to 429 (median 119); decided votes per pair have median 84. Seven of the 1,035 pairs have fewer than 10 decided votes.

The seven excluded models are the ones many others never met; for example `qwen3-coder-480b-a35b-instruct` has 2 votes and was never compared with 50 of the other 52 models (`excluded_models.csv`).

The rule guarantees one vote per pair, not many. Tables: `data_description.csv`, `excluded_models.csv`; notebook: `notebooks/01_data.ipynb`.

**Starting point.** Both rules put Gemini 2.5 Pro first. Under BT it leads Grok 4 by 29.0 Elo (1125.3 against 1096.3). Under the lottery it beats all 45 other models head to head, so it is a Condorcet winner, the unique maximal lottery gives it 100%, and the bipartisan set is that one model. Its closest matchups (`closest_matchups.csv`):

| Opponent | Wins | Losses | Lead |
|---|---:|---:|---:|
| Grok 4 | 22 | 14 | 8 |
| Llama 4 Maverick (experimental) | 91 | 80 | 11 |
| ChatGPT-4o | 81 | 62 | 19 |
| Kimi K2 | 35 | 16 | 19 |
| Grok 3 Mini High | 40 | 18 | 22 |

## RQ2: how many deletions displace the leader

| Outcome | Votes removed | Kind | Share of votes | After removal |
|---|---:|---|---:|---|
| BT top-1 | 77 | upper bound (AMIP) | 0.060% | Grok 4 overtakes Gemini 2.5 Pro |
| Lottery top-1 | 13 | exact | 0.010% | Grok 4 has the highest probability in the unique optimal lottery |
| Bipartisan set | 8 | exact | 0.006% | the set becomes {Gemini 2.5 Pro, Grok 4} |

The lottery passes through three stages as Gemini's wins over Grok are removed (`lottery_stages.csv`):

| Stage | Votes removed | Gemini–Grok | Lottery | Gemini displaced |
|---|---:|---:|---|---|
| Original votes | 0 | 22–14 | Gemini 100% | no |
| Tie the closest matchup | 8 | 14–14 | Gemini 69.2–100%, Grok 0–30.8% | no |
| Gemini one vote behind | 9 | 13–14 | Gemini 64.0%, Grok 28.5%, ChatGPT-4o 7.5% | no |
| Smallest deletion overall | 13 | 13–14 | Grok 54.8%, Gemini 32.8%, DeepSeek R1 12.4% | yes |
| Smallest deletion inside one matchup | 15 | 7–14 | ChatGPT-4o 41.7%, Gemini 40.3%, Grok 18.0% | yes |


- **8 votes** tie the matchup at 14–14. Grok enters the bipartisan set: across optimal lotteries it can hold 0% to 30.8% and Gemini 69.2% to 100%. Gemini can still be first. Fewer than 8 deletions leave Gemini a Condorcet winner, so 8 is exact.
- **9 votes** put Grok ahead 14–13, yet Gemini stays first: the unique lottery is Gemini 64.0%, Grok 28.5%, ChatGPT-4o 7.5%. Grok itself trails ChatGPT-4o (5–10) and DeepSeek R1 (9–11), so beating Gemini once does not make it the leader.
- **13 votes** displace Gemini: 9 of Gemini's wins over Grok plus 4 of ChatGPT-4o's wins over Grok, which weaken the model that holds Grok back. The unique lottery becomes Grok 54.8%, Gemini 32.8%, DeepSeek R1 12.4%. The exhaustive check finds no displacing set of 12 or fewer votes, so 13 is exact. Deleting within the Gemini–Grok matchup alone needs 15 votes.

The BT count is an upper bound and the lottery count is exact, so their ratio is not a measure of relative stability; RQ3 gives the like-for-like comparison. Tables: `main.csv`, `lottery_stages.csv`, `dropped_votes.csv`.

## RQ3: the same deletions under both rules

![Cross-application](../results/figures/cross.png)

The figure shows three states: the original votes, the votes with the lottery's 13 removed, and the votes with BT's 77 removed. Panel (a) is Gemini's BT lead over its best rival; panel (b) is the maximal lottery, which is unique in all three states. The table adds the 8-vote set-change deletion.

| Votes removed | BT leader | Gemini's BT lead (Elo) | Possible lottery leaders | Gemini's lottery probability |
|---|---|---:|---|---|
| none | Gemini 2.5 Pro | +29.0 | Gemini 2.5 Pro | 100% |
| the 8 set-change votes | Gemini 2.5 Pro | +26.9 | Gemini 2.5 Pro | 69.2%–100% |
| the 13 lottery votes | Gemini 2.5 Pro | +25.5 | Grok 4 | 32.8% |
| the 77 BT votes | Grok 4 | −0.1 | Gemini 2.5 Pro | 100% |

The two deletion sets share no vote and each affects only its own rule.

- The 13 lottery votes come from two matchups, Gemini–Grok and ChatGPT-4o–Grok. They reverse or weaken specific head-to-head results, which is what the lottery reads. For BT they are 13 votes among 128,971 and cost Gemini 3.5 Elo of a 29.0 lead.
- The 77 BT votes are all wins of some other model over Grok, spread over 14 matchups; none involves Gemini. In 13 of the 14 matchups every win over Grok is removed (for example all 10 wins of `llama-4-maverick-17b-128e-instruct`, leaving 0–27). Grok's score rises past Gemini's. Gemini's own head-to-head record is untouched, so it is still a Condorcet winner and the lottery does not move at all.

The lottery is sensitive to who leads in one pivotal matchup; BT is sensitive to a model's overall record. Table: `cross.csv`.

## Session bootstrap

![Session bootstrap](../results/figures/bootstrap.png)

The cohort's 128,971 votes fall into 110,358 evaluation sessions. Each of 200 replicates draws that many sessions with replacement, keeps the 46 models fixed, and reruns the RQ2 searches for both rules on the same resampled votes.

| | BT | Maximal lottery |
|---|---|---|
| Leader is still Gemini 2.5 Pro | 200 / 200 | 170 / 200 |
| Another model leads | 0 | Llama 4 Maverick 14, ChatGPT-4o 9 |
| Several possible leaders at baseline (no count) | 0 | 4 |
| Median votes removed | 76 | 8 |
| Middle 95% | 31–120 | 1–19 |
| Minimum–maximum | 16–132 | 1–22 |
| Original sample | 77 | 13 |

- The original-sample counts, 77 and 13, sit in the middle of their ranges.
- The BT leader is the same in every resample. The lottery leader changes or is not unique in 30 of 200, a second kind of sensitivity: to the sample itself, without targeted deletion.
- In all 196 replicates with a unique lottery leader, the BT count exceeds the lottery count. The BT counts are upper bounds, so this does not prove that BT's true minimum is larger, but the direction has no exception.

Of the 196 lottery counts, 153 are exact; in the other 43 the exhaustive check reached its size limit and the count is an upper bound.

The ranges describe variation across resamples of users. They are not confidence intervals for the fewest votes needed on the original data. Table: `bootstrap.csv`.

## Limitations

- The BT counts are upper bounds; we have no lower bound for BT.
- The lottery threshold is set by one sparse matchup: Gemini against Grok has 36 decided votes. The cohort rule requires one vote per pair, not a minimum sample size.
- "Leader = highest probability" is our reading of a lottery. Displacement does not mean the distribution changed much: after 13 deletions Gemini still holds 32.8%.
- Only deletions are studied, on one cohort from one dataset.
