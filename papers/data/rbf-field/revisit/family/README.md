# OMN-268 · Where do family answers go missing?

[Plan before scoring](https://github.com/yubi-OS/yubiOS/commit/40d13fdbd449e59ef06a63730baa6ebbfab1b622) · [Protocol](PLAN.md) · [All outcomes](summary.json) · [Decisions](choices.json) · [Fits](models.json) · [Caption diagnostic](receiver.json) · [Mathematics](../../MATH.md) · [Data flow](../../DATAFLOW.md)

**More alternatives improved access in both directions. Selection captured a small share of that gain on sparse properties.** A separate receiver failure hid behind nearly unchanged final accuracy. In one direction, 92 selected answers were correct and 88 returned answers were correct, yet only 51 of the original 92 were preserved.

## Who saw which families?

A contains Action, Event and Organization. B contains CreativeWork, Intangible and Place. We trained two separate six-weight family scorers using [the original recovery objective](../../recovery-audit/q18/README.md), 124 references in A or 280 in B, and five term folds within each group. The held families contributed no observations to fitting the weights, normalization or fold geometries. At evaluation each scorer sees the same **six-class inventory** with 404 labeled anchors, including anchors for the held families. It scores every query before the evaluation code filters outcomes by family. The two fits use different scales and overlapping evaluation inputs. Choosing a fit from the correct label would leak the answer. We never pool the two held panels as a single deployable reader.

These are new comparisons on previously studied examples. The first-parent labels, underlying encoder and evaluation inventories are shared. The field has just one Event. The rows do not support an independent significance claim. The [Q17](../../applied/REPORT.md), [Q18](../../selection/REPORT.md) and [Q19](../../acquisition/REPORT.md) decisions stand.

## Q17 and Q18 · One observation, two menus

The pair consists of the native and lensed RBF winners. The four slots add the nearest native reference and a nine-neighbor plurality. The same logits rank both menus. Repeated answers occupy their original slots. The single-reader columns show correct selections. Repairs and harms compare four against two on the same rows.

| Fit → held panel | N | Native | Lensed | Nearest | Nine | Reachable 2 → 4 | Selected 2 → 4 | Repairs / harms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A → B properties | 143 | 89 | 85 | 94 | 91 | 90 → 116 | 88 → 92 | 9 / 5 |
| B → A properties | 77 | 37 | 22 | 42 | 49 | 37 → 54 | 35 → 38 | 3 / 0 |
| A → B definitions | 173 | 138 | 136 | 141 | 138 | 138 → 162 | 137 → 145 | 18 / 10 |
| B → A definitions | 81 | 72 | 71 | 75 | 74 | 72 → 80 | 72 → 75 | 4 / 1 |

The new slots made 26 and 17 previously unreachable property targets available. Selection recovered 9 and 3. In reverse, plurality alone recognized 49 compared with the learned selector's 38. On the 26 Organization properties, four slots contained the answer 11 times. The learned reader chose it once, whereas plurality chose it eight times. Improving geometry cannot directly remedy failure to select an available option.

## Q19 · Fixed purchases, then equal budgets

Only 159 of 220 records had context. Each queue spends 44 requests, assuming free knowledge of availability. The other 176 rows keep their original decisions, including all 61 without context. A request combines equally weighted unit vectors, then normalizes again. Fusion uses the resulting four slots. Retention lets the original four compete as well, using the greatest logit across the eight slots with originals first on ties. Cross-input logits need not be calibrated. These are **complete 220-row panels**, with each fit applied to every row so that costs match.

| Queue | Fit | Reachable after fusion / retention | Selected before → fused → retained | Fused repairs / harms | Fused net per request | Correct caption returns before → fused |
|---|---|---:|---:|---:|---:|---:|
| Combined residual | A | 176 / 182 | 137 → 143 → 139 | 8 / 2 | +6/44 | 133 → 133 |
| Combined residual | B | 176 / 182 | 131 → 136 → 135 | 6 / 1 | +5/44 | 128 → 128 |
| Small native margin | A | 173 / 176 | 137 → 139 → 139 | 6 / 4 | +2/44 | 133 → 134 |
| Small native margin | B | 173 / 176 | 131 → 136 → 136 | 10 / 5 | +5/44 | 128 → 132 |

The unmodified four slots reached 170 targets. The combined queue made 12 new answers available but displaced six old ones. Keeping both sets restored the ceiling to 182 yet lowered successful selections for both fits. On held families alone, the combined queue spent 29 requests in A → B for six net selections and 15 in B → A for one. The margin queue spent 30 and 14 for one and five. Those subset costs differ, so use the full panels for equal-budget comparisons.

Native fusion on the combined queue reproduced nine repairs and two harms. Across eight fixed permutations of those same purchased responses, every position received a different context hash. Native scored 133 against a shuffled range of 132–140. The four-slot reader scored 143 against 141–148 for fit A and 136 against 136–141 for fit B. Correct alignment offered no consistent advantage over these negative controls. Eight shuffles provide a diagnostic only.

## What actually returns?

The Q17 generated-text experiment and the six-caption transmission experiment have different inputs. In each case, a faithful return can be wrong. A correct return can arise by changing the selected answer. “Preserved” counts only correct selections that also survived. “Outside” counts accidental corrections whose correct family was absent from the original menu.

| Path | N | Selected correctly | Faithful, any truth | Preserved | Corrupted | Accidental | Outside | Correct at receiver |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Q17 generated, native | 12 | 9 | 6 | 5 | 4 | 1 | 0 | 6 |
| Q17 generated, powered | 12 | 10 | 4 | 4 | 6 | 0 | 0 | 4 |
| Caption, A → B properties | 143 | 92 | 58 | 51 | 41 | 37 | 16 | 88 |
| Caption, B → A properties | 77 | 38 | 46 | 38 | 0 | 0 | 0 | 38 |
| Caption, A → B definitions | 173 | 145 | 87 | 64 | 81 | 5 | 1 | 69 |
| Caption, B → A definitions | 81 | 75 | 80 | 75 | 0 | 0 | 0 | 75 |

The generated rows use [archived Q17 texts and re-embeddings](../../applied/) read by their matching chart. Fidelity here means preserving the original family classification, without assuming that the generator received it as an input. Unlabeled controls kept the same family on 2/3 native and 3/3 powered returns. No generated text return was measured for the 254 definitions or 220 property sets.

For the separate controlled channel, we embedded [six explicit family captions](PLAN.md) with Cloudflare Workers AI BGE-M3 CLS. A native RBF receiver interpreted the Intangible caption as CreativeWork. It recognized the other five. In A → B properties, 27 answers were unavailable, 24 available but unselected and 41 correct selections corrupted. Of the remaining 51, all were selected and delivered correctly. A further 37 incorrect choices became correct when the receiver changed the family. Sixteen of these targets were absent from the four slots. A raw receiver score can therefore exceed the number of correct answers the sender actually offered in a subgroup.

**Post-score diagnostic.** Keeping the six [caption vectors](frames.f32) and sender decisions fixed, we tried [alternative receivers](receiver.json). The powered RBF made the same substitution. Nearest and plurality recovered Intangible but changed Action to CreativeWork and Event, respectively. Each frozen four-slot selector returned all six families correctly. On the same A → B property decisions, this preserved 92 correct selections and 51 mistakes. This tests six repeated symbols. None of those additional rows is a new independent caption or evidence of general prose reconstruction. A new comparison should vary the paraphrases and reserve entire wording families before comparing receivers. No defaults changed.

## Offline verification

Use [the research environment](../../../../../.github/lean/requirements-research.txt) and the [original bank](../../width/bge-m3-bank.zip). From the repository root run

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
(cd papers/data/rbf-field/revisit/family && sha256sum --strict -c SHA256SUMS)
python -B tools/rbf-field/family_revisit.py
python -B tools/rbf-field/family_receiver.py
python -m pytest -q tools/rbf-field/tests/test_family_revisit.py
```

The [primary replay](../../../../../tools/rbf-field/family_revisit.py) recomputes both fits, choices, acquisitions, shuffles, delivery counts and cosine differences. To export separately, pass `--output` with a new directory. The [diagnostic replay](../../../../../tools/rbf-field/family_receiver.py) accepts a new JSON filename for its own `--output`. The [12-file manifest](SHA256SUMS) covers the protocol, raw captions file and primary replay outputs. The later receiver comparison is checked separately against those same inputs.

[Choices](choices.json) contains the panel and bank orders, all selected families, both generated readbacks, the six-label return map and the Cloudflare receipt. The six rows of `frames.f32` are 1,024 little-endian float32 coordinates each. Apply `channel.returned` in `channel.sent` order to recover every caption readback. Query and response indices refer to the zero-based property panel, and context indices refer to the [Q19 manifest](../../acquisition/manifest.json). Retention slots 0–3 refer to the old menu and 4–7 to the fused menu. Each slot order is native, powered, nearest, plurality. [Logits](logits.npz) holds 11,148 scores in the same six-family order.

The six cosine archives hold **929,496 float64 differences**. For each native and powered row, subtract its maximum reference cosine. In [fit](fit.npz), select terms from [models](models.json) by group and fold. Rows belong to that fold and columns to the other folds in training order. The remaining archives use the entire 404-column bank. [Field](field.npz) and [properties](properties.npz) follow panel order. [Channels](channels.npz) follows Q17 example order for the source and two generated panels and caption order for the six symbols. [Paired](paired.npz) and [shuffled](shuffle.npz) follow each request sequence. The independent inner-product check uses absolute tolerance 1e−12. Parameters and logits permit 1e−7 and 1e−6 respectively. Every selection and count must match exactly.
