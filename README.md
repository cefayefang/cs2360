# How sensitive are Arena leaderboard winners to vote deletion?

CS 2360r, Team 5. We compare two ways of turning Chatbot Arena votes into a leaderboard, Bradley–Terry (BT) and the maximal lottery, by asking how many votes must be removed to displace each rule's top model.

- [project_description/proposal.md](project_description/proposal.md): research questions, data and methods.
- [project_description/results.md](project_description/results.md): the results.
- [project_description/项目理解文档.md](project_description/项目理解文档.md): the whole project explained in Chinese, with small worked examples.

## Reproduce

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
./run_all.sh              # tests, cohort, RQ1, RQ2 + RQ3: about a minute
./run_all.sh bootstrap    # 200-replicate session bootstrap: slow, uses 6 processes
```

The vote files in `data/` are downloaded on first use (two small parquet files; the conversations are not downloaded).

## Layout

| Path | Contents |
|---|---|
| `src/votedrop/data.py` | download and load votes, vote-count tables, the RQ2 cohort rule |
| `src/votedrop/rules.py` | BT fit; maximal lottery, possible leaders and bipartisan set over all optimal lotteries |
| `src/votedrop/search.py` | deletion searches: AMIP for BT; lower bound, witness and exhaustive check for the lottery |
| `src/votedrop/experiments.py` | stages `cohort`, `rq1`, `main` (RQ2 and RQ3) and the RQ3 figure |
| `src/votedrop/bootstrap.py` | session bootstrap and its figure |
| `src/votedrop/style.py` | figure style and output helpers |
| `tests/` | hand-checkable cases and brute-force checks of the searches |
| `results/raw/` | full JSON output, including every deleted vote |
| `results/tables/` | CSV tables: `cohort`, `rq1`, `main`, `closest_matchups`, `dropped_votes`, `cross`, `bootstrap` |
| `results/figures/` | `cross` (RQ3) and `bootstrap`, as PDF and PNG |

Every deletion count is checked by actually removing the votes and recomputing the rule. A count is labelled exact only when a proved lower bound equals it; otherwise it is an upper bound.
