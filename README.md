# How Stable Are Top LLM Rankings?

CS 2360r course project, Team 5 (Faye Fang, Evonne Chen).

We measure how many votes must be dropped to change the top model on an LLM leaderboard, under three ranking rules run on the same LMArena votes: Bradley–Terry (BT), the maximal lottery, and the robust lottery of Khalaf et al. (2026). The test is the one Huang et al. (2026) applied to BT.

## Result

On 37,109 votes (23 models, 4 prompt languages), Gemini 2.5 Pro is the top model under every rule. To change that:

| Rule | Votes to change the top-1 | Votes to change the top-5 |
| --- | --- | --- |
| BT | 195 (upper bound) | 26 |
| Maximal lottery | 10 (exact) | 4 |
| Robust lottery, ρ = 0 | 6 (exact) | 2 |
| Robust lottery, ρ = 0.4 | 3 | 1 |
| Robust lottery, ρ = 1 | 2 (exact) | 1 |

- The rules proposed as more principled or more robust than BT are far easier to flip by dropping votes.
- The dropped votes sit in one model pair, in Russian or Chinese, where that pair has 6 to 9 decided votes.
- Dropping 5% of votes at random almost never changes the top model under any rule.
- In 500 bootstrap resamples of the votes, every lottery needs fewer votes than BT. BT keeps the same top model in all of them; the maximal lottery in 71%.
- Three short propositions explain the gap: a lower bound from the closest pair, the leverage of one vote, and why a larger ρ can only weaken the top model's guarantee.
- Our BT code reproduces Huang et al.: 2 of 57,477 votes on their data. On the 2025 data BT needs 62 of 135,634.

![Main comparison](results/figures/main_comparison.png)

Full results: [`project_description/results.md`](project_description/results.md).

## Documents

| File | What it is |
| --- | --- |
| `project_description/proposal_v2.md` | The plan, updated to match what was run |
| `project_description/results.md` | Results, how certain each number is, limitations, poster guide |
| `project_description/项目理解文档.md` | Chinese explainer: concepts, method, decisions, results |
| `project_description/archive/` | The v1 proposal and slides |
| `reference paper/README.md` | The cited papers and where to download them |

## Layout

| Path | What it holds |
| --- | --- |
| `src/votedrop/data.py` | Downloads the votes and builds vote-count tables |
| `src/votedrop/rules.py` | BT, maximal lottery, robust lottery, iterative lotteries |
| `src/votedrop/search.py` | Drop searches: AMIP and greedy for BT; lower bound and three searches for lotteries; random drops |
| `src/votedrop/experiments.py` | Runs every experiment and writes `results/raw/*.json` |
| `src/votedrop/bootstrap.py` | Repeats the main experiment on resampled votes |
| `src/votedrop/style.py` | Figure style |
| `notebooks/` | One notebook per step; they read `results/raw/`, show tables and save figures |
| `notebooks/_build/` | Scripts that generate the notebooks |
| `results/raw/` | Search outputs (JSON) and run logs |
| `results/tables/`, `results/figures/` | Every table (CSV) and figure (PDF and PNG) |
| `tests/` | Hand-checkable cases for the rules, the searches and the propositions |
| `data/` | Downloaded votes (not tracked) |

## Reproduce

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e .
.venv/bin/python -m ipykernel install --user --name votedrop
./run_all.sh
```

`run_all.sh` runs the tests, all searches (about 10 minutes on a laptop), the bootstrap (about 70 minutes on 8 cores) and all notebooks. `SKIP_BOOTSTRAP=1 ./run_all.sh` skips the bootstrap. The first run downloads the vote-level columns of two datasets into `data/` (about 15 MB).

To run one part: `.venv/bin/python -m votedrop.experiments rq1` (or `main`, `baseline`, `full`). `baseline` needs `main` to have run.

To change a figure without rerunning the searches, open the notebook in `notebooks/` and run it; it only reads `results/raw/`.

## Notebooks

| Notebook | Question | Main output |
| --- | --- | --- |
| `00_diagnostic.ipynb` | Is the data what we expect? Is there a Condorcet winner? | `diagnostic.png` |
| `01_rq1_bt_replication.ipynb` | RQ1: does BT's fragility hold on newer data? | `rq1_bt.png` |
| `02_main_comparison.ipynb` | RQ2: drop counts of all rules on the same votes | `main_comparison.png`, `random_baseline.png` |
| `03_rq3_dropped_votes.ipynb` | RQ3: where the dropped votes come from, and why | `rq3_mechanism.png` |
| `04_bootstrap.ipynb` | Do the drop counts depend on this sample of votes? | `bootstrap.png` |

## Method in brief

- **Drop count.** The smallest number of votes whose removal changes the top-k. Every reported count is verified: the votes are removed and the rule recomputed.
- **BT.** AMIP (Broderick et al., 2020; Huang et al., 2026) on vote counts, checked against a greedy search with exact refits and an exhaustive check of all one- and two-vote sets.
- **Lotteries.** A lower bound from the top model's worst-case margins, and three searches for an upper bound. A top-1 change counts only if it holds in every optimal lottery.
- **Bootstrap.** The main experiment repeated on votes resampled with replacement, by vote and by session.
- **Propositions.** Stated and proved in `project_description/results.md`, section 11; checked in `tests/test_propositions.py`.
- **Data.** `lmarena-ai/arena-human-preference-140k`, restricted to Khalaf et al.'s 23 models and 4 languages for the main comparison. Margins, smoothing and tie handling follow their released code.

## Data and licences

The votes come from [lmarena-ai/arena-human-preference-140k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k) (CC BY 4.0) and [lmarena-ai/arena-human-preference-55k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k). Neither the data nor the reference PDFs are stored in this repository.
