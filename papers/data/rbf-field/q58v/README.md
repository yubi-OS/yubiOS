# Q58 validation · Ambiguous event identity

[Data flow](../DATAFLOW.md#q58-validation) · [Mathematics](../MATH.md#q58-validation) · [Frozen protocol](PLAN.md) · [Later diagnostic design](FOLLOWUP.md) · [Test record](tests.txt)

The test asks whether two reports must describe the same event, can describe separate events, or leave both possibilities open. It also checks whether a group of reports constrains the answer more than all its pairwise labels together. The controlled domain has two offices, two shifts per day, exact directed totals and explicit limits on actual occurrences. A quotation or plan supplies no occurrence limit.

## Evidence

| Measurement | Design and code | Results |
| --- | --- | --- |
| Three to six fact reports, redactions and conflicts | [Source protocol](WORLDS.md) · [Independent truth table](../../../../tools/rbf-field/q58v_worlds.py) | [World counts](worlds.json) |
| Complete sets of jointly possible event groupings | [Closed designs](PARTITIONS.md) · [Enumeration](../../../../tools/rbf-field/q58v_partitions.py) | [Partition checks](partitions.json) |
| Fresh transfer reports and matched interventions | [Panel generator](../../../../tools/rbf-field/q58v_data.py) · [Design hashes](design.json) · [Blind runner](../../../../tools/rbf-field/q58v_blind.py) | [Lists](lists.json) · [Ranking and transport](rank.json) · [Choices](seal.json) |
| Frozen inference, contacts between mentions and verified claims | [Evaluation](../../../../tools/rbf-field/q58v_measure.py) · [Extra return keys](reread-plan.json) | [Decisions and paired intervals](results.json) · [Crossed probes](crossed-probes.json) · [Matched probes](matched-probes.json) |
| Empty slots, minimum evidence and correctly decoded false joins | [Diagnostic script](../../../../tools/rbf-field/q58v_followup.py) | [Follow-up](followup.json) |

The vector panels have different transfer content, different rule wording and different duplicate rates. Compare each with its own controls. Neither the difference between waves nor the repeated realizations of a sentence pattern measure a causal effect of voice. All checked-list scores use the original source index. The count reference, annotated pair labels and known slot sets enter scoring only.

## Replay from a checkout of PR 342

The two source experiments use the Python standard library. They generate the inputs, derive the expected answers separately from the reader, evaluate the unchanged code and write results outside the checkout.

```bash
set -e
export PYTHONPATH=tools/rbf-field
out=$(mktemp -d)
python tools/rbf-field/q58v_worlds.py "$out/worlds.json"
python tools/rbf-field/q58v_partitions.py "$out/partitions.json"
for file in worlds.json partitions.json; do
  cmp "$out/$file" "papers/data/rbf-field/q58v/$file"
done
```

The [complete offline replay](../../../../tools/rbf-field/q58v_replay.py) uses the private validation archive. It contains the Q56 weights, Q57 fit, Q58 note dictionary and diagnostic reference vectors, fresh Cloudflare BGE-M3 CLS vectors and saved traces. Verify the archive in a new directory. The replay writes inside its extracted cache. It checks the two references, input design, lists, ranking, prediction seal, return plan, both probe files, paired measurements and exploratory diagnostics. The latent vector annotations in `cache/worlds.json` are separate from the independent truth-table report in `cache/independent/worlds.json`.

```bash
set -e
tmp=$(mktemp -d)
unzip -q ssm-q58-validation-replay.zip -d "$tmp"
v="$tmp/q58v"
(cd "$v" && sha256sum -c SHA256SUMS)
export PYTHONPATH=tools/rbf-field OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python tools/rbf-field/q58v_replay.py "$v/weights" "$v/cache"
for file in "$v"/saved/*.json; do cmp "$file" "$v/cache/${file##*/}"; done
python -m unittest discover -s tools/rbf-field -p 'test_q58v*.py'
```

No live model endpoint or training is needed for replay. See the test record for versions. Floating-point hashes may differ on other numerical stacks.
