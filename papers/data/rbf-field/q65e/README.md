# Q65e reproduction guide

[Acceptance plan](PLAN.md) · [Research](RESEARCH.md) · [Equations](../MATH.md#q65e) · [Results](../DATAFLOW.md#q65e)

## Audit trail

[Training counts and model digest](training.json) · [Weights](construction.npz) · [Inference settings](fit.json) · [Public code and model fingerprints](fingerprints.json) · [Inventory](inventory.json) · [Offsets and source reader](design.json) · [Menu counts](lists.json) · [Decision seal](seal.json) · [Shared code changes](dispatch.json)

The repository retains the historical models, source code, hashes and aggregate evidence. The private inputs contain synthetic text, selected indices and raw float32 vectors. Keep them private. A public replay checks arithmetic and hashes. Only the private replay regenerates individual predictions. The Q65c and Q65d manifests remain unchanged. Replay accepts the exact earlier and current digests recorded for the shared Python modules. Their original results and models are unchanged. The preceding Q65d checkout was `61f74428638c5925dc8f189dd986174ad94e83cc`.

## Verification

Use a checkout of PR 342 with the existing NumPy and CPU PyTorch environment. Run from the repository root, with one BLAS thread.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
q=papers/data/rbf-field/q65e
python -B "$t/q65d_replay.py" --q65e --fingerprints
python -B "$t/q65d_replay.py" --q65e
python -B "$t/q65e_analysis.py"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q "$t"
```

The file-by-file input receipts are inside the private kit. The public check alone cannot authenticate its contents. Set `e` to the directory extracted from `ssm-q65e-inputs.zip`. The archive contains six ordered Cloudflare BGE-M3 CLS streams. Source and span inputs were embedded afresh. Candidate and feedback vectors could be reused only for identical strings. Every arm incurs its full menu cost in the comparison.

```bash
(cd "$e" && sha256sum -c SHA256SUMS)
python -B "$t/q65d_replay.py" --q65e --private "$e"
python -B "$t/q65e_analysis.py" --private "$e"
```

Set `c1`, `c2`, `c3` to the three earlier Q65c kits in order (primary, confirmation and final). Set `d1` through `d4` to the four earlier Q65d kits (primary, confirmation, recovery and validation).

```bash
out=$(mktemp -d)
python -B "$t/q65e_fit.py" "$c1" "$c2" "$c3" "$d1" "$d2" "$d3" "$d4" "$out"
cmp "$out/construction.npz" "$q/construction.npz"
cmp "$out/training.json" "$q/training.json"
python -B "$t/q65e_source_audit.py" --private "$d1" "$d2" "$d3" "$d4"
```

## Date sensitivity

[Design](UNDATED.md) · [Split counts](dated.json) · [Matched intervention](undated.json) · [Selection seal](undated-seal.json)

Set `u` to the extracted private supplement `ssm-q65e-undated.zip`. It supplies the reordered vector streams for the edited panel. The primary archive supplies the source materials and unchanged attribution test. Recompute the split, compare it with the published counts and run the matched study in a disposable checkout. The nested `numerical` flag inside the stored audit describes its arithmetic check only. Successful completion of the private command additionally verifies the new selection seal and numerical outcomes.

```bash
(cd "$u" && sha256sum -c SHA256SUMS)
split=$(mktemp)
python -B "$t/q65e_scope_check.py" --private "$e" --output "$split"
cmp "$split" "$q/dated.json"
python -B "$t/q65e_undated.py" "$e" "$u"
```

## Inference

Install the shared base models. The reader also loads the checked-in Q65d and Q65e weights relative to the checkout. The kit's small local cache covers both routes in this example. The vector reader receives a single observation and its offered candidates. The source route requires the actual report. Retain the signed evidence trace, offsets and scope when using the source projection.

```bash
weights=$(mktemp -d)/weights
python -B "$t/ssm_weights.py" --install "$weights" --q65b
for selector in q65e-nine q65e; do
  python -B "$t/ssm.py" decode "$e/query.f32" --weights "$weights" --cache "$e/cache.json" --selector "$selector"
done
python -B "$t/ssm.py" events "$e/example.txt" --q65e --weights "$weights" --cache "$e/cache.json"
```

## Tables

[Complete and paired outcomes](results.json) · [Independent recount](recount.json) · [Changes by field](mechanism.json) · [Errors and opportunity](diagnostics.json) · [Controlled ablations](ablation.json) · [Exact resampling check](precision.json) · [Retrospective source check](source-audit.json) · [Fresh matched evidence](warrants-results.json) · [Delivery and journal regression](delivery.json) · [Joint decision](gates.json)

In the tables, `stock` uses Q56 on nine offers, `q56` uses Q56 on 29 and `refit` uses the earlier refit. `nine` and `q65e` are the two new routes. The vector control `q65d` uses the last dual-margin rule. In the evidence tables `original` is the first Q65d reader and `q65d` is its recovery variant. The strict evidence comparison uses `original` and `q65c`.
