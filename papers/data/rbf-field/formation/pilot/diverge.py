"""Separate first-read chart sensitivity from iterative divergence without any pulses."""

from field import (
    sources,
    frame,
    x,
    c,
    ref,
    held,
    rows,
    summarize,
    posterior,
    np,
    json,
    Path,
)

root = Path(__file__).resolve().parent
rho = json.loads((root / "match.json").read_text())["schema"]["ratio"]
grid = np.geomspace(4, 256, 25)
R = c.unit(x[ref])
B = frame.chart(R)
p = frame.pole
a = frame.power


def scale(Z):
    return 2 * a / (1 + Z @ p + a * a * (1 - Z @ p))


def scaled(X):
    return 1 - (1 - X @ R.T) * scale(X)[:, None] * scale(R)[None, :]


assert np.max(abs(scaled(R) - B @ B.T)) < 1e-10


def walk(G, z, record=None, grid=grid):
    path = []
    origin = z.copy()
    for j, s in enumerate(grid):
        w = posterior(z, s)
        path.append((w @ frame.hot, posterior(origin, s) @ frame.hot))
        if j + 1 < len(grid):
            u = s / grid[j + 1]
            z = u * z + (1 - u) * w @ G
    if record is not None:
        top, counts = np.unique(w.argmax(1), return_counts=True)
        record.update(
            unique=len(top),
            top=rows[ref[top[counts.argmax()]]]["term"],
            max=int(counts.max()),
            familyCounts=np.bincount(path[-1][0].argmax(1), minlength=6).tolist(),
        )
    return np.stack(path)


out = {}
for name, X in sources.items():
    stats = [{}, {}]
    base = walk(R @ R.T, X @ R.T, stats[0])
    lens = walk(rho * (B @ B.T), rho * frame.chart(X) @ B.T, stats[1])
    predicted = walk(rho * scaled(R), rho * scaled(X))
    assert np.max(np.abs(lens - predicted)) < 1e-9
    # A global dilation of every squared distance cancels under matching.
    iso = walk(rho - (1 - R @ R.T), rho - (1 - X @ R.T))
    assert np.max(np.abs(base - iso)) < 1.0e-9
    delta = 0.5 * np.abs(base - lens).sum(3).mean(2)
    changes = (base.argmax(3) != lens.argmax(3)).sum(2)
    print(
        name,
        delta[[0, 12, 24]],
        changes[[0, 12, 24]],
        summarize(base[-1, 1]),
        summarize(lens[-1, 1]),
    )
    hybrid = [
        walk(g, z)[-1, 0]
        for g, z in [(R @ R.T, rho * frame.chart(X) @ B.T), (rho * (B @ B.T), X @ R.T)]
    ]
    finer = [
        walk(g, z, grid=np.geomspace(4, 256, 97))[-1, 0]
        for g, z in [(R @ R.T, X @ R.T), (rho * (B @ B.T), rho * frame.chart(X) @ B.T)]
    ]
    print(
        "terminal reference concentration",
        stats,
        "mixed",
        [summarize(q)["hits"] for q in hybrid],
    )
    out[name] = dict(
        terminal=stats,
        mixed=[summarize(q)["hits"] for q in hybrid],
        refined=[summarize(q)["hits"] for q in finer],
        refinedChanges=int((finer[0].argmax(1) != finer[1].argmax(1)).sum()),
        tv=delta.tolist(),
        changes=changes.tolist(),
        hits=[
            [[summarize(a)["hits"] for a in step] for step in run]
            for run in [base, lens]
        ],
    )
(root / "diverge.json").write_text(json.dumps(out, indent=2) + "\n")
