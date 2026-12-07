# Question 10 · Can embedding readings generate a definition?

## Held-out result

The direct decoder retained the most source-specific information on the 32 scored Schema.org definitions. A 64-value RBF reading still carried enough information to generate text closer to its own definition than to the cyclic control on average. All three paths missed the exact source wording on all 32 cases. Each generation record includes its original ontology path, coarse and fine lensed pattern names and reference-voted family in `q9_readout`. This joins the question 9 catalogue by held-out term after generation and scoring. All 32 source paths were retained. The inherited pattern vote agreed with the source family for 22/32. This measures the existing pattern vote, independently of the words the decoder generated.

| Decoder input and output | Matched cosine | Wrong-input cosine | Token F1 | Ordered token F1 | Mean identifier recall | Outputs matching a training definition |
|---|---:|---:|---:|---:|---:|---:|
| Full embedding → prefix → text | 0.670 | 0.480 | 0.327 | 0.315 | 0.188 | 9/32 |
| 64 lensed RBF readings → prefix → text | 0.598 | 0.477 | 0.227 | 0.208 | 0.063 | 3/32 |
| Full embedding → ordered hints → hosted writer | 0.595 | 0.483 | 0.186 | 0.134 | 0.000 | 0/32 |

These are per-definition means. Sixteen definitions contain a CamelCase identifier or acronym eligible for the identifier measure. Training-copy counts ignore case and punctuation. Wrong-input cosine pairs each definition with the next vector's generated output. This single fixed shift is a descriptive control. It supplies no significance threshold. The full-vector and profile paths share a lens and a decoder, so their comparison measures the cost of using the 64 readings. It does not estimate a benefit of lensing over native embeddings.

For **RadioSeries**, the direct decoder reproduced the broadcast-definition structure but changed *radio* to *TV*. For **Volcano**, it generated “a waterfall, like niagara.” The outline writer often interpreted its instructions as the subject of the definition. Seventeen of its 32 outputs contained *prediction*, *predictions*, *forecast* or *forecasts*. Fluency, cosine and correct ontology identity are separate outcomes here. The training topic head supplies supervision. This experiment does not establish generated-text family accuracy or recovery of long-document section order.

[All generations, predicted outline groups, gold text hashes and metrics](live-decoder.json) · [Trained checkpoint](decoder-checkpoint.pt) · [Source-index and label experiment](READOUT.md)

## Frozen experiment

Use question 9's 404 references for training and the 254 field definitions for evaluation. Only reference text constructs the tokenizer, token weights and topic targets. Project the full reference-fitted lensed vector into continuous prefix tokens of a small causal transformer trained to predict the next reference token. Add training heads for root family, definition length and content vocabulary. Generate from a start token with no term, family label, source text, neighbour or index at inference. Pair each source with the output generated from the next held-out vector, wrapping at row 32, as a wrong-input control.

In a second path, predict ordered content words for the opening, middle and closing thirds with a supervised linear projection from the embedding trained on references alone. Give only that outline to a hosted Cloudflare language model to realize it as text. Evaluate the first 32 field rows in frozen source order for all paths. Use fresh Cloudflare BGE-M3 embeddings of generated text to score paired cosine, alongside token overlap, rare content-word recall and length. Use the same cyclic shift for all three paths. These are pilot semantic and lexical endpoints. No exact reconstruction guarantee follows from cosine. Model training is local; inference services are Workers AI.

Before training, a supplementary input was added to connect directly to question 9. Decode from only the 64 ordered lensed-landmark responses using the same trained transformer. Recover dot products from log responses, project the minimum-norm residual about the reference mean into the decoder PCs, then generate tokens. The 64 landmarks are recalibrated on this run. Historical profile values require their original calibrated frame.

## Architecture and reproduction

A reference-fitted ambient lens maps each unit embedding to the powered sphere. A reference PCA fit reduces it to 48 standardized coordinates. A learned projection produces four width-48 prefix tokens. A two-layer, four-head causal transformer starts with those tokens and a fixed start symbol, then emits at most 40 tokens. The auxiliary losses predict root family, log length and content-word presence. Rare alphanumeric targets get extra weight. Expected token frequencies also predict reference embedding coordinates through a fixed linear surrogate, supplying a differentiable cosine loss during teacher forcing. Final cosine is measured independently by Workers AI on the generated strings.

The compressed path recovers landmark dot products as 1 + log(k)/(2γ), then uses a pseudoinverse to recover the observable part of the vector about the reference mean. The unobserved component is filled with its reference prior. The outline path uses ridge regression to predict IDF-weighted words in each third of the reference definitions. The hosted Llama writer sees only three distinct hints from each third. Source text, term IDs, reference examples and family labels never enter its prompt.

From the repository root, use Python with PyTorch and NumPy, and Node.js. Direct inference works offline. Add `--profile` for a numeric profile envelope carrying this checkpoint’s SHA-256, ordered landmark terms, bandwidth, 64 readings and payload checksum, or `--realize` to send the predicted outline to Workers AI. Fresh training and outline realization read CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN from the environment.

```sh
model=papers/data/rbf-field/decoder-checkpoint.pt
node tools/rbf-field/decode-one.mjs "$model" < embedding.json
node tools/rbf-field/decode-one.mjs "$model" --profile --realize < readings.json
node tools/rbf-field/decoder-run.mjs /tmp/new-decoder.pt /tmp/new-evaluation.json
```

The checkpoint includes the learned weights, vocabulary, lens/PCA parameters, and landmark IDs, bandwidth and projection for profile decoding. It contains no table of source definitions. Training may still memorize sentences. The test reports exact training-string matches after token normalization to quantify this. Source definitions come from [Schema.org 30.1](SOURCES.md), licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

### Replay a measured profile

The [example profile](decoder-example-profile.json) contains the checkpoint-bound envelope with 64 numeric readings for the held-out MedicalEvidenceLevel definition, in checkpoint landmark order. From the repository root, this command reproduces the `compressed` text for that row. It needs neither a source index nor Cloudflare credentials.

```sh
node tools/rbf-field/decode-one.mjs papers/data/rbf-field/decoder-checkpoint.pt --profile \
  < papers/data/rbf-field/decoder-example-profile.json
```

The profile was checked by independently re-embedding the source and the 64 public landmark definitions with BGE-M3, then recomputing the powered-sphere kernel. A separate fresh full-vector decode reproduced the same row's direct text and all three keyword groups. Both checks used the published checkpoint. Its SHA-256 is `994a41786ee224beb508ae80796cfd52276e56b0638ef7779f5c7aec27a3a91f`.

The [native-versus-lensed decoder comparison](DECODER-ABLATION.md) evaluates the direct path on all 254 held-out terms with three paired seeds.

The published Q10 checkpoint and tables use 40 tokens. For an exact budget replay of the training recipe, pass `40` as the third argument to `decoder-run.mjs` and set `RBF_WRITER_MAX_TOKENS=90`. The new training default is 256. [Q12 token coverage and measured output lengths](FULL-CIRCLE.md)

### Export numeric readings for a named Q9 term

The published catalogue describes membership in Q9. To measure one of its terms in the decoder’s calibration, unpack the Q13 source bank and supply a newly fitted checkpoint with stored landmark vectors. The exporter verifies the archived vector and row hashes, then checks the term’s cleaned definition against Q9. Only its vector enters the numeric calculation. The consumer verifies the checkpoint, landmark order, bandwidth and payload checksum before generating tokens. The checksum detects accidental edits. The checkpoint and receipt must come from a trusted source.

```sh
data=papers/data/rbf-field
unzip -o "$data/width/bge-m3-bank.zip" -d /tmp/q13-bank
python tools/rbf-field/q9-profile.py "$data/live-schema-readout.json" /tmp/q13-bank \
  /tmp/new-decoder.pt MedicalEvidenceLevel > /tmp/profile.json
node tools/rbf-field/decode-one.mjs /tmp/new-decoder.pt --profile < /tmp/profile.json
```

For an arbitrary BGE-M3 embedding, use `python tools/rbf-field/decoder.py export-profile /tmp/new-decoder.pt < embedding.json`. Older checkpoints can decode a bound numeric envelope. New exports require a checkpoint with stored landmark coordinates. The originally measured Q10 vector is preserved inside the example envelope. Anonymous arrays do not identify a calibration.
