"""Transport verified evidence with a bit-exact vector. Separate unsupported prose."""

import argparse, hashlib, json, struct
from pathlib import Path
import numpy as np
from vector_codec import encode, decode, canonical
from grounded import expand, fingerprint
from integration_data import get, save, c
from itertools import permutations
from subword_bridge import improve


def render(e):
    if not e:
        return None
    if (
        not isinstance(e, dict)
        or not isinstance(e.get("source"), str)
        or not e["source"].strip()
    ):
        raise ValueError("evidence source")
    keys = set(e) - {"source", "vector_sha256"}
    if keys == {"concepts", "templates", "verified"}:
        k = e["verified"]
        if k is None:
            return None
        if type(k) != int or k not in (0, 1):
            raise ValueError("clause selector")
        return expand(e["concepts"], e["templates"])[k]
    if keys == {"actor", "verb", "patient"}:
        a, v, b = [e[t] for t in ("actor", "verb", "patient")]
        if (
            not all(isinstance(s, str) and s.isalpha() for s in (a, v, b))
            or a.casefold() == b.casefold()
        ):
            raise ValueError("single-token triple")
        return f"It was {a} who {v} {b}."
    if keys == {"identifier", "value"}:
        k, v = e["identifier"], e["value"]
        if not isinstance(k, str) or not k.strip() or type(v) != int:
            raise ValueError("identifier and integer required")
        return f"{k} = {v}"
    raise ValueError("unsupported evidence")


def packet(x, e=None):
    digest = fingerprint(x)
    if e is not None and (not isinstance(e, dict) or e.get("vector_sha256") != digest):
        raise ValueError("wrong evidence binding")
    render(e)
    body = canonical(e)
    if len(body) > 65536:
        raise ValueError("evidence size")
    raw = struct.pack("<I", len(body)) + body + encode(np.asarray(x, "<f4")[None])
    return b"EV01" + hashlib.sha256(raw).digest() + raw


def read(blob):
    if (
        len(blob) < 40
        or blob[:4] != b"EV01"
        or hashlib.sha256(blob[36:]).digest() != blob[4:36]
    ):
        raise ValueError("packet")
    length = struct.unpack_from("<I", blob, 36)[0]
    if length > 65536:
        raise ValueError("evidence size")
    e = json.loads(blob[40 : 40 + length])
    vectors = decode(blob[40 + length :])
    if vectors.shape != (1, 1024):
        raise ValueError("row count")
    x = vectors[0]
    if e is not None and (
        not isinstance(e, dict) or e.get("vector_sha256") != fingerprint(x)
    ):
        raise ValueError("binding mismatch")
    return x, e, render(e)


def evaluate(root):
    from external_readers import records, names

    rows, x, _, held = c.bank()
    ids = {rows[i]["term"]: i for i in held}
    clauses = abstain = overhead = 0
    for card in get("grounded/cards.json"):
        vec = x[ids[card["term"]]]
        if (
            hashlib.sha256(rows[ids[card["term"]]]["text"].encode()).hexdigest()
            != card["source_sha256"]
        ):
            raise ValueError("wrong card source")
        ev = {k: card[k] for k in ("concepts", "templates", "verified")}
        ev.update(source=card["source_sha256"], vector_sha256=fingerprint(vec))
        p = packet(vec, ev)
        z, info, text = read(p)
        assert z.tobytes() == vec.tobytes() and info == ev
        overhead += len(p) - len(encode(vec[None]))
        clauses += text == card["templates"][card["verified"]].format(*card["concepts"])
        abstain += read(packet(vec, dict(ev, verified=None)))[2] is None

    # Positive control with supplied roles. Remove access to the packet at the receiver.
    test = records(root / "ewt")
    verbs = sorted({item[2] for item in test})
    triples = [(a, v, b) for a, b in permutations(names, 2) for v in verbs]
    strings = json.loads((root / "independent.json").read_text())
    X = np.fromfile(root / "independent.f32", "<f4").reshape(len(strings), 768)
    X = X.astype(float) / np.linalg.norm(X.astype(float), axis=1, keepdims=True)
    anchor = {i: f"{i[0]} {i[1]} {i[2]}." for i in triples}
    table = dict(zip(strings, X, strict=True))
    refs = np.stack([table[anchor[i]] for i in triples])
    ext = np.fromfile(root / "external.f32", "<f4").reshape(-1, 1024)
    direct = swapped = protected = 0
    for vec, (_, a, v, b, source) in zip(ext[: len(test)], test, strict=True):
        ev = dict(
            source=source, vector_sha256=fingerprint(vec), actor=a, verb=v, patient=b
        )
        t = read(packet(vec, ev))[2]
        rev = read(packet(vec, dict(ev, actor=b, patient=a)))[2]
        recognize = lambda s: triples[(refs @ table[s]).argmax()]
        direct += recognize(t) == (a, v, b)
        swapped += recognize(rev) == (b, v, a)
        # Present the swapped vector itself as target, the strongest possible cosine lure.
        keep = improve(
            None,
            [t, rev],
            table[rev],
            lambda ss: [table[s] for s in ss],
            role=lambda s: float(recognize(s) == (a, v, b)),
        )
        assert keep and keep[0] == t
        for order in ([rev, t], [t, rev], [rev]):
            check = improve(
                None,
                order,
                table[rev],
                lambda ss: [table[s] for s in ss],
                role=lambda s: float(recognize(s) == (a, v, b)),
            )
            assert (check[0] if check else None) == (t if t in order else None)
        protected += 1
    save(
        "verified.json",
        dict(
            suppliedClauses=clauses,
            missingAbstentions=abstain,
            extraBytes=overhead,
            receiver=direct,
            reverseControl=swapped,
            roleGuard=protected,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["pack", "read", "evaluate"])
    p.add_argument("src", type=Path)
    p.add_argument("--evidence", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.cmd == "evaluate":
        evaluate(a.src)
    elif a.cmd == "pack":
        if not a.out:
            p.error("supply --out")
        raw = packet(
            np.fromfile(a.src, "<f4"),
            json.loads(a.evidence.read_text()) if a.evidence else None,
        )
        with a.out.open("xb") as f:
            f.write(raw)
    else:
        x, e, t = read(a.src.read_bytes())
        if a.out:
            with a.out.open("xb") as f:
                f.write(x.tobytes())
        print(json.dumps(dict(evidence=e, statement=t)))
