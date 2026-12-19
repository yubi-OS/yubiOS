# Q18 · Audit chart choice and review priority

Open the generated **review.html** in a browser. The page shows the only correct lensed repair in green, native-only wins in orange and shared errors among disagreements in gray. Select a block to see the source, the two support scores and each feature's signed contribution to the model preference. Try P195 and P116. The export includes the entire ordered queue even when a filter is active.

The [transfer test](../../papers/data/rbf-field/selection/REPORT.md) failed the promotion criterion. Leave Q17's source decision intact. Use Q18 to request evidence and inspect alternatives. Never replace a stored label from the experimental switch.

## Run from the repository or bundle root

Use Python 3.10+ with NumPy and SciPy. Supply a new directory for each run. No credentials, GPU or decoder checkpoints are needed for the replay.

```sh
python -m pip install numpy scipy
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/selection.py --out run18
python tools/rbf-field/check-selection.py
```

The program refits all models from the archived reference split. It generates model.json, results.json, field.json, properties.json and review.html. Selected support estimates, feature values and per-record experimental actions appear in the JSON files. The [archived results](../../papers/data/rbf-field/selection/results.json) and [training coefficients](../../papers/data/rbf-field/selection/model.json) are for verification.

## Inspect new inputs

```sh
python tools/rbf-field/selection.py --input items.json --out custom18
```

Use a JSON array of 1–1,000 rows. Provide a unique string id and either text or a finite nonzero 1,024-number BGE-M3 CLS vector. If you use vectors supply them for every row. With vectors, text is optional and stays local. Otherwise supply CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN through the environment for Workers AI. Only text is embedded. Live inference can incur charges. Example input follows.

```json
[{"id":"r1","text":"A recorded lecture about glacial lakes."},
 {"id":"r2","text":"An outdoor concert scheduled for Saturday."}]
```

Evaluation labels are optional and restricted to Action, CreativeWork, Event, Intangible, Organization and Place. Input rows and IDs stay in the report, with vectors omitted. Keep reports private when the original data are private.

In batch.json, forced gives the experimental chart if a choice were mandatory. Action is evidence when both supports fall below the cutoff, otherwise it records the experimental choice. Candidate is null on deferral. The UI prioritizes checking native and never writes an assignment to an external system. On mixed batches metrics use labeled rows only. The visible queue orders all records by increasing maximum support. Its first fifth can differ from the first fifth of labeled cases.

## Rebuild the fresh test

Use the [pinned release directory](https://github.com/schemaorg/schemaorg/tree/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1) containing schemaorg-all-examples.txt and schemaorg-current-https-types.csv. Hash checks precede extraction. The optional live flag embeds the property phrases on Cloudflare. Omit it to extract inputs only. Keep fresh outputs separate from the published archive so provider drift is visible.

```sh
python tools/rbf-field/selection-input.py path/to/30.1 fresh18 --live
```

The archived reference definitions, labels and derived property names come from Schema.org 30.1, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The source code follows the repository license.
