# Prospective Q66 confirmation checklist

[Design](PLAN.md) · [Historical exposure](OVERLAP.md) · [Split and inference helpers](../../../../tools/rbf-field/q66_holdout.py) · [Executable fixtures](../../../../tools/rbf-field/test_q66_holdout.py)

**No human confirmation has run.** Q65 through Q65e and Q66 through the Q66c pilot and engineering trial informed successive revisions. Retain their original decisions and failed gates. Treat comparisons selected across those attempts, retrospective exclusions, alternative graders, thresholds and reader rankings as exploratory. There was no common prospective error budget across those attempts. Q65e remains the baseline.

## Before training

1. Freeze the sampling frame, licenses, permissible equivalences, exclusion reasons, provenance and alias dictionaries. Group all copies, replies, translations, near duplicates and counterfactual edits with their source. Take connected components across authors, threads, events and shared records. Split those components before tuning any stage. Build cross-fitted development features without access to the held-out group at **any** upstream stage.
2. Register the complete training and calibration ancestry of every component for every arm, including inherited models, exposure to prior evaluations used to tune a choice, inventory construction and calibration. Keep human test and replication identities sealed from model development. An incomplete lineage blocks a disjointness claim. Audit external encoder pretraining separately and state unknown exposure.
3. Use the strict metadata guard below for the **fully disjoint challenge**. Familiar-vocabulary controls intentionally reuse words. Keep them separately identified and report exposure by dimension. In natural-prevalence samples retain ordinary repeated vocabulary and report collisions openly. Do not filter a sample after collection to manufacture novelty. No control or natural set qualifies for an all-dimensions-disjoint claim if the strict check fails.

From repository root run the following checks. The final command must refuse the archived Q66c trial with exit status 2. Its upstream exposure includes all 64 dyads, 16 names and six verbs and it lacks both independent human panels.

```sh
python -B -m pytest -q tools/rbf-field/test_q66_holdout.py
python -B tools/rbf-field/q66_holdout.py --q65e-precision
python -B tools/rbf-field/q66_holdout.py --q66c
```

Run `python -B tools/rbf-field/q66_holdout.py --manifest split.json` on a new canonical manifest. The executable fixture illustrates its structure using fictitious identifiers. The root has four row arrays named `train`, `calibration`, `test`, `replication` and a `stages` map. Each stage lists all development row IDs that influenced it, transitively for inherited or deterministic components. Include router, roles, generator, direction, polarity, fields, specialist, paired, construction, count, switch, inventory, selector, source and return, plus any other fitted components.

Each row has a unique `id`, `origin` of `human` or `controlled`, a lowercase `text_sha256` over exact UTF-8, `cluster`, `variant` family and `template` family. Supply nonempty arrays of canonical `authors`, participant `names` including aliases resolved to one ID, and `verbs` grouped by morphological family. Use the literal string `absent` for names or verbs only after verifying there are no mentions. An empty asserted set can contain many mentions. Register all contributors and the scenario source for controlled edits. Keep private identity mappings apart from published counts.

The strict guard compares all partitions, including train versus calibration and test versus replication. It treats every co-mentioned pair as unordered. Unknown IDs, omitted stages, evaluation IDs in development, split families and repeated keys fail. The guard checks declarations. It cannot discover hidden training rows, verify human authorship or certify power. Have a separate custodian reconcile the manifest with source hashes and fitting logs before releasing a disjointness result.

## Sampling and human work

- Start with at least 64 independent vector scenarios, retaining the 48 crossed views per scenario, eight nuisance contexts, counterfactual edits and new nuisance families. Count scenarios, never edits, toward the floor.
- Cross familiar and unseen participant identities with familiar and unseen predicate families. Start with at least 32 independent families per cell. Separate one unfamiliar name, two names, a verb alone and both changes. Freeze aliases, inflections, homographs and senses before fitting. Report unknown passes, unsupported emissions, genuine correct answers, known-fact losses and deferrals separately at matched coverage. The archived inventory emitted 20/32 incorrect verb-only responses even though neither name-only condition nor the joint condition emitted any. Those 32 matched blocks are diagnostics.
- Target an initial **100–200 licensed human-authored documents** across two new collections at natural prevalence, each with at least 30 independent author or conversation clusters. Recruit a separate author-disjoint replication under the same protocol. Expand beyond that initial range as power requires. Keep enriched safety cases out of prevalence estimates.
- Two independent humans label each document blind to one another and to predictions. Preserve raw labels, evidence offsets, speaker, assertion state, event identity, actor, recipient, predicate sense, quantity, item, polarity and time with anchor and scope. Separate explicit emptiness, denials, plans, reported statements, conflict, unresolved evidence and abstention. A negative event is a signed fact. A deferred output earns no explicit-empty credit.
- Before scoring, report exact document agreement with and without empties, disagreement by field and assertion class, and one-to-one strict event agreement. Preserve both passes. An independent adjudicator records each resolution, evidence and unresolved alternatives using a fixed guide. Freeze the adjudicated set and hashes before unblinding. Model-only labels remain development data.

## Prospective error budget and power

Freeze a finite ledger of **L** evaluation looks before opening any labels. Count each planned revision and independent replication that can support a claim as a look. Record index, split, prior failed attempts, model and input digests, comparator choices, costs, endpoint definitions, seed, thresholds and disposition. Allocate 0.05/L per look and 0.05/(12L) per one-sided contrast. The single-look design in PLAN.md uses 0.05/12. A confirmation plus replication with no revisions would use 0.05/24 each contrast. Do not reset the ledger after a failure or reuse test labels for a revised reader. A spent budget supports exploratory work only.

For each look require positive paired lower bounds against **both** Q65e and the strongest eligible challenger chosen on disjoint development data, separately at every delivered endpoint.

| Endpoint | Paired unit and score |
| --- | --- |
| Vector | Whole scenario, equal-cost six-field exactness including route failures |
| Clock | Source provenance group, anchored joint count and time |
| Predicates and participants | Two endpoints, whole held-out families, exact reports |
| Prose A and prose B | Two endpoints, independent author or thread components, pooled strict fact F1 per collection |

Use the largest shared provenance unit and the same 20,000 whole-cluster resamples for dependent contrasts. The helper `paired_bounds` takes independent groups of co-observed endpoints, each with aligned rows of cluster totals for candidate, Q65e and challenger. Supply numerator and denominator as successes and trials or twice matched facts and twice matches plus misses and extras. Recompute pooled ratios in every draw and take the inverse empirical CDF of the paired differences at the allocated tail. Missing denominators and incomplete comparisons fail closed. Check tail resolution before freezing. Bonferroni limits the sum of nominal errors. Percentile bootstrap coverage remains approximate, especially with few clusters.

- Prespecify minimum useful gains, risk tolerances, plausible base rates, dependence and cluster sizes from disjoint development data. Simulate complete studies with all endpoints, both controls, safety gates, preservation and required replication together. Reuse correlated development clusters across related outcomes. Report simulation count, seed, uncertainty and the proportion passing **everything**. Check null calibration separately. Require at least 80% joint power before unblinding. Enlarge the design or mark it inconclusive if power or development coverage is inadequate.
- For zero failures in independent families, the one-sided upper risk limit is `1 - tail^(1/n)`. To target risk `r`, use at least `ceil(log(tail)/log(1-r))` families. At 1% risk that is 299 for a single 5% test or 546 at 0.05/12. Preallocate any additional inferential safety claims and adjust the ledger before sampling. Related edits supply no extra independent trials.
- Preserve all 16 Q65e lower bounds, source, warrant and return checks. The precision command verifies exact empirical resampling mass `16^16 = 2^64`, mean total equal to the observed sum of 16 paired gains, and both archived percentile endpoints for each Q65e check. This verifies arithmetic only. Keep the original registered gates separate from new simultaneous comparisons.
- Require zero unsupported assertions, polarity reversals and time overextensions on controlled safety records, including extras in partial answers. Require no loss in nonempty exact coverage or explicit-empty decisions on matched controls. Record all missing delivery paths, passive and second returns, hashes, ordered cosine differences and costs. Any failed prerequisite blocks promotion.
