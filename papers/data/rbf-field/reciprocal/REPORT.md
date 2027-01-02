# Which side is larger after lensing and decoding?

**The frozen lens preserved the three reciprocal directions well enough to distinguish swapped partners when both partners and the magnitude were supplied. The text decoder failed all three reversals.** The ordinary single-query nearest-reference readout already lost orientation before decoding. These results locate two separate failures within a single trip through the instrument.

## The six workbook rows and an equality control

The projective-line reflection $q\mapsto 1/q$ exchanges $0$ and $\infty$ and fixes $+1$ and $-1$. Coxeter gives the harmonic-set construction, and Goldman describes the associated projective reflection. On the workbook’s positive inputs, swapping $A$ and $B$ takes $q=B/A$ to $A/B=1/q$. Thus $\log_2(B/A)$ changes sign, while $\log_2(AB)$ stays fixed. Equality ($q=1$) supplies the fixed-point control. This symmetry defines the expected answer for each probe. The embedding experiment measures whether the readout recovers that answer after chart dilation and after text generation. [Coxeter, *Projective Geometry*, 2nd ed., §2.5, “Harmonic sets”](https://link.springer.com/book/9780387406237) · [Goldman, *Geometric Structures on Manifolds*, §2.5.1, “1-dimensional reflections”](https://www.math.tau.ac.il/~barakw/translation_surfaces/goldman_geometric_structures.pdf#page=88)

Each source pair has the same product in both directions. The review was right about the rows in the original workbook. The Q14 executable asserted the swapped example at 8 and checked all 70 rows; it did not send the three reciprocal pairs through a trained decoder. Q15 runs that experiment with a seventh case, (1,1). [Workbook](../../../ratios-of-ratios.xlsx) · [Frozen protocol](PLAN.md)

| Strength | Workbook locations, forward / swapped | Numeric B/A measured after lens, forward / swapped | Single-probe post-lens orientation, correct / 2 | Paired comparison before text | Direct text explicitly correct / 2 | 64-reading text explicitly correct / 2 |
|---|---|---|---:|---|---:|---:|
| 8 | Set 1 row 7 / Set 4 row 4 | 8 / 0.125 | 1 | Correct | 0 | 0 |
| 12 | Set 3 row 7 / Set 6 row 4 | 12 / 0.0833333 | 1 | Correct | 0 | 0 |
| 24 | Set 2 row 9 / Set 5 row 4 | 24 / 0.0416667 | 1 | Correct | 0 | 0 |

**Numeric control.** Place (log₂ A, log₂ B) on two orthonormal tangent axes at the actual checkpoint pole, lift stereographically, apply the checkpoint lens and read the chart coordinates back at its calibrated power. If the recovered coordinates are u and v, the ratio is 2^(v−u). This is a reversible, expressly constructed encoding of workbook values. On all 70 workbook rows it preserved 70 signs including equality, with maximum relative ratio error 2.38 × 10⁻¹³. The table rounds its values. This control supplies ground truth; it does not extract a continuous number from arbitrary BGE-M3 embeddings. [All numeric results](measurements.json)

**Text embeddings.** Cloudflare Workers AI embedded fourteen authored statements with BGE-M3 at all 1,024 coordinates. Each of seven ordered pairs had a short labeled reference and an independently worded probe. Only the probe embedding enters the decoder. A nearest-reference readout has seven possible outputs. Both native and powered single-query readouts recovered magnitude on 6/6 non-equal probes, but returned (1,k) for both orders at every strength. They recovered 3/6 directions, plus the equality control, for 4/7 exact ordered pairs. These are two fixed templates with shared numeral tokens. Recognition of magnitude is limited to this seven-choice task. [Statements](input.json) · [Source receipt](source-receipt.json)

**Free generation.** The published 256-token decoder received either the full embedding through its powered branch or its calibrated 64-response profile. In the saved vocabulary, “a”, “b”, “is”, “larger”, “than”, “the”, “same” and “as” are present. The digit tokens 8, 12 and 24 and the words “eight”, “twelve”, “four” and “twenty-four” are absent. “twenty” alone is present. We scored explicit, correctly assigned comparison or equality and inspected all fourteen strings for alternative wording. Each arm abstained on 7/7; neither contradicted a comparison explicitly. At strength 8 each arm emitted precisely the same text for both orders. The direct text was “a product system of the gallery.” A vocabulary capable of expressing direction did not make the decoder express it. The model was trained on Schema.org definitions, and these numerical statements are outside that training task. [Verbatim generations](generations.json)

**Back on the hypersphere.** Cloudflare independently embedded both arms’ generated strings. Against the same seven powered references, direct returns got 1/7 exact pairs and 2/7 directions (including equality in the denominator). The 64-reading returns also got 1/7 exact and 2/7 directions. Neither identified equality. Native return scores were 2/7 exact for direct and 1/7 for the profile. A coincidental nearest label earns no credit for a comparison absent from the actual string. [Return receipt](returned-receipt.json) · [Each prediction and its runner-up margin](measurements.json)

### What can still read the orientation?

As an exploratory follow-up, supply the strength and both swapped probes. Choose which probe belongs to which reference by comparing the two possible total cosine scores. Their difference is (q₊−q₋)·(r₊−r₋). A positive margin favors the correct assignment. The evaluation uses the true order only to score the assignment. A zero margin or identical generated strings abstains.

| Strength | Powered margin before text | After direct text | After 64-reading text |
|---|---:|---|---|
| 8 | +0.002981 | Identical texts | Identical texts |
| 12 | +0.002818 | Reversed | Identical texts |
| 24 | +0.004888 | Reversed | Reversed |

Native margins were positive for the same three input pairs and gave the same outcomes after generation. This establishes a recoverable orientation contrast before text on these templates. It requires a known strength and partner and was chosen after inspecting the single-query failure. Three pairs provide no general estimate of arithmetic ability or independent evidence for a benefit of lensing. [Paired assignment results](paired-assignment.json)

## What the curve and graph checks add

The Q13 bank contains 404 references and 254 held-out terms. We fitted the Q1 extrinsic RBF curve to each chart using the reference PC1 address and Gaussian bandwidth 0.10. We passed its fitted values through the same Q9 landmark vote and the reference-majority focal prefix. All projection axes for visual comparison come from the native references. PC1–2 and PC3–4 retain planar coordinates; PC1–3 and PC4–6 retain normalized sphere coordinates.

| Held-out measurement | Native | Powered |
|---|---:|---:|
| Mean chord residual, RBF curve / rank-one baseline | 0.7286 / 0.7318 | 1.2284 / 1.2463 |
| Mean residual with addresses shuffled | 0.7831 | 1.4013 |
| Q9 correct family votes, original → fitted | 145 → 94 | 151 → 88 |
| Correct labels at the eight-bit focal prefix, original → fitted | 135 → 96 | 137 → 51 |
| Fitted curve retains original Q9 pattern | 13/254 | 5/254 |

Both address-association tests gave p = 0.001 with 999 permutations, or 0.002 after adjusting for the two arms. The null asks whether each prediction belongs to its own term. The rank-one comparison is descriptive and the 40% curve gate still fails on this bank. The fit carries an item address while discarding much of the information used by the family vote. [Measured errors and vote counts](geometry.json) · [Four projections and votes for each held-out term](curve-terms.jsonl)

For Q7 we measured the spread of the six root-family spectral exponents on the powered Q13 reference bank. The observed standard deviation was 0.226 versus a mean of 0.510 over 199 family-label shuffles (one-sided p = 0.93 for larger spread). Three of six fits had R² below 0.98. There is no evidence of excess between-family spectral spread on this test, and the missing graph scaling window still prevents an Einstein-gate admission. [Per-family estimates and null](geometry.json) · [Original graph study](../GRAPH-SCALING.md)

The [offline Q7 oracle](LOCAL-ORACLE.md) measured the actual class rasters at two display scales. All eight walk and spectral fits were flagged as low confidence.

## The next Q6 endpoint: normalized kernel placement

Score a candidate subtree by its mean RBF similarity to the query, then divide by the length of that subtree’s mean feature vector. The denominator includes every ordered reference pair in that subtree, including self-pairs. The bandwidth and eligibility rules are identical to those for the corresponding unnormalized scorer. This was [frozen before scoring](PLACEMENT.md).

| Correct placements | Native centroid | Native RBF | Normalized native RBF | Powered RBF | Normalized powered RBF |
|---|---:|---:|---:|---:|---:|
| Level 1 given true parent / 254 | 205 | 164 | **210** | 171 | 207 |
| Level 2 given true parent / 222 | 163 | 83 | 172 | 87 | **176** |
| Level 3 given true parent / 67 | 59 | 48 | 59 | 47 | 59 |
| Level 4 given true parent / 3 | 2 | 2 | 2 | 2 | 2 |
| Complete path, supplied depth / 254 | 150 | 73 | 157 | 80 | **159** |

The normalized powered scorer uniquely recovered 15 complete paths relative to the centroid and lost six that the centroid got right. Against the five-scorer within-level label null, all five reached the resolution floor p = 0.005 on levels 1–3. Those p-values test association with labels. They do not compare the normalized scorer head to head with the centroid. Level 4 has only three eligible queries. The result supports testing normalized placement on a second ontology. It applies to embedding-based class placement; the text comparison results above remain unchanged. [Placement scores and paired counts](placement.json)

## Replay from the PR

Use Python with NumPy, SciPy, openpyxl and CPU PyTorch, and Node.js. The recorded inputs and returns support offline replay. Extract the pinned source bank and assemble the checkpoint as shown below. The stored output hashes bind source and returned texts to their own ordered vectors. [Checkpoint integrity manifest](../ratios-review/checkpoint/README.md)

```sh
data=papers/data/rbf-field
src="$data/reciprocal"
out=/tmp/pr342-reciprocal
mkdir -p "$out"
unzip -oq "$data/width/bge-m3-bank.zip" -d "$out/bank"
cat "$data"/ratios-review/checkpoint/q14-profile-ambient.pt.gz.[0-9][0-9] | gzip -dc > "$out/model.pt"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/reciprocal.py "$out/model.pt" "$out"
python tools/rbf-field/reciprocal-pairs.py "$out/model.pt" "$out/paired-assignment.json"
python tools/rbf-field/curve-audit.py "$out/bank" "$out"
node tools/rbf-field/normalized-placement.mjs "$out/bank" "$out/placement.json"
python tools/rbf-field/oracle-input.py "$out/bank" "$out/oracle"
node tools/rbf-field/local-oracle.mjs "$out/oracle" "$out/oracle/verdicts.json"
python tools/rbf-field/check-reciprocal.py "$out"
```

For a fresh Workers AI run, copy input.json to an empty directory, set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN, then run the source acquisition, generation and returned acquisition in that order.

```sh
live="$out/live"
mkdir -p "$live"
cp "$src/input.json" "$live/"
node tools/rbf-field/reciprocal-acquire.mjs source "$live"
python tools/rbf-field/reciprocal.py "$out/model.pt" "$live" --bank "$live" --generate-only
node tools/rbf-field/reciprocal-acquire.mjs returned "$live"
python tools/rbf-field/reciprocal.py "$out/model.pt" "$live" --bank "$live"
python tools/rbf-field/reciprocal-pairs.py "$out/model.pt" "$live/paired-assignment.json" --bank "$live"
```
