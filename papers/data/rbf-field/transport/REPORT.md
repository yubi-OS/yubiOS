# Q44 · Can meaning survive decoding and re-embedding?

**The controlled route preserved 88 of 96 fresh relationships.** The existing Q43 decoder with active wording preserved 73. Giving the Q41 source reader the same wording search closed the gap to two statements. Those two extra successes do not establish a reliable advantage for the decoder intervention. Free generation still lost 28 of 205 initially correct family decisions.

[Study plan](PLAN.md) · [Run and use](../../../../tools/rbf-field/TRANSPORT.md) · [Interactive review](review.html) · [Dataflow](../DATAFLOW.md#transport) · [Equations](../MATH.md#transport) · [Scores](results.json) · [Interventions](diagnostics.json) · [Tests](tests.txt)

## What crossed the boundary

The recipient got a new embedding of the emitted text, a fixed reader and its common reference bank. It received no input vector, selected candidate ID, expected answer, known pair, role score or decoder state. The sender could use the source and ask how alternative renderings of **its own prediction** would be read. Both sides shared the roster and twelve verbs. In free generation the sender had the original vector and a fixed reference frame.

The [plan](https://github.com/yubi-OS/yubiOS/commit/7e8e842b796aa3df06192eb8910416b645d70fbf) preceded the new embeddings. The [forms](forms.tsv) define 48 fresh frames with two role assignments each, four fresh names and twelve familiar actions. Each action contributes two voice forms and two paraphrases. The program shuffles directions before batched inference. The full arm needs no other row. The program checks disjoint marker patterns against the earlier banks. The writer used 72 unique Q41 training patterns, the existing Q41 heads and frozen Q39D. [All primary proposals and selections](https://github.com/yubi-OS/yubiOS/commit/132708c20e768fe3c02aeb0ae4d5c8369fe73f1d) preceded the [return measurements and outcome join](https://github.com/yubi-OS/yubiOS/commit/35e31fc5d60965109584b78c066de49b3d15803e). This authored challenge uses known actions. External validation remains open.

## Ordered relationships

[Decisions before scoring](new-decisions.json) · [Joined cases](new-audit.json) · [Earlier decisions](prior-decisions.json) · [Earlier cases](prior-audit.json)

Each column uses 96 statements except pairs, which counts the 48 frames where **both** role assignments survived. Text correctness comes from inverting the fixed rendering grammar. A returned hit can fix a wrong proposal by accident. Preserved requires both hits on the same row.

| Fresh panel | Text | Returned | Preserved | Pairs |
|---|---:|---:|---:|---:|
| Q43 D layer 2, active | 86 | 76 | 73 | 30 |
| Q41 combined, active | 92 | 76 | 76 | 30 |
| Q44, active | 94 | 78 | 78 | 31 |
| Q43 D layer 2, search | 86 | 82 | 81 | 38 |
| Q41 combined, search | 92 | 86 | 86 | 40 |
| Direct memory, search | 88 | 82 | 82 | 38 |
| Q44, search | 94 | 88 | **88** | 41 |

Against the two planned active baselines the changes were +15 and +12, with zero losses and paired 95% intervals of [+6, +25] and [+4, +22] statements. The planned criterion passed. Using identical wording search, the difference against Q41 was +2 [0, +6]. Changing only Q44 wording gained ten [+4, +16]. These percentile intervals resample twelve action blocks 9,999 times, keeping paraphrases and reversals together. Treat secondary comparisons as exploratory. There are few blocks and no multiplicity adjustment.

On the **earlier Q43 panel**, the unpatched predictions exactly reproduced Q43. Q44 retained 88 (89 returned, one lucky repair) against 74 for Q43 active and 81 for Q41 active. With search, Q41 retained 89 and memory 90. The more complex method has no consistent lead over these simpler readers.

**Cost.** The pooled route with search preserved 66 fresh cases without source requests. Ranking by Q41 gain and buying 48 of 96 source analyses preserved 83. Analyzing all 96 preserved 88. These are simulated request counts, independent of rendering cost. We materialized the entire bank to compare policies. A source analysis uses two marker substitutions of one observation. They provide no independent corroboration. The half-budget route uses a panel ranking. The main route runs on a single record.

**What the write contributed.** The common frame supplies native, Möbius, landmark, conserved occupancy, signed ratio and Walsh features. The two writes change one learned component of the paired activations while preserving their mean and the orthogonal complement. The Q41 head supplies the verb. Roster copying keeps names explicit. The sign at the second layer orders the two names. This path uses a constrained renderer. The separate free-text path below edits token generation directly.

| Intervention with search | Decoded | Preserved |
|---|---:|---:|
| Both writes | 94 | 88 |
| Early only | 84 | 79 |
| Late only | 94 | 88 |
| Constant carry with contracting rule | 92 | 86 |
| Equal-length random direction | 86 | 81 |
| Shift targets by one row | 51 | 48 |
| Reverse the desired sign | 2 | 2 |
| Erase the readout direction | 0 | 0 |

Erasure forces all 96 to abstain by construction. This verifies the readout path. It cannot show where the original model stores all role information. The source target alone decoded 92. Mean absolute distance to it fell from 0.538 to 0.087 at layer one and from 0.367 to 0.057 at layer two. Positive local growth occurred on every row of both panels. The constant control also changes the stronger-score exception. These results do not isolate a benefit of adaptive stability control. Late-only tied the full policy.

Removing the antisymmetric part of a single input slot at a time lowered fresh decoded hits from 94 to 90 for native or Walsh and to 92 for the lens. Landmark, occupancy and reciprocal removal left 94. Removing native or lens instead **improved** earlier-panel results from 88 to 92 or 90. The slots interact with the source route. No universal priority follows.

## Where meaning changed

The fresh full route retained all names and verbs in text. Both orientations of the gratitude construction reversed during decoding. Both return readers agreed with the wrong proposal. For six other statements, correct text came back reversed under the pooled reader. These were three distinct triples involving following, employing and inviting. For example, “Cleo was employed as a technician by Ilan” became “Ilan employs Cleo.” The pooled reader reassigned the job to Ilan. The nearest reader got that sentence right.

The sender used 86 active, two passive, two cleft and six combined statements. Nearest-anchor preservation was 90. An active sentence duplicates an anchor, so this second read has a structural advantage. Excluding the active-only option left pooled preservation at 86 but nearest preservation fell to 41. The combined wording still contains an active clause. Both probes use the same embedding model.

**Exploratory conflict retry.** After seeing the failures, we [fixed one additional rule](https://github.com/yubi-OS/yubiOS/commit/98450cbcb3d43c9f50811f468592e1d80d2a76ca). On any returned disagreement, try eight more equivalent phrasings and re-encode the first one the pooled reader agrees with. Preserve the original conflict if none works. Seven rows across both panels triggered four distinct requests for alternatives, hence 32 trial embeddings. [Two selected texts](retry-decisions.json) received [fresh checks](retry-audit.json). Passive followed by active restored the employment and invitation triples, affecting four rows. Following remained unresolved in both rows. The earlier panel's one disagreement remained unresolved. Fresh pooled preservation therefore rose to **92/96** with retry, without changing the underlying 94 proposals that were correct. The nearest reader still reversed the employment retry. Keep this opt-in result separate from the primary score. Agreement measures transmission, never factual verification.

## Free generation

[Generated variants](generated.json) · [Routes](open-decisions.json) · [Per-term outcomes](open-audit.json)

The original native centroid got 205 of the 254 reused Schema.org definitions correct. The family subspaces come only from the 404 references. At each four-token step the patched D decoder moves masked states toward an occupancy-weighted family mean along five fitted contrasts. The sender ranks E, D and patched D against the input vector. It chose 123 E, 66 D and 65 patched outputs. A separate Cloudflare pass repeated 253 distinct selected texts. Minimum repeat cosine was 0.999987.

| Route | Retained /205 | Correct /254 | Mean cosine | Token F1 |
|---|---:|---:|---:|---:|
| D | 165 | 175 | .654 | .303 |
| E | 169 | 182 | .672 | .313 |
| Patched D | 176 | 192 | .636 | .262 |
| Constant write | 177 | 194 | .640 | .269 |
| Cosine-only ranking | 173 | 188 | .695 | .317 |
| Cosine and occupancy ranking | 181 | 195 | .691 | .312 |
| Q44 selected, fresh return | 177 | 190 | .690 | .311 |

Q44 retained 17 initially correct cases that E lost and lost nine that E retained. The paired 95% interval for the difference was [−2, +18], resampling definitions. It lost 28 original hits and repaired 13 misses. Across the same three candidates, a reader given the answer could have retained 196 and returned 221 correct. That is a candidate ceiling. The selector never consulted it. The observed advantage for dropping signed and Walsh terms from ranking warrants a fresh comparison. Those features remained in the decoder.

Signed agreement rose from .718 for E to .742, Walsh agreement from .561 to .594, powered family hits from 123 to 133 and pattern matches from 62 to 77. Occupancy total variation fell from .208 to .169. No selected output exactly matched its target after token normalization. Seven matched other reference texts. These diagnostics cannot certify definitions.

**Other stages.** The eight-bit focused address survived in 40/254 returns against a mean 1.64 after 999 row permutations. The first median reflection changed the leading pair's log odds in the same direction in 191/254 cases. Mean sphere, 48-PC and fitted-curve return cosines were .824, .604 and .977. The first two PCs explained only 12.0% of variance. The curve failed the 40% gate and never chose an output.

## Decision

Keep the source available for human review. Show disagreements and preserve both readings. A direct source or memory estimate with the same wording budget is a serious alternative to decoder surgery. For free text, keep the original classification beside generated descriptions. The next independent test should freeze the simpler selector and retry rule before introducing unseen actions, names, syntax and an independently trained receiver. No production endpoint, classifier default or checkpoint changed.

The six primary banks contain 2,081 hosted BGE-M3 CLS rows counting repeats. The optional retry adds 34. [Checksums](SHA256SUMS) cover the replay data. The role examples are synthetic. Schema.org 30.1 definitions and adaptations use [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
