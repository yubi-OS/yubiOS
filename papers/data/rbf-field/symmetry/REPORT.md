# Can a reader preserve the actor while changing voice?

**The reliable distinction is between naming the participants and binding their roles.** On the larger test, averaging over grammatical voice found both participants in 96/96 and the verb in 93/96. It reversed 23 of those 93 complete events. The best closed-bank result does not establish free reconstruction. Keep source-bound statements and unverified proposals separate.

[Design](PLAN.md) · [Larger bank design](TRANSFER.md) · [Derivation](../MATH.md#group-actions-and-semantic-transport) · [Data flow](../DATAFLOW.md#group-actions-across-the-dataflow) · [Replay and CLI](../../../../tools/rbf-field/GROUPS.md)

## What each reader can see

Fit uses 24 base events with three contexts and four role/voice variants (288 1,024-coordinate BGE-M3 CLS vectors). Learn operators on all training quartets. Use 96 neutral keys and 192 contextual queries for fitting the two candidate readers. All queries use one observation at a time. Each test has 12 new events × two new wrappers × two directions × two voices. Names, predicates and wrappers change together. Past-tense active and passive constructions remain in the same restricted grammar. This is vocabulary and context transfer within that grammar. No claim of novelty to pretrained models.

The first panel gives each bank reader 12 unordered event hypotheses, including the truth, with two possible verbs per name pair. A hypothesis has both directions in both voices. This is substantial side information. The [frozen predictions](https://github.com/yubi-OS/yubiOS/commit/557faa88184b90d66bc086ec5040b9d8487d0291) precede [scoring](https://github.com/yubi-OS/yubiOS/commit/9c44479e9dc7166e5f6717b8a525591cd094324d). After seeing these results we [locked the replication](https://github.com/yubi-OS/yubiOS/commit/5613603e88a8840c402ae25a4c34aa86ca8822e1) with another disjoint vocabulary and 15 possible pairs × six verbs × two directions × two voices. It supplies the vocabulary and sentence pattern without a pair shortlist. Both panels contain the right answer in the main run. Changes in vocabulary, context and bank size confound cross-panel differences.

## Recognition with candidate text supplied

Exact requires the actor, verb and patient in order. Each paired test requires both directions right for a fixed wrapper, event and voice. The last column rereads the CLS vector of the proposed sentence with that method on the same bank. All 96 rows are included. A correct reread can follow an incorrect proposal.

| Panel and reader | Both people /96 | Verb /96 | Exact /96 | Both orders /48 | Exact by wrapper /48 | After return /96 |
|---|---:|---:|---:|---:|---:|---:|
| Shortlist · nearest | 96 | 96 | 92 | 44 | 48, 44 | 86 |
| Shortlist · voice average | 96 | 96 | 94 | 46 | 47, 47 | 92 |
| Shortlist · unrestricted | 95 | 85 | 49 | 5 | 26, 23 | — |
| Shortlist · group relative | 96 | 84 | 71 | 29 | 35, 36 | 64 |
| Full combinations · nearest | 96 | 92 | 70 | 27 | 41, 29 | 70 |
| Full combinations · voice average | 96 | 93 | 70 | 25 | 39, 31 | 66 |
| Full combinations · unrestricted | 89 | 84 | 41 | 3 | 21, 20 | 38 |
| Full combinations · group relative | 95 | 79 | 60 | 22 | 36, 24 | 58 |

The fitted relative kernel has 25 scalar parameters versus 97 in its unrestricted comparator, excluding shared representation and voice fitting. On the first panel it fixes 30 errors and introduces eight against unrestricted attention. Its 22/96 net improvement has a descriptive event-cluster bootstrap interval of +9.4 to +36.5 percentage points. Against the voice average it wins once and loses 24 times (−41.7 to −9.4 points). On the larger bank the voice average and nearest exchange six wins each. The event interval for that difference spans −6.25 to +6.25 points. Each bootstrap resamples 12 events with all eight variants together, 20,000 draws. Shared names and verbs still induce dependence. A six-pair sensitivity check is included for panel one. No significance or population generality is claimed.

The shortlist relative reader makes 12 predicate errors and 13 reversals. After return eight correct readings are lost and one error is repaired. Voice averaging loses two, nearest loses six. The additional first-panel baseline returns and missing-answer checks are exploratory. Removing the complete target event before normalization leaves every tested method offering a wrong candidate on all 96 rows in each panel. Four missing-event relative offers on the shortlist exceed or equal 0.9 mass. A confidence threshold is not a factual gate.

[First ledger](ledger.json) · [Logits](logits.json) · [Proposals](proposals.json) · [Scores and intervals](results.json) · [Second panel](transfer.json) · [Fits and input digests](fit.json)

## What the transformations actually preserve

| Intervention | Relative Frobenius error of reflection | Ridge error | Correct transformed row ranked first in quartet by reflection /96 |
|---|---:|---:|---:|
| Voice | 3.24 | 2.13 | 20 |
| Role | 3.49 | 2.01 | 9 |
| Both | 3.50 | 2.26 | 24 |

Identity error is 1 by construction. Neither operator improves Euclidean error on any row. Ranking has access to four measured alternatives including the original. Exact commutation has not learned a universal verb-independent swap.

On the first panel 51.8% of the native role-odd energy is interaction with voice. The mean active/passive direction cosine is −0.067 natively, −0.067 through the lens, +0.211 for signed readings and +0.339 in the learned role subspace. Shared and role projections still contain unwanted variation. Voice-averaged attention reaches +0.999 across the 24 measured quartets. That number describes the scores over a supplied bank. It does not validate the direction of any individual answer.

Ablations hold the trained weights fixed. Removing the pure role character leaves 54 right, scrambling key addresses 48, removing phase 72, removing the rotary head 70, dropping damping 69, dropping separated projections 75, removing the interaction 76 and removing the voice bias 78. Dropping both role-odd characters produces 96 abstentions. The results favor preserving direction and testing simple pooling. They provide little support for a specific phase or stability gain. Each ablation changes one fitted computation without retraining.

The [stage trace](trace.json) also records a reference-only eight-bit companion chart. Prefix growth stops at five (21 cells, fixed-margin chain mean 31.02). Two PCs capture 26.36% on native vectors and 40.79% on standardized bits. The latter passes the curve gate. All 96 best single-bit steps reduce chord distance to the declared north pole. Only three of 24 quartets have nonzero contrasts in both voices on that chart. Improved packing cannot certify role preservation. Positive maximum growth occurs in 90 and 78 rows at precisions 32 and 64. The projected two-step mean largest singular value is 0.261 with rotation and 0.262 without. Neither is a decoder Jacobian.

## Generation from only the vector

The dense readers receive no bank, names, evidence, second query or role marker. Q39E uses its archived weights. The ordered bridge uses the existing 34245 adapter with frozen FLAN-T5-small and four beams. The two additional runs intervene in every decoder cross-attention layer, with no parameter updates. The restricted checker accepts affirmative active/passive triples. We also count literal name and verb coverage. Rereading uses the relative shortlist after emission and gives a different task.

| Output | Top texts changed versus bridge | Both names /96 | Verbs /96 | Supported events /96 | Correct bank read after re-embedding /96 |
|---|---:|---:|---:|---:|---:|
| Q39E | — | 0 | 0 | 0 | 1 |
| Ordered bridge | — | 0 | 4 | 0 | 8 |
| Rotary | 96 | 0 | 1 | 0 | 1 |
| Additive | 71 | 0 | 4 | 0 | 7 |

No initial bridge beam contained both names. Reversing the eight latent rows together while keeping the end marker fixed changed zero initial argmax tokens (maximum logit difference 0.0000229). This is a permutation check on attention memory, independent of whether the learned slot contents differ. Explicit positions changed wording without recovering the missing names. These frozen interventions test sensitivity. They do not evaluate a newly pretrained positional model.

[Generation and beams](generation.json) · [Permutation](slot-control.json) · [Cross-attention outputs](cross-attention.json) · [Cross-attention return](cross-return.json)

**Decision.** Keep the optional constrained reader for comparison. Nearest remains essential, especially after re-embedding. Continue to abstain on unsupported facts. No additional generative training, compression target, endpoint change or numbered question follows from these results.
