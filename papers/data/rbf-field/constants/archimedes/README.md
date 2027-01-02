# G5 · Archimedes, displacement and Basel

[Results across S0–S15](../../DATAFLOW.md#g5) · [Derivations](../../MATH.md#g5) · [Frozen plan](PLAN.md) · [Post hoc exchange](CROSS.md)

**Retain Q56.** The reader that compares a query directly to two opposing references recovered 350/360 new standardized receipt pairs against 299 for the earlier offset. On controlled original wording it recovered 396/768 against 229, with 20 fully reversed pairs against ten. On two identical candidates in the separate Q56 vocabulary it recovered only 47/128 against 103 for Q56. Treat both the old and the new vector choices as unverified proposals.

## Public checks and inference

Run from the repository root with the same CPU environment as [the transfer studies](../transfer/README.md). The command without data regenerates the public panels, checks their hashes, reruns the geometric tests, recomputes the blocked statistics from published counts, and checks agreement of the summaries. The numerical measurements require the recorded inputs.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/ssm.py archimedes
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q tools/rbf-field/test_ssm_arch*.py
python -B tools/rbf-field/ssm.py archimedes --read query.f32 sender0.f32 sender1.f32
```

For the last command supply three files, each containing one 1,024-coordinate little-endian float32 embedding from the same encoder. The last two identify opposite sender readings of a **separate** enrollment example in the known registry. Changing their order changes the meaning of sender zero. Exclude the enrolled example from evaluation. The JSON output contains a sender index, signed margin, distance to the tie plane and a false verification flag. This command neither trains nor changes the default decoder. No network calls occur.

## Numerical replay

Unpack the private archives into separate directories. Verify each SHA256SUMS file inside its own directory. Set RAW and EXCHANGE to the two unpacked directories. OLD optionally points to the previous transfer archive.

```bash
python -B tools/rbf-field/ssm.py archimedes --raw "$RAW" --exchange "$EXCHANGE" --history "$OLD"
```

| Input archive | SHA-256 | Contents |
|---|---|---|
| ssm-g5-archimedes-inputs.zip | 8557e3000080d0be5b7f82c0d5576e062408acb7835edf2ff3b270df351e5a7e | 3,264 embeddings, original Q56 weights, generated panels |
| ssm-g5-wording-inputs.zip | daf9b91db813844204c649f4854d21586fda4cfa5f0466f6070f22c54f25b887 | 1,536 additional query embeddings |
| ssm-constraint-transfer-inputs.zip | 06c8f2a3ece9b9375b951fa3a3d29a37e8e354661573739bc4f8856f013178bd | 4,840 historical embeddings |

The private archives contain the original Cloudflare outputs. The public design is deterministic. For a fresh collection generate the text batches with tools/rbf-field/ssm_arch_panel.py and ssm_arch_crossed.prepare. A new collection needs its own results and hashes. Keep the existing locks intact. The G5 scripts compare aggregate numbers with absolute tolerance 1e-10 and relative tolerance 1e-9 for floating-point results. Use a single BLAS thread and the recorded versions for a comparable replay.

## What each result measures

| Evidence | Scope |
|---|---|
| [Design](design.json) and [capture](capture.json) | Main ordered text digest, reference digest, model, pooling, frozen fit and private batch hashes |
| [Historical check](history.json) | 413 old pairs, 29 held-out references, interval bounds, original grammar and sensitivity to enrollment |
| [Geometry](geometry.json) | 961 broken chords, 1,088 signed Walsh exchanges, pentagon, Fibonacci, spiral, lift precision, Gaussian, Basel, heat, variance and both 216-digit integers |
| [Primary receipts](primary-receipts.json) and [replica receipts](replica-receipts.json) | Both potential receipts in each non-enrollment context |
| [Primary originals](primary-originals.json) and [replica originals](replica-originals.json) | Both potential senders in each of eight sentence forms, split by voice and first mention |
| [Q56](q56.json) | Two-option restricted ranking using the original checkpoint |
| [Primary flow](primary-flow.json) and [replica flow](replica-flow.json) | Sixteen stage observers, learned source mask, twenty proposal and readback combinations, event tables |
| [Primary D1–D4](primary-movement.json) and [replica D1–D4](replica-movement.json) | Key mass, decision geometry, schedules and return movement |
| [Exchange lock](exchange-lock.json) and [outcomes](exchange.json) | Paired wording intervention at fixed registry and shipment, excluded from primary acceptance |

A reader name beginning with p uses only passive references, and mix varies grammatical construction. The number gives the count of opposing pairs. Mean uses an averaged direction. Cov additionally adjusts it for midpoint covariance. Nearest picks the closest midpoint before reading its ordered direction. The chord reader always uses just the first passive pair. A change row lists offset successes, chord successes and the number of pairs in a registry.

For the flow tables, each four-report journal combines two styles in one context with two more in another. Reversing the journal supplies matched observations. Each line appears once. Parsed counts and sites stay fixed. The table identifies each feasible partition together with the sender and site of the first report. A table can agree even when other roles are wrong. The mask statistics evaluate learned support directly. Final conditional tables instead use the enumerated constraints after the last receiver. The direction-by-direction displacement path in D4 follows the chord proposal and its emitted text separately from the source-assisted stage trace.
