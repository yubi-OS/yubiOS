# Question 11. Does the powered lens improve text decoding?

## Paired experiment

Freeze the question 10 bank and the direct prefix decoder before scoring. Feed exactly the same live Cloudflare BGE-M3 vectors to both arms. Native uses the unit embedding. Lensed uses the powered sphere with its pole and dilation fitted on the 404 references. Each arm fits its own 48-dimensional reference PCA and scales each coordinate by its reference standard deviation. Train the same four-prefix-token decoder from scratch in both arms for 50 epochs, using paired seeds 34210, 34211 and 34212, identical reference texts, token weights, auxiliary loss recipe and minibatch ordering. No family label or term ID enters generation. The calibration of the PCA and the semantic training target follow the representation in each arm.

The primary endpoint is lensed minus native cosine between the generated definition and its gold definition, measured in the original BGE-M3 space. Score all 254 held-out definitions. Average the three paired seed differences for each term before estimating a 95% percentile interval by resampling terms (10,000 draws, seed 34211). Report the first 32 pilot terms and the other 222 separately, the three seed results and token overlap. A positive interval supports an advantage on this corpus and decoder. An interval spanning zero leaves the direction unresolved. Training seeds and related terms from the same ontology limit generalization. The hosted writer and the 64-landmark compression are outside this direct full-input comparison.

## Replay

From the repository root, install CPU PyTorch and NumPy in the Python environment. Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN for Workers AI, then run the following command with Node.js. It refetches the pinned Schema.org CSV, validates its digest, fits both decoders for each seed, embeds the generated strings and writes the per-term readings and summary to the chosen directory.

```sh
node tools/rbf-field/decoder-ablation.mjs /tmp/decoder-ablation-results
```
