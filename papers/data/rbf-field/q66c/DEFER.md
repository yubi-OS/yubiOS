# Learning when to defer on Q66c

**The joint count reader and rejector delivered 3,853 complete facts.** A matched count reader without the rejector delivered 3,860. A binary switch trained on full returns delivered 3,948, just one more than frozen Q66c. None of these comparisons warrants changing Q65e.

These are retrospective development results on 5,120 previously examined reports. The [aggregate](defer.json) separates the original switch training set, the trial used for cross-fitting here and the archived primary preservation check. The [earlier audit](SWITCH.md) fitted binary controls on the original count annotations. The new comparison uses full return receipts from the trial as a second training target.

## Denominators

Both studies assign an unordered participant pair to one of five folds by the same deterministic rule. In the original set the event count comes from the ridge fit on the other four folds. In the trial the upstream models are frozen. Every new reader and switch is fitted on the other four trial folds, including any feature normalization. No held-out outcome enters its own decision. Names and sentence structures recur, and upstream model training overlaps earlier panels.

| Original fold | Reports | Missing route | Agree right | Agree wrong | Repair | Harm | Both wrong on disagreement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1,405 | 4 | 924 | 34 | 427 | 16 | 0 |
| 1 | 1,830 | 1 | 1,118 | 77 | 595 | 39 | 0 |
| 2 | 1,182 | 0 | 710 | 24 | 423 | 25 | 0 |
| 3 | 1,227 | 0 | 809 | 31 | 362 | 25 | 0 |
| 4 | 1,108 | 0 | 679 | 37 | 371 | 20 | 1 |
| Total | 6,752 | 5 | 4,240 | 203 | 2,178 | 125 | 1 |

The trial had 3,558 correct count agreements, 187 shared wrong counts and 1,375 disagreements. On disagreements the event menu would repair 1,187 counts and spoil 116. The other 72 missed both ways. For full returns the same rows contain 979 repairs, 92 harms and **304 shared errors**. The difference matters when using count correctness as a proxy for complete delivery. The aggregate records the trial return classes per fold in the order both wrong, repair, harm, both right.

## Policies

- The two binary controls use the same 15 comparison features. They fit decisive disagreements only and charge two units for harm and one for missed repair. One uses count outcomes and the other uses full returned facts. A tie keeps Q65e.
- The joint reader receives both ten-way count score vectors and those 15 features. On every training report it predicts the true count class $y$ and can defer to the original Q65e count $m$. For the eleven-way softmax $p$, [Mozannar and Sontag (2020), equation 6](https://proceedings.mlr.press/v119/mozannar20b/mozannar20b.pdf#page=4) gives the per-example loss

$$
L=-\log p_y-\mathbf{1}\{m=y\}\log p_{\bot}.
$$

A correct expert adds a second log term. Each row contributes its full target mass. The matched reader drops the defer logit and its term. Both linear heads take 240 gradient steps with standardized features clipped at five in magnitude, slope penalty $0.025\lVert W\rVert_F^2/2$ and unpenalized intercepts. The expert wins a logit tie. Equal count logits use the first maximum.

The learner can name ten counts, but the comparison permits only the original and event menus. Unsupported predictions fall back to Q65e. No new candidates are purchased or reranked. The joint reader deferred 2,339 times and produced 63 additional unsupported predictions. The matched reader produced 103 unsupported predictions. Before restricting to available menus their count totals were 4,724 and 4,730 respectively. No policy abstains from returning an answer on the controlled panel. Deferral hands the choice to the original reader.

## Outcomes

Each row uses the same 5,120 reports and frozen 29-position menu receipts. Wrong overrides include any wrong result after replacement, even a shared error. Harms count only newly spoiled full returns relative to Q65e.

| Policy | Switches | Count correct | Wrong count overrides | Selected | Passive | Full returns | Wrong return overrides | Repairs / harms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original Q65e | 0 | 3,674 | 0 | 3,030 | 3,024 | 3,030 | 0 | 0 / 0 |
| Always replace | 1,375 | 4,745 | 188 | 3,917 | 3,909 | 3,917 | 396 | 979 / 92 |
| Frozen Q66c | 1,268 | 4,777 | 92 | 3,947 | 3,939 | 3,947 | 297 | 971 / 54 |
| Binary on counts | 1,186 | 4,784 | 38 | 3,950 | 3,942 | 3,950 | 238 | 948 / 28 |
| Binary on full returns | 1,184 | 4,780 | 39 | 3,948 | 3,940 | 3,948 | 237 | 947 / 29 |
| Matched count reader | 1,102 | 4,693 | 42 | 3,860 | 3,854 | 3,860 | 241 | 861 / 31 |
| Joint reader and rejector | 1,092 | 4,685 | 41 | 3,853 | 3,847 | 3,853 | 239 | 853 / 30 |

Against frozen Q66c, the full-return binary switch recovered 25 answers and spoiled 24. The joint policy recovered 32 and spoiled 126. The narrow binary gains need fresh confirmation. The policies saw different supervision from frozen Q66c, and this comparison cannot establish a general advantage for any loss.

## Primary preservation and limits

The two allowed counts agree and are correct on all 1,627 routed primary examples out of 1,632. This makes every constrained menu identical to the baseline there. Replaying the original paired lower percentiles preserved all 16 checks across two families, four comparisons and two outcomes. This structural result does not test a changed primary menu or an unconstrained ten-way reader. Primary data contributed to the upstream ridge. Inventory filtering, undated preservation and open vocabulary were outside this comparison.

## Replay

[Public tests](../../../../tools/rbf-field/test_q66c_defer.py) check target mass, tie handling, unavailable counts, fold isolation, denominators and all primary bounds. [Numerical replay](../../../../tools/rbf-field/q66c_defer.py) needs authorized local directories in the original event-fit order. Only aggregate diagnostics are emitted by `--write`. The default verifies the saved results.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m pytest -q tools/rbf-field/test_q66c_defer.py
python -B tools/rbf-field/q66c_defer.py "$observations" "$weights" "$earlier" "$archive"
```
