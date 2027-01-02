# Q28 · Which answers work only together?

**56 of the 151 initially wrong titles could reach their correct group with multiple recorded skills and could never do so with a single recorded skill.** Of these, 23 needed exactly two. The signed degree-two term helped rank successful pairs within those 23 titles. Choosing pairs for everyone by that score corrected 43 mistakes and introduced 35. A simpler expected net gain calculation corrected fewer mistakes but caused much less harm.

[Plan](PLAN.md) · [Math](../MATH.md#reachability) · [Reader and replay](../../../../tools/rbf-field/REACHABILITY.md) · [Input provenance](LICENSE.md) · [Evidence curves](curves.json) · [Blind results](results.json)

## What changed for one title

The title **Nannies** starts in group 29. Its recorded group is 39. Neither possible answer to any single skill can make 39 win. Compare 39 to 29 by the signed base-two log ratio of class masses.

| Recorded evidence | Log ratio | Winner among all 22 |
|---|---:|---:|
| Title alone | −1.992 | 29 |
| Science below 3 | −0.551 | 29 |
| Systems Analysis below 3 | −0.998 | 29 |
| Both | +0.442 | 39 |

Both ratings favor 39 over 29. Their contributions add to overcome the original deficit. The sign reversal is necessary against this rival. We also checked the other 20. The [reader](../../../../tools/rbf-field/reach_request.py) independently picks Science and Systems Evaluation and the two recorded answers also recover 39. Minimum solutions need not be unique.

## Reachability with hindsight

We kept 442 references and 430 evaluation titles from [Q27](../transitions/REPORT.md). Each has one of 22 major occupation groups. The title sets and earlier results were known. We retained the native title kernel, power 20, reference-only smoothed rates, importance threshold 3 and equal field cost. Each field can be used once. The maximum uses any subset up to the indicated budget, including asking nothing. Mean size counts all distinct winning groups, including wrong ones.

| Maximum answers | Skills correct | Mean set size | Activities correct | Mean set size |
|---:|---:|---:|---:|---:|
| 0 | 279 | 1.00 | 279 | 1.00 |
| 1 | 327 | 1.39 | 332 | 1.47 |
| 2 | 350 | 1.70 | 358 | 1.88 |
| 3 | 359 | 2.01 | 367 | 2.26 |
| 4 | 367 | 2.27 | 382 | 2.70 |
| 5 | 371 | 2.49 | 384 | 3.10 |
| 8 | 375 | 2.93 | 396 | 3.96 |
| 10 | 379 | 3.09 | 397 | 4.35 |
| Any subset of 35 or 41 | 383 | 3.35 | 402 | 5.19 |

The last reachable correct class first appeared at 19 skills or 14 activities. The remaining gaps were 47 and 28. Forcing all fields together instead gave 289 and 288 correct. The ceiling allows hindsight selection and cannot serve as an accuracy forecast. Of 84 errors where even hypothetical single-skill answers could never select the right class, recorded combinations reached 41, including 11 with pairs. This is a stronger condition than failure of the recorded single answers.

The [solver](../../../../tools/rbf-field/reachability.py) enumerates up to three answers and then solves binary log-ratio inequalities for each remaining destination. It checks upper bounds, solver status and integer lower bounds as applicable, and compares each solution with the original product winner. The files for [skills](skills-paths.json) and [activities](activities-paths.json) index evaluation row, then sorted destination. Each entry is a list of zero-based field positions, empty for the initial class and null when infeasible. These are numerical results under this scoring model. They do not bound what another model could recover.

## Could the instrument pick a successful combination?

The [plan](https://github.com/yubi-OS/yubiOS/commit/40f46c455c4a9965f3e062cd2cb2743a58317473) preceded scoring. The solver ran separately. The [choice lock](https://github.com/yubi-OS/yubiOS/commit/ef7fcba341a1d4f6c3bb2df0557e660232517b65) records top indices and scores before the scoring program joins responses and labels. This is an offline replay on familiar titles. The predictor receives no evaluation answers, minimum costs or gold labels. It sums the model probability of a correct change that no proper subset of the selected questions could produce on the same answers. Walsh levels describe that winner event on the answer cube.

For each title whose minimum is exactly k, AUC compares successful and unsuccessful k-sets with half credit for ties. Titles have equal weight. The primary 23 titles span 22 five-digit groups. Only 233 of their 13,685 candidate pairs succeed (1.70%). AUC measures ordering, not the probability that the first recommendation works.

| Panel | Minimum | Titles | Candidates per title | AUC through k−1 | Full AUC | Increment p |
|---|---:|---:|---:|---:|---:|---:|
| Skills | 2 | 23 | 595 | .95804 | .96061 | .0078 |
| Skills | 3 | 9 | 6,545 | .98736 | .98759 | .2496 |
| Activities | 2 | 26 | 820 | .94730 | .95326 | .0002 |
| Activities | 3 | 9 | 10,660 | .95073 | .95306 | .0514 |

The primary score beat chance (p=.0001) and degree one (difference +.002568, 95% prefix bootstrap interval +.000621 to +.004815). Group sign flips assume symmetric paired contrasts, using 9,999 draws and plus-one one-sided tails. Both tests had to pass .05. Activity and triple contrasts are secondary and unadjusted. Activities share titles with skills. Neither triple increment passed.

**How much comes from screening?** Degree zero already scores .90870. In a [post-plan check](diagnostics.json), removing pairs that cannot produce any locally new winner under any answer left about 118 of 595 per title. Within this smaller set AUC rose from .78717 to .80142 with degree two (p=.0019). The decision boundary itself accounts for much of the original ordering. The degree-one baseline already uses each pair's winner function, unlike a sum of two separate gains.

## What happens if everyone answers two questions?

Each rule chooses one pair for every title, costing 860 checks. The first-recovery column counts successes among the 23 titles requiring exactly two. Repairs and harms cover all 430.

| Skill pair priority | AUC | First recoveries | Repairs | Harms | Correct |
|---|---:|---:|---:|---:|---:|
| Signed degree 0 | .90870 | 7 | 30 | 19 | 290 |
| Through degree 1 | .95804 | 10 | 42 | 37 | 284 |
| Through degree 2 | .96061 | 11 | 43 | 35 | 287 |
| Joint expected gain | .76941 | 3 | 35 | 15 | 299 |
| Sum of individual gains | .48739 | 3 | 34 | 12 | 301 |
| Native pair cosine | .54783 | 0 | 15 | 9 | 285 |
| Powered pair cosine | .61402 | 0 | 21 | 11 | 289 |

The full pair rule also moved 41 wrong predictions to another wrong group. Shuffling whole answer profiles among titles while keeping the choices fixed averaged 238.89 correct (95% range 226–251, upper p=.0001). This tests response alignment under exchangeability. It does not isolate the Fourier term. Compared with joint gain, full pair accuracy differed by −2.79 percentage points (95% interval −6.25 to +.48, one-sided p=.9606 for superiority). The activity pair count was 278 versus 299. Full triples reached 283 versus 303 on skills and 281 versus 295 on activities.

The semantic controls use [595 new Cloudflare BGE-M3 CLS embeddings](receipt.json) of field-name pairs and the archived 1,024-coordinate title vectors. Only these controls compare native and powered cosine. The ranking result belongs to the answer model. It establishes no lens advantage.

## Combining the panels

An exploratory [gold-only optimization](diagnostics.json) used all 76 fields. Of 25 errors unreachable through either panel alone, combinations across panels reached 14. That leaves 11 unreachable and gives an optimistic 419/430 ceiling. In total 35 errors needed fewer checks than their best separate option, counting newly feasible routes. For Recycling Coordinators the minimum fell from five skills or three activities to two checks, Negotiation plus Providing Consultation and Advice to Others.

This calculation treats correlated fields as conditionally independent. Repeated evidence may therefore receive too much weight. We tested blind selection within each panel only. A follow-up should freeze a cross-panel choice and stopping rule, model redundant answers, and measure repairs and harms on fresh titles at the same cost. Until then use the signed ranking to inspect potential recoveries and keep broad assignment advisory.
