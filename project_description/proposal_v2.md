# How Stable Are Top LLM Rankings? Comparing Social-Choice Ranking Rules Under Vote Dropping

CS 2360r Project Proposal, version 2 · Team 5 (Faye Fang, Evonne Chen) · Nov 19, 2026 · @Faye Fang

## 1. Motivation

We ask whether newer ranking rules for LLM leaderboards avoid the weakness Huang et al. (2026) found in Bradley–Terry (BT): a top model that depends on a handful of votes.

Top ranks on leaderboards such as LMArena matter. Labs market them, the press reports them, and companies use them to pick models. Yet under BT, the rule Arena uses, dropping 2 of 57,477 votes (0.003%) changes the top model (Huang et al., 2026).

A second line of work argues that BT is the wrong rule. BT gives each model one score, so it forces all preferences into one line even when they are cyclic. Liu, Su et al. (2025) show that a BT-style reward model cannot represent cyclic preferences, while a Nash-equilibrium rule can (NLHF; Munos et al., 2024). Khalaf et al. (2026) bring the same idea to evaluation with the maximal lottery, a classic social-choice rule, and propose robust lotteries that protect the worst-off user group. Liu, Gemp et al. (2025) propose a related game-theoretic evaluation.

Each new rule is robust in its own sense: to shifts in the user mix (Khalaf et al.) or to redundant prompts (Liu, Gemp et al.). None has been given Huang et al.'s test. The closest follow-up, Oyarhoseini et al. (2026), extends the test to adding and flipping votes but studies BT only.

The same quantity already has a name in each field. Statistics calls it the Maximum Influence Perturbation (Broderick et al., 2020). Social choice calls it the margin of victory, or destructive control by deleting voters (Xia, 2012; Hemaspaandra et al., 2007). Our project connects the two: one quantity, measured for a statistical rule and two voting rules on the same votes.

## 2. Research questions

Main question: on the same Arena votes, how many votes must be dropped to change the top-1 and top-5 under BT, maximal lotteries and robust lotteries? We call this number the drop count. A smaller drop count means a more fragile rule.

- **RQ1 (Replication).** Does BT's fragility hold on newer Arena data? We run Huang et al.'s method on the 2025 release and compare with their 2 of 57,477.
- **RQ2 (Comparison).** On one shared set of votes:
  - **RQ2a.** How do the drop counts of BT and the maximal lottery compare?
  - **RQ2b.** How does the drop count of the robust lottery change as ρ grows from 0 to 0.4 to 1?
- **RQ3 (Why).** Where do the dropped votes come from? We check model pairs with few votes, small language groups, and tie votes.

Hypotheses.

- **H1.** The maximal lottery's drop count is set by the winner's smallest head-to-head lead. BT pools information across pairs; the lottery does not.
- **H2.** The drop count falls as ρ grows. A larger ρ makes the rule lean on small language groups, and small groups have few votes. Robustness to the user mix may cost robustness to vote dropping.

## 3. Rules and definitions

We test each rule as published and fix one definition of a top-k change per rule.

Both lotteries take one input, the majority margin matrix of Khalaf et al. Here w_ij is the number of votes where model i beat model j, and n_ij = w_ij + w_ji.

$$
M_{ij} = \frac{w_{ij} - w_{ji}}{n_{ij}}, \qquad M_{ji} = -M_{ij}
$$

| Rule | Source | Output | Top-1 changes when | Top-5 changes when |
| --- | --- | --- | --- | --- |
| BT | Arena; Huang et al. (2026) | A score per model | A different model has the highest score | The set of the five highest scores changes |
| Maximal lottery | Fishburn (1984); Khalaf et al. (2026) | A probability over models | A different model has the highest probability | The top-5 set from iterative maximal lotteries changes (Lanctot et al., 2023) |
| Robust lottery, ρ = 0, 0.4, 1 | Khalaf et al. (2026) | A probability over models | Same as maximal lottery | Same as maximal lottery |

Notes on the definitions.

- **Condorcet winner.** If one model has a positive margin against every other model, the maximal lottery puts probability 1 on it. Then top-1 is that model.
- **Strict changes only.** A margin of exactly zero leaves several lotteries optimal, so the result would depend on the LP solver. We count a change only when the new top model is strictly ahead.
- **Second indicator for lotteries.** We also report when the support of the lottery (the bipartisan set) changes. This is a weaker event than a top-1 change.
- **Iterative maximal lotteries.** Solve the lottery, remove its winners, and solve again. If a tier is tied, the top-5 set includes every model in the tiers that cover the first five places.
- **Robust lottery at ρ = 0.** It mixes per-language margin matrices by each language's share of votes. This is not identical to the maximal lottery on pooled votes, so we compute both and report whether they agree. After dropping votes we recompute the language shares, since the whole pipeline is rerun on the remaining votes.
- **Margins.** We use Khalaf et al.'s normalized margins with their Laplace smoothing (η = 1). Unnormalized margins (Lanctot et al.) give the same Condorcet winner, because only the signs matter. They can differ only when the lottery is mixed, and we report them as a contrast in that case.

## 4. Data

All experiments use [arena-human-preference-140k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k): 135,634 votes on 53 models, April to July 2025. An outside analysis reports that about 27.5% of the votes are ties (Tie or Both Bad). We confirm both figures when we load the data.

| Experiment | Votes | Models | Rules | Purpose |
| --- | --- | --- | --- | --- |
| RQ1 | All 135,634 | 53 | BT | Direct comparison with Huang et al.'s 57,477 votes |
| Main (RQ2, RQ3) | Khalaf et al.'s subset: 37,109 votes in English, Polish, Russian, Chinese | 23 | BT, maximal lottery, robust lottery | All rules on one shared set of votes |
| Secondary | All 135,634 | 53 | BT, maximal lottery | Does the BT vs. lottery result hold at full scale? |

We do no cleaning beyond what each rule requires, and we report how many votes each filter removes.

- **Ties.** BT keeps ties, counted as one win and one loss as on Arena. The lotteries ignore ties by definition, since n_ij counts only decided votes. Dropping a tie can change BT but never a lottery.
- **Same-votes check.** We also fit BT without ties, so that every rule sees exactly the same votes.
- **Reporting.** The main number is a count of votes. Percentages use the total votes of the experiment as the denominator, for every rule.
- **Preprocessing check.** We first reproduce Khalaf et al.'s per-language vote counts (Table B.2). Their paper does not say whether 37,109 includes ties; the reproduction will tell us.
- **Full-scale caveat.** With 53 models some pairs have few or no votes, so a strict Condorcet winner may not exist. Khalaf et al. restrict to 23 models for this reason. That is why the full-scale run is secondary.

## 5. Method

For every rule we search for a small set of votes whose removal changes the top-k, remove it, and recompute the rule to confirm. Every number we report is therefore a verified upper bound on the true drop count, as in Huang et al.

**The quantity.** The drop count is the smallest number of votes whose removal changes the top-k. It depends only on the rule and the votes, not on the search algorithm. Finding it exactly would mean trying every subset of votes, which is infeasible, so each field uses a search suited to its rule.

**Search, by rule.**

1. **BT.** AMIP with Huang et al.'s code. AMIP estimates each vote's influence on the score gap between two models, drops the most influential votes, and refits.
2. **Maximal lottery with a Condorcet winner.** Read the winner's lead in votes over each opponent from the vote table. The smallest lead is a lower bound on the drop count: while every lead stays positive, the winner stays at probability 1. We drop that many votes plus one, re-solve the LP, and continue with step 3 if the top-1 has not changed.
3. **Maximal lottery without a Condorcet winner, and robust lotteries.** Greedy dropping. At each step, drop one vote from the cell that most lowers the winner's worst-case margin under the rule, then re-solve the LP. Stop when the top-k changes.

**Cells.** Votes on the same model pair, with the same winner and in the same language group, are interchangeable for these rules. With 23 models and 4 languages there are about 2,000 cells, so the greedy search tries about 2,000 candidates per step instead of 37,109.

**Are the numbers comparable?** The algorithms differ because the rules differ. BT is a smooth statistical model, so derivatives (influence functions) work. A voting rule changes only when a vote count crosses zero, so counting works. Both measure the same quantity. The risk is that one search is weaker and makes its rule look sturdier than it is. We check this in two ways.

- We run the greedy search on BT as well and compare it with AMIP. Close numbers mean the comparison does not depend on the search.
- For the maximal lottery, the Condorcet lower bound shows how tight the greedy result is.

**Reading the results.** If the more fragile rule's upper bound is below the other rule's lower bound, the conclusion is certain. Otherwise we state it as: under the same search effort, we found no smaller set.

**Baseline.** We compare with random drops: 1% of votes, and the same number of votes as the worst-case set, each repeated many times. This shows that fragility comes from specific votes, not from dropping in general.

**RQ3.** For every dropped set we record the model pair, the language group, whether the vote is a tie, and how many votes that pair has in total.

**Validation.** Before any dropping, we check our BT fit against the public leaderboard and our lotteries against Khalaf et al.'s Figure 4.

## 6. Plan

The first step is a short diagnostic, because its answers decide which search branch each rule needs.

1. **Diagnostic.** Load the data and build the vote tables. Answer three questions: is there a Condorcet winner with 23 models and with 53 models; what is the winner's lead over each opponent; do the pooled maximal lottery and the robust lottery at ρ = 0 agree.
2. **Fit and validate.** Fit all rules. Match the public leaderboard and Khalaf et al.'s vote counts and lottery weights.
3. **RQ1.** Reproduce Huang et al.'s 2-vote result on the 55k data with their code, then run BT on all 135,634 votes.
4. **RQ2a.** On the main set, run the drop search for BT and the maximal lottery, top-1 then top-5.
5. **RQ2b.** Run the drop search for robust lotteries at ρ = 0, 0.4 and 1.
6. **Checks.** Greedy on BT against AMIP; BT without ties; random-drop baselines; the secondary full-scale run.
7. **RQ3.** Describe the dropped votes.
8. **Write-up.** Figures for the poster and paper.

The main deliverable is one table: rule, original top-1, drop count, bound type (lower and upper, or upper only), new top-1. A second table does the same for top-5.

## 7. Limitations and future work

- **Upper bounds.** Our drop counts are verified upper bounds. A smaller set may exist that the search did not find. Only the maximal lottery with a Condorcet winner also has a lower bound.
- **Our own greedy criterion.** We found no published algorithm for the drop count of maximal or robust lotteries. The greedy criterion for robust lotteries is our design and must be validated on data.
- **One grouping.** Language is the only group label in the data, so RQ2b tests robust lotteries on language groups only.
- **One dataset.** All comparisons use one Arena release.
- **Style-controlled BT.** It is optional. It belongs to RQ1 only, and each vote carries covariates, so votes are not interchangeable and the cell shortcut does not apply.
- **Future work.** Adding and flipping votes, as Oyarhoseini et al. (2026) do for BT; exact or certified drop counts for lotteries; other group labels.

## References

- Broderick, Giordano & Meager (2020). [An automatic finite-sample robustness metric](https://arxiv.org/abs/2011.14999).
- Fishburn (1984). Probabilistic social choice based on simple voting comparisons. Review of Economic Studies 51(4).
- Freund & Hopkins (2023). [Towards practical robustness auditing for linear regression](https://arxiv.org/abs/2307.16315).
- Hemaspaandra, Hemaspaandra & Rothe (2007). [Anyone but him: The complexity of precluding an alternative](https://arxiv.org/abs/cs/0507027).
- Huang, Shen, Wei & Broderick (2026). [Dropping just a handful of preferences can change top LLM rankings](https://arxiv.org/abs/2508.11847). ICLR.
- Khalaf, Wang, Halpern, Shapira, Calmon & Procaccia (2026). [Robust AI evaluation through maximal lotteries](https://arxiv.org/abs/2602.21297).
- Lanctot et al. (2023). [Evaluating agents using social choice theory](https://arxiv.org/abs/2312.03121).
- Liu, Gemp et al. (2025). [Re-evaluating open-ended evaluation of large language models](https://arxiv.org/abs/2502.20170). ICLR.
- Liu, Long, Shi, Su & Xiao (2025). [Statistical impossibility and possibility of aligning LLMs with human preferences](https://arxiv.org/abs/2503.10990).
- Moitra & Rohatgi (2023). [Provably auditing ordinary least squares in low dimensions](https://arxiv.org/abs/2205.14284). ICLR.
- Munos et al. (2024). [Nash learning from human feedback](https://arxiv.org/abs/2312.00886). ICML.
- Oyarhoseini, Lin & Karimi (2026). [A unified perturbation framework for analyzing leaderboard stability and manipulation](https://arxiv.org/abs/2605.15761).
- Siththaranjan, Laidlaw & Hadfield-Menell (2024). [Distributional preference learning](https://arxiv.org/abs/2312.08358). ICLR.
- Xia (2012). [Computing the margin of victory for various voting rules](https://econcs.seas.harvard.edu/resource/xiaec12pdf). ACM EC.
- Data: [lmarena-ai/arena-human-preference-140k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k). Vote and tie counts are as reported by an outside analysis and will be confirmed on loading; see also [LMArena's data release post](https://news.lmarena.ai/opendata-july2025).
