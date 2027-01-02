"""Out-of-vocabulary predicate transfer and independent receiver, plus register controls."""

import hashlib, json, sys, re
from pathlib import Path
from itertools import permutations
import numpy as np
from integration_data import save, unit, chart
from transport_data import r, data
from transport_roles import Transport

verbs = "show receive file issue note name start enjoy need chase recover ruin provide save transform pick walk find hire try".split()
names = ["Ari", "Bea", "Cole", "Devi"]


def records(src):
    raw = src.read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "e266e515a0a7547657ed3d90d9ba46487d6bd251f27ad4269d4e8a427c8555cd"
    ):
        raise ValueError("EWT edition")
    # Freeze external clause frames and replace subject/object noun phrases with roster entities.
    frames = {}
    for block in raw.decode().strip().split("\n\n"):
        rows = [
            s.split("\t")
            for s in block.splitlines()
            if s[:1].isdigit() and s.split("\t")[0].isdigit()
        ]
        for v in rows:
            if (
                v[3] != "VERB"
                or v[7] != "root"
                or v[4] not in ["VBD", "VBZ"]
                or not 6 < len(rows) < 24
            ):
                continue
            if not any(r[3] == "VERB" and r != v for r in rows):
                continue
            if v[2] not in verbs or v[2] in frames:
                continue
            g = {i[7]: i[0] for i in rows if i[6] == v[0]}
            if not {"nsubj", "obj"} <= g.keys():
                continue

            def subtree(k):
                return {k}.union(*(subtree(i[0]) for i in rows if i[6] == k))

            drop = subtree(g["nsubj"]) | subtree(g["obj"])
            tok = {g["nsubj"]: "X", g["obj"]: "Y"}
            phrase = " ".join(
                tok.get(i[0], i[1].lower())
                for i in rows
                if i[0] in tok or i[0] not in drop
            )
            if not re.fullmatch("[a-zA-Z ]+[ .!?]*", phrase) or len(phrase.split()) < 5:
                continue
            phrase = phrase.strip(" .!?") + "."
            if not re.search(r"\b" + v[1].lower() + r"\b", phrase):
                continue
            try:
                r.bind(phrase.replace("X", names[0]).replace("Y", names[1]), names)
            except ValueError:
                continue
            frames[v[2]] = (
                phrase,
                v[1].lower(),
                next(
                    s[12:] for s in block.splitlines() if s.startswith("# sent_id = ")
                ),
            )
    result = []
    for i, (lemma, (q, verb, sid)) in enumerate(frames.items()):
        a, b = names[i % 4], names[(i + 1) % 4]
        for u, v in ((a, b), (b, a)):
            result.append([q.replace("X", u).replace("Y", v), u, verb, v, sid])
    return result


def prepare(dest):
    rows = records(dest / "ewt")
    actions = sorted({v for q, a, v, b, sid in rows})
    queries = [q for q, *_ in rows]
    markers = sorted({s for q in queries for s in r.probes(q, r.bind(q, names))})
    data.save(dest / "external.json", queries + markers + data.anchors(names))
    # Both orders of all pairs, all verbs, constant roster and disjoint receiver wording.
    triples = [[a, v, b] for a, b in permutations(names, 2) for v in actions]
    anchor = [f"{a} {v} {b}." for a, v, b in triples]
    send = [f"It was {a} who {v} {b}." for a, v, b in triples]
    data.save(dest / "independent.json", anchor + send)
    return queries, actions, triples


def bank(dest, name, width):
    return unit(
        np.fromfile(dest / (name + ".f32"), "<f4").astype(float).reshape(-1, width)
    )


def score(dest):
    queries, actions, triples = prepare(dest)
    table = dict(
        zip(
            data.read(dest / "external.json"), bank(dest, "external", 1024), strict=True
        )
    )
    A = np.stack([table[t] for t in data.anchors(names)])
    predictions = Transport().infer(
        queries, np.stack([table[t] for t in queries]), table, A, names
    )
    vectors = bank(dest, "independent", 768)
    left, right = np.split(vectors, 2)
    read = (right @ left.T).argmax(1)
    out = []
    for q, z in zip(queries, predictions, strict=True):
        hits = [v for v in actions if re.search(r"\b" + v + r"\b", q)]
        proposed = None
        if len(hits) == 1 and z["proposals"]["full"]:
            a, _, b = z["proposals"]["full"]
            proposed = [a, hits[0], b]
        received = triples[read[triples.index(proposed)]] if proposed else None
        out.append((proposed, received))
    gold = records(dest / "ewt")
    result = []
    for (_, a, v, b, sid), (pred, got) in zip(gold, out, strict=True):
        result.append(
            dict(
                source=sid,
                decoded=pred == [a, v, b],
                returned=got == [a, v, b],
                abstain=pred is None,
            )
        )
    save("external.json", dict(actions=actions, items=result))


def register(dest):
    o = data.read(dest / "onto.json")
    if (
        o["provenance"]["content_sha256"]
        != "f23a1debb1e974a27751b0a24aaffe2050acabe54069f1285ec01e5efe16ffd6"
    ):
        raise ValueError("vocabulary drift")
    from ontology_open import deregister

    x = bank(dest, "onto", 1024)
    v = np.array(o["vocab"])
    y = np.array(o["concept"])
    ref = np.where(np.array(o["split"]) == "reference")[0]
    a = deregister(x, v, ref)
    out = {}
    for name, z in [
        ("native", x),
        ("lens", chart(x, ref)),
        ("center", a),
        ("centerLens", chart(a, ref)),
    ]:
        pairs = []
        for i, l in enumerate(y):
            if i in ref or not l:
                continue
            choices = ref[(v[ref] != v[i]) & (y[ref] != None)]
            if l in y[choices]:
                pairs.append(y[choices[(z[choices] @ z[i]).argmax()]] == l)
        idx = np.setdiff1d(np.arange(len(x)), ref)
        out[name] = dict(
            n=len(pairs),
            concept=sum(pairs),
            vocabulary=(v[ref[(z[idx] @ z[ref].T).argmax(1)]] == v[idx]).sum(),
            field=len(idx),
        )
    save("register.json", out)


if __name__ == "__main__":
    {"prepare": prepare, "score": score, "register": register}[sys.argv[1]](
        Path(sys.argv[2])
    )
