# Q57 · When do two reports describe one event?

**Small Semantic Model · Research design for [PR 342](https://github.com/yubi-OS/yubiOS/pull/342) · 26 December 2026**

> **Can SSM find related reports in an unpaired stream, infer which event each report concerns, and use only justified constraints to recover more complete facts than Q56 while preserving real returns, denials and conflicting testimony?**

**Recommendation.** Freeze the Q55b generator and Q56 selector. First test whether the observations contain enough information to identify an event. Then measure whether this information can correct a weak reading. Let the ledger exclude a reverse transfer only when the available evidence establishes a common scope with at most one transfer. Keep unresolved cases open.

**Why start here?** In a new replay, nearest-neighbor search located all 320 designated counterparts, yet using Q56’s own scores to choose the relationship changed none of the 160 paired decisions. The next useful evidence must distinguish a second report from a second occurrence. The proposed first step is to check on 48 scenarios whether a reader can tell which occurrence is meant. No fresh Q57 outcomes have been measured.

[Starting evidence](#1-what-q56-established) · [New archive checks](#2-two-shortcuts-and-one-retrieval-result) · [Decision model](#3-what-ssm-must-infer) · [Gain](#4-how-much-new-evidence-can-change-a-decision) · [Ledger](#5-when-a-mutex-is-valid) · [S0–S15](#6-the-whole-dataflow) · [Attached equations](#7-where-the-attached-gain-equations-fit) · [Trial design](#8-the-fresh-experiment) · [Decision gates](#9-what-would-count-as-progress)

## 1. What Q56 established

[DATAFLOW.md][flow] and [MATH.md][math] describe a single-observation reader. Each input has a frozen list of proposed texts. An ordered-role success requires both people in their correct roles. A complete fact also requires the right verb, count, item and polarity. These measures concern the meaning of the report. They do not certify that the reported action actually happened.

| Evidence | Ordered roles | Complete facts | Interpretation |
| --- | ---: | ---: | --- |
| Original 96, cosine → Q56 | 81 → **89** | 78 → **85** | Signed role evidence improved selection. |
| Independent 96, cosine → Q56 | 77 → **88** | 71 → **80** | The improvement replicated. One correct polarity was lost. |
| Independent 96, force the role sign | 87 | 80 | A harder local rule cost one correct direction. |
| 32 designed swaps, both reports correct, Q56 → supplied opposite | 25 → **31** | 24 → **28** | The experiment supplied both partner and relation. |
| 128 paraphrase pairs, both correct, Q56 → supplied equal | 112 → **119** | 108 → **115** | Two pairs per underlying event, drawn from 64 events. |

**Three limits govern Q57.**

1. **Availability.** Of 16 incomplete facts in the independent panel, seven had no exact candidate and nine missed an available one. In v086 the correct direction was offered only with the wrong polarity. No selector on that list could recover the full fact. A later generator experiment must separately cross direction and polarity.
2. **Grammar.** Both mention orders finished at 44/48. Gains were eight for recipient first and three for actor first. The difference in gains had a 95% interval of −4.12 to +25.53 percentage points. In the controlled crossing the biggest gain was passive, actor first, 42 to 55 of 64. Preserve voice and mention order as separate controls. Neither establishes event identity.
3. **Scope.** A supplied single-transfer scope let the ledger pass 22/22 constructed cases. Enumeration verified 7,344 policy comparisons. A global direction lock made six mistakes, including three false contradictions on unknowns. These checks established what follows from the premise. Q57 must establish when the premise is available.

The unrestricted English result stayed at 32/96 in Q56. All proposed tests below distinguish the supported transfer vocabulary from open-language behavior.

## 2. Two shortcuts and one retrieval result

**New retrospective checks on the archived Q56 validation set.** No new embeddings, fitting or Q57 test cases were used. These checks motivate the protocol. They cannot serve as independent confirmation.

| Check | Designed swaps | Same-direction paraphrases | What the check sees |
| --- | ---: | ---: | --- |
| Top cosine neighbor is the designed counterpart | 64/64 endpoints | 256/256 endpoints | Only a search among the other 351 source vectors |
| Choose whichever parity has the higher joint Q56 score | 25/32 pairs | 117/128 pairs | Supplied pairs and frozen scores |
| Independent candidate indices changed by that choice | **0/32** | **0/128** | Both endpoints compared with Q56 |
| Exactly two changed token positions predicts a swap, otherwise predict a paraphrase | 32/32 | 128/128 | Supplied pairs and original source strings |

All 160 pairs were mutual nearest neighbors. The lowest similarity for a designed counterpart was 0.9588. Among 32 observations without a designed counterpart the highest nearest-neighbor similarity was 0.8483. **Those workloads were unusually easy to pair.** The swap similarities spanned 0.9588–0.9983 and paraphrase similarities 0.9793–0.9985. High similarity occurs in both. These ranges give no deployment cutoff.

All 160 pairs shared a token multiset after lowercasing and extracting ASCII letters and digits in runs. The two-position check exploits how the two panels were written. It has privileged access to text. It does not measure identity, especially when an identical sentence can describe a second transfer. The score-only check got 142/160 designed relations right with zero repairs. A constant equal prediction already gets 128/160. The panels have different constructions and dependent observations, so these totals are descriptive only.

### How much did Q56 amplify?

For this evaluation only, let $`y_i`$ be the highest score for the gold direction minus the highest for its reverse. For each pair define the mean aligned margin $`S`$ and imbalance $`B`$.

```math
S=(y_1+y_2)/2,\qquad B=(y_1-y_2)/2,\qquad
\min(y_1,y_2)=S-|B|.
```

With no ties both reports have correct roles exactly when $`S>|B|`$. On balanced role swaps the imbalance corresponds to the common directional offset up to sign. On paraphrases it measures the change in the aligned margin across wordings. Its meaning differs across the two panels.

| Archived panel | Mean aligned margin, cosine → Q56 | Mean absolute imbalance, cosine → Q56 | Both roles correct |
| --- | ---: | ---: | ---: |
| 32 swaps | 0.00870 → 0.06548 (7.53×) | 0.00775 → 0.03002 (3.88×) | 19 → 25 |
| 128 paraphrase pairs | 0.00599 → 0.04970 (8.30×) | 0.00263 → 0.01011 (3.84×) | 93 → 112 |

Q56 increased both the useful margin and the variation between endpoints. Multiplying every score by the same positive constant could enlarge both without changing a single decision. To cancel common rescaling, compare mean aligned margin divided by mean absolute imbalance. This ratio rose from 1.12 to 2.18 on swaps and 2.28 to 4.91 on paraphrases. It summarizes these score distributions. Count actual crossings of the inequality and complete-fact repairs to determine usefulness.

These are ratios of means in raw ranking units, with gold used only for retrospective orientation. The script reconstructs the signed margins from the two opposite score adjustments. A separate local check matched all 704 margins against the original candidate frames. The Q57 target is to reduce harmful imbalance while retaining signed separation on **independently identified** links.

**Reproduce the checks.** Run `python tools/rbf-field/q57_archive.py` from the [pinned checkout][checkout] root with Python 3.10 or later. For retrieval, run `python tools/rbf-field/q57_archive.py --vectors work56v` from the extracted private `ssm-q56-validation-replay` directory, with NumPy installed and the script on that path. The search checks digests, normalizes the archived 1,024-coordinate inputs, excludes self-matches and joins IDs after ranking. The companion `gain.html` varies the strength of a simulated relation on the original paired lists. It is a sensitivity analysis.

## 3. What SSM must infer

An **event slot** is a possible occurrence a claim refers to. A report can refer to a proposed or denied shipment even when no shipment happened. Preserve three different objects throughout inference.

| Object | Contents | Question |
| --- | --- | --- |
| Report | Source, observed context, candidate readings, provenance | What does this source assert or deny? |
| Possible event | Participants, action, item, compatible time and place, evidence of recurrence or uniqueness | Which occurrence could the report concern, if any? |
| Ledger | Scoped claims, allowed counts, provenance and conflicts | Which conclusions hold under the admissible interpretations? |

For each report retain an immutable independent Q56 reading and its alternatives. For each proposed link estimate separately

- **Identity** $`I_{ij}`$ — same occurrence, distinct occurrences, or insufficient evidence. A report may also have no relevant neighbor.
- **Orientation** $`R_{ij}`$ — equal, opposite, or unconstrained ordering of the reported roles, given a compatible unordered participant pair. A reversal of grammatical mention order alone leaves semantic roles unchanged.
- **Exclusivity** $`U_s`$ — whether the applicable scope permits at most one directed transfer for this pair, action and item. Record the evidence and its scope. A shared date, source or name pair alone is insufficient.
- **Status** — affirmed, denied, uncertain, corrected or attributed to a particular witness. Keep quantity, units and the range of the negation alongside it. Unsupported constructions remain unresolved.

Identity does not force agreement. Two witnesses can disagree about one shipment. Two different shipments can have the same direction. A return can be related to the first shipment yet be a separate occurrence. Reversing an assertion and negating it are different operations.

### Minimal challenge

Keep the report “Aria sent June three maps” fixed. Ask whether June sent Aria three maps within the stated scope.

| Independently observable context | Licensed response |
| --- | --- |
| Only the report is available | Unknown. There might have been a return. |
| The depot recorded at most one handoff of maps between them that morning, and both report and query concern that morning | Contradicted. The known positive transfer exhausts that scope. |
| An afternoon receipt records June returning three maps to Aria and the query covers the whole day | Supported. Preserve both occurrences. |
| The same single-handoff evidence applies and another witness explicitly reports the reverse in that interval | Inconsistent premises. Show both reports with provenance. |
| Replace the first report with “Aria did not send exactly three maps to June” under the same at-most-one rule | Unknown. Zero remains feasible in the first direction. |

When identical visible inputs admit different hidden histories, no deterministic rule can distinguish them. On three equally frequent hidden labels for exactly the same input the best forced guess succeeds one third of the time. Score the observable answer as unresolved when the histories disagree on the query. Do not award points for guessing a hidden record ID.

### How to find a link

1. Search the unpaired stream for neighbors using native cosine, then compare with lensed kernels and a reference-fitted event representation that pools over possible role orderings. Include a no-match option. Retain multiple neighbors and singletons. Never require one partner per report.
2. For a candidate link combine distributions over people, predicate, object and time with observable context, such as an intervening handoff, a return, a correction or repeated quotation. Use disagreement as a feature. A mismatch in one selected field cannot by itself rule out a shared event.
3. Train a simple reference-only, regularized classifier for identity, plus a separate predictor of relative role evidence. Fit and calibrate out of fold by whole scenario. Compare endpoint scores alone, context alone and both together. Hide evaluation labels, counterpart keys, file order, generator metadata, cluster size and relation tags.
4. Infer a consistent partition of resolvable mentions. Each report may start a fresh cluster. On small components enumerate admissible partitions. For a scalable comparison score merges against the best separate alternative with a penalty for unsupported links. Check transitivity across all pairs before merging. Keep competing partitions when evidence is insufficient. Log a rejected bridge instead of propagating a weak match through an entire chain.

## 4. How much new evidence can change a decision?

### The exact limit of the old scores

On a frozen list with both orientations of one unordered name pair, use a common canonical order to define the signs. Take the best candidate per direction. Q56 uses cosine on the near-match bypass, otherwise cosine plus 0.025 times the proposed actor-minus-recipient evidence. Define

```math
M_i^d=\max_{c:\,d(c)=d} J_i(c),\qquad
m_i=M_i^+-M_i^-,\qquad
b_i=(M_i^++M_i^-)/2 .
```

The best joint scores under equal and opposite directions follow immediately by taking the larger of two feasible sums.

```math
\begin{aligned}
S_{=}&=b_1+b_2+\tfrac12|m_1+m_2|,\\
S_{\ne}&=b_1+b_2+\tfrac12|m_1-m_2|,\\
S_{=}-S_{\ne}
&=\mathrm{sign}(m_1m_2)\min(|m_1|,|m_2|).
\end{aligned}
```

The independent maxima already satisfy one of the two relations. Maximizing over both gives the same maxima. The archive had zero ties and a maximum absolute gap-identity residual of $`3.33\times10^{-16}`$. This explains the 142 correct relation labels with no decision gain.

**Switch condition.** If a separate signal favors the other relation, an additive bonus $`\lambda`$ in matching units must exceed the weaker margin. For example, margins +0.08 and +0.02 favor equality. A 0.03 opposite-direction bonus changes the second reading. It cannot tell us whether the second report is a genuine return. At equal total scores retain the independent readings. When enforcing an external relation leaves two equally good orientations, flag unresolved. Missing compatible assignments do not license fabricated candidates.

A shared additive bias cancels in the opposite comparison $`m_1-m_2`$ and doubles in $`m_1+m_2`$. This is a condition for testing the Q50–Q52 bias hypothesis. It does not imply a shared bias across voices, unrelated events or sources.

### A bounded way to transmit evidence

Use raw Q56 score bonuses only for sensitivity plots. For the proposed model, calibrate local directional log odds $`L_i`$ on held-out reference folds. Let $`d_i\in\{-1,+1\}`$. The simplest two-report model multiplies local potentials by one nonnegative factor

```math
\psi_{ij}(d_i,d_j)=1+\kappa_{ij}d_i d_j,\qquad -1<\kappa_{ij}<1 .
```

A neutral link has zero coupling. A positive coupling favors agreement and a negative coupling favors opposite roles. The equal-versus-opposite log bonus is $`2\tanh^{-1}(\kappa_{ij})`$, where the inverse denotes the inverse hyperbolic tangent.

**Obtain the extra signal without counting the same evidence twice.** Let $`z`$ be the two local score profiles and $`h`$ be additional observable features, such as time, cross-sentence references or a separate source. On reference data estimate the log odds of equal versus opposite reported roles among comparable, linkable reports. Compare the estimate with and without $`h`$.

```math
\begin{aligned}
\ell(z,h)&=\log\frac{\Pr(R={=}\mid z,h)}{\Pr(R={\ne}\mid z,h)},\\
\delta&=\ell(z,h)-\ell(z),\qquad
\kappa_{ij}=w_{ij}\tanh(\delta/2),\quad 0\le w_{ij}\le1.
\end{aligned}
```

Here $`w_{ij}`$ shrinks unreliable comparisons toward neutrality. Estimate it on reference folds for the usefulness of the link, allowing related but distinct returns. Set it to zero for unsupported or incomparable links. Compare this design against direct joint calibration. The residual and shrinkage are model choices, with no guarantee of independence. Fit, clip and calibrate on reference data only. Context shuffled within matched blocks must lose any claimed advantage. If $`h`$ adds nothing, the matched model should recover Q56.

For this single binary edge, sum over the neighbor with local weight $`\exp(L_jd_j/2)`$. The exact increment to the receiving log odds and its bound are

```math
\begin{aligned}
\Delta L_i
 &=\log\frac{1+\kappa_{ij}\tanh(L_j/2)}
                 {1-\kappa_{ij}\tanh(L_j/2)},\\
|\Delta L_i|&\le\min\left(|L_j|,\log\frac{1+|\kappa_{ij}|}{1-|\kappa_{ij}|}\right).
\end{aligned}
```

At zero neighbor evidence the slope is $`\kappa_{ij}`$. A neutral link or indecisive neighbor sends zero. This is a testable signed gain with a saturation limit. Marginal odds and the earlier best-pair score solve different objectives. Do not apply both updates to the same evidence. Compare each with independent decoding.

Start with disjoint edges, then exact small components. For larger components compare one pass on a forest to a bounded joint search. Count each original source once. A duplicated quotation cannot act as a new witness. On any cycle of hard parity equations $`d_i d_j=r_{ij}`$, multiplying the equations requires $`\prod r_{ij}=+1`$. A negative product flags incompatible constraints. Keep the reports, suspend those locks and expose the conflict. A per-edge bound alone does not prove graph stability.

### How accurate must the extra signal be?

On fixed paired lists, forcing the wrong parity makes simultaneous pair success impossible. Let $`B`$ count independent successes and $`O`$ count successes under the correct supplied relation. If a forced rule guesses the wrong parity on $`H`$ of those $`O`$ pairs, the realized gain in successes is exactly $`O-B-H`$.

| Endpoint | Independent | Correct relation supplied | Most lost oracle successes still permitting a strict improvement |
| --- | ---: | ---: | ---: |
| Both directions, swaps | 25 | 31 | 5 |
| Both complete facts, swaps | 24 | 28 | **3** |
| Both directions, paraphrases | 112 | 119 | 6 |
| Both complete facts, paraphrases | 108 | 115 | **6** |

On the last row the rule has to retain at least 109 of the 115 potentially successful pairs. Its accuracy across all 128 can hide whether it lost the wrong six. These are conditional break-even calculations for forced binary assignments with supplied pairs. They do not set a universal probability threshold. In a stream, include missed links, false links, scope errors and abstentions directly.

## 5. When a mutex is valid

The decoder chooses a reading. The ledger reasons over what the reports say. An exclusivity rule belongs in the ledger. A direction bonus belongs in the decoder. Never use consistency with the ledger as a reason to rewrite a clear source.

For an action and item, let $`N_{s,a,b}`$ be a nonnegative integer total from person $`a`$ to person $`b`$ in the relevant scope. Infer the linkage of both the premise and the query to that scope. For each admissible world impose

```math
U_s=1\quad\Longrightarrow\quad N_{s,a,b}N_{s,b,a}=0 .
```

This is **at most one direction**. Both totals may be zero. The product alone does not limit the number of transfers in the same direction. If a model needs a unique occurrence, represent the occurrence count separately. Never merge counts from distinct shipments, and never add duplicate descriptions as separate quantities.

**Source of the license.** In the source-assisted experiment parse verifiable restrictions such as a unique handoff within a specified window. Resolve entities, time, action, units and query scope against that restriction. Save the original spans and a checkable proof for each hard exclusion. No scope key, trusted pair or relation tag is passed in. In the vector-only experiment learned scope confidence can affect ranking and evidence requests. It cannot by itself certify a world fact. Report conditional conclusions about decoded premises separately from source-verified ones.

**Uncertain identity.** Enumerate plausible event assignments on small scenarios, including a distinct-event interpretation when the evidence leaves it open. Within each assignment test feasibility with the query and with its complement. Across allowed assignments, take the union of feasible truth values.

| Query feasible | Complement feasible | Ledger result |
| --- | --- | --- |
| Yes | No | Supported |
| No | Yes | Contradicted |
| Yes | Yes | Unknown |
| No | No | Inconsistent |

Track conflicts in rejected interpretations too. A model cannot escape explicit inconsistency by inventing a second event forbidden by the source. Conversely a low-scoring partition cannot be discarded solely to prove a negative. If search is truncated and the proof is incomplete, defer. Deferral describes a system action. Unknown describes what follows from evidence.

For explicit counts, “did not send exactly three” permits zero or a different positive count. “Sent no maps” means zero. “Sent some maps” implies positivity. Only forced positivity under a valid license excludes a positive reverse claim. Test both directions of each query, denials, zero, repeated evidence, overlapping windows, independent returns and contradictory witnesses. Preserve the original Q56 validation treatment of premise-wide inconsistency as a regression control.

## 6. The whole dataflow

Use the existing [S0–S15 map][map] as the audit surface. The production Q56 comparison follows the existing route. Charts, spectra and field measurements run alongside it as probes unless a separate ablation explicitly uses them. Carry report IDs for logging only, outside feature tensors. Freeze and hash every transition before joining outcomes.

| Stage | Q57 intervention or measurement | Essential comparison |
| --- | --- | --- |
| S0 · Acquire | Construct unpaired streams, retain source boundaries and permissible context, seal world, mention and claim labels separately. | Shuffle ingestion order and opaque IDs. Keep semantic chronology when explicitly observed. |
| S1 · Embed | Freeze Cloudflare BGE-M3 CLS, all 1,024 coordinates. Embed mentions, optional context and proposals in separate streams. | Native cosine over every eligible neighbor, including singletons. Record vector and source hashes. |
| S2 · Frame | Fit centering, voice and event features, calibration and thresholds on reference folds. Carry alternative readings in both directions. | Native features versus a reference-fitted representation invariant to role exchange. Test which identity clues it loses. |
| S3 · Focus | Measure how often narrowing the pool drops every valid reference, or admits a same-name distractor. | Exhaustive search versus fixed neighbor budgets. Record no-match recall. |
| S4 · Lens | Sweep preregistered stereographic scales on references. Track true-link and false-link distance changes separately. | Native, lensed, equivalent reweighting and matched kernel precision. |
| S5 · Charts | Measure distances and signed projections for the same occurrence, a repeated occurrence and its return. | Full space versus reference projections. Two-dimensional overlap is a visualization. |
| S6 · Curve | Where the existing curve gate passes, test whether nearby positions retrieve the right occurrence in a repeated sequence. | Native retrieval and shuffled order. Record ineligible blocks. Never infer chronology from file order. |
| S7 · Atom | Change one observable cue such as morning to evening, or “again” to “also reported”. Include no change. | Matched wording, distinct scope. Pair with role reversal and negation edits that leave the reference unchanged. |
| S8 · Nulls | Break true links within matched grammar and vocabulary blocks. Test duplicate sources, shuffled context, template-only and two-position rules. | Preserve distractor counts and marginal frequencies. Report signed effects and empirical tails. |
| S9 · Spectra | On balanced subsets decompose changes by identity, direction, polarity, voice and order. Measure signed contrasts and interaction energy. | Q48 factorial controls, Q49 unsigned axis, Q50 relative signs and raw-product control. Label aliased effects when cells are missing. |
| S10 · Classes | Distinguish action families, possible event instances, no-link and unresolved states. Keep multiple instances of the same semantic type. | Compare type-only grouping, native centroid and instance retrieval. Include held-out vocabulary as a separate stress test. |
| S11 · Occupancy | Allocate normalized mass across plausible instances and a null option. Temper repeated-source contributions. | Check mass conservation, calibration, local concentration and sensitivity to added duplicates. |
| S12 · Verdict | Estimate whether to keep, rerank, seek a context window or defer. Require proof before a hard ledger exclusion. | Independent Q56, equal-cost random acquisition, fixed gap, learned policy and supplied-scope diagnostic. |
| S13 · Readout | Retrieve candidate reports, compare local margins, infer links and scoped constraints, retain conflicting testimony. | Log every proposed edge, supporting cues, alternative scope, sign, score and decision before and after coupling. |
| S14 · Decode | Select only from sealed Q55b proposals. Parse output independently. Preserve attribution and scope in a separate trace. | Frozen Q56 and cosine, same re-embedding budget. Count missing facts separately from selection errors. |
| S15 · Return | Re-embed selected text, rerun the fixed reader and compare original and returned facts, links and ledger decisions. | Text only versus text plus explicit scope record versus exact SSM1/SSE1 restoration. Strip the record to expose losses. Generated text stays unverified. |

**Critical boundary.** The six-field Q56 fact has no time, source or instance field. Two shipments with identical six fields can collapse to exactly the same output. A deterministic re-embedding of identical text cannot reconstruct which shipment was meant. Measure this collision rate before changing the renderer. Keep a lossless scope record for audit, then test a separate renderer that verbalizes only supported time, place and attribution. Never credit the text-only route for a side record it did not transmit.

## 7. Where the attached gain equations fit

The supplied `duck.ai_gain_2026-12-26_14-51-00.txt` groups several meanings of gain. The useful distinction for SSM is **what changes, in which units, relative to which input**. The table separates identities, proposed measurements and analogies.

| Family in the attachment | Role in SSM | Boundary |
| --- | --- | --- |
| Voltage, current, power, inverting and differential stages | Signed response to a perturbation at S1–S5 and S13. Compare response to a role swap with response to grammar. | Actual circuit components, current ratios, transistor bias and resistance values supply no parameters here. |
| Stage products, decibels and buffer gain | Local transport through differentiable stages, signed spectral changes at S8–S9, identity controls at S15. | A preserved norm can accompany a complete reversal. A unit-gain source round trip is a control. |
| Antenna directivity, efficiency, aperture, beamwidth, EIRP and Friis | S3–S4 retrieval concentration, S10–S11 allocation and endpoint scaling. Measure how many distractors receive high weight. | The lens identity below is exact. Radio range, wavelength, dish dimensions, dBi and dBd offsets do not enter it. |
| Feedback, proportional, integral and derivative gains | Bounded evidence transfer at S13. Later, regulate observable review workload at S12 if a real time series exists. | No physical loop gain or oscillation period is measured. Re-embedding one caption supplies no second witness. |
| Fusion, target versus engineering yield, energy return and heat-pump performance | Compare a local gain in eligible pairs with end-to-end correct facts per original input and per unit of cost. | Specify what costs enter each denominator. No physical breakeven or plasma threshold applies. |
| Laser gain and loss, work, charge and gravitational energy | Track amplification or decay of a controlled perturbation over repeated steps. | Exponential growth requires an appropriate recurrence. No optical cavity, population inversion or mechanical energy is identified. |

### S1–S9 · Measure direction separately from size

For a differentiable stage with Jacobian $`J`$, unit input perturbation $`v`$ and fixed signed output readout $`u`$, record $`u^\top Jv`$ alongside $`\|Jv\|`$. For discrete stages use matched interventions and measure actual repairs and losses. Compare identity-sensitive changes with nuisance effects at the same perturbation size. If the comparison input is zero, report the absolute change instead of dividing.

```math
J_{\mathrm{path}}=J_T\cdots J_1,\qquad
\|J_{\mathrm{path}}\|\le\prod_t\|J_t\|.
```

This is the Q43 ordered-transport issue. Products of scalar gains work along a fixed propagated path. Multiplying each stage’s best individual amplification generally overstates the result. At a branch, tie or candidate change, rerun the intervention.

For a positive energy ratio use $`10\log_{10}(E_1/E_0)`$. For amplitudes use $`20\log_{10}|a_1/a_0|`$ when energy is proportional to squared amplitude on the same scale. Save the sign separately. Zero output with positive reference gives negative infinity. The S8 convention labeled “dBc” is a level relative to one null standard deviation, $`20\log_{10}|z|`$. Report it explicitly as such. A zero null variance leaves it undefined. Neither a level nor a squared Walsh coefficient is a probability of identity.

### S4 → S11 · An exact two-endpoint gain

With unit pole $`p`$, unit vectors and positive scale $`s`$, Q48 gives the following identity for squared chord distance. For a Gaussian RBF with fixed $`\gamma`$, the last line follows by taking the log ratio.

```math
\begin{aligned}
c_s(x)&=\frac{2s}{1+p^\top x+s^2(1-p^\top x)},\\
d_s^2(x,y)&=c_s(x)c_s(y)d_1^2(x,y),\\
\log\frac{k_s(x,y)}{k_1(x,y)}
 &=-\gamma d_1^2(x,y)\left[c_s(x)c_s(y)-1\right].
\end{aligned}
```

For a fixed query the positive query factor cancels from nearest-neighbor ranking. It still affects the precision of a Gibbs vote. Compare the lens with the exact native-distance reweighting and a precision-matched control. The scale can help a distractor as easily as a true match. Simultaneous centered inversion has the Q48 Gram-equivalence control. Do not count it as a second independent signal.

For positive normalized priors $`\pi_c`$ and class mean kernel responses $`\bar k_c`$, define a directivity analogue

```math
p_c=\frac{\pi_c\bar k_c}{\sum_j\pi_j\bar k_j},\qquad
D_c=\frac{p_c}{\pi_c},\qquad \sum_c\pi_cD_c=1.
```

Track the peak ratio and how much mass lands on unrelated events. A narrowly concentrated wrong answer is a failure. In the Q43 reference field with inverse temperature $`t`$ and conditional means $`\mu_a,\mu_b`$, the signed log-odds response is $`\nabla_y\log(p_a/p_b)=t(\mu_a-\mu_b)`$. This gives a more specific test than concentration alone.

### S13 · The signed Q56 amplifier

For fixed winning candidates in the two orientations, outside the cosine bypass, let $`z=x-\bar x`$, voice estimate $`\hat h=u^\top z+h_0`$, and $`a,b`$ be the two people’s weight differences for the main and voice-interaction blocks of [the frozen selector][selector]. The direction margin obeys

```math
\begin{aligned}
m(x)&=x^\top(k_+-k_-)+0.05(a^\top z+\hat h\,b^\top z),\\
\nabla_x m&=k_+-k_-+0.05\left(a+\hat h b+u(b^\top z)\right).
\end{aligned}
```

For a unit input, project onto the tangent plane with $`I-xx^\top`$. Check the derivative by small normalized finite differences with fixed keys. Then rerun full candidate generation to measure branch changes. Compare the response to swapping people, changing time, negating a claim and moving the recipient phrase. The desired response differs by task. A role-preserving paraphrase should preserve the direction margin, while a true reversal should change its sign. A time change can alter event identity while preserving both roles.

### S12–S15 · Feedback and net delivery

The attachment’s expression $`A/(1+A\beta)`$ follows from the scalar equation $`y=A(x-\beta y)`$ when the denominator is nonzero. The deployed decoder does not satisfy that equation. For a later iterative update, first measure the local update Jacobian and check for growth, oscillation and duplicate amplification. For a scalar differentiable iteration a local derivative of magnitude below one is a sufficient local contraction condition with continuity near the fixed point. For graphs compare exact small solutions and repeated messages, including contradictory cycles.

Only after a real budget error is measured over time should a controller be tried. For example, with review load above target take positive error $`e_t`$ and increase the cost of requesting evidence. Compare fixed, proportional and bounded integral control offline with delays and a cap. Test derivative control only if it adds stability under noisy feedback. Freeze the test policy before evaluation. No live oscillation tuning and no use of hidden correctness to steer the current case.

For event $`A`$ meaning acceptance and $`F`$ meaning a correct complete fact, actual delivery equals $`\Pr(A)\Pr(F\mid A)`$. The old gap cutoff gives $`(72/96)(65/72)=65/96`$ complete deliveries, versus 80/96 before deferral. The 70/72 accepted directions answer a different question. Across a nested sequence of survival checks multiply conditional survival rates only. Count later recoveries separately. Never multiply marginal accuracies from different panels.

**Numerical checks of the derivations.** With NumPy generator seed 5701, the single-edge log-odds formula agreed with explicit summation on 10,000 random cases to within 3.3 × 10⁻¹⁴. The lens identity agreed to within 1.4 × 10⁻¹⁵ for 1,000 random stereographic pairs at scale 1.75. On 192 archived inputs with the frozen Q56 weights and synthetic fixed unit keys, the tangent derivative agreed with centered finite differences at step 10⁻⁵ to within 1.9 × 10⁻¹¹. These are algebra checks. They provide no estimate of event-link quality.

## 8. The fresh experiment

The sizes and thresholds below are proposed design choices. Use a reference-only pilot to estimate paired discordance, scenario dependence and the smallest useful gain. Freeze the final counts and analysis before collecting test outcomes.

### A. Make the target observable

Start with 48 development scenarios. Give independent readers only the permitted input and ask them to identify event references, exclusivity evidence and which claims remain open. Preserve disagreements and ambiguous cases. Revise confusing prompts before sealing, then retire the pilot from evaluation.

Build separate reference, calibration, locked test and independent replication sets. Target 640 reference and 160 calibration scenarios. For each test wave start with 320 fresh scenarios, 40 in each family below. Each contains one to six mentions. Mix scenarios into search pools with overlapping participants, items and near-duplicates. Hide scenario boundaries from retrieval. Keep paired counterfactuals, aliases and source descendants together when splitting and estimating uncertainty. Predefine independent pools as the resampling unit when retrieval crosses scenario boundaries.

| Family | Main failure exposed |
| --- | --- |
| One witnessed handoff with multiple paraphrases | Splitting a genuine shared event |
| Different transfers with exactly the same six fields | Merging recurrences after time or place disappears |
| Outward transfer and real return | Treating opposite roles as contradiction |
| Incompatible accounts of one restricted handoff | Silently forcing witness agreement |
| Denial, zero, partial count and explicit correction | Treating exclusion of one count as proof of zero |
| Singleton, unrelated decoy and incomplete context | Finding a partner by construction |
| Duplicate quotation, paraphrase chain and ambiguous bridge | Counting copies as new evidence or merging by transitivity alone |
| Same visible messages with added, withheld or swapped scope evidence | Guessing identity from hidden history or editorial style |

Cross the feasible combinations of equal and opposite role order, repeated and distinct events, voice, mention order, polarity, quantity, lexical overlap and context availability. Include identical strings across **different** events and very different strings for **one** event. Match the distribution of changed token positions, templates and numbers of reports across relations. Hold out whole writing patterns and event combinations. Use a separately authored replication with different distractor density. Test new names and predicates outside the fixed inventory separately with abstention and open-language controls.

### B. Keep evidence budgets explicit

| Track | Inputs | What it can demonstrate |
| --- | --- | --- |
| Q56 single | One bare vector, frozen lists and feedback | Reproduce the existing selector. |
| Q57 vector stream | Unpaired bare vectors and frozen reference models | Discover related mentions without source text. No time or document metadata unless encoded in a vector. |
| Q57 context | Same stream with independently observed context windows, embedded separately | Value of additional evidence at a fixed budget. Compare with a local model receiving the same windows. |
| Q57 source | Original text and observable source context from lossless records | Checkable scope extraction, query binding and logical conclusions. No external event labels. |
| Privileged diagnostic | Reveal neighbors only, then identity only on retrieved edges, parity only, uniqueness only and finally all | Localize the loss due to each missing input. Keep these scores outside operational results. |

Use exhaustive search as a small-pool reference, then compare 1, 3 and 8 neighbors per report. Compare 0, 10 and 25 context windows per 100 reports. Charge every acquired window once. Freeze one setting on calibration. In the first comparison all methods see the same purchased rows. In the second each may choose its own under the same budget. Include an independently decoded context baseline to distinguish a gain from reading more text from a gain due to linking.

### C. Compare progressively

1. Reproduce frozen cosine, Q56, signed hard lock and the historical 0.0349585 direction-gap rule. Keep the original conservative gate and non-event path visible.
2. Compare native nearest neighbor, type or participant grouping, time-only and template-only shortcuts, context-free parity maximization, and a global mutex as an explicit failure control.
3. Fit identity alone. Evaluate false merges and splits before using links to change anything. Then add incremental parity evidence. Measure soft, hard and no coupling on identical candidate lists.
4. Hold decoded reports fixed. Compare independent totals, inferred scopes without exclusion, conditional mutex and supplied-scope logic. Repeat on gold reports as a diagnostic to isolate extraction losses.
5. Cross selector change on/off with ledger change on/off. Replay through S14–S15. Test shuffled context, duplicated reports, sign reversal, missing compatible orientations, ties, source conflicts and cyclic links. Compare inference order permutations.
6. Only after the frozen-list comparison, offer missing direction × polarity combinations in a separately named generator arm. Recheck near matches, verb regressions, unrestricted English and downstream false contradictions.

## 9. What would count as progress?

**Primary decoding outcome.** Measure complete six-field reports correctly delivered after return divided by all eligible original reports, including abstentions in the denominator. Always record the pre-return result as well. Score duplicate-free event recovery separately by one-to-one matching of predicted clusters to identifiable gold occurrences. Report errors from missed occurrences, spurious events, wrong membership and wrong fields. Do not credit repeated delivery of the same occurrence as multiple distinct recoveries.

**Primary reasoning outcome.** Measure correct four-way judgments on a fixed set of affirmative and negative questions about these reports. Include per-class recall, the full confusion matrix, the number of matched contradiction/unknown pairs both answered correctly, false contradictions on real returns and conflicts hidden by rewriting. Score each track against what its evidence permits. Do not score a vector-only reader against a hidden context label.

**Intervention accounting.** With an unchanged denominator $`N`$, the paired change in correct delivery is

```math
\Delta_{\mathrm{delivery}}=
\frac{\#\mathrm{repairs}-\#\mathrm{harms}}{N}.
```

For an optional action $`a`$, compare expected benefit with leaving Q56 unchanged. Estimate repair and harm separately on held-out reference decisions. Include downstream damage to other linked reports.

```math
V(a)=v\Pr(\mathrm{repair}\mid a,x)-h\Pr(\mathrm{harm}\mid a,x)
      -c_{\mathrm{extra}}(a)-c_{\mathrm{unsafe}}\Pr(\mathrm{unsafe\ lock}\mid a,x).
```

Use common utility units and state any additional penalty for an unsafe exclusion explicitly. Keep the unchanged action at zero. Choose a change only when its estimated value is positive and the evidence contract permits it. A favorable score cannot waive the proof requirement. Report the full cost curve and the raw outcome counts.

**Proposed gates for advancing beyond a research branch**

- **Discovery.** Beat native retrieval plus the strongest reference-selected shortcut on identifiable links at a matched false-merge budget. Report recall at each search depth, no-match accuracy, link precision and recall, cluster splits, merges, Brier score and calibration by source and grammar.
- **Delivery.** Require a positive lower 95% paired bound over Q56 for complete delivery in the nominated track, at matched acquisition cost. Require no observed loss in polarity, count or item accuracy, and report field-wise intervals. Preserve bypass behavior, exact packets and the generated-output verification flag.
- **Reasoning.** Require a positive lower paired bound for four-way accuracy over the same-input no-mutex system, without reducing matched contradiction/unknown success. Publish individual recoveries and regressions. Claim separate results for identification, selection and reasoning if only some pass.
- **Safety.** Run a separate panel of at least 300 independently constructed negative-control scenarios per wave with one prespecified opportunity each for an unjustified exclusion. Include real returns, repeated transfers and missing scope. Require zero false exclusions and report how many true exclusions were recovered on positive controls. Zero out of 300 yields a one-sided 95% binomial upper bound of $`1-0.05^{1/300}\approx0.994\%`$ under independent common-risk sampling. Shared templates weaken that interpretation. Report family results and cluster uncertainty. A rule that never acts cannot pass the benefit gates.
- **Replication.** Use 10,000 paired resamples of independent pools, retaining all related variants and recomputing ratios of totals. Prespecify the primary comparisons, freeze seeds and report sensitivity to recurring names and syntax. Pass the same gates again on independently authored data before changing defaults. Keep exploratory arms separate.

### Execution order and saved evidence

| Checkpoint | Save before proceeding | Stop or redirect when |
| --- | --- | --- |
| 1 · Observability | Input contracts, examples, ambiguity audit, split hashes, blind annotator agreement and shortcut results | The visible context cannot identify the target or a writing shortcut solves it. Redesign the affected blocks. |
| 2 · Retrieval | Frozen embeddings, local lists and scores, neighbor inventory, identity predictions and calibration | Retrieval or no-match handling dominates the loss. Improve that stage before stronger constraints. |
| 3 · Inference | Signed evidence increments, candidate switches, partitions, proof traces, discarded links, queries and costs | Coupling repeats local choices, suppresses real returns or erases conflicts. Keep Q56. |
| 4 · Return | Original and returned decisions, source packet checks, field losses, scope collisions and paired uncertainty | Scope survives only in a side record. Limit the claim to the supported transport. |
| 5 · Replication | Sealed independent panels, offline replay, regression logs, per-case diffs and proposed DATAFLOW.md and MATH.md updates | Results fail to repeat. Publish the boundary and keep experimental routing opt-in. |

Keep raw vectors and fitted weights in the private replay. Archive manifests, hashes, code, case-level results and limitations with the research branch when the experiment is authorized.

**First build.** Start with two identical transfers at different times, two conflicting accounts of one transfer and a genuine return. Withhold the time and uniqueness evidence, then restore one clue at a time. The decisive observation is whether SSM changes only the conclusion that the added clue justifies.

---

**Provenance.** [Full stage map][map] · [Mathematical record][math] · [Q56 ranking code][selector] · [Independent protocol][protocol] · [Scored pairs][pairs] · [Scoped ledger][ledger] · [Original validation rows][rows]. The formulas for residual coupling, bounded message passing and proposed gates above are Q57 design proposals. The archived checks in Section 2 are retrospective calculations on the pinned Q56 validation files.

[map]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/papers/data/rbf-field/DATAFLOW.md
[flow]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/papers/data/rbf-field/DATAFLOW.md#q56-validation
[math]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/papers/data/rbf-field/MATH.md#q56-validation
[selector]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/tools/rbf-field/q56_select.py
[protocol]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/papers/data/rbf-field/q56v/protocol.json
[pairs]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/papers/data/rbf-field/q56v/pairs.json
[ledger]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/tools/rbf-field/q56v_ledger.py
[rows]: https://github.com/yubi-OS/yubiOS/blob/b83407faddc003151e951e2d9807204b98503cfc/papers/data/rbf-field/q56v/rows.json

[checkout]: https://github.com/yubi-OS/yubiOS/tree/b83407faddc003151e951e2d9807204b98503cfc
