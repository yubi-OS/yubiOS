"""Bounded verb editing from one embedding and frozen reference prototypes."""

import argparse
import json
from pathlib import Path

import numpy as np
from q53_data import load, save, sha
from q54_decoder import unit
from q55_generate import ROUTES, evidence
from q55b_generate import Generator, parse
from q66_expand import FORMS
from q66_switch import archive, matrix
from q66b_reader import EXTRA
from q66c_keys import add
from q66c_scenarios import TRIAL

LEX = {**FORMS, **EXTRA}
VERBS = tuple(LEX)
ROWS = [80 * i + d for i in range(16) for d in (0, 6, 12, 18)] + list(range(5120, 5280))
REFS = [
    s.format(word)
    for s in ("Tess {} 9 tickets to Omar.", "Priya {} 4 books to Kai.")
    for word in LEX.values()
]


def initial():
    rows = load(TRIAL / "orders.json")
    words = load(TRIAL / "captions.json")
    for i in ROWS:
        if rows[i] is None:
            yield None, None
            continue
        mapping, menus, *_ = rows[i]
        yield tuple(words[menus[mapping[a]][0][menus[mapping[a]][1]]] for a in (0, -1))


def bank(base):
    b = archive(base / "primary")
    for folder in ["prior", "trial"]:
        for name in ["keys", "feedback"]:
            add(b, base / folder, name)
    return b


def references(base):
    b = bank(base)
    save(
        base / "extension" / "refs.json",
        REFS + sorted({t for pair in initial() for t in pair if t and t not in b}),
    )


def streams(base):
    src = base / "trial"
    raw = np.vstack([matrix(src / "reports.f32", 5120), matrix(src / "open.f32", 160)])
    return unit(raw[ROWS])


def edit(frame, verb):
    if verb not in LEX:
        raise ValueError("unavailable edit")
    v = "did not " + verb if frame["negative"] else LEX[verb]
    return f"{frame['actor']} {v} {frame['count']} {frame['item']} to {frame['recipient']}."


def setup(keys):
    if len(keys) != len(REFS):
        raise ValueError("reference shape")
    a, b = np.split(unit(keys), 2)
    u, v = a - a.mean(0), b - b.mean(0)
    # Dual form avoids fitting a 1024 by 1024 map on 56 references.
    coef = np.linalg.solve(u @ u.T + 0.03 * np.eye(len(u)), v)
    return (a + b) / 2, b, u, coef


def rank(state, arm, residual, verb):
    avg, b, u, coef = state
    if arm == "residual":
        score_vec = residual
        prototype = avg
    elif arm == "alignment":
        score_vec = (residual @ u.T) @ coef
        prototype = b
    else:
        raise ValueError("method")
    changes = prototype - prototype[verb]
    norm = np.linalg.norm(score_vec) * np.linalg.norm(changes, axis=1)
    angles = np.divide(
        changes @ score_vec, norm, out=np.zeros_like(norm), where=norm > 1e-15
    )
    return np.round(angles, 12)


def pick(angles, excluded, count):
    if len(angles) != len(LEX) or not np.isfinite(angles).all():
        raise ValueError("rank evidence")
    return [int(i) for i in np.argsort(-angles, kind="stable") if i not in excluded][
        :count
    ]


def proposed(row, cap, h, state):
    f = parse(cap)
    v = VERBS.index(f["verb"])
    r = row - h
    return {arm: pick(rank(state, arm, r, v), {v}, 3) for arm in METHODS}


def prepare(base):
    b = bank(base)
    folder = base / "extension"
    extra = load(folder / "refs.json")
    if extra != REFS + sorted(
        {t for pair in initial() for t in pair if t and t not in b}
    ):
        raise ValueError("reference order")
    add(b, folder, "refs")
    state = setup([b[t] for t in REFS])
    x = streams(base)
    need = set()
    for query, (_, t) in zip(x, initial(), strict=True):
        if t and np.linalg.norm(query - unit(b[t])[0]) >= TOL:
            frame = parse(t)
            sl = proposed(query, t, unit(b[t])[0], state)
            for i in set(sl["residual"] + sl["alignment"]):
                need.add(edit(frame, VERBS[i]))
    return b, state, x, sorted(need - b.keys())


def make_edits(base):
    *_, edits = prepare(base)
    save(base / "extension" / "edits.json", edits)
    print("edit embeddings", len(edits))


METHODS = ("residual", "alignment")
TOL = 1e-10
ROOT = TRIAL.parent.parent / "q66d"
WEIGHTS = TRIAL.parent.parent / "weights"


def readback(gen, key):
    if ROUTES[int(evidence(key, gen.router).argmax())] != "event":
        return ""
    return gen.propose(key)["options"][0]["text"]


def refine(query, caption, method, state, lookup):
    """One observation. No access to other observations, source or labels."""
    f = parse(caption)
    current = VERBS.index(f["verb"])
    key = unit(lookup(caption))[0]
    origin = query @ key
    best = 0.0
    for step in range(3):
        r = query - key
        if np.linalg.norm(r) < TOL:
            break
        angles = rank(state, method, r, current)
        if step == 0:
            shortlist = pick(angles, {current}, 3)
        j = pick(angles, set(range(len(VERBS))) - set(shortlist), 1)[0]
        shortlist.remove(j)
        text = edit(f, VERBS[j])
        proposal = unit(lookup(text))[0]
        offset = (query @ proposal) - origin
        yield j, angles, offset, np.linalg.norm(r), text
        if offset - best > TOL:
            best, key, current = offset, proposal, j


def generate(base, weights):
    """Produce the private traces and input fingerprints for both paths."""
    b, state, x, edits = prepare(base)
    folder = base / "extension"
    if edits != load(folder / "edits.json"):
        raise ValueError("edit order")
    add(b, folder, "edits")
    gen = Generator(weights)
    recovered = {}

    def read(t):
        if t not in recovered:
            recovered[t] = readback(gen, b[t])
        return recovered[t]

    shape = (len(ROWS), 2, 3)
    trace = {
        "rows": np.array(ROWS),
        "verbs": np.array(VERBS),
        "first": np.zeros(len(ROWS)),
        "first_back": np.full(shape[:2], "", dtype="U150"),
        "attempt": np.full(shape, -1, dtype=int),
        "angles": np.zeros((*shape, len(VERBS))),
        "offset": np.zeros(shape),
        "norm": np.zeros(shape),
        "back": np.full(shape, "", dtype="U150"),
    }
    for i, (q, (a, c)) in enumerate(zip(x, initial(), strict=True)):
        if c is None:
            continue
        trace["first"][i] = q @ unit(b[a])[0] - q @ unit(b[c])[0]
        trace["first_back"][i] = [read(a), read(c)]
        for h, method in enumerate(METHODS):
            for k, (idx, angles, gap, norm, t) in enumerate(
                refine(q, c, method, state, b.__getitem__)
            ):
                pos = i, h, k
                trace["attempt"][pos] = idx
                trace["angles"][pos] = angles
                trace["offset"][pos] = gap
                trace["norm"][pos] = norm
                trace["back"][pos] = read(t)
    files = [
        base / d / (tag + ext)
        for d in ("prior", "trial", "extension")
        for tag in (("refs", "edits") if d == "extension" else ("keys", "feedback"))
        for ext in (".f32", ".json")
    ]
    files.extend(base / "trial" / name for name in ("reports.f32", "open.f32"))
    manifest = {
        "vectors_and_order": {p.relative_to(base).as_posix(): sha(p) for p in files},
        "models": {
            p.name: sha(p) for p in [weights / "event.npz", weights / "roles.npz"]
        },
        "trial": {
            name: sha(TRIAL / name)
            for name in (
                "orders.json",
                "captions.json",
                "delivery.json",
                "differences.npz",
            )
        },
        "new_prototypes": len(REFS),
        "restored_captions": len(load(folder / "refs.json")) - len(REFS),
        "fresh_edits": len(edits),
        "distinct_readback_keys": len(recovered),
    }
    return trace, manifest


def save_receipts(path, records):
    """One readable record per source row, stable under private regeneration."""
    lines = [json.dumps(row, allow_nan=False) for row in records]
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def save_private(path, data):
    if path.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("private arrays must be stored outside this checkout")
    np.savez_compressed(path, **data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("refs", "edits", "run", "verify"))
    p.add_argument("base", type=Path)
    p.add_argument("--weights", type=Path, default=WEIGHTS)
    p.add_argument("--out", type=Path, default=ROOT)
    a = p.parse_args()
    target = a.base / "extension/residual-trace.npz"
    manifest = a.out / "residual-inputs.json"
    if a.action == "refs":
        references(a.base)
    elif a.action == "edits":
        make_edits(a.base)
    else:
        from q66d_residual_score import SENDER_FILE, receipts, score

        trace, sources = generate(a.base, a.weights)
        records = receipts(trace)
        if a.action == "run":
            a.out.mkdir(exist_ok=True, parents=True)
            save_private(target, trace)
            save(manifest, sources)
            save_receipts(a.out / SENDER_FILE, records)
        else:
            if sources != load(manifest):
                raise ValueError("source mismatch")
            if records != load(a.out / SENDER_FILE):
                raise ValueError("private/public sender mismatch")
            if score(a.out, trace) != load(a.out / "residual.json"):
                raise ValueError("private delivery mismatch")
            if not target.is_file():
                print("Recomputed private rankings and verified public edits")
                return
            with np.load(target, allow_pickle=False) as prior:
                if set(prior.files) != set(trace):
                    raise ValueError("array names")
                for name, v in trace.items():
                    if v.dtype.kind == "f":
                        np.testing.assert_allclose(v, prior[name], rtol=0, atol=1e-10)
                    else:
                        np.testing.assert_array_equal(v, prior[name])
            print("Verified residual replay")


if __name__ == "__main__":
    main()
