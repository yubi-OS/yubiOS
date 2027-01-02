# Q24 · How many correct decisions does one more answer buy?

**The expected gain is computable before disclosure. Its magnitude was optimistic, and ranking by it did not beat Q23 on fresh data.** With 252 reserve checks on 350 new presets, both two-question queues scored 179 when unreviewed records kept the original decision. Giving every record free reconsideration put the Q24 tree at 183 and one-answer scheduling at 186. A randomized scheduler choosing among records with a positive estimated gain averaged 185.94. The answers were useful, but we have no evidence that their exact priority order was better.

[Protocol](PLAN.md) · [Frozen queues](queues.json) · [Measurements](results.json) · [Secondary controls](controls.json) · [Run locally](../../../../tools/rbf-field/RECOVERY.md)

## Design and data

We kept the [Q22–23](../expansion/REPORT.md) bank, model and field vocabulary. The primary sample consists of 350 new nested presets in 65 parent groups from the [same pinned iD taxonomy](https://github.com/openstreetmap/id-tagging-schema/tree/3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8). The [adapted manifest](nested.json) is distributed with the [iD Contributors ISC notice](../expansion/LICENSE.md). Cloudflare Workers AI embedded only the new display names, once per name, at full BGE-M3 CLS width ([receipt](receipt.json)). Names are disjoint from all 404 earlier names after case and whitespace normalization. The observations are editor definitions. The new sample tests transfer across depth within the same taxonomy. Some parent templates can occur in the original bank.

The [plan](PLAN.md) preceded inference. We committed the [queue lock](queues.json) before evaluating reserve outcomes. Directory labels and parent identifiers enter scoring only. Q20 uses native RBF scores, signed Gibbs tangents and spectral contrasts in the native and powered charts. Q21 stops when all binary completions agree. Q23 supplies the seven-family distribution and add-one field likelihoods from the same 56 references and 42 development examples. Q24 did no further fitting. We charge one unit per verified binary editor option group. This is a count of information requests, not elapsed time.

## Derivation · separate reconsideration from acquisition

Let $p_c$ be Q23's auxiliary mass after only the primary answers disclosed so far, $a$ the original certified class, and $r_{cj}$ the fitted probability of yes to reserve question $j$ in family $c$. Under zero-one loss, the best current decision succeeds with model probability $B=\max_c p_c$. Reconsideration without looking up a field has estimated gain $B-p_a$.

For one check of cost $k_j>0$, the expected **net** additional correct decisions per unit cost are

$$
g_j=\frac{\max_c(p_c r_{cj})+\max_c[p_c(1-r_{cj})]-B}{k_j}.
$$

Each maximum is joint mass of an answer and its best decision. Multiplying a conditional success probability by the probability of seeing that answer cancels the normalizer. Keeping the same winning class for both answers yields $B$, so the model gain cannot be negative. If an answer changes uncertainty without changing the best decision, it earns zero immediate gain. A two-step policy can still benefit from such an answer. The empirical gain can be negative if the model is wrong.

For Q23's frozen two-question tree $T$, let $\ell$ range over four paths. The second question depends on the first reply. Under Q23's conditional independence assumption,

$$
V(T)=\sum_{\ell}\max_c\left[p_c\prod_{(j,b)\in\ell}r_{cj}^{b}(1-r_{cj})^{1-b}\right],
\qquad g_T=(V(T)-B)/2.
$$

For a selected record the total expected gain over the original panel is $(B-p_a)+2g_T$. Acquisition is credited only with the second term. The primary policy ranks by $g_T$, keeps the original answer on unselected records, and matches Q23's reserve budget. This design isolates a change in queue order but does not maximize total expected gain against the original panel. Ranking by total gain is a separate control. In a cohort with a common starting decision, observed gain per check is (repairs − harms) / checks.

## Primary result · change the queue and nothing else

The directional primary panel used 535 checks. Q23 and Q24 assigned two further checks each to 126 records, with 98 in common. Q24 gained seven correct decisions relative to Q23 and lost seven. Grouped by the first two path components, six groups gained, six lost, and 53 tied.

| Fresh directional comparison | Correct / 350 | Reserve checks | Repairs / harms vs panel |
|---|---:|---:|---:|
| Original panel | 175 | 0 | — |
| Reconsider all seven for everyone | 172 | 0 | 14 / 17 |
| Q23 risk queue | 179 | 252 | 24 / 20 |
| Q24 marginal gain queue | 179 | 252 | 22 / 18 |
| Rank by total gain | 180 | 252 | — |
| One answer at a time | 186 | 252 | 33 / 22 |
| Two checks for every record | 190 | 700 | 39 / 24 |

The predeclared joint criterion failed. Paired parent-level sign randomization gave p = 0.5914. Picking 126 records uniformly gave mean net +5.37 versus observed +4 (p = 0.6885). Permuting whole reserve rows while reevaluating both question branches gave mean 167.98 correct versus 179 observed (p = 0.0041). All simulated controls used 9,999 seeded draws with one-sided plus-one correction. The shuffles assume exchangeability and do not remove all within-template dependence.

## Common baseline · free reconsideration for all

Giving every unqueried record the same free reconsideration as the single-answer rule changes the comparison. Starting from 172/350, each queue spent 252 reserve checks.

| Schedule | Repairs | Harms | Correct / 350 |
|---|---:|---:|---:|
| Q23 risk queue | 18 | 11 | 179 |
| Q24 marginal gain queue | 21 | 10 | 183 |
| One answer at a time | 28 | 14 | 186 |

Q24’s two-question queue gained 11 correct decisions, or **4.37 per 100 checks**, against 26.03 expected (10.33 per 100). Q24's highest-ranked fifth achieved 7.86 per 100 against 12.29 estimated. The next two fifths achieved 0.71 and 2.86. Estimated value was not well calibrated or strictly ordered.

## One answer at a time · secondary analysis

At each step buy the best remaining $g_j$ across cases, update only the affected distribution, and return its next best check to the queue. Start from free reconsideration for all, allow at most two answers per case and stop on zero positive gain or budget exhaustion. This greedy rule changes both question selection and scheduling. It is not a proof of optimal planning.

On fresh directional data, 179 cases received 252 checks. Relative to free reconsideration the procedure repaired 28 and harmed 14, or **5.56 net correct per 100 checks**. It predicted 32.09 net repairs and realized 14. Compared with Q23 it gained 14 cases and lost seven, with grouped p = 0.1372. The overall comparison with Q23 includes a changed default decision on unqueried records.

Two post-plan controls replayed the entire sequential process. Shuffling answers dropped mean accuracy to 169.92 correct (p = 0.0007). Giving each eligible case an equal chance to be served next while retaining its best question yielded 185.94 (p = 0.5529). Both controls used exactly 252 checks in every draw. This supports matched evidence. Neither the exact priority ranking nor the eligibility rule alone has been validated as necessary.

## The 17 missed repairs

Q23 had skipped 17 original cases that its two answers could have repaired. Reranking the same two-check trees reached four, while displacing four previously repaired cases. The one-answer allocator recovered **nine**. All nine were wrong even after free reconsideration. Eight remained wrong. This retrospective slice has no independent confirmatory status.

| Cohort and initial panel | Reserve budget | Q23 | Q24 tree | Q24 single | Previously missed recovered by single |
|---|---:|---:|---:|---:|---:|
| Original directional, 306 | 176 | 162 | 167 | 171 | 9 / 17 |
| Original fixed, 306 | 160 | 157 | 159 | 168 | 12 / 22 |
| Fresh directional, 350 | 252 | 179 | 179 | 186 | 8 / 15 |
| Fresh fixed, 350 | 254 | 183 | 187 | 187 | 11 / 19 |

The fresh fixed panel used 402 primary checks. Fixed plus single reached 187 with 656 total checks. Directional plus single reached 186 with 787. These descriptive results make a fixed primary questionnaire an important benchmark. The fixed and directional arms have different budgets because each reproduced its own Q23 screen. In the table, the Q23 and Q24 tree columns retain the original default on unreviewed rows. The single-answer column uses free reconsideration throughout.

**Fortified Tower** illustrates recovery. Both two-question queues passed over the initial barrier decision. The single allocator first asked whether point geometry was supported. A yes raised the estimated value of an area check. The second yes led to man_made, the correct family. **Four Square Court** illustrates a loss. The two-question procedure recovered leisure, but the single allocator stopped after one field and retained natural.

## Operational conclusion

Keep this instrument advisory. Show the panel decision, the free alternative, the chosen fields and the proposed revision. Treat the estimates as model-based priorities. They overstate the observed benefit, and a high score is not a probability of repairing a particular case. The next validation should compare a calibrated gain estimator with the random-positive scheduler on independent parent groups. The current results do not justify automatic overrides.
