# Question 10 · Can embedding readings generate a definition?

## Frozen experiment

Use question 9's 404 references for training and the 254 field definitions for evaluation. Only reference text constructs the tokenizer, token weights and topic targets. Project the full reference-fitted lensed vector into continuous prefix tokens of a small causal transformer trained to predict the next reference token. Add training heads for root family, definition length and content vocabulary. Generate from a start token with no term, family label, source text, neighbour or index at inference. Run the same trained decoder with permuted field vectors as a conditioning control.

In a second path, predict ordered content words for the opening, middle and closing thirds with a supervised linear projection from the embedding trained on references alone. Give only that outline to a hosted Cloudflare language model to realize it as text. Evaluate the first 32 field rows in frozen source order for all paths. Use fresh Cloudflare BGE-M3 embeddings of generated text to score paired cosine, alongside token overlap, rare content-word recall and length. Include shuffled-conditioning controls. These are pilot semantic and lexical endpoints. No exact reconstruction guarantee follows from cosine. Model training is local; inference services are Workers AI.

Before training, a supplementary input was added to connect directly to question 9. Decode from only the 64 ordered lensed-landmark responses using the same trained transformer. Recover dot products from log responses, project the minimum-norm residual about the reference mean into the decoder PCs, then generate tokens. The 64 landmarks are recalibrated on this run. Historical profile values require their original calibrated frame.

## Architecture and reproduction

A reference-fitted ambient lens maps each unit embedding to the powered sphere. A reference PCA fit reduces it to 48 standardized coordinates. A learned projection produces four width-48 prefix tokens. A two-layer, four-head causal transformer starts with those tokens and a fixed start symbol, then emits at most 40 tokens. The auxiliary losses predict root family, log length and content-word presence. Rare alphanumeric targets get extra weight. Expected token frequencies also predict reference embedding coordinates through a fixed linear surrogate, supplying a differentiable cosine loss during teacher forcing. Final cosine is measured independently by Workers AI on the generated strings.

The compressed path recovers landmark dot products as 1 + log(k)/(2γ), then uses a pseudoinverse to recover the observable part of the vector about the reference mean. The unobserved component is filled with its reference prior. The outline path uses ridge regression to predict IDF-weighted words in each third of the reference definitions. The hosted Llama writer sees only three distinct hints from each third. Source text, term IDs, reference examples and family labels never enter its prompt.

From the repository root, use Python with PyTorch and NumPy, and Node.js. Direct inference works offline. Add `--profile` for a 64-value JSON array from this checkpoint's landmark order and bandwidth, or `--realize` to send the predicted outline to Workers AI. Fresh training and outline realization read CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN from the environment.

```sh
model=papers/data/rbf-field/decoder-checkpoint.pt
node tools/rbf-field/decode-one.mjs "$model" < embedding.json
node tools/rbf-field/decode-one.mjs "$model" --profile --realize < readings.json
node tools/rbf-field/decoder-run.mjs /tmp/new-decoder.pt /tmp/new-evaluation.json
```

The checkpoint includes the learned weights, vocabulary, lens/PCA parameters, and landmark IDs, bandwidth and projection for profile decoding. It contains no table of source definitions. Training may still memorize sentences. The test reports exact training-string matches after token normalization to quantify this. Source definitions come from [Schema.org 30.1](SOURCES.md), licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
