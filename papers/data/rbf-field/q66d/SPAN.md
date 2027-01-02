# S13 source evidence and S15 return · OMN-264, OMN-265 and OMN-267

**Development only.** Historical letters and the 72 Q66c reports were already exposed. The [52 new contrasts](span-cases.json) are model-written and were used during implementation. No independent human score, promotion or vector comparison follows. Q65e stays the default.

## Reproduction

From the repository root in the study environment, the following commands verify [aggregate scores](span-results.json) and [individual decisions](span-traces.json) for 164 documents. Each document has four reader outputs, with original and passive readings, field errors, and, for the span readers, offsets and reasons for withholding events.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B tools/rbf-field/q66d_span_study.py --timing
python -B -m pytest -q tools/rbf-field/test_q66d_span.py
```

[The reader](../../../../tools/rbf-field/q66d_span.py) uses [saved dependency arcs](span-arcs.json) keyed by SHA-256 of exact UTF-8 source. The public graph records only offsets, POS, dependency labels and graph indices. No token text, lemmas or lexical payloads are saved. The reader normalizes inflections locally from the existing public panel text. This changed one report (unlisted-a). Reading the inflected verb overnight locally recovered two additional allocations versus 71/101 with parser lemmas. Blank-line paragraphs parse separately. [The generator](../../../../tools/rbf-field/q66d_span_parse.py) reads only text from the three source panels plus the 80 evidence contrasts used separately by OMN-266. No predictions or labels enter parsing. Cached replay needs no spaCy or vectors. New reports or verification of the parser itself need a separate optional environment. Missing parser support for new text raises an error.

```sh
python3.12 -m venv /tmp/ssm-parser
/tmp/ssm-parser/bin/python -m pip install spacy==3.8.11 click==8.2.1 typer==0.24.1 'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl#sha256=1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85'
/tmp/ssm-parser/bin/python tools/rbf-field/q66d_span_parse.py
```

The [small English pipeline](https://spacy.io/models/en#en_core_web_sm) occupies about 15 MiB installed for model data. NER is excluded. No fitting on these letters occurs. Prior web training exposure is unknown. The CLI reproduced the stored arcs. For local checks, `replay(detailed=True)` also computes subgroup totals and fingerprints. The detailed fingerprint uses sorted JSON keys. The individual trace records the current local-inflection run, including the extra allocations in `unlisted-a`. Use `--write` only for an intentional artifact rebuild.

## Measurements

[The study](../../../../tools/rbf-field/q66d_span_study.py) uses identical text and metadata, the Q66c trial adapter for the frozen Q65e reader, and frozen Q66c scope. It counts one-to-one document-local seven-field matches before return. The closed [nine-plural audit](../../../../tools/rbf-field/q66_grading_audit.py) changed no match, so strict and fact-equivalent precision and recall coincide. Precision with zero outputs is undefined. Extras include partial-answer errors. Deferrals count explicit abstentions. Silence counts all reports without an assertion. Median CPU wall time in milliseconds covers the reader call after model initialization. Parsing is timed separately in the other environment. Timing varies with load and does not gate replay.

|Panel|Reader|Matches / outputs / targets|Precision|Recall|Extras|Defer / silent|Reader ms|Parse ms|
|---|---|---|---|---|---|---|---|---|
|40 letters|Q65e|0 / 0 / 33|—|0%|0|11 / 40|0.635|—|
||Q66c|0 / 1 / 33|0%|0%|1|33 / 39|1.393|—|
||Dependency|12 / 12 / 33|100%|36.36%|0|21 / 28|0.197|31.538|
|72 Q66c reports|Q65e|9 / 9 / 101|100%|8.91%|0|48 / 63|0.298|—|
||Q66c|93 / 93 / 101|100%|92.08%|0|18 / 19|0.526|—|
||Dependency|73 / 76 / 101|96.05%|72.28%|3|23 / 29|0.110|6.079|
|52 contrasts|Q65e|0 / 0 / 40|—|0%|0|48 / 52|0.230|—|
||Q66c|28 / 34 / 40|82.35%|70%|6|22 / 25|0.336|—|
||Dependency|40 / 40 / 40|100%|100%|0|20 / 20|0.085|5.133|

Q66c accepts scalar metadata. The adapter rejects one conflicting author and two invalid or multiple anchors before invoking it, retaining all three in the denominator without abstention credit. Timings exclude rejected inputs and refer to the original parser-lemma run. All 12 historical matches came from the 22 presidential facts. None of the 11 Clemens facts matched. Formulaic dispatches with explicit correspondence headers account for the gain. No inference about unrestricted prose is justified.

On Q66c lists, a later sentence qualifying a transfer as rumor caused two unsupported allocations in `attribution-c`. Two separate days sharing a predicate collapsed into one unresolved reading in `two-labels-c`. The post-hoc `cautious` arm withholds reports with a retrospective qualification and events where separate counted items compete for multiple dates. It retained 73 matches and removed all three extras, raising deferrals from 23 to 25. It recovered neither dated event. The arm left the other panels unchanged and needs independent validation. Q66c remains stronger on these lists.

## Binding and limitations

The [PropBank send.01 frame](https://verbs.colorado.edu/propbank/framesets-english/send-v.html) motivates sender, item and destination roles. Dependency rules map subjects, direct objects, passives, datives and prepositions into these slots, reverse receive participants and preserve predicate-local negation. This is a limited role mapping, without a trained semantic role classifier. A shipment nominal needs an affirmative arrival. An embedded statement needs an affirmative record predicate. Quotes, proposals, questions and ordinary hearsay are withheld. Only represented cues receive offsets. Header references name their metadata source. Each retained claim has `verified=false`.

First and second person use one explicit header identity. A third-person subject can inherit a unique preceding proper subject under a closed local-reference assumption. Conflicting antecedents, joint subjects, uncertain allocations and mismatched lists defer. Equal-length lists with “respectively” align positionally. “Each” licenses distribution. Multiple local recipients need ordered object-to-recipient links. On the 52 contrasts the dependency arm recovered 7 participant, 10 coordinated, 6 scope and 17 clock facts. Q66c recovered 2, 10, 4 and 12. Q66c produced four unsupported allocations and two further time mismatches. The new arm deferred on all 20 inconclusive cases.

Compare directed participant multisets, then participant–item–quantity allocations separately from predicates. Swaps count reversed unmatched role pairs. Missing and unsupported allocations are the two multiset differences. Cardinality compares total events per report, and duplicate extras exceed both one and the gold multiplicity. On the exposed lists the dependency arm matched 74 predicates, dropped 27 allocations and emitted two unsupported allocations, with 17 cardinality errors and zero swaps or extra duplicates. Only 73 allocations also carried the right day. Clock attachment errors count matched allocations lost after requiring time, including unresolved days. These projections can overlap.

[Relative time normalization](https://aclanthology.org/S13-2.pdf#page=103) needs a reference. The reader uses the supplied anchor only for explicit relative phrases, with Gregorian calendar arithmetic and no wall clock. Missing cues produce null. Invalid, absent or competing anchors for a relative cue produce unresolved time unless all alternatives agree. Preserve literal cues, possible dates and attachment roles. Item dates stay on items. Day and month ambiguity retains both interpretations. Separate coordinated predicate clauses get separate clock windows. The contrasts include leap and year boundaries, mixed dates and negative events. They do not cover unrestricted interval reasoning.

The legacy passive channel returned 8 of 12 extracted historical facts. The explicit `SSM/7` text channel serializes exactly the seven typed fields and parses only a canonical record. It preserved all 12 and every emitted frame across panels with zero drift. No source provenance, correctness, original prose or independent verification is recovered by that channel. Keep offsets and deferred evidence alongside it.
