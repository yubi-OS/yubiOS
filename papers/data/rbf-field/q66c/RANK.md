# OMN-251 · Can a shared low-rank fit improve number binding?

**The tested coupling made count predictions worse.** On the 5,120 controlled Q66c reports, joint rank eight made 109 more count errors than event-only rank eight and 521 more than unrestricted ridge. Requiring agreement with the joint fit before replacing a count lost 138 complete returns against the reduced-feature switch. Keep the frozen Q66c record and Q65e default unchanged. This is retrospective development on previously scored data.

## What changed in the regression?

The [switch audit](SWITCH.md) verifies that the unrestricted ten-output fit agrees with the first ten columns of the twenty-output fit. Five additional comparison features enter a separate switch. Removing those features and refitting the switch changed 3,947 delivered facts to 3,949. Those two net gains came from nine repairs and seven harms, with no advantage when a harm costs twice a repair.

Here we allow the nuisance targets to change the event coefficients themselves. We fixed the slope rank at eight for both controls before scoring. This removes one direction from the maximum nine-dimensional centered space of ten mutually exclusive event counts. The joint fit gives both ten-column target blocks equal weight. Nuisance columns are all zero for missing or out-of-range incidental numbers.

Following [Mukherjee and Zhu (2011)](https://doi.org/10.1002/sam.10138), center the training design and outputs, and let $B$ denote the unrestricted ridge slopes. The augmented design stacks the centered inputs and a scaled identity. Its fitted matrix has the following right Gram matrix.

$$
G=(X_c B)^\top (X_c B) + 0.03 B^\top B.
$$

Let $V$ contain the eight leading orthonormal eigenvectors of $G$. The rank-constrained slopes, prediction and objective are

$$
B_8=B V V^\top,\qquad
\hat y=\bar y+(x-\bar x)B_8,
$$

$$
\min_{\mathrm{rank}(A)\le 8}
\left(\lVert Y_c-X_c A\rVert_F^2 + 0.03\lVert A\rVert_F^2\right).
$$

Projection of the augmented least-squares fit minimizes the additional squared residual by retaining its leading right singular directions. The intercept stays unpenalized. In the joint fit the event-to-nuisance block of the projector has Frobenius norm 0.8035321. That block mixes the two output groups directly. Its norm across five training folds ranged from 0.7653460 to 0.8175902.

## Count and delivery results

Each of 6,752 training observations was predicted once outside its unordered participant-pair fold. Means, coefficients and projectors used only the other four folds. Final models refit on the training population before reading trial outcomes. The older components and earlier training sources can share participants with the trial. These data do not test completely novel vocabulary or independent human labels.

| Raw count reader | Out-of-fold errors / 6,752 | Trial errors / 5,120 | Trial repairs / harms vs unrestricted |
| --- | ---: | ---: | ---: |
| Unrestricted event | 329 | 375 | 0 / 0 |
| Event rank eight | 914 | 787 | 44 / 456 |
| Joint rank eight | 1,005 | 896 | 82 / 603 |

Raw readers can suggest counts for which no delivered caption was recorded. For a fully observable downstream comparison, both rank controls can veto a change. They use the same unrestricted event proposal and the same ten-feature switch. Replace the native count only if the switch approves **and** the auxiliary count equals the unrestricted event count. All disagreements keep the native menu. This measures a veto policy. Direct deployment of arbitrary low-rank proposals remains unevaluated.

| Policy | Changes | Count errors | Offered | Selected | Passive | Returned | Repairs / harms | Net at 2× harm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Native | 0 | 1,446 | 3,674 | 3,030 | 3,024 | 3,030 | 0 / 0 | 0 |
| Q66c | 1,268 | 343 | 4,777 | 3,947 | 3,939 | 3,947 | 971 / 54 | 863 |
| Ten-feature switch | 1,275 | 340 | 4,780 | 3,949 | 3,941 | 3,949 | 975 / 56 | 863 |
| Event veto | 1,093 | 484 | 4,636 | 3,827 | 3,819 | 3,827 | 840 / 43 | 754 |
| Joint veto | 1,079 | 486 | 4,634 | 3,811 | 3,803 | 3,811 | 821 / 40 | 741 |

Repairs and harms compare complete returns against keeping the native count. The joint veto avoided 16 harms relative to the ten-feature switch but forfeited 154 repairs. Each policy selects one 29-position menu per input, or 148,480 first-pass slots. The veto adds a count calculation on the same input without buying another caption. The passive sender is a separate diagnostic. Neither veto changed any of the 1,627 routed primary archive counts among 1,632 rows. The archive contributed to training and already had no changes under the ten-feature switch. That preservation follows from the veto design.

## Reproduce

[rank.json](rank.json) contains the fold summaries, count predictions in report order, switch indices and outcome counts. The [public recount](../../../../tools/rbf-field/q66c_rank.py) checks both original menus and both frozen switches against their archived decisions, then reconstructs the veto actions and deliveries. The [tests](../../../../tools/rbf-field/test_q66c_rank.py) also check the augmented loss, held-out rows, intercept, coupling and invalid inputs using small designs.

```sh
python tools/rbf-field/q66c_rank.py
python -m pytest -q tools/rbf-field/test_q66c_rank.py
```

Refitting the projections, reproducing raw predictions and checking archive preservation require the same four authorized input directories as the [switch audit](SWITCH.md). This numerical replay verifies the result by default. Add `--write` only to regenerate the derived receipt.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python tools/rbf-field/q66c_rank.py "$observations" "$weights" "$earlier" "$archive"
```
