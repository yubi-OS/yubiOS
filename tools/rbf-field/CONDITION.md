# Q39 · Run the five decoders

These are CPU research models for the Schema.org definition bank. Use the [results](../../papers/data/rbf-field/conditioning/REPORT.md) to interpret generated text. It can omit or contradict the source. The original vector, source and verified data remain authoritative.

## Start with the archived weights

Run from the repository root. The tested environment used Python 3.12, CPU PyTorch 2.8, NumPy 2.3.5, SciPy 1.17 and openpyxl. For the reader alone install NumPy and PyTorch. No key, training or download from an inference service is required.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=papers/data/rbf-field/conditioning
t=tools/rbf-field
python "$t/condition.py" demo "$d" A B C D E --index 4
python "$t/condition.py" demo "$d" An Bn Cn Dn En --index 4 --profile
python "$t/condition-review.py" /tmp/Q39-review.html
```

Open the generated HTML locally for all 254 terms. Search by term or source, filter the fixed 24-term audit, compare input charts or inspect where the family votes disagree. The first 32 have an additional landmark view. Scores in the header always describe direct generation over all 254 terms.

The index runs from 0 through 253 in the frozen field order. The demo reveals the term and definition only after generation. A uses decoder.py. B uses fixed memory at both layers. C supplies six distinct views. D predicts four masked tokens in parallel. E scores five block proposals from D using C. The suffix n selects the native fit. Use one name for a single model. Each fit reads the reference frame from width/bge-m3-bank.zip. The compressed PyTorch archives contain weights, vocabulary and topic order, loaded with weights_only. E requires C and D. Never use untrusted weights.

## Decode a vector or export an RBF profile

Supply a JSON array of 1,024 finite numbers from the same BGE-M3 CLS basis. The norm must be positive. For a local example, extract the first held-out vector as follows.

```sh
PYTHONPATH="$t" python -c 'import json,condition as c; _,x,_,q=c.bank();print(json.dumps(x[q[0]].tolist()))' > /tmp/input.json
python "$t/condition.py" decode "$d" A B C D E --vector /tmp/input.json
python "$t/condition.py" export "$d" C --vector /tmp/input.json > /tmp/profile.json
python "$t/condition.py" read "$d" B C D E --vector /tmp/profile.json
```

Use one arm for export. The profile has a landmark frame ID and 64 ordered kernel readings. A native profile must be read with a native model. This interface uses its own format. The profile is a lossy projection. It does not provide confidentiality. The experimental --verified option for C, D and E appends caller-supplied lowercase vocabulary words as extra memory. Use only independently observed facts. This untrained interface was excluded from the measured results.

## Replay offline

```sh
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test-condition.py"
python "$t/condition-score.py" check
python "$t/condition-bench.py" /tmp/q39-timing.json
```

The scorer uses the two frozen reciprocal source receipts, the workbook, the 658-row Q13 bank and the actual returned floats. It checks each saved arm's term order and hashes of the unique text list and returned vectors. Read each .f32.xz after XZ decompression as one little-endian float32[1024] per unique text, in first-occurrence order across direct then profile, each traversing field, q15, q16. The model outputs in each JSON are in the original order including duplicates. The tests exercise future-token isolation and archived inference. Floating-point kernels and greedy ties may vary by platform. Timing is a separate measurement.

## Refit and obtain a fresh return bank

```sh
work=$(mktemp -d)
mkdir "$work/bundle"
python "$t/condition.py" fit "$work" A B C An Bn Cn D Dn
python "$t/condition.py" predict "$work" A B C D E An Bn Cn Dn En
# This step sends generated strings to Workers AI and incurs usage.
# Supply CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN via the environment.
python "$t/condition-return.py" "$work" A B C D E An Bn Cn Dn En
python "$t/condition-score.py" pack --work "$work" --out "$work/bundle"
python "$t/condition-score.py" score --bank "$work/bundle" --out "$work/bundle"
```

A fresh service pass or a different build of PyTorch can change the outputs. Keep new measurements in the work directory. Regrade the factual sample separately for new predictions. No production route or secret is needed for archived scoring.
