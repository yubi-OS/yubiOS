# OMN-268 · Which occupation votes could the reader use?

[Replay plan](https://github.com/yubi-OS/yubiOS/commit/40d13fdbd449e59ef06a63730baa6ebbfab1b622) · [Totals](results.json) · [Choices and witnesses](decisions.json.gz) · [Input and model hashes](receipt.json) · [Recount](../../../../../tools/rbf-field/paid_revisit.mjs)

**At 705 checks, switching from greedy purchases to Q35 purchases added one correct title on the original panel and seven in reverse when every answer counted. Selecting which answers to retain on those same Q35 purchases added another 15 on each panel.** This ordered comparison is descriptive. Changing the order of interventions can change the attribution. Q33 and Q35 also used 66 group descriptions.

The original evaluation covers 430 titles in 211 five-digit occupation families. The reverse covers 442 in 220 families. No family appears on both sides of a split. Swapping roles reuses one ontology. The 117 and 126 changed profiles are subsets of these same titles. None of these counts are independent confirmations. No historical acceptance decision changes.

## Score the same answers first

A correct **paid subset** exists if the reference-based paired vote can select the target using some subset of a title's purchased fields, including none. A correct **prefix** exists if that vote reached the target at some point using every answer up to that point. Both checks use truth only for evaluation. A reader choosing the final prefix can miss earlier successes. A retained subset can win even when the correct class never led on any prefix.

[Q29](../../adaptive/REPORT.md) charged each acquisition at its actual cost. For each recorded path, replaying only its first answer, taking the most frequent prefix winner, and taking the last winner all incur the same total charge here. The first two rules change only the readout. Tied pluralities go to the earliest leader. Include the title-only vote in the sequence. A title that received no checks always keeps that vote.

| Panel and schedule | Checks | Paid subset | Prefix | First | Plurality | Last | Plurality repairs / harms vs last |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original greedy | 603 | 327 | 326 | 300 | 306 | 307 | 5 / 6 |
| Original two-step | 1,444 | 347 | 339 | 296 | 305 | 308 | 2 / 5 |
| Original long | 2,229 | 360 | 342 | 296 | 309 | 300 | 13 / 4 |
| Reverse greedy | 660 | 285 | 282 | 254 | 263 | 265 | 1 / 3 |
| Reverse two-step | 1,628 | 305 | 295 | 254 | 269 | 266 | 8 / 5 |
| Reverse long | 2,684 | 330 | 314 | 253 | 268 | 265 | 14 / 11 |

The original long reader lost 42 correct prefix decisions. These include 25 initial correct titles and 17 temporary repairs. Plurality improved both long runs, but applied to Q35's orders it fell to 295 and 255 versus the final all-answer vote of 310 and 272. A useful stopping rule depends on which questions the reader buys.

## Then change the buyer

Each row charges 705 Boolean answers per panel. Values give the original count followed by the reverse count. The all-answer column always uses the same paired vote. The final column uses each row's named reader. Net per 100 divides the change in correct titles from the title-only baseline by checks and multiplies by 100. The title baseline is 279 / 247.

| Purchases and final reader | Paid subset | Paired prefix | All answers | Final reader | Net per 100 |
|---|---:|---:|---:|---:|---:|
| Greedy, all answers | 329 / 286 | 328 / 283 | 309 / 265 | 309 / 265 | 4.26 / 2.55 |
| Q30 spherical | 330 / 283 | 326 / 281 | 307 / 263 | 308 / 263 | 4.11 / 2.27 |
| Q32 retained | 332 / 293 | 328 / 285 | 305 / 261 | 306 / 261 | 3.83 / 1.99 |
| Q33 without descriptions | 330 / 298 | 326 / 287 | 306 / 267 | 303 / 272 | 3.40 / 3.55 |
| Q33 with descriptions | 342 / 305 | 326 / 282 | 311 / 268 | 323 / 282 | 6.24 / 4.96 |
| Q35 with Q33 readout | 348 / 310 | 331 / 287 | 310 / 272 | 325 / 287 | 6.52 / 5.67 |

- [Q30](../../fusion/REPORT.md) uses an evolving spherical forecast. Its own prefix winners included the target on 327 / 281 titles. The [Q31](../../switch/REPORT.md) full gate retained 308 / 263, winning and losing two in reverse. The lens changed neither score. The additional priced comparison reproduced 307 to 308 at 2,155 checks and 271 to 267 at 2,419 checks. The paired subset calculation above describes a different readout on the same fields.
- [Q32](../../retention/REPORT.md) retained 305 / 263 on greedy purchases. On Q32 purchases its 306 / 261 became 308 / 270 under [Q33](../../allocation/REPORT.md) reranking. Q33's own allocation changed the inputs again. Its original comparison against greedy still missed the required reverse lower bound.
- [Q34](../../contrast/REPORT.md) found the target in its top three on 398 / 394 titles. Only 338 / 302 had a winning witness in that menu. Its raw blend selected 318 / 300 correctly. Verification repaired 8 / 2, harmed 4 / 18 and ended at 322 / 284. **All 4 and 18 lost raw successes lacked any winning subset on the paid evidence.** A more exhaustive search over those answers could not retain those successes under the same vote.
- [Q35](../../attainment/REPORT.md) versus greedy opened 25 / 38 paid opportunities and closed 6 / 14. On the all-answer vote that bought 13 / 25 repairs and 12 / 18 harms. Retaining subsets then added 17 / 21 repairs and 2 / 6 harms. The end-to-end change in recognition was 30 / 44 repairs and 14 / 22 harms. Intermediate gains and losses can cancel on one title. Only the net changes telescope.
- Q35's own sequence of selected leaders reached 343 / 308 targets. [Q36](../../memory/REPORT.md) finished at 322 / 287, blocking three successes and rescuing none. The additional [Q36b](../../reliability/REPORT.md) sequential evidence control scored 321 / 285. A high ceiling among earlier votes provides no rule for picking the correct one.

## Changed ratings

[Q37](../../quaternary/REPORT.md) and [Q38](../../alphabet/REPORT.md) share the same paid paths and the native Importance vote. Charge each missing Level attempt. The 705-slot regime buys 352 pairs and one Importance. The 1,410-slot regime buys 705 pairs. Both keep titles that received no questions.

| Panel | Scalar slots | Titles asked | Missing Level | Paid subset | Prefix | Q37 binary | Q37 coupled | Q38 fixed | Q38 adaptive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original / 117 | 705 | 68 | 18 | 100 | 95 | 92 | 92 | 92 | 93 |
| Original / 117 | 1,410 | 79 | 46 | 101 | 95 | 92 | 92 | 91 | 92 |
| Reverse / 126 | 705 | 62 | 18 | 88 | 81 | 82 | 82 | 79 | 80 |
| Reverse / 126 | 1,410 | 77 | 45 | 93 | 87 | 82 | 84 | 81 | 82 |

Adaptive ranking repaired one fixed error without harming any correct answer in each comparison. The original primary intervals still touch zero. In reverse the adaptive raw choices scored 85 and 86, but 5 and 4 correct choices respectively lacked a legal witness. Paying for more fields raised the ceiling on both panels and lowered the original adaptive score by one.

## Return boundary and replay

The historical records stop at class selection. Neither fidelity to the selection nor correct delivery through decoded and re-embedded text was observed. Both fields are null. Reproducing the class from a signed subset is a verification of the vote.

The [O*NET title and activity notice](../../repair/LICENSE.md), [skills notice](../../transitions/LICENSE.md) and [rating sources](../../quaternary/SOURCES.md) apply. This adaptation groups purchase traces and computes vote comparisons and scalar differences. Historical fits and labels stay in their original files. The receipt pins these by digest. No new classifier was fitted.

From the repository root with Node.js and Python, restore the pinned title vectors once if absent. The second command works offline and checks the two directions, price ledgers, subset witnesses, unreachable targets, original outcomes, cosine identities and saved outputs. It compares decompressed bytes so gzip headers may differ.

```bash
python tools/rbf-field/replay_assets.py --only repair/vectors.f32
node tools/rbf-field/paid_revisit.mjs --check
```

Use `--output /tmp/paid-revisit` instead of `--check` for a new directory. The script verifies every positive witness and cross-checks subset existence exhaustively for histories through seven answers. Longer histories use [branch and bound](../../../../../tools/rbf-field/paid-audit.mjs). Regression fixtures include a correct nonprefix subset, an unpaid vote, repeated fields, a wrong signed answer and tied plurality.

- Decisions use zero-based class indices into `classes`. The global title rows follow `ids`, while the rating panels index those rows through `eligible`. In each schedule, `proofs` contains signed one-based field IDs in acquisition order, paired prefix votes and the target witness. An empty witness means the title already wins. Null means no valid subset. `choices` gives every final readout. `spherePrefix` and `q35Prefix` use the distinct histories named `spherical` and `leaders`. The `ceiling` field identifies the comparison set, including all prefixes for the fixed stopping controls. Every `paired` contrast uses its named comparator.
- [Title differences](cosine.f64.gz) contain 380,120 little-endian float64 cosine values relative to each query's best reference. After decompression, read a 430 × 442 matrix followed by a 442 × 430 matrix in row-major order. Rows follow `ids` and columns follow `reference`. Reversing roles also changes the centering.
- [Description differences](views.f64.gz) contain 57,552 little-endian float64 values. Read shapes 3 × 22 × 430 and 3 × 22 × 442 in that order. Each value subtracts the mean reference cosine for the same description from the title cosine. Q33 multiplies this by 20 before applying its weights. The axes follow description view, class and query. Neither array contains labels or outcome scores.
