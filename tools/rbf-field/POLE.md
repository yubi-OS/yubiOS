# Q21 · Stop a review when unanswered fields cannot change it

The Q20 command now emits a `certificate` in each review row. It uses the original reference-mean lens and the original four probes. The optional all-ones embedding chart is restricted to the study.

## Replay offline

From the repository or extracted bundle, with Python 3.10+, NumPy, SciPy and Node 20+ installed, use a new output directory.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/pole_study.py --out replay21
python tools/rbf-field/pole_occupancy.py > replay21/occupancy.json
python tools/rbf-field/check-pole.py
```

Open `replay21/audit.html` in a browser. The default record, N008, changes to the correct class after three checks. Try N002 for a decision fixed to the wrong class. The sphere shows the complete retrospective presence profile of a nested record. It is separate from the partial-answer review.

`results.json` includes S7 geometry, classification and costs. In `sign_controls` each triple is correct count, changed question sets and changed predictions versus the mean. `readings.json` includes original directional traces in both banks. Each path step contains lower bound, upper bound and next question or null. Nested records include S7 chord changes in the order of `papers/data/rbf-field/pole/prompts.json`. A null step in the S7 array means the property was already present. `occupancy.json` is the exploratory ranking diagnostic.

## Use on new observations

1. Follow [Q20](DIRECTION.md) to create `ask20` from a text or a 1,024-coordinate BGE-M3 CLS vector. Text requires Cloudflare credentials. A vector works offline. Keep labels out of the decision process.
2. Use an empty JSON object `{}` as `replies.json` to start. Run the command below with a new output folder each time.
3. Read `certificate.next_question` in `round0/review.json`. For this record check the exact group from `ask20/field-rules.json`. Use true for any listed direct key present, false for a verified absence and null for unknown. For instance, if publication was requested, `{"catalog-1":{"publication":true}}` reports a positive. Retain previous answers on later rounds. Never convert an unavailable field into false.
4. Stop when `certificate.candidate` is populated. If a requested field is unavailable, another unresolved panel field may be supplied. Leave unresolved cases for review. The original `review_candidate` still requires complete replies. With partial replies read the bounds, since `post` includes only observed contributions.

```sh
python tools/rbf-field/direction.py --apply ask20 --replies replies.json --out round0
```

`side` is 0 for the original leader A and 1 for B. `remaining_weight` is the width of the possible score range. A certificate guarantees the panel decision under all missing binary answers. It is neither a probability nor an instruction to apply a label automatically. The guarantee expires if the record, weights, pair, or panel changes.

[Q21 findings and derivation](../../papers/data/rbf-field/pole/REPORT.md) · [Plan](../../papers/data/rbf-field/pole/PLAN.md) · [Question index](../../papers/data/rbf-field/QUESTION-AUDIT.md)

The portable package contains the Q21 replay and its dependencies. For the full paper tree and repository-relative links see [PR #342](https://github.com/yubi-OS/yubiOS/pull/342). Archived embeddings are sufficient for every Q21 test.
