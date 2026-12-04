# How Sensitive Are Arena Leaderboard Winners to Vote Removal?

**Bradley–Terry versus Maximal Lotteries**

*Faye Fang & Evonne Chen · Harvard University · CS 2360r (Team 5)*

This repository contains the complete code, unit tests, notebooks, and raw experimental outputs for studying finite-sample vote-removal sensitivity on LMArena (Chatbot Arena). We compare the platform's weighted **Bradley–Terry (BT)** model against **maximal lotteries** by measuring how many individual human votes must be removed to displace each rule's top-ranked model, and whether the votes that overturn one rule affect the other.

---

## Key Findings

| Experiment | Sample | Main Result |
|---|---|---|
| **RQ1: BT replication & update** | 55k release (64 models, 57,477 votes) | Top-1 flips in **$\le 2$** deletions (0.003%); top-5 in **$\le 3$** (exact match to Huang et al., 2026) |
| | 2025 release (53 models, 135,634 votes) | Top-1 flips in **$\le 62$** deletions (0.046%); top-5 in **$\le 20$** (0.015%) |
| **RQ2: Same-vote comparison** | 46-model cohort (128,971 votes) | Lottery top-1 displaced in **exactly 13** votes (0.010%; bipartisan set in **exactly 8**); BT top-1 in **$\le 77$** (0.060%) |
| **RQ3: Cross-application** | Same cohort | **Zero overlap** between the 13 lottery votes and 77 BT votes; each set alters only its own rule |
| **Session bootstrap** | 200 resamples of 110,358 sessions | Median deletions: **76** (BT) vs. **8** (lottery); BT $>$ lottery in **196/196** unique-leader resamples |

---

## Repository Structure

```text
.
├── pyproject.toml            # Package metadata and dependencies (Python >= 3.11)
├── run_all.sh                # One-command reproduction script
├── src/votedrop/             # Core Python package
│   ├── data.py               # Hugging Face download, VoteTable, maximum-clique cohort
│   ├── rules.py              # Weighted BT Newton solver; maximal lottery LPs & bipartisan set
│   ├── search.py             # AMIP search (BT) and exact branch-and-prune search (lottery)
│   ├── experiments.py        # Cohort, RQ1, RQ2, and RQ3 pipelines + figures
│   ├── bootstrap.py          # 200-replicate session-level bootstrap (seed 2360)
│   └── style.py              # Plot styling and I/O helpers
├── tests/
│   └── test_votedrop.py      # 21 unit tests (including brute-force checks on small tables)
├── notebooks/
│   ├── 01_data.ipynb         # Step-by-step data inspection and cohort selection
│   └── 02_results.ipynb      # Walkthrough of all results and verification of deletion sets
└── results/
    ├── raw/                  # Complete JSON outputs (every deleted vote & all 200 resamples)
    ├── tables/               # CSV tables for cohort stats, RQ1, RQ2, RQ3, and bootstrap
    └── figures/              # Saved PDF and PNG figures
```

*Note:* Raw vote parquet files are downloaded automatically into `data/` on first run (~14 MB; vote metadata only, no conversation text) and are excluded from git.

---

## Installation & Quick Start

Requires **Python 3.11+**.

```bash
# 1. Create a virtual environment and install the package
python3 -m venv .venv
.venv/bin/python -m pip install -e .

# Optional: include Jupyter support for running the notebooks
.venv/bin/python -m pip install -e ".[notebooks]"

# 2. Run the 21 unit tests and reproduce cohort, RQ1, RQ2, and RQ3 (~1 minute on CPU)
./run_all.sh

# 3. Reproduce the 200-replicate session bootstrap (deterministic seed 2360; ~1 hour)
./run_all.sh bootstrap
```

### Running Individual Stages

```bash
# Unit tests only (21 tests)
.venv/bin/python -m pytest -q

# Individual experiment stages
.venv/bin/python -m votedrop.experiments cohort
.venv/bin/python -m votedrop.experiments rq1
.venv/bin/python -m votedrop.experiments main

# Quick smoke-test of the session bootstrap (e.g., 20 replicates)
.venv/bin/python -m votedrop.bootstrap --replicates 20

# Re-execute the notebooks in place
.venv/bin/python -m nbconvert --to notebook --execute --inplace notebooks/*.ipynb
```

---

## Outputs

| Stage | CSV Tables (`results/tables/`) | Raw JSON (`results/raw/`) | Figures (`results/figures/`) |
|---|---|---|---|
| `cohort` | `data_description.csv`, `excluded_models.csv` | `cohort.json`, `coverage.json` | `data.{pdf,png}` |
| `rq1` | `rq1.csv` | `rq1.json` | — |
| `main` | `closest_matchups.csv`, `main.csv`, `lottery_stages.csv`, `removal_curve.csv`, `dropped_votes.csv`, `cross.csv` | `main.json`, `cross.json` | `cross.{pdf,png}` |
| `bootstrap` | `bootstrap.csv` | `bootstrap.json` | `bootstrap.{pdf,png}` |

---

## Interpreting Deletion Counts

Every reported deletion count is verified by removing those exact votes from the dataset and recomputing the rule from scratch:

- **Exact** (maximal lottery on the original cohort): a proved analytical/branch-and-prune lower bound matches a verified deletion set, certifying that no smaller set exists.
- **Upper bound** (all BT counts via AMIP, plus bootstrap lottery replicates hitting the 5,000-state search cap): a verified deletion set works, though a smaller set may exist.

Because BT counts are upper bounds while original lottery counts are exact, we do not divide one count by the other as a relative-stability ratio; RQ3's cross-application experiment provides the direct like-for-like comparison.

---

## Data & Key References

- **Datasets (Hugging Face):** [`lmarena-ai/arena-human-preference-55k`](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k) and [`lmarena-ai/arena-human-preference-140k`](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k) (Chiang et al., 2024).
- **AMIP & BT fragility:** Broderick, Giordano, and Meager (2020), *An Automatic Finite-Sample Robustness Metric*; Huang, Shen, Wei, and Broderick (2026), *Dropping Just a Handful of Preferences Can Change Top Large Language Model Rankings* (ICLR 2026).
- **Maximal lotteries for AI evaluation:** Fishburn (1984); Laffond, Laslier, and Le Breton (1993); Brandl, Brandt, and Seedig (2016); Lanctot et al. (2025); Khalaf et al. (2026), *Robust AI Evaluation through Maximal Lotteries*.
