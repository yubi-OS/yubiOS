# OMN-259 · Prospective human annotation intake

**No human data have been collected or adjudicated.** This freezes a procedure and gives an [offline custodian tool](../../../../tools/rbf-field/q66d_annotations.py). The [fixtures](../../../../tools/rbf-field/test_q66d_annotations.py) exercise schema and arithmetic only. Development letters, templates, rewrites and model judgments are excluded. [Prospective power, lineage and replication checks](../q66c/HOLDOUT.md) still govern any confirmation.

## Sampling and rights

Collect A from private correspondence and B from ordinary operational handover notes. Use two separate consenting organizations with disjoint authors. A custodian inventories all eligible English human originals created in calendar 2026, before seeing predictions. Obtain documented permission for private study and aggregate reporting from the rights holder and affected contributors. Exclude submissions without that permission, machine-generated text, translations, development sources and duplicates. Keep an exclusion log. Do not search for transfer verbs, rebalance classes or enrich cases. Restrict originals, identity maps, grants, labels and decisions to the custodian environment. Never upload them as study outputs.

Freeze provider identities, the complete ordered eligibility log, licenses, exclusions, author aliases, senses and metadata conventions before sampling. Build connected components across contributors, replies, event references, near duplicates and shared records. Resolve cross-collection connections before registration or stop. Use the same provenance check against prior development and future replication. Unknown pretraining exposure remains a limitation.

The private inventory is a JSON array with unique stable source `id`, original `text`, `collection` A or B, nonempty lists `authors` and `links` of canonical pseudonyms and shared provenance identifiers, component `cluster`, `origin` equal to `human`, `license_sha256` over the permission record and `consent` equal to `private-study-and-aggregate`. The tool checks declarations. Independent custody must verify actual authorship, permissions, completeness and blindness.

Within each collection take the first 100 documents ordered by SHA-256 of the compact UTF-8 JSON array containing `ssm-q66d-2027-01-01`, collection and stable ID. Require at least 30 independent components per draw. Stop on shortfall, without redrawing a more favorable sample. These 200 documents are an initial design, with no guarantee of 80% joint power. Any expansion must be registered before opening labels. Reserve a separate author-disjoint replication. An inadequate power result or missing license blocks confirmation.

## Two blind passes

Run the first command privately and archive the emitted inventory, sample and guide hashes. The custodian uses `sample(pool)` to issue the same original text, ID and allowed header metadata to each reviewer separately. Keep model outputs and other annotations hidden. No model substitution is permitted.

```sh
python tools/rbf-field/q66d_annotations.py inventory.json
python tools/rbf-field/q66d_annotations.py inventory.json first.json second.json
python tools/rbf-field/q66d_annotations.py inventory.json first.json second.json resolution.json
```

Each private review packet contains the first command's output as `custodian_freeze`, a distinct pseudonymous `reviewer`, booleans `human` and `blind` both true, and `labels` keyed by every sampled document ID. Within each label record `state`, `events`, `evidence` as half-open Unicode character intervals in the unmodified text and `alternatives` as a list of competing readings. Evidence is required except for missing information. Unresolved or conflicting readings require alternatives.

- Use `conflict` for incompatible explicit commitments about the same occurrence. Preserve both readings. Otherwise use `asserted` for at least one licensed positive or negative fact. List any unresolved secondary mentions under alternatives. A denial about one action remains a signed fact.
- With no asserted event, use `absence` only for an explicit, scoped statement excluding all relevant transfers. Distinguish `reported` attribution from `planned` actions. Use `defer` for competing readings, questions or indeterminate scope and `missing` for no applicable evidence. A missing entry entails no exclusion.
- Each event stores predicate `span`, local `identity`, `owner` of the statement, `actor`, `recipient`, `verb`, `sense`, `item`, integer or null `count`, boolean `negative`, `day`, `anchor` and `scope`. Dates are ISO days, null when absent or `unknown` when unresolved. Record item dates separately in the evidence. Avoid assigning a document date to an unqualified transfer.
- Assign identity by first predicate start and one-based allocation order, such as `15.1`. Merge explicit coreferences only with matching owner, event and qualification. Retain separate allocations for overt distributive or ordered links. Repeated participants alone cannot establish a shared occurrence. Never split a collective amount arbitrarily.

## Agreement and adjudication

Archive both unmodified reviews first. The second command reports collection-specific state marginals, confusion counts, raw agreement, Cohen's kappa, exact state and event agreement including all documents and the subset where either pass recorded events, and field disagreements anchored to predicate spans. Kappa is observed agreement minus expected agreement divided by one minus expected agreement. Expected agreement uses the product of the two marginal proportions summed across states. Strict document-local event matching intersects multisets over all event fields one occurrence at a time. Event F1 divides twice the matches by total events in the two passes. Undefined ratios are null. Keep class counts and denominators even when agreement is low.

A third human independently resolves every differing label, including evidence-only differences, while remaining blind to predictions. Their packet replaces `labels` with the two ordered `passes` hashes and `decisions` keyed by exactly the disputed IDs. Each decision includes `reason` and a complete `label` with retained evidence and alternatives. Preserve unresolved readings. The third command checks coverage and records adjudication and gold hashes. Keep all files sealed from tuning. Only the approved custodian may evaluate a preregistered frozen reader after the remaining gates pass.
