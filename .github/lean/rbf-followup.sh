#!/usr/bin/env bash
# Offline OMN-272–275 checks. Parent has verified both ZIPs and installed weights.
set -euo pipefail
python=${PYTHON:-python3}
tools=tools/rbf-field
data=papers/data/rbf-field/followup
scratch=${1:?expected the late replay scratch directory}
verify() {
  (
    cd "$data/$1"
    test "$(cut -c67- SHA256SUMS | LC_ALL=C sort -u | wc -l)" -eq "$2"
    sha256sum --strict --quiet -c SHA256SUMS
  )
}
verify calibration 8
verify vector 9
verify lexical 14
verify expansion 14

# The nested pytest modules refit direction, replay the vector worker and
# recount both lexical panels. Also rebuild both menu trials from the keys.
"$python" -B -m zipfile -e "$scratch/ssm-q65e-inputs.zip" "$scratch/primary"
"$python" -B "$tools/followup_expansion.py" "$scratch/primary" "$scratch/isolation-weights"
"$python" -B "$tools/followup_expansion.py" "$scratch/primary" "$scratch/isolation-weights" --paired
