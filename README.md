# How sensitive are Arena leaderboard winners to vote deletion?

CS 2360r, Team 5.

Chatbot Arena ranks language models from votes in which a user compares two models. We compare two ways of turning those votes into a leaderboard, **Bradley–Terry (BT)** and the **maximal lottery**, by asking how many votes must be removed to displace each rule's top model, and whether the votes that move one rule move the other.

## Main results

| Question | Data | Result |
|---|---|---|
| RQ1: BT on the complete releases | 57,477 votes (55k release) | top-1 changes after removing 2 votes, top-5 after 3 |
| | 135,634 votes (2025 release) | top-1 changes after 62 votes, top-5 after 20 |
| RQ2: BT vs maximal lottery | 46 models, 128,971 votes | BT leader displaced by 77 votes (upper bound); lottery leader by exactly 13 |
| RQ3: same deletions, both rules | same | the two deletion sets share no vote, and each moves only its own rule |
| Session bootstrap, 200 resamples | same | BT median 76 votes, lottery median 8 |

## Where to read

| File | What it is |
|---|---|
| [project_description/proposal.md](project_description/proposal.md) | research questions, data and methods |
| [project_description/results.md](project_description/results.md) | all results with tables and figures |
| [project_description/项目理解文档.md](project_description/项目理解文档.md) | the whole project explained in Chinese, with small worked examples |
| [notebooks/01_data.ipynb](notebooks/01_data.ipynb) | data description and the cohort selection, step by step |
| [notebooks/02_results.ipynb](notebooks/02_results.ipynb) | every result table and figure, plus a re-check of the deletion sets |
| [poster/CS2360-Conference-Poster.pdf](poster/CS2360-Conference-Poster.pdf) | the conference poster (also as SVG and PNG) |

## Reproduce

Requires Python 3.11 or later.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[notebooks]"

./run_all.sh              # tests, data description, RQ1, RQ2, RQ3   (about 1 minute)
./run_all.sh bootstrap    # 200-replicate session bootstrap           (about 1 hour)
```

The first run downloads the votes from Hugging Face into `data/` (two parquet files, about 14 MB; only the vote columns, not the conversations). `data/` is not tracked by git.

To run one part:

```sh
.venv/bin/python -m pytest -q                              # tests only
.venv/bin/python -m votedrop.experiments cohort            # data description and cohort
.venv/bin/python -m votedrop.experiments rq1               # RQ1
.venv/bin/python -m votedrop.experiments main              # RQ2 and RQ3
.venv/bin/python -m votedrop.bootstrap --replicates 20     # a short bootstrap
.venv/bin/python -m nbconvert --to notebook --execute --inplace notebooks/*.ipynb   # refresh the notebooks
```

All results are deterministic; the bootstrap uses a fixed seed.

The poster reads its numbers from `results/`, so rebuild it after rerunning the study:

```sh
.venv/bin/python poster/make_poster.py                                   # writes the SVG
rsvg-convert -f pdf -o poster/CS2360-Conference-Poster.pdf poster/CS2360-Conference-Poster.svg
```

## What each stage writes

| Stage | Tables in `results/tables/` | Figures in `results/figures/` | Used for |
|---|---|---|---|
| `cohort` | `data_description.csv`, `excluded_models.csv` | `data` | data section |
| `rq1` | `rq1.csv` | | RQ1 table |
| `main` | `closest_matchups.csv`, `main.csv`, `lottery_stages.csv`, `removal_curve.csv`, `dropped_votes.csv`, `cross.csv` | `cross` | RQ2 table, RQ3 figure |
| `bootstrap` | `bootstrap.csv` | `bootstrap` | bootstrap figure |

`results/raw/*.json` holds the complete output of each stage, including every deleted vote. Figures are saved as PDF and PNG.

## Code

| File | Contents |
|---|---|
| `src/votedrop/data.py` | download and load votes; `VoteTable` (win and tie counts per pair); `coverage_cohort` (the RQ2 selection rule) |
| `src/votedrop/rules.py` | BT fit; margins, maximal lottery, possible leaders and bipartisan set over all optimal lotteries |
| `src/votedrop/search.py` | `bt_change` (AMIP), `lottery_change` (lower bound, witness, exhaustive check), `bipartisan_change` |
| `src/votedrop/experiments.py` | the stages `cohort`, `rq1`, `main` and their figures |
| `src/votedrop/bootstrap.py` | session bootstrap and its figure |
| `src/votedrop/style.py` | figure style and output helpers |
| `tests/test_votedrop.py` | 21 tests: hand-checkable cases and brute-force checks of the searches |

## How to read the counts

Every deletion count was checked by removing the votes and recomputing the rule.

- **Upper bound**: the removal works, but a smaller one may exist. All BT counts are upper bounds (AMIP is a heuristic).
- **Exact**: we also proved that no smaller removal works. The lottery counts on the original data are exact.

Because of this, the ratio of the BT count to the lottery count is not a measure of relative stability. RQ3 is the like-for-like comparison.

## Data and references

- Votes: [lmarena-ai/arena-human-preference-55k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k) and [lmarena-ai/arena-human-preference-140k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k).
- [Huang et al. (2026)](https://arxiv.org/abs/2508.11847): the BT deletion analysis we replicate.
- [Lanctot et al. (2023)](https://arxiv.org/abs/2312.03121): evaluating models with social-choice rules.
- [Khalaf et al. (2026)](https://arxiv.org/abs/2602.21297): maximal lotteries on Arena data; margin convention and the bipartisan set.

More papers are listed in `reference paper/README.md`.
