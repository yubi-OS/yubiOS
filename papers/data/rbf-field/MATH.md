# Mathematics of recognition · Q1–Q24

This is a consolidated derivation of the mathematical advances in [DATAFLOW](DATAFLOW.md) and the [question audit](QUESTION-AUDIT.md). Each question pairs the operation with its test. The equations use consistent notation across experiments. The numerical results refer to the specific banks linked below. They are not universal constants. [Q25](calibration/REPORT.md) tests how well the final expected gains predict realized gains.

| Questions | What can be measured | What still requires evidence |
|---|---|---|
| [1–5](#geometry) | Curve, focus, atomic distance and chart distortion | Whether an address preserves an item or its class |
| [6–9](#structure) | Conditional hierarchy, scaling, packing and landmark responses | Whether a label or source can be recovered |
| [10–13](#generation) | Conditional generation and the return to a frozen frame | Whether new text preserves a defining fact |
| [14–17](#orientation) | Scale, sign, paired orientation and family votes | Whether the sign or vote survives a change of representation |
| [18–21](#acquisition) | Repair opportunities, spectral direction and exact stopping | Whether an invariant decision is right |
| [22–24](#recovery) | Cost, expanding the candidates and expected gain | Whether the next answer pays for itself |

## Common notation and the five papers

Use $U(v)=v/\lVert v\rVert$ for nonzero $v$. Let $x=U(e)$ for a 1,024-coordinate BGE-M3 CLS embedding, $R$ the reference set, $R_c$ its class-$c$ subset, $n_c=|R_c|$, and $F$ the held-out field. Fit frames and thresholds on references. Keep the gold field labels out of selection. The studies use separate splits, so do not add their denominators.

[Paper I](../../learned-latent-curves-2026-08-06.tex) supplies the curve and one-edit atom. Papers II–III supply the nulls and spectra. Paper IV supplies focus and packing. Paper V connects the kernel and conserved amounts. See the [papers overview](../../README.md), [source register](SOURCES.md), [RBF derivation](RBF.md) and [occupancy code](../../../tools/occupancy/). The following identities explain how those pieces meet.

**Sphere, lens and energy.** With unit pole $p=U(\sum_{r\in R}x_r)$, omit the antipode $-p$ from the chart. Define

$$
u(x)=\frac{x-(p^\top x)p}{1+p^\top x},\qquad
s=\left(\frac1{|R|}\sum_{r\in R}\lVert u(x_r)\rVert^2\right)^{-1/2},\qquad
L_s x=\frac{2su(x)+(1-s^2\lVert u(x)\rVert^2)p}{1+s^2\lVert u(x)\rVert^2}.
$$

For a finite positive power $s$, $L_{1/s}$ undoes the map using the same pole. Write $u=u(x)$ and $v=u(y)$. Direct substitution gives

$$
d_s^2=\lVert L_s x-L_s y\rVert^2
=\frac{4s^2\lVert u-v\rVert^2}{(1+s^2\lVert u\rVert^2)(1+s^2\lVert v\rVert^2)}.
$$

The local **length** factor is $s(1+\lVert u\rVert^2)/(1+s^2\lVert u\rVert^2)$. At $s=2$, scalar chart pairs $(0,1)$ and $(1,2)$ change squared chords from $2$ to $16/5$ and $2/5$ to $16/85$. The same power can hence raise or lower a kernel response. The [Ahlfors source and lens derivation](RBF.md#2-the-lensed-sphere-stage-s4) distinguish the classical sphere–plane construction from this applied transformation.

**One kernel, three readings.** For unit inputs in the chart being scored,

$$
E(x,y)=1-x^\top y=\tfrac12\lVert x-y\rVert^2,\quad
k_\gamma=e^{-\gamma\lVert x-y\rVert^2}
=e^{-2\gamma}e^{2\gamma x^\top y}=e^{-E/\tau},\qquad \gamma=1/(2\tau).
$$

This is a chordal Gaussian, proportional to a von Mises–Fisher density at fixed concentration, and a Gibbs weight. Squared geodesic angle would define a different kernel. Chart-specific bandwidth changes must be identified separately from the change of geometry.

**Amounts and multiplicity.** With class prior $\pi_c$, query amount $a_q$ and nonempty classes,

$$
Z_c(q)=\frac{\pi_c}{n_c}\sum_{r\in R_c}k_\gamma(q,r),\quad
P_c(q)=\frac{Z_c(q)}{\sum_b Z_b(q)},\quad
A_c=\sum_q a_q P_c(q),\qquad \sum_c A_c=\sum_q a_q .
$$

The last equality follows by interchanging the sums. Using $a_q=1$ allocates one observation. In the molar analogy, a count $N$ corresponds to amount $N/N_A$ and mass $(N/N_A)M$ for molar mass $M$. A mole fixes a count. Its mass depends on the substance. In this model the unit of amount is chosen explicitly. An embedding supplies no physical molar mass. Class averaging divides out raw reference multiplicity. An energy level with $g$ equal-weight states instead contributes $g\,e^{-E/\tau}$ to an unnormalized partition sum. See [OccupancyBounds](../lean/OccupancyBounds.lean).

**Null convention.** For statistic $T$ and a nondegenerate null, $z=(T-\bar T_0)/s_0$ and the project's level is $20\log_{10}|z|$ dBc. Keep the sign separately. Zero gives a negative-infinite log level and zero null variance leaves the standardization undefined. The upper empirical tail is $(1+\#\{T_b\ge T\})/(B+1)$. Reverse for smaller-is-better errors. A fixed-margin binary shuffle asks about organization. Permuting labels or evidence asks a different question about alignment or correct pairing. A dBc level is not a probability.

<a id="geometry"></a>
## Geometry

### Q1. A curve in the ambient sphere

Use reference PC1 to assign normalized addresses $t$. A kernel-weighted extrinsic mean projects back to the unit sphere,

$$
\hat x(t)=U\left(\sum_{r\in R}e^{-(t-t_r)^2/(2h^2)}x_r\right).
$$

This requires a nonzero sum and a nonconstant reference PC1. Compare held-out mean chord with a normalized rank-one reconstruction and a permutation of the addresses. In the small Schema.org bank the chords were 0.704 versus 0.712. Onto-Explorer gave 0.680 versus 0.678. Correct addresses carried signal in the larger replay, but the leading two PCs failed the 40% variance gate. A useful address need not be a sufficient code. [Curve replay](../../../tools/rbf-field/curve-audit.py) · [Results](reciprocal/geometry.json)

### Q2. Focused dimension and the zero-bit boundary

Freeze $s_{ij}=(x_i-\mu)^\top v_j$ and $b_{ij}=1[s_{ij}>\theta_j]$. Let $N_d$ count occupied length-$d$ prefixes with $N_0=1$.

$$
\Delta D_0(d)=\log_2(N_d/N_{d-1}),\quad
n^\star=\max\{d:\ \Delta D_0(j)\ge 1/2\text{ for all }1\le j\le d\}.
$$

The $V_2$ gate $2/V_2\le5$ and the kernel effective dimension $\sum_i\lambda_i/(\lambda_i+\eta)$ for operator eigenvalues $\lambda_i$ and $\eta>0$ are distinct measurements. The small banks retained six bits, the 404-reference replay eight. At zero bits all items share a cell. A continuous address can only survive if retained separately. [FocalBounds](../lean/FocalBounds.lean) · [Full-circle ladder](full-circle.json)

### Q3. Which atomic gains add?

Let $p^\star$ be the all-positive coverage row mapped through the same frame as the data. Include the identity edit. Among permissible missing-bit flips minimize post-edit chord $d'$. For $\gamma>0$,

$$
\Delta=d-d'\ge0,\qquad \Delta_k=e^{-\gamma d'^2}-e^{-\gamma d^2}\ge0.
$$

Strict monotonicity gives the same optimizing action. The per-item ledger sums. In contrast,

$$
\operatorname{MMD}^2(P,\delta_{p^\star})
=\frac{1}{n^2}\sum_{ij}k(x_i,x_j)-\frac2n\sum_i k(x_i,p^\star)+1 .
$$

Changing two items introduces a mixed difference $k(x_i',x_j')-k(x_i',x_j)-k(x_i,x_j')+k(x_i,x_j)$. At quarter bandwidth multiplier, adding individual reductions overstated the joint reduction by 51% and 48% on the two banks. [Kernel delta](RBF.md#4-the-atomic-delta-as-an-rbf-measure) · [Lean atom ledger](../lean/CurvedCorpus.lean)

### Q4. Test the map and fitted curve against labels

For distinct scored pairs define $T_k=\bar k_{\rm same}-\bar k_{\rm different}$. With squared chord, the between-minus-within distance gap is $2T_{\rm cosine}$. Recompute labels from occupied prefixes, bit classes or chart cells after each transformation. Compare both original and curve-fitted coordinates to a frozen reference vote. In the powered replay, correct prefix votes fell from 137 to 51 and Q9 pattern votes from 151 to 88 of 254. A geometric fit can discard class-specific variation. [Paired curve results](reciprocal/geometry.json) · [Term-level record](reciprocal/curve-terms.jsonl)

### Q5. Planes, PC spheres and what projection loses

For orthogonal projector $P$,

$$
k_\gamma(Px,Py)=k_\gamma(x,y)\exp\{\gamma\lVert(I-P)(x-y)\rVert^2\}.
$$

Projection can only increase this fixed-bandwidth similarity. Normalizing a PC triple to $U((s_1,s_2,s_3))$ additionally discards radius. A zero triple needs separate handling. Use the PC1–2 and PC3–4 planes and PC1–3 and PC4–6 spheres in the same native reference frame to inspect paired errors. The distinct coverage lift maps $(u,v)$ to $(2u,2v,u^2+v^2-1)/(1+u^2+v^2)$. [Chart definitions](RBF.md) · [Frozen projections](../../../tools/ontology-field/measure.py)

<a id="structure"></a>
## Structure

### Q6. Conditional hierarchy and normalized kernel placement

At depth $l$ compare children only within a parent, shuffling sibling labels there. A centered comparison to the ontology uses $H=I-\mathbf1\mathbf1^\top/n$ and the lowest-common-ancestor depth matrix $A$. Kernel alignment is $\langle HKH,HAH\rangle_F/(\lVert HKH\rVert_F\lVert HAH\rVert_F)$ when defined. For actual placement use

$$
S_c(q)=\frac{n_c^{-1}\sum_{r\in R_c}k(q,r)}
{\sqrt{n_c^{-2}\sum_{r,t\in R_c}k(r,t)}} .
$$

This is cosine to a kernel mean for $k(q,q)=1$. Normalization corrects for class mean length and can change the winner. With stopping depth supplied, the normalized powered rule recovered 159/254 full paths versus 150 for the native centroid and 80 for raw powered means. Independent depth prediction remains open. [Placement](reciprocal/placement.json) · [Protocol](PLACEMENT-PROTOCOL.md)

### Q7. Scale and the Einstein gate

Estimate dimension from $N(\epsilon)\propto\epsilon^{-D}$, walk dimension from $\mathbb E[d(X_t,X_0)^2]\propto t^{2/d_w}$ and spectral dimension from heat trace $\operatorname{tr}(e^{-tL})\propto t^{-d_s/2}$ in compatible windows. The proposed relation is $d_s=2D/d_w$. On the gasket, $D=\log3/\log2$, $d_w=\log5/\log2$ and $d_s=2\log3/\log5$. The embedding graphs lacked a defensible matched window. The family spectral-spread tail was 0.93. The eight raster runs gave two consistent, four inconsistent and two insufficient verdicts, all low confidence. [Graph controls](GRAPH-SCALING.md) · [Local image oracle](reciprocal/LOCAL-ORACLE.md)

### Q8. Packing and nesting

At $\epsilon_j=1.4(0.9)^j$, $0\le j<16$, retain the next reference in fixed order when its distance from every center is at least $\epsilon_j$. This gives a maximal packing in that order. Fit the slope of $\log N$ versus $\log(1/\epsilon)$ where $1<N<|R|$. Assign each item to its closest center. Nesting is the fraction of occupied finer reference cells whose members all share one coarse cell. Slopes were 2.84 native and 1.32 powered. Better nesting coexisted with this decrease. [Packing ladder](../../../tools/rbf-field/packing.mjs) · [Measurements](live-schema-packing-2026-11-30.json)

### Q9. Keep the pattern, label and source distinct

Farthest-first landmarks satisfy $z_{m+1}=\arg\max_{x\in R}\min_{j\le m}d(x,z_j)$. A pattern is the pair of nearest-landmark indices at 16 and 64. The profile is $(k(x,z_j))_{j=1}^{64}$. Its nearest reference can differ from the ambient one. Of 254 held-out definitions, powered votes got 151 right, while the profile recovered the exact nearest reference for 134. There were 217 powered patterns over all 658 items. Exact lookup requires the source ID and index. Retain the source label separately from the reference vote and record abstentions. [Readout](READOUT.md) · [Catalogue](post-lens-patterns.jsonl)
