"""G5 confirmation panel and independent count for a two-sender receiver.

Each block fixes one transfer predicate, two invented names and four stations.
The new clauses vary grammar, not truth conditions. This panel cannot establish
performance on unknown registries, negated transfers or arbitrary prose.
"""

import numpy as np

_BLOCKS = (
    ("handed", "Sovari Kelneth", "Zalbrin"),
    ("passed", "Elvosa Namrik", "Vedcairn"),
    ("rolled", "Ruzeli Dovran", "Kestmore"),
    ("pushed", "Tavren Mesali", "Haldrick"),
    ("dragged", "Olinza Bezric", "Vasleth"),
    ("towed", "Zarela Uldren", "Ostaren"),
    ("winched", "Brivon Zaneti", "Mirdell"),
    ("hoisted", "Yoleth Ivrana", "Tornell"),
    ("airdropped", "Coriva Vunel", "Seldran"),
    ("barged", "Pavril Nemiya", "Nesketh"),
    ("slid", "Envara Draxel", "Relmar"),
    ("lowered", "Fersin Lilora", "Iverock"),
)


def registries():
    """Return independent copies so the caller can assign trials locally."""
    return [
        {
            "block": i,
            "verb": verb,
            "people": people.split(),
            "stations": [root + ending for ending in ("gate", "yard", "wharf", "bay")],
        }
        for i, (verb, people, root) in enumerate(_BLOCKS, start=100)
    ]


def templates(a, b, v, q, place):
    """For each quartet, active then passive, actor then recipient first."""
    return [
        f"It was {a} who {v} {q} crates to {b} at {place}.",
        f"It was to {b} that {a} {v} {q} crates at {place}.",
        f"It was by {a} that {q} crates were {v} to {b} at {place}.",
        f"It was to {b} that {q} crates were {v} by {a} at {place}.",
        f"The night shift ended just after {a} {v} {q} crates to {b} at {place}.",
        f"To {b}, {a} {v} {q} crates at {place} just before the night shift ended.",
        f"Just before the night shift ended, {q} crates were {v} by {a} to {b} at {place}.",
        f"The night shift ended just after {q} crates were {v} to {b} by {a} at {place}.",
    ]


def _normalize(vectors):
    lengths = np.linalg.norm(vectors, axis=-1, keepdims=True)
    if not np.all(np.isfinite(lengths) & (lengths > 0)):
        raise ValueError("expected finite nonzero vectors")
    return vectors / lengths


def tally(queries, anchor, refs):
    """Independent check of four paired counts for one registry.

    Rows of each opposite pair are ordered by sender, zero then one. The
    reference keys vary by opening, sender, voice and roster order. Ties
    favor sender zero. Only the oracle uses the answers to set a threshold.
    """
    x, a, r = (np.asarray(z, dtype=float) for z in (queries, anchor, refs))
    if (
        x.ndim != 3
        or not len(x)
        or x.shape[1] != 2
        or a.shape != x.shape[1:]
        or r.shape != (16, x.shape[2])
    ):
        raise ValueError("expected aligned pairs, one anchor pair and 16 keys")
    x, a, r = map(_normalize, (x, a, r))
    if np.array_equal(a[0], a[1]):
        raise ValueError("anchor directions coincide")

    def contrast(z):
        # Pool the two openings and all four variants within each sender.
        cosine = (z @ r.T).reshape(*z.shape[:-1], 2, 2, 4)
        means = cosine.mean(axis=(-3, -1))
        return means[..., 0] - means[..., 1]

    upper, lower = contrast(x).T

    def overlap(threshold):
        return int(((lower < threshold) & (threshold <= upper)).sum())

    # The smallest upper endpoint in an intersecting family lies in every
    # interval of that family. This also handles inverted and empty intervals.
    oracle = max(overlap(value) for value in upper)
    nearer_one = np.linalg.norm(x - a[1], axis=-1) < np.linalg.norm(x - a[0], axis=-1)
    return {
        "pairs": len(x),
        "zero": overlap(0.0),
        "offset": overlap(contrast(a).mean()),
        "chord": int((~nearer_one[:, 0] & nearer_one[:, 1]).sum()),
        "oracle": oracle,
    }
