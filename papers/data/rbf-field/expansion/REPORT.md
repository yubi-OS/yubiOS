# Q22–23 · When should recognition ask for more evidence?

**Directional selection did not beat a tuned fixed questionnaire on accuracy and cost together.** It got five more cases right while requesting 92 more checks. **We could identify higher-risk decisions**, including cases in which neither initial candidate was correct. The screen's net gain from expansion was nine cases. It missed the predeclared significance threshold.

[Protocol](PLAN.md) · [Locked comparator](lock.json) · [Measurements](results.json) · [Cloudflare receipt](receipt.json) · [Run the instrument](../../../../tools/rbf-field/EXPANSION.md) · [Q21](../pole/REPORT.md)

## Independent test

We used the [OpenStreetMap iD tagging schema](https://github.com/openstreetmap/id-tagging-schema/tree/3a72fdcfdaa1fab572a4c750f0ef902bd9ee45f8), an editor taxonomy independent of Schema.org. The [ISC notice](LICENSE.md) accompanies the [adapted data](presets.json). A preset name is the starting observation, its directory supplies the family and the compiled editor options supply verifiable answers. For example, “point” asks whether a preset supports point geometry. This measures recognition of preset families, not physical locations or actual map edits.

We used 404 unique display names across seven families. Each family supplied eight references and six development examples. We reserved the other 306 for scoring. Cloudflare Workers AI returned 420 BGE-M3 CLS vectors of 1,024 coordinates, one per name and one per primary prompt. Paths, gold tags and answers never entered those inputs. Primary questions use the compiled fields list. The 16 reserve coordinates use geometry or moreFields. These sources can be correlated.

The protocol was committed before embedding. The development lock preceded test scoring. No external model calls enter the replay. Counts measure one lookup per binary field group and assume equal costs. They do not measure latency or effort for a human.

## Q22 · Fixed versus directional

Keep Q20's two leading native normalized RBF families. Rank the 16 affirmative prompts by signed Gibbs tangent and spectral alignment on the native and powered charts. Choose both extremes, two from each end. Compare with one common set selected by exhaustively scoring 1,820 four-field sets on the development rows. Twenty-eight shared the best count, 25/42. Minimizing checks then using index order selected **access, fee, material and structure**.

Both arms retain record-specific weights and Q21's exact early stopping. “Fixed” describes which fields may be asked. The order within a panel adapts to the absolute weights. Each row also runs in panel order as a control. Every original decision matched the answer using all four fields.

| Initial rule | Correct / 306 | Checks | Checks in panel order | Macro recall |
|---|---:|---:|---:|---:|
| Name only | 142 | 0 | — | — |
| Common four | 148 | 268 | 350 | 52.9% |
| Directional four | 153 | 360 | 600 | 53.2% |

Relative to the fixed panel, directional selection repaired 14 and harmed 9. The one-sided paired exact p was 0.2024. The signed cost difference was −92 checks saved, randomization p = 1.0000. Even in literal fixed order the common panel used ten fewer checks than weight-ordered directional selection. The common and directional policies stopped without a question on 165 and 122 rows respectively.

Relative to name alone the directional panel repaired 19 and harmed 8 (p = 0.0261). Compared with whole-record shuffled primary answers it achieved 153 against a mean of 145.07 (p = 0.0282). Useful evidence can exist even when choosing the questions individually does not win.

## Q23 · Can we detect insufficient evidence before accepting a locked result?

The initial pair contained the correct family for 223 subjects. For the other **83**, no arrangement of answers that only chooses between A and B can succeed. A certificate is therefore a handoff point. Before returning the answer, check all seven families.

Let $s_c$ denote the native normalized RBF score. Let $r_{cj}=(1+n_{cj})/(2+n_c)$ be the add-one estimate of a positive answer, using only the 56 references and 42 development rows. For the answers actually disclosed, compute

$$
p_c \propto s_c^{20}\prod_{j\in K} r_{cj}^{b_j}(1-r_{cj})^{1-b_j}.
$$

Normalize across families. This auxiliary model assumes conditional independence and uses a frozen exponent. It differs from the Q20 Gibbs tangent and is uncalibrated. Flag the original panel's candidate if its mass is below 0.5. All other candidates remain available during review.

For each unused reserve question choose the largest expected information gain

$$
I_j=H_2\!\left(\sum_c p_c r_{cj}\right)-\sum_c p_c H_2(r_{cj}),
$$

where $H_2$ is binary entropy in natural units. Read one answer, update the distribution and choose the second question using that answer. Return the largest final mass. This expands the available evidence and candidate set. It does not retrain the embedder or change the original certificate. The two additional checks come from a predefined reserve, so this study does not discover new predicates automatically.

| Control | Directional correct / checks | Fixed correct / checks |
|---|---:|---:|
| Before review | 153 / 360 | 148 / 268 |
| Reopen flagged cases, no new answers | 158 / 360 | 150 / 268 |
| Flagged, fixed point and area checks | 164 / 536 | 155 / 428 |
| Flagged, two adaptive checks | 162 / 536 | 157 / 428 |
| Expand every record | 174 / 972 | 174 / 880 |

**Detection succeeded.** The directional rule flagged 88 cases. Of these 62 were initially wrong (70.5%), compared with 91 of 218 unflagged (41.7%). One-sided Fisher p = 0.0000040. The screen caught 40.5% of all directional errors. With the fixed panel, 59 of 80 flagged and 99 of 226 unflagged were wrong.

**Improvement was inconclusive.** Directional expansion repaired 22 cases, including six outside the shortlist, and harmed 13 (net +9, paired p = 0.0877). Compared with reopening alone, the two new answers repaired 12 and harmed 8 (net +4, p = 0.2517). The fixed arm also gained nine (20 repairs, 11 harms, p = 0.0748). Neither arm cleared the primary expansion test.

**The reserve contains signal.** Shuffling entire reserve rows while keeping receivers and flags fixed and rerunning both choices produced a mean of 151.06 correct versus 162 observed (p = 0.0011). Shuffling within the initial winning family also passed (p = 0.0001). Yet uniformly picking the same number of review cases averaged 159.06 (p = 0.2276). A bad answer can be easier to detect than to correct. All simulation tests use 9,999 draws and plus-one p values. The protocol requires all gates for a positive claim.

### Inspect three real presets

- **Shower** started with natural and barrier. Both address and traffic were absent. Q21 locked natural. Reopening alone still chose natural. Point geometry and an optional level or indoor field recovered amenity.
- **Ranger Station** started with highway and barrier. Reopening alone recovered amenity. Giving the reserve questions credit for that repair would overstate their contribution.
- **Ice Cream Shop** was correctly classified as amenity after three checks. Reopening switched it to leisure, and two additional answers failed to reverse the mistake.

### Limits and decision

Post-plan diagnostics found 223 distinct answer profiles among 306 test presets. Among the 225 without an exact 32-bit match in reference or development, directional and fixed panels scored 105 and 99 with 282 and 202 checks. Their adaptive expansions scored 111 and 105. Repeated editor templates, related names, class imbalance and a small development set limit generalization. The tests treat rows as exchangeable under their respective nulls. No multiplicity-adjusted claim is made for exploratory controls.

Expanding the 218 unflagged directional cases would have repaired 17 and harmed five at 436 additional checks. The screen left useful repairs behind. The fixed arm with adaptive review scored 157 at 428 checks. Directional reopening alone scored 158 at 360 checks. These are descriptive comparisons.

**Use the flag to request human review.** Keep both the original and revised candidate visible. The evidence supports a warning about the limits of the current panel. Automatic overrides and a general advantage for personalized questions remain unproven. A future test should estimate the expected gain from an available answer per unit cost, then evaluate that policy on fresh grouped data.
