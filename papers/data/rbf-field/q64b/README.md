# Q64b · Predicate-local binding

[Dataflow](../DATAFLOW.md#q64b) · [Mathematics](../MATH.md#q64b) · [Registered comparison](PLAN.md) · [Supplementary checks](CONTROLS.md)

Q64b passed its single-vector comparison and failed two source criteria. Q56 stays the default. On the two competing-action panels Q64b recovered 275 and 240 complete facts out of 512, compared with 194 and 190 for shipped Q56. On 40 separately authored single assertions it recovered 21, compared with 14. The source reader recovered 56 of 80 authored reports, including 15 correct empty responses. It mistook one possibility for an assertion.

## Published polarity weights

[q64b-sign.json](q64b-sign.json) contains the 1,024 learned coefficients and intercept used in the original evaluation. The checkpoint was released after the experiment. Its SHA-256 matches the [original receipt](polarity.json). The training plan and controls record the original storage decision.

To use the checkpoint with an existing Q63 weights directory, set `weights` to that directory and run the following from the repository root. The Q64b replay kit already includes the same file.

```bash
checkpoint=papers/data/rbf-field/q64b/q64b-sign.json
printf '%s  %s\n' 'd4493f38e78e21a8c725f82a11b24ba0d595b6776ab3ce62e1d35fe6828cca90' "$checkpoint" | sha256sum -c - &&
  cp -n "$checkpoint" "${weights:?Set weights to the Q63 weights directory}/q64b-sign.json"
```

Pass that directory to [the SSM CLI](../../../../tools/rbf-field/ssm.py) with `--weights "$weights" --selector q64b`. The reader checks the file against the original receipt. The [public weight installer](../weights/README.md) now supplies the remaining checkpoints. Use its `--replay-layout` option for the frozen numerical replay. The raw observations and feedback cache stay private.

## Reproduce

Run at repository root with Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.10.0 CPU. Both replays run offline. The public path rebuilds the panel, scope, arguments, source decisions and stress challenge. It checks the archived menu and pick indices, scores them and independently recomputes the paired tests. It reads the archived vector selections. The private path additionally refits the sign model, regenerates the candidates from the original vectors, reruns the readers and controls, and checks the evidence and both readback paths.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B tools/rbf-field/q64b_replay.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -q tools/rbf-field/test_q64b*.py
```

Unpack the private ssm-q64b-inputs.zip archive for the second path. Its SHA-256 is `b840ca36d2dd3efd77bc35caa5629bc55394b4b39712fbe78bbef8e153c97d28`. Set raw to the directory containing SHA256SUMS. This archive contains the original and edited Q64 training observations, frozen checkpoints, fresh BGE-M3 CLS batches in little-endian float32 and a small offline example. Exact numerical hashes refer to the recorded environment.

```bash
raw=/absolute/path/to/unpacked
(cd "$raw" && sha256sum -c SHA256SUMS)
python -B tools/rbf-field/q64b_replay.py --private "$raw"
```

Expect `passed_replay=true`, `vector_pass=true`, `source_pass=false` and true for each replication. The separately written source-only stress challenge is outside these gates.

## Run the opt-in workflow

```bash
python -B tools/rbf-field/ssm.py decode "$raw/query.f32" --selector q64b --weights "$raw/weights" --cache "$raw/cache.json"
python -B tools/rbf-field/ssm.py events "$raw/example.txt" --q64b --weights "$raw/weights" --cache "$raw/cache.json"
```

The cache covers only these examples, selected by input order and availability. The vector route predicts one transfer. Its menu and selector come from Q64, with a separate target polarity prediction. The source route uses the original text to find multiple predicates, derive their frames and test membership on separate span menus. It exposes deferrals, source offsets and a passive sender readback. The independent direct-text comparator is `q64b_bind.infer(q64b_bind.fit(), text)`. Only records with asserted scope and a complete frame enter the combined path.

Treat every proposal as unverified. The closed vocabulary excludes new names and predicates. Temporal or manner restrictions may disappear in the six fields. A denial of a qualified event is insufficient to rule out the unrestricted event. Keep the source for review. Journal discovery still requires a separately supplied trusted inventory under [Q64’s evidence contract](../q64/README.md).

## Inspect the results

| Check | Artifacts |
|---|---|
| Evidence, training and scope | [Reports](inventory.json), [binding receipt](design.json), [polarity receipt](polarity.json), [authored cases](../../../../tools/rbf-field/q64b_prose.json) |
| Candidate lists | [Manifest](lists.json), [captions and diagnostic references](captions.json), [menus](menu.json) |
| Recorded selections | [Arm order](choices.json), [indices](picks.json), [fixed-menu Q64 neutral picks](matched.json), [two ablations](controls.json) |
| Scoring and mechanism | [Results](results.json), [paired recount](recount.json), [four-cell and training comparisons](analysis.json), [separate grammar challenge](stress.json) |
| Verification | [Transport and journal](delivery.json), [tests and replay](checks.json), [equation catalogue](equations.json) |

Menus are keyed by the SHA-256 of each UTF-8 observation. Entries are zero-based indices into the caption bank. Picks index each observation’s own menu. Shipped Q56 gets the first nine options. The other arms get 29. An empty menu represents routing away from transfers. The matched diagnostic holds the cue menu fixed and evaluates the neutral vector. The two control columns use original training only and augmented training without the paired penalty, respectively.
