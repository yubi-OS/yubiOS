# The data flow, formalized, and where an RBF kernel belongs

Plan published first, before any measurement (2026-11-30).

## Inputs read

1. All five papers (I `learned-latent-curves-2026-08-06`, II `is-this-x-2026-08-12-Final`, III `curved-corpus-unified-2026-08-22-v2`, IV `dimensional-focal-point-2026-11-10`, V `conserved-occupancy-2026-11-25`), `papers/README.md`, and every directory under `tools/`.
2. The external-source bundle `yubiOS_paper_sources_2026-11-29.zip` (v5): 45 saved works, 21 listed as not retrievable. The bundle stays out of the repository as its README requires; [SOURCES.md](SOURCES.md) indexes each work by bib key and pipeline stage.
3. PR #340 (ontology field atlas): its frozen 96-definition Schema.org bank and Cloudflare BGE-M3 vectors.
4. [NVIDIA/auto-ontology](https://github.com/NVIDIA/auto-ontology) at `db106c3b`, read as prior art for ontology induction from embeddings.
5. [drC's Onto-Explorer](https://onto-explorer.codesupreme.ai/): 165 curated terms across 12 vocabularies and the site's own overlap/complement/step-up graph between vocabularies.

## Deliverables

1. [DATAFLOW.md](DATAFLOW.md): every stage from raw corpus to verdict as a typed map, with the paper, tool and production route that implements it, and an explicit status (implemented, partial, absent) for six questions.
2. [RBF.md](RBF.md): the mathematics of an RBF kernel at each stage where it applies: ambient sphere, lensed sphere, PCA sphere, PCA plane and Hamming cube; the atomic delta; class and hierarchy resolution.
3. `tools/rbf-kernel/`: one numpy instrument with a `--selftest` that checks each identity numerically, and a JavaScript twin used for the Cloudflare run.
4. Measurements on two banks: the PR #340 Schema.org bank (replayable offline) and a fresh Cloudflare BGE-M3 embedding of the Onto-Explorer terms (definitions not redistributed; hashes committed).
5. The atomic delta on the 2286 x 9 master coverage matrix: chordal versus kernel versus MMD readings of each atom.

## Disciplines carried forward

No statistic without its matched null. Bandwidths, axes, poles and lens power are fitted on references only and frozen. Exclusion-only verdicts. Every number quoted from a stored artifact.
