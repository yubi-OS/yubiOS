# Q66b historical correspondence adjudication

Two model passes read the [sample](prose.md) in separate contexts. The first annotator compared both passes with the original documents before inspecting reader predictions. These labels share a guide and may share errors. No independent human adjudication took place.

| File | SHA-256 at freeze |
| --- | --- |
| [Pass A](prose-gold.json) | `75af1ca0441218bdc479143112baa79e816b836dfd31bff22d0492728558d41c` |
| [Pass B](prose-b.json) | `999c8e38e859f0319d366bf7b7a414372ad24c82ceb41acf473b3b85684333a7` |
| [Adjudicated labels](prose-final.json) | `d243dee1ae824c88759a556f16fde90483a8f31cea476176c16eca2bbc9428e8` |

All labels agreed exactly in 19 of 20 presidential documents and 17 of 20 Clemens documents, including empty lists. Restricting to asserted events left one disagreement. The following decisions preserve both raw passes.

| Document | Decision and residual ambiguity |
| --- | --- |
| pg13617-234 | A retains one communication. B also counts the bulletins. The forwarding phrase describes the Secretary's communication and leaves the earlier recipient implicit. Keep A. The bulletin could have accompanied the message to Congress, so a second object remains plausible. |
| pg3199-254 | B includes the instruction to notify all hands. Retain the request because both audience and content are recoverable. |
| pg3199-270 | A leaves the quantity unspecified. B interprets “a couple” as two. Keep A because a colloquial estimate need not identify an exact quantity. |
| pg3199-364 | B marks “when convenient” as an unresolved temporal cue on the request. Keep B. It supplies a condition on timing without fixing a calendar day. |
| pg3199-421 | Both passes omitted the request to tell Aldrich the news. Apply the same message rule as for 254 and add it alongside the separate request to show specimens. This consistency correction adds no asserted target. |

There are 22 committed transfers across 19 presidential documents and 11 across seven Clemens documents. Eleven and three respectively have resolved calendar days. The remaining Clemens mentions are six requests, three plans and one uncertain event. Every committed transfer is affirmative and writer-owned. The unresolved referent in 364 and the numbered installment in 367 are further sources of lexical uncertainty. The two collections have only four and one author clusters respectively. Scores describe this pilot alone and cannot establish denial safety, independent confirmation or a population-level gain.

## Public replay

Run `python tools/rbf-field/q66b_prose.py` from the repository root to refit the public Q65e source model, repeat all three readings and literal deliveries, and check [every saved decision and score](prose-results.json). Q65e reads the original body with its headers and has no day slot, so every frame starts with a null day. The revision and Q66b also receive the transcribed author, recipient and heading date through their correspondence interfaces. Q65e uses the revision's text channel. There are no paired reports, evaluation labels or source frames supplied to a decoder.

Match only asserted frames within a document, once each, on actor, recipient, verb, count, item, polarity and day after case and whitespace normalization. Owner and trigger spans support annotation review and are outside the seven-field delivery score. Positive coverage counts documents with any emission among documents containing an asserted target. Dated coverage requires an emitted calendar date on a document containing a resolved target date. Neither ensures correctness. A deferred, conflicted or failed return cannot earn exact empty-document credit.

| Collection | Reader | Positive coverage | Dated coverage | Deferred documents | Matched facts at source and after delivery |
| --- | --- | ---: | ---: | ---: | ---: |
| Presidents | Q65e | 0/19 | 0/9 | 1/20 | 0/22 |
| Presidents | Revision | 0/19 | 0/9 | 0/20 | 0/22 |
| Presidents | Q66b | 0/19 | 0/9 | 17/20 | 0/22 |
| Clemens | Q65e | 0/7 | 0/2 | 10/20 | 0/11 |
| Clemens | Revision | 1/7 | 1/2 | 0/20 | 0/11 |
| Clemens | Q66b | 1/7 | 1/2 | 16/20 | 0/11 |

The only emitted event for either newer reader was the receipt in pg3199-39. Both chose September 28, 1860, the header day. The explicit “yesterday” places receipt on September 27 despite “just.” Reparse preserved the wrong date. Dropping day admits one match for each newer reader. The other 32 targets still lack a matching proposal. The trial primarily tests missing extraction and deferral, with little opportunity to measure delivery and no direct evidence about embedded-vector return.
