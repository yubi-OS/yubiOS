# OMN-275 · What do twenty extra offers buy?

The first [registered test](PLAN.md) saved 2,560 of 11,136 first-pass slots, but it lost a correct clean denial. The selector could express the right verb and polarity for only one sender. A [separate follow-up](paired/PLAN.md) requires both directions before it stops at nine.

## First panel

We changed wording and six-field combinations on 32 familiar dyads from the Q65e primary study. Each dyad has a fixed payload and grammatical form, two participant directions, positive and negative events, and clean, neutral and cue versions. A single observation enters the reader. The proposal detector is Q65e's existing sum of the six proposal outputs. At 0.5 or higher, buy all 29. Below that threshold, retain nine if they support the predicted verb and polarity with the narrow winner's sender. The near-match bypass stays intact.

All 384 reports passed byte-exact SSM1 transport. The first nine offers were the exact Q55b menu. We scored both finalists with all 29 keys paid, then reran acquisition from the nine-key prefix, withholding the remaining keys unless requested. Every conditional choice matched its fixed-menu counterpart. The full receiver uses a second 29-offer Q65e decode from the selected caption vector. The passive sender check runs separately. A faithful hit requires both the selected and returned frames to match all six gold fields.

| First panel | First slots | Offered | Selected | Passive | Faithful | Faithful per 1,000 first slots | Per 1,000 including return |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nine | 3,456 | 327 | 310 | 310 | 310 | 89.70 | 21.24 |
| Wide | 11,136 | 384 | 357 | 357 | 357 | 32.06 | 16.03 |
| Conditional choice, all paid | 11,136 | 383* | 356 | 356 | 356 | 31.97 | 15.98 |
| Selective acquisition | 8,576 | 383 | 356 | 356 | 356 | 41.51 | 18.06 |
| Uniform allocation, expected | 8,576 | 365 | 341.33 | 341.33 | 341.33 | 39.80 | 17.32 |

\* All 384 targets occur in the paid wide lists. The conditional **effective** lists contain 383 once the rule hides twenty positions from retained decisions. Extra charges count unique positions within each logical menu, before cross-report cache reuse. Return cost adds 29 per routed observation. Neither cost includes the query, passive probes or reader compute.

The selective rule expanded every competing observation and retained every clean one. Within each group, a same-cost random allocation would be identical. The gain over the pooled random expectation comes entirely from distinguishing those two groups. With N routed rows and K expansions, each has inclusion probability K/N under uniform sampling without replacement. The additive expectation equals the nine total plus K/N times the wide-minus-nine difference. This arithmetic uses all rows, including any missing routes as failures.

* Wide added 57 reachable targets, delivered 49 of them and displaced two correct agenda choices. Selective added 56, delivered 48 and displaced the same two. None of the gains were accidental receiver corrections.
* Both wide and selective delivered 231/256 under competition, up from 185/256 at nine. Clean delivery was 125/128 selective versus 126/128 wide. Changing only the background adverb from “also” to “never” changed twelve of 128 selective returns, repairing six and spoiling five.
* In zero-based row 339, the narrative denied that June sent seven keys to David. The first nine included the denial with the verb “send” only from David to June. Position 9 supplied the missing combination, which wide chose correctly. Relying on the restricted winner's sender hid the deficit. Agenda clean fell from 62 to 61 of 64. This fails the predeclared no-loss screen.
* Historical Q65e controls retained 497/512 clean and 878/1,024 competing returns at 34,319 first-pass slots versus 44,399 wide. All five missing routes remain in the denominator. Passive totals were 495 and 874. This is an archived regression check. The earlier [teacher-weighted margin](../../q66c/PREDICATE.md) gained 77 Q66c returns while losing [34 Q65e competing facts](../../q66c/PROPOSALS.md). Those outcomes remain separate.

## A fresh test of both sender directions

**The revised rule reproduced every wide return on a separate panel at 14.39% fewer first-pass slots.** The [second plan](paired/PLAN.md) treats the first panel as development evidence. It checks both the narrow winner and the predicted verb and polarity. If a retained combination lacks the reverse sender in the prefix, buy the remaining twenty keys. This changes acquisition only. Competition, near-match handling, the score at each width and the receiver stay fixed.

[The second panel](paired/panel.json) uses 32 dyads absent from the first panel. It changes the grammatical forms and proposal wording. The names and payloads come from the historical vocabulary. The difference between panels mixes several changes and cannot isolate a grammar effect. All 384 new reports passed lossless transport. The revised rule expanded 292 of 369 routed observations. Fifteen competing observations lacked an event route and count as failures throughout.

| Second panel | First slots | Offered | Selected | Faithful | Faithful per 1,000 first slots | Per 1,000 including return |
|---|---:|---:|---:|---:|---:|---:|
| Nine | 3,321 | 254 | 204 | 204 | 61.43 | 14.55 |
| Wide | 10,701 | 369 | 253 | 253 | 23.64 | 11.82 |
| First gate | 8,881 | 366 | 252 | 252 | 28.37 | 12.87 |
| Revised gate | 9,161 | 369 | 253 | 253 | 27.62 | 12.74 |
| Uniform allocation at revised cost, expected | 9,161 | 345.00 | 242.78 | 242.78 | 26.50 | 12.22 |

On the 128 clean reports, the revised gate bought the extension 51 times. Delivery rose from 86 at nine and 104 under the first rule to 105, tying wide. The 14 extra purchases over the first rule added three reachable targets, repaired one role reversal and caused no losses. In row 78 the visiting archivist David received photos from Iris. Position 6 suggested the opposite direction. The new rule required position 9 to be considered, and the selector chose it.

Every routed competitor expanded. The 148/256 competitive result matches wide and leaves no within-group advantage over matched random expansion. On all 384 reports the revised rule gained 55 faithful deliveries and lost six versus nine. Of those 55, 52 required new options. The six harms were all on competing reports. The revised gate failed to improve these cases because it retained the same wide choices. A one-word background edit changed 43/128 paired outputs, including eight repairs and 18 harms. The 116 incorrect selections despite having an available target remain the main source of loss.

The [results](paired/results.json) preserve the fresh request and agenda clean totals of 55/64 and 50/64, and the competing totals of 67/128 and 81/128. All returned frames matched wide, including the incorrect ones. The 29-slot second decode brings logical purchases to 19,862 versus 21,402, saving 7.20%. No new gains came from accidental receiver corrections. On the original development set, the revised rule tied wide at 357/384 with 8,696 first-pass slots. On archived Q65e it matched all wide returns, retaining 497 clean and 878 competing hits at 34,899 first-pass slots. The eight fresh and archived family checks against net loss passed. The complete [Q65e protocol](../../q65e/PLAN.md) remains required before a default change. These controlled measurements do not establish unrestricted prose performance, wall-clock savings or lower provider charges.

## Offline replay

Use the pinned research environment. Run the [Q65e primary setup](../../q65e/README.md#reassemble-and-verify-the-inputs) to set `e` to the extracted primary kit, then run from the repository root.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
tools=tools/rbf-field
weights=$(mktemp -d)/weights
python -B "$tools/ssm_weights.py" --install "$weights"
python -B "$tools/followup_expansion_plan.py" "$e"
python -B "$tools/followup_expansion_paired.py" "$e"
python -B "$tools/followup_expansion.py" "$e" "$weights"
python -B "$tools/followup_expansion.py" "$e" "$weights" --paired
python -B -m pytest -q "$tools/tests/test_followup_expansion.py"
```

The [runner](../../../../../tools/rbf-field/followup_expansion.py) regenerates the offers. The [scorer](../../../../../tools/rbf-field/followup_expansion_score.py) reads gold after selection. Both directories use the same receipt format.

* [panel.json](panel.json) gives query strings, labels and grouping. [queries.npz](queries.npz) has 384 Cloudflare `@cf/baai/bge-m3` CLS vectors. [replies.npz](replies.npz) contains 439 new first-pass keys and 228 new return keys under `keys` and `feedback`. We submitted ordered batches of up to 48 strings. Widening each stored binary16 array to little-endian float32 exactly restores the submitted run's vector bytes. We rejected any inexact conversion.
* The second [query](paired/queries.npz), [key](paired/keys.npz) and [feedback](paired/feedback.npz) archives contain 384, 484 and 377 rows respectively. The [paired trace](paired/traces.json.gz) retains their order and scalar differences.
* [traces.json.gz](traces.json.gz) records the sorted additional prompts, SHA-256 of each reconstructed float32 stream and ordered newline-joined text, lossless codec checks, full menus, indices, gate decisions, passive margins and cosine differences. Each first-pass difference subtracts the wide winner's cosine. Each second-pass difference subtracts the return winner's cosine. Indices start at zero. The replay checks text and choices exactly and scores to absolute tolerance 1e-12.
* [results.json](results.json) contains fresh and historical tables. Each conditional rule on the historical panel uses the archived first-pass offers and the [verified Q65e finalists and returns](../../q66c/proposal-check.npz). We recompute the nine winner for every routed primary row. The archived wide index and its return remain fixed. For the follow-up, exact caption matches can also reuse the checked Q66b, Q66c trial and Q66d keys. No source report or gold lookup drives menu formation.
