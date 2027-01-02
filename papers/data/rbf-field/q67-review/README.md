# Q67 · Human agreement and default reader decision

[Data flow](../DATAFLOW.md#q67-review) · [Mathematics](../MATH.md#q67-review) · [Human factuality](UDS.md) · [QA protocol](QA-PLAN.md) · [Preservation](PRESERVATION.md) · [Decision recount](decision.json)

**Retain wide Q65e.** The Q67 guard cleared all 16 preservation floors against Q56. It reduced exact coverage on the controlled source comparison and failed to improve the equal-cost vector result. Those failures stop this candidate before confirmatory human evaluation. No production weights, vocabulary or defaults changed.

## OMN-259 · What do human annotations establish?

Two published tasks supply different kinds of repeated judgments. Both were frozen before measuring reader output or agreement. The [UDS protocol](https://github.com/yubi-OS/yubiOS/commit/9d727a0edd60d1f96c0a26efa5e9f940a2ddc85b) measures whether a specified predicate happened and whether a semantic property applies. The [QA protocol](https://github.com/yubi-OS/yubiOS/commit/c5b9328e284577e058c7b4efe5c2785cbda9c298) measures validity and span agreement. Keep the predicates, questions and full events in separate denominators.

**Factuality.** Two individual judgments were available for 4,788 of 5,194 anchors. On 3,986 the judgments agreed. The remaining 802 disputes have no adjudicator decision in that release. Another 406 anchors have a single rating. The development and test kappa values are 0.636 and 0.645. Q65e produced zero complete source frames on 4,079 inputs. [Full tables and fixed-rater sensitivity](UDS.md) · [Machine-readable results](uds.json).

**Questions about arguments.** Use the test split of [FitzGerald et al.](https://aclanthology.org/P18-1191/) on two domains, excluding question writers from the validator columns. The [consolidated test split](https://aclanthology.org/2020.acl-main.626/) was created from two independent generators and a third worker who reconciled their output. It is a separate annotation exercise. It does not decide which original validator was right on a disputed question.

| Domain | Articles | Sentences | Paired questions / all | Validity agreement | Kappa | Positive anchor F1 | Exact span F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Wikipedia | 79 | 1,344 | 6,951 / 6,998 | 6,350 / 6,951 | .310 | .981 | .601 |
| Wikinews | 79 | 1,323 | 7,769 / 7,837 | 6,988 / 7,769 | .283 | .978 | .628 |

The 14,720 paired questions include 1,382 validity disagreements. A further 115 questions lack exactly two distinct non-author validators. The two columns change workers. Kappa describes those ordered columns, with pooled marginals in [qa.json](qa.json). The positive anchor metric counts predicates with at least one accepted question in each column, given the predicate. For the 6,184 and 6,789 questions both validators accepted, only 3,685 and 4,189 had identical sets of answer intervals. The span metric gives partial credit for intersections of those sets using exact start and end positions.

All 999 consolidated sentences already occur verbatim under the same sentence IDs in the original test set. Count them as a second annotation of existing inputs. Four sentence texts repeat within Wikinews. No normalized input matched the Q65e source fit or crossed domains. No claim follows about pretraining, author independence or event overlap. No input exceeded the limit and no feedback request remained pending.

| Domain, seven lemmas | Trigger traces / anchors | Probe matches / shared original spans | Probe matches / consolidated spans | Common spans across labels at shared anchors |
|---|---:|---:|---:|---:|
| Wikipedia | 38 / 63 | 27 / 83 | 14 / 80 | 19 of 23 original and 80 consolidated |
| Wikinews | 38 / 61 | 34 / 82 | 19 / 82 | 24 of 31 original and 82 consolidated |

The frozen Q65e source path proposed no event on the 2,663 distinct inputs. The separate [Q67e span probe](../q67e/PARTIAL.md) received only the text. On the consolidated subset, its 54 proposed intervals matched 33 of 162 answer intervals. Each match requires the same sentence, verb position, lemma and answer interval. No match by itself identifies the right argument role or proves assertion. The seven lemmas include receipt and all senses. No unmatched interval is treated as proof that a transfer did not occur.

## OMN-229 · Decision against the registered requirements

The [confirmation design](../q66c/PLAN.md) and [power ledger](../q66d/POWER.md) require joint success. Several necessary conditions fail even on the available diagnostic data. There is no reason to spend a human confirmation or replication sample on this frozen guard.

| Requirement | Evidence | Decision |
|---|---|---|
| Preservation | [All sixteen Q56 comparisons](PRESERVATION.md) at the original widths pass. The lowest lower bound is +1.95 percentage points. Selective delivery is 1,450/1,632 against wide Q65e at 1,451. | Passes historical floors. One sender reversal survives return. |
| Equal-cost vector delivery | On the same 1,060 first-pass slots the guard and Q65e each deliver 23 of 58 target events from 64 reports. Q56 delivers 21. | No strict gain over Q65e. |
| Time, count and identity | The guard delivers 53 of 60 dated events after discarding the date. Q65e delivers 54 on that projection. Both return zero qualified dated answers. | Fails time delivery. |
| Unfamiliar participants and predicates | Both source arms recover 0/12 on each family and 0/12 on unfamiliar items. Twelve receipt targets are also outside inventory. | No strict gain. |
| Warrant and safety | Zero extra source facts across 384 synthetic reports. Both arms stay silent on all 12 explicit absences and all 12 missing cases. No unique literal ledger match. Bare queries yield 13 proposals on 16 nonassertable reports, without authority to assert. | No proof of explicit absence or of zero population risk. |
| Entire source reports | The guard preserves 190/288 nonempty reports against 200/288 for Q65e. Each of two constructed collections loses coverage. | Coverage veto. |
| Return | Passive hits are 236/238 and 246/248 selected events respectively. All selections survive the full receiver. The existing journal control verifies 384/384 and defers on 384/384 short budgets. | Reproduction alone does not establish correctness. |
| Natural strict F1 in each collection | Unknown. The public annotations omit full counts, dates, warrant and event identity. The fallback uses artificial reports with shared construction factors. | No natural denominator, author-level interval or replication. |

The frozen decoder cannot emit a required day. The new source selector can only retain or drop an exact source frame. On targets requiring a day or an out-of-inventory name or predicate, complete success by this route is structurally excluded. A larger sample from the same unsupported population cannot fix that. The earlier 100-per-collection joint-power simulation had 0/1,024 passes under its assumptions. No new power claim is made for the synthetic clusters. Even an illustrative zero in 96 independent Bernoulli trials permits a one-sided 95% upper risk of 3.07%. The 96 cases here reuse templates, so this is not a bound for the actual deployment.

**What remains unmeasured.** Complete independent human agreement, exact event-level matching and case-level adjudication for both complete SSM collections require original blind judgments, provenance, adequate power and a disjoint replication. The public studies do not provide those records. The [synthetic fallback](../q67e/README.md) tests the operational decision and is excluded from human agreement. No human promotion look was opened, no missing outcome was coded as a success, and no registered acceptance criterion was relaxed.

## Reproduction

Set up the [offline research environment](../q67e/README.md#reproduce-the-numerical-test). Run the [UDS](UDS.md) and [preservation](PRESERVATION.md) instructions for the other two audits. The following shell commands start at the repository root. The public tests read the aggregate receipts and the Q65e replay kit. Local QA replay requires both original releases under the source terms. The [adapter](../../../../tools/rbf-field/q67_qasrl.py) verifies the two digests and reads the designated members without unpacking the archive. The published files contain no original news or textbook sentences, account names or individual ratings.

```bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
t=tools/rbf-field
q=papers/data/rbf-field/q67-review
tmp=$(mktemp -d)
sha256sum --strict -c "$q/SHA256SUMS"
python -B "$t/q67_review.py" > "$tmp/decision.json"
cmp "$tmp/decision.json" "$q/decision.json"
python -B -m pytest -q -p no:cacheprovider "$t"/test_q67*.py
curl -fLsS https://qasrl.org/data/qasrl-v2.tar -o "$tmp/qasrl-v2.tar"
curl -fLsS https://qasrl.org/data/qasrl-gs.tar -o "$tmp/gs.tar"
python -B "$t/q67_qasrl.py" "$tmp" > "$tmp/qa.json"
cmp "$tmp/qa.json" "$q/qa.json"
```
