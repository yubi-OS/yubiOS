# Q20 · Signed four-question review

[Q21 early stopping](POLE.md) adds a certificate to each review row. You can now start with empty replies and ask one field at a time.

[Method and measurements](../../papers/data/rbf-field/direction/REPORT.md) · [Question definitions](../../papers/data/rbf-field/direction/probes.json)

Use the instrument when you have a short name or description plus separate structured fields. It proposes questions that could distinguish the two leading Schema.org families. Results are advisory. Never replace a stored label from a positive score alone.

## Reproduce the study

Use Python 3.10+ with NumPy and SciPy from the repository or extracted package root. The replay uses archived vectors with no credentials or text decoder.

```sh
python -m pip install numpy scipy
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/direction.py --study --out replay20
python tools/rbf-field/check-direction.py
```

Open replay20/review.html locally. Switch banks, select a tile or filter by outcome. The score starts with log₂(B/A) of the two normalized RBF scores. Open each question to see the exact keys and signed mode contrasts. Positive supports B. Look at P044 for a repair and N114 for a harmful change. Export downloads every reading in the active bank. Machine outputs are summary.json, controls.json, transfer.json, records.json and nested_records.json.

## Run on your own records

Create items.json with 1 to 1,000 unique string IDs. Use only the starting text, leaving the other properties hidden. Optional evaluation labels are Action, CreativeWork, Event, Intangible, Organization or Place. The two study sets had no Action gold examples.

```json
[{"id":"catalog-1","text":"Riverside Hall"}]
```

For text input provide CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN through your environment with Workers AI inference access. Only source text is sent. Charges may apply. To work offline instead supply a vector array of 1,024 nonzero-norm finite BGE-M3 CLS coordinates for every item. Text is optional when vectors are present.

```sh
python tools/rbf-field/direction.py --request items.json --out ask20
```

Keep plan.json and anchors.f32 private. Supply reply-template.json and field-rules.json to a reviewer or local source adapter. Copy the template to replies.json. For each requested group, supply true if any listed key exists directly on that subject, false if the keys are absent, or null if the source is unavailable. Check only the requested groups. A key with a null value still counts as present. Exclude parent fields. Never infer a response from a predicted label. No messages are sent by the tool.

```sh
python tools/rbf-field/direction.py --apply ask20 --replies replies.json --out assessed20
```

The second round runs locally. It verifies the stored anchor bytes and regenerates the ordered questions. Unrequested IDs or keys are rejected. Unanswered questions leave review_candidate null. review.json keeps the score contributions, supplied evaluation label and candidate separate. All output paths must be new directories.

## Verify sources or reacquire vectors

The [pinned Schema.org release](https://github.com/schemaorg/schemaorg/tree/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1) supplies schemaorg-all-examples.txt and schemaorg-current-https-types.csv. The release hashes are checked. To reconstruct the primary field answers with the checkout in path/to/30.1, run

```sh
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import direction as d
rows, _, requests = d.experiment()
assert requests == d.load(d.HERE / "requests.json")
assert d.answers_from_release(Path("path/to/30.1/schemaorg-all-examples.txt"), rows) == d.load(d.HERE / "answers.json")
PY
```

For a fresh acquisition, the following calls send affirmative probe strings and cleaned nested prose respectively to Cloudflare. Keep these separate from the pinned archive. Live embeddings may drift. The nested script uses the archived probes and the new nested anchor vectors. Omit --live to rebuild just the nested manifest.

```sh
python tools/rbf-field/direction.py --live-probes --out fresh-probes
python tools/rbf-field/direction_transfer.py path/to/30.1 fresh-nested --live
```

Definitions and derived property observations come from Schema.org 30.1 under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Code follows the repository license.
