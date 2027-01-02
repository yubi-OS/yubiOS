"""Recheck individual S4 disagreements at a single illustrative precision and two noise seeds."""

from field import *

ratio = json.loads(Path(__file__).with_name("match.json").read_text())["schema"][
    "ratio"
]
R = c.unit(x[ref])
X = sources["source"]
out = []


def predictions(Z, X, noise, s):
    post = softmax(s * (X @ Z.T) + np.sqrt(s) * (noise @ Z.T), axis=-1) @ hot
    return post.mean(0).argmax(1)


for seed in (34243, 98421):
    noise = np.random.default_rng(seed).normal(size=(16, len(held), 1024))
    a = predictions(R, X, noise, 32)
    b = predictions(frame.chart(R), frame.chart(X), noise, 32 * ratio)
    out.append(
        {
            int(i): [
                rows[held[i]]["term"],
                rows[held[i]]["family"],
                families[a[i]],
                families[b[i]],
            ]
            for i in np.where(a != b)[0]
        }
    )
idx = [k for k, v in out[0].items() if out[1].get(k) == v]
report = dict(count=[len(o) for o in out], stable=[out[0][i] for i in idx], all=out)
print(report["count"], report["stable"][:6])
Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")


def replicate(seed):
    rng = np.random.default_rng(seed)

    def prob(Z, Q, noise, s):
        return (
            softmax(s * (Q @ Z.T) + np.sqrt(s) * (noise @ Z.T), axis=-1) @ hot
        ).mean(0)

    A = frame.chart(R)
    B = frame.chart(X)
    native = lens = 0
    for j in range(32 if seed else 1):
        noise = (
            rng.normal(size=(16, len(held), 1024))
            if seed
            else np.zeros((1, len(held), 1024))
        )
        native += prob(R, X, noise, 32)
        lens += prob(A, B, noise, 32 * ratio)
    a = native.argmax(1)
    b = lens.argmax(1)
    return {
        int(i): [
            rows[held[i]]["term"],
            rows[held[i]]["family"],
            families[a[i]],
            families[b[i]],
        ]
        for i in np.where(a != b)[0]
    }


large = [replicate(s) for s in (34243, 98421)]
report.update(
    noiseless=replicate(0),
    large=large,
    repeat=[v for k, v in large[0].items() if large[1].get(k) == v],
)
print([len(o) for o in large], report["repeat"], list(report["noiseless"].values())[:4])
Path(__file__).with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
