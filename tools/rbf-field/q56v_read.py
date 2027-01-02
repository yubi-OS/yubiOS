"""Join sealed observations to the intended directed facts. No ranking occurs here."""

import sys
from pathlib import Path

from q53_data import HERE, load, save, sha
from q55_frames import fact
from q55_freeze import digest
from q55b_generate import parse
from q56v_acquire import D, collect, verify
from q56v_mutex import key

ARMS = ("first", "cosine", "q56", "no_voice", "hard")


def group_name(gold):
    return "/".join(sorted(key(gold)))


def order(text, gold):
    a, b = key(gold)
    return "actor_first" if text.index(a) < text.index(b) else "recipient_first"


def checked(dest):
    seal = load(D / "seal.json")
    for k, expected in seal["code"].items():
        if sha(HERE / k) != expected:
            raise ValueError(k)
    for k in ("lists", "streams", "choices"):
        if sha(D / (k + ".json")) != seal[k]:
            raise ValueError(k)
    if sha(dest / "choices.json") != seal["choices"]:
        raise ValueError("ranking changed")
    _src, groups, _cache, lock = collect(dest)
    if lock != load(D / "streams.json"):
        raise ValueError("stream changed")
    return groups, load(dest / "choices.json")


def read(weights, dest):
    verify(weights)
    groups, picks = checked(dest)
    rows = []
    for panel, frames in [
        ("primary", load(HERE / "q56v_blind.json")),
        ("factor", load(dest / "factor.json")),
    ]:
        for r in frames:
            k = digest(r["text"])
            g = groups[k]
            p = picks[k]
            target = fact(r)
            options = [o["text"] for o in g["options"]]
            mentioned = order(r["text"], target)
            if r.get("order", mentioned) != mentioned:
                raise ValueError("order label")
            rows.append(
                {
                    "panel": panel,
                    "group": group_name(target),
                    "id": r["id"],
                    "text": r["text"],
                    "gold": target,
                    "order": mentioned,
                    "voice": r.get("voice"),
                    "route": g["route"],
                    "available": any(parse(o) == target for o in options),
                    "agree": p["agree"],
                    "gap": p["gap"],
                    "selected_cosine": p["cos"][p["q56"]],
                    **{arm: options[p[arm]] for arm in ARMS},
                }
            )
    if len(rows) != len(picks) or len({r["id"] for r in rows}) != 352:
        raise ValueError("coverage")
    save(dest / "rows.json", rows)


if __name__ == "__main__":
    read(*map(Path, sys.argv[1:]))
