"""Post-selection geometry on Q60. Only the original nine keys enter the field.

Reference rows fix the chart, bit orientation and pole. Background edits
and labels enter diagnostics only. Do not feed these back into selection.
"""

import numpy as np
from powers_chart import DEPTH, counts, focus, frame, gallery, rotation
from q53_data import load, sha
from q54_decoder import unit
from q55_freeze import digest
from q55b_generate import parse
from q56_select import ANCHOR
from q57_cache import stream
from q59m_geometry import agreement, field, spectral
from q60_acquire import read
from q60_context import inventory
from q60_head import _training, margins, validate
from q60_panel import ROOT, check
from q60_replica import check as check_replica


def chart(ref, labels, x, edit):
    """Use original reports alone for reach. Check PC1 on both background views."""
    c = frame(ref, np.vstack((x, edit)))
    end = len(ref) + len(x)
    r, q, alt = np.split(c["code"], [len(ref), end])
    visits = counts(r)
    depth = focus(visits)
    native = c["native"][: len(x)]
    first = r >> (DEPTH - 1)
    reverse = int((first != labels).sum() > len(ref) / 2)
    pc1 = (np.stack((q, alt), axis=1) >> (DEPTH - 1)) ^ reverse
    prefix = (q >> (DEPTH - depth)).reshape(-1, 2, 8)
    return {
        "references": len(ref),
        "queries": len(x),
        "reference_prefixes": visits,
        "query_prefixes": counts(q),
        "plane_variance": float(c["variance"]),
        "curve_gate": bool(c["variance"] >= 0.4),
        "rotation": rotation(c["plane"][:end], native),
        "gallery": gallery(r, q, native, depth),
        "same_prefix_across_negation": int((prefix[:, 0] == prefix[:, 1]).sum()),
        "pc1_one_means_negative": not bool(reverse),
        "pc1_reference_hits": int(((first ^ reverse) == labels).sum()),
    }, pc1


def scope(x, edit, background, pc1, center, axis):
    """A two-by-two comparison within each event, role, voice and position.

    Compare target and unrelated negation from the same all-affirmative
    input. Report both conditional slopes to expose nonadditivity.
    """
    if (
        not len(x)
        or len(x) % 16
        or x.shape != edit.shape
        or pc1.shape != (len(x), 2)
        or background.shape != (len(x),)
        or background.dtype != bool
    ):
        raise ValueError("incomplete edit pairs")

    def order(a):
        # Input columns are original, edited. Output columns are clear, denied.
        a = a.copy()
        a[background] = a[background, ::-1]
        return a.reshape(-1, 2, 8, 2, *a.shape[2:])

    def hits(a):
        ok = a == np.array([False, True])[None, :, None, None]
        return {
            "clear": int(ok[..., 0].sum()),
            "denied": int(ok[..., 1].sum()),
            "changed": int((a[..., 0] != a[..., 1]).sum()),
        }

    vectors = order(np.stack((x, edit), axis=1))
    y = (vectors - center) @ axis
    if not np.isfinite(y).all() or (abs(y) <= 1e-12).any():
        raise ValueError("tied polarity")
    base = vectors[:, 0, :, 0]
    t = vectors[:, 1, :, 0] - base
    b = vectors[:, 0, :, 1] - base
    length = np.linalg.norm(t, axis=-1) * np.linalg.norm(b, axis=-1)
    if (length < 1e-12).any():
        raise ValueError("degenerate negation contrast")
    cosine = (t * b).sum(-1) / length
    # Measure interval separation without selecting a threshold. A quartet
    # can preserve every ordering even when the pooled intervals overlap.
    within = y[:, 1].min(-1) - y[:, 0].max(-1)
    pooled = y[:, 1].min((0, 1)) - y[:, 0].max((0, 1))
    return {
        "quartets": cosine.size,
        "mean_edit_cosine": float(cosine.mean()),
        "positive_edit_cosine": int((cosine > 0).sum()),
        "target_shift_by_background": (y[:, 1] - y[:, 0]).mean((0, 1)).tolist(),
        "background_shift_by_target": (y[..., 1] - y[..., 0]).mean((0, 2)).tolist(),
        "separated_quartets": int((within > 0).sum()),
        "minimum_quartet_gap": float(within.min()),
        "separation_by_background": pooled.tolist(),
        "min_deny": float(y[:, 1].min()),
        "max_affirm": float(y[:, 0].max()),
        "pooled_gap": float(y[:, 1].min() - y[:, 0].max()),
        "polarity_head": hits(y > 0),
        "pc1": hits(order(pc1)),
    }


def signed(first, gap, cosine, rank):
    """Positive favors the alphabetically earlier actor, even if key 5 does."""
    if first not in (-1, 1) or len(cosine) != 9 or len(rank) != 9:
        raise ValueError("wrong orientation or menu")
    if max(cosine) >= ANCHOR or abs(gap) <= 1e-12:
        raise ValueError("anchor or tied direction outside signed test")

    def split(v):
        return first * (max(max(v[:5]), max(v[6:])) - v[5])

    return dict(cosine=split(cosine), q56=split(rank), joint60=first * gap)


def report(refs, weights, folder):
    rows = load(folder / "panel.json")
    (check if len(rows) == 512 else check_replica)(rows)
    root = ROOT if len(rows) == 512 else ROOT / "replica"
    lock = load(folder / "return-lock.json")
    for name in ("lists", "menu", "selected", "model"):
        if sha(folder / (name + ".json")) != lock[name]:
            raise ValueError("changed " + name)
    model = load(ROOT / "model.json")
    if (
        lock["menu"] != sha(root / "menu.json")
        or lock["model"] != sha(ROOT / "model.json")
        or sha(folder / "q60.npz") != model["model"]
        or sha(weights / "direction.npz") != model["q56"]
    ):
        raise ValueError("reader drift")
    with np.load(folder / "q60.npz", allow_pickle=False) as file:
        state = dict(file)
    validate(state)
    src, groups, bank, receipts = read(folder)
    mapping, keys, metadata = inventory(folder)
    alt, batches = stream(folder, "background")
    selected = load(folder / "selected.json")
    if (
        receipts != lock["batches"]
        or mapping.keys() != src.keys()
        or groups.keys() != selected.keys()
        or metadata != load(root / "background-lock.json")
        or keys != list(alt)
    ):
        raise ValueError("changed inputs")
    history, ref = _training(refs)
    labels = np.array([r["gold"]["negative"] for r in history])
    x = unit(np.stack([src[r["text"]] for r in rows]))
    edit = unit(np.stack([alt[mapping[r["text"]]] for r in rows]))
    atlas, pc1 = chart(ref, labels, x, edit)
    cells, targets, grams = [], [], []
    scores = {k: [] for k in ("cosine", "q56", "joint60")}
    for i, row in enumerate(rows):
        k = digest(row["text"])
        g = groups[k]
        f = g["options"][0]["frame"]
        if "/".join(sorted((f["actor"], f["recipient"]))) != row["group"]:
            raise ValueError("wrong participant pair")
        first = 1 if f["actor"] < f["recipient"] else -1
        # Positive target in the field means the singleton at index 5.
        targets.append(-row["role"] * first)
        cells.append(
            (
                i // 128,
                row["gold"]["negative"],
                row["role"],
                row["voice"],
                row["position"],
            )
        )
        v = np.stack([bank[o["text"]] for o in g["options"]])
        basis = unit(np.vstack((src[row["text"]], v, state["mean"])))
        grams.append(basis @ basis.T)
        gap, _, cosine, rank = margins(state, src[row["text"]], g, v)
        for tag, score in signed(first, gap, cosine, rank).items():
            chosen = parse(selected[k][tag])
            if np.sign(score) != (1 if chosen["actor"] < chosen["recipient"] else -1):
                raise ValueError("mismatched signed output " + tag)
            scores[tag].append(score)
    background = (np.arange(len(rows)) // 128) % 2 == 1
    return {
        "chart": atlas,
        "scope": scope(
            x, edit, background, pc1, state["center"], state["coef"][:, -1]
        ),
        "return_lock_sha256": sha(folder / "return-lock.json"),
        "source": load(folder / "lists.json")["source"],
        "background": batches,
        "field": field(np.stack(grams), np.array(targets)),
        "spectral": {k: spectral(v) for k, v in scores.items()},
        "agreement": {
            "+".join(scores): agreement(cells, [np.sign(v) for v in scores.values()])
        },
    }
