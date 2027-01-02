# Q67e · Independent event-role check on FAMuS prose

[Scorer](../../../../tools/rbf-field/q67e_roles.py) · [Tests](../../../../tools/rbf-field/test_q67e_roles.py) · [Development mapping](../q67/prose/README.md) · [Upstream schema](https://github.com/FACTSlab/FAMuS/blob/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e/data/cross_doc_role_extraction/README.md)

## External evidence

Use the cross-document argument extraction test split from [Vashishtha et al., *FAMuS: Frames Across Multiple Sources*, NAACL 2024](https://aclanthology.org/2024.naacl-long.457.pdf), §§4.1–4.2 and appendices A and B. The authors used three human judgments in source validation. Positive sources required unanimity or a majority with author approval. Human annotators marked argument mentions for a designated event. Authors checked the first round and subsequently prioritized source annotations with low agreement against a model for manual review. The release flags expert re-annotations with `bool_platinum`. These procedures do not establish two independent blind human labels on every SSM field. The article pairs were selected by frame and by whether they described the same event.

The [repository](https://github.com/FACTSlab/FAMuS/tree/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e) lists [CC BY-SA 4.0](https://github.com/FACTSlab/FAMuS/blob/9a9c891269238fb7dd8e7b3a5ea31df3ed69465e/LICENSE). This audit uses the upstream files locally and publishes aggregate measurements. It excludes model-generated coreference clusters. Keep original article text and predicted extracts outside the replay receipts.

| Split | Pairs | SHA-256 of original JSONL |
|---|---:|---|
| Q67 development | 253 | `d70534535277018dce6be533ef5e630ba74832cc04fc3c34c193ca8cc0464749` |
| Q67e test | 253 | `30d80ba5c63159252e22ec0390a5d547f3843825d23444161d82a2e5ab6e7e12` |

The test file has 506 distinct texts after case-folding and whitespace normalization. No shared instance ID, exact document or normalized document was found against the development split. This check cannot establish disjoint authors, shared background events, absence of paraphrases or model pretraining exposure. Treat the two texts of each pair as related observations.

## Reader and scoring boundary

Run the reader on every complete report and every complete source separately, in release order. Only the raw text enters inference. Keep IDs, paired context, frame names, trigger coordinates, roles and expert flags out of inference. Score role recovery only after the choices have been recorded. The seven mappings come unchanged from the [earlier development audit](../../../../tools/rbf-field/q67_prose.py).

| Frame | Origin | Recipient | Object |
|---|---|---|---|
| Borrowing, Lending | Lender | Borrower | Theme |
| Receiving, Transfer | Donor | Recipient | Theme |
| Supply | Supplier | Recipient | Theme |
| Commerce_buy, Commerce_sell | Seller | Buyer | Goods |

The origin field always follows the direction of the object. A purchaser's payment flows the other way. For all documents, count traces and asserted frames. A traced trigger includes any proposed span covering the complete report trigger, even a deferred proposal. Such coverage measures localization alone. Report-side comparisons of role values require an asserted frame from a span covering the trigger. FAMuS character ends are inclusive and SSM ends are exclusive. A paired source has no corresponding anchor, so source-side scores measure document-level agreement only.

Count a labeled field once if its role has any annotated mention. A field agrees when its complete value equals at least one complete marked mention after case folding and collapsing whitespace. Do not match substrings, remove determiners, resolve pronouns or infer an alias. The separate field totals may choose different predictions. For the joint count, retain the largest number of matching labeled fields in a **single** eligible frame per text. Direction requires both participants in one frame and a triple requires both participants plus the object in one frame. A text contributes to the corresponding denominator only if all required roles have annotations. The Q55 inventory control separately counts representable fields, directions and triples by applying the same exact comparison to the fixed names and objects. It ignores every other model restriction.

No unmarked role counts as a negative, and a different annotated event does not imply absence of a transfer elsewhere. An all-empty output earns no role matches. These measurements cannot establish event-level precision or complete factual correctness. They leave count, polarity, assertion warrant, day and event identity unresolved. A marked phrase may include more words than the canonical SSM slot. A zero inventory count can therefore reflect a mismatch in both vocabulary and representation.

## Reproduction

In Bash from the repository root, acquire the external files once and run the offline intake. The scorer rejects different bytes.

```bash
set -euo pipefail
work=$(mktemp -d)
rev=9a9c891269238fb7dd8e7b3a5ea31df3ed69465e
base="https://raw.githubusercontent.com/FACTSlab/FAMuS/$rev/data/cross_doc_role_extraction"
for split in dev test; do
  curl -fLsS "$base/$split.jsonl" -o "$work/$split.jsonl"
done
python -B tools/rbf-field/q67e_roles.py "$work/test.jsonl" "$work/dev.jsonl"
python -B -m pytest -q tools/rbf-field/test_q67e_roles.py
```

`load(test)` returns IDs and raw texts. Pass only the text of one document at a time to the reader. Preserve one trace per document, alternating report and source, including empty lists. Supply the aligned local list to `score(test, traces)` or add `--traces "$work/traces.json"` to the intake command. The unit tests use constructed examples only.
