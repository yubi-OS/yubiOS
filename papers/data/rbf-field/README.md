# RBF field study: the five-paper data flow on live embeddings

30 November 2026. [Plan](PLAN.md) · [Data flow and the six questions](DATAFLOW.md) · [RBF mathematics](RBF.md) · [Sources](SOURCES.md) · [Instrument](../../../tools/rbf-field/README.md)

Three banks were fetched and embedded live by Cloudflare Workers AI (`@cf/baai/bge-m3`, CLS pooling, 1024-D) and measured inside the Cloudflare API sandbox. The function hashes each sandbox run reported match the code at the commit recorded in its report. No vectors were stored.

| Bank | Items | Labels | Embedded (UTC) | Report |
|---|---|---|---|---|
| Schema.org, PR #340 manifest | 96 (48 references) | 6 root families; primary-parent paths to depth 5 from the pinned 30.1 CSV | 16:32 | [live-schema-2026-11-30.json](live-schema-2026-11-30.json) |
| Onto-Explorer curated terms | 165 (85 references) | 12 vocabularies, class/property, 10 cross-vocabulary concept groups | 16:35 | [live-onto-explorer-2026-11-30.json](live-onto-explorer-2026-11-30.json) |
| Schema.org 30.1 type hierarchy | 658 (404 references) | primary-parent paths, depths 2–5; 242 definitions name an ancestor | 17:21 | [live-schema-hierarchy-2026-11-30.json](live-schema-hierarchy-2026-11-30.json) |

## Findings

1. **The program already uses an RBF kernel.** Paper V's Gibbs weight $e^{-(1-q^\top r)/\tau}$ is the chordal Gaussian RBF at $\gamma=1/(2\tau)$ ($\gamma=10$ at $\tau=0.05$), and its class score is a kernel mean embedding. The cube's Hamming kernel is the same RBF on $\{0,1\}^d$, and its Walsh spectrum is that RBF's exact spectrum.
2. **RBF bandwidth and the README's heat time are one knob.** On $S^2$ the vMF eigenvalue ratios match $e^{-\ell(\ell+1)t}$ at $t=1/(2\kappa)$ to under 4% for $\kappa\ge8$ through degree 3.
3. **PR #340's gap is a first-moment test.** It equals twice the cosine statistic and splits exactly into a centroid term and a dispersion term (0.11729 = 0.22259 − 0.10530). A characteristic RBF tests whole distributions. For root families the two agree ($z=12.1$ against $12.7$), because families differ in their means.
4. **The atomic delta transfers to an RBF without changing a single decision.** The kernel argmax equals the chordal argmin on 48/48 and 80/80 items, and the delta stays non-negative and additive. The distributional (MMD) delta does not compose: single-item sums overstate joint moves by 48–51%.
5. **The data recognize the ontology's hierarchy to depth 3.** On all 658 eligible Schema.org 30.1 types, every level resolves within its parent through depth 3 (depth 3 within depth 2: $z=15.1$–$16.6$, 507 pairs). Depth 4 does not (20 pairs). The data's own trees correlate with the ontology tree inside root families. The lensed RBF average-linkage tree does best ($r=0.248$), against $0.099$ for the deployed focal prefix tree, whose bit order follows variance rather than taxonomic depth. Both results survive removing the 242 definitions that name an ancestor.
6. **The lens amplifies vocabulary register.** On Onto-Explorer, separation by vocabulary among concept members rose from $z=1.47$ to $3.89$ under the lens, while separation by concept group moved from $10.2$ to $11.5$.
7. **Projections lose fine scales first.** The PC1–2 plane keeps an alignment of 0.63 (Schema.org) and 0.53 (Onto-Explorer) with the ambient kernel at the median bandwidth, and 0.41 and 0.34 at ×16.
8. **No curve on the embedding hypersphere carries structure beyond PC1 here.** A kernel curve on $S^{1023}$ beats the PCA geodesic by at most 0.008 chord.
9. **Today's re-embedding matches PR #340's bank** to $1.8\times10^{-4}$ per coordinate probe and $3.9\times10^{-4}$ in adjacent-pair cosine.

These are measurements on two published vocabularies. They do not establish recognition of unseen concepts or transfer to other corpora, and every secondary readout without its own admission null is descriptive.
