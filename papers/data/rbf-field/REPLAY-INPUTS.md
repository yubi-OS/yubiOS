# Restore the SSM numerical inputs

[OMN-250 · Disjoint fit and returned facts](q66d/isolation/README.md) · [OMN-259 · Independent validation intake](q66d/intake/README.md)

[Recovery audit and failed trials](recovery-audit/README.md) · [Before Q47](recovery-audit/early/README.md) · [Additional coefficients](recovery-audit/weights/README.md) · [Receiver follow-up](recovery-audit/return/README.md)

[Restorer](../../../tools/rbf-field/restore_inputs.py) · [Q66 parts](REPLAY-PARTS.sha256) · [Q66 ZIP hashes](REPLAY-KITS.sha256) · [Q65e inputs and split weights](SPLIT-ASSETS.md) · [Q66d extension](q66d/REPLAY.md)

The Q65e through Q66d numerical comparisons can run from recorded vectors and local models. A scalar recount starts with the recorded decisions. A numerical replay recomputes those decisions and tests whether the saved scores, margins and readbacks agree. Neither constitutes an independent validation sample.

## Restore and check

Use Bash at the repository root with Python 3.12 and the [research environment](../../../.github/lean/requirements-research.txt). Prepare the pinned assets once. These two commands can fetch missing historical files. For a disconnected machine follow the [mirror instructions](SPLIT-ASSETS.md) first.

```bash
python -B tools/rbf-field/replay_assets.py
python -B tools/rbf-field/replay_split.py
```

The remaining steps operate offline. Start with a new scratch directory and keep the same shell for the study-specific commands. Allow at least 1 GiB of free space for the restored kits, temporary archive and model installation. Separate numerical experiments consume additional scratch space.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
t=tools/rbf-field
f=papers/data/rbf-field
q="$f/q66"
b="$f/q66b"
c="$f/q66c"
j="$c/trial"
scratch=$(mktemp -d)
base="$scratch/inputs"
weights="$scratch/weights"
python -B "$t/replay_split.py" --check
python -B "$t/restore_inputs.py" "$base"
python -B "$t/restore_inputs.py" "$base" --check
python -B "$t/ssm_weights.py" --install "$weights"
kit="$PWD/$b/kit.sha256"
(cd "$weights" && sha256sum -c "$kit")
e="$base/primary"
undated="$base/undated"
original="$base/original"
prior="$base/prior"
pilot="$base/pilot"
```

The restorer verifies each part in numerical order, the assembled ZIP and the member digests. It then rereads the restored files. A new installation appears only after all seven kits pass. Existing nonempty destinations and `--check` are read-only. A damaged or incomplete installation fails verification. Use a new directory to recover. Keep each fit's generated files in a separate copy as shown in the study guides.

## Select a replay

| Directory | ZIP | Parts | File hashes | Study |
| --- | --- | ---: | ---: | --- |
| `primary/` | `ssm-q65e-inputs.zip` | 9 | 172 | [Q65e primary](q65e/README.md) |
| `undated/` | `ssm-q65e-undated.zip` | 8 | 139 | [Q65e preservation](q65e/README.md) |
| `original/` | `ssm-q66-inputs.zip` | 5 | 27 | [Q66 switch and return](q66/README.md#numerical-replay) · [files](q66/inputs.sha256) |
| `probe/` | `ssm-q66b-probe-inputs.zip` | 2 | 4 | [Q66b day probe](q66b/PLAN.md#replay-the-development-checks) · [files](q66b/inputs.sha256) |
| `prior/` | `ssm-q66b-inputs.zip` | 15 | 16 | [Q66b trial](q66b/README.md#numerical-replay) · [files](q66b/numerical.sha256) |
| `pilot/` | `ssm-q66c-inputs.zip` | 3 | 6 | [Q66c pilot](q66c/README.md#numerical-replay) · [files](q66c/numerical.sha256) |
| `trial/` | `ssm-q66c-trial-inputs.zip` | 25 | 10 | [Q66c event-specific candidates](q66c/trial/README.md#numerical-replay) · [files](q66c/trial/inputs.sha256) |

Q65e uses the [original ZIP checksums](q65e/inputs/SHA256SUMS) and each ZIP's internal `SHA256SUMS`. The five later kits use the [50 parts](replay-inputs/) in this branch. For an independent part check run `(cd papers/data/rbf-field/replay-inputs && sha256sum -c ../REPLAY-PARTS.sha256)`. Historical archive notes describe the distribution policy at acquisition time. They are preserved byte for byte. These research inputs are now published on PR 342.

The seven archives contain 304,542,513 bytes. The clean restoration checked 67 parts, seven archives and **374 file digests**. It restored 380 files totaling 514,059,510 bytes, including the two Q65e manifests and two pairs of auxiliary manifests and notes. The zero-length Q66 edit and paraphrase verb banks are intentional. Reuse follows exact archived keys.

## Extend through Q66d

```bash
python -B "$t/q66d_restore.py" "$base" --replay "$weights"
python -B "$t/q66d_restore.py" "$base" --check
```

The [Q66d extension](q66d/REPLAY.md) adds 20 files in three sibling directories. Its 6,942 recorded vectors, text orders and two per-report readback traces are sufficient with the earlier banks to regenerate both width and quantity experiments, the verb edits, receiver diagnostics and lexical comparisons. In the clean replay both ordered receipts matched byte for byte. The source-only comparisons have separate [span](q66d/SPAN.md) and [evidence](q66d/EVIDENCE.md) checks.

## Check the replay outputs

The [output manifest](REPLAY-OUTPUTS.sha256) identifies 56 files that reproduced byte for byte. They include nine Q66 outputs, six from the Q66b probe, 13 from Q66b, nine from the Q66c pilot and 19 from the Q66c trial, including the 209,235 ordered cosine differences. Run `sha256sum --strict -c papers/data/rbf-field/REPLAY-OUTPUTS.sha256` from the repository root to verify the reference copies. This checks the published files only. Follow the numerical commands in the linked study guides to regenerate the outputs and compare them.

The [OMN-250 comparison](q66d/partition/README.md#repeat) uses the restored inputs plus 51 new queries, 518 additional candidate keys and 78 feedback captions. It separates wrong answers from abstentions and compares all ordered differences through the return path. Its [manifest](q66d/partition/SHA256SUMS) covers the raw vectors and their text indexes.
