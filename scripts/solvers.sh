#!/usr/bin/env bash
# The five baselines against the real libraries. Not part of the gate, which installs none.
#
#   pip install -e ".[dev,solvers]" -c scripts/solvers-versions.txt
#   bash scripts/solvers.sh
#
# A skipped test counts as a failure, and the module that speaks to the libraries is held here to
# the floor the gate holds every other module to.
set -u

cd "$(dirname "$0")/.."

output=$(python -m coverage run --data-file=.coverage.solvers -m pytest tests_solvers tests/test_solvers.py 2>&1)
status=$?
echo "$output"

if [ $status -ne 0 ]; then
  echo "SOLVERS: FAIL (tests)"
  exit 1
fi

if echo "$output" | grep -Eq '[0-9]+ skipped'; then
  echo "SOLVERS: FAIL (a skipped test counts as a failure)"
  exit 1
fi

python -m coverage json --data-file=.coverage.solvers --fail-under=0 -o coverage.json --quiet
python scripts/check_coverage.py --libraries
status=$?
rm -f coverage.json .coverage.solvers
if [ $status -ne 0 ]; then
  echo "SOLVERS: FAIL (the module is below its floor)"
  exit 1
fi

echo "SOLVERS: PASS"
