# OMN-259 · Two human judgments about the same predicate

[UDS 2.0](https://github.com/decompositional-semantics-initiative/decomp/tree/973705b0c8f0c82701126ac4d8e1e2186bdcab21/decomp/data/2.0/raw/sentence/annotations) exposes separate ratings on English Web Treebank predicates and arguments. [Rudinger et al.](https://aclanthology.org/N18-1067.pdf) describe the binary HAPPENED question, worker assignment and filtering in the factuality data section and Appendix A.1. [White et al.](https://aclanthology.org/2020.lrec-1.699.pdf) describe ordinal semantic properties and applicability. Use the released raw ratings. Retain disagreements, singleton judgments, low-confidence cases and inapplicable ratings. No adjudicated tie-break is available. Never resolve a dispute by confidence or count a machine suggestion as a second human.

## Evaluation rule

Run frozen Q65e on each complete token-spaced sentence from [EWT v1.2](https://github.com/UniversalDependencies/UD_English-EWT/tree/17a19823d04bf078e8a9be532118fe0ff1011934) in both the development and test partitions. These are two splits of one treebank. Include duplicates and report normalized repetitions and overlap with fit text. Do not condition entry on annotations. Log oversize inputs, deferred assertions and any requests for unavailable feedback separately. No originals or annotator identifiers leave local processing. Join predicate and argument labels after predicting. Allow no use of reference parses to supply candidates, roles or scope to the reader.

* Match each predicate using split, sentence number and UD token position. Count traces containing the complete token, then check an accepted frame on the same lemma. Report all annotated predicates and separately the Q55 six verbs plus receive, regardless of sense. HAPPENED means an annotator believes the event occurred. An answer of zero does not identify an explicit denial. An omitted annotation is unknown.
* For each doubly rated anchor, sort the two pseudonymous worker IDs by numeric suffix only to define reproducible columns. Report the joint table, raw agreement, two-column Cohen kappa and the symmetric pooled-marginal sensitivity. The pair of workers varies. Neither pooled measure is a fixed-panel reliability guarantee. Also report fixed-worker-pair agreement across the most frequent pair by count, breaking ties by numeric order. This is an overlap diagnostic.
* Count paired positive anchors once each. Compute overlap F1 as twice the number of yes/yes anchors divided by all positive ratings on paired anchors. This tests two answers to the same given predicate, without testing event discovery or full event identity. A zero denominator is undefined.
* Give each semantic property its own predicate–argument table. Compare the applicability bit first, then the exact ordinal rating (0–4) only where both ratings indicate applicability. Properties such as instigation and change of possession are not equivalent to sender and recipient slots. Neither these property judgments nor the binary factuality ratings identify an exact transfer with a count, a date, attribution and a warranted polarity.

These results can measure field agreement and an upstream coverage limit. They cannot support a promotion decision or replace author-disjoint replication and complete adjudication of disputed facts.

## Local replay

From the repository root, with the SSM dependencies available and the original release conditions observed, download the four public input files to a separate directory. The scorer checks SHA-256 before reading and emits only aggregates. Avoid publishing the prose or raw judgments.

```bash
set -euo pipefail
raw=$(mktemp -d)
u=https://raw.githubusercontent.com/decompositional-semantics-initiative/decomp/973705b0c8f0c82701126ac4d8e1e2186bdcab21/decomp/data/2.0/raw/sentence/annotations
e=https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/17a19823d04bf078e8a9be532118fe0ff1011934
for n in factuality protoroles; do
  curl -fsSL "$u/$n.zip" -o "$raw/$n.zip"
done
for n in dev test; do
  curl -fsSL "$e/en-ud-$n.conllu" -o "$raw/en-ud-$n.conllu"
done
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B tools/rbf-field/q67_uds.py "$raw"
```

## Results following the [freeze](https://github.com/yubi-OS/yubiOS/commit/9d727a0edd60d1f96c0a26efa5e9f940a2ddc85b)

[Auditor](../../../../tools/rbf-field/q67_uds.py) · [Aggregate receipts](uds.json) · [Checks](../../../../tools/rbf-field/test_q67_uds.py)

We checked input structure, coverage and marginal label counts before freezing the comparison. We joined pairs and ran the reader afterward. No test labels were used to tune the reader. The table counts human agreement on whether an already identified predicate happened. It does not measure model accuracy.

| EWT partition | Predicates | Singletons | Both no | No / yes | Yes / no | Both yes | Agreement | Column κ | Pooled κ | Positive anchor F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 2,646 | 215 | 694 | 187 | 226 | 1,324 | 2,018/2,431 | .636 | .636 | .865 |
| Test | 2,548 | 191 | 669 | 216 | 173 | 1,299 | 1,968/2,357 | .645 | .645 | .870 |
| Development, seven lemmas only | 75 | 6 | 23 | 4 | 10 | 32 | 55/69 | .590 | .587 | .821 |
| Test, seven lemmas only | 72 | 3 | 32 | 7 | 2 | 28 | 60/69 | .740 | .738 | .862 |

The last two rows are subsets. Of the 4,788 doubly judged predicates, 802 remained disputed. Another 406 predicates lacked a second rating. Each split had 66 distinct worker pairs. Looking at the most frequent fixed pair in each split, the development pair agreed on 337/382 (Cohen’s κ .764) and the test pair on 347/414 (κ .677). Those pairs need not represent all workers. We cannot infer a verified adjudication, individual reviewer blindness or the complete target-event list from these tables.

The separate argument audit covered 751 development edges and 670 test edges. Change of possession illustrates why a participant role needs its own test. Applicability agreed on 370/620 and 332/573 pairs. Among cases both workers found applicable, they assigned the same ordinal value on 76/204 and 71/186. Neither response identifies the destination on its own.

The frozen source path ran on all 2,002 development and 2,077 test sentences, retaining 92 and 113 normalized repeats within splits. Twenty-nine distinct normalized texts occurred in both. No text matched the source fit. Q65e produced only deferred traces on 58 and 75 sentences. The traces covered 53/75 and 57/72 predicates in the seven-lemma subsets. **No complete frame reached feedback.** No lookup was pending. This result cannot establish that all of the human-positive predicates warranted complete transfers.

To check the saved results, redirect the audit command above to a temporary JSON file and compare it byte for byte with `papers/data/rbf-field/q67-review/uds.json`. Run `python -B -m pytest -q tools/rbf-field/test_q67_uds.py` for offline synthetic checks and a published aggregate recount.
