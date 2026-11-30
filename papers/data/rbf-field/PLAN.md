# The five-paper data flow, and where an RBF kernel belongs

Plan committed before any measurement (2026-11-30). Supersedes the closed PR #341, which committed a stored vector bank and used the out-of-date 2286 × 9 master matrix. Neither is used here.

## Rules for this branch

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
