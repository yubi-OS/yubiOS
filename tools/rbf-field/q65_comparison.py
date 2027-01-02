"""Descriptive paired checks against primary Q65 on the follow-up inputs only."""

from collections import Counter, defaultdict

import numpy as np
import q65_source
import ssm
from q53_data import load, save
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q64b_panel import accepted
from q65_guarded import Guarded
from q65_panel import FAMILIES
from q65_reader import Reader
from q65_run import ARMS, frozen, inputs


def compare(folder, weights):
    data, _ = inputs(folder, weights, guarded=True)
    bank, _ = stream(folder, "keys")
    keys = list(bank)
    menus = frozen(folder, "menu", True)
    picks = frozen(folder, "picks", True)
    rows = frozen(folder, "panel", True)
    previous, current = (cls(weights, folder / "q65.npz") for cls in (Reader, Guarded))
    raw = defaultdict(Counter)
    report = defaultdict(Counter)
    cuts = load(folder / "cuts.json")
    model = q65_source.fit()
    for r in rows:
        text = r["text"]
        g = r["facts"]
        k = digest(text)
        name = r["type"]
        if name in FAMILIES:
            name += "_clean" if r["view"] == "clean" else "_competition"
        before = q65_source.infer(model, text)
        after = cuts[k]["trace"]
        if any(
            a != b and not (a["scope"] == "asserted" and dict(a, scope="defer") == b)
            for a, b in zip(before, after, strict=True)
        ):
            raise ValueError("the uncertainty guard must only defer")
        a, b = ([m["frame"] for m in accepted(t)] for t in (before, after))
        raw[name].update(
            n=1,
            original=int(a == g),
            guarded=int(b == g),
            changed=int(a != b),
            before_alarm=int(not g and bool(a)),
            after_alarm=int(not g and bool(b)),
        )
        if len(g) != 1:
            continue
        for width, arm in [(9, "nine"), (29, "q65")]:
            counts = report[name + "_" + arm]
            counts["n"] += 1
            if not menus[k]:
                continue
            captions = [keys[j] for j in menus[k][:width]]
            opts = [{"text": c, "frame": parse(c)} for c in captions]
            v = np.stack([bank[c] for c in captions])
            base, test = (
                ssm._pick(data[text], {"route": "event", "options": opts}, v, q)
                for q in (previous, current)
            )
            if test["index"] != picks[k][ARMS.index(arm)]:
                raise ValueError("guarded choice drift")
            if (
                width == 9
                and test["frame"]["actor"] != opts[picks[k][0]]["frame"]["actor"]
            ):
                raise ValueError("stock direction changed")
            first = base["frame"] == g[0]
            second = test["frame"] == g[0]
            counts.update(
                original=int(first),
                guarded=int(second),
                repaired=int(second and not first),
                lost=int(first and not second),
            )
            counts[test["reason"]] += 1
    save(folder / "controls.json", {"direct_source": raw, "vector": report})
