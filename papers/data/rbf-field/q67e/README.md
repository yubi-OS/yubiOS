# Q67e · External validation and controlled replay

[Data flow](../DATAFLOW.md#q67e) · [Mathematics](../MATH.md#q67e) · [Frozen protocol](PLAN.md) · [Runtime and data hashes](reader.sha256) · [Committed results](results.json)

**The reader fails to cover unfamiliar prose.** The source reader stopped before producing a complete event in all 1,690 eligible external inputs. The seven-verb PropBank sample contains 68 annotated participant pairs, all unreachable as literal Q55 names. Even the exploratory text-span probe recovered only nine of those pairs. Keep Q65e in its previous role. No comparative promotion test has opened.

## Which examples and labels count?

The [study freeze](https://github.com/yubi-OS/yubiOS/commit/e1a408ad367f5a44851a1766dd78f490884a4408) predates scoring. We ran the [actual event API](../../../../tools/rbf-field/q65_events.py) with the original Q65e source fit on 2,416 examples. Across the external inputs there were zero matches to those examples after case folding and whitespace normalization. This check cannot exclude encoder pretraining exposure. Originals and local traces stay with their respective archives. The replay publishes [aggregate scores](human.json), [input digests](external.sha256) and [local code](../../../../tools/rbf-field/q67e_human.py).

| Human evidence | Input units | Within limit | What the observation establishes |
|---|---:|---:|---|
| [PropBank I ∩ Treebank sample](PROPBANK.md) | 227 sentences | 227 | Human-adjudicated roles and senses. One anchor has two records. A trace overlapped 151/238 predicate records. Zero complete matches, including zero of eight explicit negative marks. |
| [FAMuS test](ROLES.md) | 253 reports + 253 sources | 374 | Human-reviewed frame evidence. Seven transfer-related pairs. No literal pair in inventory on either side. No test document matched development. |
| [\*SEM 2012 negation](https://aclanthology.org/S12-1035/) | 496 + 593 sentences | 1,089 | Human cue, scope and event marks. No recovered denial on the two marked in-vocabulary verb tokens. |

The Q65e input limit is 4,096 characters. All 132 rejections were in FAMuS. A separate 355-window replay preserved source offsets and found no complete event. The literal receipt supplement changed no eligible external trace. No lookup was pending. The receiver had no external choices to check, so its conditional external fidelity is undefined. The three studies differ in annotation scope and sampling. The 1,822 inputs cannot be pooled into an accuracy estimate.

One conditional question is answerable even without an emitted fact. With human negation scopes available, a verb-token flag retained all 91 gold-marked verbs and reduced false flags from 400 to 146 on Cardboard and 287 to 137 on Circle compared with assigning cues to whole sentences. This is an oracle diagnostic on all verbs. It uses the reference scopes, which the deployed reader lacks.

After the zero-coverage result, we [froze a separate rule set](https://github.com/yubi-OS/yubiOS/commit/4217b3e288481f2c736e363b0485d4a2da234287) and tested it on the same sentences. The [span probe](PARTIAL.md) proposes text mentions with no truth, count or completeness guarantee. [Counts by construction and predicate](partial.json) include all abstentions. Of 505 annotated fields it recovered 41/158 origins, 47/114 recipients and 73/233 items. The 21 fully proposed pairs on labeled anchors yielded 9 correct participant pairs and 3 correct triples. Four extra lexical anchors remain unscored. These observations justify a new independent test of open-vocabulary binding.

## Controlled end-to-end test

A separate synthetic author received the schema and examples of the vocabulary, without access to the reader or its results. Two artificial collections cover correspondence and shift handovers with 32 template groups of six each. They share design factors. The two collections cannot establish independent human agreement. [All 384 reports](fallback.json) remain in scoring. The [fixture generator](../../../../tools/rbf-field/q67e_fallback.py) is deterministic. Each report has one state. The 288 assertable reports contain 348 events, 60 with a day. The remaining 96 include uncertainty, conflict and explicit absence.

| Source path | Correct A / 174 | Correct B / 174 | Total / 348 | Exact positive reports / 288 | With correct day or no required date | First-pass slots |
|---|---:|---:|---:|---:|---:|---:|
| Scope and slots only | 132 | 120 | 252 | 204 | 198 | – |
| Q65e source-bound, after return | 128 | 120 | 248 | 200 | 194 | 7,308 |
| Q67 guarded, after return | 122 | 116 | 238 | 190 | 185 | 2,568 |

**The dominant loss preceded ranking.** Of the 100 events Q65e missed, 96 never reached the menu as correct source proposals. These include all 24 shared-predicate events and all 36 cases with unfamiliar names, predicates or items. The receipt supplement changed no traces. All 252 remaining spans routed as events. Four mixed-polarity mentions lacked their source frame even on the full menu. The guard had the right frame available 247 times and selected 238. It saved 4,740 first-pass slots while losing one additional offer and nine offered choices relative to Q65e.

Both source arms produced zero extras across 384 reports, including zero outputs on 96 nonassertable reports. Neither had a unique literal ledger match or an externally verified claim. All proposed six-field facts survived the full receiver. Passive readback recovered 246/248 and 236/238 senders, respectively. The full receiver and passive probe consumed 7,192 + 744 slots on Q65e and 6,902 + 714 on the guard. No dated fact survived as a qualified answer. Dropping the day hid 54 missing qualifications on Q65e and 53 on the guard.

The guard reduced faithful six-field F1 from 83.22% to 81.23%. Differences in A and B were −2.34 and −1.63 percentage points with descriptive lower bounds of −8.51 and −3.84 points. Six and four previously complete documents became incomplete, with zero repairs. Each source route uses the same evidence constraint. It is possible to lose a correct assertion by filtering but impossible to recover a frame outside the source proposal.

### One whole-report vector, no source span

The least SHA-256 text in each of 64 groups supplied one bare query. Of 64 reports, 48 had 58 warranted events and 16 warranted none. One vector can return at most one event here. Four queries did not route. The table counts reports offering at least one target and **faithful target events** after the receiver. It includes all reports. All readers used the same offers in each row.

| Budget | First-pass slots | Offered a target | Q56 | Q65e | Prefix | Guard | Contrast |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nine | 540 | 24 | 20 | 20 | 20 | 20 | 20 |
| Selective | 1,060 | 28 | 21 | 23 | 22 | 23 | 23 |
| Full 29 | 1,740 | 28 | 21 | 24 | 22 | 23 | 23 |

At selective cost the guard retained every one of 60 frame predictions, including 37 wrong ones. Thirteen of 16 nonassertable reports produced a bare proposal. The bare path has no authority to assert those proposals. The exact codec recovered all 315 distinct embedded inputs, including 251 distinct span carriers for 252 spans and 64 reports. Compact mode retained every input text with maximum coordinate error below 0.00000402.

The 384 texts had no normalized match among 3,680 distinct fit and development texts checked. The [stream index](streams.json) covers 8,158 candidate vectors (530 reused) and 1,203 additional receiver keys (107 reused) beyond the 315 inputs. The 311 distinct selected captions across all arms used their measured vectors. These checks use frozen numerical replay and cannot certify invariance to a future encoder version.

[Inference](../../../../tools/rbf-field/q67e_inference.py) sees report text and uses group IDs only for deterministic bare sampling. The [scorer](../../../../tools/rbf-field/q67e_score.py) joins reference events to the [sealed choices](decisions.json.gz) afterward. Each exact match requires the same actor, recipient, verb, count, item and polarity within one document. Matching is one-to-one. Undefined rates remain undefined. Date credit also requires the reference day. Per-template resampling uses 20,000 paired draws with seed 67005. Lower quantiles describe these constructed groups only.

## Reproduce the numerical test

Use the [research environment](../../../../.github/lean/requirements-research.txt) and run from the repository root. Restore [split assets](../SPLIT-ASSETS.md) once. The following commands use only local inputs.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
t=tools/rbf-field
q=papers/data/rbf-field/q67e
tmp=$(mktemp -d)
python -B "$t/replay_split.py"
python -B "$t/replay_split.py" --check
sha256sum --strict -c "$q/SHA256SUMS"
sha256sum --strict -c "$q/reader.sha256"
python -B "$t/ssm_weights.py" --install "$tmp/weights"
python -B "$t/q67e_inference.py" "$tmp/weights"
python -B "$t/q67e_score.py" > "$tmp/results.json"
cmp "$q/results.json" "$tmp/results.json"
python -B -m pytest -q -p no:cacheprovider "$t"/test_q67*.py
```

[Prompt order and float32 digests](streams.json) cover [synthetic inputs](streams) from Cloudflare BGE-M3 CLS. Each NPZ contains texts and vectors. Reduced-width storage is used only when converting back to little-endian float32 reproduces the original bytes. The optional `Old` suffix denotes a byte-exact prompt lookup in the frozen Q67 and earlier Q65e / OMN-275 caches. The other parts are new measurements. Logical purchase counts include cache hits and are separate from the number of distinct embeddings. The bare readers share first-pass requests at each budget. Passive and full receiver costs are separate. Scores use the same Q65e receiver throughout. `--prepare` emits the exact additional prompt set after selection. `--write` is for rebuilding the compressed receipt in a disposable checkout.

## Reproduce the human evidence locally

Follow the [PropBank](PROPBANK.md) and [FAMuS](ROLES.md) acquisition steps with the applicable corpus permissions. Keep the resulting `wsj` and `work` shell variables and the environment above. The [development study](../q67/prose/README.md) used a different negation split. Fetch the two test files at the same pinned mirror revision.

```bash
scope=$(mktemp -d)
base=https://raw.githubusercontent.com/csenge-szabo/Negation_Scope_Detection/7d6c5592d6e7c568cabd76d2fde4a72ece97b969/data/raw_data
for story in cardboard circle; do
  file="SEM-2012-SharedTask-CD-SCO-test-${story}-GOLD.txt"
  curl -fLsS "$base/$file" -o "$scope/$file"
done
python -B "$t/q67e_human.py" "$wsj" "$work" "$scope" > "$tmp/human.json"
python -B "$t/q67e_partial.py" "$wsj" > "$tmp/partial.json"
cmp "$q/partial.json" "$tmp/partial.json"
python - "$q/human.json" "$tmp/human.json" <<'PY'
import json, sys
a,b = [json.load(open(f)) for f in sys.argv[1:]]
for row in (a,b):
    print(row["model"].pop("weights_sha256"))
assert a == b
PY
```

The two CPU profiles produced identical human-audit counts. The original source-fit SHA-256 is in [human.json](human.json). The Haswell replay produced `b84e5fb1f9c77ac5007c0e208b3690b20434275367622bbcde3321be3ce0f28f`. Report any additional profile separately. No original external words or documents are required by the public unit tests.

[OMN-259](https://linear.app/omni-agent/issue/OMN-259) and [OMN-229](https://linear.app/omni-agent/issue/OMN-229) remain open for two adequately powered, author-disjoint natural collections with complete blinded judgments, independent agreement records, adjudication and replication. Existing human roles and polarity annotations alone do not supply those missing outcomes.
