# Held-out placement: frozen protocol

Committed before any placement was computed (2026-11-30). It continues question 6 in [DATAFLOW.md](DATAFLOW.md): the data's trees correlate with the ontology, so can held-out items be **placed** under their true ancestors?

## Data and split

- **Bank.** The same bank as [live-schema-hierarchy-2026-11-30.json](live-schema-hierarchy-2026-11-30.json): all 658 eligible Schema.org 30.1 types, embedded live by Workers AI BGE-M3 at run time.
- **Split.** The frozen reference/field split of that bank: 404 references and 254 field items. Labels are first-listed primary-parent paths, $\text{Thing}=$ depth 0 and the root family at depth 1.
- **What references supply.** Every fitted quantity comes from references only: the lens pole and power, the median-heuristic bandwidth, and every reference tree. Reference labels define the candidate subtrees.
- **What field items supply (review clarification).** The primary endpoint supplies the true parent; the greedy secondary supplies true depth to stop the descent. Only the label-free reference-tree placement selects its reference from the embedding without either input. The original scoring rules and split are unchanged.

## Scorers (fixed)

A field item $q$ is scored against a candidate subtree $c$ with the class score of Paper V at equal priors, $s_c(q)=\frac1{n_c}\sum_{r\in R_c}k(q,r)$, where $R_c$ is the set of references in subtree $c$. Six scorers are used:

1. cosine kernel;
2. RBF at ×1 the reference median $\gamma$;
3. RBF at ×4;
4. RBF at Paper V's $\tau=0.05$ ($\gamma=10$);
5. lensed RBF at ×4;
6. the native centroid cosine, $q^\top\mu_c/\lVert\mu_c\rVert$, which is Paper V's strong baseline.

## Endpoints

**Primary: level-wise placement given the true parent.** For each level $L=1,2,3,4$ and each field item with an ancestor at level $L$ (its depth is at least $L+1$), take the item's true level-$(L-1)$ ancestor. The candidates are the children of that ancestor that contain at least one reference. Predict the child with the highest score.

- **Scored items.** An item is scored when its true child is a candidate and there are at least two candidates. Items whose true child holds no reference are counted as unreachable and reported.
- **Statistic.** The number of correct placements per level and scorer.
- **Null.** 199 draws that permute the references' level-$L$ labels within each level-$(L-1)$ parent. This keeps the tree's shape and the parent-level information and breaks only the child-level assignment.
- **Reported per cell.** $z$, the one-sided tail $(1+b)/(B+1)$, and a max-$z$ adjustment over the six scorers within each level. Analytic chance is the mean of $1/\#\text{candidates}$.

**Secondary 1: known-depth greedy path.** Descend from Thing, choosing at each level the best-scoring candidate child of the *predicted* node, until the item's true ancestor depth is reached. The stopping depth is supplied, not inferred. Reported: the mean fraction of ancestor levels correct and the number of items whose full ancestor path is correct. Chance for each item is the product of $1/\#\text{candidates}$ along its true path.

**Secondary 2: label-free reference tree.**

- **Tree.** Build average-linkage trees on the references alone with the lensed RBF ×4 kernel, and as comparisons the native RBF ×4 and cosine kernels.
- **Placement.** Place $q$ by descending the tree: at each merge, move into the branch with the higher mean kernel to $q$, until a single reference remains. Also place $q$ by flat nearest reference.
- **Scores.** The LCA depth between $q$ and its placed reference, the fraction placed in the right root family, and the fraction placed under the true parent (LCA depth at least depth($q$) − 1).
- **Null.** 199 draws that permute the placed references among field items.

**Control.** Every endpoint is repeated on the field items whose definitions do not name an ancestor.

## Non-claims

The labels are first-listed parents; the 42 multi-parent types are scored against that single tree. References and field items share the vocabulary's authorship and style. The deepest levels have few references per subtree, so their candidate sets are small and unreachable items are expected.
