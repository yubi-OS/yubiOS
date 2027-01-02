# Q66d offline numerical replay

[Restorer](../../../../tools/rbf-field/q66d_restore.py) · [Input and archive hashes](inputs/manifest.json) · [Outcomes](README.md) · [Earlier inputs](../REPLAY-INPUTS.md)

Use this route to check **individual decisions**, including incorrect readbacks. The [short recount](README.md#reproduction-and-cosine-differences) starts with recorded choices. This run starts with the recorded input vectors, regenerates the two sets of choices, then checks the sender and receiver arrays. It makes no service calls. Re-encoding with a live model is a separate drift test.

## Run from the repository root

Prepare the [research environment](../../../../.github/lean/requirements-research.txt), [original assets and split files](../SPLIT-ASSETS.md) first. Work outside the checkout. If the earlier inputs and weights are already installed, start with the Q66d command and point the variables at those directories.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
scratch=$(mktemp -d)
base="$scratch/inputs"
weights="$scratch/weights"
python -B "$t/restore_inputs.py" "$base"
python -B "$t/ssm_weights.py" --install "$weights"
python -B "$t/q66d_restore.py" "$base" --replay "$weights"
python -B "$t/q66d_restore.py" "$base" --check
```

The earlier kits supply Q65e `primary/`, Q66b `prior/` and Q66c `trial/`. The Q66d command adds `d/`, `transfer/` and `extension/` under the same base. Omitting `--replay` restores just the 20 new files. The final check verifies the stored parts and all 20 existing files without creating missing files. A missing, extra or damaged part fails verification. An existing damaged output also fails before any missing files are installed.

Verify the separate source path with `python -B tools/rbf-field/q66d_span_study.py` and `python -B tools/rbf-field/q66d_evidence.py`. These compare the [per-report spans](span-traces.json) and [evidence decisions](evidence-traces.json) against the checked-in dependency arcs and source panels. They need no vector restoration.

## What the nine parts contain

| Directory | Ordered streams | Vectors |
| --- | --- | ---: |
| `d/` | 320 queries, 2,409 candidate keys, 477 feedback keys | 3,206 |
| `transfer/` | 288 queries, 1,851 candidate keys, 697 feedback keys | 2,836 |
| `extension/` | 114 reference and restored captions, 777 verb edits, 9 lexical control captions | 900 |

Each stream pairs an ordered JSON list with a little-endian float32 matrix of width 1,024. The 6,942 rows occupy 28,434,432 bytes after restoration. All coordinates in these streams can be represented exactly in IEEE binary16. The packer converts back to float32 and compares **every byte**, including the sign of zero, before accepting that encoding. This property is specific to the saved streams. A new stream with any inexact coordinate fails packing. The restored files are checked against the original [routing](routing-receipts.json), [transfer](transfer-receipts.json), [residual](residual-inputs.json) and [lexical](lexical.json) fingerprints where recorded.

The two remaining files are NumPy archives under `extension/`. Open both with `allow_pickle=False`.

* `residual-trace.npz` contains 224 row IDs into the ordered Q66c reports followed by open probes, the 56 verbs, initial choices' readbacks, proposed verbs, scores, residual norms and readbacks. The two methods are residual and alignment, each with up to three edits. Attempt index −1 marks unused positions.
* `residual-receiver.npz` contains the nine arm names, receiver status and 56 verb scores per arm and row. Status −1 means the initial key was unavailable, 0 means no reading, 1 means a residual below threshold and 2 means an alternative was proposed.

The nine parts total 13,476,895 bytes and restore 29,031,121 bytes. They exclude acquisition fragments and duplicate copies of earlier banks. The [lexical proxy](LEXICAL.md) derives terms from the restored source bytes in order. The replay rebuilds the packets locally, avoiding a second copy of their source and dense channels.

## Verification results

The clean Q66d restoration matched all 20 original files byte for byte. The full replay reproduced both ordered receipt files byte for byte in a temporary directory. It recovered the two selected costs of 16 and 32. The refit uses the Q66c training stream and checks the fit fingerprint before evaluating the supplement. The [sender](RESIDUAL.md) and [receiver](../../../../tools/rbf-field/q66d_residual_receiver.py) matched both stored traces, including 1,278 attempted edits. Discrete fields must agree exactly. The numerical trace checks allow absolute error up to `1e-10` with zero relative tolerance. The lexical comparison reconstructed all four packet variants on 224 reports and matched the published decision counts and scalar differences. Wall-clock timings are outside the equality checks.

To recreate the transport archive from the original streams, use `python -B tools/rbf-field/q66d_restore.py "$base" --pack "$scratch/repacked"` with a new destination. Compare the restored file digests first. Compressor versions can change ZIP bytes.

These comparisons verify the recorded experiments. They reuse earlier facts and participants and provide no independent test of generalization.
