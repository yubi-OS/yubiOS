# Question 11. Does the powered lens improve text decoding?

## Result

The powered lens gave the direct decoder a small positive mean gain. On all 254 held-out definitions the mean source-to-generation cosine rose from 0.66633 to 0.67307. The paired gain was +0.00673, with a 95% term-bootstrap interval of −0.00018 to +0.01360. This falls short of the prespecified criterion for a decoding advantage. The 222 terms outside the pilot gave almost the same point estimate.

| Held-out terms | Native cosine | Lensed cosine | Paired gain | 95% interval for gain |
|---|---:|---:|---:|---:|
| All 254 | 0.66633 | 0.67307 | +0.00673 | −0.00018 to +0.01360 |
| Original pilot, 32 | 0.68430 | 0.69032 | +0.00601 | −0.01473 to +0.02706 |
| Remaining 222 | 0.66374 | 0.67058 | +0.00684 | −0.00044 to +0.01434 |

Across all terms, mean semantic gain was positive for each paired seed (+0.00459, +0.01373, +0.00187). Averaged across seeds, 138 of 254 terms improved. Token F1 rose from 0.29873 to 0.30710, a gain of +0.00837 (95% interval −0.00141 to +0.01846). Each term contributes once to the interval after averaging the three paired seed differences. The interval is conditional on these seeds and gives each term equal weight. Related definitions can share language and ontology ancestry.

Both arms used the same fresh 658-vector input bank. The lens dilation fitted on the reference vectors was 2.42421. All 1,524 generated definitions were scored, with 1,310 distinct output strings embedded through Cloudflare. The first seed's fresh lensed fit reproduced 8 of the earlier pilot's 32 generated strings verbatim. The comparison above uses the two freshly trained arms throughout. Question 10's published checkpoint remains the artifact for replaying the earlier texts.

Question 9 measures pattern resolution and label retention. Question 11 measures whether that representation helps a fixed-capacity text decoder reconstruct source meaning. The present measurements leave the benefit to this decoder unresolved. The 64-reading decoder and hosted outline writer would each require a separate paired comparison.

[Aggregate scores, seed differences and provenance](decoder-ablation-summary.json) · [Every paired generation and score, grouped by term](decoder-ablation-scores.jsonl)

## Paired experiment

Freeze the question 10 bank and the direct prefix decoder before scoring. Feed exactly the same live Cloudflare BGE-M3 vectors to both arms. Native uses the unit embedding. Lensed uses the powered sphere with its pole and dilation fitted on the 404 references. Each arm fits its own 48-dimensional reference PCA and scales each coordinate by its reference standard deviation. Train the same four-prefix-token decoder from scratch in both arms for 50 epochs, using paired seeds 34210, 34211 and 34212, identical reference texts, token weights, auxiliary loss recipe and minibatch ordering. No family label or term ID enters generation. The calibration of the PCA and the semantic training target follow the representation in each arm.

The primary endpoint is lensed minus native cosine between the generated definition and its gold definition, measured in the original BGE-M3 space. Score all 254 held-out definitions. Average the three paired seed differences for each term before estimating a 95% percentile interval by resampling terms (10,000 draws, seed 34211). Report the first 32 pilot terms and the other 222 separately, the three seed results and token overlap. A positive interval supports an advantage on this corpus and decoder. An interval spanning zero leaves the direction unresolved. Training seeds and related terms from the same ontology limit generalization. The hosted writer and the 64-landmark compression are outside this direct full-input comparison.

## Replay

From the repository root, install CPU PyTorch and NumPy in the Python environment. Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN for Workers AI, then run the following command with Node.js. It refetches the pinned Schema.org CSV, validates its digest, fits both decoders for each seed, embeds the generated strings and writes the per-term readings and summary to the chosen directory.

```sh
node tools/rbf-field/decoder-ablation.mjs /tmp/decoder-ablation-results
```
