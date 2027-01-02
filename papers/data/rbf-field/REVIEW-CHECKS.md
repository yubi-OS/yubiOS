# PR 342 · Which SSM checks actually ran?

[Manual check](../../../.github/workflows/lean-check.yml) · [Manual real-data run](../../../.github/workflows/lean-run.yml) · [Inventory guard](../../../.github/lean/check_rbf_tests.py) · [Decision guard](../../../.github/lean/check_rbf_later.py) · [Public setup](SPLIT-ASSETS.md)

The [reviewed tree](https://github.com/yubi-OS/yubiOS/tree/df915135d879c30be1b2181e983e87941dd39edf/tools/rbf-field) had 232 top-level Python test files. The later runner selected 161. Seven scripts ran in the sibling research job, and the workflow called the index check directly. Another four ran at the [pinned historical revision](../../../.github/lean/rbf-field.sh), including the loop over `test-corroborate`. That leaves **59 absent** at any revision and **63 without a current-revision check**. The review's estimate of 57 missed files understates both gaps.

## OMN-269 through OMN-275

The [two](https://github.com/yubi-OS/yubiOS/actions/runs/53264125331/job/164949592119) [hosted jobs](https://github.com/yubi-OS/yubiOS/actions/runs/53264095127/job/164949502993) at [ff824f42](https://github.com/yubi-OS/yubiOS/commit/ff824f422e6223816721810a93fda583c8d4f64b) each passed 2,235 pytest cases with no skips. Both workflows passed 27/27 jobs. Both used the AVX-512 refit profile. Those runs executed the 74 nested tests then present but predate enforcement of the nested inventory.

The revised local suite passed **2,282 tests with zero skips**. The inventory covers 268 paths, with 2,094 main tests, 67 legacy tests, 121 nested tests and ten separately owned scripts. The [parent runner](../../../.github/lean/rbf-later.sh) requires three JUnit files in a new temporary directory. The guard matches each file to a module with a passing case, distinguishes equal basenames in different directories and rejects skipped cases. [Negative controls](../../../tools/rbf-field/tests/test_replay_inventory.py) exercise an absent child report, omissions, duplicate cases, multiple owners, empty output, a skip and missing mandatory Q46 evidence. The [follow-up runner](../../../.github/lean/rbf-followup.sh) checks all four manifests and rebuilds both expansion trials.

A clean Git export of the [offline inputs](SPLIT-ASSETS.md) reproduced all 145 files and four concatenated hashes with socket access disabled. Missing and damaged copies failed verification. All 12 formerly unresolved document links in nine guides now have tracked targets. Both architecture anchors resolve. The [optional parser](q66d/SPAN.md) reproduced all four panels of stored arcs. Hosted status for this revision must be checked separately.

The [155-page equation catalogue](SSM-Tectonic-recheck.pdf) and [build receipt](q66d/equations.json) cover [the source revision](https://github.com/yubi-OS/yubiOS/commit/14d0bc742c94a999ac26ce459fb97eb68b5afed7). All 3,210 expressions passed Markdown, MathJax and Tectonic checks, including 2,991 in MATH.md and 219 in DATAFLOW.md. All 3,210 equation links were checked. Tectonic reported zero warnings. All five diagrams rendered locally. These checks cover typesetting only.

## Local verification of OMN-268

[Reproduce the comparison](revisit/README.md) · [All 32 digests](revisit/SHA256SUMS) · [Shared runner](../../../.github/lean/rbf-replay-late.sh)

Local pytest passed **2,235 tests with zero skips**. The 2,094 main, 67 legacy and 74 nested tests include the 21 new cases exactly once. The inventory and public decision guards, offline review tests and shared late replay passed. Both Lean workflows invoke that runner. Hosted results remain specific to their recorded revisions.

The new checks rerun both five-fold selector fits, verify the generated Q17 returns, compare the two Q19 queues with eight permutations on the combined queue and recount the Q29–38 histories. A separate implementation checked the disjoint occupation fit, both receiver maps, all 1,458 paid schedules and 23,328 subset votes. The 56 additional message vectors and their readouts replay offline.

The [153-page equation PDF](https://github.com/yubi-OS/yubiOS/blob/ff824f422e6223816721810a93fda583c8d4f64b/papers/data/rbf-field/SSM-Tectonic-recheck.pdf) and [receipt](https://github.com/yubi-OS/yubiOS/blob/ff824f422e6223816721810a93fda583c8d4f64b/papers/data/rbf-field/q66d/equations.json) match [the document revision](https://github.com/yubi-OS/yubiOS/commit/7bbfd1b43318584bf1ec4a4db4a6a5dabcf9b0ba). All 3,168 expressions passed local GitHub-flavored Markdown, MathJax and Tectonic checks, including 2,949 in MATH.md and 219 in DATAFLOW.md. All expression links were verified. Tectonic reported zero warnings. All five diagrams rendered locally. These are typesetting and replay checks only.

## Local verification of the isolated fit and human review intake

The [isolated fit](q66d/isolation/README.md) and [human review intake](q66d/intake/README.md) bring the local total to **2,214 passed, zero skipped**. This counts 2,094 main tests, 67 legacy tests and [53 additional tests](https://github.com/yubi-OS/yubiOS/tree/c84a69ded114fea39abfe63175ee2e761249f240/tools/rbf-field/tests/) once each. The shared late runner reproduced the isolated fit, the Q65e comparison and the published choices. The decision guard preserved the earlier results. The intake checks exercise the protocol only. No human validation results are available.

The [151-page equation catalogue](https://github.com/yubi-OS/yubiOS/blob/c84a69ded114fea39abfe63175ee2e761249f240/papers/data/rbf-field/SSM-Tectonic-recheck.pdf) and [receipt](https://github.com/yubi-OS/yubiOS/blob/c84a69ded114fea39abfe63175ee2e761249f240/papers/data/rbf-field/q66d/equations.json) cover [the source revision](https://github.com/yubi-OS/yubiOS/commit/d135672aed54147b604752a58eac51e143df9a05). MathJax and Tectonic checked all 3,116 expressions, including 2,897 in MATH.md and 219 in DATAFLOW.md. All 3,116 source links were verified. Tectonic reported zero warnings. All five diagrams rendered locally. Hosted checks below apply only to their listed revisions.

## Local recovery audit

[Study and replay guide](recovery-audit/README.md) · [Inventory](recovery-audit/SHA256SUMS) · [Recovery runner](../../../.github/lean/rbf-recovery.sh)

The existing suites passed 2,094 main and 67 legacy tests. The [27 new tests](https://github.com/yubi-OS/yubiOS/tree/ef9288edef64385fa1d05dfe2287e2f249cbbf71/tools/rbf-field/tests/) are a separate suite. The combined local count is **2,188 passed, zero skipped**. The decision guard preserved the original outcomes. The late replay now calls the recovery runner, which verifies 139 files, checks the recovered coefficients and score arrays, refits the Q18 comparison and recounts the expanded receiver. It passed with the default numerical configuration and with the Haswell OpenBLAS setting. The separate early restoration matched 103 original exports. These are local results. Hosted runs below remain tied to their own revisions.

The [150-page equation PDF](https://github.com/yubi-OS/yubiOS/blob/ef9288edef64385fa1d05dfe2287e2f249cbbf71/papers/data/rbf-field/SSM-Tectonic-recheck.pdf) and [receipt](https://github.com/yubi-OS/yubiOS/blob/ef9288edef64385fa1d05dfe2287e2f249cbbf71/papers/data/rbf-field/q66d/equations.json) cover [the recovery revision](https://github.com/yubi-OS/yubiOS/commit/227a95e042630b77103b67fd8a9943767f140657). MathJax and Tectonic checked all 3,087 expressions, including 2,868 in MATH.md and 219 in DATAFLOW.md. Tectonic reported zero warnings. All expression links were verified. All five data flow diagrams rendered locally.

## Hosted verification at 2d7e3ce8

The [lean-check run](https://github.com/yubi-OS/yubiOS/actions/runs/53240195232) and [lean-run workflow](https://github.com/yubi-OS/yubiOS/actions/runs/53240147326) each passed 27 of 27 jobs on [the reviewed checkpoint](https://github.com/yubi-OS/yubiOS/commit/2d7e3ce8a7133bb0027195eaa4ae7296c3bdf499). The 232 per-file pytest pass counts matched the local inventory below in both SSM jobs. Each reported the same four optional skips. Each completed the two script checks, reproduced the published decisions including failed replications and ran through the Q66c source trial. Both sibling jobs checked 76 indexed studies and 237 evidence links. Each row represents the same suite on a different runner. These results cover the pinned revision only.

| Workflow | Main + legacy pytest | SSM job | Sibling job |
| --- | --- | --- | --- |
| lean-check | 1,912 + 63 passed | [SSM and replay](https://github.com/yubi-OS/yubiOS/actions/runs/53240195232/job/164873436577) | [Research](https://github.com/yubi-OS/yubiOS/actions/runs/53240195232/job/164873436587) |
| lean-run | 1,912 + 63 passed | [SSM and replay](https://github.com/yubi-OS/yubiOS/actions/runs/53240147326/job/164873289049) | [Research](https://github.com/yubi-OS/yubiOS/actions/runs/53240147326/job/164873289157) |

## Local OMN-250 verification

That 253-file inventory included 234 main pytest modules, nine legacy pytest modules and ten scripts. Local pytest passed **2,094 main and 67 legacy tests with zero skips**. All eight omission and skip mutations of the four previously optional tests failed the guard. The [Q46 replay](../../../tools/rbf-field/Q46.md) uses four published archive parts. Both workflows call the shared runner, which verifies the parts and assembled digest before extraction, requires all four test IDs and rejects every skip.

The [input guide](REPLAY-INPUTS.md) covers the seven Q65e–Q66c kits. The [Q66d extension](q66d/REPLAY.md) reproduces the individual choices and receiver traces. [OMN-250](q66d/partition/README.md) adds the complete partition, input, cosine and readback comparison. The hosted job links above refer to the older reviewed revision only.

The shared SSM runner and the sibling research checks passed locally. The full [Q46 numerical replay](../../../tools/rbf-field/Q46.md#full-input-replay) also matched all eight reference files byte for byte, from the frozen lock through the independent checks. The shared late runner checks [56 output digests](REPLAY-OUTPUTS.sha256) and [14 partition digests](q66d/partition/SHA256SUMS) before the respective recounts. Removing the last entry from either manifest failed verification.

The [149-page equation PDF](https://github.com/yubi-OS/yubiOS/blob/12e4f2a76597a3eb30b435912c49fdada63f338f/papers/data/rbf-field/SSM-Tectonic-recheck.pdf) and [build receipt](https://github.com/yubi-OS/yubiOS/blob/12e4f2a76597a3eb30b435912c49fdada63f338f/papers/data/rbf-field/q66d/equations.json) cover 2,854 expressions in MATH.md and 219 in DATAFLOW.md at [c6c9e165](https://github.com/yubi-OS/yubiOS/commit/c6c9e1657ed6161984b3333f60a44cc70a77df49). MathJax and Tectonic processed all 3,073. Each expression links to its Markdown source. This verifies typesetting only.

## Q66d local replay at 62a2d24c

The [Q66d tree](https://github.com/yubi-OS/yubiOS/commit/62a2d24ccd49ae5d5d9ef9e11c426cc3b9d9b43a) added eight files with 132 passing tests. The local replay covered **250 files**. Across 231 main and nine legacy pytest files, 2,044 main and 63 legacy tests passed. The same four optional Q46 tests skipped. Two standalone scripts, seven sibling scripts and the direct question index check passed. The inventory and decision guards passed, including checks for failed replications. The full index resolved 77 entries and 241 evidence links.

The hosted results above apply to the earlier revision. The [Q66d equation receipt](https://github.com/yubi-OS/yubiOS/blob/ad7e4ff6932e7c19764ec4abeb319655331efdcc/papers/data/rbf-field/q66d/equations.json) pins both Markdown documents and the 148-page fallback PDF. All 3,050 expressions have source links.

## Local verification through Q66c

A clean export of the [first CI repair](https://github.com/yubi-OS/yubiOS/commit/62caece2c83a01e0c8250557c6c39dab3cdeb71f) completed the shared later runner through the Q66c source trial with restored public assets. It passed 1,850 main and 63 legacy pytest cases, the standalone profile and the browser review at 375 and 1,250 pixels. The sibling scripts and seven index assertions also passed locally. The full paths below reflect the [expanded suite](https://github.com/yubi-OS/yubiOS/commit/222699bda8f50884b33202d7ab758b2527bab419) with nine additional review test files plus additions to G4.

| Owner through Q66c | Files | Result |
| --- | ---: | --- |
| Main pytest | 223 | 1,912 passed |
| Legacy pytest | 9 | 63 passed, 4 optional skips |
| Standalone scripts | 2 | Profile and browser checks passed |
| Sibling including direct index call | 8 | All eight passed |
| Total | 242 | 1,975 pytest passes, four optional skips and ten script runs |

These are local runs of the workflows' SSM components. The inventory guard checks both manual job definitions. The original historical matrix still uses its own pinned tree.

At that revision only `test-q46.Vector` methods `test_boundary`, `test_permutation`, `test_single_message` and `test-passive.TestOldInputs.test_frozen_reader` could skip without `Q46_INPUTS`. The current jobs require all four. Local negative controls rejected a missing file, duplicate test, failed test and unrecognized skip. The [late replay](../../../.github/lean/rbf-replay-late.sh) checked 2 + 82 + 39 + 61 manifest entries for Q65e, Q66b, Q66c pilot and trial. Missing or altered fixtures and deliberately flipped decisions failed checks. Public checks reproduce recorded outcomes, including failed research gates. They cannot reconstruct withheld observations. The index also resolved all 76 study entries and 237 evidence links.

## Repeat

Use a fresh checkout, Python 3.12, the [pinned CPU environment](../../../.github/lean/requirements-research.txt), Node, a Chromium installation and a complete copy of the checked-in inputs. Set `CHROMIUM` if the browser is outside the normal search path. The jobs publish per-path counts in their console logs. Script assertions are not included in the pytest total.

```bash
set -euo pipefail
export PYTHON="$(command -v python3)" RUNNER_TEMP="$(mktemp -d)"
python3 tools/rbf-field/replay_assets.py --check
python3 tools/rbf-field/test-question-index.py
python3 tools/rbf-field/check-reciprocal.py --index-only
bash .github/lean/rbf-research.sh
bash .github/lean/rbf-later.sh
```

## Path inventory

Each file has one current owner. “Frozen only” refers to the original Q39–Q42 checks. Existing Node checks, research replay commands and other proof jobs are outside this Python inventory.

| Test file under `tools/rbf-field` | At review | Current owner | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| `test-condition.py` | frozen only | script | script OK | 0 |
| `test-corroborate.py` | frozen only | legacy | 3 | 0 |
| `test-decoder-profile.py` | sibling | sibling | script OK | 0 |
| `test-entropy-flow.py` | missing | legacy | 5 | 0 |
| `test-entropy.py` | missing | legacy | 8 | 0 |
| `test-formation.py` | sibling | sibling | script OK | 0 |
| `test-grounded.py` | frozen only | legacy | 10 | 0 |
| `test-group.py` | sibling | sibling | script OK | 0 |
| `test-integration.py` | sibling | sibling | script OK | 0 |
| `test-passive.py` | missing | legacy | 8 | 0 |
| `test-phase.py` | missing | legacy | 9 | 0 |
| `test-q45.py` | missing | legacy | 5 | 0 |
| `test-q46.py` | missing | legacy | 8 | 0 |
| `test-question-index.py` | sibling | sibling | script OK | 0 |
| `test-reconstruction.py` | sibling | sibling | script OK | 0 |
| `test-relations.py` | frozen only | legacy | 11 | 0 |
| `test-transport-review.py` | missing | script | script OK | 0 |
| `test-transport.py` | sibling | sibling | script OK | 0 |
| `test-width-receipt.py` | sibling | sibling | script OK | 0 |
| `test_axis.py` | missing | main | 6 | 0 |
| `test_coverage.py` | missing | main | 8 | 0 |
| `test_nearest.py` | missing | main | 5 | 0 |
| `test_nexus_agreement.py` | missing | main | 5 | 0 |
| `test_nexus_field.py` | missing | main | 7 | 0 |
| `test_nexus_logic.py` | missing | main | 5 | 0 |
| `test_order.py` | missing | main | 6 | 0 |
| `test_partition_replay.py` | new | main | 10 | 0 |
| `test_powers.py` | missing | main | 8 | 0 |
| `test_powers_chart.py` | missing | main | 5 | 0 |
| `test_powers_logic.py` | missing | main | 3 | 0 |
| `test_powers_phase.py` | missing | main | 6 | 0 |
| `test_powers_schedule.py` | missing | main | 4 | 0 |
| `test_powers_workbook.py` | missing | main | 5 | 0 |
| `test_q47.py` | main | main | 4 | 0 |
| `test_q48.py` | main | main | 10 | 0 |
| `test_q49.py` | main | main | 8 | 0 |
| `test_q50.py` | main | main | 9 | 0 |
| `test_q51.py` | main | main | 10 | 0 |
| `test_q51b.py` | main | main | 7 | 0 |
| `test_q52.py` | main | main | 5 | 0 |
| `test_q53.py` | main | main | 8 | 0 |
| `test_q54.py` | main | main | 14 | 0 |
| `test_q54_decoder.py` | main | main | 5 | 0 |
| `test_q54_feedback.py` | main | main | 7 | 0 |
| `test_q54_judgments.py` | main | main | 4 | 0 |
| `test_q55.py` | main | main | 5 | 0 |
| `test_q55_contrasts.py` | main | main | 7 | 0 |
| `test_q55_logic.py` | main | main | 5 | 0 |
| `test_q55b.py` | main | main | 3 | 0 |
| `test_q56.py` | main | main | 6 | 0 |
| `test_q56_blind.py` | main | main | 4 | 0 |
| `test_q56v_blind.py` | main | main | 4 | 0 |
| `test_q56v_factor.py` | main | main | 4 | 0 |
| `test_q56v_ledger.py` | main | main | 3 | 0 |
| `test_q56v_mutex.py` | main | main | 6 | 0 |
| `test_q57_bridge.py` | main | main | 3 | 0 |
| `test_q57_clock.py` | main | main | 2 | 0 |
| `test_q57_compare.py` | main | main | 4 | 0 |
| `test_q57_gain.py` | main | main | 10 | 0 |
| `test_q57_ledger.py` | main | main | 7 | 0 |
| `test_q57_links.py` | main | main | 5 | 0 |
| `test_q57_partition.py` | main | main | 5 | 0 |
| `test_q57_probes.py` | main | main | 6 | 0 |
| `test_q57_replica.py` | main | main | 4 | 0 |
| `test_q57_return.py` | main | main | 4 | 0 |
| `test_q57_review.py` | main | main | 2 | 0 |
| `test_q58_challenge.py` | main | main | 5 | 0 |
| `test_q58_ledger.py` | main | main | 10 | 0 |
| `test_q58_runtime.py` | main | main | 6 | 0 |
| `test_q58v_followup.py` | main | main | 3 | 0 |
| `test_q58v_partitions.py` | main | main | 2 | 0 |
| `test_q58v_vector.py` | main | main | 3 | 0 |
| `test_q58v_worlds.py` | main | main | 7 | 0 |
| `test_q59_direct.py` | main | main | 4 | 0 |
| `test_q59_fusion.py` | main | main | 7 | 0 |
| `test_q59_joint.py` | main | main | 9 | 0 |
| `test_q59_panel.py` | main | main | 4 | 0 |
| `test_q59d_reader.py` | main | main | 9 | 0 |
| `test_q59m_geometry.py` | main | main | 4 | 0 |
| `test_q59m_panel.py` | main | main | 6 | 0 |
| `test_q59m_verify.py` | main | main | 5 | 0 |
| `test_q59m_workflow.py` | main | main | 7 | 0 |
| `test_q59p_source.py` | main | main | 5 | 0 |
| `test_q59p_transport.py` | main | main | 2 | 0 |
| `test_q60_ablate.py` | main | main | 4 | 0 |
| `test_q60_context.py` | main | main | 4 | 0 |
| `test_q60_crop.py` | main | main | 6 | 0 |
| `test_q60_dual.py` | main | main | 3 | 0 |
| `test_q60_geometry.py` | main | main | 5 | 0 |
| `test_q60_head.py` | main | main | 4 | 0 |
| `test_q60_matched.py` | main | main | 4 | 0 |
| `test_q60_mix.py` | main | main | 3 | 0 |
| `test_q60_panel.py` | main | main | 4 | 0 |
| `test_q60_replica.py` | main | main | 2 | 0 |
| `test_q60_verify.py` | main | main | 6 | 0 |
| `test_q60d_reader.py` | main | main | 9 | 0 |
| `test_q60v_audit.py` | main | main | 4 | 0 |
| `test_q60v_fit.py` | main | main | 3 | 0 |
| `test_q60v_score.py` | main | main | 5 | 0 |
| `test_q60v_source.py` | main | main | 5 | 0 |
| `test_q60v_split.py` | main | main | 4 | 0 |
| `test_q61_boundary.py` | main | main | 6 | 0 |
| `test_q61_challenge.py` | main | main | 3 | 0 |
| `test_q61_diagnostics.py` | main | main | 7 | 0 |
| `test_q61_events.py` | main | main | 6 | 0 |
| `test_q61_refit_profiles.py` | main | main | 4 | 0 |
| `test_q61_score.py` | main | main | 5 | 0 |
| `test_q61_slots.py` | main | main | 4 | 0 |
| `test_q62_context.py` | main | main | 17 | 0 |
| `test_q62_recount.py` | main | main | 4 | 0 |
| `test_q62_workflow.py` | main | main | 6 | 0 |
| `test_q62b_recount.py` | main | main | 3 | 0 |
| `test_q62b_workflow.py` | main | main | 8 | 0 |
| `test_q63_identity.py` | main | main | 21 | 0 |
| `test_q63_predicate.py` | main | main | 13 | 0 |
| `test_q63_recount.py` | main | main | 8 | 0 |
| `test_q63_workflow.py` | main | main | 4 | 0 |
| `test_q64_ledger.py` | main | main | 13 | 0 |
| `test_q64_replay.py` | main | main | 9 | 0 |
| `test_q64_workflow.py` | main | main | 12 | 0 |
| `test_q64b_ablate.py` | main | main | 3 | 0 |
| `test_q64b_bind.py` | main | main | 47 | 0 |
| `test_q64b_recount.py` | main | main | 4 | 0 |
| `test_q64b_sign.py` | main | main | 9 | 0 |
| `test_q64b_workflow.py` | main | main | 9 | 0 |
| `test_q65_caution.py` | main | main | 42 | 0 |
| `test_q65_guarded.py` | main | main | 5 | 0 |
| `test_q65_qualify.py` | main | main | 7 | 0 |
| `test_q65_reader.py` | main | main | 9 | 0 |
| `test_q65_recount.py` | main | main | 4 | 0 |
| `test_q65_source.py` | main | main | 60 | 0 |
| `test_q65_workflow.py` | main | main | 6 | 0 |
| `test_q65b_cli.py` | main | main | 5 | 0 |
| `test_q65b_evidence.py` | main | main | 4 | 0 |
| `test_q65b_feedback.py` | main | main | 3 | 0 |
| `test_q65b_reader.py` | main | main | 13 | 0 |
| `test_q65b_source.py` | main | main | 15 | 0 |
| `test_q65b_workflow.py` | main | main | 4 | 0 |
| `test_q65c_ablation.py` | main | main | 5 | 0 |
| `test_q65c_calibrate.py` | main | main | 4 | 0 |
| `test_q65c_confirmation.py` | main | main | 4 | 0 |
| `test_q65c_constraints.py` | main | main | 2 | 0 |
| `test_q65c_evidence.py` | main | main | 23 | 0 |
| `test_q65c_final_reader.py` | main | main | 4 | 0 |
| `test_q65c_mechanism.py` | main | main | 2 | 0 |
| `test_q65c_reader.py` | main | main | 13 | 0 |
| `test_q65c_replay.py` | main | main | 4 | 0 |
| `test_q65c_source.py` | main | main | 46 | 0 |
| `test_q65d_complement.py` | main | main | 57 | 0 |
| `test_q65d_confirm_reader.py` | main | main | 4 | 0 |
| `test_q65d_dual_reader.py` | main | main | 5 | 0 |
| `test_q65d_evidence_test.py` | main | main | 11 | 0 |
| `test_q65d_guard_audit.py` | main | main | 7 | 0 |
| `test_q65d_metrics.py` | main | main | 4 | 0 |
| `test_q65d_precision.py` | main | main | 5 | 0 |
| `test_q65d_reader.py` | main | main | 8 | 0 |
| `test_q65d_recovery.py` | main | main | 31 | 0 |
| `test_q65d_replay.py` | main | main | 13 | 0 |
| `test_q65d_role_probe.py` | main | main | 3 | 0 |
| `test_q65d_source.py` | main | main | 35 | 0 |
| `test_q65d_warrant_probe.py` | main | main | 22 | 0 |
| `test_q65e_check.py` | main | main | 17 | 0 |
| `test_q65e_default.py` | main | main | 6 | 0 |
| `test_q65e_reader.py` | main | main | 11 | 0 |
| `test_q65e_reproduction.py` | main | main | 5 | 0 |
| `test_q65e_source.py` | main | main | 54 | 0 |
| `test_q66_expand.py` | main | main | 5 | 0 |
| `test_q66_grading_audit.py` | new | main | 13 | 0 |
| `test_q66_holdout.py` | new | main | 16 | 0 |
| `test_q66_revision.py` | main | main | 11 | 0 |
| `test_q66_source.py` | main | main | 10 | 0 |
| `test_q66_switch.py` | main | main | 9 | 0 |
| `test_q66_switch_audit.py` | main | main | 4 | 0 |
| `test_q66_transport.py` | main | main | 9 | 0 |
| `test_q66_width_audit.py` | new | main | 7 | 0 |
| `test_q66b_cli.py` | main | main | 9 | 0 |
| `test_q66b_clock_fix.py` | main | main | 15 | 0 |
| `test_q66b_clock_holdout.py` | main | main | 2 | 0 |
| `test_q66b_evaluate.py` | main | main | 9 | 0 |
| `test_q66b_metrics.py` | main | main | 13 | 0 |
| `test_q66b_panel.py` | main | main | 6 | 0 |
| `test_q66b_preserve.py` | main | main | 3 | 0 |
| `test_q66b_probe.py` | main | main | 6 | 0 |
| `test_q66b_prose.py` | main | main | 4 | 0 |
| `test_q66b_reader.py` | main | main | 69 | 0 |
| `test_q66b_scope.py` | main | main | 29 | 0 |
| `test_q66b_transport.py` | main | main | 8 | 0 |
| `test_q66b_vectors.py` | main | main | 9 | 0 |
| `test_q66c_bind.py` | main | main | 30 | 0 |
| `test_q66c_calibration.py` | new | main | 4 | 0 |
| `test_q66c_challenge.py` | main | main | 4 | 0 |
| `test_q66c_defer.py` | new | main | 4 | 0 |
| `test_q66c_event.py` | main | main | 8 | 0 |
| `test_q66c_inventory.py` | main | main | 4 | 0 |
| `test_q66c_overlap.py` | new | main | 3 | 0 |
| `test_q66c_predicate.py` | new | main | 3 | 0 |
| `test_q66c_preserve.py` | main | main | 7 | 0 |
| `test_q66c_rank.py` | new | main | 6 | 0 |
| `test_q66c_scope.py` | main | main | 23 | 0 |
| `test_q66c_source_trial.py` | main | main | 5 | 0 |
| `test_q66c_switch_audit.py` | new | main | 4 | 0 |
| `test_q66c_unknown.py` | main | main | 8 | 0 |
| `test_q66c_vector.py` | main | main | 7 | 0 |
| `test_q66d_annotations.py` | new | main | 3 | 0 |
| `test_q66d_evidence.py` | new | main | 13 | 0 |
| `test_q66d_inventory.py` | new | main | 13 | 0 |
| `test_q66d_lexical.py` | new | main | 26 | 0 |
| `test_q66d_power.py` | new | main | 5 | 0 |
| `test_q66d_residual.py` | new | main | 10 | 0 |
| `test_q66d_routing.py` | new | main | 8 | 0 |
| `test_q66d_span.py` | new | main | 57 | 0 |
| `test_readback.py` | missing | main | 7 | 0 |
| `test_restore_inputs.py` | new | main | 10 | 0 |
| `test_ssm.py` | missing | main | 9 | 0 |
| `test_ssm_arch_crossed.py` | missing | main | 3 | 0 |
| `test_ssm_arch_displacement.py` | missing | main | 11 | 0 |
| `test_ssm_arch_geometry.py` | missing | main | 10 | 0 |
| `test_ssm_arch_q56.py` | missing | main | 4 | 0 |
| `test_ssm_arch_replica.py` | missing | main | 5 | 0 |
| `test_ssm_archimedes.py` | missing | main | 8 | 0 |
| `test_ssm_catalogue.py` | missing | main | 9 | 0 |
| `test_ssm_cli.py` | missing | main | 10 | 0 |
| `test_ssm_codec.py` | missing | main | 11 | 0 |
| `test_ssm_constants.py` | missing | main | 11 | 0 |
| `test_ssm_cross_challenge.py` | missing | main | 4 | 0 |
| `test_ssm_cross_language.py` | missing | main | 6 | 0 |
| `test_ssm_cross_route.py` | missing | main | 3 | 0 |
| `test_ssm_cross_study.py` | missing | main | 10 | 0 |
| `test_ssm_cross_vectors.py` | missing | main | 5 | 0 |
| `test_ssm_graph_recurrence.py` | missing | main | 16 | 0 |
| `test_ssm_incidence.py` | missing | main | 12 | 0 |
| `test_ssm_infer.py` | missing | main | 7 | 0 |
| `test_ssm_information.py` | missing | main | 10 | 0 |
| `test_ssm_partitions.py` | new | main | 27 | 0 |
| `test_ssm_phase_geometry.py` | missing | main | 11 | 0 |
| `test_ssm_phase_identities.py` | missing | main | 5 | 0 |
| `test_ssm_phase_q50.py` | missing | main | 2 | 0 |
| `test_ssm_phase_reader.py` | missing | main | 2 | 0 |
| `test_ssm_pi_corpus.py` | missing | main | 5 | 0 |
| `test_ssm_pi_geometry.py` | missing | main | 6 | 0 |
| `test_ssm_pi_phi.py` | missing | main | 8 | 0 |
| `test_ssm_pi_support.py` | missing | main | 6 | 0 |
| `test_ssm_q56.py` | missing | main | 6 | 0 |
| `test_ssm_recurrence.py` | missing | main | 19 | 0 |
| `test_ssm_source_weights.py` | missing | main | 1 | 0 |
| `test_ssm_split.py` | new | main | 7 | 0 |
| `test_ssm_weights.py` | missing | main | 5 | 0 |
| `test_turn_field.py` | missing | main | 4 | 0 |
| `test_turn_panel.py` | missing | main | 4 | 0 |
| `test_turn_relative.py` | missing | main | 5 | 0 |
| `test_turn_relative_panel.py` | missing | main | 4 | 0 |
| `test_turn_replay.py` | missing | main | 5 | 0 |
| `test_turn_select.py` | missing | main | 7 | 0 |
| `tests/test_family_revisit.py` | added | recovery | 9 | 0 |
| `tests/test_followup_calibration.py` | added | recovery | 10 | 0 |
| `tests/test_followup_expansion.py` | added | recovery | 10 | 0 |
| `tests/test_followup_lexical.py` | added | recovery | 8 | 0 |
| `tests/test_followup_vector.py` | added | recovery | 11 | 0 |
| `tests/test_isolation.py` | added | recovery | 14 | 0 |
| `tests/test_occupation_revisit.py` | added | recovery | 7 | 0 |
| `tests/test_paid_revisit.py` | added | recovery | 3 | 0 |
| `tests/test_prose_intake.py` | added | recovery | 12 | 0 |
| `tests/test_recover_feedback.py` | added | recovery | 4 | 0 |
| `tests/test_recover_offers.py` | added | recovery | 3 | 0 |
| `tests/test_recovered_weights.py` | added | recovery | 9 | 0 |
| `tests/test_replay_inventory.py` | added | recovery | 8 | 0 |
| `tests/test_return_recheck.py` | added | recovery | 11 | 0 |
| `tests/test_revisit_messages.py` | added | recovery | 2 | 0 |
