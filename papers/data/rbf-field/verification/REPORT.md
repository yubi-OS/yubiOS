# SSM Q45 · Which relationship should we check?

**The learned policy obtained four more true statements but delivered thirteen fewer correct relationships.** With 240 paid checks on 480 new sentences, the simple policy preserved 83 relationships and the learned policy preserved 70. Both required affirmative source support. The receiver reversed 50 of the simple policy’s 133 verified statements and 67 of the learned policy’s 137. Keep the current defaults.

[Research and protocol](PLAN.md) · [Dataflow](../DATAFLOW.md#q45) · [Derivation](../MATH.md#q45) · [Scores](results.json) · [Replay](../../../../tools/rbf-field/Q45.md)

## Evidence available to the model

The [design](https://github.com/yubi-OS/yubiOS/commit/540031065f736a1d588e4239aa8a9a9e1a5be07c) separates fitting, calibration and testing by vocabulary and context. Each split has six names, four predicates, every unordered pair, both orientations, two voices and two surrounding constructions. There are 60 events and 480 sentences per split. The test set uses a cleft and a sentence with a concessive opening and a time clause. All preserve the same restricted transitive grammar. Within an event, eight variants share vocabulary and evidence status. No row gets another query as input.

A single CLS vector and supplied dictionary determine the first proposal. The dictionary includes neutral sentences in both voices and both directions. Remove 12 events entirely, leaving 48 events or 96 directed alternatives. Among the 384 rows with an answer in the bank, 48 lack evidence, 48 have conflicting records and 288 have usable records. Missing-bank rows still have source records, so a check can reject the wrong candidate. These records are authored from the same event specification as the prompts. They are held separately and queried one claim at a time. This is a simulated exact verifier, with no external truth adjudication or human error.

The [calibration lock](https://github.com/yubi-OS/yubiOS/commit/b4da4d9922f75b92f750f6467593c77ae7d27076) chose the native signed reader for both arms. Simple ranked larger gaps first and reserved the reverse. Learned ranked estimated yield and chose between the reverse and the strongest different event. They scored 91 and 89 on calibration. We [froze the predictions and replies](https://github.com/yubi-OS/yubiOS/commit/984c526d308ad9dd41ad392e7a396293a3d8222b) before the [outcome join](https://github.com/yubi-OS/yubiOS/commit/841828659d53a36572d6e96d00ec9395d42a38aa).

## Where the correct choice was available

The first column uses the complete dictionary. Remaining columns use the reduced dictionary. Each entry counts rows out of 480. Coverage counts the correct answer anywhere in a pair before spending. The complete-bank reverse pair covered all 480 rows for each reader.

| Reader | Complete first | Reduced first | Reversed first | Top two coverage | Reverse pair coverage | Learned pair coverage |
|---|---:|---:|---:|---:|---:|---:|
| Nearest | 344 | 274 | 110 | 384 | 384 | 368 |
| Voice mean | 360 | 289 | 95 | 384 | 384 | 382 |
| Native signed | 362 | 291 | 93 | 384 | 384 | 373 |
| Native and reciprocal | 413 | 331 | 53 | 383 | 384 | 380 |

All four identified the correct unordered participants and verb whenever present. This limits the test of alternative verbs. Native chose a different event as backup on 116 rows and lost eleven possible recoveries relative to always reversing. Nearest and native agreed initially on 399 rows, including 69 shared reversals. This agreement measure is taken before return. The earlier 17/79 result required agreement after return as well.

## What the checks bought

Success requires that the source supports the claim, the emitted sentence states it in the correct order and the fixed nearest receiver recovers the same order. Entries are **simple / learned**. The last row ends when there are no legal questions left.

| Cap | Checks used | Verified texts | Preserved | Preserved through second checks |
|---|---:|---:|---:|---:|
| 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 240 | 240 / 240 | 133 / 137 | 83 / 70 | 0 / 1 |
| 480 | 480 / 480 | 221 / 252 | 101 / 100 | 0 / 4 |
| 960 | 643 / 643 | 288 / 279 | 108 / 107 | 7 / 6 |

At 240 the learned policy gained four joint hits and lost 17. Its paired difference was −2.71 percentage points with a central 95% interval of [−5.00, −0.625]. For verified text alone it gained 29 and lost 25, +0.83 points [−2.50, +4.17]. Intervals resample 60 whole events 20,000 times at fixed schedules. Neither the shared budget nor dependence through recurring names and verbs is resimulated. These are descriptive intervals for this fixture.

| Slice | Rows | Simple checks | Learned checks | Simple preserved | Learned preserved |
|---|---:|---:|---:|---:|---:|
| Active | 240 | 109 | 114 | 38 | 29 |
| Passive | 240 | 131 | 126 | 45 | 41 |
| Forward | 240 | 132 | 131 | 50 | 44 |
| Reverse | 240 | 108 | 109 | 33 | 26 |
| Readers agree | 399 | 227 | 236 | 80 | 69 |
| Readers disagree | 81 | 13 | 4 | 3 | 1 |

The learned policy spent 32 checks on retries and reached 208 distinct inputs. Of its 240 replies, 137 confirmed, 65 refuted, 19 were unavailable and 19 conflicted. The simple policy used 240 first checks, receiving 133 confirmations, 57 refutations, 25 unavailable and 25 conflicts. Abstentions were 343 and 347 respectively. All 72 schedules at all four caps produced zero false source assertions, including zero assertions for missing targets. The exact positive gate enforces this on the fixture. Readback errors still require review.

**Controls.** With the native reverse pair held fixed, random, smallest gap, disagreement first, largest gap and learned priority preserved 57, 18, 44, 83 and 74. Changing only the learned pairing rule then reduced 74 to 70. Under learned ordering and learned backup, removing the direct role feature, product or both from the policy produced 70, 69 and 72 respectively. All retain the frozen signed reader. These tests give no consistent advantage to the extra policy features.

## Why S15 matters

The primary receiver maps each re-embedded EV02 sentence to the closest neutral key. A second calculation using direct Euclidean distances matched all 120 cosine decisions. For example, the two sentences about Sasha assisting Roman and Roman assisting Sasha both came back with Sasha as actor. Both directions of their consultation came back reversed. The statement and the receiver can therefore disagree even when the packet preserved every byte.

**Exploratory control after the primary join.** We kept the checks, verdicts, wording, Cloudflare vectors and bank fixed, changing only the receiver. The 36 answerable events have 72 directed forms with four query variants each. The ceiling counts rows that could survive if every eligible fact were supplied. It uses hindsight.

| Receiver | Both directions right | Both flipped | Same output for both | Ceiling /288 | Simple /480 | Learned /480 |
|---|---:|---:|---:|---:|---:|---:|
| Nearest | 4 | 13 | 19 | 108 | 83 | 70 |
| Voice mean | 19 | 0 | 17 | 220 | 127 | 117 |
| Native signed | 12 | 1 | 23 | 188 | 123 | 107 |
| Native and reciprocal | 17 | 0 | 19 | 212 | 125 | 114 |

[Receiver control](receivers.json) · [Stage trace](trace.json) · [Frozen offers and receipts](offers.json) · [Charged schedules](queue.json)

The two-frame reader led first-pass recognition. Voice averaging preserved the most verified messages here. These are different tasks. **The next test should estimate whether a particular wording will preserve both orientations before spending a source check.** Compare an independently calibrated receiver and matched active/passive wording on new predicates, holding the verification rule and total costs fixed. Keep the evidence record even when readers agree. No new production route, automatic purchase or decoder training follows from this study.
