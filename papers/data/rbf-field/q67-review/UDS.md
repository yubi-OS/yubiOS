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
