# OMN-259 · Public prose and a synthetic fallback

The public annotations support two specific tests. The first checks which verb a negation applies to. The second checks whether two accounts of one event supply the same roles. Neither collection supplies all judgments required for [SSM event scoring](../../q66d/ANNOTATION.md). Use the generated reports for those missing combinations. Keep the [independent comparison](../../q66c/PLAN.md) sealed.

## Human evidence

### Negation scope

Morante and Daelemans describe two annotators and researcher adjudication in [ConanDoyle-neg](https://aclanthology.org/L12-1077.pdf) (2012, p. 4). We inspected the [Wisteria development file](https://github.com/csenge-szabo/Negation_Scope_Detection/blob/7d6c5592d6e7c568cabd76d2fde4a72ece97b969/data/raw_data/SEM-2012-SharedTask-CD-SCO-dev-09032012.txt) from a mirror of the *SEM release. The [shared task paper](https://aclanthology.org/S12-1035/) describes the task. The mirror is pinned by revision and blob. Its identity with the original distribution was not independently verified.

Across 787 sentences and 13,567 tokens, 144 sentences contain 173 negations. Count each verb token once using tags beginning with `VB`, including auxiliaries. For multiple cues, take the union of the annotated tokens in the corresponding columns. Compare each rule with the separately marked negated event or property.

| Diagnostic using annotated inputs | Marked hits | Unmarked tokens flagged | Missed marks | Unmarked tokens left alone |
|---|---:|---:|---:|---:|
| Any cue in the sentence | 57 | 435 | 0 | 1,626 |
| Verb within any annotated scope | 57 | 224 | 0 | 1,837 |
| Sentence rule, six Q55 lemmas | 1 | 7 | 0 | 23 |
| Scope rule, six Q55 lemmas | 1 | 3 | 0 | 27 |

Gold scope removes 211 false positives while retaining every marked verb. There are still 224 in-scope verb tokens without an event mark. SSM should distinguish a mention inside the scope from the actual denied predicate. These controls use human annotations directly. They measure neither SSM accuracy nor unrestricted transfer performance. Only one marked verb occurs among 31 tokens with the six inventory lemmas. A lemma match alone does not establish a transfer sense.

### Event identity and role coverage

[Frames Across Multiple Sources](https://aclanthology.org/2024.naacl-long.457.pdf) (2024, §4) pairs reports and supporting articles around a target event. The authors used human source validation and argument labels. The [release schema](https://github.com/FACTSlab/FAMuS/blob/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e/data/cross_doc_role_extraction/README.md) identifies expert re-annotation separately. We read all 253 rows of the [CDAE development split](https://github.com/FACTSlab/FAMuS/blob/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e/data/cross_doc_role_extraction/dev.jsonl). Each has a distinct frame name and 177 carry the expert flag. This flag alone does not demonstrate the independent adjudication procedure required by SSM. We excluded silver coreference. The [FAMuS repository license](https://github.com/FACTSlab/FAMuS/blob/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e/LICENSE) is CC BY-SA 4.0. No article text is reproduced here.

For each pair, compare the sets of role names with at least one annotated filler. Include time and place. Exclude the list of indices into the span table. The source contributed at least one additional role in **109/253** pairs, the report did so in **40/253**, and both contributed in 12. This measures availability of a role label, without inferring that the role fillers agree.

In an exploratory subset selected after examining frame names, ask whether both participants and the transferred object all have spans.

| Frame | Role order | Report | Source |
|---|---|---|---|
| Borrowing | Lender, borrower, theme | 111 | 111 |
| Lending | Lender, borrower, theme | 111 | 111 |
| Receiving | Donor, recipient, theme | 011 | 111 |
| Transfer | Donor, recipient, theme | 111 | 011 |
| Supply | Supplier, recipient, theme | 111 | 111 |
| Commerce buy | Seller, buyer, goods | 011 | 011 |
| Commerce sell | Seller, buyer, goods | 101 | 101 |

Each side covers all three roles on four of seven rows. The donor appears on different sides for Receiving and Transfer. Retain the first account and record which missing role the next source supplies. A missing annotation is insufficient evidence of an explicit denial. These seven cases provide examples only. The dataset samples by frame and assumes a target trigger and a validated source. It does not test open discovery or jointly label count, polarity, assertion status and calendar ownership.

### Other source considered

[MailEx](https://aclanthology.org/2023.emnlp-main.801.pdf) provides annotated email events. Its authors retained agreed overlaps and discarded full disagreements (§3 and Appendix B). The [release description](https://github.com/salokr/Email-Event-Extraction) documents the email taxonomy. We screened the paper and schema only. This collection has useful conversational context but no corresponding complete SSM event ledger.

## Synthetic fallback

[Generate the cases](../../../../../tools/rbf-field/q67_prose.py) with two lexical inventories, ten blocks each and 20 case families per block. Each block uses four short controls and sixteen additional cases framed as correspondence or handover notes. The two proposal orders preserve the asserted event. Cases also cover unknown names and verbs, receipt, local negation, explicit and unresolved dates, shared predicates, reciprocal transfers, conflicting logs, and distinctions among attribution, intention, questions, missing evidence and explicit absence.

The 400 distinct documents include 260 asserted reports with 300 target events, 20 unresolved conflicts and 120 other reports without assertions. In conflict cases, both signed alternatives refer to one occurrence. Neither should be accepted as the resolved answer. In receipt cases `actor` records the origin and `recipient` the receiver, with `verb=receive`. A receipt alone cannot establish how the item was dispatched. Dates attached to relative terms without an anchor remain unknown. Evidence intervals cover the source document except when no evidence is present. Predicate spans remain local.

The [synthetic receipt](synthetic.json) binds the complete rows, including labels, by SHA-256. The [human annotation validator](../../../../../tools/rbf-field/q66d_annotations.py) checks each generated label's structure. The actual human sampling check rejects the synthetic inventory. Repeated constructions and names create dependencies. These cases supply zero human reviews and no evidence for power or promotion.

## Reproduce

Run from the repository root. The script reads local files only. The [public receipt](public.json) pins the exact upstream Git blobs. The FAMuS projection digest covers ordered IDs, frames, expert flags and nonempty role multiplicities on each side. We formed this projection from consecutive GitHub line ranges at the same blob. The replay below accepts the full original file and checks its Git blob before projecting. Neither public dataset enters runtime inference.

```sh
set -eu
out=papers/data/rbf-field/q67/prose
work=$(mktemp -d)
python -B tools/rbf-field/q67_prose.py --rows > "$work/synthetic-rows.json"
python -B tools/rbf-field/q67_prose.py > "$work/synthetic.json"
diff -u "$out/synthetic.json" "$work/synthetic.json"
python -B -m pytest -q tools/rbf-field/test_q67_prose.py

# Optional external development audit, independent of the offline CI tests.
curl -fLsS https://raw.githubusercontent.com/csenge-szabo/Negation_Scope_Detection/7d6c5592d6e7c568cabd76d2fde4a72ece97b969/data/raw_data/SEM-2012-SharedTask-CD-SCO-dev-09032012.txt -o "$work/conan.txt"
curl -fLsS https://raw.githubusercontent.com/FACTSlab/FAMuS/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e/data/cross_doc_role_extraction/dev.jsonl -o "$work/famus.jsonl"
python -B tools/rbf-field/q67_prose.py --public "$work/conan.txt" "$work/famus.jsonl" > "$work/public.json"
diff -u "$out/public.json" "$work/public.json"
```
