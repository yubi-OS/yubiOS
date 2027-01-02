# Integrated review of PR 342

[Plan](PLAN.md) · [Data flow](../DATAFLOW.md#integrated-revision-across-s0s15) · [Derivations](../MATH.md#integrated-revision--geometry-to-readback) · [Reproduction](../../../../tools/rbf-field/INTEGRATION.md) · [Sources](../SOURCES.md#integrated-revision-reading-guide)

**The exact vector codec works. Treat generated prose as unverified.** With exact input bytes preserved, a text decoder can still lose the relationship that matters. The evidence channel can transport that relationship if it was independently verified upstream.

[Q33’s registered comparison](../allocation/PLAN.md) required a strictly positive lower 95% bound against Q29 greedy in both directions. The [reverse interval](../allocation/REPORT.md) was [0, +7.81] percentage points. Q33 missed that criterion. [Q35](../attainment/PLAN.md) tested a change in purchases against Q33. Its [attainability and recognition gains](../attainment/REPORT.md) cleared the bound only in reverse. Q35 provided the frozen purchases for retention and a comparison policy for corroboration.

This revision closes the loop on the two technical reviews and the two codec and instability discussions. Numbering stays at Q1–Q44, including Q36b. The starting point was [98f89db](https://github.com/yubi-OS/yubiOS/commit/98f89db24033bd080a71f2363d91fb7e80ced871). The evaluation reuses research panels and is exploratory. Each table has its own denominator and information budget.

## 1. What the codec preserves

[Full rate and transition data](codec.json) · [Encoder and decoder](../../../../tools/rbf-field/vector_codec.py) · [Frozen decisions](../../../../tools/rbf-field/codec-gates.mjs)

Across the three held-out query matrices, the original float32 data take 4,612,096 bytes. Raw XZ at preset 3 uses 2,247,804. Byte-plane coding uses **2,121,073 bytes** with headers, a 54.0% reduction from raw and 5.6% from direct XZ. It requires no trained transform. Independent-process decoding of the complete title bank reproduced every byte. Grid and task modes operate on unit-normalized vectors. Their separate Schema, original and reverse models take 90,560, 90,280 and 90,352 bytes respectively.

| Stream | Bytes including all required models | Q6 /254 | Q33 original /430 | Q35 original /430 | Q33 reverse /442 | Q35 reverse /442 | Changed decisions across five comparisons |
|---|---:|---:|---:|---:|---:|---:|---:|
| Float bits | 2,121,073 | 159 | 323 | 325 | 282 | 287 | 0 |
| Exact integer grid | 2,165,631 | 159 | 323 | 325 | 282 | 287 | 0 |
| Task precision 1 | 840,461 | 157 | 324 | 324 | 289 | 291 | 54 |
| Task precision 32 | 1,511,444 | 159 | 325 | 324 | 283 | 287 | 4 |
| Task precision 128 | 1,831,583 | 159 | 323 | 325 | 282 | 287 | 0 |

Each occupation run spends 705. Q6 receives the target depth. Counts of changes include different wrong answers and both policies on the same title. At precision 32 a Q35 original success was lost even at mean cosine 0.999986. At 128 all decisions happened to agree. Only float mode promises the original bits. The proxy gain of the reference transforms was 0.072–0.083 bits per coordinate. The measured storage cost includes actual entropy coding, model overhead and the precision of the provider's inputs.

## 2. Can a new policy use the evidence?

[Policy results](policy.json) · [Original EJS](original-ejs.json) · [Original coupled](original-coupled.json) · [Reverse EJS](reverse-ejs.json) · [Reverse coupled](reverse-coupled.json)

| 705 checks per panel | Correct original / reverse | Repairs | Harms | Paid verifications | Pending | Correct in top five |
|---|---:|---:|---:|---:|---:|---:|
| Q33 | 323 / 282 | — | — | — | — | — |
| Q35 | 325 / 287 | — | — | — | — | — |
| Full-history EJS | 285 / 250 | 12 / 6 | 6 / 3 | 42 / 27 | 44 / 50 | 391 / 379 |
| EJS with stationary coupling and curl | 279 / 251 | 10 / 5 | 10 / 1 | 46 / 29 | 57 / 66 | 395 / 377 |

The new title prior starts at 279/430 and 247/442. The full-history likelihood retains all answers in a mixture over five-digit groups. It discards no inconvenient subset. The verifier charges one new answer before accepting a proposed change. A pending proposal leaves the initial decision in place. The cross-fitted harm threshold was zero in all four fits, so calibration made no further difference. The held-out groups and global queue do not support a distribution-free deployment guarantee.

Coupling produced the highest original shortlist coverage but exactly offset its ten repairs with ten losses. Counting a shortlist hit, a feasible subset or a temporary correct state as a final decision would obscure this failure. Q35's 348 original attainable cases are retrospective. The 380 target remains unmet. The current comparison also changes the title prior and likelihood. It cannot isolate a causal penalty for EJS alone.

## 3. Ontology geometry and stopping

[Schema and missing-group results](ontology.json) · [Full parent sets](parents.json) · [WordNet](word.json) · [Register ablation](register.json)

| Representation | Known depth /254 | Family at matched 512 /254 | Non-root output | Exact ancestor set | False ancestor rows | Ancestor F1 |
|---|---:|---:|---:|---:|---:|---:|
| Native | 157 | 216 | 168 | 24 | 20 | .406 |
| Scalar lens | 159 | 221 | 182 | 27 | 17 | .447 |
| Tangent ZCA | 116 | 206 | 99 | 5 | 15 | .206 |
| Fisher span | 35 | 210 | 132 | 16 | 14 | .311 |

There are 42 multiply parented nodes among the 658 evaluated Schema types, including 14 field nodes. Contracting hidden nodes prevents reading their incident edges. The open-depth rule fits on 303 reference rows and calibrates on 101. It never receives the target depth. On 124 field rows at least one expected ancestor lacked reference support. The scalar lens achieved multi-parent F1 .197. It proposed 21 internal splits with zero correct splits. None of the other projections recovered an internal insertion. The 90% mass climb by itself returned only four non-root answers for the scalar lens.

The background state won for 20/430 and 19/442 disjoint occupation groups, with the correct major group retained on just 5 and 4. On 24 multi-parent WordNet queries with 44 references, ancestor F1 was .232 and no complete set was correct. The references include the immediate parents by construction. This is a small placement test, not open-domain discovery.

On the 165-term Onto-Explorer corpus, cross-vocabulary concept matching rose from 6/18 native to 9/18 lensed and 11/18 after reference-source centering plus lensing. Same-vocabulary nearest neighbors fell from 51/80 to 32/80. This small comparison motivates a larger independent test. It does not justify universal source removal.

## 4. Does a local instability survive the full path?

[Classical controls and interventions](modes.json) · [Complete singular spectra](accumulated.json) · [Paper V prior implementation](../../../../tools/rbf-field/transport.py)

The homogeneous mode decays in every classical control. The 32-node unequal-diffusion cycle admits growing modes 2, 3 and 4 with the peak at 3. Equal diffusion and the four-node domain show no growing modes. Ambrogioni's uniform-mode example and a finite-wavelength Turing pattern describe distinct events. A growth threshold in the Gaussian reference field alone establishes neither.

All 16 sampled Schema trajectories exhibited a local sign crossing. Only **2 of 16** had a terminal singular gain above one across the 18 actual updates. Their leading gains were 1.913 and 1.143. Each trajectory records 403 gains and 621 repeated complement values. Directional finite differences agreed within relative error 4.6 × 10⁻⁷. The reversible time-axis cosine transform recovered every trajectory on its integer grid. The first three nonconstant modes carried 90.5% of varying energy versus 16.5% with shuffled times.

Near crossing, the four-position decoder Jacobian had mean off-frequency energy 12.7%. Removing one active, aligned sparse feature changed 10 token winners compared with 6 under equally sized random perturbations. Away from crossing the counts were 4 and 4. These are 64 first-block positions per condition with a single random control per trajectory. The tests show local sensitivity. They do not identify a universal semantic circuit or establish spatial translation symmetry.

The corrected class prior gave positive local growth for 222/254 Schema cases versus 216 under the empirical prior. The old role study had positive growth throughout both 96-row panels. Its contraction branch therefore needed a separate unit test. The original Q44 replay explicitly retains empirical weights and reproduced the archived hashes.

## 5. Text, facts and roles

[Initial 12-row pilot](bridge.json) · [Reference-only panel](panel-base.json) · [Pretrained panel](panel-scaled.json) · [50 shard receipts](pretraining.json) · [Inputs](inputs.json) · [Banks](banks.json)

The free-text reader sees only the decoded dense row. The frozen FLAN-T5-small backbone receives two layers of trainable cross-attention, four proposals per iteration and three rounds of fresh embedding feedback. The scaled run first aligns its initial and correction memories with frozen token embeddings for 50,000 distinct WordNet noun definitions. Both arms then fit generation and correction on the same 404 Schema references. Exact matches with the Schema bank and WordNet placement panel were excluded from the external shards. This is lexical pretraining followed by supervised adaptation. The noun corpus does not establish general-domain or multilingual transfer.

The first 12 Schema queries, 24 defining cards, 24 external WordNet definitions and 12 role frames are separate slices. One Schema term appears in both Schema slices. Do not pool them as independent observations. The metric for a defining clause is literal normalized inclusion. The role metric looks for the ordered active triple. Paraphrases can fail these strict tests. Token F1 measures word overlap. Similarity is the acceptance criterion during generation and is therefore an optimistic evaluation metric.

| Slice | Reference cosine | Pretrained cosine | Reference token F1 | Pretrained token F1 |
|---|---:|---:|---:|---:|
| Schema pilot (12) | 0.4131 → 0.4501 | 0.4757 → 0.5012 | 0.1291 → 0.0839 | 0.1683 → 0.1787 |
| Defining cards (24) | 0.4303 → 0.4557 | 0.5235 → 0.5355 | 0.1470 → 0.1185 | 0.1672 → 0.1711 |
| WordNet (24) | 0.3607 → 0.3770 | 0.4243 → 0.4464 | 0.1291 → 0.1356 | 0.1153 → 0.1213 |
| Role statements (12) | 0.3704 → 0.3974 | 0.4084 → 0.4341 | 0.0598 → 0.0576 | 0.0861 → 0.0985 |

Arrows connect initial generation to the third correction. All four slices gained cosine with lexical pretraining, but neither model returned even one verbatim target, all concepts on one defining card, a complete defining clause, or one correctly ordered active triple. On the external WordNet definitions, final token overlap was lower in the pretrained arm. The original single-row pilot and batched panel use different generation batches and separate live encoder calls. Native lexical weights and token matrices were unavailable from the dense endpoint, so those optional inputs remain untested with real encoder heads.

### Evidence transported from the source

[Packet checks](verified.json) · [Adapted EWT frames](external.json) · [Matched voice control](voice.json)

The verified packet preserved all 24 supplied clauses and explicitly abstained on all 24 when the verified choice was withheld. The evidence and framing added 8,080 bytes across those 24 packets. A digest prevents accidental mismatch with the vector. The caller is responsible for the truth of the supplied fact. The independent receiver recognized 12/12 supplied triples and 12/12 deliberate reversals. When the reversed text itself was the cosine target, the role guard kept all 12 verified incumbents.

Separately the sender recovered all 12 role triples in six adapted English Web Treebank frames, two orders per verb. A separate 768-coordinate BGE-base receiver recognized 12/12 returned clefts against an active-form bank. Both sides also scored 12/12 for each of the active and passive controls. A first-mention heuristic scored 12/12 active and 0/12 passive. This is limited transfer with an explicit roster, a surface verb list and access to source probes. It does not show unrestricted recovery from a pooled vector.

### Paired fits and grading

[Seed estimates and intervals](seeds.json) · [Arm-blind checks](blind.json)

| Seed | A F1 | C F1 | D F1 | E F1 | D cards | E cards |
|---|---:|---:|---:|---:|---:|---:|
| 34210 | 0.2791 | 0.2783 | 0.3032 | 0.3130 | 14/24 | 13/24 |
| 34211 | 0.2777 | 0.2818 | 0.2985 | 0.3141 | 13/24 | 12/24 |
| 34212 | 0.2826 | 0.2783 | 0.2947 | 0.3028 | 16/24 | 12/24 |

Seed 34210 uses the archived answers. The other two seeds refit A, C and D for 50 epochs each. E verifies D with C. The 254-row field supplies token F1. The card test ranks two candidate statements with concepts supplied and counts ties as unresolved. This is distinct from free generation and copying a verified clause. See the [row-level audit](seed-audit.json).

| Paired difference | Mean | 95% t interval across seeds |
|---|---:|---:|
| E minus A, token F1 | 0.03017 | [0.00847, 0.05186] |
| E minus D, token F1 | 0.01114 | [0.00128, 0.02100] |
| C minus A, token F1 | -0.00034 | [-0.01082, 0.01015] |
| E minus D, correct cards | -2.00000 | [-6.30265, 2.30265] |

E had higher token F1 than D on all three seeds but selected fewer correct clauses each time. The interval for card count spans zero. These small-sample intervals quantify seed variation on a fixed panel. They have two degrees of freedom and cannot quantify generalization to a new corpus.

The second rater is a frozen model with arm names and gold choices hidden. The deterministic grader found zero complete defining clauses in each original arm across the 24 cards. A, D and E contained all slots on one card each. The blind model endorsed only the correct alternative on 6, 4, 7, 9 and 7 cards for A through E, respectively, while sometimes endorsing both. It supplies a sensitivity check rather than independent human adjudication.

## 6. Replay and publication decisions

The [asset manifest](../ASSETS.sha256) covers all 124 binary paths removed from the current tree. The corresponding files were restored online from the immutable pre-migration source snapshot, packed, restored offline into another empty directory and checked by SHA-256. A separate single-bank recovery succeeded. A clean PR archive contained zero RBF float banks before hydration. The RBF tree is about 18 MiB before hydration. Earlier Git history still carries the binaries. There was no force-push, LFS conversion, release publication or production deployment.

Both Paper III sources compile with Tectonic after loading xcolor. The original 16-page, tagged browser PDF is an older publication with different pagination and content. It remains archived, with an explicit correction in the papers index. The refreshed TeX builds have layout warnings and duplicate equation anchor warnings. They were checked locally and kept out of the repository.

The [replay workflow](../../../../.github/workflows/rbf-field-replay.yml) covers the previously missing paths and tests. Local verification uses the workflow's conditioning steps on a fresh source archive with CPU dependencies preinstalled, plus integrity checks and the original Q44 replay. Cloudflare vectors and external model weights can drift. Archived result hashes and live recomputation are separate checks. See [verification](VERIFICATION.md).
