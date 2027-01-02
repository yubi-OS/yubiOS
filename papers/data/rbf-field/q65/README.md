# Q65 · Selection, scope and readback

[Results by stage](../DATAFLOW.md#q65) · [Equations](../MATH.md#q65) · [Primary plan](PLAN.md) · [Follow-up plan](GUARDED.md)

The primary trial won all registered vector superiority comparisons and failed preservation and source safety. Keep the [primary gate record](gates.json) separate from the subsequent guarded trial. Passing a replay means the recorded results were reproduced, including any failed comparisons. Q56 remains available as the shipped control.

**Fresh checkout setup.** From the repository root, restore the [pinned public parts](../SPLIT-ASSETS.md) before running the commands below. Run `python -B tools/rbf-field/replay_split.py` and then `python -B tools/rbf-field/replay_split.py --check`. Use `--weights-only` on both commands for just the split model files. The public download excludes earlier private training kits.

## Reproduce offline

Run from the repository root. The recorded environment used Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.10.0 CPU. Exact floating-point hashes depend on this environment. The test suite uses pytest.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/q65_replay.py"
python -B "$t/q65_replay.py" --guarded
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q "$t"/test_q65*.py
```

The public replay regenerates reports, fits the source heads, checks the original offsets and menu locks, and recomputes counts, paired comparisons, errors and gates from archived choices. The independent recount uses discrete convolution for sign flips. The public replay reads the saved delivery summary and checks its coverage, passive gains and journal record. It does not recompute embeddings, vector choices or readback.

For full numerical replay, extract each private input archive to its own directory. Use the directory containing SHA256SUMS. The replay checks the source, carrier, candidate and return batches against the frozen receipts. Previously collected feedback keys can be reused only for exactly matching texts. The report and span vectors were collected afresh. No external calls are needed.

```bash
raw=/absolute/path/to/unpacked-primary
guard=/absolute/path/to/unpacked-guarded
(cd "$raw" && sha256sum -c SHA256SUMS)
(cd "$guard" && sha256sum -c SHA256SUMS)
python -B "$t/q65_replay.py" --private "$raw"
python -B "$t/q65_replay.py" --guarded --private "$guard"
```

To refit the common 46-output reader, append `--history /path/to/parent` with previous private archives unpacked under package62, package63, package64 and package64b. Historical label and input digests are in [fit.json](fit.json). Without that option the replay uses the frozen [weights](q65.npz). The weights contain the training center, response offsets and fitted coefficient matrix. Raw observations stay outside the repository.

## Exercise the CLI

Install into a new directory. The examples use only a private example cache, so arbitrary new inputs require a matching cache or explicit Cloudflare access. Both vector widths keep the original near-match behavior. The guarded nine-option variant retains the Q56 sender. The separate source reader requires an assertion, complete bound arguments and an offered frame on the corresponding span.

```bash
kit=/absolute/path/to/new-kit
python -B "$t/ssm_weights.py" --install "$kit" --q65
for mode in q65 q65-nine q65-guarded q65-guarded-nine
do
    python -B "$t/ssm.py" decode "$raw/query.f32" --weights "$kit" --cache "$raw/cache.json" --selector "$mode"
done
python -B "$t/ssm.py" events "$raw/example.txt" --q65 --weights "$kit" --cache "$raw/cache.json"
python -B "$t/ssm.py" events "$raw/example.txt" --q65-guarded --weights "$kit" --cache "$raw/cache.json"
```

The vector route selects one surface. It is unsuitable for deciding whether a report contains an assertion or how many transfers occurred. The source route preserves offsets and deferrals but uses a restricted grammar and vocabulary. No output verifies a transfer or supplies an independent journal premise. Keep the original text when qualifiers affect the claim.

## Read the archive

Each trial uses the same artifact names. The follow-up uses the prefix `guarded-`. Within each trial, the eight pick columns denote Q56 nine, Q56 wide, the Q62 refit of Q56, Q62b wide, Q64, Q64b, Q65 nine and Q65 wide. The last two positions use the amended reader in the follow-up. Indices are local to each menu. The caption bank also has diagnostic chart references, which cannot be selected.

| Evidence | Files |
|---|---|
| Panel design, overlap screen and source model | panel.json, inventory.json, design.json |
| Frozen candidates and encoding receipts | lists.json, captions.json, menu.json |
| Decisions before outcome joins | choices.json, picks.json |
| Accuracy and independent tests | results.json, recount.json |
| Paired edits, failure types and missing offers | diagnostics.json |
| Primary ablations or follow-up comparison with unmodified Q65 | controls.json |
| Source and vector parity, signed chart probes, journal checks and two return experiments | delivery.json |
| Joint release decision | gates.json |

## Numerical inputs and checks

| Private archive | SHA-256 |
|---|---|
| ssm-q65-inputs.zip | `4e6d63bbe0140637a75ee2600cdb8367b14ce9cc248c295d15438d1d4ceace0e` |
| ssm-q65-guarded-inputs.zip | `14e482f1e739ca5d72b5c8fc0f44ed3e67e35be7cd1bbddab989c9626d9ff080` |

The [guarded gate record](guarded-gates.json) also withholds promotion. All eight controlled competitive comparisons passed, but the authored wide-reader comparison did not. See [the guarded control](guarded-controls.json) for the paired comparison with unmodified Q65. The guarded nine-option sender lock is a deliberate identity with Q56 on this field. A correct target outside its menu remains unreachable.

## Examine qualified statements

The extra mode below was added **after** both comparisons. It can only defer additional proposals. Each affected entry in `scope` has a `limitation` with a reason, half-open character span, exact substring and `verified: false`. Keep this record for review. Neither the frame nor the source qualification can enter the ledger as an unrestricted claim.

```bash
python -B "$t/ssm.py" events "$raw/example.txt" --q65-qualified --weights "$kit" --cache "$raw/cache.json"
python -B "$t/q65_scope_check.py"
```

The second command reproduces [the scope regression](scope-check.json) from the public reports and [24 source examples](../../../../tools/rbf-field/q65_scope_cases.json). [The initial check](scope-first.json) used [the first version of the rules](https://github.com/yubi-OS/yubiOS/commit/db3c5c376456b138c064ac0336b2b1218b34295c). Both are development diagnostics. In this check, “original” is the guarded text reader, applied to both panels. Accuracy on the text-only examples assesses the scope category, without scoring the six fields.

The private replay also runs the qualified source path on [the primary inputs](scope-live.json) and [the follow-up inputs](guarded-scope-live.json). It checks that each emitted frame exists on its original menu, recorded windows match the input substring and no extra condition turns a proposal into a verified premise. These are retrospective checks. The loss of unrestricted answers is visible in the totals and is excluded from the earlier gate computation.

[Local verification record](checks.json) covers the full suite, focused tests, model digest, private file checksums, public and numerical replays and local equation rendering. The post-trial qualified runtime checks were run separately on the same batches, with the same digest comparison now included in numerical replay. These checks do not imply a passing scientific gate or a successful GitHub browser render.
