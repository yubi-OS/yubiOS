# Replay the integrated revision

Run from the repository root. Use Node 24, Python 3.12, NumPy, SciPy and CPU PyTorch. The optional frozen-model runs also use transformers 4.57.3, sentencepiece and the local google/flan-t5-small tokenizer, configs and model.safetensors (SHA-256 495fa51e204676f1a857a9fc13c4c89f3f5ba9f480b898cebca02add25e6d749). Pin BLAS, OMP and MKL thread counts to one for comparisons.

```sh
t=tools/rbf-field
d=papers/data/rbf-field
python $t/replay_assets.py
python $t/replay_assets.py --check
node --test $t/review.test.mjs
for suite in width-receipt decoder-profile formation transport integration
do
  python $t/test-$suite.py || exit 1
done
for study in ontology_open evidence_policy critical_modes codec_bench
do
  python $t/$study.py || exit 1
done
python $t/paired_training.py seeds work/seeds
python $t/seed_receipts.py work/seeds
python $t/paired_training.py blind work/flan
```

The asset manifest pins the pre-migration GitHub snapshot. Supply --archive PATH for offline replay. Use --pack PATH for a portable archive. The loader accepts only manifested names and checks content before writing. Legacy results retain their own local hashes. Regeneration of integration JSON replaces only the corresponding output files. Start with an empty seeds folder for fresh fits.

## Encode a matrix and recover it in another process

```sh
python $t/vector_codec.py encode $d/repair/vectors.f32 work/titles.rbf
python $t/vector_codec.py decode work/titles.rbf work/restored.f32
cmp $d/repair/vectors.f32 work/restored.f32
python $t/vector_codec.py fit work/reference.f32 work/model.xz --labels work/reference-labels.txt
python $t/vector_codec.py encode work/query.f32 work/query.rbf --mode task --precision 32 --model work/model.xz
python $t/vector_codec.py decode work/query.rbf work/query-decoded.f32 --model work/model.xz
```

Matrices are headerless little-endian rows of 1024 float32 values unless --width is set. Use one label per reference row. Supply unit rows for trained modes. Use --mode grid for exact 16-bit-fraction grid recovery. Share the fitted model once and keep its cost in any cold-start comparison. The default float mode has no model dependency. Output paths must be new.

## Additional inputs

Use a new work directory. Download [WordNet](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip) to work/wordnet.zip and the [UD English EWT test split](https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/r2.16/en_ewt-ud-test.conllu) to work/ewt. Observe the source licenses. The scripts pin both files and retain EWT sentence IDs for attribution. The external test adapts English dependency frames and substitutes roster names. Regenerate work/onto.json with ontoBank from sources.mjs on the original Onto-Explorer page. Use the pinned Schema.org 30.1 types CSV for the full parent graph, with local names and all subClassOf entries in integration/parents.json.

The following bank commands send public texts and generated hypotheses to Workers AI. Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN outside the repository. The independent receiver uses a separate 768-coordinate model. An --existing check inspects local inputs without calling the service. Model drift can change embeddings.

```sh
python $t/glosses.py prepare work
python $t/external_readers.py prepare work
python $t/review_bank.py work/{onto,word,external,independent}.json
python $t/glosses.py score work
python $t/external_readers.py register work
python $t/external_readers.py score work
python $t/subword_bridge.py work/flan work fit
for k in 0 1 2 3
do
  python $t/subword_bridge.py work/flan work "$k" || exit 1
  python $t/review_bank.py work/bridge"$k".json || exit 1
done
python $t/subword_bridge.py work/flan work score
```

For the measured lexical scale run, follow the next section. The optional full generative fit takes --corpus work/glosses after embedding the shards. Use a separate scratch directory for each checkpoint and beam history. The trainer validates 50,000–500,000 distinct dense CLS pairs and excludes exact Schema.org texts. A neighboring training definition supplies a noisy previous hypothesis. Only caller-supplied sparse and token outputs activate the optional inputs. The model can copy approved spans verbatim. Claims in generated prose still require checking.

See [scope](../../papers/data/rbf-field/integration/PLAN.md) and [mathematical assumptions](../../papers/data/rbf-field/MATH.md).

## Reproduce the frozen comparisons

Use Bash. The reference environment used torch 2.8.0+cpu, numpy 2.3.5 and scipy 1.17.0. For the reference-only fit, generate work/bridge.pt and the pilot histories as above. Run the paired fits in a new seed directory. Seeds 34211 and 34212 save local AdamW, RNG and weight state at epoch 1 and every five epochs. Restart with the same command only for the same dataset and code. The sparse loss skips the vocabulary projection on padding, keeping the supervised cross-entropy and bag objective. Test loss and gradients against padded dense computation. Small numerical differences can change decoding ties. No training cache belongs in git.

For reproducibility, save the original Schema.org CSV as work/schema.csv from schemaCsv in sources.mjs. Save the original Onto-Explorer page as work/onto.html. Run the following after preparing the pinned inputs. Preserve the original Onto-Explorer JSON when verifying an earlier run.

```sh
node "$t/register.mjs" work/onto.html > work/onto.json
python "$t/accumulated.py"
python "$t/voice_control.py" prepare work
python "$t/review_bank.py" work/voice.json
python "$t/voice_control.py" score work
python "$t/verified_packet.py" evaluate work
python "$t/review_bank.py" work/glosses/*.txt
python "$t/lexical_pretrain.py" work/flan work/glosses work/scaled
cp work/scaled/progress.json "$d/integration/pretraining.json"
for arm in base scaled
do
  for step in 0 1 2 3
  do
    python "$t/bridge_panel.py" work "$arm" "$step" || exit 1
    python "$t/review_bank.py" work/series-"$arm"/return"$step".json || exit 1
  done
  python "$t/bridge_panel.py" work "$arm" score
done
python "$t/review_bank.py" --existing work/{onto,word,external,independent,bridge0,bridge1,bridge2,bridge3}.json > "$d/integration/banks.json"
python "$t/integration_sources.py" work
python "$t/integration_audit.py"
```

The measured scaled run uses lexical_pretrain.py. It aligns both initial and tangent-correction memories with frozen mean token embeddings by bidirectional contrastive loss across 50 shards, then fits generation on 404 reference definitions. The separate --corpus option runs the more expensive generative loss on every pair. This alternative was not used for the reported scale result. The actual preparation used the Cloudflare connector and checked that half-precision transfer restored the values exactly when used. The regeneration script writes the returned values as little-endian float32 directly. Compare hashes before interpreting discrepancies. Model service updates can prevent byte-for-byte regeneration.

## Transmit verified facts

Use one original finite, nonzero 1,024-value float32 row per packet. A caller supplies a source string and the SHA-256 of those exact bytes as vector_sha256. Use a string identifier and an integer value, or actor, verb and patient, or the Q40 concepts, two templates and a verified index. A null index abstains. Only trusted upstream records should be marked verified. An integrity digest can detect corruption or a mismatched row. It cannot authenticate the source or establish that a fact is true.

```sh
python "$t/verified_packet.py" pack work/row.f32 --evidence work/evidence.json --out work/row.ev
python "$t/verified_packet.py" read work/row.ev --out work/copy.f32
cmp work/row.f32 work/copy.f32
```

With no evidence the packet still round-trips the vector and returns a null statement. Keep unconstrained model prose separate from the returned statement. The role guard uses the independent receiver for a controlled cosine-conflict test with a known incumbent.
