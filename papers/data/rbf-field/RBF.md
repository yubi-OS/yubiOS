# Where an RBF kernel belongs in the data flow, and the mathematics at each stage

Stage letters refer to [DATAFLOW.md](DATAFLOW.md). Live numbers come from [live-schema-2026-11-30.json](live-schema-2026-11-30.json) (S), [live-onto-explorer-2026-11-30.json](live-onto-explorer-2026-11-30.json) (O) and [live-schema-hierarchy-2026-11-30.json](live-schema-hierarchy-2026-11-30.json) (H). The code is [`tools/rbf-field/core.mjs`](../../../tools/rbf-field/core.mjs).

Throughout, $k_\gamma(x,y)=\exp(-\gamma\lVert x-y\rVert^2)$ is the Gaussian RBF, $\sigma^2=1/(2\gamma)$ its bandwidth, and every embedding is unit-normalized, $x\in S^{D-1}$, $D=1024$.

## 1. The ambient sphere (stages S1–S2)

**Identity 1 (RBF = von Mises–Fisher = Paper V's Gibbs weight).** On the unit sphere $\lVert x-y\rVert^2=2-2x^\top y$, so

$$k_\gamma(x,y)=e^{-2\gamma}\,e^{\kappa\,x^\top y},\qquad \kappa=2\gamma .$$

Paper V scores a query with $e^{-E(q,r)/\tau}$ and $E=1-q^\top r=\lVert q-r\rVert^2/2$. That weight is exactly $k_\gamma$ with $\gamma=1/(2\tau)$. At the paper's $\tau=0.05$ the kernel has $\gamma=10$, $\kappa=20$ and chord bandwidth $\sigma=0.224$. The Gibbs score

$$s_c(q)=\frac{\pi_c}{n_c}\sum_{r\in R_c}k_\gamma(q,r)=\pi_c\,\langle\varphi(q),\mu_c\rangle_{\mathcal H},\qquad \mu_c=\frac1{n_c}\sum_{r\in R_c}\varphi(r),$$

is the class's kernel mean embedding evaluated at the query, a Parzen classifier. **The program already uses an RBF kernel at stage S11.** It was not named as one, and its bandwidth was set by hand. The score is unnormalized: it grows with $\lVert\mu_c\rVert_{\mathcal H}$, so tight classes win regardless of the query. In held-out placement on the Schema.org hierarchy, normalizing the linear-kernel mean (the centroid cosine) raised level-2 accuracy from 82 to 163 of 222 ([DATAFLOW.md](DATAFLOW.md), question 6). The normalized form $\overline k(q,R_c)/\sqrt{\overline k(R_c,R_c)}$ is the RKHS centroid cosine.

**Positive definiteness.** $k_\gamma$ restricted to any subset of $\mathbb R^D$ is positive definite for every $\gamma>0$, so the chordal RBF is a valid kernel on the sphere. The *geodesic* Gaussian $e^{-\gamma\theta^2}$, $\theta=\arccos x^\top y$, is not: it is positive definite for all $\gamma$ only on flat spaces, while the geodesic Laplacian $e^{-\gamma\theta}$ stays positive definite on spheres ([Feragen, Lauze & Hauberg, CVPR 2015](https://arxiv.org/abs/1411.0296)). **Use the chordal form** (or the geodesic Laplacian). Never use a Gaussian in arc length.

**Why the RBF and the cosine kernel gave the same verdicts here.** Expanding the exponential,

$$e^{\kappa x^\top y}=\sum_{\ell\ge0}\frac{\kappa^\ell}{\ell!}(x^\top y)^\ell ,$$

so the RBF is a positive mixture of polynomial kernels in the cosine. The median heuristic on references gave $\gamma=0.506$ (S) and $0.576$ (O), so $\kappa\approx1.0$–$1.2$. At that $\kappa$ the series is nearly affine in the cosine over the cosine range the data occupy. Rank statistics are identical for every $\gamma$, because $k_\gamma$ is a monotone function of distance. Measured: the PR #340 family endpoint has $z=12.09$ (cosine) against $12.17$–$12.72$ (RBF at ×¼, ×1 and ×4 of the median $\gamma$) (S). The RBF departs from the cosine only when $\kappa$ is large: ×16 and Paper V's $\kappa=20$ score lower ($z=7.16$ and $5.71$).

**Spectrum (Funk–Hecke).** For the uniform measure on $S^{d-1}$ a zonal kernel acts on degree-$\ell$ harmonics by a scalar $\lambda_\ell$. For the vMF kernel $\lambda_\ell\propto I_{\ell+\nu}(\kappa)$ with $\nu=(d-2)/2$. On $S^2$ this gives $\lambda_\ell/\lambda_0=i_\ell(\kappa)/i_0(\kappa)$ (modified spherical Bessel functions). For fixed degree $\ell$ and large $\kappa$,

$$\frac{i_\ell(\kappa)}{i_0(\kappa)}\approx e^{-\ell(\ell+1)/(2\kappa)} ,$$

where the right-hand side is the heat-kernel factor $e^{-\ell(\ell+1)t}$ of the papers README (F9) at $t=1/(2\kappa)=1/(4\gamma)$. This matches the first-order term in $1/\kappa$. The table compares the exact vMF ratios from `scipy.special.spherical_in` with this approximation in order of degree $\ell=1,2,3$.

| $\kappa$ on $S^2$ | $i_\ell/i_0$ | $e^{-\ell(\ell+1)/(2\kappa)}$ |
|---|---|---|
| 0.46722 | 0.15352, 0.014257, 0.00094831 | 0.11762, 0.0016271, 0.0000026474 |
| 1 | 0.313, 0.0609, 0.00856 | 0.368, 0.0498, 0.00248 |
| 8 | 0.875, 0.672, 0.455 | 0.883, 0.687, 0.472 |
| 20 | 0.950, 0.858, 0.736 | 0.951, 0.861, 0.741 |
| 200 | 0.995, 0.985, 0.970 | 0.995, 0.985, 0.970 |

At the tabulated concentrations 8, 20 and 200, the heat approximation has less than 4% relative error through degree 3. At the native Schema.org PCA-sphere bandwidth in §3, even the degree-one ratio $i_1/i_0=\coth\kappa-1/\kappa$ differs from $e^{-1/\kappa}$ by about 23% of its exact value. The vMF de-atomization sweep in `tools/spectral-defocus` and the heat-time sweep of gap G3 are comparable only in the large-$\kappa$, low-degree regime.

For small $\kappa$ at fixed degree, the leading term of the vMF ratio is $(\kappa/2)^\ell\Gamma(\nu+1)/\Gamma(\nu+\ell+1)$. On $S^{1023}$ under the uniform measure, the degree-one ratio is $I_{512}(\kappa)/I_{511}(\kappa)\approx\kappa/1024$. At $\kappa=1$ it is $9.8\times10^{-4}$ (computed with `mpmath`). This describes the kernel under uniform sampling. The corpus occupies a small cap.

**Bandwidth policy.** Freeze $\gamma$ on reference pairs with the median heuristic, $\gamma_{\rm med}=1/(2\,\mathrm{median}\lVert x-y\rVert^2)$. Test a fixed grid ×{¼, 1, 4, 16}. Adjust for multiplicity with the maximum standardized statistic over the grid, in the spirit of aggregated MMD tests (Schrab et al., "MMD Aggregated Two-Sample Test", JMLR 2023). Paper V's τ adjustment (multiply τ by the ratio of median reference energies) is the median heuristic applied to a fixed initial τ.

## 2. The lensed sphere (stage S4)

Ahlfors constructs stereographic projection between the unit sphere and the extended complex plane and gives the spherical chord distance in plane coordinates (eq. 28). Paper V uses the same construction in higher dimension. Its chart takes values in the tangent vector space $p^\perp$. The point $-p$ projects to infinity. The lens scales each finite chart vector by $s$ and lifts it back to the unit sphere. Substitution into the chord formula below gives the distance used by the powered RBF. [Ahlfors, *Complex Analysis*, 3rd ed., Ch. 1, §2.4, pp. 19–20](https://mccuan.math.gatech.edu/courses/6321/lars-ahlfors-complex-analysis-third-edition-mcgraw-hill-science_engineering_math-1979.pdf#page=34) · [Paper V, “Curvature, scale and resolution”](../../conserved-occupancy-2026-11-25.tex)

The ambient lens of Paper V is $L_s=\sigma_p^{-1}\circ(s\,\cdot)\circ\sigma_p$, with $\sigma_p(x)=w(x)=(x-(p^\top x)p)/(1+p^\top x)$. Because $\sigma_p^{-1}(u)=\big(2u+(1-\lVert u\rVert^2)p\big)/(1+\lVert u\rVert^2)$, the chord between lensed points is

$$\lVert L_sx-L_sy\rVert^2=\frac{4s^2\lVert w(x)-w(y)\rVert^2}{\big(1+s^2\lVert w(x)\rVert^2\big)\big(1+s^2\lVert w(y)\rVert^2\big)} .$$

At $s=1$ this reduces to $\lVert x-y\rVert^2$. On the PR #340 bank both forms hold to $1.3\times10^{-15}$.

**Consequence.** $k_\gamma(L_sx,L_sy)$ is a pull-back kernel, so it is positive definite. It is also **non-stationary**. For nearby pairs the squared chord is multiplied by $f(x)=\big(s(1+\lVert w\rVert^2)/(1+s^2\lVert w\rVert^2)\big)^2$. On the PR #340 bank ($s=2.482$), $f$ ranges from 1.39 to 2.91 (median 2.17). The lens is a position-dependent bandwidth, so no single rescaling of $\gamma$ (or of Paper V's τ) can make the native and powered kernels comparable. That is the kernel form of Paper V's scale-matched correction (#339).

Live, the lens raised the separation of sub-families within a family (depth 2 within depth 1, ×4) from $z=8.15$ to $10.29$ (S). It raised Onto-Explorer vocabulary separation from $z=25.8$ to $40.6$, and vocabulary separation among concept members from $1.47$ to $3.89$ (O). The lens amplifies vocabulary register more than it amplifies shared meaning: concept-group separation moved only from $10.2$ to $11.5$.

## 3. PCA planes and PCA spheres (stage S5)

**Plane.** With $P$ the orthogonal projector onto the top-$n$ reference axes,

$$k_\gamma(Px,Py)=k_\gamma(x,y)\,\exp\!\big(\gamma\lVert(I-P)(x-y)\rVert^2\big)\ \ge\ k_\gamma(x,y).$$

Projection inflates every similarity by exactly the discarded residual. Chart fidelity is measured as the centered alignment between each chart's RBF Gram matrix and the ambient one, at matched multiplier. On PC1–2 it was 0.64, 0.63, 0.51 and 0.41 for ×¼ to ×16 (S), and 0.55, 0.53, 0.41 and 0.34 (O). Projection loses fine-scale structure first. Each chart needs its own frozen $\gamma$: the median $\gamma$ on PC1–2 is 3.95 (S) against 0.51 ambient.

**Sphere.** Normalizing the PC1–3 triple discards the radius, and the RBF on the result is the vMF kernel on $S^2$. The spherical harmonics diagonalize both the vMF and heat operators under uniform measure, but the two spectra differ. On the [native Schema.org PC1–3 sphere](live-schema-2026-11-30.json), `median_heuristic_gamma` gives $\gamma=0.23361$ at the ×1 setting, hence $\kappa=0.46722$. Use the vMF ratios in §1 here. The heat approximation understates the degree-two ratio by nearly a factor of nine. The stereographic placement of the point map (PCA-2, then lift at power $s$) obeys the chord formula of §2 with $w$ replaced by the plane coordinates.

**Recommendation.** Compute kernels in the ambient space, and use planes and spheres as displays whose fidelity is reported at the working bandwidth. Kernel PCA is the natural RBF replacement for the linear frame. At the median bandwidth on these banks it would nearly reproduce linear PCA (§1), so it is not recommended until it passes its own admission test.

## 4. The atomic delta as an RBF measure (stage S7)

Paper I's atom flips one missing primitive and takes the flip that minimizes the chord $d$ to the ideal pole $p^\star$; $\Delta=d_{\rm pre}-d_{\rm post}\ge0$ (Lemma 1, `CurvedCorpus.lean` §1).

**Pole kernel delta.** Define $\Delta_k=k_\gamma(p_{\rm post},p^\star)-k_\gamma(p_{\rm pre},p^\star)$. Because $k_\gamma$ is strictly decreasing in $d$, $\arg\max\Delta_k=\arg\min d_{\rm post}$: the selected action does not change, $\Delta_k\ge0$, and Theorem 1's linear composition carries over unchanged, since each term depends on one file. Live, the kernel argmax equalled the chordal argmin for 48/48 (S) and 80/80 (O) field items at every bandwidth, with minimum $\Delta_k=0$. What the kernel adds is **saturation**. To first order $\Delta_k\approx\gamma\,k_\gamma(p,p^\star)\,(d_{\rm pre}^2-d_{\rm post}^2)$, so a step counts in proportion to how close the item already is to the pole, and $\gamma$ sets the zone of influence. The feature-space size of a step is $\lVert\varphi(p_{\rm post})-\varphi(p_{\rm pre})\rVert^2=2-2k_\gamma(p_{\rm pre},p_{\rm post})\le2$.

**Distributional delta (MMD).** To measure the corpus rather than one item, take

$$\mathrm{MMD}^2(P,\delta_{p^\star})=\frac1{n^2}\sum_{a,b}k(x_a,x_b)-\frac2n\sum_a k(x_a,p^\star)+1 .$$

When a set $S$ of items moves together, the joint reduction differs from the sum of single-item reductions by

$$-\frac2{n^2}\sum_{\{i,j\}\subseteq S}\Big[k(x_i',x_j')-k(x_i',x_j)-k(x_i,x_j')+k(x_i,x_j)\Big],$$

a second difference over pairs. The pole term is linear and contributes no interaction. **Linear composition fails for the distributional delta.** Live, the sum of single reductions overstated the joint reduction: 0.0450 against 0.0299 at ×¼ (S), and 0.0704 against 0.0474 (O). Every interaction was negative at every bandwidth. Use $\Delta_k$ (or $\Delta$) for the additive ledger. Use MMD only as a corpus-level readout recomputed jointly.

**On the binary cube.** For $x,y\in\{0,1\}^d$, $\lVert x-y\rVert^2=d_H(x,y)$, so Paper V's Hamming kernel $r^{d_H}=e^{-d_H/\tau}$ *is* the Gaussian RBF with $\gamma=1/\tau$. Its Walsh spectrum $\big((1-r)/(1+r)\big)^{|S|}$ (Paper V eq. walsh, `OccupancyBounds.lean` `cube_class_score`) is the RBF's exact eigen-decomposition on the cube. With the all-ones pole, $\Delta_k=r^{m-1}-r^m$ for any flip of an item with $m$ zeros: every flip ties on the cube, which is why the program breaks ties on the $S^2$ placement.

## 5. Classes and hierarchy (stages S8–S10)

**Kernel group statistic.** $T_k=\overline{k}_{\rm within}-\overline{k}_{\rm between}$ over the pairs scored, with the label-shuffle null. With $k=-\lVert x-y\rVert^2$ it is PR #340's gap. On the unit sphere that gap equals $2T$ for the cosine kernel (0.11729 = 2 × 0.058645, S). **The squared-distance gap compares first moments only.** For any group sizes,

$$\text{gap}=\underbrace{\tfrac1{B}\sum_{a<b}n_an_b\lVert\mu_a-\mu_b\rVert^2}_{\text{centroid term}}+\underbrace{\tfrac1B\sum_{a<b}(n_bS_a+n_aS_b)-\tfrac1W\sum_c n_cS_c}_{\text{dispersion term}},\qquad S_c=\sum_{i\in c}\lVert x_i-\mu_c\rVert^2 ,$$

with $B$ between pairs and $W$ within pairs. For equal sizes $n$ and $C$ groups the dispersion term is $-\tfrac{2}{Cn(n-1)}\sum_cS_c$. Live: gap 0.11729 = 0.22259 (centroids) − 0.10530 (dispersion) (S). A squared-distance kernel is not characteristic, so two families with equal means and different shapes are invisible to it. Gaussian RBFs are characteristic, so properly formed population MMD distinguishes distributions. That property does not transfer to this pooled, one-sided statistic: group sizes weight within- and between-label similarities differently. Here the result is a test for excess within-group similarity under the specified label shuffle, not an omnibus test for distributional inequality (Gretton et al., "A Kernel Two-Sample Test", JMLR 2012; [Sejdinovic et al., Ann. Statist. 41:2263, 2013](https://doi.org/10.1214/13-AOS1140)).

**Hierarchy resolution.** Labels at depth $L$ are shuffled only within their depth-$(L-1)$ parent, and only pairs that share that parent are scored. The test therefore asks whether the embedding resolves the next level of the ontology *beyond* the level above it. The resolution depth is the deepest level that passes after max-adjustment. On the 96-item sample (S) the resolved depth was 2: depth 3 had only 8 within-parent pairs. On all 658 eligible Schema.org 30.1 types (H, [live-schema-hierarchy-2026-11-30.json](live-schema-hierarchy-2026-11-30.json)), depth 3 within depth 2 has 507 within-parent pairs and is resolved ($z=15.1$ cosine, $15.8$ RBF ×4, $16.6$ lensed RBF ×4, adjusted $p=0.002$). Depth 4 is not resolved on 20 pairs ($z\le1.8$, adjusted $p\ge0.074$). **The resolved hierarchy depth is 3**, and it survives removing the 242 definitions that name an ancestor. At depth 2 the RBF and the lens add the most: $z=7.7$ (cosine), $13.5$ (RBF ×4), $40.6$ (lensed RBF ×4).

**Self-ordered trees.** Average linkage on an RBF Gram matrix gives a bandwidth-dependent tree. Its cophenetic similarity (the level at which two items first share a cluster) can be compared with the ontology's LCA depth by a Pearson correlation over pairs, under an item-permutation null within root families. On H the lensed RBF ×4 tree reaches $r=0.248$ within root families, against $0.164$ for the native RBF ×4 tree, $0.126$ for the cosine tree and $0.099$ for the deployed focal prefix tree (all at the permutation floor). Because the RBF sharpens local neighbourhoods and the lens dilates them, the kernel tree recognizes sub-family structure that the variance-ordered prefix code does not.

**Hierarchy alignment.** The centered alignment between $K$ and the ontology's lowest-common-ancestor depth matrix, under an item-relabelling null, was 0.615 (cosine) and peaked at 0.648 at ×4 (S; $z\approx30$), and 0.453 at ×1 (O). The bandwidth that maximizes alignment is a candidate "resolution scale" for the hierarchy. It must be chosen on references and tested on held-out items before it enters a map.

**Effective dimension.** Zhang's $D_\gamma(\lambda)=\sum_i\mu_i/(\mu_i+\lambda)$ on the reference kernel operator is a continuous focal dimension. At ×1, $\lambda=10^{-2}$: 19.9 against 21.9 under a column-shuffle null (S), and 24.1 against 27.3 (O). The reported $z$ values are very large only because 19 null draws have tiny spread. Read the difference in dimensions: about 2 (S) and 3 (O) fewer effective dimensions than independent coordinates would give. Like Paper IV's $\hat r$, it is a dimension readout, not a structure readout.

## 6. A curve on the hypersphere (stage S6)

Paper I fits a Fourier curve $\gamma(t)=C\phi(t)$ in ambient $\mathbb R^D$, and PR #340 fits a degree-3 harmonic ridge curve on the PC1–3 sphere. Neither constrains the curve to $S^{D-1}$. The RBF gives a direct construction, an extrinsic Nadaraya–Watson curve with $t$ from reference PC1:

$$\gamma_h(t)=\frac{\sum_{r}e^{-(t-t_r)^2/2h^2}x_r}{\big\lVert\sum_{r}e^{-(t-t_r)^2/2h^2}x_r\big\rVert}\in S^{D-1}.$$

Held-out mean chord residuals: mean direction 0.741, rank-1 PCA geodesic 0.712, kernel curve 0.704 at $h=0.1$ (S); 0.700, 0.678 and 0.680 (O). The kernel curve gains at most 0.008 over the geodesic. On these banks the one-dimensional ordering carries little curved structure beyond PC1, and the residual is dominated by the other dimensions. These residuals are descriptive; a curve does not enter a map without an admission null. Paper I's flat curve with learned frequencies is itself a random-Fourier-feature approximation of a stationary kernel in $t$ (Rahimi & Recht 2007, bundle key `rahimi2007random`; Bochner's theorem). With frequencies drawn from $\mathcal N(0,(2\pi h)^{-2})$ its ridge solve approximates Gaussian kernel ridge regression of bandwidth $h$.

## Summary: where the RBF goes

| Stage | RBF role | Status after this PR |
|---|---|---|
| S1–S2 ambient | Frozen median-heuristic Gram matrix on references; Paper V's Gibbs weight is this kernel at γ = 1/(2τ) | Measured live |
| S3 focus | Effective dimension $D_\gamma(\lambda)$ beside $n^\star$ | Measured live, dimension readout only |
| S4 lens | Pull-back kernel; report its position-dependent dilation | Formula verified to 1e-15 |
| S5 charts | Per-chart frozen γ; alignment with the ambient kernel as chart fidelity | Measured live |
| S6 curve | Extrinsic kernel curve on $S^{D-1}$ | Measured live, descriptive |
| S7 atom | $\Delta_k$ for the additive ledger; MMD for joint corpus moves | Equivalence and non-composition measured live |
| S8–S10 classes and hierarchy | Characteristic-kernel group test, conditional depth-by-depth resolution, LCA alignment, RBF average-linkage tree as the self-ordered hierarchy | Measured live; resolved depth 3 of 5 |
| S9 spectra | vMF approaches the heat spectrum at $t=1/(2\kappa)$ for fixed degree and large $\kappa$. The Hamming kernel equals the RBF on the cube. | Spherical approximation and exact cube identity |

## Lens limits and reference-only controls

In the chart $u=(x-hp)/(1+h)$, $h=p^\top x$, dilation by $s$ multiplies local lengths by $s(1+\|u\|^2)/(1+s^2\|u\|^2)$. The metric multiplier is its square. For $s\ne1$ the unit-scale latitude is $h=(s-1)/(s+1)$. This is a local length statement. A scalar lens cannot distinguish azimuths at the same latitude. Test anisotropy by replacing $u$ with $\sqrt\lambda(\Sigma+\lambda I)^{-1/2}u$ and matching the reference RMS radius before lifting. Null directions retain unit gain before matching. As regularization increases this approaches the matched scalar map. The supervised comparison projects onto the span of ridge within-scatter inverse times centered class means. For vocabulary alignment subtract each reference source mean, add the global mean and renormalize before lensing. Leave unseen sources unchanged.

On the unit sphere the degree-one to degree-zero eigenvalue ratio at concentration one is $I_{512}(1)/I_{511}(1)\simeq0.00097656$. Multiplicity and the input coefficients still determine energy. This ratio alone cannot establish total harmonic mass or justify deleting vector coordinates. See the [integrated derivations](MATH.md#integrated-revision--geometry-to-readback).
