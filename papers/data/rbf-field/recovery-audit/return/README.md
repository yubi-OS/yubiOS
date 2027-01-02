# Return verification recovered the verbs and repeated a sender error

[Plan frozen before scoring](https://github.com/yubi-OS/yubiOS/commit/6a25e73dffa3d903aeae548e94bcc6e63949e2de) · [Original failure](../../q66d/RESIDUAL.md) · [Receiver](../../../../../tools/rbf-field/return_recheck.py) · [Differences and matches](differences.json) · [Recount](results.json)

**The 56-verb receiver retained all 18 sender repairs. It failed the zero-loss requirement.** On the same 224 reports, it improved complete returns from 84 to 112 after the first sender edit. It fixed 29 first-option errors but lost one correct answer. The two senders below share the same reports. Eight reports never produced a transmission and count as failures throughout. Keep the original measurements and the Q65e default.

## How could an exact return lose a correct answer?

In [row 5255](../../q66d/residual-edits.json), the target verb was *show*. The sender replaced it with *exhibit* for a cosine gain of 0.0011940962. The six-verb reader returned *show* by coincidence. The verifier recovered *exhibit* from the transmitted vector. The words can be related, but the registered identity test requires the original predicate. The expanded receiver preserved 101 incorrect sender facts alongside the 112 correct ones.

## What changed at the receiver?

Q55b supplies a first caption from the transmitted vector alone. Hold its count, item, sign and unordered participants fixed. Generate both participant orders in active wording with either the six native verbs or all 56 frozen verbs. For each generated string, ask for its forward embedding. Use the corresponding frame only if exactly one available vector matches every byte of the query. Otherwise keep Q55b. Candidate generation gets no sender fields, report, labels, other observations or list of cached strings.

The forced residual control uses one extra verb when available. The one-key control requires exact equality for that same proposal. The native and expanded searches are separate alternatives to that proposal.

| Sender | Receiver | Correct / 224 | Repairs / losses vs first | Faithful to sender | Faithful but wrong | Exact hits | Positions missing / requested |
|---|---|---:|---:|---:|---:|---:|---:|
| Q66c | First | 84 | 0 / 0 | 195 | 111 | — | 0 / 0 |
| Q66c | Forced | 84 | 0 / 0 | 194 | 110 | — | 1 / 216 |
| Q66c | One key | 84 | 0 / 0 | 195 | 111 | 0 | 23 / 238 |
| Q66c | Six verbs | 95 | 11 / 0 | 212 | 117 | 165 | 106 / 2,592 |
| Q66c | 56 verbs | 95 | 11 / 0 | 212 | 117 | 165 | 20,340 / 24,192 |
| Residual 1 | First | 84 | 0 / 0 | 145 | 62 | — | 0 / 0 |
| Residual 1 | Forced | 96 | 13 / 1 | 191 | 95 | — | 2 / 216 |
| Residual 1 | One key | 96 | 13 / 1 | 192 | 96 | 47 | 26 / 287 |
| Residual 1 | Six verbs | 95 | 11 / 0 | 158 | 64 | 123 | 106 / 2,592 |
| Residual 1 | 56 verbs | 112 | 29 / 1 | 213 | 101 | 178 | 20,340 / 24,192 |

Positions count logical forward lookups, including the first caption for each residual control, excluding the shared first decoder and frozen reference bank. Costs across rows are alternatives. Exact hits include cases already correct and cases where the sender was wrong. Of the 18 repaired sender facts, the first option and the six-verb search retained zero, the forced and one-key controls each retained 13, and the expanded search retained 18.

**Why the distinction matters.** Transmission uses the same stored vector as the lookup for the matching text. Each expanded arm had just 3,852 observed positions out of 24,192. Missing positions could conceal collisions. Equality only establishes consistency within the observed codebook. The result does not estimate accuracy after a fresh embedding call or on arbitrary prose. With a single float32 step added to one coordinate, both sets of 216 menus yielded zero matches. Rotating the transmissions by one routed slot also yielded zero matches and zero adjacent repeats. Removing matching keys restored the first option on all 165 and 178 matching menus. No observed menu contained multiple exact hits.

## Replay

From the repository root, use the [research environment](../../../../../.github/lean/requirements-research.txt). The scalar recount reconstructs each decision from the logged first option, proposed verb and exact indices, then joins the labels. It accepts equality flags as observations. The numerical replay regenerates every observation and negative control from the archived keys and models. Follow [input restoration](../../REPLAY-INPUTS.md) including Q66d for the final command.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
t=tools/rbf-field
python -B "$t/return_recheck.py" recount
python -B -m pytest -q "$t/tests/test_return_recheck.py"
python -B "$t/return_recheck.py" verify --base "$base" --weights "$weights"
```

In [differences.json](differences.json), the 112 positions follow the recorded verb order, first with Q55b's participant order and then reversed. Each observed delta equals the cosine between the transmitted query and the candidate, minus one. The first caption has a separate delta. A null marks an unavailable key, and an empty list marks a missing route. Exact indices are zero-based. A zero delta alone is insufficient for byte equality. The original proposal angles remain in the [Q66d replay](../../q66d/REPLAY.md). No new fit or live embedding call was made.
