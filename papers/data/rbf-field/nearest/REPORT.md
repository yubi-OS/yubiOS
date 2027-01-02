# Q47 independent validation · What did nearest-key recover?

**Nearest-key again recovered most shared errors. The fresh data did not establish the original accuracy within one percentage point.** On the same passive vectors, nearest beat both signed readers. Most of its net advantage came from directions the purchase policy skipped. Keep fixed passive wording and leave the production reader unchanged.

[Prespecified protocol](PROTOCOL.md) · [Dataflow](../DATAFLOW.md#nearest) · [Uncertainty](../MATH.md#nearest) · [Replay](../../../../tools/rbf-field/NEAREST.md)

| Endpoint | Original Q47 | Fresh data | Fresh 95% block interval |
|---|---:|---:|---:|
| Nearest correct | 569/576 (98.78%) | 1,124/1,152 (97.57%) | 96.44–98.52% |
| Both signed readers returned the same wrong direction | 16/576 (2.78%) | 62/1,152 (5.38%) | 3.91–6.94% |
| Nearest repaired a shared error | 13/16 (81.25%) | 46/62 (74.19%) | 60.32–86.57% |
| Nearest broke a jointly correct answer | 1/545 | 11/1,079 (1.02%) | 0.46–1.67% |

The benchmark was an exploratory Q47 result. The replication required a lower accuracy bound of 97.78% and a lower recovery bound above 50% with at least ten contributing blocks. The first check failed and the second passed. Shared errors occurred in 38 blocks, at most four in any one block. Omitting each block in turn gave 97.54–97.89% accuracy and 72.41–77.97% recovery. The new data support majority recovery. They do not pin it to 81.25%.

The [secondary comparison](comparison.json) allows for sampling uncertainty in **both** panels. The change in accuracy was −1.22 percentage points [−2.69, +0.35], and the change in conditional recovery was −7.06 points [−29.06, +16.67]. Neither interval excludes zero. Testing a fixed practical target and estimating the difference between two uncertain rates answer different questions.

## How independent was the test?

We recomputed all original short-passive nearest decisions by cosine distance from the archived matrices, then independently reconstructed the [original shared-error counts](../q47/results.json). No original observations enter the fresh estimates. The new test used 288 unused names, 144 unused verbs and 12 new query contexts. The [text hashes](texts.json) were fixed before acquisition. The same encoder, signed reference parameters, English sentence patterns and supplied candidate-bank design were deliberately retained.

Across 72 blocks Cloudflare BGE-M3 CLS produced 2,880 visible keys, 6,912 contextual inputs and 5,184 separately embedded messages. Each vector has 1,024 coordinates. Each block has eight eligible pairs, two missing, one unknown and one conflicting. Unavailable and conflicting events remain competitors. The bank contains both voices for both directions of ten events. Every eligible direction counts once. No result determined whether to acquire another block.

An independent distance routine scored shuffled messages with no query, gold, evidence status or message ID. Unit-vector squared distances, the original Q47 reader and the new cosine calculation agreed on every winner. A separate expansion of the native and two-frame logits matched the reference implementation. Changing bank order and role convention, reversing the message order and running isolated single rows preserved answers. The minimum cosine gap between the best two directed candidates was 0.000003001. [Predictions, request records and hashes](https://github.com/yubi-OS/yubiOS/commit/1dcc0c7856e378e017cfc4d60b72ca51e77492e7) were committed before scoring.

## Which errors changed?

| Reader on the same short passive statements | Correct /1,152 | Nearest repairs | Nearest harms | Paired nearest gain in points |
|---|---:|---:|---:|---:|
| Native | 1,085 | 50 | 11 | +3.39 [2.08, 4.77] |
| Two-frame | 1,084 | 52 | 12 | +3.47 [2.08, 4.95] |
| Nearest | 1,124 | — | — | — |

Both signed readers were correct together 1,079 times, disagreed 11 times and made the same mistake 62 times. Nearest kept 1,068 joint hits, resolved 10 disagreements and repaired 46 shared misses. Its 28 failures consist of 11 broken agreements, one disagreement and 16 unrepaired shared errors. All 28 failures favored one order for both statements. There were no complete swaps or wrong-event retrievals. Both directions survived together for 548 of 576 eligible events.

The [exception ledger](results.json) includes the following authored examples. They represent controlled sentences, with no claims about real people.

- In block 1, direction 2, “Bailey was surrounded by Corey” was reversed by both signed heads. Nearest restored the direction. This case was never verified in the paid arm.
- In block 5, direction 17, “Alden was matched by Asher” was read correctly by both heads. Nearest reversed it. The paid arm counted that direction three times.
- In block 1, direction 5, “Corey was diagnosed by Jan” was reversed by all three readers.

## How much did selection matter?

| Weighting | Native | Two-frame | Nearest | Repaired / shared |
|---|---:|---:|---:|---:|
| Paid occurrences | 2,420/2,447 | 2,416/2,447 | 2,423/2,447 | 20/27 |
| Distinct verified directions | 909/927 | 907/927 | 915/927 | 14/18 |
| Never verified eligible directions | 176/225 | 177/225 | 209/225 | 32/44 |
| All eligible directions | 1,085/1,152 | 1,084/1,152 | 1,124/1,152 | 46/62 |

Skipped directions accounted for 33 of 39 net gains over native and 32 of 40 over two-frame. On paid occurrences, the paired gain intervals were −0.60 to +0.79 and −0.49 to +1.04 points. Stronger balanced recognition alone does not establish a paid deployment benefit.

The fixed gap schedule issued 3,456 checks with 2,447 positive, 342 negative, 331 unknown and 336 conflicting replies. First attempts exhausted the budget. There were 4,465 silent inputs, zero unsupported outputs and 2,423 correct nearest deliveries across 6,912 inputs. The largest EV02 packet used 2,698 bytes and the longest emitted message used 50 UTF-8 bytes. Offline alternative messages were never issued as evidence.

## How much did the candidate bank matter?

| Return form | Both key voices | Passive keys only | Active keys only |
|---|---:|---:|---:|
| Short passive | 1,124 | 1,125 | 320 |
| Clause passive | 1,127 | 1,128 | 318 |
| Short active | 691 | 436 | 1,091 |

Each cell counts correct directions out of 1,152. With both key voices present, nearest chose a passive key for 1,151 short passive messages. The [secondary bank control](bank_control.json) held vectors and signed decisions fixed and removed one voice from competition. On short passive messages, removing passive keys reduced recoveries to 3/62. On active messages, limiting competition to active keys raised accuracy from 691 to 1,091. This observation motivates a fresh test of matching key voice to message voice. It uses known grammar and has no prospective routing result.

The original design gives the receiver an exact unwrapped version of every eligible statement. This is a strong within-bank recognition test. The results do not establish recovery under unseen paraphrases, missing keys or independently sourced prose. A useful next control would remove the exact surface form while retaining a meaning-equivalent key and the same reverse-direction competitor.
