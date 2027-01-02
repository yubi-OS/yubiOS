"""A source-assisted transfer reader fitted from a development packet only.

This file and the lossless SSM codec run in a temporary directory. No weights,
pretrained tokenizers, proper noun list, predicate list or evaluation metadata.
"""

import hashlib
import json
import re
import sys
from itertools import product
from pathlib import Path

import numpy as np
import ssm_codec

NUM = {
    w: i
    for i, w in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        ]
    )
}
NUM.update(a=1, an=1)
MARKERS = {"to", "from", "by", "with", "for"}
AUX = {
    "did",
    "does",
    "do",
    "not",
    "no",
    "never",
    "was",
    "were",
    "is",
    "has",
    "had",
    "have",
    "been",
}
ORDER = ("actor", "recipient", "verb", "item", "count", "negative")


def sha(x):
    return hashlib.sha256(
        json.dumps(
            x,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1.0e-12)


def slots(text):
    """A narrow single-event grammar. Copy surfaces, never consult a bank of names."""
    s = re.sub(r", [^,]+, ", " ", text.strip().rstrip("."))
    w = s.replace(",", " , ").split()
    low = [v.lower() for v in w]
    nums = [i for i, t in enumerate(low) if t.isdecimal() or t in NUM]
    if len(nums) != 1 or "?" in text:
        return None
    k = nums[0]
    entities = []
    starts = []
    used = set()
    i = 0
    while i < len(w):
        if w[i][0].isupper() and low[i] not in MARKERS | set(NUM) | AUX:
            a = i
            i += 1
            while i < len(w) and (
                w[i][0].isupper()
                or (low[i] == "of" and i + 1 < len(w) and w[i + 1][0].isupper())
            ):
                i += 1
            entities.append(" ".join(w[a:i]))
            starts.append(a)
            used.update(range(a, i))
        else:
            i += 1
    if len(entities) != 2 or entities[0] == entities[1]:
        return None
    end = k + 1
    while (
        end < len(w)
        and end not in used
        and low[end]
        not in MARKERS | AUX | {",", "at", "on", "in", "during", "before", "after"}
    ):
        end += 1
    remaining = [
        i
        for i, t in enumerate(low)
        if i not in used
        and not k <= i < end
        and t not in MARKERS | AUX | {",", "the", "and", "of"}
    ]
    if end == k + 1 or not remaining:
        return None
    verb = remaining[0]
    cues = [low[i - 1] if i and low[i - 1] in MARKERS else "" for i in starts]
    return {
        "names": entities,
        "verb": low[verb],
        "item": " ".join(w[k + 1 : end]),
        "count": int(low[k]) if low[k].isdecimal() else NUM[low[k]],
        "negative": bool(set(low) & {"not", "never", "no"}),
        "cues": cues,
        "passive": bool(set(low) & {"was", "were", "been"}),
        "order": "".join(
            key for _, key in sorted(zip([*starts, verb, k], "ABVN", strict=True))
        ),
    }


def encode(z):
    """Unit sphere of grammar. No coordinates carry literal name or predicate IDs."""
    x = np.zeros(1024)
    x[0] = 1
    if z is None:
        x[-1] = 2
    else:
        a, b = z["cues"]
        x[1:6] = [
            2 * (2 * z["negative"] - 1),
            z["passive"],
            z["count"] == 1,
            "N" == z["order"][0],
            z["order"].index("V") < z["order"].index("B"),
        ]
        # The sign of a case marker reverses when the participant order reverses.
        for j, key in enumerate(sorted(MARKERS)):
            x[6 + j] = 2 * ((a == key) - (b == key))
        for i, c in enumerate(z["order"]):
            x[12 + 4 * i + "ABVN".index(c)] = 0.5
        for feature in (
            z["order"],
            *["slot" + str(i) + m for i, m in enumerate(z["cues"]) if m],
        ):
            x[32 + int(sha(feature)[:8], 16) % 990] += 0.5
    return unit(x).astype("<f4")


def packet(s):
    z = slots(s)
    x = encode(z)
    b = ssm_codec.pack(s, x)
    recovered, v = ssm_codec.unpack(b)
    if s != recovered or x.tobytes() != v.tobytes():
        raise ValueError("packet drift")
    return slots(recovered), unit(v.astype(float)), hashlib.sha256(b).hexdigest()


def chart(x, pole):
    u = x @ pole
    return (x - u[..., None] * pole) / np.maximum(1 + u[..., None], 1.0e-10)


def lens(x, pole, power):
    z = chart(x, pole) * power
    n = (z * z).sum(-1, keepdims=True)
    return (2 * z + (1 - n) * pole) / (1 + n)


def fit(rows):
    converted = [packet(r["text"]) for r in rows]
    x = np.stack([v for _, v, _ in converted])
    y = []
    for (z, _, _), r in zip(converted, rows, strict=True):
        f = r["frame"]
        if (
            z is None
            or set(z["names"]) != {f["actor"], f["recipient"]}
            or z["item"] != f["item"]
        ):
            raise ValueError("missing training structure")
        y.append([z["names"][0] == f["actor"], f["negative"], z["count"] == f["count"]])
    y = 2 * np.array(y, float) - 1
    pole = unit(x.mean(0))
    power = 1 / np.sqrt(np.mean(np.sum(chart(x, pole) ** 2, axis=1)))
    projected = lens(x, pole, power)
    mu = x.mean(0)
    _, s, v = np.linalg.svd(x - mu, full_matrices=False)
    fraction = np.cumsum(s**2) / sum(s**2)
    d = int(np.searchsorted(fraction, 0.95)) + 1
    # Store projection energy and a sign-free focus subspace via its Gram operator.
    focus = v[:d].T
    ridge = x.T @ np.linalg.solve(x @ x.T + 0.25 * np.eye(len(x)), y)
    # Occupancy uses equal mass for the four role/polarity classes.
    group = ((y[:, 0] > 0) * 2 + (y[:, 1] > 0)).astype(int)
    membership = np.eye(4)[group]
    if (membership.sum(0) == 0).any():
        raise ValueError("incomplete training classes")
    prior = membership / membership.sum(0)
    shuffled = prior[np.random.default_rng(250).permutation(len(x))]
    return {
        "native": x,
        "lensed": projected,
        "targets": y,
        "pole": pole,
        "power": np.array(power),
        "ridge": ridge,
        "mean": mu,
        "focus": focus,
        "spectrum": s,
        "prior": prior,
        "shuffled": shuffled,
    }


def predict(model, s, blend):
    z, x, checksum = packet(s)
    report = {
        "packet": checksum,
        "source": sha(s),
        "options": [],
        "index": None,
        "choice": None,
    }
    if z is None:
        return report
    native = model["native"] @ x
    projected = lens(x, model["pole"], model["power"])
    lensed = model["lensed"] @ projected
    kernel = np.exp(4 * (lensed - 1))
    ridge = x @ model["ridge"]
    classes = np.array([[-1, -1], [-1, 1], [1, -1], [1, 1]])

    def vote(prior):
        mass = kernel @ prior
        return mass / mass.sum()

    p = vote(model["prior"])
    margins = ridge.copy()
    margins[:2] = blend * ridge[:2] + (1 - blend) * (p @ classes)
    # Crossing edits, not sequential overrides. Compare against the literal count.
    options = []
    for first, neg, keep in product((True, False), (False, True), (True, False)):
        a, b = z["names"] if first else z["names"][::-1]
        fact = {
            "actor": a,
            "recipient": b,
            "verb": z["verb"],
            "count": z["count"] + int(not keep),
            "negative": neg,
            "item": z["item"],
        }
        signed = 2 * np.array([first, neg, keep], float) - 1
        options.append({"fact": fact, "score": float(signed @ margins)})
    index = int(np.argmax([q["score"] for q in options]))
    return {
        **report,
        "options": options,
        "index": index,
        "choice": options[index]["fact"],
        "ridge": ridge.tolist(),
        "occupancy": p.tolist(),
        "shuffle": vote(model["shuffled"]).tolist(),
        "margin": margins.tolist(),
        "focus_norm": float(np.linalg.norm((x - model["mean"]) @ model["focus"])),
        "native_first": float(native[0]),
        "native_delta": (native - native[0]).tolist(),
        "lens_first": float(lensed[0]),
        "lens_delta": (lensed - lensed[0]).tolist(),
    }


def render(s, choice):
    a, b = choice["actor"], choice["recipient"]
    v = ("did not " if choice["negative"] else "") + choice["verb"]
    obj = f"{choice['count']} {choice['item']}"
    if "from" in slots(s)["cues"]:
        return f"From {a}, {b} {v} {obj}."
    return f"{a} {v} to {b} {obj}."


def train(dev, weights, receipt):
    if set(dev) != {"train", "calibration"}:
        raise ValueError("unexpected partition")
    model = fit(dev["train"])
    losses = []
    for blend in (0.0, 0.5, 1.0):
        loss = 0.0
        for r in dev["calibration"]:
            row = predict(model, r["text"], blend)
            if not row["choice"]:
                loss += 3.0
                continue
            y = r["frame"]
            a = slots(r["text"])
            target = (
                2
                * np.array(
                    [
                        a["names"][0] == y["actor"],
                        y["negative"],
                        a["count"] == y["count"],
                    ],
                    float,
                )
                - 1
            )
            loss += np.sum((np.asarray(row["margin"]) - target) ** 2)
        losses.append(float(loss))
    blend = max((0.0, 0.5, 1.0), key=lambda b: (-losses[int(2 * b)], b))
    model["blend"] = np.array(blend)
    np.savez_compressed(weights, **model)
    receipt.write_text(
        json.dumps(
            {
                "train": sha(dev["train"]),
                "calibration": sha(dev["calibration"]),
                "consumed": {k: [r["id"] for r in dev[k]] for k in dev},
                "losses": losses,
                "blend": blend,
                "focus": model["focus"].shape[1],
                "power": float(model["power"]),
                "arrays": {k: list(x.shape) for k, x in model.items()},
            },
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )


def infer(model, s):
    blend = float(model["blend"])
    first = predict(model, s, blend)
    if first["choice"] is None:
        return {"direct": first, "caption": None, "return": None}
    caption = render(s, first["choice"])
    back = predict(model, caption, blend)
    return {"direct": first, "caption": caption, "return": back}


if __name__ == "__main__":
    mode = sys.argv[1]
    x = json.load(sys.stdin)
    if mode == "fit":
        train(x, Path("fit.npz"), Path("fit.json"))
    elif mode == "read":
        if not all(isinstance(r, str) for r in x):
            raise ValueError("text only")
        with np.load("fit.npz", allow_pickle=False) as f:
            model = dict(f)
        json.dump(
            [infer(model, s) for s in x],
            sys.stdout,
            allow_nan=False,
            separators=(",", ":"),
        )
    else:
        raise ValueError("unknown command")
