"""Q65b. Protect Q56's narrow sender and specialize verbs for low competition.

The extra six ridge columns use only the earlier Q65 training corpus. Selection
needs one query and the original menu. Neither route certifies a source fact.
"""

from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q56_select import Selector
from q65_reader import ROOT, VERBS, history, rank, targets
from q65_reader import Reader as BaseReader

PUBLIC = ROOT.parent / "q65b"
PENALTY = 0.1
THRESHOLD = 0.4


def train(inputs, out):
    """Replay from the hash-checked numerical inputs already required by Q65."""
    examples, x, records = history(inputs)
    y = targets(examples)
    clean = y[:, 40:].sum(1) == 0
    z = x[clean] - x.mean(0)
    verbs = y[clean, 32:38]
    axes = np.linalg.solve(
        z.T @ z + PENALTY * np.eye(z.shape[1]), z.T @ (verbs - verbs.mean(0))
    )
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    file = out / "q65b.npz"
    np.savez_compressed(file, axes=axes)
    info = {
        "training": records,
        "rows": len(examples),
        "no_other_verb_rows": int(clean.sum()),
        "penalty": PENALTY,
        "threshold": THRESHOLD,
        "model": sha(file),
        "base": sha(ROOT.parent / "q65/q65.npz"),
        "reader": sha(Path(__file__)),
        "development": ["Q64 singles", "Q64b singles", "Q65", "Q65 follow-up"],
    }
    save(out / "fit.json", info)
    return info


def adapt(fields, prior, specialist, width):
    """Express Q65b's mixture in Q65 rank coordinates, keeping its sign score."""
    if width not in (9, 29):
        raise ValueError("expected nine or 29 candidates")
    low = fields[40:].sum() < THRESHOLD
    scores = fields.copy()
    if low:
        # Average Q56 direction (twice the role gain) and Q65 direction.
        scores[:32] *= 0.5
        prior = 1.5 * prior
        # Every predicate can occur with either sign and sender only at 29.
        scores[32:38] = specialist * (2 if width == 29 else 1)
    # Explicitly route the chosen predicate through the target-only branch of
    # rank(). Keep real background mass in the trace, never the branch flag.
    scores[40:] = 0
    scores[40] = 1
    return scores, prior, low


class Reader(BaseReader):
    def __init__(self, weights, file=None, *, specialist=None):
        base = Path(weights) / "q65.npz" if file is None else Path(file)
        if file is None and not base.exists():
            base = ROOT.parent / "q65/q65.npz"
        super().__init__(weights, base)
        path = Path(weights) / "q65b.npz" if specialist is None else Path(specialist)
        if specialist is None and not path.exists():
            path = PUBLIC / "q65b.npz"
        receipt = load(PUBLIC / "fit.json")
        if sha(base) != receipt["base"] or sha(path) != receipt["model"]:
            raise ValueError("Q65b checkpoint mismatch")
        with np.load(path, allow_pickle=False) as fp:
            axes = fp["axes"]
            if (
                fp.files != ["axes"]
                or axes.shape != (1024, len(VERBS))
                or not np.isfinite(axes).all()
            ):
                raise ValueError("invalid Q65b specialist")
            self.specialist = axes

    def select(self, row, proposal, vectors):
        # Reuse full menu validation, non-event handling and exact-match guard.
        result = super().select(row, proposal, vectors)
        if result["reason"] != "field-fusion":
            return dict(result, selector="q65b")
        opts = proposal["options"]
        # Reuse Q65 only when its own target-only branch is active too.
        if len(opts) == 29 and result["proposal_score"] >= max(THRESHOLD, 0.5):
            return dict(result, selector="q65b", specialist=False)
        ids = list(range(len(opts)))
        if len(opts) == 9:
            baseline = Selector.select(self, row, proposal, vectors)
            sender = baseline["frame"]["actor"]
            ids = [i for i in ids if opts[i]["frame"]["actor"] == sender]
        x = unit(row)[0]
        cos = unit(vectors) @ x
        _, main, cross = self.evidence(row)
        centered = x - self.center
        fields, prior, low = adapt(
            centered @ self.fields + self.intercept,
            main + cross,
            centered @ self.specialist,
            len(opts),
        )
        k, details = rank(
            fields,
            prior,
            float(x @ self.axis + self.bias),
            [opts[i]["frame"] for i in ids],
            cos[ids],
        )
        details["proposal_score"] = result["proposal_score"]
        j = ids[k]
        return dict(
            selector="q65b",
            route="event",
            reason="fixed-sender" if len(opts) == 9 else "field-fusion",
            index=j,
            frame=opts[j]["frame"],
            caption=opts[j]["text"],
            cosine=float(cos[j]),
            verified=False,
            specialist=bool(low),
            **details,
        )
