# SSM recovery audit and failed-trial review

[Question-by-question evidence](../QUESTION-AUDIT.md) · [Data flow](../DATAFLOW.md#recovery-audit) · [Mathematics](../MATH.md#recovery-audit) · [Reader weights](../weights/README.md) · [Public replay](../REPLAY-INPUTS.md)

Two follow-ups isolated where the answer disappeared. **Q18 rarely offered a correct alternative. The Q66d sender fixed verbs its receiver could not name.** Changing the available choices improved both retrospective comparisons. Neither cleared the [criteria fixed before scoring](https://github.com/yubi-OS/yubiOS/commit/6a25e73dffa3d903aeae548e94bcc6e63949e2de). Q65e stays the default.

## What can be recovered?

The audit compared the PR tree with 103 early exports, 60 later archive files and one later attribution record accessible at review time. The scope runs from the early lens studies through the Q66d partition experiment. A new call to the embedding service would create a different observation. The comparisons use the stored values. The arrays can be inspected offline without loading the SSM reader.

| Evidence | Contents | How to interpret it |
|---|---|---|
| [Before Q47](early/README.md) | 50 ZIPs, two compressed checkpoints, 49 JSON files and two CSVs | 103 byte-identical exports. The guide maps descriptive directories to the question index. Five new archive sets include seven ordered decoder checkpoints. |
| [Q11–13](decoder/README.md) | 2,286 matched cosine differences for 254 terms | Three seeds, two alternative charts and four width contrasts. All 1,270 Q13 source cosines were also checked against their vectors. |
| [Q18 choice limits](q18/README.md) | 643,896 differences and six fitted coefficients | New reference-fold experiment on historical panels. Differences use the row maximum. |
| [Q45–46 and passive](survival/README.md) | 384,160 cosine differences, 384,160 other contrasts and logits, 771 pilot parameters | Reconstructed from the three original archives. |
| [Q47–52](mid/README.md) | 3,044,442 score contrasts and gaps, 1,024 diagonal coefficients and 168,192 component values | Several kinds of scores. Twenty archived model members already matched the PR. |
| [Q53–63](feedback/README.md) | 612,797 cosine positions, 344,945 Q56 scores and 4,557 original directional gaps | 45,078 cosine positions survived directly. The remainder were recalculated. |
| [Q64–66](offers/README.md) | 1,250,590 ordered offsets in 27 datasets | Recover any within-menu difference. Missing options remain missing. |
| [Coefficients](weights/README.md) and [Q60 folds](folds/README.md) | 1,261 arrays with 3,266,321 values, including normalization and 132 Q60 matrices | Original Q53 files restored by hash. Historical fits and diagnostic refits are identified separately. The array count includes overlapping controls. |
| [Associated records](additional/README.md) | Q52, Q53, Nexus, constraint transfer and Q65c | Original kits or control records, with checksums. |
| [Q66c–d return](return/README.md) | Signed differences, exact hits, fallbacks and errors | Separate follow-up using the historical key bank. |

For existing releases see [Q66b](../q66b/README.md), [Q66c](../q66c/trial/README.md#cosine-differences), [Q66d](../q66d/REPLAY.md) and [the held-out partition](../q66d/partition/README.md). Counts above overlap and mix score types. They should not be summed as independent observations. Model parameters are learned. Differences can usually be measured directly from the stored input and candidate vectors.

Seven first-acquisition Q60 batches could not be recovered. The [replacement comparison](weights/README.md#q60-acquisition-differences) preserves both sets of reported totals. The refitted Q56 lost a fact on each panel and the 1,024-example Q60 prefix gained one on the main panel. The Q56 and full Q60 counts were unchanged. Several older numerical replays still require the named original kits. This release publishes the recovered contrasts and model supplements, without duplicating every later vector archive. The offline checks cannot recover an unrecorded run or prove that an inaccessible archive never existed.

## What is worth debugging?

The review's failure list groups many different outcomes. The [decision checker](../../../../.github/lean/check_rbf_later.py) protects recorded decisions on selected studies. A negative hypothesis and a broken implementation require different evidence. The [study index](../QUESTION-AUDIT.md) links the individual outcomes. Only the two comparisons marked **rerun** below are new intervention tests.

| Review group | Diagnostic and next discriminating test |
|---|---|
| Q7 | The scaling window is too narrow. Require additional independent scales and stable estimates before fitting a dimension. |
| Q11–13 | Only 29/254 terms improved across all three Q11 seeds. In Q13, using every coordinate instead of 48 PCs produced 105 gains, three ties and 146 losses. Score complete propositions and family retention at fixed seed and width. A higher mean cosine is insufficient. |
| Q17–19 | **Q18 rerun.** The two choices capped correct properties at 127/220 versus native 126. Local options lifted the ceiling to 170. The shared selector reached 134 and the simple nine-neighbor vote 140. Test the vote on fresh families and retain the shuffled-evidence control from Q19. |
| Q22–28 | Separate the chance of offering a repair from the probability of accepting a harmful switch. Retain multi-coordinate offers and measure net benefit per paid coordinate on disjoint occupations. |
| Q29–33 | Compare stopping, purchasing and retaining with the same observations and costs. Q33's reverse interval touches zero. It fails the strict positive lower bound. |
| Q34–38 | Hold purchases fixed and score the attainable answer, chosen answer and earlier votes lost. Compare rating encodings on matched changed profiles before paying for extra fields. |
| Q48–52 | Check mention order, semantic sign and pair coverage separately. Q52's fixed-proposal receiver gained 10 and 18 directions. That result alone says nothing about changing the acquisition policy. |
| Q53–54 | Score retrieval, judgment and readback separately. Restoring all six Q53 model hashes fixes a replay gap. It cannot turn correct retrieval into entailment or an arbitrary vector into lossless text. |
| Q60 | Compare the original and resumed acquisition before attributing drift to a fit. Test clause-local predicate binding against matched background edits on an independent panel. |
| Q63–65d | Q65e already passed the joint controlled comparison. Preserve the earlier failures. Recheck assertion scope, role and predicate retention at equal menu cost on unfamiliar prose. |
| Q66–66c | **Return rerun.** On the 224 Q66c reports with Q66d verb edits, wider exact verification carried all 18 sender repairs and returned 112 correct facts versus 84. One loss and 101 faithfully repeated errors remain. Test independent forward encodings and an abstention rule before considering use. Unsupported names still need separate generation and source checks. |

## Verify from the checkout

Prepare the [research dependencies](../../../../.github/lean/requirements-research.txt) and [pinned assets](../SPLIT-ASSETS.md). Run from the repository root.

```bash
bash .github/lean/rbf-recovery.sh
python -B tools/rbf-field/restore_early.py
```

The first command verifies the published records, runs the focused tests, refits the Q18 follow-up and recounts the receiver. The second reconstructs every early export in memory and compares its SHA-256. Each section above distinguishes checks of the published files from numerical regeneration using upstream data. Keep predictions, labels, exact reproduction and independent validation separate.
