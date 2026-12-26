"""Strict source side channel. A supplied claim is never inferred from cosine."""

from pathlib import Path
import argparse, json, re, hashlib
import numpy as np
from vector_codec import encode, decode, canonical


def fingerprint(vector):
    v = np.asarray(vector, dtype="<f4")
    if v.shape != (1024,) or not np.isfinite(v).all() or not v.any():
        raise ValueError("expected one finite nonzero float32 vector")
    return hashlib.sha256(v.tobytes()).hexdigest()


def atom(s):
    if (
        type(s) is not str
        or not re.fullmatch(r"[\w][\w '-]{0,79}", s)
        or s.strip() != s
    ):
        raise ValueError("expected one identifier or short name")
    return s


def render(claims):
    if type(claims) is not list or len(claims) > 128:
        raise ValueError("claim count")
    if not claims:
        return None
    keys = {}
    relations = {}
    texts = []
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError("claim")
        fields = set(claim)
        if fields == {"variable", "unit", "value"}:
            k = atom(claim["variable"])
            u = claim["unit"]
            v = claim["value"]
            if (
                type(v) is not int
                or abs(v) > 10**40
                or not re.fullmatch(r"[a-zA-Z%]{0,16}", u)
            ):
                raise ValueError("quantity")
            if k in keys and keys[k] != (v, u):
                raise ValueError("conflict")
            keys[k] = (v, u)
        elif fields == {"event", "actor", "verb", "patient", "negative"}:
            ev = atom(claim["event"])
            a, v, b = [atom(claim[k]) for k in ["actor", "verb", "patient"]]
            if type(claim["negative"]) is not bool or a.casefold() == b.casefold():
                raise ValueError("ambiguous roles")
            data = (a, v, b, claim["negative"])
            if ev in relations and relations[ev] != data:
                raise ValueError("conflict")
            relations[ev] = data
        else:
            raise ValueError("unknown claim")
    for ev, (a, v, b, n) in sorted(relations.items()):
        texts.append(f"{ev} — " + ("It is false that " if n else "") + f"{a} {v} {b}.")
    for k, (v, u) in sorted(keys.items()):
        texts.append(f"{k} = {v}" + (" " + u if u else "") + ".")
    if len(keys) == 2:
        a, b = sorted(keys)
        (x, u), (y, v) = keys[a], keys[b]
        if u == v:
            texts.append(a + (" < " if x < y else " > " if x > y else " = ") + b + ".")
    return " ".join(texts) or None


def pack(x, e):
    if (
        set(e) != {"source", "vector_sha256", "claims"}
        or not isinstance(e["source"], str)
        or not e["source"].strip()
        or e["vector_sha256"] != fingerprint(x)
    ):
        raise ValueError("source binding")
    render(e["claims"])
    meta = canonical(e)
    if len(meta) > 65536:
        raise ValueError("metadata")
    body = len(meta).to_bytes(4, "little") + meta + encode(np.asarray(x, "<f4")[None])
    return b"EV02" + hashlib.sha256(body).digest() + body


def unpack(packet):
    if (
        len(packet) < 40
        or packet[:4] != b"EV02"
        or hashlib.sha256(packet[36:]).digest() != packet[4:36]
    ):
        raise ValueError("damaged")
    size = int.from_bytes(packet[36:40], "little")
    if not 0 < size <= 65536:
        raise ValueError("length")
    e = json.loads(packet[40 : 40 + size])
    x = decode(packet[40 + size :])
    if (
        x.shape != (1, 1024)
        or e.get("vector_sha256") != fingerprint(x[0])
        or not isinstance(e.get("source"), str)
        or not e["source"].strip()
        or set(e) != {"source", "vector_sha256", "claims"}
    ):
        raise ValueError("binding mismatch")
    return x[0], e, render(e["claims"])


def ordered_heads(tokens, mask, weights, query):
    """Late interaction plus positional moment. Explicitly optional encoder evidence."""
    t = np.asarray(tokens, float)
    mask = np.asarray(mask)
    w = np.asarray(weights, float)
    q = np.asarray(query, float)
    if (
        t.ndim != 2
        or mask.dtype != bool
        or mask.shape != (len(t),)
        or w.shape != mask.shape
        or q.ndim != 2
        or t.shape[1] != q.shape[1]
        or not len(q)
        or not mask.any()
    ):
        raise ValueError("head shape")
    t = t[mask]
    w = w[mask]
    if (
        not all(np.isfinite(v).all() for v in [t, w, q])
        or np.any(w < 0)
        or w.sum() <= 0
    ):
        raise ValueError("nonfinite or zero mass")

    def normalize(a):
        n = np.linalg.norm(a, axis=1, keepdims=True)
        if (n == 0).any():
            raise ValueError("zero token")
        return a / n

    t = normalize(t)
    q = normalize(q)
    sim = q @ t.T
    alignment = sim.argmax(1)
    return dict(
        late=float(sim.max(1).mean()),
        ordered=bool(np.all(np.diff(alignment) > 0)),
        positions=alignment.tolist(),
        moment=((w / w.sum() * np.linspace(-1, 1, len(t))) @ t).tolist(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["pack", "read"])
    p.add_argument("input", type=Path)
    p.add_argument("--evidence", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if a.mode == "pack":
        if not a.output or not a.evidence:
            p.error("provide --output and --evidence")
        payload = pack(np.fromfile(a.input, "<f4"), json.loads(a.evidence.read_text()))
        with a.output.open("xb") as f:
            f.write(payload)
    else:
        x, e, s = unpack(a.input.read_bytes())
        if a.output:
            with a.output.open("xb") as f:
                f.write(x.tobytes())
        print(json.dumps(dict(supplied=e, statement=s, abstain=s is None)))
