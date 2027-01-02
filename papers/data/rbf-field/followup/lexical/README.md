# OMN-274 · What carries unfamiliar names and predicates through readback?

[First plan](PLAN.md) · [Challenge](STRESS.md) · [Frozen reader](../../../../../tools/rbf-field/followup_lexical.py) · [Original scores](scores.json) · [Challenge scores](stress-scores.json) · [Coverage diagnostic](support.json)

**Giving both sides the same vocabulary was useful. Learned weight magnitudes did not improve the complete-fact total.** All 224 controlled choices survived an expanded second decode. Reversing grammatical order on a separate challenge exposed 14 errors in 32 item-passives. Silent substitution remained common outside the dictionary. Keep this reader experimental.

## What each arm receives

The historical [Q66d experiment](../../q66d/RESIDUAL.md) used Cloudflare BGE-M3 CLS. Its Q65e and Q66c starting choices each recovered 95/224 facts. One verb edit recovered 112. The fixed first-option receiver returned 84 in all three conditions. The earlier [lexical proxy](../../q66d/LEXICAL.md) operated after generation on a closed menu. None of those results changed.

This experiment acquires **additional evidence** locally with the [BAAI/bge-m3 checkpoint](https://huggingface.co/BAAI/bge-m3/tree/5617a9f61b028005a4858fdac845db406aefb181). It uses a normalized CLS direction for matching and real positive per-token weights from the frozen sparse linear head. See the [reference projection](https://bge-model.com/_modules/FlagEmbedding/finetune/embedder/encoder_only/m3/modeling.html) and [inference implementation](https://bge-model.com/_modules/FlagEmbedding/inference/embedder/encoder_only/m3.html). No downstream weights were fitted here. The [six file hashes](../../../../../tools/rbf-field/followup_lexical_model.py) pin the original external model and tokenizer. The upstream 2,271,145,830-byte dense checkpoint and 3,516-byte sparse projection are needed only to regenerate the saved features. Neither is an SSM-trained weight.

* **Pooled** uses the maximum positive activation for each non-special token ID. Each field value competes on its distinct token pieces, with length normalization. The control arms replace activations by ones on the same support or retain every non-special token ID with unit weight. The fixed 227-string dictionary includes the entire Q66c name and predicate lists by design. Values are available globally with no per-report whitelist. The top two distinct names generate both directions. The receiver sees just the re-encoded selection and its own dictionary. A surface word such as “offered” does not establish a completed transfer.
* **Ordered** joins positive token pieces in producer order. The complete-token control also includes zeros. The fixed grammar accepts a simple active clause with an optional register prefix. It receives spelling and position. **Typed** uses the same grammar directly on the source, then writes and checks the seven-field SSM/7 record with an unspecified day. Neither control is bare-vector recovery.
* The original **closed** Q55b first-option receiver gets the same selected local caption CLS, without lexical evidence. The expanded receiver regenerates both names and a verb from the caption features. This changes both information and reader capacity. The difference cannot be attributed solely to vocabulary. Every cached positive stream and dense vector went through lossless SSM1 with byte checks. Source text is discarded for pooled inference. Re-embedding an exact string reuses its encoding.

## First panel

The 64 plain queries coincide with the correct active captions. The other 160 are register-prefixed. All new vocabulary examples are affirmative. The original [reports and machine labels](../../q66c/trial/) were already known during design. Missing outputs stay in the denominator. [Ordered choices](choices.json) retain the caption lists, signed cosine differences from the maximum and both receiver decisions.

| Sender | Offered | Selected | Closed faithful | Matched faithful |
|---|---:|---:|---:|---:|
| Pooled, learned | 224 | 224 | 84 | 224 |
| Pooled, unit positive | 224 | 224 | 84 | 224 |
| Pooled, unit all | 224 | 224 | 84 | 224 |
| Positive sequence | 142 | 142 | 66 | 142 |
| Full sequence | 224 | 224 | 84 | 224 |
| Typed source | 224 | 224 | — | 224 |

The closed reader omitted three, substituted names in 93 and reversed the correct name pair in 17. Wrong predicates occurred in 65. These categories overlap. With the learned pooled sender, 128 gold frames lay outside the original six-verb, sixteen-name inventory. The expanded readback is a fixed-point test. Whenever the emitted active caption is regenerated, its cosine with itself is one. The same mechanism preserves wrong choices. An identical return does not independently verify a claim.

## Changed wording and missing vocabulary

The [second lock](stress.json) uses a different set of 160 strings after seeing the first results. The first three rows below use 16 fixed payloads with both sender directions and the same surface predicate. An exact pair requires both choices and both returns correct. The two absence controls are new relative to the declared dictionary. [Trace](stress-choices.json) · [Generator and checks](../../../../../tools/rbf-field/followup_lexical_stress.py)

| Pooled learned | Offered | Selected and faithful | Exact pairs | Omitted | Main failure |
|---|---:|---:|---:|---:|---|
| Active with time adverb | 32 | 32 | 16/16 | 0 | None |
| Item passive | 32 | 18 | 7/16 | 0 | 14 reversals |
| Recipient first | 32 | 31 | 15/16 | 0 | One reversal |
| Absent name | 0 | 0 | — | 5 | 27 incorrect names |
| Absent predicate | 0 | 0 | 0/16 | 2 | 30 incorrect predicates |

Pooled learned and both unit controls delivered 81/160. Weighting changed some incorrect substitutions. Every one of the 153 issued choices survived, including 72 wrong ones. The closed reader delivered zero correct facts. All challenge pairs have unfamiliar names for that reader. The ordered and typed routes delivered the 64 simple active absence controls, including surface forms outside the dictionary, and withheld the other 96 due to unsupported grammar. None of these tests establishes generalization to unrestricted text.

## Can a reader detect unsupported substitutions?

The [post-score diagnostic](../../../../../tools/rbf-field/followup_lexical_support.py) leaves all original choices unchanged. Withholding answers unless both names and the verb have **all** their isolated token pieces present at positive weight caught all 57 substitutions but withheld three correct original reports. Using full token support including zero-weight occurrences, and requiring coverage of the count, item and any “not” as well, retained all 224 original successes and all 96 in-dictionary challenge emissions. It withheld the 57 substitutions in addition to seven original omissions. Fifteen wrong directions survived. Full support costs extra information. Piece membership alone cannot prove spelling, role assignment or assertion. These diagnostics were designed after seeing failures and need independent validation.

## Offline replay and feature regeneration

Run from the repository root in the [CPU environment](../../../../../.github/lean/requirements-research.txt). The first cache contains 224 input embeddings and 352 additional distinct caption embeddings. The second adds 160 and 122 respectively. The pooled arms each charge two candidate positions per emitted row and two again per successful two-choice decode. Deduplication and exact-key reuse reduce actual calls. The local encoder processed 858 rows across the two runs. The first acquisition repeated byte for byte. No requests to an embedding service are needed to verify either study.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1
d=papers/data/rbf-field/followup/lexical
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python -B tools/rbf-field/followup_lexical.py
python -B tools/rbf-field/followup_lexical_stress.py
python -B tools/rbf-field/followup_lexical_support.py | cmp - "$d/support.json"
```

To regenerate, supply a local directory containing the six pinned files from the linked upstream revision. The program verifies file hashes before loading the two weight files with PyTorch's weights-only loader. CPU kernels may affect low bits. Compare the exact files before claiming a byte-identical result.

```bash
tmp=$(mktemp -d)
python -B tools/rbf-field/followup_lexical.py --acquire "$MODEL_DIR" --output "$tmp/inputs"
python -B tools/rbf-field/followup_lexical_stress.py --acquire "$MODEL_DIR" --output "$tmp/challenge"
diff -rq "$d/inputs" "$tmp/inputs"
diff -rq "$d/challenge" "$tmp/challenge"
```
