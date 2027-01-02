# OMN-268 · Which purchased answers reach the receiver?

[Registered design](https://github.com/yubi-OS/yubiOS/commit/1e46108a634a7cc8319f99d8c62f1c7b42e874e6) · [Predictions before scoring](https://github.com/yubi-OS/yubiOS/commit/74471dd56feb080b0f650abf263a786c874fd1f1) · [Scores](scores.json) · [Decisions](choices.json.gz) · [Model](model.json) · [Replay](../README.md)

**Asking the question with the largest expected reduction in uncertainty made ten and five more answers reachable. Only five and one more correct answers survived the activity-sentence channel.** The paired intervals include zero on both panels. Neither a different buyer nor averaging subsets demonstrated a reliable improvement.

## One bank, two evaluation panels

The [lock](lock.json) identifies each zero-based occupation row, source file and digest. The fixed Q29 model used 366 titles from 241 five-digit SOC families in O*NET 27.0. The 243 changed titles split into 117 original and 126 reverse titles from 86 and 104 other families respectively. Another 263 relatives of evaluation titles were excluded. The three active partitions share no family, code, normalized title or identical vector. All 22 groups have references, but legal occupations have just one. This new split is more stringent than swapping the historical halves. It uses the same previously studied ontology and encoder.

Each title gets exactly four scalar reads in each policy. The gain buyer maximizes the expected probability of the next correct choice. Information maximizes expected entropy reduction. The control uses a deterministic permutation based only on the title vector. All use the same prior and answer law. The actual truth joins the frozen predictions only in the outcome audit.

## Compare buyers at equal cost

The activity channel sends the selected group's [activity sentence](../../allocation/anchors.json) through its [archived embedding](../../allocation/view3.json). The receiver sees only that vector and the [heading bank](../../allocation/view1.json). A separate sensitivity check sends a [noun phrase](../../allocation/view2.json). These are 22-symbol channels. An occupational group is the entire transmitted fact. There is no measurement of free-form prose reconstruction here.

| Panel and buyer, 30.3 | Scalar reads | Reachable | Selected | Faithful, any truth | Faithful and correct | Accidental corrections | Correct at receiver | Net faithful correct per 100 reads |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original title alone | 0 | 53 | 53 | 90 | 43 | 1 | 44 | — |
| Original gain | 468 | 65 | 64 | 93 | 52 | 1 | 53 | +1.92 |
| Original information | 468 | 75 | 68 | 100 | 57 | 0 | 57 | +2.99 |
| Original control | 468 | 63 | 61 | 94 | 50 | 1 | 51 | +1.50 |
| Reverse title alone | 0 | 65 | 65 | 98 | 52 | 2 | 54 | — |
| Reverse gain | 504 | 79 | 72 | 99 | 57 | 1 | 58 | +0.99 |
| Reverse information | 504 | 84 | 75 | 98 | 58 | 1 | 59 | +1.19 |
| Reverse control | 504 | 72 | 68 | 94 | 54 | 2 | 56 | +0.40 |

Net benefit compares each buyer with title alone on the same channel. At .005 correct classifications per scalar, the gain buyer added 6.66 and 2.48 utility units. Information added 11.66 and 3.48. The control added 4.66 and lost 0.52.

Switching from gain to information repaired seven faithful correct deliveries and lost two on the original panel. It repaired four and lost three in reverse. The paired effects were +4.27 percentage points (95% interval −0.75 to +9.32) and +0.79 (−3.23 to +4.96). Resampling used 9,999 draws of whole five-digit families per panel with seed 268. The intervals condition on this fitted bank and caption map. They do not measure encoder or paraphrase uncertainty.

The activity receiver changed architecture and engineering to maintenance, community service to office support, and healthcare practitioners to healthcare support. For information purchases, even a perfect legal selector could deliver only 63/75 and 67/84 reachable truths faithfully through that map. Switching to noun phrases preserved 54 and 63 correct information choices versus 51 and 61 for gain. The [separate wording experiment](../messages/README.md) tests more messages.

## Read the same evidence differently

Every gain purchase remains charged. The first and stopping readers ignore later observations. Stopping takes the prefix just before the best available one-step gain falls to .005 or below. Plurality uses five prefix winners including the title, with earliest leader on ties. The mean reader averages all 16 subset posteriors and takes the highest supported class. The true group was ever a prefix winner on 65 and 78 titles, compared with 65 and 79 among all subsets.

| Gain purchases, 30.3 | Original selected / kept | Reverse selected / kept |
|---|---:|---:|
| All four Importance readings | 64 / 52 | 72 / 57 |
| First only | 64 / 53 | 71 / 56 |
| Stop at the price threshold | 63 / 52 | 73 / 58 |
| Prefix plurality | 63 / 52 | 74 / 59 |
| Mean of subset posteriors | 63 / 52 | 73 / 58 |
| Two paired attempts, ignore Level | 63 / 52 | 74 / 59 |
| Same pairs, Level threshold | 64 / 53 | 73 / 58 |
| Same pairs, continuous Level | 63 / 52 | 76 / 61 |

Kept means selected correctly and preserved. Subset averaging repaired none and harmed none on original delivery. In reverse it repaired two and harmed one. The paired intervals in percentage points were [0, 0] and [−1.67, +3.65]. Changing which evidence to retain had little effect in this four-reading setting. The earlier Q35 gains under a shared 705-check queue do not imply universal benefits.

The last three rows spend two scalar readings per field, using only the first two fields. Four original and seven reverse Level attempts were missing and remained charged. The native winner must still be backed by one of the four Importance subsets. The simple Level models are controls for what one can buy with four slots. See [the historical audit](../paid/README.md) for the actual Q37 and Q38 fits. On the same occupations using 27.0 values instead of 30.3, information versus gain kept 57 versus 54 and 60 versus 56. These repeated titles provide sensitivity evidence only.

## Artifact layout

- The [Node reader](../../../../../tools/rbf-field/occupation_revisit.mjs) fits the original [Q29 law](../../../../../tools/rbf-field/adaptive.mjs) and returns predictions. The [NumPy checker](../../../../../tools/rbf-field/occupation_check.py) independently refits from the reference rows, checks all 1,458 schedules, 23,328 subset votes, 11,664 readouts and both caption maps. The [outcome join](../../../../../tools/rbf-field/occupation_score.py) recomputes counts and intervals.
- [Title gaps](title-gaps.f64.gz) decompress to a 243 by 366 little-endian float64 matrix with original then reverse rows and training columns in lock order. Each value subtracts its row's largest cosine. The two caption matrices use the same convention in model.receiver. The model also stores all matched rates, conditional probabilities and Level parameters. The bank and Q29 code in the lock determine the kernel scale and normalizers.
- [Choices](choices.json.gz) decompress to JSON. Each row gives its ID, prior, old and new schedules. Purchased fields are signed one-based integers, positive at Importance of at least 3. Offer lists have null for spent fields and ten decimal places of precision. Level values are hundredths or null. Integer subset masks use the first purchase as the low bit. Winners are zero-based indices into model.classes. Two-field controls use masks 0–3. Full readers use 0–15. Apply model.receiver[channel].winner to each selection. The score file distinguishes the sender menu from correct transmissions and all correct returns.

[O*NET 27.0 and 30.3 attribution and transformations](../../quaternary/SOURCES.md) · [Title and activity source](../../repair/LICENSE.md) · [Skill source](../../transitions/LICENSE.md)
