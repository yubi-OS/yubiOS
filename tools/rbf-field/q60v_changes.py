"""Diagnostic only. Separate the effect of a changed source and a changed menu.

The companion report supplies the counterfactual caption bank. These are
retrospective measurements, ineligible for the single-observation comparison.
"""

from collections import Counter

from q53_data import load
from q57_cache import stream
from q60v_panel import KINDS
from q60v_run import inputs, rank
from q60v_score import frame, locked, roles

EDITS = {
    "proposal": ("plan_yes", "plan_no"),
    "order": ("morning_first", "evening_first"),
}
READERS = ("q56_13", "mix_13")


def pairs():
    for i in range(0, 2304, len(KINDS)):
        for tag, (a, b) in EDITS.items():
            yield tag, i + KINDS.index(a), i + KINDS.index(b)


def cross(raw, folder):
    """Re-evaluate each second report with the first report's 13 keys."""
    src, meta, models = inputs(raw, folder)
    bank, receipts = stream(folder, "feedback")
    if (
        meta != load(folder / "lists.json")["source"]
        or receipts != load(folder / "choices.json")["feedback"]
    ):
        raise ValueError("different vectors")
    rows, menus, _ = locked(folder)
    result = {tag: [] for tag in EDITS}
    for tag, i, j in pairs():
        text = rows[j]["text"]
        picks = rank(src[text], menus[i], bank, models)
        result[tag].append([picks[name] for name in READERS])
    return result


def tally(a, b, target):
    return {
        "frame_changed": int(a != b),
        "role_changed": int(roles(a) != roles(b)),
        "polarity_changed": int(bool(a and b and a["negative"] != b["negative"])),
        "verb_changed": int(bool(a and b and a["verb"] != b["verb"])),
        "repaired": int(a != target and b == target),
        "harmed": int(a == target and b != target),
        "after_correct": int(b == target),
    }


def score(folder, crossed):
    rows, menus, choices = locked(folder)
    if set(crossed) != set(EDITS) or any(len(v) != 384 for v in crossed.values()):
        raise ValueError("incomplete intervention")
    out = {name: {k: Counter() for k in READERS} for name in EDITS}
    for tag, i, j in pairs():
        indices = crossed[tag][i // len(KINDS)]
        gold = rows[i]["morning"]
        if gold != rows[j]["morning"]:
            raise ValueError("different target")
        for name, k in zip(READERS, indices, strict=True):

            def pick(menu, ix):
                if not menu and ix is None:
                    return None
                if type(ix) is not int or not 0 <= ix < len(menu):
                    raise ValueError("bad caption")
                return frame(menu[ix])

            a = pick(menus[i], choices[i][name])
            b = pick(menus[i], k)
            c = pick(menus[j], choices[j][name])
            acc = out[tag][name]
            acc["before_correct"] += a == gold
            acc["changed_menu"] += menus[i] != menus[j]
            acc["cancelled"] += a == c and a != b
            for label, first, last in (
                ("vector", a, b),
                ("menu", b, c),
                ("total", a, c),
            ):
                acc.update(
                    {
                        label + "_" + key: v
                        for key, v in tally(first, last, gold).items()
                    }
                )
    return out
