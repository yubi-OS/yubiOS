# Q66c count switch audit

This is retrospective development on [the frozen trial](trial/README.md). Q65e remains the default. [Aggregate results](switch-audit.json) cover 5,120 controlled reports, 80 for each of 64 participant pairs. Each policy picks one of two recorded 29-offer menus, then uses its recorded wide winner, passive sender and full return. No new caption, ranking or cosine comparison enters this analysis. The separate vocabulary probes are outside this table.

## What can the nuisance target change?

With the same centering and ridge penalty 0.03, write the target as event counts and incidental numbers. The two blocks share a left multiplier.

$$
A=(X_c^\top X_c+0.03I)^{-1}X_c^\top,\qquad
A[Y_c\;N_c]=[AY_c\;AN_c].
$$

The intercept separates in the same way. Across the full fit and five participant-pair folds, the largest absolute coefficient difference between ten count outputs alone and the first ten of twenty was below $2.1\times10^{-15}$ on this run. The nuisance predictions can affect the switch through five additional comparison features. Removing these features requires refitting the switch.

## Which examples teach the switch?

Of 6,752 training observations, 6,747 took the event route. Count estimates disagreed on 2,304. Only the new ridge estimates are out of fold. Earlier readers stay frozen.

| Held-out fold | Both wrong | New count alone right | Old count alone right |
| --- | ---: | ---: | ---: |
| 0 | 0 | 427 | 16 |
| 1 | 0 | 595 | 39 |
| 2 | 0 | 423 | 25 |
| 3 | 0 | 362 | 25 |
| 4 | 1 | 371 | 20 |
| Total | 1 | 2,178 | 125 |

One example cannot support a reliable separate estimate of double misses. On the trial, 1,375 count disagreements contained 1,187 repairs, 116 harms and **72 double misses**. Their share rose from 1/2,304 to 72/1,375. The three-class rule replaces when the estimated chance of repair exceeds twice the estimated chance of harm. Excluding double misses in the population would divide both sides by the same nonzero probability of a decisive case.

The binary alternative omits that single neutral row before standardization and fits on 2,303 examples. A repair receives weight one and a harm receives weight two, normalized to unit total. We fit two logits by 240 weighted cross-entropy steps with slope penalty $0.025\lVert W\rVert_F^2/2$, clipped standardized inputs and an unpenalized intercept. Switch only if the replacement logit wins. Charging twice again at inference would double-count the cost. This post-hoc fit optimizes a count surrogate. No joint classifier or calibrated risk guarantee follows.

## What changes downstream?

The number of correct counts equaled complete candidate availability for each policy. Repairs and harms in the final column compare full returns with keeping the old count.

| Count policy | Replaced | Count | Selected | Passive | Returned | Repairs / harms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Never | 0 | 3,674 | 3,030 | 3,024 | 3,030 | 0 / 0 |
| Always on disagreement | 1,375 | 4,745 | 3,917 | 3,909 | 3,917 | 979 / 92 |
| Q66c | 1,268 | 4,777 | 3,947 | 3,939 | 3,947 | 971 / 54 |
| Three classes without nuisance | 1,275 | 4,780 | 3,949 | 3,941 | 3,949 | 975 / 56 |
| Weighted binary | 1,268 | 4,777 | 3,947 | 3,939 | 3,947 | 972 / 55 |
| Weighted binary without nuisance | 1,273 | 4,779 | 3,949 | 3,941 | 3,949 | 975 / 56 |

Relative to Q66c, the binary switch changed four actions, repairing one return and harming one. Both reduced-feature fits repaired nine returns and harmed seven, improving eight pairs and hurting six. The small net gain hides extra harms. Relative to never replacing, return repairs minus twice return harms were 863 for Q66c, 862 for weighted binary and 863 for either reduced fit. These data give no cost advantage over Q66c.

None of the six policies changed an archived count on the 1,627 routed primary examples. Those examples contributed to the fit. This check cannot establish independent preservation or generalization to new participants.

## Reproduce

The [public tests](../../../../tools/rbf-field/test_q66c_switch_audit.py) recount four frozen policies from public decisions and test the binary rule on synthetic features. Recomputing the binary choices and ridge comparisons requires authorized local inputs. Supply the four directories in the same order as the original event fit. The [audit](../../../../tools/rbf-field/q66c_switch_audit.py) checks the saved aggregate by default and bounds roundoff separately. The optional `--write` saves only the aggregate.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m pytest -q tools/rbf-field/test_q66c_switch_audit.py
python -B tools/rbf-field/q66c_switch_audit.py "$observations" "$weights" "$earlier" "$archive"
```
