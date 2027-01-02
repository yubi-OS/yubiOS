# Q42 · Which combinations justify a decision?

**Keep Q35 for the 705-check occupation benchmark.** Q42 learned to recognize a useful combination in a controlled experiment. The recorded occupation ratings provided much weaker evidence. Cross-questionnaire agreement frequently supported the wrong class. Use the evidence audit to expose conflicts and alternatives for review.

[Plan](PLAN.md) · [Math](../MATH.md#corroboration) · [Run and review](../../../../tools/rbf-field/CORROBORATE.md) · [Recorded scores](occupations.json) · [Verifier](verifier.json) · [Simulated scores](links.json) · [Learned combinations](discovery.json)

## Recorded occupation evidence

The original and reverse panels exchange training and evaluation families. They reuse earlier study data. Q35 uses the archived reference fits. Its purchase schedules replayed byte for byte. Q42 uses the same title vectors, Boolean Importance threshold of 3, 35 skills, 41 work activities, 22 major groups and 22-field limit per title. One paid Boolean costs one check, including ignored answers.

The reader scores a pair across questionnaires, rules out Q29 matched mates for that proposal and forecasts the second response conditional on each possible first response. It can stop after one. Only the first purchase is binding. The next round updates the history and reallocates the remaining budget across all titles. The search menu is bounded. It cannot promise the globally cheapest path. Separate questionnaires can still share errors.

| Policy | Original correct / 430 | Reverse correct / 442 | Checks by panel |
|---|---:|---:|---:|
| Title alone | 279 | 247 | 0 / 0 |
| Q35 | **325** | **287** | 705 / 705 |
| Q42 conditional | 315 | 280 | 705 / 705 |
| One step | 314 | 275 | 705 / 705 |
| Ignore first answer in second forecast | 313 | 277 | 705 / 705 |
| Shift answers one respondent | 287 | 247 | 705 / 705 |
| Q42 stop at price 0.05 | 311 | 272 | 267 / 244 |
| Q35 at matching spend | 318 | 265 | 267 / 244 |

The primary test failed. Against Q35, Q42 gained 5 titles and lost 15 on the original panel, then gained 8 and lost 15 in reverse. Paired family bootstrap intervals for the accuracy difference were [−4.41, −0.46] and [−3.83, +0.64] percentage points (9,999 draws, seed 34242). Both lower bounds had to exceed zero. The improvements over one step and marginal forecasts also had intervals crossing zero in both directions.

| Checks | Q35 original | Q42 original | Q35 reverse | Q42 reverse |
|---:|---:|---:|---:|---:|
| 350 | 319 | 313 | 279 | 273 |
| 500 | 326 | 312 | 285 | 281 |
| 600 | 328 | 313 | 287 | 278 |
| 705 | 325 | 315 | 287 | 280 |

**Price matters.** At 0.05 correct decisions per check, stopping early saved 438 and 461 checks (62.1% and 65.4%) while losing 14 and 15 correct titles against full Q35. Utility rose from 289.75 to 297.65 and from 251.75 to 259.80. Against Q35 at equal spend the utility differences were −7 and +7. Neither direction established an advantage. At high accuracy targets, even the 600-check Q35 prefix is worth testing prospectively. That observation comes from already inspected results.

### Where the shortfall arose

* Q42 repaired 51 and 46 initial errors while introducing 15 and 13. Q35 repaired 61 and 55 while introducing 15 and 15.
* A scorer with the answers could attain 337 and 306 correct using Q42's purchases, versus 348 and 310 with Q35's. The Q42 gaps of 22 and 26 are remaining selection errors within purchased evidence. The older uncapped original-panel ceiling of 421 concerns a different question.
* On the realized first-answer branches, the planner suggested 376 and 377 follow-ups. The next purchase for that title matched 121 and 122. Replanning and budget competition can cancel a follow-up.
* Summed forecast mass for opportunities requiring both fields was 17.33 and 18.32. The post-lock audit found 10 and 13 occasions where the correct class could win only with both additions. This compares a bounded forecast with exact subset search. Some proposed second answers were read only by the auditor. These are opportunities, not realized repairs.

### When support contradicts the correct interpretation

Among 180 and 190 queried titles, a skill block and an activity block each had to favor the proposed class over the strongest other Q33 group by at least 1.5 times. Their product and the full evidence ratio each had to reach four. A block favoring the rival by at least two counts as contrary. These operating definitions test the model's evidence. They carry no factual guarantee.

| Audit on queried titles | Original | Reverse |
|---|---:|---:|
| Correct among corroborated | 23/45 | 22/37 |
| Correct when also contradicted | 2/10 | 2/9 |
| Any contrary block | 36 | 49 |
| At least one contrary block entirely omitted by retained vote | 36 | 48 |
| Rival blocked by every paid subset | 124 | 122 |
| Of those, rival actually correct | 19 | 31 |

For **Medical and Clinical Laboratory Technicians** (29-2012.00), below-threshold Systems Analysis and Providing Consultation and Advice to Others reproduced the wrong group 31. The Science response favored the correct group 29 and the retained vote ignored it. Learning Strategies alone below threshold could reproduce 29. Both explanations were available. Choosing by agreement would still fail.

The cheapest subsets reproducing all final Q42 decisions total 126 and 143 checks. Empty subsets reproduce unchanged title votes. This is retrospective compression after acquiring 705 fields per panel. It gives no advance recipe for buying just those fields.

### Can a learned verifier improve the final decision?

The [follow-up](VERIFIER.md) held purchases fixed. Each fit used four reference-family folds with 5,746 and 5,590 examples respectively. A matched logistic readout compared the Q33 design with ten additional signed block features. Select the highest-ranked group reproducible by a paid subset. The Brier score sums squared probability errors over all classes before this feasibility filter. Lower is better.

| Panel and purchases | Plain → combined correct | Plain → combined Brier | Wrong among combined ≥90% | True group ≤1% |
|---|---:|---:|---:|---:|
| Original Q35 | 325 → 324 | .3843 → .3859 | 13/154 | 10 |
| Original Q42 | 314 → 314 | .3903 → .3920 | 13/156 | 12 |
| Reverse Q35 | 287 → 287 | .4540 → .4567 | 14/138 | 18 |
| Reverse Q42 | 280 → 279 | .4440 → .4483 | 14/138 | 17 |

No accuracy gain and worse probability error in all four comparisons. Do not automatically exclude classes using those probabilities.

## Controlled evidence for Q41

The [simulator](SIMULATION.md) supplies noisy external records created from the known actor outside the reader. The two names are given. The pooled verb is held fixed. A witness and the registry/event block have independent errors conditional on the actor. The linked records within that block are dependent. One alone has no information in the generating law. Fit only on 96 development sentences. The primary solver knows the link function and learned witness reliability .745 and linked reliability .934. The dynamic program optimizes orientation accuracy less price, so an incorrect verb can still spoil an exact triple.

Means over 32 noise draws per statement, with identical draws across policies. There are 288 primary and 96 harder statements. Each cell below reports **exact triples / checks / utility** with utility based on exact triples and price 0.05.

| Policy | Primary | Harder |
|---|---:|---:|
| Pooled, no purchases | 219 / 0 / 219 | 60 / 0 / 60 |
| Greedy or marginal | 229.53 / 138 / 222.63 | 65.44 / 52 / 62.84 |
| Known link, adaptive | **269.84 / 527.88 / 243.45** | 83.44 / 185.06 / 74.18 |
| Always buy the pair | 268.56 / 576 / 239.76 | **85.88 / 192 / 76.28** |
| Buy all | 271.13 / 864 / 227.93 | 84.03 / 288 / 69.63 |
| Shift event to another statement | 189.19 / 527.88 / 162.79 | 55.03 / 185.06 / 45.78 |
| One witness counted once | 229.53 / 288 / 215.13 | 65.44 / 96 / 60.64 |
| Same witness counted twice | 213.59 / 288 / 199.19 | 67.97 / 96 / 63.17 |

The predeclared positive control passed against greedy for utility and exact triples on both panels. Transfer favored buying both links every time. Counting a duplicate twice raised confidence and increased false exclusions from zero to 5.50 and 3.72, even though transfer accuracy improved. Mislinking records damaged both panels.

The adaptive known-link reader averaged 59.47 repairs and 8.63 harms on primary, 26.19 and 2.75 on transfer. It saw 31.72 and 8.81 conflicts. Its mean actor confidence was .936 and .932. The true actor received at most .05 probability in 3.00 and 2.06 cases. On the 24 historical statements it reached 20.94 exact at 43.19 checks. Utility fell to 18.78 against 20 for no purchase. See [all outcomes and first-draw ledgers](links.json).

### Discovering the link without specifying it

The [exploratory follow-up](DISCOVERY.md) learned a joint table over all eight possible response patterns given each actor, with one pseudocount per cell. It received neither the pairing nor the parity rule. Development information in bits was .1791 for the witness, .00085 for the registry and .00027 for the event. Registry plus event yielded **.6435 bits** versus .1801 and .1795 for the other pairs. The product of marginals missed that gain.

At .05 the learned joint table matched the known-link totals for checks and exact triples on all three panels. It falsely excluded the correct actor 3.06 and 1.78 times on average on primary and transfer. Increasing the price to .10 cut checks to 276 and 104 while reducing exact triples to 256.19 and 74.66. [Full price sweep](discovery.json) · [Frozen response probabilities and policies](discovery-policy.json).

**What remains.** The synthetic source links were reliable by construction. Before using this as a factual verifier, collect real, independently attributed records with event identifiers and acquisition costs. Evaluate on untouched events and providers. Include mislabeled links and duplicated provenance. Estimate the cost of falsely excluding a true interpretation separately from the cost of a check.

Recorded fields adapted from the [O*NET 27.0 Database](https://www.onetcenter.org/database.html), National Center for O*NET Development, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This analysis thresholds, groups and scores those fields. No new embedding calls or production changes.
