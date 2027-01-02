"""Timing controls. Repeat the lens run at matched reference length scale. Paired item bootstrap."""

from field import (
    sources,
    ref,
    held,
    frame,
    x,
    c,
    select,
    pulse,
    summarize,
    rows,
    families,
    np,
    json,
    Path,
    r,
)
from scipy.spatial.distance import pdist

base = Path(__file__).resolve().parent
truth = np.array([families.index(rows[i]["family"]) for i in held])
unit = c.unit(x[ref])
ratio = np.median(pdist(unit, "sqeuclidean")) / np.median(
    pdist(frame.chart(unit), "sqeuclidean")
)
rng = np.random.default_rng(34244)
draw = rng.integers(254, size=(9999, 254))
results = {}
for label, transform, sc in [
    ("native", lambda z: z, 1),
    ("lens", frame.chart, 1),
    ("matched", frame.chart, ratio),
]:
    R = transform(unit)
    G = R @ R.T
    grid = np.geomspace(4, 256, 25) * sc
    if label == "matched":
        diag = select(G, grid)
    else:
        diag = json.loads((base / (label + "-pulse.json")).read_text())["select"]
    summaries = {"diag": diag, "precision": grid.tolist()}
    for k, V in sources.items():
        X = transform(V) @ R.T
        U = transform(sources["source"]) @ R.T

        def hit(z):
            return (z.argmax(1) == truth).astype(float)

        alltimes = np.stack([hit(pulse(G, X, U, grid, 0.05, j)) for j in range(24)])
        early = hit(pulse(G, X, U, grid, 0, -1))
        trigger = alltimes[diag["soft"]]
        random = alltimes.mean(0)
        delta = trigger - random
        ci = np.percentile(delta[draw].sum(1), [2.5, 97.5])
        high = hit(
            pulse(G, X, U, np.geomspace(4, 256, 49) * sc, 0.05, 2 * diag["soft"])
        )
        source_shift = hit(pulse(G, X, np.roll(U, 1, 0), grid, 0.05, diag["soft"]))
        summaries[k] = dict(
            base=int(sum(early)),
            soft=int(sum(trigger)),
            random=r(sum(random)),
            interval=ci.tolist(),
            refined=int(sum(high)),
            shifted=int(sum(source_shift)),
            drop=int(sum(alltimes[diag["drop"]])),
            byStep=alltimes.sum(1).tolist(),
        )
        print(label, k, diag["soft"], diag["drop"], str(summaries[k])[:163], flush=True)
    results[label] = summaries
(base / "refine.json").write_text(json.dumps(results, indent=2) + "\n")
