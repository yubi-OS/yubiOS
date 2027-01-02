# Q66c retrospective risk screen

**On the 2,560 stress reports, a more conservative count switch spared 37 formerly correct answers and gave up 123 repairs.** That left 86 fewer correct full returns than Q66c. This is an engineering trade-off on previously inspected [trial data](trial/README.md). Q65e remains the default.

## Design

The [public replay](../../../../tools/rbf-field/q66c_calibration.py) partitions the 64 unordered participant pairs by a seeded permutation (66254), assigning 32 pairs to calibration and 32 to stress evaluation. Each pair stays together with all 80 reports. Treat a pair as harmed if at least one full return correct under the original Q65e menu becomes wrong under the switch. A repair on another row cannot cancel that harm. This risk concerns preservation across a block of 80 reports. Overall error and error conditional on switching are distinct quantities.

For cost $c$, replace only when $p_{repair}>c p_{harm}$ on a count disagreement. The probabilities come from the frozen Q66c gate. The replay chooses between two saved wide winners with their original passive and full-return receipts. It uses all familiar reports, with no inventory filtering, retraining or new scoring.

As an illustrative development target, screen for a pair harm rate of at most 20%. For $h$ harmed pairs among $n$ and eight costs, the one-sided Clopper–Pearson upper limit uses tail $a=0.05/8$. For $h<n$ use the beta quantile

$$
U(h,n)=F^{-1}_{\mathrm{Beta}(h+1,n-h)}(1-a),\qquad U(n,n)=1.
$$

Keep only settings with $U\leq0.20$ and more correct returns than the original menu. Among those choose the most correct returns, preferring higher cost on ties. If none qualify, retain the original menu. The stress outcomes do not enter that rule.

## Results

The [aggregate](calibration.json) records all eight settings. The baseline scored 1,503/2,560 on calibration.

| Cost | Harmed pairs / 32 | Upper limit | Correct returns |
| ---: | ---: | ---: | ---: |
| 1 | 18 | 77.44% | 2,001 |
| 2 | 12 | 60.90% | 2,007 |
| 4 | 8 | 48.22% | 1,993 |
| 8 | 3 | 29.59% | 1,978 |
| 16 | 1 | 20.38% | 1,934 |
| **32** | **0** | **14.67%** | **1,885** |
| 64 | 0 | 14.67% | 1,810 |
| 128 | 0 | 14.67% | 1,736 |

For zero harms the upper limit is $1-a^{1/n}$. A tighter 10% screen is impossible here even with no observed harm. The same eight-cost design needs at least 49 independent calibration pairs with zero harms to reach that threshold.

| Stress policy | Switches | Repairs | Harms | Harmed pairs / 32 | Correct returns / 2,560 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original menu | 0 | 0 | 0 | 0 | 1,527 |
| Frozen Q66c, cost 2 | 620 | 450 | 37 | 22 | 1,940 |
| Selected cost 32 | 413 | 327 | 0 | 0 | 1,854 |

**Unsupported vocabulary needs a separate decision.** On 128 probes outside the inventory, the original Q66c switch issued 120 incorrect answers without the support filter and 20 with it. Every issued answer in this group was wrong. On 32 matching familiar controls both paths issued all 32 answers with one error. Among 5,120 familiar reports the filter reduced issuance from 5,120 to 5,099, suppressing six errors and fifteen correct answers. These are descriptive checks of the frozen cost-2 reader, separate from cost selection.

The exact binomial interpretation assumes independent identically distributed pair outcomes for each fixed rule. The Bonferroni adjustment covers the eight costs only. Shared names and templates, historical inspection and earlier reader development preclude a fresh risk certificate. The split provides no guarantee for unfamiliar prose or a change of population. A prospective trial needs independent pair blocks, a locked risk target and an error budget covering all planned searches.

Method references include [Clopper–Pearson binomial inversion](https://stat.ethz.ch/R-manual/R-devel/library/stats/help/binom.test.html) and [Learn then Test](https://arxiv.org/abs/2110.01052). Replay from the repository root with the pinned research environment.

```bash
python -B tools/rbf-field/q66c_calibration.py
python -B -m pytest -q tools/rbf-field/test_q66c_calibration.py
```
