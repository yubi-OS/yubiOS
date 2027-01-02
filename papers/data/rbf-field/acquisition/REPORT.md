# Q19 · Which records benefit from additional evidence?

**The residuals located errors much better than they predicted successful repairs.** With 44 requests the combined queue reached 37 of the 93 cases where both original readings failed. Adding source context to the native embedding repaired nine cases and broke two correct readings. The selection rule failed its predeclared tests against random acquisition and native margin. Correctly matched text also failed to beat shuffled context within that queue. Use this as a review instrument and keep the original labels.

[Plan](PLAN.md) · [Locked orders](queues.json) · [Evidence receipt](receipt.json) · [All budgets](results.json) · [Replay and use](../../../../tools/rbf-field/ACQUISITION.md)

## Accounting for all 93 shared errors

| Outcome under 44 combined requests | Records |
|---|---:|
| No eligible source text | 7 |
| Eligible but outside the queue | 49 |
| Requested and still wrong | 28 |
| Requested and now correct | **9** |

Of the other seven requested records, five remained correct and two became wrong. This increased native recognition from 126/220 (57.3%) to 133/220 (60.5%), a gain of 3.18 percentage points. Both counts include unavailable and unrequested cases. Under the same 44 requests the lensed classification made two repairs and two new errors, leaving it at 107/220.

## Input and boundaries

The [Q18 property sets](../selection/queries.json) already have known benchmark outcomes. Q19 measures newly acquired context on those same records. It is a paired follow-up. Gold remains the six-family first-parent convention. The original predictions and frozen 404-reference bank are unchanged.

For each property set take the first public JSON-LD block previously linked to it. Use the string values of name, headline and description only, cleaned and capped at 240 characters. The [manifest](manifest.json) records source block, eligible field names before truncation, length, SHA-256 and response row. We found 159 responses (148 distinct cleaned strings) and 61 absences. We did not send IDs, field names, type annotations, ancestry, reference definitions or gold labels in the context payload. Free text can itself contain category clues.

We [locked the request orders](https://github.com/yubi-OS/yubiOS/commit/3628d0b44e3353c2cb859b2158aa1a4f7832c358) before embedding responses. For offline comparison we actually embedded all 159 through Cloudflare Workers AI @cf/baai/bge-m3, CLS, 1,024 coordinates. A 44-request policy is a simulation over those recorded responses, assuming availability is known for free. Each requested record costs one unit. Request counts do not equal tokens or provider charges. Combined used 1,337 characters and six records with description fields. Gap used 2,276 and eleven.

Derived from [Schema.org 30.1 examples](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-all-examples.txt) and [type data](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-current-https-types.csv), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Repeated titles and related subjects limit generalization beyond this bank.

## From geometry and signed modes to a request

In each chart let $c$ be the Q17 normalized ×4 RBF winner. For a positive semidefinite kernel $K$, measure how far the query is from the direction of that family's reference mean by

$$
r_K(x,c) = 1-\frac{\operatorname{mean}_{i\in c}K(x,r_i)}
 {\sqrt{K(x,x)\operatorname{mean}_{i,j\in c} K(r_i,r_j)}}.
$$

A zero norm gives zero alignment. For a unit feature and unit mean direction this residual is half their squared distance. The geometric block averages RBF residuals over native and lensed charts. The spectral block averages ten residuals from both charts using the [Q18 kernels](../selection/REPORT.md). Three are Walsh degree averages at degrees 1, 2 and 3 over eight median-sign coordinates. Two use the degree-three Legendre kernel on the reference PC 1–3 and PC 4–6 spheres. Signed inner products retain class alignment. The Q19 residual compares to the winning family, while Q18's features contrasted two families.

Within the available pool, average the two block percentile ranks, highest first. Fit no coefficients to returns. Break ties in source order. The control queues use either block separately, the smallest native RBF gap or the weakest Q18 maximum support. For requested items use

$$
z_i=\frac{\hat{x}_i+\hat{e}_i}{\lVert\hat{x}_i+\hat{e}_i\rVert_2}
$$

where hats denote unit-normalized original and evidence embeddings. Apply each frozen classifier to this same fused vector. No decoding or feedback from evaluation labels is used. The primary endpoint is change in native correct count, $\sum_{i\in Q}(1[\hat y(z_i)=y_i]-1[\hat y(x_i)=y_i])$.

## Equal budget, 44 requests

| Queue | Shared misses reached | Native repairs | New errors | Net | Native correct / 220 | Lensed correct / 220 |
|---|---:|---:|---:|---:|---:|---:|
| Combined | 37 | 9 | 2 | **+7** | 133 | 107 |
| Geometry | 27 | 5 | 2 | +3 | 129 | 106 |
| Spectra | 35 | 9 | 5 | +4 | 130 | 108 |
| Native gap | 32 | 10 | 5 | +5 | 131 | 113 |
| Q18 support | 32 | 9 | 5 | +4 | 130 | 112 |

The combined queue's advantage over gap came from fewer new mistakes. Gap actually repaired one more. Under the frozen combined order, native net gains at budgets 11, 22, 44, 66, 88 and 159 were +2, +2, +7, +8, +9 and +10. All 159 responses repaired 21 native errors, including 20 shared errors, and introduced 11. Even with knowledge of every fusion outcome, a 44-item queue could achieve at most +21. Using evidence alone at 44 yielded +8 (12 repairs, four harms). At 159 it yielded −2 (28 repairs, 30 harms). These are secondary controls.

## Did targeting and correct pairing matter?

- **Unchanged native.** Nine versus two gives two-sided exact paired p = 0.06543.
- **Uniform random requests.** The 159 eligible rows contain 21 gains, 11 losses and 127 unchanged outcomes under native fusion. Sampling 44 without replacement gives expected gain +2.77. Summing the multivariate hypergeometric mass for gain at least seven gives p = 0.06840.
- **Native gap.** On identical records the two policies yield eight combined-only successes and six gap-only successes (paired p = 0.79053). Both predeclared superiority tests missed 0.05.
- **Response identity.** Among the selected 44, 14 were correct after matching. Randomly permuting the same evidence among those 44 achieved 15.33 correct on average over 999 draws (seed 34219, add-one upper tail 0.797). Seven were correct before any fusion. Merely moving a point can change its assigned family. The observed gain cannot be attributed confidently to the specific information in the matched text.

## Exploratory checks after scoring

**Error location versus repairability.** Uniform sampling would reach 44 × 86/159 = 23.80 shared errors on average. The combined queue reached 37 (finite-pool upper tail 0.00000143). Conditional on those 37, nine recovered versus 11 of the 49 remaining eligible shared errors. Under uniform selection of 37 out of 86 shared errors with 20 recoverable, the upper tail is 0.519. These [diagnostics](diagnostics.json) use labels for analysis only and were added after the primary result. They do not change the promotion decision.

**Class concentration.** Native originally called 38 of 44 selected records Intangible, although only three carried that label. All nine repairs moved out of Intangible. For example P190 went from Intangible to CreativeWork with its game title. It also reached CreativeWork with 22 of 43 other texts. P032 and P041 share the same cleaned title. Excluding identical text, nine of 42 substitutions for P032 and eleven of 42 for P041 produced Organization. P003 and P128 were the two new errors. The [substitution counts](placebo.json) test every distinct-from-source response row within each pool, allowing duplicates among alternatives. Over all 159 available items, matched fusion yielded 82 correct versus 75.10 expected with different-text replacements. This separate descriptive comparison does not rescue the selected-queue test.

**Practical decision.** Request human verification when these signals flag a record. Preserve both original and enriched readings. The next informative test would ask for a discriminating fact about the subject, for example whether a record describes an organizing institution or an event it runs. Obtain that fact independently, and compare against matched-length unrelated responses on new subjects. This experiment does not establish that requesting any particular field will reliably fix the answer.
