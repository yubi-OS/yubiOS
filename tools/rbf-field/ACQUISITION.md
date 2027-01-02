# Q19 · Evidence acquisition and replay

Use the audit to prioritize review. Automatic replacement failed the [transfer and matching checks](../../papers/data/rbf-field/acquisition/REPORT.md). Keep a source copy. The commands below require Python 3.10+, NumPy and SciPy. Use a new output directory for each run.

## Reproduce the study offline

```sh
python -m pip install numpy scipy
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/acquisition.py --study --out replay19
python tools/rbf-field/acquisition_diagnostics.py replay19
python tools/rbf-field/check-acquisition.py
```

Open replay19/review.html locally. Choose the queue, request budget, readout and input. Each tile represents one property set. Inspect repairs, harms and missing responses. The export contains all requested rows for the selected policy, independent of the inspection filter. Alternative-response counts are a separate native fusion check. The study writes results.json, readings.json and placebo.json. The optional post-hoc script adds diagnostics.json. Geometry arrays are ordered native then lensed. Within each chart the spectral columns are Walsh degrees 1, 2, 3 followed by spherical degree 3 on PC 1–3 and 4–6.

## Request evidence in two rounds

The tool does not contact reviewers. It writes a request list and later reads supplied responses. Use a JSON array of 1–1,000 source records in items.json. Use unique string IDs, a boolean available field, and text or a vector. The optional evaluation label must be Action, CreativeWork, Event, Intangible, Organization or Place. The example omits labels.

```json
[
  {"id":"a","text":"game platform game server name play mode url video","available":true},
  {"id":"b","text":"agent object scheduled time","available":false}
]
```

```sh
python tools/rbf-field/acquisition.py --request items.json --policy combined --budget 1 --out ask19
```

Use combined, geometry, spectral, gap or support. Availability should be known before reading a response. A budget is a maximum number of records. The default is 44. Keep batch.json and original.f32 together. Copy requests.json to replies.json and replace blank text with an independently obtained title or description of at most 240 characters per requested row. Omit unavailable replies. Do not insert a known class or a generated guess. Never submit confidential material without authorization.

```sh
python tools/rbf-field/acquisition.py --apply ask19 --replies replies.json --out reviewed19
```

The output review.json retains original families, ranks and labels, with separate fused candidates for returned replies. Both readings use the order native then lensed. Missing responses leave the source intact. If labels exist, native_comparison scores only labeled rows. responses.f32 and response-order.json record returned embeddings when present. Keep the original reply file for provenance.

**Network boundary.** Text inputs in either round require CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN with Workers AI access. Only the text field goes to Cloudflare. Charges may apply. For offline processing replace text with vector, an array of 1,024 finite BGE-M3 CLS coordinates of nonzero norm, on every row of that round. Do not mix encoder models. No text decoder or other hosted model is needed.

## Regenerate the public evidence

Use [schemaorg-all-examples.txt from the pinned 30.1 release](https://github.com/schemaorg/schemaorg/blob/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-all-examples.txt). Definitions and derived property queries are adapted from Schema.org under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Run the extractor without --live for the manifest only. The live option embeds all eligible cleaned strings, which can differ from archived embeddings if the provider changes.

```sh
python tools/rbf-field/acquire_input.py path/to/schemaorg-all-examples.txt fresh19 --live
```

The checked-in manifest omits raw response text. Verify its per-row hashes by comparing the regenerated manifest with papers/data/rbf-field/acquisition/manifest.json. Store new runs separately.
