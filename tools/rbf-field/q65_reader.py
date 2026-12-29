"""Q65. Rank only the supplied Q55b or all-verbs menu, given one CLS vector.

Training uses the Q62–Q64b controlled panels. Inference sees no source text,
evaluation metadata, edit, reversed observation, keys outside the menu or gold.
"""

import json
import re
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_data import SIZE
from q55_frames import PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q56_select import ANCHOR, Selector
from q62_reference import ROOT, references
from q63_predicate import checked
from q64b_sign import CHECKPOINT

VERBS = tuple(PAST)
ROLE_RIDGE = 0.02
VERB_RIDGE = 0.25
FIELD_GAIN = (0.0125, 0.1, 0.2)
SHAPES = {"center": (1024,), "offset": (46,), "axes": (1024, 46)}
SOURCES = (
    ("q62", "train", "vectors", 5376),
    ("q62", "source", "vectors", 3072),
    ("q62/placement", "placed", "placement", 2560),
    ("q62/modifier", "placed", "modifier", 2560),
    ("q63", "source", "vectors", 2560),
    ("q64", "source", "vectors", 1536),
    ("q64b", "source", "vectors", 1536),
)


def _labels(name, tag, public):
    """The digest-sorted menus supply row locations only. No archived picks."""
    if tag == "train":
        rows = references()
        keys = sorted(digest(r["text"]) for r in rows)
    elif name in ("q64", "q64b"):
        import q64_panel
        import q64b_panel

        panel = q64_panel if name == "q64" else q64b_panel
        raw = list(panel.generate()) if name == "q64" else panel.rows()
        rows = [
            {"text": r["text"], "gold": r["facts"][0]}
            for r in raw
            if r["type"] in panel.PANELS
        ]
        # Q64 interleaved source and span inputs. Q64b separated them.
        keys = (
            sorted(load(public / "menu.json"))
            if name == "q64"
            else sorted(digest(r["text"]) for r in raw)
        )
    else:
        rows = load(public / "panel.json")
        keys = sorted(load(public / "menu.json"))
    return [(r["text"], r["gold"]) for r in rows], keys


def history(inputs):
    """Read the original private numerical kits and check the public receipts."""
    examples, vectors, records = [], [], []
    for name, tag, folder, size in SOURCES:
        public = ROOT.parent / name
        source = Path(inputs) / ("package" + name.split("/")[0][1:]) / folder
        rows, keys = _labels(name, tag, public)
        if len(rows) != size or len(keys) != len(set(keys)):
            raise ValueError("Q65 history size drift")
        if tag == "train":
            lock = load(public / "fit.json")["batches"]
        else:
            lock = load(public / "lists.json")["inputs" if name == "q62" else "source"]
        lock = {k: v for k, v in lock.items() if k.startswith(tag)}
        batches = {}
        for i in range(0, len(keys), SIZE):
            stem = f"{tag}{i}"
            file = source / (stem + ".f32")
            if sha(file) != lock[stem][1]:
                raise ValueError(f"changed Q65 input {name}/{stem}")
            block = np.fromfile(file, dtype="<f4").reshape(-1, 1024)
            batches.update(zip(keys[i : i + SIZE], block, strict=True))
        if len(lock) != (len(keys) + SIZE - 1) // SIZE:
            raise ValueError("batch count drift")
        vectors.extend(batches[digest(text)] for text, _ in rows)
        examples.extend(rows)
        records.append(
            {
                "panel": name,
                "batch": tag,
                "rows": size,
                "labels": digest(json.dumps(rows, sort_keys=True)),
                "inputs": digest(json.dumps(lock, sort_keys=True)),
            }
        )
    if len({t for t, _ in examples}) != len(examples):
        raise ValueError("repeated training reports")
    return examples, unit(np.stack(vectors)), records


def targets(examples):
    """Separate semantic roles, first mention, their parity, and two verb roles."""
    y = np.zeros((len(examples), 46))
    for i, (text, f) in enumerate(examples):
        a, b = f["actor"], f["recipient"]
        tokens = re.findall(r"\b\w+\b", text)
        if a == b or tokens.count(a) != 1 or tokens.count(b) != 1:
            raise ValueError("ambiguous training mentions")
        first = 1.0 if tokens.index(a) < tokens.index(b) else -1.0
        y[i, PEOPLE.index(a)] = 1
        y[i, PEOPLE.index(b)] = -1
        y[i, 16:32] = y[i, :16] * first
        y[i, 32 + VERBS.index(f["verb"])] = 1.0
        y[i, 38] = 1.0 if f["negative"] else -1.0
        y[i, 39] = first
        other = [v for v in VERBS if v != f["verb"] and v in tokens]
        if len(other) > 1:
            raise ValueError("ambiguous historical proposal")
        if other:
            y[i, 40 + VERBS.index(other[0])] = 1.0
    return y


def fit(inputs):
    rows, x, records = history(inputs)
    y = targets(rows)
    center, offset = x.mean(0), y.mean(0)
    x -= center
    gram, rhs = x.T @ x, x.T @ (y - offset)
    axes = np.empty_like(rhs)
    verbs = np.r_[32:38, 40:46]
    for subset, penalty in ((np.r_[0:32, 38:40], ROLE_RIDGE), (verbs, VERB_RIDGE)):
        axes[:, subset] = np.linalg.solve(gram + penalty * np.eye(1024), rhs[:, subset])
    return {"center": center, "offset": offset, "axes": axes}, records


def train(inputs, out):
    state, records = fit(inputs)
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    file = out / "q65.npz"
    np.savez_compressed(file, **state)
    info = {
        "training": records,
        "rows": sum(r["rows"] for r in records),
        "penalties": [ROLE_RIDGE, VERB_RIDGE],
        "gains": list(FIELD_GAIN),
        "model": sha(file),
        "q56": load(ROOT.parent / "q56/fit.json")["direction"],
        "q64b": load(CHECKPOINT)["sha256"],
        "reader": sha(Path(__file__)),
    }
    save(out / "fit.json", info)
    return info


def rank(scores, prior_roles, prior_sign, frames, cos):
    """Restrict the same field score to nine or 29 offers before maximizing."""
    order = np.clip(scores[39], -1.0, 1.0)
    roles = prior_roles + scores[:16] + order * scores[16:32]
    sign = (2 * prior_sign + scores[38]) / 3
    presence = float(scores[40:].sum())
    verbs = scores[32:38]
    if presence < 0.5:
        verbs = 0.5 * (verbs + scores[40:])
    values = np.array(
        [
            [
                roles[PEOPLE.index(f["actor"])] - roles[PEOPLE.index(f["recipient"])],
                verbs[VERBS.index(f["verb"])],
                sign if f["negative"] else -sign,
            ]
            for f in frames
        ]
    )
    ranking = cos + values @ np.asarray(FIELD_GAIN)
    if not np.isfinite(ranking).all():
        raise ValueError("invalid Q65 score")
    j = int(ranking.argmax())
    return j, {
        "role_margin": float(values[j, 0]),
        "sign_margin": float(sign),
        "order_margin": float(order),
        "proposal_score": presence,
        "ranking_score": float(ranking[j]),
    }


class Reader(Selector):
    """One-vector reader. The sign of a field score is never a truth certificate."""

    def __init__(self, weights, file=None):
        super().__init__(weights)
        polarity = Path(weights) / "q64b-sign.json"
        if sha(polarity) != load(CHECKPOINT)["sha256"]:
            raise ValueError("Q64b polarity mismatch")
        sign = load(polarity)
        self.axis, self.bias = np.asarray(sign["axis"]), float(sign["bias"])
        path = Path(file) if file is not None else Path(weights) / "q65.npz"
        with np.load(path, allow_pickle=False) as fp:
            state = dict(fp)
        if state.keys() != SHAPES.keys() or any(
            state[k].shape != shape or not np.isfinite(state[k]).all()
            for k, shape in SHAPES.items()
        ):
            raise ValueError("invalid Q65 checkpoint")
        self.center, self.intercept, self.fields = (
            state[k] for k in ("center", "offset", "axes")
        )

    def select(self, row, proposal, vectors):
        if proposal["route"] != "event":
            return dict(
                super().select(row, proposal, vectors), selector="q65", verified=False
            )
        opts = proposal["options"]
        if len(opts) == 9:
            if len({o["text"] for o in opts}) != 9 or any(
                o["frame"] is None or parse(o["text"]) != o["frame"] for o in opts
            ):
                raise ValueError("invalid narrow event menu")
        elif len(opts) == 29:
            checked(opts)
        else:
            raise ValueError("expected nine or 29 candidates")
        x, keys = unit(row), unit(vectors)
        if len(x) != 1 or len(keys) != len(opts):
            raise ValueError("one observation with aligned keys required")
        cos = keys @ x[0]
        if cos.max() >= ANCHOR:
            return dict(
                super().select(row, proposal, vectors), selector="q65", verified=False
            )
        _, main, cross = self.evidence(row)
        fields = (x[0] - self.center) @ self.fields + self.intercept
        j, details = rank(
            fields,
            main + cross,
            float(x[0] @ self.axis + self.bias),
            [o["frame"] for o in opts],
            cos,
        )
        return dict(
            selector="q65",
            route="event",
            reason="field-fusion",
            index=j,
            frame=opts[j]["frame"],
            caption=opts[j]["text"],
            cosine=float(cos[j]),
            verified=False,
            **details,
        )
