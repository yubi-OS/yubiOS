# Q66c · Event-specific candidate generation

[Data flow](../../DATAFLOW.md#q66c) · [Math](../../MATH.md#q66c) · [Frozen comparison](LOCK.md) · [Pilot](../README.md) · [Remaining confirmation requirements](../PLAN.md)

Q65e remains the default. This trial compares new reports with frozen readers in a controlled setting. Separately written examples are model-authored. They cannot establish human agreement or open-domain performance.

## Use the reader offline

The [research entry point](../../../../../tools/rbf-field/q66c_trial.py) has separate text and vector routes. Text accepts an optional anchor and document participants. It returns the occurrence-level evidence, captions and literal reparse. Set `observation` to your input path. Decode takes a single little-endian float32 observation. It produces a 29-position menu on an event route. Selection requires a matching local SSM caption cache. The optional `--inventory` check can discard supported reports. Neither route verifies its own output.

```bash
t=tools/rbf-field
python -B "$t/q66c_trial.py" source report.txt --anchor 2034-04-02
python -B "$t/q66c_trial.py" decode "$observation" --weights "$weights"
python -B "$t/q66c_trial.py" decode "$observation" --weights "$weights" --cache captions.json --inventory
```

## Evidence and ordering

* [Training](learn.json) and [targets](learn-gold.json) contain 896 quartets, each with two actual counts crossed with two other numbers. The [event parameters](event.npz) and [fit](event-fit.json) include the frozen ridge weights and switch. The [inventory fit](inventory-model.json) is separate. The frozen controls use the [standard weights](../../weights/README.md), [Q66b quantity head](../../q66b/quantity.npz) and [pilot switch](../gate.json).
* Concatenate [reports](reports.json) and [vocabulary probes](open.json) in that order. Their [fact records](reports-gold.json) and [substitutions](open-gold.json) are for scoring. The first 5,120 rows form 64 dyads of 80, the next 160 form 32 groups of five. Each familiar vocabulary control repeats a positive test fact under new wording. A null verb in a substitution denotes a surface form outside the six available predicates. No fixed-inventory caption can match that target. The [support receipt](support.json) contains native scores, thresholds by reference and pass flags. The offline experiment runs all policies on the same menus, then masks rejected outcomes. The CLI checks eligibility before buying keys.
* The [source challenge](source.json) contains 24 triplets with 101 events. The [replay](source-results.json) preserves individual decisions, offsets, literal returns, disagreements, strict outcomes, pilot and historical controls. Use the original denominators, including missing evidence. Distinguish unfamiliar relative to the six-verb vector reader from unavailable to the extended source grammar.
* [Scores](scores.json) report coverage, complete delivered facts, the paired experiment and the two number edits. [Preservation](preservation.json) records archived Q65e bounds and affected rows. Primary inputs contributed to the fit and the date-stripped reports reuse their facts. [Nuisance ablation](ablation.json) and [paired result](ablation-results.json) are diagnostic follow-ups. [Budget analysis](budget.json) separates missing candidates from changes in the winning verb, sender or sign. The first ten output columns separate algebraically from the nuisance regression. Only access to nuisance scores by the switch is ablated.
* [Codec](codec.json) checks source and float32 restoration over all 5,280 queries. [Public fingerprints](study.sha256) cover the reader, study code, models and public evidence. The public replay uses only the records in the repository.

## Cosine differences

Keep all ordered differences on the PR. Indices are zero-based.

1. Each [order](orders.json) is null on a missing route or contains a menu mapping, distinct menus, pilot and new switch probabilities and the unconditional event-count ranking. The mapping order is Q65e, ordinary ridge, paired ridge, pilot switch, unconditional event head, new switch. Probabilities are neutral, repair, damage, or null for agreement.
2. Each distinct menu contains 29 [caption IDs](captions.json), the wide winning position, the nine-position winner when used, and a row in [differences.npz](differences.npz), array `direct`. The array stores all 29 candidate cosines with the query minus the original wide winner's cosine. Identical menus share a row. A nine-position comparison uses the difference between its two saved winner offsets. Ties keep the original. The paid comparisons use the union of both menus.
3. [Delivery](delivery.json) maps selected IDs to passive sender, signed cosine gap toward the alphabetically first participant, second menu strings, winning position, all offsets relative to that second winner and one minus the cosine between selected and returned captions. Passive delivery carries the other fields. Every full return uses the wide undated Q65e reader, including returns after a nine-option decision.
4. [Transport](transport.json) stores ordered signed chart margins and distinct costs across all arms including the vocabulary controls. The chart is diagnostic. The public scorer recomputes control decisions and outcomes from choices. Recompute the numerical offsets using the [original streams](../../REPLAY-INPUTS.md).

## Public replay

From the repository root use Python 3.12 and the [research environment](../../../../../.github/lean/requirements-research.txt).

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
j=papers/data/rbf-field/q66c/trial
sha256sum -c "$j/study.sha256"
python -B -m pytest -q "$t"/test_q66c*.py
python -B "$t/q66c_source_trial.py"
python -B "$t/q66c_measure.py"
python -B "$t/q66c_ablate.py"
python -B "$t/q66c_budget.py"
```

## Numerical replay

Run the [input setup](../../REPLAY-INPUTS.md#restore-and-check) to set `base`, `e`, `undated`, `original`, `prior`, `pilot` and `weights`. Use the Q66b trial kit for `prior`. Keep the public replay shell settings above. The [trial input hashes](inputs.sha256) cover ordered strings and corresponding little-endian float32 matrices with 1,024 columns. Reuse only exact key matches.

```bash
work=$(mktemp -d)
cp -R "$base/trial/." "$work/"
seal="$PWD/$j/inputs.sha256"
kit="$PWD/$j/../../q66b/kit.sha256"
(cd "$weights" && sha256sum -c "$kit")
(cd "$work" && sha256sum -c "$seal")
python -B "$t/q66c_scenarios.py" "$work" "$e"
python -B "$t/q66c_event.py" "$work" "$weights" "$prior" "$e"
cmp "$work/event-fit.json" "$j/event-fit.json"
cmp "$work/event.npz" "$j/event.npz"
python -B "$t/q66c_inventory.py" "$prior" "$pilot"
python -B "$t/q66c_preserve.py" "$e" "$undated" "$weights"
for phase in prepare select deliver
do
    python -B "$t/q66c_pipeline.py" "$work" "$e" "$original" "$prior" "$pilot" "$weights" "$phase"
done
python -B "$t/q66c_measure.py" "$work"
python -B "$t/q66c_ablate.py" --fit "$work" "$weights" "$prior" "$e"
python -B "$t/q66c_ablate.py" --score "$work"
python -B "$t/q66c_budget.py" "$work"
(cd "$work" && sha256sum -c "$seal")
for name in learn learn-gold reports reports-gold open open-gold support captions codec orders delivery transport scores ablation ablation-results budget
do
    cmp "$work/$name.json" "$j/$name.json"
done
cmp "$work/differences.npz" "$j/differences.npz"
```
