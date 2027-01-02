#!/usr/bin/env bash
# Offline checks independent of the retained historical decisions.
set -euo pipefail
python=${PYTHON:-python3}
tools=tools/rbf-field
data=papers/data/rbf-field/recovery-audit
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="$PWD/$tools${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE PYTEST_ADDOPTS

(
  cd "$data"
  # A digest check alone would accept a truncated inventory.
  test "$(cut -c67- SHA256SUMS | LC_ALL=C sort -u | wc -l)" -eq 139
  sha256sum --strict --quiet -c SHA256SUMS
  cd early
  sha256sum --strict --quiet -c PARTS.sha256
)

report=()
if [[ -n "${RBF_RECOVERY_XML:-}" ]]; then
  report=(--junitxml="$RBF_RECOVERY_XML")
fi
"$python" -B -m pytest -q -p no:cacheprovider "${report[@]}" "$tools/tests"
"$python" -B "$tools/check_recovery.py"
"$python" -B "$tools/recover_decoder.py" --check --vectors
"$python" -B "$tools/recover_survival.py"
"$python" -B "$tools/recover_mid.py"
"$python" -B "$tools/recover_feedback.py"
"$python" -B "$tools/recover_offers.py" --check
"$python" -B "$tools/recovered_weights.py" check
"$python" -B "$tools/q18_recheck.py"
"$python" -B "$tools/return_recheck.py" recount
