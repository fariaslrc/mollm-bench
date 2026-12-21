#!/usr/bin/env bash
# The gate. One command, run from the repository root, on a clean tree.
# A skipped test counts as a failure. Style and coverage are part of it, not a later step.
set -u

cd "$(dirname "$0")/.."

if ! python -m ruff check .; then
  echo "GATE: FAIL (style)"
  exit 1
fi

if ! python -m ruff format --check .; then
  echo "GATE: FAIL (formatting)"
  exit 1
fi

output=$(python -m coverage run -m pytest 2>&1)
status=$?
echo "$output"

if [ $status -ne 0 ]; then
  echo "GATE: FAIL (tests)"
  exit 1
fi

if echo "$output" | grep -Eq '[0-9]+ skipped'; then
  echo "GATE: FAIL (a skipped test counts as a failure)"
  exit 1
fi

if ! python -m coverage report; then
  echo "GATE: FAIL (total coverage below the floor)"
  exit 1
fi

python -m coverage json -o coverage.json --quiet
if ! python scripts/check_coverage.py; then
  rm -f coverage.json
  echo "GATE: FAIL (a module is below its floor)"
  exit 1
fi
rm -f coverage.json

echo "GATE: PASS"
