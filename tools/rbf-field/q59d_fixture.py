"""Freeze a sampled hidden inventory, public example and calibration only.

The first two outputs of make() are for acquisition and the independent scorer
respectively. Never supply the latter to a reader. Ordered body digests bind
addresses in a trusted source-store simulation, not an authentication protocol.
"""

import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from q55_frames import PAST
from q57_ledger import NOUN, PART

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q59/full/discovery"
TRAIN = (
    ["Amaya", "Bruno", "Cato", "Dima", "Edda", "Faye", "Gideon", "Haru"],
    ("send", "sell", "lend"),
    ("plates", "rugs", "pins", "forks"),
)
TEST = (
    [
        "Lale",
        "Noor",
        "Oscar",
        "Manu",
        "Uma",
        "Reid",
        "Tao",
        "Isa",
        "Vera",
        "Gemma",
        "Korbin",
        "Enid",
    ],
    ("mail", "give", "show"),
    ("vases", "trays", "badges", "satchels", "shawls", "patches"),
)
TITLES = (
    "Dispatch journal",
    "North desk circular",
    "South desk circular",
    "Inventory memo",
    "Shift report",
)
STATUS = ("actual", "plan", "quote", "stale")
SEED = 590501


def dumps(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def make(n, block, train=False):
    rng = random.Random(SEED + 10000 * train + 1000 * n + block)
    names, verbs, items = TRAIN if train else TEST
    a, b = rng.sample(names, 2)
    v = rng.choice(verbs)
    item = rng.choice(items)
    query = f"On Wednesday morning at North, {b} {PAST[v]} exactly 3 {item} to {a}."
    raw = []
    facts = []
    for j in range(n):
        code = rng.randrange(6)
        facts.append(code)
        when = "Wednesday morning" + (" at North", " at South", "")[code // 2]
        x, y = (a, b) if code % 2 == 0 else (b, a)
        text = (
            f"On {when}, {x} {PAST[v]} exactly 3 {item} to {y}."
            if (j + block) % 2 == 0
            else f"Exactly 3 {item} were {PART[v]} to {y} by {x} on {when}."
        )
        raw.append((0, j + 1, text))
    modes = []
    for k, site in enumerate(("North", "South")):
        flag = rng.choice(STATUS)
        modes.append(flag)
        day = "Tuesday" if flag == "stale" else "Wednesday"
        status = "were planned" if flag == "plan" else "occurred"
        line = f"Fewer than two {NOUN[v]}s of {item} between {a} and {b} {status} on {day} morning at {site}."
        if flag == "quote":
            line = '"' + line + '"'
        raw.append((k + 1, None, line))
    raw.extend(
        [
            (3, None, text)
            for text in (
                f"On Wednesday morning at North, {b} {PAST[v]} exactly 3 lamps to {a}.",
                f"Fewer than two {NOUN[v]}s of lamps between {a} and {b} occurred on Wednesday morning at South.",
                f"Exactly 3 wheels were {PART[v]} to {a} by {b} on Wednesday morning at South.",
            )
        ]
    )
    rng.shuffle(raw)
    records = {}
    manifest = {}
    hidden = {}
    for category, serial, text in raw:
        addr = f"{rng.getrandbits(64):016x}"
        # Clerical labels are independent of binding status within category.
        roll = rng.random()
        title = (
            TITLES[category]
            if roll < 0.67
            else TITLES[4]
            if roll < 0.85
            else rng.choice(TITLES[:4])
        )
        body = {"serial": serial, "text": text}
        records[addr] = {"title": title, "body": body}
        manifest[addr] = digest(dumps(body))
        hidden[addr] = category
    bundle = {
        "query": query,
        "manifest": {"reports": n, "receipts": manifest, "query": digest(query)},
        "records": records,
    }
    return bundle, {"facts": facts, "modes": modes, "topics": hidden}


def cases(train=False):
    for n in (2, 3, 4):
        for block in range(64 if train else 128):
            yield make(n, block, train)


def build():
    counts = {t: [0] * 4 for t in TITLES}
    for bundle, key in cases(True):
        for addr, kind in key["topics"].items():
            counts[bundle["records"][addr]["title"]][kind] += 1
    report = {
        "seed": SEED,
        "train": TRAIN,
        "test": TEST,
        "status": STATUS,
        "titles": TITLES,
        "title_model": "0.67 matching class, 0.18 generic, 0.15 uniformly drawn from the four class titles",
        "budgets": [42, 52, 62, 72, 82, 102],
        "credits": {"manifest": 2, "per_title": 1, "attempt": 7, "verification": 3},
        "policies": ["fixed", "facts", "low_gap", "value", "value_no_titles"],
        "split": {},
    }
    for label, train in (("calibration", True), ("test", False)):
        pairs = list(cases(train))
        report["split"][label] = {
            "bundles": len(pairs),
            "by_reports": dict(Counter(b["manifest"]["reports"] for b, _ in pairs)),
            "records": sum(len(b["records"]) for b, _ in pairs),
            "inputs": digest(dumps([b for b, _ in pairs])),
            "answers_input": digest(dumps([k for _, k in pairs])),
        }
    return {"design": report, "calibration": counts, "example": make(3, 0)[0]}


def write(name, data):
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / (name + ".json")).write_text(
        json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    for name, data in build().items():
        write(name, data)
