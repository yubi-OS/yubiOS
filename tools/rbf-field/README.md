# rbf-field

[OMN-268 · Offers, selections and delivery for Q17–19 and Q29–38](../../papers/data/rbf-field/revisit/README.md)

[OMN-250 · Disjoint fit and returned facts](../../papers/data/rbf-field/q66d/isolation/README.md) · [OMN-259 · Independent validation intake](../../papers/data/rbf-field/q66d/intake/README.md)

[Recovery audit and failed trials](../../papers/data/rbf-field/recovery-audit/README.md) · [Before Q47](../../papers/data/rbf-field/recovery-audit/early/README.md) · [Additional coefficients](../../papers/data/rbf-field/recovery-audit/weights/README.md) · [Receiver follow-up](../../papers/data/rbf-field/recovery-audit/return/README.md)

**Q65e remains the default Small Semantic Model (SSM) reader.** [Q66d](../../papers/data/rbf-field/q66d/README.md) compared two quantity corrections. Both returned 84 of 128 complete facts, up from 60. The stricter rule preserved all 60 previous successes. A separate [verb experiment](../../papers/data/rbf-field/q66d/RESIDUAL.md) improved direct recovery from 95 to 112 of 224, but the receiver still returned 84. These development panels reuse familiar facts.

[Data flow](../../papers/data/rbf-field/DATAFLOW.md) · [Mathematics](../../papers/data/rbf-field/MATH.md) · [Equation PDF](../../papers/data/rbf-field/SSM-Tectonic-recheck.pdf) · [77 studies](../../papers/data/rbf-field/QUESTION-AUDIT.md) · [Test inventory](../../papers/data/rbf-field/REVIEW-CHECKS.md) · [Q65e reproduction](../../papers/data/rbf-field/q65e/README.md) · [Q66c source checks](../../papers/data/rbf-field/q66c/trial/README.md#public-replay) · [Ordered cosine differences](../../papers/data/rbf-field/q66c/trial/README.md#cosine-differences)

[Run the numerical replay](../../papers/data/rbf-field/REPLAY-INPUTS.md) · [Q46 inputs and four required tests](../../papers/data/rbf-field/survival/inputs/) · [OMN-250 held-out results](../../papers/data/rbf-field/q66d/partition/README.md)

The [preservation check](../../papers/data/rbf-field/q66d/partition/scores.json) recovered 30 of 32 supported facts. The inventory filter abstained on all 16 unsupported reports. Both remaining errors reversed the same pair. The source partitions are separate. The earlier models have [documented training overlap](../../papers/data/rbf-field/q66d/partition/exposure.json).

Replay uses the local SSM code and saved inputs. No step calls an SOS API or requires an MCP connection. Fresh Cloudflare acquisition is separate. [Q66](../../papers/data/rbf-field/q66/README.md) tests time and unfamiliar words. [Q66b](../../papers/data/rbf-field/q66b/README.md) tests quantity binding. [Q66c](../../papers/data/rbf-field/q66c/trial/README.md) changes candidates before selection. See [exposure checks](../../papers/data/rbf-field/q66c/OVERLAP.md) before interpreting the results.

From the repository root run `python tools/rbf-field/replay_split.py` before following earlier installation or replay instructions. This restores [21 published archive parts](../../papers/data/rbf-field/SPLIT-ASSETS.md) for Q65e and the [weight installer](../../papers/data/rbf-field/weights/README.md). Use `--weights-only` if you need only the models. Run `python tools/rbf-field/replay_split.py --check` for a full offline integrity check.

[Semantic reconstruction revision](RECONSTRUCTION.md) covers the corrected graders, ordered training, Q39E comparison and evidence-only reader.

> **Restore replay assets first.** Run `python tools/rbf-field/replay_assets.py` from the repository root. The [pinned source archive](https://github.com/yubi-OS/yubiOS/archive/98f89db24033bd080a71f2363d91fb7e80ced871.tar.gz) holds the historical weights, vectors and compressed banks. Each restored file must match ASSETS.sha256. Historical file links and offline commands assume a hydrated checkout. Use `--only repair/vectors.f32` for the title bank, or `--pack /tmp/rbf-assets.tar.gz` then `--archive /tmp/rbf-assets.tar.gz` to transfer a verified copy. This migration reduces the current tree. Earlier commits remain intact.

## Earlier studies through Q44

[Integrated revision](../../papers/data/rbf-field/integration/REPORT.md) · [Reproduction guide](INTEGRATION.md) · [Question audit](../../papers/data/rbf-field/QUESTION-AUDIT.md)

| Study | Evidence | Replay |
|---|---|---|
| Q44 | [Preserve roles and family information through text](../../papers/data/rbf-field/transport/REPORT.md) | [TRANSPORT.md](TRANSPORT.md) |
| Q43 | [Measure formation, growth and intervention effects](../../papers/data/rbf-field/formation/REPORT.md) | [FORMATION.md](FORMATION.md) |
| Q42 | [Combine evidence and verify switches](../../papers/data/rbf-field/corroboration/REPORT.md) | [CORROBORATE.md](CORROBORATE.md) |
| Q41 | [Separate identity, action and orientation](../../papers/data/rbf-field/relations/REPORT.md) | [RELATIONS.md](RELATIONS.md) |
| Q40 | [Render verified clauses](../../papers/data/rbf-field/grounded/REPORT.md) | [GROUNDED.md](GROUNDED.md) |
| Q39 | [Compare persistent and block decoders](../../papers/data/rbf-field/conditioning/REPORT.md) | [CONDITION.md](CONDITION.md) |

At 705 checks per panel, [Q33](../../papers/data/rbf-field/allocation/REPORT.md) scored 323/430 and 282/442. Its reverse 95% interval against Q29 greedy started at zero, missing the [requirement for a positive lower bound in both directions](../../papers/data/rbf-field/allocation/PLAN.md).

[Q35](../../papers/data/rbf-field/attainment/REPORT.md) compared its purchases with Q33’s. It scored 325/430 and 287/442. Its two comparisons, attainability and recognition, cleared their lower bounds only in reverse. The 348 attainable original cases count what a scorer could recover in hindsight. Q36 and Q36b held Q35’s purchases fixed. Q42 compared its own purchases with Q35’s.

**Q38** · [Replay rating geometry](ALPHABET.md) · [Study](../../papers/data/rbf-field/alphabet/REPORT.md)

**Q37 release transfer** · [Replay four-symbol ratings](FOUR.md) · [Study](../../papers/data/rbf-field/quaternary/REPORT.md) · [Q30–Q36b study index](../../papers/data/rbf-field/README.md)

**Adaptive stopping** · [Run Q29 one answer at a time](ADAPTIVE.md) · [Study](../../papers/data/rbf-field/adaptive/REPORT.md)

**Evidence combinations** · [Try the Q28 reader](REACHABILITY.md) · [Study](../../papers/data/rbf-field/reachability/REPORT.md)

**Class transitions** · [Run the Q27 reader](TRANSITION.md) · [Study](../../papers/data/rbf-field/transitions/REPORT.md)

**Repair and harm** · [Run Q26 on O*NET occupations](REPAIR.md) · [Study](../../papers/data/rbf-field/repair/REPORT.md)

**Calibration and review** · [Run Q25 on a batch](CALIBRATION.md) · [Mathematical advances](../../papers/data/rbf-field/MATH.md)

**Budgeted recovery** · [Replay Q24 or compare single and paired requests on a batch](RECOVERY.md).

**Independent preset review** · [Compare Q22 panels and request Q23 reserve fields one at a time](EXPANSION.md).

**Signed stopping** · [Replay Q21 or request the next unresolved field](POLE.md). The bound preserves a frozen panel decision, including its errors.

**Directed questions** · [Run Q20 from a name or description](DIRECTION.md). [Results and shuffled-evidence controls](../../papers/data/rbf-field/direction/REPORT.md).

**Selective evidence acquisition** · [Run Q19 on a batch](ACQUISITION.md) and compare [the controls](../../papers/data/rbf-field/acquisition/REPORT.md).

**Individual lens selection** · [Run the Q18 review queue](SELECTION.md) and inspect [the failed switching test](../../papers/data/rbf-field/selection/REPORT.md).

**Applied tool** · [Route text or vectors and open an offline review dashboard](ROUTING.md). Run `python tools/rbf-field/route.py --demo --out review.html` from the repository root. [Q17 results and limits](../../papers/data/rbf-field/applied/REPORT.md).

The five-paper data flow with RBF kernels at each stage, measured on live embeddings only. [Data flow](../../papers/data/rbf-field/DATAFLOW.md) · [RBF mathematics](../../papers/data/rbf-field/RBF.md) · [Results](../../papers/data/rbf-field/README.md)

The original live runs acquire embeddings from Cloudflare Workers AI. Q13 also supports offline replay. Its [input archive](../../papers/data/rbf-field/width/bge-m3-bank.zip) includes 658 ordered Schema.org definitions, labels and float32 BGE-M3 vectors. Its [returned-vector archive](../../papers/data/rbf-field/width/returned-vectors.zip) contains the independently embedded decoder outputs. See the [pinned Schema.org 30.1 CSV](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-current-https-types.csv) and the definitions' [CC BY-SA 3.0 license](https://creativecommons.org/licenses/by-sa/3.0/). Q14 uses a seven-sheet arithmetic fixture.

| File | Role |
|---|---|
| `scaling.mjs` | Exploratory graph sensitivity grid, exact component diameter, stationary MSD, and matched normalized-Laplacian heat trace. Use `sandbox.mjs scale` or `run.mjs scale`. |
| `hierarchy.mjs` | Question 6: block-subspace reference frame, depth-by-depth resolution within parents, the data's own trees (focal prefix code and RBF average linkage) against the ontology's LCA tree, a prefix-depth × ontology-level NMI map, and a lexical-leakage control. |
| `placement.mjs` | Held-out placement per [PLACEMENT-PROTOCOL.md](../../papers/data/rbf-field/PLACEMENT-PROTOCOL.md): level-wise placement given the true parent, known-depth greedy paths, and descent through label-free reference trees against the flat nearest reference. |
| `core.mjs` | Pure, dependency-free mathematics: exact reference PCA, the Paper V lens, chordal RBF kernels with frozen median-heuristic bandwidths, kernel group tests with label-shuffle nulls and max-z adjustment, hierarchy alignment, effective dimension, the focal ladder, the point-map placement and atom (chordal, kernel and MMD readings), and an extrinsic curve on $S^{D-1}$. |
| `sources.mjs` | Live sources and bank builders: PR #340's Schema.org manifest (hash-checked) with primary-parent paths from the pinned Schema.org 30.1 CSV (hash-checked), and the Onto-Explorer curated terms read from the page without evaluating its code. |
| `run.mjs` | Node runner with your own Workers AI credentials. |
| `sandbox.mjs` | Emits the same code as one function for the Cloudflare API sandbox (the Cloudflare MCP `execute` tool), which fetches through Browser Rendering and embeds on the connected account. |

## Current research replay

Run the [offline Q7 oracle](../../papers/data/rbf-field/reciprocal/LOCAL-ORACLE.md) and [Q15 reciprocal replay](../../papers/data/rbf-field/reciprocal/REPORT.md) from the archived bank. Live inference is limited to Cloudflare embeddings and Clef/Clairic. Earlier acquisition and hosted-writer drivers document the historical experiments.

## Historical acquisition commands

With an account ID and an API token that can call Workers AI:

```sh
CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=... node tools/rbf-field/run.mjs schema --out /tmp/schema.json
CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=... node tools/rbf-field/run.mjs onto --out /tmp/onto.json
CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=... node tools/rbf-field/run.mjs tree --out /tmp/tree.json
CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=... node tools/rbf-field/run.mjs place --out /tmp/place.json
```

`--drift papers/data/ontology-field/vectors.npy` (schema only) compares today's vectors with PR #340's bank.

Without a token, from a session connected to the Cloudflare MCP server:

```sh
node tools/rbf-field/sandbox.mjs tree 499 > /tmp/sandbox.js   # or schema|onto|both|place; paste as the execute tool's code
node tools/rbf-field/sandbox.mjs --hashes tree                # digests the sandbox must report
```

The sandbox forbids `eval`, so the function sources are pasted verbatim. Its report includes `function_sha256`, the SHA-256 of every function's source text. The per-function display digests are shortened; `function_sha256.all` is a full function-text digest, not a run identity. For new runs verify `payload_sha256` against the emitted inner `payload` arrow function, starting at `async () => {` just after `const payload = ` and ending at its closing brace. This covers constants, input/model routing and the embedded run arguments, but does not identify the hosted model revision or certify provider responses. The receipt also records mode, permutation count, default seed and source/input digests. Write `\u` escapes as plain code (for example `String.fromCharCode(160)`): an escaped character can be decoded in transit and change the hash without changing behaviour. That happened once during this study, and the run was repeated.

## What the checks are

- Lens: every lensed vector has unit norm (largest error is reported).
- Frame: largest eigen-residual of the Jacobi decomposition.
- Kernel equivalences: the squared-distance statistic equals twice the cosine statistic on the unit sphere; the kernel argmax atom equals the chordal argmin atom; the minimum kernel delta is zero.
- Composition: the joint MMD reduction is reported beside the sum of single-item reductions.
- Provenance: manifest text hashes, the Schema.org CSV hash, the Onto-Explorer content hash, batch shapes and pooling, and the embedding time.

The Onto-Explorer definitions belong to that site and the Schema.org definitions are CC BY-SA 3.0. The live runner emits measurement summaries. Separate offline replay fixtures include vectors and, where documented, source definitions.

Question 9 adds the `readout` mode to both runners. It emits the native and powered class inventories and compares exact and compressed nearest-reference retrieval. The [readout guide](../../papers/data/rbf-field/READOUT.md) includes commands for exporting named memberships, finding gained or lost labels, and resolving original definitions by verified source ID.

Question 10 adds a trained [prefix decoder and outline generator](../../papers/data/rbf-field/DECODER.md). Single-input inference accepts a JSON array of 1,024 embedding coordinates or 64 calibrated kernel readings. Evaluation re-embeds generated strings and compares them with the matching and cyclically reassigned sources.

[Q15 reciprocal live acquisition, offline decoder replay and curve checks](../../papers/data/rbf-field/reciprocal/REPORT.md) · [Answers and evidence through Q66d](../../papers/data/rbf-field/QUESTION-AUDIT.md)
