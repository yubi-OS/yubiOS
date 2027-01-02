#!/usr/bin/env bash
# Exercise the dispatched revision with repository inputs only. Numerical
# replays needing withheld observations are separate from this public suite.
set -euo pipefail

python=${PYTHON:-python3}
tools=tools/rbf-field
unset replay_tools
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset PYTHONOPTIMIZE PYTEST_ADDOPTS

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# Verify all 21 tracked ZIP and NPZ parts and their assembled hashes.
"$python" -B "$tools/replay_split.py" --check

# Select the CPU-specific references before any fit. The checkpoint tests
# and numerical replays must use the same profile, without fallback.
profile=$("$python" -B "$tools/refit_profiles.py" "$tmp/avx2")
case "$profile" in
  avx512) coretype=SkylakeX ;;
  avx2) coretype=Haswell ;;
  *) echo "Unknown refit profile: $profile" >&2; exit 1 ;;
esac
echo 'SSM public tests and published decisions through Q66d'
OPENBLAS_CORETYPE="$coretype" "$python" -B -m pytest -q -p no:cacheprovider --junitxml="$tmp/tests.xml" \
  "$tools"/test_*.py
# The frozen replay matrix runs Q39–Q42 at a different commit. Exercise
# those files here too. Q46 inputs and all four vector controls are required.
q46=papers/data/rbf-field/survival/inputs
(cd "$q46" && sha256sum --strict -c SHA256SUMS)
cat "$q46"/ssm-q46-inputs.zip.part-{00,01,02,03} > "$tmp/q46.zip"
echo "41b222de6ce7ef4f03ff37cc8a9e892e510aea833a711b95eedc9f6f543ca302  $tmp/q46.zip" | sha256sum --strict -c -
"$python" -m zipfile -e "$tmp/q46.zip" "$tmp/q46"
export Q46_INPUTS="$tmp/q46/work"
"$python" -B -m pytest -q -rs -p no:cacheprovider --junitxml="$tmp/early.xml" \
  "$tools"/test-{grounded,relations,corroborate,q45,q46,passive,entropy,entropy-flow,phase}.py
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
  "$python" -B "${replay_tools:-$tools}/q${q}_replay.py" "$@"
}
for q in 59 59m 60 60v; do
  replay "$q"
done

(
  export OPENBLAS_CORETYPE="$coretype"
  flags=()
  if [[ "$profile" == avx2 ]]; then
    flags=(--avx2)
  fi
  echo "Public source refits: $profile, OpenBLAS $OPENBLAS_CORETYPE"
  replay 61 "${flags[@]}"
  replay 62 "${flags[@]}"
  replay 63
  if [[ "$profile" == avx2 ]]; then
    replay_tools="$tmp/avx2/$tools"
  fi
  replay 64
  replay 64b
  replay 65
  replay 65 --guarded
  "$python" -B "$tools/q65_scope_check.py"
  replay 65b
  replay 65b --supplemental
)

replay 65c
replay 65c --confirmation
replay 65c --final
replay 65d
replay 65d --confirmation
replay 65d --recovery
replay 65d --validation
replay 65d --q65e
"$python" -B "$tools/q65e_analysis.py"


echo "Public replay Q66"
"$python" -B "$tools/q66_panel.py"
"$python" -B "$tools/q66_challenge.py"
"$python" -B "$tools/q66_replay.py"
# Own the third report in this fresh parent directory. A skipped child must
# not be able to skip its own inventory check or reuse an earlier report.
RBF_RECOVERY_XML="$tmp/recovery.xml" bash .github/lean/rbf-replay-late.sh
"$python" -B .github/lean/check_rbf_tests.py "$tmp/tests.xml" "$tmp/early.xml" "$tmp/recovery.xml"
