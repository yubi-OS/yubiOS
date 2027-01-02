# Q65d reproduction guide

[Results in the dataflow](../DATAFLOW.md#q65d) · [Equations](../MATH.md#q65d) · [Evidence and related work](RESEARCH.md) · [Primary plan](PLAN.md) · [Confirmation plan](confirmation/PLAN.md)

**Fresh checkout setup.** From the repository root, restore the [pinned public parts](../SPLIT-ASSETS.md) before running the commands below. Run `python -B tools/rbf-field/replay_split.py` and then `python -B tools/rbf-field/replay_split.py --check`. Use `--weights-only` on both commands for just the split model files. The public download excludes earlier private training kits.

## What to verify

The primary study, confirmation, recovery trial and additional validation are separate. Each contains 1,960 main reports and 48 additional triplets. Evaluate a single method against every required condition on its own reports. The descriptive Q65c comparator uses its original field selector. The matched Q56 control uses the original parameters at 29, the refit uses Q62’s historical direction fit and stock uses the original nine offers. The diagnostic chart keys never appear on a candidate menu.

| Item | Primary | Confirmation |
| --- | --- | --- |
| Model and input receipts | [SHA-256](fingerprints.json) | [SHA-256](confirmation/fingerprints.json) |
| Frozen choices | [Seal](seal.json) | [Seal](confirmation/seal.json) |
| Paired intervals | [Tables](results.json) | [Tables](confirmation/results.json) |
| Independent counts | [Recount](recount.json) | [Recount](confirmation/recount.json) |
| Diagnostics | [Fields](diagnostics.json) | [Fields](confirmation/diagnostics.json) |
| Repairs and losses | [Transitions](mechanism.json) | [Transitions](confirmation/mechanism.json) |
| Scope triplets | [Results](warrants-results.json) | [Results](confirmation/warrants-results.json) |
| Return and journal checks | [Delivery](delivery.json) | [Delivery](confirmation/delivery.json) |
| Joint verdict | [Gates](gates.json) | [Gates](confirmation/gates.json) |

The experiments share the [pair model](pair.npz), [training receipt](training.json), earlier verb specialist and frozen Q56, Q62, Q64b and Q65 parameters. In the confirmation evidence table, `original` is the primary Q65d reader and `q65d` is the complement reader. The original Q65d was evaluated at revision `0a73fee435274209bece3f543f24ca77c5a15f02`. A manifest's `prior_dispatch` stores earlier hashes of shared code that acquired additional trial dispatch. Model bytes and original trial decisions are unchanged. The historical reader hashes in the previous runs remain available at the identified revisions.

## Public replay

Use the existing SSM Python environment with NumPy and CPU PyTorch. Run from the repository root. The public commands verify hashes, published counts, exact sign-flip and bootstrap arithmetic, transition identities, evidence margins and decisions. They do not regenerate individual predictions.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
q=papers/data/rbf-field/q65d
python -B "$t/q65d_replay.py" --fingerprints
python -B "$t/q65d_replay.py"
python -B "$t/q65d_replay.py" --confirmation --fingerprints
python -B "$t/q65d_replay.py" --confirmation
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q "$t"
```

## Numerical replay

The [archive receipts](archives.json) identify the private ZIP files. Set `primary` and `confirmation` to the extracted directories for `ssm-q65d-inputs.zip` and `ssm-q65d-confirmation-inputs.zip`. Verify the outer and inner archive hashes before replay. Do not post the text, vectors, caches or row decisions. The six vector streams include reports, spans, candidate and diagnostic keys, return keys, and separate span and passive streams for the triplets. New texts use Cloudflare BGE-M3 CLS. Previously collected candidate or return vectors can be reused only for identical input text.

```bash
(cd "$primary" && sha256sum -c SHA256SUMS)
(cd "$confirmation" && sha256sum -c SHA256SUMS)
python -B "$t/q65d_replay.py" --private "$primary"
python -B "$t/q65d_replay.py" --confirmation --private "$confirmation"
python -B "$t/q65d_guard_audit.py" --private "$primary"
python -B "$t/q65d_scope_audit.py" --private "$primary"
```

The last two commands check the [retrospective sender ablations](guard-audit.json) and [direct source regression](scope-audit.json). The additional 24-pair stress test in the confirmation archive is development data. Its script and raw results are private. It never contributes to the held-out denominators.

To regenerate the learned parameters, set `first`, `joint` and `last` to the three earlier private [Q65c archives](../q65c/README.md) in chronological order. Training uses only the controlled triples.

```bash
out=$(mktemp -d)
python -B "$t/q65d_fit.py" "$first" "$joint" "$last" "$out"
cmp "$out/pair.npz" "$q/pair.npz"
cmp "$out/training.json" "$q/training.json"
```

## Inference

Run within the checkout so the selectors can read `q65d/pair.npz`. Use the larger Q65b installation for the shared models. The supplied small caches cover the example inputs without a network call. The cache contains offered captions and readback inputs. A vector-only route receives no source text or known answer. Source-assisted events remain unverified.

```bash
kit=$(mktemp -d)/weights
python -B "$t/ssm_weights.py" --install "$kit" --q65b
for sel in q65d-nine q65d; do
  python -B "$t/ssm.py" decode "$primary/query.f32" --weights "$kit" --cache "$primary/cache.json" --selector "$sel"
done
python -B "$t/ssm.py" events "$primary/example.txt" --q65d --weights "$kit" --cache "$primary/cache.json"
for sel in q65d-confirm-nine q65d-confirm; do
  python -B "$t/ssm.py" decode "$confirmation/query.f32" --weights "$kit" --cache "$confirmation/cache.json" --selector "$sel"
done
python -B "$t/ssm.py" events "$confirmation/example.txt" --q65d-complement --weights "$kit" --cache "$confirmation/cache.json"
```

## Source recovery evaluation

The revised source reader runs with the confirmation vector parameters and the original candidate budget. [Recovery protocol](recovery/PLAN.md) · [Hashes](recovery/fingerprints.json) · [Seal](recovery/seal.json) · [Counts](recovery/results.json) · [Recount](recovery/recount.json) · [Triplets](recovery/warrants-results.json) · [Readback](recovery/delivery.json) · [Gate decision](recovery/gates.json).

The additional evidence table uses `q65d` for recovery, `complement` for the preceding source reader and `original` for the first Q65d reader. The first two trial results retain their own labels and verdicts. All four numerical replays require only the relevant private kit and the checkout. The direct [development audit](recovery-audit.json) separately requires the two earlier kits and evaluates neither binding nor delivery.

Set `recovery` to the extracted `ssm-q65d-recovery-inputs.zip`. Use the same environment, tool location and installed weights as above.

```bash
python -B "$t/q65d_replay.py" --recovery --fingerprints
python -B "$t/q65d_replay.py" --recovery
(cd "$recovery" && sha256sum -c SHA256SUMS)
python -B "$t/q65d_replay.py" --recovery --private "$recovery"
python -B "$t/q65d_recovery_audit.py" "$primary" "$confirmation"
python -B "$t/ssm.py" decode "$recovery/query.f32" --weights "$kit" --cache "$recovery/cache.json" --selector q65d-confirm
python -B "$t/ssm.py" events "$recovery/example.txt" --weights "$kit" --cache "$recovery/cache.json" --q65d-recovery
```

The source output carries clause bounds and, where applicable, a `context` or `warrant` entry inside `scope`. Keep those with the event. An unqualified passive caption is insufficient to reconstruct temporal restrictions or who corroborated the claim.

## Additional prospective validation

[Decision rule](validation/PLAN.md) · [Hashes](validation/fingerprints.json) · [Seal](validation/seal.json) · [Counts](validation/results.json) · [Recount](validation/recount.json) · [Fields](validation/diagnostics.json) · [Transitions](validation/mechanism.json) · [Evidence](validation/warrants-results.json) · [Delivery](validation/delivery.json) · [Joint verdict](validation/gates.json)

The fourth trial uses the two-margin sender exception at 29 and the identical nine-option and source routes from recovery. The private kit is `ssm-q65d-validation-inputs.zip`. Set `validation` to the extracted directory. The empirical percentile check runs on all four public tables. The [retrospective rule audit](dual-audit.json) uses only the three earlier kits.

```bash
python -B "$t/q65d_replay.py" --validation --fingerprints
python -B "$t/q65d_replay.py" --validation
python -B "$t/q65d_precision.py"
(cd "$validation" && sha256sum -c SHA256SUMS)
python -B "$t/q65d_replay.py" --validation --private "$validation"
python -B "$t/q65d_dual_audit.py" --private "$primary" "$confirmation" "$recovery"
for sel in q65d-dual-nine q65d-dual; do
  python -B "$t/ssm.py" decode "$validation/query.f32" --weights "$kit" --cache "$validation/cache.json" --selector "$sel"
done
python -B "$t/ssm.py" events "$validation/example.txt" --weights "$kit" --cache "$validation/cache.json" --q65d-recovery
```

## Retrospective checks after validation

These two probes use the four study kits in chronological order. They inspect sender changes and testimony ownership. They are excluded from the inference defaults and gate decisions. The [sender results](role-probe.json) include empty menus as misses. The [testimony results](warrant-probe.json) cover direct source reading only.

```bash
python -B "$t/q65d_role_probe.py" --private "$primary" "$confirmation" "$recovery" "$validation"
python -B "$t/q65d_warrant_probe.py" --private "$primary" "$confirmation" "$recovery" "$validation"
```
