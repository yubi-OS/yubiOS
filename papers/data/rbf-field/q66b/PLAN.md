# Q66b · Which numbers, participants and predicates belong to this event?

[Data flow](../DATAFLOW.md#q66b-plan) · [Equations](../MATH.md#q66b-plan) · [Prior trial](../DATAFLOW.md#q66) · [Development probe](PROBE.md)

**Archived proposal.** See the [engineering trial](TRIAL.md) and [measured results](README.md) for what ran and what remains untested. [Q65e](../DATAFLOW.md#q65e-default) remains the operational baseline. The [Q66 revision](../../../../tools/rbf-field/q66_revision.py) is a separate source comparator. Keep all earlier decisions and fingerprints frozen.

**Question.** Can SSM recover a previously unreachable fact by linking each number, participant, predicate and assertion to the right occurrence, then preserve those links through delivery at a declared cost?

## Three findings that change the experiment

1. **Candidate coverage.** The day of the month occupied the count slot in every one of the 49 missing menus on 384 dated reports. [Count ranks](counts.json) show room to recover 41 quantities by admitting the runner-up. A [paid cosine comparison](alternative.json) fixed six complete facts and broke five. Measure both admissions and correct selections.
2. **Assertion scope.** The primary source reader missed 41 of 44 “show” facts. The 96-case follow-up contained zero examples of this verb. Contrast showing someone a map with evidence showing that someone sent it. Vary denial, grammatical voice and competing clauses. A [strict grammar](scope.json) withheld 132 previously correct nonempty documents. Measure false deferrals alongside false assertions.
3. **Validation coverage.** All 64 asserted facts in the two correspondence panels were affirmative and attributed to the author. Sixteen of 24 Austen records lacked a complete heading date, versus none of 28 Lincoln records. On the supplement, [ignoring time](q66b-source.json) raises the revision from four to seven matches out of 28. Most misses would survive perfect date correction of existing emissions. Prioritize event discovery and reference resolution as well.

## Research behind the design

| Prior work | Consequence for SSM |
| --- | --- |
| [MeasEval](https://aclanthology.org/2021.semeval-1.38/) links measurements to their contexts. [Event time extraction](https://aclanthology.org/Q18-1006/) uses evidence across a document. | Label each number by role and attach it to an occurrence or object. Vary quantity, day, month, identifier and document clock independently. |
| [WikiEvents](https://aclanthology.org/2021.naacl-main.69/) studies document-level arguments and coreference. [Trigger-sharing events](https://aclanthology.org/2022.findings-emnlp.85/) examines distinct events sharing a trigger. | Allow separate occurrences to share words and participants. Test whether a repeated name belongs to the same event and whether an informative antecedent survives delivery. |
| [QANom](https://aclanthology.org/2020.coling-main.274/) treats nominal predicates and arguments. [Negation scope and focus](https://aclanthology.org/S12-1035/) and [event factuality](https://aclanthology.org/J12-2002/) motivate separate decisions. | Require evidence that a nominal transfer occurred. Link the speaker and the governing negation to the transfer, report, warrant or time adjunct it qualifies. |
| [Structured prediction metrics](https://aclanthology.org/2023.emnlp-main.795/), [selective prediction](https://proceedings.mlr.press/v130/gangrade21a.html) and [replicability across datasets](https://aclanthology.org/Q17-1033/) | Match events one-to-one within each document, record coverage separately and require evidence in each collection. |

These are design precedents. The model, sample sizes and decision rules below are proposals for SSM.

## Sequence of work

**1. Separate evidence channels.** Reserve every Q66 example and edit in this folder for development. Use the same [BGE-M3](https://developers.cloudflare.com/workers-ai/models/bge-m3/) CLS endpoint and 1,024-coordinate float32 inputs. A bare-vector reader sees a single embedding and its generated offers. A source reader may use spans and documented anchors. A third, reference-assisted reader may retrieve only from a frozen inventory constructed without test reports. Never pass paired observations, opposite sentences or labels to inference.

**2. Resolve count binding before widening.** Cross quantities 2–11 with equal, competing and out-of-range calendar numbers. Include new years, months, digit and word forms, background quantities and document IDs. Compare the existing count head, cosine, a learned runner-up decision and joint count/time-role scores. Train on paired edits, infer from one observation. Keep the original nine and 29 offers intact for selection-only tests. For a separate 29-offer generation test, replace one redundant rendering in the first nine with a second quantity. This breaks prefix equivalence. Verify that all old semantic frames remain, refit any position-dependent features, and compare against a control using the same pruning and training. Charge the post-selection runner-up as offer 30. Count every additional scored template, distinct embedding and return key.

**3. Bind before corroboration.** Predict occurrence anchors and links jointly for zero, one and several transfers. Learn sender, recipient, predicate sense, quantity, item, temporal role, evidence owner, assertion and polarity from complete training records. Use swaps between sibling events, negated confirmations, copied rumors and wrong clocks as hard negatives. Compare independent fields, annotated boundaries as an upper bound, learned boundaries, joint assignments and removal of the compatibility term. Group copies by provenance. Apply mutex only with evidence of common identity and exclusivity. Keep conflicting witnesses available for review.

**4. Test open vocabulary.** Hold out predicate families and senses, names and aliases, with fresh inflections of familiar verbs as a separate control. Include literal, unfamiliar and paraphrased forms in separate strata. A source pointer may copy an unseen span with offsets. A bare vector must generate the label or defer. Report missing offers, unknown detection, false assignments and exact recall for genuinely absent labels. Repeat one-word distractor edits across held-out families, including roles and signs. Score all missing routes.

**5. Verify delivery.** Measure direct decisions, canonical text and reparse, full re-embedding and second decode, and passive sender readback separately. Preserve the evidence trace and reference clock with the lossless record. Credit a field as recovered only if the receiver actually reconstructed it. A missing time fails a qualified claim. Preserve separate empty, deferred and conflicting outcomes through the reviewer decision.

## Proposed confirmation protocol

Freeze the data licenses, annotation guide, preprocessing, seeds, splits, comparison arms, model hashes, costs and thresholds after a development-only power study and before opening any confirmation labels. These proposed minimums must be checked for joint power. Use a disjoint pilot if existing data lack a required stratum.

| Partition | Design and independent unit |
| --- | --- |
| Familiar vector | At least 64 fresh scenarios. Cross two quantities, three calendar regimes, two signs, both directions and two voices within each scenario (48 views). Keep every transformation in its parent cluster. Check participant-pair and template dependence separately. |
| Vocabulary | At least 32 independent families per familiar/new predicate × familiar/new participant cell. Compare isolated, competing and repeated events. Hold whole families out of fitting and calibration. |
| Source safety | Match positive events, explicit denials and nonassertions within the same record. Include multiple speakers, disjoint times, shared predicates, partial-day negation, item dates, clock rollover, aliases and unresolved references. |
| Natural prose | Two new collections, each targeting at least 30 distinct author or conversation clusters. Keep replies and copied text together. Blind double human annotation and adjudication precede scoring. Preserve natural prevalence in the primary sample, then separately enrich for denials, reported speech and incomplete dates. A model-labeled pilot alone cannot qualify. |

Simulate the entire decision at a declared minimum useful improvement from development clusters, preserving dependence between endpoints. Target at least 80% joint power. Enlarge panels before opening labels or mark the contrast inconclusive. Use the largest unit sharing an author, thread or source event in paired resampling. Do not infer independence from the number of edits.

**Proposed decision.** Require positive simultaneous lower bounds at delivery against Q65e and the strongest applicable frozen Q66 reader chosen on development data. Compare six endpoints against both controls.

1. Equal-cost six-field exact vector recovery.
2. Joint quantity and time recovery on anchored source records.
3. Exact source recovery with held-out predicates.
4. Exact source recovery with held-out participants.
5. Strict end-to-end fact F1 on the first collection.
6. Strict end-to-end fact F1 on the second collection.

Use 20,000 paired cluster draws per contrast with a one-sided Bonferroni lower percentile of 0.05/12. Recompute each statistic from pooled counts per draw. A missing denominator, an unavailable required return path or a failed safety check blocks promotion. An expanded or reference-assisted budget cannot satisfy the equal-cost endpoint.

Retain the 16 Q65e preservation bounds and its source, warrant and delivery checks. Require zero observed false assertions, polarity reversals and time overextensions on the controlled safety set, including extra facts in partly correct records. Require no loss of controlled nonempty exact coverage relative to the stronger frozen source baseline. Report unconditional recall, risk at matched coverage, uncertainty on zero errors and every failed attempt. Require an author-disjoint replication before a default change.

## Replay the development checks

Use Python 3.12 with the [research dependencies](../../../../.github/lean/requirements-research.txt). Run from the repository root. Public tests regenerate source scores and strict grammar decisions, verify the edits, recount ranks and check the aggregate alternative arithmetic and oracle ceiling. Recreating the actual cosine choices requires the private inputs.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
b=papers/data/rbf-field/q66b
python -B -m pytest -q "$t"/test_q66b*.py
python -B "$t/q66b_count.py" "$b" --check
```

For numerical replay, set `e` to the [Q65e primary kit](../q65e/README.md#reassemble-and-verify-the-inputs), `weights` to the [standard kit](../weights/README.md), `original` to the unpacked [Q66 inputs](../q66/README.md#numerical-replay), and `archive` to the private `ssm-q66b-probe-inputs.zip`. Keep vectors in private scratch space. Save ordered cosine differences to the PR along with their row mapping and sign convention. Each matrix follows its JSON array in little-endian float32 order.

```bash
work=$(mktemp -d)
unzip -q "$archive" -d "$work"
inputs="$PWD/$b/inputs.sha256"
outputs="$PWD/$b/replay.sha256"
(cd "$work" && sha256sum -c "$inputs")
python -B "$t/q66b_probe.py" "$work"
python -B "$t/q66b_count.py" "$work" --weights "$weights" --original "$original"
python -B "$t/q66b_alternative.py" prepare "$work" --original "$original" --primary "$e"
python -B "$t/q66b_alternative.py" score "$work" --original "$original" --primary "$e"
python -B "$t/q66b_metrics.py" "$work"
python -B "$t/q66b_scope.py" "$work"
(cd "$work" && sha256sum -c "$inputs" && sha256sum -c "$outputs")
for name in rankings counts alternative q66b-source scope
do
    cmp "$work/$name.json" "$b/$name.json"
done
```
