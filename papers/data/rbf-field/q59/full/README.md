# Q59 · Rule discovery and matched negation

[Dataflow](../../DATAFLOW.md#q59-full) · [Derivation](../../MATH.md#q59-full) · [Protocol](PLAN.md) · [Tests](tests.txt) · [Earlier pilot](../README.md)

**Keep Q56 as the automatic reader.** The mixture lost 21 directions relative to Q56. Giving the experts the true mention order improved the result by 59 directions relative to the estimated gate. Paid discovery improved coverage at 62 credits and all full-budget proofs replayed. These tests assume a complete external inventory and a restricted grammar.

## Checkpoints and records

| Stage | Source |
|---|---|
| Criteria before collection | [Commit](https://github.com/yubi-OS/yubiOS/commit/0d863c755f35367f24e9e3f329d9a0105c41cf71) |
| Source inputs | [Inventory design and prose](https://github.com/yubi-OS/yubiOS/commit/36ffefbc1c76e409ad38ed0e1d8c35451b4e6a3b) · [Matched panel](https://github.com/yubi-OS/yubiOS/commit/8d650b2155204d639f98738aebc96bdbe8177a64) · [Overlap audit](audit.json) |
| Before feedback | [List and key digests](https://github.com/yubi-OS/yubiOS/commit/45a0b59b121e9e7619f1735145879c58e6c85ce3) |
| Before label join | [Choices, order estimates, caption menu and receiver inventory](https://github.com/yubi-OS/yubiOS/commit/c664c9f41c3cc251731435e0414574a007115471) |
| Paid discovery | [Assumptions, costs and challenges](discovery/README.md) · [All budgets](discovery/results.json) · [Locked transport inputs](discovery/journal-lock.json) · [Post-lock direction substitution](discovery/journal.json) |
| Signs and recognition | [Caption scores](results.json) · [Geometry](geometry.json) · [SSM decisions](runtime.json) · [Source verifier](verify.json) · [Returned captions](received.json) |
| Open vocabulary controls | [Prose](prose/README.md) · [Source checks](prose/results.json) · [Vector reach and four proof mutation tests](prose/transport.json) |

The matched design varies role, voice, position and polarity within each block. Cell order is active actor first, active recipient first, passive actor first, passive recipient first. The first 16 blocks and last 16 share non-person fields. The primary interval resamples whole blocks within families. The additional matched interval resamples cross-family pairs. Confidence intervals are pointwise and exploratory. No evaluation row or partner supplies a training target. The true-order switch, menu expansion, first principal component check and journal sign substitution are retrospective diagnostics.

## Run the workflow

Use [ssm.py](../../../../../tools/rbf-field/ssm.py) from the repository root. The discovery example is fully local.

```bash
base=papers/data/rbf-field/q59/full
python -B tools/rbf-field/ssm.py discover "$base/discovery/example.json" --budget 62 --policy value
```

Pass an authorized store snapshot. The caller must establish manifest trust separately. The simulated store charges only accessed records. The local JSON contains the whole store. Use `q59d_reader.acquire` with a trusted adapter to enforce physical separation. A null joint answer means defer, an empty list means certified inconsistency. A nonempty list retains each partition together with a possible truth value. The example costs 60 credits. Budget 59 defers. Use `verify_proof` for the minimal cited subset and `replay` for the complete trace.

The source-only transfer command accepts a JSON object of this form.

```json
{
  "premise": "Esme had lent 7 tickets to Iris since the bell rang.",
  "claim": "Esme had not lent 7 tickets to Iris since the bell rang.",
  "captions": ["Esme lent 7 tickets to Iris.", "Esme did not lend 7 tickets to Iris."]
}
```

Run `python -B tools/rbf-field/ssm.py check-transfer pair.json`. Omit `captions` to check only the source assertions. Supplying captions requires agreement on both six-field frames. The decision is conditional on matching clocks, tense and exact-total semantics in [this grammar](../../../../../tools/rbf-field/q59m_verify.py). A matched source span cannot establish the authenticity or truth of an external report. The command leaves `verified` false. The journal accepts only positive observation records. A negated amount never creates a positive occurrence.

For an installed Q55b/Q56 model with `q59-focus.npz`, `decode` and `judge` also accept `--selector linear59` and `--selector focus`. Use `--cache` with a combined cache covering the original candidates and all required auxiliary probes, or the existing explicit Cloudflare option. Neither selector makes auxiliary probes deliverable. They operate on one observation at a time. See [fit and lock](../../../../../tools/rbf-field/q59m_run.py) and [runtime](../../../../../tools/rbf-field/q59m_focus.py).

## Reproduce offline

Tested on CPU with Python 3.12.16, NumPy 2.3.5 and PyTorch 2.10.0. From the repository root run

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q59m_replay.py
python -B -m unittest discover -s tools/rbf-field -p 'test_q59*.py'
```

The [public audit](../../../../../tools/rbf-field/q59m_replay.py) checks the linked receipts, parses all choices and returns, rebuilds the two source tests, rescans the citation inventory and reruns the hidden journal experiment. It starts from the committed matched panel. The historical archive used to screen overlap is separate.

For a full numerical replay extract the private `ssm-q59-full-inputs.zip` outside the repository. Its SHA-256 is `f39014979c07d023c9f5ff46bf9bc88589499128dbd93765b0b59b227ebe1e1a`. It contains the three earlier panels' vector batches, matched, prose and journal batches, and frozen weights. The program refits the new coefficients before checking the file. Exact hashes are backend-sensitive.

```bash
cache=/path/to/extracted
(cd "$cache" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q59m_replay.py --private "$cache"
```

The private path regenerates candidates, computes signed margins independently through the SSM interface, reruns 768 conditional judgments and checks the full-coordinate fusion calculation, chart, return path and title-guided purchases. The return path reuses a caption’s original feedback vector and embeds additional regenerated keys as needed. It measures semantic self-consistency with a fixed encoder. The journal transport comparison retains the manifest, titles and serials and restores the query and purchased body text with its float32 vectors. The averaging control uses the same paid trace and cannot fetch extra evidence.
