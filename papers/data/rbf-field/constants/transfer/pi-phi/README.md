# Equation audit · pi_phi.md

[Scope and input digest](SCOPE.md) · [Findings](../../../DATAFLOW.md#pi-phi) · [Derivations and sources](../../../MATH.md#pi-phi) · [Original transfer tests](../README.md)

The numbering below follows the 24 standalone displays in the supplied note. This replay applies each family to the measurements it can inform. The encoder is frozen. None of the experiments modifies a model default or turns a learned decision into a verified fact.

| Display | Equation | Implementation and check |
|---|---|---|
| 1 | Effective information | [Cuts](cuts.json) and [channels](stages.json) use a uniform input prior and Bayes inversion on reachable states. |
| 2 | KL divergence | [Historical supports](support.json) compare each joint law with the product of its marginals. The forward divergence equals the entropy increase. |
| 3 | Past repertoire vs partition | [Cuts](cuts.json) reconstruct the product of normalized block posteriors, including nonuniform output channels. |
| 4 | Earlier partition normalization | Four proper partitions and the total-partition convention. Select by normalized cost, report raw loss. |
| 5 | Intrinsic information | Maximize the state-specific pointwise information separately for cause and effect. The cause probability in the log is forward. |
| 6 | Minimum of cause and effect | Search 22 distinct directed cuts, including cuts that leave the transition unchanged. |
| 7 | Effect loss | Use the positive part of the log ratio for the selected effect, with an analogous cause check. The measured system is a finite map. |
| 8 | Cosine | [Geometry](geometry.json) scores native vectors against 16 normalized references. |
| 9 | Angular distance | Measure both potential receipt embeddings in angle units divided by pi. |
| 10 | Angular similarity | Check individual key order and pooled sender decisions separately. |
| 11 | Scalar Gaussian | Use a one-dimensional log density at the chord length with fixed variance. |
| 12 | Multivariate Gaussian | Compare shared isotropic, mixture and regularized full-covariance readouts. |
| 13 | GELU | Compare exact and tanh versions on standardized cosines. Check the top choice, lower order and pooled decisions. |
| 14 | Zipf rank law | [Corpus](corpus.json) fits the exponent on each text inventory. |
| 15 | Finite rank normalization | Sum over observed types. Measure the in-sample cross entropy on the declared grid. |
| 16 | Basel sum | Bound the exponent-two remainder for the finite vocabulary. The limiting sum is a benchmark. |
| 17 | Zipf–Mandelbrot | Compare eight rank shifts with the unshifted case. |
| 18 | Heaps growth | Track twelve prefixes in panel order under name permutations. |
| 19 | Shannon entropy | Measure unigrams, posterior states, joint interpretation and weighted event grouping. |
| 20 | Perplexity | Check equality in bits and nats. Measure effective partition counts on a weighted cycle. |
| 21 | Mutual information | [Stages](stages.json) pair each S0–S15 sign with the intended sender. Also measure dependence of grouping and answer. |
| 22 | Pointwise mutual information | Reconstruct adjacent-token MI from observed cells and check reversal by token permutation. |
| 23 | Skip-gram optimum | Test independent cell optima with unigram and powered negative-sampling noise. No word2vec model fitted. |
| 24 | Logistic sigmoid | Check the expected gradient of the skip-gram discrimination objective and changes in pooled geometric scores. |

## Reproduce the results

Use the environment described in the [transfer replay](../README.md) from the repository root.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/ssm.py pi-phi
python -B tools/rbf-field/ssm.py pi-phi --raw "$raw" --source "$note"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q tools/rbf-field/test_ssm_pi_*.py
```

The first command regenerates the cut controls, corpus diagnostics, historical streams and graph enumeration, then checks agreement between published aggregates. For the second command set `raw` to the unpacked private transfer archive and `note` to the original pi_phi.md. The optional source check verifies the exact file digest and display count. The numerical replay uses the archived 4,840 Cloudflare CLS embeddings and recomputes the geometry, stage measurements, calibration and triple interventions. No network access is needed for either command.

## Reading the results

- [Cuts](cuts.json) keys are three-bit states. Earlier loss and directional loss use different partition families and objectives. The directional result only describes the specified finite system.
- [Support](support.json) omits empty supports from probability means and includes their count. Each nonempty historical table has equal weight. The cycle enumerates matchings independently.
- [Corpus](corpus.json) compares each original with two renderings. Reversal changes every sender while preserving both names. Tokens can repeat.
- [Geometry](geometry.json) reports both mention counts and distinct paired wordings. The reader sees one query. The pair is available only for measurement.
- [Stages](stages.json) reports bits per observation or per triple as specified in MATH.md. For each triple, `roles` counts correct individual senders across all eight interventions and `exact` counts correct three-sender outputs. `nonzero` counts triples with positive mean directional loss above 1e-10. `calibration` contains additional two-fold estimates within each registry. The experimental calibration needs other pairs in the same receipt format. Each authored registry draws those from a single journal. The two-fold test assumes a known inventory for routing. The additional fixed-reference test excludes the first pair by digest per registry, then uses the same offset on every remaining query for that registry. `foreign_registry` pools all the other registries in that panel. `one_other_pair_expected` sums the exact probability of success for each distinct query pair when the offset uses one uniformly chosen different pair from its registry.

### Apply the single-reference readout

With tools/rbf-field on the Python path, supply the frozen 16 keys in the order used by ssm_cross_panel.keys and a separate pair of receipt embeddings, one for each sender in the same registry. Use the same encoder and dimensionality throughout. The score is the mean cosine contrast minus the balanced reference midpoint. A negative score proposes the second sender. This optional readout does not verify an event.

```python
from ssm_pi_stages import fixed_receiver

score = fixed_receiver(key_vectors, reference_receipts)
sender = int(score(query_vector) < 0)
```
