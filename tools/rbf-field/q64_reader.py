"""Q64. Estimate field-level switching benefits from previously labeled Q63 cases."""

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import PEOPLE
from q55_freeze import digest
from q55b_generate import parse
from q56_select import Selector
from q57_cache import stream
from q62_selector import V
from q63_predicate import Predicate
from q64_panel import ROOT

HISTORY = ROOT.parent / "q63"
TARGETS = ("actor", "verb")
FEATURES = (
    "voice",
    "presence",
    "style_gap",
    "native",
    "matched",
    "specialist",
    "role_cos",
    "verb_cos",
    "verb_linear",
    "near",
    "negative",
)
PENALTY = 16.0


def features(original, wide, x, frames, cos, base, alt):
    """Signed contrasts point toward the wide choice relative to Q56."""
    voice, main, interaction = original.evidence(x)
    _, matched, cross = wide.evidence(x)
    s = wide.state
    z = x - s["center"]
    styles = z @ s["style"]
    k = int(styles.argmax())
    specialist = (x - s["centers"][k]) @ s["axes"][k]
    a, b = PEOPLE.index(alt["actor"]), PEOPLE.index(alt["recipient"])

    def role(r):
        return r[a] - r[b]

    def best(field, value):
        return max(c for f, c in zip(frames, cos, strict=True) if f[field] == value)

    y = z @ s["field"] + s["offset"]
    return np.asarray(
        [
            voice,
            z @ wide.gate[:-1] + wide.gate[-1],
            np.diff(np.sort(styles)[-2:])[0],
            role(main + interaction),
            role(matched + cross),
            role(specialist),
            best("actor", alt["actor"]) - best("actor", alt["recipient"]),
            best("verb", alt["verb"]) - best("verb", base["verb"]),
            y[V.index(alt["verb"])] - y[V.index(base["verb"])],
            max(cos),
            float(base["negative"]),
        ]
    )


def fit_gate(rows):
    x = np.stack([r[0] for r in rows])
    y = np.asarray([r[1] for r in rows], float)
    mu = x.mean(0)
    scale = np.maximum(x.std(0), 1e-6)
    z = (x - mu) / scale
    w = np.linalg.solve(z.T @ z + PENALTY * np.eye(len(mu)), z.T @ (y - y.mean()))
    return {
        "rows": len(x),
        "wins": int((y > 0).sum()),
        "losses": int((y < 0).sum()),
        "center": mu.tolist(),
        "scale": scale.tolist(),
        "coef": w.tolist(),
        "offset": float(y.mean()),
    }


def train(archive, weights, out):
    """Only archived predictions and historical gold are eligible."""
    x, meta = stream(archive, "source")
    bank, keymeta = stream(archive, "keys")
    if (
        meta != load(HISTORY / "lists.json")["source"]
        or keymeta != load(HISTORY / "choices.json")["keys"]
    ):
        raise ValueError("Q63 input hashes changed")
    old = Selector(weights)
    wide = Predicate(weights, "wide")
    menus = load(HISTORY / "menu.json")
    picks = load(HISTORY / "picks.json")
    captions = load(HISTORY / "captions.json")
    panels = load(HISTORY / "panel.json")
    if list(bank) != captions or len(panels) != 2560:
        raise ValueError("archive mismatch")
    samples = {k: [] for k in TARGETS}
    for r in panels:
        key = digest(r["text"])
        menu = [captions[i] for i in menus[key]]
        frames = [parse(t) for t in menu]
        base, alt = [frames[picks[key][k]] for k in ("q56_29", "q62b_29")]
        if base == alt:
            continue
        v = unit(x[r["text"]])[0]
        cos = unit(np.stack([bank[t] for t in menu])) @ v
        obs = features(old, wide, v, frames, cos, base, alt)
        for field in TARGETS:
            if base[field] != alt[field]:
                truth = r["gold"][field]
                samples[field].append(
                    (obs, int(alt[field] == truth) - int(base[field] == truth))
                )
    model = {
        "features": list(FEATURES),
        "penalty": PENALTY,
        "archive": sha(HISTORY / "picks.json"),
        "gates": {k: fit_gate(samples[k]) for k in TARGETS},
    }
    save(out, model)
    return model


def estimate(obs, gate):
    return float((obs - gate["center"]) / gate["scale"] @ gate["coef"] + gate["offset"])


class Router:
    def __init__(self, weights):
        self.original = Selector(weights)
        self.wide = Predicate(weights, "wide")
        model = load(ROOT / "router.json")
        if model["features"] != list(FEATURES):
            raise ValueError("inconsistent Q64 features")
        self.gates = model["gates"]

    def select(self, row, proposal, vectors):
        original = self.original.select(row, proposal, vectors)
        if proposal["route"] != "event":
            return dict(original, selector="q64")
        opts = proposal["options"]
        if len(opts) != 29:
            raise ValueError("Q64 needs all 29 captions")
        wide = self.wide.select(row, proposal, vectors)
        base, alt = original["frame"], wide["frame"]
        x = unit(row)[0]
        cos = unit(vectors) @ x
        frames = [o["frame"] for o in opts]
        obs = features(self.original, self.wide, x, frames, cos, base, alt)
        delta = {k: estimate(obs, self.gates[k]) for k in TARGETS if base[k] != alt[k]}
        desired = dict(base)
        for k, gain in delta.items():
            if gain > 0:
                desired[k] = alt[k]
                if k == "actor":
                    desired["recipient"] = alt["recipient"]
        eligible = [i for i, f in enumerate(frames) if f == desired]
        i = max(eligible, key=lambda j: (cos[j], -j))
        return {
            "selector": "q64",
            "route": "event",
            "reason": "field-switch",
            "gains": delta,
            "index": i,
            "frame": frames[i],
            "caption": opts[i]["text"],
            "cosine": float(cos[i]),
            "verified": False,
        }
