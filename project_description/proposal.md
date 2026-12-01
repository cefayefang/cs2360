# How sensitive are Arena leaderboard winners to vote deletion?

CS 2360r, Team 5. This is the current project description. Results are in [results.md](results.md); a full explanation in Chinese is in [项目理解文档.md](项目理解文档.md).

## Motivation

Huang et al. showed that removing two votes out of 57,477 changes the top model of a Bradley–Terry (BT) leaderboard built from Chatbot Arena votes. Lanctot et al. proposed evaluating models with social-choice rules, and Khalaf et al. applied one of them, the maximal lottery, to Arena data. We ask how the fragility Huang et al. found depends on the aggregation rule: on the same votes, how many deletions does it take to displace the leader under BT and under a maximal lottery, and do the votes that move one rule move the other?

[Huang et al.](https://arxiv.org/abs/2508.11847) · [Lanctot et al.](https://arxiv.org/abs/2312.03121) · [Khalaf et al.](https://arxiv.org/abs/2602.21297)

## Research questions

| | Question | Data |
|---|---|---|
| **RQ1 · Replication** | Can we reproduce Huang et al.'s BT result, and how many deletions change the BT top-1 and top-5 on the newer release? | Complete 55k release (57,477 votes) and complete 2025 release (135,634 votes) |
| **RQ2 · Comparison** | On one shared set of votes, how many deletions strictly displace the leader under BT and under the maximal lottery? For the lottery, how many deletions first change the bipartisan set? | The coverage cohort defined below |
| **RQ3 · Mechanism** | When the votes that displace one rule's leader are removed, what happens under the other rule, and which matchups do those votes come from? | Same cohort |

## Data

One vote is one user comparing two models and choosing model A, model B, `tie`, or `both_bad`. We treat the last two as tie votes.

RQ1 uses every model and every vote. BT can compare two models that never met through common opponents, so it needs no filtering.

RQ2 needs a cohort, because the maximal lottery works from a head-to-head margin for every pair, and a pair that never met gets margin 0, the same number as a pair with equal wins. We therefore keep **the largest set of models in which every pair was compared at least once** (a tie vote counts as a comparison), using all prompt languages. If several sets have the largest size we keep the one with the most votes inside it. The rule looks only at whether pairs have votes, never at who won. All votes among the selected models are kept, ties included, and the model list stays fixed under deletion and resampling.

## Methods

**Bradley–Terry.** Arena's weighted BT: a decided vote counts 2 for the winner and a tie counts 1 in each direction. The leader is the model with the highest score; the top-5 is a set, so reordering inside it does not count as a change.

**Maximal lottery.** Votes are pooled over languages. For each pair, with w wins and l losses, the margin is (w − l)/(w + l + 2); tie votes enter neither count, and the +2 is Laplace smoothing. A maximal lottery is a probability vector p over models that no opponent beats on average (Mᵀp ≥ 0). It need not be unique, so every statement is about all optimal lotteries. The leader is the model with the highest probability.

**What counts as a change.**

| Outcome | Changed when |
|---|---|
| BT top-1 | after refitting, another model's score is strictly higher than the original leader's |
| BT top-5 (RQ1 only) | the set of five models changes |
| Lottery top-1 | in every optimal lottery, some other model has strictly more probability than the original leader |
| Bipartisan set (lottery only) | the set of models with positive probability in at least one optimal lottery changes |

**Finding the votes.** For BT we use AMIP: rank votes by their first-order effect on the score gap between the leader and a challenger, remove the first n, refit, and bisect on n, for every challenger. The result is a verified upper bound. For the lottery, if the leader beats every model head to head and its smallest lead is d votes, then d deletions cannot displace it (it still loses to nobody, so 100% on it stays optimal), so at least d + 1 are needed, and the bipartisan set first changes at exactly d. We find a witness by deleting within one matchup, then run an exhaustive check that, one extra deletion at a time, either finds a displacing set or proves none of that size exists. A count is called exact only when the proved lower bound equals a verified witness.

**RQ3 and bootstrap.** We apply each deletion set to both rules and report the BT lead and the range of lottery probabilities. A session bootstrap resamples whole evaluation sessions with replacement, keeps the cohort fixed, and reruns the RQ2 searches; it shows how the counts vary with the sample of users.

## Scope decisions

- The comparison is BT against the ordinary maximal lottery. The robust lottery, language groups and the ρ sweep are out of scope.
- Top-5 is reported only for BT in RQ1, to match Huang et al. A lottery top-5 would need a second layer of definitions (iterated lotteries) and is not studied.
- Tie votes stay in the main analysis under each rule's own convention. There is no BT-without-ties analysis.
- Adding or flipping votes is future work.
