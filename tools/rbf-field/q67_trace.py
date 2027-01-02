"""Q67b. Replay original decisions and distinguish an offer, a choice and a return."""

import gzip
import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from q55_frames import FIELDS
from q55b_generate import parse

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
OUT = ROOT / "q67"
ARCHIVE = ROOT / "followup/expansion"
frame = lru_cache(maxsize=8192)(parse)


def digest(x):
    return hashlib.sha256(
        json.dumps(x, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Commitment:
    menu_digest: str
    index: int
    caption: str
    fields: tuple

    def record(self):
        r = asdict(self)
        r["fields"] = dict(zip(FIELDS, self.fields, strict=True))
        return r


def commit(menu, j):
    """S14. Snapshot the complete field tuple. Never consult receiver or truth."""
    if type(j) is not int or not 0 <= j < len(menu):
        raise ValueError("invalid index")
    chosen = frame(menu[j])
    if chosen is None:
        raise ValueError("unreadable event")
    return Commitment(digest(menu), j, menu[j], tuple(chosen[k] for k in FIELDS))


def account(menu, picked, returned, target):
    if target is None or (picked is not None and picked not in menu):
        raise ValueError("missing target or unoffered choice")
    if picked is None and returned is not None:
        raise ValueError("return without a commitment")
    a = target in menu
    s = picked == target
    f = picked is not None and picked == returned
    d = target == returned
    counts = {
        "rows": True,
        "unrouted": not menu,
        "absent": bool(menu) and not a,
        "offered": a,
        "missed": a and not s,
        "selected": s,
        "corrupted": s and not f,
        "faithful": s and f,
        "loyal": f,
        "accidental": d and not s,
        "receiver": d,
        "outside": d and not a,
        "missing_return": picked is not None and returned is None,
    }
    if (
        sum(
            counts[k] for k in ("unrouted", "absent", "missed", "corrupted", "faithful")
        )
        != 1
    ):
        raise ValueError("nonexhaustive losses")
    if d != counts["faithful"] + counts["accidental"]:
        raise ValueError("inconsistent delivery")
    return {k: int(v) for k, v in counts.items()}


def family():
    data = json.loads((ROOT / "revisit/family/choices.json").read_bytes())
    channel = data["channel"]
    mapping = dict(zip(channel["sent"], channel["returned"], strict=True))
    p = data["properties"]
    counts = Counter()
    for t, m, j in zip(p["truth"], p["menu"], p["A"]["four"], strict=True):
        if t in ("CreativeWork", "Intangible", "Place"):
            counts.update(account(m, j, mapping[j], t))
    return dict(counts)


def read(path):
    return (
        json.loads((path / "panel.json").read_bytes()),
        json.loads(gzip.decompress((path / "traces.json.gz").read_bytes())),
    )


def loss_fields(pred, target):
    # Inspect direction first because the Q65e router selects a sender first.
    mismatch = []
    if (pred["actor"], pred["recipient"]) != (target["actor"], target["recipient"]):
        mismatch.append("roles")
    return mismatch + [
        k for k in ("verb", "negative", "count", "item") if pred[k] != target[k]
    ]


def audit(path):
    rows, trace = read(path)
    choices, changed, switches, no_route = [], [], [], []
    totals = {k: Counter() for k in ("nine", "wide", "policy")}
    patterns, overlap = Counter(), Counter()
    for i, (row, r) in enumerate(zip(rows, trace["orders"], strict=True)):
        gold = row["fact"]
        if not r:
            no_route.append(i)
            for counts in totals.values():
                counts.update(account([], None, None, gold))
            continue
        menu = r["menu"]
        if len(menu) != 29 or len(set(menu)) != 29:
            raise ValueError("bad menu")
        narrow, wide = commit(menu[:9], r["nine"]), commit(menu, r["wide"])
        a, b = frame(narrow.caption), frame(wide.caption)
        if narrow.index != wide.index:
            changed.append(i)
        if a["actor"] != b["actor"]:
            switches.append(
                {
                    "row": i,
                    "indices": [narrow.index, wide.index],
                    "both_in_prefix": b in list(map(frame, menu[:9])),
                    "repair": a != gold and b == gold,
                    "harm": a == gold and b != gold,
                }
            )
        choices.append([i, narrow.record(), wide.record()])
        expand = r["rule"] in ("competition", "unsupported", "one_sided")
        for mode, large in (("nine", False), ("wide", True), ("policy", expand)):
            chosen = wide if large else narrow
            d = trace["delivery"][chosen.caption]
            final = frame(commit(d["menu"], d["pick"]).caption) if d["menu"] else None
            offers = menu if large else menu[:9]
            hit = frame(chosen.caption)
            obs = account(list(map(frame, offers)), hit, final, gold)
            totals[mode].update(obs, slots=len(offers))
            if mode == "policy" and obs["missed"]:
                bad = loss_fields(hit, gold)
                overlap.update(bad)
                patterns["+".join(bad)] += 1
    return {
        "totals": totals,
        "patterns": patterns,
        "overlap": overlap,
        "unrouted": no_route,
        "index_changes": len(changed),
        "sender_changes": switches,
        "commitments_sha256": digest(choices),
        "rows_sha256": digest(rows),
    }


def run():
    return {
        "family": family(),
        "first": audit(ARCHIVE),
        "paired": audit(ARCHIVE / "paired"),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
