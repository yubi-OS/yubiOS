"""Q65e diagnostics after selection. No ablation can alter the sealed trial."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import ssm_weights
from q53_data import load, save
from q55_freeze import digest
from q55b_generate import parse
from q65_run import DEFAULT, Q65E
from q65d_guard_audit import inputs
from q65d_precision import panel
from q65e_fit import CONSTRUCTIONS, ROOT, construction
from q65e_reader import Reader


def unpack(gold, frame):
    return Counter(
        n=1,
        exact=int(gold == frame),
        direction=int(
            bool(frame)
            and frame["actor"] == gold["actor"]
            and frame["recipient"] == gold["recipient"]
        ),
        verb=int(bool(frame) and frame["verb"] == gold["verb"]),
        sign=int(bool(frame) and frame["negative"] == gold["negative"]),
    )


def run(kit):
    rows, source, menus, captions, keys, picks = inputs(kit, Q65E)
    with TemporaryDirectory() as tmp:
        weights = Path(tmp) / "weights"
        ssm_weights.install(weights, replay=True)
        reader = Reader(weights, DEFAULT.root / "q65.npz")
    trials = {}
    forms = {}
    for r in rows:
        group = r["type"]
        if group not in ("request", "agenda", "single"):
            continue
        (f,) = r["facts"]
        if r.get("view") == "clean":
            group = "clean"
        key = digest(r["text"])
        for width, name in ((9, "nine"), (29, "q65e")):
            menu = menus[key][:width]
            options = [{"text": captions[i], "frame": parse(captions[i])} for i in menu]
            proposal = {"route": "event", "options": options}
            stats = trials.setdefault(str(width), {}).setdefault(group, {})
            for label in ("full", "reference", "shared", "no_reference", "old_target"):
                frame = None
                if menu:
                    b = reader.evaluate(
                        source[r["text"]],
                        proposal,
                        keys[menu],
                        mode="full" if label == "old_target" else label,
                        old_target=label == "old_target",
                    )
                    if (
                        label == "full"
                        and b["index"] != picks[key][Q65E.arms.index(name)]
                    ):
                        raise ValueError(
                            "ablation reference differs from sealed choice"
                        )
                    frame = b["frame"]
                elif picks[key]:
                    raise ValueError("selection on a missing route")
                stats.setdefault(label, Counter()).update(unpack(f, frame))
            if group in ("request", "agenda"):
                # Labels and source construction are available to the scorer only.
                style = CONSTRUCTIONS[construction(r["text"], f)]
                record = forms.setdefault(str(width), {}).setdefault(style, {})
                for method in (
                    ["stock", "q65d_nine", "nine"]
                    if width == 9
                    else ["q56", "q65d", "q65e"]
                ):
                    frame = (
                        options[picks[key][Q65E.arms.index(method)]]["frame"]
                        if menu
                        else None
                    )
                    record.setdefault(method, Counter()).update(unpack(f, frame))
    return {"width": trials, "by_construction": forms}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.private:
        report = run(args.private)
        name = "ablation.json"
    else:
        report = panel(load(ROOT / "results.json")["paired"])
        name = "precision.json"
    if args.output:
        save(args.output, report)
    elif report != load(ROOT / name):
        raise ValueError("Q65e diagnostic drift")
    print(name, len(report))
