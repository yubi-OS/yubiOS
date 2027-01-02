# Q21 · Which all-ones pole helps recognition?

**A signed pole lets us stop checking fields once every possible completion yields the same decision.** On 159 primary and 172 nested Schema.org subjects we used 840 of 1,324 checks, saving 36.6% while reproducing all 331 directional decisions. Of the 261 decisions reached before four checks, 101 were wrong. The bound certifies agreement with a frozen rule. It cannot certify the class label.

[Plan](PLAN.md) · [Replay](../../../../tools/rbf-field/POLE.md) · [Measurements](results.json) · [Fresh prompts](prompts.json) · [Cloudflare receipt](receipt.json) · [Q20 controls](../direction/REPORT.md)

## Why the domain of the ones matters

| Prior use in yubiOS | Meaning and limit |
|---|---|
| [Paper I](../../../learned-latent-curves-2026-08-06.tex#L156) and the [unified paper](../../../curved-corpus-unified-2026-08-22-v2.tex#L70) | All declared coverage primitives satisfied. The ideal row and observations travel through the same PCA and stereographic map. An atom simulates one missing primitive. |
| [RSI descent](../../../../tools/rsi-descent/README.md) and [Lean](../../lean/CurvedCorpus.lean#L111) | The RSI tool appends the ideal and can refit. Keeping the identity action available ensures a nonnegative chosen improvement. The proof does not require every edit to help. In the [historical patch](../../rsi-patch-recursive-self-improvement-2026-08-06/README.md) all seven candidates tied. |
| [Point-to-point map](../../../../refs/point-to-point-latent-map-2026-09-06.md#L52), [mapping tool](../../../../tools/injective-mapping/README.md#L112) and [papers overview](../../../README.md#L64) | Pole distance, shell, position and interpolation are different observables. A projected location can represent many records. |
| [Spectral defocus](../../../../tools/spectral-defocus/README.md#L156) and [phonon dispersion](../../../../tools/phonon-dispersion/phonon.py#L98) | The old corpus had 795 occurrences of one all-positive profile. Smoothing values leaves the coincident positions intact. A constant function over *all vertices* is instead the Laplacian zero mode. A point mass at one vertex has nonzero Walsh coefficients at every degree. |
| [S7 placement](../../../../tools/rbf-field/core.mjs#L341) and [RBF derivation](../RBF.md) | S7 freezes the reference frame and maps the ideal through it. A strictly decreasing radial kernel preserves the closest flip. It cannot distinguish a projection tie. |

For binary features $b$ with $k$ positives, the unit sign vector $(2b-1)/\sqrt d$ has squared chord $4(1-k/d)$ to $\mathbf1/\sqrt d$. This counts positives. In the sign convention with ideal $+1$, every Walsh character evaluates to $+1$ there. Summing a degree shell without class coefficients discards which bits supplied the evidence. Q20 keeps signed alignment. Its eight PCA sign bits are distinct from the 16 structural answers below.

Keep two masks. $K_j=1$ means the field group was checked, even if absent. $b_j$ gives presence only where known. The all-ones $K$ means all checks are resolved. A record with every group present is a different target. Mixing job, financial and artistic properties is not a sensible goal for every record.

## S7 · What the projected coverage pole sees

We ran the existing JavaScript placement on the 16 presence bits. Fit on the 159 primary rows only, freeze means, population standard deviations, top two axes and radial scale, then lift all 172 nested rows and the ideal. This is a retrospective geometry diagnostic. No nested answer was used to fit the axes, and this map never supplies answers to the classifier.

The ideal landed at **(0.714, 0.592, −0.374)** on the unit sphere. Two PCs retained **33.18%** of standardized reference variance. The nested records had 32 distinct profiles, 74 with no matching keys and none with all 16. Among the 32 subjects with two positive groups, chords spanned **0.499 to 1.614** despite identical counts.

| Hypothetical addition of one absent group | Count |
|---|---:|
| Closer | 1,439 |
| Farther | 981 |
| Tied within $10^{-10}$ | 172 |
| Total | 2,592 |

Every subject had at least one closer move. Yet 37.8% of all possible additions increased distance. All ties came from `participants`, constant zero in the fitting sample. A new value on a direction with zero retained loading is invisible here. No simulated edit was treated as a fact.

## S4 · Should we point the embedding lens at ones?

For a unit 1,024-coordinate vector $x$, height against literal ones is $32\,\mathrm{mean}(x)$. A coordinate sign change preserves all native inner products but changes this reading if we reset the pole to ones after the change. The cosine between the normalized 404-reference mean and literal ones was **−0.0319**. They are nearly orthogonal.

We retained the native shortlist, native initial log ratio, reference PCA axes, Q20 temperature rule, and directional weighting. In the powered chart we changed the axis. RMS scaling sets mean squared reference radius in the scaled tangent plane to one. The matched arm preserves the reference-mean power. Entries are primary / nested counts.

| Axis and power | Correct, original probes | Changed question sets vs mean | Changed predictions vs mean | Correct, fresh probes |
|---|---:|---:|---:|---:|
| Mean, 2.42423 | 87 / 108 | 0 / 0 | 0 / 0 | 93 / 113 |
| Ones, RMS 0.97758 | 88 / 109 | 103 / 118 | 6 / 2 | 93 / 113 |
| Ones, matched 2.42423 | 87 / 107 | 79 / 98 | 2 / 4 | 92 / 114 |

The two middle columns use original probes. The RMS arm nearly removes the magnification. Its one extra hit per cohort disappears at matched power. With that same power, 32 seeded random sign axes gave **84–90 / 106–110** correct. Those ranges are a basis sensitivity check, separate from Q20's shuffled-answer null. The matched all-ones results sit within both ranges. Keep the reference-mean default.

We embedded [16 rephrased questions](prompts.json) directly using Cloudflare Workers AI `@cf/baai/bge-m3` with CLS pooling. Only the question vectors changed. The original 404 reference and 331 subject vectors and field rules were reused. The rephrasing moved the mean-axis count more than the pole change. This sensitivity check combines wording and possible service drift. It supplies no new ontology or labels.

## S11 · Equal class amounts

In an exploratory follow-up, map conserved Gibbs occupancies $p$ to the unit vector $\sqrt p$. Equal occupancy is now exactly $\mathbf1/\sqrt C$. Height $h=\sum_c\sqrt{p_c}/\sqrt C$ gives squared chord $2-2h$ and is invariant to class order. Two peaked distributions favoring opposite classes can have the same height.

We tested high $h$ as a warning of an initial recognition error. [Ranking AUC](occupancy.json) is the fraction of error–correct pairs where the error ranks higher, with half credit for ties. Native height scored **0.481 / 0.412**, powered height **0.453 / 0.506** and the simpler negative initial margin **0.529 / 0.640**. No reliable error warning emerged from closeness to uniform. No threshold was tuned.

## Q20 → Q21 · A pole with a decision meaning

Keep Q20's pair A and B, prior $D_0=\log_2(s_B/s_A)$ from the native normalized RBF scores and signed weights $w_j$ from the Gibbs tangent and Fourier contrasts. Freeze the panel before revealing fields. Its full score is $D=D_0+\sum_jw_j b_j$. Choose B if $D>0$, otherwise A.

Orient a bit toward B by setting $a_j=b_j$ for positive weights and $a_j=1-b_j$ for negative weights. Drop zero weights from the geometry. For $W=\sum_j|w_j|>0$ let

$$
u_j=\sqrt{|w_j|/W},\qquad z_j=(2a_j-1)u_j,\qquad
D_{\max}=D_0+\sum_{w_j>0}w_j.
$$

Both $u$ and $z$ have norm one. The weighted image of all oriented ones is $u$. Every coordinate facing away from it adds $4|w_j|/W$ to squared chord, so

$$
D=D_{\max}-\frac W4\lVert z-u\rVert^2.
$$

Swapping the two candidates negates the prior and fixed-panel weights. The two endpoint roles exchange. This is a signed score symmetry, with a separate tie convention. It makes no claim that the lens performs inversion. If $W=0$ the prior decides.

For observed contribution plus prior $s$, and unknown indices $U$, the exact score range has endpoints

$$
L=s+\sum_{j\in U}\min(0,w_j),\qquad
H=s+\sum_{j\in U}\max(0,w_j).
$$

Those extremes are attained by orienting all remaining bits against or toward B in the binary cube. Further constraints on feasible answers can only shrink the range. Stop for B if $L>0$ or A if $H\le0$. The implementation keeps ambiguous near-zero partial sums open for floating-point safety. It uses Q20's strict positive test on completion. Each answer shrinks the width by exactly $|w_j|$ regardless of its value. Largest absolute weight first minimizes remaining width at any fixed number of equal-cost checks. This does not prove minimal expected stopping time.

**N008** began with Intangible ahead of CreativeWork. Media present, publication absent and financial absent left **[0.0857, 0.1702]**. Either service answer yields CreativeWork, the recorded label. **N002** was already fixed to Intangible before asking anything. The actual label was CreativeWork. These examples separate a decision certificate from recognition.

## Cost at unchanged decisions

| Panel | Correct | Always ask | Stop in panel order | Stop by absolute weight | Saved |
|---|---:|---:|---:|---:|---:|
| Directional four | 87 / 108 | 636 / 688 | 545 / 579 | 414 / 426 | 222 / 262 |
| Common four | 83 / 110 | 636 / 688 | 386 / 394 | 339 / 351 | 297 / 337 |
| All 16 | 94 / 117 | 2,544 / 2,752 | 1,851 / 2,059 | 1,398 / 1,553 | 1,146 / 1,199 |

The common panel is financial, publication, media and premises. All panels use record-specific weights. Only the question set is fixed in the common condition. Q20 input order is ascending selected weight. With fresh phrasing the directional panel used 423 / 454 checks and the common panel 341 / 353. The full 16 used 1,385 / 1,628. No stopped result changed across either wording, any of the three axes or any of the three panels.

[Tests](../../../../tools/rbf-field/check-pole.py) also enumerated all $331\times2\times16=10{,}592$ binary completions on the two original four-question panels, both orders. They verify the weighted chord identity, bounds and decisions. Random axes were tested for recognition only.

**Operational conclusion.** Give the reviewer the next unresolved field or an invariant panel decision. Record the remaining interval and leave unanswered values unknown. If a wrong decision is already locked, revisiting the shortlist, prior or available evidence is necessary. The common panel was cheaper on both sets and more accurate on nested subjects. These observations do not establish a personalized advantage. Counts assume one unit per group checked, with no human latency measurement. The two banks share a release, some source blocks and no Action gold examples. An independent ontology with a preregistered fixed comparator and measured acquisition costs is still needed.
