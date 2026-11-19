#!/usr/bin/env bash
# Reproduce everything: searches -> results/raw, then notebooks -> results/tables and results/figures.
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python

$PY -m pytest -q tests
$PY -m votedrop.experiments "$@"          # all parts by default: rq1 main baseline full

for b in notebooks/_build/make_0*.py; do $PY "$b"; done
for nb in notebooks/0*.ipynb; do
  .venv/bin/jupyter nbconvert --to notebook --execute --inplace \
      --ExecutePreprocessor.kernel_name=votedrop "$nb"
done
