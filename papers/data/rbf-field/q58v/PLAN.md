# Q58 validation · Does matching a report settle event identity?

Frozen baseline [6953219c](https://github.com/yubi-OS/yubiOS/tree/6953219c25bfa4a6fa72e08a7d64addcffd49e21). No changes to the deployed reader, generation, detector, thresholds, scoring rules or fitted weights. No training on validation data.

## Matched transfer panels

[Design](design.json) · [Fresh generator](../../../../tools/rbf-field/q58v_data.py) · [Larger bundles and concrete reference](WORLDS.md)

Generate 24 pools of 16 shuffled reports in each of two waves. Within a scenario one wave crosses voice and the other holds it fixed. Each pool has eight conditions from Q58. Balance clocks, reuse participants across different scopes and ask both directions of each claim. Exclude all matching unordered names, action, item and amount in the Q55–Q58 inventory before drawing. Block reuse between waves as well. Hold the vocabulary and grammar fixed to isolate compositional generalization. The seven non-copy conditions include true reciprocal transfers, denials and conflicts.

Collect full 1,024-dimensional Cloudflare BGE-M3 CLS vectors. Reuse the frozen Q58 note dictionary and Q58 reference and calibration rows for diagnostic probes only. Pass no scenario ID, target, source, question or rule to vector inference. Seal the generated lists, then re-embed, run frozen Q56 and Q57 with 0, 4 and 16 window requests, and seal the selections before scoring. Recheck Q56 selections after regenerating their lists. Keep transport checks separate.

## Endpoints

Compare with the two original 382/384 list scores and 191/192 relationship scores without tuning to either. Report by wave, including wrong deliveries, deferrals, recovered conflicts, false exclusions of possible claims (contradicted or inconsistent), and both directions right. Score the six feasible positive families separately from denial and conflict. For the proposed links, separate within-scenario true, false and unresolved joins from cross-scenario joins. Check whether full acquisition again merges the genuine reciprocal pair in the planned-only condition. Compare native partner retrieval conditional on a partner existing with the cost of linking other reports. No independence assumption for repeated reports. Resample whole pools within wave 10,000 times for paired changes between checked lists and trusted winners. These intervals describe the controlled design.

Keep source indexing fixed when comparing trusted winners, dropped mismatches, checked winners and verified lists. Require full citation replay on each checked-list delivery. For incomplete citations compare the same 4-request windows with packing whole buckets after indexing. Separately replace, quote or remove occurrence limits before indexing, preserving the reports and all vector inputs. On the same pair of positive copies compare a real limit (same) against an inert one (ambiguous). On genuine reciprocal pairs compare a plan (distinct) with an actual limit (inconsistent). Report both members right. Probe multi-mention dependencies by comparing full assignments against reconstructions from binary relations in a separate closed-slot test.

A single wrong delivery or false exclusion disqualifies a hard guarantee. A successful replication on these controlled panels does not imply unrestricted event resolution. Preserve negative results, partial coverage and baseline limitations.
