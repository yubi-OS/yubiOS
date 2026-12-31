#!/usr/bin/env bash
# Exercise the dispatched revision with repository inputs only. Numerical
# replays needing withheld observations are separate from this public suite.
set -euo pipefail

python=${PYTHON:-python3}
tools=tools/rbf-field
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset PYTHONOPTIMIZE PYTEST_ADDOPTS

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo 'Q47–Q65e public tests and published decisions'
"$python" -B -m pytest -q -p no:cacheprovider --junitxml="$tmp/tests.xml" \
  "$tools"/test_q{4[7-9],5[0-9],6[0-5]}*.py
"$python" -B .github/lean/check_rbf_later.py "$tmp/tests.xml"

# Q47–Q58v numerical replay needs private inputs. Q47/48 also publish
# manifests and independent audits that run directly against the public files.
for q in 47 48; do
  (cd "papers/data/rbf-field/q$q" && sha256sum -c SHA256SUMS)
  "$python" -B "$tools/q${q}_audit.py"
done
"$python" -B "$tools/q48_checks.py"

# Defaults verify public evidence. Q59m includes Q59d/p and Q62 includes
# Q62b. Q65c/d aggregate checks also verify each panel's fingerprints.
replay() {
  local q=$1
  shift
  echo "Public replay Q$q $*"
  "$python" -B "$tools/q${q}_replay.py" "$@"
}
for q in 59 59m 60 60v 61 62 63 64 64b 65; do
  replay "$q"
done
replay 65 --guarded
"$python" -B "$tools/q65_scope_check.py"
replay 65b
replay 65b --supplemental
replay 65c
replay 65c --confirmation
replay 65c --final
replay 65d
replay 65d --confirmation
replay 65d --recovery
replay 65d --validation
replay 65d --q65e
"$python" -B "$tools/q65e_analysis.py"
