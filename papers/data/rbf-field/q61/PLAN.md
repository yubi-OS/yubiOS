# Q61 · Learn the event boundaries before selecting a fact

Freeze before new embedding requests. Keep Q55b generation, original Q56 selection, nine captions per event and the Q60 validation archive at `8a8cbc3b`. Do not change automatic decoding. Decide whether preserving a separate candidate list per asserted event helps, and how much source access matters.

## Inputs and hypotheses

Use 16 event blocks with paired polarity and order variants. Hold out cross-half participant pairs from the source boundary training. The same people recur across blocks. Previous SSM training can share the vocabulary and pairings. Screen full evaluation reports against the Q60 validation and six earlier panels. Use no clock labels. Every block has four dual constructions, two textual orders and all four signs. Half use the reverse participants, four blocks share one participant and four have separate pairs. All 512 dual reports have distinct counts, objects and verbs within the report. Conjunctions, attribution and an internal adverb test boundary sensitivity.

Test extractions separately on 32 singleton assertions, 64 conditions with a separate assertion, 64 unverified rumors beside an assertion and 32 unconfirmed possibilities with no asserted event. The target is what the report asserts, including denials. A possibility, condition or unverified rumor supplies no assertion of the transfer. An empty list earns exact credit only on a zero-target report. A failed route still counts as an attempted slot.

## Fixed readers

- **learned** fits two logistic heads on 1,024 synthetic source reports for completeness and assertion. Greedily take at most two disjoint positive spans. Use the same frozen thresholds across all families.
- **naive** uses the first ordinary separator in the report, retains attribution and makes at most two reads. It explicitly knows the test separators. This is the primary comparison, with the same maximum budget. Report actual reads.
- **syntax** extracts the first two nonoverlapping phrases accepted by the existing Q55b grammar, ignoring assertion. **oracle** supplies annotated boundaries only. Neither substitutes target field values for decoded outputs.
- **whole** uses one original report vector and one Q56 list. **slots** always proposes two vectors, even on control reports. It learns the ordered standalone representations from the 768 Q60 validation dual vectors by centered ridge at penalty 0.01. It sees only a new whole-report vector. Its fixed cardinality gives it an advantage on dual reports. Neither vector arm receives source offsets or event counts from the test labels.

Each source slice is encoded once with a fixed neutral carrier, “The file reports that ….”, to avoid exact identity with a feedback caption. All readers use Cloudflare BGE-M3 CLS, all 1,024 coordinates, and one common vector bank per stage. Freeze all lists before embedding captions. Freeze selections before scoring. Check lossless records, source reads, menu coverage, separate event provenance, decoder choices and return through the Q56 receiver. Every generated result remains unverified.

## Comparison

The primary outcome is exact recovery of every field of both events **in surface order** on all 512 dual reports. Compare learned minus naive, paired within each block. Keep all 32 views together. Require a positive lower 95% percentile bound (20,000 resamples of 16 blocks, seed 610342) and a two-sided exact sign-flip tail below 0.05 over all 65,536 assignments, counting ties. This assumes exchangeability at block level. Interpret the result conditionally given repeated names and constructions. No changes after outcomes are known.

Report unordered matches, offered answers, recipient and actor, count and item, verb, polarity, recombinations, missed and extra events, boundary precision and recall. A positive dual result alone cannot license deployment. Any false extractions on zero-target reports or unsupported assertions require separate investigation. Compare the methods on their common read budget and disclose differences in realized costs. No generated fact is evidence for a mutex or a verification decision.
