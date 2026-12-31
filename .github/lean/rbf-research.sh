#!/usr/bin/env bash
# Check the newer studies at the dispatched revision. The frozen replay
# matrix predates these readers and has its own self-contained inputs.
set -euo pipefail

python=${PYTHON:-/usr/bin/python3}
data=papers/data/rbf-field
for study in conditioning grounded relations formation transport integration reconstruction symmetry; do
  (cd "$data/$study" && sha256sum -c SHA256SUMS)
done

node --test tools/rbf-field/review.test.mjs
"$python" tools/rbf-field/test-width-receipt.py
"$python" tools/rbf-field/test-decoder-profile.py
"$python" tools/rbf-field/test-formation.py
"$python" tools/rbf-field/test-transport.py
"$python" tools/rbf-field/test-integration.py
# The standalone suite treats T5 as optional. CI requires its loss and gradient test.
"$python" -c 'from transformers import T5Config, T5ForConditionalGeneration'
"$python" tools/rbf-field/test-reconstruction.py -v
"$python" tools/rbf-field/reconstruction_audit.py
"$python" tools/rbf-field/test-group.py
"$python" tools/rbf-field/group_audit.py

node tools/rbf-field/penalized.mjs > "$RUNNER_TEMP/penalty.json"
cmp "$RUNNER_TEMP/penalty.json" "$data/reconstruction/penalty.json"
"$python" tools/rbf-field/integration_audit.py
