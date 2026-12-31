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
