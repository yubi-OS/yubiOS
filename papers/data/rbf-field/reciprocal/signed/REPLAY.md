# Replay the signed reciprocal reading

Run from the repository root with CPU PyTorch, NumPy, SciPy and openpyxl. The signed score requires no network. The archived Cloudflare responses bind the ordered text rows to their float32 bytes. Model and run receipts are stored beside the generated strings.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
data=papers/data/rbf-field
src="$data/reciprocal"
out=$(mktemp -d)
ck="$data/ratios-review/checkpoint"
(cd "$ck" && sha256sum -c SHA256SUMS)
cat "$ck"/q14-profile-ambient.pt.gz.[0-9][0-9] | gzip -dc > "$out/powered.pt"
python tools/rbf-field/signed-reciprocal.py "$out/powered.pt" "$out/scores.json"
python tools/rbf-field/signed-reciprocal.py "$out/powered.pt" "$out/historical-scores.json" --folder "$src" --historical
```

## Replay the two exact decoders on the recorded source vectors

The native checkpoint was fitted for this experiment. The numbered files under `signed/checkpoint/` contain one gzip stream in order. Verify the parts and concatenate them from the checkout. Verify its uncompressed SHA-256 against the model receipt before decoding. Replay both arms on the same recorded float32 probes and compare all generated strings, including the profile path.

```sh
(cd "$src/signed/checkpoint" && sha256sum -c SHA256SUMS)
cat "$src"/signed/checkpoint/native.pt.gz.[0-9][0-9] | gzip -dc > "$out/native.pt"
echo 'fd722e9779b7aaeb50c85299d45cf5c61454bb40b1799d0988aef6df464ea7ad  native.pt' | (cd "$out" && sha256sum -c -)
cp "$src/signed/source.f32" "$src/signed/source-receipt.json" "$out/"
for arm in native powered; do
  python tools/rbf-field/signed-decode.py "$arm" "$out/$arm.pt" --folder "$out"
  cmp "$src/signed/$arm-generations.json" "$out/$arm-generations.json"
done
```

## Run the whole experiment on a new acquisition

Reuse the variables above. Set the two Workers AI credentials used by the existing acquisition script, CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN. New batches can produce slightly different vectors. The fresh run in this PR used @cf/baai/bge-m3 through the Cloudflare connection. The historical control reads the original Q15 receipts.

```sh
cp "$src/input.json" "$out/input.json"
node tools/rbf-field/reciprocal-acquire.mjs source "$out"
python tools/rbf-field/signed-decode.py fit-native "$out/native.pt"
for arm in native powered; do
  python tools/rbf-field/signed-decode.py "$arm" "$out/$arm.pt" --folder "$out"
  mkdir -p "$out/$arm"
  cp "$out/$arm-generations.json" "$out/$arm/generations.json"
  node tools/rbf-field/reciprocal-acquire.mjs returned "$out/$arm"
  cp "$out/$arm/returned.f32" "$out/$arm-returned.f32"
  cp "$out/$arm/returned-receipt.json" "$out/$arm-returned-receipt.json"
done
python tools/rbf-field/signed-reciprocal.py "$out/powered.pt" "$out/new-scores.json" --folder "$out"
```

The native fit uses the Q13 training archive, the original Q14 training function, seed 34210, 50 epochs and 256 tokens. The powered arm uses the published Q14 checkpoint. Both use all 1,024 input channels and four width-48 prefix tokens. The indirect path uses each model's own calibrated 64 landmark readings. Every final readout uses either the native sphere or the same frozen Q14 powered chart. Keeping the chart fixed for both decoder arms allows a comparison of the returned text under identical geometry.

## Verification for this run

Both saved checkpoints regenerated all 28 strings byte for byte on the archived fresh inputs. Recomputing the 70 fresh signed readings with direct squared Euclidean distances and sums of Gaussian weights agreed with the log-sum-exp implementation to a maximum absolute difference of 4.56 × 10⁻¹⁴. The local workflow also reproduced the historical control, both exact swap-null distributions and the existing Q15 geometry and oracle checks.
