"""Build the auxiliary split without consulting decoder predictions."""

from pathlib import Path
import json, zipfile, sys, hashlib, itertools
import numpy as np
from integration_data import c, get, unit, occupations
from ordered_train import digest
from external_readers import records


def extra(w):
    reserved = {r["text"].strip().casefold() for r in c.bank()[0]}
    for p in (w / "glosses").glob("*.txt"):
        reserved.update(t.strip().casefold() for t in json.loads(p.read_text()))
    reserved.update(
        t.strip().casefold() for t in json.loads((w / "word.json").read_text())
    )
    out = []
    with zipfile.ZipFile(w / "wordnet.zip") as z:
        for cat in ["verb", "adj", "adv"]:
            rows = sorted(
                z.read("wordnet/data." + cat).decode().splitlines(),
                key=lambda s: hashlib.sha256(s.encode()).digest(),
            )
            n = 0
            for row in rows:
                if not row[:1].isdigit():
                    continue
                s = row.split(" | ", 1)[1].strip()
                if 25 <= len(s) <= 145 and s.casefold() not in reserved:
                    reserved.add(s.casefold())
                    out.append(s)
                    n += 1
                    if n == 160:
                        break
            assert n == 160
    # Fresh parallel numbers and signs without using held-out identifiers.
    for j in range(40):
        a, b = 7 + j, 83 - j
        for i, k in [(a, b), (b, a)]:
            out.append(f"Gauge P reads {i} mm while gauge Q reads {k} mm.")
    return out


def challenge():
    # Unseen combinations and predicates, paired order, unseen surface forms.
    out = []
    for i, (a, b, v) in enumerate(
        [
            ("Lina", "Otis", "mentored"),
            ("Kai", "Juno", "saluted"),
            ("Zed", "Sumi", "chauffeured"),
            ("Noor", "Tess", "escorted"),
            ("Adele", "Enzo", "outscored"),
            ("Hugo", "Nia", "rejoined"),
        ]
    ):
        for x, y in [(a, b), (b, a)]:
            for s in [
                f"After the meeting ended, {x} {v} {y} while the team waited.",
                f"When the visitors arrived, {y} was {v} by {x}.",
            ]:
                out.append((s, x, v, y))
    return out


def prepare(w):
    (w / "additional.json").write_text(json.dumps(extra(w)))
    (w / "challenge.json").write_text(json.dumps([r[0] for r in challenge()]))


def pairs(w):
    rr = get("relations/train-receipt.json")
    p = c.ROOT / "relations/train.f32"
    assert digest(p) == rr["sha256"]
    X = np.fromfile(p, "<f4").reshape(-1, 1024)[:288]
    ss = rr["texts"][:288]
    news = extra(w)
    assert json.loads((w / "additional.json").read_text()) == news
    x = np.fromfile(w / "additional.f32", "<f4").reshape(len(news), 1024)
    rows, bank, ref, test = c.bank()
    texts = ss + news + [rows[i]["text"] for i in ref]
    avoid = [rows[i]["text"] for i in test] + [
        r[0] for r in records(w / "ewt") + challenge()
    ]
    assert not set(t.strip().casefold() for t in texts) & set(
        t.strip().casefold() for t in avoid
    )
    return c.unit(np.vstack([X, x, bank[ref]])), texts


def field(w):
    rows, x, ref, test = c.bank()
    assert json.loads((w / "challenge.json").read_text()) == [r[0] for r in challenge()]
    return c.unit(
        np.vstack(
            [
                x[test],
                np.fromfile(w / "external.f32", "<f4").reshape(-1, 1024)[:12],
                np.fromfile(w / "challenge.f32", "<f4").reshape(-1, 1024),
                np.fromfile(w / "word.f32", "<f4").reshape(-1, 1024)[-24:],
            ]
        )
    )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
