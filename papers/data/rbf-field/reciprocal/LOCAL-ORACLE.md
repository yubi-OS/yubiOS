# Q7 · Local hierarchy oracle

Q7 runs the repository’s `handleOracleRequest` function directly on eight grayscale maps derived from the archived BGE-M3 bank. Two images fell inside the oracle’s Einstein tolerance, four fell outside it, and two had insufficient estimates. Both fitted exponents were flagged as low confidence on all eight. The image measurement therefore supplies no additional evidence of ontology recognition. The graph-scale test likewise lacked a usable scaling window; its separate family-label shuffle gave p = 0.93. [Oracle measurements](oracle/verdicts.json) · [Graph and family test](geometry.json)

## Code used

| Step | Checked-in implementation |
|---|---|
| Reference frame, ambient powered lens and PC sphere | [Ontology-field geometry](../../../../tools/ontology-field/measure.py) |
| Reference landmark patterns | [RBF readout](../../../../tools/rbf-field/full_circle.py) |
| Class centroids and grayscale input | [Offline adapter](../../../../tools/rbf-field/oracle-input.py) |
| Image standardization and box-counting D | [Edge standard](../../../../tools/edge-standard/jev-edge-standard.js) |
| Centroid Delaunay graph and walk | [Spectral centroid module](../../../../tools/spectral-standard/jev-spectral-centroid.js) |
| Einstein comparison | [Spectral math](../../../../tools/spectral-standard/jev-spectral-math.js) |
| Composed oracle and research entry point | [Original oracle](../../../../tools/spectral-standard/jev-spectral.js) · [In-process runner](../../../../tools/rbf-field/local-oracle.mjs) |

The repository oracle accepts grayscale or bitmap input. The research adapter prepares grayscale images from the actual study bank. This measures the local image oracle on specified research classes; the deployed D1 transport and its rasterizer are outside the experiment. The runner supplies an in-memory body reader and a raster-hash run ID. All numerical routines are the checked-in ones. The only network inference allowed for this PR is Cloudflare embeddings and Clef/Clairic itself. Q7 reuses the archive and runs entirely offline.

## Native and powered results

Each cell gives the oracle’s literal verdict and its signed discrepancy, δ = dₛ − 2D/d𝑤. The numerical tolerance is |δ| ≤ 0.10. The oracle also returns fit quality independently of that verdict. The two insufficient rows had no finite return-based spectral exponent.

| Reference class inventory | Ambient chart | Display scale 0.78 | Display scale 1.38 |
|---|---|---|---|
| Q9 landmark patterns | Native | Inconsistent (+0.434) | Inconsistent (−0.154) |
| Q9 landmark patterns | Powered | Insufficient | Consistent (+0.046) |
| Focal-prefix, bit and sphere classes | Native | Inconsistent (+0.194) | Consistent (+0.072) |
| Focal-prefix, bit and sphere classes | Powered | Insufficient | Inconsistent (−0.232) |

The 404 references occupied 180 native Q9 patterns and 167 powered patterns. Field-only patterns were excluded. The second inventory uses the local six-PC ontology-field convention. Its half-bit ladder reached the six-bit ceiling, so full bit codes and focal-prefix codes coincide within each chart. Overlaying both paints the same pixels. The eight-bit prefix in the wider Q12 frame is a different measurement.

The adapter takes each class’s unweighted mean unit PC1–3 direction, normalizes it, and projects it stereographically onto a 64 × 64 image. It uses ±2 chart units at unit zoom and radius-three disks. Offscreen centers are counted separately. Both zooms were run on each ambient chart. Changing just the display scale changes some verdicts. These experiments use neither family labels nor held-out terms to prepare the masks. The graph test above is the independent comparison with labels. [Frozen protocol](ORACLE-PLAN.md) · [Class counts, offscreen counts and raster hashes](oracle/inputs.json)

## Replay

From the repository root, use Python with NumPy and SciPy and Node.js. No token or production map ID is required.

```sh
data=papers/data/rbf-field
out=$(mktemp -d)
unzip -oq "$data/width/bge-m3-bank.zip" -d "$out/bank"
OPENBLAS_NUM_THREADS=1 python tools/rbf-field/oracle-input.py "$out/bank" "$out/oracle"
node tools/rbf-field/local-oracle.mjs "$out/oracle" "$out/oracle/verdicts.json"
cmp "$data/reciprocal/oracle/verdicts.json" "$out/oracle/verdicts.json"
```

The CI replay compares raster hashes and numerical outputs with the committed results. The raw masks are row-major 8-bit pixels (bright ink). Each successful handler result includes box-counting D, both exponent fits and their R², the Einstein discrepancy, and confidence flags. The contour count is reported separately from the number of connected components in the walk graph.
