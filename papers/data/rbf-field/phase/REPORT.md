# What survives spectral squaring?

**The signed local product helped in the native frame. Adding the reciprocal frame erased the net advantage on the larger bank.** The best native configuration identified all 96 directed events on the shortlist and 73 of 96 on the full bank. After re-embedding its own sentences those counts fell to 92 and 69. Nearest retained 70 on the full bank. Keep these readers optional.

[Plan](PLAN.md) · [Exploratory attribution](FOLLOWUP.md) · [Mathematics](../MATH.md#signed-products-and-semantic-direction) · [Stages](../DATAFLOW.md#signed-products-across-the-dataflow) · [Run locally](../../../../tools/rbf-field/GROUPS.md#signed-products)

## One observation, two distinct tasks

We reused the [original group panels](../symmetry/REPORT.md) with pinned Cloudflare BGE-M3 vectors. These panels and their old results were known when the design was written. The [first prediction freeze](https://github.com/yubi-OS/yubiOS/commit/4e78e8593821672e4fb86d39bea77107afe2444a) preceded [the new score join](https://github.com/yubi-OS/yubiOS/commit/a7e56ad5f0abcbd8e226560d92a93fd2db3ac466). The [native follow-up](https://github.com/yubi-OS/yubiOS/commit/d4ab5e994c2edf54fdad9bafc040cd553fc7135e) followed those scores. All findings are exploratory.

Each panel contains 12 base events with two directions, two voices and two sentence wrappers. Each prediction sees a single query and a supplied dictionary with four grammatical and directional forms per hypothesis. The shortlist supplies 12 events, the full bank 90. Their words and contexts also differ. We fit the frozen scale and scores using 24 other events, 96 neutral keys and 192 contextual training rows. No challenge partner, expected label, evidence claim or returned text participates in a fit.

## Signed recognition and rereading

Exact requires the right actor, verb and patient in order. Both orders requires two correct directions within one voice and context. Both voices requires two correct voices of the same directed event, scored for meaning. Each paired denominator is 48. Return rereads the pre-encoded text actually offered. Entries show **shortlist / full bank**.

| Reader | Exact of 96 | Both orders of 48 | Both voices of 48 | Exact on return of 96 |
|---|---:|---:|---:|---:|
| Nearest | 92 / 70 | 44 / 27 | 44 / 28 | 86 / 70 |
| Voice mean | 94 / 70 | 46 / 25 | 46 / 32 | 92 / 66 |
| Earlier group-relative | 71 / 60 | 29 / 22 | 32 / 23 | 64 / 58 |
| Power alone | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Both frames, all depths (primary) | 96 / 69 | 48 / 25 | 48 / 32 | 92 / 65 |
| Native only | 96 / 73 | 48 / 26 | 48 / 34 | 92 / 69 |
| Reciprocal only | 95 / 60 | 47 / 19 | 47 / 29 | 95 / 60 |
| Both frames, no product, refit | 96 / 69 | 48 / 25 | 48 / 31 | 92 / 67 |
| Both frames, no direct role, refit | 76 / 56 | 30 / 15 | 30 / 23 | 62 / 54 |
| Product sign reversed at fixed weights | 93 / 68 | 45 / 23 | 45 / 30 | 91 / 66 |

Power alone abstained on every row because of exact role ties. The 1,152 and 8,640 query-event comparisons in the two panels retained identical power after reversing key roles within numerical precision. Signed role and product coefficients were nonzero in all of those native depth-zero comparisons. This symmetry concerns dictionary addresses. Different active and passive query embeddings can still yield conflicting answers.

On the full bank the primary reader found both people in 96 cases, the verb in 89 and the exact event in 69. Twenty reversals remained. Its 39 and 30 exact results by wrapper compare with 39 and 34 for native only. At fixed weights, deleting the product exchanged three wins for three losses. Refitting without it gave the same net result. The reciprocal-only model retained its count of 60 after return, with four changes among incorrect proposals.

## Which operation helped?

The two-frame reader scored 67, 70 and 69 on the full bank at cumulative depths zero, one and two. The native-only follow-up below crosses the same depths with the role channel and two ways to combine it with grammatical evidence. Shared content remains available in every column.

| Native representation | Depth 0 | Through depth 1 | Through depth 2 |
|---|---:|---:|---:|
| Direct role | 94 / 70 | 94 / 71 | 94 / 71 |
| Role plus local signed product | 96 / 72 | 96 / 73 | 96 / 73 |
| Role plus independent voice anchor | 92 / 71 | 92 / 72 | 93 / 70 |

The local product fixed both passive wrappers of “Mira thanked Dario” on the shortlist. On the full bank, compared with direct role at depth two, it fixed two reversals and one verb error while introducing one reversal. In particular, it corrected the passive form of “Rhea visited Bruno” in the second wrapper while breaking its active counterpart. A correct group transformation law for key indices does not guarantee voice consistency for new sentences. The independent voice axis assigned all 96 rows in each panel to passive, scoring 48 by balance alone.

Against voice averaging on the full bank, native plus product corrected four and damaged one, a 3.13 percentage point difference with a descriptive 95% event bootstrap interval from 0 to 6.25 points. Against nearest it corrected seven and damaged four, with an interval from −2.08 to 8.33 points. Against matched direct role it gained 2.08 points with an interval from 0 to 5.21. We sampled 12 events with replacement 20,000 times, keeping their eight variants together. Shared words and the small number of clusters limit inference. There is no independent validation set for choosing between these configurations.

## What the chart and decoder lost

All 256 signed Walsh columns on the eight-bit cube are exactly recoverable by multiplying other signed columns. The resulting kernel equals the direct Hamming kernel on all 65,536 point pairs. Yet the full bank's 360 keys occupied only 41 native cells. On the shortlist, pooled signed cube scores offered 21 answers with six correct. The reciprocal cube offered 58 with 19 correct. On the full bank these counts were nine and 35 offers respectively, both with zero correct. The chart had already collapsed distinctions before the powers were computed.

The [short trace](short-trace.json) and [full trace](full-trace.json) record the same chart, occupancy, stability and direction checks. All 24 full-bank query quartets had defined native role contrasts in both voices. Zero did on the native bit chart. Across all 90 candidate events the mean alignment of the active and passive role contrasts rose from −0.305 on query vectors to 0.524 on the direct signed role readings and 0.585 after two lifts. The primary attention distribution reached 0.716. These retrospective alignments do not use correctness labels.

We reused frozen generated strings and their actual embeddings without retraining the decoders. Q39E, ordered bridge, rotary and additive paths each retained zero complete supported events in the restricted text checker. After embedding those strings, the primary shortlist reader found 7, 4, 4 and 8 correct events respectively. The rotary path had two blank returns. None of the other dense paths had blank returns. Dictionary guesses after emission do not establish support in the text.

**Boundary.** Removing the target event still elicited 96 wrong offers per panel from every continuous signed reader. The reader abstains on unsupported facts. Existing evidence takes precedence. The original readers, archived decoder weights, Cloudflare endpoints and numbered questions remain unchanged.

[Fit](fit.json) · [Shortlist](short.json) · [Full bank](full.json) · [Primary results](results.json) · [Dense rereads](dense.json) · [Native and cube ledger](native.json) · [Matched results](native-results.json)
