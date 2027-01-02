"""Build the offline Q43 review from recorded scores and trajectories."""

from pathlib import Path
import json
from formation_data import ROOT, data, records

R = data.read(ROOT / "predictions.json")
cases = []
for (q, a, v, b, j), z in zip(records(), R, strict=True):
    assert data.digest(q.encode()) == z["hash"]
    cases.append(
        dict(
            q=q,
            gold=[a, v, b],
            arm={
                k: z["pred"][k]
                for k in [
                    "cosine",
                    "pooled",
                    "combined",
                    "marker",
                    "D-memory",
                    "D-layer1",
                    "D-layer2",
                    "D-erased",
                    "D-restored",
                    "D-reversed",
                    "return",
                ]
            },
            paid=[z[k] < 48 for k in ("ambiguity", "learned")],
        )
    )
payload = {
    k: data.read(ROOT / (k + ".json"))
    for k in ["formation", "spectrum", "roles", "timing"]
}
payload.update(cases=cases)
html = Path(__file__).with_name("formation_review.html").read_text()
(ROOT / "review.html").write_text(
    html.replace(
        "@@data@@", json.dumps(payload, separators=(",", ":")).replace("<", "\\u003c")
    )
)
