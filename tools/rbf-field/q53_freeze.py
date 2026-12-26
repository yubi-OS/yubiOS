"""Freeze Q53 before counting hits. Per pair, model inputs are just two texts and vectors."""

import sys
from pathlib import Path

import numpy as np
from q53_data import D, load, rows, save, sha, vectors
from q53_fit import featurize, panels, read_model
from q53_model import ARMS, predictions, unit

TEMPLATES = (
    "The passage supports this statement. ",
    "The passage contradicts this statement. ",
    "The passage leaves this statement unresolved. ",
)
ANCHORS = (
    "An orange kite crossed the beach.",
    "Riley mailed the invitation on Tuesday.",
    "Both shops stayed open late.",
    "A violinist started the concert.",
    "He kept the spare key in a drawer.",
    "The ticket covered two journeys.",
    "One bridge was under repair.",
    "No vines grew near the window.",
    "It snowed when the marathon ended.",
    "The pottery class met at noon.",
    "The ferry was delayed by rough weather.",
    "Her suitcase weighed seven kilograms.",
    "A light flashed before the bell rang.",
    "Someone delivered the red bicycle.",
    "The upstairs flat has a balcony.",
    "Entry was free for members.",
    "The second recipe calls for sugar.",
    "A speaker was absent from the debate.",
    "The square has no statue.",
    "Three bags of flour arrived.",
    "All of the teams qualified.",
    "Saturday was warmer than Friday.",
    "Their tent was north of the lake.",
    "The parcel went to a different address.",
)


def messages(root, claims, predicted):
    refs = list(ANCHORS) + [s + x for x in ANCHORS for s in TEMPLATES]
    body = [TEMPLATES[int(i)] + h for i, h in zip(predicted, claims, strict=True)]
    assert len(set(claims)) == len(claims) == 288 and not set(claims) & set(ANCHORS)
    save(root / "anchor.json", refs)
    save(root / "message.json", body)


def retrieval(pairs, vec, w):
    texts = list(dict.fromkeys(p for p, _ in pairs))
    keys = unit([vec[s] for s in texts]).astype(float)
    claims = unit([vec[h] for p, h in pairs]).astype(float)
    cosine = claims @ keys.T
    rank = np.argsort(-cosine, axis=1, kind="stable")[:, :3]
    assert np.all(
        np.take_along_axis(cosine, rank, axis=1)[:, 0]
        - np.take_along_axis(cosine, rank, axis=1)[:, 1]
        > 1e-7
    )
    alt = [
        (texts[j], h)
        for (_, h), indices in zip(pairs, rank, strict=True)
        for j in indices
    ]
    p, _ = predictions(featurize(alt, vec), w)
    return {
        "rank": rank.tolist(),
        "cosines": np.take_along_axis(cosine, rank, axis=1).tolist(),
        "prob": p.reshape(-1, 3, 3).tolist(),
    }


def predict(pairs, ids, vec, root):
    n = len(pairs)
    out = {key: np.zeros((n, 3)) for key in [*ARMS, "reversed", "shuffled"]}
    out.update({key: np.zeros(n) for key in ("cut", "relatedness", "similarity")})
    # In each split use a different premise from that same held-out split as a negative control.
    for fold in np.unique(ids):
        ix = np.flatnonzero(ids == fold)
        group = [pairs[i] for i in ix]
        f = featurize(group, vec)
        for arm in ARMS:
            w = read_model(root, fold, arm)
            p, s = predictions(f, w, arm)
            out[arm][ix] = p
            if arm == "hybrid":
                out["cut"][ix] = w["cut"]
                out["relatedness"][ix] = s
                out["similarity"][ix] = f["cosine"][:, 0]
                out["reversed"][ix] = predictions(
                    featurize([(h, p) for p, h in group], vec), w
                )[0]
                order = np.random.default_rng(53004).permutation(len(group))
                perm = np.empty_like(order)
                for step in range(1, len(group)):
                    perm[order] = np.roll(order, step)
                    if all(group[j][0] != group[t][0] for j, t in enumerate(perm)):
                        break
                else:
                    raise ValueError("cannot form nonidentical premise control")
                wrong = [
                    (group[j][0], h) for j, (_, h) in zip(perm, group, strict=True)
                ]
                out["shuffled"][ix] = predictions(featurize(wrong, vec), w)[0]
    return {k: a.tolist() for k, a in out.items()}


def run(root):
    inv = load(D / "inventory.json")
    assert sha(root / "inventory.json") == sha(D / "inventory.json")
    info = load(D / "fit.json")
    for k, record in info["fits"].items():
        assert sha(root / f"model{k}.npz") == record["weights"]
    pairs, folds, _components = panels(rows(root))
    v = vectors(root)
    results = {}
    for name in ["sick", "disjoint", "conj", "cb", "field", "transfer"]:
        ab = pairs["sick" if name == "disjoint" else name]
        ids = folds[-len(ab) :] if name == "disjoint" else np.full(len(ab), -1)
        results[name] = predict(ab, ids, v, root)
    save(root / "predictions.json", results)
    pool = pairs["field"] + pairs["transfer"]
    claims = [h for _, h in pool]
    assert len({p for p, _ in pool}) == 96
    save(root / "retrieved.json", retrieval(pool, v, read_model(root, -1, "hybrid")))
    messages(
        root,
        claims,
        np.vstack([results[k]["hybrid"] for k in ["field", "transfer"]]).argmax(1),
    )
    files = [
        "predictions.json",
        "retrieved.json",
        "message.json",
        "anchor.json",
        "inventory.json",
        "fit.json",
        *[s + ".f32" for s in inv["batches"]],
    ]
    save(
        root / "seal.json",
        {
            "files": {k: sha(root / k) for k in files},
            "source": {
                k: sha(D / k) for k in ["protocol.json", "inventory.json", "fit.json"]
            },
        },
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
