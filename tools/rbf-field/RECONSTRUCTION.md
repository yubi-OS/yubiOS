# Semantic reconstruction and decision replay

The goal is to retain what the input supports. Use one little-endian float32 row from the BGE-M3 CLS bank, width 1,024. The reader checks width, finiteness and nonzero norm. Raw vectors do not carry provider IDs. The caller must establish encoder provenance. The default reader never sends input across the network.

## Run the reader

From a hydrated checkout with the Python dependencies in [INTEGRATION](INTEGRATION.md), try this local example. Save one compatible row as query.f32. Supply a real evidence source for actual use.

```sh
t=tools/rbf-field
d=papers/data/rbf-field
o=$d/reconstruction
python "$t/replay_assets.py" --check
python "$t/read_semantics.py" query.f32
python "$t/read_semantics.py" query.f32 --evidence claims.json
python "$t/semantic_packet.py" pack query.f32 --evidence claims.json --output event.ev
python "$t/read_semantics.py" event.ev
python "$t/semantic_packet.py" read event.ev --output restored.f32
cmp query.f32 restored.f32
```

Use the vector_sha256 field from the first call. Only use facts obtained from a trusted record for that row. A digest verifies association with bytes. It cannot establish authorship or truth. The following illustrates the schema with fictional data.

```json
{
  "vector_sha256": "<digest from the first call>",
  "source": "example-ledger",
  "claims": [
    {"event":"audit-1","actor":"Jo Li","verb":"hired","patient":"Dev","negative":false},
    {"variable":"A","value":97,"unit":"m"},
    {"variable":"B","value":101,"unit":"m"}
  ]
}
```

Event and variable IDs are case-sensitive. Use explicit past-tense verbs with negation in the boolean only. EV02 renders sorted, deduplicated events and integer measurements. It compares exactly two like-unit variables. Empty evidence abstains. A contradictory binding under one ID, an unrecognized claim or a mismatched digest fails the request. Separate IDs denote separate facts. No unit conversion, event coreference, cross-source reconciliation or free-form validation is attempted. RBF1 float and historical EV01 packets are readable too.

To inspect generated suggestions, supply a receipt-matched adapter and the pinned base files. The decoder may hallucinate. It never replaces a supplied statement. Without evidence the result retains `abstained=true` even if the diagnostic list is nonempty.

```sh
python "$t/read_semantics.py" query.f32 --work work --experimental work/ordered/34245/correct.pt
```

## Public offline checks

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
(cd "$o" && sha256sum -c SHA256SUMS)
python "$t/test-reconstruction.py"
python "$t/reconstruction_audit.py"
node "$t/penalized.mjs" > /tmp/rbf-penalty.json
cmp /tmp/rbf-penalty.json "$o/penalty.json"
```

## Refit and re-embed

Use [the input instructions](INTEGRATION.md) to prepare work/flan, wordnet.zip, ewt, onto, word, external, the 50 gloss shards and the three earlier seed result files in work/seeds. Use Python 3.12.16, PyTorch 2.8.0 CPU, transformers 4.57.3, sentencepiece 0.2.3, NumPy 2.3.5 and SciPy 1.17.0 for this run. Verify all pinned inputs. The external trainer deliberately rejects changed shard hashes. A live encoder can drift. A new version needs its own manifest and separate study. Run from an empty work/ordered for a new fit. Intermediate .resume files include optimizer state. Keep each run separate.

Only review_bank.py below calls Cloudflare. It uses the environment described in INTEGRATION.md. Only send the public or authorized texts. The study transported losslessly representable float16 responses back into float32 and verified them, batching up to 80 rows per request. The standalone helper batches by 40 and saves float32 directly. With saved responses, skip the corresponding network steps and run review_bank.py --existing instead. Check text and vector digests before reuse.

```sh
r=work/ordered
python "$t/ordered_data.py" work
python "$t/semantic_trials.py" work prepare
python "$t/review_bank.py" work/{additional,challenge,numbers}.json
python "$t/ordered_train.py" work "$r" --threads 5
python "$t/ordered_reader.py" work "$r" draft
python "$t/review_bank.py" "$r/draft.json"
for seed in 34245 34246 34247
do
  python "$t/ordered_reader.py" work "$r" tune --seed "$seed" --threads 4 || exit 1
done
python "$t/ordered_score.py" work "$r" previous
python "$t/ordered_reader.py" work "$r" field --step 0 --threads 4
python "$t/review_bank.py" "$r/34245/correct0.json"
for arm in external 34245/adapt 34246/correct 34247/correct
do
  python "$t/ordered_score.py" work "$r" compact "$arm" || exit 1
done
for k in 1 2 3
do
  python "$t/ordered_score.py" work "$r" feedback "$k" || exit 1
  python "$t/review_bank.py" "$r/34245/feedback$k.json" || exit 1
done
python "$t/reconstruction_compare.py" work prepare
python "$t/review_bank.py" work/direct.json
python "$t/reconstruction_compare.py" work blind work
mkdir -p work/report
p=work/report
python "$t/reconstruction_compare.py" work "$p/compare.json"
python "$t/semantic_trials.py" work "$p/trials.json"
python "$t/ordered_score.py" work "$r" score "$p"
python "$t/semantic_gate.py" "$p"
python "$t/semantic_patch.py" work "$p/patch.json"
python "$t/semantic_patch.py" work "$p/return-patch.json" --feedback
python "$t/semantic_controls.py" work "$p/semantic.json"
python "$t/paired_controls.py" "$p/paired.json"
python "$t/window_controls.py" work "$p/window.json"
python "$t/channel_checks.py" work "$p/channel.json"
python "$t/geometry_audit.py" work "$p/geometry.json"
python "$t/large_dag.py" work "$p/dag.json"
```

The local replay compares numeric outcomes, candidate rows, hash receipts and the selection history. Model serialization, runtime, kernels and new service responses can differ. Never treat an empty human grading file as evidence. A reviewer receives grading.json without key.json. The 24 cards are reused and require independent validation before any generalization.

## Replay the optional adapter archive

With the separate run archive extracted to a clean checkout, run `python tools/rbf-field/replay_reconstruction.py work` after restoring the reference assets. This verifies the adapters, input receipts and selected texts against the public manifest and checks per-row geometric monotonicity. It needs neither the transformer base weights nor a new network call. The archive includes derived hypotheses and weights, so keep it separate from source control. The recorded primary correction steps use one CPU thread for the first step and four for subsequent steps. Generation can differ slightly on other software or hardware.

The graph transfer control needs wordnet.zip and the original gloss shards only. Its candidate set is fixed by a hash partition of unambiguous synsets. The held-out edges are never features. The broad graph and language training corpora overlap, so the graph control uses raw CLS only.
