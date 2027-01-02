# S1 · What reaches a bare-vector reader?

The [BGE-M3 paper](https://arxiv.org/abs/2402.03216) describes dense, sparse and multi-vector retrieval. We tested the [Workers AI REST route](https://developers.cloudflare.com/workers-ai/models/bge-m3/) used here. The [request texts, fields, output shape and every pairwise distance](encoder-probe.json) can be inspected without exposing raw vectors.

The default request returned a dense CLS array of shape 9 × 1,024 and the keys `data`, `meta`, `pooling`, `response` and `shape`. The response field was null. There were no token embeddings, token identifiers or sparse vocabulary weights to attach to an SSM packet. Three smaller requests on the first four texts also agreed on all six shared distances. This measures one served interface and configuration. Other encoders and deployments require their own check.

| Comparison with text 0 | Changed property | 1 − cosine |
| --- | --- | ---: |
| 1 | Exchange participants | 0.018695 |
| 2 | Exchange count and day, same numbers | 0.008148 |
| 3 | Use forwarded instead of sent | 0.006504 |
| 4 | Change count only | 0.027298 |
| 5 | Change day only | 0.023196 |
| 6 | Deny the event | 0.105323 |

Swapping the same two numbers disturbed this vector less than changing either number alone. Texts 7 and 8 also swap the asserted predicate with a proposed predicate. Their distance is 0.017714. These are individual contrasts. They do not measure population accuracy or prove that a reader can recover the bindings.

To repeat, POST the `texts` array under `text` in a JSON object to the route recorded in the receipt. Use the default pooling. For each pair take one minus the dot product divided by the square root of the product of the squared norms. Preserve input order. Record model and pooling on every run, since a hosted deployment may change. Do not label a proxy derived from visible words as native sparse output. A lexical or token comparison needs a separate, richer-input arm and a fresh matched evaluation. The default codec is unchanged.
