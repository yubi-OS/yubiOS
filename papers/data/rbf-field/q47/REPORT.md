# Q47 · Can SSM choose one wording that preserves both directions?

**Keep the short passive default.** The locked selector preserved both directions for both signed readers on 255 of 288 fresh eligible events. “Report —” passive preserved 257. Switching repaired four and broke six. The estimated difference was −0.69 percentage points, with a paired 95% interval of −3.13 to +1.39. The experiment did not establish an improvement. The more promising follow-up is a different receiver for the same passive vector.

[Protocol](PROTOCOL.md) · [Stage map](../DATAFLOW.md#q47) · [Mathematics](../MATH.md#q47) · [Replay](../../../../tools/rbf-field/Q47.md) · [Results](results.json) · [Diagnostics](information.json)

## What was held out

The [earlier replication](../passive/REPORT.md) yielded 166/192 joint event successes and a retrospective ceiling of 187. We reproduced those counts, then used 18 of those blocks for fit and six for calibration. The two signed readers kept their historical weights. A separate diagonal bilinear ridge probe used six Q46 fit blocks. Pre-purchase features used only neutral keys, with both orders treated symmetrically. Calibration gains tied at zero. A tie break on cross-fitted development gain and then smaller threshold yielded 0.025. A weakly regularized pilot had been unstable. The final design and sample size were fixed before new outcomes. See the [numerical lock](lock.json) for both the sparse pilot differences and the simulation assumptions.

The independent primary panel uses 144 new participant names, 72 new verbs and six pairs of query contexts. Six more blocks use another 24 names, 12 verbs and two unseen contexts and openings. Each 96-row block crosses 12 unordered events with two directions, two voices and two contexts. The bank omits two events. One visible event has no evidence and one has conflicting evidence. The remaining eight are eligible. This is an authored affirmative-sentence experiment. Names are labels, and the hypothetical reverse statements used to diagnose the channel have no evidentiary standing.

The [predictions and paid receipts](https://github.com/yubi-OS/yubiOS/commit/7797e474fabe5281df5ada274fd6160e162594b2) preceded [isolated readback](https://github.com/yubi-OS/yubiOS/commit/a49bbb7a2fe2903f19a1fda54d0ced73e07df3d5). The audit uses the exact same input, candidate set and return vector for competing receivers. The policy never sees test renderings, evidence status or the direction to be sent when choosing a rule. Every candidate gets one rule for both directions. The older Q46 comparison may choose different voices by direction.

## What changed when SSM intervened

| Rendering or forecast | Both readers × both directions /288 | Repairs | Harms | Transfer /48 |
|---|---:|---:|---:|---:|
| Short passive, also calibration winner | 257 | 0 | 0 | 46 |
| Short active | 184 | 10 | 83 | 37 |
| Clause passive | 249 | 15 | 23 | 41 |
| Clause active | 173 | 12 | 96 | 35 |
| Margin only | 258 | 1 | 0 | 46 |
| Geometry | 257 | 4 | 4 | 47 |
| Geometry and information | 258 | 5 | 4 | 46 |
| Forecast weaker role-margin sign | 257 | 5 | 5 | 45 |
| Linear difference | 254 | 8 | 11 | 44 |
| Q46 | 254 | 6 | 9 | 47 |
| Shuffled assignments | 251 | 1 | 7 | 46 |
| **Locked repair minus harm** | **255** | **4** | **6** | **46** |
| Best common rule in hindsight | 278 | 21 | 0 | 48 |

The selector kept 235 eligible events passive and switched three to short active and 50 to clause active. No event switched to clause passive, which had the most possible repairs as a fixed alternative. The policy closed −2/21 of the available gap. Ten events defeated every common rule. Even independent choices by direction left the ceiling at 278. Block-level permutations within the eligible set averaged 251.88 joint successes with a central range of 248–256. The selected 255 was inside that range.

For a repair, inspect block 27, directions 18 and 19. With passive wording both signed readers returned Bill as the winner for both orientations of the John/Bill event. Changing to clause active recovered both. In block 2, directions 14 and 15, both readers correctly distinguished the two passive Matthew/Brenda statements. Clause active made them answer Matthew as actor twice. These are controls generated from the same fact templates. The failures are traceable through [rules](predict.json), [ledger](paid.json) and [readback](back.json).

## Selection changes the apparent reliability

| Primary denominator | Passive joint | Selected joint | Passive shared errors |
|---|---:|---:|---:|
| Gap schedule, emitted occurrences | 1,239/1,251 | 1,235/1,251 | 8 |
| Distinct directions verified by gap | 479/487 | 478/487 | 5 |
| Eligible directions skipped by gap | 66/89 | 65/89 | 11 |
| All eligible directions | 545/576 | 543/576 | 16 |
| Uniform schedule, emitted occurrences | 953/981 | 950/981 | 16 |
| Distinct directions verified uniformly | 491/511 | 491/511 | 11 |
| Eligible directions skipped uniformly | 54/65 | 52/65 | 5 |

Both arms used exactly 1,728 checks on 3,456 inputs. Uniform first requests covered 24 more distinct verified directions but produced 270 fewer statements. Each input had a 0.5 chance of a uniform request. The probability of becoming a verified direction depends on the response and repeats. No inverse weighting was applied to the deterministic schedule. Of the 288 events, gap verified both directions for 204, one for 79 and neither for five. The default recovered 196, 57 and four pairs respectively. The selector recovered 196, 55 and four. Fifteen of the 21 possible repairs were in the one-direction stratum.

Silence counts as failure for paid joint delivery. Gap delivery fell from 1,239 to 1,235 per 3,456 inputs, a change of −0.116 points [−0.405, +0.087]. Skipped accuracy fell by 1/89, or −1.12 points [−6.90, +2.97]. Both intervals are inconclusive. Both point estimates also failed the prespecified no-decline guardrail. The exploratory [reallocation](queue.json) multiplied the native gap by forecast pair success. It delivered 1,227 instead of 1,235 and verified 479 rather than 487 distinct directions. Its change per input was −0.23 points [−0.64, +0.17]. It carries its own 1,728 checks.

![Rate versus distortion and joint deliveries](cost.svg)

## The receivers share failures

Of 576 short passive directions, native missed 22 and two-frame missed 25. Their mistakes coincided on 16. A conditional randomization preserving error totals within block and gap verification status expected 5.66 shared mistakes [3, 9]. No simulated draw reached 16 in 50,000 draws. This tests a restricted independence model. Other shared difficulty can remain within strata. All errors were within-event collapses. Neither head swapped both directions or lost an event on short passive. Agreement can therefore hide a consistent preference for a single ordering.

| Same vector and bank | Short passive /576 | Short active /576 | Shared passive errors repaired /16 | Jointly correct passive cases broken /545 |
|---|---:|---:|---:|---:|
| Native | 554 | 466 | 0 | 0 |
| Two-frame | 551 | 502 | 0 | 0 |
| Nearest individual key | 569 | 325 | 13 | 1 |
| Voice mean | 449 | 506 | 0 | 98 |
| Diagonal role probe | 464 | 526 | 3 | 87 |

On identical passive inputs nearest recovered 281/288 pairs as a **single reader**, 83/89 skipped directions and 1,250/1,251 paid occurrences. Its directional advantage over native was 2.60 points [1.22, 4.17] and over two-frame 3.13 [1.04, 5.38]. These are exploratory paired contrasts. Switching the reader changes the endpoint. Nearest also got only 325/576 on short active. Another wording recovered 10 of the 16 shared misses for both signed readers. Visible grammar and receiver design both matter. These comparisons cannot assign blame to the encoder alone.

## Costs, transfer and decision

The primary gap schedule recorded 1,251 yes, 160 no, 167 unknown and 150 conflict. First attempts exhausted the cap. No backup was free. The 2,205 remaining inputs stayed silent. Source-verified records occupied 3,326,156 EV02 bytes. The selected messages used 52,762 UTF-8 bytes against 50,963 for passive. The 1,251 returns cost 5,124,096 bytes. Across both main schedules and panels the largest packet was 2,703 bytes and the longest selected statement was 57 bytes. Every positive bound to one parsed claim and one 4,096-byte return. Unsupported output count was zero. The modeled cost charges each occurrence even when embeddings were cached.

The offline study separately acquired 2,016 neutral keys, 4,032 queries, 4,032 ordinary return vectors and 576 transfer perturbations. All 10,656 vectors have 1,024 coordinates, totaling 43,646,976 raw bytes. The five receiver decisions per returned vector, independent signed-score recomputation and permutation checks were local. No second candidate return was purchased to pick the winner. The archive includes historical inputs for replay.

The transfer selector tied short passive at 46/48 pairs and 205/205 gap receipts. Both recovered 12/14 skipped directions. Nearest read 96/96 passive directions, but only 68/96 short active directions. Replacing the em dash with an en dash retained 46/48 passive pairs. Adding “today” lowered the count to 44. That intervention changes tokens as well as length. Six blocks and two baseline failures give limited resolution. A zero realized difference does not establish equivalence.

**Decision.** Retain fixed passive and the current purchase order. Test passive-specific receiver diversity next on fresh blocks, with separate paid, skipped and active controls. A deployment claim requires independently adjudicated records. Neither the extra reader nor a new endpoint was promoted here.
