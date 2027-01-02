# OMN-259 · Prepare independent prose validation

[Blank forms](forms.json) · [Offline preflight](../../../../../tools/rbf-field/prose_intake.py) · [Annotation rules](../ANNOTATION.md) · [Power ledger](../POWER.md) · [Source separation](../../q66c/HOLDOUT.md)

**Both comparisons remain unopened.** There are no human observations or labels in this kit. The initial design calls for 100 correspondence documents and 100 operational handovers per look. With separate replication this means 400 documents and 800 independent document reviews before adjudication. At least 30 independent components per collection per look are required even for that initial design. It produced zero joint passes in 1,024 planning simulations at a five-point gain. This kit checks logistics. It cannot authorize scoring.

## Before collecting

1. Appoint an independent custodian. Identify two consenting providers with distinct authors. Inventory original 2026 English correspondence for A and operational handovers for B. Obtain documented permission for private study and aggregate reporting from the rights holders and contributors. Record exclusions without copying unlicensed text.
2. Use separate development material to measure cluster sizes, dependence, missingness, prevalence, safety outcomes and variable F1 denominators. Simulate all endpoints against both controls at both looks. Recheck null calibration. Require defensible family error control and at least 80% joint power. Register any revised sample, sampling code, comparators, allocation and stopping rules **before** opening any labels. A larger simulated scenario alone cannot justify its sample size.
3. Keep the originals, grants, identity map, held-out inventories, review packets and receipts offline outside the checkout. Assign test and replication by provenance component before sampling. Resolve aliases, coauthors, threads, replies, events and near duplicates across the entire frame, including development. Do not filter on model results, verbs or label frequency. Freeze the ordered register independently before drawing. Confirm completeness and blindness with a second custodian check.

## Private files for a rehearsal of the initial design

Use the keys in [forms.json](forms.json) as blank templates. Replace placeholders and build these files in a private directory. No private data or completed forms belong in this repository.

| File | Contents |
|---|---|
| `frame.json` | The `frame` object. Enter distinct provider codes for A and B and lowercase SHA-256 digests for each conventions file. In source order list every stable opaque document ID, collection and split (`test` or `replication`). Set `excluded` to null for eligible records. Otherwise record one of `no_permission`, `non_original`, `development`, `duplicate`, `language`, `outside_year` or `out_of_scope`. Retain detailed reasons privately. |
| `aliases.txt`, `senses.txt`, `metadata.txt` | Local canonical contributor dictionary, predicate senses and metadata conventions. Include rules for anchors and author identity. |
| `grants/<digest>` | Actual permission records. Each filename must match the lowercase SHA-256 of its contents. The custodian must verify validity and coverage. |
| `development.json` | All development and calibration originals under review as an array of `development_row` records. Include complete inherited provenance in a separate [lineage audit](../PARTITIONS.md). Unknown ancestry limits any claim. |
| `test.json`, `replication.json` | Arrays of eligible `inventory_row` records, using the [original inventory format](../ANNOTATION.md#sampling-and-rights). Use canonical IDs throughout. Include all authors and shared links, even for rows beyond the sample. |
| `test-metadata.json`, `replication-metadata.json` | Map each eligible ID to a `metadata_by_id` record. Use ISO creation day, language `en`, original flag true and SHA-256 of the exact UTF-8 text. |

From the checkout root set `private` to the outside directory. The first command reads only the public planning record. The second creates a new private receipt. Keep it and the original files in independent write-protected custody. Verify this receipt before each handoff.

```bash
set -euo pipefail
umask 077
tool=tools/rbf-field/prose_intake.py
python -B "$tool"
(set -C; python -B "$tool" "$private" > "$private/receipt.json")
python -B "$tool" "$private" --verify "$private/receipt.json"
```

The tool checks grants by byte digest, registration, source metadata, missing rows and collisions across the **full** inventories. It runs the original deterministic sampler separately for both looks. A malformed or changed intake exits with status 2. A successful check reports private counts and commitments only. It cannot discover hidden exposure, ascertain authorship, prove representativeness or validate permissions. The 100-document sampler is frozen. Do not enlarge its draws by repeating it on favorable subsets.

## Human review handoff

After design approval, issue only the selected original texts, IDs and permitted headers to two reviewers separately. Supply the same `custodian_freeze` from the applicable look. Use the [review commands and identity rules](../ANNOTATION.md#two-blind-passes) separately for each inventory. Each reviewer fills a `review` packet with human and blindness declarations, their own code and one `label` per sampled ID. Add one `event` for each signed fact. A denial remains a fact. Explicit scoped absence, missing evidence and unresolved readings are different states. Preserve the original reviews unchanged.

Record raw agreement, confusion counts, Cohen’s kappa, event matches and denominators separately for A and B before adjudication. Null means undefined. A third independent human uses the `resolution` packet, both ordered pass hashes and a `decision` for each disputed ID, including evidence-only changes. Keep adjudication reasons and final hashes sealed from tuning. Follow the [two-look protocol](../POWER.md#prospective-ledger), stopping at the first failed comparison. Never substitute generated labels or use the second look to revise the first.

## Local verification

```bash
python -B -m pytest -q tools/rbf-field/tests/test_prose_intake.py tools/rbf-field/test_q66d_annotations.py
```

The tests use temporary synthetic records and simulated declarations. They exercise cross-look collisions on **undrawn** records, incomplete registers, changed permissions, receipt order, duplicate keys and the complete review-to-resolution interface. None of their outputs count as human agreement.
