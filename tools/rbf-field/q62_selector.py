"""Q62 bare-vector selector. No access to source language or companion observations."""

from pathlib import Path

import numpy as np
from q53_data import save, sha
from q54_decoder import unit
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q56_select import WEIGHT, Selector
from q56v_acquire import verify
from q57_cache import stream
from q60_head import _menu
from q62_reference import STYLES, references

MODES = ("q62", "roles", "fields")
P = len(PEOPLE)
V = tuple(PAST)


def ridge(x, y, penalty, prior=0.0):
    return np.linalg.solve(
        x.T @ x + penalty * np.eye(x.shape[1]), x.T @ y + penalty * prior
    )


def paired(z, y, penalty, prior=0.0):
    if len(z) % 2 or not np.array_equal(y[0::2], -y[1::2]):
        raise ValueError("expected aligned reversals")
    x = np.vstack([z, (z[0::2] - z[1::2]) / np.sqrt(2)])
    return ridge(x, np.vstack([y, np.sqrt(2) * y[0::2]]), penalty, prior)


def learn(rows, x, base):
    """Q56 adaptation, four role specialists, and a proposal-invariant field fit."""
    if len(rows) % 12 or x.shape != (len(rows), 1024):
        raise ValueError("incomplete transfer block")
    y = np.zeros((len(rows), P))
    fields = np.zeros((len(rows), len(V) + 1))
    style = np.array([STYLES.index(r["style"]) for r in rows])
    for i, r in enumerate(rows):
        f = r["gold"]
        y[i, PEOPLE.index(f["actor"])] = 1
        y[i, PEOPLE.index(f["recipient"])] = -1
        fields[i, V.index(f["verb"])] = 1
        fields[i, -1] = 1 if f["negative"] else -1
    if not np.all(
        fields.reshape(-1, 3, 4, len(V) + 1)
        == fields.reshape(-1, 3, 4, len(V) + 1)[:, :1]
    ):
        raise ValueError("proposed edit changes transfer")
    z = x - base.mean
    h = np.where(np.isin(style, [1, 3]), 0.5, -0.5)
    matched = paired(np.hstack([z, z * h[:, None]]), y, 0.05, base.axes.reshape(-1, P))
    center = x.mean(0)
    z = x - center
    style_weights = ridge(z, np.eye(4)[style] - 0.25, 0.05)
    centers = np.stack([x[style == k].mean(0) for k in range(4)])
    axes = []
    for k in range(4):
        mask = style == k
        prior = matched[:1024] + h[mask][0] * matched[1024:]
        axes.append(paired(x[mask] - centers[k], y[mask], 0.025, prior))
    # Penalize field movement when the same transfer receives a proposal.
    cubes = z.reshape(-1, 3, 4, 1024)
    dif = (cubes[:, 1:] - cubes[:, :1]).reshape(-1, 1024)
    field = ridge(
        np.vstack((z, dif)),
        np.vstack((fields - fields.mean(0), np.zeros((len(dif), len(V) + 1)))),
        0.025,
    )
    return {
        "matched": matched.reshape(2, 1024, P),
        "center": center,
        "style": style_weights,
        "centers": centers,
        "axes": np.stack(axes),
        "field": field,
        "offset": fields.mean(0),
    }


def train(folder, weights):
    base = verify(weights)
    vec, meta = stream(folder, "train")
    rows = references()
    if set(vec) != {r["text"] for r in rows}:
        raise ValueError("reference drift")
    state = learn(rows, unit(np.stack([vec[r["text"]] for r in rows])), base)
    out = folder / "q62.npz"
    np.savez_compressed(out, **state)
    lock = {
        "references": len(rows),
        "keys": digest("\n".join(vec)),
        "batches": meta,
        "q56": sha(weights / "direction.npz"),
        "model": sha(out),
        "code": sha(Path(__file__)),
    }
    save(folder / "fit.json", lock)
    return lock


class Reader(Selector):
    def __init__(self, directory, mode="q62", file=None):
        super().__init__(directory)
        self.mode = mode
        if mode not in MODES:
            raise ValueError("invalid Q62 mode")
        with np.load(file or Path(directory) / "q62.npz", allow_pickle=False) as f:
            self.state = dict(f)
        shapes = {
            "matched": (2, 1024, P),
            "center": (1024,),
            "style": (1024, 4),
            "centers": (4, 1024),
            "axes": (4, 1024, P),
            "field": (1024, len(V) + 1),
            "offset": (len(V) + 1,),
        }
        if self.state.keys() != shapes.keys() or any(
            self.state[k].shape != shape or not np.isfinite(self.state[k]).all()
            for k, shape in shapes.items()
        ):
            raise ValueError("invalid Q62 weights")
        self.axes = self.state["matched"]

    def matched(self):
        control = Selector.__new__(Selector)
        for k in ("voice", "axes", "offset", "mean"):
            setattr(control, k, getattr(self, k))
        return control

    def select(self, row, proposal, vectors):
        base = super().select(row, proposal, vectors)
        if base["reason"] != "direction":
            return dict(base, selector=self.mode)
        frames = _menu(proposal)
        s = self.state
        x = unit(row)[0]
        z = x - s["center"]
        cos = unit(vectors) @ x
        # Use one style per observation. Never derive it from a generated caption.
        k = int(np.argmax(z @ s["style"]))
        if self.mode != "fields":
            _, main, inter = self.evidence(row)
            roles = 0.5 * (main + inter + (x - s["centers"][k]) @ s["axes"][k])
            role = np.array(
                [
                    roles[PEOPLE.index(f["actor"])]
                    - roles[PEOPLE.index(f["recipient"])]
                    for f in frames
                ]
            )
            winner = int(np.argmax(cos + WEIGHT / 2 * role))
        else:
            winner = base["index"]
        if self.mode != "roles":
            y = z @ s["field"] + s["offset"]

            # Equal-width menus contain six renderings of the primary frame.
            # Rank unique fields within the selected orientation before wording.
            def value(i):
                f = frames[i]
                score = y[V.index(f["verb"])] + (y[-1] if f["negative"] else 0.0)
                return score, cos[i], -i

            actor = frames[winner]["actor"]
            winner = max(
                (i for i, f in enumerate(frames) if f["actor"] == actor), key=value
            )
        option = proposal["options"][winner]
        return {
            "selector": self.mode,
            "route": "event",
            "reason": "scoped-fields" if self.mode != "roles" else "roles",
            "index": winner,
            "frame": option["frame"],
            "caption": option["text"],
            "cosine": float(cos[winner]),
            "verified": False,
        }
