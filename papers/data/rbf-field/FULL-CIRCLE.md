# Question 12. What can we recover on the hypersphere?

The reference bank contains 404 Schema.org definitions and the field contains 254. Cloudflare BGE-M3 produced the same 1,024 input coordinates for both arms of each comparison. The original family, reference-voted family, source pattern and regenerated pattern have distinct meanings. Read definitions and votes by term in the [source readout](full-circle-terms.jsonl).

## Does the gain come back through text?

**The fixed-chord packing gain survives regeneration. A family-recognition gain does not.** We generated a definition for each of the 254 field vectors with the 256-token lensed decoder. Cloudflare BGE-M3 independently embedded those strings. Both readouts received the same returned vectors. The source reference pole, lens, reference landmarks, votes and distance threshold were frozen. This tests the readout after a single decoder. Q11 separately compared training a native decoder with training a lensed decoder.

| Quantity | Original native | Original powered | Returned native | Returned powered |
|---|---:|---:|---:|---:|
| Fixed-chord packing | 13 | 187 | 11 | 188 |
| Held-out occupied patterns | 120 | 114 | 130 | 127 |
| Correct family votes / 254 | 145 | 151 | 129 | 127 |
| Abstentions | 55 | 59 | 56 | 69 |

The returned accuracy difference is −0.79 percentage points (paired 95% interval −7.09 to +5.91). Of the 42 items that became correct only after applying the lens to the original vectors, 23 still have the correct powered vote after returning through text. Only 11 retain an advantage over their returned native vote. The powered readout recovers exactly the original powered pattern for 60/254 items and the original nearest reference for 61/254. Nearest lookup among the 254 original field vectors retrieves the originating source ID for 62/254. Source IDs used for evaluation and joins stay outside the decoder. At each arm's own median reference distance the returned packing is 11 native and 4 powered. A large count at a fixed distance does not establish preservation of the individuals occupying those cells. [Round-trip summary](returned-sphere.json) · [Original and returned votes, patterns and source lookups by term](returned-sphere-terms.jsonl)

## Focal prefix, learned curve and zero

Paper IV's half-bit rule starts with one occupied empty prefix and retains consecutive gains $\log_2(N_d/N_{d-1})\geq 1/2$. Refreezing at the chosen depth is idempotent. It does not send the depth to zero. Here both ladders stop at **eight**. The native references occupy 181 cells at eight bits, the lensed references 170. At zero bits both occupy one cell. Its reference-majority label is correct for 99/254 field terms. The arithmetic $n^0=1$ for positive $n$ captures one possible empty code. A finite set may also have asymptotic box dimension zero while its finite-scale packing count exceeds one. These statements concern different measurements.

Paper I's flat curve is $z(t)=C[1,\sin(2\pi f_1t),\cos(2\pi f_1t),\ldots]^T$. The coefficients and frequencies describe the shared curve. An item still needs its address $t$ and any off-curve residual required for the desired accuracy. Setting all addresses to zero yields the same evaluation for every item. Keeping only the constant Fourier feature yields a single fitted mean. Those two constant outputs can differ. A stored ID, address or residual can restore distinctions through side information.

The older S6 replay fits fixed degree-three spherical harmonic features to a PC1 parameterization. This follow-up also fits eight shared Fourier frequencies on references, with ridge coefficients and a continuous PC1 address from inside the focal prefix. On native points mean held-out cosine is 0.725 against 0.709 for the constant mean. On powered points it is 0.210 against 0.026. Only 5/254 reconstructed points in each arm recover their original nearest reference. PC1+PC2 accounts for about 12% in both arms, below the existing 40% curve gate. This is a diagnostic fit. [Paper I](../../learned-latent-curves-2026-08-06.tex) · [Paper IV](../../dimensional-focal-point-2026-11-10.tex) · [Fit and focal ladder](full-circle.json)

## Which space should carry each measurement?

Use the ambient sphere to measure whole-vector recovery. Use the paper-compatible PC spheres to locate angular structure and test its association with labels. The normalized PC1–3 and PC4–6 triples use the native reference mean, sign-fixed axes and the same frame for both arms. A chart drops coordinates outside its triple and normalization drops its radius. Paper IV's standardized focal coordinates → PCA-2 → stereographic globe is a separate chart. The 48 standardized reference PCs are a decoder hyperparameter introduced in Q10. Q11 refits that PCA per arm. A recognition score on a chart does not test replacing the text decoder's input with that chart.

| View | Held-out fixed-distance packing, native → powered | Occupied field patterns | Correct family votes / 254 | Paired gain, 95% interval (percentage points) |
|---|---:|---:|---:|---:|
| Ambient sphere | 13 → 187 | 120 → 114 | 145 → 151 | +2.36 [−4.33, +9.06] |
| Decoder's 48 standardized coordinates | 7 → 6 | 157 → 157 | 113 → 127 | +5.51 [−1.97, +13.00] |
| PC1–3 sphere | 4 → 4 | 91 → 84 | 138 → 150 | +4.72 [−1.57, +11.02] |
| PC4–6 sphere | 3 → 3 | 99 → 88 | 121 → 105 | −6.30 [−13.39, +0.79] |

Each view uses its native median reference pair distance for both ordered greedy packings. Distances in 48 standardized coordinates are Euclidean. Sphere distances are chords. Counts should be compared across arms within a row. Recalibrating the ambient distance in each arm gives **13 → 4**. The large fixed-chord gain is therefore ruler-dependent. Recognition uses the Q9 16/64 landmark pair, including abstentions in the denominator. All eight family-vote accuracies exceed their held-out label-shuffle null ($p=0.001$, 999 draws). That comparison tests organization within one arm. The 10,000 paired term-bootstrap draws compare the arms. No row clears both recovery criteria. Ontology relatives can share language, so the term interval is specific to this bank. [Q9 protocol](READOUT.md) · [PC frame implementation](../../../tools/ontology-field/measure.py)

### Can the PC sphere replace 48 decoder inputs?

With the same seed, 50 epochs, 40-token budget, width-48 network and field terms, we trained two additional lensed decoders. Each received a reference-standardized PC-sphere triple padded with zeros to the same input width. Across 254 definitions, the baseline's mean source-to-generated-text BGE-M3 cosine was **0.669**. PC1–3 gave **0.579**, a paired difference of −0.089 (95% term interval −0.105 to −0.075). PC4–6 gave **0.558**, a difference of −0.111 (−0.127 to −0.096). Gold and generated strings were independently embedded by the same Workers AI model. These comparisons support keeping the PC spheres as angular views and retaining a richer input for text decoding. The number 48 remains an empirical benchmark. An optimal dimension and a result across training seeds remain open. [Per-term cosine scores](decoder-chart-scores.json) · [Paired generated text](decoder-chart-outputs.jsonl)

## Which lobes are being measured?

$Y_3^3$ is a function on the chart sphere $S^2$. The embedding sphere is $S^{1023}$. In Paper II's real-basis phase convention the signed probe is $K\sin^3\theta\cos(3\phi)$, $K=\sqrt{70/(64\pi)}$. It has three positive and three negative azimuthal sectors. For an ordinary spherical harmonic, degree and order satisfy $|m|\leq\ell$ and the nonnegative Laplace eigenvalue is $\ell(\ell+1)$, which gives 12 for degree three. Ridge regularization also uses the symbol $\lambda$ elsewhere in the flow.

We additionally evaluated $K\sin^3\theta\cos(m\phi)$ for azimuthal frequencies 128, 256 and 384 on both PC spheres, before and after lensing. They are custom Fourier probes. The Paper I grid $m=3k$, $k=1,\ldots,128$, gives **128 frequencies** with maximum 384. The pair $(128,256)$ lies outside the standard harmonic indices. $(256,128)$ is admissible but its harmonic needs the associated Legendre polar factor. Paper II found the legacy $(384,3)$ variant could pass its gate even for iid input. For this run azimuth comes from the vector's PC coordinates, independent of corpus order.

The [probe measurements](full-circle.json) give signed means, mean-square amplitudes and held-out family predictions from the nearest reference family mean of each signed probe. One shared set of 999 field-label permutations controls the maximum correct count across all 16 tests. The smallest adjusted $p$ is 0.497. No individual probe established class recognition here. Sampling 254 field angles also does not establish a resolved continuous 384-cycle field. [Paper II](../../is-this-x-2026-08-12-Final.tex) · [NIST DLMF §14.30](https://dlmf.nist.gov/14.30)

## How much text can the decoder see and emit?

The original Q10 checkpoint truncates reference targets to 40 corpus-tokenizer tokens and can emit at most 40. EOS can stop earlier. At that limit 87/404 training definitions are truncated and 42/254 held-out sources exceed the budget. Reference and field maxima are 213 and 215. New training defaults to **256** and records the budget in the checkpoint. The historical checkpoint still uses 40. For historical training replay pass 40 explicitly. The optional hosted outline writer has its own model tokenizer and output ceiling. Its pilot used 90, and new runs accept `RBF_WRITER_MAX_TOKENS`. The direct checks here use the locally trained transformer.

| Lensed decoder, one seed | Clipped training targets | Outputs longer than 40 | Median output | Longest output | Held-out token F1 |
|---|---:|---:|---:|---:|---:|
| 40 tokens | 87 | 0 | 13.5 | 40 | 0.292 |
| 256 tokens | 0 | 32 | 13 | 210 | 0.298 |

The larger budget removes target truncation on this corpus. Most generations still end early. With 404 reference definitions and one matched seed this establishes capacity and a small observed lexical change. It does not establish faithful long-document reconstruction. [Trained 256-token checkpoint](decoder-256.pt) · [Length measurements](decoder-budget.json) · [Paired generated texts](decoder-budget-outputs.jsonl)

## Replay

Use Node.js, NumPy, SciPy and CPU PyTorch. The two acquisition commands and chart scoring use CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN. Run from the repository root. The first command validates the pinned Schema.org source and writes the input bank to the specified work directory. The second acquisition embeds the 256-token decoder outputs in field order after checking their term IDs.

```sh
work=/tmp/q12-input
out=/tmp/q12-results
tools=tools/rbf-field
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
node "$tools/full-circle.mjs" "$work"
python "$tools/full_circle.py" "$work" "$out"
python "$tools/decoder-budget.py" "$work" "$out"
node "$tools/full-circle.mjs" "$work" "$out"
python "$tools/returned-sphere.py" "$work" "$out"
python "$tools/decoder-charts.py" "$work" "$out"
node "$tools/decoder-chart-score.mjs" "$work" "$out"
```

Individual-input decoding uses `node tools/rbf-field/decode-one.mjs CHECKPOINT < embedding.json`. Use the calibrated landmark order in that checkpoint for `--profile`. [Verified source catalog](../../citations/README.md)
