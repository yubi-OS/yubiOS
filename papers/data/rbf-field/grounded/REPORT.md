# Q40 · Which relationships survive decoding?

**Keep the verified relationship with the text.** Both readers preserved all 24 supplied propositions and every explicit numeric comparison. With only concepts, neither recovered a complete definition. When the correct relation was one of two choices, the decoders recovered 13 and 14. The most useful new result is a way to check orientation after re-embedding, even when the raw signed vote points the wrong way.

[Run the reader](../../../../tools/rbf-field/GROUNDED.md) · [Initial protocol](PLAN.md) · [Follow-up protocol](REVERSAL.md) · [Derivation](../MATH.md#verified-evidence) · [Scores](results.json) · [Reversal scores](reversal-results.json)

## Who pays whom?

The source for BuyAction describes money going to a seller in exchange for goods or services. The two alternatives use the same words.

| Method | Outcome |
|---|---|
| D or E with just the concepts | Neither described the exchange. |
| D or E choosing between the two clauses | Tie. The reference vocabulary collapses the two role names to the same unknown token. |
| Nearest BGE-M3 candidate | “A seller pays a buyer for goods or services.” |
| Verified clause with copy slots | “A buyer pays a seller for goods or services.” |

This reversal was the only error in the 23/24 cosine result. Other pairs can be distinguished by the presence of a qualifier or a different verb. A cyclic shift still got 17/24. The 23 hits measure selection from authored alternatives, with the true clause already available. The cosine baseline reads the original embedding directly, separately from D and E.

## Q14 · Evidence budget and correctness

The original 404-reference fits stay fixed. The 24 terms are the existing [audit panel](../ratios-review/fact-rubric.tsv) drawn from 254 held-out definitions. [Cards](cards.json) bind each proposition to the source definition by hash. The concepts, template choices and verified indices were authored from these sources. They are benchmark annotations, with no independent verifier. For open generation only, one model-assisted reviewer inspected the two outputs per term in shuffled order against the original rubric. [Missing details and output hashes](review.json)

| Input and decision | D | E | What the count measures |
|---|---:|---:|---|
| Frozen Q39 free generation | 0/24 | 0/24 | Complete defining propositions |
| Concept memory, free generation | 0/24 | 0/24 | Complete defining propositions |
| Two alternatives, raw score | 14/24 | 13/24 | Correct selections |
| Two alternatives, centered score | 13/24 | 14/24 | Correct selections |
| Centered score, shifted input | 9/24 | 14/24 | Control selections |
| Verified relation | 24/24 | 24/24 | Exact licensed clauses |
| Deliberately inverted selector | 0/24 | 0/24 | Agreement with original truth |

Concept memory changed 23 outputs in each arm. Of 83 distinct-within-card alphanumeric tokens, 69 reached memory and 14 fell outside the reference vocabulary. Both arms abstained on three ties in each selection test. The two-sided exact binomial diagnostics on the 21 decisions gave Holm-adjusted p-values 0.383 and 0.378 for centered D and E. Shared centering inputs and constructed distractors limit the independence assumptions. This is weak evidence for inferring missing relations.

The existing Q39 reader generated the free text, including its original proposal and verification steps. The constrained experiment scored full sentences by teacher forcing. D scores masked blocks. E evaluates every permitted candidate with C and its content head because the set has at most two members. D cannot prune a candidate in this setting. With one verified choice, scores have no effect. Deterministic substitution alone also preserved 24/24. Deliberately false evidence changed every licensed output. A source ID and vector hash prevent accidental mismatches only when assigned upstream.

## Reciprocal comparisons

Q15 and Q16 each contain the same seven prompts in separate source banks. Each arm had the same explicit outcome on both. Count the six unequal sides, the three strengths with both directions correct and the single equality separately. Reversing only the verified values reversed every unequal statement while leaving equality intact.

| Evidence | Sides | Complete swaps | Equality |
|---|---:|---:|---|
| Q39 or unordered number tokens in memory | 0/6 | 0/3 | No explicit comparison |
| Choose between two assignments of the unordered values | 3/6 | 0/3 | Forced by the two equal values |
| Ordered values, exact arithmetic, D/E phrasing | 6/6 | 3/3 | Correct |

The comparator was never supplied. Positive rational amounts determine it. Both arms also serialized all 70 workbook rows correctly using the original Q14 canonicalization and a constant language vector. This is an arithmetic check. It cannot measure orientation inferred from an embedding.

## S15 · Audit using a reversed statement

Every ordered sentence was correct before re-embedding. Raw signed log mass still favored A for all six original unequal Q16 statements. Holding the observation fixed, we swapped the amounts, generated another permissible sentence and subtracted its signed reading from the observed reading. This costs a second generation and return. No other observation or true sign enters the audit. The initial panel motivated the correction. We then locked twelve new pairs before collecting their vectors.

| Q16 anchors and text returns | Raw sides | Raw swaps | Half-difference sides | Half-difference swaps |
|---|---:|---:|---:|---:|
| Original, native or powered | 3/6 | 0/3 | 6/6 | 3/3 |
| Fresh, native | 12/24 | 0/12 | 22/24 | 11/12 |
| Fresh, powered | 13/24 | 1/12 | 22/24 | 11/12 |

D and E agreed on these counts. Both raw charts had nonzero equality bias. The corrected equality score is zero by construction for identical return rows. The sole fresh failure was **97 versus 101**, in both orders and both charts. The corrected powered score was about −0.0025 for A=97, B=101. Trust the exact fields and flag that disagreement. These are twelve synthetic pair units with correlated directions. The result measures a return-path diagnostic given the amounts. It does not establish that the reader learned numerical comparison.

## Does this transfer to semantic roles?

In the [follow-up](REVERSAL.md), reversing the actor and patient kept all words fixed within each candidate pair. BGE-M3 recovered 15/24 directions and both directions for 6/12 verbs. D and E abstained on all 24 raw and centered comparisons because both names mapped to the same token. In a subsequent implementation check, verified actor, verb and patient fields constrained active or passive realization. Both arms chose passive voice throughout, preserving 24/24 roles and inverting all 24 when supplied reversed fields. [Exact sentences](roles.json)

For production use retain typed evidence and its provenance. Abstain on missing relations. An automatic role suggestion would need distinguishable entity slots and a new evaluation with unsupplied roles. The evidence here does not justify promoting a suggestion to a verified claim.

## Replay record

[Primary D](D.json) · [Primary E](E.json) · [Follow-up observations](reversal.json) · [Integrity manifest](SHA256SUMS) · [Reader code](../../../../tools/rbf-field/grounded.py)

All four Cloudflare Workers AI @cf/baai/bge-m3 batches are archived in little-endian float32 with ordered receipts for [48 alternatives](choices-receipt.json), [10 distinct primary returns](returns-receipt.json), [73 follow-up inputs](challenge-receipt.json) and [50 distinct follow-up returns](counter-receipt.json). The two reads of the original statements use separate batches. Numerical differences in margins should be evaluated with their corresponding bank. Source definitions and adaptations use [Schema.org 30.1](../width/bge-m3-bank.zip) under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). No new weights were trained.
