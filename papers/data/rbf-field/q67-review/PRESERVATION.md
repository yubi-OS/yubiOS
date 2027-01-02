# OMN-229 · Does the Q67 guard preserve the Q65e regression results?

**Retain Q65e.** The guarded reader passed all 16 historical checks against Q56. It reversed one correct Q65e agenda answer and repaired none. On the [separate Q67e synthetic source panel](../q67e/README.md) it lost ten correct deliveries. The unchanged [Q65e requirements](../q65e/PLAN.md) are preservation floors. Passing them cannot establish superiority on new authors.

[Numerical replay](../../../../tools/rbf-field/q67_preservation.py) · [Paired results](preservation.json) · [Choices and cosine differences](preservation-picks.json.gz) · [Feedback](preservation-returns.json.gz) · [Tests](../../../../tools/rbf-field/test_q67_preservation.py)

## Sixteen fixed-width checks

Reopen only the historical Q65e regression kit. Use its original query vectors, ordered menus and keys. The fixed [Q67 reader](../q67/FREEZE.md) sees one query at a time. At nine it must equal Q65e. At 29 it can change the sender only when the support condition holds. Verify all original stock Q56 and Q65e choices at both widths against the sealed indices. Read the refitted Q56 choices from the same kit. Preserve the five missing routes as failures.

Each row below contains two checks. The clean endpoint requires all six fields on 256 reports per family. The competitive endpoint requires the correct actor and recipient on 512 per family, pooling the neutral and edited competition views. The control is Q56. The second comparison uses the original stock nine against the guard at 29. Only the first, third and fourth rows for each family match widths.

| Family | Control → guard widths | Clean correct | Lower bound, points | Direction correct | Lower bound, points |
|---|---|---:|---:|---:|---:|
| Request | Stock 9 → 9 | 232 → 248 | +3.13 | 405 → 470 | +7.81 |
| Request | Stock 9 → 29 | 232 → 250 | +3.52 | 405 → 468 | +7.42 |
| Request | Matched 29 → 29 | 218 → 250 | +7.42 | 406 → 468 | +7.23 |
| Request | Refit 29 → 29 | 208 → 250 | +10.55 | 398 → 468 | +7.81 |
| Agenda | Stock 9 → 9 | 230 → 242 | +2.34 | 419 → 481 | +7.03 |
| Agenda | Stock 9 → 29 | 230 → 247 | +3.13 | 419 → 482 | +7.42 |
| Agenda | Matched 29 → 29 | 228 → 247 | +3.52 | 422 → 482 | +7.23 |
| Agenda | Refit 29 → 29 | 231 → 247 | +1.95 | 405 → 482 | +9.57 |

Before substituting the guard, the scorer requires every Q65e historical block count, gain, transition count, interval and sign-flip tail to match [the original report](../q65e/results.json). It resamples the same 16 whole dyads per family in 20,000 draws with seed 50159. Each lower bound is the 2.5th percentile of the paired success-rate difference. The original requirement is at least −2 percentage points per check. Exact empirical bootstraps over all 16 to the 16th power draws agreed on all 16 decisions. The sign-flip tails count ties over 65,536 assignments. No new human observations or independent families entered this calculation.

Against **wide Q65e itself**, the wide and selective guard each tied on clean exactness and request direction. Each lost one agenda direction out of 512. Its paired interval was [−0.586, 0] percentage points. In report `qe-agenda-14-2-0-0-neutral`, the guard replaced the correct index 5 with index 1. The same nine cards were then mailed by Kai to Tess instead of by Tess to Kai. The error survived re-embedding. Both captions were already offered in the first nine.

## Complete delivered events and costs

These counts include 1,536 controlled reports and 96 authored singles. Commit the selected caption, use its actual cached embedding, regenerate the return menu and decode using the fixed wide Q65e receiver. A faithful hit requires both the correct selection and an identical returned frame. A passive hit requires the correct selection and passive recovery of its actor. The two return checks are separate.

| Reader | First-pass slots | Clean / 512 | Request / 512 | Agenda / 512 | Singles / 96 | Faithful / 1,632 | Passive / 1,632 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q56 at 9 | 14,643 | 462 | 164 | 231 | 69 | 926 | 920 |
| Q65e and guard at 9 | 14,643 | 490 | 328 | 394 | 74 | 1,286 | 1,279 |
| Q56 at 29 | 47,183 | 446 | 135 | 208 | 69 | 858 | 852 |
| Q65e at 29 | 47,183 | 497 | 416 | 462 | 76 | 1,451 | 1,444 |
| Guard at 29 | 47,183 | 497 | 416 | 461 | 76 | 1,450 | 1,443 |
| Guard, selective | 36,703 | 497 | 416 | 461 | 76 | 1,450 | 1,443 |

The selective guard retained nine offers on 524 routed reports and bought 20 more on 1,103. All savings came from clean reports and authored singles. The comparison at variable cost is a separate diagnostic. It cannot substitute for the fixed-width checks. All arms spent another 47,183 logical return slots and 4,881 passive slots. The full receiver repeated all 1,627 choices per arm, including 177 wrong guarded choices. The refitted Q56 is a direct preservation control only. The original study did not purchase a separate return for that arm.

## Reproduce

From the repository root use the [research dependencies](../../../../.github/lean/requirements-research.txt) and [restored split assets](../SPLIT-ASSETS.md). The offline recount verifies the original ZIP checksum and reads caption indices. The full numerical replay also checks model and input fingerprints, recomputes all fixed and selective choices and compares every score difference, passive margin and return. The decision archive keys are SHA-256 hashes of Q65e input texts, so case linkage and offer order come from the same pinned ZIP. Cosine differences are relative to Q65e at each fixed width. The gate is evaluated on the prefix alone. Return differences are relative to the receiver's chosen index. No new model was fitted.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
t=tools/rbf-field
d=papers/data/rbf-field/q67-review
tmp=$(mktemp -d)
python -B "$t/replay_split.py" --check
python -B -m pytest -q -p no:cacheprovider "$t/test_q67_preservation.py"
python -B "$t/ssm_weights.py" --install "$tmp/weights"
python -B "$t/q67_preservation.py" --weights "$tmp/weights" > "$tmp/replayed.json"
cmp "$tmp/replayed.json" "$d/preservation.json"
```

The two local CPU profiles agreed on the sealed choices and aggregate results. The [human confirmation design](../q66d/POWER.md) requires distinct provenance, full labels, power and replication. None of these historical checks can replace those requirements.
