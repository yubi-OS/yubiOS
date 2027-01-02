# Q28 follow-up · Did the reader buy the answers it needed?

**For 81 of 151 initial errors, the questions chosen by Q29 long search contained a subset that would have recovered the recorded class.** Only 63 ever reached it while following the chosen order, and 46 finished there. This is an exploratory audit of the [original Q29 paths](../adaptive/original-primary.json) on the same 430 occupation titles. The evaluator knows the target and all recorded ratings. The reader did not.

## Where recovery failed

We kept the 442 references, 22 groups, native title prior and Q29 paired answer model fixed. For each initial error we solved [the minimum-cost problem](../MATH.md#minimum-cost-with-paired-answers) twice, first over all 76 fields, then over only the fields the reader actually bought for that title. Each row below includes only titles that met every preceding condition. The last row counts repairs before subtracting harms to initially correct titles.

| Initial errors passing each condition | One step | Two steps | Long search |
|---|---:|---:|---:|
| A solution exists within 22 answers | 140 | 140 | 140 |
| Number bought reaches that title’s minimum | 79 | 104 | 113 |
| Some subset of the purchased fields wins | 48 | 68 | 81 |
| A prefix of the actual sequence wins | 47 | 60 | 63 |
| The terminal prediction wins | 42 | 48 | 46 |

For long search, **27** of the 140 received too few answers, **32** received enough answers but lacked a winning combination, **18** had one that never appeared as a winning prefix, and **17** reached the right class and lost it. Picking a previous prediction could at most rescue the last 17 on these fixed paths. Re-evaluating subsets could in principle reach the other 18. Neither bound tells a reader which decision to keep. The [primary evaluation](../adaptive/REPORT.md#cost-and-recognition) also counts 25 harms, giving $279+46-25=300$ correct after 2,229 checks.

**A missed subset.** Row 344, Septic Tank Servicers and Sewer Pipe Cleaners, starts in group 49. Every prefix of the seven purchased answers still selects 49. The second and third answers alone select the recorded group 47. Both Equipment Selection and Repairing and Maintaining Electronic Equipment were rated below 3. Including the first answer, Repairing at or above 3, keeps the winner at 49. Choosing those two fields using the recorded class is hindsight.

**A lost repair.** Row 193, Nannies, visits 39 after two answers and ends in 27 after 21. The [two-skill example](REPORT.md#what-changed-for-one-title) is specific to the skills panel. One activity, Evaluating Information to Determine Compliance with Standards below 3, suffices when activities are available.

## What changes when ratings are paired?

| Hindsight menu on the original 430 titles | Q28 independent | Q29 paired |
|---|---:|---:|
| Skills only, any subset | 383 | 382 |
| Activities only, any subset | 402 | 401 |
| Better separate menu for each title | 405 | 403 |
| Both menus, at most 22 answers | 419 | 419 |
| Both menus, any subset | 419 | 421 |
| Titles requiring both menus, uncapped | 14 | 18 |

**The same capped count hides four changes.** Biostatisticians (17 checks) and Construction and Building Inspectors (20) become reachable. First-Line Supervisors of Food Preparation and Serving Workers now needs 23 instead of 22, and Clinical and Counseling Psychologists needs 25 instead of 7. Thus two gains offset two losses at the cap. The paired model captures only disjoint pair dependencies.

All [14 original mixed-only titles](REPLAY.md) still need both menus. Only five of their specific saved solutions survive unchanged as winning sets. Re-optimizing brings 13 within the cap. Long search reached the paired minimum **count** on three of the 14. None of the three policies bought a winning subset for any of them. Changing the stopping point alone cannot repair those recorded paths. A future test could compare question selection and subset selection separately on fresh titles, charging for every acquired field and counting harms.

## Reproduce the audit

From the full repository root with Node 20+, Python 3.10+, NumPy and SciPy with MILP support, run the following offline.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 tools/rbf-field/check-reachability.py -v
node tools/rbf-field/adaptive-run.mjs check
node tools/rbf-field/reach-blocks.mjs --independent > independent.json
node tools/rbf-field/reach-blocks.mjs --check
node tools/rbf-field/reach-blocks.mjs > paired-replay.json
```

The [driver](../../../../tools/rbf-field/reach-blocks.mjs) uses the same fitted rates and conditional updates as the reader. The [solver](../../../../tools/rbf-field/reach_blocks.py) minimizes answered fields, with at most one nonempty choice per block. It requires infeasibility or a matching integer lower bound and rejects losing ties. The independent control checks all 151 errors against the archived minima for both individual panels and the combined menu. The paired run checks the returned sets in forward and reverse order. The comparison allows different equal-cost witnesses. These are numerical optima under fitted likelihoods.

In [paired.json](paired.json), each row uses the original evaluation index. Field indices are zero-based, skills 0–34 followed by activities 35–75. A null path is infeasible. `old` is the independent minimum and `oldStillWins` checks that particular saved set under the paired model. `both` allows either panel or a mix. The `restricted` entries describe the paid fields under each policy. The trace archive uses signed one-based indices. The result file is evaluation-only and never enters the policy.

[O*NET source and terms](LICENSE.md) · [Q28 protocol](PLAN.md) · [Q29 protocol](../adaptive/PLAN.md) · [Related fusion methods](../SOURCES.md#hyperspherical-fusion)
