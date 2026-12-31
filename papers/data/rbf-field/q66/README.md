# Q66 · Dates, predicates and correspondence

[Data flow](../DATAFLOW.md#q66) · [Math](../MATH.md#q66) · [Primary design](PLAN.md) · [Vector methods](vector.md) · [Separate correction](FOLLOWUP.md)

**Decision.** Keep [Q65e](../DATAFLOW.md#q65e-default) as the default. The experimental source command keeps a calendar day on the event, including an unresolved-day state. The vector switch only selects six-field proposals. Neither mode certifies a fact. Running the replay successfully reproduces the two failed correspondence criteria as well as the controlled gains.

## What to inspect

| Question | Frozen artifacts | Outcome |
| --- | --- | --- |
| Does choosing between menu widths help? | [Fit](switch-model.json), [menu](menu.json), [choices](picks.json), [recount](switch-audit.json) | 258 → 259/384 projected facts. The better of the two original answers per query tops out at 268. |
| Which qualifications survive? | [Source decisions and evidence](source-picks.json), [results](source-results.json), [time-aware comparison](../MATH.md#q66) | The primary reader reached 333/384 controlled records. It reversed polarity 11 times. |
| How well does it read whole documents? | [Sampling](natural.md), [agreement](natural-audit.json), [labels](natural-gold.json) | One of 36 facts matched across 36 documents. Both lower bounds were zero. |
| Did the correction transfer? | [New controls](challenge.json), [additional documents](letters-extra.md), [annotation audit](letters-audit.json), [follow-up](followup.json) | 96/96 controlled reports and 4/28 facts in additional correspondence. Same authors, model annotations, no human validation. |
| What happens after rendering? | [Codec and charts](transport.json), [second decode](delivery.json), [passive swap check](passive-retrospective.json) | Stable return included 125 incorrect projected answers per experimental policy. |
| Does supplying more verbs help? | [Expansion](expanded.json), [wording](paraphrase-results.json), [one-word edits](interference.json) | All 32 literal targets became available. The same targets fell to 23/32 with a shelved mailing proposal. |

The [primary freeze](https://github.com/yubi-OS/yubiOS/commit/4becfab01746531d8b899201351f412d549f8212), [reader and labels](https://github.com/yubi-OS/yubiOS/commit/dfddf17419e3bf758c8640a1a3618f8e7180507c) and [separate revision](https://github.com/yubi-OS/yubiOS/commit/e24faab85fb791d26e25f844fecfa65654787210) preserve the sequence of the experiments. The extra verb probes are exploratory. Only the first trial counts for the registered decision.

## Run the source reader

From the repository root, use Python 3.12 with the [research dependencies](../../../../.github/lean/requirements-research.txt) and [restore the research assets](../README.md). The Q66 commands are opt-in. For example, this command should preserve both participants and the day on the returned sentence.

```bash
tmp=$(mktemp -d)
printf '%s\n' 'Lee sent 7 photos to Tim on 2024-01-01.' > "$tmp/report.txt"
python -B tools/rbf-field/q66_revision.py "$tmp/report.txt"
```

Supply `--anchor YYYY-MM-DD` for a known reference day. For correspondence, `--author` and `--recipient` supply speaker context. Use `--claim path.json` with a single frame containing `actor`, `recipient`, `verb`, `item`, `count`, `negative` and `day`. For a day, use an ISO date, `null` for an unqualified claim, or `"unknown"` for a date cue without a resolved day. A day-specific denial leaves an unqualified occurrence unresolved. The grammar treats an unrestricted denial as covering the full comparison interval. Apply that convention only in contexts where the source warrants it. Incomplete or conflicting records require review.

## Public checks

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
q=papers/data/rbf-field/q66
t=tools/rbf-field
sha256sum -c "$q/replay.sha256"
python -B -m pytest -q "$t"/test_q66*.py
python -B "$t/q66_panel.py"
python -B "$t/q66_challenge.py"
python -B "$t/q66_replay.py"
```

The replay regenerates the controlled panels in the two panel checks, reruns both source experiments, rebuilds the bootstrap contrasts and audits the saved vector decisions. The script verifies wording interventions against the exact text fingerprints. Published indices permit a recount. Regenerating the selected indices from vectors requires the numerical inputs.

## Numerical replay

Reassemble the [Q65e primary inputs](../q65e/README.md#reassemble-and-verify-the-inputs) and install the [weights](../weights/README.md). Set `e` to that assembled directory, `weights` to the standard kit and `archive` to the separate private `ssm-q66-inputs.zip`. Use the public-check shell settings and paths above. The ZIP contains only ordered text streams, labels, raw float32 vectors and verification instructions. The zero-row `phrverbs` and `editverbs` streams mean all required keys were already cached. Each nonempty matrix has 1,024 little-endian float32 columns in Cloudflare BGE-M3 CLS order.

```bash
work=$(mktemp -d)
unzip -q "$archive" -d "$work"
manifest="$PWD/$q/inputs.sha256"
(cd "$work" && sha256sum -c "$manifest")
model="$q/switch-model.json"
python -B "$t/q66_switch.py" menu "$work" "$weights" "$e"
python -B "$t/q66_switch.py" predict "$work" "$weights" "$e" "$model"
python -B "$t/q66_switch.py" deliver "$work" "$weights" "$e" "$model"
python -B "$t/q66_switch.py" score "$work"
python -B "$t/q66_transport.py" "$work" --primary "$e"
python -B "$t/q66_expand.py" score "$work" --primary "$e"
python -B "$t/q66_paraphrase.py" score "$work" "$e" "$weights"
python -B "$t/q66_interference.py" score "$work" "$e" "$weights"
for name in menu picks receipts delivery results transport expanded paraphrase-results interference
do
    cmp "$q/$name.json" "$work/$name.json"
done
```

[Development refit, inference and historical passive replay](vector.md) use the same dependencies. A repeated API call may return different coordinates. Check [input fingerprints](inputs.sha256) and [model receipts](receipts.json) before treating regenerated numbers as the same run. The numerical replay checks transport and decision files separately from the text-only follow-up.
