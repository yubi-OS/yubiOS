# Independent replication of the Q46 passive result

**Passive wording improved readback on fresh data. Neither signed reader repeated 401/402 (99.75%).** Both recovered 805/816 verified messages (98.65%) and reversed the same 11. The paired improvement over active wording was 48 messages for native and 32 for the two-frame reader. Keep the advantage and the absolute rate separate.

[Protocol](PLAN.md) · [Scores](results.json) · [Stage map](../DATAFLOW.md#passive) · [Statistics](../MATH.md#passive) · [Reproduce](../../../../tools/rbf-field/PASSIVE.md)

## What was held fixed

The original [Q46 control](../survival/controls.json) was discovered after joining outcomes. Reconstructing those purchases and decisions yielded 401/402 for both readers. The 402 occurrences represented 151 distinct directed statements. Both readers made the same single error, giving 150/151 when each statement counts once.

The [new design](https://github.com/yubi-OS/yubiOS/commit/95af6820233553defa4d9dd6bfa6a72c8856e77d) fixed 24 blocks before acquisition. Across the blocks there were 96 new names and 48 new transitive predicates, with two contextual prompts per block drawn from 12 new templates. Each four-person block included all six name pairs under each predicate, both directions and both voices. Two events were absent from the visible bank, one lacked a source and one had conflicting evidence. The remaining eight were eligible. No name or predicate was reused from the checked Q45, Q46 and historical group vocabularies.

The original neutral bank layout, historical training vectors, score functions, larger-gap-first schedule, half-budget, source gate and “Report —” receipt stayed fixed. Each signed reader used its historical coefficients reconstructed from the pinned reference inputs. Both saw the same neutral keys in a shuffled bank. The fresh panel played no part in fitting or model choice. This was an independent sample and scoring cross-check within SSM, using the same embedding service and simulated evidence. It does not establish a general language or real-world verification rate.

## Primary comparison

The 1,152 checks returned 816 confirmations, 129 refutations, 105 unavailable replies and 102 conflicts. The fixed schedule spent all 48 checks per block on first choices. Every emitted fact passed the exact source and packet checks. There were 1,488 abstentions across 2,304 inputs. Each passive arm delivered 805/2,304 (34.94%) end to end.

| Signed reader | Active /816 | Passive /816 | Repairs | Harms | Paired gain in percentage points (95% interval) |
|---|---:|---:|---:|---:|---:|
| Native | 757 (92.77%) | 805 (98.65%) | 56 | 8 | +5.88 [3.09, 8.98] |
| Native and reciprocal | 773 (94.73%) | 805 (98.65%) | 41 | 9 | +3.92 [0.72, 7.41] |

The passive point estimate fell 1.10 percentage points below the prior observation. Its 95% block interval was 97.20%–99.749% for each reader. The upper endpoint lies extremely close to the historical fraction. The lower endpoint failed to clear the prespecified 98.751% floor. The one-point tolerance was a research choice. The practical replication check was **inconclusive**. This comparison treats the historical fraction as a fixed benchmark, and does not test a difference between two population rates.

## Which messages account for the apparent accuracy?

| Population | Native active | Native passive | Two-frame active | Two-frame passive |
|---|---:|---:|---:|---:|
| All verified occurrences | 757/816 | 805/816 | 773/816 | 805/816 |
| Distinct verified statements | 284/324 | 317/324 | 295/324 | 317/324 |
| Eligible directions never purchased | 23/60 | 42/60 | 34/60 | 43/60 |
| Every eligible direction once | 307/384 | 359/384 | 329/384 | 360/384 |
| Events with both directions correct | 122/192 | 167/192 | 139/192 | 168/192 |

Among purchased directions, 73 occurred once, 105 twice, 51 three times and 95 four times. The same seven distinct statements account for every paid passive error for both readers. For instance, both reversed “Report — Billy was outwitted by Carol.” Across all eligible pairs the passive readers collapsed 25 and 24 pairs respectively, with no complete swaps or wrong events. The selection rule favors messages whose proposed direction already has a large margin. Giving each eligible direction the same weight reduces the passive rate to 93.49% and 93.75%. A high rate conditional on purchase cannot be extended to skipped directions.

## Changing only the surrounding sentence

| Reader | Active /816 | Passive /816 | Passive gain in percentage points (95% interval) |
|---|---:|---:|---:|
| Native | 711 | 772 (94.61%) | +7.48 [2.17, 12.69] |
| Native and reciprocal | 746 | 769 (94.24%) | +2.82 [−2.14, 7.85] |

Replacing “Report —” with “The record confirms that” cost 33 and 36 passive successes on identical purchases. The two-frame advantage over active is uncertain in this alternate phrasing. Preserve the exact rendering and the evaluation population with any reported rate. No default or endpoint changed.

## Verification trail

1. The [scoring implementation](https://github.com/yubi-OS/yubiOS/commit/c946d325b626cbcbc9a6ca65164633c6d16df866) expands the signed logits independently from shared weights. Both calculations agree on every evaluated winner. Each returned vector also passed a standalone forward pass and a reordered bank and role check.
2. [Purchases](https://github.com/yubi-OS/yubiOS/commit/40972c21956de60deed5953307e145c2bdc2b627) and [return decisions](https://github.com/yubi-OS/yubiOS/commit/f361a422c64af0453d032bf9020330a467292a35) were committed before the [outcome join](https://github.com/yubi-OS/yubiOS/commit/8f0c6b0d12e2ac7fd020f258e124d95b1a66d574). Return embeddings were precomputed separately and remained outside the purchase input path.
3. The 96 Cloudflare BGE-M3 CLS lists comprise 1,152 keys, 2,304 queries and 2,304 receipt forms. The [paid ledger](paid.json) and [readback table](back.json) pin the inputs. The source packets totaled 2,168,769 bytes. Offline readback covers even the skipped directions and alternate phrasing. Those measurements do not add purchases.
