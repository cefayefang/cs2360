#!/usr/bin/env bash
# Reproduce every result. Usage:
#   ./run_all.sh              tests, cohort, RQ1, RQ2 + RQ3 (about a minute)
#   ./run_all.sh bootstrap    200-replicate session bootstrap (slow)
set -euo pipefail
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
    PY=.venv/bin/python
else
    PY=python3
fi
case "${1:-main}" in
    main) "$PY" -m pytest -q && "$PY" -m votedrop.experiments cohort rq1 main ;;
    bootstrap) shift; "$PY" -m votedrop.bootstrap "$@" ;;
    *) echo "Usage: $0 [main | bootstrap [--replicates N] [--workers N]]" >&2; exit 2 ;;
esac
