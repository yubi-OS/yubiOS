"""After the primary outcome. Change one background word at fixed menus."""

import re
from collections import Counter

import numpy as np
import ssm_codec
from q53_data import load, save
from q55_data import batches
from q55_freeze import digest
from q55b_generate import parse
from q57_cache import stream
from q64_panel import generate
from q64_reader import Router
from q64_run import ARMS, frozen, inputs


def edit(text):
    pattern = r"\bThe motion (?:not )?to [a-z]+ the [a-z]+ never came to a vote\."
    if len(re.findall(pattern, text)) != 1 or text.count(" never ") != 1:
        raise ValueError("need one motion")
    return text.replace(" never ", " almost "), re.sub(pattern, "", text).strip()


def prepare(root):
    texts = sorted(
        {
            edit(r["text"])[0]
            for r in generate()
            if r["type"] == "minutes" and r["noise"] != "clean"
        },
        key=digest,
    )
    if len(texts) != 512:
        raise ValueError("unexpected edit count")
    batches(root, "edit", texts)


def score(root, weights):
    data, _ = inputs(root, weights)
    edited, recorded = stream(root, "edit")
    feedback, receipt = stream(root, "keys")
    if receipt != frozen(root, "choices")["keys"] or set(data) & set(edited):
        raise ValueError("changed feedback or reused source")
    for t, x in edited.items():
        txt, v = ssm_codec.unpack(ssm_codec.pack(t, x))
        if txt != t or v.tobytes() != x.tobytes():
            raise ValueError("codec drift")
    captions = list(feedback)
    router = Router(weights)
    arms = {
        "q56": router.original,
        "refit": router.wide.matched(),
        "wide": router.wide,
        "q64": router,
    }
    menus = load(root / "menu.json")
    changes = {}
    for text in data:
        if not re.search(
            r"\bThe motion (?:not )?to [a-z]+ the [a-z]+ never came to a vote\.", text
        ):
            continue
        new, clean = edit(text)
        k = digest(text)
        m = [captions[i] for i in menus[k]]
        g = {"route": "event", "options": [{"text": s, "frame": parse(s)} for s in m]}
        v = np.stack([feedback[s] for s in m])
        if len(m) != 29:
            raise ValueError("need complete fixed menu")
        changes[k] = {}
        for case, x in (("almost", edited[new]), ("removed", data[clean])):
            changes[k][case] = {
                a: model.select(x, g, v)["index"] for a, model in arms.items()
            }
    if len(changes) != 512:
        raise ValueError("unexpected matched edits")
    save(root / "edit-picks.json", changes)
    return count(root, recorded)


def count(root, recorded):
    changes = load(root / "edit-picks.json")
    menus, picks, captions = [
        load(root / (name + ".json")) for name in ("menu", "picks", "captions")
    ]
    out = {}
    for r in generate():
        if r["type"] != "minutes" or r["noise"] == "clean":
            continue
        k = digest(r["text"])
        clean = digest(edit(r["text"])[1])
        g = r["facts"][0]
        for arm in ARMS[1:]:
            index = ARMS.index(arm)

            def read(key, i):
                return parse(captions[menus[key][i]])

            base = read(k, picks[k][index])
            edits = {
                case: read(k, indices[arm]) for case, indices in changes[k].items()
            }
            choices = {
                "never": base,
                **edits,
                "sign_only": dict(base, negative=edits["almost"]["negative"]),
                "regenerated": read(clean, picks[clean][index]),
            }
            for case, f in choices.items():
                for label in ("all", "denial" if g["negative"] else "positive"):
                    c = (
                        out.setdefault(arm, {})
                        .setdefault(case, {})
                        .setdefault(label, Counter())
                    )
                    c["n"] += 1
                    c["fact"] += f == g
                    c["negative"] += f["negative"]
                    c["polarity"] += f["negative"] == g["negative"]
                    c["direction"] += (
                        f["actor"] == g["actor"] and f["recipient"] == g["recipient"]
                    )
                    c["verb"] += f["verb"] == g["verb"]
                    c["repairs"] += f == g and base != g
                    c["losses"] += f != g and base == g
    result = {"data": recorded, "scores": out}
    save(root / "edit.json", result)
    return result
