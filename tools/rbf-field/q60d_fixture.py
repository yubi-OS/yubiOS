"""Freeze a held-out corpus for interrupted, untrusted journal retrieval."""

import json
import random
from copy import deepcopy

from q55_frames import PAST
from q57_ledger import NOUN, PART
from q59d_fixture import ROOT as PRIOR
from q59d_fixture import STATUS, TEST, TITLES, TRAIN, digest, dumps

ROOT = PRIOR.parents[2] / "q60/discovery"
SEED = 641572  # Require distinct query texts before any policy is scored.
NAMES = [
    "Alix",
    "Bela",
    "Caro",
    "Deva",
    "Ewan",
    "Femi",
    "Gita",
    "Hiro",
    "Inez",
    "Juno",
    "Kimi",
    "Lars",
    "Miri",
    "Niko",
    "Omar",
    "Pema",
]
ITEMS = [
    "aprons",
    "flasks",
    "gloves",
    "lanterns",
    "napkins",
    "overalls",
    "pipes",
    "ribbons",
]
BUDGETS = (42, 62, 82, 102, 122)
SCENES = (
    "intact",
    "miss_rule",
    "miss_report",
    "forged_rule",
    "reversed_report",
    "extra_hit",
    "archive_down",
    "incomplete_register",
    "untrusted",
)
POLICIES = ("strict59", "self59", "subset", "rescue")


def make(n, j):
    rng = random.Random(SEED + 1000 * n + j)
    a, b = rng.sample(NAMES, 2)
    verb = rng.choice(sorted(PAST))
    item = rng.choice(ITEMS)
    query = f"On Wednesday morning at North, {b} {PAST[verb]} exactly 3 {item} to {a}."

    def sentence(code, passive):
        site = (" at North", " at South", "")[code // 2]
        x, y = (a, b) if not code % 2 else (b, a)
        if passive:
            return f"Exactly 3 {item} were {PART[verb]} to {y} by {x} on Wednesday morning{site}."
        return f"On Wednesday morning{site}, {x} {PAST[verb]} exactly 3 {item} to {y}."

    def rule(site, mode):
        place = ("North", "South")[site]
        day = "Tuesday" if mode == "stale" else "Wednesday"
        what = "was planned" if mode == "plan" else "occurred"
        line = f"No more than one {NOUN[verb]} of {item} between {a} and {b} {what} on {day} morning at {place}."
        return f'"{line}"' if mode == "quote" else line

    codes = [rng.randrange(6) for _ in range(n)]
    modes = [rng.choice(STATUS) for _ in range(2)]
    entries = [(0, i + 1, sentence(v, (i + j) % 2)) for i, v in enumerate(codes)]
    entries.extend((k + 1, None, rule(k, m)) for k, m in enumerate(modes))
    entries.extend(
        (3, None, text.replace(item, "urns"))
        for text in (sentence(0, 1), sentence(3, 0), rule(0, "actual"))
    )
    rng.shuffle(entries)
    docs = {}
    for topic, serial, text in entries:
        addr = f"{rng.getrandbits(64):016x}"
        p = rng.random()
        title = (
            TITLES[topic]
            if p < 0.55
            else TITLES[4]
            if p < 0.75
            else rng.choice(TITLES[:4])
        )
        docs[addr] = {"title": title, "body": {"serial": serial, "text": text}}
        if topic == 1:
            north = addr
        if serial == 1:
            first = addr
    receipts = {a: digest(dumps(r["body"])) for a, r in docs.items()}
    register = {"query": digest(query), "reports": n, "receipts": receipts}
    mirror = {k: r["body"] for k, r in docs.items()}
    changed = sentence(codes[0] ^ 1, j % 2)
    replacement = rule(0, "quote" if modes[0] == "actual" else "actual")
    extra = f"{rng.getrandbits(64):016x}"
    key = {"facts": codes, "modes": modes}
    trials = {}
    for name in SCENES:
        search = deepcopy(docs)
        archive = dict(mirror)
        authority = deepcopy(register)
        if name in ("miss_rule", "archive_down", "incomplete_register"):
            del search[north]
        if name == "archive_down":
            del archive[north]
        if name == "incomplete_register":
            del authority["receipts"][north]
        if name == "miss_report":
            del search[first]
        if name in ("forged_rule", "untrusted"):
            search[north]["body"]["text"] = replacement
        if name == "reversed_report":
            search[first]["body"]["text"] = changed
        if name == "extra_hit":
            search[extra] = {"title": TITLES[0], "body": {"serial": 1, "text": changed}}
        if name == "untrusted":
            authority = None
        # The search provider publishes its own internally consistent claims.
        claimed = {
            "query": digest(query),
            "reports": n,
            "receipts": {k: digest(dumps(r["body"])) for k, r in search.items()},
        }
        view = {"query": query, "manifest": claimed, "records": search}
        trials[name] = (view, archive, authority)
    return trials, key


def cases():
    for n in (2, 3, 4):
        for j in range(64):
            yield make(n, j)


def freeze():
    if set(NAMES) & set(TRAIN[0] + TEST[0]) or set(ITEMS) & set(TRAIN[2] + TEST[2]):
        raise ValueError("overlap with Q59 discovery")
    paired = list(cases())
    records = [trials for trials, _ in paired]
    return {
        "seed": SEED,
        "units": len(records),
        "reports_per_window": [2, 3, 4],
        "per_size": 64,
        "scenarios": SCENES,
        "budgets": BUDGETS,
        "policies": POLICIES,
        "names": NAMES,
        "items": ITEMS,
        "verbs": sorted(PAST),
        "input_digest": digest(dumps(records)),
        "reference_input_digest": digest(dumps([k for _, k in paired])),
        "frozen_title_model": digest((PRIOR / "calibration.json").read_text()),
        "prices": {
            "directory": 2,
            "title": 1,
            "attempt": 7,
            "verify_returned": 3,
            "archive_lookup": 2,
        },
        "title_model": "55% matching title, 20% generic, 25% uniform over the four categories",
        "distinct_queries": len({t["intact"][0]["query"] for t in records}),
    }


def write(name, data):
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / (name + ".json")).write_text(
        json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    write("design", freeze())
    search, archive, authority = make(3, 0)[0]["forged_rule"]
    write("example", {"search": search, "archive": archive})
    write("example-register", authority)
