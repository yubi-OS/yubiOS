# RBF field study: the five-paper data flow on live embeddings

[OMN-268 · Offers, selections and delivery for Q17–19 and Q29–38](revisit/README.md)

[OMN-250 · Disjoint fit and returned facts](q66d/isolation/README.md) · [OMN-259 · Independent validation intake](q66d/intake/README.md)

[Recovery audit and failed trials](recovery-audit/README.md) · [Before Q47](recovery-audit/early/README.md) · [Additional coefficients](recovery-audit/weights/README.md) · [Receiver follow-up](recovery-audit/return/README.md)

**Q65e remains the default Small Semantic Model (SSM) reader.** [Q66d](q66d/README.md) compared two quantity corrections. Both returned 84 of 128 complete facts, up from 60. The stricter rule preserved all 60 previous successes. A separate [verb experiment](q66d/RESIDUAL.md) improved direct recovery from 95 to 112 of 224, but the receiver still returned 84. These development panels reuse familiar facts.

[Data flow](DATAFLOW.md) · [Mathematics](MATH.md) · [Equation PDF](SSM-Tectonic-recheck.pdf) · [77 studies](QUESTION-AUDIT.md) · [Test inventory](REVIEW-CHECKS.md) · [Q65e reproduction](q65e/README.md) · [Q66c source checks](q66c/trial/README.md#public-replay) · [Ordered cosine differences](q66c/trial/README.md#cosine-differences)

[Run the numerical replay](REPLAY-INPUTS.md) · [Q46 inputs and four required tests](survival/inputs/) · [OMN-250 held-out results](q66d/partition/README.md)

The [preservation check](q66d/partition/scores.json) recovered 30 of 32 supported facts. The inventory filter abstained on all 16 unsupported reports. Both remaining errors reversed the same pair. The source partitions are separate. The earlier models have [documented training overlap](q66d/partition/exposure.json).

Replay uses the local SSM code and saved inputs. No step calls an SOS API or requires an MCP connection. Fresh Cloudflare acquisition is separate. [Q66](q66/README.md) tests time and unfamiliar words. [Q66b](q66b/README.md) tests quantity binding. [Q66c](q66c/trial/README.md) changes candidates before selection. See [exposure checks](q66c/OVERLAP.md) before interpreting the results.

From the repository root run `python tools/rbf-field/replay_split.py` before following earlier installation or replay instructions. This restores [21 published archive parts](SPLIT-ASSETS.md) for Q65e and the [weight installer](weights/README.md). Use `--weights-only` if you need only the models. Run `python tools/rbf-field/replay_split.py --check` for a full offline integrity check.

[Semantic reconstruction revision](reconstruction/REPORT.md) covers the corrected graders, ordered training, Q39E comparison and evidence-only reader.

> **Restore replay assets first.** Run `python tools/rbf-field/replay_assets.py` from the repository root. The [pinned source archive](https://github.com/yubi-OS/yubiOS/archive/98f89db24033bd080a71f2363d91fb7e80ced871.tar.gz) holds the historical weights, vectors and compressed banks. Each restored file must match ASSETS.sha256. Historical file links and offline commands assume a hydrated checkout. Use `--only repair/vectors.f32` for the title bank, or `--pack /tmp/rbf-assets.tar.gz` then `--archive /tmp/rbf-assets.tar.gz` to transfer a verified copy. This migration reduces the current tree. Earlier commits remain intact.

## Earlier studies through Q44

[Integrated revision](integration/REPORT.md) · [Reproduction guide](../../../tools/rbf-field/INTEGRATION.md) · [Question audit](QUESTION-AUDIT.md)

| Study | Evidence | Replay |
|---|---|---|
| Q44 | [Preserve roles and family information through text](transport/REPORT.md) | [TRANSPORT.md](../../../tools/rbf-field/TRANSPORT.md) |
| Q43 | [Measure formation, growth and intervention effects](formation/REPORT.md) | [FORMATION.md](../../../tools/rbf-field/FORMATION.md) |
| Q42 | [Combine evidence and verify switches](corroboration/REPORT.md) | [CORROBORATE.md](../../../tools/rbf-field/CORROBORATE.md) |
| Q41 | [Separate identity, action and orientation](relations/REPORT.md) | [RELATIONS.md](../../../tools/rbf-field/RELATIONS.md) |
| Q40 | [Render verified clauses](grounded/REPORT.md) | [GROUNDED.md](../../../tools/rbf-field/GROUNDED.md) |
| Q39 | [Compare persistent and block decoders](conditioning/REPORT.md) | [CONDITION.md](../../../tools/rbf-field/CONDITION.md) |

At 705 checks per panel, [Q33](allocation/REPORT.md) scored 323/430 and 282/442. Its reverse 95% interval against Q29 greedy started at zero, missing the [requirement for a positive lower bound in both directions](allocation/PLAN.md).

[Q35](attainment/REPORT.md) compared its purchases with Q33’s. It scored 325/430 and 287/442. Its two comparisons, attainability and recognition, cleared their lower bounds only in reverse. The 348 attainable original cases count what a scorer could recover in hindsight. Q36 and Q36b held Q35’s purchases fixed. Q42 compared its own purchases with Q35’s.

[Q38](alphabet/REPORT.md) compares learned partitions and continuous ratings on Q37 purchases. [Replay](../../../tools/rbf-field/ALPHABET.md)

[Q37](quaternary/REPORT.md) tests Importance and Level on 243 updated O*NET profiles. [Source provenance](quaternary/SOURCES.md) · [Replay](../../../tools/rbf-field/FOUR.md)

[Q36b](reliability/REPORT.md) tests switch reliability. [Q36](memory/REPORT.md) retains earlier votes. [Q35](attainment/REPORT.md) forecasts attainable classes. [Q34](contrast/REPORT.md) compares three leading candidates.

[Q33](allocation/REPORT.md) directs purchases. [Q32](retention/REPORT.md) retains subsets. [Q31](switch/REPORT.md) tests switch trust. [Q30](fusion/REPORT.md) tests conditional fusion.

[Q29](adaptive/REPORT.md) compares stopping with adaptive questions. [Inspect every path](adaptive/review.html) · [Use the reader](../../../tools/rbf-field/ADAPTIVE.md)

[Q28](reachability/REPORT.md) measures the fewest answers needed to reach each class and tests which pairs to request. [Try the reader](../../../tools/rbf-field/REACHABILITY.md).

[Q27](transitions/REPORT.md) forecasts class transitions and tests which destinations are reachable. [Inspect a transition](../../../tools/rbf-field/TRANSITION.md).

[Q26](repair/REPORT.md) estimates repair and harm separately on an independent occupation taxonomy. [Review a batch](../../../tools/rbf-field/REPAIR.md) · [Mathematics](MATH.md)

[Q25](calibration/REPORT.md) measures the difference between predicted and realized recovery. [Review a batch or replay the calibration tests](../../../tools/rbf-field/CALIBRATION.md).

[Q24](recovery/REPORT.md) estimates the net value of an extra field. Compare [matched queues](recovery/results.json) or [replay individual requests](../../../tools/rbf-field/RECOVERY.md).

[Q22–23](expansion/REPORT.md) transfer the signed instrument to iD presets and reopen weakly supported decisions with two new fields. [Run the independent replay](../../../tools/rbf-field/EXPANSION.md).

[Q21](pole/REPORT.md) distinguishes coverage, lens direction and decision bounds. The signed completion rule saved 36.6% of directional checks at identical predictions. [Run the audit](../../../tools/rbf-field/POLE.md).

30 November 2026. [Plan](PLAN.md) · [Data flow through Q66d](DATAFLOW.md) · [RBF mathematics](RBF.md) · [Sources](SOURCES.md) · [Instrument](../../../tools/rbf-field/README.md)

[Q20](direction/REPORT.md) combines a signed Gibbs tangent with spectral contrasts to select four hidden-field checks. [Run the directional audit](../../../tools/rbf-field/DIRECTION.md).

[Q19](acquisition/REPORT.md) tests whether requesting more evidence fixes shared errors. [Run the two-round workflow](../../../tools/rbf-field/ACQUISITION.md).

[Q18](selection/REPORT.md) tests when switching helps and when to ask for evidence. [Inspect individual decisions](../../../tools/rbf-field/SELECTION.md).

**Start here for new data.** [Review a batch of descriptions or BGE-M3 vectors](../../../tools/rbf-field/ROUTING.md). [Q17](applied/REPORT.md) compares 254 field terms with a fresh 15-input test through both decoders. On the field terms, agreement retained 196 correct suggestions out of 238 (82.4%), compared with 210/254 (82.7%) for accepting every native answer.

The [final visual report (PDF)](final-report.pdf) and its [standalone HTML source](final-report.html) follow the five-paper experiment from the source embeddings through text generation and back to the sphere. The [signed reciprocal follow-up](reciprocal/signed/REPORT.md) extends the visual report with Q16. The [question audit](QUESTION-AUDIT.md) links the evidence for each answer. To rebuild the PDF with WeasyPrint 70, run `weasyprint --pdf-tags final-report.html final-report.pdf` in this directory.

Three banks were fetched and embedded live (the third twice: once for the hierarchy study, once for held-out placement) by Cloudflare Workers AI (`@cf/baai/bge-m3`, CLS pooling, 1024-D) and measured inside the Cloudflare API sandbox. Historical runs record function-only hashes, not full executable payload identities. The review validation reruns below record full analysis-payload digests. The original three live summaries did not store vectors. Q13 and Q17 include replay archives.

| Bank | Items | Labels | Embedded (UTC) | Report |
|---|---|---|---|---|
| Schema.org, PR #340 manifest | 96 (48 references) | 6 root families; primary-parent paths to depth 5 from the pinned 30.1 CSV | 16:32 | [live-schema-2026-11-30.json](live-schema-2026-11-30.json) |
| Onto-Explorer curated terms | 165 (85 references) | 12 vocabularies, class/property, 10 cross-vocabulary concept groups | 16:35 | [live-onto-explorer-2026-11-30.json](live-onto-explorer-2026-11-30.json) |
| Schema.org 30.1 type hierarchy | 658 (404 references) | primary-parent paths, depths 2–5; 242 definitions name an ancestor | 17:21 | [live-schema-hierarchy-2026-11-30.json](live-schema-hierarchy-2026-11-30.json) |
| Same bank, held-out placement ([protocol](PLACEMENT-PROTOCOL.md)) | 254 field items placed | as above | 17:44 | [live-schema-placement-2026-11-30.json](live-schema-placement-2026-11-30.json) |

## Findings

1. **The program already uses an RBF kernel.** Paper V's Gibbs weight $e^{-(1-q^\top r)/\tau}$ is the chordal Gaussian RBF at $\gamma=1/(2\tau)$ ($\gamma=10$ at $\tau=0.05$), and its class score is a kernel mean embedding. The cube's Hamming kernel is the same RBF on $\{0,1\}^d$, and its Walsh spectrum is that RBF's exact spectrum.
2. **The [heat comparison](RBF.md) is approximate.** The working $\kappa\approx0.47$ is outside the large-concentration regime. On $S^2$ the vMF eigenvalue ratios match $e^{-\ell(\ell+1)t}$ at $t=1/(2\kappa)$ to under 4% for $\kappa\ge8$ through degree 3.
3. **PR #340's gap is a first-moment test.** It equals twice the cosine statistic and splits exactly into a centroid term and a dispersion term (0.11729 = 0.22259 − 0.10530). The RBF readout tests excess within-family kernel similarity under label shuffling; it is not an omnibus distribution test. For root families the two agree ($z=12.1$ against $12.7$), because families differ in their means.
4. **The atomic delta transfers to an RBF without changing a single decision.** The kernel argmax equals the chordal argmin on 48/48 and 80/80 items, and the delta stays non-negative and additive. The distributional (MMD) delta does not compose: single-item sums overstate joint moves by 48–51%.
5. **The data recognize the ontology's hierarchy to depth 3.** On all 658 eligible Schema.org 30.1 types, every level resolves within its parent through depth 3 (depth 3 within depth 2: $z=15.1$–$16.6$, 507 pairs). Depth 4 does not (20 pairs). The data's own trees correlate with the ontology tree inside root families. The lensed RBF average-linkage tree does best ($r=0.248$), against $0.099$ for the deployed focal prefix tree, whose bit order follows variance rather than taxonomic depth. The lexical-control rerun evaluates the lensed, native, and prefix trees on the same filtered pair set; see the review validation report below.
6. **Held-out items can be placed under their true ancestors.** Under a protocol frozen before any computation, the native centroid places 81%, 73% and 88% of field items under the right child at levels 1–3, given the true parent (chance 17%, 4% and 16%). For the root family, nearest reference scored 216/254 native and 221/254 lensed, ahead of the native centroid at 205/254. With true depth supplied but no parent oracle, it gets 150 of 254 full ancestor paths right against 6.3 expected by chance under that same depth condition. Normalizing the cosine mean raises level 2 from 82 to 163 correct; the Paper V RBF scorer is a separate comparison. The rates hold on definitions that name no ancestor.
7. **The lens amplifies vocabulary register.** On Onto-Explorer, separation by vocabulary among concept members rose from $z=1.47$ to $3.89$ under the lens, while separation by concept group moved from $10.2$ to $11.5$.
8. **Projections lose fine scales first.** The PC1–2 plane keeps an alignment of 0.63 (Schema.org) and 0.53 (Onto-Explorer) with the ambient kernel at the median bandwidth, and 0.41 and 0.34 at ×16.
9. **No curve on the embedding hypersphere carries structure beyond PC1 here.** A kernel curve on $S^{1023}$ beats the PCA geodesic by at most 0.008 chord.
10. **Today's re-embedding matches PR #340's bank** to $1.8\times10^{-4}$ per coordinate probe and $3.9\times10^{-4}$ in adjacent-pair cosine.
11. **Packing cells separate hierarchy levels. The scaling test remains open.** A greedy packing ladder on the 658-type bank separates levels 1–3 (lensed z = 24.7, 22.4 and 16.8) ([`live-schema-packing-2026-11-30.json`](live-schema-packing-2026-11-30.json)). [Matching the centre counts](packing/RECHECK.md) shows no consistent nesting advantage for the lens. The fitted slopes include nearly saturated rungs and do not establish dimensions. The spectral-standard exponents on the lensed $k$-NN graph cannot pass the Einstein gate. The graph is compact (sampled diameter 5 for 404 references), $d_s\approx4.7$ is descriptive; no spectral family null was run, and the mass dimension has no scaling window ([`live-schema-graphdim-2026-11-30.json`](live-schema-graphdim-2026-11-30.json)). See DATAFLOW.md, questions 7 and 8.

These are measurements on two published vocabularies. Held-out placement shows recognition of unseen types within Schema.org; it does not establish transfer to another vocabulary or corpus. Every secondary readout without its own admission null is descriptive.

See [the graph scaling follow-up](GRAPH-SCALING.md) for the exploratory sparse-graph result and next-step gates.

## Review validation

[Live Cloudflare rerun receipts](review-validation-2026-11-30.json) record three fresh 658-type BGE-M3 acquisitions, the actual input digests and the matching SHA-256 of each locally emitted analysis payload. No embedding vectors were retained. These receipts supplement the historical reports rather than rewriting them.

- Lexical control: on the 416 retained definitions and 23,763 within-root pairs, the lensed tree reached $r=0.24805$ ($p=0.005$, the 199-permutation floor), native RBF reached 0.14363, and focal prefix reached 0.09131. This filters the scored pairs, not the original tree construction. It is a control for the detected ancestor-name strings, not all lexical overlap.
- Placement: the centroid again got 150/254 full paths under the known-depth endpoint. This does not measure inference of the stopping depth.
- Graph: the scaling gate stayed insufficient. Neither mass nor walk spread had a complete observed six-family statistic or a valid six-family draw (0/19 each), so neither has a p-value. Spectral *family separation* remains untested.
