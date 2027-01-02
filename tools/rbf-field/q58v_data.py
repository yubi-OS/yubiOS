"""New, pre-screened blocks for a matched replication of the eight Q58 conditions."""

import random
import sys
from pathlib import Path

from q53_data import load, save, sha
from q55_data import batches
from q55_frames import ITEMS, NUMBERS, PAST, PEOPLE
from q55_freeze import digest
from q57_data import DAYS, note, signature, stamp
from q57_ledger import NOUN
from q58_challenge import specs
from q58_data import D as ORIGINAL
from q58_data import generate, sentence, switch
from q58_history import inventory

D = ORIGINAL.parent / "q58v"
WAVES = {"crossed": 584713, "matched": 584719}
# Positions in a pair: first at query site unless absent, second as specified.
# Values are (second site, reversed, denial, rule applies, forward, return, relationship).
CASES = {
    "copy": ("here", False, False, True, "supported", "contradicted", "same"),
    "parallel": ("away", False, False, True, "supported", "contradicted", "distinct"),
    "return": ("away", True, False, True, "supported", "contradicted", "distinct"),
    "dispute": (
        "here",
        True,
        False,
        True,
        "inconsistent",
        "inconsistent",
        "inconsistent",
    ),
    "deny": ("here", False, True, True, "contradicted", "unknown", "ambiguous"),
    "open": ("here", True, False, False, "supported", "supported", "distinct"),
    "missing": ("hidden", False, False, True, "unknown", "unknown", "ambiguous"),
    "missing_return": ("hidden", True, False, True, "unknown", "unknown", "distinct"),
}


def previous():
    old = inventory()["union"]
    for pools in generate()[0].values():
        for pool in pools:
            for row in pool:
                old.add(row["text"], row["gold"])
    for wave in (0, 1):
        for s in specs(wave):
            old.keys.add((*sorted((s.actor, s.recipient)), s.verb, s.item, s.count))
    return old


def blocks():
    old = previous()
    seen = set(old.keys)
    worlds, questions = {}, {}
    for wave, seed in WAVES.items():
        rng = random.Random(seed)
        worlds[wave], questions[wave] = [], []
        for p in range(24):
            people = rng.sample(PEOPLE, 8)
            day = DAYS[p % 6]
            early = p % 4 < 2
            shift = "morning" if early else "afternoon"
            base = f"{day} {shift}"
            pool, queries, local = [], [], set()
            for j, family in enumerate(rng.sample(list(CASES), 8)):
                site, flip, denied, licensed, *_ = CASES[family]
                a, b = rng.sample(people[j % 4 :: 4], 2)
                while True:
                    v, t, c = (
                        rng.choice(list(PAST)),
                        rng.choice(ITEMS),
                        rng.choice(NUMBERS),
                    )
                    f = {
                        "actor": a,
                        "recipient": b,
                        "verb": v,
                        "item": t,
                        "count": c,
                        "negative": False,
                    }
                    sig = signature(f)
                    if sig not in seen and sig[:-1] not in local:
                        break
                seen.add(sig)
                local.add(sig[:-1])
                here, away = rng.sample(["South", "North"], 2)
                when = f"{base} at {here}"
                rel = f"{NOUN[v]} of {t} between {b} and {a}"
                actual = (
                    f"No more than one {rel} occurred on {when}."
                    if wave == "crossed"
                    else f"Fewer than two {NOUN[v]}s of {t} between {a} and {b} occurred on {when}."
                )
                plan = f"No more than one {rel} was planned on {when}."
                sid = f"{wave}-{p}-{j}"
                queries.append(
                    {
                        "scenario": sid,
                        "family": family,
                        "rule": actual if licensed else plan,
                        "actual": actual,
                        "plan": plan,
                        "claims": [sentence(x, when) for x in (f, switch(f))],
                    }
                )
                first = rng.choice([True, False])
                for i in (0, 1):
                    g = dict(switch(f) if i and flip else f, negative=denied)
                    office = (
                        None
                        if site == "hidden"
                        else (away if i and site == "away" else here)
                    )
                    passive = first ^ (i == 1 and wave == "crossed")
                    text = sentence(
                        g, base + (" at " + office if office else ""), passive
                    )
                    speaker = rng.choice(["actor", "recipient"])
                    outgoing = (speaker == "actor") ^ (rng.random() < 0.2)
                    pool.append(
                        {
                            "text": text,
                            "gold": g,
                            "scenario": sid,
                            "family": family,
                            "time": stamp(
                                (day, "early" if early else "late", office.lower())
                            )
                            if office
                            else "",
                            "cue": note(
                                g[speaker], "outgoing" if outgoing else "incoming"
                            )
                            if office
                            else "",
                            "voice": "passive" if passive else "active",
                            "order": "recipient_first" if passive else "actor_first",
                            "unknown": CASES[family][-1]
                            in ("ambiguous", "inconsistent"),
                            "event": sid + ("-0" if family == "copy" else f"-{i}"),
                        }
                    )
            rng.shuffle(pool)
            rng.shuffle(queries)
            worlds[wave].append(pool)
            questions[wave].append(queries)
    rows = [r for pools in worlds.values() for pool in pools for r in pool]
    overlap = old.overlap(rows)
    if any(overlap.values()) or len(seen) - len(old.keys) != 384:
        raise ValueError("reused report or transfer signature")
    return worlds, questions, overlap


def stage(root):
    worlds, questions, overlap = blocks()
    save(root / "worlds.json", worlds)
    save(root / "questions.json", questions)
    inputs = [
        [[r[k] for k in ("text", "time", "cue")] for r in pool]
        for pools in worlds.values()
        for pool in pools
    ]
    save(root / "inputs.json", inputs)
    texts = sorted({r[0] for pool in inputs for r in pool}, key=digest)
    batches(root, "source", texts)
    design = {
        "seeds": WAVES,
        "cases": CASES,
        "overlap": overlap,
        "unique_texts": len(texts),
        "pools": len(inputs),
        "reports": sum(map(len, inputs)),
        "hashes": {
            k: sha(root / (k + ".json")) for k in ("worlds", "questions", "inputs")
        },
    }
    save(root / "design.json", design)
    if (D / "design.json").exists() and load(root / "design.json") != load(
        D / "design.json"
    ):
        raise ValueError("panel drift")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
