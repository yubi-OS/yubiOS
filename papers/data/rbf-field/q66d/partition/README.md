# OMN-250 · Which facts survive a new report?

[Registration](PLAN.md) · [Source manifest](manifest.json) · [Partition lock](lock.json) · [Contributor correction](CONTRIBUTORS.md) · [Earlier exposure](exposure.json) · [Labels](gold.json) · [All choices and cosine differences](choices.json) · [Scores](scores.json)

**Q65e and the screened quantity correction each returned 30 of the 32 facts they could express.** The two errors both reversed Nora and Luca. One report affirmed that Nora gave Luca six keys and one denied it. Adding the inventory screen withheld all 16 unsupported reports while retaining those same 30 correct returns. It did not resolve the reversal.

## Complete denominators

The [locked design](https://github.com/yubi-OS/yubiOS/commit/460e996c44f74e5f4045b0c14a104672d9083774) kept both directions and signs together. One controlled generator supplied 48 preservation reports about twelve pairs. Eight pairs use the existing alphabet. Four have new names, two also use verbs outside the six-word alphabet. In the plan, “novel” means outside that alphabet. The earlier Q66d routing panel already included dispatch.

| Preservation policy | Correct target offered | Correct first choice | Correct after return | Wrong after return | Abstained |
|---|---:|---:|---:|---:|---:|
| Q65e, 29 positions | 32 | 30 | 30 | 18 | 0 |
| Q66d, cost 32 | 32 | 30 | 30 | 18 | 0 |
| Q66d with inventory | 32 | 30 | 30 | 2 | 16 |

Each row sums to 48 across the final three outcomes. Under the inventory policy, 30/32 issued answers were correct and 30/48 inputs yielded a correct answer. The 16 abstentions protected against incorrect substitutions without increasing the number of correct answers. On the [older panel](../README.md), the same inventory screen passed unseen verbs when both names were familiar. The 16 new cases all have unfamiliar participants. They cannot isolate verb detection.

The three screened changes were all in the Bexley and Sumi quartet. The correction replaced **six** tickets with **eight** on three unsupported reports. Each already had an incorrect participant, so whole-fact accuracy hid the damage. The original diagnostic logged the cost-2 count alongside the cost-32 menu. The corrected receipt records both `count_cost2` and the applied `count`. They differ on 13 reports. Recomputing the receipt left every selected caption, readback, cosine difference and score unchanged.

## What was held out?

The [permission check](../PARTITIONS.md) separates five source partitions across all declared authors, participants, unordered pairs, predicate families, templates, related edits and normalized texts. The [supplement](contributors.json) resolves the translators and joint pen name omitted from the initial byline metadata. No assignment changed. The training and calibration excerpts were reserved and never used for fitting. The two test excerpts and one replication excerpt all lacked an event route. Each target was outside the fixed inventory. Score them as 0/2 and 0/1 with three abstentions, separate from preservation. Original authors wrote the excerpts. The event labels are machine annotations.

The lock controls permission to use new inputs. It cannot erase historical exposure. The [historical comparison](exposure.json) found zero complete fact or verbatim text matches across the 18 reconstructed groups. These groups overlap. The known training union includes all 16 familiar names, all eight familiar dyads and three of the preservation verbs. The original router also has unmeasured prose and caption rows. External encoder pretraining and complete author lineage are unknown. The current controls therefore fail a model-wide claim of independence. The 48 controlled variants share one author. No uncertainty interval, promotion or human confirmation follows from this test.

## Repeat

From the repository root, run the [earlier restoration](../../REPLAY-INPUTS.md) and [Q66d restore](../REPLAY.md) to set `base` and `weights`. The first commands check assignment, earlier exposure and recorded choices. The final command recreates the fitted quantity weights from the original 3,584 rows, checks their saved fingerprint, regenerates the candidate menus and compares every decision before scoring. Use the recorded CPU environment for exact numerical comparison.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/q66d/partition
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python -B "$t/partition_panel.py"
python -B "$t/partition_panel.py" --contributors
python -B "$t/ssm_partitions.py" verify "$d/manifest.json" "$d/lock.json"
python -B "$t/partition_replay.py" recount
python -B "$t/partition_replay.py" verify --base "$base" --weights "$weights"
```

The 51 queries, 518 additional keys and 78 additional feedback captions are paired JSON and little-endian float32 files of width 1,024. The reader reused exact caption keys from the earlier sealed cache. The input channel used Cloudflare BGE-M3 CLS. All 51 query packets reproduced their original bytes. Each selected position is the zero of its own ordered cosine differences. The 44 distinct selected captions gave 1,276 return slots. The [restored inputs](../../REPLAY-INPUTS.md) and this directory suffice for offline replay. Re-embedding the lists on a later model is a separate drift experiment.
