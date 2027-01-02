#!/usr/bin/env bash
# Recount public decisions from the recorded inputs and frozen model choices.
set -euo pipefail
python=${PYTHON:-python3}
tools=tools/rbf-field
data=papers/data/rbf-field
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE

# The Q65e manifest names reconstructed ZIPs. Assemble only in scratch.
inputs="$PWD/$data/q65e/inputs"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for archive in ssm-q65e-inputs.zip ssm-q65e-undated.zip; do
  cat "$inputs/$archive".part-* > "$tmp/$archive"
done

# A truncated manifest can pass sha256sum -c on the surviving entries alone.
verify() {
  local manifest=$1 entries=$2
  if [[ $(cut -c67- "$manifest" | LC_ALL=C sort -u | wc -l) -ne $entries ]]; then
    echo "Expected $entries entries in $manifest" >&2
    exit 1
  fi
  sha256sum --strict -c "$manifest"
}
(cd "$tmp" && verify "$inputs/SHA256SUMS" 2)
verify "$data/q66b/study.sha256" 82
verify "$data/q66c/study.sha256" 39
verify "$data/q66c/trial/study.sha256" 61
verify "$data/REPLAY-OUTPUTS.sha256" 56

# Verify inputs before --repeat, which can create missing panel outputs.
# check_rbf_later.py also rebuilds the Q66b vector scores and Q66c trial
# selection, ablation and budget comparisons directly from public decisions.
echo 'Public replay Q66b'
"$python" -B "$tools/q66b_count.py" "$data/q66b" --check
"$python" -B "$tools/q66b_evaluate.py" --repeat
"$python" -B "$tools/q66b_prose.py"
"$python" -B "$tools/q66b_clock_holdout.py" --check

echo 'Public replay Q66c pilot'
"$python" -B "$tools/q66c_bind.py" --check
"$python" -B "$tools/q66c_challenge.py" | cmp - "$data/q66c/challenge-results.json"
"$python" -B "$tools/q66c_unknown.py"
"$python" -B "$tools/q66c_unknown.py" --transfer-replay
"$python" -B "$tools/q66c_score.py"
"$python" -B "$tools/q66c_regret.py"

echo 'Public replay Q66c source trial'
"$python" -B "$tools/q66c_source_trial.py"

echo 'OMN-250 registered sources and complete held-out recount'
(cd "$data/q66d/partition" && verify SHA256SUMS 14)
"$python" -B "$tools/partition_panel.py"
"$python" -B "$tools/partition_panel.py" --contributors
"$python" -B "$tools/partition_replay.py" recount

echo "SSM recovery archive and historical follow-ups"
bash .github/lean/rbf-recovery.sh

echo 'OMN-250 fit, isolated inference, control and return replay'
isolated="$data/q66d/isolation"
(cd "$isolated" && verify SHA256SUMS 20)
"$python" -B "$tools/isolation_run.py" verify
"$python" -B "$tools/isolation_audit.py" check
"$python" -B "$tools/ssm_weights.py" --install "$tmp/isolation-weights"
"$python" -B "$tools/isolation_control.py" "$tmp/isolation-weights" "$isolated/cloud" --verify

echo 'OMN-259 intake readiness only'
"$python" -B "$tools/prose_intake.py"

echo 'OMN-268 family choice, paid evidence and semantic delivery'
(cd "$data/revisit" && verify SHA256SUMS 32 && cd family && verify SHA256SUMS 12)
"$python" -B "$tools/family_revisit.py"
"$python" -B "$tools/family_receiver.py"
node "$tools/paid_revisit.mjs" --check
node "$tools/occupation_revisit.mjs" check
"$python" -B "$tools/occupation_check.py"
"$python" -B "$tools/occupation_score.py" check
"$python" -B "$tools/revisit_messages.py" check

echo 'OMN-272–275 calibration, downstream vector fit, lexical and expansion trials'
bash .github/lean/rbf-followup.sh "$tmp"
