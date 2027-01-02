# OMN-263 · Optional lexical evidence in SSM1

**Keep this channel opt-in.** It added 38,112 bytes to 224 packets in each mode. The tested lexical score changed 22 dense-cosine choices without repairing any incorrect fact. Compact dense rounding changed one Q65e direction despite identical totals. All original source bytes survived.

## Wire contract

[The experimental codec](../../../../tools/rbf-field/q66d_lexical.py) wraps an ordinary SSM1 record. `pack(text, vector, compact=False, lexical=None)` returns byte-identical legacy output when no lexical data are supplied. `unpack` returns a triple of text, CLS vector and optional evidence. It also reads historical one-row 1,024-coordinate float32 RBF1 packets and printable armor, both with text and evidence absent. The original readers remain unchanged and reject the extended frame. There is no silent downgrade.

The little-endian header is `<4sBBIHHI`. Its fields in order are SSM1, mode byte 2 for lossless or 3 for compact, lexical version 1, embedded SSM1 byte length, two identity byte lengths and the number of occurrences. The body then carries these components in order.

1. A complete matching legacy SSM1 packet, with its source, CLS coordinates and integrity check. Its low mode bit must agree with the outer mode. The original BGE-M3 CLS assumption remains in force.
2. Producer model identity and tokenizer identity, each 1–128 restricted ASCII bytes. The caller must version both. Unknown versions of the wire format are rejected. Different identities cannot be compared.
3. Zero to 4,096 token occurrences in producer order. Each `<If` entry is an unsigned 32-bit vocabulary identifier and a finite, strictly positive binary32 weight. Repetitions remain in order. Callers supply already rounded weights. Compact mode quantizes only the inner dense vector. The outer frame exceeds the old 4,096-byte compact size.
4. A 32-byte SHA-256 digest over all preceding bytes. It detects accidental damage. It cannot establish truth, model provenance or that the source and evidence belong together.

An absent channel is different from a present producer that returned zero tokens. Both yield no lexical similarity. Invalid modes, lengths, inner packets, weights, identifiers or checksums fail closed. The old compressed-source limit remains in force.

## Controlled measurement

The endpoint supplied BGE-M3 CLS. For the lexical branch we made a local proxy from the exact text already available in SSM1. This adds source-derived evidence compared with a reader restricted to CLS. It is reproducible from source and provides **no measured result for learned BGE-M3 sparse output**. Never publish token identifiers, weights, raw vectors or packets. Token order, frequency and recognisable hashed words can reveal content.

For `local/sqrt-tf-v1` and `ascii-alnum-lower-sha256le32-v1`, take contiguous ASCII letters and digits from lowercased UTF-8 bytes. Interpret the first four SHA-256 bytes of each word as a little-endian unsigned ID. Reject a collision between distinct words within a report. Cross-document collisions remain possible. For a text of $n$ occurrences, assign each occurrence of word $w$ weight $1/\sqrt{n f_w}$ with frequency $f_w$. Sum by ID before computing lexical cosine. Aggregation discards order. An actor reversal using the same words can have unit lexical cosine.

The [fixed 224-row sample](RESIDUAL-PLAN.md) reuses 64 controls and 160 vocabulary probes. These exposed reports support an engineering comparison. For each report the benchmark alternates which packet type runs first, measures pack and unpack separately, and times proxy construction separately. The following medians are local microseconds per report. No promise of a throughput improvement follows from these timings.

| Mode | Total bytes | Median pack µs | Median unpack µs | Exact CLS / 224 | Exact lexical / 224 |
|---|---:|---:|---:|---:|---:|
| Legacy lossless | 563,957 | 907.3 | 238.7 | 224 | absent |
| Extended lossless | 602,069 | 905.2 | 266.8 | 224 | 224 |
| Legacy compact | 917,504 | 63.5 | 53.9 | 0 | absent |
| Extended compact | 955,616 | 89.6 | 78.7 | 0 | 224 |

Median proxy preparation cost 77.3 µs. Every extended packet returned the same dense bytes as its paired legacy packet in the same mode. The largest compact loss of cosine against the original query was $2.09\times10^{-9}$ rounded up. The largest absolute shift in a candidate cosine was $3.78\times10^{-6}$ rounded up.

## Effects on decisions

The comparison uses the original 29-candidate menus, with no generation changes. Eight missing routes remain failures. The exact-input Q65e selector reproduced all 216 routed choices and scored 95/224 complete facts. The compact replay scored 95/224 as well, with one different sender on a wrong fact. This change came from quantization. Carrying lexical metadata alone had zero effect. A separate experiment compared ordinary dense cosine against dense cosine plus 0.10 times lexical cosine. Both scored 96/224. All 22 changed frames were wrong both ways. All 64 controls were correct in every arm. These results do not justify changing the selector.

The numerical replay uses the authorized Q65e, Q66b and Q66c archives. Prior diagnostic and reference streams supplied extra cached keys. Cloudflare re-embedded nine missing candidate captions using CLS. Three menus showed drift from the historical centered cosine scores, up to 0.000178 rounded up. The resulting choices matched under all three selection policies. Every paired comparison uses the same restored candidate bank.

## Reproduction

Run the public tests from the repository root. The [aggregate receipt](lexical.json) and [scalar differences](lexical-differences.json) expose report indices and score deltas only. The latter includes compact versus original at the original Q65e choice, largest absolute menu and archive deltas, original cosine difference for the compact winner and dense and lexical differences for the fused winner versus the dense winner.

```sh
python -m pytest -q tools/rbf-field/test_q66d_lexical.py tools/rbf-field/test_ssm_codec.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/rbf-field/q66d_lexical_study.py "$PRIVATE" "$WEIGHTS"
```

Only the second command requires restricted inputs. Use the [residual study](RESIDUAL.md) layout with `primary`, `prior`, `trial` and `extension` directories and an [installed kit](../weights/README.md). Preserve the ordered private `extension/lexical.json` and matching `lexical.f32`. For a fresh private reconstruction, run the second command with `--prepare` before embedding the nine generated captions in order with the usual BGE-M3 CLS endpoint. Save little-endian float32 rows privately. Replaying checks the input fingerprint, counts and score differences. A new embedding run can drift and cannot stand in for an identical replay. Timings are descriptive and excluded from equality checks.
