# What the seven ratio ladders can calibrate

**Use both log coordinates to recover a point, and the signed log ratio to recognize which side dominates.** Those are different questions with different best readouts. When the target is what a generated Schema.org definition means, score the defining relationship in the text itself. The workbook gives that distinction a test with a known answer.

## What is in the workbook

The original workbook contains 70 positive ordered pairs across seven tabs and 17 distinct values of B. Columns D, E and F compute the product and the two reciprocal ratios. The replay checked the input and formula caches (350 numeric values). Set 3 cell A9 stores a rounded decimal for 16/3. Treating it as that rational changes its ratio by about 7.5 × 10⁻¹⁵. The original file is preserved. [Workbook](../../../ratios-of-ratios.xlsx) · [Schedules, hashes and measured precision](calibration.json)

| Tabs | Rungs per tab | First tab holds | Paired control holds |
|---|---:|---|---|
| 1 and 4 | 10 | B/A = 8 | A = 8, same B schedule |
| 2 and 5 | 12 | B/A = 24 | A = 24, same B schedule |
| 3 and 6 | 10 | B/A = 12 | A = 12, same B schedule |
| 7 | 6 | B/A = 4 | Both inputs double on each of five transitions |

Let s = log₂(AB) and r = log₂(B/A). Doubling A and B adds 2 to s and preserves r. The actual rows (1,8) and (8,1) both give s = 3 and give r = +3 and −3 respectively. The inverse is A = 2^((s−r)/2), B = 2^((s+r)/2). Across all rows the largest relative inverse error was 2.22 × 10⁻¹⁶.

## Withhold a whole rung across every tab

For each of the 17 distinct B values, withhold every row with that value and take the nearest remaining row. Transfer its dominance label (A>B, A=B or B>A) and sheet label. Use Euclidean distance, with workbook order breaking ties within 10⁻¹². Divide both s and r by √2 for the two-coordinate distances. This makes the transformation from (log₂ A, log₂ B) orthonormal, so the two tables of distances agree. Single-axis distances use the indicated log coordinate. Packing counts traverse rows in workbook order and retain a center at least one coordinate unit from every earlier retained center. Counts depend on that scale and order.

| Readout | Distinct cells | Cells with conflicting dominance labels | Packing centers | Dominance correct /70 | Sheet correct /70 |
|---|---:|---:|---:|---:|---:|
| log₂ B | 17 | 10 | 11 | 50 | 6 |
| Scale s | 51 | 11 | 21 | 42 | 1 |
| Balance r | 25 | 0 | 11 | **70** | **33** |
| Scale and balance | **70** | 0 | **44** | 64 | 24 |
| log₂ A and log₂ B | **70** | 0 | **44** | 64 | 24 |

The sign of r gives an exact analytical readout on all 70 pairs, including ties. A two-dimensional nearest neighbor can lie across the decision boundary. It made six such errors even though its input retained all the information. Sheet identity is harder. With the sheet supplied, fitting its fixed-A or fixed-ratio law on the remaining rungs and observing B recovers A in 70/70 cases. Without sheet identity, six different A values occur at B = 384. The deterministic tabs give no basis for population confidence intervals or a general ranking of classifiers. [Every held-out prediction](held-out-rungs.csv) · [Frozen plan](PLAN.md)

## Where this fits the five papers

| Source | What the ladder controls |
|---|---|
| [I · Learned latent curves](../../../learned-latent-curves-2026-08-06.tex) | On a known sheet, one parameter traverses a known curve. Check the invariant on withheld rungs before interpreting a fitted latent curve. |
| [II · Is this X?](../../../is-this-x-2026-08-12-Final.tex) | The paper credits the spreadsheet’s constant-ratio amplitude stepping. The matched fixed-A tabs hold the B schedule steady while changing the relationship. The paper’s perturbation levels and the workbook rows serve different experiments. |
| [III · Curved corpus](../../../curved-corpus-unified-2026-08-22-v2.tex) and [overview](../../../README.md) | The rotated log plane supplies a flat control. Any claim about curvature, diffusion or Fourier-mode recognition requires its own measurement. |
| [IV · Dimensional focal point](../../../dimensional-focal-point-2026-11-10.tex) | Collision counts distinguish walking a known sheet from identifying an unknown one. A single coordinate can retain the target relation while merging distinct points. |
| [V · Conserved occupancy](../../../conserved-occupancy-2026-11-25.tex) | Distinct cells and fixed-distance packing measure separation. A signed held-out target measures recognition. The positive workbook inputs do not define class occupancies or establish a Gibbs allocation. |

## Return to the embedding experiment

All five width scores and the comparison summary reproduced byte for byte from the archived Cloudflare BGE-M3 vectors. Using all 1,024 powered coordinates gave 215 returned packing centers versus 195 at 48 PCs, alongside 116 versus 126 correct family labels and 46 versus 56 original pattern matches, each out of 254. Mean source cosine fell from 0.6603 to 0.6448 (paired difference −0.0155, 95% interval −0.0283 to −0.0028). The signed workbook coordinate has a known target. An embedding coordinate needs an independently identified target before assigning it that interpretation. [Width comparison](../width/summary.json)

| Held-out text check | 48 PCs | All 1,024 channels |
|---|---:|---:|
| Matches a different reference definition after token normalization, all 254 | 33 | 10 |
| Complete defining proposition, 24-term audit | 0 | 0 |
| Partial defining proposition | 10 | 8 |
| Absent or contradicted | 14 | 16 |

The 24-term sample was fixed by sorting field term names by SHA-256. One model-assisted reviewer wrote the required proposition from each source, then judged both texts with arm identity hidden. A complete match required the distinguishing relation and its necessary qualifiers. Three terms were partial in both arms, seven only at 48 PCs, five only at 1,024, and nine absent in both. Both versions of AgreeAction generated a difference of opinion, reversing the defining relation. Fewer training copies is an improvement on the copying measure. This sample gives no evidence that the wider input recovers more complete defining facts. The judgments have no independent second rating. [Rubric](fact-rubric.tsv) · [Text and reasons for every grade](fact-audit.json) · [Paired totals and copied terms](fact-summary.json)

## Replay

From the repository root, use Python with openpyxl, NumPy, SciPy and PyTorch, plus Node.js. Use a writable work directory. The receipt and profile regressions run offline.

```sh
data=papers/data/rbf-field
tool=tools/rbf-field
out=/tmp/pr342-review
mkdir -p "$out/width" "$out/audit"
python "$tool/ratio-calibration.py" papers/ratios-of-ratios.xlsx "$out"
cp "$data/ratios-review/fact-audit.json" "$out/audit/"
python "$tool/decoder-facts.py" "$data/width" "$out/audit"
unzip -o "$data/width/bge-m3-bank.zip" -d "$out/bank"
unzip -o "$data/width/returned-vectors.zip" -d "$out/bank"
cp "$data"/width/width-*.json "$out/width/"
for arm in 48 96 192 rank ambient compare; do
  OPENBLAS_NUM_THREADS=1 python "$tool/decoder-width-score.py" "$out/bank" "$out/width" "$arm" || exit 1
done
python "$tool/test-width-receipt.py"
OMP_NUM_THREADS=1 python "$tool/test-decoder-profile.py"
node --test "$tool/review.test.mjs"
```

New acquisitions bind ordered generated text, model, arm, source bank and returned vector bytes. The old archive can only be bound retrospectively. Numeric profiles now carry the checkpoint digest, bandwidth, landmark order, readings and checksum. The historical example reproduces its original compressed text. [Acquisition and archived data](../DECODER-WIDTH.md) · [Numeric export and decoding](../DECODER.md)

### Fresh all-coordinate profile replay

A fresh fit used the archived Q13 bank, all 1,024 powered channels, 404 reference definitions, seed 34210 and a 256-token training and generation budget. Its first 32 direct texts matched the archived ambient arm exactly. For the held-out MedicalEvidenceLevel term, independently exporting 64 numeric readings and decoding them through the CLI reproduced the in-fit compressed string exactly, “a learningresource is a tax. g.” The string fails to define an evidence level. This checks the instrument’s frame and numerical handoff separately from its semantic fidelity. [Measured replay](ambient-profile-replay.json) · [Ordered numeric readings](ambient-profile.json)

After extracting the source bank as above, run the command below to fit locally and reproduce the comparison. The run used Python 3.12.16, PyTorch 2.15.0+cpu, NumPy 2.3.5 and SciPy 1.17.0. A new checkpoint has its own byte digest. Use the profile produced alongside that checkpoint.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/rbf-field/replay-profile.py "$out/bank" "$out/fit"
```

The [published checkpoint and integrity checks](checkpoint/README.md) reproduce this exact numeric profile without training.
