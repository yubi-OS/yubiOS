# Question 9 · What survives the post-lens readout?

## Measurement plan

Reuse the frozen 658-definition source, reference/field split and live BGE-M3 acquisition from questions 6–8. Register both native and powered charts. Choose 16 and 64 reference landmarks by farthest-first chord distance in fixed source order. These equal budgets control the change of ruler seen in fixed-chord packing. Independently assign each item to its strongest reference landmark at each budget. The ordered pair of landmark IDs is the fine pattern. Export members, source paths, reference-only majority family labels and support. Compare occupied field patterns and held-out family recognition, including gains and losses on the same items.

At 64 landmarks compare the nearest reference in the space of Gaussian response profiles (Euclidean distance) with the exact nearest reference in that chart. Report top-1 identity agreement and true-parent agreement. Preserve the exact neighbour and the approximate neighbour as source IDs. Test inverse lens on complete unit vectors independently of the compressed readout. Use pinned term IDs to look up source definitions and verify their hashes. No embeddings, Gram matrices, response profiles or source texts enter the report.

## Live answer · 658 definitions, 404 references, 254 held out

| Readout | Native | Lensed |
| --- | ---: | ---: |
| Patterns across the entire bank | 223 | 217 |
| Patterns occupied by held-out terms | 120 | 114 |
| Correct reference-voted family, out of 254 | 145 | 151 |
| Abstentions (pattern contains no reference) | 55 | 59 |
| Exact chart nearest reference recovered from 64 responses | 107 | 134 |
| Profile neighbour has the true immediate parent | 73 | 81 |
| Exact chart neighbour has the true immediate parent | 91 | 90 |

Every term retains its ID and published primary-parent path. Predicted root family uses only reference votes in the intersection of the two landmark cells. Empty reference support yields an abstention; ties use alphabetical family order. Recognition gained 42 terms and lost 36 (exploratory two-sided exact paired sign test p = 0.572, treating terms as independent). By family the correct counts changed from 31 to 38 for CreativeWork, 39 to 42 for Action, 13 to 14 for Organization, 54 to 50 for Intangible, 8 to 7 for Place and 0 to 0 for Event. Here the more detailed catalogue preserves membership and exposes changes, while the observed pattern count actually falls under lensing. These new landmark partitions have different boundaries from question 8's fixed-chord packings.

**What can be reconstructed?** With the full lensed direction, the fitted pole and the power, stereographically project to the tangent plane, divide by the power, and lift back. The maximum error in the native unit vector was 1.56 × 10⁻¹⁵ in Euclidean norm. This recovers the normalized direction. For a unit landmark and query, log Gaussian response determines their dot product. Sixty-four such readings constrain at most 64 linear directions in 1,024 dimensions. Components orthogonal to that span are generally ambiguous even with the unit-norm constraint. The measured retrieval uses Euclidean distance between the 64-response profiles and compares against exact chart nearest-reference search. Its 134 exact matches show why a retrieved definition must carry its own identity.

**Source recovery.** By resolving the retained ID in the pinned Schema.org release, all 658 cleaned definition texts and ontology paths were verified against the report. This reconstructs the encoder input by lookup. An unseen text has no such ID, and this experiment supplies no text decoder. For example, MedicalEvidenceLevel recovers its own definition by ID. Its compressed lensed profile retrieves MedicalObservationalStudyDesign, also its exact lensed reference neighbour. Both belong to MedicalEnumeration.

The [named catalogue](post-lens-patterns.jsonl) has one JSON record per coarse/fine pattern. The [live report](live-schema-readout.json) contains both charts and their shared index. For each field row, the neighbour pair is ordered exact then approximate. The '16/64' budget describes counts of reference landmarks; each pattern key stores the winning pair of source indices. RBF similarity is monotone in squared distance, so the bandwidth does not change the winning center. It does affect response-profile distances. All assignments are conditional on this bank, its order and this embedding run. This is a research-stage export; it does not write production D1 classes.

From the repository root:

```sh
report=papers/data/rbf-field/live-schema-readout.json
node tools/rbf-field/resolve.mjs "$report" --patterns
node tools/rbf-field/resolve.mjs "$report"                 # per-family gains/losses and pattern crosswalk
node tools/rbf-field/resolve.mjs "$report" MedicalEvidenceLevel
node tools/rbf-field/resolve.mjs "$report" --verify-sources
node tools/rbf-field/run.mjs readout --out /tmp/new-readout.json   # fresh Workers AI credentials
```

The live run used 28 Workers AI BGE-M3 batches with CLS pooling. Its full payload and function digests matched the locally emitted sandbox code. Source attribution and reuse follow the [pinned Schema.org source](SOURCES.md) and [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
