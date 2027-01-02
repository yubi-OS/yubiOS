# Independent Q47 receiver replay

[Protocol](../../papers/data/rbf-field/nearest/PROTOCOL.md) · [Report](../../papers/data/rbf-field/nearest/REPORT.md) · [Dataflow](../../papers/data/rbf-field/DATAFLOW.md#nearest) · [Mathematics](../../papers/data/rbf-field/MATH.md#nearest)

Use the [Q45 environment](Q45.md) from the repository root, with assertions enabled. No network is needed for either replay.

## Public counts

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
d=papers/data/rbf-field/nearest
(cd "$d" && sha256sum -c SHA256SUMS)
python "$t/test_nearest.py"
python "$t/nearest_replay.py"
python "$t/nearest_audit.py"
python "$t/nearest_compare.py"
```

The historical recount uses the 36 primary Q47 blocks, excluding transfer. The public fresh audit reconstructs the exact texts, checks the issued requests against authored evidence, maps each receiver's local answer to a global directed event and recomputes all counts and block intervals. This path trusts the numerical predictions, packet sizes and vector bindings.

## Full numerical check

```bash
python tools/rbf-field/nearest_replay.py \
  --original /path/to/ssm-q47-inputs.zip \
  --fresh /path/to/ssm-nearest-inputs.zip
```

Each argument is optional. The original ZIP independently recomputes the nearest passive decisions by distance and checks them against the historical ledger. The fresh ZIP contains only the 216 new float32 matrices and four historical reference files. The script regenerates the text lists, verifies SHA-256 digests, fits the unchanged reference heads from the original frames, reruns the paid simulation and all isolated receivers, and checks the saved JSON artifacts byte for byte in a temporary directory. The additional bank-voice control runs after the primary join. A new encoder call would be a separate experiment.

## Record layout

- Each block has 12 unordered events. Direction t has event index floor(t/2) and reversal t XOR 1. Each of ten visible events has four adjacent keys in forward active, forward passive, reverse active, reverse passive order. The shuffled local event order differs by block.
- The 72 returned statements per block are independently shuffled. Reconstruct token 3t+g with nearest_data.block, where g indexes short passive, short active and clause passive. The 96 contextual queries use active then passive, then reverse active and reverse passive, repeated across contexts. Each matrix follows the row order of its generated text list.
- predictions.json stores [nearest, native, two-frame] local directed answers in message order and the minimum nearest cosine gap to another direction in the block. A reader receives no local-to-global ID map. requests.json stores [input row, requested direction, reply, EV02 bytes] for each charged attempt. A zero byte count means no verified packet.
- results.json records blockCounts as [nearest correct, same wrong, recovered, joint hits broken]. Each exception contains [block, truth ID, authored triple, nearest, native, two-frame, paid repetitions]. Indices start at zero. Each tuple is part of a synthetic fixture.
- bank_control.json contains [correct, same-wrong recoveries, jointly correct cases broken, passive keys selected] for the original bank and each voice restriction. The two signed answers and their full bank stay fixed. Restricting keys is a secondary sensitivity check.

The supplementary comparison resamples Q47 and validation blocks independently, checks both counts against the public records, then calculates fresh minus original differences. It runs separately from the vector replay.

Fresh input archive SHA-256 is `b4e2880b67052c0a571df09ad02b6a9a18d12cee4e2fabce7390bda3cd053152`.
