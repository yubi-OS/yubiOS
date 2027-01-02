# Does a second verb score preserve correct predicates?

**It repaired 109 complete returns and spoiled 32 relative to the wide reader.** On 5,120 Q66c reports that is a net gain of 77. The prefix winner alone still returned three more facts with fewer paid slots. Doubling the loss on correct teacher examples left every final decision unchanged. This retrospective comparison gives no reason to promote a new reader.

## Matched comparisons

The [replay](../../../../tools/rbf-field/q66c_predicate.py) takes two finalists from the same 29-element event menu. The frozen teacher is Q65e applied to the full menu. The challenger is Q65e on its nine-element prefix. We compare only when the verbs differ, keeping the teacher on ties. Restricting the choice to these finalists preserves measured return receipts. It cannot rescue a third candidate.

Both new heads use the same 3,072 older Q66b reports. There are 233 different-verb pairs where exactly one finalist has all six correct fields. The prefix alone is right on 93 and the teacher alone on 140. A pairwise logistic loss predicts whether the prefix should replace the teacher. The second head adds the same hard-label loss again when the teacher was correct, a hard-target variant of [positive-congruent training](https://arxiv.org/abs/2011.09161). No evaluation labels enter either fit. Earlier fitted components share names and other features with this panel.

Inputs are the signed finalist gap, first-versus-second predicate gap and its absolute value, each finalist's difference from the best cosine, the gap between best prefix and extension, indicators for position 6 in the prefix and position 13 or higher in the teacher, actor disagreement and each polarity. Differences discard the common cosine origin. Standardize on the decisive training rows, clip to five, take 300 steps of size 0.2 with slope penalty 0.05 and leave the intercept unpenalized. A positive margin chooses the prefix. Both challengers require 148,480 first-pass slots on the controlled panel and both Q65e scores. Each adds an eleven-feature linear comparison on 220 verb disagreements. A prefix-only policy costs 46,080 slots.

| Policy | Direct | Passive | Full | Verb | Each role | Polarity | Draft background / 256 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wide teacher | 3,947 | 3,939 | 3,947 | 4,704 | 4,634 | 5,115 | 187 |
| Prefix reference | 4,027 | 4,019 | 4,027 | 4,783 | 4,632 | 5,119 | 163 |
| Pairwise margin | 4,024 | 4,016 | 4,024 | 4,778 | 4,633 | 5,115 | 166 |
| Teacher-weighted margin | 4,024 | 4,016 | 4,024 | 4,778 | 4,633 | 5,115 | 166 |

All four returned the right count 4,777 times and item 5,120 times. The two challengers changed the same 173 controlled choices and seven probe choices. Against the wide teacher, each gained 43 positive and 34 denied facts. The gain by alphabetical actor order was 37 forward and 40 reversed. In contrast, the background-draft subset lost 21 complete returns. The historical paired lower percentile for 77/5,120 is +0.0195 percentage points. Previous inspection and the additional method comparisons preclude a confirmatory interpretation.

Eight of 160 vocabulary probes lacked a route. For all four policies, 31/32 familiar controls succeeded and every verb-only substitution returned a wrong in-vocabulary answer (32/32). These are unfiltered outputs. The reader cannot name an unrepresented predicate. We used no source text or token vectors to score the finalists. The [served encoder](ENCODER.md) supplied no token representations for a late-interaction arm.

The [receipt](predicate.json) includes zero-based changed indices relative to the wide winner in concatenated trial and probe order. Each group is [reports, full returns issued, correct]. Groups overlap. Reconstruct the exact decisions with the [menu and cosine order](trial/README.md#cosine-differences) and [older differences](../q66b/offer-differences.npz). Use the pinned research environment from the repository root.

```sh
python -B tools/rbf-field/q66c_predicate.py
python -B -m pytest -q tools/rbf-field/test_q66c_predicate.py
```
