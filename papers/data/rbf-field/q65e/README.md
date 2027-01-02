# Q65e reproduction guide

[Acceptance plan](PLAN.md) · [Research](RESEARCH.md) · [Equations](../MATH.md#q65e) · [Results](../DATAFLOW.md#q65e)

**Fresh checkout setup.** From the repository root, restore the [pinned public parts](../SPLIT-ASSETS.md) before running the commands below. Run `python -B tools/rbf-field/replay_split.py` and then `python -B tools/rbf-field/replay_split.py --check`. Use `--weights-only` on both commands for just the split model files. The public download excludes earlier private training kits.

## Audit trail

[Training counts and model digest](training.json) · [Weights](construction.npz) · [Inference settings](fit.json) · [Public code and model fingerprints](fingerprints.json) · [Inventory](inventory.json) · [Offsets and source reader](design.json) · [Menu counts](lists.json) · [Decision seal](seal.json) · [Shared code changes](dispatch.json)

Both Q65e replay kits are available on demand. The setup step restores all 17 numbered parts under [inputs](inputs/). They contain the synthetic reports, recorded choices, input receipts and Cloudflare BGE-M3 CLS vectors needed to verify the primary trial and day-removal study offline. The numerical replay uses the published model weights. Retraining uses separate earlier studies.

The original archives are byte-for-byte intact. Publication of these two kits supersedes the privacy notices in their embedded READMEs. The existing `--private` option takes an extracted input directory. The name `private-receipts.json` is part of the original format.

The [CLI change](dispatch.json) and [code fingerprints](fingerprints.json) cover the promoted dispatcher. The original pre-promotion Q65e dispatcher and receipts remain available at [9d3e353](https://github.com/yubi-OS/yubiOS/tree/9d3e3533ee4fdf4f08296d698a7ba4ea5c9a6451/papers/data/rbf-field/q65e). The Q65c and Q65d manifests remain unchanged. Replay accepts the exact earlier and current digests recorded for the shared Python modules. Their original results and models are unchanged. The preceding Q65d checkout was `61f74428638c5925dc8f189dd986174ad94e83cc`.

## Verification

Use Bash from the repository root with the [research dependencies](../../../../.github/lean/requirements-research.txt), `unzip` and `sha256sum`. Run the blocks in order in the same shell. The first block checks model and code fingerprints, recorded arithmetic and Q65e tests. For the full research suite, [restore the historical assets](../README.md) before running `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q tools/rbf-field`.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
q=papers/data/rbf-field/q65e
python -B "$t/replay_split.py"
python -B "$t/replay_split.py" --check
python -B "$t/q65d_replay.py" --q65e --fingerprints
python -B "$t/q65d_replay.py" --q65e
python -B "$t/q65e_analysis.py"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q "$t"/test_q65e*.py
```

## Reassemble and verify the inputs

The [archive checksums](inputs/SHA256SUMS) cover the complete ZIP files. Join every numbered part of each archive in order, verify both ZIPs before extraction, then check the 172 primary and 139 supplemental files in separate directories.

```bash
tmp=$(mktemp -d)
e="$tmp/primary"
u="$tmp/undated"
for name in ssm-q65e-inputs.zip ssm-q65e-undated.zip; do
  cat "$q/inputs/$name".part-* > "$tmp/$name"
done
(cd "$tmp" && sha256sum --check -) < "$q/inputs/SHA256SUMS"
unzip -q "$tmp/ssm-q65e-inputs.zip" -d "$e"
unzip -q "$tmp/ssm-q65e-undated.zip" -d "$u"
(cd "$e" && sha256sum -c SHA256SUMS)
(cd "$u" && sha256sum -c SHA256SUMS)
```

## Primary numerical replay

The primary archive contains six ordered Cloudflare BGE-M3 CLS streams. Source and span inputs were embedded afresh. Candidate and feedback vectors could be reused only for identical strings. Every arm incurs its full menu cost in the comparison.

```bash
python -B "$t/q65d_replay.py" --q65e --private "$e"
python -B "$t/q65e_analysis.py" --private "$e"
```

## Date sensitivity

[Design](UNDATED.md) · [Split counts](dated.json) · [Matched intervention](undated.json) · [Selection seal](undated-seal.json)

The supplement in `$u` supplies the reordered vector streams for the edited panel. The primary archive supplies the source materials and unchanged attribution test. Recompute the split, compare it with the published counts and run the matched study in a disposable checkout. The nested `numerical` flag inside the stored audit describes its arithmetic check only. Successful completion of the numerical replay additionally verifies the new selection seal and numerical outcomes.

```bash
split="$tmp/split.json"
python -B "$t/q65e_scope_check.py" --private "$e" --output "$split"
cmp "$split" "$q/dated.json"
python -B "$t/q65e_undated.py" "$e" "$u"
```

Both numerical runs should report `"numerical": true`, 222 paired comparisons and six passing checks each. The aggregate check in CI reports `"numerical": false` because it checks the stored results without regenerating predictions.

## Inference

Install the standard models and keep the checkout available for the remaining fitted heads. With this kit, `decode` and both endpoints of `judge` use Q65e at 29 offers by default. The source reader in `events` defaults to Q65e with exact span binding. See [compatibility and cost](../DATAFLOW.md#q65e-default). The kit's small local cache covers both routes in this example. The vector reader receives a single observation and its offered candidates. The source route requires the actual report. Retain the signed evidence trace, offsets and scope when using the source projection.

```bash
weights=$(mktemp -d)/weights
python -B "$t/ssm_weights.py" --install "$weights"
python -B "$t/q65e_default_check.py" "$e" "$weights"
python -B "$t/ssm.py" decode "$e/query.f32" --weights "$weights" --cache "$e/cache.json"
python -B "$t/ssm.py" events "$e/example.txt" --weights "$weights" --cache "$e/cache.json"

# Explicit controls on the same input and cache
for selector in q65e q65e-nine q56; do
  python -B "$t/ssm.py" decode "$e/query.f32" --weights "$weights" --cache "$e/cache.json" --selector "$selector"
done
python -B "$t/ssm.py" events "$e/example.txt" --q65e --weights "$weights" --cache "$e/cache.json"
```

The [default check](../../../../tools/rbf-field/q65e_default_check.py) verifies the automatic reader on every routed single-fact input and compares its menu and selected index with the sealed trial. It also checks the [recount](promotion.json) of shared and newly covered reports. The loss categories can overlap. This post-trial diagnostic leaves all six gates unchanged.

## Optional retraining and historical source audit

These steps require the earlier Q65c and Q65d kits, which remain separate from this publication. Neither numerical replay above needs them. Set `c1`, `c2`, `c3` to the three earlier Q65c kits in order (primary, confirmation and final). Set `d1` through `d4` to the four earlier Q65d kits (primary, confirmation, recovery and validation).

```bash
out=$(mktemp -d)
python -B "$t/q65e_fit.py" "$c1" "$c2" "$c3" "$d1" "$d2" "$d3" "$d4" "$out"
cmp "$out/construction.npz" "$q/construction.npz"
cmp "$out/training.json" "$q/training.json"
python -B "$t/q65e_source_audit.py" --private "$d1" "$d2" "$d3" "$d4"
```

## Tables

[Complete and paired outcomes](results.json) · [Independent recount](recount.json) · [Changes by field](mechanism.json) · [Errors and opportunity](diagnostics.json) · [Controlled ablations](ablation.json) · [Exact resampling check](precision.json) · [Retrospective source check](source-audit.json) · [Fresh matched evidence](warrants-results.json) · [Delivery and journal regression](delivery.json) · [Joint decision](gates.json)

In the tables, `stock` uses Q56 on nine offers, `q56` uses Q56 on 29 and `refit` uses the earlier refit. `nine` and `q65e` are the two new routes. The vector control `q65d` uses the last dual-margin rule. In the evidence tables `original` is the first Q65d reader and `q65d` is its recovery variant. The strict evidence comparison uses `original` and `q65c`.
