"""Read sealed choices. Report paired directions and the first point of loss."""

import gzip
import json
from collections import Counter, defaultdict

from q67_replay import ARMS, COSTS, choice
from q67_trace import ARCHIVE, OUT, frame


def audit(tag):
    panel = ARCHIVE / ("paired" if tag == "paired" else "")
    rows = json.loads(
        (
            OUT / "challenge.json" if tag.startswith("live") else panel / "panel.json"
        ).read_bytes()
    )
    trace = json.loads(gzip.decompress((OUT / (tag + ".json.gz")).read_bytes()))
    result = json.loads((OUT / (tag + ".json")).read_bytes())["scores"]
    breakdown = defaultdict(Counter)
    reasons = Counter()
    failures = {}
    direction = defaultdict(Counter)
    for i, (r, row) in enumerate(zip(trace["records"], rows, strict=True)):
        t = row["fact"]
        side = "ascending" if t["actor"] < t["recipient"] else "descending"
        reasons[r.get("reason", "unrouted")] += 1
        if r.get("menu"):
            s = r["wide"]["scores"]
            reasons["no_paired_support"] += int(not s.get("paired", True))
        for mode in COSTS:
            for arm in ARMS:
                k = mode + "_" + arm
                hit, n = choice(r, mode, arm)
                if not hit:
                    stage = "unrouted"
                elif t not in map(frame, r["menu"][:n]):
                    stage = "absent"
                elif hit["fields"] != t:
                    # Q65e first fixes a sender, then ranks within that sender.
                    # Q56 uses joint ranking, so never assign its errors to a role lock.
                    stage = (
                        "sender"
                        if arm != "q56"
                        and not r["nine" if n == 9 else "wide"]["scores"].get(
                            "near_match"
                        )
                        and hit["fields"]["actor"] != t["actor"]
                        else "ranking"
                    )
                else:
                    ack = trace["delivery"][hit["caption"]]["committed"]
                    stage = "faithful" if ack and ack["fields"] == t else "corrupted"
                breakdown[k][stage] += 1
                direction[k][side + "_rows"] += 1
                direction[k][side] += int(stage == "faithful")
                if k == "policy_q65e" and stage != "faithful":
                    failures[str(i)] = stage
    for k, c in breakdown.items():
        if (
            sum(c.values()) != len(rows)
            or c["faithful"] != result[k]["faithful"]
            or c["sender"] + c["ranking"] != result[k]["missed"]
        ):
            raise ValueError("recount disagreement")
    return {
        "stage": breakdown,
        "order": direction,
        "acquisition": reasons,
        "policy_q65e_failures": failures,
    }


def run():
    return {t: audit(t) for t in ("first", "paired", "live-1", "live-2")}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
