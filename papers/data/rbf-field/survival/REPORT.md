# Q46 · Can SSM preserve both directions of a verified relationship?

**Yes on this panel.** With the same 576 checks and 402 supported statements, the calibrated signed receiver and predicted wording delivered 394 correct relationships. Voice averaging with active wording delivered 378. The gain was 16 of 1,152 inputs or **1.39 percentage points**. A paired 95% block bootstrap interval ran from **+0.87 to +1.91 points**. No unsupported assertion passed the simulated gate.

The result supports the combined method against the prespecified comparator. **The learned wording choice has yet to beat fixed passive wording.** In a follow-up on the identical statements, passive wording delivered 395 with the calibrated receiver and 401 with either earlier signed receiver. Keep these comparisons distinct.

[Original plan](../entropy/Q46.md) · [Frozen protocol](PLAN.md) · [Dataflow](../DATAFLOW.md#q46) · [Mathematics](../MATH.md#q46) · [Replay](../../../../tools/rbf-field/Q46.md)

## Design and decision

The [design commit](https://github.com/yubi-OS/yubiOS/commit/6516ce7b47df790a354a30ede63fb43b6d4d8a32) fixed the comparison before test access. The [fit and calibration lock](https://github.com/yubi-OS/yubiOS/commit/f248eb589be894343f06f6cd9432d1401b7e9d47) contains six pilot differences, the selected sample size, fitted coefficients and disjoint calibration multiplier. Pilot SD was 1.28 percentage points, with just one nonzero block. The rough five-point planning calculation gave one block, so the 12-block minimum applied. The five points specified the planning effect. The acceptance rule required a positive lower bound. The observed effect was smaller.

Each test block supplied 96 sentences in two shared test constructions. Disjoint vocabulary gives 48 test names and 24 predicates. Every block includes all six pairs under both predicates, both directions and both voices. Of 1,152 test queries, 192 lacked a bank target, 96 had unavailable sources, 96 had conflicts and 768 were eligible. All main source and query records come from the same authored events. Repeated forms within a block are dependent. Neither vocabulary sampling nor the shared grammar represents unrestricted natural language.

The [forecast and paid ledger commit](https://github.com/yubi-OS/yubiOS/commit/10aaf32e774d1003db0f968dc86244eef463f016) preceded [isolated readback](https://github.com/yubi-OS/yubiOS/commit/119d142626fae1cc62b12cb4f835e40c633adabe) and the [outcome join](https://github.com/yubi-OS/yubiOS/commit/e68e5ba9cd7ff2835a899ed9e74d5c0b888d3bb6). The selector used neutral key geometry. Held return vectors and test gold were absent from its input directory. The receiver received only the actual returned vector and permuted keys. Its event decision takes the highest directional voice mean. A signed contrast then chooses direction. A positive calibration multiplier changes confidence only.

## Primary comparison

All four cells share the native proposal order, reverse backup, source checks, supported statements and 750 abstentions. Both selected-voice cells use the same choice made for the calibrated receiver.

| Receiver | Wording | Delivered /1,152 | Reversals /402 | Both directions delivered /96 |
|---|---|---:|---:|---:|
| Voice mean | Active | 378 | 24 | 44 |
| Voice mean | Selected | 378 | 24 | 45 |
| Calibrated | Active | 384 | 18 | 50 |
| Calibrated | Selected | **394** | **8** | **54** |

The primary change repaired 22 rows and harmed six. Nine blocks improved and three tied. Resampling 12 complete blocks with replacement 20,000 times preserves the within-block budget. The percentage delivered rose from 32.81% to 34.20% of inputs and from 94.03% to 98.01% of supported statements. The joint intervention passed all four research criteria. No deployment or default reader changed.

Both primary cells carried 1,068,045 EV02 packet bytes and 1,646,592 return-vector bytes, one vector per supported statement. Selected wording used passive voice 332 times. UTF-8 text grew from 12,965 to 15,289 bytes within the common limits. Across 22 blocks the three banks used 4,224 rows. The external check added 28. That is 4,252 new vectors in 69 list requests, excluding a one-row interface check and 288 reused training vectors. These offline lists include both possible wordings, including skipped events. The charged comparison addresses only the chosen string.

## Did the receiver preserve both directions?

This separate test covers all 96 eligible event pairs, including skipped ones. Each direction counts once. A collapse maps both inputs to one direction. A swap exchanges them. No eligible return changed the event itself.

| Reader | Active pairs both right | Passive pairs both right | Selected pairs both right | Selected swaps | Selected collapses |
|---|---:|---:|---:|---:|---:|
| Nearest | 24 | 92 | 79 | 2 | 15 |
| Voice mean | 73 | 66 | 70 | 0 | 26 |
| Native signed | 61 | 89 | 88 | 0 | 8 |
| Two-frame signed | 73 | 90 | 90 | 0 | 6 |
| Calibrated | 85 | 89 | 89 | 0 | 7 |

The primary comparison improved structural recovery from 73 to 89 pairs. Hindsight selection between the two voices could recover 93 pairs with the calibrated receiver. Changing candidate order and consistently reversing role labels preserved decisions. With a true event removed or only unrelated predicates left, each reader made 480 wrong offers per control. Positive source evidence remains mandatory.

## Forecast quality and follow-up controls

On 480 visible directed renderings, including events with unavailable or conflicting evidence, the calibrated reader recovered 95.21%. The full forecast predicted 93.99%. Brier loss was 0.04566 for a constant, 0.04589 for the margin, 0.04505 for geometry and 0.04561 with entropy and heat. Augmenting geometry gave no improvement here. On 240 same-voice pairs, predicted swap and collapse frequencies were 2.92% and 12.35%, versus 0% and 9.58% observed.

| Bank direction | Wording | Predicted success | Observed success | Brier loss |
|---|---|---:|---:|---:|
| First | Active | 93.05% | 97.50% | 0.0267 |
| First | Passive | 94.91% | 96.67% | 0.0351 |
| Reverse | Active | 93.09% | 92.50% | 0.0693 |
| Reverse | Passive | 94.90% | 94.17% | 0.0513 |

The [post-join controls](controls.json) hold the 402 statements fixed. With the calibrated reader, active, margin, geometry, full and passive delivered 384, 391, 395, 394 and 395. Full versus passive repaired one and harmed two. The 401/402 passive results with earlier signed readers were discovered after scoring. These strong controls need a fresh comparison before changing defaults.

## Schedules and costs

| Checks used | Fixed verified | Fixed baseline delivered | Fixed candidate delivered | Yield verified | Yield candidate delivered |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 |
| 576 | 402 | 378 | 394 | 429 | 415 |
| 1,152 | 662 | 611 | 650 | 757 | 731 |
| 1,450 (exhausted) | 768 | 676 | 740 | 768 | 740 |

At 576 checks, multiplying pre-check claim probability by predicted survival delivered 21 more than fixed ordering. It also sent 27 more messages and used 1,139,641 packet bytes. The subsequent claim-only control delivered 413. The incremental two deliveries from survival weighting had a paired interval of −0.26 to +0.61 percentage points. Keep this secondary finding separate from the primary comparison.

## Independently recorded outcomes

The [documentary audit](external.json) transcribes four final results from Wimbledon draws separately from contemporary reporting. Each pairing has a win in each direction across years. Each of the four first requests matched the official record. The selector chose active for all four. Both primary readers recovered all four. On forced passive, voice mean recovered two and the calibrated reader four. This small audit checks winner and loser given the match. The receiver bank omits year, so this does not establish recovery of the year. It is a documentary cross-check without independent human annotation.

| Final | Query basis | Verification record |
|---|---|---|
| 2007 gentlemen | [Contemporary report](https://www.theguardian.com/sport/2007/jul/08/tennis.wimbledon7) | [Draw](https://assets.wimbledon.com/archive/draws/pdfs/draws/2007_MS_A4.pdf) |
| 2008 gentlemen | [Contemporary report](https://www.theguardian.com/sport/2008/jul/07/wimbledon.tennis3) | [Draw](https://assets.wimbledon.com/archive/draws/pdfs/draws/2008_MS_A4.pdf) |
| 2008 ladies | [Contemporary report](https://www.theguardian.com/sport/2008/jul/05/wimbledon.tennis10) | [Draw](https://assets.wimbledon.com/archive/draws/pdfs/draws/2008_LS_A4.pdf) |
| 2009 ladies | [Contemporary report](https://www.theguardian.com/sport/2009/jul/04/serena-williams-wins-wimbledon-womens-singles) | [Draw](https://assets.wimbledon.com/archive/draws/pdfs/draws/2009_LS_A4.pdf) |

[Forecasts](predictions.json) · [Paid replies and texts](paid.json) · [Return decisions](back.json) · [Input bindings](inputs.json) · [Scores](results.json) · [Information measurements](information.json)
