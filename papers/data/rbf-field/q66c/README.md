# Q66c development pilot · Selective quantity correction and event binding

[Confirmation plan](PLAN.md) · [Pilot protocol](PILOT.md) · [Data flow](../DATAFLOW.md#q66c-plan) · [Mathematics](../MATH.md#q66c-plan)

**Status.** Q65e stays the default. These are development measurements. The selective correction helped on numeric dates, damaged background cases and fell four delivered facts short of using ordinary ridge unconditionally. The projection reader covers simple lists. The proposed vocabulary check misses unfamiliar predicates.

## Reproduce one observation

The [experimental CLI](../../../../tools/rbf-field/q66c_cli.py) runs offline. Source mode accepts a UTF-8 report and optional document anchor, author and recipient. It returns evidence offsets, withheld spans and a literal reparse. Decode mode accepts one little-endian 1,024-component float32 BGE-M3 CLS observation. Without a cache it proposes captions. To select one, provide the ordered caption JSON with its matching vector matrix. The optional filter acts before purchase. The default `no_filter` still requires the generator's event route. No bare-vector result certifies a day or verifies a source claim.

```bash
t=tools/rbf-field
python -B "$t/q66c_cli.py" source report.txt --anchor 2032-03-01 --author David --recipient Iris
python -B "$t/q66c_cli.py" decode row.f32 --weights "$weights" --filter pair_99
python -B "$t/q66c_cli.py" decode row.f32 --weights "$weights" --cache captions.json
```

## Evidence

* [Gate](gate.json) stores model parameters and fingerprints. Only 518 disagreements train the three-class switch, with 212 repairs, 295 losses and 11 cases where both counts miss. [Five-fold estimates](../../../../tools/rbf-field/q66c_switch.py) hold out unordered pairs for the switch only. The underlying readers are frozen. Historical Q65e count accuracy was 1,627/1,632 originally and 1,626 with the switch, on both the original and date-stripped views. Five missing routes in each receive no credit. On Q66b it rose from 2,826 to 3,030/3,072. These are development diagnostics.
* [Vector results](vector.json) cover 32 dyads × two quantities × eight contexts. They compare original Q65e wide, paired Q66b, ordinary ridge and the selective gate with a common field scorer. The actor pair, grammatical voice and polarity stay fixed within a block. The generator screens against [specified historical inputs](../../../../tools/rbf-field/q66c_panel.py). The dyads exclude the 64 in Q66b's vector trial. Earlier studies can share participants and templates. The 20,000-draw paired intervals use 32 dyad blocks, seed 6635432. No promotion test was run.
* [Post-pilot diagnosis](regret.json) compares the two already selected answers, with a hindsight ceiling and a cosine control. Reaching this ceiling requires the label. Choosing by cosine needs both menus. Neither is a one-menu gate.
* [Binding](binding.json) replays exposed Q66b controls and letters. The separately written [challenge](challenge.json) has 20 triplets with labels sealed before scoring. Its [results](challenge-results.json) include all predictions and changes before and after literal delivery. These are model-authored examples without human adjudication.
* [Calibration evidence](unknown-scores.json) and [cutoffs](unknown.json) use Q66b for development. [Transfer](unknown-transfer.json) records all five routing and field statistics in query order. Each dyad has a positive familiar control and three matched substitutions. The 13 rules include route alone plus four feature sets at three rank cutoffs. The endpoint is passing the filter. No new captions are generated for the 128 inventory tests.
* [Codec](codec.json) checks actual source and vector restoration for 640 queries. A compact packet preserving text may still perturb coordinates.

## Score differences

Save ordered cosine differences on the PR for every comparison. All indices are zero-based. Query order is [queries.json](queries.json) paired with [labels.json](labels.json). The 512 vector rows skip the last four vocabulary controls of each 20-row block. Scalar receipts allow a public recount. Recomputing the floats requires the private matrices.

| File | Convention |
| --- | --- |
| [orders.json](orders.json) | Each row contains three 29-ID menus indexing [captions.json](captions.json), their winning positions, switch probabilities (neutral, repair, damage) or null on agreement, chosen menu 0 or 2, and 3 × 29 cosine differences. Menu order is original, paired, ordinary. Subtract the original winner's cosine with the query from every candidate's cosine with that query. This retains 44,544 differences. The field scorer can choose a lower cosine. |
| [delivery.json](delivery.json) | Indexed by selected caption ID. Store passive sender, passive signed margin (nonnegative selects the alphabetically first name), second menu strings, winning position, cosine offsets relative to the second winner and one minus cosine between selected and returned caption. The query at this step is the selected caption embedding. |
| [transport.json](transport.json) | Ordered stage names, signed chart margins oriented toward the first sorted name, effective key counts and cache costs. Text overlap is a separate diagnostic. The selector consumes none of these chart margins. |
| [regret.json](regret.json) | Each row stores ordinary winner cosine minus original winner cosine, menu index chosen by strict positive difference (ties keep original), and returned correctness flags for all three winners. |
| [numerical.sha256](numerical.sha256) · [study.sha256](study.sha256) | Ordered input hashes and public evaluation code, model and evidence fingerprints. The earlier [kit](../q66b/kit.sha256) identifies the standard weights. |

## Public checks

Use Python 3.12 and the [research dependencies](../../../../.github/lean/requirements-research.txt) from the repository root.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
c=papers/data/rbf-field/q66c
b=papers/data/rbf-field/q66b
sha256sum -c "$c/study.sha256"
python -B -m pytest -q "$t"/test_q66c*.py
python -B "$t/q66c_bind.py" --check
python -B "$t/q66c_challenge.py" | cmp - "$c/challenge-results.json"
python -B "$t/q66c_unknown.py"
python -B "$t/q66c_unknown.py" --transfer-replay
python -B "$t/q66c_score.py"
python -B "$t/q66c_regret.py"
```

## Numerical replay

Use the variables above. Set `e` and `undated` to the Q65e primary and undated kits, `original` to the Q66 inputs, `prior` to the [Q66b numerical kit](../q66b/README.md#numerical-replay), `weights` to the [standard weights](../weights/README.md) and `archive` to the private `ssm-q66c-inputs.zip`. All three new streams use Cloudflare `@cf/baai/bge-m3` CLS, 1,024 little-endian float32 coordinates per ordered text. The kit contains 640 queries, 3,248 new menu strings and 273 new feedback strings. Identical keys already present in the earlier kits are reused.

```bash
work=$(mktemp -d)
unzip -q "$archive" -d "$work"
seal="$PWD/$c/numerical.sha256"
kit="$PWD/$b/kit.sha256"
(cd "$weights" && sha256sum -c "$kit")
(cd "$work" && sha256sum -c "$seal")
python -B "$t/q66c_panel.py" "$e" "$work"
python -B "$t/q66c_switch.py" "$work" "$weights" "$e" "$undated" "$prior"
python -B "$t/q66c_keys.py" "$work" "$e" "$original" "$prior" "$weights"
for phase in select deliver
do
    python -B "$t/q66c_run.py" "$work" "$e" "$original" "$prior" "$weights" "$phase"
done
python -B "$t/q66c_score.py" "$work"
python -B "$t/q66c_unknown.py" --work "$prior" --weights "$weights"
python -B "$t/q66c_unknown.py" --transfer "$work" --weights "$weights"
(cd "$work" && sha256sum -c "$seal")
for file in queries labels gate orders captions codec delivery transport vector
do
    cmp "$work/$file.json" "$c/$file.json"
done
```
