# Q65c · Corroboration guide

[Registered comparison](PLAN.md) · [Frozen method](METHOD.md) · [Fingerprints](fingerprints.json) · [Dataflow](../DATAFLOW.md#q65c) · [Equations](../MATH.md#q65c)

## Reproduce

Run from the repository root. The numerical run uses CPU PyTorch and one BLAS thread. The first command after setup checks the four deployed model files, router, reader and experiment code, and test manifests against their published SHA-256 fingerprints. The second checks the aggregate counts, paired intervals, exact tails, transition tables and decision. Both are offline.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/q65c_replay.py" --fingerprints
python -B "$t/q65c_replay.py"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q "$t"
```

For an authorized numerical replay set `inputs` to the extracted private Q65c archive. The following commands check the input files and reproduce the choices, score, mechanism removals, delivery and journal tests. The replay regenerates candidate menus and selections and checks the decision receipt before reading outcomes. Raw vectors stay outside the repository. Matching fingerprints establish file identity. Independent replication requires new observations.

```bash
(cd "$inputs" && sha256sum -c SHA256SUMS)
python -B "$t/q65c_replay.py" --private "$inputs" --fingerprints
python -B "$t/q65c_replay.py" --private "$inputs"
```

## Run the readers

Q65c uses the existing Q65b installation. Provide a new destination for `kit`. The cache in the private example contains the query's own menu and the source spans used for the separate text path.

```bash
python -B "$t/ssm_weights.py" --install "$kit" --q65b
for mode in q56 q65c-nine q65c
do
    python -B "$t/ssm.py" decode "$inputs/query.f32" --weights "$kit" --cache "$inputs/cache.json" --selector "$mode"
done
python -B "$t/ssm.py" events "$inputs/example.txt" --q65c --weights "$kit" --cache "$inputs/cache.json"
```

## Interpret the output

The nine-option menu is a prefix of the 29-option menu. In the vector tables, `stock` means Q56 at nine, `q56` means Q56 at 29 and `refit` means its historical refit at 29. The two Q65c widths are `nine` and `q65c`. Earlier Q65 and Q65b narrow arms have the suffix `_nine`. In the source tables, `old` means Q64, `prior` means Q64b binding, `stock` uses Q56 on the new spans, `direct` precedes membership and `bound` requires the source frame in its own menu. A report is exact only when the entire ordered list matches. The unsupported panel stays separate. None of these paths verifies a fact.

## Source amendments

Use `events --q65c-commitment` for the first source amendment and `events --q65c-evidence` for the second. Both are opt-in. In the following offline commands `inputs` is the extracted primary archive and `second` and `third` are the extracted commitment and evidence archives. Use the same single-thread settings.

```bash
python -B "$t/q65c_scope_score.py" --private "$inputs" --followup "$second"
python -B "$t/q65c_scope_score.py" --private "$inputs" --followup "$second" --recheck
python -B "$t/q65c_scope_score.py" --private "$inputs" --followup "$third" --evidence
```

The numerical environment was Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.10.0 CPU. The manifest records the current dispatch code and retains the original dispatcher fingerprints and revision. The source readers and original outcomes remain distinct. [First amendment](COMMITMENT.md) · [Second amendment](EVIDENCE.md)

## Joint confirmation

The [fresh trial](confirmation/PLAN.md) combines the unchanged Q65c vector selector and the second source amendment. It has its own [inventory](confirmation/inventory.json), [model and source fingerprints](confirmation/fingerprints.json), [choice receipt](confirmation/seal.json), [paired scores](confirmation/results.json), [independent recount](confirmation/recount.json), [repairs and losses](confirmation/mechanism.json), [delivery](confirmation/delivery.json) and [joint decision](confirmation/gates.json). Do not pool it with the registered run. Each has 158 paired checks. Only the original has the diagnostic score removals.

The first two commands below use public files only. For the remaining commands set `joint` to the extracted `ssm-q65c-confirmation-inputs.zip`. The older archives are not needed for this run. The input archive contains the historical text needed to check disjointness and the archived nonassertions.

```bash
python -B "$t/q65c_replay.py" --confirmation --fingerprints
python -B "$t/q65c_replay.py" --confirmation
(cd "$joint" && sha256sum -c SHA256SUMS)
python -B "$t/q65c_replay.py" --confirmation --private "$joint"
python -B "$t/ssm.py" decode "$joint/query.f32" --weights "$kit" --cache "$joint/cache.json" --selector q65c-nine
python -B "$t/ssm.py" events "$joint/example.txt" --q65c-evidence --weights "$kit" --cache "$joint/cache.json"
```

In both manifests the `repository` map covers the actual files used for replay. The private fit receipt identifies the parameter files by content and the public fit summary names their roles. `inputs` covers the private text, indices and menu receipts. The source batch digest covers ordered report and span inputs. The selection receipt commits to keys, choices and the exact passive captions requested for delivery. The numerical replay rebuilds these from the supplied bytes and compares the final output files. None of these checks treats the same embeddings as an independent statistical replication.
