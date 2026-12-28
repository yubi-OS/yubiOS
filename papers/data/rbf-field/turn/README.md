# Projected readers · SSM workflow and replay

[Dataflow](../DATAFLOW.md#projected-readers) · [Equations](../MATH.md#projected-readers) · [Runtime](../../../../tools/rbf-field/ssm.py) · [Primary plan](PLAN.md) · [Follow-up plan](relative/PLAN.md)

Two explicit selectors extend the existing `decode` and `judge` commands for Q55b transfers. Q59 remains paused. The experiment leaves `auto`, Q56, Q58, the lossless codecs, the embedding provider and the workbook unchanged.

| Selector | Generated keys for a single ordinary event | How the decision is made |
|---|---:|---|
| `auto` | 9 | Q56 when installed, otherwise cosine |
| `q56` | 9 | Global reference center and signed role evidence |
| `projected` | 14 | Project away the local mean axis of six matched wording pairs before evaluating signed role evidence |
| `relative` | 16 | Start with projection. A pair of relative-clause probes can override the direction when it beats the other 14 keys |

The original nine entries remain the only deliverable options. One literal swap is already among them. The extra counts refer to distinct keys before cache reuse, not API request counts. A near-exact original match or non-event takes the old path and skips the new probes. An offline cache missing a required key fails explicitly. The conservative judgment gate checks the delivered caption’s own cosine. Generated outputs stay unverified.

## Try the CLI offline

Use the PR checkout and the private archive `ssm-turn-inputs.zip` (SHA-256 `7eb575381760c7ab84cccdd0fde4e9bd34ff1b57a9eb9f03979c4bf6c0e8afbb`). Extract it outside the checkout and run `sha256sum -c SHA256SUMS` there. From the repository root, set `cache` to that extracted directory. The [example builder](../../../../tools/rbf-field/turn_example.py) writes to a new directory under a temporary location. It checks the generated keys against the original receipts.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
cache=/path/to/extracted/directory
example="$(mktemp -d)/example"
python -B tools/rbf-field/turn_example.py "$cache" "$example" --case relative-033
for reader in auto q56 projected relative
do
    python -B tools/rbf-field/ssm.py decode "$example/source.f32" \
        --weights "$cache/weights" --cache "$example/cache.json" --selector "$reader"
done
```

Case `relative-033` reads “During the craft market, it was Nora to whom Esme showed 8 cards.” The first three settings returned “8 cards were shown to Esme by Nora.” The relative reader returned “Esme showed 8 cards to Nora.” All four returned nine options and `verified=false`. This example was selected after scoring. Change the case ID to any of `relative-000` through `relative-255` for another report. A single-case cache covers that input only.

## Verify the evidence

The run used Python 3.12.16, NumPy 2.3.5 and CPU PyTorch 2.10. From the checkout with the workbook and preceding experiments present, use the following for the public checks.

```bash
python -B tools/rbf-field/turn_replay.py
python -B -m unittest discover -s tools/rbf-field -p 'test_turn*.py'
```

The public path recomputes the [earlier prior sweep](field.json) from the archived Nexus and Powers geometry. It independently parses the sealed captions in both panels, verifies the decision and return receipts, and recomputes accuracy, paired intervals and conditional judgments. It does not recreate the encodings.

```bash
python -B tools/rbf-field/turn_replay.py --private "$cache"
```

The private path also rebuilds proposals, geometry, role projections, controls, return decisions and two-vector calls from frozen weights and cached Cloudflare BGE-M3 CLS float32 arrays. It checks the independent [distance calculation](../../../../tools/rbf-field/turn_direct.py) and [relative selection](../../../../tools/rbf-field/turn_followup.py) and reruns all three receivers. It makes no network calls. Exact numerical receipts can depend on the backend. Earlier caches used for historical overlap screening are outside the archive. Raw arrays and weights stay outside Git.

## Order of decisions

| Run | Before collection | Before feedback | Before scoring | Measurements |
|---|---|---|---|---|
| Projection | [Panel](https://github.com/yubi-OS/yubiOS/commit/088471a13187dddfbbe4b54e5b65761f8c3f7ae2) | [Lists](https://github.com/yubi-OS/yubiOS/commit/450330a51eb4c7a8ae0a26fdc081a9482f7d2324) | [Choices](https://github.com/yubi-OS/yubiOS/commit/7fd41dd28ed414dbea38fe43bbb5f19f12b5190d) | [Outcomes](results.json) · [Independent arithmetic](direct.json) · [SSM judgments](workflow.json) · [Returns](transport.json) |
| Relative clauses | [Panel](https://github.com/yubi-OS/yubiOS/commit/bde82325a5fb2724647017ef27119c41aa5457d2) | [Lists](https://github.com/yubi-OS/yubiOS/commit/66b987ba205202ac556fb6aee18015109258fe16) | [Choices](https://github.com/yubi-OS/yubiOS/commit/f5df3ace6246e8321a6b11addecbd4a53d5fdb3d) | [Outcomes](relative/results.json) · [Independent gate](relative/direct.json) · [Returns](relative/transport.json) |

The second test follows analysis of the first. Its target grammar is overrepresented by design. The two panels have different roles in the decision and should be reported separately.
