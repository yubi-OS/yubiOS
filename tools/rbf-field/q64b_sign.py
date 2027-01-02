"""Single-vector target polarity. Only historical Q64 sees a paired rewording."""

import json
from pathlib import Path

import numpy as np
from q53_data import load, sha
from q54_decoder import unit
from q55_freeze import digest
from q56_select import ANCHOR
from q57_cache import stream
from q64_edit import edit
from q64_panel import PANELS, ROOT, generate
from q64_reader import Router

CHECKPOINT = ROOT.parent / "q64b" / "polarity.json"
RIDGE = 8.0


def solve(x, y, contrasts):
    """Unpenalized intercept. Minimize both label error and background sensitivity."""
    center = x.mean(0)
    z = x - center
    gram = z.T @ z + contrasts.T @ contrasts + RIDGE * np.eye(x.shape[1])
    axis = np.linalg.solve(gram, z.T @ (y - y.mean()))
    return axis, float(y.mean() - center @ axis)


def fit(folder):
    """Use controlled historical reports only. Reject changed labels and vectors."""
    reports = list(generate())
    labels = digest(json.dumps(reports, sort_keys=True))
    if labels != load(ROOT / "labels.json")["rows"]:
        raise ValueError("changed Q64 labels")
    source, meta = stream(Path(folder), "source")
    edited, edit_meta = stream(Path(folder), "edit")
    if (
        meta != load(ROOT / "lists.json")["source"]
        or edit_meta != load(ROOT / "edit.json")["data"]
    ):
        raise ValueError("changed Q64 observations")
    rows = [r for r in reports if r["type"] in PANELS]
    ids = [
        i
        for i, r in enumerate(rows)
        if r["type"] == "minutes" and r["noise"] != "clean"
    ]
    keys = [edit(rows[i]["text"])[0] for i in ids]
    if len(rows) != 1536 or len(ids) != 512 or set(keys) != set(edited):
        raise ValueError("Q64 contrast set mismatch")
    x = unit(np.stack([source[r["text"]] for r in rows] + [edited[k] for k in keys]))
    signs = np.array([1.0 if r["facts"][0]["negative"] else -1.0 for r in rows])
    y = np.concatenate((signs, signs[ids]))
    axis, bias = solve(x, y, x[ids] - x[len(rows) :])
    return {
        "reports": len(rows),
        "contrasts": len(ids),
        "ridge": RIDGE,
        "labels": labels,
        "lists": sha(ROOT / "lists.json"),
        "edits": sha(ROOT / "edit.json"),
        "axis": axis.tolist(),
        "bias": bias,
    }


class SignRouter(Router):
    """Keep the Q64 participant, predicate and payload selections fixed."""

    def __init__(self, weights):
        super().__init__(weights)
        path = Path(weights) / "q64b-sign.json"
        if sha(path) != load(CHECKPOINT)["sha256"]:
            raise ValueError("changed private Q64b checkpoint")
        model = load(path)
        self.axis = np.asarray(model["axis"], dtype=float)
        self.bias = float(model["bias"])
        if (
            self.axis.shape != (1024,)
            or not np.isfinite(self.axis).all()
            or not np.isfinite(self.bias)
            or model["ridge"] != RIDGE
        ):
            raise ValueError("invalid polarity checkpoint")

    def select(self, row, proposal, vectors):
        return self.change(
            row, proposal, vectors, super().select(row, proposal, vectors)
        )

    def change(self, row, proposal, vectors, original):
        """Reuse a frozen Q64 pick from the same observation and menu."""
        answer = dict(original, selector="q64b", verified=False)
        if proposal["route"] != original["route"]:
            raise ValueError("Q64 route mismatch")
        if proposal["route"] != "event":
            return answer
        opts = proposal["options"]
        x, keys = unit(row), unit(vectors)
        if (
            len(x) != 1
            or len(opts) != 29
            or len(keys) != 29
            or not 0 <= original["index"] < len(opts)
            or opts[original["index"]]["frame"] != original["frame"]
        ):
            raise ValueError("expected one observation and its Q64 selection")
        cos = keys @ x[0]
        margin = float(x[0] @ self.axis + self.bias)
        answer["sign_margin"] = margin
        if cos.max() >= ANCHOR or margin == 0:
            return dict(
                answer, reason="near-match" if cos.max() >= ANCHOR else "sign-tie"
            )
        desired = dict(original["frame"], negative=margin > 0)
        matches = [j for j, o in enumerate(opts) if o["frame"] == desired]
        if not matches:
            raise ValueError("incomplete polarity menu")
        i = max(matches, key=lambda j: (cos[j], -j))
        return dict(
            answer,
            reason="target-polarity",
            index=i,
            frame=opts[i]["frame"],
            caption=opts[i]["text"],
            cosine=float(cos[i]),
        )
