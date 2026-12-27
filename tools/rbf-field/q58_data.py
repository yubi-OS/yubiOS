"""Q58. Co-timed reports. Split by unordered participants, action, item and count.
Queries and explicit limits are caller input. Never give a decoder the pairing.
"""

import random
import sys
from pathlib import Path

from q53_data import load, save, sha
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q55b_generate import PART
from q57_data import DAYS, note, signature, stamp
from q57_data import D as PREV
from q57_data import generate as previous
from q57_ledger import NOUN

D = PREV.parent / "q58"
SPLITS = {"reference": 12, "calibration": 8, "test": 24, "replica": 24}
# Latent targets for positive forward and reverse exact-total questions at the named site.
# The open case contains *both* transfers. No license covers either direction.
CASES = {
    "copy": ("supported", "contradicted", "same"),
    "parallel": ("supported", "contradicted", "distinct"),
    "return": ("supported", "contradicted", "distinct"),
    "dispute": ("inconsistent", "inconsistent", "inconsistent"),
    "deny": ("contradicted", "unknown", "ambiguous"),
    "open": ("supported", "supported", "distinct"),
    "missing": ("unknown", "unknown", "ambiguous"),
    "missing_return": ("unknown", "unknown", "distinct"),
}


def switch(f):
    return dict(f, actor=f["recipient"], recipient=f["actor"])


def sentence(f, when, passive=False):
    a, b, v, n, t, neg = [
        f[k] for k in ("actor", "recipient", "verb", "count", "item", "negative")
    ]
    if passive:
        cue = "It is false that exactly" if neg else "Exactly"
        return f"{cue} {n} {t} were {PART[v]} to {b} by {a} on {when}."
    verb = "did not " + v if neg else PAST[v]
    return f"On {when}, {a} {verb} exactly {n} {t} to {b}."


def generate():
    history = previous()
    used = {
        signature(r["gold"]) for wave in history.values() for pool in wave for r in pool
    }
    past = {r["text"] for wave in history.values() for pool in wave for r in pool}
    worlds = {}
    requests = {}
    for si, (wave, size) in enumerate(SPLITS.items()):
        rng = random.Random(580520 + si)
        worlds[wave] = []
        requests[wave] = []
        for p in range(size):
            day = rng.choice(DAYS)
            shift = rng.choice(["morning", "afternoon"])
            clock = f"{day} {shift}"
            people = rng.sample(PEOPLE, 8)
            keys = set()
            pool = []
            queries = []
            for j, case in enumerate(rng.sample(list(CASES), 8)):
                a, b = rng.sample(people[2 * (j % 4) : 2 * (j % 4) + 2], 2)
                while True:
                    f = {
                        "actor": a,
                        "recipient": b,
                        "verb": rng.choice(list(PAST)),
                        "item": rng.choice(ITEMS),
                        "count": rng.choice(NUMBERS),
                        "negative": False,
                    }
                    key = signature(f)[:-1]
                    if signature(f) not in used and key not in keys:
                        break
                used.add(signature(f))
                keys.add(key)
                here, there = rng.sample(["North", "South"], 2)
                when = clock + " at " + here
                noun = NOUN[f["verb"]]
                item = f["item"]
                limit = (
                    f"On {when}, there was at most one {noun} of {item} between {a} and {b}."
                    if wave != "replica"
                    else f"Fewer than two {noun}s of {item} between {b} and {a} occurred on {when}."
                )
                if case == "open":
                    limit = f"No more than one {noun} of {item} between {a} and {b} was planned on {when}."
                sid = f"{wave}-{p}-{j}"
                queries.append(
                    {
                        "rule": limit,
                        "claims": [sentence(h, when) for h in (f, switch(f))],
                        "family": case,
                        "scenario": sid,
                    }
                )
                first = rng.randrange(2)
                for i in range(2):
                    remote = bool(i and case in ("parallel", "return"))
                    reverse = i and case in (
                        "return",
                        "dispute",
                        "open",
                        "missing_return",
                    )
                    g = dict(switch(f) if reverse else f, negative=case == "deny")
                    place = (
                        "" if case.startswith("missing") else there if remote else here
                    )
                    observed = clock + (" at " + place if place else "")
                    passive = bool(first ^ i) if wave != "replica" else bool(first)
                    text = sentence(g, observed, passive)
                    assert text not in past
                    speaker = rng.choice(("actor", "recipient"))
                    kind = (
                        "outgoing"
                        if (speaker == "actor") != (rng.random() < 0.2)
                        else "incoming"
                    )
                    time = (
                        stamp(
                            (
                                day,
                                "early" if shift == "morning" else "late",
                                place.lower(),
                            )
                        )
                        if place
                        else ""
                    )
                    pool.append(
                        {
                            "text": text,
                            "time": time,
                            "cue": note(g[speaker], kind) if place else "",
                            "voice": "passive" if passive else "active",
                            "order": "recipient_first" if passive else "actor_first",
                            "gold": g,
                            "family": case,
                            "scenario": sid,
                            "event": sid
                            + "-"
                            + str(
                                int(
                                    remote or (i and case in ("open", "missing_return"))
                                )
                            ),
                            "unknown": CASES[case][2] not in ("same", "distinct"),
                        }
                    )
            rng.shuffle(pool)
            rng.shuffle(queries)
            worlds[wave].append(pool)
            requests[wave].append(queries)
    return worlds, requests


def inventory(root):
    from q55_data import batches

    worlds, requests = generate()
    save(root / "worlds.json", worlds)
    save(root / "questions.json", requests)
    records = [r for wave in worlds.values() for pool in wave for r in pool]
    texts = sorted({r["text"] for r in records}, key=digest)
    notes = {note(n, k) for n in PEOPLE for k in ("outgoing", "incoming")}
    notes.update(r["time"] for r in records if r["time"])
    batches(root, "source", texts)
    batches(root, "window", sorted(notes, key=digest))
    design = {
        "pools": SPLITS,
        "rows": len(records),
        "distinct": len(texts),
        "notes": len(notes),
        "worlds": sha(root / "worlds.json"),
        "queries": sha(root / "questions.json"),
        "targets": CASES,
    }
    save(root / "design.json", design)
    if (D / "design.json").exists() and load(root / "design.json") != load(
        D / "design.json"
    ):
        raise ValueError("design changed")


if __name__ == "__main__":
    inventory(Path(sys.argv[1]))
