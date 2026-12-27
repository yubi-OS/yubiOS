# SSM (Small Semantic Model) · Mathematics of recognition · Q1–Q58

**[Q1–Q44 and foundations](MATH-Q1-Q44.md)** · **[Q45–Q58](#q45)** · [Data flow](DATAFLOW.md)

[Q58 · Joint bindings and premise verification](#q58) · [DATAFLOW](DATAFLOW.md#q58) · [Results and replay](q58/README.md) · [Source tests](q58/challenge.json)

[Q57 · Signed gain and scoped inference](#q57) · [DATAFLOW](DATAFLOW.md#q57) · [Results and replay](q57/README.md) · [Source tests](q57/ledger.json)

[Q56 validation · Direction, mention order and mutual exclusion](#q56-validation) · [DATAFLOW](DATAFLOW.md#q56-validation) · [Results](q56v/results.json) · [Pair tests](q56v/pairs.json)

[Q56 · Ranking directed facts](#q56) · [DATAFLOW](DATAFLOW.md#q56) · [Results](q56/results.json) · [Direction pairs](q56/pair-results.json)

[Q55 · Directed events from one vector](#q55) · [DATAFLOW](DATAFLOW.md#q55) · [Results](q55/replication-results.json) · [Open English](q55/regression.json)

[Q54 · Missing evidence and two-way transport](#q54) · [DATAFLOW](DATAFLOW.md#q54) · [Results](q54/results.json) · [Codec](q54/transport.json) · [Decoder feedback](#q54-feedback)

[Q53 · Passage inference and generalization](#q53) · [DATAFLOW](DATAFLOW.md#q53) · [Results](q53/results.json) · [Fresh evaluation](q53/followup-results.json)

[Q52 · Verified direction and readback](#q52) · [DATAFLOW](DATAFLOW.md#q52) · [Q51b](#q51b) · [Q51](#q51) · [Results](q52/acceptance.json)

[Q50 validation · Receiver losses](#readback) · [DATAFLOW](DATAFLOW.md#readback) · [Results](readback/results.json) · [Protocol](readback/protocol.json)

[Q50 validation · Distinct directions](#coverage) · [DATAFLOW](DATAFLOW.md#coverage) · [Results](coverage/results.json) · [Protocol](coverage/protocol.json)

[Q50 · Relative orientation](#q50) · [DATAFLOW](DATAFLOW.md#q50) · [Results](q50/results.json) · [Protocol](q50/protocol.json)

[Q49 validation · Other projective axes](#axis) · [Results](axis/results.json) · [Protocol](axis/protocol.json)

[Q49 · Axis, orientation and magnitude](#q49) · [S0–S15 results](DATAFLOW.md#q49)

[Q48 validation · Mention order on fresh events](#order) · [Results](order/results.json) · [Protocol](order/protocol.json)

[Q48 · Directed roles across mention order and voice](#q48) · [Results](q48/results.json) · [Protocol](q48/protocol.json)

[Independent validation of Q47 nearest-key readback](#nearest) · [Report](nearest/REPORT.md)

[Q47 · One wording for both directions](#q47) · [Report](q47/REPORT.md) · [Replay](../../../tools/rbf-field/Q47.md)

[Independent validation of Q46 passive wording](#passive) · [Report](passive/REPORT.md)

[Q46 · Preserving both directions](#q46) · [Report](survival/REPORT.md) · [Replay](../../../tools/rbf-field/Q46.md)

[Seven entropy measurements across S0–S15](#entropy) · [Q46 plan](entropy/Q46.md)

[Q45 · Paid verification and the receiver ceiling](#q45) · [Results](verification/REPORT.md)

<a id="signed-products-and-semantic-direction"></a>[Signed products and semantic direction](MATH-Q1-Q44.md#signed-products-and-semantic-direction) tests the information retained by Walsh signs, reciprocal frames and tensor lifts. [Results](phase/REPORT.md)

See also <a id="group-actions-and-semantic-transport"></a>[Group actions and semantic transport](MATH-Q1-Q44.md#group-actions-and-semantic-transport) for the unnumbered study and its [measurements](symmetry/REPORT.md).

This is a consolidated derivation of the mathematical advances in [DATAFLOW](DATAFLOW.md) and the [question audit](QUESTION-AUDIT.md). Each question pairs the operation with its test. The equations use consistent notation across experiments. The numerical results refer to the specific banks linked below. They are not universal constants. [Q25](calibration/REPORT.md) and [Q26](repair/REPORT.md) compare expected and realized gains. Extend this record with each new numbered question, including the derivation, conditions, empirical limits and replay links.

<a id="common-notation-and-the-five-papers"></a>[Notation and the five papers](MATH-Q1-Q44.md#common-notation-and-the-five-papers) · <a id="how-to-read-a-claim"></a>[Reading a claim](MATH-Q1-Q44.md#how-to-read-a-claim) · <a id="fusion-on-the-class-sphere"></a>[Class sphere fusion](MATH-Q1-Q44.md#fusion-on-the-class-sphere) · <a id="minimum-cost-with-paired-answers"></a>[Paired answers](MATH-Q1-Q44.md#minimum-cost-with-paired-answers) · <a id="integrated-revision--geometry-to-readback"></a>[Geometry to readback](MATH-Q1-Q44.md#integrated-revision--geometry-to-readback) · <a id="semantic-reconstruction-revision"></a>[Semantic reconstruction](MATH-Q1-Q44.md#semantic-reconstruction-revision)

| Questions | What can be measured | What still requires evidence |
|---|---|---|
| <a id="geometry"></a>[1–5](MATH-Q1-Q44.md#geometry) | Curve, focus, atomic distance and chart distortion | Whether an address preserves an item or its class |
| <a id="structure"></a>[6–9](MATH-Q1-Q44.md#structure) | Conditional hierarchy, scaling, packing and landmark responses | Whether a label or source can be recovered |
| <a id="generation"></a>[10–13](MATH-Q1-Q44.md#generation) | Conditional generation and the return to a frozen frame | Whether new text preserves a defining fact |
| <a id="orientation"></a>[14–17](MATH-Q1-Q44.md#orientation) | Scale, sign, paired orientation and family votes | Whether the sign or vote survives a change of representation |
| <a id="acquisition"></a>[18–21](MATH-Q1-Q44.md#acquisition) | Repair opportunities, spectral direction and exact stopping | Whether an invariant decision is right |
| <a id="recovery"></a>[22–24](MATH-Q1-Q44.md#recovery) | Cost, expanding the candidates and expected gain | Whether the next answer pays for itself |
| <a id="calibration"></a>[25–26](MATH-Q1-Q44.md#calibration) | Expected gain, repairs, harms and the cost of a change | Whether the order is better at fixed cost |
| <a id="transitions"></a>[27](MATH-Q1-Q44.md#transitions) | Destination law and one-answer ceiling | Whether class movement repairs recognition |
| <a id="reachability"></a>[28](MATH-Q1-Q44.md#reachability) | Minimum answer sets and signed interaction degrees | Whether the highest-ranked set improves net recognition |
| <a id="adaptive-stopping"></a>[29](MATH-Q1-Q44.md#adaptive-stopping) | Value of buying another answer | Whether deeper planning improves realized utility |
| <a id="conditional-fusion"></a>[30](MATH-Q1-Q44.md#conditional-fusion) | Conditional fusion and contingent purchases | Whether geometric averaging improves utility |
| <a id="switch-trust"></a>[31](MATH-Q1-Q44.md#switch-trust) | Forecast disagreement and switch risk | Whether accepting a change avoids harm |
| <a id="learning-which-evidence-to-keep"></a>[32](MATH-Q1-Q44.md#learning-which-evidence-to-keep) | Acquisition and subset retention | Which evidence will improve the final vote |
| <a id="directed-allocation"></a>[33](MATH-Q1-Q44.md#directed-allocation) | Partial progress toward a challenger | Whether a smaller deficit leads to recovery |
| <a id="pairwise-discrimination"></a>[34](MATH-Q1-Q44.md#pairwise-discrimination) | Signed comparisons within a frozen shortlist | Whether the preferred group is correct and attainable |
| <a id="forecasting-attainment"></a>[35](MATH-Q1-Q44.md#forecasting-attainment) | Forecast a new winning subset before purchase | Whether attainable gains survive the final vote |
| <a id="preserving-earlier-votes"></a>[36](MATH-Q1-Q44.md#preserving-earlier-votes) | Compare earlier winners using retained subsets | Whether avoided switches protect correct final decisions |
| <a id="switch-reliability"></a>[36b](MATH-Q1-Q44.md#switch-reliability) | Directly compare the probability of repair and harm | Whether evidence predicts switch quality beyond context |
| <a id="quaternary-ratings"></a>[37](MATH-Q1-Q44.md#quaternary-ratings) | Test measured Importance and Level with coupled class features | Whether the extra channel pays for its own measurement |
| <a id="rating-geometry"></a>[38](MATH-Q1-Q44.md#rating-geometry) | Learn field projections, cut points and resolution on references | Whether a richer alphabet improves verified votes at fixed cost |
| <a id="persistent-decoding"></a>[39](MATH-Q1-Q44.md#persistent-decoding) | Compare evolving prefixes, fixed attention memory and parallel masked outputs | Source faithfulness, reciprocal orientation and measured CPU cost |
| <a id="verified-evidence"></a>[40](MATH-Q1-Q44.md#verified-evidence) | Verify supplied facts and compare signed returns under reversal | Whether the decoder can infer missing roles and recover true orientation |
| <a id="semantic-roles"></a>[41](MATH-Q1-Q44.md#semantic-roles) | Learn action and actor with even and odd projections | Whether roles transfer when syntax changes or evidence is withheld |
| <a id="corroboration"></a>[42](MATH-Q1-Q44.md#corroboration) | Price contingent purchases and test minimum paid witnesses | Whether source agreement warrants excluding a rival |
| <a id="formation"></a>[43](MATH-Q1-Q44.md#formation) | Distinguish concentration, signed growth, finite gain and role accessibility | Whether intervention beats direct inference on new observations |
| <a id="transport"></a>[44](MATH-Q1-Q44.md#transport) | Separate transport through decoder layers from survival through text | Whether the intervention beats matched wording on new actions and receivers |
| [45](#q45) | Price directed claims and separate availability, orientation and readback | Whether the learned ranking delivers more verified relationships at equal cost |
| [46](#q46) | Separate delivery from wording selection | Whether a gain survives comparison with fixed passive wording |
| [47](#q47) | Separate shared failures, swaps and selection effects | Whether receiver choice transfers across grammar |
| [48](#q48) | Cross voice and actor position, then [replicate the order contrast](#order) | Whether an isolated receiver can correct order bias |
| [49 · results](#q49) | Test axis alignment, signed orientation and magnitude separately | 462/1,600 complete pairs versus 535 for the scalar lens. The shared axis often followed name order. |

<a id="q45"></a>

## Q45. Which claim should SSM verify?

[Experiment](verification/REPORT.md) · [Stage map](DATAFLOW.md#q45) · [Fit and decisions](../../../tools/rbf-field/q45_policy.py) · [Replay](../../../tools/rbf-field/Q45.md)

### Three sources of uncertainty

A query has a single expected directed triple <i>Y</i>. Write <i>B</i> for a visible dictionary closed under reversal and <i>e</i>(<i>c</i>) for the unordered participants and verb of claim <i>c</i>. The involution $`c\mapsto\bar c`$ exchanges actor and patient. Given the observation and bank, the chain rule gives, for $`c\in B`$,

```math
\begin{gathered}
\Pr(Y=c)=\Pr(Y\in B)\Pr(e(Y)=e(c)\mid Y\in B) \\
\quad \Pr(Y=c\mid e(Y)=e(c)).
\end{gathered}
```

The three terms measure availability, event selection and direction. With first choice <i>a</i>, the pair $`\{a,\bar a\}`$ covers the target exactly when $`e(Y)=e(a)`$. This is an identity for a two-direction orbit. It gives neither the correct sign nor source support. On the reduced bank the native reader had 291 exact hits, 93 reversals and 96 absent events. The reverse pair therefore covered 384 rows.

Let <i>b</i> be the highest-scoring candidate outside <i>e</i>(<i>a</i>). For each reader separately, use the first two distinct events. For an oriented winner <i>c</i> of each event, form its score, its score minus that of the other event, its native shared coefficient <i>M</i> and the fraction of the four readers supporting its event. The presence fit adds the top-two directed gap and shared-coefficient difference to the first event features. The event fit uses both rows when the truth is visible. The direction fit uses only the matching events. Each fit standardizes columns on its own training examples and minimizes summed binary log loss plus half the squared parameter norm including intercept.

Write <i>h</i> for fitted presence, $`u_a,u_b`$ for conditional event sigmoid outputs and $`p_j=u_j/\max(1,u_a+u_b)`$. The cap leaves residual mass for unlisted events. The direction predictor uses the oriented within-event score difference, direct signed role and normalized product from the [signed study](MATH-Q1-Q44.md#signed-products-and-semantic-direction). Reflect each training vector with its complemented label and set the final intercept to zero. Thus $`d(-z)=1-d(z)`$ for $`d(z)=\sigma(w^\top z)`$. The estimates are

```math
q_a=h p_a d_a,\qquad q_{\bar a}=h p_a(1-d_a),\qquad q_b=h p_b d_b.
```

The learned backup chooses the larger of $`q_{\bar a},q_b`$, favoring reversal at equality. Removing the two signed inputs from this policy still leaves the reader’s score difference. The ablation tests incremental signal. On this split the learned backup discarded eleven attainable native answers. The native presence Brier score was 0.108, compared with 0.160 for a constant 0.8 presence forecast.

### Buying evidence and transporting it

Let <i>A</i> mean the source has a single usable record, <i>H</i> the observations so far and <i>F</i>(<i>c</i>) the directed readback of the rendered claim. For a unit-cost query the expected immediate joint hit is

```math
U(c\mid H)=\Pr(A,Y=c\mid H)\Pr(F(c)=c\mid A,Y=c,H).
```

The experimental queue approximates source availability by $`\alpha=0.8`$ and transport by a single reference rate $`\rho=0.55208`$ from the policy fitting split. It prioritizes the winner first on a row, then allows a backup <i>c</i> to compete globally after an explicit no.

```math
v_1=\rho\alpha q_a,\qquad v_2=\rho\frac{q_c}{\max(1-q_a,10^{-12})}.
```

A no reveals a usable record and excludes <i>a</i> under the fixture semantics. The fraction is exact for mutually exclusive claims if <i>q</i> is the correct distribution conditional on availability, or if availability gives no extra information about <i>Y</i>. The latter is an approximation here. Missing events always have a record while some present ones do not. An unavailable or conflicting response ends the row. An explicit no never authorizes the backup. This is greedy immediate utility with no lookahead value for a first rejection.

**A limitation follows directly from the equation.** The same positive $`\rho`$ multiplies both priorities and cancels from their ordering. It cannot distinguish two equally plausible messages of different readability. For a fixed bank and deterministic receiver, the relevant factor for a known rendering is the indicator $`\mathbf 1[F(c)=c]`$. Its measured test value was hidden from the scheduler. A future estimate must use independent calibration or explicitly price candidate readback.

### Terminal test and receiver ceiling

Let <i>D</i><sub><i>i</i></sub> indicate that the emitted text states exactly the supported directed fact and $`Z_i=D_i\mathbf 1[F(Y_i)=Y_i]`$. A refused row scores zero. The difference in joint hits equals the difference in supported texts minus the difference in losses on return. At 240 checks this was $`(137-133)-(67-50)=-13`$. Learned gained four joint hits and lost 17. Resampling 60 whole event blocks of eight rows 20,000 times on the frozen schedules gave a central 95% interval of $`[-5.00,-0.625]`$ percentage points for the change per input. Shared vocabularies and the global queue limit this conditional comparison.

For each of 36 eligible base events the two directions occur four times each. If <i>n</i><sub>2</sub> events preserve both directions and <i>n</i><sub>1</sub> preserve exactly one, then even exhaustive correct transmission can recover at most $`4(2n_2+n_1)`$ rows with that renderer and receiver. Nearest has $`n_2=4`$ and $`n_1=19`$, yielding 108 of 288. In a post-outcome control voice averaging has $`n_2=19`$ and $`n_1=17`$, yielding 220. This is a conditional ceiling for these messages and this dictionary. It places no bound on a different wording, source channel or encoder.

<a id="entropy"></a>

## Seven information measurements after Q45

**A decoder can preserve every bit and still exchange actor and patient.** Distinguish loss of information from loss of orientation. This retrospective study repeats the frozen Q45 experiment and adds diagnostic channels. The precision sweep, noise scale, bottleneck weights and distortion costs are exploratory choices.

[Stage map](DATAFLOW.md#entropy) · [Numerics](../../../tools/rbf-field/entropy_math.py) · [Replay](../../../tools/rbf-field/ENTROPY.md) · [Q46 plan](entropy/Q46.md)

Use bits unless specified. Let <i>E</i> denote the unordered participants and verb, <i>D</i> the direction relative to the bank order, <i>V</i> the voice and $`Y=(E,D)`$. Conditional entropies on finite partitions use the uniform empirical row distribution. Model entropies instead average Gibbs probabilities over competing interpretations for each query. Neither estimates a population law from these few repeated templates.

**Scope.** [Q44](MATH-Q1-Q44.md#transport) tested survival through text. [Q45](#q45) tested paid verification. The information study followed Q45. Each of the seven definitions below appears once with its original results and the later panel estimates. They are diagnostics for specific experiments. Each research question has its own decision criterion.

| Panel | Denominators and comparison |
|---|---|
| [Q46](#seven-measurements-on-the-new-panel) | 1,152 queries, 960 visible queries and 240 distinct visible returns. The paid sample contains 402 messages. |
| [Q47](#seven-measurements-on-the-same-dataflow) | Within-block averages except for pooled prefix analysis. Known groups enter only after decisions freeze. |
| [Q48](#q48) | All 3,456 factorial queries for the pooled chart and 2,880 visible queries for receiver comparisons. |

Read down each table within its design. Differences across panels also reflect changes in vocabulary, construction, candidate banks and weighting.

### 1. What remains uncertain?

```math
H(E,D,V\mid X)=H(E\mid X)+H(D\mid E,X)+H(V\mid E,D,X).
```

For a query <i>x</i> and the 192 visible key forms $`k_{edv}`$, normalize $`\exp(\beta x^\top k_{edv})`$ jointly and sum over voice for the directed decision. Compute each conditional term as a difference of successive joint entropies. Separately evaluate negative log probabilities at the observed event, direction and voice. This probe has no missing-event class, so its accuracy and log loss use only the 384 queries with a visible target.

| Native precision | Event bits | Direction bits | Voice bits | Joint bits | Direction log loss | Correct /384 |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | 3.170 | 0.997 | 0.963 | 5.129 | 0.962 | 299 |
| 64 | 0.190 | 0.960 | 0.734 | 1.884 | 0.834 | 302 |
| 128 | 0.016 | 0.840 | 0.449 | 1.306 | 0.750 | 290 |
| 1024 | <0.001 | 0.196 | 0.042 | 0.238 | 2.197 | 275 |

The event marginal ranked the right event first throughout the grid. At high precision the model became more certain of wrong directions. At readback, the same native probe at precision 100 gave 0.929 direction bits on nearest’s correct visible receipts and 0.974 on errors. Voice mean’s corresponding values were 0.958 and 0.954. Uncertainty alone gave no consistent separation across readers.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · Conditional entropy | For native precision 32 the mean Gibbs event, direction and voice terms were 0.275, 0.986 and 0.911 bits. At 1,024 they were below 0.001, 0.160 and 0.041 bits. Exact direction dropped from 839 to 773 of 960 and the direction log loss rose from 0.878 to 1.332 bits. On distinct returns at precision 100, predicted wording reduced the probe’s direction entropy from 0.913 to 0.771 bits. |
| [Q47](#q47) · Conditional entropy | Pooling blocks with distinct event IDs, the eight-bit chart leaves 5.046 event, 0.846 direction and 0.719 voice bits unresolved. On the balanced return menu the native hard answer leaves 0 event, 0.345 direction, 0.850 voice and 0.895 opening bits, conditioning successively on the preceding variables. |
| [Q48](#q48) · Conditional entropy | At native precision 32 the Gibbs chain gives 0.09783 event, 0.98823 direction given event and 0.75383 voice given directed event, totaling 1.83989 bits. Across all eight-bit test codes 0.94195 empirical direction bits remain conditional on event and code. |

### 2. How much direction survives Gaussian noise?

For $`U_s=\sqrt{s}R+N`$ with independent standard Gaussian noise and information in **nats**, the [I–MMSE identity](https://arxiv.org/abs/cs/0412108) and its conditional form give

```math
\begin{gathered}
\frac{dI(R;U_s)}{ds}=\frac12\mathbb E\|R-m\|^2, \\
\frac{dI(D;U_s)}{ds}=\frac12\mathbb E\sum_d p_d\|m_d-m\|^2.
\end{gathered}
```

Here $`m=\mathbb E[R\mid U_s]`$, $`m_d=\mathbb E[R\mid U_s,D=d]`$ and $`p_d=P(D=d\mid U_s)`$. Subtract the conditional input derivative given <i>D</i> from the first identity and use total variance. Divide derivatives by $`\ln 2`$ for bits.

Within each known event and context, project its four equally likely query forms on the unit difference of the two voice-averaged directional keys. Center the four projections and multiply by ten in every frame. This defines the scalar <i>R</i>. The 96 retrospective quartets supply a controlled noisy channel, distinct from the real encoder. At <i>s</i> = 1 mean direction information was 0.0603 bits natively, 0.0832 at the reference lens scale 2.674 and 0.0411 at twice that scale. The stronger dilation reduced this signal. Across three frames and $`s\in\{0.25,1,2\}`$, 128-node Gaussian quadrature and centered differences with step $`10^{-4}`$ agreed with both half-variance derivatives within $`10^{-6}`$. No derivative with respect to lens scale is implied.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · I–MMSE | For 240 visible query quartets at <i>s</i> = 1, direction information averaged 0.1000, 0.1309 and 0.0650 bits across native, reference and doubled lens scales. The reference lens gave MMSE 0.17658 and between-direction variance 0.15498. Thus the two derivatives are 0.08829 and 0.07749 nats per unit <i>s</i>. Both numerical derivative checks passed at all three noise settings and scales. Grouping by true event and context is diagnostic only. |
| [Q47](#q47) · I–MMSE | In the controlled scalar channel at <i>s</i> = 1, native, reference and doubled dilation retain 0.0904, 0.1200 and 0.0611 direction bits. The two centered derivative checks in nats passed within $`10^{-6}`$ at 0.25, 1 and 2. This diagnoses a projection. It does not measure the capacity of the encoder. |
| [Q48](#q48) · I–MMSE | At SNR 1, center the four projections for fixed opening and actor position and multiply by ten. Direction information in bits at 1, <i>s</i>, 2<i>s</i>, <i>Q</i>, 2<i>Q</i> is 0.01259, 0.01564, 0.00702, 0.00436, 0.00121. Normalizing each quartet to unit variance gives 0.26910–0.27126 bits. The two finite-difference derivative errors are below $`10^{-6}`$ in nats per SNR unit. The apparent scale advantage shrinks after matching variance. |

### 3. Where does the receiver lose information?

Hold the bank and reader fixed. For the diagnostic proposal path $`X\to Z\to T\to\widehat X\to\widehat Y`$,

```math
I(Y;X)\ge I(Y;Z)\ge I(Y;T)\ge I(Y;\widehat X)\ge I(Y;\widehat Y).
```

The replay checks that each input state has only one successor before comparing empirical information. On all 480 rows the two-frame path measured 6.907, 6.003, 6.003, 6.003 and 5.781 bits respectively. Unique query vectors explain the first value. Distinct proposed strings and their archived embeddings preserve identity on this finite support. Hard decisions merge some of them. These are unverified proposals.

The source adds side information. Restart the check at the verified claim or silence. At 240 checks, simple preserved 2.137 bits through text and 2.076 through nearest readback. Learned preserved 2.137 and 2.039. Silence can encode selection. Score delivery separately. The two reply slots <i>A</i> including unused slots give $`I(Y;A\mid Z)`$ of 0.537 and 0.505 bits given the initial claim. This includes scheduling information.

On <i>n</i> equally weighted events with two directions and no wrong-event returns, let <i>c</i> pairs collapse to one answer and <i>f</i> pairs swap both answers. Then

```math
H(Y\mid\widehat Y)=c/n,\qquad P(Y\ne\widehat Y)=(c+2f)/(2n).
```

Each collapsed pair leaves one unresolved bit. A swapped pair is invertible given its mapping. At <i>n</i> = 36, nearest and the two-frame reader both lost 19/36 bits, yet made 45 and 19 errors. Their difference is exactly 13 swaps. This identity fails without the balance and event-preservation assumptions.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · Data processing | For distinct visible claims, exact text and its returned vector each retained $`\log_2 20=4.322`$ bits. Active voice mean retained 4.064 bits after decision. Calibrated selected wording retained 4.230. In the paid sample including silence, mean information fell from 1.855 bits to 1.807 and 1.847 respectively. Start a new chain after source evidence enters. |
| [Q47](#q47) · Data processing | The query path carries 4.585 → 3.778 → 3.195 empirical semantic bits from vector to first ordered proposal to event. Restart after evidence. On 16 balanced eligible directions per block, passive text and vector preserve four bits, then native and two-frame decisions retain 3.924 and 3.913. Selected decisions retain 3.920 and 3.903. |
| [Q48](#q48) · Processing | Native empirical directed information goes 3.32193 → 2.42796 → 2.32193 bits from visible vector to native first proposal to event. Restart after evidence. The balanced nearest passive path goes 3.32193 → 2.99971. A one-to-one reversal retains all bits while destroying every correct direction. |

### 4. How many states carry the mass?

```math
H_\alpha(p)=\frac{\log_2\sum_i p_i^\alpha}{1-\alpha},\qquad
N_{\mathrm{eff}}=2^{H_2(p)}=\frac1{\sum_i p_i^2}.
```

Use the Shannon limit at one, support size in log units at zero, and negative log maximum probability at infinity. Average effective counts per row. With 96 lensed reference keys at precision 32, mean effective occupancy was 13.03 keys or 3.59 of 24 classes after grouping. At 64 these counts fell to 5.82 and 1.94. Normalizing the four native Walsh energies gave 1.018 effective characters. Removing the shared component and renormalizing gave 2.741 of three. Energy concentration cannot recover a discarded sign.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · Rényi concentration | At precisions 32 and 64, mean effective reference classes fell from 3.139 to 1.739. Native Walsh energy occupied 1.021 effective characters including the shared component and 2.776 after its removal. The signed reader keeps orientation separately. |
| [Q47](#q47) · Rényi occupancy | At precision 32 the mean inverse collision probabilities are 10.69 landmarks and 3.09 classes. At 64 these fall to 4.76 and 1.75. Positive local growth occurs on 3,318 then 3,067 of 3,456 queries. Nonconstant eight-form Walsh energy occupies 1.84 effective characters on average. |
| [Q48](#q48) · Rényi occupancy | At precision 32, mean collision-effective keys and events are 3.244 and 1.027 natively, 8.191 and 2.111 at <i>Q</i>. Mean effective counts use per-row probabilities before averaging. Event concentration can coexist with near-maximal direction uncertainty. |

### 5. What can we compress without losing meaning?

For a deterministic code $`Z=f(X)`$ on distinct samples, $`I(X;Z)=H(Z)`$. Evaluate a restricted [information bottleneck](https://arxiv.org/abs/physics/0004057) and report residual grammatical information alongside it.

```math
\min_{f\in\mathcal F}\big[I(X;Z)-\lambda I(Y;Z)\big],\qquad L_V=I(V;Z\mid Y).
```

The family contains a constant, the nearest event without direction and four directed proposals. On 384 visible rows the minimum was constant at 0.5, event-only at 1.25 and 1.5, and two-frame at 2 and 4. Voice mean reduced <i>L</i><sub><i>V</i></sub> from nearest’s 0.395 to 0.151 bits and raised semantic information from 5.840 to 5.958 bits. The two-frame code retained 6.178 semantic bits with 0.111 voice bits. These are empirical comparisons within six fixed codes. A winner here need not preserve the most statements at S15.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · Information bottleneck | In the visible bank the event code retained 3.322 semantic bits. Directed proposals retained 3.925 at rate 4.204, with 0.117 conditional voice bits. The selected string code gave identical values because its choice is deterministic given the directed claim and the fixed bank, and the string identifies that claim. Its advantage can arise in the receiver’s interpretation. |
| [Q47](#q47) · Bottleneck | A directed proposal costs 4.147 bits, retains 3.778 semantic bits and leaks 0.195 voice bits given meaning. Event-only costs 3.265, retains 3.195 and leaks 0.032. The loss reflects deliberate removal of order as well as retrieval error. |
| [Q48](#q48) · Bottleneck | Native proposals cost 2.75030 bits and keep 2.42796 semantic bits with 0.04462 conditional voice bits. Removing order costs 2.32193, keeps 2.32193 and leaves a full direction bit unresolved. Signed, native Gibbs and native signed log losses are 1.02957, 0.99865 and 1.75445 bits. Only the Q48 signed temperature used the calibration split. |

### 6. Does heat identify useful precision?

With energy $`\epsilon_i=-x^\top k_i`$ and $`p_\beta(i)\propto\exp(-\beta\epsilon_i)`$,

```math
C(\beta)=\beta^2\mathrm{Var}_{p_\beta}(\epsilon)
=-\beta^2\frac{d\mathbb E_{p_\beta}[\epsilon]}{d\beta}.
```

On the eight-point grid from 8 through 1024, mean heat peaked at 16, 16 and 32 for native, lens and doubled lens. Directed accuracy peaked at 64, 32 and 64/128 respectively. Going from native 64 to 128 repaired seven directions and damaged 19. On the separate reference field at 64, mean heat was 1.208 on the 397 positive-growth queries and 0.389 on the other 83. Heat measures energy variance. The growth test uses the largest covariance eigenvalue. Neither a critical point nor a safe switching rule follows from these observations.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · Heat capacity | Peak mean heat occurred at precisions 16, 16 and 32 for native, reference and doubled lens. Accuracy peaks occurred at 32, 32 and 256. At precision 64 the reference field had positive local growth on 1,006 rows with mean heat 1.190, versus 0.485 on the remaining 146. Adding entropy and heat to the geometry forecast raised Brier loss from 0.04505 to 0.04561. |
| [Q47](#q47) · Heat | The native grid peaks in mean heat at precision 16 and visible direction accuracy at 32. Peak neutral passive heat averages 1.464 for four repairs, 1.526 for six harms and 1.460 for 278 unchanged outcomes. Those samples are too small to justify a switching threshold. |
| [Q48](#q48) · Heat | Over precisions 8, 16, 32, 64, 128, native mean heat peaked at 16 while the best native Gibbs direction count occurred at 64. At <i>Q</i> the corresponding grid points were 64 and 128. The heat curve describes sensitivity. It supplies no verified truth label. |

### 7. What rate is required at a given distortion?

```math
R(\delta)=\min_{P(\widehat Y\mid Y):\ \mathbb E d(Y,\widehat Y)\le\delta}
I(Y;\widehat Y).
```

Use 96 uniform visible directions with costs 0 for exact, 1 for reversal and 2 for a different event. For slope <i>b</i> in bits per cost unit let $`q=2^{-b}`$ and $`Z_b=1+q+94q^2`$. Symmetry gives a uniform output and conditional masses proportional to $`1,q,q^2`$. The Blahut–Arimoto iteration matches

```math
\delta_b=(q+188q^2)/Z_b,\qquad R(\delta_b)=\log_2(96/Z_b)-b\delta_b.
```

At <i>b</i> = 4 and 6 the rates were 3.840 and 6.175 bits at costs 0.5574 and 0.0592. A lossless symbol needs $`\log_2 96`$ bits on average in the ideal limit. This bound assumes access to the true direction. Actual verification, abstention and EV02 bytes remain separate. The simple and learned schedules emitted 353,579 and 364,225 packet bytes at 240 checks.

| Panel | Recorded measurement |
|---|---|
| [Q46](#q46) · Rate–distortion | With one reversal and 18 other-event substitutes per direction, $`Z_b=1+2^{-b}+18\,2^{-2b}`$. For costs 0, 1 and 2 the numerical frontier gives 3.425 bits at cost 0.1793 and 4.150 bits at cost 0.0239. The visible return probe moved from cost 0.1292 to 0.0458. The ideal bound presumes access to the true symbol. Actual UTF-8 wording grew by 2,324 bytes across the paid sample. |
| [Q47](#q47) · Rate–distortion | Use 16 equiprobable eligible directions per block with reversal cost one and wrong-event cost two. The finite reference gives 3.225 bits at distortion 0.15385 and 3.841 at 0.02204. Native empirical distortion rises from 0.03819 passive to 0.03993 selected. Two-frame rises from 0.04340 to 0.04861. [The figure](q47/cost.svg) separates semantic cost, actual traffic and paid delivery. |
| [Q48](#q48) · Rate–distortion | For ten equiprobable visible directions, $`q=2^{-b}`$, $`Z=1+q+8q^2`$, $`D=(q+16q^2)/Z`$, $`R=\log_2(10/Z)-bD`$. Blahut–Arimoto matched 2.73550 bits at 0.11429 and 3.18163 bits at 0.01919. Balanced passive nearest distortion was 0.16111. This source reference assumes knowledge of the fact and excludes abstention, verification and packet traffic. |

[All numerical results](entropy/flow.json) · [Frozen ledger analysis](entropy/ledger.json)

<a id="q46"></a>

## Q46. Can SSM preserve both directions of a verified relationship?

**The joint intervention improved delivery by 16 of 1,152 inputs at the same 576 checks.** On the same supported statements, an exploratory fixed passive control recovered one more than the learned selector. The primary comparison establishes a gain over active wording with voice averaging. It leaves open whether adaptivity improves on the best fixed grammar.

[Design](survival/PLAN.md) · [Results](survival/REPORT.md) · [Stage map](DATAFLOW.md#q46) · [Model](../../../tools/rbf-field/q46_model.py) · [Reproduction](../../../tools/rbf-field/Q46.md)

### Separating event, direction and confidence

For a return vector and one event’s four neutral forms let <i>a</i>, <i>b</i>, <i>c</i>, <i>d</i> denote cosine scores in forward active, forward passive, reverse active and reverse passive order. Choose the event maximizing $`\max(a+b,c+d)/2`$. Write $`\Delta_N,\Delta_P`$ for forward minus reverse logits of the frozen native and two-frame readers. Use

```math
\begin{gathered}
z=(a-c,\ b-d,\ (a+c-b-d)(a-c-b+d), \\
\quad \ \max(a,b)-\max(c,d),\ \Delta_N,\ \Delta_P).
\end{gathered}
```

Role exchange negates every coordinate. The third term multiplies voice by interaction and is even under voice exchange. A ridge logistic fit uses both the truth-aligned contrast and its negative with opposite labels, fitting standardized coordinates and fixing the raw intercept to zero. The forward probability conditional on the selected event is $`\sigma(\tau w^\top z)`$. The fitted multiplier $`\tau=0.840896`$ minimizes signed direction log loss over 121 positive geometric grid values on four independent calibration blocks. Its sign is fixed, so the hard decision improvement cannot be attributed to scaling alone.

### Forecast before purchase

For proposed directed claim <i>k</i> and rendering <i>v</i>, estimate <i>s</i>(<i>k</i>, <i>v</i>), the probability of exact readback. During development, fit a separate receiver on the other five blocks to label each fit block. Refit the final receiver on all six. At decision time use only the neutral key as a proxy for each possible rendering. The features include reversal and voice similarities, nearest other-event similarity, signed role and product, interaction, four reader margins, the three Gibbs entropy terms, heat and collision entropy. Pair-level regressions use the mean and absolute difference of the two directions for each voice. They forecast swaps and collapses separately. The selection rule is $`v^*(k)=\arg\max_v s(k,v)`$ with active at equality.

The primary policy retains Q45’s descending gap order and exhausts first choices before retries. For the secondary queue, let $`q_1,q_2`$ be the frozen estimates for a claim and its reverse, and <i>u</i> the Q45 source availability estimate. Use priorities

```math
J_1=u q_1 \max_v s(k,v),\qquad
J_2=\frac{q_2}{\max(1-q_1,10^{-12})}\max_v s(\bar k,v).
```

Only a refutation admits the second request. A definitive refutation already establishes source availability in this simulation. This factorization is a forecast. The post-join claim-only control sets both survival factors to one. It delivered 413 versus 415 under the secondary rule. The paired interval for this increment includes zero.

<a id="seven-measurements-on-the-new-panel"></a>

**Q46 sample sizes.**

The [definitions above](#entropy) carry over with a 20-direction visible alphabet per block. All [numerical outputs](survival/information.json) are computed on the new vectors. The input chart pools 1,152 rows with globally distinct event labels. Candidate sweeps average over equal-size blocks containing 960 visible queries in total. The balanced return probe uses 240 distinct visible directions. These populations differ from the 402 paid messages and from the 192 directions eligible for source support.

See the [cross-round measurements](#entropy) for the original estimates and conditions.

### Primary test

Let $`H_{bi}`$ equal one only for a verified, correctly rendered and correctly read claim in row <i>i</i> of block <i>b</i>. Silence scores zero. The paired estimate is

```math
\widehat\Delta=\frac1{12}\sum_{b=1}^{12}\frac1{96}\sum_i
\left(H_{bi}^{\rm selected,cal}-H_{bi}^{\rm active,mean}\right)=\frac{22-6}{1152}.
```

Each block spends 48 checks. Its net hit change in order was 1, 3, 0, 0, 1, 2, 2, 1, 2, 0, 2, 2. With 20,000 paired draws of whole blocks, the central 95% interval was $`[0.87,1.91]`$ percentage points. No unsupported assertions passed. Across all eligible events the new method recovered both directions on 89/96 versus 73/96. Under the paid schedule itself these counts were 54 and 44. The [research gate](survival/results.json) passed. See the [independent validation](#passive) for the fresh comparison.

<a id="passive"></a>

## Q46 follow-up. Does 401/402 replicate?

**Both signed readers returned 805/816 (98.65%) with fixed passive wording.** This was 1.10 percentage points below the previous result. The passive advantage over active remained positive in both primary paired intervals. [Design](passive/PLAN.md) · [Full results](passive/REPORT.md) · [Replay](../../../tools/rbf-field/PASSIVE.md)

### What the denominator measures

Within block <i>b</i>, let $`m_{bj}`$ be the number of confirmed purchases of directed fact <i>j</i> and $`h_{bjv}`$ the indicator of exact readback of its canonical sentence in voice <i>v</i>. The bank and sentence determine readback, so repeated purchases of one fact repeat its outcome. For eligible set <i>E</i><sub><i>b</i></sub> compute

```math
\widehat p_v(w)=\frac{\sum_b\sum_{j\in E_b} w_{bj}h_{bjv}}
{\sum_b\sum_{j\in E_b} w_{bj}},\qquad
w_{bj}\in\{m_{bj},\ \mathbf1[m_{bj}>0],\ 1\}.
```

The three weights describe delivery among paid messages, distinct paid statements and all eligible directions. For passive native readback they give 805/816, 317/324 and 359/384. The two-frame reader differs only on the last aggregate at 360/384. The original 401/402 reduced to 150/151 distinct paid statements. The two readers made exactly the same seven distinct paid mistakes in the new study, so their two scores are dependent.

Among 60 eligible directions never purchased, passive native recovered 42 and two-frame recovered 43. In the balanced design there were 192 equally weighted pairs with zero passive swaps and zero wrong events. The earlier [collapse identity](#entropy) therefore gives $`H(Y\mid\widehat Y,B)=25/192`$ bits for native and 24/192 for two-frame, where <i>B</i> identifies the block. Their directional error rates are half those values. The identity requires equal direction weights and cannot be applied directly to repeated paid messages.

### What passed

For each reader, resample 24 whole vocabulary blocks with replacement 50,000 times using the same draws for both voices. Recompute each ratio of totals within each draw. The paired gain equals repairs minus harms divided by paid positives. It was $`(56-8)/816`$ for native and $`(41-9)/816`$ for two-frame, with central 95% intervals of $`[3.09,8.98]`$ and $`[0.72,7.41]`$ percentage points.

The validation specified a separate practical criterion. For each reader require a one-sided 97.5% lower bootstrap endpoint at least $`401/402-0.01=0.987512\ldots`$ and at least three blocks with an error. The two lower-tail allocations sum to 5%. Both readers had errors in five blocks and a lower endpoint of 0.971985. **The evidence was insufficient to establish the one-point tolerance.** The upper endpoint was 0.997494, extremely close to the earlier point estimate. Shared templates, rare errors, designed vocabularies and uncertainty in the old estimate limit the comparison.

Changing just the surrounding sentence lowered passive results to 772/816 and 769/816. These [sensitivity results](passive/results.json) were predeclared separately. Report the specific sentence form, purchase rule and denominator with any accuracy claim.

<a id="q47"></a>

## Q47. Predicting a common rendering under correlated errors

[Design](q47/PROTOCOL.md) · [Full results](q47/REPORT.md) · [Dataflow](DATAFLOW.md#q47) · [Measurements](q47/information.json)

### A paired decision before purchase

Let <i>e</i> denote two participants and a verb, <i>d</i> their order, <i>r</i> one of the native and two-frame readers and <i>g</i> one of four combinations of voice and opening. Write $`h_{edrg}`$ for an exact ordered-event hit. For the short passive default <i>g</i><sub>0</sub> and symmetric neutral-key features <i>F</i><sub><i>e</i></sub>, use

```math
\begin{gathered}
J_e(g)=\prod_{d,r}h_{edrg}, \\
G_e(g)=P(J_g=1,J_0=0\mid F_e)-P(J_g=0,J_0=1\mid F_e).
\end{gathered}
```

The product defines an observed conjunction. The two probabilities describe paired outcomes. The separate Q47 estimates violate their joint constraints in some cases. [Q48](#q48) retains this historical run and imposes coherence on new forecasts. Multiplying reader success probabilities would assume independence. Separate ridge logistic fits predict repair and harm using neutral role contrasts, competitor differences, voice interactions, dilation, entropy, concentration and heat. Direction means and absolute differences make the common rule invariant under exchanging the participants. A unique maximum above 0.025 changes the rule. Otherwise retain the default. The numerical [fit and calibration](q47/lock.json) use 18 and six replication blocks respectively.

Averaged across 288 eligible events and four rules, predicted repair frequency was 0.0620 versus 0.0321 observed. Predicted harm was 0.1900 versus 0.1753. On held-out blocks, the pair-success Brier losses were 0.16669 (margin), 0.15049 (geometry) and 0.15044 (geometry plus information). The latter two scored 0.15213 and 0.15316 on transfer. The added information did not establish a reproducible gain. The direct repair/harm selector is a separate fit. It achieved 255/288 against 257/288, leaving a signed fraction $`(255-257)/(278-257)=-0.0952`$ of the hindsight gap closed.

### When agreement hides the wrong order

For one reader, hold candidate order fixed and subtract the reverse logit from the forward logit on the two actual returns. Call these differences $`m_+`$ and $`m_-`$. Then

```math
\begin{gathered}
A=(m_+-m_-)/2,\qquad B=(m_++m_-)/2, \\
\rho=A-|B|=\min(m_+,-m_-).
\end{gathered}
```

With strict margins, $`A>|B|`$ preserves both orders, $`A<-|B|`$ swaps them and $`|B|>|A|`$ maps both to one answer. A separate minimum margin compares the correct event's best direction to the best other event across both inputs. Both margins must be positive. The audit verifies this equivalence against the isolated decisions. Neither ties nor other-event losses occurred for the signed heads on eligible primary returns.

| Rule | Native mean <i>A</i> | Native mean $`\lvert B\rvert`$ | Two-frame mean <i>A</i> | Two-frame mean $`\lvert B\rvert`$ | Mean weaker $`\rho`$ | Native / two-frame collapses | Native / two-frame swaps |
|---|---:|---:|---:|---:|---:|---:|---:|
| Short passive | 5.242 | 1.921 | 4.212 | 1.534 | 2.627 | 22 / 25 | 0 / 0 |
| Short active | 3.445 | 1.961 | 3.391 | 1.588 | 1.326 | 94 / 70 | 8 / 2 |
| Clause passive | 3.618 | 1.418 | 3.056 | 1.164 | 1.812 | 33 / 32 | 0 / 0 |
| Clause active | 2.568 | 1.573 | 2.664 | 1.307 | 0.876 | 98 / 71 | 13 / 7 |

For each event take the smaller reader margin before averaging. The selector averaged 2.498. In the short opening, switching active to passive primarily raised role sensitivity. Mean absolute ordering bias changed by only −0.041 and −0.054. The effect depends on the receiver. Nearest-key errors changed from 251 active to seven passive, while voice-mean errors increased from 70 to 127.

For the default, the signed heads missed 22 and 25 directions and shared 16 of those errors. Within each block and distinct gap-verification stratum of size <i>n</i> with marginal errors <i>a</i>, <i>b</i>, draw overlap from the hypergeometric law with mean $`ab/n`$. Across 50,000 randomizations the summed overlap averaged 5.66 with central 95% range 3–9. None reached 16. Conditioning on these strata still leaves lexical and template effects unaccounted for. At unchanged wording the oracle choosing either signed head can recover only $`576-16=560`$ directions. Nearest alone recovered 569. This isolates a receiver contribution without identifying the underlying cause of every reversal.

<a id="seven-measurements-on-the-same-dataflow"></a>

**Q47 sample weights.**

The [definitions and units](#entropy) carry forward. Quartets and eight-form comparisons use known groups only after the decisions have been frozen. Rates below average within-block quantities unless the pooled prefix study is specified.

### Signed role contrasts

For the matched Walsh audit, order the bits as direction, opening and voice, with passive first. Divide the eight-point Hadamard transform by eight. Mean squared norms for opening, voice, role and role × voice were 0.03210, 0.00572, 0.00200 and 0.00383. On the normalized neutral role axis the signed role and role × voice projections averaged +0.03516 and −0.01019. Their mean product was −0.000348. Squaring separately removes that relative sign. Neither a large interaction nor its sign alone certifies an exact read.

### Weighting, uncertainty and the decision

Let $`w_{ed}`$ count verified occurrences and $`u_{ed}`$ indicate both readers correct. Paid accuracy is $`\sum wu/\sum w`$, distinct paid accuracy uses $`\mathbf{1}[w>0]`$ and skipped accuracy uses $`\mathbf{1}[w=0]`$. Joint delivery per input is $`\sum wu/(96n)`$ over <i>n</i> blocks. Silence contributes zero. For event success the denominator is 8<i>n</i>. Resample the same whole blocks for both policies, recomputing each ratio of totals in 50,000 draws. The 95% percentile intervals in percentage points are −3.13 to +1.39 for pair gain, −0.405 to +0.087 for delivery gain and −6.90 to +2.97 on skipped directions.

The primary lower bound fails the positive-gain requirement. Delivery and skipped point estimates both declined, with uncertainty spanning zero. Verification counts and packet safety held. The six transfer blocks tied on the primary comparison. Their zero observed paired difference is weak evidence with only two baseline failures. Keep the fixed rendering. A fresh test of grammar-dependent receiver choice is justified by the [reader contrasts](q47/REPORT.md).

<a id="nearest"></a>

## Independent Q47 validation. Does nearest-key recover the same shared failures?

[Protocol](nearest/PROTOCOL.md) · [Paired results](nearest/results.json) · [Independent-panel comparison](nearest/comparison.json) · [Dataflow](DATAFLOW.md#nearest)

For returned vector <i>x</i> and neutral keys $`k_{edv}`$ indexed by unordered event, direction and voice, choose the closest individual key, then discard the voice index. The unit-vector identity

```math
\|\widehat x-\widehat k\|^2=2(1-\widehat x^\top\widehat k)
```

gives a separate numerical check. Cosine distance, squared unit-vector distance and the original maximum-over-voices implementation agreed on every answer. The smallest gap to a different ordered answer was $`3.001\times10^{-6}`$ in cosine distance. Reference heads were frozen. The readback had no access to the source, query, direction or grammar label.

### Conditional repair and harm

Let <i>Z</i>, <i>N</i>, <i>P</i> be nearest, native and two-frame answers to the same message, and let <i>Y</i> denote the actual ordered event. Define $`S=\mathbf1[N=P\ne Y]`$, $`C=\mathbf1[N=P=Y]`$ and $`K=\mathbf1[Z=Y]`$. With equal weight per eligible direction the three relevant estimates are

```math
\begin{gathered}
\widehat a=\frac{\sum K}{1152}=\frac{1124}{1152}, \\
\widehat r=\frac{\sum SK}{\sum S}=\frac{46}{62}, \\
\widehat h=\frac{\sum C(1-K)}{\sum C}=\frac{11}{1079}.
\end{gathered}
```

Both heads were wrong together 62 times and agreed on the same wrong answer in all 62 cases. There were 11 disagreements. Nearest kept 1,068 joint hits, recovered 46 shared misses and answered ten disagreements correctly. Its mistakes partition as $`11+16+1=28`$. Each occurred on one direction of a different pair, giving $`576-28=548`$ fully correct pairs. No nearest answer crossed events and there were no complete swaps. With equal direction weights, the collapse identity gives $`28/576=0.04861`$ residual direction bits per event-conditioned observation.

| Paired contrast on 1,152 directions | Repairs | Harms | Net gain in percentage points | 95% block interval |
|---|---:|---:|---:|---:|
| Nearest vs native | 50 | 11 | +3.39 | +2.08 to +4.77 |
| Nearest vs two-frame | 52 | 12 | +3.47 | +2.08 to +4.95 |

### What replicated?

Draw 72 vocabulary blocks with replacement 50,000 times. Recompute ratios of sums for each draw, keeping paired readers, directions and paid repetitions together. The two practical checks use lower 2.5th percentiles. These criteria were chosen before fresh acquisition. They place one point of tolerance on accuracy and test majority recovery separately.

- **Accuracy.** The estimate was 97.57% [96.44%, 98.52%]. Its lower endpoint fell short of $`569/576-0.01=97.7847\%`$. The study did not establish accuracy within that tolerance.
- **Shared recovery.** The estimate was 74.19% [60.32%, 86.57%]. The lower endpoint exceeded 50%, with shared errors in 38 blocks against a minimum of ten. All draws had a defined denominator. Leaving out one block at a time gave 72.41–77.97%. The original 13/16 lies inside the fresh interval. The evidence supports recovery of a majority without establishing the exact historical fraction.

The original point estimate also has sampling error. A separate exploratory resampling of the 36 historical and 72 fresh blocks independently gave fresh-minus-original changes of −1.22 points [−2.69, +0.35] for accuracy and −7.06 [−29.06, +16.67] for recovery. The frequency of shared errors rose by 2.60 points [+0.52, +4.69]. The fixed-target accuracy check failed, while the two-panel contrast remained inconclusive.

### Selection and grammar

Weighting by verification multiplicity gives nearest 2,423/2,447 paid occurrences. Its paired gain intervals in points are [−0.60, +0.79] against native and [−0.49, +1.04] against two-frame. Among skipped directions nearest recovered 209/225 against 176 and 177 respectively. A different mix of directions changes the apparent value of switching heads.

Holding the vectors fixed, the [bank restriction](nearest/bank_control.json) reduced shared passive repairs from 46/62 to 3/62 with active-only keys and raised them to 47/62 with passive-only keys. Nearest thus depends strongly on whether the bank supplies a matching grammatical form. This control uses known grammar and exact unwrapped sentences. It does not demonstrate a learned routing policy or unrestricted semantic reconstruction.

<a id="q48"></a>
## Q48. Can a directed relation survive a change in mention order?

[Protocol](q48/protocol.json) · [Paired outcomes](q48/results.json) · [Information](q48/information.json) · [Dataflow and replay](DATAFLOW.md#q48)

### Corrections to the five-paper interpretation

These corrections govern the SSM reading of the earlier papers. The historical files, estimates and failed experiments remain reproducible. [Executable examples](../../../tools/rbf-field/q48_math.py) accompany the corrections.

**S7, Papers I and III.** A minimum over forced edits need not improve on the current state. Cross each of (1, 0), (0, 1), (0, 0) with the multiset of third bits 1, 1, 0, appending six ones to every row. All nine sections have equal weight. Population variances along the three nonconstant principal axes are $`1/3,2/9,1/9`$. The thresholded aggregate and ideal both project to $`(0,1/3)`$ up to signs on the first two centered PCs. The initial chord is zero. Either allowed addition makes it 1.056996. With a frozen frame and $`C(c)=\{c\}\cup\{c+e_j:c_j=0\}`$ the inequality $`d(c)-\min_{u\in C(c)}d(u)\ge0`$ follows immediately, even on a full row. This agrees with [Lean's initialized minimum](../lean/CurvedCorpus.lean#L96-L116). Only a fixed sum of such objectives inherits linear composition. The joint MMD reduction has an additional $`-2/n^2`$ times the sum of the mixed kernel differences over unordered edited pairs.

Q48 records this restricted move and the historical two-way bit toggle toward the chart-origin pole separately. The all-ones PCA code depends on sign conventions. Here it is a diagnostic target under the saved numerical frame. A closer chart point does not imply a better semantic decision.

**S3–S6, Paper II.** For positive trace and rank <i>r</i>, $`V_2\ge\min(1,2/r)\ge 2/D`$ for $`D\ge2`$, since the two largest eigenvalues average at least the mean of the positive ones when $`r\ge2`$. Exact $`V_2=1`$ means rank at most two. A rounded 1.0000 does not certify rank. Centering also bounds $`r\le n-1`$. The proxy $`2/V_2`$ is a reparameterization. The participation ratio uses the whole spectrum.

Appending standardized columns can raise <i>V</i><sub>2</sub>. Start with two independent correlation blocks of size two, both with off-diagonal 0.1. Append $`(X_1-X_2)/\sqrt{1.8}`$, orthogonal to the leading eigenspace. The positive eigenvalues change from $`(1.1,1.1,0.9,0.9)`$ to $`(1.9,1.1,1.1,0.9)`$, so <i>V</i><sub>2</sub> rises from 0.55 to 0.60. The historical decline with nuisance columns was empirical.

**S3, Paper IV.** For nested binary prefixes $`N_d\le N_{d+1}\le2N_d`$. A half-bit multiplies effective count by $`\sqrt2`$ and equal-cell mass by $`1/\sqrt2`$. Halving mass takes one bit. Continuous greedy packings can gain more than one bit per axis and need not be nested. Three separated points on one axis already give $`\log_2 3`$ bits. Subtracting two greedy lower bounds does not bound the difference in the true maxima. A lost certificate alone does not demonstrate an erased class.

**S4 and S11, Paper V.** Use multiplicative scale <i>s</i> here, or $`s=e^u`$ in the log-scale convention. For a unit pole <i>p</i>,

```math
\begin{gathered}
c_s(x)=\frac{2s}{1+p^\top x+s^2(1-p^\top x)}, \\
1-L_s(x)^\top L_s(y)=c_s(x)c_s(y)(1-x^\top y).
\end{gathered}
```

This exact finite-pair identity follows by dividing the stereographic distance at <i>s</i> by its value at one. It extends continuously to coincident points. At a fixed query, nearest-key ranking only needs $`c_s(y)`$ times native cosine distance. Gibbs voting retains the query factor as a change of precision. Conservation of the total amount follows from normalizing each query and says nothing about calibration.

For $`H_p=I-2pp^\top`$, substitution gives $`I_Q=H_p L_Q`$. Since $`H_p^\top H_p=I`$, simultaneous reciprocal Gram scores are exactly dilation scores at $`Q=s^2`$. The equality persists through tensor powers and Walsh transforms of those scores. A one-sided comparison changes. The two-frame reader can gain from reweighting relative to native geometry. Its scores cannot distinguish reflection from plain dilation. Q48 checks all visible query–key entries and nearest winners. The five measured scales are 1, <i>s</i>, 2<i>s</i>, <i>Q</i>, 2<i>Q</i>, separating the earlier information sweep and Q47 feature convention.

**S8.** The historical chain keeps eight-bit margins before inspecting a selected prefix. That preserves each included column total, but the prefix row sums can change. Q48 also samples on the prefix itself, fixing its margins, and reruns depth selection on each full draw. Four chains per setting use 192 trades per sweep, eight discarded sweeps and 32 retained sweeps each. These correlated draws describe a reference distribution. No independent permutation tail or mixing guarantee follows.

### A factorial design where word order can disagree

Use bits $`d,o,v,\ell`$ for direction, opening, passive voice and actor mentioned last. In the earlier templates $`\ell=v`$ and first-name order was $`d\oplus v`$. Q48 balances all sixteen assignments. The name-order character $`(-1)^{d+\ell}`$ is orthogonal to $`(-1)^{d+v}`$ within each event. The [Hadamard calculation](../../../tools/rbf-field/q48_math.py) divides by 16. In the stored energy vector the indices for direction, voice, actor-last, name order and direction × voice are 8, 2, 1, 9 and 10. The controlled factors break the previous alias. They cannot remove every syntactic cue or establish causality inside the encoder.

The candidate fits one shared conditional logit over ten directed alternatives. It uses cosines for both voices, contrasts with the reverse, interactions with a learned voice contrast, historical signed scores and scalar reweighting. Predictions use one vector and the shuffled bank. Temperature and a similarity rejection threshold are calibrated on separate blocks. Access to the original words, the true voice or event identity is restricted to diagnostics. The policy always proposes the historical native winner.

### One joint switch distribution

The [Q47 logits](q47/predict.json) are preserved as historical scores. Six of 864 eligible nondefault action forecasts violated disjointness. Their largest repair-plus-harm sum was 1.294996. For the 53 selected changes expected repairs and harms summed to 16.90 and 4.15 against four and six observed. Comparing separate marginal models also requires common conditioning features.

For the new nearest receiver let <i>J</i><sub>0</sub> be passive success and <i>J</i><sub>1</sub> active success on the same directed return. This is a direction-level control. Q47's common rule used both directions and two heads. For shared, pre-purchase key features <i>F</i>, fit $`p=P(J_0=1\mid F)`$, $`a=P(J_1=1\mid J_0=0,F)`$ and $`b=P(J_1=0\mid J_0=1,F)`$. The default outcome is a training label only. Rows index default failure and success, columns index alternative failure and success.

```math
\begin{gathered}
P(J_0,J_1\mid F)=
\begin{pmatrix}
(1-p)(1-a)&(1-p)a\\
pb&p(1-b)
\end{pmatrix}, \\
G=(1-p)a-pb.
\end{gathered}
```

Consequently $`G=P(J_1=1\mid F)-p`$, the four cells sum to one and repair plus harm is at most one. Use active only for $`G>0.025`$ in the secondary switch control. Compare with a direct ridge fit of $`J_1-J_0`$. Coherence does not ensure calibration. Development contained only five default misses and no repairs among 120 visible directions.

For the primary paid queue use $`P(\mathrm{yes}\mid x,F)\,p(F)`$. This factorization approximates conditional readback given a positive reply using the forecast trained on the balanced visible menu. It assumes that geometry captures enough of the dependence. Only observed delivery tests the approximation. No label, source outcome or observed return is used in a purchase decision. In the audit arm the top 40 have inclusion probability one and every other input has probability 10/60. The total from weighting observed successes by reciprocal inclusion estimates the all-check total under this same proposal and fixed source. It cannot identify new answers to different proposals.

### S0–S15 measurements on the held-out blocks

The numeric [information file](q48/information.json) separates the pooled chart from within-bank measurements. The chart uses all 3,456 factorial queries. Voice and order diagnostics and all receiver rates below use the 2,880 visible ones, with their original balanced frequencies.

The reference ladder was 1, 2, 4, 8, 14, 21, 28, 30, 31. The half-bit rule stopped at five. At that prefix the full-margin null averaged 31.00 cells and the prefix-margin null 31.21, versus 21 observed. Reselecting depth on full draws yielded six in 109 and seven in 19. The native top-two share was 0.26361 and the bit share 0.40794. The reference curve passed the latter gate and kept 327 of 1,728 role pairs separated, equal to the original two-PC chart count. Adding only missing bits toward projected coverage reduced distance on 3,379 rows and merged 16 pairs. The two-way origin rule improved 3,272 and merged 24. Neither restored a separation.

The largest error in the reflection and scalar identities over 69,120 query–key comparisons was $`2.34\times10^{-15}`$ or less. The scalar winner matched the full dilation at <i>Q</i> on every row. The [PyTorch replay](../../../tools/rbf-field/q48_torch.py) independently recovered scalar scores by dividing the dilated cosine distance by the query factor. Across all six readers the maximum absolute difference from the NumPy scores was below $`1.28\times10^{-12}`$, with no winner changes. Walsh mean squared norms were 0.050925 for opening, 0.002203 for voice, 0.001514 for first-name order, 0.000372 for directed role and 0.000263 for direction × voice. First-name order carries about 4.07 times the role energy here. Energy alone does not explain the reader's choice.

The [information study](#entropy) groups Q48 results with earlier estimates by measurement. The source benchmark for Q48 assumes that the sender knows the true direction.

The actual sender observes <i>X</i> and seeks a hidden <i>Y</i>. For fixed history and bank, the indirect calculation would average the cost over the posterior, $`\tilde d(x,a)=\sum_y P(y\mid x)d(y,a)`$, and minimize $`I(X;A)`$ subject to the mean cost. The current exact-source benchmark does not identify that posterior. Repeated deliveries, the query budget, EV02 traffic and the possibility of withholding an answer must remain explicit.

### Paired decision, uncertainty and bias

Each of 36 test blocks contributes 40 receiver trials and 100 paid inputs. The predeclared receiver comparison requires a five-point gain and a strictly positive lower endpoint against **every** frozen comparator plus no point loss in any voice × actor-position cell against nearest. Paid delivery requires five additional correct per 100 and a positive lower endpoint against gap and uniform, with no unsupported output and a one-sided 95% upper bound of at most 10% on unsafe blocks. Marginal simulated power was 0.8567 for a five-point effect under Gaussian paired block differences with SD 0.09. This is a planning sensitivity for one contrast. Passing all gates can be less likely.

Use 20,000 paired whole-block bootstrap draws, seed 4808 and central 97.5% intervals to split the two primary families. The main test is conjunctive within each family. Other contrasts are descriptive. With no unsafe blocks, the independent-block binomial upper endpoint $`1-0.05^{1/36}`$ is 7.98%. Treating repeated predicate menus as 12 independent units raises it to 22.09%. No population safety guarantee follows. Regrouping by menu gives [−1.04, +2.92] points for signed minus nearest and [0.00, +1.83] deliveries per 100 for expected minus gap. The held-out construction family and source design are fixed. Neither primary gate passed.

A [retrospective diagnostic](q48/pairs.json) supplies the correct event and both opposing messages. With margins $`m_+`$ and $`m_-`$ measured in the same direction convention, write $`A=(m_+-m_-)/2`$ and $`B=(m_++m_-)/2`$. Both within-event winners are right when $`A>|B|`$. Enforcing one answer per direction gives the correct assignment when $`A>0`$. This subtracts common order bias, at the price of privileged pairing. Nearest achieved 993/1,440 under this assignment versus 363 independent joint hits. The 630 corrected collapses cannot be credited to a single-message policy. A future bias estimate must work without seeing the paired message or the true event.

<a id="order"></a>

## Q48 validation · Which part of a role contrast changes with mention order?

Use the [frozen design](order/protocol.json) in the native 1,024-dimensional frame. For an event with two participants, hold opening and voice fixed. Let <i>a</i>, <i>b</i> be the unit embeddings of the two opposite semantic directions with the actor mentioned first. Let <i>c</i>, <i>d</i> be the corresponding embeddings with the actor last, keeping semantic direction in the same order. Define

```math
\begin{gathered}
f=a-b,\quad l=c-d,\quad C=\frac{f^\top l}{\lVert f\rVert\lVert l\rVert}, \\
e=\frac{f+l}{2},\quad o=\frac{f-l}{2}.
\end{gathered}
```

Swapping the two participants consistently negates both contrasts and preserves <i>C</i>. Reject zero contrasts. The sign of <i>C</i> distinguishes an obtuse angle from an acute one. A point at infinity $`[f:0]`$ identifies <i>f</i> and $`-f`$. The axis score <i>C</i><sup>2</sup> likewise loses orientation, and only $`C^2=1`$ establishes exact parallelism in this frame. Negative alignment alone does not imply a 180-degree reversal.

The two Walsh components <i>e</i>, <i>o</i> are even and odd under exchanging mention order. Both start from a difference under semantic reversal. Thus <i>o</i> measures an interaction between reversal and order. By the parallelogram identity,

```math
\begin{gathered}
T_i=\lVert e_i\rVert^2+\lVert o_i\rVert^2
=\tfrac12(\lVert f_i\rVert^2+\lVert l_i\rVert^2), \\
\lVert e_i\rVert^2-\lVert o_i\rVert^2=f_i^\top l_i.
\end{gathered}
```

The two endpoints are related. The count weights each comparison equally. The energy fraction weights by <i>T</i><sub><i>i</i></sub>, retaining contrast magnitudes after normalizing individual embeddings.

```math
\widehat p=\frac1n\sum_i \mathbf{1}\{f_i^\top l_i<0\},\qquad
\widehat\rho=\frac{\sum_i\lVert o_i\rVert^2}{\sum_i T_i}
=\frac12-\frac{\sum_i f_i^\top l_i}{2\sum_i T_i}.
```

Each negative dot product is exactly a case of greater odd than even energy. A high negative count can coexist with an energy fraction close to one half. These measurements share evidence. Neither measures the fraction of recognition errors caused by order.

The [first calculation](../../../tools/rbf-field/order_audit.py) checks the contrast dot product against the four squared distances. The [independent check](../../../tools/rbf-field/order_check.py) reads participant names and grammatical roles from text, orients each pair alphabetically and computes $`a^\top c+b^\top d-a^\top d-b^\top c`$ and $`T_i=2-a^\top b-c^\top d`$ directly from the Gram entries.

| Mention-order panel | Negative / 720 | Mean <i>C</i> | Mean <i>C</i><sup>2</sup> | Pooled odd share |
|---|---:|---:|---:|---:|
| [Q48 replay](order/historical.json) | 690 | −0.4887 | 0.2987 | 73.14% |
| [Fresh relative clauses](order/results.json) | 692 | −0.5232 | 0.3318 | 74.13% |
| Fresh pseudocleft variants | 690 | −0.4818 | 0.2844 | 72.62% |

[Block totals](order/blocks.json) keep every verb, including the exceptions. Resample 36 verb blocks with replacement 20,000 times (NumPy `default_rng`, seed 480726), recomputing both ratios of sums. Keep the same blocks across constructions. The primary central 97.5% percentile intervals are **91.67–99.44%** for the rate and **70.29–77.80%** for energy. Both lower endpoints exceed the frozen 50% thresholds. The interval level allocates 0.025 error per primary outcome. Both historical values fall inside the respective intervals. This supports the two majority effects without establishing equality of magnitudes.

For transfer, the descriptive intervals are 91.67–99.03% and 68.80–76.32%. The paired changes from relative to pseudocleft are −0.28 percentage points [−2.36, +2.08] for rate and −1.51 [−3.29, +0.33] for energy. The intervals describe block variation under this authored design. Each verb occurs with its own names, and neither the encoder nor the templates are resampled.

The modest squared cosines alongside the high negative rates argue against treating the two displacements as one axis with a deterministic sign flip. See [the data flow and replay](DATAFLOW.md#order).

<a id="q49"></a>

## Q49 · What a shared axis preserves

**A stable axis can encode the order of the names.** On the unseen former/latter construction, mean squared alignment across mention orders was 0.9903. Yet signed agreement with the neutral relation key averaged only 0.0002. Even a privileged assignment using both corrected messages got exactly 800/1,600 pairs right. This is the strongest counterexample in this run to treating axis stability as evidence of semantic direction.

[Derivation and original decision logic](#q49-plan) · [Stage results and replay](DATAFLOW.md#q49) · [Geometry](q49/geometry.json) · [Receiver results](q49/results.json)

### Two different alignment tests

For each fixed event, opening, voice and actor position, take the embedding of the forward message minus the embedding of its reversal. These **paired contrasts are for evaluation only**. The reader itself uses the single displacement from the candidate key center defined below. Let <i>f</i> and <i>l</i> be the paired contrasts with actor first and last. Compare them with each other and separately with the directed difference of the voice-averaged neutral keys. The cross-order columns average over 800 comparisons. The last two columns average over 1,600 contrasts. Each length ratio divides by that event’s neutral contrast length.

| Panel and representation | Negative across order | Mean cosine | Mean cosine² | Order-odd power | Mean key cosine | Length ratio |
|---|---:|---:|---:|---:|---:|---:|
| Relative, native | 768 | −0.5182 | 0.3208 | 73.65% | 0.1717 | 1.280 |
| Relative, mapped | 766 | −0.4953 | 0.2979 | 72.28% | 0.1691 | 1.310 |
| Former/latter, native | 800 | −0.9951 | 0.9903 | 99.76% | 0.0002 | 1.041 |
| Former/latter, mapped | 800 | −0.9945 | 0.9890 | 99.72% | 0.0002 | 1.067 |

In the limiting case <i>l</i> = −<i>f</i>, both projectors agree exactly. The component invariant to actor position vanishes. An anchor can be orthogonal to this shared line. For the 16-cell Walsh cube, masks 8 and 9 represent role and role × actor position. Summing power over the four role-containing masks with the position bit set gives the numerator of the following fraction up to the same factor as its denominator.

```math
R_{\mathrm{odd}}=
\frac{\sum\lVert f-l\rVert^2}
{\sum\bigl(\lVert f-l\rVert^2+\lVert f+l\rVert^2\bigr)}.
```

The native relative role and interaction powers were 0.000462 and 0.001996. Their signed mean projections on the unit key were 0.010676 and 0.000919. On transfer the powers were 0.0000011 and 0.001785, with signed projections 0.000024 and −0.004253. A large interaction can coexist with very little position-invariant role signal. Parseval residuals stayed below 3 × 10⁻¹⁶. The estimated map reduced cross-order axis agreement on both panels.

### What changed under the lens and the learned map

In the finite chart, positive dilations 1, 2.6736 and 7.1483 preserved contrast signs and axes and multiplied length by the dilation. The excluded pole is rejected. At the largest dilation the lifted relative chords retained mean squared alignment 0.9908 to their native chords with a mean length ratio of 0.5503. The scalar and explicit lens similarities agreed within 2.2 × 10⁻¹⁵. The RBF control used a softmax over 20 neutral slots at inverse temperature 32 and summed four slots per event. The maximum mass residual was below 7 × 10⁻¹⁶.

The separate Q49 reader holds the nearest unordered event fixed. It uses a four-way ridge grammar classifier with softmax scale 6 and four residual maps on all 1,024 coordinates. CPU PyTorch fitted the maps in float64 with 18 Adam steps at 0.012. We fixed the sign margin at 0.15, the axis, sign and log-size weights at 1, 3 and 0.06, and the numerical tolerance at 10⁻¹⁰. Development selected rank 8 and penalty 0.0001. The nonnegative fit gave weights (2.70642, 0) for cosine and signed projection. A zero second weight removes the direct length term. The bias model can still use the projection. Displacement length has no established interpretation as factual strength.

| Intervention | Complete relative pairs / 1,600 | Complete transfer pairs / 1,600 |
|---|---:|---:|
| Inferred sign flip | 328 | 275 |
| Nearest margin with estimated bias | 491 | 262 |
| Identity map with fitted readout | 431 | 267 |
| Shared rank 8 | 465 | 246 |
| Shared rank 32, matched map capacity | 476 | 230 |
| Omit axis loss | 456 | 243 |
| Omit sign loss | 466 | 243 |
| Omit log-size loss | 486 | 172 |
| Omit bias correction | 426 | 122 |
| Full model | 462 | 243 |

The axis-only score tied on all 1,600 primary pairs. Unit cosine and unnormalized projection gave the same uncorrected decisions because the scale factor was positive. Removing size loss improved the primary count but hurt transfer. There is no consistent gain attributable to any of the three losses over the simpler readers. The locked single role and grammar shuffles yielded 474 and 450 primary pairs. The latter shuffled fit-row probabilities globally. The [supplemental nulls](q49/null.json) instead permuted grammar labels within historical blocks or exchanged roles for whole events and repeated the two-rank selection on development only. Across 12 seeds per control, complete calibration pairs ranged from 0–74 for role shuffling and 52–73 for grammar shuffling out of 360. Rank eight won 4 and 6 times respectively. Zero scores include degenerate fits with no positive margin. These small descriptive checks supply no significance claim.

### Why subtracting the bias did not solve orientation

On one fixed score scale, the mean signed role term <i>A</i> fell from 0.06380 to 0.01875 while mean absolute common bias fell from 0.18663 to 0.03656. Mean paired margin rose from −0.12283 to −0.01780. Subtraction repaired 228 pairs but broke 192, including eight new complete swaps among formerly correct pairs. The mean margin and the number above zero answer different questions.

With the correct event in both calls and no ties, every pair is either both right, collapsed, or swapped. Write their counts as <i>C</i>, <i>K</i> and <i>S</i> out of <i>N</i>. Then

```math
\mathrm{hits}=2C+K=N+C-S.
```

Relative to nearest, the full model lost 37 complete pairs but eliminated 76 swaps, giving 39 extra individual hits. Relative to scalar it lost 73 complete pairs and eliminated exactly 73 swaps. The two therefore tie at 1,939 hits. Comparing the two corrected margins directly would recover 1,106 relative pairs, 800 transfer pairs and 200 passive return pairs. That calculation requires both messages and cannot be used by this receiver.

### S15 · One conditional information measurement

With both directions equally weighted for each event and bank, an identical returned symbol leaves one bit of uncertainty. Distinguishable symbols leave zero even if the roles are swapped. On 200 balanced passive pairs, conditional direction entropy was 40/200 = 0.20 bits for nearest, 34/200 = 0.17 for scalar and 46/200 = 0.23 for Q49. None had a complete swap here. Eleven returned contrasts projected negatively onto their neutral keys, with mean squared key alignment 0.2071 and mean length ratio 1.5872 across all 200. These geometric signs are distinct from the final decisions. The [paid comparison](DATAFLOW.md#q49) counts only correct, supported, ordered returns.

<a id="q49-plan"></a>

## Q49 · Original derivation

**Proposed experiment.** Can a receiver use a single embedding and a shuffled bank to recover the same event axis across constructions, choose the right orientation and retain a useful measure of strength? The test is whether both opposing messages succeed on separate calls and the improvement survives the text boundary. See the [stage plan and decision rules](DATAFLOW.md#q49-plan).

[Q48](#q48) separated event retrieval from direction. Nearest found all 2,880 visible events, yet only 363/1,440 pairs were wholly correct. The [fresh replication](#order) found 692/720 and 690/720 negative alignments. Mean squared cosines were only 0.332 and 0.284. A sign flip changes the signed cosine and leaves its square exactly fixed. A scalar rescaling also leaves the axis fixed. This motivates testing a change of axis against both simpler corrections. The observed 74.13% and 72.62% order-odd energy could include useful role information. Deleting the whole component would assume the answer.

### Axis, orientation and magnitude

In one frozen affine frame let <i>d</i> be a nonzero displacement. The line through two points with difference <i>d</i> has ideal point $`[d:0]=[-d:0]`$. It records the axis. With the frame's Euclidean metric and a unit reference direction <i>q</i>, use

```math
\begin{gathered}
r=\lVert d\rVert,\qquad P=\frac{dd^\top}{r^2},\qquad
\sigma_q=\mathrm{sign}(q^\top d),\\
a_q=q^\top Pq,\qquad
d=r\,\sigma_q\,\frac{Pq}{\sqrt{a_q}}\quad(a_q>0).
\end{gathered}
```

Here <i>P</i> is a rank-one orthogonal projector and <i>a</i><sub><i>q</i></sub> is squared alignment. The identity follows from $`Pq=d(d^\top q)/r^2`$. Store unit vectors and evaluate dot products without materializing a dense projector. An anchor orthogonal to the axis cannot resolve the sign. Flag zero length, unreliable anchor and near-orthogonality separately. Freeze numerical tolerances on calibration and count unresolved trials in the denominator. A simultaneous change of reference convention and answer labels must preserve the physical claim.

At S4 write the finite stereographic chart in homogeneous form $`[v:w]=[x-(p^\top x)p:1+p^\top x]`$. Dilation sends it to $`[sv:w]`$ and fixes each ideal point for $`s>0`$. The excluded pole gives an invalid all-zero tuple. Along any unbounded ray the spherical inverse approaches that same pole. Preserve the chart direction before lifting. Chords measured after lifting can rotate. Compare within the same frame, or after a reference-fitted map into one common frame. Keep antipodes distinct in the original sphere.

### Learn a correction from one observation

For each candidate event <i>e</i>, average the two neutral key voices separately for each direction to obtain $`k_{e,+},k_{e,-}`$. Set $`c_e=(k_{e,+}+k_{e,-})/2`$, $`t_e=(k_{e,+}-k_{e,-})/2`$ and $`q_e=t_e/\lVert t_e\rVert`$ when defined. These anchors are available for **every** candidate. Exchanging the two slots negates <i>q</i><sub><i>e</i></sub> and leaves <i>c</i><sub><i>e</i></sub> fixed.

On reference data only, fit a soft grammar classifier for voice and actor position, then a low-rank residual map per predicted grammar. Use out-of-fold grammar probabilities in fitting. One candidate displacement is

```math
z_e(x)=\sum_g \widehat p(g\mid x)
  (I+U_gV_g^\top)(x-c_e).
```

Start with identity and a shared map. Fit the separate maps against the signed neutral targets using three losses. For reference direction $`y\in\{-1,+1\}`$ use $`z=z_e(x)`$, $`u=z/\lVert z\rVert`$ and a fixed positive floor $`\epsilon`$ for the log.

```math
\begin{gathered}
L_{\rm axis}=1-(u^\top q_e)^2,\qquad
L_{\rm sign}=\max(0,\delta-y\,u^\top q_e),\\
L_{\rm size}=\left[\log
\frac{\lVert z\rVert+\epsilon}{\lVert t_e\rVert+\epsilon}\right]^2 .
\end{gathered}
```

Set <i>u</i> = 0 in the loss for a zero output. Report collapse separately. Choose rank, positive margin $`\delta`$, loss weights and regularization on development blocks. A neutral key is a proposed target, so also measure agreement across held-out constructions without using that target as the judge. Record the raw contrast lengths and their ratios to neutral lengths before and after correction. Unit normalization alone cannot test magnitude. Strength here means displacement length in the stated frame. Its value for prediction must be established separately.

Keep event retrieval fixed initially. For the retrieved event form an odd margin from the signed unit projection and the signed projection at original scale,

```math
m_e(x)=w_1 u^\top q_e+w_2 z^\top q_e .
```

Fit nonnegative weights on development rows. The first term tests orientation with alignment, and the second restores length. Compare against the original nearest margin and a calibrated margin with the same number of parameters. Select one direction by sign. An axis-only score necessarily ties the two slots and serves as a negative control.

### Distinguish bias removal from loss of role signal

Use paired **training** rows to form out-of-fold targets $`B=(m_++m_-)/2`$. Fit a regularized estimate $`b_e(x)`$ of this common component from each individual row, the candidate keys and inferred grammar. Enforce oddness under key-slot exchange by antisymmetrizing the regressor. Evaluate $`m'_e(x)=m_e(x)-b_e(x)`$ without a partner, gold event or grammar label. Recompute the following only after isolated decisions are frozen.

```math
\begin{gathered}
A' = A-\tfrac12(b_+-b_-),\qquad
B' = B-\tfrac12(b_++b_-),\\
\rho'=A'-\lvert B'\rvert,\qquad
\rho'-\rho=\lvert B\rvert-\lvert B'\rvert-\tfrac12(b_+-b_-).
\end{gathered}
```

For a correctly retrieved event in both calls, $`\rho'>0`$ means both directions are correct. Count ties explicitly. A lower absolute bias can still hurt if the estimates differ enough between directions. Report both terms on a common margin scale, including new swaps and destroyed correct pairs. The 630 retrospective repairs in Q48 used privileged information and give no guaranteed gain here.

For example, start at $`(m_+,m_-)=(3,1)`$. Both messages select the same direction. Subtracting (2, 2) gives $`(1,-1)`$ and both succeed. Subtracting (4, 0) gives $`(-1,1)`$ and both fail. Both corrections drive $`B'`$ to zero. Only the first preserves the sign of <i>A</i>.

### One information diagnostic

At the final S15 readback only, estimate $`H(D\mid E,\widehat Y,B_{\rm bank})`$ on the balanced return panel using the [existing conditional entropy definition](#entropy). Here <i>D</i> is true direction, <i>E</i> the true unordered event, $`\widehat Y`$ the receiver output including silence and $`B_{\rm bank}`$ the bank identifier. Give both directions equal weight. A consistent swap can leave zero uncertainty. Keep exact oriented hits and explicit swaps as the decision evidence.

<a id="axis"></a>

## Q49 validation · Which line carries the relation?

**Fresh result.** Across 800 comparisons of opposing role contrasts, all 800 cosines were negative. The mean signed cosine was −0.99536 and the mean of the squares was 0.99074. The frozen single-message reader scored 1,592/3,200 (49.75%). The [replication intervals](DATAFLOW.md#axis) support the original near-chance interpretation. The exact historical accuracy is above the new interval. [Measurements](axis/results.json) · [Original Q49 derivation](#q49-plan)

### Why the same projective line can track the wrong variable

Fix a pair of participants in a reference order A, B. Let <i>y</i> be +1 if A acts and −1 if B acts. Let <i>p</i> be +1 if the actor appears first in the opening roster and −1 otherwise. The roster order <i>o</i> is +1 for A then B and −1 for B then A. Thus <i>o</i> = <i>yp</i> and <i>y</i> = <i>op</i>. For one opening and voice, the four unit embeddings have the exact Walsh expansion

```math
x_{y,p}=C+yR+pT+ypO.
```

The coefficients are the four-cell means weighted by 1, <i>y</i>, <i>p</i> and <i>yp</i>. The lines of nonzero <i>R</i>, <i>T</i> and <i>O</i> describe the position-averaged role contrast, actor position and roster order. Orthogonality of the four sign patterns does not force the three embedding vectors to be perpendicular.

Take the positive-role embedding minus the negative-role embedding at each position. Then

```math
\begin{gathered}
f=2(R+O),\qquad l=2(R-O),\\
f^\top l=4(\lVert R\rVert^2-\lVert O\rVert^2).
\end{gathered}
```

Hence a negative cosine means the roster component has greater length than the position-averaged role component for that quartet. The actor-position component cancels in both contrasts. If <i>R</i> vanishes and <i>O</i> survives, the axes coincide and the signs reverse. The original statistic cannot measure <i>T</i>. This explains why one more sign correction on the same line can miss a second source of information.

For nonzero contrasts the two independent calculations used the projector overlap and its equivalent unit-distance form, with hats denoting normalization.

```math
\mathrm{tr}(P_fP_l)=(\hat f^\top\hat l)^2
=\left(1-\tfrac12\lVert\hat f-\hat l\rVert^2\right)^2.
```

Every contrast was defined. The former/latter roster component averaged 0.04423 in length, compared with 0.00209 for role and 0.01833 for actor position. Mean blockwise order-odd power was 99.77%. For the same events with repeated names the three lengths were 0.03010, 0.03510 and 0.01740. Only 280/800 comparisons remained negative. The lengths are averages of vector norms in the native normalized frame.

### Test candidate axes against independent wording

Construct each reference quartet with the same participants, a different opening and the key paraphrase. For each line compare the probe against a same-voice reference, a cyclically shifted event in the same block and the other voice of the correct event. The first three numeric columns are mean squared cosines on former/latter. The last is signed.

| Axis | Same event | Shifted event | Other voice | Other voice mean cosine |
|---|---:|---:|---:|---:|
| Roster order, O | 0.7785 | 0.1409 | 0.7685 | +0.8735 |
| Actor position, T | 0.3271 | 0.2758 | 0.0514 | −0.1822 |
| Role, R | 0.2281 | 0.0413 | 0.0749 | −0.2374 |

The roster contrast aligned positively with a bare “A and B met” versus “B and A met” contrast on 800/800 comparisons. Mean squared alignment was 0.3901. The shifted-event control retains the verb and may share a participant. Actor position is partly shared across events. It reversed sign against the opposite-voice reference in 720/800 cases. The small role contrast reversed in 770/800. The observations are conditional on these authored frames.

A plane can retain two lines without committing to their orientation. Orthonormalize roster and actor position within each quartet. For the resulting two-column bases <i>U</i> and <i>V</i>, the squared singular values of $`U^\top V`$ are squared principal cosines. Their means were 0.7821 and 0.3258 across 800 full-rank matched comparisons, versus 0.3062 and 0.1150 with the shifted event. A plane alone cannot label its two coordinates or fix either sign.

### What can be read from one message?

The probe quartet is only for retrospective measurement. For inference use the retrieved candidate's reference quartet, averaged across voices. For each reference component <i>v</i>, orient its unit vector by the reference slot convention. Score a single probe <i>x</i> by

```math
s_v=(x-C)^\top\hat v,\qquad
\hat y=\mathrm{sign}(s_O)\,\mathrm{sign}(s_T).
```

A zero projection is unresolved. Exchanging reference participant slots reverses <i>O</i> and <i>R</i> while preserving <i>T</i>. The product changes sign with the answer convention. One can also project directly on <i>R</i> or remove its component along <i>O</i> first. Removing that component produced 1,624 individual hits but only 42/1,600 complete pairs. This projection loses the interaction used by the product.

The [sign contingency table](axis/factors.json) gives an exact error identity. The product fails when precisely one sign is wrong. Correct roster and correct position gave 1,660 hits, and two wrong signs gave another 100. Of 1,440 errors, 124 involved only roster order and 1,316 only actor position. The 55.00% product accuracy tied nearest retrieval from the same expanded reference bank. Equal accuracy conceals 1,082 disagreements.

**Next test.** Estimate actor position from disjoint reference events within each voice, then compare the signed projection with and without a reference-fitted change of coordinates between voices. A pure sign flip can reverse the mean cosine but leaves the low 0.0514 squared alignment unchanged. Keep the roster axis fixed, infer voice from the probe, and test on untouched openings and predicates. Use matched nearest retrieval and the frozen product as controls. Report position errors, complete pairs and swaps before considering a receiver change.

<a id="q50"></a>

## Q50 · Can relative signs recover who acted?

Q49 found that reversing the roster could leave a line almost unchanged while its orientation reversed. Q50 tests whether the signs **between** coordinates can resolve this ambiguity in one observation. See the [blinded comparison and delivery test](DATAFLOW.md#q50), [fit](q50/model.json) and [numerical checks](q50/diagnostics.json).

### Which products can carry direction?

Each event has two banks, one per referential construction. Within a bank the eight keys vary by actor identity $`Y`$, voice $`V`$ and actor position in the opening roster $`P`$. Positive signs mean the first candidate acts, active voice and actor mentioned first, respectively. Roster order is $`YP`$. These are reference labels. The receiver never receives the probe's grammar, opposite sentence or event ID.

```math
\begin{gathered}
c=\tfrac18\sum_g k_g,\qquad h_g=(x-c)^\top(k_g-c),\\
s_A=\tfrac18\sum_g h_g\chi_A(g),\qquad
\chi_A(g)=\prod_{i\in A}g_i,\\
E=\sum_{A\ne\varnothing}s_A^2=\tfrac18\sum_g h_g^2.
\end{gathered}
```

The constant is zero by centering. A product has the required parity when its two index sets differ by Y alone. This follows by multiplying characters, which cancels repeated signs. Removing the vanished constant leaves exactly three unordered pairs.

```math
(P,YP),\qquad(V,YV),\qquad(PV,YPV).
```

An explicit fourth construction sign gives seven such pairs on sixteen keys. This is a separate control. Relabeling a reference coordinate is an algebraic symmetry. Rewriting an actual sentence can change every projection. The former does not guarantee robustness to the latter.

### The two folds and the missing sign

For one pair write $`a=s_i`$, $`b=s_j`$ and $`L=a^2+b^2`$. On nonzero coordinates the two-fold circle gives

```math
\begin{gathered}
U=\frac{a^2-b^2}{L},\qquad
V_{ij}=\frac{2ab}{L},\qquad
U^2+V_{ij}^2=1,\\
D_{ij}=\frac{L}{E}V_{ij}=2\left(\frac{ss^\top}{E}\right)_{ij}.
\end{gathered}
```

Here the subscript distinguishes the circle ordinate from grammatical voice. Interchanging the two coordinates flips U. Reflecting just one flips the ordinate. Reversing both leaves the pair unchanged. Zero pair energy gives no circle point, and zero total energy gives no projector. The implementation contributes zero in these cases. A zero decision margin is a tie. A global sign reversal of all scores remains invisible. Direction enters through the **relative** change under swapping candidate roles and the convention fixed by the references. Radius and reference-axis lengths are kept separately.

### A variance control for free

At fixed Y the conditional mean of the profile is $`Y s_Y`$. Its remaining three orthogonal coefficients are $`s_A+Y s_{YA}`$ for $`A\in\{P,V,PV\}`$. Using population variances over the four cells in each half gives

```math
\begin{gathered}
\mathrm{Var}(h\mid Y=y)=\sum_A(s_A+y s_{YA})^2,\\
\sum_A 2s_A s_{YA}=\frac{\mathrm{Var}(h\mid Y=1)-\mathrm{Var}(h\mid Y=-1)}{2},\\
\sum_A D_{A,YA}=\frac{\mathrm{Var}(h\mid Y=1)-\mathrm{Var}(h\mid Y=-1)}{2E}.
\end{gathered}
```

Equal weights therefore compare dispersion. The identity holds per bank before routing. Mixing unnormalized bank scores can change the decision because the banks need not have equal energy.

### A blind, signed margin

For event $`e`$ maximize cosine over the four neutral keys. Within that event use the same two reference banks for every new reader. For bank $`f`$ let $`t_f`$ be the maximum similarity to its eight keys.

```math
\begin{gathered}
\pi_f=\frac{\exp(120t_f)}{\sum_j\exp(120t_j)},\\
M=\sum_f\pi_f\sum_A(w_A^\top z_f)D^{(f)}_{A,YA}.
\end{gathered}
```

The reliability vector contains bank indicators, absolute normalized projections, radius, energy shares, absolute circle coordinates and contrast norms. All survive role exchange, so the margin changes sign. No free directional intercept is fitted. The logistic objective uses training-only root mean square scaling and ridge selected by four whole-menu folds. The gated three-pair fit has 54 coefficients. Controls include a fixed three-coefficient fit, a 28-coefficient unrestricted symmetric quadratic, direct role, nearest, a selector, three omissions and a hybrid. Capacity differs across these arms. The raw-product arm uses the same gate dimensions. Both the routing scale 120 and the soft retrieval scale 64 are fixed constants.

For the joint ranking diagnostic a uniform prior on the five events is reweighted by the exponential of 32 times their maximum neutral cosine. Each event receives its own conditional margin. The two directional masses are

```math
\begin{gathered}
p(e,+)=p(e)\frac{1}{1+\exp(-M_e)},\\
p(e,-)=p(e)-p(e,+).
\end{gathered}
```

No extra prior mass is assigned for construction variants. This identity conserves the vote. It cannot establish calibration or truth.

### What the numbers identify

On the 6,080 primary inputs the maximum errors in the circle norm, projector factorization and variance identity were respectively 6.66 × 10⁻¹⁶, 1.11 × 10⁻¹⁶ and 2.17 × 10⁻¹⁹. No pair had zero energy in the native banks. The directional masses summed to their event mass within 1.11 × 10⁻¹⁶, and total mass differed from one by at most 6.66 × 10⁻¹⁶. Simultaneous reciprocal and dilation Gram calculations agreed within 2.56 × 10⁻¹⁵.

| Pair in the former/latter bank | Mean energy share | Mean U | Mean signed circle ordinate | Single routed hits / 6,080 |
|---|---:|---:|---:|---:|
| Position × order | 38.13% | −0.678 | 0.0107 | 3,311 |
| Voice × role-by-voice | 55.46% | 0.972 | −0.0012 | 3,045 |
| Mixed | 6.38% | 0.754 | 0.0042 | 3,073 |

The remaining share belongs to direct role. Average signed ordinates can cancel in a balanced design. The second pair contains the most energy but the voice coordinate dominates its partner, and it gives only 50.08% correct on its own. Position × order gives 54.46%. Removing that pair drops the gated model from 1,195 to 516 complete pairs. Removing voice raises it to 1,367, removing mixed gives 1,199. None reaches the product's 1,490. These are refitted ablations.

The gated fit beats fixed weights by 3.16 percentage points on complete pairs, with a central 97.5% family interval of [1.81, 4.51]. Against equally gated raw products its difference is −0.20 points [−1.78, 1.35]. Equal weighting gets 1,297 complete pairs, scaling to unit reference axes gets 831, and the explicit seven-product construction control gets 411. The 15-center development search selected zero displacement for circular inversion. It scored 3,325 calls and 1,476 complete pairs, versus 3,297 and 1,470 for a threshold of 0.2. The shifted-circle control uses the polynomial decision sign on rescaled axes. Routing its continuous scores need not give the same answer as routing D. The results give no demonstrated advantage to the circle normalization or displacement.

### How fewer swaps can coexist with worse recognition

On a balanced pair with a correct unordered event and no silence there are three cases. Let B count both correct, C identical outputs and S both reversed, among N pairs. Then

```math
\mathrm{accuracy}=\frac{2B+C}{2N}=\frac12+\frac{B-S}{2N}.
```

The product gave (1,490, 331, 1,219). Gating gave (1,195, 894, 951). It removed 268 net swaps while losing 295 net complete pairs. Of the 1,219 product swaps, 321 became identical outputs, 33 became fully correct and 865 stayed swapped. This accounts for the small net loss of 27 calls and the much larger fall in complete pairs. The identity is inapplicable when wrong events, rejection or ties enter the denominator.

The four sign-error groups use the former/latter bank by design after prediction. In that bank the two signs cancel on 91 double errors and both are right on 3,231 calls, which gives 3,322 matched-product hits. Mixing both banks changes some signs. Against the routed product, gating repairs 428 and damages 22 calls in the position-only group. It repairs 20 and damages 453 in the neither-wrong group. On order-only errors it repairs 35 and damages 3, and on double errors it repairs 2 and damages 34. The total is 485 repairs for 512 losses.

### Can a change of voice be learned?

We fitted separate orthogonal maps for position and role on paired historical active and passive unit contrasts. In the 64-dimensional training span retained by singular value decomposition let A and B have the two sets of projected contrasts as rows. For the regularized one-sided map use

```math
A^\top B+0.1 I=U\Sigma V^\top,\qquad R=UV^\top.
```

Apply R to the active observation's projected residual, its transpose in the reverse direction and identity outside the fitted span. Only the observation moves. Hold the source roster score fixed when multiplying by the transported position score. This is a secondary diagnostic using the nearest construction and inferred voice, with gold voice shown separately.

Mean squared cross-voice alignment was 0.0973 for position and 0.1392 for role. The fractions of centered query energy outside those subspaces averaged 77.61% and 83.40%. Inferred voice was correct on 4,662/6,080. With inferred voice the position reader gave 2,924 hits across voices without correction, 3,156 after a sign flip and 3,347 after rotation. Rotation introduced 332 new swaps relative to identity even as total swaps fell from 1,418 to 1,198. Staying within the inferred voice gave 3,504 hits. Supplying true voice raised the rotated and within-voice scores to 3,466 and 3,620. For role alone the corresponding blind identity, flip, rotation and within-voice hits were 3,005, 3,075, 3,023 and 3,099. The useful comparison for the next test is local position evidence within voice versus a transported position axis.

Only S15 measures entropy. On balanced passive text, conditional on bank, unordered event and returned symbol, the two equiprobable inputs leave one bit precisely when they collapse. This gives 229/380 = 0.603 bits for gated, 81/380 = 0.213 for neutral nearest and 60/380 = 0.158 for scalar. A consistently reversed pair also leaves zero bits. [Correct verified delivery](DATAFLOW.md#q50) is therefore evaluated separately.

<a id="coverage"></a>

## Q50 validation · How many distinct directions survive verification?

The original comparison changed two variables together. The schedule selects **which messages to check**. The proposal chooses **which claim to verify** for each message. Both use the same EV02 verifier, short passive renderer and old nearest receiver. The [independent replication](DATAFLOW.md#coverage) crosses the two variables before measuring the result.

### Counting a direction once

Let $`S`$ be a schedule of 50 distinct message indices. Each message has an ordered event $`y_j`$ or no assertion, and the policy proposes $`a_j`$. For eligible direction $`t`$, let $`R_t`$ indicate that its fixed passive rendering is read correctly. Define

```math
\begin{gathered}
c_t = R_t\sum_{j\in S}\mathbf{1}\{a_j=y_j=t\},\\
H = \sum_t c_t,\qquad D=\sum_t\mathbf{1}\{c_t>0\},\\
H-D = \sum_t\max(c_t-1,0).
\end{gathered}
```

Only bound positive receipts earn credit. Here D counts distinct ordered returns within a family, unrelated to the earlier projector entry. H counts repetitions too. Re-embedding the fixed text gives one readback decision per direction. Repeated positives for that direction share the same success or failure. Treating the 50 checks as independent readback trials would understate dependence.

For a chosen endpoint let $`F_{ab}`$ use schedule a and proposal b, with zero denoting frozen value and native claims, and one denoting Q50. The two orders of changing the components yield the following average contributions and interaction.

```math
\begin{gathered}
C = \tfrac12[(F_{01}-F_{00})+(F_{11}-F_{10})],\\
S_* = \tfrac12[(F_{10}-F_{00})+(F_{11}-F_{01})],\\
C+S_* = F_{11}-F_{00},\\
I = F_{11}-F_{10}-F_{01}+F_{00}.
\end{gathered}
```

The original [receipt recount](coverage/history.json) gives 282, 350, 280 and 353 distinct directions in order 00, 01, 10, 11. The 71-direction increase splits into 70.5 from the proposed claim and 0.5 from the schedule, with interaction 5. These are averages of two controlled substitutions. The Q50 schedule itself uses estimated claims and confidence, so this arithmetic does not identify a unique causal feature of the model.

### Can arbitrary signs also cover many directions?

For an eligible readable direction t, keep the schedule and predicted unordered events fixed. Among m selected rows routed to its event, n truly express t. The policy assigns k of the m claims to t. Two label-free assignment mechanisms give exact conditional expectations. In the first, each row independently picks one of the two directions with equal probability. In the second, randomly reassign the k proposals among the m rows.

```math
\begin{gathered}
\Pr_{\mathrm{coin}}(c_t>0)=1-2^{-n},\qquad
\mathbb E_{\mathrm{coin}}c_t=n/2,\\
\Pr_{\mathrm{shuffle}}(c_t>0)=1-\frac{\binom{m-k}{n}}{\binom{m}{n}},\qquad
\mathbb E_{\mathrm{shuffle}}c_t=nk/m.
\end{gathered}
```

Empty groups contribute zero. Sum expectations over readable eligible directions. No independence across directions is needed. The first control asks whether a fair guess plus repeated opportunities would suffice. The second also preserves the number assigned to each role. Neither reranks messages after reassignment. These are conditional diagnostics, not competing fitted systems or permutation significance tests. Three independent fair guesses already give 87.5% probability of at least one correct claim when three suitable rows are available.

### Dependence on repeated statements

Each direction has eight authored forms. After purchases, retaining r uniformly sampled forms out of eight gives

```math
\begin{gathered}
\mathbb E D_r=\sum_t\left(1-\frac{\binom{8-c_t}{r}}{\binom{8}{r}}\right),\\
\mathbb E D_1=H/8,\qquad D_8=D.
\end{gathered}
```

A binomial coefficient is zero when the sample exceeds the available population. This sensitivity calculation holds purchases fixed and credits no replacement checks. It isolates the dependence of distinct coverage on repeated wording. It does not predict how a newly optimized policy would perform in a smaller corpus.

The source supports exactly three of the five visible unordered events, in both directions. We recomputed the same selected claims under all ten choices of supported triples. Every visible event is eligible in six choices. Thus the mean equals 0.6 times the score if all five were supported. This checks sensitivity to the realized support assignment, without treating ten versions of one family as ten independent observations.

### Measured effects on the fresh former/latter panel

For the four cells 174, 232, 173 and 232 the average proposal contribution was +58.5 and the average schedule contribution was −0.5. The interaction was +1. Per 100 inputs, paired 97.5% family intervals were [0.875, 1.375] for the claim contribution and [−0.077, 0.038] for the schedule. Holding the claim rule fixed while changing the schedule accounts for essentially none of the gain. The old policy delivered 174 distinct directions and 564 repeats. Q50 delivered 232 distinct and 452 repeats. The resulting change in total correct delivery was 58 − 112 = −54.

| Conditional comparison on each policy's own selected rows | Baseline | Q50 | Balanced factorial nearest |
|---|---:|---:|---:|
| Observed distinct | 174 | 232 | 274 |
| Fair direction expectation | 238.16 | 238.85 | 263.67 |
| Count-preserving shuffle expectation | 177.55 | 225.41 | 271.17 |
| Observed including repeats | 738 | 684 | 738 |
| Fair direction expectation including repeats | 656.50 | 658.50 | 660.00 |

On Q50's selected rows, its distinct advantage over the fair-coin expectation was −0.132 per family [−0.277, 0.010]. Against the count-preserving shuffle it was +0.127 [0.050, 0.203]. The gain over baseline therefore mixes two effects. Q50 proposes both directions much more often. Within those counts it also matches some directions to the right rows better than a shuffle. Its total correct delivery exceeded the fair-coin expectation by 0.490 per family [0.058, 0.933]. These intervals resample families around the exact expectations. They do not simulate the variance of individual random policies.

When one of eight forms is credited after purchase, Q50's distinct difference is −0.130 per family [−0.252, −0.012]. With two it is +0.202 [0.043, 0.359], with four +0.731 [0.523, 0.940], and with all eight +1.115 [0.846, 1.385]. A separate [reduced-pool test](coverage/sparse.json) removes variants **before** selection and recomputes the schedule. Both tests locate the limitation in repeated opportunities. Neither shows that a single unseen sentence reliably specifies who acted.

### The accounting limit at readback

Of 312 eligible ordered events, the fixed receiver can read 275 correctly. For those readable events, a failure falls into the first applicable category. No selected row expressing the direction reached the right unordered event, no selected proposal named the direction, or the proposal and evidence occurred on different rows.

| Disjoint count | Baseline | Q50 | Balanced factorial nearest |
|---|---:|---:|---:|
| Unreadable even with a correct receipt | 37 | 37 | 37 |
| No suitable selected row | 18 | 19 | 0 |
| No proposal for that direction | 70 | 16 | 0 |
| Proposal and evidence on different rows | 13 | 8 | 1 |
| Correct distinct | 174 | 232 | 274 |

The 54-direction reduction in missing proposals accounts for most of the 58-direction net increase. The 37 unreadable directions are a ceiling loss over the full bank. Among directions actually verified, the receiver lost 5, 31 and 37 respectively. A policy can appear to have better readback precision by concentrating on easy directions. For balanced factorial nearest, 311 distinct directions were verified. Of the 38 still missing from correct delivery, 37 failed at readback and one at the claim step.

### Did the policy reach more events?

Let A be the count of unordered events for which at least one direction was returned correctly, and B the count for which both were correct. For each event the number of correct directions is zero, one or two, so

```math
D=A+B,\qquad \Delta D=\Delta A+\Delta B.
```

The [post hoc transition tables](coverage/reach.json) index events by zero, one or two correct directions under the baseline (rows) and comparison (columns). They show the same mechanism on both panels. Historically the increase was −5 + 76 = 71. On fresh former/latter probes it was −1 + 59 = 58. In the repeated-name check it was 0 + 40 = 40. The gain measures completion of both directions when both are supported. It cannot be read as discovery of more unordered events. When only one true direction is present, B must vanish. The sparse simulation still finds a benefit with multiple versions, because repeated opportunities can also increase A in that different setting.

<a id="readback"></a>

## Q50 validation · What does 274/275 measure?

The [earlier coverage study](#coverage) defined a first success for each direction, regardless of repeats. To locate failures, distinguish the set of supported directions E, the subset V with at least one verified positive, and the subset R that the receiver would read correctly if sent. Let D be the count delivered correctly. The fixed short passive rendering and frozen receiver give one readback decision per direction.

```math
\begin{gathered}
D = |V\cap R|,\\
|E|-D = (|E|-|V|)+|V\setminus R|,\\
|E|-D = (|E|-|R|)+|R\setminus V|.
\end{gathered}
```

The first partition follows the data flow. It charges an unverified direction to acquisition first. The second fixes the receiver ceiling first. A direction that is both unreadable and unverified belongs to different categories in the two partitions. Never add the two partitions together.

The historical [independent recount](readback/history.json) gives 312 eligible, 311 verified, 275 readable and 274 delivered. Its two partitions happen to be 1 + 37 and 37 + 1. The fraction 274/275 measures how much of the receiver's attainable coverage the purchase policy reached. Receiver accuracy conditional on a distinct verified direction is 274/311. End-to-end coverage is 274/312. The [replication](DATAFLOW.md#readback) reports all three.

### Which voice wins a role comparison?

For one passive return within its correct unordered event, call its similarities to the active and passive keys for the intended direction a and b. Call the corresponding opposite similarities c and d. Under nearest retrieval the signed role margin is

```math
\begin{gathered}
m = \max(a,b)-\max(c,d)\\
= (b-d)+[a-b]_+-[c-d]_+,\\
[z]_+=\max(z,0).
\end{gathered}
```

This separates the passive-only decision from the extra advantage either direction gets from its active key. A positive passive margin with negative m is a reversal induced by voice competition within the event. A negative passive margin means the passive keys alone already prefer the reversal. A different unordered winner is a separate failure. A tie at tolerance $`10^{-10}`$ gives silence.

For a fully observed event pair let $`m_1,m_2`$ be the two intended-direction margins just defined. Relative to a single canonical slot their signs are $`m_1,-m_2`$. The common bias B and directed contrast S are

```math
B=\frac{m_1-m_2}{2},\qquad S=\frac{m_1+m_2}{2}.
```

With the correct event and away from ties, $`S>|B|`$ yields both correct, $`S<-|B|`$ gives a full swap and $`|B|>|S|`$ collapses both to one answer. This diagnostic uses both returns only after the blind predictions are sealed. Each actual receiver sees one message.

### Why sparsity can change measured readback

For direction t let $`r_t`$ be the fixed binary readback result, and $`v_t(k)`$ the probability of obtaining at least one positive under a random pool of k variants and its check budget. Then

```math
\begin{gathered}
\mathbb E D(k)=\sum_{t\in E}v_t(k)r_t,\\
\mathbb E L_{\mathrm{before}}(k)=\sum_{t\in E}(1-v_t(k)),\\
\mathbb E L_{\mathrm{after}}(k)=\sum_{t\in E}v_t(k)(1-r_t).
\end{gathered}
```

The pooled fraction of distinct verified directions read correctly weights each direction by its purchase probability. Removing variants can change these weights. It cannot change the fixed receiver's answer to an identical text with identical keys. Repeated trials estimate the weights, and uncertainty is computed by resampling whole families. To test the receiver directly, replace its scoring rule on the same receipts. To test wording, render the same verified tuples and embed the new sentences separately.

### Positive paired orientation can coexist with identical answers

The [post-join contrast audit](readback/contrast.json) restricts the intended event to its two passive keys. Let the two returned unit vectors be $`y_1,y_2`$ and the corresponding passive keys $`k_1,k_2`$. Put $`d=k_1-k_2`$. Then

```math
\begin{gathered}
m_1=y_1^\top d,\qquad m_2=-y_2^\top d,\\
S=\tfrac12(y_1-y_2)^\top d,\qquad
B=\tfrac12(y_1+y_2)^\top d.
\end{gathered}
```

A positive S says the first message scores higher than the second along the signed key contrast. To decode both correctly with a single zero threshold, S must also exceed the absolute bias. For example, canonical scores 0.008 and 0.002 give S = 0.003 and B = 0.005. Both select the first direction even though their ordering is correct.

| Within-event diagnostic | Original 156 supported pairs | Fresh 150 supported pairs |
|---|---:|---:|
| Positive contrast using the maximum across voices | 154 | 150 |
| Positive contrast using only passive keys | 156 | 150 |
| Same answer using only passive keys | 35 | 23 |
| Mean signed cosine between return and passive key contrasts | 0.691 | 0.726 |
| Minimum signed cosine | 0.245 | 0.394 |

The all-positive result is specific to the passive-key contrast in these two synthetic panels. It uses the opposite message for analysis and supplies no single-message accuracy guarantee. The actual two-voice receiver on fresh data produced 126 complete pairs, 24 collapses and no full swaps. Median S was 0.01101 on complete pairs versus 0.00510 on collapses. Median absolute B was 0.00347 versus 0.00721. One failed direction lost to the opposite active key and 23 lost to the opposite passive key.

### Estimating the offset without the opposite observation

For an event mean reference vector h, the centered passive score is $`(y-h)^\top d`$. Taking h as the midpoint of the two unit passive keys **cannot change the margin**, since

```math
\tfrac12(k_1+k_2)^\top(k_1-k_2)
=\tfrac12(\|k_1\|^2-\|k_2\|^2)=0.
```

Two nontrivial reference-only alternatives hold the retrieved event fixed. The prespecified mean of two neutral roster sentences in opposite name orders repaired 17 of the original 24 errors and lost 11 correct calls, giving 282/300. A post hoc mean of the two passive paraphrase keys with the same report prefix repaired 16 and lost seven, giving 285/300. Its gain was 0.18 per family [−0.06, 0.46]. Neither interval excludes zero. Using the true return midpoint would expose the opposite probe. It is excluded from inference.

The one-form sparse run had 107 distinct verified directions. All were also verified in the dense run and the same seven failed in both. Of 193 directions verified only in the dense run, 17 failed there. The observed 93.46% sparse versus 92.00% dense conditional accuracy difference is fully accounted for by which directions reached readback.

[Jump to the Q51b follow-up](#q51b)

<a id="q51"></a>

## Q51 · Can a single observation reveal common directional bias?

[Protocol and decisions](DATAFLOW.md#q51) · [Fitted coefficients](q51/model.json) · [Frame-specific fits](q51/frames.json) · [Paired diagnostics](q51/cross.json)

### A threshold can repair a collapse only when the scores are ordered

Use arbitrary candidate slots $`+`$ and $`-`$ for a fixed unordered event. Let $`m`$ be the score for the first slot minus the score for the second. The subscripts below refer to the true slot of each probe. Holding opening, voice and the order of the two names fixed, assign the action first to one person and then to the other. This changes which of “former” and “latter” names the actor. Only the evaluator and historical training code may join these two probes.

```math
\begin{gathered}
B=(m_++m_-)/2,\qquad S=(m_+-m_-)/2,\\
m_+=B+S,\qquad m_-=B-S.
\end{gathered}
```

A shared preference for a candidate slot contributes to $`B`$. A positive $`S`$ means the decision scores rank the two observations in the right order. It can include grammatical effects specific to the intervention. Pairing by the actor's position instead changes the order of the names and yields a different decomposition on the very same rows.

Subtracting the same $`b`$ from both margins succeeds on both exactly when $`S>|B-b|+\epsilon`$, conditional on correct event retrieval. Here $`\epsilon=10^{-10}`$ and ties abstain. For $`S\leq0`$ no common translation can repair both. Observing one margin alone cannot distinguish $`B+t`$ and $`S-t`$ from $`B`$ and $`S`$ on a positive row. The estimate is a prediction under a reference distribution. It cannot identify an unrestricted offset.

### Distinguish a shared translation from changing the direction signal

At inference, apply $`m'(x)=m(x)-\hat b(x,R)`$ once. Two independent calls may predict different offsets. The exact accounting is

```math
\begin{gathered}
B'=B-(\hat b_++\hat b_-)/2,\\
S'=S-(\hat b_+-\hat b_-)/2,\\
\min(m'_+,-m'_-)=S'-|B'|.
\end{gathered}
```

Reducing the mean square of $`B'`$ is insufficient. For example, setting $`\hat b=m`$ erases both quantities. The evaluator checks the strict identity on every eligible pair and recombines $`(B',S)`$ and $`(B,S')`$ separately. These hybrids require the opposite probe and cannot be deployed. Their hit changes need not add because thresholding is nonlinear.

### What each call can use

The [scorer](../../../tools/rbf-field/q51_model.py) first retrieves the event by maximum similarity over four neutral keys. For each role the proposal picks its own most similar key across eight variants. Its margin is $`x^\top d`$ for the difference $`d`$ between the winning endpoints, averaging tied endpoints within numerical tolerance. Different observations can select different endpoints. For the corrected receiver $`d`$ always compares two passive keys. The default receiver maximizes over both voices. Include the passive-only arm to separate the voice restriction from the offset.

The midpoint of two unit scoring keys gives a zero offset on their own contrast since $`(k_++k_-)^\top(k_+-k_-)=0`$. Instead form eight context centers from references with the same wording style, voice and name order but opposite semantic roles. Reverse the actor-position index on the second slot to align name order. For center $`c_j`$, define $`h_j=c_j^\top d`$. The selected proposal uses

```math
\begin{gathered}
x_\perp = x-d\,\frac{x^\top d}{\max(d^\top d,\epsilon)},\\
w_j = \frac{\exp(120\,x_\perp^\top c_j)}
{\sum_l\exp(120\,x_\perp^\top c_l)},\\
f_t = \sum_j w_j h_{j\mathbin{\oplus}t},
\qquad t\in\{0,1,2,4\}.
\end{gathered}
```

The index masks select the current context or toggle order, voice or wording. Other regressors project the Q43 sentence mean, Schema.org reference mean, repeated-name mean and neutral mean onto $`d`$. This removes the direct margin from context selection for nondegenerate fixed $`d`$. Winning endpoints can still depend on the observation. Swapping slots negates $`d`$ and all signed regressors while merely permuting the context weights. This is why the score can change sign even when the projective axis and energy stay fixed.

The receiver uses unprojected context weights, additional former/latter, active and pooled-order reference projections, and one joint voice-and-style toggle. Its local estimate shrinks toward the historical sentence estimate using $`\rho=\min(1,\max(0,2(\max_j w_j-1/8)))`$. This is a concentration heuristic. It has no probability calibration guarantee.

### Historical fitting and selection

Within each training fold of [the two earlier validations](DATAFLOW.md#coverage), fit separate regressions for proposal and passive return. Each member uses only its own features $`f`$. For paired feature difference $`\Delta f_i=f_{i+}-f_{i-}`$ and stacked design $`X`$, the objective is

```math
\begin{gathered}
\sum_i\sum_{a\in\{+,-\}}(f_{ia}^{\top}\theta-B_i)^2\\
\quad +2\sum_i(\Delta f_i^\top\theta)^2\\
\quad +\left(0.01\,\frac{\mathrm{tr}(X^\top X)}{p}+10^{-16}\right)\|\theta\|^2 .
\end{gathered}
```

Here $`p`$ is the number of features. The penalty targets variation between the two predicted offsets. An ablation drops it. Both stages have equal numbers of pairs per family within stage. Selection maximized held-out sparse delivery among corrections losing at most one percentage point of positive contrast in each stage, with orientation and smaller feature sets as tie breakers. The selected combination yielded 213 versus 194 deliveries and **337 versus 339** correct proposals in historical folds. The prespecified fresh orientation gate guards against promoting a delivery gain driven by selection.

For the occupancy comparison use the difference of within-event log-sums of exponentiated factorial similarities divided by 32. Fit its offset again. With event mass $`p_e`$, assign the selected event $`p_e\,\mathrm{sigmoid}(32m')`$ and its complement within $`p_e`$. Keep all other events fixed. An empty event stays empty.

### A related class-geometry identity

For class $`i`$, average unit reference rows to obtain $`\mu_i=r_i k_i`$ where $`k_i`$ is the unit centroid. With scoring contrast $`k_i-k_j`$, the half-sum and half-difference of the two reference class mean scores are

```math
\begin{gathered}
B^R_{ij}=(r_i-r_j)(1-k_i^\top k_j)/2,\\
S^R_{ij}=(r_i+r_j)(1-k_i^\top k_j)/2 .
\end{gathered}
```

These follow by expanding two inner products. Unequal mean lengths predict a shared score displacement on references. They can also reflect sample size and class heterogeneity. For a complete graph with equal edge weights, fitting $`\phi_i-\phi_j`$ to the antisymmetric offsets under $`\sum_i\phi_i=0`$ gives $`\phi_i=C^{-1}\sum_j B^R_{ij}`$ by the normal equations. Subtract $`\phi_i`$ from each class score before taking the maximum. Arbitrary pair offsets need not sum to zero around cycles.

On [O*NET](q51/ontology.json), global mean subtraction reduced pair-offset RMSE from 0.03690 to 0.03064 and raised macro recall from 55.80% to 57.26%, yet it repaired 16 titles and damaged 40. The coherent length correction repaired one and damaged four. Class-pair bias, class balance and total correct decisions answer different questions. None of the class probes supplies role supervision.

### Fresh evidence for and against the offset hypothesis

The [paired audit](q51/results.json) covers all eight forms of each supported direction, independent of the one-form purchase experiment. Each pairing uses the same 10,992 statements. The sign and bias columns condition on both unordered events being retrieved correctly. Invalid event pairs cannot count as complete. Bias RMSE is the square root of the mean of the squared pair midpoints.

| Pairing and score | Both events correct | Positive $`S`$ | Both roles correct | Same answer | Full swap | Bias RMSE × 1,000 |
|---|---:|---:|---:|---:|---:|---:|
| Fixed roster, nearest | 5,494 | 3,966 | 884 | 4,449 | 161 | 1.4146 |
| Fixed roster, corrected | 5,494 | 3,911 | 871 | 4,440 | 183 | 1.4053 |
| Fixed actor position, nearest | 5,492 | 3,112 | 2,799 | 617 | 2,076 | 0.5342 |
| Fixed actor position, corrected | 5,492 | 3,090 | 2,759 | 662 | 2,071 | 0.5312 |
| Passive returns, nearest across voices | 687 | 676 | 560 | 121 | 6 | 6.2789 |
| Passive returns, passive keys | 687 | 687 | 584 | 103 | 0 | 6.7828 |
| Passive returns, passive keys and correction | 687 | 687 | 617 | 70 | 0 | 6.0180 |

On fixed rosters the proposed correction lost 97 positive contrasts and gained 42, a net −55 [−81, −29]. The lower bound was −1.47 percentage points over all 5,496 scheduled pairs, below the −1 point safeguard. The paired change in the sum of squared biases was $`-1.44\times10^{-4}`$ with a 95% interval from $`-3.54\times10^{-4}`$ to $`6.01\times10^{-5}`$. The unpenalized fit reduced bias RMSE further to 1.2487 in the table's units but retained only 3,817 positive contrasts. Even the single-form Brier score at fixed inverse temperature 32 moved from 0.249031 to 0.249068, counting wrong events as unit loss.

The [diagnostic substitution](q51/cross.json) isolates what happened to the two coordinates. In the proposal row, both events were correctly retrieved for 5,494 pairs. At return, all 687 were. The passive comparison holds the key voice fixed.

| Correct calls | Original $`(B,S)`$ | Common part only $`(B',S)`$ | Separation only $`(B,S')`$ | Joint $`(B',S')`$ |
|---|---:|---:|---:|---:|
| Proposal on valid pairs | 6,217 | 6,196 | 6,197 | 6,182 |
| Passive return | 1,271 | 1,304 | 1,271 | 1,304 |

At proposal the shared component alone repaired 226 and damaged 247 decisions. At return it repaired 47 and damaged 14. Replacing only the signed separation exchanged one correct and one wrong return. The aggregate gain of 33 on the full passive bank is reproduced by the common component. This substitution is diagnostic evidence for an offset effect specific to passive readback. It does not give the receiver either counterfactual.

On the original 525 verified directions, [receiver-only comparisons](q51/receiver.json) separate the +24 into +10 [4, 17] from restricting keys to passive and +14 [6, 23] from correcting that margin. Compared with the simple Q43 sentence-mean correction the selected receiver gained just two [−2, 6]. On the new 525 receipts they tied. These post-hoc 95% family intervals use the primary resampling schedule without multiplicity adjustment. There is evidence for the passive offset, but little evidence here that learning the more complex context rule adds value over the global sentence control.

Finally, the S15 neutral-key Gibbs distribution on all supported passive returns at inverse temperature 32 had mean event, conditional role and conditional voice entropies of 0.381, 0.985 and 0.884 bits respectively, summing before rounding to 2.249 bits. The near-one-bit role entropy describes this fixed temperature. It can coexist with high argmax accuracy when margins are small and consistently signed.

<a id="q51b"></a>

## Q51b · Estimating the offset on a grammatical axis

[Experiment](DATAFLOW.md#q51b) · [Historical fit](q51b/model.json) · [Implementation](../../../tools/rbf-field/q51b_model.py)

Q51 used a different winning key for each role and sometimes a different contrast vector for each query. A common shift is easier to define on a fixed axis. Q51b uses two historical axes, one for **which name is the grammatical subject** and one for **whether that subject acts or receives the action**. In “A and B met, and the former was helped by the latter,” A is the first name and the subject, yet B acts. Learning the subject alone would systematically reverse passive clauses.

### A constraint that prevents erasing the entire margin

For the subject fit, pair historical observations at fixed names in order, predicate, opening and voice. Put the first-name subject first in each pair. For the voice fit, keep the subject position fixed instead and put the active clause first. These are supervised contrasts constructed on Q51 history alone. For either fit, write

```math
\begin{gathered}
c_i=\frac{x_{i+}+x_{i-}}2,\qquad d_i=\frac{x_{i+}-x_{i-}}2,\\
\mu=\frac1n\sum_i c_i,\qquad d=\frac1n\sum_i d_i .
\end{gathered}
```

The direct score uses $`w_0=d/(d^\top d)`$ when $`d\ne0`$. A linear correction $`b^\top(x-\mu)`$ leaves mean historical half-contrast unchanged if $`b^\top d=0`$. Set $`w=w_0-b`$. The new [fit](../../../tools/rbf-field/q51b_train.py) minimizes the sum of squared midpoint offsets and squared deviations of individual half-contrasts from one, with a ridge penalty.

```math
\begin{gathered}
C=\sum_i (c_i-\mu)(c_i-\mu)^\top\\
{}+\sum_i(d_i-d)(d_i-d)^\top + 0.01 I,\\
\min_{w^\top d=1} w^\top C w .
\end{gathered}
```

Stationarity gives $`Cw=\lambda d`$. Positive definiteness and the constraint determine the solution uniquely.

```math
\begin{gathered}
\boxed{w=\frac{C^{-1}d}{d^\top C^{-1}d}},\\
\widehat B(x)=(w_0-w)^\top(x-\mu),\\
m'(x)=w^\top(x-\mu).
\end{gathered}
```

The implementation solves a linear system and guards near-zero denominators. A zero mean contrast supplies no axis and yields a zero score. The unit constraint applies to nondegenerate fits. It protects the **mean reference contrast** only. In particular the fitted direction is also the normalized ridge discriminant obtained from all centered historical rows, since their half scatter differs from $`C-0.01I`$ by $`n dd^\top`$, constant in the constrained objective. The paired construction gives the loss a bias interpretation. Accuracy alone cannot distinguish that interpretation from ordinary supervised discrimination.

### Composing one direction

Retrieve the unordered event as in Q51. For each physical roster order average the four pronoun keys spanning two actors and two voices. Let $`o`$ be the sign of the query's similarity difference between those two averages, $`v`$ the corrected active-positive voice score and $`t_0,t`$ the direct and corrected first-subject scores.

```math
\begin{gathered}
m_0=o\,\mathrm{sign}(v)\,t_0,\\
m_1=o\,\mathrm{sign}(v)\,t,\\
m_0-m_1=o\,\mathrm{sign}(v)\,\widehat B_{\mathrm{subject}}(x).
\end{gathered}
```

Exchanging the two event slots flips $`o`$ and both margins, preserving the physical claim. Neither subject nor voice is read from text or row number at inference. Two sign errors can cancel. The saved error counts therefore use three bits, weighted 4 for roster, 2 for voice and 1 for subject. Event errors are separate. The direct comparison holds both roster and the fitted voice fixed. Comparing the entire score with factorial nearest tests a change in direction estimation, since those score units differ.

For a held-out role pair, let $`h_\pm=m_{0,\pm}-m_{1,\pm}`$. The evaluator can separate the effect of the mean correction from the effect of changing the contrast.

```math
\begin{gathered}
B_1=B_0-\frac{h_++h_-}{2},\\
S_1=S_0-\frac{h_+-h_-}{2},\\
\text{both correct}\iff S_1>|B_1|+\epsilon .
\end{gathered}
```

The last equivalence assumes both unordered events are right and uses $`\epsilon=10^{-10}`$ for abstention. The two corrections need not coincide, even within one roster. The following comparisons condition on both events being right and resample whole families, recomputing the valid-pair denominator each time. Opposite messages enter only the evaluation.

### What the correction recovered

| Fixed roster and panel | Valid pairs | Positive $`S`$ | Complete | Same answer | Full swap | RMS bias | Mean $`S`$ |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Primary](q51b/primary.json), direct | 5,376 | 4,424 | 1,107 | 4,048 | 221 | 3.236 | 0.646 |
| Primary, corrected | 5,376 | 4,419 | 2,123 | 2,852 | 401 | 1.610 | 0.635 |
| [Replication](q51b/replication.json), direct | 1,536 | 1,369 | 309 | 1,188 | 39 | 3.222 | 0.797 |
| Replication, corrected | 1,536 | 1,363 | 550 | 912 | 74 | 1.667 | 0.760 |

Mean squared bias changed by −7.878 [−9.465, −6.408] and −7.604 [−10.970, −4.765] in squared historical half-contrast units. Positive contrast changed by −0.093 [−0.428, 0.223] and −0.391 [−0.911, 0.130] percentage points, clearing the −1 point safeguard in both. The primary comparison gained 26 positive contrasts and lost 31. Replication gained 5 and lost 11. The cost of resolving same-answer pairs is visible in the increase in full swaps. In the primary run 332 of 401 swaps were active clauses, compared with 55 of 74 in replication.

| Evaluator substitution on the same pairs | Direct $`(B_0,S_0)`$ | Offset alone $`(B_1,S_0)`$ | Contrast alone $`(B_0,S_1)`$ | Joint $`(B_1,S_1)`$ |
|---|---:|---:|---:|---:|
| Primary correct calls / 10,752 | 6,262 | 7,111 | 6,231 | 7,098 |
| Replication correct calls / 3,072 | 1,806 | 2,026 | 1,792 | 2,012 |

In this decomposition, changing the midpoint alone accounted for the full net gain and slightly more. Changing only the contrast lost 31 and 14 calls. The two effects interact at the decision boundary. In the primary panel the joint change repaired 2,476 calls and harmed 1,640. Pairing those same observations at fixed actor position changes the interpretation. Under that pairing, primary full swaps fell from 1,853 to 1,396 and replication swaps from 523 to 408. The two pairings share every observation.

**The sparse mechanism gate still failed.** Keeping the direct reader's exact purchases and rechecking corrected claims changed primary verifications from 543 to 565, a gain of 22 [−20, 65]. Replication changed from 163 to 164, a gain of 1 [−24, 26]. The original nearest queue also failed the strict positive lower bound, with gains of 50 [0, 100] and 8 [−17, 33]. Thus the full paired inventory supports suppression of shared bias, while sparse, fixed-selection verification remains unresolved.

### What still limits the reader

The three signs can fail together. Of 10,752 supported primary calls, 6,494 had all three signs right and another 604 had two errors that canceled. Subject alone was wrong on 2,282, voice alone on 1,022 and order alone on 327. All three were wrong on 23. The corresponding replication counts were 1,905, 107, 818, 144, 97 and 1. A correct product is insufficient evidence that its grammatical components were individually recovered.

On the primary one-form rows the direct reader oriented 792, the corrected reader 888, and using the raw voice sign with corrected subject oriented 910. In replication the three counts were 234, 235 and 235. These are diagnostics with no reselection. The fixed-link Brier scores use inverse temperature 32 for nearest cosine differences and 1 for the new normalized margins. They changed from 0.2481 to 0.2339 and 0.2484 to 0.2454. They depend on these choices. At the single S15 entropy checkpoint, mean event, conditional role and conditional voice entropies were 0.277, 0.984 and 0.861 bits on primary and 0.290, 0.980 and 0.802 on replication. These describe the neutral-key distribution at inverse temperature 32.

<a id="q52"></a>

## Q52 · A single-observation choice between two signed readers

[Dataflow and denominators](DATAFLOW.md#q52) · [Model](../../../tools/rbf-field/q52_model.py) · [Fitting](../../../tools/rbf-field/q52_fit.py) · [Protocol](q52/protocol.json) · [Paired diagnostics](q52/diagnosis.json) · [Wording control](q52/bridge.json)

**The corrected passive receiver improved both held-out panels on identical evidence.** The proposed grammar-dependent switch helped substantially on one panel. The other panel lost five correct proposals. This separates recovery of an already verified direction from inferring that direction in the first place.

### One observation and a fixed bank

Write $`x`$ for the unit query and $`e`$ for the event selected by maximum similarity to four short keys. The two slots of $`e`$ are $`+`$ and $`-`$. Let $`K_{e,+},K_{e,-}`$ each contain the eight corresponding longer keys. The nearest margin is

```math
m_N(x)=\max_{k\in K_{e,+}} x^\top k-\max_{k\in K_{e,-}} x^\top k .
```

Within the eight former/latter keys across both roles and voices, average separately by the physical order of the two names. Let $`c_+`$ put the canonical first name first and $`c_-`$ put it second. The residual and roster contrast are

```math
z=x-\frac{c_++c_-}{2},\qquad o=x^\top(c_+-c_-).
```

The reference centroid is available before inference. It does not require a second sentence. On historical rows fit four affine scores of $`z`$ for voice $`v`$, subject position $`t`$, construction $`g`$ and assertion $`a`$. With $`V=1`$ for passive and $`L=1`$ for the actor listed last, the voice and subject targets are $`1-2V`$ and $`1-2(L\oplus V)`$. In particular, passive voice reverses the correspondence between subject and actor. The first two scores use former/latter training examples. The other two use all historical training rows. Centered ridge penalties are 0.01 and 0.1 respectively, with unpenalized intercepts.

```math
\begin{gathered}
u=\mathrm{sign}(o)\,\mathrm{sign}(v)\,t,\\
h=(|t|, |v|, |o|, m_N\,\mathrm{sign}(u), |m_N|,g).
\end{gathered}
```

On the separate calibration families, fit a logistic prediction $`p`$ of the candidate sign being correct, conditional on a visible and correctly retrieved former/latter event. Standardize $`h`$ on those rows and minimize summed log loss plus the squared coefficient norm including the intercept. With numerical tolerance $`\epsilon=10^{-10}`$ the trust and switch indicators are

```math
\begin{gathered}
T = \mathbf{1}\{g\ge 0.45,\ |v|>0.12,\ |o|>\epsilon,\ |u|>\epsilon\},\\
I = T\,\mathbf{1}\{p\ge 0.55,\ m_N u<0\},\\
m_* = (1-I)m_N+Iu.
\end{gathered}
```

A tied event or $`|m_*|\le\epsilon`$ abstains. Exchanging slot conventions negates $`o,m_N,u,m_*`$ and leaves $`z,h,p,T,I`$ unchanged. This is an equivariance check. A correct sign can still arise from two factor errors. The cosine difference and ridge output have different units. Use the sign for the switching decision. Combining their squared magnitudes into one bias estimate would be invalid.

Under $`T=1`$, use $`c=p`$ when $`u`$ and $`m_*`$ agree in sign and $`c=1-p`$ otherwise. Outside trust use $`c=\sigma(\min(350|m_N|,2))`$, with $`\sigma`$ the logistic function. Abstentions have zero confidence. If a switch occurs anywhere in the pool the experimental priority is $`c\,\sigma(4a)`$, descending. Otherwise retain the Q48 ranks. Each round considers one observation per proposed slot. This score ranks checks and has no guarantee of factual calibration. Proposals are single-observation functions. A purchase decision also depends on the competing proposals and budget.

### Separating the three interventions

Let $`D_{ijk}`$ count distinct supported directions surviving schedule $`i`$, proposal $`j`$ and reader $`k`$. Zero denotes the nearest baseline at each stage. One denotes the experimental schedule, experimental proposal or passive correction, respectively. Every schedule and proposal combination gets its own source checks. The receiver operates on the verified passive output alone with its bank. For fixed base and experimental schedules the matrices below use proposal as the row and receiver as the column.

```math
\begin{gathered}
D_{0,:,:}^{\mathrm{primary}}=\begin{pmatrix}198&208\\243&258\end{pmatrix},\\
D_{1,:,:}^{\mathrm{primary}}=\begin{pmatrix}242&255\\314&330\end{pmatrix},\\
D_{0,:,:}^{\mathrm{replication}}=\begin{pmatrix}219&237\\215&234\end{pmatrix},\\
D_{1,:,:}^{\mathrm{replication}}=\begin{pmatrix}221&242\\223&243\end{pmatrix}.
\end{gathered}
```

Changing receiver, then proposal, then schedule gives the exact telescoping comparison

```math
\begin{gathered}
D_{111}-D_{000}=(D_{001}-D_{000})\\
\quad +(D_{011}-D_{001})\\
\quad +(D_{111}-D_{011}).
\end{gathered}
```

This gives $`132=10+50+72`$ in primary and $`24=18-3+9`$ in replication. The terms depend on path. In particular $`D_{111}-D_{110}`$ gives 16 and 20 on the new purchases. On identical original evidence the gains were 10 [3, 18] and 18 [8, 28] with paired family resampling. The default therefore uses $`D_{001}`$. It keeps all original source costs. Both the passive-key restriction and Q51 shrinkage change relative to the nearest receiver. These counts identify their joint effect.

### Bias and signed separation

For a common physical roster and voice, order the two role observations by true canonical slot **only in evaluation**. For any one reader with consistent units define

```math
B=\frac{m_++m_-}{2},\qquad S=\frac{m_+-m_-}{2}.
```

If predictions subtract $`b_+,b_-`$ obtained independently for each input, the resulting pair is correct exactly when both events are right and

```math
S-\frac{b_+-b_-}{2}>
\left|B-\frac{b_++b_-}{2}\right|+\epsilon.
```

A truly shared correction cancels in the left side. A single-observation estimator can differ between the two inputs. Measuring only the mean squared midpoint misses that difference.

The [post-hoc audit](../../../tools/rbf-field/q52_diagnose.py) compares the historical direct and Q51b corrected subject axes in their common units. Both events were correct on every one of the 288 supported former/latter pairs per panel.

| Direct → Q51b | Primary | Replication |
|---|---:|---:|
| Mean squared midpoint | 12.670 → 6.302 | 37.717 → 20.851 |
| Positive separation, pairs | 214 → 215 | 159 → 156 |
| Both directions correct, pairs | 45 → 67 | 10 → 14 |
| Correct individual directions | 317 → 344 | 286 → 287 |

The paired changes in mean squared midpoint were −6.37 [−9.31, −3.64] and −16.87 [−22.85, −11.19]. Changes in positive separation were +0.35 [−0.69, +1.74] and −1.04 [−2.43, 0] percentage points. Replication failed the previous one-point preservation safeguard. On the direct mixed purchases the selector verified 94 [71, 117] and 91 [65, 117] more claims than direct. That contrast changes the estimator and its scale. It cannot identify bias removal as the mechanism.

### Where the grammatical estimate broke

On 576 eligible former/latter observations per panel, event retrieval was perfect. The three factors had the following outcomes.

| Quantity | Primary | Replication |
|---|---:|---:|
| Correct roster order | 548 | 483 |
| Correct voice | 576 | 444 |
| Correct subject position | 481 | 355 |
| All three correct | 457 | 211 |
| Two errors cancelling | 4 | 71 |
| Correct ungated product | 461 | 282 |
| Construction score at least 0.45 | 576 | 236 |
| Switch repairs / harms | 179 / 45 | 34 / 33 |

The product can conceal deteriorating factors. Even removing the gate entirely would have given only 282 correct on replication, below nearest at 294. This rules out a threshold-only explanation.

### Matched wording check

After seeing the panel difference we [fixed a separate comparison](q52/bridge-plan.json) and embedded 9,216 additional texts. The [test](../../../tools/rbf-field/q52_bridge.py) reused the same 192 rosters, predicates, voices, roles and reference banks. It held the opening “Earlier that day” constant and crossed the roster verb with a clause boundary. Each column below counts correct directions over 576 eligible cases per roster. No purchases or model changes enter this check.

| Roster wording before the target action | Primary nearest / selector | Replication nearest / selector |
|---|---:|---:|
| met, and | 331 / 464 | 318 / 440 |
| spoke, and | 310 / 481 | 300 / 439 |
| met. Then | 329 / 412 | 323 / 428 |
| spoke. Then | 304 / 432 | 301 / 424 |

Replacing “, and” by “. Then” cost the selector 52 [30, 74] and 49 [27, 70] primary hits for met and spoke. Replication losses were 12 [−4, 28] and 15 [−3, 33]. Changing the roster verb alone gave intervals spanning zero in all four selector comparisons. The replication roster reached 440 with a familiar clause structure, versus 295 with its original wording. That last change alters several features together. The controlled comparison supports sensitivity to clause structure and leaves the full source of the gap open. These data reuse test families and do not count as an independent third panel.

### Geometry checks

The [ten representations](q52/views.json) used reference-fitted transforms and fixed historical calibrations. The centered inversion versus dilation Gram discrepancy stayed below $`2.6\times10^{-15}`$. The Q50 raw interaction sum versus half-variance-difference identity held within $`3.6\times10^{-15}`$. Redistributing the selected event's mass $`M_e`$ as $`M_e(\sigma(32m_*),1-\sigma(32m_*))`$ preserved its marginal within $`1.2\times10^{-16}`$ and left all other events unchanged. Abstentions kept the original distribution. This checks conservation only. The resulting split has no common probability scale across the two readers. The [dataflow table](DATAFLOW.md#q52) reports actual recognition separately.

<a id="q53"></a>

## Q53 · Signed inference from a passage and a claim

[Dataflow and sources](DATAFLOW.md#q53) · [Fixed protocol](q53/protocol.json) · [Pair features](../../../tools/rbf-field/q53_model.py) · [Evaluation](../../../tools/rbf-field/q53_audit.py) · [Results](q53/results.json)

**Finding.** A scalar similarity loses information that predicts entailment in the caption domain. Retaining the signed displacement and additional pair features improved the disjoint SICK result. The improvement did not establish general inference across constructions. On two new passage panels, the same system rarely recognized contradiction and often assigned high confidence to an incorrect label.

### Geometry of the inference pair

Use unit embeddings $`x`$ for a passage and $`y`$ for a claim. Write

```math
c=x^\top y,\qquad d=y-x,\qquad r=\lVert d\rVert_2=\sqrt{2-2c}.
```

The cosine comparison receives $`c,r`$ and thirteen radial values with evenly spaced centers $`t_j`$ from 0.1 to 1. In exact arithmetic this comparison is a function of one scalar. The vector reader also receives a 3,072-coordinate block.

```math
\begin{gathered}
\phi_j(c)=\exp\left[-\left(\frac{c-t_j}{0.072}\right)^2\right],\\
z(x,y)=\left(\frac{d}{\max(r,10^{-6})},\ |d|,\ x\odot y\right).
\end{gathered}
```

Only the first block of $`z`$ changes sign when the inputs exchange places. The final two blocks are coordinatewise symmetric. The first block vanishes at coincidence. This extends the axis, orientation and strength distinction from Q49. A projective outer product of the displacement alone maps both orders to the same axis. Neither the symmetric block nor a lexical overlap score can by itself express which statement implies the other.

The hybrid adds 54 surface features including directed set coverage, bigrams, order changes, length, negation, quantities and a short list of lexical contrasts. The text-only arm uses these alone. The claim-only arm uses $`y`$ alone. Fitting standardizes each coordinate on training rows, clips it to five standard deviations and suppresses constant columns. A 24-unit hyperbolic tangent projection of the vector block, when present, joins the scalar and lexical features for a 40-unit hidden layer. The BGE-M3 encoder and the weights of the historical SSM readers stay fixed during training of the Q53 head.

### Fit, uncertainty and overlap

Let $`k`$ denote supported, contradicted or unknown and let $`s`$ be the human relatedness score on the 1–5 scale. Given three logits $`\ell`$ and a regression output $`a`$, the training loss per example and reported estimates are

```math
\begin{gathered}
L=-\ell_k+\log\sum_j e^{\ell_j}+0.28\left(a-(s-3)\right)^2,\\
p_j=\frac{\exp(\ell_j/T)}{\sum_i\exp(\ell_i/T)},\\
\widehat s=\min(5,\max(1,a+3)).
\end{gathered}
```

The [fit](../../../tools/rbf-field/q53_fit.py) uses 16 epochs. The trial set fixes $`T`$ by log loss and the confidence cutoff by the largest whole-score prefix with at least 30 observations and at least 90% accuracy. Ties at the boundary stay together. If no prefix qualifies the cutoff is 1.01. Trial results are adaptive estimates. The standard hybrid selected 443/500 trial rows at a cutoff of 0.66659. The largest trial output discrepancy between the PyTorch and NumPy implementations was below $`2.5\times10^{-6}`$.

For the stronger holdout, pair connectivity is transitive. If two pairs share any sentence after case folding and whitespace normalization they must be in the same fold, including when it occurs on opposite sides. Take the connected components of all train, trial and test edges and allocate each whole component, largest first, to the lightest of five folds. A scored test pair has neither endpoint in the corresponding fit or calibration. Each fold covers a different subset of the 4,927 test rows. The standard model alone supplies external predictions.

| Disjoint SICK comparison | Result |
|---|---:|
| Hybrid accuracy | 86.73% [85.09, 87.98] |
| Gain over cosine | +14.35 points [12.11, 16.14] |
| Gain over claim only | +27.72 points [25.19, 29.71] |
| Gain over vector pair | +1.89 points [0.96, 3.09] |
| Gain over text cues | +5.99 points [3.99, 7.57] |
| Relatedness Pearson correlation, cosine → hybrid | 0.828 → 0.870 |
| Relatedness Spearman correlation, cosine → hybrid | 0.792 → 0.824 |
| Hybrid relatedness mean absolute error | 0.375 |

The vector pair got 4,180 correct versus 3,566 for the cosine arm. The vector comparison changes several features and model capacity together. Its gain cannot isolate the causal value of the signed block. Reversing the inputs changed 801 hybrid decisions. Reverse labels were not assumed. In a separate control, replacing premises with different held-out premises left 2,794 matches to the original labels. Such matches measure sensitivity to removing the original evidence.

The intervals resample 10,000 sets of whole components or passages, retaining all predictions for each draw and dividing by the resampled number of observations. Differences are paired. These are conditional intervals for the fitted predictions. They omit refitting uncertainty and do not correct for multiple comparisons. The largest component contributes 892 test pairs.

### Calibration can fail while message recovery stays perfect

The reported multiclass Brier score is the mean squared Euclidean distance to the one-hot label. With ten equal-width bins on maximum probability, the empirical calibration error is

```math
\mathrm{ECE}_{10}=\frac{1}{n}\sum_b
\left|\sum_{i\in b}
 \left(\max_k p_{ik}-\mathbf{1}\{\widehat k_i=k_i\}\right)\right|.
```

The hybrid's error was 0.010 on disjoint SICK, 0.390 on ConjNLI, 0.451 on the CommitmentBank proxy, 0.438 on field and 0.445 on transfer. A score calibrated in the first domain was a poor basis for trusting a claim in the others. The two authored panels had a combined 141 errors among 223 retained claims.

For return embedding $`u`$ and unlabelled candidate claims $`h_j`$, recover the claim by nearest cosine. For status $`k`$, use the normalized mean displacement of 24 separate anchors from their bare form $`b_i`$ to their marked form $`b_{ik}`$.

```math
\begin{gathered}
j^*=\arg\max_j u^\top h_j,\\
v_k=\sum_i(b_{ik}-b_i),\\
k^*=\arg\max_k (u-h_{j^*})^\top\frac{v_k}{\lVert v_k\rVert_2}.
\end{gathered}
```

All 288 returned claims and statuses matched their predicted messages. A simpler nearest marked-centroid control also recovered every status. Neither result measures whether the message was justified by the passage. Only 101 of the 288 underlying predictions matched the authored labels.

### Follow-up · Learn from passage supervision and keep ambiguous answers visible

[Separate plan](q53/followup-plan.json) · [Adapter](../../../tools/rbf-field/q53_adapt.py) · [Fresh outcomes](q53/followup-results.json)

After the original assessment, its 96 authored passages became development data. Use 72 for fitting and 24 for calibration, holding whole passages together. For each pair compute 20 features on the whole passage and another 20 on the sentence most similar to the claim. Include the similarity difference and number of candidate spans. The 42 inputs include the frozen base predictions, relatedness, content-word coverage, length and local lexical contrasts. The 20-feature control uses the entire passage alone.

Standardize on the new training data and clip at three standard deviations. For feature matrix $`A`$ and coefficient matrix $`W`$, minimize

```math
\sum_i\left(\log\sum_j e^{(AW)_{ij}}-(AW)_{i,k_i}\right)
 +12\lVert W\rVert_F^2.
```

Form a candidate set from the new softmax scores $`q_k`$. For each class, the 24 calibration passages each contribute one score $`1-q_k`$ at the true label. Use the 23rd smallest score, since $`\lceil0.90(24+1)\rceil=23`$.

```math
C(x)=\{k:1-q_k(x)\le s_{k,(23)}\}.
```

The corresponding lower score bounds are 0.1894, 0.1813 and 0.2014. The reader answers only on a singleton. This is class-conditional split conformal calibration. Its usual coverage statement requires exchangeability within class. The fresh panel changes skills and authoring, so the empirical coverage must be checked directly.

On the 60 fresh passages, correct-label inclusion was 53/60 for supported, 58/60 for contradicted and 49/60 for unknown. There were 7 singletons, 65 two-label sets and 108 three-label sets. The nominal 90% target was missed overall and for two individual classes. The 6/7 singleton result gives too little evidence to rely on those decisions. The forced window prediction recovered 86/180 versus 67/180 for the original reader, at the cost of 17 correct unknowns. The whole-passage control had lower log loss (1.075 versus 1.107) and recovered three complete triplets versus one. There is evidence for an adaptation gain and insufficient evidence to attribute it to the extra sentence window.

**Decision.** Keep retrieval, judgment, answer-set size and readback accuracy as separate measurements. Advancing the reader requires recovering the correct distinction between absent evidence and conflicting evidence on unfamiliar passages. A high retrieval hit rate and a reversible output format cannot certify that distinction.

<a id="q54"></a>

## Q54 · Contradiction requires exclusion

Let the labels be support, contradiction and unknown. During training let $`x_i`$ be an example of class $`i`$ within a group. For single-input logits $`s`$ define

```math
m_{ij}(x)=s_i(x)-s_j(x),\qquad
\Delta_{ij}=m_{ij}(x_i)-m_{ij}(x_j).
```

The group loss adds a ranking penalty to ordinary classification. The fitted linear scores use centered, scaled and clipped features. With group weights $`w_g`$ normalized to mean one,

```math
\begin{gathered}
L=\sum_g w_g\bigl[
\sum_i -\log p_i(x_{gi})\\
\quad +\rho\sum_{i < j}\log(1+\exp(-\Delta_{gij}))
\bigr]\\
\quad +\frac{\lambda}{2}\lVert W\rVert_F^2 .
\end{gathered}
```

Six development folds selected $`\rho=0.5`$, $`\lambda=150`$ and a 16-fold relative weight for the new development groups. Inference uses one observation. The paired term cancels a shared logit offset during training. Correct relative order alone does not determine whether either decision boundary is crossed.

The pooled score counts correct three-way predictions on conflict and missing cases. Predicting support on either is an error. The gain was $`(91-76)/216=6.94`$ percentage points. Resampling whole claims within each panel 10,000 times gave a paired 95% percentile interval of 0.93 to 12.96 points. Removing the two [flagged claims](q54/review.json) gives 6.60 points, with two fewer correct support decisions than the adapter. The paired model ordered 80/108 conflict versus missing log odds correctly, yet both final decisions were correct for only 12/108. Removing the ranking penalty yielded 90/216 correct. The gain over Q53 cannot be assigned to that penalty alone. [Fit](q54/fit.json) · [Controls and sensitivity](q54/results.json)

### Explicit feasible interpretations

For a consistent set of facts let $`\Omega`$ be its nonempty set of admissible interpretations and let $`H`$ be the interpretations satisfying the claim.

```math
\begin{gathered}
\text{Support}\iff \Omega\subseteq H,\\
\text{Contradiction}\iff \Omega\cap H=\varnothing,\\
\text{Unknown}\iff \Omega\cap H\ne\varnothing
\quad\text{and}\quad \Omega\setminus H\ne\varnothing .
\end{gathered}
```

Intersect integer bounds for each event key. For an unknown count, a feasible value inside the query interval and a feasible value outside it witness the two possibilities. For strict order, a forward path implies support, a reverse path implies conflict and neither path leaves the order open. These rules assume the parser captured the complete relevant constraints. Parsing failures, empty feasible sets and cycles trigger deferral. The [count replication](q54/ledger.json) and [order challenge](q54/transfer.json) have distinct test populations from the free-form panels.

### Invertibility depends on the message

Let $`E(t)`$ be the embedding and $`F`$ the full frame. The exact contract is

```math
F^{-1}(F(t,x))=(t,x).
```

The frame includes the compressed UTF-8 source. Recovering $`t`$ from $`E(t)`$ alone requires a separate inverse on the chosen domain. Fixed-width finite vectors cannot be injective on unbounded strings. The direct decoder is an estimate. Its 81.20% mean token F1 on held-out captions coexisted with zero exact reconstructions among the 432 authored evidence texts. [Decoder results](q54/decoder-results.json) · [Return path](q54/return.json)

For peak $`a=\max_i |x_i|>0`$, the fixed-width frame uses

```math
\begin{gathered}
q_i=\mathrm{round}(32767x_i/a),\\
\widetilde x_i=aq_i/32767,\\
|x_i-\widetilde x_i|\leq a/65534 .
\end{gathered}
```

The bound precedes final float32 rounding. A zero vector is encoded separately by zero peak and coefficients. Mean cosine was 0.9999999976 across 677 records. Zero observed decision changes is an empirical result on 324 pairs. The [transport audit](q54/transport.json) also separates the legacy RBF1 float, reversible grid and lossy task modes.

<a id="q54-feedback"></a>

### Q54 feedback · Exact recovery and semantic retention

For a bare vector $`x=E(t)`$, form an ordered list $`C(x)`$ of the greedy caption followed by distinct width-eight beam captions. Define

```math
s_x(c)=\frac{x^\top E(c)}{\lVert x\rVert_2\lVert E(c)\rVert_2},
\qquad
\hat t(x)=\underset{c\in C(x)}{\mathrm{argmax}}\ s_x(c).
```

Use the first maximum. Since greedy remains eligible, the selected cosine cannot decrease relative to greedy **on this cache**. That property follows from selection. It supplies no bound on textual or semantic error. The exact reconstruction rate has a different bound.

```math
\begin{gathered}
A = \Pr[t\in C(x)],\\
R = \Pr[\hat t(x)=t]\le A,\\
A-R = \Pr[t\in C(x),\ \hat t(x)\ne t].
\end{gathered}
```

On the [frozen sample](q54/feedback.json), $`R=A=52/128`$ for captions. All 76 failures were missing proposals. The authored sample had zero exact selections and zero available matches in 64 trials, so conditional selection accuracy given an available exact match is undefined. For the paired audit, both source strings were available in 16/74 SICK pairs and 0/324 authored pairs. Feedback attained those two ceilings. A paraphrase may preserve meaning without matching the source verbatim.

The token score measures multiset overlap after case folding and tokenization. With multiplicity $`n_w`$ and token count $`|t|`$,

```math
F_1(t,c)=\frac{2\sum_w\min\{n_w(t),n_w(c)\}}{|t|+|c|}.
```

This score is insensitive to reordering. To assess the return path, let $`b_i`$ be the original forced decision on pair $`i`$, $`r_i`$ the returned decision of the same frozen reader and $`y_i`$ the gold label. Each endpoint is decoded on its own. For indicator brackets,

```math
\begin{gathered}
P(r)=\frac{1}{N}\sum_i [r_i=b_i],\\
G(r)=\frac{1}{N}\sum_i [r_i=y_i],\\
N\bigl(G(r)-G(b)\bigr)
=\sum_i[b_i\ne y_i,\ r_i=y_i]\\
\quad -\sum_i[b_i=y_i,\ r_i\ne y_i].
\end{gathered}
```

Preserving an incorrect decision increases the agreement count without increasing correctness. On the authored panel, the change from the original reader to feedback was $`57-93=-36`$ correct decisions. Comparing feedback to **greedy** instead gives $`41-42=-1`$. On SICK those comparisons give $`3-7=-4`$ and $`5-3=2`$ respectively.

#### Paired uncertainty

Connect pairs that share a source string in either position and resample whole connected components with replacement, separately by panel. Each bootstrap estimate divides the sum of the sampled changes by the number of sampled pairs. With 10,000 draws, seed 5403, the 2.5th and 97.5th percentiles give the following descriptive intervals in percentage points.

| Feedback minus greedy | SICK, 37 components | Authored, 108 components |
| --- | ---: | ---: |
| Original decision agreement | +5.41 [−2.41, +12.99] | +1.54 [−4.94, +8.33] |
| Gold accuracy | +2.70 [−5.63, +10.53] | −0.31 [−5.25, +4.64] |

All four intervals include zero. These estimates account for shared endpoints within each panel. They do not measure uncertainty from retraining, author selection or changes in the embedding service. On the 108 distinct SICK endpoints, 90 feedback outputs reached cosine at least 0.90 and 45 of those were textually inexact. On 432 authored endpoints mean cosine rose from 0.5078 to 0.5514 with no exact reconstruction. The [decision rows](q54/decision-rows.json) and [confusion matrices](q54/judgments.json) retain the distinctions between an available string, a stable judgment and a correct answer. [Data flow and replay](DATAFLOW.md#q54-feedback)

<a id="q55"></a>

## Q55 · Directed events from one vector

[Data flow](DATAFLOW.md#q55) · [Predeclared criteria](q55/protocol.json) · [Corrected comparison](q55/replication-plan.json) · [Paired results](q55/replication-results.json) · [Open English](q55/regression.json)

### One representation, two decisions about people

Separating identity from orientation lets us test whether the names are present but assigned to the wrong roles. Let $`x`$ be a unit-normalized 1,024-coordinate BGE-M3 observation. Fit on reference rows only. With $`X`$ the matrix of unit rows, $`Y`$ the matrix of indicator targets, $`Z`$ the centered rows and bars denoting column means, the linear scores are

```math
\begin{gathered}
Z=X-\mathbf 1\bar x^\top,\\
W_\lambda=(Z^\top Z+\lambda I)^{-1} Z^\top(Y-\mathbf 1\bar y^\top),\\
s(x)=\bar y+W_\lambda^\top(x-\bar x).
\end{gathered}
```

The fixed three-way router uses $`\lambda=0.5`$. The corrected event generator uses $`\lambda=0.08`$ with separate indicator blocks for actor, recipient, verb, count, item, negation and voice. The two distinct people $`a,b`$ are the top two by $`s_{\mathrm{actor},j}+s_{\mathrm{recipient},j}`$. These scores need not be probabilities.

For each person $`j`$, restrict the corrected training set to their appearances. Center its unit vectors at $`\mu_j`$ to form $`Z_j`$. Assign $`h_{ij}=+1`$ for actor and $`-1`$ for recipient. Fit and compare their signed responses.

```math
\begin{gathered}
w_j = Z_j^\top (Z_j Z_j^\top+0.18 I)^{-1}(h_j-\bar h_j\mathbf 1),\\
r_j(x) = \bar h_j + w_j^\top(x-\mu_j),\\
d_{ab}(x) = r_a(x)-r_b(x)=-d_{ba}(x).
\end{gathered}
```

Put $`a`$ first if $`d_{ab}\geq 0`$, otherwise swap. Ties retain the initial ranking. This uses one vector and reference statistics. Antisymmetry under exchanging the *candidate names* follows algebraically. It does not guarantee that reversing a sentence reverses its predicted roles. The replication jointly changes the examples, orientation estimator and candidate list, so its gain cannot be attributed to the axis alone. [Fit](../../../tools/rbf-field/q55b_run.py) · [Generator](../../../tools/rbf-field/q55b_generate.py)

### What can feedback repair?

For the ordered list $`C(x)=(c_1,\ldots,c_m)`$, $`1\le m\le9`$, let $`E`$ be the same encoder and $`F`$ parse a returned string into a six-field fact or a failure symbol. Voice is a surface choice. The [unchanged Q54 selector](../../../tools/rbf-field/q54_feedback.py) uses the first maximizing index.

```math
j_*=\min\arg\max_{1\le j\le m}
\frac{x^\top E(c_j)}{\lVert E(c_j)\rVert_2}.
```

Given a reference fact $`f`$ used only for evaluation, let $`A`$ indicate that any candidate parses to $`f`$ and $`H`$ indicate that the chosen candidate does. Then $`H\le A`$ and

```math
1-H=(1-A)+(A-H).
```

On the [80 independent wordings](q55/replication-rows.json), the revised list gives $`80-59=(80-75)+(75-59)=5+16`$. Perfect selection within these lists could recover at most **75/80**. The corrected control offered 76 and selected 52. More correct choices survived with the revision even though its ceiling fell by one. Of the revised 21 failures, 14 reversed the people, eight changed the verb and one did both. No selected count, item or polarity was wrong in this panel.

### Logic and its symmetry

For a directed key $`k=(a,b,v,t)`$, assume one nonnegative integer total $`N_k`$ for this ledger. A positive observation requires $`N_k=n`$ and a negative observation excludes exactly $`n`$. This interprets “did not send three” narrowly. It leaves zero and other counts possible. Let $`P_k`$ and $`D_k`$ collect the required and excluded totals. Feasible assignments factor over all observed and queried keys.

```math
L_k=(\mathbb Z_{\ge 0}\setminus D_k)
\cap\bigcap_{n\in P_k}\{n\},\qquad
\Omega=\prod_k L_k .
```

An empty intersection of requirements here imposes no restriction. If any factor is empty, the evidence is inconsistent. Otherwise the query $`q`$ has attainable values $`\{q(N):N\in\Omega\}`$. True alone means supported, false alone means contradicted and both mean unknown. For a single equality or its negation it suffices to test the queried count and one feasible different value, if present. The [solver](../../../tools/rbf-field/q55_logic.py) returns witnesses. Declining to decode is a separate operational outcome.

The permutation $`\pi(a,b,v,t)=(b,a,v,t)`$ induces a bijection of assignments by $`N'_{\pi(k)}=N_k`$. Relabeling both premises and query therefore leaves the set of attainable truth values unchanged. This explains the [reversal control](q55/checks.json) with **768/768** correct judgments but **0/256** correct directed facts. Every endpoint needs an independent comparison with its intended fact.

### Paired estimates and interpretation

The outcome difference for row $`i`$ is $`\delta_i=H_i^{\mathrm{new}}-H_i^{\mathrm{base}}`$. For sampled groups $`g_1,\ldots,g_G`$ drawn with replacement from the observed groups, preserve every row within each occurrence.

```math
\widehat\Delta^*=
\frac{\sum_{j=1}^{G}\sum_{i\in g_j}\delta_i}
     {\sum_{j=1}^{G}|g_j|}.
```

Use 10,000 resamples, seed 5403, with 2.5th and 97.5th percentiles. The 80 descriptions form 64 unordered person pairs. Open English uses 32 claim groups. These descriptive intervals account for the indicated grouping. Several pairs share people and vocabulary, which limits generalization.

| Outcome and comparator | Repaired | Broken | Gain in percentage points | 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Complete fact vs corrected control | 13 | 6 | +8.75 | −1.23 to +18.39 |
| Complete fact vs revised first proposal | 3 | 2 | +1.25 | −3.95 to +6.49 |
| English decision agreement vs Q54 feedback | 23 | 11 | +12.50 | −1.04 to +26.04 |
| English accuracy vs Q54 feedback | 18 | 14 | +4.17 | −6.25 to +14.58 |
| English accuracy vs revised first proposal | 7 | 14 | −7.29 | −17.71 to +3.13 |

The independently worded result was 73.75%, below the required 75%. On unrestricted English, agreement with the original reader measures preservation of its decisions, including errors. Correctness compares with independent labels. The revised feedback retained 42/96 decisions and got 32/96 labels right, below the 90% agreement requirement and the source's 53/96 correct. Cosine proximity alone supplies no certificate of semantic fidelity.

<a id="q56"></a>

## Q56 · Ranking directed facts on a fixed list

[Data flow](DATAFLOW.md#q56) · [Protocol](q56/protocol.json) · [Reference fit](../../../tools/rbf-field/q56_fit.py) · [Selection](../../../tools/rbf-field/q56_select.py) · [Observed results](q56/results.json)

Q55b often proposed both assignments of the two people. Q56 asks whether signed evidence can choose the correct assignment when every candidate, embedding and list position is fixed.

### Training on the effect of a role swap

Let $`x_i`$ be the unit CLS vector of training sentence $`i`$, $`z_i=x_i-\bar x`$ its centered coordinates and $`Z`$ the matrix of centered rows. Use a 16-coordinate target $`y_i=e_{a_i}-e_{b_i}`$ for actor $`a_i`$ and recipient $`b_i`$. Other people have target zero. The reference voice label $`h_i`$ is $`+1/2`$ for passive and $`-1/2`$ for active. At inference a ridge estimate supplies that coordinate.

```math
\begin{gathered}
u = (Z^\top Z+0.2I)^{-1} Z^\top(h-\bar h\mathbf 1),\\
\widehat h(x)=\bar h+u^\top(x-\bar x).
\end{gathered}
```

The voice score is unbounded. The second feature block allows the role map to vary with voice. Training uses known reference voice. Inference uses the single observation's predicted voice.

```math
\phi_i=\begin{bmatrix}z_i\\h_i z_i\end{bmatrix},
\qquad
\phi(x)=\begin{bmatrix}z\\\widehat h(x)z\end{bmatrix},
\qquad z=x-\bar x .
```

There are 8,507 reference rows, including 1,792 matched pairs. Within such a pair $`(i,j)`$ everything except the assignment of names is fixed, so $`y_j=-y_i`$. Write $`\Phi,Y`$ for the matrices of feature and target rows. For each pair put the following rows into $`D,T`$.

```math
D_{p,:}=\tfrac12(\phi_i-\phi_j)^\top,
\qquad
T_{p,:}=\tfrac12(y_i-y_j)^\top=y_i^\top .
```

The two original rows remain in the first term. The second term adds weight to their signed difference. With $`W`$ of shape $`2048\times16`$, the fit minimizes

```math
\begin{gathered}
L(W)={}\lVert\Phi W-Y\rVert_F^2\\
+2\lVert DW-T\rVert_F^2+0.05\lVert W\rVert_F^2 .
\end{gathered}
```

The implementation solves the positive definite linear system

```math
\begin{gathered}
A=\Phi^\top\Phi+2D^\top D+0.05I,\\
AW=\Phi^\top Y+2D^\top T.
\end{gathered}
```

At inference the person scores are $`r=W^\top\phi(x)`$. In particular, evaluating $`r`$ requires neither the reversed sentence nor its vector. The [matched examples](../../../tools/rbf-field/q56_reference.py) supply a training constraint only.

### Which candidate can change?

For candidate $`c`$, let $`k_c`$ be its unit re-embedding and $`a_c,b_c`$ its proposed actor and recipient. The base similarity is $`s_c=x^\top k_c`$. Outside the event route, or when $`\max_c s_c\ge 0.9995`$, retain the first cosine maximizer. Otherwise choose the first maximizer of

```math
\begin{gathered}
d_c = r_{a_c}-r_{b_c},\\
J_c = s_c+0.025\,d_c .
\end{gathered}
```

The magnitude of $`J_c`$ is neither a probability nor a cosine. The conservative gate uses the original $`s_c`$ of the selected text. It requires two event frames and two scores of at least 0.9995.

Two candidates with the same direction receive the same increment. For opposite assignments of the same two names, let $`m_{ab}`$ be the maximum cosine among all candidates oriented from $`a`$ to $`b`$. When both directions are present, their adjusted margin is

```math
\begin{gathered}
\Delta J
=(m_{ab}-m_{ba})+0.05(r_a-r_b).
\end{gathered}
```

This explains why a change in direction can also change the selected verb. The candidate with the highest cosine in the other orientation can encode a different action. The 96 fresh cases retained all baseline verb choices. The 80 development cases lost one correct verb.

**Sign control.** Replacing $`d_c`$ by $`|d_c|`$ adds the same constant to every candidate sharing an unordered pair. This preserves the cosine order in exact arithmetic. All event lists here have this property, and the replay checked equality of the chosen indices. With multiple unordered pairs in one list, the conclusion need not hold.

### What the locked experiment established

| Rule on the 96 fresh observations | Correct roles | All six fields correct |
| --- | ---: | ---: |
| First candidate | 79 | 76 |
| Cosine alone | 81 | 78 |
| Absolute role margin | 81 | 78 |
| Sign reversed | 9 | 7 |
| Voice interaction zeroed at inference | 88 | 85 |
| Full Q56 | **89** | **85** |

The signed term helped on this panel. The added effect of voice is uncertain. Zeroing the interaction with weights fixed lost one net role assignment and no net complete facts. Removing the near-match bypass left all 256 controlled returns exact. The guard therefore cannot explain the measured gains. The mean selected cosine fell from 0.93911 to 0.93858 on the fresh panel while more facts survived.

Using the Q55 paired bootstrap, resample 64 unordered name pairs with replacement, retaining both rows for the 32 matched pairs and one row for each singleton. Each replicate divides the sum of paired differences by its sampled row count. With 10,000 draws and seed 5403, the observed changes were

| Q56 minus cosine | Fixed | Broken | Percentage point change | 95% percentile interval |
| --- | ---: | ---: | ---: | ---: |
| Ordered roles | 10 | 2 | +8.33 | +2.00 to +15.73 |
| Complete fact | 9 | 2 | +7.29 | +1.03 to +14.43 |

Both lower bounds exceed zero under the specified resampling. The fresh test meets the 75% complete-fact target with 85/96. These intervals describe this authored design. Names recur between groups, and the vocabulary is fixed.

**Two-direction sensitivity.** For each pair count success only when both independently selected outputs match their respective targets. On the 32 original matched pairs the net gain was one pair for either outcome, with a role interval from −6.25 to +15.63 points. The [secondary completion](q56/pair-results.json) adds the 32 missing counterparts without changing the selector. Over all 64 pairs the role gain was 8/64, or +12.50 points, with interval +1.56 to +23.44. The complete-fact gain was 7/64, with interval 0 to +21.88. The second analysis reuses the primary sample and cannot serve as independent confirmation.

The unrestricted English result remains 32/96 correct with both selectors. Only two of 128 unrestricted inputs entered the event route. The test supports improved selection among directed transfer hypotheses within this inventory. It leaves general-purpose semantic reconstruction unresolved.

<a id="q56-validation"></a>

## Q56 validation · Direction, grammatical construction and mutual exclusion

[Data flow](DATAFLOW.md#q56-validation) · [Protocol](q56v/protocol.json) · [Primary estimates](q56v/results.json) · [Paired constraints](q56v/pairs.json) · [Logic controls](q56v/ledger.json)

### Replication and sampling units

Let $`R_i`$ indicate that both people occupy the correct roles, and $`F_i`$ that all six fields agree. An absent or unreadable frame scores zero. For either outcome, $`\delta_i`$ is the Q56 indicator minus the cosine indicator on the same ordered list. Each of the 64 unordered name pairs contributes a block. In the 96-description sample a block contains one or two observations. In the controlled grammar experiment it contains four.

For each of 10,000 draws with seed 5607, resample the 64 blocks with replacement. If $`n_g`$ counts rows and $`w_g`$ is the sampled multiplicity of block $`g`$, compute

```math
\widehat{\Delta}^{*}=
\frac{\sum_g w_g\sum_{i\in g}\delta_i}
     {\sum_g w_g n_g}.
```

Use the same calculation with a single indicator for an absolute rate. To compare with the old panel, use the same multiplicities for corresponding name pairs and separate row denominators. The intervals below are the 2.5th and 97.5th percentiles. Shared people and vocabulary limit population interpretations.

| Independent sample | Roles | Complete facts |
| --- | ---: | ---: |
| Q56 rate | 91.67% | 83.33% |
| 95% interval | 86.14% to 96.77% | 74.26% to 91.40% |
| Q56 minus cosine, percentage points | +11.46 | +9.38 |
| 95% interval, percentage points | +4.21 to +19.15 | +2.27 to +16.50 |
| New Q56 minus earlier Q56, percentage points | −1.04 | −5.21 |
| 95% interval, percentage points | −7.56 to +5.40 | −16.65 to +5.91 |

The positive gains over cosine repeated. The historical differences include zero within their intervals. This does not establish equality. In particular, the lower limit on the complete-fact rate is below 75% even though the observed 80/96 exceeded that point target. One polarity loss failed the separate field-stability criterion.

### Is the gain specific to recipient-first wording?

For a given voice $`v`$ define the contrast on **role gains**, keeping the difference between methods separate from either method's final accuracy.

```math
C_v=\bar\delta_{v,\mathrm{recipient\ first}}
    -\bar\delta_{v,\mathrm{actor\ first}}.
```

The independently worded panel uses 32 disjoint name pairs in each order. Resample blocks separately within those two strata. The recipient-first gain was 8/48 and the actor-first gain was 3/48. Their difference was **+10.42 percentage points**, with interval −4.12 to +25.53. The original concentration of all net gains in one order did not recur.

In the controlled panel resample each four-row block intact. The same unordered pair supplies both orders in each voice. The signs of the two contrasts differ.

```math
\begin{gathered}
C_{\mathrm{active}} = (8-0)/64 = 0.125,\\
C_{\mathrm{passive}} = (2-13)/64 = -0.171875.
\end{gathered}
```

The intervals in percentage points were +3.13 to +23.44 for active and −29.69 to −4.69 for passive. Pooled over voice the contrast was −2.34 points, with interval −10.16 to +5.47. An exploratory difference of contrasts was +29.69 points, with interval +12.50 to +46.88. Active fronting and passive phrase order are different grammatical interventions. These results do not imply a universal ordering rule.

### Three scopes of exclusion

**One observation.** Group the frozen event candidates by orientation $`d\in\{+,-\}`$ using an arbitrary fixed order of the two names. For each orientation take the best Q56 ranking score from the original list. When the near-match bypass applies, use cosine scores. Multiple phrasings of one orientation cannot vote multiple times.

```math
\begin{gathered}
M_i^d=\max_{c:\,d(c)=d}J_i(c),\\
m_i=M_i^+-M_i^-,\qquad
g_i=|m_i|.
\end{gathered}
```

Q56 already returns one candidate. Requiring the selected orientation to agree with the signed role estimate alone removes cosine's ability to overturn the role preference. This [hard lock](../../../tools/rbf-field/q56v_mutex.py) repaired one role error and introduced two on the primary panel. Its net change was −1.04 points with interval −4.65 to +2.15.

A different choice is to defer when $`g_i<\tau`$. The [exploratory cutoff](../../../tools/rbf-field/q56v_gate.py) took the 20th percentile of the original 96 gaps, $`\tau\approx0.03496`$. On fresh data this retained 72 observations. The distinction between precision among retained cases and correct delivery over the entire panel matters.

```math
\begin{gathered}
\Pr_{\mathrm{sample}}(R=1\mid g\ge\tau)=70/72,\\
\Pr_{\mathrm{sample}}(R=1,\ g\ge\tau)=70/96.
\end{gathered}
```

The gap measures orientation competition only. Of these 72, seven still had a wrong field. Selecting the largest gaps at equal coverage improved direction accuracy relative to ranking by selected cosine, but both returned 70 complete facts among 77 accepted observations. A deferred decision requests evidence and carries no truth label.

**Two explicitly related observations.** If a trusted source says the two descriptions swap roles, the feasible joint scores are

```math
S_{+-}=M_1^+ + M_2^-,
\qquad
S_{-+}=M_1^- + M_2^+ .
```

Their difference is $`m_1-m_2`$. If the two descriptions explicitly denote the same directed event, the feasible assignments are instead $`++`$ and $`--`$, with difference $`m_1+m_2`$. The solver declines missing compatible assignments and exact ties between directions. This is a two-observation inference problem. It cannot be counted toward the 88/96 single-observation result.

On 32 known swaps, the opposite-direction rule raised both-role success from 25 to 31 pairs, a gain of 18.75 points with interval +6.25 to +34.38. Both complete facts survived in 28 versus 24 pairs. On the 128 same-event paraphrase pairs the equality constraint recovered both roles in 119 versus 112. An opposite-direction lock necessarily fails on these pairs because the two gold orientations agree.

**A ledger with trusted event identity.** The Q55 ledger tracks independent nonnegative totals. Extend the key by a supplied scope $`s`$. For a fixed action and item, only a scope certified to contain at most one transfer between the two people permits

```math
N_{s,a,b}\,N_{s,b,a}=0 .
```

Both totals may be zero. A positive total in one direction forces zero in the other. Excluding a particular positive count still allows zero, so it cannot activate that inference. Across distinct scopes both directions remain possible.

The [solver](../../../tools/rbf-field/q56v_ledger.py) tests a query and its complement for feasibility. An independent finite enumeration used only equality literals at 0 and 3 and a positivity test. Representatives $`\{0,1,3\}`$ suffice because every other positive integer behaves like 1 under those predicates. Four directional totals give $`3^4`$ worlds. Sixteen literals give 153 premise multisets of size at most two. Across three policies and 16 queries this yields $`153\times3\times16=7344`$ comparisons. All matched. This validates the logic under the supplied scope contract. It does not show that embeddings establish event identity.

<a id="q57"></a>
## Q57 · Inferred events, selective gain and conditional exclusion

[Data flow](DATAFLOW.md#q57) · [Protocol](q57/protocol.json) · [Calibration](q57/calibration.json) · [Signed reader](../../../tools/rbf-field/q57_gain.py) · [Logic](../../../tools/rbf-field/q57_ledger.py)

### Which relation does a link describe?

For reports $`i,j`$, distinguish three statements. The reports refer to the same occurrence. Their asserted roles have the same ordering. The relevant scope permits at most one handoff. Write the first indicator as $`I_{ij}`$, the relative sign as $`R_{ij}=d_i d_j`$, and the third indicator as $`U_s`$. The role signs use a common canonical order of the proposed names. A denial keeps the roles and changes the polarity.

Two different transfers can have the same direction. Witnesses can disagree about one transfer. A repeated sentence can refer to two different days. Thus the sign, the event partition and the logical license have distinct targets. Q57 estimates the first two and requires observable evidence for the third.

**A no-change control.** Recall Q56’s best directional scores $`M_i^\pm`$. Let $`m_i=M_i^+-M_i^-`$ and $`b_i=(M_i^++M_i^-)/2`$. The maximum for fixed relative sign $`r`$ is

```math
S_r=b_i+b_j+\tfrac12|m_i+r m_j|,
\qquad r\in\{-1,+1\}.
```

Subtracting gives an exact identity.

```math
S_{+1}-S_{-1}=\mathrm{sign}(m_i m_j)\min(|m_i|,|m_j|).
```

Both orientations must be available. If one independently maximizes both endpoints, their joint assignment is already feasible under the preferred sign. An additional bonus favoring the other sign must exceed the weaker absolute margin to change the optimum. A tie supplies no orientation evidence. On the [old paired archive](../../../tools/rbf-field/q57_archive.py) the rule recovered 142/160 designated signs and changed no decisions. The same-sign-of-the-winners control reproduced every Q56 choice in both fresh waves.

### S2–S11 · Identity is a partition

For an undirected candidate edge from either endpoint’s three nearest neighbors, estimate $`p_{ij}`$ from native cosine and its square, agreement of the proposed participant set and agreement of action, item, count and polarity. A second fitted model adds time-vector cosine when both windows were obtained. Training labels exclude disputed and hidden contexts from the occurrence fit. The truth labels never enter search.

For threshold $`\tau`$, optimize the following score over partitions $`\mathcal P`$.

```math
\begin{gathered}
w_{ij}=\log\frac{p_{ij}}{1-p_{ij}}-\log\frac{\tau}{1-\tau},\\
F(\mathcal P)=\sum_{C\in\mathcal P}\sum_{i < j,\ i,j\in C} w_{ij}.
\end{gathered}
```

The solver floors each probability and its complement at $`10^{-12}`$ before taking logs. Missing edges forbid a joint cluster. A singleton contributes zero. This is a decision objective over dependent edges. It is not a normalized posterior over partitions. The [subset solver](../../../tools/rbf-field/q57_partition.py) splits disconnected positive-edge components, enumerates feasible blocks containing a fixed vertex, and recurses on the remainder. Ties prefer more clusters, then fewer joined pairs. Above eight vertices a conservative complete-link merge is available. Neither evaluation wave used it.

Calibration chose $`\tau=0.8`$ by prioritizing nonempty precision of at least 95%, then pair F1. It joined 40 true and two false pairs among 100 true pairs. The [comparison](q57/compare.json) holds the two-false-pair allowance fixed on calibration only. In the first wave 72 of 73 joins were correct, but 128 of 200 true links remained split. In replication 59 of 59 were correct, with 141 of 200 missed. The [clock stress](q57/clock.json) shows why pair recall alone is inadequate. With complete context, coarsening every observed time in a pool to one stamp retained 200 true joins per wave while raising false joins from 1 to 82 and 0 to 80.

The S4 scale-2 lens obeyed the Q48 product-of-endpoint-factors identity within $`1.6\times10^{-15}`$. S11’s normalized allocation conserved mass within $`4.5\times10^{-16}`$. Adding a copy increased its source’s combined mass by about 0.140 and 0.152 on average in the selected field. Splitting that source's original weight equally over the two copies restored the allocation to numerical precision. Duplicated evidence can distort an exactly conserved sum. The role reader prevents any repeated input vector from transmitting a message.

### S12–S13 · A bounded incremental signal

The independent local log odds $`L_i`$ are fitted from the Q56 margin on reference pools with sign reversal augmentation. Q56 ranking units are not log odds. The calibrated slope was about 55.82. Fit a separate comparison probability $`a_{ij}`$ for related reports, allowing a real return or conflicting account to be comparable. The parity fit uses comparable reports with compatible proposed participants.

Let $`z`$ contain signed products, the signed weaker gap and absolute sum and difference of the local margins. Additional features $`h`$ describe cosine, proposed fields and, when paid for, time agreement and signed-copy contrasts. Subtract the reference log odds already predicted by the local profiles. With $`\ell`$ denoting a fitted logit,

```math
\begin{gathered}
\delta_{ij}=\ell_{\mathrm{aug}}(z,h)-\ell_{\mathrm{local}}(z),\\
\kappa_{ij}=\rho\,a_{ij}\tanh(\delta_{ij}/2),\\
\psi_{ij}(d_i,d_j)=1+\kappa_{ij}d_i d_j .
\end{gathered}
```

This residual is a modeling choice. Shared errors and imperfect calibration can remain. The primary rule permits comparable distinct occurrences. An ablation allows only same-cluster pairs. The fit uses fixed reference features, standardized ridge logistic regressions and a disjoint calibration set. No evaluation outcomes tune the parameters. Among positive doses 0.25, 0.5, 0.75 and 1, calibration selected $`\rho=0.5`$ with 252/320 complete facts versus 249 for Q56. A positive dose was chosen for comparison. Changing the default required both held-out gates.

For disjoint selected edges, sum the factor times the neighbor potential $`\exp(L_jd_j/2)`$ over $`d_j`$. This gives the exact one-edge log-odds increment for this model.

```math
\begin{gathered}
\Delta L_i=\log\frac{1+\kappa_{ij}\tanh(L_j/2)}
{1-\kappa_{ij}\tanh(L_j/2)},\\
\left.\frac{\partial\Delta L_i}{\partial L_j}\right|_{L_j=0}
=\kappa_{ij},\\
|\Delta L_i|\le\min\left(|L_j|,\log\frac{1+|\kappa_{ij}|}{1-|\kappa_{ij}|}\right)
\le\log 3 .
\end{gathered}
```

The last bound applies to the primary dose. Zero evidence sends zero. The sign of $`L_i+\Delta L_i`$ chooses the orientation, retaining the best original candidate in that direction. Protected near matches and unsupported rows stay unchanged. Process eligible pairs once, ordered by decreasing absolute coupling. A signed hard cycle would require $`\prod R_{ij}=+1`$ because each endpoint occurs twice. No strong inconsistent cycle appeared in the primary audit. There is no iterative controller or assumption that a returned caption is an independent observation.

### S14–S15 · Measure net gain after return

A case is successful only if all six fields are recovered. Let $`F_i^a`$ be that indicator under method $`a`$. For a matched sample,

```math
\widehat{\Delta}=
\frac{1}{N}\sum_i(F_i^{57}-F_i^{56})
=\frac{n_{\mathrm{repaired}}-n_{\mathrm{harmed}}}{N}.
```

[Fresh generation from the returned vector](q57/regenerated.json) gave the following results. Intervals use 10,000 paired resamples of 40 complete search pools per wave, seed 57038. Each pool contributes 16 reports. Repeated mentions stay together.

| Complete facts | Q56 | Q57 | Repaired / harmed | Change in percentage points, 95% interval |
| --- | ---: | ---: | ---: | ---: |
| First wave | 492/640 | 499/640 | 8 / 1 | +1.09 [0.16, 2.03] |
| Independent wording | 595/640 | 596/640 | 1 / 0 | +0.16 [0.00, 0.47] |

Against the local reader given the same windows, the changes were +0.94 [0.00, 2.03] and +0.31 [0.00, 0.78] points. The separate vector-only gain returned 499 and 595 complete facts. Forcing predicted parity reduced these to 446 and 513. The principal decoding gate failed on replication. Exact field retention on generated text can preserve an incorrect judgment.

### When can the ledger exclude the reverse?

Let $`s`$ bind day, shift, unordered people, action and item. Each nonnegative integer total $`N_{s,a,b}`$ describes one directed amount. Apply the following necessary condition only under a parsed and applicable at-most-one rule.

```math
U_s=1\ \Longrightarrow\ N_{s,a,b}N_{s,b,a}=0 .
```

This constrains direction, not the number of transfers in one direction. Both totals may be zero. A denial $`N_{s,a,b}\ne3`$ still permits zero. A forced positive amount rules out a positive reverse amount within a licensed scope. Separate shifts need separate variables.

For each permissible time assignment $`b`$, enumerate feasible truth values of a query $`q`$ under the premises. Take their union over assignments. Only true gives support, only false gives contradiction, both give unknown, and the empty set means inconsistent premises. Truncated search or unsupported wording defers. The independent count enumeration needs zero, every mentioned literal and one other positive representative, since the predicates test equality and positivity. The [logic tests](../../../tools/rbf-field/test_q57_ledger.py) check those semantics independently.

On each [controlled source wave](q57/ledger.json), applying a parsed restriction repaired 160 and harmed zero of 640 judgments relative to ignoring it. Each block has the same contrast by construction, so the degenerate bootstrap interval cannot measure template generalization. Zero false exclusions among 300 negative controls per wave gives a one-sided 95% upper bound $`1-0.05^{1/300}\approx0.994\%`$ only under independent common-risk sampling. The examples share templates.

The [linked intervention](q57/bridge.json) holds the query and a hypothetical restriction fixed. It tests the predicted cluster and decoded premises. Linked readings improved accuracy but produced eight and four false exclusions in the main subsets. No new false exclusions arose from enabling the restriction in those two linked Q57 comparisons. The source-only result therefore does not certify reasoning over generated text.

<a id="q58"></a>

## Q58 · What does the evidence force when event identity is ambiguous?

[Data flow](DATAFLOW.md#q58) · [Ledger](../../../tools/rbf-field/q58_ledger.py) · [Independent count oracle](../../../tools/rbf-field/q58_challenge.py) · [Measured comparisons](q58/results.json)

### Keep the assignment joint

Let $`k`$ denote (day, shift, site, unordered participant pair, action, item). Let $`n_{k,+}`$ and $`n_{k,-}`$ be nonnegative integer totals for the two directions in a fixed name order. A report of exactly $`c`$ asserts equality, and its denial asserts inequality. The model treats a report as an aggregate in one scope. A missing office means one unspecified office among North and South. A report with two possible shifts and two possible offices has four candidate keys.

Let $`K_i`$ be the candidate keys of report $`i`$. A binding $`b`$ chooses one key per report. Keep all choices within a binding together. The directly stated at-most-one occurrence restriction applies only to its explicit scope. For this question, each occurrence has one direction and positive quantity. A single occurrence can move many objects. The restriction implies

```math
n_{k,+}\,n_{k,-}=0\qquad\text{for each licensed } k .
```

This is the projection of the occurrence restriction onto allowed directional totals. The converse fails for individual histories. Several shipments in one direction also give product zero. The ledger therefore retains the actual occurrence restriction for identity checks. Neither a shared clock nor the product test alone supplies it.

Write $`W(b)`$ for count assignments satisfying all reports under $`b`$ and the licensed products. For an exact claim $`q`$, compute

```math
T(q)=\bigcup_{b\in\prod_i K_i}\left\{ \mathbf{1}[q(n)] \mid n\in W(b) \right\}.
```

| Possible truth values | Judgment |
| --- | --- |
| $`\{1\}`$ | Supported |
| $`\{0\}`$ | Contradicted |
| $`\{0,1\}`$ | Unknown |
| $`\varnothing`$ | Inconsistent |

A missing proof because the algorithm stopped early is a **deferral**. It is not an empty truth set. The reader checks the product of the candidate counts before enumeration, with a default maximum of 256 bindings. The [source oracle](q58/challenge.json) enumerates concrete totals independently. Zero, all mentioned positive literals and one other positive value suffice because each atomic test asks only about equality to a literal or positivity. With a budget of one binding, 640 of 2,048 questions deferred in each wave. No wrong judgments escaped.

**Why joint bindings matter.** Consider two exact forward totals of three and four at the same time for the same item and people, both unlocated. The feasible office assignments are (North, South) and (South, North). Projecting either report alone still gives {North, South}. Taking the product of those marginal sets reintroduces (South, South), which violates the unequal totals. A North-only bound excludes a positive reverse at North in both feasible assignments. Equal duplicate reports would still permit (South, South). This is the difference between the two-totals and duplicate controls.

### Identity and premise checks

For two positive reports, a shared directed occurrence is established only when every feasible joint assignment puts them in the same licensed scope and direction. Disjoint windows or opposing directed witnesses distinguish occurrences. Denials and zero totals do not witness a transfer. Conflicting premises take precedence. The reader makes no identity inference between unrelated action or item categories within a shared physical window. A [matched intervention](q58/audit.json) kept all report embeddings fixed and changed an actual occurrence limit to a plan. In all 24 copy cases per wave, “same” became “ambiguous” and the reverse judgment changed from “contradicted” to “unknown.” No deterministic function of the unchanged report vectors alone can distinguish both versions.

Let $`F(s_i)`$ be the six fields parsed from the source and $`G(c)`$ those recovered by parsing candidate text. Let $`C_i`$ be the original frozen list, with the winner checked first. For the relevant indexed reports $`I(q)`$ and available citations $`A`$, the verification gate requires

```math
\begin{gathered}
I(q)\subseteq A,\\
\forall i\in I(q),\quad \exists c\in C_i\quad G(c)=F(s_i).
\end{gathered}
```

Both parses must succeed. Actor and recipient are ordered. Verification also checks verb, item, exact amount and polarity. Scope alternatives still come from the report. The index includes all reports sharing day, unordered pair, verb and item across shifts and sites. Conflicts on other indexed subjects are outside this local question. Rejection of a relevant premise defers the bundle because silently deleting a premise can turn a conflict into an apparently decisive answer.

The gate is a test of agreement with available evidence. Because the source parser already supplies all six fields, direct source reasoning is the appropriate control. The verified list path measures whether the decoder offered an interpretation consistent with that evidence. It supplies no independent proof of source truth.

### What changed quantitatively?

The independent selector recovered 692/768 complete facts. The frozen vector-only Q57 interaction recovered 704/768. Returning the 768 selected Q56 captions through embedding and a fresh proposal list preserved all 692 successes and all 76 mistakes. The return test measures stability around the chosen captions. It cannot certify the source.

For each question let $`z = 1`$ for a correct answer and zero for a wrong answer or deferral. The paired change is the mean of $`z_{\mathrm{list}} - z_{\mathrm{trust}}`$. Resample the 24 pools within each wave 10,000 times, keeping both members of every pair and all queries in a pool together. These are descriptive percentile intervals for this synthetic design.

| Checked lists compared with trusting the winner | First | Replica |
| --- | ---: | ---: |
| Repaired / previously correct now deferred | 43 / 0 | 38 / 2 |
| Change in full-denominator accuracy | +11.20 points | +9.38 points |
| Paired 95% interval in percentage points | +7.55 to +15.36 | +4.69 to +13.80 |
| Both directions right, trust → checked list | 167 → 191 of 192 | 169 → 191 of 192 |
| False exclusions on possible claims, trust → checked list | 11 → 0 of 240 | 9 → 0 of 240 |

The [earlier-data exclusion check](q58/history.json) retains 344 and 358 correct among 346 and 360 questions. On the full panels the verified list coverage is 382/384 in each wave with zero observed error among delivered answers. The repeated templates, closed two-site domain, complete source index and explicit occurrence language limit generalization. There is no basis here for treating a high embedding similarity or a verified caption as a general event identifier.
