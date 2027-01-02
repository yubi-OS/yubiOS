"""Post-freeze Q57 probes. All search features are functions of vectors alone.

No probe may change a selector or a ledger judgment. Within a test pool all
other vectors compete, even if some reports have no resolvable reference.
Labels enter only reference fitting, calibration, or retrospective auditing.
"""

import itertools
import re
from collections import defaultdict

import numpy as np

EPS = 1e-12
SCALES = (1.0, 0.5, 2.0)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), EPS)


def mean(x):
    return float(np.mean(x)) if len(x) else None


def rows(pools):
    return [r for pool in pools for r in pool]


def vectors(records):
    x = np.stack([r["x"] for r in records]).astype(float)
    if not np.isfinite(x).all() or (np.linalg.norm(x, axis=1) <= EPS).any():
        raise ValueError("expected finite nonzero embeddings")
    return unit(x)


class Search:
    """Padded same-pool neighborhoods. Off-pool vectors are never candidates."""

    def __init__(self, pools):
        self.records = rows(pools)
        self.x = vectors(self.records)
        self.blocks = []
        n = len(self.records)
        width = max(map(len, pools)) - 1
        self.neighbors = np.full((n, width), -1, int)
        start = 0
        for pool in pools:
            if len(pool) < 2:
                raise ValueError("search pools need at least two observations")
            ids = np.arange(start, start + len(pool))
            self.blocks.append(ids)
            for i in ids:
                self.neighbors[i, : len(pool) - 1] = ids[ids != i]
            start += len(pool)
        self.valid = self.neighbors >= 0
        self.native = self.similarity(self.x)

        # Evaluation metadata. Never passed to a test feature map.
        self.known = np.array([not r.get("unknown", False) for r in self.records])
        self.paired = self.known[:, None] & self.known[self.neighbors] & self.valid
        self.link = self.matches(lambda r: r["event"])
        self.names = self.matches(
            lambda r: tuple(sorted((r["gold"]["actor"], r["gold"]["recipient"])))
        )
        self.found = self.link.any(1)
        self.single = self.known & ~self.found
        self.same_verb = self.matches(lambda r: r["gold"]["verb"])
        self.reverse = self.names & ~self.matches(lambda r: r["gold"]["actor"])

    def matches(self, key):
        labels = [key(r) for r in self.records]
        return self.paired & np.array(
            [[a == labels[j] for j in idx] for a, idx in zip(labels, self.neighbors)]
        )

    def similarity(self, x):
        s = np.zeros_like(self.neighbors, float)
        for ids in self.blocks:
            gram = x[ids] @ x[ids].T
            s[ids, : len(ids) - 1] = gram[~np.eye(len(ids), dtype=bool)].reshape(
                len(ids), -1
            )
        return s

    def rank(self, s):
        return np.argsort(-np.where(self.valid, s, -np.inf), kind="stable")

    def hits(self, s, k=1, mask=None):
        if mask is None:
            mask = self.link
        return int(np.take_along_axis(mask, self.rank(s)[:, :k], axis=1).any(1).sum())

    def focus(self):
        return {
            "reports": len(self.records),
            "unresolved": int((~self.known).sum()),
            "matched": int(self.found.sum()),
            "singletons": int(self.single.sum()),
            "depths": {
                str(k): {
                    "hits": self.hits(self.native, k),
                    "same_people_distractor": self.hits(
                        self.native, k, self.names & ~self.link
                    ),
                }
                for k in (1, 3, 8)
            },
        }


def grammar(records):
    return np.array(
        [[r["voice"] == "passive", r["order"] == "actor_first"] for r in records]
    )


def readout_parameters(ref, x):
    """Signed role target and exchange-invariant content *target*, with unconstrained predictions."""
    gold = [r["gold"] for r in ref]
    names = sorted({g[k] for g in gold for k in ("actor", "recipient")})
    vocab = {k: sorted({g[k] for g in gold}) for k in ("verb", "count", "item")}

    def fields(g):
        roles = [(g["actor"] == a) - (g["recipient"] == a) for a in names]
        return (
            roles
            + list(map(abs, roles))
            + [int(g[k] == v) for k in vocab for v in vocab[k]]
        )

    y = np.column_stack(([fields(g) for g in gold], grammar(ref))).astype(float)
    z = x - x.mean(0)
    w = np.linalg.solve(z.T @ z + 0.2 * np.eye(z.shape[1]), z.T @ (y - y.mean(0)))
    types = vocab["verb"]
    centroids = unit(
        np.stack([x[[g["verb"] == name for g in gold]].mean(0) for name in types])
    )
    return {
        "center": x.mean(0),
        "offset": y.mean(0),
        "weights": w,
        "centroids": centroids,
    }


def fit_readouts(ref, x, search):
    fit = readout_parameters(ref, x)
    names = sorted({r["gold"][k] for r in ref for k in ("actor", "recipient")})
    types = sorted({r["gold"]["verb"] for r in ref})
    centroids = fit["centroids"]
    prediction = (search.x - fit["center"]) @ fit["weights"] + fit["offset"]
    signed, content, syntax = np.split(prediction, [len(names), -2], axis=1)
    correct = ((syntax >= 0.5) == grammar(search.records)).sum(0)
    raw = search.similarity(signed)
    norm = np.sum(signed**2, 1)
    product = 2 * raw / np.maximum(norm[:, None] + norm[search.neighbors], EPS)
    same = search.names & ~search.reverse
    sign_controls = {}
    for key, score in (
        ("raw", raw),
        ("relative", product),
        ("unsigned_axis", search.similarity(unit(signed)) ** 2),
    ):
        sign_controls[key] = {
            "aligned": mean(score[same]),
            "reversed": mean(score[search.reverse]),
        }
    guess = np.array(types)[(search.x @ centroids.T).argmax(1)]
    predicted_type = (guess[:, None] == guess[search.neighbors]).astype(float)
    # A type-only score ties all members of a class. Give tied winners equal credit.
    tied = search.valid & (
        predicted_type
        == np.where(search.valid, predicted_type, -1).max(1, keepdims=True)
    )
    hits = (tied & search.link).sum(1) / tied.sum(1)
    truth = np.array([r["gold"]["verb"] for r in search.records])
    return (
        {
            "unordered_target_top1": search.hits(search.similarity(unit(content))),
            "names": len(names),
            "voice_correct": int(correct[0]),
            "order_correct": int(correct[1]),
            "aligned_pairs": int(same.sum() // 2),
            "reversed_pairs": int(search.reverse.sum() // 2),
            "product_controls": sign_controls,
        },
        {
            "centroid_action_correct": int((truth == guess).sum()),
            "unseen_action": int((~np.isin(truth, types)).sum()),
            "type_only_expected_hits": float(hits.sum()),
            "native_instance_hits": search.hits(search.native),
        },
    )


def lens(search, pole, scale):
    x = search.x
    h = x @ pole
    den = 1 + h + scale**2 * (1 - h)
    c = 2 * scale / den
    mapped = (
        c[:, None] * (x - h[:, None] * pole)
        + ((1 + h - scale**2 * (1 - h)) / den)[:, None] * pole
    )
    direct = search.similarity(mapped)
    equivalent = 1 - (1 - search.native) * c[:, None] * c[search.neighbors]
    error = float(np.abs(direct - equivalent)[search.valid].max())
    if error > 1e-9:
        raise ArithmeticError("lens reweighting mismatch")
    return direct, error


def concentrations(search, sim, precision, null):
    # One atom per neighbor plus an explicit null atom in the same score units.
    logits = np.column_stack(
        [np.where(search.valid, sim, -np.inf), np.full(len(sim), null)]
    )
    mass = np.exp(precision * (logits - logits.max(1, keepdims=True)))
    mass /= mass.sum(1, keepdims=True)
    return mass


def calibration(search, sim):
    best = None
    for gamma in (8.0, 32.0, 128.0):
        for null in np.linspace(-0.1, 1.1, 61):
            p = concentrations(search, sim, gamma, null)
            correct = (p[:, :-1] * search.link).sum(1) + p[:, -1] * search.single
            loss = float(-np.log(correct[search.known].clip(EPS)).mean())
            best = min(best or (np.inf, 0, 0), (loss, gamma, float(null)))
    return best


def allocation(search, sim, gamma, null):
    p = concentrations(search, sim, gamma, null)
    no_link = p.argmax(1) == search.valid.shape[1]
    best = np.arange(len(sim)), search.rank(sim)[:, 0]
    top = p[:, :-1][best]
    # Stress the winning atom by cloning it once. Halving both clone weights
    # should conserve the aggregate even in the presence of a null.
    duplicate = 2 * top / (1 + top)
    w = np.column_stack((p.copy(), top))
    w[best] *= 0.5
    w[:, -1] *= 0.5
    w /= w.sum(1, keepdims=True)
    restored = w[:, :-1].copy()
    restored[best] += w[:, -1]
    return {
        "gamma": gamma,
        "null_score": null,
        "conservation_error": float(abs(p.sum(1) - 1).max()),
        "correct_no_link": int((no_link & search.single).sum()),
        "false_link": int((~no_link & search.single).sum()),
        "correct_link": int((~no_link & search.link[best]).sum()),
        "null_brier": mean(((p[:, -1] - search.single) ** 2)[search.known]),
        "peak_directivity": mean(p.max(1) * (search.valid.sum(1) + 1)),
        "true_link_mass": mean((p[:, :-1] * search.link).sum(1)[search.found]),
        "duplicate_extra_mass": mean(duplicate - top),
        "adjusted_duplicate_error": float(abs(p - restored).max()),
    }


def optics(cal, search, pole):
    sweep = {}
    fitted = []
    for s in SCALES:
        ref, _ = lens(cal, pole, s)
        loss, gamma, null = calibration(cal, ref)
        scores, error = lens(search, pole, s)
        delta = 2 * (search.native - scores)
        # Reference mean-distance control, holding the native null logit
        # fixed. Exact endpoint reweighting itself is tested above.
        ratio = float(
            np.mean(1 - cal.native[cal.valid]) / max(np.mean(1 - ref[cal.valid]), EPS)
        )
        _, _, _, base_gamma, base_null = (
            fitted[0] if fitted else (None, None, None, gamma, null)
        )
        adjusted = 1 - ratio * (1 - scores)
        normalized = concentrations(search, adjusted, base_gamma, base_null)
        sweep[str(s)] = {
            "matched_gamma": ratio * base_gamma,
            "matched_true_mass": mean(
                (normalized[:, :-1] * search.link).sum(1)[search.found]
            ),
            "reference_nll": loss,
            "calibrated_gamma": gamma,
            "null_score": null,
            "top1": search.hits(scores),
            "equivalent_error": error,
            "change_same_d2": mean(delta[search.link]),
            "change_other_d2": mean(delta[search.paired & ~search.link]),
        }
        fitted.append((loss, s, scores, gamma, null))
    _, s, scores, gamma, null = min(fitted, key=lambda t: t[0])
    native = fitted[0]
    return (
        {"selected_scale": s, "sweep": sweep},
        {
            "native": allocation(search, *native[2:]),
            "selected": allocation(search, scores, gamma, null),
        },
    )


def chart(x, search, rng):
    center = x.mean(0)
    _, sv, v = np.linalg.svd(x - center, full_matrices=False)
    axes = v[:8].T
    z = (x - center) @ axes
    cut = np.median(z, 0)
    b = (z > cut).astype(float)
    test = (search.x - center) @ axes
    bit = (test > cut).astype(float)
    avg = b.mean(0)
    std = b.std(0).clip(EPS)
    _, s, w = np.linalg.svd((b - avg) / std, full_matrices=False)

    def plane(code):
        return ((code - avg) / std) @ w[:2].T

    def lift(code):
        t = plane(code) * np.sqrt(len(b)) / max(np.linalg.norm(s[:2]), EPS)
        a = (t * t).sum(-1, keepdims=True)
        return np.concatenate([2 * t, 1 - a], axis=-1) / (1 + a)

    def share(spec):
        return float((spec[:2] ** 2).sum() / max((spec**2).sum(), EPS))

    sphere = lift(bit)
    sim = search.similarity(sphere)
    charts = {
        "native_pc_share": share(sv),
        "bit_pc_share": share(s),
        "sphere_top1": search.hits(sim),
    }
    repeat = search.matches(lambda r: tuple(sorted(r["gold"].items()))) & ~search.link
    reverse = (
        search.reverse
        & search.same_verb
        & search.matches(lambda r: r["gold"]["item"])
        & ~search.link
    )
    for name, mask in (
        ("same", search.link),
        ("repeated_fact", repeat),
        ("distinct_reverse", reverse),
    ):
        charts[name] = {
            "pairs": int(mask.sum() // 2),
            "native_d2": mean((2 - 2 * search.native)[mask]),
            "sphere_d2": mean((2 - 2 * sim)[mask]),
            "signed_pc1_product": mean(
                (test[:, 0, None] * test[search.neighbors, 0])[mask]
            ),
        }
    curve = {
        "eligible": share(s) >= 0.4,
        "ineligible_pools": len(search.blocks) if share(s) < 0.4 else 0,
    }
    if curve["eligible"]:

        def phi(bits):
            h = plane(bits)[:, :1] / max(plane(b)[:, 0].std(), EPS) * np.arange(1, 5)
            return np.column_stack([np.ones(len(h)), np.cos(h), np.sin(h)])

        design = phi(b)
        weights = np.linalg.solve(
            design.T @ design + 0.01 * np.eye(9), design.T @ lift(b)
        )
        mapped = unit(phi(bit) @ weights)
        shuffled = mapped.copy()
        for ids in search.blocks:
            shuffled[ids] = mapped[rng.permutation(ids)]
        curve.update(
            top1=search.hits(search.similarity(mapped)),
            shuffled_top1=search.hits(search.similarity(shuffled)),
        )

    # S7 observed representation interventions. Include the unchanged code first.
    trials = np.stack([bit, *[abs(bit - v) for v in np.eye(bit.shape[1])]], axis=1)
    dist = np.linalg.norm(lift(trials) - lift(np.ones_like(avg)), axis=-1)
    dist[:, 1:] = np.where(bit == 1, np.inf, dist[:, 1:])
    idx = dist.argmin(1)
    after = lift(trials[np.arange(len(bit)), idx])
    atom = {
        "identity_top1": charts["sphere_top1"],
        "edited_top1": search.hits(search.similarity(after)),
        "edited": int((idx != 0).sum()),
        "mean_chord_reduction": mean(dist[:, 0] - dist.min(1)),
    }
    return charts, curve, atom


def matched(search):
    """Gold-conditioned descriptive controls. The score is fixed first."""
    return (
        search.names
        & search.same_verb
        & search.matches(lambda r: (r["gold"]["item"], r["gold"]["count"]))
    )


def cues(search):
    same = search.matches(lambda r: r["text"])
    clock = search.matches(lambda r: r.get("time", ""))
    available = np.array([bool(r.get("time")) for r in search.records])
    both = available[:, None] & available[search.neighbors]
    unchanged = matched(search) & same & both
    flip = matched(search) & search.link
    neg = search.matches(lambda r: r["gold"]["negative"])
    result = {}
    for label, mask in (
        ("identical_words_same_window", unchanged & clock),
        ("identical_words_different_window", unchanged & ~clock),
        ("role_reversal_same_event", flip & search.reverse),
        ("polarity_change_same_event", flip & ~neg),
    ):
        result[label] = {
            "pairs": int(mask.sum() // 2),
            "shared_event": int((mask & search.link).sum() // 2),
            "mean_cosine": mean(search.native[mask]),
        }
    return result


def nulls(search, rng):
    # Conditioning here uses known grammar and verb for a post-hoc control.
    # Reassign vectors by permutation within the strata, leaving links fixed.
    groups = defaultdict(list)
    for k, ids in enumerate(search.blocks):
        for i in ids:
            r = search.records[i]
            if search.known[i]:
                groups[k, r["voice"], r["order"], r["gold"]["verb"]].append(i)
    groups = [ids for ids in groups.values() if len(ids) > 1]
    n = len(search.records)
    best = search.neighbors[np.arange(n), search.rank(search.native)[:, 0]]
    hits = search.hits(search.native)
    dense = np.zeros((n, n), bool)
    a, b = np.where(search.link)
    dense[a, search.neighbors[a, b]] = True
    null = []
    for _ in range(128):
        permutation = np.arange(n)
        for ids in groups:
            permutation[ids] = rng.permutation(ids)
        # Conjugate the fixed neighbor map. Carry any ties with the source row.
        shuffled = np.argsort(permutation)[best[permutation]]
        null.append(int(dense[np.arange(n), shuffled].sum()))
    # Check Q56v's paired-text shortcut on all resolvable matching inventories.
    tokens = [re.findall("[a-z0-9]+", r["text"].lower()) for r in search.records]
    mask = matched(search) & (np.arange(n)[:, None] < search.neighbors)
    flags = []
    for i, j in zip(*np.where(mask)):
        u, v = tokens[i], tokens[search.neighbors[i, j]]
        flags.append(len(u) == len(v) and sum(x != y for x, y in zip(u, v)) == 2)
    return {
        "draws": len(null),
        "permutable": sum(map(len, groups)),
        "top1": hits,
        "mean_null": mean(null),
        "signed_excess": hits - mean(null),
        "upper_tail": (1 + sum(v >= hits for v in null)) / (1 + len(null)),
        "comparable_pairs": len(flags),
        "changed_two": sum(flags),
        "shortcut_correct": int(
            np.sum(search.reverse[mask] == np.array(flags, dtype=bool))
        ),
        "constant_equal_correct": int((~search.reverse[mask]).sum()),
    }


def spectra(search):
    """Walsh coefficients of pair cosine. Balance cells, then average complete strata.

    Each contrast holds the other factors fixed. Missing cells never get
    imputed as zeros. These aggregate effects need not be causal.
    """
    keys = ("identity", "direction", "polarity", "voice", "order")
    masks = (
        search.link,
        ~search.reverse,
        search.matches(lambda r: r["gold"]["negative"]),
        search.matches(lambda r: r["voice"]),
        search.matches(lambda r: r["order"]),
    )
    cells = defaultdict(list)
    mask = matched(search) & (
        np.arange(len(search.records))[:, None] < search.neighbors
    )
    for i, j in zip(*np.where(mask)):
        cells[tuple(1 if m[i, j] else -1 for m in masks)].append(search.native[i, j])
    effects = {}
    for degree in (1, 2):
        for subset in itertools.combinations(range(len(keys)), degree):
            coeff = defaultdict(list)
            for signs, values in cells.items():
                held = tuple(v for i, v in enumerate(signs) if i not in subset)
                coeff[held].append(
                    np.prod([signs[i] for i in subset]) * np.mean(values)
                )
            complete = [np.mean(x) for x in coeff.values() if len(x) == 2**degree]
            effects["*".join(keys[i] for i in subset)] = {
                "complete_strata": len(complete),
                "possible_strata": 2 ** (len(keys) - degree),
                "signed": mean(complete),
                "energy": mean(np.square(complete)),
            }
    return {
        "comparable_pairs": int(mask.sum()),
        "occupied_cells": len(cells),
        "missing_cells": 32 - len(cells),
        "effects": effects,
    }


def run(train, test, calibration_pools=None):
    """Fit on reference pools only. Optional disjoint calibration pools."""
    if calibration_pools is None:
        if len(train) < 2:
            raise ValueError("require separate fitting and calibration pools")
        calibration_pools = train[::5]
        train = [p for i, p in enumerate(train) if i % 5]
    rng = np.random.default_rng(57042)
    ref = rows(train)
    x = vectors(ref)
    pole = unit(x.mean(0))
    if np.linalg.norm(pole) <= EPS:
        raise ValueError("degenerate mean pole")
    cal = Search(calibration_pools)
    if not cal.known.any():
        raise ValueError("empty calibration target")
    search = Search(test)
    frame, types = fit_readouts(ref, x, search)
    frame.update(
        reference_rows=len(ref), calibration_rows=len(cal.records), dimension=x.shape[1]
    )
    lens_fit, occupancy = optics(cal, search, pole)
    charts, curve, atom = chart(x, search, rng)
    atom["matched_observations"] = cues(search)
    return {
        "S2": frame,
        "S3": search.focus(),
        "S4": lens_fit,
        "S5": charts,
        "S6": curve,
        "S7": atom,
        "S8": nulls(search, rng),
        "S9": spectra(search),
        "S10": types,
        "S11": occupancy,
    }
