# Q28 · Choose a pair or triple and inspect the winner

[Findings](../../papers/data/rbf-field/reachability/REPORT.md) · [Derivation](../../papers/data/rbf-field/MATH.md#reachability) · [Inputs and license](../../papers/data/rbf-field/reachability/LICENSE.md)

Run from the repository or extracted kit root with Python 3.10+, NumPy and SciPy with `scipy.optimize.milp` (1.9+). All inputs are archived. The reader is an experiment on occupation titles. It does not evaluate people.

## Try a recorded title

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH=tools/rbf-field python - <<'PY'
from pathlib import Path
import reachability as r
x = r.inputs("skills")["x"][193]
r.t.q.write(Path("query.json"),dict(vector=x.tolist(),panel="skills",k=2,mode="degree2"))
PY
python tools/rbf-field/reach_request.py query.json
```

This Nannies title starts in group 29. The first choice is Science and Systems Evaluation. Add `"answers":{"2.A.1.f":false,"2.B.4.h":false}` to the object and run the reader again. Both ratings are below 3. The pair selects 39 while every smaller subset keeps 29. The offline report shows a different equally short solution with Systems Analysis. Neither selection requires the correct class as input.

## Read a new occupation

Supply the full `vector` of 1,024 finite Cloudflare BGE-M3 CLS title coordinates with nonzero norm. Choose `panel` skills or activities and `k` 2 or 3. With no answers the returned questions are ready for review. A verified importance rating of at least 3 is true and a lower rating is false. Use only the returned field IDs. Unknown ratings are null or omitted. Until all selected ratings are available `observed` stays null.

- `degree0` through `degreeK` rank by cumulative signed Walsh levels, with K equal to k. The default uses all levels. `signed_layers` lists the individual contributions to `estimated_minimal_repair`. This estimates the model probability that this combination wins correctly and none of its proper subsets does. Another question outside this set might suffice.
- `joint` ranks by expected net increase in top-one correctness. `additive` sums single gains. Prefer comparing these controls before adopting any rule for broad use. `native` and `powered` compare cosine similarity to pair text for skills at k=2 only.
- `locally_new` checks whether the winner differs from every proper subset on the supplied answers. A new winner can still be wrong. The reader never verifies correctness.

## Replay

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/rbf-field/reachability.py --out replay28
python tools/rbf-field/reach_fourier.py --freeze replay28/queues.json
python tools/rbf-field/reach_study.py --out replay28
python tools/rbf-field/reach_diagnostics.py > replay28/diagnostics.json
python tools/rbf-field/check-reachability.py -v
```

Open `replay28/review.html` locally. `titles.json` gives one shortest recorded solution for the correct class and costs for every destination in `curves.json` class order. Null means unreachable. `readings.json` and `results.json` describe selections and aggregate outcomes. The study checks against the committed queues. To solve both panels from scratch run `python tools/rbf-field/reachability.py --resolve --jobs 4 --out resolved28`. Equal-cost solutions can differ across solver versions. Compare costs and verify witnesses before comparing field identities.
