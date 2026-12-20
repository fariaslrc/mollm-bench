#!/usr/bin/env bash
# The gate. One command, run from the repository root, on a clean tree.
# A skipped test counts as a failure.
set -u

cd "$(dirname "$0")/.."

output=$(python -m pytest 2>&1)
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

echo "GATE: PASS"
