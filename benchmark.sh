#!/bin/bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"

if ! .venv/bin/python -c "import seaborn" 2>/dev/null; then
  python3 -m venv .venv
  .venv/bin/pip install seaborn
fi

exec .venv/bin/python benchmark.py "$@"