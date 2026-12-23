# The five-paper data flow, and where an RBF kernel belongs

> **Restore replay assets first.** Run `python tools/rbf-field/replay_assets.py` from the repository root. The [pinned source archive](https://github.com/yubi-OS/yubiOS/archive/98f89db24033bd080a71f2363d91fb7e80ced871.tar.gz) holds the historical weights, vectors and compressed banks. Each restored file must match ASSETS.sha256. Historical file links and offline commands assume a hydrated checkout. Use `--only repair/vectors.f32` for the title bank, or `--pack /tmp/rbf-assets.tar.gz` then `--archive /tmp/rbf-assets.tar.gz` to transfer a verified copy. This migration reduces the current tree. Earlier commits remain intact.

Plan committed before any measurement (2026-11-30). Supersedes the closed PR #341, which committed a stored vector bank and used the out-of-date 2286 × 9 master matrix. Neither is used here.

## Original live-run protocol (Q1–Q8)

The rules below describe the initial acquisition. Q13 added a licensed vector archive for replay; Q14–Q15 use the workbook as a known-answer control. Their evidence and scope are recorded alongside the later questions.

1. **No stored replays.** No vector bank, Gram matrix, coordinate table or response cache is written to the repository. The instrument fetches its inputs and embeds them on every run. Results files hold measured statistics, input hashes and provenance only.
2. **No synthetic data and no mock tests.** Every number comes from real text embedded by Cloudflare Workers AI (`@cf/baai/bge-m3`). Identities are checked on those real vectors, not on planted fixtures.
3. **The 2286 × 9 matrix from the is-this-x bundle is out of date** and is not used.
4. Disciplines carried over from Papers II–V: every statistic has a matched null, frames and bandwidths are fitted on references only and then frozen, verdicts are exclusion-only, and multiplicity is adjusted with a max-statistic permutation.

## Inputs read

- Papers I–V in `papers/`, `papers/README.md`, every directory in `tools/`.
- The external-source bundle `yubiOS_papers_I-V_sources_2026-11-29.zip` (v5), including its new `references-papers-I-V-2026-11-29.tex`. The bundle stays out of the repository, as its README requires. [SOURCES.md](SOURCES.md) indexes each work by stage.
- PR #340 (ontology field atlas): its Schema.org definitions and its committed BGE-M3 bank, which the request names as allowed sample data.
- [NVIDIA/auto-ontology](https://github.com/NVIDIA/auto-ontology) at `db106c3b`.
- [drC's Onto-Explorer](https://onto-explorer.codesupreme.ai/): 12 vocabularies, 165 curated terms and 10 cross-vocabulary concept groups.

## Deliverables

1. `DATAFLOW.md`: every stage from source text to verdict as a typed map, with its paper, tool and production route, and an answer to each of the six questions.
2. `RBF.md`: the mathematics of an RBF kernel on the ambient sphere, the lensed sphere, PCA planes and spheres and the binary cube; the atomic delta as a kernel measure; class and hierarchy resolution.
3. `tools/rbf-field/`: one dependency-free JavaScript core that runs unchanged in Node and inside the Cloudflare API sandbox, plus a live fetch-and-embed driver.
4. Live measurements on two banks: the PR #340 Schema.org definitions re-embedded today, and the Onto-Explorer terms embedded today. The committed PR #340 bank is used once, as a drift reference for today's re-embedding.

## Full-circle recovery criteria (question 12)

1. Index the attached Papers I–V bibliography and source manifest under `papers/citations/`. Trace each mathematical quantity to its paper and implementation.
2. Test the distinction between individual coordinates, the focal or DC limit, and the record needed to reverse a learned transform.
3. Compare native and lensed full-sphere readings with reference-fit PC sphere projections and the 48-coordinate decoder input on the same held-out definitions. Use equal rules in both arms. Report finite-scale packing and held-out family recognition separately, including a paired uncertainty interval for the recognition change. Require both to improve to claim joint recovery.
4. Trace the meaning of the three requested scale values and the spherical harmonic indices. Measure signed angular structure separately from class recognition.
5. Audit target length with the decoder tokenizer, support longer training and generation with checkpoint compatibility, and record what a longer budget actually changes.
6. Publish each stage and link the observed evidence from DATAFLOW.md. Keep numerical and exact, train and held-out, and original-index and generated-text claims distinct.

### Checkpoint and outcome

The [full-circle report](FULL-CIRCLE.md) links every measurement and replay command. All 254 terms completed the source-sphere readout, 40/256-token comparison, generated-text return and matched PC-sphere decoder comparison. The 256-token checkpoint replays offline. The source catalog is indexed under [papers/citations](../../citations/README.md).

The primary joint criterion did not pass. Returning generated text preserved the large fixed-chord packing count, while the returned powered family vote was correct for 127 terms against 129 native. The tested PC triples also scored below the 48-coordinate decoder baseline. Generalization across ontologies, an optimal decoder width and high-order angular recognition remain open. These experiments establish no production deployment.

### Q13. How many embedding coordinates should condition the decoder?

Freeze the Q12 lensed Cloudflare input bank, 404 references, 254 field definitions, seed 34210, 50 epochs, 256-token limit, four prefix tokens and width-48 transformer. Compare the published matched 48-PC output with 96 PCs, 192 PCs, all numerically supported reference PCs and all 1,024 ambient coordinates. Standardize each input feature using references only. The ambient arm bypasses PCA. Record the changing prefix parameter count and the training variance and held-out energy captured by each subspace. The primary comparison is ambient versus 48 on mean generated-to-source BGE-M3 cosine, using a paired 10,000-draw term bootstrap. Intermediate widths are exploratory. Score returned family recognition and exact pattern retention through the frozen Q12 readout as separate endpoints. Reuse the Q12 baseline only after verifying the bank digest and term order. One seed and one ontology bound the conclusion.

Q13 completed across all five widths. The 1,024-channel fit bypassed PCA and generated 254 held-out definitions. It recovered 116 family labels and 46 original patterns, with mean native-space cosine 0.6448. The paired difference from the 48-PC control was −0.0155 [−0.0283, −0.0028]. All input widths, term-level outputs, readouts and the replay bank are indexed in [DECODER-WIDTH.md](DECODER-WIDTH.md).

Question 14 checks the seven-tab ratio workbook, Q13 provenance and held-out defining facts. [Frozen protocol](ratios-review/PLAN.md) · [Results and reproduction](ratios-review/REPORT.md)

Question 15 and the final question audit are in the [reciprocal protocol](reciprocal/PLAN.md), [measured results](reciprocal/REPORT.md) and [evidence index](QUESTION-AUDIT.md).
