# Q66b · Quantity, time and event binding

[Data flow](../DATAFLOW.md#q66b) · [Equations](../MATH.md#q66b) · [Proposed confirmation](PLAN.md) · [Engineering design](TRIAL.md) · [Earlier cosine probe](PROBE.md)

**Status.** Experimental. The default remains Q65e. The study separates source-grounded assertions, generation from a single dated vector and receiver behavior. A new quantity head can improve the dated task while making old transfers less recoverable. The source reader remains limited to particular constructions. No part of this experiment authorizes treating a recovered event as verified.

## Use the reader

The [offline commands](../../../../tools/rbf-field/q66b_cli.py) accept a UTF-8 source report or one dated 1,024-component little-endian float32 vector. The source route accepts optional anchor, author and recipient information. Omit the cache for proposals alone. A supplied feedback cache must contain each requested caption with its vector in the same position in the companion matrix. The date diagnostic predicts only a day number.

```bash
t=tools/rbf-field
python -B "$t/q66b_cli.py" source report.txt --anchor 2032-03-01
python -B "$t/q66b_cli.py" decode dated.f32 --weights "$weights" --cache captions.json
```

## Score differences

Keep ordered cosine differences on the PR with every comparison. Record row IDs, reference orientation, tie policy, the models and the input fingerprints. The [offline kits](../REPLAY-INPUTS.md) include the original BGE-M3 matrices and row order.

* [Exposed probe](gaps.json) keeps all 384 original differences with their [source order](rankings.json).
* [Ordered trial](trial.json) and [labels](trial-labels.json) pair positionally with [choices](vector-rows.json), [cosine differences](cosine.json) and [chart margins](margins.json). All indices are zero-based. The choice row stores the two original counts, paired count, paired day, ordinary count, ordinary day, learned runner-up flag, old and replacement menus, seven selector positions, then nine chosen caption IDs. Menu entries and chosen IDs address the [caption table](captions.json).
* The first six arms are Q56 nine and wide, Q65e nine and wide, Q66 switch and Q66 predicate. The seventh is dated Q66b. The last two choices are the paid cosine and learned runner-up decisions. For cosine columns 0–6, subtract the original Q65e wide winner's cosine from the chosen caption's cosine. Column 7 scores the runner-up caption regardless of whether it won relative to that same winner. Move on strictly positive cosine. The learned arm uses the saved rank comparison. Its order is independent of cosine.
* [All offer differences](offer-differences.npz) stores two float64 tables named `original` and `dated`. Rows follow the trial, columns follow the 29 positions in each menu. The shared origin is the original Q65e wide winner even when the quantity changes. The tables contain scalar differences only. [Public tests](../../../../tools/rbf-field/test_q66b_vectors.py) reconstruct all seven chosen offsets and check the eighth column's sign against every decision.
* [Returned captions](returned.json) maps the chosen ID to sender, passive cosine margin in alphabetical sender order, six decoded captions and six one-minus-cosine distances. The original six arms use their own reader on return. The last three use Q65e wide at the undated receiver. [Chart margins](margins.json) are signed stage responses in [stage order](stages.json). [Open-set scores](open-bare.json) store old and dated captions plus dated minus old similarity on the [matched probes](panel-open.json). [Source transport](source-transport.json) includes per-caption distances from the whole input document.
* [Costs](cost.json) distinguish unique templates by menu width, runner-up captions and both return routes. A cached key still counts as an offer. The direct vector trial uses 29 scores per wide arm, 30 on either paid route. It excludes the reference chart from all decisions. The chart and open-set diagnostic share a deduplicated embedding request. Sensor keys, diagnostic keys and feedback are separate purchases.

## Evidence boundaries

[Controlled results](panel-results.json) recount all [choices](panel-picks.json), including missing events and extra facts. A familiar verb in a new rendering differs from a verb the reader cannot emit. [Open-set cases](panel-open.json) replace the names or verb in 32 known reports and also test both swaps. Do not count these as additional independent scenarios. The [prose sample](prose.md), [annotation passes](adjudication.md) and [scores](prose-results.json) document why the controlled improvement does not establish generalization. The [receipt fix](clock-fix.json) and [further challenges](clock-holdout-results.json) were tested separately. [Preservation](preservation.json) uses earlier menus to isolate count damage.

The design changes the entire proposed quantity while preserving styles and candidate positions. The two-quantity pruned menu, a learned joint assignment of all event fields, full preservation replication, a joint power study and two independently human-annotated collections with adequate author counts remain open. No author-level confidence claim follows from these pilot scores.

## Public replay

Use the [research dependencies](../../../../.github/lean/requirements-research.txt) and Python 3.12. Start at the repository root. The public recount checks archived indices, differences, decisions and cluster statistics. Source comparisons can rerun directly.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
b=papers/data/rbf-field/q66b
python -B -m pytest -q "$t"/test_q66b*.py
python -B "$t/q66b_evaluate.py" --repeat
python -B "$t/q66b_prose.py"
python -B "$t/q66b_clock_holdout.py" --check
sha256sum -c "$b/study.sha256"
```

## Numerical replay

First run the [public input setup](../REPLAY-INPUTS.md#restore-and-check) in this shell to set `base`, `e`, `undated`, `original`, `prior` and `weights`. Run the commands below from the repository root with the shell settings above. All new streams use Cloudflare `@cf/baai/bge-m3`, CLS pooling, 1,024 little-endian float32 coordinates per ordered string. Reuse only exact text matches in the sealed Q65e and Q66 caches. The code makes no network calls.

```bash
work=$(mktemp -d)
cp -R "$base/prior/." "$work/"
seal="$PWD/$b/numerical.sha256"
kit="$PWD/$b/kit.sha256"
(cd "$weights" && sha256sum -c "$kit")
(cd "$work" && sha256sum -c "$seal")
python -B "$t/q66b_vectors.py" "$work" "$e"
python -B "$t/q66b_quantity.py" fit "$work"
cmp "$work/quantity.npz" "$b/quantity.npz"
python -B "$t/q66b_quantity.py" prepare "$work" --weights "$weights" --primary "$e" --original "$original"
python -B "$t/q66b_evaluate.py" --probes "$work"
python -B "$t/q66b_diagnostics.py" "$work" "$e" "$original" "$weights" --prepare
python -B "$t/q66b_diagnostics.py" "$work" "$e" "$original" "$weights"
for phase in first return deliver
do
    python -B "$t/q66b_run.py" "$phase" "$work" "$weights" "$e" "$original"
done
python -B "$t/q66b_differences.py" "$work" "$e" "$original"
python -B "$t/q66b_score.py" "$work"
python -B "$t/q66b_transport.py" "$work" --prepare
python -B "$t/q66b_transport.py" "$work"
python -B "$t/q66b_clock_fix.py" "$work/clock-fix.json"
python -B "$t/q66b_preserve.py" "$e" "$undated" "$weights"
(cd "$work" && sha256sum -c "$seal")
for file in vector-rows cosine captions returned cost vector-results margins stages open-bare source-transport clock-fix
do
    cmp "$work/$file.json" "$b/$file.json"
done
cmp "$work/offer-differences.npz" "$b/offer-differences.npz"
```
