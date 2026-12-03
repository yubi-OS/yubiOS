# Question 10 · Can embedding readings generate a definition?

## Frozen experiment

Use question 9's 404 references for training and the 254 field definitions for evaluation. Only reference text constructs the tokenizer, token weights and topic targets. Project the full reference-fitted lensed vector into continuous prefix tokens of a small causal transformer trained to predict the next reference token. Add training heads for root family, definition length and content vocabulary. Generate from a start token with no term, family label, source text, neighbour or index at inference. Run the same trained decoder with permuted field vectors as a conditioning control.

In a second path, predict ordered content words for the opening, middle and closing thirds with a supervised linear projection from the embedding trained on references alone. Give only that outline to a hosted Cloudflare language model to realize it as text. Evaluate the first 32 field rows in frozen source order for all paths. Use fresh Cloudflare BGE-M3 embeddings of generated text to score paired cosine, alongside token overlap, rare content-word recall and length. Include shuffled-conditioning controls. These are pilot semantic and lexical endpoints. No exact reconstruction guarantee follows from cosine. Model training is local; inference services are Workers AI.

Before training, a supplementary input was added to connect directly to question 9. Decode from only the 64 ordered lensed-landmark responses using the same trained transformer. Recover dot products from log responses, project the minimum-norm residual about the reference mean into the decoder PCs, then generate tokens. The 64 landmarks are recalibrated on this run. Historical profile values require their original calibrated frame.
