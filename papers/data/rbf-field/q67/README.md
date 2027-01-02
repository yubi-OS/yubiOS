# Q67a–d · Which decisions preserve the event?

[Plan](PLAN.md) · [Frozen comparison](FREEZE.md) · [Math](../MATH.md#q67) · [Data flow](../DATAFLOW.md#q67) · [OMN-259](prose/README.md) · [Checksums](SHA256SUMS)

**Keep Q65e as the default.** On the 96 new reports, the guarded selector delivered 75 correct six-field facts, matching Q65e. Discounting a competing verb delivered one more here and 14 fewer in the paired archive. Selective acquisition saved work. No experimental selector established an accuracy improvement across panels.

The [Choice Trees paper](https://www.cambridge.org/core/journals/journal-of-functional-programming/article/choice-trees-representing-and-reasoning-about-nondeterministic-recursive-and-impure-programs-in-rocq/797B95A45813CAE54CFFFA3D7B163BA4) motivates separating external answers from choices a policy can resolve. Our Lean implementation uses finite trees and a bounded interpreter. It makes no claim about equivalence of arbitrary recursive programs.

## What each phase tested

| Phase | Evidence | Finding |
|---|---|---|
| Q67a | [Lean specification](../../lean/SSMChoiceTree.lean), [statement pins](../../lean/ssmchoice-scope.json), [independent enumeration](oracle.json) | 6,192 complete inputs and all 25,137 histories agreed with Q59d. Checking the two projections independently would allow 171 premature stops. |
| Q67b | [Historical recount](trace.json), [stage and direction breakdown](attribution.json) | Of 116 paired cases where the answer was present but missed, 51 lost the correct sender. Ranking within the correct sender lost 65. |
| Q67c | [First](first.json), [paired](paired.json), [fresh A](live-1.json), [fresh B](live-2.json) | Five selectors at two fixed widths and one shared selective policy. Every comparison includes unrouted reports. |
| Q67d | [Journal costs](oracle.json), [drift](drift.json), [embedding orders and hashes](embeddings.json) | 384 verified answers with 348 fewer fetches. Two live passes disagreed numerically on 131 key and feedback rows, with zero observed choice changes. |

## Matched acquisition

The table counts a fact only when actor, recipient, verb, count, item and polarity match both before and after the full Q65e return. Q56 here is a selector on the same menus. The acquisition rule, generator and receiver stay fixed. The first and paired panels are development evidence. The independent synthetic [challenge](challenge.json) has eight blocks of 12 related reports, with construction and payload varying together. A and B repeat the same reports. The challenge uses familiar vocabulary and cannot establish generalization to arbitrary prose.

| Panel | All rows | First slots | Return slots | Q56 | Q65e | Prefix | Guarded | Contrast | Random widening, Q65e expectation |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| First archive | 384 | 8,696 | 11,136 | 219 | 357 | 356 | 358 | 356 | 342.07 |
| Paired archive | 384 | 9,161 | 10,701 | 152 | 253 | 253 | 253 | 239 | 242.78 |
| Fresh, each pass | 96 | 2,206 | 2,726 | 38 | 75 | 74 | 75 | 76 | 70.30 |

For fixed nine offers, Q56 and Q65e delivered 232 and 310 on the first archive, 151 and 204 on the paired archive, and 41 and 58 on the challenge. At fixed 29 the pairs were 215 and 357, 148 and 253, and 34 and 75. The revised OMN-275 rule acquired the extension on 68 of 94 routed challenge reports, including all 62 routed competitive reports. It matched wide Q65e with 520 fewer first-pass slots. Counting 29 slots per routed return gives 4,932 versus 5,452 slots. We report the separate passive probe as three logical text lookups per selected caption. These are menu costs, independent of request packing or provider charges.

The archived first policy used 8,576 slots and delivered 356. Its exact historical result remains in [trace.json](trace.json). The first row of the table applies the later paired rule to that same archive. On both archived panels and on the fresh challenge, Q65e's full return preserved even incorrect commitments. All 864 report records passed the lossless source and vector check, counting the repeated challenge once.

## What failed

- **Sender.** A fixed prefix repaired first-panel row 298 but lost the opposite direction in two other cases. Guarding the prefix retained the repair without these harms. Paired and fresh panels had no net gain. The signed forecast or narrow choice lacked paired support in 127, 196 and 49 routed cases respectively.
- **Verb.** In [the background audit](binding.json), the chosen verb matched the competing proposal in 38 of 64 paired competitive verb errors and 10 of 11 fresh ones. The proposal head also named the true verb in 53 of 241 routed paired competitors and in 9 of 16 harms. The contrast arm repaired and harmed 6 and 7 rows on the first archive, 2 and 16 on the paired archive, and 3 and 2 on the challenge. Blindly suppressing that score risks discarding evidence of the target.
- **Routing.** A [post hoc retry](route.json.gz) let the event reader try a prose result when event ranked second. All 15 paired and two fresh missed facts were then offered. Six paired and zero fresh facts survived selection and return. This cost 435 and 58 additional first-pass slots plus the same numbers of return slots. No additional proposals occurred on 176 archived and 140 synthetic controls without a licensed assertion. The normal router already chose event on 176 and 100. A route proposes a reading and supplies no warrant to assert it.
- **Source.** The [public annotations](prose/README.md) support narrower tests of scope and role availability. The [400 generated reports and labels](prose/synthetic-rows.json) supply missing combinations. The [source experiment](prose/SOURCE.md) scores them separately. A source-only receipt rule recovered 20 additional events in development. Both arms omitted the day on all 40 time-qualified events. No generated case enters human agreement, power or independent confirmation.

## Evidence and replay

The [freeze](https://github.com/yubi-OS/yubiOS/commit/8c146757b9e0b7f3395966a69d3de1777ac66303) predates new vector scoring. The reader subsequently received formatting changes. The archived score and choice checks must still pass. [First](first.json.gz), [paired](paired.json.gz), [A](live-1.json.gz) and [B](live-2.json.gz) are gzip JSON with ordered menus, commitments, score differences and full returns keyed by caption. A commitment includes a digest of the purchased menu. A missing event route has no menu. The post hoc audit uses alphabetical actor versus recipient order to define the two directions, independently of candidate order.

The 11 NPZ streams contain the actual ordered prompts and 1,024-dimensional Cloudflare BGE-M3 CLS observations. A/B use q for queries, k for first keys and f for additional return probes. The two extra archive streams complete previously unavailable readbacks. These eight streams contain 1,928 rows in 42 batches. Retry and scope diagnostics add 143 in five batches. The manifest counts saved batches, not network attempts or billing. The replay checks the NPZ, order, exact text and reconstructed float32 bytes. Reuse of an identical string in a pass is allowed. Full and passive readback share a cache. An independent new embedding request is a different experiment.

From the repository root use Bash and the [research dependencies](../../../../.github/lean/requirements-research.txt). Restore the [split fixtures](../SPLIT-ASSETS.md) once in a fresh checkout. These commands check existing results without fitting a new vector selector or calling an external service.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
t=tools/rbf-field
d=papers/data/rbf-field
tmp=$(mktemp -d)
python -B "$t/replay_split.py"
python -B "$t/replay_split.py" --check
sha256sum --strict -c "$d/q67/SHA256SUMS"
python -B -m pytest -q -p no:cacheprovider "$t"/test_q67*.py "$t/tests/test_followup_expansion.py"
python -B "$t/ssm_weights.py" --install "$tmp/weights"
p="$d/q65e/inputs"
cat "$p"/ssm-q65e-inputs.zip.part-* > "$tmp/ssm-q65e-inputs.zip"
grep '  ssm-q65e-inputs.zip$' "$p/SHA256SUMS" | (cd "$tmp" && sha256sum -c -)
unzip -q "$tmp/ssm-q65e-inputs.zip" -d "$tmp/primary"
(cd "$tmp/primary" && sha256sum -c SHA256SUMS)
python -B "$t/q67_replay.py" "$tmp/weights" --primary "$tmp/primary"
python -B "$t/q67_route.py" "$tmp/weights" "$tmp/primary"
for pair in trace:trace binding:binding audit:attribution; do
  python -B "$t/q67_${pair%:*}.py" > "$tmp/out.json"
  diff -u "$d/q67/${pair#*:}.json" "$tmp/out.json"
done
```

Omit `--primary` for the fresh replay alone. The Python comparison requires discrete decisions to match exactly and allows absolute float differences up to 1e−12. See the [source-only instructions](prose/SOURCE.md) for cross-kernel refit checks and the [public audit](prose/README.md#reproduce) for the two original datasets.

With Lean 4.35.0 on PATH in the same shell, repeat the checks for the new module.

```bash
l=papers/data/lean
src="$l/SSMChoiceTree.lean"
scope="$l/ssmchoice-scope.json"
python3 "$l/check_forbidden_tokens.py" "$src"
cp "$src" "$tmp/SSMChoiceTree.lean"
(cd "$tmp" && lean -DwarningAsError=true -o SSMChoiceTree.olean SSMChoiceTree.lean > names.txt && LEAN_PATH="$tmp" leanchecker --fresh SSMChoiceTree)
python3 "$l/pin_statements.py" check "$scope"
python3 "$l/verify_wayfinder_axioms.py" --axioms "$tmp/names.txt" --manifest "$scope"
python3 "$l/check_lean_axioms.py" --gen --source "$src" --out "$tmp/probe.lean"
lean "$tmp/probe.lean" > "$tmp/axioms.txt"
python3 "$l/check_lean_axioms.py" --source "$src" --axioms "$tmp/axioms.txt" --permitted propext,Classical.choice,Quot.sound --mode enumerate --require-coverage "$scope"
```

The checks cover a bounded model with stated hypotheses. They do not prove fidelity of a learned reader or guarantee a future provider response. The local replay checked 21 named statements and 92 enumerated declarations. The [Lean Check](../../../../.github/workflows/lean-check.yml) and [Lean Run](../../../../.github/workflows/lean-run.yml) workflows include this module on their next dispatch. Release decisions remain governed by the [confirmation protocol](../q66c/PLAN.md).
