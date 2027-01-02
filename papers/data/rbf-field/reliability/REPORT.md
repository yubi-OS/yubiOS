# Q36b · Does the evidence justify a proposed switch?

**Keep Q35.** The evidence-only model ranked repairs ahead of harms slightly more often than chance, with both 95% intervals spanning chance. It rejected 11 harmful proposals and 17 genuine repairs on the fixed event stream. Applied sequentially, it lost four final successes on the original panel and two in reverse. Adding evidence to the contextual model worsened the three-outcome probability score on both panels.

[Plan](PLAN.md) · [Frozen predictions](https://github.com/yubi-OS/yubiOS/commit/1698ab3b66070e1d5953702783d3514472d6e3c8) · [Results and trajectories](results.json) · [Equations](../MATH.md#switch-reliability) · [Replay](../../../../tools/rbf-field/RELY.md)

## Design

Hold Q35's original 705 checks on 430 titles and reverse 705 checks on 442 titles fixed. Retain every proposal, answer and native winning subset. Reproduce the proposal stream before joining outcomes. Test two different decisions.

1. **Fixed changes.** Compare Q35's previous and proposed winners only when they differ. Every model sees the same pair at the same time. Label a change as a repair, harm or neither. The last category means both groups were wrong.
2. **Sequential choices.** After each purchase compare the gate's own retained winner with Q35's current proposal. A previously rejected challenger can return. Accept only for a positive predicted difference in correctness. On rejection preserve the incumbent and its supporting subset. Choices never change the buyer.

Reuse Q36's nested reference folds. Generate ten Q33-directed purchases per excluded reference title. Learn on actual group changes only. Each switching title contributes total weight one. The original fit used 206 changes from 143 reference titles, with 89 repairs, 34 harms and 83 neither. The reverse fit used 206 from 135 titles, with 89 repairs, 54 harms and 63 neither. Evaluation includes histories up to 22 purchases, a different acquisition policy and repeated events on the same title.

The primary model sees disclosed ratings and reference group frequencies. It compares support from separate paired blocks, adjusts for dependence, counts contradictions and recomputes support with the latest answer removed. The simple model omits those block and withdrawal features. Context uses Q33 confidence, past vote frequency and title geometry. The combined model uses both feature sets. Excluding contextual features tests what the ratings alone can predict conditional on the proposed pair. Q35 used title information to choose the questions and candidates. These results cannot establish statistical independence.

## Fixed changes

The original panel has 79 repairs, 33 harms and 51 wrong-to-wrong moves. Reverse has 72, 32 and 57. AUC compares the signed predicted gain on repairs and harms only. Brier is the mean sum of squared probability errors over all three outcomes. Lower Brier is better.

| Panel | Model | AUC | Brier | Repairs accepted | Harms rejected | Neither accepted |
|---|---|---:|---:|---:|---:|---:|
| Original | Evidence | 0.580 | 0.6455 | 69/79 | 6/33 | 48/51 |
| Original | Context | 0.529 | 0.5407 | 78/79 | 0/33 | 47/51 |
| Original | Combined | 0.557 | 0.5775 | 70/79 | 6/33 | 40/51 |
| Original | Simple | 0.597 | 0.6478 | 71/79 | 2/33 | 50/51 |
| Reverse | Evidence | 0.564 | 0.6457 | 65/72 | 5/32 | 47/57 |
| Reverse | Context | 0.611 | 0.5896 | 66/72 | 4/32 | 53/57 |
| Reverse | Combined | 0.485 | 0.6626 | 67/72 | 5/32 | 48/57 |
| Reverse | Simple | 0.503 | 0.6661 | 65/72 | 4/32 | 52/57 |

Across the two panels the evidence gate accepted 134 of 151 repairs and 54 of 65 harmful changes. The difference in acceptance rates is too small to offset the lost repairs. Q35 makes more genuine repairs than harmful changes, so modest discrimination alone does not justify rejecting a proposal.

## Final recognition

| Same 705 checks per panel | Original / 430 | Reverse / 442 |
|---|---:|---:|
| Q35 | **325** | **287** |
| Q36 historical comparison | 322 | 287 |
| Q36b evidence | 321 | 285 |
| Q36b context | 324 | 286 |
| Q36b combined | 320 | 285 |
| Q36b simple | 321 | 286 |

Against Q35, the evidence gate blocked four final repairs on original rows 162, 268, 346 and 404, with no wins. In reverse it saved one initially correct title on row 120 and blocked repairs on 48, 169 and 338. All four Q36b readers use paid subsets. The attainable ceilings remain 348 and 310. Fixed event decisions and sequential endpoints are different measurements, even when their aggregate net changes coincide.

## Planned checks

| Quantity with 95% family interval | Original | Reverse |
|---|---|---|
| Evidence AUC | 0.580 [0.462, 0.683] | 0.564 [0.451, 0.673] |
| Combined minus context Brier | +0.0369 [−0.0191, +0.0929] | +0.0730 [+0.0210, +0.1209] |
| Evidence minus Q35 accuracy, points | −0.93 [−1.93, −0.22] | −0.45 [−1.39, +0.45] |

The three criteria each required favorable bounds in both directions. None passed. Resample 211 original and 220 reverse five-digit families 9,999 times, keeping each family's events together. The intervals condition on the realized schedules and fitted models. Both panels reuse the same ontology.

## The nine lost recoveries

The evidence and combined gates rescued zero at the end. The context gate rescued Transportation Inspectors, while the simple rating model rescued Geodetic Surveyors. Neither control improved overall accuracy. The other seven remained wrong under every gate. These selected cases cannot set a threshold. The [trajectory arrays](results.json) include the initial group and the decision after every local purchase for each of the nine.

For Robotics Technicians, the evidence gate narrowly accepted engineering after a positive drafting rating. At the next purchase, mechanical repair received a positive rating. The model assigned about 0.54 probability to the maintenance challenger being correct and 0.20 to engineering remaining correct. It accepted the destructive switch. For Skincare Specialists the gate rejected a genuine move to personal service, assigning about 0.35 to the challenger and 0.53 to the incumbent.

A useful follow-up would evaluate genuinely new discriminating properties on unseen families. The current evidence already helped generate the proposals, which limits what reusing the same answers can establish.
