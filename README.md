# How Stable Are Top LLM Rankings?

CS 2360r, Team 5. We measure how many votes must be dropped to change the top model under
Bradley–Terry, maximal lotteries and robust lotteries, on the same LMArena votes.
The plan is in `project_description/proposal_v2.md`; `project_description/项目理解文档.md` explains it in Chinese.

## Layout

| Path | What it holds |
| --- | --- |
| `project_description/` | Proposal v2, the Chinese explainer, and `archive/` with the v1 proposal and slides |
| `reference paper/` | The papers the proposal cites |
| `src/votedrop/` | All logic: `data.py` (votes and vote tables), `rules.py` (BT and the lotteries), `style.py` (figure style) |
| `notebooks/` | One notebook per step; they call `votedrop`, show tables and save figures |
| `results/figures/`, `results/tables/` | Every figure (PDF and PNG) and table (CSV) the notebooks produce |
| `tests/` | Small hand-checkable cases for the rules |
| `data/` | The downloaded votes (not tracked) |

## Run

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e .
.venv/bin/python -m pytest -q tests
.venv/bin/jupyter lab notebooks/
```

The first notebook downloads the vote-level columns of
`lmarena-ai/arena-human-preference-140k` (14 MB) into `data/`.

## Notebooks

| Notebook | Step | Status |
| --- | --- | --- |
| `00_diagnostic.ipynb` | Data checks, Condorcet winners, the winner's leads, robust lottery across ρ | done |
