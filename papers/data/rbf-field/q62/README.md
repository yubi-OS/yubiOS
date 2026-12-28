# Q62 · Assertion scope, event identity and competing verbs

[Findings](../DATAFLOW.md#q62) · [Equations](../MATH.md#q62) · [Primary plan](PLAN.md) · [Matched follow-up](placement/PLAN.md) · [One-word sensitivity](modifier/PLAN.md)

Q62 failed the primary comparison. Q62b beat original and refitted Q56 on complete facts in both positions on a separate matched panel. The one-word edit reproduced the advantage on the **same** events. The six verbs, participants and grammar are bounded. The experiment does not establish a general direction gain over refitted Q56. Q56 remains the default.

## Offline replay

Use the repository root, Python 3.12.16, NumPy 2.3.5 and PyTorch 2.10.0 CPU. Use pytest for the tests. For exact numerical receipts use the recorded versions and single-threaded numerical libraries. Neither replay contacts an embedding endpoint.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q62_replay.py
python -B -m pytest -q tools/rbf-field/test_q62*.py
```

The public path rebuilds training text, test designs, source fits and identity judgments. It checks the candidate decisions by rescoring archived lists and choices, including both [placement](placement/recount.json) and [modifier](modifier/recount.json) recounts. It cannot regenerate embeddings or verify the numerical fit from JSON alone.

The private numerical kit `ssm-q62-inputs.zip` has SHA-256 `cf96f968c84d645e54ae4974a9cdcaa60f550187083e4a8fd6354170b312c42e`. It contains Cloudflare BGE-M3 CLS batches, Q55b and Q56 weights, the fitted Q62 files and an example cache. Extract it outside the repository. Set `raw` to the directory containing `SHA256SUMS`.

```bash
raw=/absolute/path/to/unpacked
(cd "$raw" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q62_replay.py --private "$raw"
```

This also refits the weights, regenerates lists and choices, checks the primary receiver, verifies SSM against the primary decisions and replays both follow-ups in temporary directories. It uses the saved embeddings, so it does not test future changes in the online encoder.

## Run the opt-in paths

```bash
python -B tools/rbf-field/ssm.py decode "$raw/example-vector.f32" --selector q62 --weights "$raw/weights" --cache "$raw/example.json"
python -B tools/rbf-field/ssm.py decode "$raw/example-vector.f32" --selector q62b --weights "$raw/weights" --cache "$raw/example.json"
python -B tools/rbf-field/ssm.py events "$raw/report.txt" --scoped --weights "$raw/weights" --cache "$raw/example.json"
python -B tools/rbf-field/ssm.py events "$raw/report.txt" --scoped-local --weights "$raw/weights" --cache "$raw/example.json"
```

The cache covers these examples. The first two commands receive a single 1,024-component little-endian float32 vector. The last two have source access and can return offsets, scope, identity and a list for each mention. They handle at most two nonnested mentions. The local variant changes how links are judged. Every output remains unverified. Keep the source to inspect qualifiers.

## Evidence

| Question | Inputs and decisions | Evaluation |
|---|---|---|
| Does Q62 beat both Q56 controls? | [Audit](audit.json), [fit](fit.json), [panel](panel.json), [lists](lists.json), [choices](choices.json) | [Primary results](results.json) |
| What does source access recover? | [Reports](reports.json), [cuts](cuts.json), [challenge](../../../../tools/rbf-field/q62_challenge.json) | [Historical challenges](historical.json), [identity](identity.json), [runtime](runtime.json) |
| Does re-embedding preserve errors? | [Selected texts](selected.json), [received](received.json) | [Transport](transport.json) |
| What changed after the primary failure? | [Retrospective choices](posthoc-picks.json) | [Exploratory scores](posthoc.json) |
| Can the proposal move? | [Frozen design](placement/freeze.json), [lists](placement/lists.json), [choices](placement/choices.json) | [Matched scores](placement/results.json) |
| What happens after adding “actually”? | [Frozen edit](modifier/freeze.json), [lists](modifier/lists.json), [choices](modifier/choices.json) | [Modified scores](modifier/results.json), [reversals and changes](contrasts.json) |

The `fusion` arm is Q62b. The `matched` arm retains the Q56 voice model and refits its role axes on Q62 references. The `roles` arm uses the Q62 role scores alone. The `ungated` arm always applies verb fusion when eligible. Scores include unavailable targets. Exchangeability is assumed at the participant-pair level.
