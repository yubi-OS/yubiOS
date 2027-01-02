# Ontology review · Q17

Use this batch tool to propose one of six Schema.org families for a description. It compares native and lensed classifications, shows the three closest reference definitions and preserves source labels. The [results](../../papers/data/rbf-field/applied/REPORT.md) explain why every suggestion needs human review.

## Open a review

From the repository root or extracted bundle, use Python 3.10+ with NumPy and SciPy. For a fast CPU replay, set BLAS threads to one. The demo and benchmark work without credentials.

```sh
python -m pip install numpy scipy
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/route.py --demo --out review.html
python tools/rbf-field/route.py --benchmark --out field.html
```

Open the HTML file locally in a browser. The demo contains 15 sources with two return paths each. The field contains 254 previously studied terms with source readings. Select **Suggestion ≠ label** to inspect known errors. In the demo choose A02, compare the centroid and RBF winners, read the nearby definitions and set the reviewer decision. For C02, compare the two spheres, change the point source to a decoder return and inspect the change in landmark pair. A curved arrow marks a family change from the original chart. The display uses the same native reference axes for both charts. The plane uses a shared display scale within each stage.

Use **Export CSV** for a table of source and reviewer labels or **Export JSON** for the complete measurements and reviewer decisions. Export before closing or refreshing the page. Pending and deferred cases remain distinguishable. CSV prefixes formula-like fields with an apostrophe. JSON preserves text exactly. Reports contain the input text if provided. Keep them within the appropriate trust boundary.

## Route your own batch

Create `items.json` containing 1–1,000 records with unique string IDs. Each may have an optional evaluation label from Action, CreativeWork, Event, Intangible, Organization or Place. Omit the label for production queries. The six supported families are a subset of Schema.org.

```json
[
  {"id":"entry-001","text":"A public botanical garden with a greenhouse and walking trails."},
  {"id":"entry-002","text":"A scheduled chamber concert in the school auditorium."}
]
```

Provide `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` through your environment for text input. Use a token scoped for Workers AI inference. Only the text field is sent to Cloudflare for source embedding. Requests use @cf/baai/bge-m3 in batches of up to five. Charges may apply. Use a distinct output path for each run.

```sh
python tools/rbf-field/route.py --input items.json --out review.html
```

For offline use, include `vector` on **every** row as an array of 1,024 finite numbers with nonzero norm from the same BGE-M3 CLS encoder. Text then becomes optional and the vector takes precedence. The program cannot detect a mismatched model from dimension alone. Replace the output suffix with `.json` for machine-readable results. Keep the original input file because reports exclude the raw vectors.

## Audit decoder loss

Install CPU PyTorch for decoder execution. The replay was tested with NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.15.0+cpu. The models use the full 1,024 inputs, the published reference calibration and a maximum of 256 tokens. The split checkpoints are verified against their recorded digests before loading.

```sh
python -m pip install torch
python tools/rbf-field/route.py --demo --audit --out verified.html
python tools/rbf-field/check-route.py
```

The demo audit regenerates all 30 texts, checks them exactly and uses the archived Cloudflare outputs. The CI test also checks conservation, label isolation, invalid vectors and agreement errors without making a network request. Live provider results can drift.

```sh
python tools/rbf-field/route.py --input items.json --audit --out audited.html
```

For custom inputs, **--audit sends the two generated text batches to Cloudflare even if you provided offline vectors**. It requires credentials. The direct native and powered decoders run locally. Each set of returned embeddings goes through both original readouts. Classification does not depend on either generated text. Avoid using generated definitions for publication or overwriting structured fields. A match in family or pattern cannot authenticate a fact.

## Data and interpretation

The [reference archive](../../papers/data/rbf-field/width/bge-m3-bank.zip) contains 404 training and 254 field rows. Definitions are adapted from [Schema.org release 30.1](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-current-https-types.csv) under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The new [examples](../../papers/data/rbf-field/applied/examples.json) are authored functional probes. They do not constitute a representative external benchmark. The source code follows the repository license.

Family weights measure a conserved share of resemblance. A margin measures the difference between the top two normalized RBF scores. The landmark vote can be absent in a previously unseen 16/64 pair. Disagreement, low reference similarity and a missing vote are different observations. Only the first two affect suggestions. The native RBF baseline is available for every item, including cases without a suggestion.
