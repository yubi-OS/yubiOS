# Q27 · Can we tell where the class moves and whether it helps?

**Destination forecasts were useful. The added geometric and spectral measurements did not reliably identify better moves.** The most restrictive limit was which classes a single answer could reach. Of 151 initial errors, only 48 had any recorded skill answer that would select the correct class.

[Plan](PLAN.md) · [Mathematics](../MATH.md#transitions) · [Sources and changes](LICENSE.md) · [Forecast lock](queues.json) · [Results](results.json) · [Post-plan bounds](bounds.json) · [Offline tool](../../../../tools/rbf-field/TRANSITION.md)

## Design and limits

The [protocol](https://github.com/yubi-OS/yubiOS/commit/f5cb1a5dfd167ff64b7053eb62cc0fd2abe8f72e) preceded fitting. The [model, digests and queues](https://github.com/yubi-OS/yubiOS/commit/752c79ad99a14f7d464610ff24aa7b8e9403de59) preceded scoring. Q26's title labels and activity results were known. The primary test introduces 35 skill ratings per title from the [pinned O*NET 27.0 workbook](https://github.com/hannahgtsui/Project-Econ-326/blob/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel/Skills.xlsx). We reused the previous title split. This is a new evidence panel on familiar subjects. The 41-activity replay is retrospective and correlated.

Cloudflare Workers AI returned 76 BGE-M3 CLS field vectors, all 1,024 coordinates, in [manifest order](receipt.json). The 872 archived title vectors remain fixed. No occupation codes or ratings were submitted. For each of 430 held-out titles, each question is tried from the same free decision. A yes means importance at least 3. This measures the behavior of a classifier on occupational metadata. No individual worker is evaluated.

Fit only on 442 references from disjoint five-digit prefixes. Use the Q26 native RBF class similarities raised to power 20, Laplace-smoothed class answer rates and a Bayesian update. The destination is the largest updated class mass. For each answer sum its probability into the corresponding destination. Each title–field pair contributes one unit, including unchanged winners. The resulting row depends on title and field. A matrix pooled over titles cannot replace a state-dependent update.

## Predicting the destination

| Panel | Title–field pairs | Expected changes | Actual changes | Destination Brier | Always stay | Empirical |
|---|---:|---:|---:|---:|---:|---:|
| Skills | 15,050 | 835.43 | 818 | .04813 | .10870 | .10661 |
| Activities | 17,630 | 1,130.75 | 1,164 | .06251 | .13205 | .12862 |

The multiclass Brier loss sums squared errors across all 22 destinations then averages over pairs. Lower is better. The empirical baseline counts destinations for each field and starting group in four out-of-fold reference predictions, falling back to staying for unseen starting groups. These scores measure prediction of the updater's winner before disclosure. They do not establish the winner's correctness. The diagonal includes stays. The interactive report uses log intensity and mutes the diagonal to expose less frequent moves.

## Recognizing a repair

Among 818 skill-induced switches, 327 repaired recognition, 186 harmed it and 305 moved between wrong labels. The 632 initially wrong switches came from 86 titles in 60 prefix groups. The comparison asks whether the new class is correct given that a switch occurred and the old class was wrong. This last condition is defined from gold only at evaluation. The reader never receives it.

For a switch, the direct probabilities are the updated masses of the new class, old class and all remaining classes. The fitted corrections add two logits to the direct log odds relative to the remaining classes. Training uses 786 observed skill switches from 150 reference titles in four held-out folds, with total weight one per contributing title. Use weighted standardization, unpenalized intercepts and slope penalty 10. Base inputs are old and new prior masses, branch probability, both updated masses, updated entropy and log odds change.

The two-chart correction adds signed tangent alignment and relative title support, class and posterior-mean chords, and ten spectral contrasts per chart. These compare the two class means using title and signed field probes on Walsh degrees 1–3 and the degree-three angular kernels of PC1–3 and PC4–6. The negative sign assigned to a no answer is a modeling assumption. The native decision rule stays fixed. Only the predictors used to evaluate a switch differ.

| Predictor | Skills Brier ↓ | Skills AUC ↑ | Activities Brier ↓ |
|---|---:|---:|---:|
| Direct posterior | .21991 | .716 | .24533 |
| Base correction | .25355 | .725 | .24454 |
| Full correction | .24954 | .674 | .25398 |
| Without direction | .24821 | .671 | .25318 |
| Without magnitude | .25257 | .684 | .24392 |
| Without spectral contrasts | .25162 | .701 | .25733 |
| Native features | .25024 | .715 | .24841 |
| Powered features | .25000 | .669 | .24569 |

For each switch use repair probability divided by the combined probability of repair and wrong-to-wrong. Average squared error within title before averaging titles. AUC pools switches for descriptive ranking only. Base minus full loss was +.00401 (95% group bootstrap interval −.01385 to +.02161, one-sided group sign p = .3331). Direct minus full was −.02963 (−.09250 to +.02648, p = .8421). The plan required improvement against both. Neither contrast passed and no individual block earned credit. On all switches including harms, the three-outcome Brier loss was .74011 for full and .66143 for direct. The full model forecast 198.4 repairs across the observed skill switches, far below the 327 observed.

## A practical allocation test

Keep Q24's highest positive-gain skill per title. There were 213 eligible records. Each order bought 106 answers. The free classification was correct on 279 of the 430 titles.

| Order | Repairs | Harms | Wrong to wrong | Correct | Correct with guard |
|---|---:|---:|---:|---:|---:|
| Full expected net | 22 | 7 | 13 | 294 | 294 |
| Raw Q24 gain | 22 | 8 | 21 | 293 | 295 |
| Mutual information | 18 | 8 | 17 | 289 | 290 |

The guard retains the old winner unless estimated repair exceeds harm on the observed branch. For raw ordering it blocked one repair, three harms and five wrong-to-wrong moves. The full order beat random eligible selection (+15 versus +8.43 net, p = .0230) and shuffled answer profiles (109 correct among eligible versus 84.72 on average, p = .0001). Paired comparisons with raw (p = .5011) and information (p = .1143) were inconclusive. The activity replay reached 294 for full, 298 for raw and 289 for information. The Q26 best-field replay reproduced the original 33 repairs, 19 harms and 27 wrong-to-wrong switches at full eligible coverage.

These are secondary tests. Sign tests flip whole prefix-group differences and assume symmetric paired contrasts. Bootstrap intervals resample groups. The eligible controls assume exchangeability of rows and preserve each donor's profile. Randomization uses 9,999 seeded draws with plus-one tails. Secondary comparisons are unadjusted. Keep review advisory.

## Post-plan diagnosis · what can one answer reach?

A title has one true class. For a fixed title, every question that sends it to the same destination has the same correctness outcome. The 818 skill switches collapse to 168 distinct title–destination pairs. Across titles, 36 had only repairs, 38 only wrong-to-wrong changes, 45 only harms, and just **12** exhibited both repair and wrong-to-wrong. This limits direct comparisons of alternative destinations within a title.

For example, Chief Executives started in group 13. A yes for Learning Strategies moved it to the correct group 11. A yes for Operations Analysis moved it to 27. Both were recorded answers to distinct first questions. Six skills reached 11. Counting those as six independently recovered occupations would overstate coverage.

| Initially wrong titles | Skills | Activities |
|---|---:|---:|
| No answer branch can select the true class | 84 | 80 |
| A branch could select it, but the recorded answers do not | 19 | 18 |
| At least one recorded answer repairs it | 48 | 53 |
| Maximum correct with hindsight, including 279 initially correct | 327 | 332 |

The ceiling allows any single field, perfect hindsight and leaving a title alone. It does not apply to combinations of answers, new fields or a changed classifier. A useful next comparison is how often two recorded answers reach a true class that neither answer could select alone.
