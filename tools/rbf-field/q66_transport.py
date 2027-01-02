"""Q66 diagnostics only. Use --prepare-charts before embedding missing keys.

A chart depends on proposed names only. No statistic here affects a choice.
The four-cell transform uses rows ordered by (actor index, negative flag).
Only the evaluation step sees those roles. Coverage includes all missing routes.
"""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import ssm_codec
import ssm_cross_route as route
from q53_data import load, save, sha
from q55_data import SIZE
from q55b_generate import parse
from q64_run import chart
from q65_run import Q65E, frozen
from q65c_calibrate import _batches
from q66_panel import ROOT

EMPTY = "No event asserted."
STAGES = (*route.SOURCES[:12], "unsigned_field")
H4 = np.array(
    [[1, 1, 1, 1], [1, 1, -1, -1], [1, -1, 1, -1], [1, -1, -1, 1]], dtype=float
)
QUARTETS = ("dated", "also", "not")


def matrix(path, size):
    if path.stat().st_size != size * ssm_codec.FRAME_BYTES:
        raise ValueError(f"matrix length mismatch for {path.name}")
    x = np.fromfile(path, "<f4").reshape(size, -1)
    if not np.isfinite(x).all() or not x.any(1).all():
        raise ValueError("missing or invalid observation")
    return x


def stream(folder, name, expected=None):
    texts = load(folder / (name + ".json"))
    if (
        not isinstance(texts, list)
        or not texts
        or not all(isinstance(t, str) and t.strip() for t in texts)
    ):
        raise ValueError("expected nonempty strings")
    if expected is not None and texts != expected:
        raise ValueError(f"{name} order differs from the frozen trial")
    return texts, matrix(folder / (name + ".f32"), len(texts))


def codec(texts, x):
    lossless = 0
    compact = 0
    longest = 0
    error = 0.0
    for t, v in zip(texts, x, strict=True):
        packet = ssm_codec.pack(t, v)
        original, restored = ssm_codec.unpack(packet)
        if original != t or restored.tobytes() != v.tobytes():
            raise ValueError("SSM1 exact recovery failed")
        lossless += len(packet)
        longest = max(longest, len(packet))
        try:
            packet = ssm_codec.pack(t, v, compact=True)
        except ValueError as exc:
            if not str(exc).startswith("compressed source exceeds"):
                raise
            continue
        original, restored = ssm_codec.unpack(packet)
        if original != t:
            raise ValueError("compact source drift")
        error = max(error, float(np.max(abs(restored.astype(float) - v))))
        compact += 1
    return {
        "exact": len(texts),
        "lossless_bytes": lossless,
        "max_packet": longest,
        "compact_text": compact,
        "compact_oversize": len(texts) - compact,
        "compact_max_coordinate_error": error if compact else None,
    }


def charts(folder, primary, prepare=False):
    # There may be no event menu for an input. Preserve its position in the array.
    menus = load(folder / "menu.json")
    pairs = []
    for m in menus:
        if not m:
            pairs.append(None)
            continue
        f = parse(m[0])
        if f is None:
            raise ValueError("invalid proposed chart dyad")
        pairs.append(tuple(sorted((f["actor"], f["recipient"]))))
    needed = {t for p in set(pairs) if p for t in chart(p)}
    captions = load(primary / "captions.json")
    missing = sorted(needed.difference(captions))
    if prepare:
        save(folder / "charts.json", missing)
        return len(missing)
    keys = primary / "vectors"
    checks = {}
    _batches(keys, "keys", captions, checks)
    if checks != frozen(primary, "choices", trial=Q65E)["keys"]:
        raise ValueError("Q65e chart inputs differ from seal")
    bank = {}
    for j in range(0, len(captions), SIZE):
        batch = captions[j : j + SIZE]
        vectors = matrix(keys / f"keys{j}.f32", len(batch))
        for t, v in zip(batch, vectors, strict=True):
            if t in needed:
                bank[t] = v.copy()
    if missing:
        texts, x = stream(folder, "charts", missing)
        bank.update(zip(texts, x, strict=True))
    if set(bank) != needed:
        raise ValueError("incomplete chart")
    return pairs, bank, len(missing)


def role_chart(texts, x, pairs, bank):
    partition = defaultdict(list)
    for i, p in enumerate(pairs):
        if p:
            partition[p].append(i)
    scores = np.full((len(x), len(STAGES)), np.nan)
    applied = 0
    err = 0.0
    lens = []
    for pair, ix in partition.items():
        keys = list(chart(pair))
        references = np.stack([bank[k] for k in keys])
        obs, erased, meta = route.route(references, x[ix])
        applied += meta["gate"]
        err = max(err, meta["walsh_error"])
        scores[ix, 0] = route.lexical(keys, [texts[i] for i in ix]) @ route.Y
        scores[ix, 1:-1] = obs @ route.Y
        scores[ix, -1] = erased[:, -1] @ route.Y
        # Same precision on S3 and S4. Inverse participation counts effective keys.
        before, after = obs[:, 2], obs[:, 3]
        for z in (before, after):
            w = route.soft(4 * z)
            lens.append(1 / (w * w).sum(axis=1))
    effective = (
        [float(np.concatenate(lens[j::2]).mean()) for j in (0, 1)]
        if lens
        else [None, None]
    )
    return scores, {
        "banks": len(partition),
        "rows": sum(map(len, partition.values())),
        "curve_applied": applied,
        "max_chart_walsh_error": float(err),
        "mean_effective_keys_prefix": effective[0],
        "mean_effective_keys_lens": effective[1],
    }


def contrast(x):
    """Aggregate signed scores over complete direction × polarity quartets."""
    if x.ndim != 3 or x.shape[1] != 4 or not len(x) or not np.isfinite(x).all():
        raise ValueError("expected finite complete quartets")
    coefficients = H4 @ x / 4
    b, d, p, i = coefficients.transpose(1, 0, 2)
    energy = (coefficients**2).sum(0)
    share = np.divide(
        energy[1], energy.sum(0), out=np.zeros_like(energy[1]), where=energy.sum(0) > 0
    )
    pair = np.stack([d + i > abs(b + p), d - i > abs(b - p)], axis=1)
    return {
        "max_reconstruction_error": float(abs(H4 @ coefficients - x).max()),
        "max_parseval_error": float(
            abs((x * x).mean(1) - (coefficients**2).sum(1)).max()
        ),
        "mean_signed_direction": d.mean(0).tolist(),
        "positive_direction": (d > 0).sum(0).tolist(),
        "direction_energy_share": [
            float(s) if total else None
            for s, total in zip(share, energy.sum(0), strict=True)
        ],
        "correct_both_orientations": pair.sum(axis=(0, 1)).tolist(),
        "correct_all_four": pair.all(1).sum(0).tolist(),
    }


def evaluate(gold, pairs, scores):
    # Canonical orientation follows the sorted participants, never the menu winner.
    cells = defaultdict(dict)
    coverage = defaultdict(int)
    for j, (r, pair, _) in enumerate(zip(gold, pairs, scores, strict=True)):
        f = r["fact"]
        key = (r["group"], r["block"])
        name = tuple(sorted((f["actor"], f["recipient"])))
        coverage[r["group"]] += int(name == pair)
        if r["group"] in QUARTETS:
            k = 2 * name.index(f["actor"]) + int(f["negative"])
            if k in cells[key]:
                raise ValueError("duplicate quartet cell")
            cells[key][k] = j if name == pair else None
    result = {}
    for group in QUARTETS:
        rows = [q for (g, _), q in cells.items() if g == group]
        if len(rows) != 32 or any(len(q) != 4 for q in rows):
            raise ValueError("missing quartet")
        ix = [[q[j] for j in range(4)] for q in rows if None not in q.values()]
        result[group] = {
            "total": len(rows),
            "covered": len(ix),
            "responses": contrast(scores[ix]) if ix else None,
        }
    return {"stages": STAGES, "matched_dyads": dict(coverage), "quartets": result}


def similarity(texts, original, returned):
    if original.shape != returned.shape or len(texts) != len(original):
        raise ValueError("source/return length mismatch")
    mask = np.array([t != EMPTY for t in texts])
    sim = (
        route.unit(original[mask].astype(float))
        * route.unit(returned[mask].astype(float))
    ).sum(1)
    return {
        "records": len(texts),
        "nonempty": int(mask.sum()),
        "mean_cosine": float(sim.mean()) if len(sim) else None,
        "min_cosine": float(sim.min()) if len(sim) else None,
    }


def run(folder, primary):
    sources, x = stream(folder, "sources", load(ROOT / "sources.json"))
    gold = load(ROOT / "gold.json")
    reports = load(ROOT / "panel.json")
    docs = load(ROOT / "natural.json")
    records, z = stream(folder, "records", [r["text"] for r in reports + docs])
    captions, u = stream(folder, "readback")
    if len(captions) != len(records):
        raise ValueError("wrong number of returned records")
    pairs, bank, extra = charts(folder, primary)
    if len(pairs) != len(sources):
        raise ValueError("wrong number of menus")
    scores, summary = role_chart(sources, x, pairs, bank)
    summary.update(keys=len(bank), new_keys=extra, **evaluate(gold, pairs, scores))
    groups = ["controlled"] * len(reports) + [r["collection"] for r in docs]
    matching = {}
    for group in sorted(set(groups)):
        ix = [i for i, g in enumerate(groups) if g == group]
        matching[group] = similarity([captions[i] for i in ix], z[ix], u[ix])
    return {
        "codec": {
            "sources": codec(sources, x),
            "records": codec(records, z),
            "readback": codec(captions, u),
        },
        "chart": summary,
        "return": matching,
        "sha256": {
            f.name: sha(f)
            for f in (
                folder / (s + "." + ext)
                for s in ("sources", "records", "readback", "charts", "menu")
                for ext in ("json", "f32")
                if (s, ext) != ("menu", "f32")
            )
            if f.exists()
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument(
        "--primary", type=Path, help="Unpacked Q65e primary input archive"
    )
    parser.add_argument(
        "--prepare-charts",
        action="store_true",
        help="Write charts.json only for the missing reference strings",
    )
    args = parser.parse_args(argv)
    prior = args.primary or args.work.parent / "primary"
    if args.prepare_charts:
        print(charts(args.work, prior, prepare=True), "new chart keys")
    else:
        save(args.work / "transport.json", run(args.work, prior))


if __name__ == "__main__":
    main()
