# Q67e · Can a reader preserve partial roles before verifying a fact?

**Post hoc, mention only.** This separate control addresses a limitation of full-frame scoring. A sentence can identify a sender and recipient without specifying an exact count, date, polarity or even whether the event took place. The [probe](../../../../tools/rbf-field/q67e_partial.py) emits proposed role spans and never asserts an event. Its candidates are excluded from the Q65e and Q67 comparisons. Its output cannot become a receipt or an accepted ledger fact.

## Freeze

Freeze before measuring this probe on the [PropBank intersection](PROPBANK.md). The external sample and its vocabulary are already known from the Q67e design. No WSJ examples or labels were used to fit these rules or choose thresholds. This study is exploratory on a reused sample. Evaluate the unchanged rules on a separate sample before making a generalization claim.

1. Run on each of the same 227 token-spaced sentences once, with only the text passed to inference. Keep every lexical token matching one of the seven verbs' listed inflections. The runtime receives no gold anchor, noun phrase, part of speech, argument, inventory of names or paired example.
2. Propose neighboring nominal phrases bounded by punctuation, auxiliaries, listed function words or clause cues. A contiguous phrase may contain at most eight tokens. Permit an active subject, direct object, a recipient following “to” or a bounded double object. Resolve a recipient passive and an item passive separately. A passive sender needs a “by” phrase. For receipt, “from” introduces the origin. Preserve the word “receive” as the lemma. No rule supplies a count, missing participant, pronoun antecedent or actor from another clause.
3. Store only substrings with their half-open character offsets in the local trace. A missing role stays absent. The probe may propose roles even for a conditional or denied mention. There is no scope or truth prediction. Complete the entire inference pass before attaching reference labels.

## Counting

Candidate totals count each lexical anchor once. Score only an exact head offset and lemma link to the selected .01 annotations. Extra lexical anchors and their proposals remain unscored. The same word can be a noun or have a different sense. One gold verbal anchor has two proposition records. Compare its single candidate against each record separately. Counts by proposition consequently need not equal counts by candidate.

Use the original [case-folded, whitespace-normalized whole-phrase reference](PROPBANK.md). Match against any visible realization of the corresponding argument, with the original optional removal of a labeled initial preposition. Missing annotations supply no negative labels. The two identities below apply to proposition-level fields and separately to each endpoint, the ordered participant pair and the triple.

- Visible reference fields equal matches plus mismatches plus abstentions.
- Emitted fields equal matches plus mismatches plus unscored proposals on unmarked fields.

A joint match requires all members of the group in the same output at that anchor. Count a joint mismatch only if the entire group is annotated and proposed and at least one member is wrong. Count an abstention when an annotated group is incomplete in the proposal. A joint emission whose reference group is incomplete stays unscored. Report matches over all visible fields and separately over visible fields with a proposal. An empty denominator supplies no rate. Per-verb and detected-construction tables partition the 238 records. Construction labels describe the rule taken and have no independently judged grammar labels.

The grammar can split multiword names, mistake amounts or adverbials for participants, mistake a nominal use for a verb, or miss coordination. Literal role accuracy on this selected sample cannot measure open-domain precision or complete event delivery. The probe uses a broader surface vocabulary and a less demanding output contract than the integrated reader.

## Local replay

Use the local directory containing the two pinned ZIP archives from the [intake](PROPBANK.md). The CLI checks hashes and prints only aggregates. Keep local words, anchors and traces outside the repository. The [offline tests](../../../../tools/rbf-field/test_q67e_partial.py) use invented fragments only.

```bash
python -B -m pytest -q tools/rbf-field/test_q67e_partial.py
python -B tools/rbf-field/q67e_partial.py "$wsj"
```
