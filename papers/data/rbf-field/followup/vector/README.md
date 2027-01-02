# OMN-273 · What can a bare vector recover?

[Pre-fit plan](PLAN.md) · [Input commitments](lock.json) · [Training and feedback vectors](embeddings.npz) · [Fitted arrays](fit.npz) · [Choices and signed differences](choices.npz) · [Recount](scores.json)

**Disjoint downstream fitting succeeded. A strict training-only reader had zero possible complete answers among the 18 held-out events.** The 320 training keys contain no held-out names or predicate families. On forced cosine retrieval all 18 incorrect choices survived readback. Applying the inventory screen withheld all 18. This is a closed-inventory experiment. No impossibility claim for open decoders follows.

A separate diagnostic supplied all 36 previously constructed candidate vectors at once. The best frozen control, cosine, delivered 17 of 18. The fitted field penalty cost three facts without repairing one. Retain Q65e.

| Split | Ridge sender-first bit | Strict complete targets available | Supplied cosine, correct direct and faithful return | Supplied ridge, correct direct | Supplied ridge, faithful correct return |
|---|---:|---:|---:|---:|---:|
| Test | 4/8 | 0/8 | 8/8 | 7/8 | 6/8 |
| Preservation | 3/5 | 0/5 | 5/5 | 5/5 | 5/5 |
| Replication | 1/5 | 0/5 | 4/5 | 3/5 | 3/5 |
| Total | 8/18 | 0/18 | 17/18 | 15/18 | 14/18 |

The permutation control returned 14/18 from 17 correct selections on the supplied bank. No policy received an accidental correction. The frozen screen threshold was 0.711079. Peak input cosines spanned 0.44657–0.55788 under strict retrieval and 0.91586–0.96823 under supplied retrieval. The latter condition includes pairs derived from these sources. Separation here cannot establish a reliable general vocabulary detector.

The anonymous probe tests whether the first mention was the sender. The training majority got 5/18 and the permuted probe got 6/18. Always answering sender first would get 13/18 on this panel. Both the majority and the learned probe got all 18 affirmative, singular bits right. The absence of negative and plural examples prevents any general polarity or quantity claim.

### Why did the fitted penalty lose three facts?

This post-score analysis holds keys and decisions fixed. For each changed choice, compare the correct key to its participant reversal. A positive excess penalty means the learned score penalized the correct key more. In all three cases the sender-position term alone exceeded the cosine lead. The other two terms together fell below the lead. [Regression test](../../../../../tools/rbf-field/tests/test_followup_vector.py)

| Correct transfer | Stage | Correct cosine lead | Excess order penalty | Reverse lead after all penalties |
|---|---|---:|---:|---:|
| Kari to Gudmund | Selection | 0.004868 | 0.009177 | 0.004761 |
| President Lincoln to General McClellan | Selection | 0.018283 | 0.025565 | 0.008494 |
| King Olaf to Harek | Readback | 0.003644 | 0.003744 | 0.000761 |

Judging similarity by agreement about mention order can reward a reversed event. The result concerns this particular learned position feature and score weight. It does not establish which alternative would improve a fresh sample.

## What entered each process?

[OMN-250](../../q66d/isolation/README.md) contributed its immutable five-way registration. Its structural reader had access to the source. In this follow-up only the [custodian](../../../../../tools/rbf-field/followup_vector.py) handles text, labels and record IDs. A [numeric worker](../../../../../tools/rbf-field/followup_vector_worker.py) runs each fit, first pass and return in an empty temporary directory with isolated Python imports. The worker receives typed arrays, hashes what it consumes, and makes an independent decision for each vector. This allows inspection of the implementation. It provides no operating system sandbox or proof of the external encoder's training history.

All ten partition pairs passed the inherited checks for contributor, entity, unordered pair, predicate, construction, edit family, cluster, normalized text and ID. The 26 inherited stage names describe permissions. Their common downstream training dependency here is exactly the registered 320 rows. They do not imply 26 separate models. The single calibration row was excluded from fitting, thresholding and evaluation. Function words and some nouns can recur. Held-out materials and prior results were public before this study. The 18 targeted excerpts have machine labels and just one conservative dependency group per split. They cannot support a significance test or independent human confirmation.

| Operation | Data the numeric worker uses |
|---|---|
| Encoding and normalization | Existing or newly captured Cloudflare BGE-M3 CLS, 1,024 coordinates per observation. Normalize each row alone. Pretraining exposure and possible version drift are unknown. |
| Fit and inventory screen | Development vectors, training-only signs and a training-only dyad index. A centered ridge model predicts three anonymous bits. A second fit randomly permutes only the training targets. The switch uses the lowest nearest-neighbor cosine across distinct training dyads. |
| Strict acquisition | Exhaustive search over the 320 training vectors. Every downstream fit and every offered key is disjoint from the held-out groups. No inherited SSM vocabulary, checkpoint or calibration decision. |
| Supplied acquisition | A separate diagnostic over all 36 [previous candidate vectors](../../q66d/isolation/cloud/returns.json) in SHA-256 byte order. These are the prior source reader's outputs and candidate reversals. Identities overlap the target panel. This measures selection conditional on supplied coverage. |
| Selection | Same keys for cosine, the learned score and its permuted control. The latter two subtract 0.1 times the squared distance between predicted field vectors from the cosine. Ties go to the first key. Compare forced retrieval and the optional minimum-cosine screen. |
| Return | Decode the chosen caption, prepend `For the record: ` and read its separately captured embedding. A new process receives only the new vectors, unchanged bank and parameters. Reapply the screen to that vector. The fixed wording perturbation measures local stability only. |

## Offline verification

The [plan](https://github.com/yubi-OS/yubiOS/commit/2323537318c673f8f505ab290c1f849b6f94eb06) preceded the [input and worker lock](https://github.com/yubi-OS/yubiOS/commit/4d614e0bf1d536f142752955ccd0cd74b9579608). The [fit and decisions](https://github.com/yubi-OS/yubiOS/commit/5311f4f3e1781bc6c3095f07b9e34690cc7bf1db) preceded the recount. The replay worker subsequently replaced two `dict()` calls with dictionary literals. The custodian pins this revision separately and preserves the original lock. Replaying the change reproduced each fitted and prediction array byte for byte locally. The portable check allows numerical differences up to absolute and relative tolerances of 1e-9. Index and boolean checks are exact.

Use the [pinned Python dependencies](../../../../../.github/lean/requirements-research.txt). From the repository root run

```sh
set -eu
d=papers/data/rbf-field/followup/vector
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python -B tools/rbf-field/followup_vector.py verify
python -B -m pytest -q tools/rbf-field/tests/test_followup_vector.py
```

The new Cloudflare captures comprise 320 [training strings](../../q66d/isolation/manifest.json) in manifest order, 320 prefixed versions of those same strings and 36 prefixed prior candidates in their original file order. Each raw float32 stream was tested for byte-identical restoration before packing into a compressed float16 array. Load `embeddings.npz` with `allow_pickle=False`, cast each array to little-endian `<f4` and compare its bytes to `streams.*.float32_sha256`. The two other streams are the 18 original [queries](../../q66d/isolation/cloud/queries.f32) and 36 [candidate keys](../../q66d/isolation/cloud/returns.f32). Reissuing embedding requests would measure service drift.

The [fit receipt](fit.json) and [read logs](choices.json) bind numeric packets to the parameters and prediction arrays. `choices.npz` stores arrays prefixed with `strict_` or `supplied_`, then `direct_` or `return_`. Rows follow the evaluation IDs in the lock. For the return arrays use the position of the sender's selected index in the bank's sorted `used` array. Each policy's `choice` is a zero-based bank index, in cosine, ridge and permuted order. Each `cosine_delta` and `score_delta` is candidate minus selected value in bank order. Add `peak` to the cosine policy's differences to reconstruct all cosines. The `eligible` flag controls abstention. The three `probes` rows hold the training majority, ridge and permuted predictions in sender-first, affirmative, singular order. Nonnegative values predict the positive bit.
