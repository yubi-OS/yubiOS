# Q64 · Combined transfer reader

[Dataflow](../DATAFLOW.md#q64) · [Equations](../MATH.md#q64) · [Primary plan](PLAN.md) · [Wording check](EDIT.md)

**Decision.** Retain Q56 as the default. On the 40 individually written single assertions, Q64 got 31 complete facts, the shipped Q56 got 32 and the 29-caption Q56 control got 31. The Q64 scoped reader recovered ten singles, both assertions in four dual reports, and emitted no transfer on any of the twelve guards. Unseen names and verbs remain beyond the generator. Use Q64 only for unverified proposals.

## Reproduce

Run at the repository root with Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.10.0 CPU. The public replay rebuilds text, source spans and scopes, checks the menu and choice receipts, scores the saved selections, reproduces the journal and identity checks and independently recomputes paired tails. It reads existing choices for the one-word follow-up. It performs no encoder calls.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q64_replay.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q tools/rbf-field/test_q64*.py
```

For numerical replay unpack the private ssm-q64-inputs.zip archive. Its SHA-256 is `24f11095fbeda46c0b8563cd44e7515803072b58408dab4a5748bc2a6348cc74`. Set raw to the directory containing SHA256SUMS. This path refits the gate on the archived Q63 vectors and predictions, rebuilds Q64 proposals and choices, reruns both return paths and recomputes the changed wording from its own vectors. Numerical comparison uses the recorded single-threaded environment and exact file hashes. The kit includes the original weights and 1,024-component Cloudflare BGE-M3 CLS batches. The models and raw vectors stay outside Git.

```bash
raw=/absolute/path/to/unpacked
(cd "$raw" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q64_replay.py --private "$raw"
```

Both replays should report a successful replay and a failed primary criterion. The original code and reports were frozen in separate checkpoints on PR 342. The same input paragraphs recur across some comparisons by design.

## Use the experimental interface

```bash
python -B tools/rbf-field/ssm.py decode "$raw/query.f32" --selector q64 --weights "$raw/weights" --cache "$raw/cache.json"
python -B tools/rbf-field/ssm.py events "$raw/example.txt" --q64 --weights "$raw/weights" --cache "$raw/cache.json"
python -B tools/rbf-field/ssm.py discover journal.json --q64 --policy value --budget 62
```

The small cache covers only the first two examples. The report was selected by input order and availability, without inspecting accuracy. The source command keeps the original intervals, limits output to asserted spans, and exposes G5's passive sender check alongside the selection. A source match certifies correspondence to the literal controlled sentence only. A repeated frame, a high margin or agreement with the receiver cannot verify a real event. The discovery command requires a separate caller-trusted [Q59 inventory](../q59/full/discovery/README.md). It can deliver a labeled joint relation, return an empty relation for conflict, or defer when evidence is insufficient. Do not feed a generated caption in place of an authenticated source.

## Audit

| Question | Evidence |
|---|---|
| Which reports, sources and models? | [Authored challenge](../../../../tools/rbf-field/q64_prose.json), [design](design.json), [labels](labels.json), [gate](router.json) |
| Which caption choices were available? | [Lists](lists.json), [caption bank including diagnostic references](captions.json), [menus](menu.json) |
| What did each reader select? | [Arm order and hashes](choices.json), [indices](picks.json), [scores](results.json), [paired audit](recount.json), [error attribution](diagnostics.json) |
| Which changes reached the receiver? | [Source and geometry paths](delivery.json), [closed inventory tests](ledger.json) |
| How much did “never” affect the decision? | [Follow-up selections](edit-picks.json), [outcomes](edit.json) |
| Which checks ran? | [Replay and tests](checks.json), [equation catalogue](equations.json) |

Menus use the SHA-256 of the UTF-8 observation as a key. A choice is a zero-based index into that observation's menu. A menu entry indexes the caption bank. An empty menu denotes a route outside transfer inference. The first reader sees the first nine captions. The remaining four see 29. Counts include every eligible report. Absolute costs in the controlled inventory have their own scale and should be kept separate from embedding calls.
