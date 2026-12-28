"""Audit whole-report accuracy and paired tails from the archived choices alone."""

import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from q55b_generate import parse
from q64_panel import generate


def recount(root: Path) -> dict:
    """Reconstruct the five readers' decisions without recomputing any scores."""
    menus, captions, picks, saved = (
        json.loads((root / (name + ".json")).read_text(encoding="utf-8"))
        for name in ("menu", "captions", "picks", "results")
    )
    arms = ("stock", "q56", "refit", "wide", "q64")
    panels = ("dispatch", "minutes")
    sizes = {"single": 40, "dual": 12, "empty": 12, "open": 8, "literal": 64}
    for panel in panels:
        sizes.update({panel: 512, panel + "_clean": 256})
    counts = {g: {a: Counter() for a in arms} for g in sizes}
    blocks = defaultdict(lambda: defaultdict(list))
    frames = [parse(s) for s in captions]  # Includes non-candidate chart probes.
    seen = set()
    for row in generate():
        key = sha256(row["text"].encode()).hexdigest()
        menu, indices = menus[key], picks[key]
        if key in seen or (len(menu), len(indices)) not in {(0, 0), (29, 5)}:
            raise ValueError("duplicate report or invalid menu")
        seen.add(key)
        if len(set(menu)) != len(menu) or any(
            type(i) is not int or not 0 <= i < len(frames) or frames[i] is None
            for i in menu
        ):
            raise ValueError("invalid candidate")
        group = row["type"] + ("_clean" if row.get("noise") == "clean" else "")
        target = row["facts"]
        for j, arm in enumerate(arms):
            width = 29 if j else 9
            choices = [frames[i] for i in menu[:width]]
            if menu and (type(indices[j]) is not int or not 0 <= indices[j] < width):
                raise ValueError("selection outside reader width")
            selected = choices[indices[j]] if menu else {}
            c = counts[group][arm]
            exact = target == ([selected] if selected else [])
            c.update(
                n=1,
                exact=int(exact),
                offered=int(len(target) == 1 and target[0] in choices),
                false_alarm=int(not target and bool(selected)),
                returned=int(bool(selected)),
                feedback=len(choices),
            )
            if len(target) == 1:
                fact = target[0]
                direction = (selected.get("actor"), selected.get("recipient")) == (
                    fact["actor"],
                    fact["recipient"],
                )
                c["direction"] += direction
                for field in ("negative", "verb", "count", "item"):
                    c[field] += fact[field] == selected.get(field)
                if group in panels:
                    for metric, hit in (("exact", exact), ("direction", direction)):
                        blocks[group, metric, arm][row["block"]].append(int(hit))

    for group, readers in counts.items():
        for arm, c in readers.items():
            result = saved["summary"][group]["whole"][arm]
            if c["n"] != sizes[group] or any(result[k] != v for k, v in c.items()):
                raise ValueError(f"Q64 recount disagrees for {group} {arm}")

    tails = {}
    for panel in panels:
        tails[panel] = {}
        for arm in arms[:-1]:
            tails[panel][arm] = {}
            for metric in ("exact", "direction"):
                # Convolve two equal-weight signed point masses per dyad.
                mass = Counter({0: 1})
                net = repairs = losses = 0
                for i in range(16):
                    x, y = (blocks[panel, metric, a][i] for a in (arm, "q64"))
                    if len(x) != 32 or len(y) != 32:
                        raise ValueError("incomplete dyad")
                    delta = sum(y) - sum(x)
                    net += delta
                    repairs += sum(v > u for u, v in zip(x, y, strict=True))
                    losses += sum(v < u for u, v in zip(x, y, strict=True))
                    new = Counter()
                    for s, n in mass.items():
                        new[s - delta] += n
                        new[s + delta] += n
                    mass = new
                p = sum(n for s, n in mass.items() if abs(s) >= abs(net)) / 65536
                res = saved["contrasts"][panel][arm][metric]
                if (res["gain"], res["repairs"], res["losses"], res["two_sided"]) != (
                    net,
                    repairs,
                    losses,
                    p,
                ):
                    raise ValueError(
                        f"Q64 paired audit disagrees for {panel} {arm} {metric}"
                    )
                tails[panel][arm][metric] = p
    return {"counts": counts, "tails": tails}
