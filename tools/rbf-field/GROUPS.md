# Replaying the group action study

[Measurements and interpretation](../../papers/data/rbf-field/symmetry/REPORT.md) · [Mathematics](../../papers/data/rbf-field/MATH.md#group-actions-and-semantic-transport)

Run from the repository root using the [existing CPU environment](RECONSTRUCTION.md). The first level requires Python 3.12, numpy, scipy and CPU torch and needs no external models or network. Keep Python assertions enabled.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/symmetry
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test-group.py"
python "$t/group_audit.py"
```

The public audit reconstructs the expected directed events, checks proposals against logits, scores all dense outputs, checks the transfer ledger, and verifies paired intervals and return changes. It does not refit on the reported scores. The input archive is separate from the historical binary release.

## Exact input replay and single-query use

Extract pr342-group-replay.zip (SHA-256 65a3e2b7589b027d6331f99eb84d437887ddb23fcb476830d9c3edf7caac4972) into work/. It contains the 12 embedding banks, first-pass memory and generated-string inputs. No training checkpoint is needed for this level.

```bash
unzip -n pr342-group-replay.zip -d work
(cd work && sha256sum -c GROUP-SHA256SUMS)
w=work/group
python "$t/group_replay.py" "$w"
head -c 4096 "$w/held.f32" > work/query.f32
python "$t/group_reader.py" work/query.f32 "$w" --mode mean
python "$t/group_reader.py" work/query.f32 "$w" --mode relative
```

The replay checks the input hashes, recomputes all fitted readers, reproduces both panels and the trace, and reuses archived dense strings and actual output embeddings. Continuous comparisons allow relative 2e-5 and absolute 2e-6 drift. Decisions must agree exactly. For cross-machine SVD differences, check reported ranks and use the pinned environment. A changed live embedding is a fresh experiment. The pinned archive is the comparison point.

The CLI accepts one finite nonzero 1024-D little-endian float32 vector, an RBF1 packet or EV01/EV02. Its default bank is the first study dictionary. The mean and nearest modes require only bank.json and bank.f32. Relative also needs frames and cross, each with its JSON text and f32 companion. No held-out answers or other queries are loaded. Use --evidence claims.json for one separate source in the existing [reader format](RECONSTRUCTION.md). A bound statement bypasses proposal generation. Unsupported inputs remain abstained even when a candidate is present.

For a new dictionary use --manifest work/custom.manifest containing a JSON object with keys cases and sha256. Cases are unique triples [actor, regular past-tense verb, patient] with simple distinct names. Supply work/custom.json with four strings per triple in the exact order returned by group_bank.prompts(cases, ["{}."]) and work/custom.f32 in the same order. The hash binds the vector bytes. The caller is responsible for their semantic provenance. Both directions must be meaningful and the simple past and past participle must match. Neither verification nor open-domain detection comes from a high score.

## Fresh live run and decoder interventions

For the optional generation level, restore the original assets and pinned FLAN-T5-small directory as in [INTEGRATION.md](INTEGRATION.md). Place the archived adapter in work/ordered/34245/correct.pt or reproduce it using [RECONSTRUCTION.md](RECONSTRUCTION.md). Both generation scripts check the model digests. Use transformers 4.57.3 for the cached cross-attention API. Use a new directory for every live run. The following calls require the account credentials named in review_bank.py and incur Workers AI embedding usage. They send public synthetic text and generated hypotheses.

```bash
w=work/fresh-group
out=work/fresh-scores
mkdir "$w" "$out"
python "$t/group_bank.py" "$w"
python "$t/group_transfer.py" "$w"
python "$t/review_bank.py" "$w"/{frames,cross,held,bank,receipt,probe,grida,gridb,senta,sentb}.json
python "$t/group_dense.py" "$w" work
python "$t/group_cross.py" "$w" work "$out"
python "$t/review_bank.py" "$w"/{dense,intervention}.json
python "$t/group_freeze.py" "$w" "$out"
python "$t/group_trace.py" "$w" "$out"
python "$t/group_transfer.py" "$w" "$out"
python "$t/group_returns.py" "$w" "$out"
python "$t/group_audit.py" --dir "$out" --write
```

To rerun generation offline, point the dense and cross scripts at a scratch copy of the input archive and use a fresh output directory. Compare strings.json, slots.npy, permutation.json and cross-attention.json before reusing the cached output embeddings. The study reused 288 prior rows and requested 1,343 new rows (96 queries, 48 keys, 48 receipts, 173 unique baseline strings, 816 replication rows and 162 unique intervention strings). No training calls, labels or evidence went to the embedding service.

## Signed products

Use the same CPU environment and input archive as above. From the repository root, the following audit uses only tracked files through the first four Python commands. The final two commands check the archive, refit in temporary directories and compare the results to the ledgers.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/phase
w=work/group
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test-group.py"
python "$t/test-phase.py"
python "$t/phase_audit.py"
python "$t/phase_native.py"
python "$t/phase_audit.py" --work "$w"
python "$t/phase_native.py" --work "$w"
```

To reproduce the two prediction freezes and the subsequent outcome joins in a fresh directory, use the following sequence. Keep assertions enabled.

```bash
out=$(mktemp -d)
python "$t/phase_freeze.py" "$w" "$out"
python "$t/phase_audit.py" --dir "$out" --write
python "$t/phase_native.py" --dir "$out" --freeze "$w"
python "$t/phase_native.py" --dir "$out" --write
```

For a single row try the commands below. Modes phase (two frames), native (local products in the original frame) and anchor (independent voice axis, negative result) need the same training files as relative. Each accepts the existing manifest and evidence options. The default remains mean. An unverified proposal may coexist with abstention.

```bash
head -c 4096 "$w/held.f32" > work/query.f32
python "$t/group_reader.py" work/query.f32 "$w" --mode phase
python "$t/group_reader.py" work/query.f32 "$w" --mode native
python "$t/group_reader.py" work/query.f32 "$w" --mode anchor
```

[Results](../../papers/data/rbf-field/phase/REPORT.md) · [Equations](../../papers/data/rbf-field/MATH.md#signed-products-and-semantic-direction)
